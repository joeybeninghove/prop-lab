"""Blitz, ported from Bullpen (HubCore/Strategies/Blitz/Blitz.swift): trades the 9-EMA ribbon's
alternating BUY and SELL signals (proplab.ribbon) on closed bars, flattening and flipping on
each one.

- Signals count only on closed bars. Warm-up bars (`live=False`, the backtest's
  `warm_up_until`, `lookback_days` in Bullpen's Replay) build the ribbon and its alternation but
  are never traded. A signal more than one bar old when it arrives is dropped.
- On a signal, an open position is closed first (whatever the direction filters say), then the
  new direction enters at market once flat, if allowed, within 10 s.
- Stop and target in ticks from the fill: a fixed stop (with optional breakeven, and a trail
  after it) or a trailing stop; a fixed target or none. Managed on every price.
- An optional New York trading window: signals outside it aren't traded, and a position still
  open when it closes is flattened.

Past Bullpen (`stop_mode="atr"`): the stop sits `stop_atr` times the signal bars' ATR
(`atr_length`, Wilder's average of true range on back-adjusted prices, as Pine's `ta.atr`) from
the fill, measured at the decision bar's close and rounded to whole ticks; the target is
`target_r` times that stop. `spread_atr` likewise sets the ribbon's minimum EMA12-EMA36 spread in
ATRs (until the ATR has `atr_length` bars, the tick spread applies). So a setting means the same thing at NQ 4,000 and NQ 27,000.

Not ported: joining the last history signal at start (`joinLastSignal`), two target levels, and
30-second bars (the data is 1-minute).
"""
from __future__ import annotations

from dataclasses import dataclass

from .backtest import LONG, SHORT, Enter, Exit, Note
from .ribbon import BUY, RibbonEngine
from .stops import EVERY_PRICE, StopManagement, round_to_tick

FIXED, TRAILING, ATR = "fixed", "trailing", "atr"
TIMEFRAMES = (60, 120, 180, 300, 600, 900, 1800, 3600, 7200, 14_400)


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


@dataclass
class BlitzParams:
    size: int = 1
    bar_seconds: int = 300
    min_spread_ticks: int = 15
    cooldown_bars: int = 5
    lookback_days: int = 10

    stop_mode: str = FIXED
    stop_ticks: int = 40
    move_to_breakeven: bool = False
    breakeven_trigger_ticks: int = 30
    breakeven_offset_ticks: int = 0
    trail_after_breakeven: bool = False
    trail_activation_ticks: int = 0
    trailing_ticks: int = 40  # the trailing stop's distance, and the trail after breakeven

    take_profit: bool = True
    take_profit_ticks: int = 80

    atr_length: int = 14  # stop_mode ATR only
    stop_atr: float = 1.5
    target_r: float = 2.0
    spread_atr: float | None = None  # the ribbon's min spread in ATRs instead of ticks (any stop mode)

    allow_longs: bool = True
    allow_shorts: bool = True

    use_window: bool = False
    window_start: tuple[int, int] = (10, 0)
    window_end: tuple[int, int] = (16, 0)
    flatten_at_window_close: bool = True

    @property
    def problems(self) -> list[str]:
        found = []
        if self.bar_seconds not in TIMEFRAMES:
            found.append("Pick a timeframe from 1 minute to 4 hours.")
        if self.size < 1:
            found.append("The size must be at least 1 contract.")
        if self.min_spread_ticks < 0 or self.cooldown_bars < 0:
            found.append("The spread and cooldown can't be negative.")
        if not 1 <= self.lookback_days <= 90:
            found.append("History lookback must be 1 to 90 days.")
        if self.stop_mode == FIXED and self.stop_ticks < 1:
            found.append("The stop must be at least 1 tick.")
        if self.stop_mode == TRAILING and self.trailing_ticks < 1:
            found.append("The trailing stop must be at least 1 tick.")
        if self.move_to_breakeven and self.stop_mode == FIXED:
            if self.breakeven_trigger_ticks < 1:
                found.append("The breakeven trigger must be at least 1 tick.")
            if self.trail_after_breakeven and self.trailing_ticks < 1:
                found.append("The trail after breakeven must be at least 1 tick.")
        if self.stop_mode not in (FIXED, TRAILING, ATR):
            found.append("The stop is fixed, trailing or ATR.")
        if self.spread_atr is not None and self.spread_atr < 0:
            found.append("The spread in ATRs can't be negative.")
        if self.stop_mode == ATR and (self.atr_length < 1 or self.stop_atr <= 0 or self.target_r <= 0):
            found.append("The ATR length, the stop's ATR multiple and the target's R must be above 0.")
        if self.take_profit and self.stop_mode != ATR and self.take_profit_ticks < 1:
            found.append("The target must be at least 1 tick.")
        if not self.allow_longs and not self.allow_shorts:
            found.append("Allow longs, shorts or both.")
        return found

    @property
    def target(self) -> tuple | None:
        if not self.take_profit:
            return None
        return ("r", self.target_r) if self.stop_mode == ATR else ("ticks", self.take_profit_ticks)

    @property
    def stop_management(self) -> StopManagement:
        if self.stop_mode == TRAILING:
            return StopManagement(stop_ticks_from_fill=self.trailing_ticks, trail=("ticks", self.trailing_ticks), timing=EVERY_PRICE)
        if not self.move_to_breakeven:
            return StopManagement(stop_ticks_from_fill=self.stop_ticks, timing=EVERY_PRICE)
        trail = self.trail_after_breakeven
        return StopManagement(
            stop_ticks_from_fill=self.stop_ticks, breakeven_after=("ticks", self.breakeven_trigger_ticks),
            breakeven_lock_ticks=self.breakeven_offset_ticks,
            trail=("ticks", self.trailing_ticks) if trail else None,
            trail_after=("ticks", self.trail_activation_ticks) if trail and self.trail_activation_ticks > 0 else None,
            trail_after_breakeven=trail, timing=EVERY_PRICE,
        )

    @property
    def stop_distance_ticks(self) -> int:
        return self.stop_ticks if self.stop_mode == FIXED else self.trailing_ticks

    def window_contains(self, minute: int) -> bool:
        if not self.use_window:
            return True
        start = self.window_start[0] * 60 + self.window_start[1]
        end = self.window_end[0] * 60 + self.window_end[1]
        if start == end:
            return True
        return start <= minute < end if start < end else minute >= start or minute < end


class Blitz:
    FLIP_TIMEOUT = 10  # seconds a flip waits for the old position to close

    def __init__(self, params: BlitzParams | None = None, tick_size: float = 0.25):
        params = params or BlitzParams()
        if params.problems or tick_size <= 0:
            raise ValueError("; ".join(params.problems) or "The tick size must be above 0.")
        self.params = params
        self.tick = tick_size
        self.engine = RibbonEngine(tick_size, params.cooldown_bars, params.min_spread_ticks)
        # (signal, bar end, live, the bar's real close)
        self.last_signal: tuple[int, int, bool, float] | None = None
        self.pending_flip: tuple[int, int] | None = None
        self.window_was_open: bool | None = None
        self.exit_requested = False
        self.last_close: float | None = None
        self.atr = WilderATR(params.atr_length)

    @property
    def bar_seconds(self) -> int:
        return self.params.bar_seconds

    def on_bar(self, bar, live: bool, ctx) -> list:
        p = self.params
        bar_end = bar.time + p.bar_seconds
        self.last_close = bar.close
        offset = bar.signal - bar.close
        atr = self.atr.append(bar.high + offset, bar.low + offset, bar.signal)
        if p.spread_atr is not None and atr is not None:
            self.engine.min_spread_ticks = p.spread_atr * atr / self.tick
        signal = self.engine.append(bar.signal)
        if signal is None:
            return []
        self.last_signal = (signal, bar_end, live, bar.close)
        if not live:
            return []  # history rebuilds the ribbon; its signals aren't traded

        name = "BUY" if signal == BUY else "SELL"
        age = ctx.now - bar_end
        if age > p.bar_seconds:
            return [Note(f"{name} signal dropped: {int(age // 60)} min old")]
        if not p.window_contains(ctx.minute):
            return [Note(f"{name} signal outside the trading window; not traded")]
        allowed = p.allow_longs if signal == BUY else p.allow_shorts
        what = f"{name} signal on the bar closing {hhmm(ctx.minute)}"

        if ctx.position != 0:
            # The ribbon flipped: out first, whatever the direction filters say.
            self.pending_flip = (signal, ctx.now) if allowed else None
            self.exit_requested = True
            intents = [Exit(f"{what}: flattening first")]
            if not allowed:
                intents.append(Note(f"{'Long' if signal == BUY else 'Short'} entries are off: staying flat"))
            return intents
        if not allowed:
            return [Note(f"{what} skipped: {'long' if signal == BUY else 'short'} entries are off")]
        if ctx.entry_pending:
            return [Note(f"{what} skipped: an entry is already on its way")]
        return [self.entry(signal, what, bar.close)]

    def on_position(self, position: int, ctx) -> list:
        if position != 0:
            return []
        self.exit_requested = False
        flip, self.pending_flip = self.pending_flip, None
        if flip is None:
            return []
        if ctx.now - flip[1] > self.FLIP_TIMEOUT:
            return [Note(f"The flip to {'long' if flip[0] == BUY else 'short'} dropped: the old position took over 10 s to close")]
        if self.last_close is None:
            return []
        return [self.entry(flip[0], f"{'BUY' if flip[0] == BUY else 'SELL'} signal: the flip after flattening", self.last_close)]

    def on_clock(self, now: int, ctx) -> list:
        """Flattens when the trading window closes."""
        p = self.params
        if not p.use_window:
            return []
        is_open = p.window_contains(ctx.minute)
        was_open, self.window_was_open = self.window_was_open, is_open
        if not (was_open is True and not is_open):
            if was_open is False and is_open:
                self.pending_flip = None
            return []
        self.pending_flip = None
        if not p.flatten_at_window_close or ctx.position == 0 or self.exit_requested:
            return []
        self.exit_requested = True
        return [Exit(f"The trading window closed at {hhmm(p.window_end[0] * 60 + p.window_end[1])}")]

    def entry(self, signal: int, reason: str, close: float):
        """A market entry: the stop and target go in ticks from the fill; `close` only sizes the
        risk check before it."""
        side = LONG if signal == BUY else SHORT
        p = self.params
        if p.stop_mode == ATR:
            if self.atr.value is None:
                return Note(f"{reason} skipped: no ATR yet")
            ticks = max(1, int(round_to_tick(p.stop_atr * self.atr.value / self.tick, 1)))
            rule = StopManagement(stop_ticks_from_fill=ticks, timing=EVERY_PRICE)
        else:
            ticks, rule = p.stop_distance_ticks, p.stop_management
        stop = round_to_tick(close - side * ticks * self.tick, self.tick)
        return Enter(side, p.size, stop, p.target, rule, reason)


class WilderATR:
    """Wilder's average true range (Pine's `ta.atr`): the first value is the simple average of
    the first `length` true ranges, then each is (previous × (length − 1) + TR) ÷ length."""

    def __init__(self, length: int):
        self.length = length
        self.prev_close: float | None = None
        self.seed: list[float] = []
        self.value: float | None = None

    def append(self, high: float, low: float, close: float) -> float | None:
        if self.prev_close is None:
            tr = high - low
        else:
            tr = max(high, self.prev_close) - min(low, self.prev_close)
        self.prev_close = close
        if self.value is None:
            self.seed.append(tr)
            if len(self.seed) == self.length:
                self.value = sum(self.seed) / self.length
        else:
            self.value = (self.value * (self.length - 1) + tr) / self.length
        return self.value
