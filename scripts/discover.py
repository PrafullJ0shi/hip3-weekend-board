import json, re, sys
sys.path.insert(0, '.')
from hip3wb import api
dexs = [d for d in api.info({"type": "perpDexs"}, 20) if d]
cats = dict(api.info({"type": "perpCategories"}, 20))
out = {}
for d in dexs:
    name = d["name"]
    meta = api.info({"type": "metaAndAssetCtxs", "dex": name}, 20)
    uni, ctx = meta[0]["universe"], meta[1]
    for u, c in zip(uni, ctx):
        out[u["name"]] = {"dex": name, "category": cats.get(u["name"]), "delisted": u.get("isDelisted", False),
                          "oi_usd": float(c["openInterest"]) * float(c["markPx"]), "mark": float(c["markPx"]), "oracle": float(c["oraclePx"]),
                          "onlyIsolated": u.get("onlyIsolated"), "growth": u.get("growthMode")}
json.dump(out, open('/tmp/discover.json', 'w'))
from collections import Counter
print(Counter((v['dex'], v['category']) for v in out.values()))
