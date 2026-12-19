# Blitz sweep with ATR-scaled stops, targets and spread, 2016 to Dec 17, 2026

`python scripts/blitz_sweep.py atr`; every run is in `blitz_sweep_atr.csv`.

**Why:** a fixed 40-tick stop was about 2.25 five-minute ATRs on NQ in 2016 and 0.25 in 2026, so
the tick sweep tested a different stop every year. Here the stop is k × ATR(14) of the signal bars
(Wilder), the target is R × that stop, and the ribbon's minimum EMA12–EMA36 spread is s × ATR
(it was 15 ticks).

**Rules:** as `blitz_sweep.md` (09:30–15:45 entry window, early closes, 16:00 flatten, next-open
fills plus a tick, $0.61 a side, 1-minute bars inside each signal bar, cooldown 5, 1 contract).

**Grid (144 settings per market, 288 runs, all reported):** bars 3/5/10/15 min × stop 1/1.5/2/3 ATR
× target 1/2/3 R × spread 0.5/1/2 ATR. In-sample 2016–2024; holdout 2025 onward.

## All 144 settings

| Market | Profitable 2016–24 | Profitable 2025+ | Both | PF 2016–24 (min / median / max) | PF 2025+ (min / median / max) |
|---|---:|---:|---:|---|---|
| MNQ | 62 | 73 | 41 | 0.77 / 0.99 / 1.65 | 0.51 / 1.00 / 1.89 |
| MES | 41 | 46 | 31 | 0.62 / 0.92 / 1.79 | 0.46 / 0.93 / 2.16 |

Most of the grid still loses or breaks even. Median PF by setting:

| | 3 min | 5 min | 10 min | 15 min | spread 0.5 | 1 | 2 ATR |
|---|---:|---:|---:|---:|---:|---:|---:|
| MNQ 2016–24 | 0.95 | 0.97 | 1.00 | 1.21 | 0.94 | 0.98 | 1.20 |
| MES 2016–24 | 0.84 | 0.91 | 0.94 | 1.06 | 0.89 | 0.92 | 1.06 |

## The pocket: 10–15 minute bars with a 2-ATR spread

All 12 stop/target settings in each cell (stop 1–3 ATR × target 1–3 R):

| Market | Bars | Profitable 2016–24 | Profitable 2025+ | PF 2016–24 (min / median / max) | PF 2025+ (min / median / max) | Trades a year | Green years of 9 (median) |
|---|---|---:|---:|---|---|---:|---:|
| MNQ | 10 min | 12 of 12 | 12 of 12 | 1.08 / 1.34 / 1.51 | 1.06 / 1.22 / 1.43 | 29 | 6 |
| MNQ | 15 min | 12 of 12 | 10 of 12 | 1.18 / 1.50 / 1.65 | 0.93 / 1.22 / 1.89 | 24 | 7 |
| MES | 10 min | 11 of 12 | 10 of 12 | 0.94 / 1.32 / 1.43 | 0.98 / 1.18 / 1.38 | 25 | 6 |
| MES | 15 min | 12 of 12 | 12 of 12 | 1.15 / 1.57 / 1.79 | 1.13 / 1.78 / 2.16 | 18 | 6 |

It holds across stops and targets (a plateau, not one spike) and in the holdout on both markets.

**Why not to trust it yet:**
- Few trades: about 2 a month, 51–63 in the holdout. A PF of 1.2–1.9 on 50 trades is a wide range.
- 2022 carries much of it. MNQ 15 min, 2 ATR, 2 R by year: 2016 $156, 2017 $124, 2018 $350,
  2019 -$125, 2020 $123, 2021 $92, **2022 $2,953**, 2023 $380, 2024 $351, 2025 $607, 2026 $651.
- The spread of 2 ATR is the edge of the grid, so the best value may lie beyond it.
- 288 settings were tried; this pocket was found by looking (the holdout was read once, after).
- Small money on 1 micro: $3–6k over 9 years on MNQ, a median risk of $60–180 a trade.
