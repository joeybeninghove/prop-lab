import numpy as np
import pandas as pd
import pytest

from proplab import fib


def test_zigzag_finds_legs_past_the_minimum():
    h = np.array([10, 11, 12, 14, 16, 15, 13, 12, 13, 15.0])
    l = h - 1
    a = np.ones(len(h))
    starts, ends, conf, dirs = fib.zigzag(h, l, a, 2.0, 4.0)
    # up from 9 (the first low) to 16, confirmed when a low reaches 16 - 2 = 14 (bar 5)
    assert dirs[0] == 1 and starts[0] == 9 and ends[0] == 16 and conf[0] == 5


def minutes(rows, start="2026-01-06 09:30"):
    idx = pd.date_range(start, periods=len(rows), freq="1min", tz="America/New_York").tz_convert("UTC")
    df = pd.DataFrame(rows, columns=["adj_open", "adj_high", "adj_low", "adj_close"], index=idx)
    return df


def run(rows, level, stop="100", target="end"):
    m = minutes(rows)
    hm = np.asarray(m.index.tz_convert("America/New_York").hour * 60 + m.index.tz_convert("America/New_York").minute)
    o, h, l, c = (m[k].to_numpy(float) for k in ("adj_open", "adj_high", "adj_low", "adj_close"))
    # one up leg 100 -> 110 confirmed before minute 1
    return fib._simulate(o, h, l, c, hm.astype(np.int64), np.array([100.0]), np.array([110.0]), np.array([1]),
                         np.array([1]), level, fib.STOPS[stop], fib.TARGETS[target], 0.25, 2.0, 1.22)


def test_fills_at_the_level_and_reaches_the_leg_end():
    rows = [(108, 109, 107, 108), (107, 107.5, 103.5, 104), (104, 108, 103.9, 107.5), (107.5, 110.5, 107, 110)]
    k, net, risk, side, kind = run(rows, 0.618)  # entry 110 - 6.18 = 103.82 -> 103.75
    assert len(k) == 1 and kind[0] == 1
    assert net[0] == pytest.approx((110 - 103.75) * 2 - 1.22)
    assert risk[0] == pytest.approx((103.75 - 99.75 + 0.25) * 2 + 1.22)


def test_new_high_first_pulls_the_order():
    rows = [(108, 109, 107, 108), (108, 111, 108, 110.5), (110, 110, 103, 104)]
    k, *_ = run(rows, 0.618)
    assert len(k) == 0


def test_stop_past_the_leg_start():
    rows = [(108, 109, 107, 108), (107, 107, 103.5, 104), (104, 104, 99.5, 100), (100, 101, 99, 100)]
    k, net, risk, side, kind = run(rows, 0.618)
    assert kind[0] == -1
    assert net[0] == pytest.approx((99.75 - 0.25 - 103.75) * 2 - 1.22)
