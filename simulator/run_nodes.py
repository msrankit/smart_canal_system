"""Virtual IoT sensor nodes. Posts readings to the backend like a Raspberry Pi would.

  python -m simulator.run_nodes                      # 3 nodes, one develops a bloom
  python -m simulator.run_nodes --interval 0.1       # faster demo
"""
import argparse
import time
from datetime import datetime, timedelta

import requests

from .sim_core import STEP_MIN, generate

NODES = {
    "canal-km-04": None,  # healthy
    "canal-km-12": dict(start=70, ramp=150, hold=150, decay=100),  # bloom develops
    "canal-km-21": None,  # healthy (gets rain spikes -> should NOT alert on risk)
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--interval", type=float, default=0.3, help="seconds between readings")
    ap.add_argument("--steps", type=int, default=700)
    ap.add_argument("--kafka", default=None, help="bootstrap server, e.g. localhost:29092 (default: HTTP)")
    ap.add_argument("--api-key", default=None)
    a = ap.parse_args()

    data = {n: generate(a.steps, bloom, start_hour=6.0, seed=i + 11)
            for i, (n, bloom) in enumerate(NODES.items())}
    t0 = datetime(2026, 6, 1, 6, 0)
    producer = None
    if a.kafka:
        import json
        from kafka import KafkaProducer
        producer = KafkaProducer(bootstrap_servers=a.kafka, value_serializer=lambda v: json.dumps(v).encode())
    print(f"Streaming {len(NODES)} nodes to {a.url} ... Ctrl+C to stop")
    for i in range(a.steps):
        ts = (t0 + timedelta(minutes=STEP_MIN * i)).isoformat()
        for node, d in data.items():
            body = {"node_id": node, "ts": ts, "ph": float(d["ph"][i]),
                    "turbidity": float(d["turbidity"][i]), "dissolved_oxygen": float(d["do"][i])}
            try:
                if producer:
                    producer.send("canal.readings", body)
                else:
                    h = {"X-API-Key": a.api_key} if a.api_key else {}
                    requests.post(f"{a.url}/api/readings", json=body, headers=h, timeout=3).raise_for_status()
            except requests.RequestException as e:
                print("post failed:", e)
        time.sleep(a.interval)
    if producer:
        producer.flush()
    print("done")


if __name__ == "__main__":
    main()
