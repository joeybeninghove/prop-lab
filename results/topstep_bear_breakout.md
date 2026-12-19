# Buying the day after a bearish breakout, through Topstep

`python scripts/topstep_bear_breakout.py`; every plan in `topstep_bear_breakout.csv`. The trade:
`proplab/day_types.after_type` (Joey's TCT - Weekly Profile day types): after an 18:00-17:00 trading day closes below
the prior day's low, long at the 18:00 open, out at 16:00, stop 0.25/0.5/1 x the average day range (20 days), optional
target at 1 range. Same Combine/XFA plans and sizing as `topstep_strategies.md` (360 plans per strategy, 11 strategies,
3,960 plans). In the baskets the other strategies stand aside on its days (one position at a time).

## At one contract (2016-2026, about 40 trades a year)

| | trades | net/trade 2016-24 | net/trade 2025+ | green years | PF | median risk |
|---|---:|---:|---:|---:|---:|---:|
| MNQ, no stop | 435 | $51 | $115 | 11/11 | 1.50 | - |
| MNQ, stop 0.25 range | 435 | $12 | $78 | 7/11 | 1.27 | $137 |
| MNQ, stop 0.5 range | 435 | $31 | $89 | 9/11 | 1.34 | $273 |
| MNQ, stop 0.5, target 1 range | 435 | $24 | $83 | 7/11 | 1.29 | $273 |
| MNQ, stop 1 range | 435 | $34 | $86 | 8/11 | 1.32 | $543 |
| MES, stop 0.5 range | 447 | $0 | $61 | 8/11 | 1.16 | $147 |

## Through the Combine and XFA

| Strategy | Plans net positive (360) | Robust | Median net | Best net | Best robust: net | pass rate | days to pass | cost | payouts | net 2016-24 / 2025+ | green start years | Combine risk / give up / XFA risk / path |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| After bear breakout (0.5) + overnight (stop 1) + ORB 15 | 105 | 21 | $-49 | $323 | $279 | 29% | 10 | $125 | $448 | $291 / $52 | 6/10 | $800 / 3 mo / $400 / consistency |
| Overnight MNQ (stop 1) + ORB 15 | 85 | 16 | $-56 | $282 | $198 | 27% | 9 | $90 | $319 | $204 / $80 | 6/10 | $800 / 1 mo / $400 / consistency |
| After bear breakout (0.5) + overnight MNQ (stop 1) | 44 | 26 | $-125 | $183 | $183 | 21% | 9 | $81 | $293 | $136 / $1,041 | 6/10 | $1,500 / 1 mo / $400 / standard |
| Coin flip seed 1 | 31 | 18 | $-128 | $85 | $85 | 16% | 5 | $73 | $176 | $89 / $14 | 3/10 | $1,500 / 1 mo / $800 / consistency |
| Coin flip seed 3 | 12 | 0 | $-130 | $35 | - | - | - | - | - | - | - | - |
| Coin flip seed 2 | 7 | 0 | $-133 | $29 | - | - | - | - | - | - | - | - |
| After bear breakout MNQ, stop 0.25 range | 0 | 0 | $-143 | $-42 | - | - | - | - | - | - | - | - |
| After bear breakout MES, stop 0.5 range | 0 | 0 | $-147 | $-48 | - | - | - | - | - | - | - | - |
| After bear breakout MNQ, stop 1 range | 0 | 0 | $-147 | $-36 | - | - | - | - | - | - | - | - |
| After bear breakout MNQ, stop 0.5, target 1 range | 18 | 2 | $-147 | $70 | $66 | 20% | 43 | $167 | $259 | $6 / $1,177 | 4/10 | $800 / 3 mo / $800 / standard |
| After bear breakout MNQ, stop 0.5 range | 4 | 0 | $-147 | $29 | - | - | - | - | - | - | - | - |

## Reading

- **Alone it's too rare for a Combine:** about 3 trades a month, so a Combine rarely passes before it's given up; 0-18
  plans positive, worse than the coin flips.
- **As the first claim on an overnight-drift + ORB account it adds a little:** best robust +$279 per Combine (29% pass
  in 10 days, 6/10 green start years) against +$198 without it; 105 plans positive against 85. The 2025+ starts are
  only +$52 for that plan, and 3,960 + 5,040 plans have been tried in all, so treat the gain as small.
- The stop costs most of its edge: no stop makes $51/$115 a trade, a stop at a quarter of a day's range $12/$78.
