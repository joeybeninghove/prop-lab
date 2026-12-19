"""ICT models (`proplab/ict.py`) over small grids on MNQ and MES, 2016 to the end of the data;
2025 onward is the holdout.

- Silver Bullet: smallest gap 0 / 0.02 / 0.05 x expected range x entry at the gap's edge or middle
  x target 1/2/3 R or the range's other side (24).
- First presented FVG: smallest gap x entry x target 1/2/3 R (18).
- Power of 3: London 02:00-05:00 or 00:00-05:00 x target 1/2/3 R or Asia's other side (8).

    python scripts/ict_sweep.py [data/] [results/]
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
from proplab import ict  # noqa: E402

MARKETS = {"MNQ": ("NQ", ict.MNQ), "MES": ("ES", ict.MES)}
HOLDOUT = 2025
GAPS = (0.0, 0.02, 0.05)
ENTRIES = ("edge", "mid")


def grid(model):
    if model == "silver_bullet":
        for g, e, t in itertools.product(GAPS, ENTRIES, ("1", "2", "3", "liq")):
            yield {"min_gap": g, "entry_at": e, "target": t}
    elif model == "first_fvg":
        for g, e, t in itertools.product(GAPS, ENTRIES, ("1", "2", "3")):
            yield {"min_gap": g, "entry_at": e, "target": t}
    else:
        for w, t in itertools.product(((120, 300), (0, 300)), ("1", "2", "3", "liq")):
            yield {"london": w, "target": t}


def job(spec):
    market, model, data_dir = spec
    root, micro = MARKETS[market]
    days = ict.Days(data.load(root, data_dir))
    rows = []
    for params in grid(model):
        df = getattr(ict, model)(days, micro, **params)
        yr = pd.DatetimeIndex(df.day).year
        row = {"market": market, "model": model, **{k: str(v) for k, v in params.items()}}
        for lbl, m in (("in", yr < HOLDOUT), ("out", yr >= HOLDOUT)):
            g = df[m]
            wins, losses = g.net[g.net > 0].sum(), -g.net[g.net < 0].sum()
            row |= {f"{lbl}_trades": len(g), f"{lbl}_net": round(g.net.sum(), 2),
                    f"{lbl}_pf": round(wins / losses, 3) if losses else None, f"{lbl}_win": round((g.net > 0).mean(), 3)}
        by = df.net.groupby(yr).sum()
        row["green_years"] = int((by > 0).sum())
        row["years"] = len(by)
        eq = df.net.cumsum()
        row["max_dd"] = round(float((eq - eq.cummax()).min()), 2) if len(eq) else 0
        row["median_risk"] = round(float(df.risk.median()), 2) if len(df) else None
        rows.append(row)
    return rows


def main(data_dir="data", out_dir="results"):
    started = time.time()
    specs = [(m, model, data_dir) for m in MARKETS for model in ("silver_bullet", "first_fvg", "power_of_three")]
    with ProcessPoolExecutor() as pool:
        rows = [r for batch in pool.map(job, specs) for r in batch]
    df = pd.DataFrame(rows)
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    df.to_csv(Path(out_dir) / "ict_sweep.csv", index=False)
    print(f"{len(df)} runs in {time.time() - started:.0f}s")
    return df


if __name__ == "__main__":
    main(*sys.argv[1:])
