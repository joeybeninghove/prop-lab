"""Rubber Band on MNQ (its market) and MES, 2016 to the end of the data, with the window
(18:00-16:00 New York), early closes and next-minute stops/targets. 2025 onward is the holdout.

Grid (48 per market): open at 18:00 / midnight / 09:30 x level step 0.15/0.25/0.35/0.50% x stop
40 ticks (the default) or 0.5/1/2 level steps; with `atr`, the stop is 1/2/3/4 x ATR(14) of 5-minute
bars instead.

    python scripts/rubber_band_sweep.py [ticks|atr] [data/] [results/]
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
from proplab import rubber_band as rb  # noqa: E402

MARKETS = {"MNQ": ("NQ", 0.25, 0.50), "MES": ("ES", 0.25, 1.25)}
ANCHORS = ("session", "midnight", "new_york")
STEPS = (0.15, 0.25, 0.35, 0.50)
STOPS = {"ticks": (("ticks", 40), ("steps", 0.5), ("steps", 1.0), ("steps", 2.0)),
         "atr": (("atr", 1.0), ("atr", 2.0), ("atr", 3.0), ("atr", 4.0))}
HOLDOUT = 2025


def job(spec):
    market, anchor, data_dir, mode = spec
    root, tick, value = MARKETS[market]
    minutes = data.load(root, data_dir)
    rows = []
    for step, (kind, stop) in itertools.product(STEPS, STOPS[mode]):
        params = rb.Params(anchor=anchor, step_pct=step, stop_ticks=stop if kind == "ticks" else None,
                           stop_steps=stop if kind == "steps" else None, stop_atr=stop if kind == "atr" else None)
        trades = rb.run(minutes, tick, value, params)
        days = trades.groupby("day").net.sum()
        days.index = pd.to_datetime(days.index)
        year = pd.to_datetime(trades["day"]).dt.year
        row = {"market": market, "anchor": anchor, "step_pct": step, "stop": f"{stop} {kind}"}
        for label, mask, dmask in (("in", year < HOLDOUT, days.index.year < HOLDOUT), ("out", year >= HOLDOUT, days.index.year >= HOLDOUT)):
            t, d = trades[mask], days[dmask]
            wins, losses = t.net[t.net > 0].sum(), -t.net[t.net <= 0].sum()
            eq = d.cumsum()
            row |= {f"{label}_trades": len(t), f"{label}_net": round(float(t.net.sum()), 2),
                    f"{label}_pf": round(float(wins / losses), 3) if losses > 0 else None,
                    f"{label}_win": round(float((t.net > 0).mean()), 3) if len(t) else None,
                    f"{label}_max_dd": round(float((eq.cummax().clip(lower=0) - eq).max()), 2) if len(d) else 0.0,
                    f"{label}_worst_day": round(float(d.min()), 2) if len(d) else 0.0}
        yearly = trades.groupby(year).net.sum()
        row |= {f"y{y}": round(float(v), 2) for y, v in yearly.items()}
        row["green_years_in"] = int((yearly[yearly.index < HOLDOUT] > 0).sum())
        rows.append(row)
    return rows


def main(mode="ticks", data_dir="data", out_dir="results"):
    started = time.time()
    with ProcessPoolExecutor() as pool:
        rows = [r for batch in pool.map(job, [(m, a, data_dir, mode) for m in MARKETS for a in ANCHORS]) for r in batch]
    df = pd.DataFrame(rows)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    df.to_csv(Path(out_dir) / ("rubber_band_sweep.csv" if mode == "ticks" else f"rubber_band_sweep_{mode}.csv"), index=False)
    print(f"{len(df)} runs in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main(*sys.argv[1:])
