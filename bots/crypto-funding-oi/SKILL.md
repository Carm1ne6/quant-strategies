---
name: crypto-funding-oi
description: Pulls perpetual swap funding rates and open interest for BTC, ETH, SOL and the top 20 USDT perps by volume through ccxt public endpoints and lists funding extremes.
---

# Crypto funding and open interest

## What it pulls

Public (no key) market data of a USDT-margined perpetual swap exchange through [ccxt](https://github.com/ccxt/ccxt): tries Binance USDT-M futures (`https://fapi.binance.com`), then Bybit, then OKX, and uses the first that answers. Tickers, funding rates and open interest.

## Run

```bash
pip install -r bots/requirements.txt
python bots/crypto-funding-oi/bot.py
python bots/crypto-funding-oi/bot.py --exchange okx --top 30
python bots/crypto-funding-oi/bot.py --all-venues
```

Binance also lists stock, index, commodity, pre-market and FX perps (tagged `TRADIFI_PERPETUAL`, or an equity/commodity/index `underlyingType`); they are skipped unless you pass `--include-tradfi`. Writes `bots/out/crypto-funding-oi_<UTC date>.csv`. `--all-venues` reads BTC, ETH, SOL funding from all three venues, prints the cross-venue gap, and writes a separate `bots/out/crypto-funding-oi-all-venues_<UTC date>.csv`.

## Read the report

- **venue**: the exchange that answered (first of binanceusdm, bybit, okx, or the one `--exchange` named).
- **asof_utc**: one clock time for the whole run, when the snapshot was taken.
- **funding_pct**: the live predicted rate for the next funding event, not the settled rate. It can be checked against the venue only until that funding event passes. Positive means longs pay shorts. Periods differ per symbol; some venues fund every 4 hours, some every 8.
- **settled_pct** / **settled_time_utc**: the last funding rate the venue actually paid, and when, from the exchange's funding history. The report warns when the prediction is more than `--funding-move` percentage points (default 0.02) away from it, one line per symbol with both numbers and the settlement time.
- **funding_interval**: the interval the venue reports for that symbol (for example `8h` or `4h`). **annualized_pct** is funding_pct times (24 / interval) times 365, computed only when the interval is known; the cell is empty when it is not.
- **funding_datetime**: when the funding event for the predicted rate occurs. On Binance and Bybit it is the next funding time; on OKX it is the rate's own funding time.
- **open_interest**: value of open contracts in dollars (the venue value, or the amount converted at the mark price when the venue gives no value). **oi_to_volume**: open interest divided by 24h volume. Every run also appends its rows (with the prediction's target funding time) to `bots/out/crypto-funding-oi-snapshots.csv`; the daily file is overwritten by each run and holds only the latest snapshot. The report warns when open interest moved more than `--oi-move` percent (default 5.0) since the previous snapshot, and when a stored prediction is more than `--funding-move` percentage points from the rate that actually settled at its funding event.
- Empty cells mean the venue did not return that field; the run prints a line listing what is missing.
- Trailing table: today's funding for BTC, ETH, SOL against the earlier daily files (mean, min, max over up to 30 prior files). Each daily file holds one run's snapshot; the snapshots log holds them all.
- Extremes table: most negative and most positive funding among every USDT perp with at least $20M daily volume.

## Schedule

Every 8 hours, at 00:05, 08:05 and 16:05 UTC, just after funding is paid.

## How the desk uses it

`market-maker` leans against crowded funding and `head-of-desk` flags a coin where funding and open interest are both at the extreme.
