"""Breakeven and trailing stops, ported from Bullpen's StopManagement and StopTracker
(HubCore/Engine/StopManagement.swift). The stop only ever tightens; a move at or past the price
exits at market instead (the backtest handles that part).

Distances are ("ticks", n) or ("r", multiple), where 1 R is the entry fill to the first stop.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

BAR_CLOSE, EVERY_PRICE = "bar_close", "every_price"


def round_to_tick(price: float, tick: float) -> float:
    """Nearest tick, halves away from zero (Swift's `.rounded()`), without float residue."""
    ticks = price / tick
    ticks = math.copysign(math.floor(abs(ticks) + 0.5), ticks)
    return round(ticks * tick, 10)


def points(distance: tuple[str, float], risk: float, tick: float) -> float:
    kind, value = distance
    return value * tick if kind == "ticks" else value * risk


def describe(distance: tuple[str, float]) -> str:
    kind, value = distance
    if kind == "ticks":
        return f"{value} tick{'' if value == 1 else 's'}"
    return f"{value:g} R"


@dataclass(frozen=True)
class StopManagement:
    stop_ticks_from_fill: int | None = None
    breakeven_after: tuple[str, float] | None = None
    breakeven_lock_ticks: int = 0
    trail: tuple[str, float] | None = None
    trail_after: tuple[str, float] | None = None
    trail_after_breakeven: bool = False
    timing: str = BAR_CLOSE

    @property
    def is_empty(self) -> bool:
        return self.stop_ticks_from_fill is None and self.breakeven_after is None and self.trail is None

    @property
    def problems(self) -> list[str]:
        found = []
        if self.stop_ticks_from_fill is not None and self.stop_ticks_from_fill < 1:
            found.append("The stop needs to be at least 1 tick from the fill.")
        if self.breakeven_after is not None and not _positive(self.breakeven_after):
            found.append("Breakeven needs a trigger above 0.")
        if self.breakeven_lock_ticks < 0:
            found.append("The breakeven lock can't be negative.")
        if self.trail is not None and not _positive(self.trail):
            found.append("The trail needs a distance above 0.")
        if self.trail_after is not None and self.trail_after[1] < 0:
            found.append(f"The trail can't start below 0 {'R' if self.trail_after[0] == 'r' else 'ticks'}.")
        if self.trail_after_breakeven and self.breakeven_after is None:
            found.append("Trailing after breakeven needs breakeven on.")
        return found


def _positive(distance: tuple[str, float]) -> bool:
    kind, value = distance
    return value >= 1 if kind == "ticks" else value > 0


def initial_stop(rule: StopManagement | None, side: int, fill: float, planned: float, tick: float) -> float:
    """The first stop for a fill: `stop_ticks_from_fill` from it, or the strategy's price."""
    if rule is None or rule.stop_ticks_from_fill is None:
        return planned
    return round_to_tick(fill - side * rule.stop_ticks_from_fill * tick, tick)


class StopTracker:
    """One open trade's stop under a StopManagement: the best price, the breakeven latch, and
    proposals for tighter stops. `side` is +1 long, -1 short."""

    def __init__(self, rule: StopManagement, side: int, entry: float, initial: float):
        self.rule = rule
        self.side = side
        self.entry = entry
        self.initial_stop = initial
        self.stop = initial
        self.best = entry
        self.breakeven_reached = False

    @property
    def risk(self) -> float:
        return abs(self.entry - self.initial_stop)

    def observe(self, best: float) -> None:
        self.best = max(self.best, best) if self.side > 0 else min(self.best, best)

    def shift(self, by: float) -> None:
        """Moves every level by `by` points (a roll onto a contract priced `by` higher)."""
        self.entry += by
        self.initial_stop += by
        self.stop += by
        self.best += by

    def proposal(self, now: float, tick: float) -> tuple[float, str] | None:
        if self.risk <= 0:
            return None
        rule, long = self.rule, self.side > 0
        progress = self.best if rule.timing == EVERY_PRICE else now
        favorable = progress - self.entry if long else self.entry - progress
        candidates = []
        if rule.breakeven_after is not None:
            if favorable >= points(rule.breakeven_after, self.risk, tick) - 1e-9:
                self.breakeven_reached = True
            if self.breakeven_reached:
                lock_ticks = rule.breakeven_lock_ticks
                if rule.breakeven_after[0] == "ticks":
                    lock_ticks = max(0, min(lock_ticks, int(rule.breakeven_after[1]) - 1))
                lock = lock_ticks * tick
                text = f" plus {lock_ticks} tick{'' if lock_ticks == 1 else 's'}" if lock_ticks > 0 else ""
                candidates.append((self.entry + lock if long else self.entry - lock,
                                   f"breakeven{text} after {describe(rule.breakeven_after)}"))
        if rule.trail is not None and (not rule.trail_after_breakeven or self.breakeven_reached):
            start = points(rule.trail_after, self.risk, tick) if rule.trail_after is not None else 0
            if favorable >= start - 1e-9:
                distance = points(rule.trail, self.risk, tick)
                candidates.append((self.best - distance if long else self.best + distance,
                                   f"trailing {describe(rule.trail)} behind {self.best}"))
        if not candidates:
            return None
        price, why = (max if long else min)(candidates, key=lambda c: c[0])
        ticks = math.floor(price / tick + 1e-9) if long else math.ceil(price / tick - 1e-9)
        price = round_to_tick(ticks * tick, tick)
        return (price, why) if (price > self.stop if long else price < self.stop) else None

    def moved(self, price: float) -> None:
        self.stop = price
