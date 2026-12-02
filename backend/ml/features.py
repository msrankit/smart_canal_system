import numpy as np

W = 36   # window length (steps) = 6 h at 10-min sampling
H = 36   # prediction horizon (steps): "bloom within next 6 h"
PARAMS = ["ph", "turbidity", "do"]
FEATURE_NAMES = [f"{p}_{s}" for p in PARAMS for s in ("last", "mean", "std", "slope", "range")] + ["hour_sin", "hour_cos"]


def _slope(y):
    x = np.arange(len(y)) - (len(y) - 1) / 2
    return float((x * (y - y.mean())).sum() / (x * x).sum())


def window_features(win, hour):
    """win: (W, 3) array of [pH, turbidity, DO]; hour: local hour of the newest reading."""
    win = np.asarray(win, float)
    f = []
    for j in range(3):
        c = win[:, j]
        f += [c[-1], c.mean(), c.std(), _slope(c), c.max() - c.min()]
    ang = 2 * np.pi * hour / 24
    return np.array(f + [np.sin(ang), np.cos(ang)])
