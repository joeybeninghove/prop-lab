"""Statistics for Joey's TCT - Range Break indicator (06:00-10:00 New York range, box to 16:00) on
NQ, ES and GC, 2016 to the end of the data; 2025 onward is the holdout. Writes
results/range_break_stats.md and results/range_break_days_<ROOT>.csv.

Per day: which side breaks first after 10:00 (or both on one bar, or neither), whether the other
side breaks too, how far the broken side runs (in range heights, the indicator's extensions),
whether price comes back to the midpoint, where it is at 16:00; split by weekday, range width
(height / daily ATR 14, thirds), the time of the first break, where 10:00 sits in the range, and
the prior day's Weekly Profile type (width: days with a break only). Then the indicator's Edge Test (first-break trade, 2 stops x
4 targets) in R after 4 ticks, and in dollars per micro with this lab's fills.

    python scripts/range_break_stats.py [data/] [results/]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from proplab import data, day_types, range_break  # noqa: E402

NY = "America/New_York"
MARKETS = {"NQ": ("MNQ", 0.25, 0.5), "ES": ("MES", 0.25, 1.25), "GC": ("MGC", 0.1, 1.0)}
START, END, BOX = 6 * 60, 10 * 60, 16 * 60
HOLDOUT = 2025


def day_records(minutes: pd.DataFrame) -> pd.DataFrame:
    local = minutes.index.tz_convert(NY)
    hm = np.asarray(local.hour * 60 + local.minute)
    date = np.asarray(local.normalize().tz_localize(None).values.astype("datetime64[D]"))
    o, h, l, c = (minutes[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    idx = np.flatnonzero((hm >= START) & (hm < BOX))
    cut = np.flatnonzero(np.r_[True, date[idx][1:] != date[idx][:-1], True])
    rows = []
    for a, b in zip(cut[:-1], cut[1:]):
        k = idx[a:b]
        if hm[k[0]] != START or pd.Timestamp(date[k[0]]).dayofweek >= 5:
            continue
        rng, after = k[hm[k] < END], k[hm[k] >= END]
        if len(rng) < (END - START) // 2 or len(after) < 60:
            continue
        hi, lo = h[rng].max(), l[rng].min()
        height = hi - lo
        mid = (hi + lo) / 2
        up = np.flatnonzero(h[after] > hi)
        dn = np.flatnonzero(l[after] < lo)
        fu = up[0] if len(up) else None
        fd = dn[0] if len(dn) else None
        if fu is None and fd is None:
            first, kf = "neither", None
        elif fd is None or (fu is not None and fu < fd):
            first, kf = "high", fu
        elif fu is None or fd < fu:
            first, kf = "low", fd
        else:
            first, kf = "both_bar", fu
        rec = {"day": date[k[0]], "hi": hi, "lo": lo, "height": height, "c10": c[rng[-1]], "c16": c[after[-1]],
               "first": first, "both": fu is not None and fd is not None,
               "break_minute": None if kf is None else int(hm[after[kf]])}
        if first in ("high", "low"):
            s = 1 if first == "high" else -1
            path_h, path_l = h[after[kf:]], l[after[kf:]]
            run = (path_h.max() - hi) if s > 0 else (lo - path_l.min())
            rec["ext"] = run / height
            rec["mid_back"] = bool((path_l <= mid).any()) if s > 0 else bool((path_h >= mid).any())
            rec["held"] = bool(c[after[-1]] > hi) if s > 0 else bool(c[after[-1]] < lo)
            rec["move16"] = s * (c[after[-1]] - (hi if s > 0 else lo)) / height
        rows.append(rec)
    df = pd.DataFrame(rows)
    df["dow"] = pd.DatetimeIndex(df.day).day_name().str[:3]
    df["year"] = pd.DatetimeIndex(df.day).year
    df["pos10"] = np.where(df.height > 0, (df.c10 - df.lo) / df.height, np.nan)
    return df


def pct(x):
    return f"{100 * x:.0f}%"


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(v) for v in r) + " |" for r in rows]
    return "\n".join(out)


def breaks_table(d, by, order=None):
    rows = []
    groups = d.groupby(by, observed=True)
    keys = order if order is not None else list(groups.groups)
    for key in keys:
        if key not in groups.groups:
            continue
        g = groups.get_group(key)
        one = g[g["first"].isin(["high", "low"])]
        rows.append([key, len(g), pct((g["first"] == "high").mean()), pct((g["first"] == "low").mean()),
                     pct((g["first"] == "neither").mean()), pct(g.both.mean()),
                     pct(one.held.mean()) if len(one) else "-", pct((one.ext >= 1).mean()) if len(one) else "-",
                     pct(one.mid_back.mean()) if len(one) else "-"])
    return table([by, "days", "high first", "low first", "neither", "both sides by 16:00", "first break holds at 16:00",
                  "reaches 1.0x", "back to 50%"], rows)


def main(data_dir="data", out_dir="results"):
    out = Path(out_dir)
    lines = ["# TCT - Range Break: 06:00-10:00 range, box to 16:00 (NQ, ES, GC; 2016-2026)", "",
             "`python scripts/range_break_stats.py`. Range = every 1-minute bar opening 06:00-09:59 New York; breaks are",
             "counted from 10:00 to 16:00. Real prices (the window is inside one contract). Holdout: 2025 onward.",
             'Width = range height / daily ATR 14, in thirds; it covers days with a break only (so "neither" shows 0% there).',
             ""]
    for root, (micro, tick, value) in MARKETS.items():
        minutes = data.load(root, data_dir)
        d = day_records(minutes)
        types = day_types.day_table(minutes)
        prior = types["type"].shift(1)  # the trading day before: d.day's own started at 18:00 the evening before
        prior.index = pd.DatetimeIndex(prior.index)
        d["prior_type"] = pd.DatetimeIndex(d.day).map(prior.to_dict())
        t = range_break.trades(minutes, tick, value, stop="opposite", target=None)
        w = t.set_index(pd.DatetimeIndex(t.day)).width_atr
        d["width_atr"] = pd.DatetimeIndex(d.day).map(w.to_dict()).astype(float)
        d["width"] = pd.qcut(d.width_atr, 3, labels=["narrow", "mid", "wide"])
        d["when"] = pd.cut(d.break_minute, [599, 629, 719, 959], labels=["10:00-10:29", "10:30-11:59", "12:00-15:59"])
        d["at10"] = pd.cut(d.pos10, [-0.01, 1 / 3, 2 / 3, 1.01], labels=["lower third", "middle", "upper third"])
        d.to_csv(out / f"range_break_days_{root}.csv", index=False)
        one = d[d["first"].isin(["high", "low"])]
        lines += [f"## {root} ({micro}): {len(d)} days", ""]
        lines += ["### Breaks", "", breaks_table(d, "year", sorted(d.year.unique())), ""]
        lines += [breaks_table(d, "dow", ["Mon", "Tue", "Wed", "Thu", "Fri"]), ""]
        lines += [breaks_table(d, "width", ["narrow", "mid", "wide"]), ""]
        lines += [breaks_table(d, "at10", ["lower third", "middle", "upper third"]), ""]
        lines += [breaks_table(d, "when", ["10:00-10:29", "10:30-11:59", "12:00-15:59"]), ""]
        lines += [breaks_table(d.dropna(subset=["prior_type"]), "prior_type", list(day_types.TYPES)), ""]
        ext_rows = []
        for side in ("high", "low"):
            g = one[one["first"] == side]
            ext_rows.append([side, len(g)] + [pct((g.ext >= x).mean()) for x in (0.5, 1.0, 1.272, 1.5, 1.618, 2.0)]
                            + [f"{g.move16.median():+.2f}x"])
        lines += ["### Extensions reached after the first break (any time before 16:00, stop ignored)", "",
                  table(["first break", "days", "0.5x", "1.0x", "1.272x", "1.5x", "1.618x", "2.0x", "median at 16:00"], ext_rows), ""]
        edge = []
        for stop in ("opposite", "mid"):
            for target in (0.5, 1.0, 1.5, 2.0, None):
                tr = range_break.trades(minutes, tick, value, stop=stop, target=target)
                yr = pd.DatetimeIndex(tr.day).year
                hit = tr[tr.kind.isin(["target", "stop", "ambiguous"])]
                win = (hit.kind == "target").mean() if len(hit) else np.nan
                sd = 1.0 if stop == "opposite" else 0.5
                rw = sd / (target + sd) if target else np.nan
                rr = tr.r
                tstat = rr.mean() / rr.std() * np.sqrt(len(rr))
                by = tr.net.groupby(yr).sum()
                edge.append([stop, "box end" if target is None else f"{target}x", len(tr), pct(win) if target else "-",
                             pct(rw) if target else "-", f"{rr.mean():+.3f}", f"{tstat:+.1f}",
                             f"{rr[yr < HOLDOUT].mean():+.3f} / {rr[yr >= HOLDOUT].mean():+.3f}",
                             f"${tr.net[yr < HOLDOUT].sum():,.0f} / ${tr.net[yr >= HOLDOUT].sum():,.0f}",
                             f"{(by > 0).sum()}/{len(by)}"])
        lines += ["### Edge Test: first-break trade (the indicator's model)", "",
                  "Entry at the broken boundary, one trade a day, a bar breaking both sides or touching the stop on the entry",
                  "bar is a loss. Avg R after 4 ticks; $ per micro with a tick of slippage on entries and stops and $1.22 a",
                  "round trip.", "",
                  table(["stop", "target", "trades", "win %", "random walk %", "avg R", "t", "avg R 2016-24 / 2025+",
                         f"{micro} $ 2016-24 / 2025+", "green years"], edge), ""]
        print(root, "done", flush=True)
    (out / "range_break_stats.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main(*sys.argv[1:])
