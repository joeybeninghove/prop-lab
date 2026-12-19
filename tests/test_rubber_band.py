"""Rubber Band's level math (ported from RubberBandLevels.cs) and its 1-minute simulation."""
import numpy as np
import pandas as pd

from proplab import rubber_band as rb


def test_levels_are_percent_steps_of_the_open_on_the_tick():
    assert rb.level_price(20000, True, 1, 0.25, 0.25) == 19950
    assert rb.level_price(20000, False, 2, 0.25, 0.25) == 20100
    assert rb.level_price(20001.1, True, 1, 0.25, 0.25) == 19951.0  # 19951.0975 to the tick


def test_targets_are_two_levels_back_toward_the_open():
    assert rb.target_price(20000, True, 1, 0.25, 0.25) == 20050  # the other side's level 1
    assert rb.target_price(20000, True, 2, 0.25, 0.25) == 20000  # the open
    assert rb.target_price(20000, False, 5, 0.25, 0.25) == 20150  # short level 3
    assert rb.target_ticks(True, 19949.75, 20050, 4, 0.25) == 397
    assert rb.target_ticks(False, 20000, 20001, 4, 0.25) == 1  # never under a tick


def minutes(rows, day="2026-11-16"):
    idx = pd.DatetimeIndex([pd.Timestamp(f"{day} {t}", tz="America/New_York").tz_convert("UTC") for t, *_ in rows], name="ts")
    o, h, l, c = (np.array([r[i] for r in rows], float) for i in range(1, 5))
    return pd.DataFrame({"open": o, "high": h, "low": l, "close": c, "adj_open": o, "adj_high": h, "adj_low": l, "adj_close": c}, index=idx)


def test_a_long_level_fades_the_drop_and_reaches_its_target():
    # The 09:30 open is 20000: long level 1 at 19950, its target the short level 1 (20050) less 4 ticks.
    df = minutes([("09:30", 20000, 20001, 19999, 20000), ("10:00", 19960, 19960, 19949, 19955),
                  ("11:00", 19990, 20050, 19985, 20040), ("15:59", 20000, 20000, 20000, 20000), ("16:00", 20000, 20000, 20000, 20000)])
    trades = rb.run(df, 0.25, 0.5, rb.Params(anchor="new_york", stop_ticks=200, holiday_closes=False))
    t = trades.iloc[0]
    assert (t.side, t.level, t.entry, t.kind) == (1, 1, 19950.0, "target")  # a tick past the level, plus a tick
    assert t.target == t.exit == 20049.25  # 397 ticks from the fill: the trigger 19949.75 to 20050, less the buffer
    assert len(trades) == 1


def test_a_stop_and_the_window_flatten():
    df = minutes([("09:30", 20000, 20001, 19999, 20000), ("10:00", 19960, 19960, 19949, 19955),
                  ("10:01", 19950, 19951, 19930, 19935), ("15:59", 19940, 19940, 19940, 19940), ("16:00", 19945, 19945, 19945, 19945)])
    stopped = rb.run(df, 0.25, 0.5, rb.Params(anchor="new_york", stop_ticks=40, holiday_closes=False))
    assert stopped.iloc[0].kind == "stop" and stopped.iloc[0].exit == 19939.75
    held = rb.run(df, 0.25, 0.5, rb.Params(anchor="new_york", stop_ticks=400, holiday_closes=False))
    assert held.iloc[0].kind == "flatten" and held.iloc[0].exit == 19944.75  # 16:00's open less a tick


def test_an_atr_stop_comes_from_the_last_closed_five_minute_bar():
    # Five-minute bars 2 points high to low, closing where they open: ATR(3) is 2 by 09:45.
    rows = []
    for i in range(20):
        t = pd.Timestamp("2026-11-16 09:30") + pd.Timedelta(minutes=i)
        rows.append((t.strftime("%H:%M"), 20000, 20001, 19999, 20000))
    rows.append(("09:50", 19960, 19960, 19949, 19955))
    rows.append(("16:00", 19950, 19950, 19950, 19950))
    df = minutes(rows)
    atr = rb.atr_by_minute(df, 5, 3)
    assert np.isnan(atr[0]) and atr[15] == 2.0
    trades = rb.run(df, 0.25, 0.5, rb.Params(anchor="new_york", stop_atr=1.5, atr_length=3, holiday_closes=False))
    t = trades.iloc[0]
    assert t.entry - t.stop == 3.0  # 1.5 x 2 points
