"""London Sweep's rules on small made-up days, replayed through the backtester."""
from proplab.backtest import MNQ, SHORT, Bars, ReplaySettings, run
from proplab.london_sweep import LondonSweep, Params

from helpers import bar

LONDON = [bar(0, 0, 100, 101, 99, 100)]  # midnight open 100, London 99-101
SWEEP_AND_GAP = [
    bar(8, 0, 100.5, 102, 100.25, 101.75),  # takes the London high: shorts
    bar(8, 1, 101.75, 104, 101.5, 103.75),
    bar(8, 2, 103.75, 105, 103, 104.5),  # bullish gap 102-103 (4 ticks)
]
INVERT = bar(8, 3, 104, 104.25, 101, 101.5)  # bearish close below 102


def replay(bars, params=None):
    s = LondonSweep(params, tick_size=0.25)
    return s, run(s, MNQ, Bars.from_list(bars, 60), ReplaySettings(flatten_at=None))


def test_inversion_shorts_for_the_midnight_open():
    bars = LONDON + SWEEP_AND_GAP + [INVERT, bar(8, 4, 101.5, 101.75, 100.5, 100.75), bar(8, 5, 100.75, 101, 99.75, 100)]
    s, result = replay(bars)
    [t] = result.trades
    assert t.side == SHORT and t.entry_price == 101.25  # next open less a tick of slippage
    assert t.stop == 105.5  # two ticks over the NY AM high
    assert t.target == 100 and t.exit == "target" and t.exit_price == 100
    assert s.days[-1].target_reached


def test_target_reached_ends_the_day():
    later = [bar(8, 6, 100, 104, 100, 103.5), bar(8, 7, 103.5, 106, 103.5, 105.5), bar(8, 8, 105.5, 107, 105, 106.5),
             bar(8, 9, 106.5, 106.5, 101, 101.25), bar(8, 10, 101, 101, 100.5, 100.5)]
    bars = LONDON + SWEEP_AND_GAP + [INVERT, bar(8, 4, 101.5, 101.75, 100.5, 100.75), bar(8, 5, 100.75, 101, 99.75, 100)] + later
    _, result = replay(bars)
    assert len(result.trades) == 1


STOPPED = [bar(8, 4, 101.5, 102, 101, 101.75), bar(8, 5, 102, 105.5, 102, 105.25)]  # fills, then the stop
SECOND = [bar(8, 6, 105, 105.25, 104.5, 104.75), bar(8, 7, 104.75, 107, 104.75, 106.75),
          bar(8, 8, 106.75, 107.5, 106.5, 107.25),  # bullish gap 105.25-106.5
          bar(8, 9, 107, 107.25, 104.5, 104.75),  # bearish close below it
          bar(8, 10, 104.75, 104.75, 104, 104.25)]


def test_a_stop_out_lets_the_next_inversion_try_again():
    _, result = replay(LONDON + SWEEP_AND_GAP + [INVERT] + STOPPED + SECOND)
    first, second = result.trades
    assert first.exit == "stop" and first.exit_price == 105.75
    assert "attempt 2" in second.reason and second.stop == 108


def test_max_attempts():
    _, result = replay(LONDON + SWEEP_AND_GAP + [INVERT] + STOPPED + SECOND, Params(max_attempts=1))
    assert len(result.trades) == 1


def test_a_close_of_its_own_color_spends_the_gap():
    bullish_through = bar(8, 3, 101, 104, 100.75, 101.75)
    s, result = replay(LONDON + SWEEP_AND_GAP + [bullish_through, INVERT, bar(8, 4, 101.5, 101.75, 100.5, 100.75)])
    assert result.trades == []
    assert [g.state for g in s.days[-1].gaps] == ["spent"]


def test_skipped_when_the_midnight_open_is_not_beyond_the_entry():
    london = [bar(0, 0, 101, 101, 99, 100)]  # midnight open 101
    invert = bar(8, 3, 104, 104.25, 100.5, 100.75)
    s, result = replay(london + SWEEP_AND_GAP + [invert, bar(8, 4, 100.75, 101, 100.5, 100.75)])
    assert result.trades == []
    assert s.days[-1].setups[0].status == "skipped"


def test_no_entries_from_bars_ending_after_ny_end():
    late = [bar(0, 0, 100, 101, 99, 100), bar(12, 56, 100.5, 102, 100.25, 101.75), bar(12, 57, 101.75, 104, 101.5, 103.75),
            bar(12, 58, 103.75, 105, 103, 104.5), bar(12, 59, 104, 104.25, 101, 101.5), bar(13, 0, 101.5, 101.5, 101, 101)]
    _, result = replay(late)
    assert len(result.trades) == 1  # the 12:59 bar ends at 13:00, still in
    _, result = replay(late, Params(ny_end=(12, 59)))
    assert result.trades == []
