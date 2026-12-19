"""Payouts against fees on Topstep 50K Combines and XFAs, with a zero-edge strategy: a coin-flip
side at 09:30 on each real MNQ day with a dollar stop and target (`proplab.day_bracket`).

A Combine is bought on every trading day (2016 to mid-2025, so each XFA gets a year). It plays
its plan until it passes or breaches; a pass pays the activation fee and opens an XFA that plays
its own plan for up to 250 trading days, taking every payout it can. Net per Combine bought =
90% of the payouts less the subscription months and the activation fee. Three coin-flip seeds.
Every plan runs under each account choice: Standard or No Activation Fee plan, with or without the
Daily Loss Limit (which caps each day's loss at $1,000 and doubles the payout caps), and the
Standard or Consistency payout path.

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
from proplab.topstep import Phase, Rules, play_combine, play_express  # noqa: E402

COMBINE = [Phase(r, t) for r, t in itertools.product((250, 500, 1_000, 2_000), (250, 500, 1_000, 1_500))]
EXPRESS = [Phase(r, t, a) for r, t, a in itertools.product((150, 300, 600, 1_000, 2_000), (150, 300, 600),
                                                          (0, 1_000, 2_000, 4_000))]
SEEDS = (1, 2, 3)
PLANS = ("standard", "naf")
DLL = (False, True)
PATHS = ("standard", "consistency")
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
    plan, seed, dll, path, data_dir = job
    b = book(data_dir)
    side = sides(seed, len(b))
    day = lambda i, risk, target, micros: b.pnl(i, side[i], risk, target, micros, STOP_ATR)
    n = len(b)
    rules = Rules(dll=dll, path=path)
    paid = np.zeros(n + 1)
    count = np.zeros(n + 1)
    for s in range(b.first, n):
        x = play_express(day, s, n, plan, rules, max_days=XFA_DAYS)
        paid[s], count[s] = sum(x.payouts), len(x.payouts)
    return (plan, seed, dll, path), (paid, count)


def combine_job(job):
    plan, seed, dll, data_dir = job
    b = book(data_dir)
    side = sides(seed, len(b))
    day = lambda i, risk, target, micros: b.pnl(i, side[i], risk, target, micros, STOP_ATR)
    last = int(np.searchsorted(b.dates, np.datetime64("2025-07-01")))
    rules = Rules(dll=dll)
    starts = np.arange(b.first, last)
    passed, end, months, days = (np.zeros(len(starts), dtype=int) for _ in range(4))
    for k, s in enumerate(starts):
        c = play_combine(day, b.dates, s, plan, rules)
        passed[k], end[k], months[k], days[k] = c.passed, c.end_day, c.months, c.days
    return (plan, seed, dll), (starts, passed, end, months, days)


def main(data_dir="data", out_dir="results"):
    started = time.time()
    b = book(data_dir)
    with ProcessPoolExecutor() as pool:
        xfa = dict(pool.map(xfa_job, [(p, s, d, path, data_dir) for p in EXPRESS for s in SEEDS for d in DLL
                                      for path in PATHS]))
        comb = dict(pool.map(combine_job, [(p, s, d, data_dir) for p in COMBINE for s in SEEDS for d in DLL]))
    years = pd.DatetimeIndex(b.dates).year.to_numpy()
    rows = []
    for plan_name, dll, path, cp, xp in itertools.product(PLANS, DLL, PATHS, COMBINE, EXPRESS):
        rules = Rules(plan=plan_name, dll=dll, path=path)
        nets, row = [], {}
        for seed in SEEDS:
            starts, passed, end, months, days = comb[(cp, seed, dll)]
            paid, count = xfa[(xp, seed, dll, path)]
            got = np.where(passed == 1, paid[np.minimum(end + 1, len(paid) - 1)], 0.0)
            n_paid = np.where(passed == 1, count[np.minimum(end + 1, len(count) - 1)], 0.0)
            cost = rules.monthly * months + rules.activation * passed
            net = rules.split * got - cost
            nets.append(net)
            row.setdefault("pass_rate", []).append(passed.mean())
            row.setdefault("c_days", []).append(days.mean())
            row.setdefault("cost", []).append(cost.mean())
            row.setdefault("paid", []).append(got.mean())
            row.setdefault("xfa_paid_rate", []).append((n_paid[passed == 1] > 0).mean())
            row.setdefault("xfa_payouts", []).append(n_paid[passed == 1].mean())
        net = np.concatenate(nets)
        yr = np.concatenate([years[comb[(cp, s, dll)][0]] for s in SEEDS])
        by_year = pd.Series(net).groupby(yr).mean()
        rows.append({"plan": plan_name, "dll": dll, "path": path, "c_risk": cp.risk, "c_target": cp.target,
                     "x_risk": xp.risk, "x_target": xp.target, "payout_at": xp.payout_at,
                     **{k: float(np.mean(v)) for k, v in row.items()},
                     "net": float(net.mean()), "net_in": float(net[yr < 2025].mean()), "net_out": float(net[yr >= 2025].mean()),
                     "net_seed_min": float(min(x.mean() for x in nets)), "net_seed_max": float(max(x.mean() for x in nets)),
                     "green_years": int((by_year > 0).sum()), "years": len(by_year)})
    summary = pd.DataFrame(rows)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    summary.round(3).to_csv(out / "topstep_roi.csv", index=False)
    print(f"{len(summary)} plans in {time.time() - started:.0f}s")
    return summary


if __name__ == "__main__":
    main(*sys.argv[1:])
