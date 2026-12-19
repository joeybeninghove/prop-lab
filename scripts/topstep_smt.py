"""SMT divergence (`proplab.smt`, swept in `scripts/smt_sweep.py`) through Topstep's 50K Combine and
XFA, alone and on one account with overnight drift, ORB 15 and the day after a bear breakout. Same
plans, sizing and coin-flip baselines as `scripts/topstep_strategies.py` (360 plans per strategy).

One position at a time: overnight drift is out by 09:30, before any day trade; ORB and SMT can both
fire in the same session, so they are taken in the order they enter and a trade that would enter
while the other is still open is skipped. The bear-breakout day trade is known the evening before,
so on its days the others stand aside (as in `scripts/topstep_bear_breakout.py`).

SMT settings taken through (four of the sweep's 360, not only its best): prior-day levels;
nq_led lag 30, stop 0.35 range, 2 R (the sweep's top t); es_led lag 15, stop 0.35 range, no target
(the scan's headline, with a stop); both, lag 15 and 30, stop 0.5 / 0.35 range, no target.

    python scripts/topstep_smt.py [data/] [results/]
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

import topstep_bear_breakout as bear  # noqa: E402
import topstep_strategies as base  # noqa: E402
from proplab import data, smt  # noqa: E402
from proplab.backtest import LIVE_WINDOW, MNQ, Bars, ReplaySettings, run  # noqa: E402
from proplab.orb import ORB, Params as ORBParams  # noqa: E402
from proplab.trade_days import TradeDays, from_replay  # noqa: E402

SMT = {  # name -> (ref, lag, mode, stop, target R)
    "smt:nq30": ("prior", 30, "nq_led", 0.35, 2.0),
    "smt:es15": ("prior", 15, "es_led", 0.35, None),
    "smt:both15": ("prior", 15, "both", 0.5, None),
    "smt:both30": ("prior", 30, "both", 0.35, None),
}
ON, ORB15, AFTER = "overnight:MNQ:1.0:none", "orbx:MNQ:15", "after:MNQ:0.5:none"

STRATEGIES = {
    "SMT nq_led 30, stop 0.35, 2R": ["smt:nq30"],
    "SMT es_led 15, stop 0.35": ["smt:es15"],
    "SMT both 15, stop 0.5": ["smt:both15"],
    "SMT both 30, stop 0.35": ["smt:both30"],
    "Overnight + SMT both 15": [ON, "smt:both15"],
    "Overnight + SMT nq_led 30": [ON, "smt:nq30"],
    "Overnight + ORB 15": [ON, ORB15],
    "Overnight + ORB 15 + SMT both 15": [ON, ORB15, "smt:both15"],
    "Overnight + ORB 15 + SMT nq_led 30": [ON, ORB15, "smt:nq30"],
    "Bear breakout + overnight + ORB 15": [AFTER, ON, ORB15],
    "Bear breakout + overnight + ORB 15 + SMT both 15": [AFTER, ON, ORB15, "smt:both15"],
    "Bear breakout + overnight + SMT both 15": [AFTER, ON, "smt:both15"],
    "Coin flip seed 1": ["coin:1"],
    "Coin flip seed 2": ["coin:2"],
    "Coin flip seed 3": ["coin:3"],
}


def build(name, data_dir):
    path = base.CACHE / f"{name}.pkl"
    if name in SMT or name == ORB15:
        if path.exists():
            return pickle.loads(path.read_bytes())
    if name in SMT:
        days_path = base.CACHE / "smt_days.pkl"
        if days_path.exists():
            days = pickle.loads(days_path.read_bytes())
        else:
            days = smt.Days(data.load("NQ", data_dir), data.load("ES", data_dir))
            days_path.write_bytes(pickle.dumps(days))
        ref, lag, mode, stop, target = SMT[name]
        df = days.trades(ref, lag, mode, stop, target, MNQ.tick_size, MNQ.tick_value)
        df["day"] = df["day"].to_numpy("datetime64[D]")
    elif name == ORB15:  # ORB 15 again, with its exit times
        bars = Bars.from_minutes(data.load("NQ", data_dir), 300)
        settings = ReplaySettings(entry_window=LIVE_WINDOW, holiday_closes=True)
        strat = ORB(ORBParams(range_minutes=15, stop="opposite", target_r=2.0), MNQ.tick_size)
        df = from_replay(run(strat, MNQ, bars, settings).frame(), MNQ.tick_value)
        for c in ("entry_time", "exit_time"):
            df[c] = pd.to_datetime(df[c], utc=True)
    else:
        return bear.build(name, data_dir)
    path.write_bytes(pickle.dumps(df))
    return df


def one_at_a_time(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Day trades (with exit times) in entry order, skipping one that enters before the last exits."""
    df = pd.concat(frames, ignore_index=True).sort_values("entry_time", kind="stable")
    keep, busy_until = [], None
    for et, xt in zip(df["entry_time"], df["exit_time"]):
        ok = busy_until is None or et >= busy_until
        keep.append(ok)
        if ok:
            busy_until = xt
    return df[np.array(keep)]


def days_for(label, data_dir):
    names = STRATEGIES[label]
    frames = {n: build(n, data_dir) for n in names}
    for f in frames.values():
        if not pd.api.types.is_integer_dtype(f["entry_time"]):
            f["entry_time"] = pd.to_datetime(f["entry_time"], utc=True)
    taken = None
    if AFTER in frames:  # the others stand aside on its days
        taken = np.unique(frames[AFTER]["day"].to_numpy("datetime64[D]"))
    parts = []
    for n, f in frames.items():
        if taken is not None and n != AFTER:
            f = f[~np.isin(f["day"].to_numpy("datetime64[D]"), taken)]
        frames[n] = f
    day_trades = [frames[n] for n in names if n in SMT or n == ORB15]
    if len(day_trades) > 1:
        parts.append(one_at_a_time(day_trades))
    else:
        parts += day_trades
    parts += [frames[n] for n in names if not (n in SMT or n == ORB15)]
    df = pd.concat([p[["day", "entry_time", "net", "risk"]] for p in parts], ignore_index=True)
    return TradeDays(df, base.calendar(data_dir).dates)


def _patch():
    base.STRATEGIES = STRATEGIES
    base.days_for = days_for


def main(data_dir="data", out_dir="results"):
    started = time.time()
    base.CACHE.mkdir(parents=True, exist_ok=True)
    data_dir = str(Path(data_dir).resolve())
    base.calendar(data_dir)
    _patch()
    names = sorted({n for v in STRATEGIES.values() for n in v})
    build("smt:nq30", data_dir)  # the shared SMT days, once
    with ProcessPoolExecutor(max_tasks_per_child=1) as pool:
        list(pool.map(build, names, [data_dir] * len(names)))
    for name in names:
        df = build(name, data_dir)
        print(f"  {name}: {len(df)} trades, net/contract ${df.net.sum():,.0f}, median risk ${df.risk.median():.0f}")
    for label in STRATEGIES:
        td = days_for(label, data_dir)
        print(f"  {label}: {sum(len(v) for v in td.by_day.values())} trades on {len(td.by_day)} days")
    with ProcessPoolExecutor(max_tasks_per_child=1, initializer=_patch) as pool:
        rows = [r for batch in pool.map(base.job, [(label, data_dir) for label in STRATEGIES]) for r in batch]
    df = pd.DataFrame(rows)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    df.round(3).to_csv(out / "topstep_smt.csv", index=False)
    write_md(df, out / "topstep_smt.md")
    print(f"{len(df)} plans in {time.time() - started:.0f}s")



def write_md(df: pd.DataFrame, path: Path):
    """The same summary table as results/topstep_strategies.md."""
    lines = [
        "# SMT divergence through Topstep's 50K Combine and XFA", "",
        "`python scripts/topstep_smt.py` (about a minute); every plan is in `topstep_smt.csv`. Same rules, sizing, "
        "Combine starts (every trading day Feb 2016 to Jun 2025) and 360-plan grid as `topstep_strategies.md`. "
        "Day trades on one account go one at a time in the order they enter (ORB vs SMT); the bear-breakout day "
        "is known the evening before, so the others stand aside on it. \"Robust\": net positive for Combines "
        "started before 2025 and from 2025.", "",
        f"**Grid: {df.strategy.nunique()} strategies x 360 plans = {len(df):,}**, on top of the 5,040 + 3,960 plans "
        "of PR 9. The best plans are optimistic: compare counts and medians with the coin flips'.", "",
        "| Strategy | Plans net positive (360) | Robust | Median net | Best net | Best robust: net | pass rate | days to pass "
        "| cost | payouts | green start years | Combine risk / give up / XFA risk / path |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    rows = []
    for label, g in df.groupby("strategy", sort=False):
        rob = g[(g.net_in > 0) & (g.net_out > 0)]
        b = rob.sort_values("net", ascending=False).iloc[0] if len(rob) else None
        rows.append((g.net.median(), label, g, rob, b))
    for med, label, g, rob, b in sorted(rows, key=lambda r: -r[0]):
        head = f"| {label} | {(g.net > 0).sum()} | {len(rob)} | ${med:,.0f} | ${g.net.max():,.0f} | "
        if b is None:
            lines.append(head + "- | - | - | - | - | - | - |")
        else:
            lines.append(head + f"${b.net:,.0f} | {b.pass_rate:.0%} | {b.c_days_pass:.0f} | ${b.cost:,.0f} | ${b.paid:,.0f} | "
                         f"{b.green_years}/{b.years} | ${b.c_risk:,.0f} / {b.c_months} mo / ${b.x_risk:,.0f} / {b.path} |")
    path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
