"""Demo mode: simulated canal nodes feed the backend directly (no separate simulator process).
Enable with DEMO_MODE=true. NOT for production with real sensors (the loop resets stored data)."""
import threading
from datetime import datetime, timedelta

from simulator.run_nodes import NODES
from simulator.sim_core import STEP_MIN, generate
from .ml.features import W

STEPS = 700


def run_cycle(process, reset, interval, stop, steps=STEPS):
    """One pass of the scenario. The first W steps are fed instantly so risk scores appear straight away."""
    reset()
    t0 = datetime.now().replace(hour=6, minute=0, second=0, microsecond=0)  # sim day starts 06:00 (matches generator)
    data = {n: generate(steps, bloom, start_hour=6.0, seed=i + 11) for i, (n, bloom) in enumerate(NODES.items())}
    for i in range(steps):
        if stop.is_set():
            return
        ts = (t0 + timedelta(minutes=STEP_MIN * i)).isoformat()
        for node, d in data.items():
            process({"node_id": node, "ts": ts, "ph": float(d["ph"][i]),
                     "turbidity": float(d["turbidity"][i]), "dissolved_oxygen": float(d["do"][i])})
        if i >= W:
            stop.wait(interval)


def run_forever(process, reset, interval, stop, model_ready, pause=20):
    model_ready.wait(timeout=600)  # model may still be training on first boot
    while not stop.is_set():
        run_cycle(process, reset, interval, stop)
        stop.wait(pause)  # leave the finished bloom on screen for a moment, then replay
