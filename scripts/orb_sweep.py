"""Bullpen's ORB over a small grid on MNQ and MES, 2016 to the end of the data; 2025 onward is the
holdout. Range 5/15/30 minutes x stop at the other side or the midpoint x target 1/2/3 R or none
(held to the 15:50 flatten): 24 settings per market. 5-minute bars, no entries after 11:00, the
live 09:30-15:45 entry window, CME early closes and the 16:00 risk flatten.

    python scripts/orb_sweep.py [data/] [results/]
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
from proplab.backtest import LIVE_WINDOW, MES, MNQ, Bars, ReplaySettings, run, stats  # noqa: E402
from proplab.orb import ORB, Params  # noqa: E402

MARKETS = {"MNQ": ("NQ", MNQ), "MES": ("ES", MES)}
RANGES = (5, 15, 30)
STOPS = ("opposite", "midpoint")
TARGETS = (1.0, 2.0, 3.0, None)
HOLDOUT = 2025
YEARS = range(2016, 2027)


def one_market(job):
    micro, data_dir = job
    root, contract = MARKETS[micro]
    bars = Bars.from_minutes(data.load(root, data_dir), 300)
    settings = ReplaySettings(entry_window=LIVE_WINDOW, holiday_closes=True)
    rows = []
    for rng, stop, target in itertools.product(RANGES, STOPS, TARGETS):
        trades = run(ORB(Params(range_minutes=rng, stop=stop, target_r=target), contract.tick_size), contract, bars, settings).trades
        local = pd.to_datetime([t.exit_time for t in trades], unit="s", utc=True).tz_convert("America/New_York")
        row = {"market": micro, "range_min": rng, "stop": stop, "target_r": target or 0}
        for label, mask in (("in", local.year < HOLDOUT), ("out", local.year >= HOLDOUT)):
            s = stats([t for t, m in zip(trades, mask) if m])
            row |= {f"{label}_trades": s["trades"], f"{label}_net": round(s["net"], 2),
                    f"{label}_pf": None if s["profit_factor"] is None else round(s["profit_factor"], 3),
                    f"{label}_win": None if s["win_rate"] is None else round(s["win_rate"], 3),
                    f"{label}_dd": round(s["max_drawdown"], 2)}
        nets = pd.Series([t.net for t in trades], index=local.year).groupby(level=0).sum()
        for y in YEARS:
            row[f"y{y}"] = round(float(nets.get(y, 0.0)), 2)
        row["green_years_in"] = int(sum(nets.get(y, 0.0) > 0 for y in YEARS if y < HOLDOUT))
        risk = pd.Series([t.risk_per_contract for t in trades], index=local.year)
        row["median_risk_2016"] = round(float(risk[risk.index == 2016].median()), 2)
        row["median_risk_2026"] = round(float(risk[risk.index == 2026].median()), 2)
        row["worst_day"] = round(float(pd.Series([t.net for t in trades], index=local.date).groupby(level=0).sum().min()), 2)
        rows.append(row)
    return rows


def main(data_dir="data", out_dir="results"):
    started = time.time()
    with ProcessPoolExecutor() as pool:
        rows = [r for batch in pool.map(one_market, [(m, data_dir) for m in MARKETS]) for r in batch]
    df = pd.DataFrame(rows)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    df.to_csv(Path(out_dir) / "orb_sweep.csv", index=False)
    print(f"{len(df)} runs in {time.time() - started:.0f}s")
    return df


if __name__ == "__main__":
    main(*sys.argv[1:])
