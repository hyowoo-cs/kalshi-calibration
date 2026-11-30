"""Calibration analysis of Kalshi daily-high-temperature markets.

For every settled market we read the market's quoted probability (mid of yes bid/ask)
at a fixed horizon before close, then ask: of all contracts priced near p, what fraction
actually resolved YES? A perfectly calibrated market lies on the diagonal.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATA = Path("data")
ASSETS = Path("assets")
HORIZONS_H = [24, 12, 6, 1]          # hours before close
MAX_SPREAD = 0.10                    # ignore quotes wider than 10 cents (illiquid)
BINS = np.linspace(0, 1, 11)         # 10 probability buckets


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    markets = pd.read_csv(DATA / "markets.csv")
    prices = pd.read_csv(DATA / "prices.csv")
    markets["close_ts"] = (pd.to_datetime(markets["close_time"], utc=True) - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)
    markets["y"] = (markets["result"] == "yes").astype(int)
    return markets, prices


def snapshot(markets: pd.DataFrame, prices: pd.DataFrame, hours: int) -> pd.DataFrame:
    """Latest quote at or before (close - hours) for each market."""
    p = prices.merge(markets[["ticker", "close_ts"]], on="ticker")
    p = p[p["ts"] <= p["close_ts"] - hours * 3600].dropna(subset=["yes_bid", "yes_ask"])
    last = p.sort_values("ts").groupby("ticker").tail(1)
    last = last[(last["yes_ask"] - last["yes_bid"] <= MAX_SPREAD) & (last["yes_ask"] > 0)]
    last["p"] = (last["yes_bid"] + last["yes_ask"]) / 2
    return markets.merge(last[["ticker", "p"]], on="ticker")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return np.nan, np.nan
    phat = k / n
    denom = 1 + z**2 / n
    centre = (phat + z**2 / (2 * n)) / denom
    half = z * np.sqrt(phat * (1 - phat) / n + z**2 / (4 * n**2)) / denom
    return centre - half, centre + half


def calibration_table(df: pd.DataFrame) -> pd.DataFrame:
    df = df.assign(bin=pd.cut(df["p"], BINS, include_lowest=True))
    rows = []
    for b, g in df.groupby("bin", observed=True):
        lo, hi = wilson(int(g["y"].sum()), len(g))
        rows.append({"bucket": str(b), "n": len(g), "mean_price": g["p"].mean(),
                     "yes_rate": g["y"].mean(), "ci_low": lo, "ci_high": hi})
    return pd.DataFrame(rows)


def brier(df: pd.DataFrame) -> float:
    return float(np.mean((df["p"] - df["y"]) ** 2))


def main() -> None:
    markets, prices = load()
    ASSETS.mkdir(exist_ok=True)
    summary = {"markets": int(len(markets)), "events": int(markets["event"].nunique()),
               "series": sorted(markets["series"].unique().tolist()),
               "first_close": markets["close_time"].min(), "last_close": markets["close_time"].max(),
               "yes_rate": round(markets["y"].mean(), 3), "horizons": {}}

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    ax = axes[0]
    ax.plot([0, 1], [0, 1], color="gray", lw=1, ls=":", label="perfect calibration")
    for h, marker in zip(HORIZONS_H, "osD^"):
        snap = snapshot(markets, prices, h)
        tab = calibration_table(snap)
        tab.to_csv(DATA / f"calibration_{h}h.csv", index=False)
        # base rate model: always predict the share of YES outcomes (a "no skill" benchmark)
        base = np.mean((snap["y"].mean() - snap["y"]) ** 2)
        summary["horizons"][f"{h}h"] = {
            "n": int(len(snap)), "brier": round(brier(snap), 4), "brier_base_rate": round(float(base), 4),
            "skill": round(1 - brier(snap) / base, 3),
            "low_prob_bucket": tab.iloc[0][["n", "mean_price", "yes_rate"]].round(3).to_dict(),
        }
        if h in (24, 12):
            err = [tab["yes_rate"] - tab["ci_low"], tab["ci_high"] - tab["yes_rate"]]
            ax.errorbar(tab["mean_price"], tab["yes_rate"], yerr=err, marker=marker, capsize=3,
                        label=f"{h}h before close (n={len(snap)})")
    ax.set(xlabel="market price (implied probability)", ylabel="observed YES frequency",
           title="Calibration of daily-high-temperature markets", xlim=(0, 1), ylim=(0, 1))
    ax.legend(fontsize=8)

    ax = axes[1]
    hs = HORIZONS_H[::-1]
    ax.plot(hs, [summary["horizons"][f"{h}h"]["brier"] for h in hs], "o-", label="market price")
    ax.plot(hs, [summary["horizons"][f"{h}h"]["brier_base_rate"] for h in hs], "s--", label="base-rate benchmark")
    ax.set(xlabel="hours before close", ylabel="Brier score (lower is better)",
           title="Forecast accuracy vs. time to close")
    ax.invert_xaxis()
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ASSETS / "calibration.png", dpi=160)

    # Do the brackets of one event add up to 100%? (sum of mids at 12h)
    snap12 = snapshot(markets, prices, 12)
    sums = snap12.groupby("event").agg(total=("p", "sum"), k=("p", "size"))
    full = sums[sums["k"] == markets.groupby("event").size().reindex(sums.index)]
    summary["event_price_sum_12h"] = {"events": int(len(full)), "median": round(float(full["total"].median()), 3),
                                      "mean": round(float(full["total"].mean()), 3)}

    (DATA / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
