"""FastAPI backend: ingest readings -> ML bloom-risk score -> alerts -> dashboard.
Run:  uvicorn backend.app:app --reload   then open http://localhost:8000
"""
import csv
import io
import os
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import settings  # noqa: F401  (loads .env first)
from . import demo, kafka_consumer
from .ml.features import W, window_features
from .notify import notify
from .store import Store

ROOT = Path(__file__).parent


def load_model():
    path = ROOT / "ml" / "model.joblib"
    if not path.exists():
        print("No trained model found - run:  python -m backend.ml.train")
        return None
    try:
        return joblib.load(path)
    except Exception as e:  # e.g. model saved with a different scikit-learn version
        print("Could not load model (", e, ") - retrain with:  python -m backend.ml.train")
        return None


bundle = load_model()
model_ready = threading.Event()
if bundle:
    model_ready.set()
store = Store()
lock = threading.RLock()  # demo thread, Kafka thread and HTTP requests all call process()
IST = timezone(timedelta(hours=5, minutes=30))
EMA_ALPHA = 0.4
ORDER = {"WARMING_UP": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}

RULES = {  # simple threshold alerts, independent of the ML model
    "LOW_DO": (lambda r: r["dissolved_oxygen"] < 5.0, "critical", "Dissolved oxygen {dissolved_oxygen:.1f} mg/L is below 5.0"),
    "HIGH_PH": (lambda r: r["ph"] > 8.8, "warning", "pH {ph:.2f} is above 8.8"),
    "HIGH_TURBIDITY": (lambda r: r["turbidity"] > 60, "warning", "Turbidity {turbidity:.0f} NTU is above 60"),
}

def _train_and_load():
    global bundle
    try:
        from .ml.train import main as train
        print("No model found - training one now (about 30-60 s)...")
        train()
        bundle = load_model()
        if bundle:
            model_ready.set()
    except Exception as e:
        print("Auto-training failed:", e)


def reset_all():
    with lock:
        store.reset()


@asynccontextmanager
async def lifespan(_app):
    stop = threading.Event()
    kafka_consumer.start(process)
    if bundle is None and settings.auto_train:
        threading.Thread(target=_train_and_load, daemon=True).start()
    if settings.demo_mode:
        print("DEMO_MODE on: simulated canal nodes are feeding the dashboard")
        threading.Thread(target=demo.run_forever, daemon=True,
                         args=(process, reset_all, settings.demo_interval, stop, model_ready)).start()
    yield
    stop.set()


app = FastAPI(title="Smart Canal Water Quality Monitor", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class Reading(BaseModel):
    node_id: str
    ts: datetime | None = None
    ph: float
    turbidity: float
    dissolved_oxygen: float


def level_of(p):
    return "LOW" if p < 0.35 else "MEDIUM" if p < 0.65 else "HIGH"


def check_key(x_api_key: str | None = Header(default=None)):
    key = os.getenv("API_KEY")  # optional: protects HTTP ingestion when set
    if key and x_api_key != key:
        raise HTTPException(401, "invalid or missing X-API-Key")


def emit(alert):
    store.add_alert(alert)
    notify(alert)


@app.post("/api/readings", dependencies=[Depends(check_key)])
def ingest(r: Reading):
    return process(r)


def process(r):
    with lock:
        return _process(r)


def _process(r):
    if isinstance(r, dict):  # message from Kafka / demo feeder
        r = Reading(**r)
    ts = r.ts or datetime.now(IST)
    if ts.tzinfo:
        ts = ts.astimezone(IST)  # naive timestamps are treated as local time
    rec = {"node_id": r.node_id, "ts": ts.isoformat(), "ph": r.ph,
           "turbidity": r.turbidity, "dissolved_oxygen": r.dissolved_oxygen}
    store.add_reading(rec)
    st = store.state.setdefault(r.node_id, {"ema": None, "level": "WARMING_UP", "active_rules": set()})
    hist = list(store.readings[r.node_id])

    risk, level = None, "WARMING_UP"
    if bundle and len(hist) >= W:
        win = [[h["ph"], h["turbidity"], h["dissolved_oxygen"]] for h in hist[-W:]]
        p = float(bundle["model"].predict_proba([window_features(win, ts.hour + ts.minute / 60)])[0, 1])
        st["ema"] = p if st["ema"] is None else EMA_ALPHA * p + (1 - EMA_ALPHA) * st["ema"]
        risk, level = round(st["ema"], 3), level_of(st["ema"])

    # ML alert: only when risk level escalates
    if ORDER[level] >= ORDER["MEDIUM"] and ORDER[level] > ORDER[st["level"]]:
        emit({"ts": rec["ts"], "node_id": r.node_id, "type": "BLOOM_RISK",
                         "severity": "critical" if level == "HIGH" else "warning",
                         "message": f"Algal-bloom risk {level} ({risk:.0%}) - early-warning signature detected"})
    st["level"] = level

    # Threshold alerts: fire once when a condition starts, re-arm when it clears
    for name, (test, sev, msg) in RULES.items():
        if test(rec) and name not in st["active_rules"]:
            st["active_rules"].add(name)
            emit({"ts": rec["ts"], "node_id": r.node_id, "type": name,
                             "severity": sev, "message": msg.format(**rec)})
        elif not test(rec):
            st["active_rules"].discard(name)

    rec["risk"], rec["level"] = risk, level  # stored too, so the dashboard can chart risk history
    return dict(rec)


@app.get("/api/nodes")
def nodes():
    out = []
    for nid, dq in store.readings.items():
        st = store.state[nid]
        out.append({"node_id": nid, "latest": dq[-1], "level": st["level"],
                    "risk": None if st["ema"] is None else round(st["ema"], 3), "count": len(dq)})
    return sorted(out, key=lambda x: x["node_id"])


@app.get("/api/readings/{node_id}")
def history(node_id: str, limit: int = 150):
    return list(store.readings[node_id])[-limit:]


@app.get("/api/alerts")
def alerts(limit: int = 50):
    return list(store.alerts)[:limit]


@app.get("/api/export/readings.csv")
def export_csv(node_id: str | None = None):
    """CSV export for existing water-management / GIS / spreadsheet tools."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["node_id", "ts", "ph", "turbidity_ntu", "dissolved_oxygen_mgl", "bloom_risk"])
    for nid, dq in store.readings.items():
        if node_id and nid != node_id:
            continue
        for x in dq:
            w.writerow([x["node_id"], x["ts"], x["ph"], x["turbidity"], x["dissolved_oxygen"], x.get("risk")])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=canal_readings.csv"})


@app.delete("/api/reset")
def reset():
    reset_all()
    return {"ok": True}


@app.get("/api/config")
def config():
    return {"demo_mode": settings.demo_mode, "model_loaded": bundle is not None}


@app.get("/api/health")
def health():
    return {"status": "ok", "model_loaded": bundle is not None,
            "model_auc": bundle["auc"] if bundle else None, "mongo": store.mongo is not None,
            "demo_mode": settings.demo_mode}


app.mount("/static", StaticFiles(directory=ROOT.parent / "dashboard"), name="static")  # bundled React + compiled app


@app.get("/")
def index():
    return FileResponse(ROOT.parent / "dashboard" / "index.html")
