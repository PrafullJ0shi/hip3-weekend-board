"""The three tests. Every choice here is fixed in METHOD.md before the results were read.

Rows are market-weekends. Weekends are the unit of resampling because every market in one weekend reacts to
the same news, so rows within a weekend are not independent.
"""
from __future__ import annotations

import math

import numpy as np

from . import config, stats


def _arr(rows, key):
    return np.array([r[key] for r in rows], dtype=float)


# ---------------------------------------------------------------- A: does weekend drift predict the signed gap?
def test_signed(rows: list[dict], feature: str, min_train: int = config.TRAIN_MIN_WEEKENDS) -> dict:
    """Forecast gap_pct from `feature` with an OLS line fitted on earlier weekends only.
    Baselines: zero (the weekend price is already the best guess) and the training mean."""
    rows = [r for r in rows if r.get(feature) is not None and not math.isnan(r[feature])]

    def fp(train, test):
        x, y = _arr(train, feature), _arr(train, "gap_pct")
        xw, yw = stats.winsor(x, x), stats.winsor(y, y)
        a, b = stats.ols(xw, yw)
        xt = stats.winsor(x, _arr(test, feature))
        n = len(test)
        return {"model": a + b * xt, "zero": np.zeros(n), "mean": np.full(n, float(np.mean(yw))),
                "slope": np.full(n, b)}

    oos = stats.expanding_oos(rows, [], fp, min_train)
    return _score_signed(oos, feature)


def _score_signed(oos: list[dict], feature: str) -> dict:
    if not oos:
        return {"feature": feature, "n_rows": 0}
    ws = sorted({r["weekend"] for r in oos})
    blocks = []
    for w in ws:
        rr = [r for r in oos if r["weekend"] == w]
        y = np.array([r["gap_pct"] for r in rr])
        blocks.append(np.column_stack([y, [r["pred"]["model"] for r in rr], [r["pred"]["zero"] for r in rr],
                                       [r["pred"]["mean"] for r in rr], [r[feature] for r in rr]]))

    def mae(a):
        return float(np.mean(np.abs(a[:, 0] - a[:, 1])))

    def mae0(a):
        return float(np.mean(np.abs(a[:, 0] - a[:, 2])))

    def mae_mean(a):
        return float(np.mean(np.abs(a[:, 0] - a[:, 3])))

    def gain0(a):      # positive = model beats "zero"
        return mae0(a) - mae(a)

    def gain_mean(a):
        return mae_mean(a) - mae(a)

    def hit(a):        # sign of the feature vs sign of the gap, ties dropped
        m = (a[:, 0] != 0) & (a[:, 4] != 0)
        return float(np.mean(np.sign(a[m, 0]) == np.sign(a[m, 4]))) if m.any() else float("nan")

    def rho(a):
        return stats.spearman(a[:, 4], a[:, 0])

    allb = np.vstack(blocks)
    out = {
        "feature": feature, "n_rows": int(len(allb)), "n_weekends": len(ws),
        "first_weekend": ws[0], "last_weekend": ws[-1],
        "mae_model": mae(allb), "mae_zero": mae0(allb), "mae_mean": mae_mean(allb),
        "gain_vs_zero": stats.block_bootstrap(blocks, gain0),
        "gain_vs_mean": stats.block_bootstrap(blocks, gain_mean),
        "hit_rate": stats.block_bootstrap(blocks, hit),
        "spearman": stats.block_bootstrap(blocks, rho),
        "mean_slope": float(np.mean([r["pred"]["slope"] for r in oos])),
    }
    return out


# ---------------------------------------------------------------- B: does the weekend range predict the gap's size?
def test_size(rows: list[dict], feature: str = "range_pct", min_train: int = config.TRAIN_MIN_WEEKENDS) -> dict:
    rows = [dict(r, abs_gap=abs(r["gap_pct"])) for r in rows if r.get(feature) is not None]

    def fp(train, test):
        x, y = _arr(train, feature), _arr(train, "abs_gap")
        xw, yw = stats.winsor(x, x), stats.winsor(y, y)
        a, b = stats.ols(xw, yw)
        pooled = float(np.mean(yw))
        # market's own trailing mean |gap| (needs 3 earlier weekends), else the pooled mean
        hist: dict[str, list[float]] = {}
        for r in train:
            hist.setdefault(r["coin"], []).append(min(r["abs_gap"], float(np.percentile(y, 99))))
        own = np.array([np.mean(hist[r["coin"]]) if len(hist.get(r["coin"], [])) >= 3 else pooled for r in test])
        xt = stats.winsor(x, _arr(test, feature))
        n = len(test)
        return {"model": np.maximum(0.0, a + b * xt), "pooled": np.full(n, pooled), "own": own, "slope": np.full(n, b)}

    oos = stats.expanding_oos(rows, [], fp, min_train)
    if not oos:
        return {"feature": feature, "n_rows": 0}
    ws = sorted({r["weekend"] for r in oos})
    blocks = []
    for w in ws:
        rr = [r for r in oos if r["weekend"] == w]
        blocks.append(np.column_stack([[r["abs_gap"] for r in rr], [r["pred"]["model"] for r in rr],
                                       [r["pred"]["pooled"] for r in rr], [r["pred"]["own"] for r in rr],
                                       [r[feature] for r in rr]]))
    mae = lambda a, j: float(np.mean(np.abs(a[:, 0] - a[:, j])))
    allb = np.vstack(blocks)
    return {
        "feature": feature, "n_rows": int(len(allb)), "n_weekends": len(ws), "first_weekend": ws[0], "last_weekend": ws[-1],
        "mae_model": mae(allb, 1), "mae_pooled": mae(allb, 2), "mae_own": mae(allb, 3),
        "gain_vs_pooled": stats.block_bootstrap(blocks, lambda a: mae(a, 2) - mae(a, 1)),
        "gain_vs_own": stats.block_bootstrap(blocks, lambda a: mae(a, 3) - mae(a, 1)),
        "spearman": stats.block_bootstrap(blocks, lambda a: stats.spearman(a[:, 4], a[:, 0])),
        "mean_slope": float(np.mean([r["pred"]["slope"] for r in oos])),
    }


# ---------------------------------------------------------------- C: does the herd add anything?
def test_herd(rows: list[dict], base_feature: str = "move_pct", herd_feature: str = "herd_flow_share",
              min_train: int = 4) -> dict:
    """On the rows that have a herd reading: does adding the herd's net flow to the drift line cut the error?"""
    rows = [r for r in rows if r.get(herd_feature) is not None and r.get(base_feature) is not None]

    def fp(train, test):
        x1, x2, y = _arr(train, base_feature), _arr(train, herd_feature), _arr(train, "gap_pct")
        w1, w2, wy = stats.winsor(x1, x1), x2, stats.winsor(y, y)
        c0 = stats.ols_multi(w1.reshape(-1, 1), wy)
        c1 = stats.ols_multi(np.column_stack([w1, w2]), wy)
        t1 = stats.winsor(x1, _arr(test, base_feature))
        t2 = _arr(test, herd_feature)
        n = len(test)
        return {"base": c0[0] + c0[1] * t1, "with_herd": c1[0] + c1[1] * t1 + c1[2] * t2, "zero": np.zeros(n),
                "mean": np.full(n, float(np.mean(wy))), "herd_coef": np.full(n, c1[2])}

    oos = stats.expanding_oos(rows, [], fp, min_train)
    if not oos:
        return {"n_rows": 0, "n_all": len(rows)}
    ws = sorted({r["weekend"] for r in oos})
    blocks = []
    for w in ws:
        rr = [r for r in oos if r["weekend"] == w]
        blocks.append(np.column_stack([[r["gap_pct"] for r in rr], [r["pred"]["base"] for r in rr],
                                       [r["pred"]["with_herd"] for r in rr], [r["pred"]["zero"] for r in rr],
                                       [r[herd_feature] for r in rr], [r[base_feature] for r in rr]]))
    mae = lambda a, j: float(np.mean(np.abs(a[:, 0] - a[:, j])))

    def hit(a, k):
        m = (a[:, 0] != 0) & (a[:, k] != 0)
        return float(np.mean(np.sign(a[m, 0]) == np.sign(a[m, k]))) if m.any() else float("nan")

    allb = np.vstack(blocks)
    return {
        "n_rows": int(len(allb)), "n_weekends": len(ws), "n_all": len(rows), "first_weekend": ws[0], "last_weekend": ws[-1],
        "mae_zero": mae(allb, 3), "mae_base": mae(allb, 1), "mae_with_herd": mae(allb, 2),
        "gain_herd_over_base": stats.block_bootstrap(blocks, lambda a: mae(a, 1) - mae(a, 2)),
        "gain_herd_over_zero": stats.block_bootstrap(blocks, lambda a: mae(a, 3) - mae(a, 2)),
        "herd_hit_rate": stats.block_bootstrap(blocks, lambda a: hit(a, 4)),
        "herd_spearman": stats.block_bootstrap(blocks, lambda a: stats.spearman(a[:, 4], a[:, 0])),
        "drift_spearman": stats.block_bootstrap(blocks, lambda a: stats.spearman(a[:, 5], a[:, 0])),
        "mean_herd_coef": float(np.mean([r["pred"]["herd_coef"] for r in oos])),
    }
