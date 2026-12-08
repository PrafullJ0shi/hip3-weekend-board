"""Rewrite the results block of README.md from site/data/*.json, so the README never carries a typed number.

Usage: python scripts/readme_results.py   (edits README.md between the two marker comments)
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "site" / "data"
A = json.loads((D / "analysis.json").read_text())
V = json.loads((D / "verify.json").read_text())
W = json.loads((D / "weekends.json").read_text())
M = json.loads((D / "meta.json").read_text())


def ci(t, d=3):
    return f"{t[0]:+.{d}f} [{t[1]:+.{d}f}, {t[2]:+.{d}f}]"


def verdict(t):
    return "inside zero: no improvement shown" if t[1] <= 0 <= t[2] else ("better than baseline" if t[1] > 0 else "worse than baseline")


def dl(w):
    from datetime import date, timedelta
    d = date.fromisoformat(w) + timedelta(days=1)
    e = d + timedelta(days=1)
    return f"{d.day}-{e.day} {e.strftime('%b')}" if d.month == e.month else f"{d.day} {d.strftime('%b')}-{e.day} {e.strftime('%b')}"


sd, sp, sz, hd = A["signed_drift"], A["signed_premium"], A["size_range"], A["herd"]
ok = [w for w in W if not w["holiday"]]
last = ok[-1]
med_gap = sorted(w["median_abs_gap"] for w in ok)[len(ok) // 2]
med_rng = sorted(w["median_range"] for w in ok)[len(ok) // 2]
L = []
L.append(f"Data to {M['latest_weekend']} (Friday of the latest weekend), built {M['built_utc']}. {A['universe_rows']} market-weekends, {A['weekends']} weekends, {A['markets']} markets. All percentages are percentage points of price; intervals are 95%, resampling whole weekends.\n")
L.append("| Question | Result | Reading |")
L.append("| :--- | :--- | :--- |")
L.append(f"| How big are weekend gaps? | median of weekly median absolute gap {med_gap:.2f}%; median weekend range {med_rng:.2f}%; latest weekend ({dl(last['weekend'])}) gap {last['median_abs_gap']:.2f}%, widest range {last['widest_range']['pct']:.2f}% ({last['widest_range']['coin']}) | descriptive |")
L.append(f"| Does weekend drift predict the signed gap? (error cut vs gap = 0, {sd['n_rows']} rows, {sd['n_weekends']} weekends) | {ci(sd['gain_vs_zero'])}; sign hit rate {sd['hit_rate'][0]*100:.1f}% [{sd['hit_rate'][1]*100:.1f}, {sd['hit_rate'][2]*100:.1f}]; Spearman {ci(sd['spearman'])} | {verdict(sd['gain_vs_zero'])} |")
L.append(f"| Does the premium predict it? (vs gap = 0, {sp['n_rows']} rows) | {ci(sp['gain_vs_zero'])}; Spearman {ci(sp['spearman'])} | {verdict(sp['gain_vs_zero'])} |")
L.append(f"| Does a wide range predict a big gap? (vs pooled average size, {sz['n_rows']} rows) | {ci(sz['gain_vs_pooled'])}; vs the market's own history {ci(sz['gain_vs_own'])}; Spearman {ci(sz['spearman'])} | vs pooled: {verdict(sz['gain_vs_pooled'])}; vs own history: {verdict(sz['gain_vs_own'])} |")
if hd.get("n_rows"):
    L.append(f"| Does the herd add anything? (drift + herd flow vs drift alone, {hd['n_rows']} rows, {hd['n_weekends']} weekends) | {ci(hd['gain_herd_over_base'])}; herd sign hit rate {hd['herd_hit_rate'][0]*100:.1f}% [{hd['herd_hit_rate'][1]*100:.1f}, {hd['herd_hit_rate'][2]*100:.1f}]; Spearman {ci(hd['herd_spearman'])} | {verdict(hd['gain_herd_over_base'])} |")
else:
    L.append("| Does the herd add anything? | not enough weekends with herd readings | not scored |")
block = "\n".join(L)
p = ROOT / "README.md"
s = p.read_text()
s = re.sub(r"(<!-- results:start -->).*?(<!-- results:end -->)", lambda m: m.group(1) + "\n" + block + "\n" + m.group(2), s, flags=re.S)
p.write_text(s)
print(block)
