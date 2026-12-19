"""Bullpen's Backtester (HubCore/Replay/Backtester.swift), ported for one strategy, one
contract and single-target trades.

Fills, as Bullpen plays them:
- An entry decided at a bar's close is a market order: it fills at the next bar's open plus
  slippage. Its stop goes at the strategy's price, or `stop_ticks_from_fill` from the fill; its
  target is measured from the fill. A fill already past the stop exits at once (`through_stop`).
- In each bar a stop fills at its price, or at a worse open, less slippage; a target (a limit)
  at its price, or at a better open. A bar that touches both counts as the stop.
- At each bar's close the stop rule may tighten the stop (counting from the next bar); a move at
  or past the close exits at the next open (`moved_stop`).
- A strategy exit, and the risk engine's flatten at `flatten_at` (16:00 New York by default,
  from then until 18:00), fill at the next bar's open less slippage. A trade still open when
  the data ends closes at the last close.
- Costs are per contract per side.

Live rules Bullpen's Replay leaves out (off by default, so a plain run matches Replay):
- `entry_window`: the risk engine's entry window (09:30-15:45 New York by default live). An
  entry decided at a bar close outside it is refused; exits and the 16:00 flatten still run.
- `holiday_closes`: CME's early closes, found from the data (a weekday whose day session's last
  bar ends before 16:30 New York). As the risk engine does, entries are refused and an open trade
  is flattened from 25 minutes before that close (Topstep's cutoff is 15 minutes before it, the
  flatten 10 before that) until 18:00.

Where this goes past Bullpen (`intrabar="1m"`, the default): when the signal bars carry their
1-minute bars, the stop and target are checked minute by minute inside each signal bar (still
stop-first inside one minute), and the stop rule runs after each minute. `intrabar="bar"`
plays exactly Bullpen's rules on the signal bars.

Prices: fills and P&L use the real prices of the contract traded. A trade open across a roll
moves its entry, stop and target by the roll's gap, as a roll to the new contract would (the
roll's own costs aren't charged); `Trade.rolls` counts them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .stops import StopManagement, StopTracker, initial_stop, round_to_tick

NY = "America/New_York"
LONG, SHORT = 1, -1
DAY_END = 18 * 60  # the trading day ends at 18:00 New York


# MARK: - Contracts, bars, intents


@dataclass(frozen=True)
class Contract:
    name: str
    tick_size: float
    tick_value: float

    @property
    def per_point(self) -> float:
        return self.tick_value / self.tick_size

    def round(self, price: float) -> float:
        return round_to_tick(price, self.tick_size)


MNQ = Contract("MNQ", 0.25, 0.5)
MES = Contract("MES", 0.25, 1.25)


class Bar:
    """One signal bar: `time` is its start (Unix seconds, UTC); `signal` is the price the
    strategy's indicators read (back-adjusted), the rest are real prices."""

    __slots__ = ("time", "open", "high", "low", "close", "signal")

    def __init__(self, time, open, high, low, close, signal=None):
        self.time, self.open, self.high, self.low, self.close = int(time), open, high, low, close
        self.signal = close if signal is None else signal


class Context:
    """What the strategy sees: the time (Unix seconds), its New York minute of the day, the
    signed position (0 flat), whether an entry is on its way, the last close, the stop."""

    __slots__ = ("now", "minute", "position", "entry_pending", "last_price", "stop")

    def __init__(self, now=0, minute=0, position=0, entry_pending=False, last_price=None, stop=None):
        self.now, self.minute, self.position = now, minute, position
        self.entry_pending, self.last_price, self.stop = entry_pending, last_price, stop


@dataclass
class Enter:
    side: int
    size: int
    stop: float
    target: tuple | None  # ("ticks", n), ("r", multiple), ("price", p) or None
    stop_management: StopManagement | None
    reason: str


@dataclass
class Exit:
    reason: str


@dataclass
class Note:
    text: str


@dataclass
class MoveStop:
    price: float
    reason: str


def ny_minutes(seconds: np.ndarray) -> np.ndarray:
    """Minute of the day in New York for Unix seconds."""
    local = pd.to_datetime(np.asarray(seconds, dtype="int64"), unit="s", utc=True).tz_convert(NY)
    return np.asarray(local.hour * 60 + local.minute, dtype=np.int32)


@dataclass
class Bars:
    """Signal bars, with the 1-minute bars inside each when built from 1-minute data."""

    bar_seconds: int
    start: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    signal: np.ndarray
    offset: np.ndarray  # back-adjusted minus real: changes at a roll
    end_minute: np.ndarray  # New York minute of the day of each bar's end
    sub_lo: np.ndarray | None = None
    sub_hi: np.ndarray | None = None
    minutes: dict | None = None  # start, open, high, low, close, offset, end_minute

    def __len__(self):
        return len(self.start)

    @classmethod
    def from_list(cls, bars: list[Bar], bar_seconds: int) -> Bars:
        bars = sorted(bars, key=lambda b: b.time)
        start = np.array([b.time for b in bars], dtype="int64")
        col = lambda name: np.array([getattr(b, name) for b in bars], dtype=float)
        return cls(bar_seconds, start, col("open"), col("high"), col("low"), col("close"), col("signal"),
                   np.zeros(len(bars)), ny_minutes(start + bar_seconds))

    @classmethod
    def from_minutes(cls, df: pd.DataFrame, bar_seconds: int) -> Bars:
        """Time bars aligned on `bar_seconds` in UTC from one market's 1-minute bars, as
        Bullpen's bar builder makes them (no bar for an empty interval)."""
        if bar_seconds % 60 or 86_400 % bar_seconds:
            raise ValueError("Signal bars must be whole minutes that divide a day (1 minute to 4 hours).")
        secs = np.asarray(df.index.as_unit("ns").asi8 // 10**9, dtype="int64")
        o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        adj = df["adj_close"].to_numpy(float) if "adj_close" in df else c
        off = adj - c
        key = secs // bar_seconds
        lo = np.flatnonzero(np.r_[True, key[1:] != key[:-1]])
        hi = np.r_[lo[1:], len(secs)]
        start = key[lo] * bar_seconds
        minutes = dict(start=secs, open=o, high=h, low=l, close=c, offset=off, end_minute=ny_minutes(secs + 60))
        return cls(bar_seconds, start, o[lo], np.maximum.reduceat(h, lo), np.minimum.reduceat(l, lo), c[hi - 1],
                   adj[hi - 1], off[hi - 1], ny_minutes(start + bar_seconds), lo, hi, minutes)

    def bar(self, k: int) -> Bar:
        return Bar(self.start[k], self.open[k], self.high[k], self.low[k], self.close[k], self.signal[k])


# MARK: - Results


@dataclass
class Trade:
    side: int
    size: int
    entry_time: int
    entry_price: float
    stop: float  # the first stop (the trade's risk)
    target: float | None
    exit_time: int
    exit_price: float
    exit: str  # stop, target, strategy, through_stop, end_of_data, moved_stop, risk_flatten, holiday_flatten
    reason: str
    gross: float
    costs: float
    risk_per_contract: float
    rolls: int = 0

    @property
    def net(self) -> float:
        return self.gross - self.costs


@dataclass
class ReplaySettings:
    cost_per_side: float = 0.61
    slippage_ticks: int = 1
    max_risk_per_trade: float | None = None
    flatten_at: tuple[int, int] | None = (16, 0)
    warm_up_until: int | None = None  # Unix seconds: bars before it only warm the strategy up
    intrabar: str = "1m"  # "1m" or "bar"
    entry_window: tuple[tuple[int, int], tuple[int, int]] | None = None  # ((9, 30), (15, 45)) as live
    holiday_closes: bool = False


LIVE_WINDOW = ((9, 30), (15, 45))
HOLIDAY_LEAD_MINUTES = 25  # Topstep's 15 before the close, and the risk engine's 10 before that


def in_window(minute: int, window) -> bool:
    start = window[0][0] * 60 + window[0][1]
    end = window[1][0] * 60 + window[1][1]
    if start == end:
        return True
    return start <= minute < end if start < end else minute >= start or minute < end


def early_closes(bars: Bars) -> dict:
    """{New York date: close minute} for weekdays whose day session (bars starting before 17:00)
    ends before 16:30 New York, from the 1-minute bars if the signal bars carry them."""
    if bars.minutes is not None:
        start, length = bars.minutes["start"], 60
    else:
        start, length = bars.start, bars.bar_seconds
    if not len(start):
        return {}
    local = pd.to_datetime(np.asarray(start, dtype="int64"), unit="s", utc=True).tz_convert(NY)
    minute = np.asarray(local.hour * 60 + local.minute, dtype=np.int32) + length // 60
    day = local.normalize().tz_localize(None)
    frame = pd.DataFrame({"day": day, "minute": minute})
    frame = frame[(minute - length // 60) < 17 * 60]
    close = frame.groupby("day")["minute"].max()
    first, last = day.min(), day.max()
    close = close[(close.index.dayofweek < 5) & (close < 16 * 60 + 30) & (close.index > first) & (close.index < last)]
    return {d.date(): int(m) for d, m in close.items()}


def holiday_blocks(bars: Bars, closes: dict) -> np.ndarray:
    """True for signal bars ending from an early close's flatten time until 18:00 that day."""
    blocked = np.zeros(len(bars), dtype=bool)
    if not closes or not len(bars):
        return blocked
    end_local = pd.to_datetime(bars.start + bars.bar_seconds - 1, unit="s", utc=True).tz_convert(NY)
    days = end_local.date
    minute = bars.end_minute
    for k in np.flatnonzero(np.isin(days, list(closes))):
        flat = closes[days[k]] - HOLIDAY_LEAD_MINUTES
        if flat <= minute[k] < DAY_END:
            blocked[k] = True
    return blocked


@dataclass
class ReplayResult:
    trades: list[Trade]
    notes: list[tuple[int, str]]
    bars: int

    def frame(self) -> pd.DataFrame:
        rows = [t.__dict__ | {"net": t.net} for t in self.trades]
        df = pd.DataFrame(rows)
        if not df.empty:
            for col in ("entry_time", "exit_time"):
                df[col] = pd.to_datetime(df[col], unit="s", utc=True).dt.tz_convert(NY)
        return df


def stats(trades: list[Trade]) -> dict:
    """Bullpen's ReplayStats: a win is net above 0; drawdown on closed-trade equity from 0."""
    nets = np.array([t.net for t in trades], dtype=float)
    wins = nets[nets > 0]
    losses = nets[nets <= 0]
    equity = np.cumsum(nets) if len(nets) else np.zeros(0)
    peak = np.maximum.accumulate(np.r_[0.0, equity])[1:] if len(nets) else np.zeros(0)
    gross_loss = losses.sum()
    return {
        "trades": len(nets),
        "wins": len(wins),
        "win_rate": len(wins) / len(nets) if len(nets) else None,
        "net": nets.sum(),
        "gross_profit": wins.sum(),
        "gross_loss": gross_loss,
        "profit_factor": wins.sum() / -gross_loss if gross_loss < 0 else None,
        "max_drawdown": float(np.max(peak - equity, initial=0.0)) if len(nets) else 0.0,
    }


# MARK: - The replay


class _Open:
    __slots__ = ("side", "size", "entry_time", "fill", "basis", "stop", "initial_stop", "target", "first_target",
                 "tracker", "reason", "offset", "rolls")


class _Replay:
    def __init__(self, strategy, contract: Contract, bars: Bars, settings: ReplaySettings):
        self.s, self.c, self.bars, self.cfg = strategy, contract, bars, settings
        self.tick = contract.tick_size
        self.slip = settings.slippage_ticks * self.tick
        self.pp = contract.per_point
        self.pending_entry: Enter | None = None
        self.pending_exit = False
        self.pending_kind = "strategy"
        self.open: _Open | None = None
        self.trades: list[Trade] = []
        self.notes: list[tuple[int, str]] = []
        self.last_price: float | None = None
        self.ctx = Context()
        self.blocked: str | None = None  # why entries are refused at this bar's close

    # The strategy's view

    def context(self, now: int, minute: int) -> Context:
        ctx = self.ctx
        ctx.now, ctx.minute = now, minute
        t = self.open
        ctx.position = 0 if t is None else t.side * t.size
        ctx.entry_pending = self.pending_entry is not None
        ctx.last_price = self.last_price
        ctx.stop = None if t is None else t.stop
        return ctx

    def take(self, intents, now: int) -> None:
        for intent in intents or ():
            kind = type(intent)
            if kind is Note:
                self.notes.append((now, intent.text))
            elif kind is Enter:
                if self.open is not None or self.pending_entry is not None:
                    continue
                if self.blocked is not None:
                    self.notes.append((now, f"Refused ({intent.reason}): {self.blocked}"))
                    continue
                cap = self.cfg.max_risk_per_trade
                if cap is not None and self.last_price is not None:
                    risk = abs(self.last_price - intent.stop) * self.pp * intent.size
                    if risk > cap:
                        self.notes.append((now, f"Skipped ({intent.reason}): risks ${risk:,.2f} to its stop, over the ${cap:,.2f} cap"))
                        continue
                rule = intent.stop_management if intent.stop_management and not intent.stop_management.is_empty else None
                self.pending_entry = Enter(intent.side, intent.size, self.c.round(intent.stop), intent.target, rule, intent.reason)
            elif kind is Exit:
                if self.open is not None:
                    self.pending_exit = True
            elif kind is MoveStop:
                self.move_stop(intent.price, intent.reason, now, self.last_price)

    def position_event(self, now: int, minute: int) -> None:
        t = self.open
        self.take(self.s.on_position(0 if t is None else t.side * t.size, self.context(now, minute)), now)

    # Trades

    def enter(self, entry: Enter, price: float, now: int, minute: int, offset: float) -> None:
        side = entry.side
        fill = self.c.round(price + side * self.slip)
        stop = initial_stop(entry.stop_management, side, fill, entry.stop, self.tick)
        risk = (fill - stop) * side
        target = None
        if risk > 0 and entry.target is not None:
            kind, value = entry.target
            if kind == "ticks":
                target = self.c.round(fill + side * value * self.tick)
            elif kind == "r":
                target = self.c.round(fill + side * value * risk)
            else:
                target = self.c.round(value)
        t = _Open()
        t.side, t.size, t.entry_time, t.fill, t.basis = side, entry.size, now, fill, fill
        t.stop = t.initial_stop = stop
        t.target = t.first_target = target
        t.tracker = StopTracker(entry.stop_management, side, fill, stop) if entry.stop_management else None
        t.reason, t.offset, t.rolls = entry.reason, offset, 0
        self.open = t
        self.position_event(now, minute)
        if risk <= 0:
            self.close(fill, now, "through_stop", minute)

    def close(self, price: float, now: int, kind: str, minute: int) -> None:
        t = self.open
        gross = (price - t.basis) * t.side * self.pp * t.size
        self.trades.append(Trade(
            side=t.side, size=t.size, entry_time=t.entry_time, entry_price=t.fill, stop=t.initial_stop - (t.basis - t.fill),
            target=t.first_target, exit_time=now, exit_price=self.c.round(price), exit=kind, reason=t.reason,
            gross=gross, costs=self.cfg.cost_per_side * t.size * 2,
            risk_per_contract=abs(t.basis - t.initial_stop) * self.pp, rolls=t.rolls,
        ))
        self.open = None
        self.pending_exit = False
        self.pending_kind = "strategy"
        self.position_event(now, minute)

    def roll_to(self, offset: float) -> None:
        t = self.open
        if t is None or offset == t.offset:
            return
        by = t.offset - offset
        t.basis += by
        t.stop = self.c.round(t.stop + by)
        t.initial_stop = self.c.round(t.initial_stop + by)
        if t.target is not None:
            t.target = self.c.round(t.target + by)
        if t.tracker is not None:
            t.tracker.shift(by)
        t.offset = offset
        t.rolls += 1

    def move_stop(self, price: float, why: str, now: int, last: float | None) -> None:
        t = self.open
        if t is None or self.pending_exit:
            return
        new = self.c.round(price)
        if not (new > t.stop if t.side > 0 else new < t.stop):
            return
        if last is not None and (last <= new if t.side > 0 else last >= new):
            self.pending_exit = True
            self.pending_kind = "moved_stop"
            self.notes.append((now, f"The close {last} is past the new stop at {new} ({why}); exiting at the next open"))
            return
        t.stop = new
        if t.tracker is not None:
            t.tracker.moved(new)

    def manage_stop(self, high: float, low: float, close: float, now: int) -> None:
        t = self.open
        if t is None or t.tracker is None:
            return
        t.tracker.observe(high if t.side > 0 else low)
        move = t.tracker.proposal(close, self.tick)
        if move is not None:
            self.move_stop(move[0], move[1], now, close)

    def check_exits(self, o: float, h: float, l: float, end: int, minute: int) -> None:
        """The stop and the target during one (sub-)bar; the stop counts first."""
        t = self.open
        long = t.side > 0
        if (l <= t.stop) if long else (h >= t.stop):
            price = min(t.stop, o) - self.slip if long else max(t.stop, o) + self.slip
            self.close(price, end, "stop" if t.stop == t.initial_stop else "moved_stop", minute)
        elif t.target is not None and ((h >= t.target) if long else (l <= t.target)):
            self.close(max(t.target, o) if long else min(t.target, o), end, "target", minute)

    def exit_at_open(self, o: float, now: int, minute: int) -> None:
        t = self.open
        self.close(o - t.side * self.slip, now, self.pending_kind, minute)

    # The loop

    def run(self) -> ReplayResult:
        b, cfg, s = self.bars, self.cfg, self.s
        bs = b.bar_seconds
        minutes = b.minutes if cfg.intrabar == "1m" and b.minutes is not None else None
        flatten = None if cfg.flatten_at is None else cfg.flatten_at[0] * 60 + cfg.flatten_at[1]
        warm = cfg.warm_up_until
        window = cfg.entry_window
        holiday = holiday_blocks(b, early_closes(b)) if cfg.holiday_closes else None
        if minutes is not None:
            m_start, m_open, m_high, m_low, m_close = (minutes[k] for k in ("start", "open", "high", "low", "close"))
            m_off, m_minute = minutes["offset"], minutes["end_minute"]
        replayed = 0
        n = len(b)
        start, end_minute = b.start, b.end_minute
        for k in range(n):
            t0 = int(start[k])
            t_end = t0 + bs
            minute_end = int(end_minute[k])
            bar = b.bar(k)
            if warm is not None and t0 < warm:
                s.on_bar(bar, False, self.context(t_end, minute_end))
                continue
            replayed += 1
            if minutes is not None:
                lo, hi = int(b.sub_lo[k]), int(b.sub_hi[k])
                first_off = m_off[lo]
            else:
                first_off = b.offset[k]
            open_minute = (minute_end - bs // 60) % 1440

            # Orders from the last bar's close fill at this bar's open.
            self.roll_to(first_off)
            if self.pending_exit and self.open is not None:
                self.exit_at_open(bar.open, t0, open_minute)
            if self.pending_entry is not None:
                entry, self.pending_entry = self.pending_entry, None
                self.enter(entry, bar.open, t0, open_minute, first_off)

            # The stop and target during the bar.
            if minutes is None:
                if self.open is not None:
                    self.check_exits(bar.open, bar.high, bar.low, t_end, minute_end)
                self.last_price = bar.close
                if self.open is not None:
                    self.manage_stop(bar.high, bar.low, bar.close, t_end)
            else:
                for j in range(lo, hi):
                    if self.open is None:
                        continue
                    if j > lo:
                        self.roll_to(m_off[j])
                        if self.pending_exit:  # a moved stop past the last minute's close
                            self.exit_at_open(m_open[j], int(m_start[j]), int(m_minute[j - 1]))
                            continue
                    self.check_exits(m_open[j], m_high[j], m_low[j], int(m_start[j]) + 60, int(m_minute[j]))
                    if self.open is not None:
                        self.manage_stop(m_high[j], m_low[j], m_close[j], int(m_start[j]) + 60)
                self.last_price = bar.close

            # The strategy sees the closed bar, then the clock at its end.
            if holiday is not None and holiday[k]:
                self.blocked = "CME closes early today"
            elif window is not None and not in_window(minute_end, window):
                self.blocked = "outside the entry window"
            else:
                self.blocked = None
            self.take(s.on_bar(bar, True, self.context(t_end, minute_end)), t_end)
            self.take(s.on_clock(t_end, self.context(t_end, minute_end)), t_end)

            # The risk engine's flatten before the close: from flatten_at until 18:00 New York.
            if flatten is not None and self.open is not None and not self.pending_exit:
                if minute_end >= flatten and (flatten >= DAY_END or minute_end < DAY_END):
                    self.pending_exit = True
                    self.pending_kind = "risk_flatten"
            if holiday is not None and holiday[k] and self.open is not None and not self.pending_exit:
                self.pending_exit = True
                self.pending_kind = "holiday_flatten"

        if n and self.open is not None:
            self.close(float(b.close[-1]), int(start[-1]) + bs, "end_of_data", int(end_minute[-1]))
        return ReplayResult(self.trades, self.notes, replayed)


def run(strategy, contract: Contract, bars: Bars, settings: ReplaySettings | None = None) -> ReplayResult:
    """Replays `strategy` (on_bar, on_clock, on_position, returning intents) over `bars`."""
    return _Replay(strategy, contract, bars, settings or ReplaySettings()).run()
