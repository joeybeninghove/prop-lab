"""A strategy's trades as Topstep days: the `day_pnl(i, risk, target, micros)` that
`proplab.topstep.play_combine` and `play_express` ask for, from trades backtested at one contract.

Each trade is sized to the day's risk budget: as many contracts as keep its loss at the stop
(the distance to the stop, a tick of slippage and costs) within the budget, at most the account's
micros. The budget is `risk` (the plan's risk per trade, already cut to the room above the Maximum
Loss Limit) less the day's losses so far, so a day can't lose more than `risk` at the stops.
A trade that can't fit one contract is skipped, as the risk engine would refuse it. Once the day's
P&L reaches `target` it takes no more trades. Trades are played in the order they open and must
not overlap in time (one position at a time); a loss can still pass the budget when a bar gaps
through the stop, which is how a real stop fills.

A contract's P&L scales with the size: costs and slippage are per contract.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

NY = "America/New_York"


def trading_day(times: pd.Series | pd.DatetimeIndex) -> np.ndarray:
    """CME's trading day (it starts at 18:00 New York the evening before) as datetime64[D]."""
    local = pd.DatetimeIndex(times)
    local = local.tz_convert(NY) if local.tz is not None else local.tz_localize("UTC").tz_convert(NY)
    return np.asarray((local + pd.Timedelta(hours=6)).normalize().tz_localize(None).values.astype("datetime64[D]"))


class TradeDays:
    """Trades grouped by trading day on a calendar of `dates`. `trades` needs `day` (datetime64[D]),
    `entry_time`, `net` (P&L of one contract after costs) and `risk` (the loss of one contract at
    its stop, slippage and costs included)."""

    def __init__(self, trades: pd.DataFrame, dates: np.ndarray):
        self.dates = np.asarray(dates, dtype="datetime64[D]")
        t = trades.sort_values("entry_time")
        idx = np.searchsorted(self.dates, t["day"].to_numpy("datetime64[D]"))
        ok = (idx < len(self.dates)) & (self.dates[np.minimum(idx, len(self.dates) - 1)] == t["day"].to_numpy("datetime64[D]"))
        self.dropped = int((~ok).sum())  # trades on days outside the calendar
        self.by_day: dict[int, list[tuple[float, float]]] = {}
        for i, net, risk in zip(idx[ok], t["net"].to_numpy(float)[ok], t["risk"].to_numpy(float)[ok]):
            self.by_day.setdefault(int(i), []).append((net, risk))

    def __len__(self):
        return len(self.dates)

    def pnl(self, i: int, risk: float, target: float, micros: int) -> float:
        day = 0.0
        for net, r1 in self.by_day.get(i, ()):
            if day >= target:
                break
            budget = risk + min(day, 0.0)
            n = min(micros, math.floor(budget / r1 + 1e-9)) if r1 > 0 else micros
            if n < 1:
                continue
            day += n * net
        return day

    def contracts(self, i: int, risk: float, micros: int) -> list[int]:
        """The sizes the day's trades would get with no losses before them (for reports)."""
        return [min(micros, math.floor(risk / r1 + 1e-9)) for _, r1 in self.by_day.get(i, ())]


def from_replay(frame: pd.DataFrame, tick_value: float, cost_per_side: float = 0.61, slippage_ticks: int = 1) -> pd.DataFrame:
    """`backtest.ReplayResult.frame()` at one contract to `TradeDays` columns."""
    out = pd.DataFrame({
        "day": trading_day(frame["entry_time"]),
        "entry_time": frame["entry_time"].to_numpy(),
        "exit_time": frame["exit_time"].to_numpy(),
        "net": frame["net"].to_numpy(float) / frame["size"].to_numpy(float),
        "risk": frame["risk_per_contract"].to_numpy(float) + slippage_ticks * tick_value + 2 * cost_per_side,
    })
    return out
