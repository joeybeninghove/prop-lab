# Real strategies through Topstep's 50K Combine and XFA

`python scripts/topstep_strategies.py` (about a minute); every plan is in `topstep_strategies.csv`. Rules:
`proplab/topstep.py` (PR 7). Sizing: `proplab/trade_days.py`. Each strategy is backtested once at one contract,
then each trade gets as many micros as keep its loss at the stop within the plan's risk per trade, less the
day's losses so far (a trade that can't fit one contract is skipped).

A Combine is bought on every trading day from Feb 2016 to Jun 2025 (2,368 starts), given up after 1, 3 or 12 months
if it hasn't passed or failed; a pass pays the $149 activation and opens an XFA that trades up to 250 days, taking
every payout it can. Net per Combine bought = 90% of payouts less months paid and the activation. Standard plan, no
DLL, both payout paths. "Robust": net positive for Combines started before 2025 and from 2025.

**Grid: 14 strategies x 360 plans = 5,040** (Combine risk per trade $100/200/400/800/1,500 x give up after
1/3/12 months x XFA risk per trade $100/200/400/800 x payouts from a balance of $0/1,000/2,000 x path). With this
many plans the best ones are optimistic: compare each strategy's counts and median with the coin flips'.

| Strategy | Plans net positive (360) | Robust | Median net | Best net | Best robust: net | pass rate | days to pass | cost | payouts | green start years | Combine risk / give up / XFA risk / path |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| ORB 15 MNQ | 118 | 58 | $-49 | $468 | $275 | 27% | 45 | $251 | $585 | 2/10 | $400 / 12 mo / $800 / standard |
| Overnight MNQ (stop 1) + ORB 15 | 85 | 16 | $-56 | $282 | $198 | 27% | 9 | $90 | $319 | 6/10 | $800 / 1 mo / $400 / consistency |
| Overnight MNQ, stop 0.5, target 1 range | 56 | 43 | $-102 | $110 | $110 | 26% | 10 | $87 | $219 | 6/10 | $800 / 1 mo / $200 / consistency |
| Blitz ATR MES 15 min | 52 | 0 | $-108 | $521 | - | - | - | - | - | - | - |
| Overnight MNQ, stop 0.5 range | 53 | 35 | $-116 | $87 | $87 | 22% | 11 | $82 | $188 | 6/10 | $800 / 1 mo / $200 / standard |
| Coin flip seed 1 | 31 | 18 | $-128 | $85 | $85 | 16% | 5 | $73 | $176 | 3/10 | $1,500 / 1 mo / $800 / consistency |
| Coin flip seed 3 | 12 | 0 | $-130 | $35 | - | - | - | - | - | - | - |
| Coin flip seed 2 | 7 | 0 | $-133 | $29 | - | - | - | - | - | - | - |
| Blitz ATR MNQ 10 min | 9 | 0 | $-142 | $34 | - | - | - | - | - | - | - |
| Overnight MES, stop 1 range | 24 | 16 | $-144 | $82 | $82 | 17% | 10 | $75 | $174 | 5/10 | $1,500 / 1 mo / $800 / standard |
| Overnight MNQ (stop 1) + Blitz MNQ 15 | 12 | 9 | $-145 | $38 | $38 | 20% | 9 | $79 | $130 | 6/10 | $1,500 / 1 mo / $400 / standard |
| Overnight MNQ, stop 1, target 1 range | 18 | 16 | $-146 | $100 | $100 | 22% | 9 | $81 | $202 | 7/10 | $1,500 / 1 mo / $400 / consistency |
| Overnight MNQ, stop 1 range | 26 | 23 | $-146 | $146 | $146 | 26% | 31 | $162 | $342 | 3/10 | $800 / 3 mo / $800 / consistency |
| Blitz ATR MNQ 15 min | 6 | 0 | $-147 | $60 | - | - | - | - | - | - | - |

## Reading

- **The plans that pay look like the coin flip's (PR 7):** risk $800-1,500 a trade in the Combine, give up after
  one month, pass about 20-30% in 9-11 trading days, then $200-800 a trade in the XFA and ask for payouts from a
  $2,000 balance. A Combine that hasn't passed in a month is rarely worth rebilling.
- **Coin flips, same sizing:** best +$29 to +$85 per Combine depending on the seed, median about -$130. That band is
  the noise floor.
- **Overnight drift** (MNQ) beats it only a little: best robust +$88 to +$146, with 16-43 robust plans per variant,
  medians -$100 to -$146. A target at one overnight range helps slightly (steadier, 6-7 green start years).
- **Overnight + ORB 15 on one account** is the best mix by a margin: best robust +$198 per Combine (pass 27% in 9
  days, $90 cost, $319 paid, 6 of 10 green start years), 85 plans positive. ORB alone has the most positive plans
  (118) and the best median, but its big numbers come from one or two years (a trending 2021 XFA): 1-2 green years.
- **Blitz's ATR pocket doesn't help:** about 2 trades a month is too slow for a Combine; MES's +$521 is one year.

Not modeled: Back2Funded, the 5-XFA cap, the DLL and No Activation Fee plan (PR 7 found Standard without the DLL best),
Topstep's account-stacking rule (risking $800-1,500 a trade to pass in days is close to it).
