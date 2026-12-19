"""Topstep's Trading Combine and Express Funded Account (XFA), day by day, with every fee and every
payout, so a plan can be judged by what it nets: payouts after the split less what it paid.

Rules (Topstep's help center, re-checked Dec 18, 2026; Bullpen's `TopstepRules.swift` has the same
numbers from Nov 16, 2026):
- Combine 50K: $49 a month (Standard plan), rebilled every 30 days until it passes or breaches; a
  breach can be reset for the monthly price, which this treats as a new Combine. Profit target
  $3,000; the best day may be at most 55% of the profit, or the target rises to best day / 0.55.
  Maximum Loss Limit $2,000 below the best end-of-day balance, never above the $50,000 start,
  enforced on open P&L. 5 minis (50 micros).
- Passing costs the $149 activation fee (Standard plan) and opens an XFA at a $0 balance, its
  Maximum Loss Limit $2,000 below its best end-of-day balance, never above $0. Scaling Plan by the
  balance a session opens with: 2 minis below $1,500, 3 to $2,000, 5 above.
- XFA payouts, Standard path: 5 winning days of $150+ net since the last payout, and (after the
  first) a profit since the last payout. A payout is half the balance, at most $2,000, at least
  $125; the trader keeps 90%. After a payout the Maximum Loss Limit is $0 for good and the count
  starts over.

Not modeled: the Consistency payout path, the optional Daily Loss Limit, Back2Funded, the 5-XFA
cap, the 30-day idle close, Live Funded (bots aren't allowed there), holidays beyond the days the
data has.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Rules:
    start: float = 50_000.0
    target: float = 3_000.0
    max_loss: float = 2_000.0
    best_day_share: float = 0.55
    monthly: float = 49.0
    rebill_days: int = 30
    activation: float = 149.0
    combine_micros: int = 50
    xfa_tiers: tuple = ((1_500.0, 20), (2_000.0, 30), (float("inf"), 50))  # (balance below, micros)
    winning_day: float = 150.0
    winning_days: int = 5
    payout_share: float = 0.5
    payout_cap: float = 2_000.0
    min_payout: float = 125.0
    split: float = 0.9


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


def play_combine(day_pnl, dates, start: int, plan: Phase, rules: Rules = TOPSTEP_50K, min_risk: float = 25.0) -> Combine:
    """One Combine bought on day `start`: plays days until it passes or breaches (or the data
    ends: then `passed` is False and `end_day` is the last day). `day_pnl(i, risk, target, micros)`
    is the day's net P&L."""
    balance = peak = rules.start
    floor = rules.start - rules.max_loss
    best = 0.0
    rebills = 0
    n = len(dates)
    i = start
    while i < n:
        while calendar_days(dates, start, i) >= rules.rebill_days * (rebills + 1):
            rebills += 1
        room = balance - floor
        risk = min(plan.risk, room)
        if risk < min_risk:
            return Combine(start, False, i, i - start, rules.monthly * (1 + rebills))
        pnl = day_pnl(i, risk, plan.target, rules.combine_micros)
        balance += pnl
        if balance <= floor + 1e-9:
            return Combine(start, False, i, i - start + 1, rules.monthly * (1 + rebills))
        best = max(best, pnl)
        peak = max(peak, balance)
        floor = min(rules.start, peak - rules.max_loss)
        profit = balance - rules.start
        if profit >= max(rules.target, best / rules.best_day_share):
            return Combine(start, True, i, i - start + 1, rules.monthly * (1 + rebills) + rules.activation)
        i += 1
    return Combine(start, False, n - 1, n - start, rules.monthly * (1 + rebills))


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
    wins = 0
    since = None  # the balance after the last payout
    i = start
    while i < n and (max_days is None or i - start < max_days):
        room = balance - floor
        risk = min(plan.risk, room)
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
        if pnl >= rules.winning_day:
            wins += 1
        if wins >= rules.winning_days and (since is None or balance > since) and balance >= plan.payout_at:
            amount = min(rules.payout_share * balance, rules.payout_cap)
            if amount >= rules.min_payout:
                out.payouts.append(amount)
                balance -= amount
                since = balance
                locked, floor, wins = True, 0.0, 0
    out.end_day = i - 1
    out.days = i - start
    return out
