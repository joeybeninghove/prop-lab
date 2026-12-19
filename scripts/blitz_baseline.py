"""Blitz at Bullpen's defaults (5-minute bars, spread 15, cooldown 5, stop 40, target 80, no
window, 1 contract) on MNQ and MES, 2016 to the end of the data, with the 16:00 risk flatten.
2025 onward is the holdout. One settings combination; nothing tuned.

    python scripts/blitz_baseline.py [data/] [results/blitz_baseline.md]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from proplab import data  # noqa: E402
from proplab.backtest import MES, MNQ, Bars, ReplaySettings, run, stats  # noqa: E402
from proplab.blitz import Blitz, BlitzParams  # noqa: E402

MARKETS = [("MNQ", "NQ", MNQ), ("MES", "ES", MES)]
HOLDOUT = 2025


def money(x):
    return f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}"


def row(name, trades):
    s = stats(trades)
    pf = "–" if s["profit_factor"] is None else f"{s['profit_factor']:.2f}"
    wr = "–" if s["win_rate"] is None else f"{s['win_rate']:.1%}"
    return f"| {name} | {s['trades']:,} | {wr} | {money(s['net'])} | {pf} | {money(s['max_drawdown'])} |"


def by_year(trades):
    years = {}
    for t in trades:
        year = pd.Timestamp(t.exit_time, unit="s", tz="UTC").tz_convert("America/New_York").year
        years.setdefault(year, []).append(t)
    return years


def main(data_dir="data", out="results/blitz_baseline.md"):
    params = BlitzParams()
    lines = ["# Blitz baseline: Bullpen's defaults, 2016 to Dec 17, 2026", "",
             "5-minute bars, spread 15, cooldown 5, stop 40 ticks, target 80 ticks, no window, 1 contract. "
             "Fills at the next bar's open plus 1 tick, $0.61 a side, risk flatten at 16:00 New York. "
             f"Warm-up: the first {params.lookback_days} days. Signals on back-adjusted closes, fills on the "
             "traded contract. One settings combination tried (no tuning). Holdout: trades exiting in 2025 or later.", ""]
    for intrabar, title in (("1m", "Stop vs target decided on 1-minute bars (stop first inside a minute)"),
                            ("bar", "Bullpen's rule: stop first whenever the 5-minute bar touches both")):
        lines += [f"## {title}", "", "| Run | Trades | Win rate | Net | PF | Max DD |", "|---|---:|---:|---:|---:|---:|"]
        yearly = {}
        for micro, root, contract in MARKETS:
            started = time.time()
            minutes = data.load(root, data_dir)
            bars = Bars.from_minutes(minutes, params.bar_seconds)
            warm = int(bars.start[0]) + params.lookback_days * 86_400
            result = run(Blitz(params, contract.tick_size), contract, bars,
                         ReplaySettings(warm_up_until=warm, intrabar=intrabar))
            trades = result.trades
            years = by_year(trades)
            yearly[micro] = years
            ins = [t for y, ts in years.items() if y < HOLDOUT for t in ts]
            out_ = [t for y, ts in years.items() if y >= HOLDOUT for t in ts]
            lines += [row(f"{micro} all", trades), row(f"{micro} 2016–2024", ins), row(f"{micro} 2025+ (holdout)", out_)]
            kinds = pd.Series([t.exit for t in trades]).value_counts().to_dict()
            print(f"{micro} {intrabar}: {len(trades):,} trades in {time.time() - started:.0f}s; exits {kinds}; "
                  f"rolls {sum(t.rolls for t in trades)}", flush=True)
        lines += ["", "Net by year (exit year, New York):", "", "| Year | " + " | ".join(m for m, _, _ in MARKETS) + " |",
                  "|---|" + "---:|" * len(MARKETS)]
        all_years = sorted({y for v in yearly.values() for y in v})
        for y in all_years:
            cells = []
            for micro, _, _ in MARKETS:
                ts = yearly[micro].get(y, [])
                s = stats(ts)
                cells.append(f"{money(s['net'])} ({s['trades']})")
            lines.append(f"| {y}{' (holdout)' if y >= HOLDOUT else ''} | " + " | ".join(cells) + " |")
        lines.append("")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(*sys.argv[1:])
