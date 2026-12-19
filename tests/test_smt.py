import numpy as np
import pandas as pd
import pytest

from proplab import smt


def make_day(nq_h, nq_l, es_h, es_l, refs, nq_o=None, avg_range=100.0):
    n = len(nq_h)
    hm = np.arange(smt.RTH0, smt.RTH0 + n)
    times = (pd.Timestamp("2024-03-05 09:30", tz=smt.NY) + pd.to_timedelta(np.arange(n), "min")).tz_convert("UTC")
    o = np.asarray(nq_o if nq_o is not None else (np.asarray(nq_h) + np.asarray(nq_l)) / 2, float)
    return smt.Day(np.datetime64("2024-03-05"), times.to_numpy(), hm, o, np.asarray(nq_h, float),
                   np.asarray(nq_l, float), np.asarray(es_h, float), np.asarray(es_l, float), n - 1,
                   refs, avg_range)


def days_of(*days):
    d = smt.Days.__new__(smt.Days)
    d.days = list(days)
    d._signals = {}
    return d


def flat(n, price):
    return np.full(n, price + 1.0), np.full(n, price - 1.0)


def test_es_led_high_sweep_fades_nq():
    n = 60
    nq_h, nq_l = flat(n, 100.0)
    es_h, es_l = flat(n, 50.0)
    es_h[10] = 61.0  # ES takes its prior high (60) at minute 10; NQ's high is 110, never taken
    d = days_of(make_day(nq_h, nq_l, es_h, es_l, {"prior": (110.0, 80.0, 60.0, 40.0)}))
    sig = d.signals("prior", 5)[0]
    assert sig == [(15, -1, "es_led", 110.0)]
    t = d.trades("prior", 5, "es_led", stop="level")
    assert len(t) == 1 and t.side[0] == -1 and t.kind[0] == "es_led"
    # short at 100 - a tick; stop 2 ticks over 110: 10.25 + 0.5 = 10.75 points; held to the flatten
    assert t.risk[0] == pytest.approx((10.75 + 0.25) * 2 + 1.22)
    assert t.exit[0] == "close"
    assert t.net[0] == pytest.approx((-(100.0 - 99.75) - 0.25) * 2 - 1.22)


def test_nq_taking_its_level_within_the_lag_cancels_the_signal():
    n = 60
    nq_h, nq_l = flat(n, 100.0)
    es_h, es_l = flat(n, 50.0)
    es_h[10] = 61.0
    nq_h[13] = 111.0  # NQ follows 3 minutes later
    d = days_of(make_day(nq_h, nq_l, es_h, es_l, {"prior": (110.0, 80.0, 60.0, 40.0)}))
    assert d.signals("prior", 5)[0] == []
    assert d.signals("prior", 3)[0] == [(13, -1, "es_led", 110.0)]  # lag 3 decides before minute 13


def test_both_sweeping_in_one_minute_is_no_signal():
    n = 60
    nq_h, nq_l = flat(n, 100.0)
    es_h, es_l = flat(n, 50.0)
    es_l[20], nq_l[20] = 39.0, 79.0
    d = days_of(make_day(nq_h, nq_l, es_h, es_l, {"prior": (110.0, 80.0, 60.0, 40.0)}))
    assert d.signals("prior", 5)[0] == []


def test_nq_led_low_sweep_goes_short_and_stop_fills_first():
    n = 60
    nq_h, nq_l = flat(n, 100.0)
    es_h, es_l = flat(n, 50.0)
    nq_l[10] = 94.0  # NQ takes its low (95); ES's low (40) holds
    nq_h[30], nq_l[30] = 120.0, 60.0  # one minute touches stop and target
    d = days_of(make_day(nq_h, nq_l, es_h, es_l, {"prior": (130.0, 95.0, 60.0, 40.0)}))
    t = d.trades("prior", 5, "nq_led", stop=0.1, target_r=1.0)  # 10-point stop
    assert t.side[0] == -1 and t.exit[0] == "stop"
    assert t.net[0] == pytest.approx(-(10.0 + 0.25) * 2 - 1.22)
    assert t.r[0] == pytest.approx(-1.025)


def test_target_and_one_trade_a_day():
    n = 60
    nq_h, nq_l = flat(n, 100.0)
    es_h, es_l = flat(n, 50.0)
    es_h[10] = 61.0  # es_led short at minute 15
    es_l[20] = 39.0  # a later es_led long at minute 25 is ignored
    nq_l[40] = 80.0
    d = days_of(make_day(nq_h, nq_l, es_h, es_l, {"prior": (110.0, 70.0, 60.0, 40.0)}))
    t = d.trades("prior", 5, "es_led", stop=0.1, target_r=1.5)
    assert len(t) == 1 and t.side[0] == -1 and t.exit[0] == "target"
    assert t.net[0] == pytest.approx(15.0 * 2 - 1.22)
