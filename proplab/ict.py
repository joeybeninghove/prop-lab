"""ICT models on 1-minute bars, with limit entries into fair value gaps.

Every model trades one micro, at most once a day, and is flat by 16:00 New York. Fills, all
conservative: a limit fills only when a bar trades through it (at its price, or at the open when
the bar opens past it); a stop fills a tick past its price (or past the open); a target fills
when a bar trades through it. The bar a limit fills in can stop it out but not reach the target.
A minute touching the stop and the target counts as the stop. $0.61 a side.

- Silver Bullet: the 09:30-10:00 range; from 10:00 to 11:00 the first sweep of its high (shorts)
  or low (longs), then the first fair value gap the other way that starts at or after the sweep
  bar. A limit at the gap's near edge or its middle, the stop a tick past the extreme since the
  sweep, the target R multiples or the range's other side. The order lives until 11:00 and is
  pulled if the target trades first.
- First presented FVG: the first gap whose three bars sit in 09:30-10:00. A limit in its direction
  at its near edge or middle, the stop a tick past its first bar, the target R multiples; the
  order lives until 12:00 and is pulled if the target trades first.
- Power of 3: the Asia range (20:00-00:00 the evening before). London (`london` window) takes
  one side only; at 09:30, enter at market the other way, the stop a tick past London's extreme,
  the target R multiples or Asia's other side.

Gaps must be at least `min_gap` x the day's expected range (the average 09:30-16:00 range of the
20 days before). Prices are the traded contract's own: every window here is after the roll
(00:00 UTC, 19:00 or 20:00 New York) except the Asia range in winter, which starts at 20:00.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

NY = "America/New_York"


@dataclass(frozen=True)
class Micro:
    name: str
    tick: float
    tick_value: float

    @property
    def point_value(self) -> float:
        return self.tick_value / self.tick


MNQ = Micro("MNQ", 0.25, 0.5)
MES = Micro("MES", 0.25, 1.25)
COST = 1.22  # a round trip


class Days:
    """Each trading day's 1-minute bars from 18:00 the evening before to 16:00, and its expected range."""

    def __init__(self, minutes: pd.DataFrame):
        loc = minutes.index.tz_convert(NY)
        hm = np.asarray(loc.hour * 60 + loc.minute)
        keep = (hm < 16 * 60) | (hm >= 18 * 60)
        loc, hm = loc[keep], hm[keep]
        o, h, l, c = (minutes[k].to_numpy(float)[keep] for k in ("open", "high", "low", "close"))
        tday = np.asarray((loc + pd.Timedelta(hours=6)).normalize().tz_localize(None).values.astype("datetime64[D]"))
        cut = np.flatnonzero(np.r_[True, tday[1:] != tday[:-1], True])
        self.days = []
        ranges = []
        for a, b in zip(cut[:-1], cut[1:]):
            m = hm[a:b]
            rth = (m >= 570) & (m < 960)
            if rth.sum() < 300 or m[rth][0] != 570:
                continue
            self.days.append((tday[a], m, o[a:b], h[a:b], l[a:b], c[a:b]))
            ranges.append(h[a:b][rth].max() - l[a:b][rth].min())
        self.expected = pd.Series(ranges).shift(1).rolling(20, min_periods=20).mean().to_numpy()

    def __iter__(self):
        for (day, m, o, h, l, c), atr in zip(self.days, self.expected):
            if not np.isnan(atr):
                yield day, m, o, h, l, c, atr


def first(mask: np.ndarray, start: int = 0) -> int | None:
    idx = np.flatnonzero(mask[start:])
    return None if not len(idx) else start + int(idx[0])


def trade(m, o, h, l, c, side: int, k0: int, entry: float | None, stop: float, target: float, expire: int, micro: Micro):
    """A limit (`entry`) placed for bar `k0` on, or a market order at bar `k0`'s open (`entry` None).
    Returns (fill, exit, kind) in points, or None when it never fills."""
    t = micro.tick
    flat = first(m >= 960, k0)
    end = len(m) if flat is None else flat  # bars before 16:00
    if entry is None:
        kf, fill = k0, o[k0] + side * t
    else:
        kf = None
        for k in range(k0, min(expire, end)):
            if (l[k] <= target) if side < 0 else (h[k] >= target):
                return None  # the target traded first: pulled
            if (h[k] > entry) if side < 0 else (l[k] < entry):
                kf = k
                fill = max(entry, o[k]) if side < 0 else min(entry, o[k])
                break
        if kf is None:
            return None
    if (stop - fill) * side >= 0:
        return fill, fill, "through_stop"
    for k in range(kf, end):
        if (h[k] >= stop) if side < 0 else (l[k] <= stop):
            px = (max(stop, o[k]) + t) if side < 0 else (min(stop, o[k]) - t)
            return fill, px, "stop"
        if k > kf and ((l[k] < target) if side < 0 else (h[k] > target)):
            return fill, (min(target, o[k]) if side < 0 else max(target, o[k])), "target"
    last = end - 1
    return fill, c[last] - side * t, "flatten"


def _target(side, fill_guess, stop, rule, liquidity):
    risk = abs(fill_guess - stop)
    if rule == "liq":
        return liquidity
    return fill_guess + side * float(rule) * risk


def _round(x, t):
    return np.round(x / t) * t


def silver_bullet(days: Days, micro: Micro, min_gap=0.0, entry_at="edge", target="2"):
    rows = []
    t = micro.tick
    for day, m, o, h, l, c, atr in days:
        rng = (m >= 570) & (m < 600)
        hi, lo = h[rng].max(), l[rng].min()
        win = np.flatnonzero((m >= 600) & (m < 660))
        if not len(win):
            continue
        k_end = int(win[-1]) + 1
        side = sweep = None
        for k in win:
            up, dn = h[k] > hi, l[k] < lo
            if up or dn:
                if up and dn:
                    break
                side, sweep = (-1, k) if up else (1, k)
                break
        if side is None:
            continue
        setup = None
        for k in range(sweep + 2, k_end):
            if k - 2 < sweep:
                continue
            if side < 0 and h[k] < l[k - 2] and l[k - 2] - h[k] >= max(t, min_gap * atr):
                bottom, top = h[k], l[k - 2]
                setup = (k, bottom if entry_at == "edge" else _round((bottom + top) / 2, t), h[sweep:k + 1].max() + t)
                break
            if side > 0 and l[k] > h[k - 2] and l[k] - h[k - 2] >= max(t, min_gap * atr):
                bottom, top = h[k - 2], l[k]
                setup = (k, top if entry_at == "edge" else _round((bottom + top) / 2, t), l[sweep:k + 1].min() - t)
                break
        if setup is None:
            continue
        k, entry, stop = setup
        liq = lo if side < 0 else hi
        goal = _target(side, entry, stop, target, liq)
        if (goal - entry) * side <= 0:
            continue
        r = trade(m, o, h, l, c, side, k + 1, entry, stop, _round(goal, t), k_end, micro)
        if r:
            rows.append((day, side, *r, abs(entry - stop)))
    return _frame(rows, micro)


def first_fvg(days: Days, micro: Micro, min_gap=0.0, entry_at="edge", target="2"):
    rows = []
    t = micro.tick
    for day, m, o, h, l, c, atr in days:
        idx = np.flatnonzero((m >= 570) & (m < 600))
        setup = None
        for k in idx[2:]:
            if h[k] < l[k - 2] and l[k - 2] - h[k] >= max(t, min_gap * atr):
                bottom, top = h[k], l[k - 2]
                setup = (-1, k, bottom if entry_at == "edge" else _round((bottom + top) / 2, t), h[k - 2] + t)
                break
            if l[k] > h[k - 2] and l[k] - h[k - 2] >= max(t, min_gap * atr):
                bottom, top = h[k - 2], l[k]
                setup = (1, k, top if entry_at == "edge" else _round((bottom + top) / 2, t), l[k - 2] - t)
                break
        if setup is None:
            continue
        side, k, entry, stop = setup
        expire = first(m >= 720, k) or len(m)
        goal = _round(_target(side, entry, stop, target, None), t)
        r = trade(m, o, h, l, c, side, k + 1, entry, stop, goal, expire, micro)
        if r:
            rows.append((day, side, *r, abs(entry - stop)))
    return _frame(rows, micro)


def power_of_three(days: Days, micro: Micro, london=(120, 300), target="2"):
    rows = []
    t = micro.tick
    for day, m, o, h, l, c, atr in days:
        asia = (m >= 1200) & (m < 1440)
        ldn = (m >= london[0]) & (m < london[1])
        if asia.sum() < 60 or ldn.sum() < 60:
            continue
        ah, al = h[asia].max(), l[asia].min()
        lh, ll = h[ldn].max(), l[ldn].min()
        up, dn = lh > ah, ll < al
        if up == dn:
            continue
        side = -1 if up else 1
        k0 = first(m == 570)
        if k0 is None:
            continue
        stop = lh + t if side < 0 else ll - t
        fill_guess = o[k0] + side * t
        if (stop - fill_guess) * side >= 0:
            continue
        goal = _round(_target(side, fill_guess, stop, target, al if side < 0 else ah), t)
        if (goal - fill_guess) * side <= 0:
            continue
        r = trade(m, o, h, l, c, side, k0, None, stop, goal, k0 + 1, micro)
        if r:
            rows.append((day, side, *r, abs(fill_guess - stop)))
    return _frame(rows, micro)


def _frame(rows, micro: Micro) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=["day", "side", "fill", "exit", "kind", "risk_pts"])
    df["net"] = (df.exit - df.fill) * df.side * micro.point_value - COST
    df["risk"] = df.risk_pts * micro.point_value
    return df
