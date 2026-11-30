"""Download settled Kalshi daily-high-temperature markets and their hourly price history.

Uses only Kalshi's public, unauthenticated market-data endpoints:
  GET /markets?series_ticker=...&status=settled
  GET /series/{series}/markets/{ticker}/candlesticks
Outputs:
  data/markets.csv  one row per settled market
  data/prices.csv   one row per (market, hour) with yes bid / yes ask / last trade
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

BASE = "https://api.elections.kalshi.com/trade-api/v2"
DEFAULT_SERIES = ["KXHIGHNY", "KXHIGHCHI", "KXHIGHMIA", "KXHIGHAUS"]


def _get(session: requests.Session, url: str, params: dict | None = None, retries: int = 4) -> dict:
    for attempt in range(retries):
        r = session.get(url, params=params, timeout=30)
        if r.status_code == 429:  # rate limited: back off and retry
            time.sleep(2 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"rate-limited too many times: {url}")


def to_float(x):
    return None if x is None else float(x)


def parse_market(series: str, m: dict) -> dict:
    return {
        "series": series,
        "ticker": m["ticker"],
        "event": m["event_ticker"],
        "open_time": m["open_time"],
        "close_time": m["close_time"],
        "result": m["result"],
        "volume": to_float(m.get("volume_fp")),
        "strike_type": m.get("strike_type"),
        "floor_strike": m.get("floor_strike"),
        "cap_strike": m.get("cap_strike"),
        "label": m.get("yes_sub_title"),
    }


def parse_candles(ticker: str, payload: dict) -> list[dict]:
    rows = []
    for c in payload.get("candlesticks", []):
        rows.append({
            "ticker": ticker,
            "ts": c["end_period_ts"],
            "yes_bid": to_float((c.get("yes_bid") or {}).get("close_dollars")),
            "yes_ask": to_float((c.get("yes_ask") or {}).get("close_dollars")),
            "last": to_float((c.get("price") or {}).get("close_dollars")),
            "volume": to_float(c.get("volume_fp")),
        })
    return rows


def list_settled_markets(session, series: str, since: datetime) -> list[dict]:
    out, cursor = [], None
    while True:
        params = {"series_ticker": series, "status": "settled", "limit": 1000}
        if cursor:
            params["cursor"] = cursor
        page = _get(session, f"{BASE}/markets", params)
        for m in page.get("markets", []):
            if datetime.fromisoformat(m["close_time"].replace("Z", "+00:00")) >= since:
                out.append(parse_market(series, m))
        cursor = page.get("cursor")
        if not cursor or not page.get("markets"):
            return out


def hourly_prices(session, market: dict) -> list[dict]:
    to_ts = lambda s: int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())
    payload = _get(
        session,
        f"{BASE}/series/{market['series']}/markets/{market['ticker']}/candlesticks",
        {"start_ts": to_ts(market["open_time"]), "end_ts": to_ts(market["close_time"]), "period_interval": 60},
    )
    return parse_candles(market["ticker"], payload)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", nargs="+", default=DEFAULT_SERIES)
    ap.add_argument("--days", type=int, default=120, help="look-back window in days")
    args = ap.parse_args()

    since = datetime.now(timezone.utc) - timedelta(days=args.days)
    session = requests.Session()

    markets = [m for s in args.series for m in list_settled_markets(session, s, since)]
    print(f"{len(markets)} settled markets")

    prices = []
    for i, m in enumerate(markets, 1):
        prices.extend(hourly_prices(session, m))
        if i % 100 == 0:
            print(f"  price history: {i}/{len(markets)}")
        time.sleep(0.1)

    pd.DataFrame(markets).to_csv("data/markets.csv", index=False)
    pd.DataFrame(prices).to_csv("data/prices.csv", index=False)
    print("saved data/markets.csv and data/prices.csv")


if __name__ == "__main__":
    main()
