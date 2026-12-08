"""Find HIP-3 stock perpetuals: every builder dex, category 'stocks', US-listed underlying."""
from __future__ import annotations

import json
import re
from . import api, config

US_LISTING = re.compile(r"\((?:Nasdaq|NASDAQ|NYSE(?: Arca| American)?|Cboe|CBOE|AMEX)[^)]*:")


def discover() -> dict:
    dexs = [d for d in api.info({"type": "perpDexs"}) if d]
    cats = dict(api.info({"type": "perpCategories"}))
    rows = {}
    for d in dexs:
        name = d["name"]
        uni, ctx = api.info({"type": "metaAndAssetCtxs", "dex": name})
        uni = uni["universe"] if isinstance(uni, dict) else uni
        for u, c in zip(uni, ctx):
            coin = u["name"]
            mark, oracle = float(c["markPx"]), float(c["oraclePx"])
            rows[coin] = {
                "coin": coin, "dex": name, "ticker": coin.split(":", 1)[1], "category": cats.get(coin),
                "delisted": bool(u.get("isDelisted", False)), "max_leverage": u.get("maxLeverage"),
                "oi_usd": float(c["openInterest"]) * mark, "mark": mark, "oracle": oracle,
            }
    return {"dexs": [d["name"] for d in dexs], "markets": rows}


# Blank-description markets on the io dex that are plainly US-listed shares (checked by hand on
# 8 Dec 2026): io:ANTH tracks the same company as xyz:ANT; IONQ and GPRO are US-listed tickers.
US_OVERRIDES = {"io:ANTH", "io:IONQ", "io:GPRO"}


def classify(found: dict, old: dict | None = None) -> dict:
    """Add annotation + a us_listed flag. Annotations are cached because they rarely change."""
    old = old or {}
    old_m = old.get("markets", {})
    ann_cache = {k: v.get("annotation") for k, v in old_m.items() if "annotation" in v}
    markets = found["markets"]
    for coin, m in markets.items():
        if m["category"] not in config.STOCK_CATEGORIES:
            m["stock"] = False
            continue
        m["stock"] = True
        if coin in ann_cache and ann_cache[coin] is not None:
            m["annotation"] = ann_cache[coin]
        else:
            a = api.info({"type": "perpAnnotation", "coin": coin})
            m["annotation"] = (a or {}).get("description") or ""
    # US listing: from the description, or (for a dex whose description is blank) from the
    # same ticker being US-listed on another dex.
    us_tickers = {m["ticker"] for m in markets.values() if m.get("stock") and US_LISTING.search(m.get("annotation", ""))}
    for coin, m in markets.items():
        if not m.get("stock"):
            m["us_listed"] = False
            continue
        ann = m.get("annotation", "")
        if ann:
            m["us_listed"] = bool(US_LISTING.search(ann))
        else:
            m["us_listed"] = m["ticker"] in us_tickers or coin in US_OVERRIDES
    return found


def stock_candidates(found: dict) -> list[dict]:
    return [m for m in found["markets"].values() if m.get("stock") and m.get("us_listed")]


def save(found: dict) -> None:
    config.DATA.mkdir(exist_ok=True)
    (config.DATA / "markets.json").write_text(json.dumps(found, indent=1, sort_keys=True))
