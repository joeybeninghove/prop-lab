# prop-lab

A platform-neutral lab for finding automated futures strategies that pay off on prop-firm
accounts. Plan: Claude Doc "Prop-firm strategy lab: build plan"
(https://claude.ai/artifact/BCJySaJJBFkPQ6S3kfrKVq). Python 3, pandas, pyarrow; tests with pytest.

## Data

- Databento GLBX.MDP3 `ohlcv-1m`, continuous front month by volume (`NQ.v.0`, `ES.v.0`,
  `GC.v.0`, `CL.v.0`, `6E.v.0`), 2016-01-01 to 2026-12-17. Bought once (batch job
  GLBX-20261219-7VNCXEM55P); never re-pull what's already here.
- Raw file on Joey's Mac: `~/Downloads/databento/GLBX-20261219-7VNCXEM55P/*.dbn.zst`.
- `python -m proplab.data <file.dbn.zst> data/` writes `data/<ROOT>_1m.parquet` (git-ignored).
  Rows are bar starts in UTC: real `open..close`, `volume`, `instrument_id` (the contract),
  `roll` (first bar of a new contract) and `adj_*` (back-adjusted, for multi-day indicators).
  Rolls land at 00:00 UTC. Fill and P&L use real prices; signals that span days use `adj_*`.
- Trade micros on full-size prices: MNQ/NQ, MES/ES, MGC/GC, MCL/CL, M6E/6E (M6E tick 0.0001
  vs 6E 0.00005: round to the micro's tick).

## Reference implementation

Bullpen (`joeybeninghove/bullpen`, Swift, Joey's macOS app on TopstepX/ProjectX) holds the
live strategies and the rules this lab must match:
- Strategies: `Sources/HubCore/Strategies/` (Blitz first: `Blitz/RibbonEngine.swift`, `Blitz.swift`).
- Fills: `Sources/HubCore/Replay/Backtester.swift` (market entry at next bar's open plus
  slippage, stop-first when a bar touches both, $0.61 per side per contract).
- Topstep rules and lifecycles: `Sources/HubCore/Topstep/TopstepRules.swift`,
  `ProgramSimulator.swift`.
Port logic with its tests; a lab result is trusted once it matches a Bullpen Replay of the
same days.

## Code

- `proplab/ribbon.py`: Blitz's 9-EMA ribbon (RibbonEngine). `proplab/stops.py`: StopManagement and
  StopTracker (breakeven, trails), `round_to_tick` (halves away from zero, as Swift).
- `proplab/backtest.py`: Bullpen's Backtester for one strategy and single-target trades.
  `Bars.from_minutes(df, seconds)` builds UTC-aligned signal bars and keeps their 1-minute bars.
  `ReplaySettings`: $0.61 a side, 1 tick of slippage, risk flatten at 16:00 New York (16:00–18:00),
  `warm_up_until`, `intrabar="1m"` (stop vs target decided minute by minute, stop first inside a
  minute; the default) or `"bar"` (Bullpen's rule on the signal bar). A trade open across a roll
  shifts its levels by the roll's gap (`Trade.rolls`). Strategies implement `on_bar(bar, live,
  ctx)`, `on_clock(now, ctx)`, `on_position(position, ctx)` and return `Enter`/`Exit`/`Note`/`MoveStop`.
- `proplab/blitz.py`: Blitz (`BlitzParams` = Bullpen's defaults). Not ported: join the last signal,
  two target levels, 30-second bars.
- `scripts/blitz_baseline.py` writes `results/blitz_baseline.md` (about 10 s for both markets).
- Known gaps vs live Bullpen, kept to match its Replay: no entry window from the risk engine
  (live default 09:30–15:45), so entries 16:00–18:00 happen and are flattened a bar later; the
  16:00 flatten isn't holiday-aware, so early-close days can hold a trade over a long weekend.

## Rules

- Never connect to Joey's broker accounts or place orders. This repo only backtests.
- Don't commit data files or API keys.
- Report results with ranges across years and settings, a holdout (2025 onward) and the
  number of combinations tried; never a single best number.
