# Fibonacci retracements vs control levels (MNQ, MES; 2016-2026)

`python scripts/fib_sweep.py` (seconds); every run in `fib_sweep.csv`. Rules: `proplab/fib.py` (ATR zigzag swings on
5- or 15-minute bars, a limit at the retracement of the last impulse leg, fills only when traded through, 09:30-15:30
entries, flat 16:00, stop past the leg's start or past 78.6%, target the leg's end or a 27.2% / 61.8% extension).

**552 runs** (2 markets x 2 bar sizes x 2 swing sizes x 13 levels x 2 stops x 3 targets, the 78.6% stop only for
levels under 0.75). Five levels are Fibonacci (0.382, 0.5, 0.618, 0.65, 0.786); the rest are controls. R = net / risk to
the stop, so levels with different stop distances compare.

## By level (averaged over the other settings)

| market | level | runs | trades per run | win rate 2016-24 | avg R 2016-24 | avg R 2025+ | runs net positive 2016-24 | 2025+ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| MES | 0.35 | 24 | 1055 | 49% | -0.053 | -0.036 | 1 | 10 |
| MES | 0.382 (fib) | 24 | 1054 | 46% | -0.059 | -0.040 | 1 | 3 |
| MES | 0.4 | 24 | 1049 | 46% | -0.059 | -0.063 | 2 | 2 |
| MES | 0.45 | 24 | 1026 | 43% | -0.076 | -0.055 | 2 | 2 |
| MES | 0.5 (fib) | 24 | 983 | 39% | -0.086 | -0.039 | 2 | 8 |
| MES | 0.55 | 24 | 950 | 36% | -0.088 | -0.017 | 2 | 13 |
| MES | 0.6 | 24 | 907 | 31% | -0.154 | -0.038 | 0 | 7 |
| MES | 0.618 (fib) | 24 | 891 | 29% | -0.172 | -0.043 | 0 | 7 |
| MES | 0.65 (fib) | 24 | 862 | 27% | -0.176 | -0.056 | 1 | 8 |
| MES | 0.7 | 24 | 823 | 22% | -0.174 | -0.101 | 2 | 7 |
| MES | 0.75 | 12 | 785 | 27% | -0.138 | -0.151 | 0 | 3 |
| MES | 0.786 (fib) | 12 | 764 | 24% | -0.154 | -0.096 | 0 | 3 |
| MES | 0.8 | 12 | 755 | 22% | -0.165 | -0.180 | 0 | 0 |
| MNQ | 0.35 | 24 | 1243 | 50% | -0.004 | +0.031 | 18 | 21 |
| MNQ | 0.382 (fib) | 24 | 1223 | 48% | -0.023 | +0.016 | 10 | 15 |
| MNQ | 0.4 | 24 | 1217 | 47% | -0.027 | +0.004 | 7 | 13 |
| MNQ | 0.45 | 24 | 1166 | 43% | -0.064 | +0.005 | 1 | 14 |
| MNQ | 0.5 (fib) | 24 | 1123 | 39% | -0.080 | +0.007 | 1 | 11 |
| MNQ | 0.55 | 24 | 1078 | 35% | -0.094 | +0.030 | 2 | 11 |
| MNQ | 0.6 | 24 | 1034 | 32% | -0.100 | -0.029 | 3 | 7 |
| MNQ | 0.618 (fib) | 24 | 1018 | 30% | -0.092 | -0.070 | 4 | 6 |
| MNQ | 0.65 (fib) | 24 | 993 | 27% | -0.096 | +0.008 | 5 | 9 |
| MNQ | 0.7 | 24 | 954 | 22% | -0.169 | +0.012 | 0 | 8 |
| MNQ | 0.75 | 12 | 903 | 27% | -0.156 | +0.015 | 0 | 5 |
| MNQ | 0.786 (fib) | 12 | 869 | 24% | -0.188 | -0.024 | 0 | 3 |
| MNQ | 0.8 | 12 | 858 | 22% | -0.193 | -0.012 | 0 | 5 |

## Reading

- **The Fibonacci levels don't beat their neighbours.** On MNQ 0.60 / 0.618 / 0.65 average -0.100 / -0.092 / -0.096 R
  before 2025; on MES -0.154 / -0.172 / -0.176. The results change smoothly with depth, with no bump at any Fibonacci
  number.
- **Deeper is worse:** the deeper the pullback, the likelier the move has turned, so the win rate falls faster than the
  reward grows. 0.35-0.38 is the least bad.
- 43 of 552 runs made money in both periods, all on MNQ at shallow levels (0.35-0.45), best t-score 1.4,
  profit factors about 1.04-1.2: NQ's trend, not the level.
