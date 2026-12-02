"""Train the bloom early-warning model on synthetic data.   python -m backend.ml.train
Replace build_dataset() with real labelled sensor data once the pilot is running."""
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import classification_report, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

from simulator.sim_core import generate
from .features import FEATURE_NAMES, H, W, window_features

OUT = Path(__file__).parent / "model.joblib"


def build_dataset(n_series=120, n=1400, seed=0):
    rng = np.random.default_rng(seed)
    X, y, g = [], [], []
    for s in range(n_series):
        bloom = None
        if rng.random() < 0.7:
            bloom = dict(start=int(rng.integers(150, 900)), ramp=int(rng.integers(100, 300)),
                         hold=int(rng.integers(60, 200)), decay=int(rng.integers(100, 250)))
        d = generate(n, bloom, start_hour=float(rng.uniform(0, 24)), seed=int(rng.integers(2**31)))
        data = np.column_stack([d["ph"], d["turbidity"], d["do"]])
        for i in range(W - 1, n, 3):
            X.append(window_features(data[i - W + 1:i + 1], d["hour"][i]))
            y.append(int(d["bloom"][i:i + H + 1].max() > 0.5))
            g.append(s)
    return np.array(X), np.array(y), np.array(g)


def main():
    X, y, g = build_dataset()
    tr, te = next(GroupShuffleSplit(test_size=0.25, random_state=0).split(X, y, g))
    clf = HistGradientBoostingClassifier(max_depth=4, max_iter=200, learning_rate=0.08, random_state=0)
    clf.fit(X[tr], y[tr])
    p = clf.predict_proba(X[te])[:, 1]
    auc = roc_auc_score(y[te], p)
    print(f"samples={len(y)}  positive rate={y.mean():.2f}  held-out AUC={auc:.3f}")
    print(classification_report(y[te], p > 0.5, target_names=["no bloom soon", "bloom within 6h"]))
    joblib.dump({"model": clf, "features": FEATURE_NAMES, "auc": float(auc)}, OUT)
    print("saved", OUT)


if __name__ == "__main__":
    main()
