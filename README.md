<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/banner-dark.svg">
    <img src="docs/banner-light.svg" alt="hip3-weekend-board" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://prafullj0shi.github.io/hip3-weekend-board/"><img alt="Live site" src="https://img.shields.io/badge/live-site-C45C26?style=for-the-badge&labelColor=1A1712"></a>
  <a href="https://github.com/PrafullJ0shi/hip3-weekend-board/actions/workflows/refresh.yml"><img alt="Refresh workflow" src="https://img.shields.io/badge/refresh-hourly%20Fri%E2%80%93Mon-6B6358?style=for-the-badge&labelColor=1A1712"></a>
  <a href="https://github.com/PrafullJ0shi/hip3-weekend-board/blob/main/METHOD.md"><img alt="Data: Hyperliquid info API, read-only" src="https://img.shields.io/badge/data-HL%20info%20API%20%C2%B7%20read--only-6B6358?style=for-the-badge&labelColor=1A1712"></a>
  <img alt="Status: paper research, untested, not advice" src="https://img.shields.io/badge/status-paper%20%C2%B7%20untested%20%C2%B7%20not%20advice-6B6358?style=for-the-badge&labelColor=1A1712">
  <a href="LICENSE"><img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-6B6358?style=for-the-badge&labelColor=1A1712"></a>
</p>

A stock perpetual on Hyperliquid's HIP-3 exchanges keeps trading all weekend while the share it tracks is shut. This board measures, for every US stock perpetual and every weekend, how far the price wandered, the high-low range, how far the mark sat from the oracle, how open interest changed, how big the gap was when the stock market reopened, and what the top-trader herd did in between. It then tests, out of sample and against a baseline, whether the weekend's drift predicts the reopen gap and whether herd positioning adds anything.

> [!WARNING]
> Paper research, untested, not financial advice. The results describe past weekends. Read-only: the code reads Hyperliquid's public info API and never places, changes or cancels an order.

<p align="center">
  <a href="https://prafullj0shi.github.io/hip3-weekend-board/"><img src="docs/screenshot-desktop.png" alt="The board for the latest weekend: one row per market with range, weekend move, reopen gap and a range strip." width="100%"></a>
</p>

## Results

<!-- results:start -->
Data to 2026-12-04 (Friday of the latest weekend), built 2026-12-08T13:14Z. 1531 market-weekends, 26 weekends, 68 markets. All percentages are percentage points of price; intervals are 95%, resampling whole weekends.

| Question | Result | Reading |
| :--- | :--- | :--- |
| How big are weekend gaps? | median of weekly median absolute gap 1.79%; median weekend range 3.15%; latest weekend (5-6 Dec) gap 3.09%, widest range 15.40% (xyz:KORU) | descriptive |
| Does weekend drift predict the signed gap? (error cut vs gap = 0, 1157 rows, 18 weekends) | -0.048 [-0.198, +0.081]; sign hit rate 42.4% [34.8, 50.6]; Spearman -0.099 [-0.351, +0.167] | inside zero: no improvement shown |
| Does the premium predict it? (vs gap = 0, 1157 rows) | -0.042 [-0.169, +0.078]; Spearman +0.114 [-0.119, +0.318] | inside zero: no improvement shown |
| Does a wide range predict a big gap? (vs pooled average size, 1157 rows) | +0.151 [+0.103, +0.204]; vs the market's own history -0.088 [-0.205, +0.033]; Spearman +0.395 [+0.321, +0.457] | vs pooled: better than baseline; vs own history: inside zero: no improvement shown |
| Does the herd add anything? (drift + herd flow vs drift alone, 79 rows, 5 weekends) | -0.132 [-0.311, +0.094]; herd sign hit rate 65.8% [48.7, 79.5]; Spearman +0.185 [-0.146, +0.430] | inside zero: no improvement shown |
<!-- results:end -->

In plain words: weekend drift and the premium did not predict which way a stock perp reopens, and the error is no smaller than guessing "no gap". A wide weekend range goes with a big gap, but only because some markets are always wilder than others; it adds nothing once a market's own history is the baseline. The herd test has five scored weekends, which is too few to say anything either way. Paper results, untested with money, not financial advice.

The long answer, with the figures, is on the [live site](https://prafullj0shi.github.io/hip3-weekend-board/). Null and negative results are reported in the same table as positive ones. A result counts as a finding only when its whole 95% interval clears zero.

## What it measures

| Column | Definition |
| :--- | :--- |
| Range | highest high minus lowest low while the stock price is off, as a percent of the Friday price |
| Weekend move | price just before the stock price returns, against Friday |
| Premium | mark above (+) or below (-) the oracle at hourly readings (funding-history premium until own snapshots accumulate) |
| Reopen gap | move from the last weekend price to Monday 10:00 New York, 30 minutes after the US open |
| Oracle jump | oracle at the resume against the last weekend mark (Perpys archive, then own snapshots) |
| OI change | open interest from the window's start to Monday (Perpys archive, then own snapshots) |
| Herd flow | net buying of the top-trader cohort as a share of its gross trading in that market that weekend |

Windows (New York time): trade.xyz Friday 20:00 to Sunday 20:05, Paragon Friday 20:00 to Sunday 20:00, Entropy Friday 16:00 to Monday 09:30. Only US-listed stock markets with at least $1M of open interest today are included.

## Method in one picture

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/pipeline-dark.svg">
    <img src="docs/pipeline-light.svg" alt="Pipeline: read-only fetch from the Hyperliquid info API into a raw cache, weekend metrics and herd, a weekend archive kept in git, tests, then the site and CSV." width="100%">
  </picture>
</p>

[METHOD.md](METHOD.md) explains every step in plain English: data source, cleaning, each metric's formula, the test design and the limits.

## Run it

```bash
pip install -r requirements.txt
python -m hip3wb.refresh snapshot   # one reading of mark, oracle and open interest
python -m hip3wb.refresh full       # markets, candles, funding, herd fills, then the build
python -m hip3wb.refresh build      # rebuild site/data from what is on disk
python -m http.server -d site 8000  # open http://localhost:8000
python -m pytest -q tests           # unit tests
```

A full first run backfills all the hourly history the API still holds (about 208 days) and takes 30 to 60 minutes at a polite request rate. `python -m hip3wb.collect` and `python -m hip3wb.herd_collect <start_ms>` do the two download steps on their own.

## Layout

| Path | What |
| :--- | :--- |
| `hip3wb/` | the package: API client, markets, windows, metrics, tests, herd, build, refresh |
| `data/weekends/` | one JSON per weekend, kept forever because the API forgets old hourly candles |
| `data/herd/` | herd readings per weekend |
| `data/snapshots/` | own hourly readings of mark, oracle and open interest |
| `data/cohort.json` | the 508-wallet cohort, copied from [metal-future-forecast](https://github.com/PrafullJ0shi/metal-future-forecast) |
| `site/` | the static site and `site/data/` (JSON and CSV the page reads) |
| `DESIGN.md`, `METHOD.md` | the design rules and the method |

## Credits and licence

Price, funding and fill data: Hyperliquid's public info API. Cross-check and the open-interest and oracle backfill for the weekends of 6 Nov to 4 Dec 2026: [Perpys open data](https://perpys.com/data/), CC BY 4.0. The cohort and weighting come from [herd-of-top-traders](https://github.com/PrafullJ0shi/herd-of-top-traders) and [metal-future-forecast](https://github.com/PrafullJ0shi/metal-future-forecast). Fonts: Source Serif 4 and IBM Plex Sans (SIL Open Font License). Code: MIT, see [LICENSE](LICENSE).
