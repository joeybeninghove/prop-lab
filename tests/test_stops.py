"""Bullpen's StopManagementTests for StopTracker, ported."""
from proplab.stops import EVERY_PRICE, StopManagement, StopTracker, initial_stop, round_to_tick

MNQ_TICK = MES_TICK = 0.25


def tracker(rule, long=True):
    return StopTracker(rule, 1 if long else -1, 100, 98 if long else 102)


def propose(t, best, now, tick=MNQ_TICK):
    t.observe(best)
    move = t.proposal(now, tick)
    if move:
        t.moved(move[0])
    return move and move[0]


def test_breakeven_waits_for_its_profit():
    t = tracker(StopManagement(breakeven_after=("r", 1)))
    assert propose(t, 101.5, 101.5) is None
    assert propose(t, 102, 102) == 100
    locked = tracker(StopManagement(breakeven_after=("r", 1), breakeven_lock_ticks=2))
    assert propose(locked, 103, 102) == 100.5
    short = tracker(StopManagement(breakeven_after=("r", 1), breakeven_lock_ticks=2), long=False)
    assert propose(short, 97, 98) == 99.5


def test_a_trail_follows_the_best_price_on_the_tick():
    t = tracker(StopManagement(trail=("ticks", 8)))
    assert propose(t, 105, 104) == 103
    assert propose(t, 105, 104) is None  # never looser than where it is
    short = tracker(StopManagement(trail=("ticks", 8)), long=False)
    assert propose(short, 95, 96) == 97
    r = tracker(StopManagement(trail=("r", 0.7)))
    assert propose(r, 105, 104) == 103.5
    r_short = tracker(StopManagement(trail=("r", 0.7)), long=False)
    assert propose(r_short, 95, 96) == 96.5


def test_a_trail_can_wait_for_a_profit():
    t = tracker(StopManagement(trail=("r", 1), trail_after=("r", 1.5)))
    assert propose(t, 104, 102.5) is None
    assert propose(t, 104, 103) == 102


def test_the_tighter_of_breakeven_and_the_trail_wins():
    t = tracker(StopManagement(breakeven_after=("r", 1), trail=("ticks", 20)))
    t.observe(104)
    assert t.proposal(102.5, MNQ_TICK) == (100, "breakeven after 1 R")


def test_every_price_counts_a_touch_of_the_trigger():
    rule = StopManagement(breakeven_after=("ticks", 30), breakeven_lock_ticks=4, timing=EVERY_PRICE)
    t = StopTracker(rule, 1, 5020, 5010)
    assert propose(t, 5027.25, 5027.25, MES_TICK) is None
    assert propose(t, 5027.5, 5024, MES_TICK) == 5021
    at_close = StopTracker(StopManagement(breakeven_after=("ticks", 30), breakeven_lock_ticks=4), 1, 5020, 5010)
    assert propose(at_close, 5027.5, 5024, MES_TICK) is None


def test_the_breakeven_lock_stays_short_of_its_trigger():
    t = StopTracker(StopManagement(breakeven_after=("ticks", 4), breakeven_lock_ticks=10, timing=EVERY_PRICE), 1, 5020, 5010)
    assert propose(t, 5021, 5021, MES_TICK) == 5020.75  # 3 ticks, not 10


def test_a_trail_can_wait_for_breakeven():
    rule = StopManagement(breakeven_after=("ticks", 30), trail=("ticks", 8), trail_after_breakeven=True, timing=EVERY_PRICE)
    t = StopTracker(rule, 1, 5020, 5010)
    assert propose(t, 5025, 5025, MES_TICK) is None  # the trail would be 5023
    assert propose(t, 5030, 5030, MES_TICK) == 5028  # breakeven 5020, trail 5028


def test_the_first_stop_can_be_ticks_from_the_fill():
    rule = StopManagement(stop_ticks_from_fill=40)
    assert initial_stop(rule, 1, 5020, 5000, MES_TICK) == 5010
    assert initial_stop(rule, -1, 5020, 5040, MES_TICK) == 5030
    assert initial_stop(None, 1, 5020, 5000, MES_TICK) == 5000


def test_settings_that_cant_work():
    assert StopManagement(breakeven_after=("r", 0)).problems == ["Breakeven needs a trigger above 0."]
    assert StopManagement(trail=("ticks", 0)).problems == ["The trail needs a distance above 0."]
    assert StopManagement(trail=("ticks", 8), trail_after_breakeven=True).problems == ["Trailing after breakeven needs breakeven on."]
    assert StopManagement().is_empty
    assert not StopManagement(stop_ticks_from_fill=40).is_empty


def test_rounding_is_half_away_from_zero_on_the_tick():
    assert round_to_tick(5020.125, 0.25) == 5020.25
    assert round_to_tick(-1.125, 0.25) == -1.25
    assert round_to_tick(1.10005, 0.0001) == 1.1001
