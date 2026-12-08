import sys
from datetime import date
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from hip3wb import api, metrics, stats, windows  # noqa: E402

HOUR = 3_600_000


def test_api_refuses_non_read_types():
    for t in ("order", "cancel", "approveAgent", "withdraw3"):
        with pytest.raises(ValueError):
            api.info({"type": t})


def test_windows_follow_new_york_dst():
    # 4 Dec 2026 is in winter time (UTC-5), 31 Jul 2026 is in summer time (UTC-4)
    stop, resume = windows.weekend_bounds(date(2026, 12, 4), "xyz")
    assert (resume - stop) == (48 * HOUR + 5 * 60_000)
    s2, r2 = windows.weekend_bounds(date(2026, 7, 31), "xyz")
    assert (r2 - s2) == (48 * HOUR + 5 * 60_000)
    from datetime import datetime, timezone
    assert datetime.fromtimestamp(stop / 1000, timezone.utc).hour == 1      # 20:00 EST
    assert datetime.fromtimestamp(s2 / 1000, timezone.utc).hour == 0        # 20:00 EDT


def test_io_window_runs_to_monday_open():
    stop, resume = windows.weekend_bounds(date(2026, 12, 4), "io")
    from datetime import datetime, timezone
    assert datetime.fromtimestamp(resume / 1000, timezone.utc).strftime("%a %H:%M") == "Mon 14:30"


def _series(start, prices):
    return [[start + i * HOUR, p, p * 1.01, p * 0.99, p, 1.0, 5] for i, p in enumerate(prices)]


def test_weekend_row_gap_and_range():
    friday = date(2026, 12, 4)
    stop, resume = windows.weekend_bounds(friday, "xyz")
    mon = windows.monday_open_ms(friday)
    floor_resume = resume - resume % HOUR
    start = stop - 4 * HOUR
    n = int((mon - start) // HOUR) + 2
    prices = [100.0] * n
    for i in range(n):          # step to 110 at the weekend's end, 121 at Monday 10:00 ET
        t = start + i * HOUR
        prices[i] = 100.0 if t < floor_resume - HOUR else (110.0 if t < mon - HOUR else 121.0)
    s = metrics.Series(_series(start, prices))
    r = metrics.weekend_row("xyz:TEST", "xyz", friday, s, [])
    assert r is not None
    assert r["move_pct"] == pytest.approx(10.0, abs=0.2)
    assert r["gap_pct"] == pytest.approx(10.0, abs=0.2)
    assert r["range_pct"] > 0


def test_oos_uses_only_earlier_weekends():
    rows = []
    for w in range(12):
        for k in range(10):
            rows.append({"weekend": f"2026-01-{w + 1:02d}", "coin": f"c{k}", "x": float(k), "y": 5.0 if w >= 11 else 0.0})

    seen = []

    def fp(train, test):
        seen.append((max(r["weekend"] for r in train), test[0]["weekend"]))
        return {"model": np.zeros(len(test))}

    stats.expanding_oos(rows, [], fp, min_train=8)
    assert seen and all(a < b for a, b in seen)


def test_block_bootstrap_interval_contains_point():
    rng = np.random.default_rng(1)
    blocks = [rng.normal(0, 1, (20, 1)) for _ in range(15)]
    p, lo, hi = stats.block_bootstrap(blocks, lambda a: float(np.mean(a)), n=500)
    assert lo <= p <= hi
