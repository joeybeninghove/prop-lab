"""London Sweep: Bullpen's ICT model on the NY AM session (`Sources/HubCore/Strategies/LondonSweep/`,
Joey's rules, Dec 2, 2026), ported for `backtest.run`.

- **Levels.** The London session (`london_start` to `ny_start`, 00:00-08:00 New York) gives the
  liquidity: its high and low. The midnight open is the open of the day's first bar, if it starts
  within 15 minutes of 00:00.
- **The sweep.** From `ny_start`, the first bar to trade past the London high or low sets the day:
  the high taken means shorts, the low longs. A bar taking both is read by its open (the nearer
  level went first). Gaps of the other direction are dropped.
- **Gaps.** Bullish when the third bar's low is above the first bar's high, at least
  `min_gap_ticks`; bearish mirrored. `gap_window`: "after_sweep" (the third bar at or after the
  sweep bar), "since_ny_start" or "since_london_start". Only gaps whose third bar starts before
  `ny_end` count.
- **Inversion.** After a high sweep, a bearish bar closing below a bullish gap's bottom inverts it:
  short at market. A low sweep mirrors it. Any other close through a gap spends it.
- **The trade.** Stop `stop_buffer_ticks` past the NY AM high (short) or low (long) so far, the
  inverting bar included; target the midnight open. Skipped when the midnight open isn't beyond
  the close, while a trade is open or entering, or when the bar ends after `ny_end`.
- **Attempts.** A stop-out lets the next inversion try again, up to `max_attempts` (None: no
  limit); reaching the midnight open ends the day. A trade open at `ny_end` is held; the replay's
  16:00 risk flatten still applies.

Bullpen's history, reseed and before-start handling isn't ported: the lab replays every bar live.
Whether a trade won is read as Bullpen does it: from the last price at the exit, else from the bar
that ended it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .backtest import LONG, SHORT, Enter, Note

_NY = ZoneInfo("America/New_York")


class _NYClock:
    """New York date and minute of the day for Unix seconds, cached by UTC hour."""

    def __init__(self):
        self._offsets: dict[int, int] = {}

    def local(self, t: int) -> int:
        hour = t // 3600
        off = self._offsets.get(hour)
        if off is None:
            off = int(datetime.fromtimestamp(hour * 3600, timezone.utc).astimezone(_NY).utcoffset().total_seconds())
            self._offsets[hour] = off
        return t + off

    def day_and_minute(self, t: int) -> tuple[int, int]:
        loc = self.local(t)
        return loc // 86_400, (loc % 86_400) // 60


@dataclass(frozen=True)
class Params:
    size: int = 1
    bar_seconds: int = 60
    london_start: tuple[int, int] = (0, 0)
    ny_start: tuple[int, int] = (8, 0)
    ny_end: tuple[int, int] = (13, 0)
    min_gap_ticks: int = 4
    gap_window: str = "after_sweep"  # after_sweep, since_ny_start, since_london_start
    stop_buffer_ticks: int = 2
    max_attempts: int | None = None
    allow_longs: bool = True
    allow_shorts: bool = True


@dataclass
class Gap:
    bullish: bool
    top: float
    bottom: float
    formed_at: int  # the third bar's start
    ticks: int
    state: str = "open"  # open, inverted, spent


@dataclass
class Setup:
    side: int
    time: int  # the inverting bar's start
    closes_at: int
    close: float
    stop: float
    target: float
    status: str  # entering, open, won, lost, not_filled, skipped
    attempt: int | None = None
    why: str = ""


@dataclass
class Day:
    day: int  # New York date as days since 1970
    midnight_open: float | None = None
    london_high: float | None = None
    london_low: float | None = None
    ny_high: float | None = None
    ny_low: float | None = None
    sweep_high: bool | None = None  # None: no sweep yet
    sweep_time: int | None = None
    gaps: list[Gap] = field(default_factory=list)
    setups: list[Setup] = field(default_factory=list)

    @property
    def attempts(self) -> int:
        return sum(1 for s in self.setups if s.attempt is not None)

    @property
    def target_reached(self) -> bool:
        return any(s.status == "won" for s in self.setups)


class LondonSweep:
    def __init__(self, params: Params | None = None, tick_size: float = 0.25):
        self.p = p = params or Params()
        if p.bar_seconds % 60 or p.bar_seconds > 900:
            raise ValueError("Bars from 1 to 15 minutes.")
        self.bar_seconds = p.bar_seconds
        self.tick = tick_size
        self.clock = _NYClock()
        self.london_start = p.london_start[0] * 60 + p.london_start[1]
        self.ny_start = p.ny_start[0] * 60 + p.ny_start[1]
        self.ny_end = p.ny_end[0] * 60 + p.ny_end[1]
        self.days: list[Day] = []
        self.previous: list = []
        self.active: Setup | None = None
        self.awaiting = False
        self.last_price: float | None = None

    # Helpers

    def _round(self, value: float) -> float:
        q = value / self.tick
        n = int(q + 0.5) if q >= 0 else -int(-q + 0.5)
        return n * self.tick

    def _ticks(self, points: float) -> int:
        q = points / self.tick
        return int(q + 0.5) if q >= 0 else -int(-q + 0.5)

    def _allows(self, side: int) -> bool:
        return self.p.allow_longs if side == LONG else self.p.allow_shorts

    def _watching(self, d: Day) -> bool:
        if d.sweep_high is not None and not self._allows(SHORT if d.sweep_high else LONG):
            return False
        if d.target_reached:
            return False
        m = self.p.max_attempts
        if m is not None and d.attempts >= m and not any(x is self.active for x in d.setups):
            return False
        return True

    # Events

    def on_bar(self, bar, live, ctx):
        if ctx.last_price is not None:
            self.last_price = ctx.last_price
        day_num, minute = self.clock.day_and_minute(bar.time)
        day_start = bar.time - minute * 60 - (self.clock.local(bar.time) % 60)
        if not self.days or self.days[-1].day != day_num:
            self.days.append(Day(day_num))
            if len(self.days) > 400:
                del self.days[0]
            self.previous = []
        d = self.days[-1]
        intents = []

        # The levels.
        if d.midnight_open is None and minute < 15:
            d.midnight_open = bar.open
        if self.london_start <= minute < self.ny_start:
            if d.london_high is None or bar.high > d.london_high:
                d.london_high = bar.high
            if d.london_low is None or bar.low < d.london_low:
                d.london_low = bar.low
        in_session = self.ny_start <= minute < self.ny_end
        if in_session:
            if d.ny_high is None or bar.high > d.ny_high:
                d.ny_high = bar.high
            if d.ny_low is None or bar.low < d.ny_low:
                d.ny_low = bar.low

        # A trade this bar ends.
        intents += self._resolve(bar)

        # The sweep.
        if in_session and d.sweep_high is None and d.london_high is not None and d.london_low is not None:
            took_high, took_low = bar.high > d.london_high, bar.low < d.london_low
            if took_high or took_low:
                is_high = abs(bar.open - d.london_high) <= abs(bar.open - d.london_low) if took_high and took_low else took_high
                d.sweep_high, d.sweep_time = is_high, bar.time
                d.gaps = [g for g in d.gaps if g.bullish == is_high]

        # Gaps this bar completes, then closes through them.
        if len(self.previous) == 2:
            self._form_gap(d, self.previous[0], bar, minute, day_start)
        self.previous = (self.previous + [bar])[-2:]
        intents += self._inversions(d, bar, minute, ctx)
        return intents

    def _form_gap(self, d: Day, first, third, minute: int, day_start: int) -> None:
        if minute >= self.ny_end:
            return
        w = self.p.gap_window
        if w == "after_sweep":
            frm = d.sweep_time
        elif w == "since_ny_start":
            frm = day_start + self.ny_start * 60
        else:
            frm = day_start + self.london_start * 60
        if frm is None or third.time < frm:
            return
        wants_bull = self.p.allow_shorts and (d.sweep_high is None or d.sweep_high)
        wants_bear = self.p.allow_longs and (d.sweep_high is None or not d.sweep_high)
        if wants_bull and third.low > first.high:
            ticks = self._ticks(third.low - first.high)
            if ticks >= self.p.min_gap_ticks:
                d.gaps.append(Gap(True, third.low, first.high, third.time, ticks))
        if wants_bear and third.high < first.low:
            ticks = self._ticks(first.low - third.high)
            if ticks >= self.p.min_gap_ticks:
                d.gaps.append(Gap(False, first.low, third.high, third.time, ticks))

    def _inversions(self, d: Day, bar, minute: int, ctx):
        inverted = 0
        for g in d.gaps:
            if g.state != "open" or g.formed_at >= bar.time:
                continue
            if not (bar.close < g.bottom if g.bullish else bar.close > g.top):
                continue
            other_color = bar.close < bar.open if g.bullish else bar.close > bar.open
            if d.sweep_high is not None and d.sweep_high == g.bullish and other_color:
                g.state = "inverted"
                inverted += 1
            else:
                g.state = "spent"
        end_minute = minute + self.bar_seconds // 60
        if not inverted or d.sweep_high is None or end_minute > self.ny_end or not self._watching(d):
            return []
        target = d.midnight_open
        extreme = d.ny_high if d.sweep_high else d.ny_low
        if target is None or extreme is None:
            return []
        short = d.sweep_high
        side = SHORT if short else LONG
        buffer = self.p.stop_buffer_ticks * self.tick
        stop = self._round(extreme + buffer if short else extreme - buffer)
        setup = Setup(side, bar.time, bar.time + self.bar_seconds, bar.close, stop, target, "entering")
        if self.active is not None:
            setup.status, setup.why = "skipped", "a trade is still open"
        elif ctx.position != 0 or ctx.entry_pending:
            setup.status, setup.why = "skipped", "already in a position"
        elif not (target < bar.close if short else target > bar.close):
            setup.status, setup.why = "skipped", "the midnight open isn't beyond the entry"
        d.setups.append(setup)
        if setup.status == "skipped":
            return [Note(f"Skipped: {setup.why}")]
        setup.attempt = d.attempts + 1
        self.active = setup
        self.awaiting = False
        why = f"{'Short' if short else 'Long'} attempt {setup.attempt}: inversion after the London {'high' if short else 'low'} sweep"
        return [Enter(side, self.p.size, stop, ("price", target), None, why)]

    def _resolve(self, bar):
        s = self.active
        if s is None or s.status != "open" or not self.awaiting:
            return []
        short = s.side == SHORT
        stopped = bar.high >= s.stop if short else bar.low <= s.stop
        reached = bar.low <= s.target if short else bar.high >= s.target
        return self._finish(reached and not stopped)

    def _finish(self, won: bool):
        s = self.active
        s.status = "won" if won else "lost"
        self.active = None
        self.awaiting = False
        return [Note(f"Attempt {s.attempt} {'reached the midnight open' if won else 'was stopped out'}")]

    def on_position(self, position, ctx):
        s = self.active
        if s is None:
            return []
        if position != 0 and s.status == "entering":
            s.status = "open"
            return []
        if position != 0 or s.status != "open":
            return []
        price = ctx.last_price if ctx.last_price is not None else self.last_price
        if price is not None:
            short = s.side == SHORT
            if (price <= s.target) if short else (price >= s.target):
                return self._finish(True)
            if (price >= s.stop) if short else (price <= s.stop):
                return self._finish(False)
        self.awaiting = True
        return []

    def on_clock(self, now, ctx):
        s = self.active
        # An entry that never filled (refused): not an attempt.
        if s is not None and s.status == "entering" and now > s.closes_at and ctx.position == 0 and not ctx.entry_pending:
            s.status, s.attempt = "not_filled", None
            self.active = None
            return [Note("The entry didn't fill: it doesn't count")]
        return []
