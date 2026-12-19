import pandas as pd

from proplab.data import back_adjust, split_markets


def frame(rows):
    idx = pd.date_range("2026-03-12 23:57", periods=len(rows), freq="1min", tz="UTC")
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume", "instrument_id"], index=idx)


def test_back_adjust_shifts_older_bars_by_the_roll_gap():
    bars = frame([
        (100, 101, 99, 100.5, 10, 1),
        (100.5, 102, 100, 101, 10, 1),
        (201, 202, 200, 201.5, 10, 2),   # new contract opens 100 higher
        (201.5, 203, 201, 202, 10, 2),
    ])
    out = back_adjust(bars)
    assert out["roll"].tolist() == [False, False, True, False]
    assert out["adj_close"].tolist() == [200.5, 201, 201.5, 202]
    assert out["adj_high"].iloc[0] == 201
    assert out["close"].tolist() == [100.5, 101, 201.5, 202]  # real prices untouched


def test_two_rolls_stack():
    bars = frame([
        (10, 10, 10, 10, 1, 1),
        (20, 20, 20, 20, 1, 2),   # +10
        (20, 20, 20, 20, 1, 2),
        (25, 25, 25, 25, 1, 3),   # +5
    ])
    out = back_adjust(bars)
    assert out["adj_close"].tolist() == [25, 25, 25, 25]


def test_split_markets_by_root():
    a = frame([(1, 1, 1, 1, 1, 7)] * 2).assign(symbol="NQ.v.0")
    b = frame([(2, 2, 2, 2, 1, 8)] * 2).assign(symbol="ES.v.0")
    out = split_markets(pd.concat([a, b]))
    assert set(out) == {"NQ", "ES"}
    assert len(out["NQ"]) == 2
