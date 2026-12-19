# Payouts against fees: Topstep 50K with a zero-edge strategy

`python scripts/topstep_roi.py`; every plan is in `topstep_roi.csv`, by start year in `topstep_roi_by_year.csv`.
Rules: `proplab/topstep.py`. The day: `proplab/day_bracket.py` (a coin-flip side at 09:30 on each real MNQ day,
a dollar stop and target, flat at 15:50, sized so the stop is about half the day's expected range).

A Combine is bought on every trading day from Feb 2016 to Jun 2025 (2,368 starts) × 3 coin-flip seeds. Net per
Combine bought = 90% of the XFA's payouts (up to 250 trading days) less the months paid and the $149 activation.

**Grid (960 plans):** Combine daily risk $250/500/1,000/2,000 × target $250/500/1,000/1,500; XFA daily risk
$150/300/600/1,000/2,000 × target $150/300/600 × ask for payouts from a balance of $0/1,000/2,000/4,000.

- 389 of 960 plans net more than they pay on average; 55 do so before 2025, from 2025, and on
  every seed.
- Medians by Combine risk: $250: -$109, $500: -$25, $1,000: $11, $2,000: $22.

## Plans positive before 2025, from 2025 and on every seed (top 15 by net)

| Combine risk / target | XFA risk / target | Payout from | Pass rate | Cost / Combine | Payouts / Combine | Net | Net 2016–24 | Net 2025+ | Seeds | Green start years (10) | XFAs paid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| $2,000 / $1,500 | $150 / $600 | $2,000 | 28% | $91 | $203 | $92 | $94 | $49 | $30–$139 | 5 | 34% |
| $2,000 / $1,000 | $1,000 / $600 | $1,000 | 26% | $87 | $196 | $89 | $93 | $22 | $73–$110 | 10 | 39% |
| $2,000 / $1,500 | $1,000 / $600 | $1,000 | 28% | $91 | $199 | $89 | $91 | $37 | $75–$96 | 10 | 38% |
| $2,000 / $1,500 | $2,000 / $300 | $2,000 | 28% | $91 | $199 | $88 | $92 | $5 | $74–$109 | 10 | 35% |
| $2,000 / $1,000 | $1,000 / $600 | $2,000 | 26% | $87 | $193 | $87 | $90 | $27 | $73–$106 | 9 | 31% |
| $2,000 / $1,500 | $1,000 / $600 | $0 | 28% | $91 | $197 | $86 | $89 | $30 | $74–$93 | 10 | 40% |
| $2,000 / $1,000 | $1,000 / $600 | $0 | 26% | $87 | $191 | $85 | $88 | $20 | $71–$103 | 10 | 41% |
| $2,000 / $1,500 | $2,000 / $300 | $1,000 | 28% | $91 | $193 | $83 | $87 | $18 | $64–$115 | 10 | 49% |
| $2,000 / $1,500 | $1,000 / $600 | $2,000 | 28% | $91 | $192 | $82 | $85 | $36 | $73–$87 | 9 | 30% |
| $2,000 / $500 | $2,000 / $600 | $2,000 | 24% | $85 | $182 | $79 | $82 | $28 | $69–$94 | 10 | 26% |
| $2,000 / $500 | $1,000 / $600 | $2,000 | 24% | $85 | $181 | $79 | $79 | $73 | $55–$92 | 9 | 30% |
| $2,000 / $1,500 | $2,000 / $300 | $0 | 28% | $91 | $187 | $78 | $81 | $18 | $61–$107 | 10 | 51% |
| $2,000 / $500 | $1,000 / $600 | $1,000 | 24% | $85 | $180 | $77 | $79 | $56 | $51–$93 | 9 | 38% |
| $2,000 / $500 | $2,000 / $600 | $1,000 | 24% | $85 | $180 | $77 | $80 | $24 | $69–$89 | 10 | 28% |
| $2,000 / $500 | $2,000 / $600 | $0 | 24% | $85 | $179 | $77 | $80 | $23 | $67–$90 | 9 | 29% |

## Reading

A coin flip can net more than the fees: a Combine is cheap to lose ($49), and an XFA's losses are Topstep's, so the
payouts are a free option on the swings. The plans that pay risk most of the Combine's $2,000 limit in a day to pass
(or fail) in 2–3 days, then trade the XFA with a stop larger than the target. Payouts per XFA are small (about 0.6 on
average): after the first one the limit is $0 with half the balance left.

**Topstep forbids account stacking** ("trading aggressively until you hit the limit in one account, then switching
to another and repeating") and keeps the right to reject profit claims. The Combine side of these plans is close to
that description.

Not modeled: the Consistency payout path, the Daily Loss Limit offer that doubles payout caps, Back2Funded, the
5-XFA cap, Topstep moving a trader to Live (where bots aren't allowed).
