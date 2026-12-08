"""Small statistics helpers: expanding-window out-of-sample forecasts and block bootstrap.

numpy only. No random state outside the seed in config.
"""
from __future__ import annotations

import numpy as np

from . import config


def winsor(train: np.ndarray, arr: np.ndarray, lo: float = 1, hi: float = 99) -> np.ndarray:
    a, b = np.percentile(train, [lo, hi])
    return np.clip(arr, a, b)


def ols(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """y = a + b x by least squares. Returns (a, b); b = 0 when x has no spread."""
    X = np.column_stack([np.ones(len(x)), x])
    if np.ptp(x) < 1e-12:
        return float(np.mean(y)), 0.0
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    return float(coef[0]), float(coef[1])


def ols_multi(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    Xc = np.column_stack([np.ones(len(X)), X])
    coef, *_ = np.linalg.lstsq(Xc, y, rcond=None)
    return coef


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 3:
        return float("nan")
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def block_bootstrap(blocks: list[np.ndarray], stat, n: int = config.BOOTSTRAP_N, seed: int = config.BOOTSTRAP_SEED,
                    level: float = config.CI_LEVEL) -> tuple[float, float, float]:
    """Resample whole blocks (weekends) with replacement. `blocks` is a list of 2-D arrays (rows x cols).
    stat(rows) -> float on the pooled rows. Returns (point, lo, hi)."""
    rng = np.random.default_rng(seed)
    point = stat(np.vstack(blocks))
    k = len(blocks)
    vals = np.empty(n)
    for i in range(n):
        idx = rng.integers(0, k, k)
        vals[i] = stat(np.vstack([blocks[j] for j in idx]))
    a = (1 - level) / 2
    lo, hi = np.nanpercentile(vals, [100 * a, 100 * (1 - a)])
    return float(point), float(lo), float(hi)


def expanding_oos(rows: list[dict], weekends: list[str], fit_predict, min_train: int = config.TRAIN_MIN_WEEKENDS) -> list[dict]:
    """For each weekend after the first `min_train`, fit on strictly earlier weekends and predict that weekend.
    fit_predict(train_rows, test_rows) -> dict of {name: np.ndarray of predictions}. Returns test rows with
    predictions attached under row['pred'][name]."""
    out = []
    by_w: dict[str, list[dict]] = {}
    for r in rows:
        by_w.setdefault(r["weekend"], []).append(r)
    ws = sorted(by_w)
    for i, w in enumerate(ws):
        if i < min_train:
            continue
        train = [r for v in ws[:i] for r in by_w[v]]
        test = by_w[w]
        if len(train) < 30 or not test:
            continue
        preds = fit_predict(train, test)
        for j, r in enumerate(test):
            rr = dict(r)
            rr["pred"] = {k: float(v[j]) for k, v in preds.items()}
            out.append(rr)
    return out
