# TCT - Range Break: 06:00-10:00 range, box to 16:00 (NQ, ES, GC; 2016-2026)

`python scripts/range_break_stats.py`. Range = every 1-minute bar opening 06:00-09:59 New York; breaks are
counted from 10:00 to 16:00. Real prices (the window is inside one contract). Holdout: 2025 onward.
Width = range height / daily ATR 14, in thirds; it covers days with a break only (so "neither" shows 0% there).

## NQ (MNQ): 2820 days

### Breaks

| year | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| 2016 | 256 | 52% | 45% | 3% | 26% | 47% | 26% | 55% |
| 2017 | 257 | 55% | 42% | 3% | 25% | 48% | 27% | 56% |
| 2018 | 257 | 52% | 46% | 2% | 35% | 45% | 27% | 61% |
| 2019 | 258 | 47% | 46% | 7% | 22% | 50% | 32% | 50% |
| 2020 | 255 | 55% | 43% | 3% | 29% | 53% | 28% | 53% |
| 2021 | 258 | 52% | 45% | 3% | 24% | 54% | 27% | 50% |
| 2022 | 258 | 45% | 52% | 3% | 26% | 57% | 25% | 51% |
| 2023 | 257 | 50% | 47% | 4% | 25% | 54% | 29% | 56% |
| 2024 | 259 | 51% | 47% | 2% | 21% | 52% | 30% | 50% |
| 2025 | 256 | 50% | 46% | 4% | 24% | 53% | 26% | 54% |
| 2026 | 249 | 49% | 44% | 7% | 20% | 51% | 20% | 49% |

| dow | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| Mon | 561 | 55% | 40% | 5% | 22% | 50% | 24% | 51% |
| Tue | 569 | 49% | 48% | 3% | 24% | 52% | 28% | 52% |
| Wed | 566 | 52% | 45% | 3% | 31% | 51% | 29% | 57% |
| Thu | 569 | 47% | 49% | 4% | 29% | 48% | 27% | 57% |
| Fri | 555 | 49% | 46% | 4% | 20% | 55% | 27% | 49% |

| width | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| narrow | 905 | 53% | 47% | 0% | 39% | 48% | 37% | 63% |
| mid | 904 | 54% | 46% | 0% | 24% | 53% | 27% | 52% |
| wide | 905 | 50% | 50% | 0% | 16% | 53% | 17% | 44% |

| at10 | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| lower third | 933 | 13% | 83% | 4% | 24% | 46% | 27% | 55% |
| middle | 749 | 45% | 50% | 5% | 27% | 50% | 30% | 55% |
| upper third | 1138 | 85% | 13% | 3% | 25% | 57% | 25% | 50% |

| when | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| 10:00-10:29 | 1923 | 52% | 48% | 0% | 30% | 52% | 31% | 57% |
| 10:30-11:59 | 581 | 56% | 44% | 0% | 20% | 52% | 22% | 48% |
| 12:00-15:59 | 212 | 44% | 56% | 0% | 8% | 42% | 7% | 29% |

| prior_type | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| outside | 360 | 51% | 46% | 3% | 28% | 46% | 22% | 59% |
| inside | 345 | 51% | 44% | 4% | 26% | 52% | 32% | 48% |
| bull_bo | 783 | 50% | 46% | 4% | 22% | 53% | 27% | 51% |
| bear_bo | 440 | 50% | 47% | 4% | 29% | 52% | 26% | 57% |
| bull_false | 460 | 53% | 45% | 3% | 23% | 51% | 27% | 51% |
| bear_false | 430 | 49% | 46% | 4% | 26% | 52% | 30% | 53% |

### Extensions reached after the first break (any time before 16:00, stop ignored)

| first break | days | 0.5x | 1.0x | 1.272x | 1.5x | 1.618x | 2.0x | median at 16:00 |
|---|---|---|---|---|---|---|---|---|
| high | 1426 | 54% | 24% | 15% | 10% | 8% | 5% | +0.12x |
| low | 1289 | 56% | 31% | 22% | 16% | 14% | 9% | -0.09x |

### Edge Test: first-break trade (the indicator's model)

Entry at the broken boundary, one trade a day, a bar breaking both sides or touching the stop on the entry
bar is a loss. Avg R after 4 ticks; $ per micro with a tick of slippage on entries and stops and $1.22 a
round trip.

| stop | target | trades | win % | random walk % | avg R | t | avg R 2016-24 / 2025+ | MNQ $ 2016-24 / 2025+ | green years |
|---|---|---|---|---|---|---|---|---|---|
| opposite | 0.5x | 2716 | 73% | 67% | +0.002 | +0.2 | -0.005 / +0.036 | $9,144 / $6,814 | 7/11 |
| opposite | 1.0x | 2716 | 52% | 50% | +0.011 | +0.8 | +0.009 / +0.020 | $13,990 / $5,645 | 7/11 |
| opposite | 1.5x | 2716 | 33% | 40% | +0.013 | +0.8 | +0.016 / -0.001 | $16,678 / $2,774 | 6/11 |
| opposite | 2.0x | 2716 | 20% | 33% | +0.015 | +0.9 | +0.019 / -0.002 | $18,153 / $2,024 | 7/11 |
| opposite | box end | 2716 | - | - | +0.014 | +0.8 | +0.016 / +0.005 | $18,905 / $3,614 | 7/11 |
| mid | 0.5x | 2716 | 51% | 50% | -0.017 | -0.9 | -0.017 / -0.019 | $4,217 / $560 | 6/11 |
| mid | 1.0x | 2716 | 30% | 33% | +0.016 | +0.7 | +0.028 / -0.040 | $13,022 / $-1,182 | 7/11 |
| mid | 1.5x | 2716 | 16% | 25% | +0.016 | +0.6 | +0.036 / -0.081 | $14,976 / $-4,207 | 7/11 |
| mid | 2.0x | 2716 | 9% | 20% | +0.024 | +0.8 | +0.044 / -0.070 | $15,982 / $-4,338 | 7/11 |
| mid | box end | 2716 | - | - | +0.034 | +1.1 | +0.050 / -0.039 | $17,830 / $-2,547 | 8/11 |

## ES (MES): 2824 days

### Breaks

| year | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| 2016 | 258 | 48% | 49% | 3% | 29% | 45% | 29% | 61% |
| 2017 | 257 | 54% | 43% | 4% | 23% | 49% | 31% | 55% |
| 2018 | 257 | 54% | 45% | 2% | 33% | 51% | 39% | 57% |
| 2019 | 258 | 50% | 46% | 4% | 25% | 46% | 32% | 53% |
| 2020 | 257 | 56% | 42% | 2% | 28% | 52% | 29% | 56% |
| 2021 | 258 | 50% | 46% | 4% | 26% | 51% | 30% | 55% |
| 2022 | 258 | 43% | 53% | 4% | 28% | 57% | 29% | 57% |
| 2023 | 257 | 51% | 48% | 1% | 25% | 54% | 36% | 58% |
| 2024 | 259 | 55% | 42% | 2% | 31% | 55% | 35% | 57% |
| 2025 | 256 | 48% | 49% | 3% | 29% | 53% | 31% | 55% |
| 2026 | 249 | 51% | 44% | 5% | 25% | 53% | 26% | 52% |

| dow | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| Mon | 563 | 54% | 42% | 4% | 25% | 49% | 28% | 55% |
| Tue | 570 | 47% | 51% | 2% | 26% | 52% | 32% | 55% |
| Wed | 566 | 51% | 46% | 3% | 35% | 51% | 35% | 60% |
| Thu | 569 | 51% | 47% | 2% | 31% | 49% | 33% | 61% |
| Fri | 556 | 52% | 45% | 4% | 21% | 56% | 31% | 50% |

| width | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| narrow | 913 | 54% | 46% | 0% | 39% | 52% | 41% | 65% |
| mid | 912 | 51% | 49% | 0% | 29% | 51% | 33% | 57% |
| wide | 912 | 52% | 48% | 0% | 17% | 51% | 21% | 46% |

| at10 | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| lower third | 907 | 15% | 82% | 3% | 27% | 46% | 31% | 60% |
| middle | 798 | 46% | 51% | 4% | 31% | 50% | 34% | 58% |
| upper third | 1119 | 83% | 14% | 2% | 25% | 56% | 30% | 52% |

| when | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| 10:00-10:29 | 1838 | 52% | 48% | 0% | 33% | 52% | 36% | 61% |
| 10:30-11:59 | 665 | 53% | 47% | 0% | 24% | 50% | 28% | 51% |
| 12:00-15:59 | 236 | 52% | 48% | 0% | 8% | 49% | 11% | 35% |

| prior_type | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| outside | 347 | 50% | 47% | 3% | 28% | 49% | 31% | 57% |
| inside | 365 | 50% | 46% | 3% | 29% | 52% | 33% | 54% |
| bull_bo | 754 | 53% | 44% | 4% | 25% | 50% | 30% | 56% |
| bear_bo | 458 | 48% | 50% | 2% | 31% | 51% | 32% | 62% |
| bull_false | 462 | 50% | 47% | 3% | 26% | 55% | 36% | 52% |
| bear_false | 436 | 53% | 44% | 3% | 28% | 53% | 29% | 55% |

### Extensions reached after the first break (any time before 16:00, stop ignored)

| first break | days | 0.5x | 1.0x | 1.272x | 1.5x | 1.618x | 2.0x | median at 16:00 |
|---|---|---|---|---|---|---|---|---|
| high | 1435 | 57% | 28% | 19% | 13% | 11% | 6% | +0.12x |
| low | 1304 | 61% | 36% | 25% | 20% | 17% | 12% | -0.07x |

### Edge Test: first-break trade (the indicator's model)

Entry at the broken boundary, one trade a day, a bar breaking both sides or touching the stop on the entry
bar is a loss. Avg R after 4 ticks; $ per micro with a tick of slippage on entries and stops and $1.22 a
round trip.

| stop | target | trades | win % | random walk % | avg R | t | avg R 2016-24 / 2025+ | MES $ 2016-24 / 2025+ | green years |
|---|---|---|---|---|---|---|---|---|---|
| opposite | 0.5x | 2739 | 73% | 67% | -0.036 | -3.1 | -0.034 / -0.046 | $4,420 / $-861 | 7/11 |
| opposite | 1.0x | 2739 | 53% | 50% | -0.040 | -2.6 | -0.037 / -0.053 | $2,191 / $46 | 6/11 |
| opposite | 1.5x | 2739 | 35% | 40% | -0.035 | -2.1 | -0.032 / -0.053 | $3,186 / $151 | 5/11 |
| opposite | 2.0x | 2739 | 22% | 33% | -0.030 | -1.7 | -0.029 / -0.030 | $3,179 / $2,158 | 5/11 |
| opposite | box end | 2739 | - | - | -0.028 | -1.4 | -0.027 / -0.031 | $3,866 / $1,703 | 5/11 |
| mid | 0.5x | 2739 | 52% | 50% | -0.095 | -5.1 | -0.107 / -0.038 | $-100 / $649 | 5/11 |
| mid | 1.0x | 2739 | 31% | 33% | -0.087 | -3.6 | -0.097 / -0.045 | $300 / $880 | 7/11 |
| mid | 1.5x | 2739 | 18% | 25% | -0.083 | -3.0 | -0.092 / -0.041 | $422 / $615 | 5/11 |
| mid | 2.0x | 2739 | 10% | 20% | -0.069 | -2.4 | -0.084 / -0.003 | $910 / $1,956 | 6/11 |
| mid | box end | 2739 | - | - | -0.073 | -2.3 | -0.088 / -0.001 | $936 / $1,343 | 7/11 |

## GC (MGC): 2796 days

### Breaks

| year | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| 2016 | 256 | 39% | 45% | 15% | 10% | 48% | 16% | 38% |
| 2017 | 253 | 42% | 41% | 17% | 13% | 50% | 19% | 36% |
| 2018 | 253 | 44% | 41% | 15% | 10% | 48% | 17% | 37% |
| 2019 | 254 | 48% | 36% | 16% | 11% | 48% | 18% | 36% |
| 2020 | 256 | 46% | 39% | 14% | 11% | 46% | 15% | 36% |
| 2021 | 255 | 36% | 40% | 25% | 9% | 52% | 12% | 33% |
| 2022 | 256 | 43% | 42% | 15% | 8% | 53% | 14% | 32% |
| 2023 | 254 | 37% | 44% | 19% | 8% | 47% | 16% | 32% |
| 2024 | 257 | 43% | 42% | 15% | 11% | 51% | 15% | 34% |
| 2025 | 256 | 48% | 38% | 13% | 9% | 49% | 19% | 38% |
| 2026 | 246 | 38% | 46% | 15% | 16% | 43% | 15% | 43% |

| dow | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| Mon | 564 | 41% | 43% | 16% | 8% | 46% | 15% | 35% |
| Tue | 564 | 41% | 43% | 16% | 10% | 51% | 16% | 35% |
| Wed | 563 | 43% | 42% | 15% | 17% | 47% | 19% | 45% |
| Thu | 560 | 44% | 40% | 17% | 8% | 49% | 15% | 32% |
| Fri | 545 | 42% | 39% | 18% | 9% | 50% | 16% | 32% |

| width | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| narrow | 780 | 47% | 52% | 0% | 21% | 48% | 25% | 49% |
| mid | 779 | 53% | 47% | 0% | 11% | 50% | 15% | 36% |
| wide | 779 | 51% | 49% | 0% | 5% | 48% | 8% | 23% |

| at10 | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| lower third | 895 | 9% | 75% | 15% | 10% | 47% | 16% | 35% |
| middle | 906 | 39% | 41% | 20% | 9% | 49% | 17% | 36% |
| upper third | 995 | 75% | 11% | 14% | 12% | 49% | 16% | 37% |

| when | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| 10:00-10:29 | 1331 | 50% | 50% | 0% | 17% | 49% | 19% | 43% |
| 10:30-11:59 | 669 | 51% | 49% | 0% | 8% | 49% | 14% | 33% |
| 12:00-15:59 | 339 | 50% | 49% | 0% | 2% | 48% | 7% | 14% |

| prior_type | days | high first | low first | neither | both sides by 16:00 | first break holds at 16:00 | reaches 1.0x | back to 50% |
|---|---|---|---|---|---|---|---|---|
| outside | 299 | 43% | 39% | 18% | 8% | 48% | 16% | 35% |
| inside | 401 | 42% | 39% | 18% | 12% | 50% | 17% | 35% |
| bull_bo | 648 | 45% | 41% | 15% | 12% | 47% | 17% | 40% |
| bear_bo | 516 | 42% | 42% | 15% | 11% | 50% | 15% | 32% |
| bull_false | 466 | 39% | 43% | 18% | 9% | 48% | 15% | 37% |
| bear_false | 461 | 42% | 43% | 16% | 9% | 49% | 16% | 36% |

### Extensions reached after the first break (any time before 16:00, stop ignored)

| first break | days | 0.5x | 1.0x | 1.272x | 1.5x | 1.618x | 2.0x | median at 16:00 |
|---|---|---|---|---|---|---|---|---|
| high | 1181 | 38% | 16% | 10% | 7% | 6% | 4% | +0.01x |
| low | 1156 | 42% | 16% | 9% | 6% | 5% | 3% | -0.02x |

### Edge Test: first-break trade (the indicator's model)

Entry at the broken boundary, one trade a day, a bar breaking both sides or touching the stop on the entry
bar is a loss. Avg R after 4 ticks; $ per micro with a tick of slippage on entries and stops and $1.22 a
round trip.

| stop | target | trades | win % | random walk % | avg R | t | avg R 2016-24 / 2025+ | MGC $ 2016-24 / 2025+ | green years |
|---|---|---|---|---|---|---|---|---|---|
| opposite | 0.5x | 2340 | 79% | 67% | -0.028 | -2.7 | -0.024 / -0.044 | $1,436 / $-7,109 | 6/11 |
| opposite | 1.0x | 2340 | 56% | 50% | -0.021 | -1.7 | -0.019 / -0.031 | $2,945 / $-5,341 | 7/11 |
| opposite | 1.5x | 2340 | 34% | 40% | -0.021 | -1.5 | -0.021 / -0.022 | $1,882 / $-3,189 | 6/11 |
| opposite | 2.0x | 2340 | 19% | 33% | -0.020 | -1.4 | -0.020 / -0.018 | $1,661 / $-2,385 | 4/11 |
| opposite | box end | 2340 | - | - | -0.014 | -1.0 | -0.011 / -0.029 | $2,803 / $-4,955 | 5/11 |
| mid | 0.5x | 2340 | 53% | 50% | -0.053 | -3.0 | -0.052 / -0.056 | $1,220 / $-5,980 | 5/11 |
| mid | 1.0x | 2340 | 28% | 33% | -0.042 | -1.9 | -0.039 / -0.054 | $2,921 / $-5,846 | 8/11 |
| mid | 1.5x | 2340 | 13% | 25% | -0.043 | -1.9 | -0.048 / -0.020 | $1,517 / $-3,370 | 5/11 |
| mid | 2.0x | 2340 | 6% | 20% | -0.040 | -1.7 | -0.048 / -0.006 | $1,310 / $-2,652 | 5/11 |
| mid | box end | 2340 | - | - | -0.027 | -1.1 | -0.030 / -0.016 | $2,341 / $-3,367 | 5/11 |
