# Are Prediction Markets Calibrated? Evidence from Kalshi Weather Markets

[![CI](https://github.com/hyowoo-cs/kalshi-calibration/actions/workflows/ci.yml/badge.svg)](https://github.com/hyowoo-cs/kalshi-calibration/actions/workflows/ci.yml)

When a Kalshi contract trades at 30¢, does the event actually happen about 30% of the time?
This project pulls every settled **daily high-temperature** market for four U.S. cities from Kalshi's public API, reads the market-implied probability at fixed times before close, and measures **calibration**, **forecast accuracy (Brier score)**, and **pricing biases**.

![Calibration and Brier score](assets/calibration.png)

## Data

| | |
|---|---|
| Source | Kalshi public market-data API (no account needed) |
| Series | `KXHIGHNY` (New York), `KXHIGHCHI` (Chicago), `KXHIGHMIA` (Miami), `KXHIGHAUS` (Austin) |
| Period | Markets closing Sep 23 – Nov 29, 2026 |
| Size | 1,632 settled contracts across 272 daily events (6 temperature brackets per event) |
| Prices | Hourly yes-bid / yes-ask / last trade for each contract's full life (63,387 rows) |

Implied probability = midpoint of the yes bid and ask at the last hour on or before *(close − h)*. Quotes wider than 10¢ are dropped as illiquid.

## Results

**1. Prices are well calibrated, with a small favorite–longshot bias.** At 24 hours before close (roughly the start of the day being forecast):

| Price bucket | Contracts | Avg. price | Actual YES rate | 95% CI |
|---|---:|---:|---:|---|
| 0–10¢ | 936 | 2.4% | 1.4% | 0.8–2.4% |
| 10–20¢ | 160 | 14.0% | 11.9% | 7.7–17.8% |
| 40–50¢ | 115 | 44.9% | 48.7% | 39.8–57.7% |
| 60–70¢ | 61 | 64.2% | 72.1% | 59.8–81.8% |

Cheap "longshot" contracts resolve YES *less* often than their price implies, and mid-to-high-priced contracts resolve YES *more* often. This is the classic favorite–longshot bias seen in betting markets, though most buckets' confidence intervals still contain the diagonal.

**2. The market beats a no-skill baseline, and accuracy improves sharply as the day unfolds.**

| Time before close | Brier score | Base-rate Brier | Skill score |
|---|---:|---:|---:|
| 24 h | 0.085 | 0.139 | 0.39 |
| 12 h | 0.060 | 0.138 | 0.56 |
| 6 h | 0.003 | 0.139 | 0.98 |
| 1 h | 0.001 | 0.139 | 0.99 |

The base-rate benchmark always predicts the overall YES rate (16.7%). Markets close around local midnight, so by 6 h before close the day's high has usually already been observed. The 24 h and 12 h horizons are the genuine *forecasting* test.

**3. Brackets are slightly overpriced as a set.** The six mutually exclusive brackets of an event should sum to 100%. At 12 h before close, their mid-prices sum to a median of **102%** (269 events), a ~2% overround that is consistent with the longshot overpricing above.

## Repository layout

```
src/fetch_data.py     download settled markets + hourly candlesticks from the Kalshi API
src/analyze.py        snapshot prices, calibration tables (Wilson CIs), Brier/skill scores, figure
tests/                unit tests for parsing and statistics
data/markets.csv      one row per settled contract (ticker, event, close time, result, strike)
data/prices.csv       hourly yes-bid / yes-ask / last price per contract
data/calibration_*h.csv, data/summary.json   analysis outputs
assets/calibration.png
```

## Reproduce

```bash
pip install -r requirements.txt
python src/fetch_data.py --days 120   # refresh data/ (optional; a snapshot is committed)
python src/analyze.py                 # writes tables, summary.json, and assets/calibration.png
pytest -q
```

## Limitations and next steps

- Only ~2 months and one market family (weather), so high-probability buckets have few observations and wide intervals.
- Midpoint prices ignore fees and bid–ask spread, so mispricing here is not necessarily tradeable profit.
- Next: compare against National Weather Service point forecasts as a benchmark, extend to other series (economic releases, sports), and test whether the longshot bias survives transaction costs.
