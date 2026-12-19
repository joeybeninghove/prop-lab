"""SMT divergence on NQ vs ES as a strategy (`proplab.smt`) on 1 MNQ: reference x who led x lag x
stop x target = 360 runs. 2016-2024 in-sample, 2025 onward holdout.

    python scripts/smt_sweep.py [data/] [results/]
"""
from __future__ import annotations

import itertools
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from proplab import data, smt  # noqa: E402

REFS = ("prior", "overnight")
MODES = ("es_led", "nq_led", "both")
LAGS = (5, 15, 30)
STOPS = ("level", 0.1, 0.2, 0.35, 0.5)
TARGETS = (None, 1.0, 2.0, 3.0)


def summarize(df: pd.DataFrame) -> dict:
    yr = pd.DatetimeIndex(df.day).year
    by_year = df.net.groupby(yr).sum()
    eq = df.net.cumsum().to_numpy()
    dd = float(np.max(np.maximum.accumulate(np.r_[0.0, eq])[1:] - eq)) if len(eq) else 0.0
    wins, losses = df.net[df.net > 0].sum(), -df.net[df.net <= 0].sum()
    n_years = max(1, len(by_year))
    return {
        "trades": len(df), "per_year": len(df) / n_years, "net_trade": df.net.mean(),
        "t": df.net.mean() / df.net.std() * np.sqrt(len(df)) if len(df) > 2 else np.nan,
        "in_trade": df.net[yr < 2025].mean(), "out_trade": df.net[yr >= 2025].mean(),
        "net_in": df.net[yr < 2025].sum(), "net_out": df.net[yr >= 2025].sum(),
        "pf": wins / losses if losses else np.nan, "win_rate": (df.net > 0).mean(),
        "green_years": int((by_year > 0).sum()), "years": len(by_year), "max_dd": dd,
        "risk_med": df.risk.median(), "risk_p90": df.risk.quantile(0.9),
        "net_2024": by_year.get(2024, 0.0),
    }


def main(data_dir="data", out_dir="results"):
    started = time.time()
    days = smt.Days(data.load("NQ", data_dir), data.load("ES", data_dir))
    rows = []
    for ref, mode, lag, stop, target in itertools.product(REFS, MODES, LAGS, STOPS, TARGETS):
        df = days.trades(ref, lag, mode, stop, target)
        rows.append({"ref": ref, "mode": mode, "lag": lag, "stop": stop, "target_r": target or 0} | summarize(df))
    res = pd.DataFrame(rows)
    out = Path(out_dir)
    res.round(3).to_csv(out / "smt_sweep.csv", index=False)
    write_md(res, out / "smt_sweep.md")
    print(f"{len(res)} runs in {time.time() - started:.0f}s")
    return res


def write_md(res: pd.DataFrame, path: Path):
    both = res[(res.net_in > 0) & (res.net_out > 0)]
    lines = [
        "# SMT divergence strategy sweep (1 MNQ, 2016-2026)", "",
        f"`python scripts/smt_sweep.py`. **{len(res)} runs**: reference (prior day RTH, overnight) x who led "
        "(es_led: ES swept, NQ failed, fade NQ; nq_led: NQ swept, ES failed, go with NQ; both) x lag 5/15/30 min x "
        "stop (2 ticks past NQ's level, or 0.1/0.2/0.35/0.5 x the 20-day RTH range) x target (none, 1/2/3 R). "
        "One trade a day, flat 15:50, $1.22 a round trip and a tick each way. Per trade in $ per MNQ.", "",
        f"Positive in both periods: **{len(both)} of {len(res)}**.", "",
        "## By reference and who led (median over lag, stop and target)", "",
        "| ref | mode | runs | positive in+out | median $/trade | median in | median out | median green yrs | trades/yr |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for (ref, mode), g in res.groupby(["ref", "mode"]):
        ok = ((g.net_in > 0) & (g.net_out > 0)).sum()
        lines.append(f"| {ref} | {mode} | {len(g)} | {ok} | {g.net_trade.median():+.1f} | {g.in_trade.median():+.1f} | "
                     f"{g.out_trade.median():+.1f} | {g.green_years.median():.0f}/11 | {g.per_year.median():.0f} |")
    lines += ["", "## Stop and target, prior day, es_led (median over lags)", "",
              "| stop | target R | $/trade | in | out | green yrs | PF | max DD | median risk |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    g = res[(res.ref == "prior") & (res["mode"] == "es_led")]
    for (stop, tr), h in g.groupby(["stop", "target_r"], sort=False):
        lines.append(f"| {stop} | {tr:g} | {h.net_trade.median():+.1f} | {h.in_trade.median():+.1f} | {h.out_trade.median():+.1f} | "
                     f"{h.green_years.median():.0f}/11 | {h.pf.median():.2f} | ${h.max_dd.median():,.0f} | ${h.risk_med.median():.0f} |")
    top = both.sort_values("t", ascending=False).head(15)
    lines += ["", "## Top 15 by t-stat among runs positive in both periods", "",
              "| ref | mode | lag | stop | target R | trades/yr | $/trade | t | in | out | green yrs | 2024 share | PF | max DD | median risk |",
              "|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in top.itertuples():
        share = r.net_2024 / (r.net_in + r.net_out) if (r.net_in + r.net_out) else np.nan
        lines.append(f"| {r.ref} | {r.mode} | {r.lag} | {r.stop} | {r.target_r:g} | {r.per_year:.0f} | {r.net_trade:+.1f} | "
                     f"{r.t:.2f} | {r.in_trade:+.1f} | {r.out_trade:+.1f} | {r.green_years}/{r.years} | {share:.0%} | "
                     f"{r.pf:.2f} | ${r.max_dd:,.0f} | ${r.risk_med:.0f} |")
    path.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
