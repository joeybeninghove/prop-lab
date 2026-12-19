"""Payouts against fees on Topstep 50K Combines and XFAs, with a zero-edge strategy: a coin-flip
side at 09:30 on each real MNQ day with a dollar stop and target (`proplab.day_bracket`).

A Combine is bought on every trading day (2016 to mid-2025, so each XFA gets a year). It plays
its plan until it passes or breaches; a pass pays the activation fee and opens an XFA that plays
its own plan for up to 250 trading days, taking every payout it can. Net per Combine bought =
90% of the payouts less the subscription months and the activation fee. Three coin-flip seeds.

    python scripts/topstep_roi.py [data/] [results/]
"""
from __future__ import annotations

import itertools
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from proplab import data  # noqa: E402
from proplab.day_bracket import DayBook  # noqa: E402
from proplab.topstep import TOPSTEP_50K, Phase, play_combine, play_express  # noqa: E402

COMBINE = [Phase(r, t) for r, t in itertools.product((250, 500, 1_000, 2_000), (250, 500, 1_000, 1_500))]
EXPRESS = [Phase(r, t, a) for r, t, a in itertools.product((150, 300, 600, 1_000, 2_000), (150, 300, 600),
                                                          (0, 1_000, 2_000, 4_000))]
SEEDS = (1, 2, 3)
STOP_ATR = 0.5
XFA_DAYS = 250
BOOK = None


def book(data_dir):
    global BOOK
    if BOOK is None:
        cache = Path("/tmp/daybook_nq.pkl")
        if cache.exists():
            BOOK = pickle.loads(cache.read_bytes())
        else:
            BOOK = DayBook(data.load("NQ", data_dir))
            cache.write_bytes(pickle.dumps(BOOK))
    return BOOK


def sides(seed, n):
    return np.random.default_rng(seed).choice([-1, 1], size=n)


def xfa_job(job):
    plan, seed, data_dir = job
    b = book(data_dir)
    side = sides(seed, len(b))
    day = lambda i, risk, target, micros: b.pnl(i, side[i], risk, target, micros, STOP_ATR)
    n = len(b)
    out = {}
    for s in range(b.first, n):
        x = play_express(day, s, n, plan, max_days=XFA_DAYS)
        out[s] = (sum(x.payouts), len(x.payouts), x.blown, x.days)
    return plan, seed, out


def combine_job(job):
    plan, seed, data_dir = job
    b = book(data_dir)
    side = sides(seed, len(b))
    day = lambda i, risk, target, micros: b.pnl(i, side[i], risk, target, micros, STOP_ATR)
    last = int(np.searchsorted(b.dates, np.datetime64("2025-07-01")))
    rows = []
    for s in range(b.first, last):
        c = play_combine(day, b.dates, s, plan)
        rows.append((s, c.passed, c.end_day, c.days, c.cost))
    return plan, seed, rows


def main(data_dir="data", out_dir="results"):
    started = time.time()
    b = book(data_dir)
    with ProcessPoolExecutor() as pool:
        xfa = {(p, s): o for p, s, o in pool.map(xfa_job, [(p, s, data_dir) for p in EXPRESS for s in SEEDS])}
        comb = {(p, s): r for p, s, r in pool.map(combine_job, [(p, s, data_dir) for p in COMBINE for s in SEEDS])}
    years = pd.DatetimeIndex(b.dates).year
    rows = []
    for cp, xp, seed in itertools.product(COMBINE, EXPRESS, SEEDS):
        x = xfa[(xp, seed)]
        for s, passed, end, days, cost in comb[(cp, seed)]:
            paid, count, blown, xdays = x.get(end + 1, (0.0, 0, False, 0)) if passed else (0.0, 0, False, 0)
            rows.append((cp.risk, cp.target, xp.risk, xp.target, xp.payout_at, seed, int(years[s]), passed, days, cost, paid,
                         count, xdays, TOPSTEP_50K.split * paid - cost))
    df = pd.DataFrame(rows, columns=["c_risk", "c_target", "x_risk", "x_target", "payout_at", "seed", "year", "passed", "c_days",
                                     "cost", "payouts", "n_payouts", "x_days", "net"])
    keys = ["c_risk", "c_target", "x_risk", "x_target", "payout_at"]
    g = df.groupby(keys)
    summary = g.agg(pass_rate=("passed", "mean"), c_days=("c_days", "mean"), cost=("cost", "mean"),
                    paid=("payouts", "mean"), net=("net", "mean")).reset_index()
    summary["net_in"] = df[df.year < 2025].groupby(keys)["net"].mean().to_numpy()
    summary["net_out"] = df[df.year >= 2025].groupby(keys)["net"].mean().to_numpy()
    seeds = df.groupby(keys + ["seed"])["net"].mean().unstack("seed")
    summary["net_seed_min"] = seeds.min(axis=1).to_numpy()
    summary["net_seed_max"] = seeds.max(axis=1).to_numpy()
    by_year = df.groupby(keys + ["year"])["net"].mean().unstack("year")
    summary["green_years"] = (by_year > 0).sum(axis=1).to_numpy()
    summary["years"] = by_year.shape[1]
    passed = df[df.passed].groupby(keys)
    summary["xfa_paid_rate"] = passed["n_payouts"].apply(lambda s: (s > 0).mean()).to_numpy()
    summary["xfa_mean_payouts"] = passed["n_payouts"].mean().to_numpy()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    summary.round(3).to_csv(out / "topstep_roi.csv", index=False)
    by_year.round(1).to_csv(out / "topstep_roi_by_year.csv")
    print(f"{len(summary)} plans in {time.time() - started:.0f}s")
    return summary


if __name__ == "__main__":
    main(*sys.argv[1:])
