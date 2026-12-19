"""Market data: Databento continuous 1m bars -> one Parquet file per market.

Input is the batch job from scripts/download_databento.py: `NQ.v.0` style continuous
symbols (front month by volume, unadjusted). Each output row is one 1-minute bar of the
contract that was front month then, with:

- open/high/low/close/volume: the real traded prices (use these for fills and P&L)
- instrument_id: the contract; a change marks a roll
- roll: True on the first bar of a new contract
- adj_*: back-adjusted prices (older bars shifted by each roll's gap) for indicators that
  span days, so a roll doesn't look like a 100-point move. The newest contract is unshifted.

The gap at a roll is the new contract's first open minus the old contract's last close.
Those are consecutive bars, so the real move inside the gap is about one minute's worth.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

PRICE_COLS = ("open", "high", "low", "close")


def back_adjust(bars: pd.DataFrame) -> pd.DataFrame:
    """Adds `roll` and `adj_*` columns to one market's bars (sorted by time)."""
    bars = bars.sort_index().copy()
    changed = bars["instrument_id"].ne(bars["instrument_id"].shift())
    changed.iloc[0] = False
    bars["roll"] = changed
    gap = (bars["open"] - bars["close"].shift()).where(changed, 0.0)
    # Every bar before a roll moves by that roll's gap: sum the gaps that come after it.
    offset = gap[::-1].cumsum()[::-1].shift(-1, fill_value=0.0)
    for col in PRICE_COLS:
        bars[f"adj_{col}"] = bars[col] + offset
    return bars


def root_of(symbol: str) -> str:
    return symbol.split(".")[0]


def split_markets(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """One DataFrame per root (NQ, ES, ...) from a combined bar table indexed by bar start."""
    keep = ["open", "high", "low", "close", "volume", "instrument_id"]
    out = {}
    for symbol, part in df.groupby("symbol"):
        out[root_of(symbol)] = back_adjust(part[keep])
    return out


def convert(dbn_path: str | Path, out_dir: str | Path) -> dict[str, Path]:
    """Reads a Databento DBN(.zst) file and writes <out_dir>/<ROOT>_1m.parquet per market."""
    import databento as db

    store = db.DBNStore.from_file(str(dbn_path))
    df = store.to_df(price_type="float", pretty_ts=True, map_symbols=True)
    df.index.name = "ts"  # bar start, UTC
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = {}
    for root, bars in split_markets(df).items():
        path = out_dir / f"{root}_1m.parquet"
        bars.to_parquet(path, compression="zstd")
        written[root] = path
    return written


def load(root: str, data_dir: str | Path) -> pd.DataFrame:
    return pd.read_parquet(Path(data_dir) / f"{root}_1m.parquet")


if __name__ == "__main__":
    import sys

    for root, path in convert(sys.argv[1], sys.argv[2]).items():
        bars = pd.read_parquet(path)
        print(f"{root}: {len(bars):,} bars {bars.index[0]} to {bars.index[-1]}, "
              f"{int(bars['roll'].sum())} rolls -> {path}")
