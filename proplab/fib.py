"""Fibonacci retracement entries on automatic swings, with non-Fibonacci levels as controls.

Swings: a zigzag on `bar_minutes` bars (back-adjusted 1-minute bars resampled, UTC-aligned) that
turns once price comes back `reversal` x ATR(14) from its extreme. A leg is the move between two
pivots; it counts as an impulse when it spans at least `min_leg` x ATR. When the turn confirms an
up leg (low L to high H, size S), a buy limit rests at H - level x S (a down leg mirrors it):
- it fills only when a 1-minute bar trades through it (at its price, or the open if a bar opens past it);
- it's pulled if price makes a new extreme past H first (the leg is still running), is missed if price
  trades through it outside 09:30-15:30 New York, and expires at 15:30;
- stop: a tick past the leg's start ("100") or past the 78.6% level ("786", for levels under 0.75);
- target: the leg's end ("end"), or the 27.2% / 61.8% extensions past it ("e27", "e618");
- a minute touching the stop counts as the stop (the fill minute included); flat at 16:00;
- one position at a time; costs $0.61 a side, a tick of slippage on stops and the 16:00 exit.

Levels are a fraction of the leg (0.618 = the 61.8% retracement). `trades()` returns one row per
filled trade with `net` per contract and `risk` (one contract's loss at the stop).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from numba import njit

NY = "America/New_York"
STOPS = {"100": 0, "786": 1}
TARGETS = {"end": 0.0, "e27": 0.272, "e618": 0.618}


def bars(minutes: pd.DataFrame, bar_minutes: int):
    """Signal bars from back-adjusted 1-minute bars: (high, low, close, index of each bar's last minute)."""
    t = minutes.index.asi8 // 10**9
    key = t // (bar_minutes * 60)
    cut = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
    end = np.r_[cut[1:], len(t)] - 1
    h = np.maximum.reduceat(minutes["adj_high"].to_numpy(float), cut)
    l = np.minimum.reduceat(minutes["adj_low"].to_numpy(float), cut)
    c = minutes["adj_close"].to_numpy(float)[end]
    return h, l, c, end


@njit(cache=True)
def atr(h, l, c, n=14):
    out = np.full(len(h), np.nan)
    a = 0.0
    for i in range(len(h)):
        tr = h[i] - l[i] if i == 0 else max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1]))
        a = tr if i == 0 else a + (tr - a) / n
        if i >= n:
            out[i] = a
    return out


@njit(cache=True)
def zigzag(h, l, a, reversal, min_leg):
    """Legs as (start price, end price, confirming bar, direction +1 up / -1 down)."""
    n = len(h)
    starts, ends = np.empty(n), np.empty(n)
    conf, dirs = np.empty(n, dtype=np.int64), np.empty(n, dtype=np.int64)
    m = 0
    d = 0
    ext = 0.0
    piv = np.nan
    for i in range(n):
        if np.isnan(a[i]):
            continue
        if d == 0:
            d, ext, piv = 1, h[i], l[i]
            continue
        if d > 0:
            if h[i] > ext:
                ext = h[i]
            elif l[i] <= ext - reversal * a[i]:
                if ext - piv >= min_leg * a[i]:
                    starts[m], ends[m], conf[m], dirs[m] = piv, ext, i, 1
                    m += 1
                piv, ext, d = ext, l[i], -1
        else:
            if l[i] < ext:
                ext = l[i]
            elif h[i] >= ext + reversal * a[i]:
                if piv - ext >= min_leg * a[i]:
                    starts[m], ends[m], conf[m], dirs[m] = piv, ext, i, -1
                    m += 1
                piv, ext, d = ext, h[i], 1
    return starts[:m], ends[:m], conf[:m], dirs[:m]


@njit(cache=True)
def _simulate(o, h, l, c, hm, starts, ends, k0s, dirs, level, stop_kind, ext, tick, pv, cost):
    n = len(o)
    L = len(starts)
    out_k = np.empty(L, dtype=np.int64)
    out_net, out_risk = np.empty(L), np.empty(L)
    out_dir, out_kind = np.empty(L, dtype=np.int64), np.empty(L, dtype=np.int64)
    q = 0
    busy = -1
    for j in range(len(starts)):
        k = k0s[j]
        if k <= busy or k >= n:
            continue
        s = dirs[j]
        a, b = starts[j], ends[j]
        size = abs(b - a)
        entry = np.round((b - s * level * size) / tick) * tick
        if stop_kind == 0:
            stop = a - s * tick
        else:
            if level >= 0.75:
                continue
            stop = np.round((b - s * 0.786 * size) / tick) * tick - s * tick
        goal = np.round((b + s * ext * size) / tick) * tick
        if (s > 0 and c[k - 1] <= entry) or (s < 0 and c[k - 1] >= entry):
            continue  # already through the level when the swing confirms
        fill = np.nan
        kf = -1
        while k < n:
            m = hm[k]
            if m >= 930 and m < 960:
                break  # expired at 15:30
            if (s > 0 and h[k] > b) or (s < 0 and l[k] < b):
                break  # new extreme: the leg is still running
            if (s > 0 and l[k] < entry) or (s < 0 and h[k] > entry):
                if m >= 570 and m < 930:
                    fill = min(entry, o[k]) if s > 0 else max(entry, o[k])
                    kf = k
                break  # traded through outside the hours: missed
            k += 1
        if kf < 0:
            continue
        exit_px = np.nan
        kind = 0
        k = kf
        while k < n:
            m = hm[k]
            if k > kf and m >= 960 and m < 1080:
                exit_px = o[k] - s * tick
                kind = 2
                break
            if (s > 0 and l[k] <= stop) or (s < 0 and h[k] >= stop):
                exit_px = (min(stop, o[k]) if s > 0 else max(stop, o[k])) if k > kf else stop
                exit_px -= s * tick
                kind = -1
                break
            if k > kf and ((s > 0 and h[k] > goal) or (s < 0 and l[k] < goal)):
                exit_px = max(goal, o[k]) if s > 0 else min(goal, o[k])
                kind = 1
                break
            k += 1
        if np.isnan(exit_px):
            exit_px = c[n - 1]
            k = n - 1
        busy = k
        out_k[q] = kf
        out_net[q] = s * (exit_px - fill) * pv - cost
        out_risk[q] = (abs(fill - stop) + tick) * pv + cost
        out_dir[q] = s
        out_kind[q] = kind
        q += 1
    return out_k[:q], out_net[:q], out_risk[:q], out_dir[:q], out_kind[:q]


class Swings:
    """The 1-minute arrays and the legs for one bar size, reversal and minimum leg."""

    def __init__(self, minutes: pd.DataFrame, bar_minutes: int, reversal: float, min_leg: float):
        local = minutes.index.tz_convert(NY)
        self.local = local
        self.hm = np.asarray(local.hour * 60 + local.minute, dtype=np.int64)
        self.o, self.h, self.l, self.c = (minutes[f"adj_{k}"].to_numpy(float) for k in ("open", "high", "low", "close"))
        bh, bl, bc, end = bars(minutes, bar_minutes)
        a = atr(bh, bl, bc)
        self.starts, self.ends, conf, self.dirs = zigzag(bh, bl, a, reversal, min_leg)
        self.k0 = end[conf] + 1  # the minute after the confirming bar

    def trades(self, level: float, stop: str = "100", target: str = "end", tick: float = 0.25,
               tick_value: float = 0.5, cost_per_side: float = 0.61) -> pd.DataFrame:
        k, net, risk, side, kind = _simulate(self.o, self.h, self.l, self.c, self.hm, self.starts, self.ends,
                                             self.k0, self.dirs, level, STOPS[stop], TARGETS[target], tick,
                                             tick_value / tick, 2 * cost_per_side)
        names = np.array(["stop", "", "target", "time"])
        return pd.DataFrame({"entry_time": self.local[k], "side": side, "net": net, "risk": risk,
                             "kind": names[kind + 1]})
