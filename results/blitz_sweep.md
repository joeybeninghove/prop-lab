# Blitz sweep with the live rules, 2016 to Dec 17, 2026

`scripts/blitz_sweep.py`; every run is in `blitz_sweep.csv`.

**Rules:** entries only 09:30–15:45 New York (the risk engine's default window), CME early closes
(entries refused and the trade flattened 25 minutes before the close), the 16:00 flatten, fills at
the next bar's open plus 1 tick, $0.61 a side, stop vs target decided on 1-minute bars. Spread 15,
cooldown 5, 1 contract.

**Grid (48 settings per market, 96 runs, all reported):** bars 3/5/10/15 min × stop 20/40/60/80
ticks × target 1/2/3 R. In-sample: trades exiting 2016–2024. Holdout: 2025 onward.

## How many settings made money

| Market | Profitable 2016–24 | Profitable 2025+ | Both | PF 2016–24 (min / median / max) | PF 2025+ (min / median / max) |
|---|---:|---:|---:|---|---|
| MNQ | 1 of 48 | 0 of 48 | 0 | 0.50 / 0.87 / 1.02 | 0.27 / 0.81 / 0.97 |
| MES | 17 of 48 | 16 of 48 | 11 | 0.72 / 0.98 / 1.08 | 0.65 / 0.91 / 1.10 |

## Bullpen's defaults (5 min, 40/80) with the live rules

| Market | Trades 2016–24 | Net 2016–24 | PF | Trades 2025+ | Net 2025+ | PF |
|---|---:|---:|---:|---:|---:|---:|
| MNQ | 2,938 | -$8,600 | 0.80 | 800 | -$2,736 | 0.77 |
| MES | 1,302 | -$1,688 | 0.96 | 483 | -$1,021 | 0.93 |

The window alone cuts MNQ's loss from -$19.1k to -$8.6k in-sample (fewer overnight trades), but it
still loses every year.

## The best MES settings (picked on 2016–24, so expect less)

| Bars | Stop | Target | Net 2016–24 | Max DD | Green years (of 9) | Net 2025+ |
|---|---:|---:|---:|---:|---:|---:|
| 5 min | 80 t | 3 R | $4,335 | $2,067 | 4 | $383 |
| 3 min | 40 t | 3 R | $3,669 | $1,864 | 5 | $675 |
| 5 min | 80 t | 2 R | $3,220 | $2,178 | 4 | $324 |
| 3 min | 60 t | 3 R | $3,136 | $3,553 | 5 | $1,447 |

That is roughly $350–$480 a year on 1 MES with drawdowns of $1.9k–$3.6k, profit factors of
1.05–1.08, and at most 5 green years out of 9, the best of 96 tries. It's within what chance and
selection give a strategy with no edge.

## Patterns

- Wider stops lose less on both markets (median PF 0.66 → 0.94 on MNQ, 0.83 → 1.03 on MES from 20 to
  80 ticks). Larger targets help a little.
- No bar size works on MNQ. On MES, 3-minute bars are the only size with a median PF above 1 (1.01).
