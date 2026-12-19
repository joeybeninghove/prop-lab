# Payouts against fees: Topstep 50K with a zero-edge strategy

`python scripts/topstep_roi.py`; every plan is in `topstep_roi.csv`. Rules: `proplab/topstep.py`. The day:
`proplab/day_bracket.py` (a coin-flip side at 09:30 on each real MNQ day, a dollar stop and target, flat at 15:50,
sized so the stop is about half the day's expected range).

A Combine is bought on every trading day from Feb 2016 to Jun 2025 (2,368 starts) × 3 coin-flip seeds. Net per
Combine bought = 90% of the XFA's payouts (up to 250 trading days) less the months paid and any activation fee.

**Grid (7,680 plans):** account choice (Standard or No Activation Fee plan × Daily Loss Limit or not × Standard or
Consistency payout path) × Combine daily risk $250/500/1,000/2,000 × target $250/500/1,000/1,500 × XFA daily risk
$150/300/600/1,000/2,000 × target $150/300/600 × ask for payouts from a balance of $0/1,000/2,000/4,000. With the
DLL a day's risk is cut to $1,000 (so some plans repeat; the tables show the cut risk) and the payout caps double. "Robust": positive before 2025,
from 2025 and on every seed.

## By account choice (960 plans each)

| Plan | DLL | Payout path | Net positive | Robust | Best net | Median net |
|---|---|---|---:|---:|---:|---:|
| No Activation Fee | no | consistency | 302 | 40 | $111 | -$33 |
| No Activation Fee | no | standard | 270 | 39 | $117 | -$38 |
| No Activation Fee | yes | consistency | 333 | 44 | $71 | -$27 |
| No Activation Fee | yes | standard | 288 | 24 | $72 | -$31 |
| Standard | no | consistency | 418 | 75 | $115 | -$10 |
| Standard | no | standard | 389 | 55 | $121 | -$13 |
| Standard | yes | consistency | 393 | 44 | $74 | -$13 |
| Standard | yes | standard | 359 | 28 | $75 | -$16 |

## Best robust plan for each account choice

| Plan | DLL | Path | Combine risk / target | XFA risk / target | Payout from | Pass rate | Days to pass or fail | Cost / Combine | Payouts / Combine | Net | Net 2016–24 | Net 2025+ | Seeds | Green start years (10) | XFAs paid |
|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| No Activation Fee | no | consistency | $2,000 / $1,500 | $2,000 / $300 | $2,000 | 28% | 2.2 | $95 | $203 | $87 | $92 | $2 | $68–$115 | 9 | 35% |
| No Activation Fee | no | standard | $2,000 / $1,500 | $150 / $600 | $2,000 | 28% | 2.2 | $95 | $203 | $88 | $90 | $38 | $25–$135 | 5 | 34% |
| No Activation Fee | yes | consistency | $1,000 / $1,500 | $1,000 / $600 | $2,000 | 23% | 5.5 | $85 | $173 | $71 | $74 | $12 | $55–$81 | 8 | 33% |
| No Activation Fee | yes | standard | $1,000 / $500 | $1,000 / $600 | $2,000 | 20% | 8.5 | $88 | $154 | $50 | $51 | $47 | $32–$65 | 6 | 32% |
| Standard | no | consistency | $2,000 / $1,500 | $2,000 / $600 | $2,000 | 28% | 2.2 | $91 | $229 | $115 | $121 | $3 | $98–$133 | 10 | 33% |
| Standard | no | standard | $2,000 / $1,500 | $150 / $600 | $2,000 | 28% | 2.2 | $91 | $203 | $92 | $94 | $49 | $30–$139 | 5 | 34% |
| Standard | yes | consistency | $1,000 / $1,500 | $1,000 / $600 | $2,000 | 23% | 5.5 | $84 | $173 | $72 | $76 | $7 | $58–$80 | 8 | 33% |
| Standard | yes | standard | $1,000 / $1,000 | $1,000 / $600 | $2,000 | 22% | 6.1 | $82 | $164 | $65 | $68 | $1 | $50–$74 | 7 | 31% |

## Reading

A coin flip can net more than the fees: a Combine is cheap to lose, and an XFA's losses are Topstep's, so the payouts
are a free option on the swings. The plans that pay risk most of the Combine's $2,000 limit in a day to pass (or
fail) in 2–3 days, then trade the XFA with a stop larger than the target. Payouts per XFA are small (about 0.6 on
average): after the first one the limit is $0 with half the balance left.

- **Standard plan beats No Activation Fee** at these pass rates: $49 a month plus $149 on the ~26% that pass is
  less than $95 a month (No Activation Fee wins only above a ~31% pass rate per month).
- **The DLL costs more than its doubled caps return:** the caps bind only when half the balance tops $2,000, which
  a zero-edge XFA rarely reaches, while the $1,000 daily cap slows the Combine.
- **Consistency vs Standard path:** about the same.

**Topstep forbids account stacking** ("trading aggressively until you hit the limit in one account, then switching
to another and repeating") and keeps the right to reject profit claims. The Combine side of these plans is close to
that description.

Not modeled: Back2Funded, the 5-XFA cap, Topstep moving a trader to Live (where bots aren't allowed).
