"""Bullpen's RibbonEngineTests, ported case for case."""
from proplab.ribbon import (ALPHAS, BEARISH, BULLISH, BUY, SELL, TRANSITION, RibbonEngine, tone)


def ramp(start, step, count):
    return [start + step * i for i in range(count)]


def signals(closes, cooldown=0, min_spread=0):
    e = RibbonEngine(tick_size=0.25, cooldown_bars=cooldown, min_spread_ticks=min_spread)
    out = []
    for bar, c in enumerate(closes):
        s = e.append(c)
        if s is not None:
            out.append((bar, s))
    return out


def test_ema_seeding_and_first_step_are_exact():
    e = RibbonEngine(0.25, 0, 0)
    e.append(100)
    assert e.emas == [100] * 9
    e.append(110)
    assert e.emas[0] == (110 - 100) * ALPHAS[0] + 100
    assert e.emas[8] == (110 - 100) * ALPHAS[8] + 100


def test_bar_zero_tones_are_transition():
    e = RibbonEngine(0.25, 0, 0)
    e.append(123.45)
    assert e.tones == [TRANSITION] * 9


def test_tone_boundaries():
    assert tone(2, 1, 5, 4) == BULLISH
    assert tone(2, 1, 5, 5) == BULLISH
    assert tone(1, 2, 4, 5) == BEARISH
    assert tone(1, 2, 5, 5) == BEARISH
    assert tone(1, 1, 5, 4) == TRANSITION
    assert tone(2, 1, 4, 5) == TRANSITION


def test_first_all_green_bar_fires_one_buy():
    fired = signals(ramp(100, 1, 10))
    assert fired == [(1, BUY)]


def test_signals_alternate_through_flickers():
    closes = ramp(100, 1, 20) + [112] + ramp(120, 1, 10) + ramp(129, -2, 40) + ramp(55, 3, 40)
    fired = signals(closes)
    assert [d for _, d in fired] == [BUY, SELL, BUY]
    assert fired[0][0] == 1


def test_cooldown_delays_next_signal():
    closes = ramp(100, 1, 6) + ramp(104, -3, 60)
    cooled = signals(closes, cooldown=15)
    free = signals(closes, cooldown=0)
    assert [d for _, d in cooled] == [BUY, SELL]
    assert [d for _, d in free] == [BUY, SELL]
    assert free[1][0] < cooled[1][0]
    assert cooled[1][0] > cooled[0][0] + 15


def test_min_spread_suppresses_consolidation():
    assert signals(ramp(100, 1, 50), min_spread=500) == []
    assert signals(ramp(100, 1, 50), min_spread=0) != []


def test_noisy_walk_is_deterministic_and_alternates():
    closes, price, seed = [], 100.0, 12345
    for i in range(80):
        seed = (seed * 1_664_525 + 1_013_904_223) & 0xFFFFFFFF
        noise = ((seed >> 16) % 100) / 25.0 - 2.0
        drift = 1.5 if i < 25 else 0 if i < 40 else -1.5 if i < 60 else 1.5
        price += drift + noise
        closes.append(price)
    first = signals(closes, 3, 4)
    assert first == signals(closes, 3, 4)
    assert first
    assert all(a[1] != b[1] for a, b in zip(first, first[1:]))
