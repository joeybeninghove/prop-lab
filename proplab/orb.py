"""Bullpen's 5-minute opening range breakout (`Sources/HubCore/Strategies/OpeningRangeBreakout.swift`),
ported for `backtest.run`.

The range is the bars from `session_open` (09:30 New York) for `range_minutes`. The first bar close
beyond it (long above the high, short below the low) is the day's breakout: it enters at market
unless it's on a side switched off, after `last_entry`, at or after `flatten_at`, or the range is
wider than `max_range_ticks`. Either way the day is done. The stop is the other side of the range or
its midpoint; the target is a multiple of the risk from the fill (None: held to the flatten).
`flatten_at` exits at market on the clock.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .backtest import LONG, SHORT, Enter, Exit, Note
from .stops import round_to_tick

_NY = ZoneInfo("America/New_York")


def _local(t: int, cache: dict) -> int:
    hour = t // 3600
    off = cache.get(hour)
    if off is None:
        off = int(datetime.fromtimestamp(hour * 3600, timezone.utc).astimezone(_NY).utcoffset().total_seconds())
        cache[hour] = off
    return t + off


@dataclass(frozen=True)
class Params:
    size: int = 1
    session_open: tuple[int, int] = (9, 30)
    range_minutes: int = 5
    bar_minutes: int = 5
    last_entry: tuple[int, int] | None = (11, 0)
    flatten_at: tuple[int, int] | None = (15, 50)
    stop: str = "opposite"  # opposite, midpoint
    target_r: float | None = 2.0
    direction: str = "both"  # both, long, short
    max_range_ticks: int | None = None


class ORB:
    def __init__(self, params: Params | None = None, tick_size: float = 0.25):
        self.p = p = params or Params()
        if p.range_minutes < p.bar_minutes or p.range_minutes % p.bar_minutes:
            raise ValueError("The opening range must be a whole number of bars.")
        self.bar_seconds = p.bar_minutes * 60
        self.tick = tick_size
        self.open = p.session_open[0] * 60 + p.session_open[1]
        self.range_end = self.open + p.range_minutes
        self.last_entry = None if p.last_entry is None else p.last_entry[0] * 60 + p.last_entry[1]
        self.flatten = None if p.flatten_at is None else p.flatten_at[0] * 60 + p.flatten_at[1]
        self._tz: dict = {}
        self.day = None
        self.high = self.low = None
        self.complete = self.seen = False
        self.exit_requested = False

    def on_bar(self, bar, live, ctx):
        loc = _local(bar.time, self._tz)
        day, start = loc // 86_400, (loc % 86_400) // 60
        if day != self.day:
            self.day, self.high, self.low, self.complete, self.seen = day, None, None, False, False
        end = start + self.p.bar_minutes
        if start < self.open:
            return []
        if end <= self.range_end:
            self.high = bar.high if self.high is None else max(self.high, bar.high)
            self.low = bar.low if self.low is None else min(self.low, bar.low)
            if end != self.range_end:
                return []
            self.complete = True
            ticks = round((self.high - self.low) / self.tick)
            if self.p.max_range_ticks is not None and ticks > self.p.max_range_ticks:
                self.seen = True
                return [Note(f"Range {ticks} ticks, wider than {self.p.max_range_ticks}: no trade today")]
            return []
        if not self.complete or self.seen:
            return []
        if bar.close > self.high:
            side = LONG
        elif bar.close < self.low:
            side = SHORT
        else:
            return []
        self.seen = True
        what = f"close {bar.close} {'above' if side == LONG else 'below'} the range"
        if (self.p.direction == "long" and side == SHORT) or (self.p.direction == "short" and side == LONG):
            return [Note(f"{what}; skipped ({self.p.direction} only)")]
        if self.last_entry is not None and end > self.last_entry:
            return [Note(f"{what}; skipped, after the entry cutoff")]
        if self.flatten is not None and end >= self.flatten:
            return [Note(f"{what}; skipped, at or after the flatten")]
        if ctx.position != 0 or ctx.entry_pending:
            return [Note(f"{what}; skipped, already in a position")]
        if self.p.stop == "midpoint":
            stop = round_to_tick((self.high + self.low) / 2, self.tick)
        else:
            stop = self.low if side == LONG else self.high
        target = None if self.p.target_r is None else ("r", self.p.target_r)
        return [Enter(side, self.p.size, stop, target, None, what)]

    def on_clock(self, now, ctx):
        if self.flatten is None or ctx.position == 0 or self.exit_requested:
            return []
        if (_local(now, self._tz) % 86_400) // 60 < self.flatten:
            return []
        self.exit_requested = True
        return [Exit("flatten")]

    def on_position(self, position, ctx):
        if position == 0:
            self.exit_requested = False
        return []
