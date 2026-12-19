"""ICT models' fills and one Silver Bullet day."""
import numpy as np
import pandas as pd

from proplab.ict import MNQ, Days, silver_bullet, trade


def bars(n, start=570):
    m = np.arange(start, start + n)
    return m, np.full(n, 100.0), np.full(n, 100.25), np.full(n, 99.75), np.full(n, 100.0)


def test_limit_fills_through_then_target():
    m, o, h, l, c = bars(10)
    h[2] = 101.25  # trades through a 101 sell limit
    l[4] = 98.75   # through a 99 target
    fill, exit_, kind = trade(m, o, h, l, c, -1, 1, 101.0, 102.0, 99.0, 10, MNQ)
    assert (fill, exit_, kind) == (101.0, 99.0, "target")


def test_limit_pulled_when_target_trades_first():
    m, o, h, l, c = bars(10)
    l[2] = 98.75
    h[4] = 101.25
    assert trade(m, o, h, l, c, -1, 1, 101.0, 102.0, 99.0, 10, MNQ) is None


def test_stop_counts_first_and_takes_a_tick():
    m, o, h, l, c = bars(10)
    h[2] = 101.25
    h[3], l[3] = 102.0, 98.5  # both in one bar
    assert trade(m, o, h, l, c, -1, 1, 101.0, 102.0, 99.0, 10, MNQ)[1:] == (102.25, "stop")


def test_flat_at_16():
    m, o, h, l, c = bars(400)  # 09:30 to 16:09
    l[1] = 99.5
    fill, exit_, kind = trade(m, o, h, l, c, 1, 1, 99.75, 95.0, 110.0, 30, MNQ)
    assert kind == "flatten" and exit_ == 99.75  # the 15:59 close less a tick


def test_silver_bullet_day():
    idx = pd.date_range("2026-01-05 09:30", periods=390, freq="min", tz="America/New_York")
    px = np.full(390, 100.0)
    df = pd.DataFrame({"open": px, "high": px + 0.5, "low": px - 0.5, "close": px}, index=idx)
    k = 30  # 10:00
    df.iloc[k, df.columns.get_loc("high")] = 101.5  # sweeps the 100.50 high
    df.iloc[k + 1, :] = [100.0, 100.25, 98.0, 98.25]
    df.iloc[k + 2, :] = [98.25, 98.75, 97.5, 97.75]  # bearish gap: 98.75 (its high) to 99.50 (the first bar's low)
    for j in range(k + 3, k + 8):
        df.iloc[j, :] = [97.5, 98.0, 97.0, 97.5]
    df.iloc[k + 5, df.columns.get_loc("high")] = 99.0  # back into the gap: the 98.75 limit fills
    df.iloc[k + 8, df.columns.get_loc("low")] = 93.0
    days = pd.concat([df.set_axis(df.index + pd.Timedelta(days=d)) for d in range(25)]).tz_convert("UTC")
    trades = silver_bullet(Days(days), MNQ, target="1")
    assert len(trades) == 5  # the 21st to 25th day (20 days warm the expected range)
    t = trades.iloc[0]
    assert t.side == -1 and t.fill == 98.75 and t["kind"] == "target"
    assert t.exit == 98.75 - (101.75 - 98.75)  # 1R below, the stop a tick past the 101.50 sweep
