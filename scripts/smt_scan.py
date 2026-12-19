"""SMT divergence between NQ and ES: one market trades past a reference high (or low) and the other
doesn't within `lag` minutes. Compared with sweeps where both do (no divergence), to see whether the
divergence carries information. 2016 to the end of the data; 2025 onward is the holdout.

References and the window their first sweep is looked for in (New York):
- prior day: the prior 09:30-16:00 high/low, swept 09:30-15:00
- overnight: 18:00-09:30 high/low, swept 09:30-12:00
- London: 02:00-05:00 high/low, swept 08:00-12:00
- previous hour: the last full hour's high/low, swept in the next hour 10:00-15:00 (one event an hour)

For each event: the first market to sweep, the side (high = bearish if divergent), whether the
other swept by `lag` minutes, then from that decision minute the fade of NQ (short after a high
sweep, long after a low one) to 16:00 and over the next 60 minutes, in points and per MNQ, and how
often NQ is back inside the reference range by 16:00. Back-adjusted prices.

    python scripts/smt_scan.py [data/] [results/]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from proplab import data  # noqa: E402

NY = "America/New_York"
LAGS = (5, 15, 30)
REFS = {  # name: (ref start, ref end, window start, window end), minutes of the New York day
    "prior day": None,
    "overnight": (18 * 60, 9 * 60 + 30, 9 * 60 + 30, 12 * 60),
    "London": (2 * 60, 5 * 60, 8 * 60, 12 * 60),
}


def joined(data_dir):
    nq = data.load("NQ", data_dir)[["adj_open", "adj_high", "adj_low", "adj_close"]]
    es = data.load("ES", data_dir)[["adj_open", "adj_high", "adj_low", "adj_close"]]
    j = nq.join(es, how="inner", lsuffix="_nq", rsuffix="_es")
    local = j.index.tz_convert(NY)
    j["hm"] = local.hour * 60 + local.minute
    j["date"] = local.normalize().tz_localize(None)
    j["td"] = (local + pd.Timedelta(hours=7)).normalize().tz_localize(None)
    return j


def events_for_window(day: pd.DataFrame, ref: dict, w0: int, w1: int, lag: int, tag: str):
    """First sweep of each side in the window, per the reference levels in `ref`."""
    out = []
    win = day[(day.hm >= w0) & (day.hm < w1)]
    rest = day[(day.hm >= w0) & (day.hm < 16 * 60)]
    if len(win) < 10 or len(rest) < 30:
        return out
    close16 = rest.adj_close_nq.iloc[-1]
    for side in (1, -1):  # 1: high sweep, -1: low sweep
        col = "adj_high" if side > 0 else "adj_low"
        lv_nq, lv_es = ref[f"{'hi' if side > 0 else 'lo'}_nq"], ref[f"{'hi' if side > 0 else 'lo'}_es"]
        s_nq = (win[f"{col}_nq"] > lv_nq) if side > 0 else (win[f"{col}_nq"] < lv_nq)
        s_es = (win[f"{col}_es"] > lv_es) if side > 0 else (win[f"{col}_es"] < lv_es)
        any_ = s_nq | s_es
        if not any_.any():
            continue
        t1 = any_.idxmax()
        first = "both" if (s_nq[t1] and s_es[t1]) else ("NQ" if s_nq[t1] else "ES")
        k1 = rest.index.get_loc(t1)
        upto = rest.iloc[k1:k1 + lag]
        other_col = f"{col}_es" if first == "NQ" else f"{col}_nq"
        other_lv = lv_es if first == "NQ" else lv_nq
        if first == "both":
            div = False
        else:
            o = upto[other_col]
            div = not bool(((o > other_lv) if side > 0 else (o < other_lv)).any())
        kd = k1 + lag
        if kd >= len(rest):
            continue
        px = rest.adj_open_nq.iloc[kd]  # decision: the open of the minute after the lag
        later = rest.iloc[kd:kd + 60]
        out.append({"ref": tag, "date": day.date.iloc[0], "side": "high" if side > 0 else "low", "first": first,
                    "smt": div, "lag": lag, "hm": int(rest.hm.iloc[k1]),
                    "fade16": -side * (close16 - px), "fade60": -side * (later.adj_close_nq.iloc[-1] - px),
                    "mae": side * ((later.adj_high_nq.max() if side > 0 else later.adj_low_nq.min()) - px),
                    "back_inside": bool((close16 < lv_nq) if side > 0 else (close16 > lv_nq)),
                    "range": ref["hi_nq"] - ref["lo_nq"]})
    return out


def main(data_dir="data", out_dir="results"):
    j = joined(str(Path(data_dir).resolve()))
    rows = []
    rth = j[(j.hm >= 570) & (j.hm < 960)]
    prior = rth.groupby("date").agg(hi_nq=("adj_high_nq", "max"), lo_nq=("adj_low_nq", "min"),
                                     hi_es=("adj_high_es", "max"), lo_es=("adj_low_es", "min")).shift(1)
    for date, day in rth.groupby("date"):
        for lag in LAGS:
            if date in prior.index and prior.loc[date].notna().all():
                rows += events_for_window(day, prior.loc[date], 570, 900, lag, "prior day")
    # overnight and London
    for name in ("overnight", "London"):
        r0, r1, w0, w1 = REFS[name]
        if name == "overnight":
            m = (j.hm >= r0) | (j.hm < r1)
            key = j.td
        else:
            m = (j.hm >= r0) & (j.hm < r1)
            key = j.date
        ref = j[m].groupby(key[m]).agg(hi_nq=("adj_high_nq", "max"), lo_nq=("adj_low_nq", "min"),
                                         hi_es=("adj_high_es", "max"), lo_es=("adj_low_es", "min"))
        for date, day in j[(j.hm >= w0) & (j.hm < 960)].groupby("date"):
            if date in ref.index:
                for lag in LAGS:
                    rows += events_for_window(day, ref.loc[date], w0, w1, lag, name)
    # previous hour
    hourly = j[(j.hm >= 540) & (j.hm < 960)].copy()
    hourly["hour"] = hourly.hm // 60
    for date, day in hourly.groupby("date"):
        hh = day.groupby("hour").agg(hi_nq=("adj_high_nq", "max"), lo_nq=("adj_low_nq", "min"),
                                     hi_es=("adj_high_es", "max"), lo_es=("adj_low_es", "min"))
        for hr in range(10, 15):
            if hr - 1 in hh.index:
                for lag in (5, 15):
                    rows += events_for_window(day, hh.loc[hr - 1], hr * 60, hr * 60 + 60, lag, "previous hour")
    df = pd.DataFrame(rows)
    df["year"] = pd.DatetimeIndex(df.date).year
    df.to_csv(Path(out_dir) / "smt_events.csv", index=False)
    pd.set_option("display.width", 250)
    pv, cost = 2.0, 1.22 + 0.5  # MNQ $ per point; a round trip and a tick
    g = df.groupby(["ref", "lag", "smt"])
    s = pd.DataFrame({
        "events": g.size(),
        "fade16_$": g.fade16.mean() * pv - cost,
        "t16": g.fade16.apply(lambda x: x.mean() / x.std() * np.sqrt(len(x))),
        "win16": g.fade16.apply(lambda x: (x > 0).mean()),
        "in_$": g.apply(lambda x: x.fade16[x.year < 2025].mean() * pv - cost),
        "out_$": g.apply(lambda x: x.fade16[x.year >= 2025].mean() * pv - cost),
        "fade60_$": g.fade60.mean() * pv - cost,
        "back_inside": g.back_inside.mean(),
    }).round(3)
    print(s.to_string())
    s.to_csv(Path(out_dir) / "smt_summary.csv")


if __name__ == "__main__":
    main(*sys.argv[1:])
