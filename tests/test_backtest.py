"""Bullpen's BacktesterTests and the replay cases of StopManagementTests, ported (with a small
ORB, tests/helpers.py), plus what this port adds: 1-minute bars inside a signal bar, rolls and
building bars."""
import numpy as np
import pandas as pd
import pytest

from proplab.backtest import MNQ, Bars, ReplaySettings, run, stats
from proplab.stops import EVERY_PRICE, StopManagement

from helpers import NY, ORB, TUESDAY, at, bar


def breakout(day="2026-11-16"):
    return [bar(9, 30, 27900, 27910, 27890, 27900, day), bar(9, 35, 27905, 27915, 27904, 27912.5, day)]


def replay(bars, settings=None, **orb):
    return run(ORB(**orb), MNQ, Bars.from_list(bars, 300), settings or ReplaySettings(flatten_at=None))


def test_a_breakout_that_reaches_its_target():
    result = replay(breakout() + [bar(9, 40, 27913, 27930, 27905, 27925), bar(9, 45, 27925, 27965, 27920, 27960)])
    assert len(result.trades) == 1
    t = result.trades[0]
    assert t.side == 1
    assert t.entry_price == 27913.25  # the 9:40 open plus a tick of slippage
    assert t.stop == 27890
    assert t.target == 27959.75  # 2R from the fill: 23.25 risk
    assert t.exit == "target" and t.exit_price == 27959.75
    assert t.gross == 93
    assert abs(t.net - 91.78) < 1e-9
    assert result.notes[0][1] == "Opening range 27890.0–27910.0, 80 ticks"


def test_a_stop_hit_loses_the_risk_plus_slippage():
    t = replay(breakout() + [bar(9, 40, 27913, 27920, 27885, 27888)]).trades[0]
    assert t.exit == "stop" and t.exit_price == 27889.75 and t.gross == -47


def test_a_bar_that_touches_both_counts_as_the_stop():
    assert replay(breakout() + [bar(9, 40, 27913, 27970, 27880, 27950)]).trades[0].exit == "stop"


def test_a_gap_past_the_stop_fills_at_the_open():
    result = replay(breakout() + [bar(9, 40, 27913, 27920, 27905, 27906), bar(9, 45, 27880, 27885, 27870, 27875)])
    assert result.trades[0].exit_price == 27879.75


def test_a_fill_already_past_the_stop_exits_at_once():
    t = replay(breakout() + [bar(9, 40, 27885, 27890, 27870, 27875)]).trades[0]
    assert t.exit == "through_stop" and t.gross == 0 and t.net == -1.22


def drift(until):
    bars, minute = breakout(), 9 * 60 + 40
    while minute <= until[0] * 60 + until[1]:
        bars.append(bar(minute // 60, minute % 60, 27920, 27925, 27915, 27920))
        minute += 5
    return bars


def test_the_strategy_flattens_at_the_end_of_the_day():
    t = replay(drift((15, 55))).trades[0]
    assert t.exit == "strategy"
    assert t.exit_time == at(15, 50)  # the 15:50 open
    assert t.exit_price == 27919.75


def test_without_its_own_flatten_the_risk_engine_flattens():
    bars = drift((16, 10))
    flat = ReplaySettings(flatten_at=(16, 0))
    t = replay(bars, flat, flatten_at=None).trades[0]
    assert t.exit == "risk_flatten" and t.exit_time == at(16, 0) and t.exit_price == 27919.75
    assert replay(bars, flat).trades[0].exit == "strategy"  # its own flatten comes first
    assert replay(bars, flatten_at=None).trades[0].exit == "end_of_data"


def test_an_open_trade_closes_when_the_data_ends():
    t = replay(breakout() + [bar(9, 40, 27913, 27920, 27905, 27918)]).trades[0]
    assert t.exit == "end_of_data" and t.exit_price == 27918


def test_shorts_work_the_other_way():
    t = replay([bar(9, 30, 27900, 27910, 27890, 27900), bar(9, 35, 27895, 27896, 27880, 27885),
                bar(9, 40, 27884, 27886, 27820, 27830)]).trades[0]
    assert t.side == -1 and t.entry_price == 27883.75 and t.target == 27831.25
    assert t.exit == "target" and t.gross == 105


def test_costs_and_slippage_are_settings():
    free = ReplaySettings(cost_per_side=0, slippage_ticks=0, flatten_at=None)
    t = replay(breakout() + [bar(9, 40, 27913, 27930, 27905, 27925), bar(9, 45, 27925, 27965, 27920, 27960)], free).trades[0]
    assert t.entry_price == 27913 and t.target == 27959 and t.net == t.gross


def test_stats_across_days():
    result = replay(breakout() + [bar(9, 40, 27913, 27965, 27905, 27960)]
                    + breakout(TUESDAY) + [bar(9, 40, 27913, 27920, 27885, 27888, TUESDAY)])
    s = stats(result.trades)
    assert (s["trades"], s["wins"]) == (2, 1)
    assert s["win_rate"] == 0.5
    assert abs(s["net"] - 43.56) < 1e-9
    assert abs(s["profit_factor"] - 91.78 / 48.22) < 1e-9
    assert abs(s["max_drawdown"] - 48.22) < 1e-9


def test_a_risk_cap_skips_wide_trades():
    bars = breakout() + [bar(9, 40, 27913, 27965, 27905, 27960)]
    skipped = replay(bars, ReplaySettings(max_risk_per_trade=40, flatten_at=None))
    assert skipped.trades == []
    assert skipped.notes[-1][1].endswith("risks $45.00 to its stop, over the $40.00 cap")
    assert len(replay(bars, ReplaySettings(max_risk_per_trade=50, flatten_at=None)).trades) == 1


def test_no_breakout_no_trades():
    result = replay([bar(9, 30, 27900, 27910, 27890, 27900), bar(9, 35, 27900, 27915, 27885, 27905)])
    assert result.trades == []
    assert stats(result.trades)["win_rate"] is None and stats(result.trades)["profit_factor"] is None


# StopManagementTests' replays


def test_a_replayed_breakeven_stops_out_at_the_entry():
    t = replay(breakout() + [bar(9, 40, 27913, 27940, 27910, 27938), bar(9, 45, 27935, 27936, 27900, 27905)],
               stop_management=StopManagement(breakeven_after=("r", 1))).trades[0]
    assert t.exit == "moved_stop"
    assert t.exit_price == 27913  # the 27913.25 breakeven less a tick
    assert t.stop == 27890 and t.risk_per_contract == 23.25 * 2


def test_a_replayed_trail_follows_then_fills():
    t = replay(breakout() + [bar(9, 40, 27913, 27930, 27910, 27925), bar(9, 45, 27926, 27950, 27924, 27945),
                             bar(9, 50, 27944, 27946, 27935, 27938)],
               stop_management=StopManagement(trail=("ticks", 40))).trades[0]
    assert t.exit == "moved_stop" and t.exit_price == 27939.75 and t.gross == 53


def test_a_replayed_move_past_the_close_exits_at_the_next_open():
    result = replay(breakout() + [bar(9, 40, 27913, 27950, 27910, 27920), bar(9, 45, 27918, 27925, 27915, 27922)],
                    stop_management=StopManagement(trail=("ticks", 4)))
    t = result.trades[0]
    assert t.exit == "moved_stop" and t.exit_price == 27917.75
    assert any(text.startswith("The close 27920.0 is past the new stop at 27949.0") for _, text in result.notes)


def test_a_replayed_every_price_breakeven_uses_the_bars_high():
    bars = breakout() + [bar(9, 40, 27913, 27924, 27910, 27915), bar(9, 45, 27915, 27916, 27900, 27905)]
    every = replay(bars, stop_management=StopManagement(breakeven_after=("ticks", 40), timing=EVERY_PRICE)).trades[0]
    assert every.exit == "moved_stop" and every.exit_price == 27913
    at_close = replay(bars, stop_management=StopManagement(breakeven_after=("ticks", 40))).trades[0]
    assert at_close.exit == "end_of_data"


def test_a_replayed_stop_can_be_ticks_from_the_fill():
    t = replay(breakout() + [bar(9, 40, 27913, 27920, 27900, 27905)],
               stop_management=StopManagement(stop_ticks_from_fill=20)).trades[0]
    assert t.stop == 27908.25  # 5 points under the 27913.25 fill
    assert t.exit == "stop" and t.exit_price == 27908


# What the port adds


def minute_frame(rows, start, adj_offset=0.0, instrument=1):
    """1-minute bars from `start` (a New York time string), one per (o, h, l, c)."""
    index = pd.date_range(pd.Timestamp(start, tz=NY).tz_convert("UTC"), periods=len(rows), freq="1min")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=index)
    for col in ("open", "high", "low", "close"):
        df[f"adj_{col}"] = df[col] + adj_offset
    df["instrument_id"] = instrument
    return df


def test_bars_from_minutes_align_on_utc_and_skip_empty_intervals():
    df = pd.concat([minute_frame([(1, 3, 0.5, 2)] * 3, "2026-11-16 09:30"),
                    minute_frame([(2, 2, 1, 1.5)] * 2, "2026-11-16 09:41")])
    bars = Bars.from_minutes(df, 300)
    assert len(bars) == 1 + 1  # 9:30 and 9:40; nothing traded 9:35–9:40
    assert bars.start[1] == at(9, 40)
    assert (bars.open[0], bars.high[0], bars.low[0], bars.close[0]) == (1, 3, 0.5, 2)
    assert list(bars.sub_hi - bars.sub_lo) == [3, 2]
    with pytest.raises(ValueError):
        Bars.from_minutes(df, 30)


def five_minutes(o, path):
    """A 5-minute bar from 9:40 as five 1-minute bars through these (high, low, close)."""
    rows, last = [], o
    for h, l, c in path:
        rows.append((last, h, l, c))
        last = c
    return rows


def test_inside_a_bar_the_minutes_decide_stop_or_target():
    # 9:30 range 27890–27910, 9:35 closes above; long at the 9:40 open (27913.25), target 27959.75.
    head = [(27900, 27910, 27890, 27900)] + [(27900, 27901, 27899, 27900)] * 4 \
        + [(27905, 27915, 27904, 27912.5)] + [(27912.5, 27913, 27912, 27912.5)] * 4
    # The 9:40 bar reaches the target in its second minute and the stop in its fourth.
    body = five_minutes(27913, [(27920, 27910, 27915), (27962, 27914, 27950), (27950, 27900, 27905),
                                (27906, 27880, 27885), (27890, 27884, 27888)])
    df = minute_frame(head + body, "2026-11-16 09:30")
    bars = Bars.from_minutes(df, 300)
    by_minute = run(ORB(), MNQ, bars, ReplaySettings(flatten_at=None))
    assert by_minute.trades[0].exit == "target"
    assert by_minute.trades[0].exit_time == at(9, 42)
    whole_bar = run(ORB(), MNQ, bars, ReplaySettings(flatten_at=None, intrabar="bar"))
    assert whole_bar.trades[0].exit == "stop"  # Bullpen's rule on the 5-minute bar


def test_one_minute_touching_both_still_counts_as_the_stop():
    head = [(27900, 27910, 27890, 27900)] * 5 + [(27905, 27915, 27904, 27912.5)] * 5
    body = five_minutes(27913, [(27970, 27880, 27950)] + [(27950, 27950, 27950)] * 4)
    df = minute_frame(head + body, "2026-11-16 09:30")
    assert run(ORB(), MNQ, Bars.from_minutes(df, 300), ReplaySettings(flatten_at=None)).trades[0].exit == "stop"


def test_a_trade_across_a_roll_keeps_its_points():
    # Long at 27913.25 with its target 46.5 points up. At 9:45 the new contract trades 100
    # points higher (its back-adjusted prices are unchanged): the target moves with it.
    head = [(27900, 27910, 27890, 27900)] * 5 + [(27905, 27915, 27904, 27912.5)] * 5 + [(27913, 27920, 27910, 27915)] * 5
    old = minute_frame(head, "2026-11-16 09:30", adj_offset=100)
    new = minute_frame([(28015, 28020, 28012, 28018)] * 4 + [(28018, 28060, 28016, 28058)], "2026-11-16 09:45")
    bars = Bars.from_minutes(pd.concat([old, new]), 300)
    t = run(ORB(), MNQ, bars, ReplaySettings(flatten_at=None)).trades[0]
    assert t.rolls == 1
    assert t.exit == "target" and t.exit_price == 28059.75
    assert t.gross == 93  # 46.5 points, as without the roll
