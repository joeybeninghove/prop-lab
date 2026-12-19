"""Test helpers: New York times, bars, and a small 5-minute ORB like Bullpen's, which its
BacktesterTests replay."""
from __future__ import annotations

import pandas as pd

from proplab.backtest import LONG, SHORT, Bar, Enter, Exit, Note

NY = "America/New_York"
MONDAY = "2026-11-16"
TUESDAY = "2026-11-17"


def at(hour: int, minute: int, second: float = 0, day: str = MONDAY) -> int:
    return int(pd.Timestamp(f"{day} {hour:02d}:{minute:02d}", tz=NY).timestamp() + second)


def bar(hour, minute, o, h, l, c, day=MONDAY) -> Bar:
    return Bar(at(hour, minute, day=day), o, h, l, c)


def minute_of(seconds: int) -> int:
    t = pd.Timestamp(seconds, unit="s", tz="UTC").tz_convert(NY)
    return t.hour * 60 + t.minute


def ny_time(seconds: int) -> str:
    return pd.Timestamp(seconds, unit="s", tz="UTC").tz_convert(NY).strftime("%H:%M:%S")


class ORB:
    """Bullpen's OpeningRangeBreakout defaults: the 9:30 bar is the range; the first close beyond
    it enters at market (one trade a day, none after 11:00), stop at the other side, target 2R
    from the fill, flatten at 15:50 sent on the clock."""

    bar_seconds = 300

    def __init__(self, flatten_at=(15, 50), stop_management=None):
        self.flatten = None if flatten_at is None else flatten_at[0] * 60 + flatten_at[1]
        self.stop_management = stop_management
        self.range = None
        self.day = None
        self.traded = False
        self.flattened = False

    def on_bar(self, bar, live, ctx):
        day = pd.Timestamp(bar.time, unit="s", tz="UTC").tz_convert(NY).date()
        if day != self.day:
            self.day, self.range, self.traded, self.flattened = day, None, False, False
        start = minute_of(bar.time)
        if start == 9 * 60 + 30:
            self.range = (bar.low, bar.high)
            return [Note(f"Opening range {bar.low}–{bar.high}, {int((bar.high - bar.low) / 0.25)} ticks")]
        if self.range is None or self.traded or ctx.position != 0 or ctx.minute > 11 * 60:
            return []
        low, high = self.range
        if bar.close > high:
            self.traded = True
            return [Enter(LONG, 1, low, ("r", 2), self.stop_management, "breakout up")]
        if bar.close < low:
            self.traded = True
            return [Enter(SHORT, 1, high, ("r", 2), self.stop_management, "breakout down")]
        return []

    def on_clock(self, now, ctx):
        if self.flatten is not None and ctx.minute >= self.flatten and ctx.position != 0 and not self.flattened:
            self.flattened = True
            return [Exit("flatten")]
        return []

    def on_position(self, position, ctx):
        return []
