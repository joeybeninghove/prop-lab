"""Fibonacci retracement entries (`proplab/fib.py`) against non-Fibonacci control levels, on MNQ and
MES, 2016 to the end of the data; 2025 onward is the holdout.

Grid per market: bars 5/15 min x (reversal, minimum leg) (1, 4) / (1.5, 6) ATR x 14 levels (0.35-0.80
every 0.05, plus 0.382, 0.618, 0.65, 0.786) x stop past the leg's start or past 78.6% x target the
leg's end / 27.2% / 61.8% extension. The question is whether the Fibonacci levels beat their
neighbours, so results are compared level by level in R (net / risk to the stop).

    python scripts/fib_sweep.py [data/] [results/]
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

from proplab import data, fib  # noqa: E402

MARKETS = {"MNQ": ("NQ", 0.25, 0.5), "MES": ("ES", 0.25, 1.25)}
BARS = (5, 15)
SWINGS = ((1.0, 4.0), (1.5, 6.0))
LEVELS = (0.35, 0.382, 0.40, 0.45, 0.50, 0.55, 0.60, 0.618, 0.65, 0.70, 0.75, 0.786, 0.80)
FIBS = {0.382, 0.5, 0.618, 0.65, 0.786}
STOPS = ("100", "786")
TARGETS = ("end", "e27", "e618")
HOLDOUT = 2025


def job(spec):
    market, bar, (rev, leg), data_dir = spec
    root, tick, value = MARKETS[market]
    sw = fib.Swings(data.load(root, data_dir), bar, rev, leg)
    rows = []
    for level, stop, target in itertools.product(LEVELS, STOPS, TARGETS):
        if stop == "786" and level >= 0.75:
            continue
        t = sw.trades(level, stop, target, tick, value)
        if not len(t):
            continue
        yr = t.entry_time.dt.year.to_numpy()
        r = (t.net / t.risk).to_numpy()
        row = {"market": market, "bar_min": bar, "reversal": rev, "min_leg": leg, "level": level, "fib": level in FIBS,
               "stop": stop, "target": target, "trades": len(t)}
        for lbl, m in (("in", yr < HOLDOUT), ("out", yr >= HOLDOUT)):
            g = t.net.to_numpy()[m]
            row |= {f"{lbl}_trades": int(m.sum()), f"{lbl}_net": round(float(g.sum()), 2),
                    f"{lbl}_pf": round(float(g[g > 0].sum() / -g[g < 0].sum()), 3) if (g < 0).any() else None,
                    f"{lbl}_r": round(float(r[m].mean()), 4) if m.any() else None,
                    f"{lbl}_win": round(float((g > 0).mean()), 3) if m.any() else None}
        by = pd.Series(t.net.to_numpy()).groupby(yr).sum()
        row["green_years"] = int((by > 0).sum())
        row["t_r"] = round(float(r.mean() / r.std() * np.sqrt(len(r))), 2)
        rows.append(row)
    return rows


def main(data_dir="data", out_dir="results"):
    started = time.time()
    data_dir = str(Path(data_dir).resolve())
    specs = [(m, b, s, data_dir) for m in MARKETS for b in BARS for s in SWINGS]
    with ProcessPoolExecutor(max_tasks_per_child=1) as pool:
        rows = [r for batch in pool.map(job, specs) for r in batch]
    df = pd.DataFrame(rows)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    df.to_csv(Path(out_dir) / "fib_sweep.csv", index=False)
    print(f"{len(df)} runs in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main(*sys.argv[1:])
