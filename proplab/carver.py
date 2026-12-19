"""Fast mean reversion: Robert Carver's Strategy 26 (Advanced Futures Trading Strategies, pp.
419-438), as Bullpen runs it (HubCore/Strategies/FastMeanReversion: MeanReversionLadder.swift,
FastMeanReversion.swift), on 1-minute bars.

The ladder, worked out once a trading day from the daily closes before it:
- Fair value E is the EWMA (span 5, pandas' `adjust=True`) of the daily closes.
- sigma% is the EWMA (span 32) standard deviation of daily returns, blended 70/30 with its own
  average over the last 2,560 estimates (Carver's Part One estimate); sigma_p = the previous
  close x sigma%.
- The forecast at p is (E - p) / sigma_p x 9.3, capped at +/-20; the optimal position is forecast
  / 10 x A. So it changes by a contract every step = 10 sigma_p / (9.3 A): level k sits k steps
  under E (longs) or over it (shorts), and a side has 2A levels, rounded down.

The trading rules (Bullpen's, for a Topstep account):
- Flat: a buy limit at level 1 under E and a sell limit at level 1 over it, one contract each,
  target E. Holding C contracts: an add-on limit at level C + 1, and each contract's target is one
  level back toward E (the contract bought at level k sells at level k - 1).
- One stop for the whole position, `stop_steps` past the deepest level (Carver has none).
- Catching up: flat with the price already past level 1 when no limit was resting there (the
  hours opening past it), it enters at market for the level the price is at (Carver's rule for a
  position more than a contract from optimal). An add-on the price has already passed waits.
- The day ends for entries when a trade goes flat a step or more from E (its stop, the daily loss
  limit) or the price reaches a stop level while flat.
- Entries only in the hours (09:30-15:55 New York by default, or from 18:00 the evening before),
  flat at their end. CME early closes: no entries and flat from 25 minutes before the close.

Where the lab differs from Bullpen live, on purpose:
- Daily closes and the ladder use back-adjusted prices (Bullpen uses the traded contract's own
  closes, so a roll reads as a daily return); returns are the back-adjusted change over the
  previous real close. Fills are simulated on back-adjusted prices, which is the same as rolling a
  position with no roll gap.
- The volatility's long-run average uses all the history so far (Bullpen live: `lookbackDays`,
  365), as Carver's ten years.
- Limits fill only when a 1-minute bar trades through them (`fill="through"`, a tick past), at the
  limit or a better open; `fill="touch"` fills at the limit price itself. Stops fill on a touch,
  at the stop or a worse open, less a tick. Market orders pay a tick.
- Inside one minute: an add-on fills before the stop is checked; a bar that fills an add-on fills
  no target; a new order works from the next bar.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .backtest import NY, Bars, early_closes
from .stops import round_to_tick

FORECAST_SCALAR = 9.3
FORECAST_CAP = 20.0
MIN_CLOSES = 21
LONG_RUN = 2560
CURRENT_WEIGHT = 0.7
HOLIDAY_LEAD = 25


@dataclass(frozen=True)
class Micro:
    name: str
    tick: float
    tick_value: float

    @property
    def per_point(self) -> float:
        return self.tick_value / self.tick


MNQ = Micro("MNQ", 0.25, 0.50)
MES = Micro("MES", 0.25, 1.25)
MGC = Micro("MGC", 0.10, 1.00)


# MARK: - The numbers


def ewm_mean(values, span: int) -> float:
    """pandas' `ewm(span).mean()` of the last value (adjust=True)."""
    return float(pd.Series(values, dtype=float).ewm(span=span).mean().iloc[-1])


def carver_volatility(returns: pd.Series, span: int = 32, blended: bool = True) -> pd.Series:
    """sigma% as a daily fraction, as of each return: the EWMA standard deviation, blended 70/30
    with its average over the last 2,560 estimates once there are 10."""
    std = returns.ewm(span=span).std()
    if not blended:
        return std
    average = std.rolling(LONG_RUN, min_periods=10).mean()
    return (CURRENT_WEIGHT * std + (1 - CURRENT_WEIGHT) * average).where(average.notna(), std)


def levels_for(average_position: float) -> int:
    return int(np.floor(2 * average_position + 1e-9)) if average_position > 0 else 0


@dataclass
class Ladder:
    fair_value: float
    previous_close: float
    daily_volatility: float
    average_position: float
    stop_steps: float | None
    tick: float

    @property
    def levels(self) -> int:
        return levels_for(self.average_position)

    @property
    def price_volatility(self) -> float:
        return self.previous_close * self.daily_volatility

    @property
    def step(self) -> float:
        return 10 * self.price_volatility / (FORECAST_SCALAR * self.average_position)

    def forecast(self, price: float) -> float:
        raw = (self.fair_value - price) / self.price_volatility * FORECAST_SCALAR
        return min(FORECAST_CAP, max(-FORECAST_CAP, raw))

    def optimal_position(self, price: float) -> float:
        return self.forecast(price) / 10 * self.average_position

    def price(self, level: int, long: bool) -> float:
        return round_to_tick(self.fair_value - level * self.step if long else self.fair_value + level * self.step, self.tick)

    def stop(self, long: bool) -> float | None:
        if self.stop_steps is None:
            return None
        steps = self.levels + self.stop_steps
        return round_to_tick(self.fair_value - steps * self.step if long else self.fair_value + steps * self.step, self.tick)

    def depth(self, price: float, long: bool) -> float:
        return ((self.fair_value - price) if long else (price - self.fair_value)) / self.step


def daily_closes(minutes: pd.DataFrame, at: tuple[int, int] = (16, 0)) -> pd.DataFrame:
    """Each New York weekday's close: the last 1-minute bar ending by `at` on that date. Columns:
    `adj` (back-adjusted close) and `real` (the traded contract's), indexed by date."""
    local = minutes.index.tz_convert(NY)
    end = local + pd.Timedelta(minutes=1)
    cutoff = at[0] * 60 + at[1]
    end_minute = end.hour * 60 + end.minute
    same_day = end.normalize() == local.normalize()
    keep = same_day & (end_minute <= cutoff) & (local.dayofweek < 5)
    frame = pd.DataFrame({"adj": minutes["adj_close"].to_numpy()[keep], "real": minutes["close"].to_numpy()[keep]},
                         index=local[keep].tz_localize(None).normalize())
    return frame.groupby(level=0).last()


def ladders(closes: pd.DataFrame, average_position: float, stop_steps: float | None, tick: float,
            equilibrium_span: int = 5, volatility_span: int = 32, blended: bool = True) -> dict:
    """{trading date: Ladder} from the closes before each date (the ladder for the next weekday
    after each close, and for that close's own date + 1 day onward until the next close)."""
    adj, real = closes["adj"], closes["real"]
    fair = adj.ewm(span=equilibrium_span).mean()
    returns = adj.diff() / real.shift(1)
    vol = carver_volatility(returns.iloc[1:], volatility_span, blended).reindex(adj.index)
    out = {}
    dates = adj.index
    count = np.arange(1, len(dates) + 1)
    for i, d in enumerate(dates):
        if count[i] < MIN_CLOSES or not np.isfinite(vol.iloc[i]) or vol.iloc[i] <= 0:
            continue
        nxt = dates[i + 1] if i + 1 < len(dates) else d + pd.Timedelta(days=4)
        ladder = Ladder(float(fair.iloc[i]), float(real.iloc[i]), float(vol.iloc[i]), average_position, stop_steps, tick)
        if ladder.levels < 1 or ladder.step < tick:
            continue
        day = d + pd.Timedelta(days=1)
        while day <= nxt:
            out[day.date()] = ladder
            day += pd.Timedelta(days=1)
    return out


# MARK: - The simulation


@dataclass
class Params:
    average_position: float = 1.0
    stop_steps: float | None = 1.0
    window_start: tuple[int, int] = (9, 30)
    flatten_at: tuple[int, int] = (15, 55)
    catch_up: bool = True
    allow_longs: bool = True
    allow_shorts: bool = True
    daily_loss_limit: float | None = None
    fill: str = "through"  # or "touch"
    cost_per_side: float = 0.61
    slippage_ticks: int = 1
    daily_close: tuple[int, int] = (16, 0)


@dataclass
class Fill:
    side: int
    entry_time: int
    entry: float
    exit_time: int
    exit: float
    kind: str  # target, stop, daily_loss, flatten, end_of_data
    entered: str  # limit, add, catch_up
    gross: float
    costs: float

    @property
    def net(self) -> float:
        return self.gross - self.costs


@dataclass
class Result:
    fills: list[Fill]
    days: pd.Series  # net P&L by trading day (every day with a ladder in the hours)
    notes: list[tuple[int, str]] = field(default_factory=list)


def session_minute(hour: int, minute: int) -> int:
    return (hour * 60 + minute - 18 * 60) % 1440


def _bar_frame(minutes: pd.DataFrame) -> pd.DataFrame:
    local = minutes.index.tz_convert(NY)
    trading = (local + pd.Timedelta(hours=6)).tz_localize(None).normalize()
    return pd.DataFrame({
        "t": minutes.index.as_unit("ns").asi8 // 10**9,
        "o": minutes["adj_open"].to_numpy(float), "h": minutes["adj_high"].to_numpy(float),
        "l": minutes["adj_low"].to_numpy(float), "c": minutes["adj_close"].to_numpy(float),
        "sm": ((local.hour * 60 + local.minute - 18 * 60) % 1440).to_numpy(),
        "day": trading.date, "local_day": local.tz_localize(None).normalize().date, "minute": (local.hour * 60 + local.minute).to_numpy(),
    })


def run(minutes: pd.DataFrame, micro: Micro, params: Params | None = None, ladders_by_day: dict | None = None) -> Result:
    p = params or Params()
    tick = micro.tick
    pp = micro.per_point
    slip = p.slippage_ticks * tick
    through = p.fill == "through"
    if ladders_by_day is None:
        ladders_by_day = ladders(daily_closes(minutes, p.daily_close), p.average_position, p.stop_steps, tick)
    bars = _bar_frame(minutes)
    start_sm = session_minute(*p.window_start)
    flat_sm = session_minute(*p.flatten_at)
    closes_early = early_closes(Bars.from_minutes(minutes, 300))

    t_all, o_all, h_all, l_all = (bars[k].to_numpy() for k in ("t", "o", "h", "l"))
    sm_all, minute_all = bars["sm"].to_numpy(), bars["minute"].to_numpy()
    local_day_all = bars["local_day"].to_numpy()
    in_hours = (sm_all >= start_sm) & (sm_all < flat_sm)
    day_all = bars["day"].to_numpy()

    fills: list[Fill] = []
    day_pnl: dict = {}
    n = len(bars)
    # Group the in-hours bars by trading day.
    idx = np.flatnonzero(in_hours)
    if not len(idx):
        return Result([], pd.Series(dtype=float))
    days = day_all[idx]
    breaks = np.flatnonzero(np.r_[True, days[1:] != days[:-1]])
    ends = np.r_[breaks[1:], len(idx)]

    for b0, b1 in zip(breaks, ends):
        day = days[b0]
        ladder = ladders_by_day.get(day)
        if ladder is None or pd.Timestamp(day).dayofweek >= 5:
            continue
        rows = idx[b0:b1]
        early = closes_early.get(day)
        if early is not None:
            cutoff = early - HOLIDAY_LEAD
            rows = rows[~((local_day_all[rows] == day) & (minute_all[rows] >= cutoff))]
            if not len(rows):
                continue
        levels = ladder.levels
        buy = [ladder.price(k, True) for k in range(levels + 1)]
        sell = [ladder.price(k, False) for k in range(levels + 1)]
        stop_long, stop_short = ladder.stop(True), ladder.stop(False)

        side = 0
        stack: list[tuple[float, int, str]] = []  # (entry, time, how), the last is the next to take profit
        done = False
        armed_long = armed_short = False
        armed_add = False
        realized = 0.0

        def close_all(price, when, kind):
            nonlocal side, stack, realized
            for entry, t_in, how in stack:
                gross = (price - entry) * side * pp
                fills.append(Fill(side, t_in, entry, when, price, kind, how, gross, 2 * p.cost_per_side))
                realized += gross - 2 * p.cost_per_side
            stack = []
            side = 0

        for j in rows:
            o, h, l, t = o_all[j], h_all[j], l_all[j], int(t_all[j])
            if side == 0:
                if done:
                    continue
                filled = False
                for long in (True, False):
                    if filled or not (p.allow_longs if long else p.allow_shorts):
                        continue
                    level1 = buy[1] if long else sell[1]
                    near = o > level1 if long else o < level1
                    armed = armed_long if long else armed_short
                    if armed:
                        hit = (l < level1 if through else l <= level1) if long else (h > level1 if through else h >= level1)
                        if hit:
                            price = min(level1, o) if long else max(level1, o)
                            side = 1 if long else -1
                            stack = [(price, t, "limit")]
                            filled = True
                    elif near:
                        if long:
                            armed_long = True
                        else:
                            armed_short = True
                        hit = (l < level1 if through else l <= level1) if long else (h > level1 if through else h >= level1)
                        if hit:  # resting from this bar's open
                            side = 1 if long else -1
                            stack = [(level1, t, "limit")]
                            filled = True
                    elif p.catch_up:
                        stop = stop_long if long else stop_short
                        if stop is not None and (o <= stop if long else o >= stop):
                            continue
                        depth = ladder.depth(o, long)
                        size = min(levels, max(1, int(np.floor(depth + 0.5))))
                        price = round_to_tick(o + slip if long else o - slip, tick)
                        side = 1 if long else -1
                        stack = [(price, t, "catch_up")] * size
                        filled = True
                if not filled:
                    # Reaching a stop level while flat ends the day.
                    if (stop_long is not None and l <= stop_long) or (stop_short is not None and h >= stop_short):
                        done = True
                    continue
                armed_long = armed_short = False
                armed_add = False
                long = side > 0
                stop = stop_long if long else stop_short
                if stop is not None and (l <= stop if long else h >= stop):
                    close_all(round_to_tick(min(stop, o) - slip if long else max(stop, o) + slip, tick), t + 60, "stop")
                    done = True
                continue

            # In a trade of C contracts.
            long = side > 0
            count = len(stack)
            stop = stop_long if long else stop_short
            added = False
            if count < levels:
                add_level = buy[count + 1] if long else sell[count + 1]
                if not armed_add and (o > add_level if long else o < add_level):
                    armed_add = True
                if armed_add:
                    hit = (l < add_level if through else l <= add_level) if long else (h > add_level if through else h >= add_level)
                    if hit:
                        stack.append((min(add_level, o) if long else max(add_level, o), t, "add"))
                        armed_add = False
                        added = True
            if stop is not None and (l <= stop if long else h >= stop):
                close_all(round_to_tick(min(stop, o) - slip if long else max(stop, o) + slip, tick), t + 60, "stop")
                done = True
                continue
            if p.daily_loss_limit is not None:
                worst = l if long else h
                open_loss = sum((worst - e) * side * pp - 2 * p.cost_per_side for e, _, _ in stack)
                if realized + open_loss <= -p.daily_loss_limit:
                    # The price where the day reaches the limit, or the open if it gapped there.
                    per_point = pp * len(stack)
                    level = (-p.daily_loss_limit - realized + sum(2 * p.cost_per_side - (-e * side * pp) for e, _, _ in stack) * 0)
                    target_pnl = -p.daily_loss_limit - realized + 2 * p.cost_per_side * len(stack)
                    basis = sum(e for e, _, _ in stack)
                    price = (target_pnl / pp + side * basis) / (side * len(stack))
                    price = min(price, o) if long else max(price, o)
                    close_all(round_to_tick(price - slip if long else price + slip, tick), t + 60, "daily_loss")
                    done = True
                    continue
            if added:
                continue
            best = h if long else l
            while stack:
                k = len(stack)
                target = buy[k - 1] if long else sell[k - 1]
                hit = (best > target if through else best >= target) if long else (best < target if through else best <= target)
                if not hit:
                    break
                price = max(target, o) if long else min(target, o)
                entry, t_in, how = stack.pop()
                gross = (price - entry) * side * pp
                fills.append(Fill(side, t_in, entry, t + 60, price, "target", how, gross, 2 * p.cost_per_side))
                realized += gross - 2 * p.cost_per_side
                armed_add = False
            if not stack:
                side = 0
                armed_long = armed_short = False  # re-armed from the next bar's open

        if stack:
            last = rows[-1]
            j = last + 1 if last + 1 < n else last
            price = o_all[j] if last + 1 < n else float(bars["c"].iloc[last])
            price = round_to_tick(price - slip if side > 0 else price + slip, tick)
            close_all(price, int(t_all[j]), "flatten")
        day_pnl[day] = realized

    days_series = pd.Series(day_pnl, dtype=float)
    days_series.index = pd.to_datetime(days_series.index)
    return Result(fills, days_series.sort_index())


def summary(result: Result, split_year: int = 2025) -> dict:
    """In-sample (trading days before `split_year`) and holdout figures."""
    out = {}
    days = result.days
    fills = pd.DataFrame([f.__dict__ | {"net": f.net} for f in result.fills])
    if not fills.empty:
        fills["day"] = pd.to_datetime(fills["exit_time"], unit="s", utc=True).dt.tz_convert(NY).dt.year
    for label, mask_days, mask_fills in (
        ("in", days.index.year < split_year, None if fills.empty else fills["day"] < split_year),
        ("out", days.index.year >= split_year, None if fills.empty else fills["day"] >= split_year),
    ):
        d = days[mask_days]
        f = fills[mask_fills] if not fills.empty else fills
        traded = d[d != 0]
        wins = f["net"][f["net"] > 0].sum() if len(f) else 0.0
        losses = -f["net"][f["net"] <= 0].sum() if len(f) else 0.0
        equity = d.cumsum()
        out |= {
            f"{label}_net": round(float(d.sum()), 2),
            f"{label}_contracts": int(len(f)),
            f"{label}_days_traded": int(len(traded)),
            f"{label}_pf": round(float(wins / losses), 3) if losses > 0 else None,
            f"{label}_sharpe": round(float(d.mean() / d.std() * np.sqrt(252)), 2) if len(d) > 1 and d.std() > 0 else None,
            f"{label}_max_dd": round(float((equity.cummax().clip(lower=0) - equity).max()), 2) if len(d) else 0.0,
            f"{label}_worst_day": round(float(d.min()), 2) if len(d) else 0.0,
            f"{label}_best_day": round(float(d.max()), 2) if len(d) else 0.0,
        }
    return out


# MARK: - Carver's own rules (reference)


def run_carver(minutes: pd.DataFrame, micro: Micro, average_position: float = 1.0, fill: str = "through",
               cost_per_side: float = 0.61, slippage_ticks: int = 1, daily_close=(16, 0),
               ladders_by_day: dict | None = None) -> Result:
    """Carver's rules as the book gives them, for reference: held day and night, no stop, no
    daily flatten. The position N follows the ladder: a buy limit rests at the price where N + 1
    is optimal and a sell limit where N - 1 is (none past the forecast cap, +/-2A), one contract
    each; at each bar's open, if the rounded optimal position is more than a contract from N, a
    market order trades to it (a new day's ladder, a gap). Each trading day (from 18:00 New York)
    gets its own ladder. P&L is marked to each 1-minute close; `days` holds it by trading day."""
    tick = micro.tick
    pp = micro.per_point
    slip = slippage_ticks * tick
    through = fill == "through"
    if ladders_by_day is None:
        ladders_by_day = ladders(daily_closes(minutes, daily_close), average_position, None, tick)
    bars = _bar_frame(minutes)
    t_all, o_all, h_all, l_all, c_all = (bars[k].to_numpy() for k in ("t", "o", "h", "l", "c"))
    day_all = bars["day"].to_numpy()
    n = len(bars)
    cash = 0.0
    pos = 0
    fills: list[Fill] = []
    day_pnl: dict = {}
    current_day = None
    ladder = None
    cap = 0
    equity_at_day_start = 0.0
    last_equity = 0.0

    def price_for(position: int) -> float:
        return round_to_tick(ladder.fair_value - position * ladder.step, tick)

    def trade(q: int, price: float, t: int, how: str):
        nonlocal cash, pos
        cash -= q * price * pp + abs(q) * cost_per_side
        pos += q
        fills.append(Fill(1 if q > 0 else -1, t, price, t, price, how, how, 0.0, abs(q) * cost_per_side))

    for j in range(n):
        day = day_all[j]
        if day != current_day:
            if current_day is not None:
                day_pnl[current_day] = last_equity - equity_at_day_start
            equity_at_day_start = last_equity
            current_day = day
            ladder = ladders_by_day.get(day)
            cap = ladder.levels if ladder is not None else 0
        o, h, l, c, t = o_all[j], h_all[j], l_all[j], c_all[j], int(t_all[j])
        if ladder is None:
            last_equity = cash + pos * c * pp
            continue
        optimal = int(np.floor(ladder.optimal_position(o) + 0.5))
        optimal = max(-cap, min(cap, optimal))
        if abs(optimal - pos) > 1:
            q = optimal - pos
            trade(q, round_to_tick(o + slip if q > 0 else o - slip, tick), t, "market")
        # The two limits around the position, each for one contract; one fills per bar.
        buy_price = price_for(pos + 1) if pos + 1 <= cap else None
        sell_price = price_for(pos - 1) if pos - 1 >= -cap else None
        hit_buy = buy_price is not None and (l < buy_price if through else l <= buy_price)
        hit_sell = sell_price is not None and (h > sell_price if through else h >= sell_price)
        if hit_buy and hit_sell:  # the one nearer the open went first
            if abs(o - buy_price) <= abs(sell_price - o):
                hit_sell = False
            else:
                hit_buy = False
        if hit_buy:
            trade(1, min(buy_price, o), t, "limit")
        elif hit_sell:
            trade(-1, max(sell_price, o), t, "limit")
        last_equity = cash + pos * c * pp
    if current_day is not None:
        day_pnl[current_day] = last_equity - equity_at_day_start
    days = pd.Series(day_pnl, dtype=float)
    days.index = pd.to_datetime(days.index)
    return Result(fills, days.sort_index())
