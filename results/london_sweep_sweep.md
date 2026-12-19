# London Sweep, 2016 to Dec 17, 2026

`python scripts/london_sweep_sweep.py`; every run is in `london_sweep_sweep.csv`. Code: `proplab/london_sweep.py`,
ported from Bullpen's `Strategies/LondonSweep` (London 00:00–08:00 high/low, the first sweep from 08:00 sets the side,
a fair value gap inverted by a candle of the other color, stop 2 ticks past the NY AM extreme, target the midnight
open, entries from bars ending by 13:00).

**Rules:** Bullpen Replay's fills (next open plus a tick, stop first inside a minute, $0.61 a side), 1 contract,
the 16:00 risk flatten, CME early closes. No 09:30–15:45 entry window, since the strategy enters from 08:00.

**Grid (48 per market, 96 runs, all reported):** bars 1/2/3/5 min × max attempts a day (no limit, 1, 2) × gap window
(after the sweep, since 08:00) × smallest gap 4 or 16 ticks. Bullpen's defaults are 1 min, no limit, after the sweep,
4 ticks. In-sample 2016–2024, holdout 2025+.

## All settings

| Market | Profitable 2016–24 | Profitable 2025+ | Both | PF 2016–24 (min / median / max) | PF 2025+ (min / median / max) |
|---|---:|---:|---:|---|---|
| MNQ | 18 of 48 | 22 of 48 | 10 | 0.93 / 0.99 / 1.06 | 0.94 / 0.99 / 1.15 |
| MES | 25 of 48 | 7 of 48 | 7 | 0.85 / 1.05 / 1.23 | 0.78 / 0.87 / 1.06 |

## Bullpen's defaults

| Market | Trades 2016–24 | Net | PF | Win | Trades 2025+ | Net | PF | Worst day |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MNQ | 5,318 | -$11,335 | 0.93 | 28% | 1,383 | -$5,490 | 0.94 | -$1,373 |
| MES | 2,888 | -$10,881 | 0.86 | 34% | 985 | -$4,398 | 0.88 | -$577 |

## The defaults by attempt (2016–2026)

| Market | Attempt | Trades | Net | Hit the midnight open |
|---|---|---:|---:|---:|
| MNQ | 1st | 2,613 | $1,772 | 33% |
| MNQ | 2nd | 1,603 | -$5,618 | 21% |
| MNQ | 3rd | 1,032 | -$7,619 | 16% |
| MNQ | 4th+ | 1,453 | -$5,359 | 9% |
| MES | 1st | 2,054 | -$4,393 | 37% |
| MES | 2nd | 940 | -$3,976 | 21% |
| MES | 3rd | 496 | -$4,523 | 13% |
| MES | 4th+ | 383 | -$2,387 | 8% |

## Every MNQ setting

| Bars | Attempts | Gaps | Min gap | Trades 2016–24 | Net | PF | Win | Green yrs (9) | Net 2025+ | PF | Worst day |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3m | 1 | since ny start | 16t | 1,486 | $3,579 | 1.06 | 48% | 6 | $1,423 | 1.05 | -$481 |
| 3m | 1 | after sweep | 16t | 1,454 | $3,345 | 1.06 | 47% | 6 | $10 | 1.00 | -$481 |
| 5m | 1 | after sweep | 16t | 1,284 | $3,210 | 1.06 | 50% | 5 | $576 | 1.02 | -$878 |
| 5m | 1 | since ny start | 16t | 1,319 | $3,019 | 1.05 | 50% | 5 | $1,236 | 1.04 | -$878 |
| 3m | 2 | since ny start | 16t | 1,931 | $4,251 | 1.05 | 46% | 6 | $464 | 1.01 | -$1,057 |
| 3m | 2 | after sweep | 16t | 1,884 | $2,969 | 1.04 | 45% | 5 | $266 | 1.01 | -$1,057 |
| 5m | 2 | since ny start | 16t | 1,580 | $2,223 | 1.03 | 49% | 5 | -$1,947 | 0.95 | -$878 |
| 3m | 1 | after sweep | 4t | 1,991 | $1,474 | 1.02 | 42% | 3 | $1,156 | 1.04 | -$432 |
| 5m | 2 | after sweep | 16t | 1,537 | $1,389 | 1.02 | 48% | 5 | -$1,342 | 0.97 | -$878 |
| 3m | 1 | since ny start | 4t | 2,027 | $1,123 | 1.02 | 42% | 4 | $1,131 | 1.04 | -$469 |
| 5m | no limit | since ny start | 16t | 1,621 | $926 | 1.01 | 48% | 5 | -$1,025 | 0.98 | -$955 |
| 1m | 1 | after sweep | 4t | 2,136 | $460 | 1.01 | 34% | 4 | $1,312 | 1.05 | -$376 |
| 1m | 2 | after sweep | 16t | 2,260 | $524 | 1.01 | 37% | 4 | -$780 | 0.98 | -$543 |
| 5m | 2 | since ny start | 4t | 2,408 | $453 | 1.00 | 44% | 3 | -$2,970 | 0.94 | -$878 |
| 5m | 1 | after sweep | 4t | 1,791 | $310 | 1.00 | 45% | 4 | -$1,838 | 0.95 | -$878 |
| 5m | no limit | after sweep | 16t | 1,576 | $218 | 1.00 | 47% | 6 | $88 | 1.00 | -$878 |
| 5m | 1 | since ny start | 4t | 1,842 | $34 | 1.00 | 46% | 2 | -$1,024 | 0.97 | -$878 |
| 1m | 1 | since ny start | 4t | 2,157 | $12 | 1.00 | 34% | 4 | -$75 | 1.00 | -$376 |
| 1m | 2 | since ny start | 16t | 2,297 | -$139 | 1.00 | 37% | 3 | -$2,073 | 0.96 | -$543 |
| 3m | no limit | since ny start | 16t | 2,074 | -$232 | 1.00 | 44% | 4 | -$2,637 | 0.95 | -$1,057 |
| 2m | 1 | after sweep | 16t | 1,499 | -$281 | 0.99 | 43% | 5 | $3,713 | 1.13 | -$434 |
| 5m | 2 | after sweep | 4t | 2,337 | -$527 | 0.99 | 44% | 3 | -$2,273 | 0.95 | -$878 |
| 1m | 1 | after sweep | 16t | 1,546 | -$339 | 0.99 | 40% | 4 | $1,562 | 1.06 | -$376 |
| 3m | 2 | since ny start | 4t | 2,918 | -$811 | 0.99 | 40% | 2 | -$1,457 | 0.97 | -$928 |
| 5m | no limit | since ny start | 4t | 2,544 | -$990 | 0.99 | 44% | 2 | -$2,877 | 0.94 | -$955 |
| 3m | 2 | after sweep | 4t | 2,855 | -$921 | 0.99 | 40% | 2 | -$421 | 0.99 | -$928 |
| 3m | no limit | after sweep | 16t | 2,024 | -$994 | 0.99 | 43% | 4 | -$2,341 | 0.96 | -$1,057 |
| 2m | 2 | after sweep | 16t | 2,068 | -$1,165 | 0.99 | 41% | 4 | $1,292 | 1.03 | -$983 |
| 2m | 2 | since ny start | 16t | 2,114 | -$1,228 | 0.99 | 42% | 4 | $1,370 | 1.03 | -$983 |
| 2m | 1 | since ny start | 16t | 1,533 | -$827 | 0.99 | 44% | 6 | $4,435 | 1.15 | -$434 |
| 1m | 2 | after sweep | 4t | 3,433 | -$1,398 | 0.98 | 32% | 3 | -$2,449 | 0.95 | -$543 |
| 1m | 2 | since ny start | 4t | 3,468 | -$1,581 | 0.98 | 32% | 4 | -$2,971 | 0.94 | -$543 |
| 5m | no limit | after sweep | 4t | 2,466 | -$1,796 | 0.98 | 43% | 2 | -$2,287 | 0.95 | -$878 |
| 1m | 1 | since ny start | 16t | 1,574 | -$1,430 | 0.97 | 40% | 4 | $944 | 1.03 | -$376 |
| 2m | 1 | after sweep | 4t | 2,064 | -$1,934 | 0.97 | 39% | 3 | $3,323 | 1.12 | -$434 |
| 2m | no limit | after sweep | 16t | 2,339 | -$3,677 | 0.96 | 40% | 3 | $519 | 1.01 | -$983 |
| 1m | no limit | after sweep | 16t | 2,837 | -$4,185 | 0.96 | 34% | 1 | -$3,008 | 0.96 | -$1,300 |
| 2m | 1 | since ny start | 4t | 2,093 | -$2,129 | 0.96 | 39% | 4 | $2,208 | 1.07 | -$434 |
| 1m | no limit | since ny start | 16t | 2,874 | -$4,806 | 0.96 | 34% | 1 | -$3,051 | 0.96 | -$1,300 |
| 2m | no limit | since ny start | 16t | 2,392 | -$4,337 | 0.96 | 40% | 4 | $697 | 1.01 | -$983 |
| 3m | no limit | since ny start | 4t | 3,376 | -$5,011 | 0.96 | 39% | 2 | -$3,417 | 0.95 | -$928 |
| 3m | no limit | after sweep | 4t | 3,293 | -$5,118 | 0.96 | 38% | 3 | -$1,933 | 0.97 | -$928 |
| 2m | 2 | since ny start | 4t | 3,204 | -$5,462 | 0.94 | 37% | 3 | $163 | 1.00 | -$983 |
| 2m | 2 | after sweep | 4t | 3,158 | -$5,527 | 0.94 | 36% | 2 | $71 | 1.00 | -$983 |
| 2m | no limit | after sweep | 4t | 4,045 | -$9,652 | 0.93 | 34% | 1 | -$471 | 0.99 | -$1,033 |
| 2m | no limit | since ny start | 4t | 4,114 | -$9,833 | 0.93 | 34% | 2 | -$1,026 | 0.98 | -$1,033 |
| 1m | no limit | since ny start | 4t | 5,381 | -$11,297 | 0.93 | 28% | 1 | -$5,370 | 0.94 | -$1,373 |
| 1m | no limit | after sweep | 4t | 5,318 | -$11,335 | 0.93 | 28% | 1 | -$5,490 | 0.94 | -$1,373 |

## Every MES setting

| Bars | Attempts | Gaps | Min gap | Trades 2016–24 | Net | PF | Win | Green yrs (9) | Net 2025+ | PF | Worst day |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1m | 1 | since ny start | 16t | 274 | $2,731 | 1.23 | 53% | 5 | -$263 | 0.98 | -$326 |
| 1m | 1 | after sweep | 16t | 270 | $2,687 | 1.23 | 52% | 4 | -$1,040 | 0.91 | -$326 |
| 1m | no limit | after sweep | 16t | 303 | $2,990 | 1.22 | 51% | 4 | -$164 | 0.99 | -$551 |
| 5m | 2 | since ny start | 16t | 370 | $3,076 | 1.21 | 59% | 7 | -$2,370 | 0.82 | -$669 |
| 5m | no limit | since ny start | 16t | 370 | $3,076 | 1.21 | 59% | 7 | -$2,483 | 0.81 | -$669 |
| 1m | no limit | since ny start | 16t | 311 | $2,901 | 1.20 | 51% | 4 | $20 | 1.00 | -$575 |
| 5m | 1 | since ny start | 16t | 355 | $2,839 | 1.20 | 59% | 7 | -$2,204 | 0.82 | -$669 |
| 5m | no limit | after sweep | 16t | 361 | $2,800 | 1.19 | 58% | 6 | -$1,588 | 0.87 | -$669 |
| 5m | 2 | after sweep | 16t | 361 | $2,800 | 1.19 | 58% | 6 | -$1,474 | 0.88 | -$669 |
| 1m | 2 | since ny start | 16t | 305 | $2,590 | 1.19 | 52% | 4 | -$229 | 0.98 | -$407 |
| 3m | no limit | after sweep | 16t | 373 | $2,899 | 1.19 | 55% | 7 | -$294 | 0.98 | -$511 |
| 3m | 2 | after sweep | 16t | 373 | $2,899 | 1.19 | 55% | 7 | -$19 | 1.00 | -$511 |
| 3m | no limit | since ny start | 16t | 385 | $2,917 | 1.18 | 55% | 7 | $104 | 1.01 | -$511 |
| 3m | 2 | since ny start | 16t | 385 | $2,917 | 1.18 | 55% | 7 | $379 | 1.03 | -$511 |
| 1m | 2 | after sweep | 16t | 298 | $2,384 | 1.18 | 51% | 4 | -$484 | 0.96 | -$390 |
| 2m | no limit | since ny start | 16t | 375 | $2,965 | 1.18 | 53% | 5 | $806 | 1.06 | -$654 |
| 5m | 1 | after sweep | 16t | 347 | $2,305 | 1.17 | 58% | 6 | -$1,412 | 0.87 | -$669 |
| 2m | no limit | after sweep | 16t | 369 | $2,624 | 1.16 | 53% | 5 | $141 | 1.01 | -$654 |
| 2m | 1 | since ny start | 16t | 337 | $2,058 | 1.14 | 54% | 4 | -$1,159 | 0.90 | -$654 |
| 2m | 1 | after sweep | 16t | 332 | $1,972 | 1.14 | 55% | 4 | -$1,848 | 0.84 | -$654 |
| 2m | 2 | since ny start | 16t | 373 | $2,261 | 1.14 | 53% | 5 | $654 | 1.05 | -$654 |
| 2m | 2 | after sweep | 16t | 367 | $1,920 | 1.12 | 53% | 5 | -$11 | 1.00 | -$654 |
| 3m | 1 | since ny start | 16t | 355 | $1,449 | 1.10 | 55% | 5 | $114 | 1.01 | -$380 |
| 3m | 1 | after sweep | 16t | 344 | $1,328 | 1.09 | 55% | 4 | -$418 | 0.96 | -$380 |
| 5m | 2 | since ny start | 4t | 1,619 | $534 | 1.01 | 49% | 4 | -$4,481 | 0.81 | -$669 |
| 3m | 1 | since ny start | 4t | 1,537 | -$36 | 1.00 | 48% | 5 | -$2,475 | 0.85 | -$365 |
| 5m | no limit | since ny start | 4t | 1,645 | -$391 | 0.99 | 48% | 4 | -$4,328 | 0.82 | -$669 |
| 3m | 2 | since ny start | 4t | 1,974 | -$663 | 0.99 | 45% | 4 | -$3,717 | 0.86 | -$515 |
| 3m | 1 | after sweep | 4t | 1,506 | -$505 | 0.99 | 47% | 4 | -$2,414 | 0.86 | -$365 |
| 5m | 2 | after sweep | 4t | 1,574 | -$660 | 0.98 | 48% | 3 | -$3,691 | 0.84 | -$669 |
| 3m | 2 | after sweep | 4t | 1,932 | -$1,083 | 0.98 | 45% | 4 | -$3,710 | 0.85 | -$515 |
| 3m | no limit | since ny start | 4t | 2,104 | -$1,534 | 0.97 | 44% | 3 | -$4,222 | 0.85 | -$515 |
| 5m | 1 | since ny start | 4t | 1,363 | -$1,098 | 0.97 | 50% | 3 | -$3,758 | 0.79 | -$669 |
| 3m | no limit | after sweep | 4t | 2,057 | -$1,866 | 0.97 | 44% | 3 | -$4,154 | 0.85 | -$515 |
| 5m | no limit | after sweep | 4t | 1,601 | -$1,433 | 0.97 | 48% | 2 | -$3,619 | 0.85 | -$669 |
| 5m | 1 | after sweep | 4t | 1,329 | -$1,945 | 0.94 | 49% | 3 | -$2,847 | 0.84 | -$669 |
| 2m | 2 | after sweep | 4t | 2,128 | -$3,586 | 0.94 | 41% | 1 | -$6,028 | 0.78 | -$496 |
| 2m | 2 | since ny start | 4t | 2,165 | -$3,701 | 0.94 | 41% | 2 | -$5,712 | 0.79 | -$496 |
| 1m | 1 | after sweep | 4t | 1,598 | -$2,558 | 0.93 | 41% | 2 | -$1,835 | 0.87 | -$280 |
| 2m | 1 | since ny start | 4t | 1,581 | -$3,503 | 0.91 | 44% | 2 | -$3,278 | 0.81 | -$380 |
| 2m | no limit | since ny start | 4t | 2,451 | -$6,320 | 0.91 | 39% | 2 | -$4,335 | 0.86 | -$496 |
| 2m | no limit | after sweep | 4t | 2,404 | -$6,472 | 0.90 | 39% | 1 | -$4,769 | 0.85 | -$496 |
| 1m | 1 | since ny start | 4t | 1,629 | -$3,659 | 0.90 | 42% | 2 | -$2,445 | 0.83 | -$280 |
| 2m | 1 | after sweep | 4t | 1,551 | -$4,268 | 0.89 | 43% | 2 | -$3,534 | 0.79 | -$380 |
| 1m | 2 | after sweep | 4t | 2,295 | -$6,474 | 0.89 | 37% | 1 | -$1,895 | 0.92 | -$289 |
| 1m | 2 | since ny start | 4t | 2,337 | -$7,324 | 0.87 | 37% | 1 | -$2,371 | 0.90 | -$406 |
| 1m | no limit | after sweep | 4t | 2,888 | -$10,881 | 0.86 | 34% | 1 | -$4,398 | 0.88 | -$577 |
| 1m | no limit | since ny start | 4t | 2,935 | -$11,476 | 0.85 | 34% | 1 | -$5,046 | 0.86 | -$577 |

## Reading

As built it's about break-even before it's a cost: MNQ's 48 settings run PF 0.93–1.06 in 2016–24, and the best makes
about $400 a year on one MNQ. Only the first attempt of a day pays (barely, on MNQ); every later attempt loses.
MES with 16-tick gaps shows PF ~1.2 in-sample on ~30 trades a year, but in 2025+ the 7 still green make $20–$806
in all (PF 1.00–1.06).
Gap sizes are in ticks, so 4 ticks meant much more in 2016 than in 2026.
