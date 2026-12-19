"""Overnight drift: long at the 18:00 New York open, out at the 09:30 open, with a protective stop
`stop_range` x the average overnight range (18:00-09:30 high to low, the 20 days before) below the
fill, and optionally a profit target `target_range` x that range above it. Topstep's trading day runs from the 18:00 open to its 16:10 flatten, so the hold is inside one
trading day.

Fills on 1-minute bars: entry a tick over the 18:00 bar's open, the stop a tick under its price (or
under a bar's open past it), the 09:30 exit a tick under the 09:30 bar's open; $0.61 a side. The
target fills at its price (or a better open) once a bar trades through it; a minute touching both
counts as the stop. The path is back-adjusted, so a night across a roll (00:00 UTC) reads as one contract; such a night
pays a second round trip (the roll). Days without both an 18:00 bar and a 09:30 bar are skipped
(closures, the Sunday open is the only 18:00 of a weekend).

`trades()` returns `proplab.trade_days` columns: day, entry_time, net and risk for one contract.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

NY = "America/New_York"


def trades(minutes: pd.DataFrame, tick: float, tick_value: float, stop_range: float = 1.0, side: int = 1,
           target_range: float | None = None,
           cost_per_side: float = 0.61, range_days: int = 20) -> pd.DataFrame:
    local = minutes.index.tz_convert(NY)
    hm = np.asarray(local.hour * 60 + local.minute)
    night = (hm >= 18 * 60) | (hm < 9 * 60 + 30)
    at_open = hm == 9 * 60 + 30
    keep = night | at_open
    loc = local[keep]
    hm = hm[keep]
    o, h, l = (minutes[f"adj_{k}"].to_numpy(float)[keep] for k in ("open", "high", "low"))
    roll = minutes["roll"].to_numpy(bool)[keep]
    day = np.asarray((loc + pd.Timedelta(hours=6)).normalize().tz_localize(None).values.astype("datetime64[D]"))
    cut = np.flatnonzero(np.r_[True, day[1:] != day[:-1], True])
    point_value = tick_value / tick
    rows, ranges = [], []
    for a, b in zip(cut[:-1], cut[1:]):
        first, last = hm[a], hm[b - 1]
        if first != 18 * 60 or last != 9 * 60 + 30:
            ranges.append(np.nan)
            rows.append(None)
            continue
        body = slice(a, b - 1)  # 18:00 up to the 09:29 bar
        ranges.append(float(h[body].max() - l[body].min()))
        rows.append((day[a], loc[a], a, b - 1, bool(roll[a + 1:b].any())))
    expected = pd.Series(ranges).ffill().shift(1).rolling(range_days, min_periods=range_days).mean().to_numpy()
    out = []
    for row, er in zip(rows, expected):
        if row is None or np.isnan(er):
            continue
        d, t0, a, z, rolled = row
        fill = o[a] + side * tick
        dist = max(tick, math.ceil(stop_range * er / tick - 1e-9) * tick)
        stop = fill - side * dist
        goal = None if target_range is None else fill + side * max(tick, math.ceil(target_range * er / tick - 1e-9) * tick)
        exit_price = o[z] - side * tick
        for k in range(a, z):
            if (l[k] <= stop) if side > 0 else (h[k] >= stop):
                exit_price = (min(stop, o[k]) - tick) if side > 0 else (max(stop, o[k]) + tick)
                break
            if goal is not None and ((h[k] > goal) if side > 0 else (l[k] < goal)):
                exit_price = max(goal, o[k]) if side > 0 else min(goal, o[k])
                break
        trips = 2 if rolled else 1
        net = side * (exit_price - fill) * point_value - trips * 2 * cost_per_side
        risk = (dist + tick) * point_value + 2 * cost_per_side
        out.append((d, t0, net, risk))
    return pd.DataFrame(out, columns=["day", "entry_time", "net", "risk"])
