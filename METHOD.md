# Method

Plain English, in the order the code runs. Every number on the site and in the README comes out of the steps below. Where a choice was made, the reason is next to it. The test rules in section 8 were written down before the results were read, and `hip3wb/config.py` holds the constants.

> Paper research, untested, not financial advice. Read-only: nothing here places, changes or cancels an order.

## 1. The question

A HIP-3 stock perpetual is a contract on Hyperliquid that tracks one US share. The share trades Monday to Friday; the perpetual trades all the time. Over the weekend the deployer of the exchange stops feeding in the share price, and the exchange prices the contract from its own order book until the feed comes back.

Words used below:

- **Window.** The stretch when the share price is off. On trade.xyz (`xyz`) it runs from Friday 20:00 New York time to Sunday 20:05. On Paragon (`para`) from Friday 20:00 to Sunday 20:00. On Entropy (`io`) from Friday 16:00 to Monday 09:30. The times come from each deployer's published documentation, as summarised by [Perpys](https://perpys.com/markets/weekend/), and are converted to UTC with New York's own daylight-saving rules, so they move by an hour in summer.
- **Mark** is the exchange's price for the contract. **Oracle** is the price the exchange takes as the share's value.
- **Drift** is how far the price moved during the window. **Premium** is how far the mark sat above (positive) or below (negative) the oracle.
- **Reopen gap** is the jump back to the real share price.

Three things are asked: how big were these moves each weekend, does the weekend drift forecast the gap, and does the top-trader herd add anything. The answer to the last two is allowed to be "no".

## 2. Data

Everything comes from the free, public Hyperliquid info API (`POST https://api.hyperliquid.xyz/info`). `hip3wb/api.py` holds an allow-list of read-only request types and refuses anything else, so there is no code path to the exchange endpoint, no signing and no keys.

| Request | Used for |
|---|---|
| `perpDexs`, `perpCategories`, `perpAnnotation` | find every HIP-3 exchange, each market's category (stocks, commodities, ...) and its description (which names the stock's listing venue) |
| `metaAndAssetCtxs` (per exchange) | the current mark, oracle and open interest of every market, and whether it is delisted |
| `candleSnapshot` (1 hour) | the price path: open, high, low, close, volume, trades |
| `fundingHistory` | hourly funding rate and premium, used as the mark-minus-oracle series |
| `clearinghouseState` (dex `xyz`) | which cohort wallets have a HIP-3 account at all |
| `userFillsByTime` | the herd's fills, with each fill's position before it |

Two limits of the API shape everything else. First, it keeps only the **latest 5000 candles per interval**: for hourly candles that is about 208 days, back to 14 May 2026. A request for older hours returns nothing. This project therefore saves each weekend's figures into `data/weekends/` as it computes them, so the archive keeps growing after the API forgets. Second, **the API has no history of the oracle or of open interest.** See section 7.

One outside source is used, named wherever it appears: the [Perpys open data](https://perpys.com/data/) (CC BY 4.0). It is used to check published numbers (section 10) and to fill in the oracle jump and open interest for the five weekends it archived. Each such value is labelled `pp_` in the data files.

## 3. Which markets

1. Category `stocks` (or `stock`) from `perpCategories`.
2. US-listed: the description names a US venue (Nasdaq, NYSE, NYSE Arca, NYSE American, Cboe) in parentheses, for example "(Nasdaq: MSTR)". An American depositary share such as BABA counts, because it trades in New York. Three Entropy markets (`io:ANTH`, `io:IONQ`, `io:GPRO`) have blank descriptions and were marked US-listed by hand on 8 December 2026; a blank description on other exchanges means the market stays out. Foreign listings (SK hynix on KRX, Cambricon on the Shanghai STAR market, ...) are excluded, because their own market is shut at different hours.
3. Not delisted today.
4. On an exchange with a known window: `xyz`, `para`, `io`. Other exchanges' stock markets are delisted or hold under $1M of open interest.
5. **Open interest of at least $1M today**, the same floor Perpys uses. Today's number is used because past open interest is not available. This is a survivorship choice: a market that has since shrunk below the floor, or been delisted, is not in the board, which probably understates the biggest gaps.

The list (68 markets on 8 December 2026) is in `data/markets.json`. A market enters a weekend's figures from the weekend it first has data.

## 4. Cleaning

- **Price at a time.** The price at hour `X` is the close of the latest hourly candle that ended at or before `X` (carried forward over quiet hours). If that candle is more than 3 hours old, the market-weekend is dropped.
- **Enough trading.** At least half of the window's candles must exist. A market that barely traded is not a reading.
- **Holidays.** A weekend whose Friday or following Monday is an NYSE holiday is kept in the data, flagged, and left out of every test, because the share price stays off longer than the documented window. (Affected here: 22 May, 19 June, 3 July, 4 September.)
- **Outliers.** Nothing is deleted. In the forecasting tests the predictor and the target are clipped at the 1st and 99th percentile of the *training* rows before a line is fitted, so one 25% weekend cannot steer the line. Errors are scored on the real, unclipped values.
- **Duplicates.** One row per (weekend, market).

**Checking the windows against the data.** `scripts/check_windows.py` averages volume and absolute hourly return over every market and weekend, by New York clock hour. It shows the documented schedule in the data: trading volume falls to between a sixth and a quarter of an average hour from Friday 20:00 (hour labels are candle start times) and stays there until Sunday afternoon, picks up from Sunday 18:00 and jumps at Sunday 20:00 (2.21 times an average hour, the trade.xyz resume), and spikes again at Monday 09:00 (5.29 times; the 09:30 cash open falls inside that hour) with hourly moves of 1.73% on average, against 0.2% on a quiet Saturday. That is why Monday 10:00 is used as the reopen point: by then the first half hour of cash trading has been priced in.

| Hour (New York) | Volume vs average hour | Mean absolute hourly return, % |
|---|---|---|
| Fri 15:00 | 1.59 | 0.71 |
| Fri 20:00 | 0.28 | 0.22 |
| Sat 12:00 | 0.19 | 0.19 |
| Sun 17:00 | 0.33 | 0.25 |
| Sun 18:00 | 1.09 | 0.46 |
| Sun 20:00 | 2.21 | 0.70 |
| Mon 08:00 | 1.38 | 0.63 |
| Mon 09:00 | 5.29 | 1.73 |
| Mon 10:00 | 3.68 | 1.11 |
| Mon 11:00 | 2.31 | 0.71 |

## 5. The metrics

For one market and one weekend, with `F` the price at the window's start (Friday evening), `L` the price just before the window ends (the last hour before the share price returns), `M` the price at Monday 10:00 New York (30 minutes after the cash open; hourly candles cannot show 09:30), and the window's lowest low `lo` and highest high `hi`:

| Metric | Formula |
|---|---|
| Range | `(hi - lo) / F` |
| Up / down excursion | `hi / F - 1` and `lo / F - 1` |
| **Weekend move** (drift of the price) | `L / F - 1` |
| **Reopen gap** | `M / L - 1`, signed |
| Friday to Monday | `M / F - 1` |
| Weekend dollar volume | sum of `volume x close` over the window's candles |
| **Premium** | the hourly `premium` readings from `fundingHistory` inside the window: max, min, mean, last (the last one before the window ends is what test A uses) |

Percent figures are multiplied by 100 in the files and on the page. Highs and lows come from the hourly candles, so they catch moves between hourly readings; a range from hourly *readings* (what Perpys uses) is smaller. Section 10 measures by how much.

**Why the gap is measured to Monday 10:00, not to the moment the feed returns.** The first version of this project measured the jump in the hour after the feed returned. On 4 to 7 December that missed most of the move: for example `xyz:MU` fell about 3% in the last hour *before* the feed returned (Sunday 19:00 to 20:00 New York, when index futures have just reopened), then wandered back. Hourly candles cannot separate the two. The gap used here is the honest, measurable one: how far the weekend price was from where the stock was trading when the US market had reopened.

**The premium is a proxy.** `fundingHistory.premium` is the premium of the order book's impact prices to the oracle, sampled hourly. It follows mark minus oracle closely but is not identical. The real series (mark and oracle read at the same instant) is what the hourly snapshots in `data/snapshots/` collect from 8 December 2026 on, and what Perpys archived for five earlier weekends.

## 6. The weekend table and the history

`hip3wb/build.py` computes the metrics for every market and weekend, merges them with the saved archive (new values replace old ones for the same market and weekend; weekends the API has forgotten stay), and writes `site/data/rows.json`, `weekends.json` and `weekends.csv`. Per weekend it reports the number of markets, the median and mean absolute gap, the median range, and the market with the widest range and the biggest gap. Medians, because a few markets move 10 to 25% in a weekend.

## 7. Oracle jump and open interest

- **Oracle jump** is the oracle at the first reading after the feed returns, against the last weekend mark. It needs the oracle at that instant. Source: the Perpys archive for the weekends of 6 Nov to 4 Dec 2026, and this project's own hourly snapshots afterwards.
- **Open-interest change** is open interest at the window's start against Monday. Sources: Perpys's after-hours archive (Friday 16:07 to Monday 16:07 New York) for earlier weekends, and own snapshots (window start to Monday 10:00) afterwards. A blank means no source covers that market-weekend. It is never filled with zero.

The refresh job (section 11) takes a snapshot each hour from Friday to Monday, so from the weekend of 11 December 2026 these columns fill from this project's own readings.

## 8. Test design

**Unit.** One market in one weekend is a row. Rows in the same weekend are not independent: they all react to the same news. So every interval below resamples **whole weekends**, not rows (a block bootstrap, 5000 resamples, seed `20261208`, 95% percentile interval).

**Expanding window.** The first 8 weekends are only used to fit. For each later weekend, the model is fitted on all earlier weekends and used to forecast that weekend, so nothing from the future leaks in. Forecast errors are pooled over all later weekends.

**Error.** Mean absolute error (MAE), in percentage points of price. Lower is better. "Gain" is the baseline's MAE minus the model's, so a positive gain means the model did better. A gain is only called a finding when its whole 95% interval is above zero.

**Test A, signed gap.** Target: the reopen gap. Predictor: the weekend move (and, separately, the last premium). Model: a straight line fitted by least squares on earlier weekends. Baselines: *zero* (the weekend price was right, so the best guess for the gap is no gap) and the *past average gap*. Also reported: how often the predictor had the sign of the gap, and the rank (Spearman) correlation.

**Test B, size.** Target: the size of the gap, `|gap|`. Predictor: the weekend range. Baselines: the pooled average past size, and the market's own average past size (needs three earlier weekends).

**Test C, herd.** Same expanding window on rows that have a herd reading (fitting starts once 4 weekends with readings exist, because readings are few). Model: the weekend-move line with the herd's flow share added, against the weekend-move line alone, and against zero.

**What is not done.** There are six headline intervals and no correction for that, so a result that only just clears zero should be read as suggestive. No parameter was tuned on the test weekends: the line is the only fitted thing, and the thresholds above were fixed first. Results are reported whatever they are, null ones in the same table and figure.

## 9. The herd

**Who.** The cohort file `data/cohort.json` is a copy of the 508 wallets used by [metal-future-forecast](https://github.com/PrafullJ0shi/metal-future-forecast) as built on 8 December 2026: the top 500 by month profit on the validator dex among wallets with at least $10k equity, positive month, turnover at most 100x, and market makers, bots and hedgers removed by that project's wallet audit. Only the 180 that hold a HIP-3 (`xyz`) account are read, because only they can have traded these markets.

**Weight.** The weight is the first two factors of that project's weight, `w = ln(1 + max(0, month profit)) x min(1, equity / $100,000)`. The third factor (position size over equity) needs one instant and is replaced by using every fill in the window.

**What is read.** `userFillsByTime`. Each fill carries `startPosition`, the signed position before it, so the position at any moment is the position after the wallet's last fill before then. The position at the window's start and just before its end gives each wallet's change over the weekend.

**Measures per market and weekend.**

- `flow` is the sum of those position changes, in dollars at the average of the Friday and last prices.
- **Flow share** is `flow / sum of |change|` over wallets whose position or change is at least $5,000. +100% means every dollar of change was buying and -100% all selling.
- Long share at the start and at the end: the weight-weighted share of the visible holders that were long.
- A reading needs at least 3 such wallets.

**Coverage rules.** Hyperliquid keeps a wallet's latest 10,000 fills. A wallet enters a weekend only if its retrievable history reaches back before that weekend's start. Wallets making more than 150 fills a day in the first page of history are skipped as bots (the sibling project's own human test uses 100 a day). Because busy wallets drop out of older weekends, the herd covers fewer weekends than the price data.

**Hindsight.** The cohort is chosen by profit up to today and applied to past weekends. A wallet that is a top trader today was more likely to have called those weekends well. A positive herd result would be flattered by this; a null result is not.

## 10. Checking published numbers

On 8 December 2026 Perpys reported a median reopen gap of 2.04% for 5 to 6 December and a 13.51% range for `xyz:MSTR`. Both were recomputed from Perpys's own `weekends.csv` (not repeated): the median over the 24 markets its page shows (the 20 largest trade.xyz markets by open interest plus the 4 Entropy markets) is 2.039%, which rounds to its 2.04%. Over every market in the CSV that weekend (55) it is 2.266%, and over trade.xyz's 51 markets 2.339%. The MSTR range of 13.51% is in the CSV. The candle range for the same market is 14.93%, because candle highs and lows catch moves between hourly readings.

That gap is a different gap from this project's. Perpys's is the oracle after the feed returns against the last weekend mark; here it is the move to Monday 10:00. Over the 245 market-weekends both cover, the two gaps correlate at 0.43, the ranges at 0.99 (candle range about 1.23 times theirs at the median) and the weekend moves at 0.96. The checks are recomputed each build and published in `site/data/verify.json`.

## 11. Refresh

- `python -m hip3wb.refresh snapshot` takes one reading of mark, oracle and open interest (about 3 requests).
- `python -m hip3wb.refresh full` refreshes the market list, hourly candles, recent funding and the herd's recent fills, takes a snapshot and rebuilds everything.
- `python -m hip3wb.refresh build` rebuilds from what is on disk.
- `.github/workflows/refresh.yml` runs the snapshot hourly from Friday to Monday (UTC) and the full refresh on Monday after the US open, then deploys the site. Both fit GitHub's free tier for a public repository. GitHub pauses scheduled workflows after 60 days without repository activity; a manual run restarts them.
- Weekly API cost is about 70 candle requests, 70 funding requests, 180 balance checks and the herd's fills, at no more than 600 weight a minute (the published limit is 1,200).

## 12. Limits

1. **208 days of hourly history**, about 30 weekends and 18 scored ones. With 18 weekends and markets that move together, intervals are wide. A null result means the test could not tell, not that the effect is zero.
2. **Hourly resolution.** Moves inside an hour are visible only as highs and lows.
3. **Gap definition.** The gap to Monday 10:00 includes everything between Sunday evening and Monday morning, including real news. It is the move a weekend holder did not see coming, not a measure of exchange error.
4. **Premium** is a proxy until snapshots accumulate.
5. **Oracle and open interest** are missing for most past weekends.
6. **Survivorship** in the market list (section 3) and **hindsight** in the cohort (section 9).
7. **Perpys** is a single outside source and was used as a check, not as truth. Windows follow the deployers' published times, which can change.
8. **Nothing here is a trading rule.** A finding about past weekends is a description, not a forecast of the next one.
