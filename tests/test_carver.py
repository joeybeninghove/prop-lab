"""Fast mean reversion (Carver's Strategy 26, Bullpen's FastMeanReversion): the ladder's numbers,
ported from Bullpen's MeanReversionMathTests, and the 1-minute simulation on small scenarios."""
import math

import numpy as np
import pandas as pd
import pytest

from proplab import carver
from proplab.carver import MES, Ladder, Params, carver_volatility, daily_closes, levels_for, run, run_carver

SAMPLE = [100 + 3 * math.sin(i * 0.7) + 0.1 * i for i in range(30)]


def test_the_averages_match_pandas_and_bullpen():
    assert carver.ewm_mean(SAMPLE, 5) == pytest.approx(103.72438071902651, abs=1e-9)
    returns = pd.Series(SAMPLE).pct_change().iloc[1:]
    assert carver_volatility(returns, 32, blended=False).iloc[-1] == pytest.approx(0.014537967974937062, abs=1e-12)
    assert carver_volatility(returns, 32, blended=True).iloc[-1] == pytest.approx(0.014504984308784823, abs=1e-12)


def test_carvers_worked_example():
    # p. 425: E 132.5, the price 133, sigma% 6%, A 12.53, on the 1/64 tick.
    x = Ladder(132.5, 133, 0.06 / 16, 12.53, 1, 1 / 64)
    assert x.price_volatility == pytest.approx(0.49875)
    assert x.forecast(133) == pytest.approx(-9.3233, abs=1e-4)
    assert x.optimal_position(133) == pytest.approx(-11.682, abs=1e-3)
    assert x.levels == 25
    assert x.price(11, long=False) == 132.96875
    assert x.price(13, long=False) == 133.0625  # the book prints 133.046875, rounded before the tick


def test_levels_are_twice_a_rounded_down():
    assert [levels_for(a) for a in (0.5, 1, 1.4, 1.5, 12.53)] == [1, 2, 2, 3, 25]


def test_each_level_is_where_the_optimal_position_changes_by_a_contract():
    x = Ladder(6800, 6800, 0.01, 1, 1, 0.25)
    for k in range(3):
        assert x.optimal_position(x.fair_value - k * x.step) == pytest.approx(k)
    assert x.optimal_position(x.fair_value - 5 * x.step) == 2  # the cap
    assert x.stop(True) == carver.round_to_tick(6800 - 3 * x.step, 0.25)


def minutes(rows, day="2026-11-16"):
    """1-minute bars from (hh:mm New York, open, high, low, close), back-adjusted = real."""
    idx = pd.DatetimeIndex([pd.Timestamp(f"{day} {t}", tz="America/New_York").tz_convert("UTC") for t, *_ in rows], name="ts")
    o, h, l, c = (np.array([r[i] for r in rows], float) for i in range(1, 5))
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "adj_open": o, "adj_high": h, "adj_low": l, "adj_close": c}, index=idx)


def test_each_days_close_is_its_last_bar_ending_by_1600():
    df = pd.concat([minutes([("15:58", 1, 1, 1, 1), ("15:59", 2, 2, 2, 2), ("16:00", 3, 3, 3, 3)]),
                    minutes([("12:59", 4, 4, 4, 4)], day="2026-11-17")])
    closes = daily_closes(df)
    assert closes["adj"].tolist() == [2, 4]


LADDER = Ladder(6800, 6800, 0.01, 1, 1, 0.25)  # a step of 73.1 points at A 1


def ladder_day(rows):
    df = minutes(rows)
    return run(df, MES, Params(), ladders_by_day={pd.Timestamp("2026-11-16").date(): LADDER})


def test_a_level_one_buy_through_its_limit_and_out_at_fair_value():
    buy1 = LADDER.price(1, True)
    r = ladder_day([("09:30", 6800, 6801, 6799, 6800), ("10:00", 6760, 6760, buy1 - 0.25, 6730),
                    ("11:00", 6790, 6800.25, 6780, 6800), ("15:55", 6800, 6800, 6800, 6800)])
    assert [(f.entered, f.entry, f.kind, f.exit) for f in r.fills] == [("limit", buy1, "target", 6800)]
    assert r.fills[0].gross == pytest.approx((6800 - buy1) * 5)


def test_a_touch_doesnt_fill_a_limit_by_default():
    buy1 = LADDER.price(1, True)
    r = ladder_day([("09:30", 6800, 6801, 6799, 6800), ("10:00", 6760, 6760, buy1, 6760), ("15:55", 6800, 6800, 6800, 6800)])
    assert r.fills == []


def test_opening_past_level_one_catches_up_at_market_then_flattens():
    r = ladder_day([("09:30", 6650, 6660, 6645, 6655), ("15:55", 6700, 6700, 6700, 6700)])
    # 6650 is 2.05 steps under fair value: 2 contracts at the open plus a tick, flat at 15:55's open less a tick.
    assert [(f.entered, f.entry, f.kind, f.exit) for f in r.fills] == [("catch_up", 6650.25, "flatten", 6699.75)] * 2


def test_the_stop_ends_the_day():
    buy1, buy2 = LADDER.price(1, True), LADDER.price(2, True)
    stop = LADDER.stop(True)
    r = ladder_day([("09:30", 6800, 6801, 6799, 6800), ("10:00", 6740, 6740, buy1 - 1, 6720),
                    ("10:01", 6700, 6700, buy2 - 1, 6650), ("10:02", 6640, 6640, stop, 6600),
                    ("11:00", 6800, 6801, 6700, 6800), ("15:55", 6800, 6800, 6800, 6800)])
    assert [(f.entered, f.kind) for f in r.fills] == [("limit", "stop"), ("add", "stop")]
    assert {f.exit for f in r.fills} == {stop - 0.25}


def test_carvers_own_rules_follow_the_position_and_sell_at_fair_value():
    buy1 = LADDER.price(1, True)
    df = minutes([("09:30", 6800, 6801, 6799, 6800), ("10:00", 6760, 6760, buy1 - 0.25, 6730),
                  ("11:00", 6790, 6800.25, 6780, 6800)])
    r = run_carver(df, MES, ladders_by_day={pd.Timestamp("2026-11-16").date(): LADDER})
    assert [(f.side, f.entry) for f in r.fills] == [(1, buy1), (-1, 6800)]
    assert r.days.iloc[0] == pytest.approx((6800 - buy1) * 5 - 2 * 0.61)
