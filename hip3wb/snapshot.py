"""Own snapshots of mark, oracle and open interest. The API keeps no history of these, so the refresh job
takes one every hour from Friday to Monday and the build reads them back to measure the true
mark-minus-oracle premium, the oracle's jump at the resume, and the change in open interest."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

from . import api, config


def take(universe: list[dict]) -> dict:
    now = int(time.time() * 1000)
    snap = {"t": now, "m": {}}
    for dex in sorted({m["dex"] for m in universe}):
        uni, ctx = api.info({"type": "metaAndAssetCtxs", "dex": dex})
        uni = uni["universe"] if isinstance(uni, dict) else uni
        want = {m["coin"] for m in universe if m["dex"] == dex}
        for u, c in zip(uni, ctx):
            if u["name"] in want:
                snap["m"][u["name"]] = [float(c["markPx"]), float(c["oraclePx"]), float(c["openInterest"])]
    return snap


def save(snap: dict) -> str:
    config.SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    name = datetime.fromtimestamp(snap["t"] / 1000, timezone.utc).strftime("%Y-%m-%dT%H%M") + ".json"
    (config.SNAPSHOTS / name).write_text(json.dumps(snap, separators=(",", ":")))
    return name


def load_all() -> list[dict]:
    out = []
    if config.SNAPSHOTS.exists():
        for p in sorted(config.SNAPSHOTS.glob("*.json")):
            out.append(json.loads(p.read_text()))
    return out


def nearest(snaps: list[dict], ms: int, before: int, after: int):
    """Snapshot closest to ms within [ms-before, ms+after], else None."""
    best = None
    for s in snaps:
        d = s["t"] - ms
        if -before <= d <= after and (best is None or abs(d) < abs(best["t"] - ms)):
            best = s
    return best


def weekend_fields(coin: str, snaps: list[dict], stop: int, resume: int, monday_ms: int) -> dict:
    """True oracle-based measures for one market-weekend, when snapshots bracket it."""
    f: dict = {}
    HOUR = 3_600_000
    s_stop = nearest(snaps, stop, 90 * 60_000, 90 * 60_000)
    s_before = nearest(snaps, resume, 100 * 60_000, 0)            # last reading inside the window
    s_after = nearest(snaps, resume, 0, 100 * 60_000)             # first reading after the resume
    s_mon = nearest(snaps, monday_ms, 90 * 60_000, 90 * 60_000)
    ins = [s for s in snaps if stop < s["t"] <= resume and coin in s["m"]]
    if s_stop and coin in s_stop["m"]:
        f["oi_stop_contracts"] = s_stop["m"][coin][2]
        f["oracle_stop"] = s_stop["m"][coin][1]
    if ins:
        prem = [(s["m"][coin][0] / s["m"][coin][1] - 1) * 100 for s in ins]
        f["snap_prem_max_pct"], f["snap_prem_min_pct"] = max(prem), min(prem)
        f["snap_readings"] = len(ins)
    if s_before and s_after and coin in s_before["m"] and coin in s_after["m"]:
        f["oracle_gap_pct"] = (s_after["m"][coin][1] / s_before["m"][coin][0] - 1) * 100
    if s_mon and s_stop and coin in s_mon["m"] and coin in s_stop["m"] and s_stop["m"][coin][2] > 0:
        f["oi_change_pct"] = (s_mon["m"][coin][2] / s_stop["m"][coin][2] - 1) * 100
        f["oi_source"] = "own snapshots (Friday stop to Monday 10:00 ET)"
    return f
