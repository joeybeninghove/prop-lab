"""Blitz's 9-EMA ribbon, ported from Bullpen's RibbonEngine (HubCore/Strategies/Blitz),
itself a port of BGT Terminal's RibbonEngine. Same floating-point steps, so its EMAs and
signals match Bullpen's and Quantower's bar for bar.

A BUY fires on a bar when all 9 lines are bullish, the last signal wasn't a BUY, no signal
fired in the last `cooldown_bars` bars, and EMA12 and EMA36 are at least `min_spread_ticks`
apart. A SELL is the mirror, so signals alternate. Bar 0 seeds every EMA with its close and
never signals.
"""
from __future__ import annotations

from dataclasses import dataclass, field

EMA_LENGTHS = (12, 15, 18, 21, 24, 27, 30, 33, 36)
COUNT = len(EMA_LENGTHS)
ALPHAS = tuple(2.0 / (n + 1) for n in EMA_LENGTHS)

BULLISH, BEARISH, TRANSITION = "bullish", "bearish", "transition"
BUY, SELL = 1, -1


def tone(ema12: float, ema36: float, current: float, previous: float) -> str:
    if ema12 > ema36 and current >= previous:
        return BULLISH
    if ema12 < ema36 and current <= previous:
        return BEARISH
    return TRANSITION


@dataclass
class RibbonEngine:
    tick_size: float
    cooldown_bars: int
    min_spread_ticks: int
    bar_count: int = 0
    emas: list[float] = field(default_factory=list)
    tones: list[str] = field(default_factory=list)
    last_signal: int | None = None
    last_signal_bar: int | None = None

    def append(self, close: float) -> int | None:
        """Folds in the next closed bar's close; returns BUY, SELL or None."""
        index = self.bar_count
        self.bar_count += 1
        if index == 0:
            self.emas = [close] * COUNT
            self.tones = [TRANSITION] * COUNT
            return None
        previous = self.emas
        # Same expression as Swift/C#: (close - prev) * alpha + prev
        self.emas = [(close - previous[i]) * ALPHAS[i] + previous[i] for i in range(COUNT)]
        ema12, ema36 = self.emas[0], self.emas[-1]
        self.tones = [tone(ema12, ema36, self.emas[i], previous[i]) for i in range(COUNT)]

        all_green = all(t == BULLISH for t in self.tones)
        all_red = all(t == BEARISH for t in self.tones)
        if not (all_green or all_red):
            return None
        if self.last_signal_bar is not None and self.last_signal_bar >= index - self.cooldown_bars:
            return None
        if abs(ema12 - ema36) < self.min_spread_ticks * self.tick_size:
            return None
        if all_green and self.last_signal != BUY:
            signal = BUY
        elif all_red and self.last_signal != SELL:
            signal = SELL
        else:
            return None
        self.last_signal = signal
        self.last_signal_bar = index
        return signal
