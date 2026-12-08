# Design

Written before any code, data or page. The README, the site and the diagrams follow it.

## Idea

The site is a one-page technical report about one question: when a US stock
perpetual trades through a weekend with no stock market behind it, how far does
its price wander, and how big is the gap when the stock price comes back?
It reads like a NASA technical memo or a Tufte page. Quiet, printed on paper.
Every number sits in a table or on a plain chart with its unit beside it. The
first screen is the latest weekend's table, because that is what a visitor came
for.

Left out on purpose: kicker lines above the title, taglines, card grids, stat
tiles, emoji, icons, gradients, glows, shadows, rounded pills, animated counters,
a dark neon "trading terminal" look.

## Hero

The title only: `hip3-weekend-board`, set in the serif. No kicker, no subtitle,
no buttons. A one-line nav (Latest, History, Tests, Herd, Method, Data) sits on a hairline below it.
The plain-English summary and the paper / untested notice come straight after
the hero, as the first paragraph of the page, not inside it.

## Colour

One accent, the same burnt orange as the author's other projects.

| Token | Light | Dark | Use |
|---|---|---|---|
| `paper` | `#F3EEE4` | `#14120F` | page background |
| `paper-2` | `#EAE3D5` | `#1D1A15` | table header band, code spans |
| `ink` | `#1A1712` | `#F3EEE4` | text, chart lines, bars |
| `muted` | `#6B6358` | `#A59C8E` | captions, axis labels, secondary text |
| `rule` | `#1A1712` at 18% | `#F3EEE4` at 22% | hairlines, gridlines |
| `accent` | `#C45C26` | `#E0845A` | the one thing a chart is about, links on hover, section numbers |

Rules: the accent marks at most one series or one number per figure. Positive
and negative gaps are not red and green; sign is in the text (`+1.2%`, `-3.3%`)
and in the direction of the bar. Ink on paper contrast is about 15:1; muted on
paper is above 4.5:1 in both modes. The dark mode follows `prefers-color-scheme`
and is the same layout in other tokens. No other colours. No gradients.

## Type

Two families, vendored as woff2 under `site/fonts/` (SIL Open Font License).
Neither is Inter, Roboto or Space Grotesk.

| Role | Family | Size |
|---|---|---|
| Title | Source Serif 4, 600 | clamp 40-88 px, line height 1 |
| Section heading | Source Serif 4, 600 | clamp 26-40 px |
| Sub-heading, figure titles | Source Serif 4, 600 | 20 px |
| Body | IBM Plex Sans 400 | 16 px, 1.6 |
| Tables, axes, captions | IBM Plex Sans 400/500, tabular figures | 13 px |
| Code spans, market names | IBM Plex Sans 500 | 13 px (no third family) |

Fixed type scale in px: 13 / 16 / 20 / 32 / 64. Section numbers are IBM Plex
Sans 600 in the accent at 13 px.

## Space and layout

Fixed spacing scale in px: `8 / 16 / 24 / 32 / 64`. One text column, 720 px
wide, with a wider 1080 px band for tables and charts (Tufte's margin idea
without margin notes, which fail on phones). Tables are full width of the band
with a hairline above and below the header and no vertical rules. Charts are
inline SVG, drawn by the page script from the JSON files, with direct labels on
lines instead of legends.

On phones the band collapses to the viewport width. Wide tables scroll inside
their own wrapper, never the page. The first column stays visible.

## Charts

- Small multiples beat one busy chart: one tiny range strip per market.
- Every axis has a unit. Percent axes say `% of Friday oracle`.
- Zero line is drawn in ink. Gridlines are `rule`.
- Uncertainty is drawn, not hidden: the out-of-sample figure shows each
  forecast's error band, and the test table gives a 95% interval beside every
  headline number.
- A null result is shown with the same weight as a positive one.

## Diagrams

Follow the diagram-design rules: editorial SVG, right-angle connectors only,
at most 9 nodes and 12 arrows, labels on opaque masks with a gap from their
stroke, one or two accent nodes. The pipeline diagram has 8 nodes. Fonts are the
two above. The SVG is outlined text in the README (GitHub blocks web fonts in
`<img>`), live text on the site.

## README

One banner, light and dark files chosen with `<picture>`, containing only the
project name. Three to five badges: live site, licence, data source, status
("paper / untested"), refresh. Then plain headings and tables. No emoji.

## Words

Plain English. Define a term the first time it appears. State the unit. Say
"not tested" and "not financial advice" where a result could be read as a
trading rule. Report null results as nulls. Never write "alpha", "edge" or
"signal" about a result that did not beat its baseline.
