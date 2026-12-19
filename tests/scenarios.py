"""BGT Terminal's Quantower Blitz scenarios (Bullpen's BlitzTests), as minute bars for the
backtest: one print a second on the path's price, on the MES tick; history 05:00–07:30 New York
warms Blitz up and the replay runs 07:30–10:00."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from proplab.backtest import MES, Bars, ReplaySettings, run
from proplab.blitz import Blitz, BlitzParams

from helpers import at

DAY_START = at(0, 0)


def flat(until, price):
    return ("flat", at(*until), price)


def line(until, start, end):
    return ("line", at(*until), start, end)


def wave(until, center, amplitude, period):
    return ("wave", at(*until), center, amplitude, period)


def price(path, t):
    begin = at(5, 0)
    for seg in path:
        if t < seg[1]:
            if seg[0] == "flat":
                raw = seg[2]
            elif seg[0] == "line":
                raw = seg[2] + (seg[3] - seg[2]) * ((t - begin) / (seg[1] - begin))
            else:
                raw = seg[2] + seg[3] * math.sin(2 * math.pi * (t - DAY_START) / seg[4])
            ticks = raw / MES.tick_size
            return math.copysign(math.floor(abs(ticks) + 0.5), ticks) * MES.tick_size
        begin = seg[1]
    return price(path, begin - 1)


FLIP_PATH = [
    wave((8, 0), 5000, 1, 120),
    line((8, 40), 5000, 5032),
    line((9, 20), 5032, 4984),
    flat((9, 40), 4984),
    line((10, 0), 4984, 4964),
]

RALLY = [wave((8, 0), 5000, 1, 120), line((8, 50), 5000, 5040), wave((10, 0), 5040, 1, 120)]


def minute_bars(path):
    rows, index = [], []
    for t in range(at(5, 0), at(10, 0), 60):
        prices = [price(path, t + s) for s in range(60)]
        rows.append((prices[0], max(prices), min(prices), prices[-1]))
        index.append(pd.Timestamp(t, unit="s", tz="UTC"))
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=pd.DatetimeIndex(index))
    df["adj_close"] = df["close"]
    return df


def play(path, settings=None, **changes):
    params = BlitzParams(**changes)
    strategy = Blitz(params, MES.tick_size)
    bars = Bars.from_minutes(minute_bars(path), params.bar_seconds)
    cfg = settings or ReplaySettings(flatten_at=None, warm_up_until=at(7, 30))
    return strategy, run(strategy, MES, bars, cfg)
