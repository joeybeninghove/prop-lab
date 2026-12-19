"""Rubber Band, ported from the Quantower repo (`src/RubberBand/Core/RubberBandLevels.cs`,
`RubberBandLadder.cs`, `Strategy/RubberBandStrategy.cs`), on 1-minute bars.

The rules:
- An open price is taken each day (`anchor`): the session open at 18:00 New York (the default),
  midnight, or the New York open at 09:30; the open of the first 1-minute bar at or after it.
- Eight levels sit on each side of it, `step_pct` percent of the open apart (0.25%: 0.25%, 0.50%
  ... 2.00%), rounded to the tick. Longs below the open, shorts above.
- A level fades the price once it trades strictly beyond it: buy at market below a long level,
  sell above a short level. Each level trades once per open. (Laid out at the open price itself,
  every level has seen price on the open's side, so every level is ready from the start.)
- Stop: `stop_ticks` from the fill (40), or, past the port, `stop_steps` x the level spacing, or
  `stop_atr` x ATR(14) of 5-minute bars (Wilder's, back-adjusted), as of the last 5-minute bar
  closed before the entry minute.
  Target: two levels back toward the open (level 1 aims at the other side's level 1, level 2 at
  the open, level k at level k - 2), less `buffer_ticks` (4), measured in ticks from the price
  that triggered it, and at least a tick.
- The trading window, 18:00-16:00 New York by default: entries only inside it, and a trade still
  open at its end is flattened (16:00, inside Topstep's 16:10).

How the lab plays it:
- The entry fills one tick beyond the level (the first price past it) plus `slippage_ticks`, or at
  a gap open beyond it plus slippage. Its stop and target work from the next minute.
- Stops fill on a touch at the stop or a worse open, less slippage; targets (limits) only when a
  bar trades through them, at the target or a better open. A minute touching both counts as the
  stop. The window's flatten fills at the next minute's open less slippage.
- Every level's trade is its own position with its own bracket, as Quantower's attached SL/TP
  orders are meant to be. On a netting account a long and a short open together would net out
  (the naked-position risk the repo notes); the lab doesn't model that.
- $0.61 a side per contract. The open and its percent steps come from the traded contract's real
  price; the bars are then read back-adjusted (the levels shifted by the anchor bar's roll offset),
  so a roll at 00:00 UTC, inside the session, doesn't jump through the levels.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .backtest import NY, Bars, early_closes
from .stops import round_to_tick

LEVELS = 8
HOLIDAY_LEAD = 25
ANCHORS = {"session": (18, 0), "midnight": (0, 0), "new_york": (9, 30)}


@dataclass
class Params:
    anchor: str = "session"
    step_pct: float = 0.25
    stop_ticks: int | None = 40
    stop_steps: float | None = None  # overrides stop_ticks: the stop as a multiple of the level spacing
    stop_atr: float | None = None  # overrides both: the stop as a multiple of ATR(atr_length) on atr_minutes bars
    atr_length: int = 14
    atr_minutes: int = 5
    buffer_ticks: int = 4
    size: int = 1
    window: tuple[tuple[int, int], tuple[int, int]] = ((18, 0), (16, 0))
    allow_longs: bool = True
    allow_shorts: bool = True
    cost_per_side: float = 0.61
    slippage_ticks: int = 1
    holiday_closes: bool = True


def level_price(open_: float, long: bool, level: int, step_pct: float, tick: float) -> float:
    offset = open_ * step_pct * level / 100.0
    return round_to_tick(open_ - offset if long else open_ + offset, tick)


def target_price(open_: float, long: bool, level: int, step_pct: float, tick: float) -> float:
    if level == 1:
        return level_price(open_, not long, 1, step_pct, tick)
    if level == 2:
        return round_to_tick(open_, tick)
    return level_price(open_, long, level - 2, step_pct, tick)


def target_ticks(long: bool, entry: float, target: float, buffer: int, tick: float) -> int:
    distance = target - entry if long else entry - target
    ticks = int(np.floor(abs(distance) / tick + 0.5)) * (1 if distance >= 0 else -1) - max(0, buffer)
    return max(1, ticks)


def atr_by_minute(minutes: pd.DataFrame, bar_minutes: int, length: int) -> np.ndarray:
    """For each 1-minute bar, Wilder's ATR of `bar_minutes` bars as of the last one closed before
    that minute starts (NaN until there are `length` bars)."""
    seconds = bar_minutes * 60
    t = np.asarray(minutes.index.as_unit("ns").asi8 // 10**9)
    key = t // seconds
    frame = pd.DataFrame({"k": key, "h": minutes["adj_high"].to_numpy(float), "l": minutes["adj_low"].to_numpy(float),
                          "c": minutes["adj_close"].to_numpy(float)})
    bars = frame.groupby("k").agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    prev = bars["c"].shift(1)
    tr = np.maximum(bars["h"], prev.fillna(bars["h"])) - np.minimum(bars["l"], prev.fillna(bars["l"]))
    atr = np.full(len(tr), np.nan)
    values = tr.to_numpy()
    if len(values) >= length:
        atr[length - 1] = values[:length].mean()
        for i in range(length, len(values)):
            atr[i] = (atr[i - 1] * (length - 1) + values[i]) / length
    series = pd.Series(atr, index=bars.index)
    # The bar before the one this minute falls in: closed before the minute starts.
    return series.shift(1).reindex(key).to_numpy()


def session_minute(hour: int, minute: int) -> int:
    return (hour * 60 + minute - 18 * 60) % 1440


def run(minutes: pd.DataFrame, tick: float, tick_value: float, params: Params | None = None) -> pd.DataFrame:
    """One row per trade: side, level, entry and exit times and prices, kind, gross, costs, net,
    and the trading day (CME's, from 18:00 New York)."""
    p = params or Params()
    pp = tick_value / tick
    slip = p.slippage_ticks * tick
    local = minutes.index.tz_convert(NY)
    sm = np.asarray((local.hour * 60 + local.minute - 18 * 60) % 1440)
    minute_of_day = np.asarray(local.hour * 60 + local.minute)
    trading_day = np.asarray((local + pd.Timedelta(hours=6)).tz_localize(None).normalize().date)
    local_day = np.asarray(local.tz_localize(None).normalize().date)
    t = np.asarray(minutes.index.as_unit("ns").asi8 // 10**9)
    o, h, l = (minutes[k].to_numpy(float) for k in ("adj_open", "adj_high", "adj_low"))
    offset = o - minutes["open"].to_numpy(float)
    start_sm, end_sm = session_minute(*p.window[0]), session_minute(*p.window[1])
    anchor_sm = session_minute(*ANCHORS[p.anchor])
    in_window = (sm >= start_sm) & (sm < end_sm)
    closes_early = early_closes(Bars.from_minutes(minutes, 300)) if p.holiday_closes else {}
    atr_at = atr_by_minute(minutes, p.atr_minutes, p.atr_length) if p.stop_atr is not None else None

    rows = []
    breaks = np.flatnonzero(np.r_[True, trading_day[1:] != trading_day[:-1]])
    ends = np.r_[breaks[1:], len(t)]
    for b0, b1 in zip(breaks, ends):
        day = trading_day[b0]
        if pd.Timestamp(day).dayofweek >= 5:
            continue
        span = np.arange(b0, b1)
        live = span[in_window[span]]
        early = closes_early.get(day)
        if early is not None:
            live = live[~((local_day[live] == day) & (minute_of_day[live] >= early - HOLIDAY_LEAD))]
        if not len(live):
            continue
        at_anchor = live[sm[live] >= anchor_sm]
        if not len(at_anchor):
            continue
        a = at_anchor[0]
        if sm[a] - anchor_sm > 30:  # no bar near the open (a late reopen): no ladder that day
            continue
        shift = round_to_tick(offset[a], tick)
        open_ = round_to_tick(o[a] - shift, tick)  # the real open
        trade_bars = live[live >= a]
        # The window's flatten: the first bar after the last live one (its open).
        last = trade_bars[-1]
        flat_j = last + 1 if last + 1 < len(t) else last
        lo, hi = l[trade_bars], h[trade_bars]
        step_points = open_ * p.step_pct / 100.0
        if p.stop_steps is not None:
            stop_dist = round_to_tick(p.stop_steps * step_points, tick)
        else:
            stop_dist = (p.stop_ticks or 1) * tick
        stop_dist = max(tick, stop_dist)
        fixed_stop = stop_dist
        for long in (True, False):
            if not (p.allow_longs if long else p.allow_shorts):
                continue
            for level in range(1, LEVELS + 1):
                price = level_price(open_, long, level, p.step_pct, tick) + shift
                beyond = lo < price if long else hi > price
                k = np.argmax(beyond)
                if not beyond[k]:
                    continue
                j = trade_bars[k]
                trigger = price - tick if long else price + tick
                trigger = min(trigger, o[j]) if long else max(trigger, o[j])
                fill = round_to_tick(trigger + slip if long else trigger - slip, tick)
                tgt = target_price(open_, long, level, p.step_pct, tick) + shift
                ticks = target_ticks(long, trigger, tgt, p.buffer_ticks, tick)
                target = round_to_tick(fill + ticks * tick if long else fill - ticks * tick, tick)
                if atr_at is not None:
                    a_val = atr_at[j]
                    if not np.isfinite(a_val):
                        continue
                    stop_dist = max(tick, round_to_tick(p.stop_atr * a_val, tick))
                else:
                    stop_dist = fixed_stop
                stop = round_to_tick(fill - stop_dist if long else fill + stop_dist, tick)
                after = trade_bars[k + 1:]
                exit_price, exit_time, kind = None, None, None
                if len(after):
                    al, ah, ao = l[after], h[after], o[after]
                    hit_stop = al <= stop if long else ah >= stop
                    hit_target = ah > target if long else al < target
                    hit = hit_stop | hit_target
                    m = np.argmax(hit)
                    if hit[m]:
                        jj = after[m]
                        if hit_stop[m]:
                            exit_price = round_to_tick((min(stop, ao[m]) - slip) if long else (max(stop, ao[m]) + slip), tick)
                            kind = "stop"
                        else:
                            exit_price = max(target, ao[m]) if long else min(target, ao[m])
                            kind = "target"
                        exit_time = int(t[jj]) + 60
                if exit_price is None:
                    exit_price = round_to_tick(o[flat_j] - slip if long else o[flat_j] + slip, tick)
                    exit_time = int(t[flat_j])
                    kind = "flatten"
                side = 1 if long else -1
                gross = (exit_price - fill) * side * pp * p.size
                costs = 2 * p.cost_per_side * p.size
                rows.append((day, side, level, int(t[j]), fill, stop, target, exit_time, exit_price, kind, gross, costs))
    df = pd.DataFrame(rows, columns=["day", "side", "level", "entry_time", "entry", "stop", "target", "exit_time", "exit",
                                     "kind", "gross", "costs"])
    df["net"] = df["gross"] - df["costs"]
    return df
