#!/usr/bin/env python3
"""crypto-funding-oi: perpetual swap funding rates and open interest for BTC, ETH, SOL and the top 20 USDT perps by volume.

Free, no API key: public endpoints through ccxt. Tries binanceusdm, then bybit, then okx, and uses the first one that answers.
Every CSV row carries the venue, the run time in UTC, the funding interval and the funding event time, so a rate can be checked against its source later.
"""
import argparse
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _common import head, money, session, table, today, write_out, OUT_DIR  # noqa: E402

CORE = ["BTC/USDT:USDT", "ETH/USDT:USDT", "SOL/USDT:USDT"]
VENUES = ["binanceusdm", "bybit", "okx"]
SLUG = "crypto-funding-oi"
SNAPSHOTS = OUT_DIR / f"{SLUG}-snapshots.csv"

_INTERVAL_RE = re.compile(r"^(\d+(?:\.\d+)?)([hm])$")
DAILY_RE = re.compile(r"^crypto-funding-oi_\d{4}-\d{2}-\d{2}\.csv$")


def connect(names):
    import ccxt
    last = None
    for n in names:
        try:
            ex = getattr(ccxt, n)({"timeout": 20000, "enableRateLimit": True})
            ex.session = session()  # trust the operating system certificate store
            ex.load_markets()
            # ccxt defaults OKX to spot tickers; the swap books live under type=swap.
            tk = ex.fetch_tickers(params={"type": "swap"}) if n == "okx" else ex.fetch_tickers()
            if not any(s in tk for s in CORE):
                raise RuntimeError("no BTC perp ticker")
            return n, ex, tk
        except Exception as e:
            last = e
            print(f"  {n} not usable here: {str(e)[:90]}")
    raise RuntimeError(f"no exchange reachable: {last}")


def interval_hours(s):
    """'8h' -> 8.0, '30m' -> 0.5. None when ccxt gave no interval or not an hour count."""
    if not s:
        return None
    m = _INTERVAL_RE.match(str(s).strip().lower())
    if not m:
        return None
    v = float(m.group(1))
    return v / 60.0 if m.group(2) == "m" else v


def is_tradfi(info):
    """Binance marks stock, index, commodity, pre-market and FX perps as
    contractType TRADIFI_PERPETUAL (note the order: T-R-A-D-I-F-I, so the
    substring "TRADFI" does not match it) and tags equity/commodity/index
    underlyings in underlyingType (EQUITY, KR_EQUITY, HK_EQUITY, ...).
    Both spellings are checked in case the tag ever changes."""
    ct = str(info.get("contractType", ""))
    if "TRADIFI" in ct or "TRADFI" in ct:
        return True
    return str(info.get("underlyingType", "")).endswith(("EQUITY", "COMMODITY", "INDEX"))


def annualized(rate, interval):
    """Percent per year, only when the interval is known; otherwise None."""
    h = interval_hours(interval)
    if rate is None or h is None or h <= 0:
        return None
    return rate * 100 * (24.0 / h) * 365


def iso_utc(ms):
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_oi(ex, sym, px):
    try:
        o = ex.fetch_open_interest(sym)
    except Exception:
        return float("nan")
    v = o.get("openInterestValue")
    if v:
        return float(v)
    amt = o.get("openInterestAmount")
    if amt and px:
        return float(amt) * float(px)
    return float("nan")


def funding_fields(f):
    """rate, interval, funding event time and mark price from a ccxt funding structure."""
    rate = f.get("fundingRate")
    interval = f.get("interval")
    # Binance/Bybit put the next funding time in fundingDatetime; OKX fills nextFundingDatetime.
    fdt = f.get("fundingDatetime") or f.get("nextFundingDatetime")
    return rate, interval, fdt, f.get("markPrice")


def fill_intervals(ex, fr):
    """Binance's plain funding endpoints omit the interval; one extra call fills it."""
    if not hasattr(ex, "fetch_funding_intervals"):
        return
    try:
        iv = ex.fetch_funding_intervals()
    except Exception:
        return
    for s, f in (fr or {}).items():
        if not f.get("interval"):
            got = (iv or {}).get(s) or {}
            if got.get("interval"):
                f["interval"] = got["interval"]


def fetch_history(ex, sym, asof_ms):
    if not hasattr(ex, "fetch_funding_rate_history"):
        return []
    try:
        return ex.fetch_funding_rate_history(sym, since=asof_ms - 3 * 86400 * 1000, limit=100) or []
    except Exception:
        return []


def _hist_ts(x):
    return x.get("fundingTimestamp") or x.get("timestamp")


def settled_before(hist, asof_ms):
    """Last settled rate at or before asof. None when unavailable."""
    past = [(ts, x) for x in hist if (ts := _hist_ts(x)) and ts <= asof_ms]
    if not past:
        return None, None
    ts, last = max(past, key=lambda p: p[0])
    return last.get("fundingRate"), last.get("fundingDatetime") or last.get("datetime") or iso_utc(ts)


def settled_at(hist, target_ms):
    """Settled rate for the funding event at target_ms. None when it has not settled yet."""
    same = [x for x in hist if (ts := _hist_ts(x)) and abs(ts - target_ms) <= 10 * 60 * 1000]
    if not same:
        return None
    return min(same, key=lambda x: abs(_hist_ts(x) - target_ms)).get("fundingRate")


def oi_move_pct(current, previous):
    """Percent change in open interest vs the previous snapshot; None when either
    side is missing or the previous value is zero or negative (division guard)."""
    if current is None or previous is None:
        return None
    if current != current or previous != previous:
        return None
    prev = float(previous)
    if prev <= 0:
        return None
    return (float(current) - prev) / prev * 100


def iso_ms(s):
    if not s or not isinstance(s, str):
        return None
    try:
        return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000)
    except Exception:
        return None


def previous_snapshots(venue=None):
    """Latest snapshot per symbol from the append-only log; empty dict when there is none.
    Restricted to one venue when given, so a row from another venue never becomes the comparison."""
    if not SNAPSHOTS.exists():
        return {}
    try:
        df = pd.read_csv(SNAPSHOTS)
    except Exception as e:
        print(f"  snapshot log unreadable ({str(e)[:80]}); OI and stored-prediction comparisons skipped")
        return {}
    if venue is not None and "venue" in df.columns:
        df = df[df["venue"] == venue]
    if df.empty:
        return {}
    out = {}
    for sym, g in df.dropna(subset=["symbol"]).groupby("symbol"):
        out[sym] = g.sort_values("asof_utc").iloc[-1]
    return out


SNAPSHOT_HEADER = "asof_utc,venue,symbol,funding_pct,funding_datetime,price,open_interest"


def append_snapshots(rows):
    cols = SNAPSHOT_HEADER.split(",")
    if SNAPSHOTS.exists() and SNAPSHOTS.stat().st_size > 0:
        lines = SNAPSHOTS.read_text().splitlines()
        if lines[0].strip() != SNAPSHOT_HEADER or any(l.count(",") != len(cols) - 1 for l in lines):
            print("  snapshot log schema mismatch (header or row width); append skipped, migrate the log before the next run")
            return
    pd.DataFrame(rows)[cols].to_csv(SNAPSHOTS, mode="a", index=False,
                                    header=not SNAPSHOTS.exists() or SNAPSHOTS.stat().st_size == 0)


def trailing_report(rows, asof_date):
    """Print today's CORE funding against the earlier daily files; say so when there are none."""
    core_names = [s.split("/")[0] for s in CORE]
    today_by_symbol = {r["symbol"]: r["funding_pct"] for r in rows}
    prior = sorted(p for p in OUT_DIR.glob(f"{SLUG}_*.csv")
                   if DAILY_RE.match(p.name) and p.name != f"{SLUG}_{asof_date}.csv")[-30:]
    if not prior:
        print("\nTrailing funding: no earlier daily files found, nothing to compare.")
        return
    hist = pd.concat([pd.read_csv(p) for p in prior], ignore_index=True)
    out = []
    for name in core_names:
        t = today_by_symbol.get(name)
        h = hist[hist.symbol == name]["funding_pct"].dropna()
        out.append(dict(symbol=name,
                        today=None if t is None or t != t else t,
                        trailing_mean=None if h.empty else float(h.mean()),
                        trailing_min=None if h.empty else float(h.min()),
                        trailing_max=None if h.empty else float(h.max()),
                        n_obs=int(h.size)))
    d = pd.DataFrame(out)
    for c, fmt in (("today", "{:+.4f}%"), ("trailing_mean", "{:+.4f}%"),
                   ("trailing_min", "{:+.4f}%"), ("trailing_max", "{:+.4f}%")):
        d[c] = d[c].map(lambda x: "-" if x is None or x != x else fmt.format(x))
    print(f"\nTrailing funding for BTC, ETH, SOL against {len(prior)} earlier daily file(s): "
          f"{prior[0].name[-14:-4]} .. {prior[-1].name[-14:-4]}")
    print(table(d))


def all_venues(asof):
    """Funding for the CORE names across every venue; prints the cross-venue gap."""
    rows = []
    for n in VENUES:
        try:
            name, ex, tk = connect([n])
        except Exception:
            print(f"  {n}: unreachable, skipped")
            continue
        for s in CORE:
            if s not in tk:
                print(f"  {n}: {s} not listed, skipped")
                continue
            try:
                f = ex.fetch_funding_rate(s)
            except Exception:
                f = {}
            fill_intervals(ex, {s: f})
            rate, interval, fdt, _ = funding_fields(f)
            rows.append(dict(symbol=s.split("/")[0], venue=name, asof_utc=asof,
                             price=tk[s].get("last"),
                             funding_pct=None if rate is None else rate * 100,
                             funding_interval=interval, funding_datetime=fdt))
    if not rows:
        print("No venue returned any CORE funding rate.")
        return
    r = pd.DataFrame(rows)
    v = r.copy()
    v["price"] = v.price.map(lambda x: f"{x:,.4f}".rstrip("0").rstrip(".") if x < 100 else f"{x:,.2f}")
    v["funding_pct"] = v.funding_pct.map(lambda x: "-" if x is None or x != x else f"{x:+.4f}%")
    v["funding_interval"] = v.funding_interval.map(lambda x: "-" if not x else x)
    print(table(v))
    by_sym = r.dropna(subset=["funding_pct"]).groupby("symbol")
    gaps = []
    for sym, g in by_sym:
        if len(g) < 2:
            continue
        per = {row.venue: row.funding_pct for row in g.itertuples()}
        gaps.append(dict(symbol=sym, gap_pp=max(per.values()) - min(per.values()),
                         highest=max(per, key=per.get), lowest=min(per, key=per.get)))
    if gaps:
        d = pd.DataFrame(gaps)
        d["gap_pp"] = d.gap_pp.map(lambda x: f"{x:+.4f} pp")
        print("\nCross-venue gap (max minus min funding, percentage points)")
        print(table(d))
    write_out(f"{SLUG}-all-venues", df=r)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exchange", default="auto", help="auto, binanceusdm, bybit or okx")
    ap.add_argument("--include-tradfi", action="store_true", help="keep Binance's stock, index, commodity, pre-market and FX perps (default: crypto only)")
    ap.add_argument("--top", type=int, default=20, help="top N perps by 24h quote volume (default 20)")
    ap.add_argument("--all-venues", action="store_true", help="fetch BTC, ETH, SOL funding from all three venues and print the cross-venue gap (separate CSV)")
    ap.add_argument("--funding-move", type=float, default=0.02, help="warn when the predicted rate is this far from the last settled rate, in percentage points per period (default 0.02)")
    ap.add_argument("--oi-move", type=float, default=5.0, help="warn when open interest moved more than this percent since the previous snapshot (default 5.0)")
    a = ap.parse_args()
    asof = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    asof_ms = int(time.time() * 1000)
    if a.all_venues:
        head(f"Cross-venue funding for BTC, ETH, SOL — as of {asof}")
        all_venues(asof)
        return
    names = VENUES if a.exchange == "auto" else [a.exchange]
    name, ex, tk = connect(names)
    try:
        fr = ex.fetch_funding_rates()
    except Exception:
        fr = {}
    fill_intervals(ex, fr)
    perps = []
    for s, t in tk.items():
        m = ex.markets.get(s)
        if not m or not m.get("swap") or not m.get("linear") or m.get("quote") != "USDT" or not m.get("active", True):
            continue
        if not t.get("quoteVolume") or not t.get("last"):
            continue
        info = m.get("info") or {}
        if not a.include_tradfi and is_tradfi(info):
            continue
        perps.append((s, float(t["quoteVolume"])))
    perps.sort(key=lambda x: -x[1])
    syms = list(dict.fromkeys([s for s in CORE if s in dict(perps)] + [s for s, _ in perps[: a.top]]))
    rows = []
    missing = []
    hist_by_sym = {}
    for s in syms:
        t = tk[s]
        try:
            f = fr.get(s) or ex.fetch_funding_rate(s)
        except Exception:
            f = {}
        rate, interval, fdt, mark = funding_fields(f)
        if rate is None:
            missing.append(f"{s.split('/')[0]}: funding")
        px = mark or t.get("last")
        oi = fetch_oi(ex, s, px)
        if oi != oi:
            missing.append(f"{s.split('/')[0]}: open interest")
        hist = fetch_history(ex, s, asof_ms)
        settled_rate, settled_dt = settled_before(hist, asof_ms)
        if settled_rate is None:
            missing.append(f"{s.split('/')[0]}: settled rate")
        hist_by_sym[s.split("/")[0]] = hist
        rows.append(dict(symbol=s.split("/")[0], venue=name, asof_utc=asof, price=t.get("last"),
                         chg_24h_pct=t.get("percentage"), volume_24h=t["quoteVolume"],
                         funding_pct=None if rate is None else rate * 100,
                         funding_interval=interval, funding_datetime=fdt,
                         annualized_pct=annualized(rate, interval), open_interest=oi,
                         settled_pct=None if settled_rate is None else settled_rate * 100,
                         settled_time_utc=settled_dt,
                         oi_to_volume=oi / t["quoteVolume"] if oi == oi and t["quoteVolume"] else float("nan")))
    r = pd.DataFrame(rows)
    head(f"Perpetual funding and open interest — venue {name} — as of {asof}")
    v = r.copy()
    v["price"] = v.price.map(lambda x: f"{x:,.4f}".rstrip("0").rstrip(".") if x < 100 else f"{x:,.1f}")
    v["chg_24h_pct"] = v.chg_24h_pct.map(lambda x: "-" if x != x or x is None else f"{x:+.1f}%")
    v["volume_24h"] = v.volume_24h.map(money)
    v["funding_pct"] = v.funding_pct.map(lambda x: "-" if x is None or x != x else f"{x:+.4f}%")
    v["funding_interval"] = v.funding_interval.map(lambda x: "-" if not x else x)
    v["annualized_pct"] = v.annualized_pct.map(lambda x: "-" if x is None or x != x else f"{x:+.1f}%")
    v["settled_pct"] = v.settled_pct.map(lambda x: "-" if x is None or x != x else f"{x:+.4f}%")
    v["open_interest"] = v.open_interest.map(lambda x: "-" if x != x else money(x))
    v["oi_to_volume"] = v.oi_to_volume.map(lambda x: "-" if x != x else f"{x:.2f}")
    print(table(v))
    print("\nfunding_pct = the live predicted rate for the next funding event, not the settled rate;"
          " settled_pct is the last rate the venue actually paid. annualized_pct = funding_pct x (24 / interval) x 365,"
          " only when the venue reports the funding interval; otherwise empty.")
    if missing:
        print(f"\nMissing data (empty cells in the CSV): {', '.join(missing)}")
    prev = previous_snapshots(name)
    warns = []
    scored = within = past = unscorable = 0
    for row in rows:
        if row["funding_pct"] is not None and row["settled_pct"] is not None:
            gap = row["funding_pct"] - row["settled_pct"]
            if abs(gap) > a.funding_move:
                warns.append(f"  {row['symbol']} funding {row['funding_pct']:+.4f}% predicted vs "
                             f"{row['settled_pct']:+.4f}% settled at {row['settled_time_utc']} ({gap:+.4f} pp)")
        p = prev.get(row["symbol"])
        if p is not None:
            move = oi_move_pct(row["open_interest"], p["open_interest"])
            if move is not None and abs(move) > a.oi_move:
                warns.append(f"  {row['symbol']} open interest {move:+.1f}% since {p['asof_utc']}")
            target = iso_ms(p.get("funding_datetime"))
            pred = p.get("funding_pct")
            got = settled_at(hist_by_sym.get(row["symbol"], []), target) if target is not None else None
            if got is not None and pred is not None and pred == pred:
                scored += 1
                drift = float(pred) - got * 100
                if abs(drift) > a.funding_move:
                    past += 1
                    warns.append(f"  {row['symbol']} stored prediction {float(pred):+.4f}% from {p['asof_utc']} "
                                 f"vs {got * 100:+.4f}% settled at its funding event ({drift:+.4f} pp)")
                else:
                    within += 1
            else:
                unscorable += 1
    if warns:
        print(f"\nMoves past threshold (funding {a.funding_move:g} pp vs last settlement or a stored prediction, "
              f"OI {a.oi_move:g}% vs previous snapshot):")
        print("\n".join(warns))
    print(f"\nStored predictions: {scored} reached their funding event and were scored "
          f"({within} within {a.funding_move:g} pp, {past} past it); {unscorable} not scorable "
          f"(no stored funding time, event not settled yet, or no stored rate).")
    trailing_report(rows, today())
    # extremes over every USDT perp with real volume, not just the table
    allr = []
    for s, qv in perps:
        f = fr.get(s)
        if f and f.get("fundingRate") is not None and qv >= 20_000_000:
            allr.append((s.split("/")[0], f["fundingRate"] * 100, qv))
    if allr:
        e = pd.DataFrame(allr, columns=["symbol", "funding_pct", "volume_24h"]).sort_values("funding_pct")
        print(f"\nExtremes across {len(e)} USDT perps with at least $20M daily volume")
        for title, d in (("Most negative funding (shorts pay longs)", e.head(5)), ("Most positive funding (longs pay shorts)", e.tail(5).iloc[::-1])):
            d = d.assign(funding_pct=d.funding_pct.map("{:+.4f}%".format), volume_24h=d.volume_24h.map(money))
            print(f"\n{title}")
            print(table(d))
    write_out(SLUG, df=r)
    append_snapshots(rows)


if __name__ == "__main__":
    t = time.time()
    main()
    print(f"done in {time.time() - t:.0f}s")
