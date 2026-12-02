"""Raspberry Pi 4 sensor node: ADS1115 ADC -> pH / turbidity / DO -> Kafka or HTTP.

Wiring (typical analog probe kit): ADS1115 on I2C (SDA/SCL); probe boards on A0=pH, A1=turbidity, A2=DO.
Install on the Pi:  pip install adafruit-circuitpython-ads1x15 requests kafka-python
Run:   NODE_ID=canal-km-04 SERVER=http://<server>:8000 python -m sensor_node.pi_node
  or:  NODE_ID=canal-km-04 KAFKA_BOOTSTRAP=<server>:29092 python -m sensor_node.pi_node
NOTE: written for standard ADS1115 analog probes but NOT tested on real hardware - verify channel
mapping and calibration on the bench first (use --dry-run to print readings without sending).
"""
import argparse
import json
import os
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

CAL_PATH = Path(__file__).with_name("calibration.json")
BUFFER = Path(os.getenv("BUFFER_FILE", "unsent.jsonl"))  # readings kept while the network is down


def load_cal():
    return json.loads(CAL_PATH.read_text())


def open_adc():
    import board
    import busio
    import adafruit_ads1x15.ads1115 as ADS
    from adafruit_ads1x15.analog_in import AnalogIn
    ads = ADS.ADS1115(busio.I2C(board.SCL, board.SDA))
    return [AnalogIn(ads, p) for p in (ADS.P0, ADS.P1, ADS.P2)]


def median_voltage(ch, n=15):
    vals = []
    for _ in range(n):
        vals.append(ch.voltage)
        time.sleep(0.02)
    return statistics.median(vals)  # median rejects probe noise spikes


def convert(v, cal):
    """v = [volts_ph, volts_turbidity, volts_do] -> (pH, NTU, mg/L)."""
    ph = cal["ph"]["slope"] * v[0] + cal["ph"]["intercept"]
    c = cal["turbidity"]["coeffs"]  # quadratic in volts
    turb = max(0.0, c[0] * v[1] ** 2 + c[1] * v[1] + c[2])
    do = max(0.0, cal["do"]["slope"] * v[2] + cal["do"]["intercept"])
    return round(ph, 3), round(turb, 2), round(do, 3)


def send(reading, args):
    if args.kafka:
        from kafka import KafkaProducer
        p = KafkaProducer(bootstrap_servers=args.kafka, value_serializer=lambda x: json.dumps(x).encode())
        p.send("canal.readings", reading).get(timeout=5)
        p.close()
    else:
        import requests
        h = {"X-API-Key": args.api_key} if args.api_key else {}
        requests.post(f"{args.server}/api/readings", json=reading, headers=h, timeout=5).raise_for_status()


def flush_buffer(args):
    if not BUFFER.exists():
        return
    pending = [json.loads(l) for l in BUFFER.read_text().splitlines() if l.strip()]
    left = []
    for r in pending:
        try:
            send(r, args)
        except Exception:
            left.append(r)
    if left:
        BUFFER.write_text("".join(json.dumps(r) + "\n" for r in left))
    else:
        BUFFER.unlink()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--node-id", default=os.getenv("NODE_ID", "canal-node-1"))
    ap.add_argument("--server", default=os.getenv("SERVER", "http://localhost:8000"))
    ap.add_argument("--kafka", default=os.getenv("KAFKA_BOOTSTRAP"))
    ap.add_argument("--api-key", default=os.getenv("API_KEY"))
    ap.add_argument("--interval", type=int, default=600, help="seconds between readings (600 = 10 min)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cal, chans = load_cal(), open_adc()
    while True:
        ph, turb, do = convert([median_voltage(c) for c in chans], cal)
        reading = {"node_id": args.node_id, "ts": datetime.now(timezone.utc).isoformat(),
                   "ph": ph, "turbidity": turb, "dissolved_oxygen": do}
        print(reading)
        if not args.dry_run:
            try:
                flush_buffer(args)
                send(reading, args)
            except Exception as e:
                print("send failed, buffering:", e)
                with BUFFER.open("a") as f:
                    f.write(json.dumps(reading) + "\n")
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
