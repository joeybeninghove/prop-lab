"""Blitz's ATR mode (past Bullpen): the stop in ATRs from the fill, the target in R, and the
ribbon's spread in ATRs."""
import pytest

from proplab.backtest import LONG, MES, Bar, Context, Enter, Note
from proplab.blitz import ATR, Blitz, BlitzParams, WilderATR
from proplab.stops import EVERY_PRICE, StopManagement

from helpers import at, minute_of


def test_wilder_atr_seeds_with_the_average_then_smooths():
    atr = WilderATR(3)
    assert atr.append(10, 8, 9) is None  # TR 2 (no previous close)
    assert atr.append(12, 9, 11) is None  # TR 3
    assert atr.append(11, 10, 10) == pytest.approx(2.0)  # TR 1: (2 + 3 + 1) / 3
    assert atr.append(15, 12, 14) == pytest.approx((2.0 * 2 + 5) / 3)  # TR from the previous close 10


def feed(strategy, bars, live=True):
    out = []
    for i, (h, l, c) in enumerate(bars):
        t = at(9, 30) + i * 300
        out += strategy.on_bar(Bar(t, c, h, l, c), live, Context(now=t + 300, minute=minute_of(t + 300)))
    return out


def rally(n=20, width=2.0, flat=5):
    """`flat` bars at 100 (no signal; they ready the ATR), then closes rising a point a bar, every
    bar `width` points high to low."""
    closes = [100.0] * flat + [100.0 + i for i in range(1, n + 1)]
    return [(c + width / 2, c - width / 2, c) for c in closes]


def test_an_atr_stop_and_an_r_target():
    p = BlitzParams(stop_mode=ATR, atr_length=3, stop_atr=1.5, target_r=2.0, min_spread_ticks=0, cooldown_bars=0)
    intents = feed(Blitz(p, MES.tick_size), rally(), live=True)
    enter = next(i for i in intents if isinstance(i, Enter))
    # Every bar's true range is 2 points (the first rising bar, 100-102, starts at the last close),
    # so the BUY on that bar has ATR 2 and a stop 1.5 × 2 = 3 points: 12 ticks from the fill. The target is 2 R from the fill.
    assert enter.side == LONG
    assert enter.stop_management == StopManagement(stop_ticks_from_fill=12, timing=EVERY_PRICE)
    assert enter.target == ("r", 2.0)


def test_no_entry_before_the_atr_is_ready():
    p = BlitzParams(stop_mode=ATR, atr_length=50, min_spread_ticks=0, cooldown_bars=0)
    intents = feed(Blitz(p, MES.tick_size), rally())
    assert not any(isinstance(i, Enter) for i in intents)
    assert any(isinstance(i, Note) and "no ATR yet" in i.text for i in intents)


def test_the_spread_in_atrs_holds_back_a_narrow_ribbon():
    base = dict(atr_length=3, min_spread_ticks=0, cooldown_bars=0)
    wide = feed(Blitz(BlitzParams(**base, spread_atr=0.1), MES.tick_size), rally(width=2.0))
    narrow = feed(Blitz(BlitzParams(**base, spread_atr=50), MES.tick_size), rally(width=2.0))
    assert any(isinstance(i, Enter) for i in wide)
    assert not any(isinstance(i, Enter) for i in narrow)


def test_atr_settings_that_cant_run():
    assert BlitzParams(stop_mode=ATR, stop_atr=0).problems
    assert BlitzParams(stop_mode=ATR, target_r=0).problems
    assert BlitzParams(spread_atr=-1).problems
    assert BlitzParams(stop_mode="percent").problems
    assert BlitzParams(stop_mode=ATR).problems == []
