import numpy as np
import pandas as pd
import pytest

from proplab import overnight
from proplab.topstep import Phase, Rules, play_combine
from proplab.trade_days import TradeDays, trading_day

D = np.array(["2026-01-05", "2026-01-06", "2026-01-07"], dtype="datetime64[D]")


def book(rows):
    df = pd.DataFrame(rows, columns=["day", "entry_time", "net", "risk"])
    df["day"] = df["day"].astype("datetime64[s]")
    return TradeDays(df, D)


def test_sizes_to_the_budget_and_the_micros():
    b = book([("2026-01-05", 1, 30.0, 100.0)])
    assert b.pnl(0, 350, float("inf"), 50) == pytest.approx(90.0)  # 3 contracts
    assert b.pnl(0, 350, float("inf"), 2) == pytest.approx(60.0)
    assert b.pnl(0, 99, float("inf"), 50) == 0.0  # can't fit one: skipped
    assert b.pnl(1, 350, float("inf"), 50) == 0.0  # no trade that day


def test_losses_shrink_the_budget_and_the_target_ends_the_day():
    b = book([("2026-01-05", 1, -100.0, 100.0), ("2026-01-05", 2, 50.0, 100.0)])
    # 3 lose 300 at the stop, then the budget is 0: nothing more.
    assert b.pnl(0, 300, float("inf"), 50) == pytest.approx(-300.0)
    s = book([("2026-01-05", 1, -50.0, 100.0), ("2026-01-05", 2, 50.0, 100.0), ("2026-01-05", 3, 50.0, 100.0)])
    # 5 lose 250 (out before the stop), then 2 (budget 250) win 100, then 3 (budget 350) win 150.
    assert s.pnl(0, 500, float("inf"), 50) == pytest.approx(-250 + 100 + 150)
    w = book([("2026-01-05", 1, 100.0, 100.0), ("2026-01-05", 2, 100.0, 100.0)])
    assert w.pnl(0, 200, 150, 50) == pytest.approx(200.0)  # reached 200 >= 150 after the first


def test_trades_off_the_calendar_are_dropped():
    b = book([("2026-01-10", 1, 1.0, 1.0)])
    assert b.dropped == 1


def test_trading_day_starts_at_six_pm():
    t = pd.DatetimeIndex(["2026-01-05 17:59", "2026-01-05 18:00"]).tz_localize("America/New_York")
    assert list(trading_day(t)) == list(np.array(["2026-01-05", "2026-01-06"], dtype="datetime64[D]"))


def test_a_strategy_passes_a_combine():
    b = book([(d, 1, 800.0, 100.0) for d in D.astype(str)])
    c = play_combine(b.pnl, D, 0, Phase(100, float("inf")), Rules())
    assert not c.passed  # 800 a day: day 3 is at 2,400 < 3,000
    c = play_combine(b.pnl, D, 0, Phase(200, float("inf")), Rules())
    assert c.passed and c.end_day == 1  # 2 contracts: 1,600 a day, 3,200 by day 2, best day 50%


def minutes(rows):
    """rows: (NY time, open, high, low) -> a frame like data.load's."""
    idx = pd.DatetimeIndex([r[0] for r in rows]).tz_localize("America/New_York").tz_convert("UTC")
    df = pd.DataFrame({"adj_open": [r[1] for r in rows], "adj_high": [r[2] for r in rows],
                       "adj_low": [r[3] for r in rows]}, index=idx)
    df["roll"] = False
    return df


def nights(n, drop_on=None):
    rows = []
    for k in range(n):
        d = pd.Timestamp("2026-01-04") + pd.Timedelta(days=k)
        low = 90.0 if k == drop_on else 99.0
        rows += [(d + pd.Timedelta(hours=18), 100.0, 101.0, 99.0), (d + pd.Timedelta(hours=23), 100.0, 101.0, low),
                 (d + pd.Timedelta(days=1, hours=9, minutes=30), 102.0, 103.0, 101.0)]
    return minutes(rows)


def test_overnight_holds_to_the_open():
    t = overnight.trades(nights(25), tick=0.25, tick_value=0.5, stop_range=1.0, range_days=20)
    assert len(t) == 5  # 20 nights to learn the range
    # in 100.25, out 101.75: 1.5 points x $2 less $1.22
    assert t.net.iloc[0] == pytest.approx(1.5 * 2 - 1.22)
    assert t.risk.iloc[0] == pytest.approx((2.0 + 0.25) * 2 + 1.22)  # range 2 points, a tick of slippage
    assert str(t.day.iloc[0])[:10] == "2026-01-25"


def test_overnight_stop():
    t = overnight.trades(nights(25, drop_on=22), tick=0.25, tick_value=0.5, stop_range=1.0, range_days=20)
    # night 22: the stop at 100.25 - 2 = 98.25 fills a tick under: 98.00
    assert t.net.iloc[2] == pytest.approx((98.0 - 100.25) * 2 - 1.22)


def test_overnight_target():
    rows = nights(25)
    t = overnight.trades(rows, tick=0.25, tick_value=0.5, stop_range=1.0, target_range=0.5, range_days=20)
    # target 100.25 + 1 = 101.25; the 23:00 bar's high 101 doesn't trade through; held to 101.75 at 09:30.
    assert t.net.iloc[0] == pytest.approx(1.5 * 2 - 1.22)
    t = overnight.trades(rows, tick=0.25, tick_value=0.5, stop_range=1.0, target_range=0.25, range_days=20)
    # target 100.75: the 18:00 bar's high 101 trades through it
    assert t.net.iloc[0] == pytest.approx(0.5 * 2 - 1.22)
