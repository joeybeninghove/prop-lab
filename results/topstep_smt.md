# SMT divergence through Topstep's 50K Combine and XFA

`python scripts/topstep_smt.py` (about a minute); every plan is in `topstep_smt.csv`. Same rules, sizing, Combine starts (every trading day Feb 2016 to Jun 2025) and 360-plan grid as `topstep_strategies.md`. Day trades on one account go one at a time in the order they enter (ORB vs SMT); the bear-breakout day is known the evening before, so the others stand aside on it. "Robust": net positive for Combines started before 2025 and from 2025.

**Grid: 15 strategies x 360 plans = 5,400**, on top of the 5,040 + 3,960 plans of PR 9. The best plans are optimistic: compare counts and medians with the coin flips'.

| Strategy | Plans net positive (360) | Robust | Median net | Best net | Best robust: net | pass rate | days to pass | cost | payouts | green start years | Combine risk / give up / XFA risk / path |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Overnight + ORB 15 + SMT both 15 | 92 | 38 | $-49 | $358 | $314 | 37% | 41 | $240 | $616 | 4/10 | $400 / 12 mo / $400 / consistency |
| Bear breakout + overnight + ORB 15 | 105 | 21 | $-49 | $323 | $279 | 29% | 10 | $125 | $448 | 6/10 | $800 / 3 mo / $400 / consistency |
| Bear breakout + overnight + ORB 15 + SMT both 15 | 124 | 75 | $-49 | $577 | $577 | 44% | 47 | $245 | $914 | 5/10 | $400 / 12 mo / $400 / consistency |
| Overnight + SMT nq_led 30 | 106 | 87 | $-49 | $497 | $497 | 38% | 66 | $383 | $978 | 5/10 | $400 / 12 mo / $400 / consistency |
| Overnight + ORB 15 + SMT nq_led 30 | 77 | 9 | $-55 | $100 | $100 | 26% | 9 | $88 | $209 | 6/10 | $800 / 1 mo / $400 / standard |
| Overnight + ORB 15 | 85 | 16 | $-56 | $282 | $198 | 27% | 9 | $90 | $319 | 6/10 | $800 / 1 mo / $400 / consistency |
| Bear breakout + overnight + SMT both 15 | 78 | 64 | $-67 | $437 | $437 | 40% | 58 | $367 | $892 | 5/10 | $400 / 12 mo / $400 / standard |
| SMT both 30, stop 0.35 | 56 | 0 | $-70 | $275 | - | - | - | - | - | - | - |
| Overnight + SMT both 15 | 68 | 36 | $-90 | $352 | $352 | 28% | 19 | $152 | $560 | 5/10 | $800 / 3 mo / $400 / standard |
| SMT nq_led 30, stop 0.35, 2R | 63 | 44 | $-95 | $218 | $218 | 29% | 29 | $160 | $420 | 4/10 | $800 / 3 mo / $800 / consistency |
| Coin flip seed 1 | 31 | 18 | $-128 | $85 | $85 | 16% | 5 | $73 | $176 | 3/10 | $1,500 / 1 mo / $800 / consistency |
| Coin flip seed 3 | 12 | 0 | $-130 | $35 | - | - | - | - | - | - | - |
| Coin flip seed 2 | 7 | 0 | $-133 | $29 | - | - | - | - | - | - | - |
| SMT es_led 15, stop 0.35 | 1 | 0 | $-147 | $3 | - | - | - | - | - | - | - |
| SMT both 15, stop 0.5 | 23 | 3 | $-147 | $103 | $76 | 15% | 13 | $71 | $163 | 4/10 | $1,500 / 1 mo / $800 / standard |
