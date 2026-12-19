# Rubber Band, 2016 to Dec 17, 2026

`python scripts/rubber_band_sweep.py`; every run is in `rubber_band_sweep.csv`. Code: `proplab/rubber_band.py`,
ported from the Quantower repo's `src/RubberBand` (8 levels a side at percent steps of the open, a market fade
when the price trades beyond one, each level once per open, target two levels back less 4 ticks).

**Rules:** window 18:00–16:00 New York with its flatten, early closes, entries a tick past the level plus a tick
of slippage, stops on a touch less a tick, targets only when traded through, a minute touching both counts as
the stop, $0.61 a side, 1 contract per level. Each level's trade is its own bracket (no netting).

**Grid (48 per market, 96 runs, all reported):** open at 18:00 / midnight / 09:30 × step 0.15/0.25/0.35/0.50% ×
stop 40 ticks (the default) or 0.5/1/2 level steps. In-sample 2016–2024, holdout 2025+.

## All settings

| Market | Profitable 2016–24 | Profitable 2025+ | PF 2016–24 (min / median / max) | PF 2025+ (min / median / max) |
|---|---:|---:|---|---|
| MNQ | 0 of 48 | 3 of 48 | 0.80 / 0.88 / 0.95 | 0.63 / 0.95 / 1.05 |
| MES | 0 of 48 | 0 of 48 | 0.68 / 0.84 / 0.95 | 0.80 / 0.89 / 0.99 |

## The defaults (18:00 open, 0.25%, 40 ticks)

| Market | Trades 2016–24 | Net | PF | Win | Trades 2025+ | Net | PF |
|---|---:|---:|---:|---:|---:|---:|---:|
| MNQ | 12,666 | -$34,318 | 0.86 | 19% | 3,033 | -$13,361 | 0.82 |
| MES | 9,606 | -$31,089 | 0.89 | 40% | 2,129 | -$15,096 | 0.82 |

## Every MNQ setting

| Open | Step | Stop | Net 2016–24 | PF | Green yrs (9) | Net 2025+ | PF |
|---|---:|---|---:|---:|---:|---:|---:|
| session | 0.35% | 1.0 steps | -$23,677 | 0.95 | 0 | -$11,733 | 0.95 |
| session | 0.5% | 1.0 steps | -$23,415 | 0.94 | 0 | -$13,445 | 0.93 |
| session | 0.5% | 0.5 steps | -$16,469 | 0.94 | 1 | -$15,501 | 0.89 |
| session | 0.35% | 2.0 steps | -$39,715 | 0.93 | 0 | -$17,347 | 0.95 |
| session | 0.25% | 2.0 steps | -$44,619 | 0.93 | 0 | -$9,982 | 0.97 |
| session | 0.35% | 0.5 steps | -$19,698 | 0.93 | 1 | -$7,587 | 0.95 |
| session | 0.5% | 2.0 steps | -$40,382 | 0.92 | 0 | -$27,328 | 0.90 |
| session | 0.25% | 1.0 steps | -$40,471 | 0.91 | 0 | -$12,601 | 0.95 |
| midnight | 0.35% | 2.0 steps | -$48,365 | 0.91 | 0 | -$612 | 1.00 |
| midnight | 0.5% | 1.0 steps | -$30,471 | 0.91 | 0 | -$5,682 | 0.97 |
| midnight | 0.35% | 1.0 steps | -$37,204 | 0.91 | 0 | -$1,081 | 0.99 |
| midnight | 0.25% | 2.0 steps | -$59,511 | 0.91 | 0 | -$685 | 1.00 |
| new_york | 0.5% | 0.5 steps | -$17,909 | 0.91 | 0 | -$9,336 | 0.90 |
| midnight | 0.5% | 2.0 steps | -$41,843 | 0.91 | 1 | -$13,224 | 0.94 |
| new_york | 0.5% | 40 ticks | -$8,950 | 0.90 | 2 | -$3,419 | 0.87 |
| midnight | 0.25% | 1.0 steps | -$46,798 | 0.90 | 0 | -$2,672 | 0.99 |
| session | 0.15% | 2.0 steps | -$68,068 | 0.89 | 0 | -$26,296 | 0.92 |
| session | 0.5% | 40 ticks | -$13,796 | 0.89 | 2 | -$6,024 | 0.85 |
| new_york | 0.5% | 1.0 steps | -$31,765 | 0.89 | 0 | -$13,307 | 0.90 |
| midnight | 0.5% | 0.5 steps | -$27,506 | 0.88 | 0 | -$11,127 | 0.91 |
| new_york | 0.15% | 2.0 steps | -$63,799 | 0.88 | 0 | -$8,813 | 0.97 |
| new_york | 0.5% | 2.0 steps | -$41,454 | 0.88 | 0 | -$12,664 | 0.92 |
| new_york | 0.25% | 2.0 steps | -$64,325 | 0.88 | 0 | -$5,008 | 0.98 |
| new_york | 0.25% | 1.0 steps | -$47,169 | 0.88 | 0 | -$1,490 | 0.99 |
| midnight | 0.15% | 2.0 steps | -$76,956 | 0.88 | 0 | -$3,791 | 0.99 |
| new_york | 0.25% | 0.5 steps | -$30,462 | 0.88 | 0 | -$2,181 | 0.98 |
| new_york | 0.15% | 1.0 steps | -$48,381 | 0.87 | 0 | -$2,905 | 0.98 |
| midnight | 0.5% | 40 ticks | -$15,062 | 0.87 | 1 | -$12,663 | 0.63 |
| session | 0.25% | 0.5 steps | -$39,665 | 0.87 | 0 | -$16,086 | 0.90 |
| session | 0.35% | 40 ticks | -$23,755 | 0.87 | 0 | -$6,432 | 0.89 |
| midnight | 0.35% | 0.5 steps | -$35,742 | 0.87 | 0 | -$2,414 | 0.98 |
| session | 0.25% | 40 ticks | -$34,318 | 0.86 | 0 | -$13,361 | 0.82 |
| session | 0.15% | 1.0 steps | -$63,230 | 0.86 | 0 | -$29,357 | 0.88 |
| new_york | 0.35% | 2.0 steps | -$66,602 | 0.85 | 0 | -$9,833 | 0.95 |
| midnight | 0.25% | 0.5 steps | -$42,658 | 0.85 | 0 | -$14,429 | 0.90 |
| new_york | 0.15% | 40 ticks | -$40,137 | 0.85 | 0 | -$4,586 | 0.94 |
| new_york | 0.35% | 1.0 steps | -$50,828 | 0.85 | 0 | -$4,403 | 0.97 |
| new_york | 0.25% | 40 ticks | -$29,390 | 0.85 | 0 | $1,263 | 1.02 |
| midnight | 0.15% | 1.0 steps | -$67,032 | 0.85 | 0 | -$8,809 | 0.96 |
| new_york | 0.15% | 0.5 steps | -$38,228 | 0.85 | 0 | -$8,046 | 0.93 |
| new_york | 0.35% | 0.5 steps | -$39,058 | 0.83 | 0 | $2,203 | 1.02 |
| new_york | 0.35% | 40 ticks | -$24,757 | 0.82 | 0 | $1,949 | 1.05 |
| midnight | 0.35% | 40 ticks | -$31,153 | 0.82 | 0 | -$6,597 | 0.87 |
| session | 0.15% | 40 ticks | -$61,460 | 0.81 | 0 | -$17,173 | 0.84 |
| midnight | 0.15% | 40 ticks | -$60,090 | 0.81 | 0 | -$6,287 | 0.93 |
| midnight | 0.25% | 40 ticks | -$45,293 | 0.81 | 0 | -$15,075 | 0.78 |
| session | 0.15% | 0.5 steps | -$59,459 | 0.80 | 0 | -$22,415 | 0.85 |
| midnight | 0.15% | 0.5 steps | -$58,986 | 0.80 | 0 | -$7,568 | 0.95 |

## What it says

- **No setting makes money in 2016–24 on either market**, and MNQ has no year in the green for most of them.
  The best profit factor is 0.95. The 3 MNQ settings positive in 2025+ (PF up to 1.05) lost every year before.
- The fade behaves like a coin flip with costs: with a stop one step away and a target about two, it wins
  about a third of the time, which is what a random walk gives; wider steps and stops only lose more slowly.
- The 40-tick stop has Blitz's problem: 0.25% of NQ was 11 points in 2016 and about 68 in 2026, while 40
  ticks stayed 10 points, so the stop sat ever deeper inside one level's noise.
