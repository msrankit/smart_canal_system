"""Synthetic canal water-quality generator (pH, turbidity, dissolved oxygen).

Used for (a) training the ML model before real field data exists and
(b) the virtual sensor nodes in run_nodes.py. One step = 10 minutes.
Bloom signature: pH rises, DO swings high by day / crashes at night,
turbidity climbs. Rain spikes raise turbidity ONLY (a deliberate confounder).
"""
import numpy as np

STEP_MIN = 10


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def bloom_profile(n, start, ramp, hold, decay):
    t = np.arange(n)
    b = np.zeros(n)
    up = (t >= start) & (t < start + ramp)
    b[up] = _smooth((t[up] - start) / ramp)
    h = (t >= start + ramp) & (t < start + ramp + hold)
    b[h] = 1.0
    t0 = start + ramp + hold
    d = (t >= t0) & (t < t0 + decay)
    b[d] = 1 - _smooth((t[d] - t0) / decay)
    return b


def _ar1(rng, n, phi, sigma):
    x = np.zeros(n)
    e = rng.normal(0, sigma, n)
    for i in range(1, n):
        x[i] = phi * x[i - 1] + e[i]
    return x


def generate(n, bloom=None, start_hour=6.0, seed=None):
    """Return dict of arrays: hour, ph, turbidity, do, bloom (0..1 intensity)."""
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    hour = (start_hour + t * STEP_MIN / 60) % 24
    d = np.sin(2 * np.pi * (hour - 9) / 24)  # peaks ~15:00
    b = np.zeros(n) if bloom is None else bloom_profile(n, **bloom)

    ph = 7.6 + 0.15 * d + _ar1(rng, n, 0.98, 0.01) + rng.normal(0, 0.03, n) + b * (1.3 + 0.5 * d)
    do = 8.0 + 0.8 * d + _ar1(rng, n, 0.98, 0.03) + rng.normal(0, 0.12, n) + b * (3.0 * d - 1.0)
    turb = 10 + _ar1(rng, n, 0.95, 0.8) + rng.normal(0, 0.6, n) + 40 * b
    for s in np.where(rng.random(n) < 0.004)[0]:  # rain / runoff spikes
        L = min(12, n - s)
        turb[s:s + L] += rng.uniform(15, 40) * np.exp(-np.arange(L) / 4)
    return {"hour": hour, "ph": ph, "turbidity": np.clip(turb, 0, None),
            "do": np.clip(do, 0, None), "bloom": b}
