"""SMT divergence on NQ vs ES as a strategy: trade NQ in the direction of its relative strength
against ES when one market takes a reference high or low and the other doesn't (`scripts/smt_scan.py`
found the edge; this adds stops, targets and one trade a day).

Reference levels (New York time), each market's own:
- `prior`: the prior day's 09:30-16:00 high and low, looked for 09:30-15:00
- `overnight`: the 18:00-09:30 high and low, looked for 09:30-12:00

For each side (high, low) the first minute either market trades past its level is the sweep. With a
`lag` of L minutes, the signal is decided on the minutes from the sweep up to L-1 after it:
- `es_led`: ES swept first and NQ hasn't taken its own level: NQ is weak at a high (short) or
  strong at a low (long), so NQ is faded
- `nq_led`: NQ swept first and ES hasn't: NQ goes on in the sweep's direction
A minute where both sweep is no signal. The trade enters at market at the open of the minute after
the lag (a tick of slippage); `mode="both"` takes either kind. One trade a day: the first signal.

Stop: `stop="level"` puts it 2 ticks past NQ's own reference level (the one NQ failed to take, for
`es_led`, or took, for `nq_led`); a signal whose entry is already past that level, or nearer than
`min_stop_ticks`, is skipped. A number puts it that fraction of the 20-day average RTH range
(09:30-16:00 high to low) from the fill. Target: `target_r` x the stop distance, or none. Flat at
the open of 15:50 (15 minutes before an early close), a tick of slippage. A minute touching stop and
target counts as the stop; a stop fills at its price or a worse open, plus a tick; a target at its
price or a better open. Costs $0.61 a side.

Back-adjusted prices: a day's 09:30-16:00 is inside one contract (rolls are at 19:00 New York), so
points within the day are real points, and prior levels compare on one scale.

`Days.trades(...)` returns `proplab.trade_days` columns (day, entry_time, net and risk for one
contract) plus exit_time, side, kind and r.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from proplab.trade_days import trading_day

NY = "America/New_York"
RTH0, RTH1, FLAT = 9 * 60 + 30, 16 * 60, 15 * 60 + 50
WINDOWS = {"prior": (RTH0, 15 * 60), "overnight": (RTH0, 12 * 60)}


def joined(nq: pd.DataFrame, es: pd.DataFrame) -> pd.DataFrame:
    cols = ["adj_open", "adj_high", "adj_low", "adj_close"]
    j = nq[cols].join(es[cols], how="inner", lsuffix="_nq", rsuffix="_es")
    local = j.index.tz_convert(NY)
    j["hm"] = np.asarray(local.hour * 60 + local.minute)
    j["date"] = np.asarray(local.normalize().tz_localize(None).values.astype("datetime64[D]"))
    j["td"] = trading_day(j.index)
    return j


@dataclass
class Day:
    date: np.datetime64
    times: np.ndarray  # bar starts, UTC
    hm: np.ndarray
    o: np.ndarray  # NQ
    h: np.ndarray
    l: np.ndarray
    h_es: np.ndarray
    l_es: np.ndarray
    flat: int  # index of the bar whose open is the flatten
    refs: dict  # name -> (hi_nq, lo_nq, hi_es, lo_es)
    avg_range: float


class Days:
    """The RTH days with their reference levels, built once and traded many ways."""

    def __init__(self, nq: pd.DataFrame, es: pd.DataFrame, range_days: int = 20):
        j = joined(nq, es)
        rth = j[(j.hm >= RTH0) & (j.hm < RTH1)]
        night = j[(j.hm >= 18 * 60) | (j.hm < RTH0)]
        agg = dict(hi_nq=("adj_high_nq", "max"), lo_nq=("adj_low_nq", "min"),
                   hi_es=("adj_high_es", "max"), lo_es=("adj_low_es", "min"))
        prior = rth.groupby("date").agg(**agg)
        rng = (prior.hi_nq - prior.lo_nq).rolling(range_days, min_periods=range_days).mean().shift(1)
        prior = prior.shift(1)
        over = night.groupby("td").agg(**agg)
        self.days: list[Day] = []
        for date, g in rth.groupby("date"):
            if len(g) < 60 or date not in prior.index or np.isnan(rng.get(date, np.nan)):
                continue
            hm = g.hm.to_numpy()
            last = int(hm[-1])
            flat_hm = FLAT if last >= FLAT else last + 1 - 15  # 15 minutes before an early close
            flat = int(np.searchsorted(hm, flat_hm))
            if flat >= len(hm) or flat < 30:
                continue
            refs = {}
            p = prior.loc[date]
            if p.notna().all():
                refs["prior"] = tuple(p[["hi_nq", "lo_nq", "hi_es", "lo_es"]])
            if date in over.index:
                refs["overnight"] = tuple(over.loc[date, ["hi_nq", "lo_nq", "hi_es", "lo_es"]])
            self.days.append(Day(np.datetime64(date, "D"), g.index.to_numpy(), hm,
                                 g.adj_open_nq.to_numpy(float), g.adj_high_nq.to_numpy(float),
                                 g.adj_low_nq.to_numpy(float), g.adj_high_es.to_numpy(float),
                                 g.adj_low_es.to_numpy(float), flat, refs, float(rng[date])))
        self._signals: dict = {}

    def signals(self, ref: str, lag: int) -> list[list[tuple]]:
        """Per day, the signals (entry index, direction, kind, NQ level) in entry order."""
        key = (ref, lag)
        if key in self._signals:
            return self._signals[key]
        w0, w1 = WINDOWS[ref]
        out = []
        for d in self.days:
            got = []
            if ref in d.refs:
                hi_nq, lo_nq, hi_es, lo_es = d.refs[ref]
                win = np.flatnonzero((d.hm >= w0) & (d.hm < w1))
                for side in (1, -1):
                    if side > 0:
                        s_nq, s_es, lv = d.h > hi_nq, d.h_es > hi_es, hi_nq
                    else:
                        s_nq, s_es, lv = d.l < lo_nq, d.l_es < lo_es, lo_nq
                    hit = win[(s_nq | s_es)[win]]
                    if not len(hit):
                        continue
                    k1 = int(hit[0])
                    if s_nq[k1] and s_es[k1]:
                        continue
                    e = k1 + lag
                    if e >= d.flat:
                        continue
                    if s_es[k1]:  # ES first: NQ must not take its level within the lag
                        if s_nq[k1:e].any():
                            continue
                        got.append((e, -side, "es_led", lv))
                    else:
                        if s_es[k1:e].any():
                            continue
                        got.append((e, side, "nq_led", lv))
            out.append(sorted(got))
        self._signals[key] = out
        return out

    def trades(self, ref: str = "prior", lag: int = 15, mode: str = "es_led", stop: str | float = "level",
               target_r: float | None = None, tick: float = 0.25, tick_value: float = 0.5,
               cost_per_side: float = 0.61, min_stop_ticks: int = 8, buffer_ticks: int = 2) -> pd.DataFrame:
        pv = tick_value / tick
        cost = 2 * cost_per_side
        rows = []
        for d, sigs in zip(self.days, self.signals(ref, lag)):
            for e, side, kind, lv in sigs:
                if mode != "both" and kind != mode:
                    continue
                fill = d.o[e] + side * tick
                if stop == "level":
                    dist = side * (fill - lv) + buffer_ticks * tick
                    if dist < min_stop_ticks * tick:
                        continue
                    dist = math.ceil(dist / tick - 1e-9) * tick
                else:
                    dist = max(min_stop_ticks * tick, math.ceil(float(stop) * d.avg_range / tick - 1e-9) * tick)
                goal = None if target_r is None else math.ceil(target_r * dist / tick - 1e-9) * tick
                pts, k_exit, how = _play(d, e, side, fill, dist, goal, tick)
                rows.append((d.date, d.times[e], d.times[k_exit], side, kind, how,
                             pts * pv - cost, (dist + tick) * pv + cost, pts / dist))
                break  # one trade a day
        df = pd.DataFrame(rows, columns=["day", "entry_time", "exit_time", "side", "kind", "exit", "net", "risk", "r"])
        for c in ("entry_time", "exit_time"):
            df[c] = pd.to_datetime(df[c], utc=True)
        return df


def _play(d: Day, e: int, side: int, fill: float, dist: float, goal: float | None, tick: float):
    """Points for one contract (slippage in, costs out), the exit bar and how it exited."""
    f = d.flat
    h, l, o = d.h[e:f], d.l[e:f], d.o[e:f]
    if side > 0:
        adverse, fav, adv_open, fav_open = fill - l, h - fill, fill - o, o - fill
    else:
        adverse, fav, adv_open, fav_open = h - fill, fill - l, o - fill, fill - o
    hit_stop = np.flatnonzero(adverse >= dist - 1e-9)
    ks = int(hit_stop[0]) if len(hit_stop) else len(h)
    kt = len(h)
    if goal is not None:
        hit_goal = np.flatnonzero(fav >= goal - 1e-9)
        kt = int(hit_goal[0]) if len(hit_goal) else len(h)
    if ks < len(h) and ks <= kt:
        return -(max(dist, adv_open[ks]) + tick), e + ks, "stop"
    if kt < len(h):
        return max(goal, fav_open[kt]), e + kt, "target"
    return side * (d.o[f] - fill) - tick, f, "close"
