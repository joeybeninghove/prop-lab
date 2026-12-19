# ICT models: Silver Bullet, First presented FVG, Power of 3

`python scripts/ict_sweep.py` (rules in `proplab/ict.py`). 1 micro, MNQ on NQ prices and MES on
ES prices, 2016-01 to 2026-12-17. In-sample 2016-2024, holdout 2025 onward. Conservative 1-minute
fills (a limit fills only when traded through, stop-first, a tick of stop slippage, $0.61 a side).
**100 settings tried** (50 per market); expect a few to look good by chance.

## Settings with a profit in both periods

| | in-sample |  | holdout |  |
|---|---|---|---|---|
| model | positive | PF range | positive | PF range |
| MNQ Silver Bullet (24) | 7 | 0.88-1.11 | 20 | 0.89-1.67 |
| MNQ First FVG (18) | 1 | 0.78-1.01 | 0 | 0.64-0.98 |
| MNQ Power of 3 (8) | 4 | 0.92-1.11 | 6 | 0.92-1.24 |
| MES Silver Bullet (24) | 2 | 0.80-1.04 | 12 | 0.91-1.28 |
| MES First FVG (18) | 0 | 0.69-0.89 | 0 | 0.54-0.77 |
| MES Power of 3 (8) | 0 | 0.85-0.99 | 6 | 0.74-1.24 |

6 of 100 settings made money in both periods:

| market | model | setting | trades in / out | net in / out | PF in / out | green yrs | max DD |
|---|---|---|---|---|---|---|---|
| MNQ | Silver Bullet | gap 5%, mid, 1R | 310 / 56 | +$1,048 / +$1,264 | 1.11 / 1.31 | 6/11 | -$1,265 |
| MNQ | Silver Bullet | gap 5%, edge, 2R | 496 / 111 | +$421 / +$1,550 | 1.02 / 1.14 | 8/11 | -$5,165 |
| MNQ | Silver Bullet | any gap, edge, range | 1,637 / 364 | +$218 / +$2,091 | 1.01 / 1.10 | 4/11 | -$10,172 |
| MNQ | Power of 3 | London 00-05, 3R | 1,149 / 276 | +$1,893 / +$7,567 | 1.03 / 1.24 | 6/11 | -$5,389 |
| MNQ | Power of 3 | London 00-05, 2R | 1,149 / 276 | +$716 / +$5,340 | 1.01 / 1.17 | 6/11 | -$5,295 |
| MES | Silver Bullet | gap 5%, mid, range | 360 / 80 | +$157 / +$724 | 1.02 / 1.23 | 5/11 | -$1,991 |

## Reading it

- **First presented FVG loses everywhere** (0 of 36 settings positive in the holdout).
- **Power of 3 on MNQ is a regime, not an edge:** London 00-05, 3R lost every year 2016-2019
  (-$5.1k) and made +$12.2k in 2024-2026. Its 3R target is rarely hit (209 of 1,425 trades); most
  winners are held to 16:00, so it is mostly "fade London, hold all day" in a trending NQ.
  Stops past London's extreme risk a median $70 per MNQ, $278 at the 90th percentile and up
  to $1,443.
- **Silver Bullet is the most consistent but tiny:** the best MNQ setting (5% gap, middle entry,
  1R) made ~$115/year on 1 MNQ in-sample, ~35 trades a year, with years between -$280 and +$890.
  The holdout being better than in-sample for most settings matches NQ's 2025-26 trend, not the
  model.
- Nothing here clears costs robustly on both markets and both periods.
