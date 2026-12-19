"""Real strategies through Topstep's 50K Combine and XFA (`proplab.topstep`), sized by dollars at
risk (`proplab.trade_days`), against a coin flip sized the same way.

Strategies (each backtested once at one contract, then sized per trade):
- overnight drift (`proplab.overnight`): long 18:00 -> 09:30 on MNQ (and MES), stop 0.5 or 1 x the
  average overnight range, no target or a 1-range target
- Blitz's ATR pocket (PR 2): 10 and 15 minute bars, spread 2 ATR, stop 2 ATR, 2 R
- ORB (PR 6): MNQ, 15-minute range, stop at its other side, 2 R
- two baskets on one account that never overlap in time: overnight + ORB, overnight + Blitz
- coin flip: a random side at the 09:30 open, stop half the day's expected range, 2 R, flat 15:50

A Combine is bought on every trading day from 2016 to mid-2025 and given up (not rebilled) after 1,
3 or 12 months if it hasn't passed or failed; a pass
pays the $149 activation and opens an XFA that trades up to 250 days, taking every payout it can.
Standard plan, no DLL (the best account choice with the coin flip, PR 7), both payout paths.
Grid per strategy: Combine risk per trade $100/200/400/800/1,500 x XFA risk per trade
$100/200/400/800 x give up after 1/3/12 months x ask for payouts from $0/1,000/2,000 x path = 360
plans.

    python scripts/topstep_strategies.py [data/] [results/]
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

from proplab import data, overnight  # noqa: E402
from proplab.backtest import LIVE_WINDOW, MES, MNQ, Bars, ReplaySettings, run  # noqa: E402
from proplab.blitz import ATR, Blitz, BlitzParams  # noqa: E402
from proplab.day_bracket import DayBook  # noqa: E402
from proplab.orb import ORB, Params as ORBParams  # noqa: E402
from proplab.topstep import Phase, Rules, play_combine, play_express  # noqa: E402
from proplab.trade_days import TradeDays, from_replay  # noqa: E402

COMBINE_RISK = (100, 200, 400, 800, 1_500)
XFA_RISK = (100, 200, 400, 800)
PAYOUT_AT = (0, 1_000, 2_000)
PATHS = ("standard", "consistency")
XFA_DAYS = 250
MAX_MONTHS = (1, 3, 12)
INF = float("inf")
CACHE = Path("/tmp/topstep_strategies")
ROOTS = {"MNQ": ("NQ", MNQ), "MES": ("ES", MES)}


def calendar(data_dir):
    path = CACHE / "calendar.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    book = DayBook(data.load("NQ", data_dir))
    path.write_bytes(pickle.dumps(book))
    return book


def coin_flip(book: DayBook, seed: int, stop_atr=0.5, target_r=2.0) -> pd.DataFrame:
    side = np.random.default_rng(seed).choice([-1, 1], size=len(book))
    t, pv, cost = book.tick, book.point_value, book.cost
    rows = []
    for i in range(book.first, len(book)):
        stop = max(t, round(stop_atr * book.expected_range[i] / t) * t)
        goal = stop * target_r
        up, down = (book.hi_cm[i], book.lo_cm[i]) if side[i] > 0 else (book.lo_cm[i], book.hi_cm[i])
        k_target = int(np.searchsorted(up, goal + t - 1e-9))
        k_stop = int(np.searchsorted(down, stop - t - 1e-9))
        if k_stop < len(up) and k_stop <= k_target:
            points = -(stop + t)
        elif k_target < len(up):
            points = goal
        else:
            points = side[i] * book.close_rel[i] - 2 * t
        rows.append((book.dates[i], i, points * pv - cost, (stop + t) * pv + cost))
    return pd.DataFrame(rows, columns=["day", "entry_time", "net", "risk"])


def build(name, data_dir):
    """One strategy's trades at one contract, cached."""
    path = CACHE / f"{name}.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    kind, micro, *rest = name.split(":")
    root, contract = ROOTS.get(micro, (None, None))
    if kind == "overnight":
        stop, target = float(rest[0]), (None if rest[1] == "none" else float(rest[1]))
        df = overnight.trades(data.load(root, data_dir), contract.tick_size, contract.tick_value, stop, target_range=target)
        df["entry_time"] = pd.DatetimeIndex(df["entry_time"]).tz_convert("UTC")
    elif kind == "blitz":
        bar_seconds = int(rest[0]) * 60
        bars = Bars.from_minutes(data.load(root, data_dir), bar_seconds)
        params = BlitzParams(bar_seconds=bar_seconds, stop_mode=ATR, stop_atr=2, target_r=2, spread_atr=2)
        warm = int(bars.start[0]) + params.lookback_days * 86_400
        settings = ReplaySettings(warm_up_until=warm, entry_window=LIVE_WINDOW, holiday_closes=True)
        df = from_replay(run(Blitz(params, contract.tick_size), contract, bars, settings).frame(), contract.tick_value)
    elif kind == "orb":
        bars = Bars.from_minutes(data.load(root, data_dir), 300)
        settings = ReplaySettings(entry_window=LIVE_WINDOW, holiday_closes=True)
        strat = ORB(ORBParams(range_minutes=int(rest[0]), stop="opposite", target_r=2.0), contract.tick_size)
        df = from_replay(run(strat, contract, bars, settings).frame(), contract.tick_value)
    elif kind == "coin":
        df = coin_flip(calendar(data_dir), int(micro))
    else:
        raise ValueError(name)
    path.write_bytes(pickle.dumps(df))
    return df


STRATEGIES = {
    "Overnight MNQ, stop 0.5 range": ["overnight:MNQ:0.5:none"],
    "Overnight MNQ, stop 1 range": ["overnight:MNQ:1.0:none"],
    "Overnight MNQ, stop 0.5, target 1 range": ["overnight:MNQ:0.5:1.0"],
    "Overnight MNQ, stop 1, target 1 range": ["overnight:MNQ:1.0:1.0"],
    "Overnight MES, stop 1 range": ["overnight:MES:1.0:none"],
    "Blitz ATR MNQ 10 min": ["blitz:MNQ:10"],
    "Blitz ATR MNQ 15 min": ["blitz:MNQ:15"],
    "Blitz ATR MES 15 min": ["blitz:MES:15"],
    "ORB 15 MNQ": ["orb:MNQ:15"],
    "Overnight MNQ (stop 1) + ORB 15": ["overnight:MNQ:1.0:none", "orb:MNQ:15"],
    "Overnight MNQ (stop 1) + Blitz MNQ 15": ["overnight:MNQ:1.0:none", "blitz:MNQ:15"],
    "Coin flip seed 1": ["coin:1"],
    "Coin flip seed 2": ["coin:2"],
    "Coin flip seed 3": ["coin:3"],
}


def days_for(label, data_dir):
    frames = [build(name, data_dir) for name in STRATEGIES[label]]
    df = pd.concat(frames, ignore_index=True)
    if not pd.api.types.is_integer_dtype(df["entry_time"]):
        df["entry_time"] = pd.to_datetime(df["entry_time"], utc=True)
    return TradeDays(df, calendar(data_dir).dates)


def job(spec):
    label, data_dir = spec
    book = calendar(data_dir)
    td = days_for(label, data_dir)
    n = len(td)
    last = int(np.searchsorted(td.dates, np.datetime64("2025-07-01")))
    starts = np.arange(book.first, last)
    combines = {}
    need = set()
    for risk, months in itertools.product(COMBINE_RISK, MAX_MONTHS):
        cs = [play_combine(td.pnl, td.dates, int(s), Phase(risk, INF), Rules(), max_months=months) for s in starts]
        combines[(risk, months)] = cs
        need.update(c.end_day + 1 for c in cs if c.passed)
    need = sorted(d for d in need if d < n)
    xfas = {}
    for risk, at, path in itertools.product(XFA_RISK, PAYOUT_AT, PATHS):
        rules = Rules(path=path)
        xfas[(risk, at, path)] = {s: play_express(td.pnl, s, n, Phase(risk, INF, at), rules, max_days=XFA_DAYS) for s in need}
    years = pd.DatetimeIndex(td.dates[starts]).year.to_numpy()
    rows = []
    for (cr, months), (xr, at, path) in itertools.product(combines, xfas):
        rules = Rules(path=path)
        cs, xs = combines[(cr, months)], xfas[(xr, at, path)]
        passed = np.array([c.passed for c in cs])
        cost = np.array([c.cost for c in cs])
        got = np.array([sum(xs[c.end_day + 1].payouts) if c.passed and c.end_day + 1 < n else 0.0 for c in cs])
        npay = np.array([len(xs[c.end_day + 1].payouts) if c.passed and c.end_day + 1 < n else 0 for c in cs])
        net = rules.split * got - cost
        by_year = pd.Series(net).groupby(years).mean()
        rows.append({
            "strategy": label, "path": path, "c_risk": cr, "c_months": months, "x_risk": xr, "payout_at": at,
            "pass_rate": passed.mean(), "c_days": float(np.mean([c.days for c in cs])),
            "c_days_pass": float(np.median([c.days for c in cs if c.passed])) if passed.any() else None,
            "gave_up": float(np.mean([(not c.passed) and c.months == months for c in cs])),
            "cost": cost.mean(), "paid": got.mean(), "xfa_paid_rate": (npay[passed] > 0).mean() if passed.any() else 0.0,
            "net": net.mean(), "net_in": net[years < 2025].mean(), "net_out": net[years >= 2025].mean(),
            "green_years": int((by_year > 0).sum()), "years": len(by_year),
            "worst_year": float(by_year.min()), "best_year": float(by_year.max()),
        })
    return rows


def main(data_dir="data", out_dir="results"):
    started = time.time()
    CACHE.mkdir(parents=True, exist_ok=True)
    data_dir = str(Path(data_dir).resolve())
    calendar(data_dir)
    names = sorted({n for v in STRATEGIES.values() for n in v})
    with ProcessPoolExecutor(max_tasks_per_child=1) as pool:
        list(pool.map(build, names, [data_dir] * len(names)))
    print(f"trades built in {time.time() - started:.0f}s", flush=True)
    for name in names:
        df = build(name, data_dir)
        print(f"  {name}: {len(df)} trades, net/contract ${df.net.sum():,.0f}, median risk ${df.risk.median():.0f}")
    with ProcessPoolExecutor(max_tasks_per_child=1) as pool:
        rows = [r for batch in pool.map(job, [(label, data_dir) for label in STRATEGIES]) for r in batch]
    df = pd.DataFrame(rows)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    df.round(3).to_csv(out / "topstep_strategies.csv", index=False)
    print(f"{len(df)} plans in {time.time() - started:.0f}s")
    return df


if __name__ == "__main__":
    main(*sys.argv[1:])
