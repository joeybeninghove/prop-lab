"""The live rules Bullpen's Replay leaves out: the risk engine's entry window and CME's early
closes (proplab.backtest `entry_window`, `holiday_closes`)."""
from proplab.backtest import LIVE_WINDOW, LONG, MNQ, Bars, Enter, ReplaySettings, early_closes, in_window, run

from helpers import at, bar, minute_of

WED, THANKSGIVING, FRIDAY = "2026-11-25", "2026-11-26", "2026-11-27"


class EnterAt:
    """Enters long at market at the bar closes named (day, hour, minute), no target."""

    bar_seconds = 300

    def __init__(self, *closes):
        self.closes = {at(h, m, day=d) for d, h, m in closes}

    def on_bar(self, bar, live, ctx):
        if ctx.now in self.closes and ctx.position == 0:
            return [Enter(LONG, 1, bar.close - 50, None, None, "test entry")]
        return []

    def on_position(self, position, ctx):
        return []

    def on_clock(self, now, ctx):
        return []


def session(day, until=(17, 0), start=(9, 30)):
    bars, t = [], start[0] * 60 + start[1]
    while t < until[0] * 60 + until[1]:
        bars.append(bar(t // 60, t % 60, 27900, 27902, 27898, 27900, day))
        t += 5
    return bars


def three_days():
    return session(WED) + session(THANKSGIVING, until=(13, 0)) + session(FRIDAY)


def test_the_window_holds_its_start_and_not_its_end():
    assert not in_window(9 * 60 + 29, LIVE_WINDOW)
    assert in_window(9 * 60 + 30, LIVE_WINDOW)
    assert in_window(15 * 60 + 44, LIVE_WINDOW)
    assert not in_window(15 * 60 + 45, LIVE_WINDOW)
    assert in_window(23 * 60, ((18, 0), (9, 30))) and not in_window(12 * 60, ((18, 0), (9, 30)))


def test_an_entry_outside_the_window_is_refused():
    bars = Bars.from_list(session(WED), 300)
    strategy = EnterAt((WED, 15, 45), (WED, 15, 50))
    result = run(strategy, MNQ, bars, ReplaySettings(flatten_at=None, entry_window=LIVE_WINDOW))
    assert result.trades == []
    assert [text for _, text in result.notes] == ["Refused (test entry): outside the entry window"] * 2


def test_without_the_window_it_enters_as_replay_does():
    bars = Bars.from_list(session(WED), 300)
    result = run(EnterAt((WED, 15, 45)), MNQ, bars, ReplaySettings(flatten_at=None))
    assert len(result.trades) == 1 and minute_of(result.trades[0].entry_time) == 15 * 60 + 45


def test_early_closes_come_from_the_data():
    closes = early_closes(Bars.from_list(three_days(), 300))
    assert {str(d): m for d, m in closes.items()} == {THANKSGIVING: 13 * 60}


def test_an_early_close_flattens_25_minutes_before_it():
    bars = Bars.from_list(three_days(), 300)
    result = run(EnterAt((THANKSGIVING, 12, 30)), MNQ, bars, ReplaySettings(holiday_closes=True))
    t = result.trades[0]
    assert minute_of(t.entry_time) == 12 * 60 + 30
    assert t.exit == "holiday_flatten" and minute_of(t.exit_time) == 12 * 60 + 35


def test_an_early_close_refuses_entries_from_its_flatten():
    bars = Bars.from_list(three_days(), 300)
    result = run(EnterAt((THANKSGIVING, 12, 35), (FRIDAY, 10, 0)), MNQ, bars, ReplaySettings(holiday_closes=True))
    assert [minute_of(t.entry_time) for t in result.trades] == [10 * 60]
    assert ("Refused (test entry): CME closes early today") in [text for _, text in result.notes]


def test_without_holiday_closes_a_trade_is_held_past_the_halt():
    bars = Bars.from_list(three_days(), 300)
    t = run(EnterAt((THANKSGIVING, 12, 30)), MNQ, bars, ReplaySettings()).trades[0]
    assert t.exit == "risk_flatten" and t.exit_time == at(16, 0, day=FRIDAY)
