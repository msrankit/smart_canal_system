"""Evaluate the deployed pipeline on NEW simulated scenarios.   python -m backend.ml.evaluate
Uses the same smoothing / MEDIUM threshold as the API. Writes docs/evaluation.md."""
from pathlib import Path

import joblib
import numpy as np

from simulator.sim_core import STEP_MIN, generate
from .features import W, window_features

EMA, T_MED = 0.4, 0.35


def flags(d, model):
    data = np.column_stack([d["ph"], d["turbidity"], d["do"]])
    X = np.array([window_features(data[i - W + 1:i + 1], d["hour"][i]) for i in range(W - 1, len(data))])
    p = model.predict_proba(X)[:, 1]
    ema, out = None, []
    for v in p:
        ema = v if ema is None else EMA * v + (1 - EMA) * ema
        out.append(ema >= T_MED)
    return np.array([False] * (W - 1) + out)


def main(n_bloom=40, n_quiet=40):
    model = joblib.load(Path(__file__).with_name("model.joblib"))["model"]
    rng = np.random.default_rng(999)  # differs from the training seed
    leads, missed = [], 0
    for _ in range(n_bloom):
        bloom = dict(start=int(rng.integers(150, 450)), ramp=int(rng.integers(100, 300)),
                     hold=int(rng.integers(60, 200)), decay=int(rng.integers(100, 250)))
        d = generate(900, bloom, start_hour=float(rng.uniform(0, 24)), seed=int(rng.integers(2**31)))
        f = flags(d, model)
        vis = int((d["bloom"] >= 0.5).argmax())
        hit = np.where(f[:vis + 1])[0]
        if len(hit):
            leads.append((vis - hit[0]) * STEP_MIN / 60)
        else:
            missed += 1
    fa = 0
    for _ in range(n_quiet):
        d = generate(900, None, start_hour=float(rng.uniform(0, 24)), seed=int(rng.integers(2**31)))
        fa += int(flags(d, model).sum())
    days = n_quiet * 900 * STEP_MIN / 60 / 24
    out = (f"# Model evaluation (simulated scenarios, unseen seeds)\n\n"
           f"- Bloom scenarios: {n_bloom} | warned before bloom established: {n_bloom - missed} "
           f"({(n_bloom - missed) / n_bloom:.0%})\n"
           f"- Lead time before bloom established: median {np.median(leads):.1f} h, "
           f"min {min(leads):.1f} h, max {max(leads):.1f} h\n"
           f"- Healthy scenarios: {n_quiet} ({days:.0f} node-days, includes rain-turbidity spikes) | "
           f"MEDIUM/HIGH steps flagged: {fa}\n\n"
           f"**Caveat:** simulated data only. Real-canal performance must be measured during the field pilot.\n")
    print(out)
    Path("docs").mkdir(exist_ok=True)
    Path("docs/evaluation.md").write_text(out)


if __name__ == "__main__":
    main()
