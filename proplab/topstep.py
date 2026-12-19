"""Topstep's Trading Combine and Express Funded Account (XFA), day by day, with every fee and every
payout, so a plan can be judged by what it nets: payouts after the split less what it paid.

Rules (Topstep's help center, re-checked Dec 18, 2026; Bullpen's `TopstepRules.swift` has the same
numbers from Nov 16, 2026). `Rules` picks the plan, the Daily Loss Limit and the payout path:
- Combine 50K: $49 a month (Standard plan) or $95 ($85 with the DLL; No Activation Fee), rebilled every 30 days until it passes or breaches; a
  breach can be reset for the monthly price, which this treats as a new Combine. Profit target
  $3,000; the best day may be at most 55% of the profit, or the target rises to best day / 0.55.
  Maximum Loss Limit $2,000 below the best end-of-day balance, never above the $50,000 start,
  enforced on open P&L. 5 minis (50 micros).
- Passing costs the $149 activation fee (Standard plan only) and opens an XFA at a $0 balance, its
  Maximum Loss Limit $2,000 below its best end-of-day balance, never above $0. Scaling Plan by the
  balance a session opens with: 2 minis below $1,500, 3 to $2,000, 5 above.
- XFA payouts. Standard path: 5 winning days of $150+ net since the last payout, and (after the
  first) a profit since the last payout. Consistency path: 3 traded days, the best day at most 40%
  of the profit since the last payout. A payout is half the balance, at most $2,000 (Standard) or
  $3,000 (Consistency), doubled with the DLL (Topstep's offer since June 2, 2026), at least $125;
  the trader keeps 90%. After a payout the Maximum Loss Limit is $0 for good and the counts start
  over.
- The Daily Loss Limit ($1,000 on a 50K) ends the day; it isn't a breach, so a day's stop is cut to it.

Not modeled: Back2Funded, the 5-XFA
cap, the 30-day idle close, Live Funded (bots aren't allowed there), holidays beyond the days the
data has.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Rules:
    """A 50K Combine and its XFA. `plan`: "standard" ($49 a month, $149 activation) or "naf" (No
    Activation Fee: $95 a month, $85 with the Daily Loss Limit). `dll`: the $1,000 Daily Loss Limit
    added at checkout (it caps every day's loss, Combine and XFA, and doubles the payout caps).
    `path`: the XFA's payout path, "standard" (5 winning days of $150+) or "consistency" (3 traded
    days, the best day at most 40% of the profit; both counted since the last payout)."""

    plan: str = "standard"
    dll: bool = False
    path: str = "standard"
    start: float = 50_000.0
    target: float = 3_000.0
    max_loss: float = 2_000.0
    best_day_share: float = 0.55
    rebill_days: int = 30
    combine_micros: int = 50
    xfa_tiers: tuple = ((1_500.0, 20), (2_000.0, 30), (float("inf"), 50))  # (balance below, micros)
    daily_loss: float = 1_000.0
    winning_day: float = 150.0
    winning_days: int = 5
    traded_days: int = 3
    consistency_share: float = 0.40
    payout_share: float = 0.5
    min_payout: float = 125.0
    split: float = 0.9

    @property
    def monthly(self) -> float:
        return 49.0 if self.plan == "standard" else (85.0 if self.dll else 95.0)

    @property
    def activation(self) -> float:
        return 149.0 if self.plan == "standard" else 0.0

    @property
    def payout_cap(self) -> float:
        cap = 2_000.0 if self.path == "standard" else 3_000.0
        return cap * 2 if self.dll else cap

    @property
    def day_limit(self) -> float:
        return self.daily_loss if self.dll else float("inf")


TOPSTEP_50K = Rules()


@dataclass(frozen=True)
class Phase:
    """One phase's daily plan: a protective stop of `risk` dollars (cut to the room left above
    the Maximum Loss Limit) and a profit target of `target` dollars."""

    risk: float
    target: float
    payout_at: float = 0.0  # XFA: ask for a payout only once the balance is at least this


@dataclass
class Combine:
    start_day: int
    passed: bool
    end_day: int  # the day it passed or breached (index into the day list)
    days: int  # trading days played
    months: int  # subscription months paid
    cost: float


@dataclass
class Express:
    start_day: int
    payouts: list = field(default_factory=list)  # gross payout amounts, before the split
    end_day: int = 0
    blown: bool = False
    days: int = 0


def calendar_days(dates, i: int, j: int) -> int:
    return int((dates[j] - dates[i]) / np.timedelta64(1, "D"))


def play_combine(day_pnl, dates, start: int, plan: Phase, rules: Rules = TOPSTEP_50K, min_risk: float = 25.0,
                 max_months: int | None = None) -> Combine:
    """One Combine bought on day `start`: plays days until it passes or breaches (or the data
    ends: then `passed` is False and `end_day` is the last day). `day_pnl(i, risk, target, micros)`
    is the day's net P&L. `max_months`: give up (cancel) before the rebill that would start month
    `max_months + 1`."""
    balance = peak = rules.start
    floor = rules.start - rules.max_loss
    best = 0.0
    rebills = 0
    n = len(dates)
    i = start
    while i < n:
        while calendar_days(dates, start, i) >= rules.rebill_days * (rebills + 1):
            rebills += 1
        if max_months is not None and rebills >= max_months:
            return Combine(start, False, i - 1, i - start, max_months, rules.monthly * max_months)
        room = balance - floor
        risk = min(plan.risk, room, rules.day_limit)
        if risk < min_risk:
            return Combine(start, False, i, i - start, 1 + rebills, rules.monthly * (1 + rebills))
        pnl = day_pnl(i, risk, plan.target, rules.combine_micros)
        balance += pnl
        if balance <= floor + 1e-9:
            return Combine(start, False, i, i - start + 1, 1 + rebills, rules.monthly * (1 + rebills))
        best = max(best, pnl)
        peak = max(peak, balance)
        floor = min(rules.start, peak - rules.max_loss)
        profit = balance - rules.start
        if profit >= max(rules.target, best / rules.best_day_share):
            return Combine(start, True, i, i - start + 1, 1 + rebills, rules.monthly * (1 + rebills) + rules.activation)
        i += 1
    return Combine(start, False, n - 1, n - start, 1 + rebills, rules.monthly * (1 + rebills))


def xfa_micros(rules: Rules, balance: float) -> int:
    for below, micros in rules.xfa_tiers:
        if balance < below:
            return micros
    return rules.xfa_tiers[-1][1]


def play_express(day_pnl, start: int, n: int, plan: Phase, rules: Rules = TOPSTEP_50K, max_days: int | None = None,
                 min_risk: float = 25.0) -> Express:
    """One XFA from day `start` until it breaches, `max_days` trading days pass, or day `n` (the
    end of the data)."""
    out = Express(start)
    balance = peak = 0.0
    floor = -rules.max_loss
    locked = False  # after a payout the limit is $0 for good
    wins = traded = 0
    best = 0.0
    since = None  # the balance after the last payout
    i = start
    while i < n and (max_days is None or i - start < max_days):
        room = balance - floor
        risk = min(plan.risk, room, rules.day_limit)
        if risk < min_risk:
            out.blown = True
            break
        pnl = day_pnl(i, risk, plan.target, xfa_micros(rules, balance))
        balance += pnl
        i += 1
        if balance <= floor + 1e-9:
            out.blown = True
            break
        if not locked:
            peak = max(peak, balance)
            floor = min(0.0, peak - rules.max_loss)
        traded += 1
        best = max(best, pnl)
        if pnl >= rules.winning_day:
            wins += 1
        profit = balance - (since or 0.0)
        if rules.path == "standard":
            eligible = wins >= rules.winning_days and (since is None or profit > 0)
        else:
            eligible = traded >= rules.traded_days and profit > 0 and best <= rules.consistency_share * profit
        if eligible and balance >= plan.payout_at:
            amount = min(rules.payout_share * balance, rules.payout_cap)
            if amount >= rules.min_payout:
                out.payouts.append(amount)
                balance -= amount
                since = balance
                locked, floor, wins, traded, best = True, 0.0, 0, 0, 0.0
    out.end_day = i - 1
    out.days = i - start
    return out
