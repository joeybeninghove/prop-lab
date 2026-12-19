"""London Sweep (Bullpen's rules) over a small grid on MNQ and MES, 2016 to the end of the data.
2025 onward is the holdout.

Grid: bars 1/2/3/5 minutes x max attempts a day (no limit, 1, 2) x gap window (after the sweep,
since 08:00) x smallest gap 4 or 16 ticks: 48 settings per market. Every run uses CME early closes
and the 16:00 risk flatten; no 09:30-15:45 entry window (the strategy trades from 08:00, so its
account's window must open earlier).

    python scripts/london_sweep_sweep.py [data/] [results/]
"""
from __future__ import annotations

import itertools
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from proplab import data  # noqa: E402
from proplab.backtest import MES, MNQ, Bars, ReplaySettings, ny_minutes, run, stats  # noqa: E402
from proplab.london_sweep import LondonSweep, Params  # noqa: E402

MARKETS = {"MNQ": ("NQ", MNQ), "MES": ("ES", MES)}
BARS = (60, 120, 180, 300)
ATTEMPTS = (None, 1, 2)
WINDOWS = ("after_sweep", "since_ny_start")
MIN_GAPS = (4, 16)
HOLDOUT = 2025
YEARS = range(2016, 2027)


def day_bars(root: str, data_dir: str):
    """1-minute bars from 00:00 to 17:00 New York: nothing trades outside them."""
    df = data.load(root, data_dir)
    minute = ny_minutes(df.index.as_unit("ns").asi8 // 10**9)
    return df[minute < 17 * 60]


def summarize(trades, labels):
    exit_year = pd.to_datetime([t.exit_time for t in trades], unit="s", utc=True).tz_convert("America/New_York").year
    row = dict(labels)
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
    days = pd.Series([t.net for t in trades], index=pd.to_datetime([t.exit_time for t in trades], unit="s", utc=True)
                     .tz_convert("America/New_York").date).groupby(level=0).sum()
    row["worst_day"] = round(float(days.min()), 2) if len(days) else None
    row["median_risk"] = round(float(pd.Series([t.risk_per_contract for t in trades]).median()), 2) if trades else None
    return row


def one_bar_size(job):
    micro, bar_seconds, data_dir = job
    root, contract = MARKETS[micro]
    bars = Bars.from_minutes(day_bars(root, data_dir), bar_seconds)
    rows = []
    for attempts, window, gap in itertools.product(ATTEMPTS, WINDOWS, MIN_GAPS):
        params = Params(bar_seconds=bar_seconds, max_attempts=attempts, gap_window=window, min_gap_ticks=gap)
        trades = run(LondonSweep(params, contract.tick_size), contract, bars, ReplaySettings(holiday_closes=True)).trades
        rows.append(summarize(trades, {"market": micro, "bar_min": bar_seconds // 60, "max_attempts": attempts or 0,
                                       "gap_window": window, "min_gap_ticks": gap}))
    return rows


def main(data_dir="data", out_dir="results"):
    started = time.time()
    jobs = [(m, b, data_dir) for m in MARKETS for b in BARS]
    with ProcessPoolExecutor() as pool:
        rows = [r for batch in pool.map(one_bar_size, jobs) for r in batch]
    df = pd.DataFrame(rows)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "london_sweep_sweep.csv", index=False)
    print(f"{len(df)} runs in {time.time() - started:.0f}s")
    return df


if __name__ == "__main__":
    main(*sys.argv[1:])
