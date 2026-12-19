# Fast mean reversion (Carver's Strategy 26), 2016 to Dec 17, 2026

`python scripts/carver_sweep.py`; every run is in `carver_sweep.csv`. Code: `proplab/carver.py` (Bullpen's
MeanReversionLadder and FastMeanReversion, plus Carver's own rules for reference).

**Fills:** 1-minute bars. A limit fills only when a bar trades through it (a tick past), at the limit or a
better open; stops on a touch less a tick; market orders (catch-ups, the flatten, Carver's rebalancing) a
tick. $0.61 a side. Daily closes at 16:00 New York, back-adjusted. Holdout: trading days from 2025.

**Tried:** 45 runs. Bullpen's version (flat every day, as Topstep needs): A 1/2 × stop 1 step / 2 steps / none
× hours 09:30–15:55 or 18:00–15:55, on MES, MNQ, MGC (36). Carver's own rules (held day and night, no
stop): A 1/2/4 on each (9). A is Carver's average position: it holds up to 2A contracts.

## Results (daily P&L; Sharpe annualized from days)

| Market | Version | A | Stop | Hours | Net 2016–24 | Sharpe | Max DD | Worst day | Green yrs (9) | Net 2025+ | Sharpe | Worst day |
|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MES | bullpen | 1 | 1.0 | 09:30-15:55 | -$16,135 | -0.81 | $17,774 | -$1,012 | 2 | -$6,731 | -0.87 | -$1,377 |
| MES | bullpen | 1 | 1.0 | 18:00-15:55 | -$5,643 | -0.23 | $7,693 | -$1,437 | 4 | $3,804 | 0.40 | -$1,165 |
| MES | bullpen | 1 | 2.0 | 09:30-15:55 | -$6,707 | -0.32 | $8,283 | -$1,115 | 4 | -$5,176 | -0.61 | -$2,292 |
| MES | bullpen | 1 | 2.0 | 18:00-15:55 | -$2,298 | -0.09 | $7,767 | -$1,757 | 4 | $4,274 | 0.42 | -$2,087 |
| MES | bullpen | 1 | none | 09:30-15:55 | -$4,915 | -0.22 | $6,491 | -$1,147 | 4 | -$5,459 | -0.60 | -$2,382 |
| MES | bullpen | 1 | none | 18:00-15:55 | $4,160 | 0.15 | $5,824 | -$2,252 | 6 | $5,227 | 0.47 | -$3,047 |
| MES | bullpen | 2 | 1.0 | 09:30-15:55 | -$45,888 | -1.23 | $48,123 | -$1,586 | 0 | -$15,940 | -1.13 | -$2,021 |
| MES | bullpen | 2 | 1.0 | 18:00-15:55 | -$41,269 | -0.91 | $42,335 | -$3,057 | 0 | -$2,213 | -0.13 | -$1,641 |
| MES | bullpen | 2 | 2.0 | 09:30-15:55 | -$49,378 | -1.20 | $52,322 | -$2,267 | 0 | -$13,486 | -0.84 | -$2,936 |
| MES | bullpen | 2 | 2.0 | 18:00-15:55 | -$30,497 | -0.61 | $32,985 | -$3,412 | 2 | $5,370 | 0.28 | -$2,182 |
| MES | bullpen | 2 | none | 09:30-15:55 | -$27,866 | -0.63 | $30,689 | -$2,295 | 1 | -$11,373 | -0.61 | -$4,536 |
| MES | bullpen | 2 | none | 18:00-15:55 | -$12,598 | -0.22 | $16,973 | -$4,367 | 3 | $7,838 | 0.35 | -$6,095 |
| MNQ | bullpen | 1 | 1.0 | 09:30-15:55 | -$16,655 | -0.50 | $22,433 | -$1,307 | 2 | -$22,069 | -1.39 | -$2,728 |
| MNQ | bullpen | 1 | 1.0 | 18:00-15:55 | -$6,688 | -0.17 | $11,147 | -$1,476 | 3 | -$14,738 | -0.71 | -$2,829 |
| MNQ | bullpen | 1 | 2.0 | 09:30-15:55 | -$15,442 | -0.44 | $20,121 | -$1,583 | 2 | -$23,246 | -1.29 | -$4,542 |
| MNQ | bullpen | 1 | 2.0 | 18:00-15:55 | -$3,834 | -0.09 | $10,363 | -$2,330 | 3 | -$5,287 | -0.24 | -$4,808 |
| MNQ | bullpen | 1 | none | 09:30-15:55 | -$7,703 | -0.22 | $16,030 | -$1,583 | 3 | -$23,328 | -1.24 | -$4,767 |
| MNQ | bullpen | 1 | none | 18:00-15:55 | $7,693 | 0.18 | $9,772 | -$2,174 | 5 | -$6,069 | -0.26 | -$5,033 |
| MNQ | bullpen | 2 | 1.0 | 09:30-15:55 | -$71,184 | -1.08 | $73,927 | -$2,793 | 1 | -$26,402 | -0.89 | -$4,549 |
| MNQ | bullpen | 2 | 1.0 | 18:00-15:55 | -$62,285 | -0.82 | $62,707 | -$2,859 | 1 | -$24,040 | -0.62 | -$4,502 |
| MNQ | bullpen | 2 | 2.0 | 09:30-15:55 | -$62,345 | -0.89 | $64,776 | -$2,798 | 1 | -$32,583 | -0.96 | -$6,365 |
| MNQ | bullpen | 2 | 2.0 | 18:00-15:55 | -$50,727 | -0.63 | $52,111 | -$3,395 | 1 | -$20,361 | -0.47 | -$5,979 |
| MNQ | bullpen | 2 | none | 09:30-15:55 | -$44,402 | -0.60 | $50,341 | -$3,420 | 2 | -$34,295 | -0.87 | -$9,364 |
| MNQ | bullpen | 2 | none | 18:00-15:55 | -$22,797 | -0.26 | $38,870 | -$4,450 | 3 | -$93 | -0.00 | -$10,068 |
| MGC | bullpen | 1 | 1.0 | 09:30-15:55 | -$8,425 | -0.57 | $9,742 | -$700 | 3 | -$9,295 | -0.85 | -$1,749 |
| MGC | bullpen | 1 | 1.0 | 18:00-15:55 | -$7,701 | -0.36 | $9,021 | -$880 | 3 | -$7,786 | -0.41 | -$2,342 |
| MGC | bullpen | 1 | 2.0 | 09:30-15:55 | -$11,407 | -0.67 | $12,225 | -$1,164 | 2 | -$15,108 | -1.05 | -$3,164 |
| MGC | bullpen | 1 | 2.0 | 18:00-15:55 | -$14,094 | -0.58 | $15,239 | -$1,288 | 2 | -$16,008 | -0.72 | -$4,164 |
| MGC | bullpen | 1 | none | 09:30-15:55 | -$8,725 | -0.50 | $10,323 | -$1,432 | 3 | -$10,451 | -0.58 | -$4,810 |
| MGC | bullpen | 1 | none | 18:00-15:55 | -$6,701 | -0.27 | $7,846 | -$1,796 | 3 | -$11,591 | -0.50 | -$3,716 |
| MGC | bullpen | 2 | 1.0 | 09:30-15:55 | -$17,661 | -0.64 | $17,817 | -$1,450 | 3 | -$22,861 | -1.23 | -$2,740 |
| MGC | bullpen | 2 | 1.0 | 18:00-15:55 | -$17,386 | -0.43 | $19,860 | -$1,604 | 3 | -$25,602 | -0.72 | -$3,705 |
| MGC | bullpen | 2 | 2.0 | 09:30-15:55 | -$22,805 | -0.75 | $22,961 | -$1,394 | 3 | -$23,978 | -1.04 | -$3,815 |
| MGC | bullpen | 2 | 2.0 | 18:00-15:55 | -$20,759 | -0.47 | $22,317 | -$2,003 | 2 | -$36,700 | -0.94 | -$4,427 |
| MGC | bullpen | 2 | none | 09:30-15:55 | -$23,730 | -0.67 | $23,886 | -$2,749 | 3 | -$29,265 | -0.84 | -$9,621 |
| MGC | bullpen | 2 | none | 18:00-15:55 | -$18,964 | -0.38 | $20,424 | -$3,759 | 2 | -$47,173 | -1.02 | -$7,433 |
| MES | carver | 1 | none | all day and night | -$1,411 | -0.04 | $7,422 | -$2,912 | 4 | $11,579 | 0.95 | -$3,242 |
| MES | carver | 2 | none | all day and night | -$13,281 | -0.21 | $19,084 | -$5,645 | 4 | $12,872 | 0.54 | -$6,485 |
| MES | carver | 4 | none | all day and night | -$51,816 | -0.41 | $57,858 | -$11,336 | 3 | $17,592 | 0.37 | -$12,970 |
| MNQ | carver | 1 | none | all day and night | $3,672 | 0.08 | $8,586 | -$2,948 | 4 | $11,116 | 0.42 | -$5,719 |
| MNQ | carver | 2 | none | all day and night | -$31,783 | -0.33 | $33,909 | -$6,226 | 4 | $10,767 | 0.21 | -$11,441 |
| MNQ | carver | 4 | none | all day and night | -$86,913 | -0.45 | $90,440 | -$12,666 | 0 | $15,429 | 0.15 | -$24,515 |
| MGC | carver | 1 | none | all day and night | -$5,830 | -0.22 | $7,134 | -$2,172 | 2 | -$10,925 | -0.42 | -$4,628 |
| MGC | carver | 2 | none | all day and night | -$17,246 | -0.33 | $18,952 | -$4,180 | 2 | -$43,554 | -0.87 | -$9,256 |
| MGC | carver | 4 | none | all day and night | -$45,987 | -0.45 | $48,732 | -$8,432 | 2 | -$90,008 | -0.89 | -$18,512 |

## What it says

- **Bullpen's version loses on all three markets in almost every setting.** 34 of 36 lose 2016–24. The only
  ones that make money are A 1 with no stop, trading 18:00–15:55 (MES +$4.2k, MNQ +$7.7k over 9 years, Sharpe
  0.15–0.18), and in the holdout MES gains (+$5.2k, 0.47) while MNQ loses (−$6.1k).
- **Carver's own rules don't reproduce his Sharpe here.** On 2016–24 they are about flat on MES and MNQ at A 1
  (Sharpe −0.04 and 0.08) and lose at A 2 and 4, where costs and the minute-bar fills bite. 2025+ is positive
  on both (0.42–0.95 at A 1). Gold loses throughout. Carver's figures (equity median Sharpe 0.54) are hourly
  data from 2013, with a limit filled when the next hour's price is past it; minute bars that need a tick
  through are a harder test.
- **Flat every day costs the most.** RTH-only (09:30–15:55) is the worst on every market: the price rarely
  gets back to a 5-day fair value inside one session, so most contracts leave at the 15:55 flatten.
  Starting at 18:00 helps (the catch-up at 18:00 rebuilds the position, close to holding overnight).
- **The stop hurts.** No stop beats a 1-step stop in 9 of 12 pairs in-sample (all but MGC).
- **The tail is what a prop account can't take.** Worst days of $2–3k at A 1 (one or two micros) against a
  Topstep 50K's $2,000 max loss limit.
