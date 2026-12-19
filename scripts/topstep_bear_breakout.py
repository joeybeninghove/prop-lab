"""Buying the day after a bearish breakout (`proplab.day_types.after_type`) through Topstep's 50K
Combine and XFA, alone and as the first claim on an account that otherwise runs overnight drift
and ORB 15: on those days the others stand aside, so one position at a time. Same plans, sizing and
coin-flip baselines as `scripts/topstep_strategies.py` (360 plans per strategy).

    python scripts/topstep_bear_breakout.py [data/] [results/]
"""
from __future__ import annotations

import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import topstep_strategies as base  # noqa: E402
from proplab import data, day_types  # noqa: E402
from proplab.trade_days import TradeDays  # noqa: E402

AFTER = {  # name -> (root, micro tick, tick value, stop, target)
    "after:MNQ:0.25:none": ("NQ", 0.25, 0.5, 0.25, None),
    "after:MNQ:0.5:none": ("NQ", 0.25, 0.5, 0.5, None),
    "after:MNQ:0.5:1.0": ("NQ", 0.25, 0.5, 0.5, 1.0),
    "after:MNQ:1.0:none": ("NQ", 0.25, 0.5, 1.0, None),
    "after:MES:0.5:none": ("ES", 0.25, 1.25, 0.5, None),
}

STRATEGIES = {
    "After bear breakout MNQ, stop 0.25 range": ["after:MNQ:0.25:none"],
    "After bear breakout MNQ, stop 0.5 range": ["after:MNQ:0.5:none"],
    "After bear breakout MNQ, stop 0.5, target 1 range": ["after:MNQ:0.5:1.0"],
    "After bear breakout MNQ, stop 1 range": ["after:MNQ:1.0:none"],
    "After bear breakout MES, stop 0.5 range": ["after:MES:0.5:none"],
    "After bear breakout (0.5) + overnight MNQ (stop 1)": ["after:MNQ:0.5:none", "overnight:MNQ:1.0:none"],
    "After bear breakout (0.5) + overnight (stop 1) + ORB 15": ["after:MNQ:0.5:none", "overnight:MNQ:1.0:none", "orb:MNQ:15"],
    "Overnight MNQ (stop 1) + ORB 15": ["overnight:MNQ:1.0:none", "orb:MNQ:15"],
    "Coin flip seed 1": ["coin:1"],
    "Coin flip seed 2": ["coin:2"],
    "Coin flip seed 3": ["coin:3"],
}


def build(name, data_dir):
    if name not in AFTER:
        return base.build(name, data_dir)
    path = base.CACHE / f"{name}.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    root, tick, value, stop, target = AFTER[name]
    df = day_types.after_type(data.load(root, data_dir), tick, value, stop_range=stop, target_range=target)
    df["entry_time"] = pd.DatetimeIndex(df["entry_time"]).tz_convert("UTC")
    path.write_bytes(pickle.dumps(df))
    return df


def days_for(label, data_dir):
    names = STRATEGIES[label]
    frames = [build(n, data_dir) for n in names]
    first = frames[0]
    if names[0] in AFTER and len(frames) > 1:  # the others stand aside on its days
        taken = np.unique(first["day"].to_numpy("datetime64[D]"))
        frames = [first] + [f[~np.isin(f["day"].to_numpy("datetime64[D]"), taken)] for f in frames[1:]]
    df = pd.concat(frames, ignore_index=True)
    if not pd.api.types.is_integer_dtype(df["entry_time"]):
        df["entry_time"] = pd.to_datetime(df["entry_time"], utc=True)
    return TradeDays(df, base.calendar(data_dir).dates)


def main(data_dir="data", out_dir="results"):
    started = time.time()
    base.CACHE.mkdir(parents=True, exist_ok=True)
    data_dir = str(Path(data_dir).resolve())
    base.calendar(data_dir)
    base.STRATEGIES = STRATEGIES
    base.days_for = days_for
    names = sorted({n for v in STRATEGIES.values() for n in v})
    with ProcessPoolExecutor(max_tasks_per_child=1) as pool:
        list(pool.map(build, names, [data_dir] * len(names)))
    for name in names:
        df = build(name, data_dir)
        print(f"  {name}: {len(df)} trades, net/contract ${df.net.sum():,.0f}, median risk ${df.risk.median():.0f}")
    with ProcessPoolExecutor(max_tasks_per_child=1, initializer=_patch) as pool:
        rows = [r for batch in pool.map(base.job, [(label, data_dir) for label in STRATEGIES]) for r in batch]
    df = pd.DataFrame(rows)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    df.round(3).to_csv(out / "topstep_bear_breakout.csv", index=False)
    print(f"{len(df)} plans in {time.time() - started:.0f}s")


def _patch():
    base.STRATEGIES = STRATEGIES
    base.days_for = days_for


if __name__ == "__main__":
    main(*sys.argv[1:])
