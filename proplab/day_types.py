"""Joey's TCT - Weekly Profile day types, and a trade on the day after one.

A trading day runs from 18:00 to 17:00 New York (the indicator's rollover at 17:00). Each is
compared with the previous trading day's high and low (TradingView's 1D bar on CME futures), with
the day's last close, in the indicator's order: outside (both broken), inside (neither), bull
breakout (high broken, close above it), bear breakout (low broken, close below it), bull false
breakout (high broken, close back under it), bear false breakout (low broken, close back over it).
Back-adjusted prices, so a roll can't fake a break.

`after_type()`: on the trading day after a day of type `after`, long (or short) at the 18:00 open,
out at 16:00 (Topstep's flatten is 16:10), with an optional stop and target in multiples of the
expected day range (the average 18:00-17:00 range of the 20 days before). Fills on 1-minute bars:
entry a tick past the open, the stop a tick past its price (or past a bar's open beyond it), the
target at its price (or a better open) once a bar trades through it, a minute touching both is the
stop, the exit a tick past the 15:59 close; $0.61 a side and a second round trip when the hold
crosses a roll. Returns `proplab.trade_days` columns (day, entry_time, net, risk) for one contract.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

NY = "America/New_York"
TYPES = ("outside", "inside", "bull_bo", "bear_bo", "bull_false", "bear_false")


def classify(h, l, c, ph, pl) -> np.ndarray:
    up, dn = h > ph, l < pl
    return np.select([up & dn, ~up & ~dn, up & (c > ph), dn & (c < pl), up, dn], list(TYPES), "")


def _days(minutes: pd.DataFrame):
    local = minutes.index.tz_convert(NY)
    hm = np.asarray(local.hour * 60 + local.minute)
    day = np.asarray((local + pd.Timedelta(hours=7)).normalize().tz_localize(None).values.astype("datetime64[D]"))
    cut = np.flatnonzero(np.r_[True, day[1:] != day[:-1], True])
    return local, hm, day, cut


def day_table(minutes: pd.DataFrame, min_bars: int = 600) -> pd.DataFrame:
    """One row per weekday trading day with at least `min_bars` bars: o h l c (back-adjusted), the
    prior day's high and low, and its type."""
    _, hm, day, cut = _days(minutes)
    o, h, l, c = (minutes[f"adj_{k}"].to_numpy(float) for k in ("open", "high", "low", "close"))
    rows = []
    for a, b in zip(cut[:-1], cut[1:]):
        rows.append((day[a], a, b, o[a], h[a:b].max(), l[a:b].min(), c[b - 1], b - a))
    t = pd.DataFrame(rows, columns=["day", "a", "b", "o", "h", "l", "c", "n"]).set_index("day")
    t = t[(t.n >= min_bars) & (pd.DatetimeIndex(t.index).dayofweek < 5)]
    t["ph"], t["pl"] = t.h.shift(1), t.l.shift(1)
    t = t.dropna(subset=["ph"])
    t["type"] = classify(t.h, t.l, t.c, t.ph, t.pl)
    return t


def after_type(minutes: pd.DataFrame, tick: float, tick_value: float, after: str = "bear_bo", side: int = 1,
               stop_range: float | None = 0.5, target_range: float | None = None, exit_minute: int = 16 * 60,
               cost_per_side: float = 0.61, range_days: int = 20) -> pd.DataFrame:
    t = day_table(minutes)
    local, hm, _, _ = _days(minutes)
    o, h, l, c = (minutes[f"adj_{k}"].to_numpy(float) for k in ("open", "high", "low", "close"))
    roll = minutes["roll"].to_numpy(bool)
    pv = tick_value / tick
    expected = (t.h - t.l).shift(1).rolling(range_days, min_periods=range_days).mean()
    prev_type = t["type"].shift(1)
    out = []
    for d, row in t[(prev_type == after) & expected.notna()].iterrows():
        a, b = int(row.a), int(row.b)
        if hm[a] != 18 * 60:
            continue  # the session didn't open at 18:00
        # bars of this trading day before the exit (the evening's bars count: their minute is >= 18:00)
        mins = hm[a:b]
        k_end = a + int(np.searchsorted(np.where(mins >= 18 * 60, mins - 24 * 60, mins), exit_minute))
        if k_end <= a:
            continue
        er = float(expected[d])
        fill = o[a] + side * tick
        stop = None if stop_range is None else fill - side * max(tick, math.ceil(stop_range * er / tick - 1e-9) * tick)
        goal = None if target_range is None else fill + side * max(tick, math.ceil(target_range * er / tick - 1e-9) * tick)
        exit_price = c[k_end - 1] - side * tick
        for k in range(a, k_end):
            if stop is not None and ((l[k] <= stop) if side > 0 else (h[k] >= stop)):
                exit_price = (min(stop, o[k]) - tick) if side > 0 else (max(stop, o[k]) + tick)
                break
            if goal is not None and ((h[k] > goal) if side > 0 else (l[k] < goal)):
                exit_price = max(goal, o[k]) if side > 0 else min(goal, o[k])
                break
        trips = 2 if roll[a + 1:k_end].any() else 1
        net = side * (exit_price - fill) * pv - trips * 2 * cost_per_side
        risk = ((abs(fill - stop) + tick) * pv if stop is not None else float("inf")) + 2 * cost_per_side
        out.append((np.datetime64(d, "D"), local[a], net, risk))
    return pd.DataFrame(out, columns=["day", "entry_time", "net", "risk"])
