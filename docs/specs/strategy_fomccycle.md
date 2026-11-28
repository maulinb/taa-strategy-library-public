# Algorithm Strat — FOMC even-week cycle (fomccycle)

**Source:** Anna Cieslak, Adair Morse, and Annette Vissing-Jorgensen,
Journal of Finance, 2019, "Stock Returns over the FOMC Cycle."
The implementation follows the CFA Institute summary by Clifford S. Ang,
14 May 2020:
https://rpc.cfainstitute.org/research/cfa-digest/2020/05/dig-v50-n5-2
The Journal of Finance PDF was not obtainable. Read 2026-11-08.
**Code:** `strategy_fomccycle.py`
**Status:** promoted 2026-11-10 as a labeled SPY reconstruction. Partial
on 1994–2016. **2017–2022 reverses the even-week edge** (see §7). The
algorithm was not changed on promotion.

## 1. The bet

Even-numbered weeks of the scheduled FOMC cycle earn the equity premium.
Odd weeks earn the T-bill. Week 0 is trading-day offsets -1 through 3
around the announcement. Later weeks are blocks of five sessions. This
is not "the day before the meeting."

## 2. Universe

SPY is the registry equity ticker, and the price load uses
`self.tickers`. The earn-date frame is built with the column literals
`SPY` and `CASH`. Those strings match the registry. Odd weeks earn
lagged DTB3/252. The meeting list is `data/fomc_dates.csv`, scheduled
rows only. Two dates in that file are emergency cuts stored with
`scheduled=1` because the file has no `scheduled=0` rows: 2020-03-03
and 2020-03-15. They are excluded in code. That exclusion is a calendar
fact, not a price.

## 3. Panel contract

`prices_daily` supplies SPY. DTB3 is a column on the panel or the FRED
cache. B columns are SPY and CASH. The earn-date book is long SPY on
the requested weeks and in cash otherwise. `decision_before_earn`
moves that book onto the prior session, so the decision at close t is
the book that earns session t+1. The runner then shifts once and lands
on the calendar day. Days before the first meeting's day -1 earn
nothing: their week index is NaN, not a flat position. The last
session has no following session and stays NaN.

## 4. Signal

Day 0 is the announcement date if it is a SPY session, otherwise the
next SPY session. Offset is the number of SPY sessions from day 0.
`week = (offset + 1) // 5` for offset >= -1. Even means the week index
is even. The cycle runs from day -1 through the session before the next
meeting's day -1.

## 5. Modes

1994-2016 even weeks: CAGR 14.31%, Sharpe 1.007, MaxDD -25.23%, growth $21.37. Full sample runner calendar CAGR 11.75%, Sharpe 0.84, MaxDD -25.23%. Not `strategy_prefomc.py` and not `strategy_2ytrend.py`. PDF: docs/literature/cieslak_2019_fomccycle/cieslak-morse-vissing-jorgensen-2019-fomc-cycle.pdf (author draft, Feb 12, 2018).
| Mode | Side | Role |
|---|---|---|
| `even_spy` | even weeks long SPY, odd weeks T-bills | Headline. |
| `odd_spy` | the complement | The paper's weak leg. A control. |

## 6. What this is not

`strategy_prefomc.py` is Lucca and Moench (2015): long SPY on the
announcement day, and in one mode also the day before. It does not hold
for a week. `strategy_2ytrend.py` is a 12-month rate of change on a
2-year note proxy. That post has no meeting calendar. This file is the
even-week cycle. Not folded into either.

## 7. Results

SPY plus lagged DTB3. Growth is the compounded wealth of $1.

| Window | CAGR | Sharpe | Max DD | Growth |
|---|---:|---:|---:|---:|
| Even, 1994–2016, 252-session | 14.31% | 1.007 | -25.23% | $21.37 |
| Published even, 1994–2016 | — | 0.92 | — | $15.22 |
| Odd, same window, ours | — | — | — | $0.58 |
| Published odd | — | — | — | $0.51 |
| SPY, same window | — | — | — | $7.34 vs published $7.68 |
| Full even sample, runner print | 11.75% | 0.84 | -25.23% | — |
| Even, 2017–2022 | 3.91% | 0.331 | — | ordering reverses |
| Odd, 2017–2022 | 8.43% | 0.688 | — | odd beats even |

### 2017–2022 reversal

This is the result to read before treating the 1994–2016 ordering as a
live edge. On the validation cache, even weeks from 2017 through 2022
earn CAGR 3.91% and Sharpe 0.331. Odd weeks in the same slice earn
CAGR 8.43% and Sharpe 0.688. Even no longer beats odd, and even no
longer beats a full-time equity hold. The file keeps the published
rule anyway: the reversal is a property of the sample after the paper,
not a bug in the week index. Promotion does not drop the even-week
mode and does not retune the week boundaries to the later slice.

Verdict: partial on 1994–2016. The direction matches and the dollar
growth is higher than the paper. After 2016 the even-week edge does
not survive. SPY is not the Ken French market excess return, so an
exact dollar match was not expected.

## 8. Deviations

D1 SPY total return versus French excess market. D2 DTB3/252 versus
French RF. D3 Weeks past offset 33 stay on the five-session grid instead
of being dropped. D4 No costs. D5 The full sample includes post-2016.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against
`docs/literature/cieslak_2019_fomccycle/source.md` (CFA summary; the
Journal of Finance PDF was not obtainable) and
`strategy_fomccycle.py` (the sandbox path at review time).

Verdict: **PASS.** Keep as a partial, with the post-2016 reversal in
the SOURCE section. Not promoted.

Promotion (2026-11-10): approved, with the 2017–2022 reversal written
in §7. The week index and the SPY/DTB3 reconstruction were not changed.

Findings:

1. Week index `(offset + 1) // 5` for offset >= -1 reproduces the
   summary's blocks: offsets -1..3 are week 0, 9..13 are week 2,
   19..23 are week 4, 29..33 are week 6. The cycle ends the session
   before the next meeting's day -1 (`ann[i+1] - 2`). Confirmed.
2. `decision_before_earn` places the earn-date book on the prior
   session. The runner's shift puts the position back on the calendar
   day. Days outside a cycle stay NaN rather than invested. Confirmed.
3. Modes `even_spy` and `odd_spy` match the registry. The weight
   columns are the literals `SPY` and `CASH`, equal to the registry
   equity role. Not in this review's ticker pass. Nice-to-have.
4. 2020-03-03 and 2020-03-15 are excluded because the file marks them
   scheduled. That matches the source note. Not a price lookahead.
5. D3 (weeks past offset 33 stay on the five-session grid) is a real
   divergence from a reading that would drop those days. It is
   disclosed. Not changed: the summary's even-week premium is the
   five-session grid, and dropping the tail would move results.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `FOMCCYCLE_MODE_REGISTRY` |
| Calendar | `scheduled_meetings`, `week_index` |
| Decision | `decision_before_earn` |
| Entry | `FomcCycle.run_daily_direct` |
| Test | `test_fomc_week_index` |

The test uses a single meeting on 2024-01-31 and checks that day -1 and
day 0 are week 0 and that offset 4 is week 1. The price load uses
`self.tickers`. The weight columns are the literals SPY and CASH.
Emergency dates 2020-03-03 and 2020-03-15 are the only hardcoded dates,
and they are exclusions from a file that mismarks them as scheduled.
