# SMT divergence, NQ vs ES (2016-2026)

`python scripts/smt_scan.py` (about 90 s); every event in `smt_events.csv` (git-ignored size permitting). An event is
the first minute either market trades past a reference high or low inside its window; it's an SMT divergence when
the other market hasn't traded past its own level within `lag` minutes. From the open after the lag, the table
fades NQ (short after a high sweep, long after a low one) to 16:00, per MNQ after $1.22 and a tick. Back-adjusted
prices. References: prior day 09:30-16:00 high/low (swept 09:30-15:00), overnight 18:00-09:30 (swept 09:30-12:00),
London 02:00-05:00 (swept 08:00-12:00), previous hour (swept in the next hour, 10:00-15:00). **33 groups tested.**

| reference | lag (min) | event | events | fade NQ to 16:00 | t | 2016-24 / 2025+ | green years | NQ back inside at 16:00 |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| London | 5 | SMT: ES swept, NQ failed | 1029 | $+4.0 | +0.5 | $+4.0 / $+3.8 | 7/11 | 59% |
| London | 5 | SMT: NQ swept, ES failed | 1432 | $-6.7 | -0.7 | $-5.9 / $-11.0 | 4/11 | 52% |
| London | 5 | both swept (no SMT) | 1904 | $-5.2 | -0.4 | $-3.0 / $-14.1 | 5/11 | 45% |
| London | 15 | SMT: ES swept, NQ failed | 826 | $-0.1 | +0.1 | $+2.6 / $-13.0 | 7/11 | 61% |
| London | 15 | SMT: NQ swept, ES failed | 1190 | $-11.1 | -1.2 | $-9.2 / $-23.1 | 4/11 | 53% |
| London | 15 | both swept (no SMT) | 2349 | $-0.6 | +0.2 | $-1.8 / $+4.2 | 5/11 | 46% |
| London | 30 | SMT: ES swept, NQ failed | 680 | $-0.6 | +0.1 | $-0.8 / $+0.5 | 8/11 | 63% |
| London | 30 | SMT: NQ swept, ES failed | 995 | $-11.3 | -1.2 | $-13.2 / $+2.2 | 3/11 | 54% |
| London | 30 | both swept (no SMT) | 2689 | $-0.8 | +0.1 | $-0.4 / $-2.2 | 7/11 | 46% |
| overnight | 5 | SMT: ES swept, NQ failed | 776 | $+18.2 | +1.8 | $+19.1 / $+14.0 | 7/11 | 65% |
| overnight | 5 | SMT: NQ swept, ES failed | 1374 | $-11.7 | -1.4 | $-6.9 / $-38.9 | 3/11 | 51% |
| overnight | 5 | both swept (no SMT) | 1123 | $-22.0 | -2.1 | $-13.8 / $-57.1 | 2/11 | 46% |
| overnight | 15 | SMT: ES swept, NQ failed | 605 | $+16.5 | +1.5 | $+13.5 / $+29.7 | 7/11 | 70% |
| overnight | 15 | SMT: NQ swept, ES failed | 1134 | $-12.0 | -1.3 | $-9.6 / $-26.2 | 4/11 | 52% |
| overnight | 15 | both swept (no SMT) | 1534 | $-13.3 | -1.5 | $-8.8 / $-33.6 | 4/11 | 46% |
| overnight | 30 | SMT: ES swept, NQ failed | 507 | $+8.0 | +0.8 | $+9.4 / $+1.6 | 7/11 | 73% |
| overnight | 30 | SMT: NQ swept, ES failed | 961 | $-8.3 | -0.9 | $-10.7 / $+8.0 | 4/11 | 55% |
| overnight | 30 | both swept (no SMT) | 1805 | $-12.8 | -1.6 | $-4.3 / $-49.4 | 4/11 | 46% |
| previous hour | 5 | SMT: ES swept, NQ failed | 3743 | $+1.4 | +1.0 | $+0.8 / $+4.0 | 8/11 | 64% |
| previous hour | 5 | SMT: NQ swept, ES failed | 3666 | $-6.6 | -1.5 | $-7.4 / $-2.5 | 2/11 | 50% |
| previous hour | 5 | both swept (no SMT) | 7346 | $-7.4 | -2.1 | $-6.0 / $-13.3 | 4/11 | 47% |
| previous hour | 15 | SMT: ES swept, NQ failed | 2723 | $-1.4 | +0.1 | $-1.6 / $-0.1 | 7/11 | 67% |
| previous hour | 15 | SMT: NQ swept, ES failed | 2667 | $-5.6 | -1.1 | $-8.5 / $+10.8 | 3/11 | 53% |
| previous hour | 15 | both swept (no SMT) | 9354 | $-5.8 | -1.8 | $-4.7 / $-10.6 | 3/11 | 47% |
| prior day | 5 | SMT: ES swept, NQ failed | 730 | $+21.3 | +2.2 | $+14.2 / $+53.3 | 9/11 | 74% |
| prior day | 5 | SMT: NQ swept, ES failed | 884 | $-15.1 | -1.5 | $-20.0 / $+10.5 | 3/11 | 46% |
| prior day | 5 | both swept (no SMT) | 1459 | $-10.9 | -1.1 | $-6.2 / $-30.1 | 5/11 | 36% |
| prior day | 15 | SMT: ES swept, NQ failed | 613 | $+25.3 | +2.5 | $+19.1 / $+52.9 | 9/11 | 78% |
| prior day | 15 | SMT: NQ swept, ES failed | 766 | $-18.5 | -1.8 | $-22.0 / $+1.5 | 3/11 | 48% |
| prior day | 15 | both swept (no SMT) | 1694 | $-6.5 | -0.7 | $-4.7 / $-13.9 | 6/11 | 37% |
| prior day | 30 | SMT: ES swept, NQ failed | 541 | $+24.3 | +2.3 | $+21.5 / $+37.3 | 9/11 | 81% |
| prior day | 30 | SMT: NQ swept, ES failed | 681 | $-22.6 | -2.2 | $-20.9 / $-31.6 | 3/11 | 50% |
| prior day | 30 | both swept (no SMT) | 1850 | $-7.5 | -0.9 | $-5.6 / $-15.3 | 4/11 | 37% |

## Reading

- **SMT divergence matters, but which market fails matters most.** When **ES** takes the prior day's high (low) and
  **NQ fails to**, fading NQ to 16:00 made +$21 to +$25 per MNQ trade at every lag (t 2.2-2.5), 9/11 years green,
  +$14-21 before 2025 and +$37-53 since; about 55-70 events a year. The bearish side (ES above the prior high, NQ not)
  is stronger (+$36 vs +$15 at a 15-minute lag). The overnight high/low shows the same at a 5-15 minute lag (+$16-18,
  7/11 years).
- **When NQ takes the level and ES fails, NQ keeps going:** fading it loses $11-23. Read together: trade NQ in the
  direction of its relative strength against ES at the sweep.
- **When both take the level (no divergence), it tends to continue** for the overnight high/low (+$10-19 per trade
  going with it, 7-9/11 years) and the previous hour (+$2-4, t ~2).
- Caveats: 33 groups, and 2024 alone is about half of the prior-day profits; no stop is modeled (held to 16:00).
