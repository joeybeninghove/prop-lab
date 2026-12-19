"""Fast mean reversion (Carver's Strategy 26) on MES, MNQ and MGC, 2016 to the end of the data.

- Bullpen's version (flat every day, for Topstep): A 1/2 x stop 1 step / 2 steps / none x hours
  09:30-15:55 or 18:00-15:55 New York.
- Carver's own rules (held overnight, no stop), A 1/2/4, for reference.

Limits fill only when a 1-minute bar trades through them; $0.61 a side; market orders a tick.
2025 onward is the holdout.

    python scripts/carver_sweep.py [data/] [results/]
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

from proplab import carver, data  # noqa: E402

MARKETS = {"MES": ("ES", carver.MES), "MNQ": ("NQ", carver.MNQ), "MGC": ("GC", carver.MGC)}
HOLDOUT = 2025


def describe(days: pd.Series, fills, label_mask) -> dict:
    out = {}
    for label, d in (("in", days[days.index.year < HOLDOUT]), ("out", days[days.index.year >= HOLDOUT])):
        equity = d.cumsum()
        out |= {f"{label}_net": round(float(d.sum()), 2),
                f"{label}_sharpe": round(float(d.mean() / d.std() * np.sqrt(252)), 2) if d.std() > 0 else None,
                f"{label}_max_dd": round(float((equity.cummax().clip(lower=0) - equity).max()), 2),
                f"{label}_worst_day": round(float(d.min()), 2),
                f"{label}_green_days": round(float((d > 0).sum() / max(1, (d != 0).sum())), 3)}
    years = days.groupby(days.index.year).sum()
    out |= {f"y{y}": round(float(v), 2) for y, v in years.items()}
    out["green_years_in"] = int((years[years.index < HOLDOUT] > 0).sum())
    out["orders"] = len(fills)
    return out


def job(spec):
    market, version, a, stop, start, data_dir = spec
    root, micro = MARKETS[market]
    minutes = data.load(root, data_dir)
    if version == "carver":
        result = carver.run_carver(minutes, micro, a)
    else:
        result = carver.run(minutes, micro, carver.Params(average_position=a, stop_steps=stop, window_start=start))
    row = {"market": market, "version": version, "A": a, "stop_steps": stop if stop is not None else "none",
           "hours": f"{start[0]:02d}:{start[1]:02d}-15:55" if version == "bullpen" else "all day and night"}
    return row | describe(result.days, result.fills, None)


def main(data_dir="data", out_dir="results"):
    started = time.time()
    specs = [(m, "bullpen", a, s, h, data_dir) for m in MARKETS for a in (1, 2) for s in (1.0, 2.0, None) for h in ((9, 30), (18, 0))]
    specs += [(m, "carver", a, None, (18, 0), data_dir) for m in MARKETS for a in (1, 2, 4)]
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(job, specs))
    df = pd.DataFrame(rows)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    df.to_csv(Path(out_dir) / "carver_sweep.csv", index=False)
    print(f"{len(df)} runs in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main(*sys.argv[1:])
