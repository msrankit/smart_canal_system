# Smart Canal Water Quality Monitoring System

Early detection of algal blooms in irrigation canals (IoT sensors -> Kafka -> Python/ML -> React dashboard + alerts).

```
Pi sensor node ──HTTP or Kafka──> FastAPI backend ──> ML bloom-risk model ──> alerts ──> webhook / dashboard
 (pH·turbidity·DO)                      │                                                   (existing systems)
                                  MongoDB (optional)  ────────────> React dashboard  +  CSV export
```

## Quick start (demo, no hardware)
```bash
cp .env.example .env                        # settings; DEMO_MODE=true feeds simulated nodes automatically
pip install -r requirements.txt
python run.py                               # trains the model on first run, then http://localhost:8000
```
Within ~15 s the dashboard shows `canal-km-12` go LOW -> MEDIUM -> HIGH with alerts, while the other two nodes
(rain turbidity spikes only) stay LOW. No separate simulator process is needed in demo mode.

Dev: `pip install -r requirements-dev.txt && python -m pytest -q tests` (6 tests), `python -m backend.ml.evaluate`.
Manual simulator against any running server: `python -m simulator.run_nodes --url http://host:8000`.

## Deploy for free
See **docs/DEPLOY.md**: Render Blueprint (`render.yaml`), Docker/Railway, GitHub Pages fallback (`docs/index.html`), and the
full environment-variable table (`.env.example`).

## Full stack (Kafka + MongoDB)
```bash
docker compose up --build                       # backend + Kafka + MongoDB
docker compose --profile demo up --build        # same + simulator publishing to Kafka
```
Or without Docker: set `KAFKA_BOOTSTRAP=host:29092` (consumer starts automatically), `MONGO_URI=mongodb://...`.
Other settings: `API_KEY` (protects HTTP ingestion), `ALERT_WEBHOOK_URL` (POSTs every alert as JSON to an external system).

## Features
- Sensor nodes: `sensor_node/pi_node.py` (ADS1115, median filtering, offline buffering, Kafka or HTTP) + `calibrate.py`
- Ingestion: HTTP `POST /api/readings` or Kafka topic `canal.readings`, same processing code
- ML: gradient boosting on 6 h windows (level, mean, std, slope, range of each parameter + time of day) predicting "bloom within 6 h", with smoothing
- Alerts: ML bloom-risk escalation + thresholds (DO < 5 mg/L, pH > 8.8, turbidity > 60 NTU), pushed to a webhook
- Dashboard: node cards, live pH / turbidity / DO / risk charts, alert feed, CSV download
- Integration: `GET /api/export/readings.csv`, alert webhook, `GET /api/nodes|readings|alerts|health`
- Docs: `docs/DEPLOY.md` (free hosting, env vars), `docs/HARDWARE.md` (BOM, wiring, service), `docs/PILOT_RUNBOOK.md`, `docs/evaluation.md`

## Status vs. project plan (slide 8)
| Plan item | Status |
|---|---|
| Requirements, literature, sensor selection | Done (deck, `docs/HARDWARE.md`) |
| Pi + sensor integration, calibration | **Code written, untested on hardware** - needs your bench test |
| Python pipeline, Kafka, MongoDB | Done and tested for HTTP/in-memory; Kafka + MongoDB code written, **not run against live brokers** |
| ML bloom-risk model | Done on **simulated** data (see below) |
| React dashboard + alerts | Done |
| Integration testing | Done (6 automated tests) |
| Field pilot on a canal | **You must do this** - follow `docs/PILOT_RUNBOOK.md` |
| Real-data retraining, evaluation, final report/demo | Needs pilot data; scripts and runbook are ready |

## Read this before presenting results
- Model accuracy numbers (held-out AUC ~1.0; 40/40 simulated blooms warned a median 6.2 h early, 0 false alarms in 250 node-days) come from **synthetic data that the model was also trained on the generator of**. They show the pipeline works, **not** that it will work on a real canal. Say so in your report and replace them with pilot results.
- Alert thresholds are reasonable defaults; confirm with your mentor / local irrigation standards.
- The dashboard bundles React 18 (`dashboard/vendor`) and a precompiled `dashboard/app.js`, so it works offline; edit `dashboard/src/app.jsx` and run `dashboard/build.sh` to rebuild.
- The trained model file is not shipped; it is trained automatically at build/first start (`AUTO_TRAIN`).

## Layout
`simulator/` · `sensor_node/` · `backend/` (API, store, Kafka, notify, `ml/`) · `dashboard/index.html` · `docs/` · `tests/` · `Dockerfile`, `docker-compose.yml`
