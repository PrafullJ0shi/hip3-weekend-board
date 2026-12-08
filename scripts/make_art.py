"""Draw the README banner and the pipeline diagram (light and dark) from DESIGN.md's tokens.

README art is text-as-outlines (GitHub renders <img> SVG without web fonts). The site gets a live-text copy of
the diagram, `site/diagram-pipeline.svg`, that uses the page's CSS variables and fonts.
"""
from __future__ import annotations

from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "site" / "fonts"
TOK = {
    "light": {"paper": "#F3EEE4", "ink": "#1A1712", "muted": "#6B6358", "rule": "#CFC9BF", "accent": "#C45C26", "paper2": "#EAE3D5"},
    "dark": {"paper": "#14120F", "ink": "#F3EEE4", "muted": "#A59C8E", "rule": "#3A362F", "accent": "#E0845A", "paper2": "#1D1A15"},
}
_cache: dict[str, TTFont] = {}


def font(name: str) -> TTFont:
    if name not in _cache:
        _cache[name] = TTFont(str(FONTS / name))
    return _cache[name]


def outline(text: str, fontfile: str, size: float, x: float, y: float, fill: str, anchor: str = "start", tracking: float = 0.0) -> str:
    f = font(fontfile)
    gs, cmap, hmtx = f.getGlyphSet(), f.getBestCmap(), f["hmtx"]
    upm = f["head"].unitsPerEm
    sc = size / upm
    names = [cmap.get(ord(c), ".notdef") for c in text]
    width = sum(hmtx[n][0] for n in names) * sc + tracking * (len(text) - 1)
    if anchor == "middle":
        x -= width / 2
    elif anchor == "end":
        x -= width
    d = []
    cx = x
    for n in names:
        pen = SVGPathPen(gs)
        gs[n].draw(TransformPen(pen, (sc, 0, 0, -sc, cx, y)))
        p = pen.getCommands()
        if p:
            d.append(p)
        cx += hmtx[n][0] * sc + tracking
    return f'<path d="{" ".join(d)}" fill="{fill}"/>'


def text_width(text: str, fontfile: str, size: float, tracking: float = 0.0) -> float:
    f = font(fontfile)
    cmap, hmtx = f.getBestCmap(), f["hmtx"]
    return sum(hmtx[cmap.get(ord(c), ".notdef")][0] for c in text) * size / f["head"].unitsPerEm + tracking * (len(text) - 1)


SERIF = "SourceSerif4-SemiBold.woff2"
SANS = "IBMPlexSans-Regular.woff2"
SANS_M = "IBMPlexSans-Medium.woff2"
SANS_SB = "IBMPlexSans-SemiBold.woff2"


def banner(mode: str) -> str:
    t = TOK[mode]
    W, H = 1280, 240
    name = "hip3-weekend-board"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t">'
            f'<title id="t">{name}</title><rect width="{W}" height="{H}" fill="{t["paper"]}"/>'
            f'{outline(name, SERIF, 96, 64, 144, t["ink"])}'
            f'<rect x="64" y="168" width="64" height="4" fill="{t["accent"]}"/>'
            f'<rect x="64" y="{H-32}" width="{W-128}" height="1" fill="{t["ink"]}" fill-opacity=".22"/></svg>')


# ------------------------------------------------------------------ pipeline diagram
NODES = {  # id: (x, y, w, h, title, sub, kind)
    "api": (40, 40, 200, 72, "Hyperliquid info API", "public, read-only", "ext"),
    "fetch": (360, 40, 200, 72, "Fetch", "candles, funding, snapshots", "node"),
    "cache": (680, 40, 200, 72, "Raw cache", "re-fetchable", "dashed"),
    "herd": (360, 160, 200, 72, "Herd", "cohort fills to flow share", "node"),
    "metrics": (680, 160, 200, 72, "Weekend metrics", "range, drift, premium, gap", "node"),
    "tests": (360, 280, 200, 72, "Tests", "expanding window, bootstrap", "node"),
    "archive": (680, 280, 200, 72, "Weekend archive", "one JSON per weekend, in git", "focal"),
    "page": (40, 280, 200, 72, "Site and CSV", "board, history, results", "node"),
}
# (path points, label, label position (x, y), label anchor)
ARROWS = [
    ([(240, 76), (360, 76)], "READ-ONLY", (300, 76), "mask"),
    ([(560, 76), (680, 76)], None, None, None),
    ([(748, 112), (748, 136), (460, 136), (460, 160)], None, None, None),
    ([(812, 112), (812, 160)], None, None, None),
    ([(812, 232), (812, 280)], "WEEKEND ROWS", (824, 256), "side"),
    ([(460, 232), (460, 280)], None, None, None),
    ([(680, 316), (560, 316)], None, None, None),
    ([(360, 316), (240, 316)], "JSON + CSV", (300, 316), "mask"),
]
W, H = 920, 408


def _path(pts, r=8):
    d = f"M{pts[0][0]} {pts[0][1]}"
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        import math
        l1, l2 = math.hypot(x1 - x0, y1 - y0), math.hypot(x2 - x1, y2 - y1)
        rr = min(r, l1 / 2, l2 / 2)
        ax, ay = x1 - (x1 - x0) / l1 * rr, y1 - (y1 - y0) / l1 * rr
        bx, by = x1 + (x2 - x1) / l2 * rr, y1 + (y2 - y1) / l2 * rr
        d += f" L{ax:.1f} {ay:.1f} Q{x1} {y1} {bx:.1f} {by:.1f}"
    d += f" L{pts[-1][0]} {pts[-1][1]}"
    return d


def diagram(mode: str, live: bool) -> str:
    """live=True: <text> using CSS variables and page fonts (site). live=False: outlined text with fixed colours."""
    t = TOK[mode]
    c = (lambda k: f"var(--{k})") if live else (lambda k: t[k])
    ink, muted, accent, paper, paper2, rule = (c("ink"), c("muted"), c("accent"), c("paper"), c("paper-2" if live else "paper2"), c("rule"))
    o = []
    tt = "hip3-weekend-board pipeline"
    ds = "Read-only fetch from the Hyperliquid info API feeds a raw cache, weekend metrics and a herd reading, which are stored in a weekend archive and scored by the tests that write the site and CSV."
    pre = "pipe-live" if live else f"pipe-{mode}"
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="{pre}-title {pre}-desc">'
             f'<title id="{pre}-title">{tt}</title><desc id="{pre}-desc">{ds}</desc>')
    o.append(f'<defs><marker id="{pre}-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M1 1 L9 5 L1 9 Z" fill="{muted}"/></marker></defs>')
    o.append(f'<rect width="{W}" height="{H}" fill="{paper}"/>')

    def label(s, x, y, size, color, fontfile, anchor="start", weight=400, tracking=0.0, cls=""):
        if live:
            ls = f' letter-spacing="{tracking}"' if tracking else ""
            return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}"{ls}>{s}</text>'
        return outline(s, fontfile, size, x, y, color, anchor, tracking)

    # arrows first (behind boxes)
    for pts, lab, pos, kind in ARROWS:
        o.append(f'<path d="{_path(pts)}" fill="none" stroke="{muted}" stroke-width="1.5" marker-end="url(#{pre}-ah)"/>')
    for pts, lab, pos, kind in ARROWS:
        if not lab:
            continue
        w = text_width(lab, SANS_M, 11, 0.8)
        x, y = pos
        if kind == "mask":
            o.append(f'<rect x="{x - w / 2 - 8:.1f}" y="{y - 10}" width="{w + 16:.1f}" height="20" fill="{paper}"/>')
            o.append(label(lab, x, y + 4, 11, muted, SANS_M, "middle", 500, 0.8))
        else:
            o.append(label(lab, x, y + 4, 11, muted, SANS_M, "start", 500, 0.8))
    for nid, (x, y, w, h, title, sub, kind) in NODES.items():
        fill = paper2 if kind in ("ext",) else paper
        stroke = accent if kind == "focal" else ink
        sw = 2 if kind == "focal" else 1.25
        dash = ' stroke-dasharray="5 4"' if kind == "dashed" else ""
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{paper}"/>')
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{dash}/>')
        o.append(label(title, x + 16, y + 30, 15, ink, SANS_SB, "start", 600))
        o.append(label(sub, x + 16, y + 52, 11, muted, SANS, "start", 400))
    # legend strip
    ly = H - 24
    o.append(f'<rect x="40" y="{ly - 8}" width="16" height="12" rx="2" fill="none" stroke="{accent}" stroke-width="2"/>')
    o.append(label("Kept in git between runs", 64, ly + 3, 11, muted, SANS))
    o.append(f'<rect x="280" y="{ly - 8}" width="16" height="12" rx="2" fill="none" stroke="{ink}" stroke-width="1.25" stroke-dasharray="3 2"/>')
    o.append(label("Re-fetchable, not committed", 304, ly + 3, 11, muted, SANS))
    o.append("</svg>")
    return "".join(o)


if __name__ == "__main__":
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    for m in ("light", "dark"):
        (docs / f"banner-{m}.svg").write_text(banner(m))
        (docs / f"pipeline-{m}.svg").write_text(diagram(m, live=False))
    (ROOT / "site" / "diagram-pipeline.svg").write_text(diagram("light", live=True))
    print("art written")
