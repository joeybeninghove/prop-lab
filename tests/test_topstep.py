"""The Combine and XFA rules on scripted days."""
import numpy as np
import pandas as pd

from proplab.day_bracket import DayBook
from proplab.topstep import Phase, play_combine, play_express

DATES = np.arange(np.datetime64("2026-01-05"), np.datetime64("2026-12-31"))


def script(values):
    return lambda i, risk, target, micros: max(-risk, values[i]) if i < len(values) else 0.0


def test_combine_passes_at_the_target():
    c = play_combine(script([1_000, 1_000, 1_000]), DATES, 0, Phase(500, 1_000))
    assert c.passed and c.end_day == 2 and c.cost == 49 + 149


def test_combine_best_day_raises_the_target():
    # A $2,000 day: the target becomes 2,000 / 0.55 = $3,636.36.
    c = play_combine(script([2_000, 1_000, 500, 200]), DATES, 0, Phase(500, 2_000))
    assert c.passed and c.end_day == 3


def test_combine_trailing_limit_and_rebills():
    # Up $1,500 then down: the limit trails to 49,500, so falling 2,000 from the peak breaches.
    c = play_combine(script([1_500, -500, -500, -1_000]), DATES, 0, Phase(2_000, 2_000))
    assert not c.passed and c.end_day == 3
    slow = play_combine(script([10] * 400), DATES, 0, Phase(100, 100))
    assert slow.passed and slow.end_day == 299 and slow.cost == 49 * 10 + 149  # day 299 is 299 calendar days in


def test_combine_stop_is_cut_to_the_room():
    seen = []

    def day(i, risk, target, micros):
        seen.append(risk)
        return -risk

    c = play_combine(day, DATES, 0, Phase(1_500, 1_000))
    assert seen == [1_500, 500] and not c.passed


def test_xfa_payouts_and_the_locked_limit():
    days = [400] * 5 + [-100] * 3 + [300] * 5 + [-2_000]
    x = play_express(script(days), 0, len(days) + 5, Phase(5_000, 400))
    # Five $400 days: $2,000 balance, half of it paid. Then $1,000 left with the limit at $0.
    assert x.payouts[0] == 1_000
    # -300, then five $300 days: $2,200, half is 1,100.
    assert x.payouts[1] == 1_100
    assert x.blown and x.end_day == 13


def test_xfa_needs_150_days_and_profit_since_the_last_payout():
    x = play_express(script([400] * 5 + [149] * 10 + [150] * 5), 0, 20, Phase(5_000, 400))
    assert len(x.payouts) == 2


def test_day_book_bracket():
    idx = pd.date_range("2026-01-05 09:30", periods=380, freq="min", tz="America/New_York").tz_convert("UTC")
    base = 21_000.0
    path = np.r_[np.linspace(0, -10, 60), np.linspace(-10, 40, 320)] + base
    df = pd.DataFrame({"open": path, "high": path + 0.5, "low": path - 0.5, "close": path}, index=idx)
    days = pd.concat([df.set_axis(df.index + pd.Timedelta(days=k)) for k in range(25)])
    book = DayBook(days)
    i = book.first
    # Long, $100 risk on 1 micro ($2 a point): the stop ~49 points away holds, the 20-point target fills.
    assert round(book.pnl(i, 1, 100, 40, 1, stop_atr=1.0), 2) == 40.28  # 20.75 points (40 + costs, rounded up) less $1.22
    # Short, a 5-point stop is hit on the way up.
    assert book.pnl(i, -1, 12, 40, 1, stop_atr=1.0) <= -10


def test_xfa_waits_for_its_payout_level():
    x = play_express(script([400] * 12), 0, 12, Phase(5_000, 400, payout_at=4_000))
    assert x.payouts == [2_000]  # at $4,000 (day 10): the cap, leaving $2,000 above the $0 limit


def test_no_activation_fee_plan_and_the_dll():
    from proplab.topstep import Rules
    naf = Rules(plan="naf", dll=True)
    c = play_combine(script([1_000, 1_000, 1_000]), DATES, 0, Phase(500, 1_000), naf)
    assert c.passed and c.cost == 85
    seen = []

    def day(i, risk, target, micros):
        seen.append(risk)
        return -risk

    play_combine(day, DATES, 0, Phase(2_000, 1_000), naf)
    assert seen == [1_000, 1_000]  # the DLL caps the day; the second loss breaches the $2,000 limit


def test_dll_doubles_the_cap():
    from proplab.topstep import Rules
    x = play_express(script([1_000] * 8), 0, 8, Phase(1_000, 1_000, payout_at=8_000), Rules(dll=True))
    assert x.payouts == [4_000]


def test_consistency_path():
    from proplab.topstep import Rules
    rules = Rules(path="consistency")
    # $500, $500, $500: three days, the best is 33% of $1,500: half of it paid.
    x = play_express(script([500, 500, 500]), 0, 3, Phase(1_000, 500), rules)
    assert x.payouts == [750]
    # A $1,000 day in $1,500 is 67%: no payout until the profit reaches $2,500.
    x = play_express(script([1_000, 250, 250, 250, 250, 250, 250]), 0, 7, Phase(1_000, 1_000), rules)
    assert x.payouts == [1_250]
