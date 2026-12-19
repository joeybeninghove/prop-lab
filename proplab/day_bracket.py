"""A zero-edge day: at the 09:30 New York open, enter long or short at market (the side from a
coin flip), with a protective stop and a profit target in dollars, flat at 15:50. Played on the
real 1-minute path of each day, so the fat tails, trends and quiet days are the market's own.

Size: enough micros that the stop sits about `stop_atr` of the day's expected range away (the
average 09:30-16:00 range of the 20 days before), within the account's limit. The stop and the
target are then the dollars over that size, in whole ticks. Fills: the entry a tick past the open,
the stop a tick past its price, the target at its price, the 15:50 exit a tick past the 15:49 close;
$0.61 a side per contract. A minute touching both counts as the stop.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

NY = "America/New_York"


class DayBook:
    def __init__(self, minutes: pd.DataFrame, tick: float = 0.25, tick_value: float = 0.5, cost_per_side: float = 0.61,
                 start: str = "09:30", end: str = "15:50", range_days: int = 20):
        local = minutes.index.tz_convert(NY)
        hm = local.hour * 60 + local.minute
        s_h, s_m = map(int, start.split(":"))
        e_h, e_m = map(int, end.split(":"))
        rth = minutes[(hm >= s_h * 60 + s_m) & (hm < e_h * 60 + e_m)]
        rl = rth.index.tz_convert(NY)
        self.tick, self.point_value = tick, tick_value / tick
        self.cost = 2 * cost_per_side
        dates, hi_cm, lo_cm, close_rel, ranges = [], [], [], [], []
        first_minute = s_h * 60 + s_m
        for day, g in rth.groupby(rl.date):
            g_local = g.index.tz_convert(NY)
            if g_local[0].hour * 60 + g_local[0].minute != first_minute or len(g) < 120:
                continue  # no bar at the open, or a stub day
            o = float(g["open"].iloc[0])
            hi_cm.append(np.maximum.accumulate(g["high"].to_numpy(float)) - o)
            lo_cm.append(o - np.minimum.accumulate(g["low"].to_numpy(float)))
            close_rel.append(float(g["close"].iloc[-1]) - o)
            ranges.append(float(g["high"].max() - g["low"].min()))
            dates.append(np.datetime64(day))
        self.dates = np.array(dates)
        self.hi_cm, self.lo_cm, self.close_rel = hi_cm, lo_cm, np.array(close_rel)
        r = pd.Series(ranges)
        self.expected_range = r.shift(1).rolling(range_days, min_periods=range_days).mean().to_numpy()
        self.first = int(np.argmax(~np.isnan(self.expected_range)))

    def __len__(self):
        return len(self.dates)

    def size(self, i: int, risk: float, max_micros: int, stop_atr: float) -> int:
        wanted = risk / (stop_atr * self.expected_range[i] * self.point_value)
        return int(min(max_micros, max(1, round(wanted))))

    def pnl(self, i: int, side: int, risk: float, target: float, max_micros: int, stop_atr: float = 0.5) -> float:
        """The day's net P&L for a `side` (+1 long, -1 short) bracket risking at most `risk`."""
        t = self.tick
        n = self.size(i, risk, max_micros, stop_atr)
        while True:
            # The stop's distance so the loss (a tick of entry slippage, a tick on the stop, costs) fits the risk.
            stop = math.floor(((risk / n - self.cost) / self.point_value - t) / t + 1e-9) * t
            if stop >= t or n == 1:
                break
            n -= 1
        stop = max(stop, t)
        goal = max(t, math.ceil((target / n + self.cost) / self.point_value / t - 1e-9) * t)  # the target clears costs
        up, down = (self.hi_cm[i], self.lo_cm[i]) if side > 0 else (self.lo_cm[i], self.hi_cm[i])
        # Entry a tick past the open: the target needs goal + 1 tick from the open, the stop stop - 1 tick.
        k_target = int(np.searchsorted(up, goal + t - 1e-9))
        k_stop = int(np.searchsorted(down, stop - t - 1e-9))
        m = len(up)
        if k_stop < m and k_stop <= k_target:
            points = -(stop + t)
        elif k_target < m:
            points = goal
        else:
            points = side * self.close_rel[i] - 2 * t
        return points * self.point_value * n - self.cost * n
