import numpy as np
import pandas as pd
import pytest

from proplab import day_types, range_break


def frame(day, bars):
    """bars: list of (HH:MM New York, open, high, low, close), real prices = adjusted."""
    idx = pd.DatetimeIndex([f"{day} {t}" for t, *_ in bars]).tz_localize("America/New_York").tz_convert("UTC")
    df = pd.DataFrame([b[1:] for b in bars], columns=["open", "high", "low", "close"], index=idx)
    for k in ("open", "high", "low", "close"):
        df[f"adj_{k}"] = df[k]
    df["roll"] = False
    return df


def session(day, after):
    rng = [(f"{h:02d}:{m:02d}", 100.0, 101.0, 99.0, 100.0) for h in range(6, 10) for m in range(60)]
    return frame(day, rng + after)


def test_first_break_up_hits_one_range_target():
    # range 99-101 (height 2); 10:00 breaks 101, 10:01 reaches 103 (1.0x)
    m = session("2026-01-06", [("10:00", 100.5, 101.5, 100.5, 101.2), ("10:01", 101.2, 103.5, 101.0, 103.0),
                               ("15:59", 102.0, 102.0, 102.0, 102.0)])
    t = range_break.trades(m, 0.25, 0.5, target=1.0)
    assert len(t) == 1 and t.side.iloc[0] == 1 and t.kind.iloc[0] == "target"
    assert t.r.iloc[0] == pytest.approx(1.0 - 4 * 0.25 / 2)
    assert t.net.iloc[0] == pytest.approx((2.0 - 0.25) * 2 - 1.22)


def test_stop_on_the_entry_bar_is_a_loss():
    m = session("2026-01-06", [("10:00", 100.0, 101.5, 98.5, 99.0), ("15:59", 99.0, 99.0, 99.0, 99.0)])
    t = range_break.trades(m, 0.25, 0.5, target=1.0)
    assert t.kind.iloc[0] == "ambiguous" and t.r.iloc[0] < -1


def test_time_exit_and_midpoint_stop():
    m = session("2026-01-06", [("10:00", 100.0, 99.5, 98.5, 98.9), ("10:01", 98.9, 99.2, 98.6, 98.8),
                               ("15:59", 98.5, 98.6, 98.4, 98.5)])
    t = range_break.trades(m, 0.25, 0.5, stop="mid", target=None)
    assert t.side.iloc[0] == -1 and t.kind.iloc[0] == "time"
    assert t.r.iloc[0] == pytest.approx((99.0 - 98.5) / 1.0 - 4 * 0.25 / 1.0)


def test_day_types_classify():
    h = np.array([10, 12, 13, 10, 13, 10.0])
    l = np.array([6, 4, 6, 4, 6, 4.0])
    c = np.array([7, 7, 12, 4.5, 8, 6.0])
    ph, pl = np.full(6, 11.0), np.full(6, 5.0)
    assert list(day_types.classify(h, l, c, ph, pl)) == ["inside", "outside", "bull_bo", "bear_bo", "bull_false", "bear_false"]
