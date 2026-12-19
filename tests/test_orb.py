"""Bullpen's ORB rules on made-up days."""
from helpers import bar

from proplab.backtest import LONG, MNQ, SHORT, Bars, ReplaySettings, run
from proplab.orb import ORB, Params


def replay(bars, params=None, bar_seconds=300):
    return run(ORB(params), MNQ, Bars.from_list(bars, bar_seconds), ReplaySettings(flatten_at=None)).trades


RANGE = [bar(9, 30, 100, 102, 99, 101)]


def test_first_close_above_buys_with_the_stop_at_the_low_and_2r():
    [t] = replay(RANGE + [bar(9, 35, 101, 103, 101, 102.5), bar(9, 40, 102.5, 108.5, 102.5, 108)])
    assert t.side == LONG and t.entry_price == 102.75 and t.stop == 99
    assert t.target == 110.25  # 2 x the 3.75 risk from the fill


def test_one_breakout_a_day_even_when_skipped():
    bars = RANGE + [bar(9, 35, 101, 101, 98, 98.5), bar(9, 40, 98.5, 104, 98.5, 103.5), bar(9, 45, 103.5, 104, 103, 103.5)]
    [t] = replay(bars)
    assert t.side == SHORT
    assert replay(bars, Params(direction="long")) == []


def test_midpoint_stop_and_wider_range():
    bars = [bar(9, 30, 100, 102, 99, 101), bar(9, 35, 101, 101.5, 99.5, 101), bar(9, 40, 101, 104, 101, 103.5),
            bar(9, 45, 103.5, 104, 103, 103.5)]
    [t] = replay(bars, Params(range_minutes=10, stop="midpoint"))
    assert t.side == LONG and t.stop == 100.5


def test_max_range_and_entry_cutoff():
    bars = RANGE + [bar(9, 35, 101, 103, 101, 102.5), bar(9, 40, 102.5, 103, 102, 102.5)]
    assert replay(bars, Params(max_range_ticks=11)) == []
    late = RANGE + [bar(9, 35, 101, 101.5, 100, 101), bar(11, 0, 101, 103, 101, 102.5), bar(11, 5, 102.5, 103, 102, 102.5)]
    assert replay(late) == []


def test_flatten_on_the_clock():
    bars = RANGE + [bar(9, 35, 101, 103, 101, 102.5), bar(15, 45, 102.5, 103, 102, 102.5), bar(15, 50, 102.5, 103, 102, 102.75)]
    [t] = replay(bars, Params(target_r=None))
    assert t.exit == "strategy" and t.exit_price == 102.25  # the 15:50 open less a tick
