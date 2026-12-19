"""Blitz with the live rules (09:30-15:45 New York entry window, CME early closes, the 16:00
flatten) over a small grid: bar size x stop x target, on MNQ and MES, 2016 to the end of the
data. 2025 onward is the holdout. Cooldown 5 (Bullpen's default) throughout.

- `ticks` (default): stop 20/40/60/80 ticks x target 1/2/3 R, spread 15 ticks.
- `atr`: stop 1/1.5/2/3 ATR(14) x target 1/2/3 R x spread 0.5/1/2 ATR.

    python scripts/blitz_sweep.py [ticks|atr] [data/] [results/]
"""
from __future__ import annotations

import itertools
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from proplab import data  # noqa: E402
from proplab.backtest import LIVE_WINDOW, MES, MNQ, Bars, ReplaySettings, run, stats  # noqa: E402
from proplab.blitz import ATR, Blitz, BlitzParams  # noqa: E402

MARKETS = {"MNQ": ("NQ", MNQ), "MES": ("ES", MES)}
BARS = (180, 300, 600, 900)
STOPS = (20, 40, 60, 80)
TARGET_R = (1, 2, 3)
STOP_ATRS = (1, 1.5, 2, 3)
SPREAD_ATRS = (0.5, 1, 2)


def grid(mode, bar_seconds):
    """(params, labels) for every setting of one bar size."""
    if mode == "ticks":
        for stop, r in itertools.product(STOPS, TARGET_R):
            yield (BlitzParams(bar_seconds=bar_seconds, stop_ticks=stop, take_profit_ticks=stop * r),
                   {"stop_ticks": stop, "target_r": r})
    else:
        for stop, r, spread in itertools.product(STOP_ATRS, TARGET_R, SPREAD_ATRS):
            yield (BlitzParams(bar_seconds=bar_seconds, stop_mode=ATR, stop_atr=stop, target_r=r, spread_atr=spread),
                   {"stop_atr": stop, "target_r": r, "spread_atr": spread})
HOLDOUT = 2025
YEARS = range(2016, 2027)


def one_bar_size(job):
    micro, bar_seconds, data_dir, mode = job
    root, contract = MARKETS[micro]
    minutes = data.load(root, data_dir)
    bars = Bars.from_minutes(minutes, bar_seconds)
    rows = []
    for params, labels in grid(mode, bar_seconds):
        warm = int(bars.start[0]) + params.lookback_days * 86_400
        settings = ReplaySettings(warm_up_until=warm, entry_window=LIVE_WINDOW, holiday_closes=True)
        trades = run(Blitz(params, contract.tick_size), contract, bars, settings).trades
        exit_year = pd.to_datetime([t.exit_time for t in trades], unit="s", utc=True).tz_convert("America/New_York").year
        row = {"market": micro, "bar_min": bar_seconds // 60} | labels
        for label, mask in (("in", exit_year < HOLDOUT), ("out", exit_year >= HOLDOUT)):
            s = stats([t for t, m in zip(trades, mask) if m])
            row |= {f"{label}_trades": s["trades"], f"{label}_net": round(s["net"], 2),
                    f"{label}_pf": None if s["profit_factor"] is None else round(s["profit_factor"], 3),
                    f"{label}_win": None if s["win_rate"] is None else round(s["win_rate"], 3),
                    f"{label}_dd": round(s["max_drawdown"], 2)}
        nets = pd.Series([t.net for t in trades], index=exit_year).groupby(level=0).sum()
        for y in YEARS:
            row[f"y{y}"] = round(float(nets.get(y, 0.0)), 2)
        row["green_years_in"] = int(sum(nets.get(y, 0.0) > 0 for y in YEARS if y < HOLDOUT))
        risk = pd.Series([t.risk_per_contract for t in trades], index=exit_year)
        row["median_risk"] = round(float(risk.median()), 2) if len(risk) else None
        row["median_risk_2016"] = round(float(risk[risk.index == 2016].median()), 2) if (risk.index == 2016).any() else None
        row["median_risk_2026"] = round(float(risk[risk.index == 2026].median()), 2) if (risk.index == 2026).any() else None
        rows.append(row)
    return rows


def main(mode="ticks", data_dir="data", out_dir="results"):
    started = time.time()
    jobs = [(m, b, data_dir, mode) for m in MARKETS for b in BARS]
    with ProcessPoolExecutor() as pool:
        rows = [r for batch in pool.map(one_bar_size, jobs) for r in batch]
    df = pd.DataFrame(rows)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / ("blitz_sweep.csv" if mode == "ticks" else f"blitz_sweep_{mode}.csv"), index=False)
    print(f"{len(df)} runs in {time.time() - started:.0f}s")
    return df


if __name__ == "__main__":
    main(*sys.argv[1:])
