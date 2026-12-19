"""Joey's TCT - Range Break indicator's Edge Test as trades: one trade a day in the direction of the
first break of a time range (06:00-10:00 New York by default: every bar opening before 10:00),
entered at the broken boundary (or the open, if a bar gaps past it), until the box end (16:00).

Stops: the opposite boundary ("opposite", 1R = the range height) or the range's midpoint ("mid",
1R = half the height). Targets: the broken boundary plus `target` x the range height (the
indicator's 0.5/1/1.5/2 extensions), or None (held to the box end). A bar that breaks both sides,
or touches the stop on the entry bar, counts as a loss (the indicator's "ambiguous"); a bar
touching the stop and the target is the stop. The time exit is the last bar's close before the box
end.

Two accountings per trade:
- `r`: the indicator's, in R after `cost_ticks` (4) of round-trip cost;
- `net`: this lab's fills for one micro: a tick of slippage on the entry and the stop, $0.61 a side.
`risk` is one micro's loss at the stop (slippage and costs included), for `proplab.trade_days`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NY = "America/New_York"


def trades(minutes: pd.DataFrame, tick: float, tick_value: float, start: int = 6 * 60, end: int = 10 * 60,
           box_end: int = 16 * 60, stop: str = "opposite", target: float | None = 1.0, cost_ticks: float = 4.0,
           cost_per_side: float = 0.61, atr_days: int = 14) -> pd.DataFrame:
    local = minutes.index.tz_convert(NY)
    hm = np.asarray(local.hour * 60 + local.minute)
    date = np.asarray(local.normalize().tz_localize(None).values.astype("datetime64[D]"))
    o, h, l, c = (minutes[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    pv = tick_value / tick
    # daily ATR (18:00-17:00 days, back-adjusted), the last completed one at the range start
    ad = minutes[["adj_high", "adj_low", "adj_close"]].copy()
    ad["td"] = (local + pd.Timedelta(hours=7)).normalize().tz_localize(None)
    d = ad.groupby("td").agg(h=("adj_high", "max"), l=("adj_low", "min"), c=("adj_close", "last"))
    tr = np.maximum(d.h - d.l, np.maximum((d.h - d.c.shift(1)).abs(), (d.l - d.c.shift(1)).abs()))
    atr = tr.ewm(alpha=1 / atr_days, adjust=False).mean().shift(1)  # Wilder's, through the day before
    keep = (hm >= start) & (hm < box_end)
    idx = np.flatnonzero(keep)
    cut = np.flatnonzero(np.r_[True, date[idx][1:] != date[idx][:-1], True])
    rows = []
    for a, b in zip(cut[:-1], cut[1:]):
        k = idx[a:b]
        if hm[k[0]] != start or pd.Timestamp(date[k[0]]).dayofweek >= 5:
            continue
        rng = k[hm[k] < end]
        after = k[hm[k] >= end]
        if len(rng) < (end - start) // 2 or not len(after):
            continue
        hi, lo = h[rng].max(), l[rng].min()
        height = hi - lo
        if height <= 0:
            continue
        mid = (hi + lo) / 2
        side = 0
        for j, kk in enumerate(after):
            up, dn = h[kk] > hi, l[kk] < lo
            if up and dn:
                side, first = 2, j
                break
            if up or dn:
                side, first = (1 if up else -1), j
                break
        if side == 0:
            continue
        day = date[k[0]]
        w = float(height / atr.get(pd.Timestamp(day), np.nan)) if pd.Timestamp(day) in atr.index else np.nan
        if side == 2:  # both sides on one bar: a loss either way
            r_stop = 1.0 if stop == "opposite" else 0.5
            fill = hi
            exit_price = lo if stop == "opposite" else mid
            rows.append((day, local[after[first]], 2, "ambiguous", -1.0 - cost_ticks * tick / (height * r_stop),
                         -(fill - exit_price + 2 * tick) * pv - 2 * cost_per_side, height, w))
            continue
        kk = after[first]
        boundary = hi if side > 0 else lo
        gapped = (o[kk] > hi) if side > 0 else (o[kk] < lo)
        fill = (max(hi, o[kk]) if side > 0 else min(lo, o[kk]))
        risk_px = height if stop == "opposite" else height / 2
        stop_px = (lo if side > 0 else hi) if stop == "opposite" else mid
        goal = None if target is None else boundary + side * target * height
        kind, exit_price = "time", None
        for j in range(first, len(after)):
            q = after[j]
            s_hit = (l[q] <= stop_px) if side > 0 else (h[q] >= stop_px)
            t_hit = goal is not None and ((h[q] >= goal) if side > 0 else (l[q] <= goal))
            if j == first and not gapped:
                if s_hit:
                    kind, exit_price = "ambiguous", stop_px
                elif t_hit:
                    kind, exit_price = "target", goal
                if exit_price is not None:
                    break
                continue
            if s_hit:
                past = (o[q] <= stop_px) if side > 0 else (o[q] >= stop_px)
                kind, exit_price = "stop", (o[q] if past else stop_px)
                break
            if t_hit:
                past = (o[q] >= goal) if side > 0 else (o[q] <= goal)
                kind, exit_price = "target", (o[q] if past else goal)
                break
        if exit_price is None:
            exit_price = c[after[-1]]
        r = (exit_price - fill) * side / risk_px - cost_ticks * tick / risk_px
        slip = tick * (2 if kind in ("stop", "ambiguous") else 1)
        net = ((exit_price - fill) * side - slip) * pv - 2 * cost_per_side
        rows.append((day, local[kk], side, kind, r, net, height, w))
    df = pd.DataFrame(rows, columns=["day", "entry_time", "side", "kind", "r", "net", "height", "width_atr"])
    r_px = df.height if stop == "opposite" else df.height / 2
    df["risk"] = (r_px + 2 * tick) * pv + 2 * cost_per_side
    return df
