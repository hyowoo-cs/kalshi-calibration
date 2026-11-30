import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from analyze import calibration_table, wilson  # noqa: E402
from fetch_data import parse_candles, parse_market  # noqa: E402


def test_parse_market_fields():
    m = {"ticker": "KXHIGHNY-26NOV28-T59", "event_ticker": "KXHIGHNY-26NOV28", "open_time": "2026-11-27T15:00:00Z",
         "close_time": "2026-11-29T06:00:00Z", "result": "no", "volume_fp": "552.98", "strike_type": "greater",
         "floor_strike": 59, "yes_sub_title": "60° or above"}
    row = parse_market("KXHIGHNY", m)
    assert row["volume"] == 552.98 and row["result"] == "no" and row["cap_strike"] is None


def test_parse_candles_handles_missing_trades():
    payload = {"candlesticks": [
        {"end_period_ts": 1, "yes_bid": {"close_dollars": "0.40"}, "yes_ask": {"close_dollars": "0.44"},
         "price": {"close_dollars": "0.42"}, "volume_fp": "10.00"},
        {"end_period_ts": 2, "yes_bid": {"close_dollars": "0.41"}, "yes_ask": {"close_dollars": "0.45"},
         "price": {"previous_dollars": "0.42"}, "volume_fp": "0.00"},  # hour with no trades
    ]}
    rows = parse_candles("T", payload)
    assert rows[0]["last"] == 0.42 and rows[1]["last"] is None and rows[1]["yes_bid"] == 0.41


def test_wilson_interval_contains_estimate():
    lo, hi = wilson(30, 100)
    assert lo < 0.30 < hi and 0 <= lo and hi <= 1


def test_calibration_table_buckets():
    df = pd.DataFrame({"p": [0.05, 0.07, 0.95, 0.92], "y": [0, 0, 1, 1]})
    tab = calibration_table(df)
    assert tab["n"].sum() == 4 and set(tab["yes_rate"]) == {0.0, 1.0}
