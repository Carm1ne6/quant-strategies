"""Offline tests for crypto-funding-oi/bot.py. No network calls.

Run from the repo root with the project venv:
    .venv/bin/python bots/crypto-funding-oi/test_bot.py
or with pytest:  .venv/bin/python -m pytest bots/crypto-funding-oi/test_bot.py
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot  # noqa: E402


def test_is_tradfi_tradifi_perpetual():
    # The Binance tag is T-R-A-D-I-F-I: "TRADFI" is NOT a substring of it.
    assert bot.is_tradfi({"contractType": "TRADIFI_PERPETUAL", "underlyingType": "KR_EQUITY"}) is True
    assert bot.is_tradfi({"contractType": "TRADIFI_PERPETUAL", "underlyingType": "EQUITY"}) is True
    # Future-proofing: the other spelling, should Binance ever use it.
    assert bot.is_tradfi({"contractType": "TRADFI_PERPETUAL", "underlyingType": "COIN"}) is True


def test_is_tradfi_underlying_type_variants():
    assert bot.is_tradfi({"contractType": "PERPETUAL", "underlyingType": "INDEX"}) is True
    assert bot.is_tradfi({"contractType": "PERPETUAL", "underlyingType": "COMMODITY"}) is True
    assert bot.is_tradfi({"contractType": "PERPETUAL", "underlyingType": "EQUITY"}) is True
    assert bot.is_tradfi({"contractType": "", "underlyingType": "HK_EQUITY"}) is True


def test_is_tradfi_crypto_passes():
    assert bot.is_tradfi({"contractType": "PERPETUAL", "underlyingType": "COIN"}) is False
    assert bot.is_tradfi({}) is False
    assert bot.is_tradfi({"contractType": None, "underlyingType": None}) is False


def test_tradfi_substring_trap_documented():
    # Regression guard for the exact miss that let 36 TRADIFI_PERPETUAL
    # markets (SKHYNIX among them) through the old filter.
    assert "TRADFI" not in "TRADIFI_PERPETUAL"
    assert "TRADIFI" in "TRADIFI_PERPETUAL"


def _write_log(path, rows):
    import pandas as pd
    pd.DataFrame(rows, columns=bot.SNAPSHOT_HEADER.split(",")).to_csv(path, index=False)


def test_previous_snapshots_venue_isolation():
    rows = [
        ("2026-12-31T18:00:00Z", "binanceusdm", "BTC", 0.01, "", 100.0, 1000.0),
        ("2026-12-31T19:30:00Z", "binanceusdm", "BTC", 0.03, "", 102.0, 3000.0),
        ("2026-12-31T20:00:00Z", "okx", "BTC", 0.02, "", 101.0, 2000.0),
    ]
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "snap.csv"
        _write_log(p, rows)
        old = bot.SNAPSHOTS
        bot.SNAPSHOTS = p
        try:
            binance = bot.previous_snapshots("binanceusdm")
            assert set(binance) == {"BTC"}
            assert binance["BTC"]["open_interest"] == 3000.0  # latest binanceusdm row, not shadowed by the newer okx one
            allv = bot.previous_snapshots()
            assert allv["BTC"]["open_interest"] == 2000.0      # unfiltered: newest row overall is the okx row
            assert bot.previous_snapshots("bybit") == {}
        finally:
            bot.SNAPSHOTS = old


def test_settled_at_ten_minute_tolerance():
    target = 1798732800000
    hist = [
        {"fundingTimestamp": target - 11 * 60 * 1000, "fundingRate": 0.111},
        {"fundingTimestamp": target - 10 * 60 * 1000, "fundingRate": 0.222},
        {"fundingTimestamp": target + 5 * 60 * 1000, "fundingRate": 0.333},
    ]
    assert bot.settled_at(hist, target) == 0.333  # nearest within tolerance
    assert bot.settled_at(hist, target + 30 * 60 * 1000) is None


def test_append_snapshots_zero_byte_file_gets_header():
    rows = [dict(asof_utc="2027-01-01T00:05:00Z", venue="binanceusdm", symbol="BTC",
                 funding_pct=0.01, funding_datetime="", price=100.0, open_interest=1000.0)]
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "snap.csv"
        p.touch()  # 0-byte file: old code would append rows with no header
        old = bot.SNAPSHOTS
        bot.SNAPSHOTS = p
        try:
            bot.append_snapshots(rows)
            lines = p.read_text().splitlines()
            assert lines[0] == bot.SNAPSHOT_HEADER
            assert len(lines) == 2
        finally:
            bot.SNAPSHOTS = old


def test_append_snapshots_refuses_bad_header():
    rows = [dict(asof_utc="2027-01-01T00:05:00Z", venue="binanceusdm", symbol="BTC",
                 funding_pct=0.01, funding_datetime="", price=100.0, open_interest=1000.0)]
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "snap.csv"
        p.write_text("a,b,c,d,e,f\n1,2,3,4,5,6\n")
        old = bot.SNAPSHOTS
        bot.SNAPSHOTS = p
        try:
            bot.append_snapshots(rows)
            assert p.read_text() == "a,b,c,d,e,f\n1,2,3,4,5,6\n"  # untouched
        finally:
            bot.SNAPSHOTS = old


def test_oi_move_pct_guards():
    assert bot.oi_move_pct(110.0, 100.0) == 10.0
    assert bot.oi_move_pct(90.0, 100.0) == -10.0
    assert bot.oi_move_pct(100.0, 0.0) is None      # zero previous: no division
    assert bot.oi_move_pct(100.0, -5.0) is None     # negative previous: no division
    assert bot.oi_move_pct(float("nan"), 100.0) is None
    assert bot.oi_move_pct(100.0, float("nan")) is None
    assert bot.oi_move_pct(None, 100.0) is None     # None is not nan; guard it directly
    assert bot.oi_move_pct(100.0, None) is None


def test_previous_snapshots_legacy_file_without_venue_column():
    import pandas as pd
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "snap.csv"
        pd.DataFrame([("2026-12-31T18:00:00Z", "BTC", 0.01, 100.0, 1000.0)],
                     columns=["asof_utc", "symbol", "funding_pct", "price", "open_interest"]
                     ).to_csv(p, index=False)
        old = bot.SNAPSHOTS
        bot.SNAPSHOTS = p
        try:
            prev = bot.previous_snapshots("binanceusdm")  # no venue column: not filtered
            assert set(prev) == {"BTC"}
            assert prev["BTC"]["open_interest"] == 1000.0
        finally:
            bot.SNAPSHOTS = old


def test_empty_funding_time_is_not_scorable():
    # An empty funding_datetime parses to None, and main's loop counts that as
    # not-scorable rather than scoring it. The loop itself is not factored out;
    # this pins the branch determinant.
    assert bot.iso_ms("") is None
    assert bot.iso_ms(None) is None


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"ok  {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}: {e}")
    print(f"{len(fns) - failed}/{len(fns)} passed")
    sys.exit(1 if failed else 0)
