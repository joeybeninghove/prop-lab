# Blitz baseline: Bullpen's defaults, 2016 to Dec 17, 2026

5-minute bars, spread 15, cooldown 5, stop 40 ticks, target 80 ticks, no window, 1 contract. Fills at the next bar's open plus 1 tick, $0.61 a side, risk flatten at 16:00 New York. Warm-up: the first 10 days. Signals on back-adjusted closes, fills on the traded contract. One settings combination tried (no tuning). Holdout: trades exiting in 2025 or later.

## Stop vs target decided on 1-minute bars (stop first inside a minute)

| Run | Trades | Win rate | Net | PF | Max DD |
|---|---:|---:|---:|---:|---:|
| MNQ all | 10,616 | 32.0% | -$27,397 | 0.82 | $27,659 |
| MNQ 2016–2024 | 7,866 | 32.1% | -$19,142 | 0.83 | $19,454 |
| MNQ 2025+ (holdout) | 2,750 | 31.8% | -$8,255 | 0.80 | $8,433 |
| MES all | 3,842 | 35.0% | -$11,561 | 0.90 | $12,817 |
| MES 2016–2024 | 2,628 | 35.1% | -$9,279 | 0.89 | $11,848 |
| MES 2025+ (holdout) | 1,214 | 34.8% | -$2,282 | 0.94 | $3,127 |

Net by year (exit year, New York):

| Year | MNQ | MES |
|---|---:|---:|
| 2016 | -$489 (378) | $45 (86) |
| 2017 | -$1,174 (308) | $2 (24) |
| 2018 | -$2,116 (789) | -$236 (213) |
| 2019 | -$1,525 (716) | -$94 (142) |
| 2020 | -$2,994 (1164) | -$3,058 (500) |
| 2021 | -$1,179 (1001) | -$1,964 (331) |
| 2022 | -$5,289 (1333) | -$3,616 (617) |
| 2023 | -$2,093 (1045) | -$2,106 (337) |
| 2024 | -$2,284 (1132) | $1,749 (378) |
| 2025 (holdout) | -$3,833 (1298) | -$1,530 (542) |
| 2026 (holdout) | -$4,423 (1452) | -$752 (672) |

## Bullpen's rule: stop first whenever the 5-minute bar touches both

| Run | Trades | Win rate | Net | PF | Max DD |
|---|---:|---:|---:|---:|---:|
| MNQ all | 10,616 | 30.6% | -$36,708 | 0.77 | $36,808 |
| MNQ 2016–2024 | 7,866 | 31.3% | -$22,951 | 0.80 | $23,263 |
| MNQ 2025+ (holdout) | 2,750 | 28.5% | -$13,757 | 0.68 | $13,774 |
| MES all | 3,842 | 35.0% | -$11,866 | 0.90 | $13,122 |
| MES 2016–2024 | 2,628 | 35.0% | -$9,584 | 0.88 | $12,153 |
| MES 2025+ (holdout) | 1,214 | 34.8% | -$2,282 | 0.94 | $3,127 |

Net by year (exit year, New York):

| Year | MNQ | MES |
|---|---:|---:|
| 2016 | -$488 (378) | $45 (86) |
| 2017 | -$1,174 (308) | $2 (24) |
| 2018 | -$2,116 (789) | -$236 (213) |
| 2019 | -$1,525 (716) | -$94 (142) |
| 2020 | -$4,083 (1164) | -$3,363 (500) |
| 2021 | -$1,603 (1001) | -$1,964 (331) |
| 2022 | -$6,619 (1333) | -$3,616 (617) |
| 2023 | -$2,456 (1045) | -$2,106 (337) |
| 2024 | -$2,888 (1132) | $1,749 (378) |
| 2025 (holdout) | -$5,343 (1298) | -$1,530 (542) |
| 2026 (holdout) | -$8,414 (1452) | -$752 (672) |

