"""Bullpen's BlitzTests, ported: the strategy's rules on their own, then BGT Terminal's Quantower
scenarios replayed through the backtest on minute bars.

Bullpen plays the scenarios through its live runner, one print a second; here they go through
the backtest (next open plus a tick of slippage), so each fill is checked against Quantower's to
the tick and the minute."""
import pytest

from proplab.backtest import LONG, MES, SHORT, Bar, Bars, Context, Enter, Exit, Note, ReplaySettings, run
from proplab.blitz import TRAILING, Blitz, BlitzParams
from proplab.stops import EVERY_PRICE, StopManagement

from helpers import at, minute_of, ny_time
from scenarios import FLIP_PATH, RALLY, flat, line, play, wave


def blitz(**changes):
    """No spread floor or cooldown, so a rising run of closes buys at its second bar."""
    return Blitz(BlitzParams(**{"min_spread_ticks": 0, "cooldown_bars": 0} | changes), MES.tick_size)


def ctx(now, position=0):
    return Context(now=now, minute=minute_of(now), position=position)


def feed(strategy, closes, start=None, live=True, position=0):
    start = at(9, 30) if start is None else start
    out = []
    for i, c in enumerate(closes):
        t = start + i * 300
        out += strategy.on_bar(Bar(t, c, c, c, c), live, ctx(t + 300, position))
    return out


def entries(intents):
    return [i.side for i in intents if isinstance(i, Enter)]


def exits(intents):
    return sum(isinstance(i, Exit) for i in intents)


# Settings


def test_settings_map_to_ticks_from_the_fill():
    p = BlitzParams()
    assert p.target == ("ticks", 80)
    assert p.stop_management == StopManagement(stop_ticks_from_fill=40, timing=EVERY_PRICE)
    p.move_to_breakeven, p.breakeven_offset_ticks, p.trail_after_breakeven, p.trail_activation_ticks = True, 4, True, 50
    assert p.stop_management == StopManagement(
        stop_ticks_from_fill=40, breakeven_after=("ticks", 30), breakeven_lock_ticks=4, trail=("ticks", 40),
        trail_after=("ticks", 50), trail_after_breakeven=True, timing=EVERY_PRICE)
    p.stop_mode = TRAILING
    assert p.stop_management == StopManagement(stop_ticks_from_fill=40, trail=("ticks", 40), timing=EVERY_PRICE)
    p.take_profit = False
    assert p.target is None


def test_settings_that_cant_run():
    p = BlitzParams(bar_seconds=420, allow_longs=False, allow_shorts=False)
    assert p.problems == ["Pick a timeframe from 1 minute to 4 hours.", "Allow longs, shorts or both."]
    with pytest.raises(ValueError):
        Blitz(p)


# Rules


def test_history_signals_are_never_traded():
    s = blitz()
    assert feed(s, [100, 101, 102, 103], live=False) == []
    assert s.last_signal[0] == 1 and s.last_signal[2] is False
    assert entries(feed(s, [104, 105], start=at(9, 50))) == []  # still green: no new BUY until a SELL


def test_a_live_signal_enters_with_the_stop_in_ticks():
    intents = feed(blitz(), [100, 101])
    entry = next(i for i in intents if isinstance(i, Enter))
    assert (entry.side, entry.size, entry.stop, entry.target) == (LONG, 1, 91, ("ticks", 80))
    assert entry.stop_management.stop_ticks_from_fill == 40


def test_signals_read_the_signal_price_and_size_the_stop_from_the_real_close():
    s = blitz()
    out = []
    for i, c in enumerate([100, 101]):
        t = at(9, 30) + i * 300
        out += s.on_bar(Bar(t, c - 50, c - 50, c - 50, c - 50, signal=c), True, ctx(t + 300))
    assert next(i for i in out if isinstance(i, Enter)).stop == 41


def test_the_opposite_signal_flattens_then_flips():
    s = blitz()
    feed(s, [100, 101])
    flip = feed(s, [99], start=at(9, 40), position=1)  # SELL on the 9:40 bar, seen at 9:45
    assert exits(flip) == 1 and entries(flip) == []
    assert entries(s.on_position(0, ctx(at(9, 45, 3)))) == [SHORT]


def test_a_flip_with_shorts_off_stays_flat():
    s = blitz(allow_shorts=False)
    feed(s, [100, 101])
    assert exits(feed(s, [99], start=at(9, 40), position=1)) == 1
    assert entries(s.on_position(0, ctx(at(9, 45, 3)))) == []


def test_a_flip_that_takes_too_long_is_dropped():
    s = blitz()
    feed(s, [100, 101])
    feed(s, [99], start=at(9, 40), position=1)
    assert entries(s.on_position(0, ctx(at(9, 45, 11)))) == []


def test_a_late_signal_is_dropped():
    s = blitz()
    late = s.on_bar(Bar(at(9, 30), 100, 100, 100, 100), True, ctx(at(9, 35))) \
        + s.on_bar(Bar(at(9, 35), 101, 101, 101, 101), True, ctx(at(9, 45, 1)))  # a bar and a second late
    assert entries(late) == []


def test_the_trading_window_gates_and_flattens():
    s = blitz(use_window=True, window_start=(9, 45), window_end=(10, 0))
    assert entries(feed(s, [100, 101])) == []  # 9:40, before the window
    s.on_clock(at(9, 50), ctx(at(9, 50)))
    assert exits(s.on_clock(at(9, 59, 59), ctx(at(9, 59, 59), 1))) == 0
    assert exits(s.on_clock(at(10, 0), ctx(at(10, 0), 1))) == 1
    assert exits(s.on_clock(at(10, 0, 1), ctx(at(10, 0, 1), 1))) == 0  # once


def test_replay_warms_up_on_history_like_a_live_start():
    # A rally from 9:00: the BUY on its second bar falls in the warm-up, so the replay from 9:30
    # doesn't buy the rest of it (the next signal would be a SELL).
    bars = Bars.from_list([Bar(at(9, 0) + 300 * i, c, c, c, c) for i, c in enumerate(5000 + 2 * i for i in range(18))], 300)
    warmed = run(blitz(), MES, bars, ReplaySettings(flatten_at=None, warm_up_until=at(9, 30)))
    assert warmed.trades == [] and warmed.bars == 12
    assert len(run(blitz(), MES, bars, ReplaySettings(flatten_at=None)).trades) == 1


# The Quantower scenarios


def fills(result):
    out = []
    for t in result.trades:
        out.append((ny_time(t.entry_time)[:5], t.side, t.entry_price))
        out.append((ny_time(t.exit_time)[:5], -t.side, t.exit_price, t.exit))
    return out


def test_scenario_buy_take_profit():
    # Quantower: BUY on the 08:20–08:25 bar, filled 08:25:02 at 5020; target 5040 at 08:50:03.
    s, r = play(RALLY)
    assert fills(r) == [("08:25", LONG, 5020.25), ("08:51", SHORT, 5040.25, "target")]
    assert s.last_signal[:3] == (1, at(8, 25), True)


def test_scenario_sell_stop_loss():
    # Quantower: sold 08:25:02 at 4979.75, stopped 08:38:31 at 4989.75.
    _, r = play([wave((8, 0), 5000, 1, 120), line((8, 30), 5000, 4976), line((8, 40), 4976, 4992), flat((10, 0), 4992)])
    assert fills(r) == [("08:25", SHORT, 4979.75), ("08:39", LONG, 4990.0, "stop")]


def test_scenario_history_signal_not_traded():
    # The history's BUY (the 05:35–05:40 bar) isn't traded, and blocks a second BUY. Quantower:
    # short 09:25:02 at 5004.75, a buy stop at 5014.75 and a buy limit at 4984.75 working.
    path = [wave((5, 15), 5000, 1, 120), line((6, 5), 5000, 5040), wave((8, 0), 5040, 1, 120),
            line((8, 50), 5040, 5080), line((9, 20), 5080, 5005), flat((10, 0), 5005)]
    s, r = play(path)
    assert fills(r) == [("09:25", SHORT, 5004.75), ("10:00", LONG, 5005.0, "end_of_data")]
    assert (r.trades[0].stop, r.trades[0].target) == (5014.75, 4984.75)


def test_scenario_flip_long_to_short():
    # Quantower: long 08:25:02 at 5020; the 09:25–09:30 SELL closes it at 4983.75 and the short
    # goes in at 4983.75, with its stop at 5033.75 and target 4933.75.
    _, r = play(FLIP_PATH, stop_ticks=200, take_profit_ticks=200)
    assert fills(r) == [("08:25", LONG, 5020.25), ("09:30", SHORT, 4983.75, "strategy"),
                        ("09:30", SHORT, 4983.75), ("10:00", LONG, 4964.0, "end_of_data")]
    assert (r.trades[1].stop, r.trades[1].target) == (5033.75, 4933.75)


def test_scenario_shorts_disabled():
    _, r = play(FLIP_PATH, stop_ticks=200, take_profit_ticks=200, allow_shorts=False)
    assert fills(r) == [("08:25", LONG, 5020.25), ("09:30", SHORT, 4983.75, "strategy")]


def test_scenario_window_close_flattens():
    # Quantower: flattened 08:45:02 at 5035.75.
    _, r = play(RALLY, use_window=True, window_start=(8, 0), window_end=(8, 45))
    assert fills(r) == [("08:25", LONG, 5020.25), ("08:45", SHORT, 5035.75, "strategy")]


def test_scenario_breakeven():
    # Quantower: the stop moves from 5010 to 5021 once +30 ticks trades, and the pullback fills
    # it at 5021 (08:37:46). Here the fill is a tick higher, so the stop is too.
    path = [wave((8, 0), 5000, 1, 120), line((8, 35), 5000, 5028), line((8, 40), 5028, 5016), flat((10, 0), 5016)]
    _, r = play(path, move_to_breakeven=True, breakeven_offset_ticks=4)
    assert fills(r) == [("08:25", LONG, 5020.25), ("08:38", SHORT, 5021.0, "moved_stop")]
