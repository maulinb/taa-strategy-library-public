# Algorithm Strat — Seasonal momentum / low-volatility tilt (seasmlv)

**Source:** Nasdaq Dorsey Wright research note, 5 November 2026.
URL: https://dorseywright.nasdaq.com/research/bigwire/2026/11/05/11-05-2026/ndw-prospecting-seasonal-switching-with-momentum-and-low-volatility
No PDF. The note is HTML. Read 2026-11-08.
**Code:** `research/sandbox/sandbox_strategy_seasmlv.py`
**Status:** sandbox only. Logged in `research/sandbox/REJECTED.md` as an
honest negative. Not promoted.

## 1. The bet

November through April, hold 70% momentum and 30% low volatility.
May through October, hold 30% momentum and 70% low volatility. The
note uses PDP and DVOL. It does not publish a CAGR.

## 2. Universe

PDP and DVOL, from the mode registry. Live ETF history only. PDP starts
2007-03-01. DVOL starts 2018-10-18. The common sample starts once both
have a print. No backfilled index.

## 3. Panel contract

Supplied `prices_daily` must contain PDP and DVOL. `None` loads the
names on `self.tickers` from `litscan_20261108_prices.csv` via
`ensure_cache`. No FRED series. B columns are PDP and DVOL. The weight
builder writes those two symbols as column literals; they equal the
registry values `momentum=PDP` and `lowvol=DVOL`. Weights sum to 1 on
decision dates. Under `reset=seasonal`, days before the first April or
October month-end stay NaN. Under `reset=monthly` the first target is
the first month-end that can name the following month, and days before
that month-end stay NaN. No zero-fill.

## 4. Signal

The mix is a calendar. It does not look at returns. The decision date
is a month-end. The mix that is set at that close is the mix of the
following month, so the October close sets the November 70/30 and the
April close sets the May 30/70. `reset=seasonal` trades only at the
April and October month-ends. `reset=monthly` restates the mix at
every month-end.

## 5. Portfolio

Between decision dates the headline drifts. B on date t is the weight
after t's return and after any target dated t. The runner applies that
weight to t+1. That matches a buy-and-hold between the two seasonal
switches. No costs.

## 6. Modes

| Mode | Schedule | Reset | Role |
|---|---|---|---|
| `switch_drift` | published 70/30 | seasonal | Headline. Drift between April and October. |
| `switch_monthly` | published 70/30 | monthly | Same mix, reset every month-end. Not in the note. |
| `reversed_drift` | reversed 30/70 | seasonal | The calendar flipped. A negative control inside the file. |
| `static_7030` | always 70/30 | monthly | No season. |
| `static_5050` | always 50/50 | monthly | The naive blend. |
| `pdp_hold` | 100% PDP | monthly | Buy and hold the momentum ETF. |

## 7. Results

Common PDP/DVOL sample, 2018-11-01 to 2026-11-06. 252-session stats
on the runner formula. The calendar-year print matches these CAGRs to
a tenth of a point on this window.

| Book | CAGR | Sharpe | Max DD |
|---|---:|---:|---:|
| `switch_drift` | 9.82% | 0.569 | -35.61% |
| `pdp_hold` | 11.57% | 0.576 | -34.70% |
| `static_5050` | 10.70% | 0.618 | (see the run) |
| `reversed_drift` | 11.45% | (see the run) | (see the run) |

The published tilt lost to holding PDP and to 50/50. The reversed
calendar did better than the published one on this short live-ETF
sample. No published number to match. Verdict: honest negative.

## 8. Deviations

D1 Live ETFs only, so the sample starts in November 2018. D2 Drift
versus a monthly reset is a separate mode because the note does not
say whether the book is rebalanced inside the season. D3 No costs.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against
`docs/literature/ndw_2026_seasmlv/source.md` (HTML; no PDF) and
`research/sandbox/sandbox_strategy_seasmlv.py`.

Verdict: **PASS.** The article's tilt failed its own controls on the
live ETFs. Kept as the negative record. Do not promote.

Findings:

1. The six modes match the registry, including the reversed calendar
   and the three static controls. The note only states the 70/30
   seasonal mix and does not say whether weights reset inside the
   season. `switch_drift` drifts; `switch_monthly` resets. That split
   is the right disclosure. Confirmed.
2. The October month-end target is the November 70/30, and the April
   month-end target is the May 30/70, because the mix is taken from
   the next session's month. The unit test on 2019-10-31 and
   2019-04-30 checks that. Confirmed in `target_weights`.
3. The panel-contract sentence that every mode stays NaN until the
   first April or October switch was wrong for monthly and static
   modes. Corrected. Blocks-reimplementation for those modes; closed.
4. `drifted_decision_weights` stores the end-of-day mix after the
   day's return and after any target dated that day. The runner's one
   shift applies it to the next session. Confirmed against the helper.
5. Column literals `PDP` and `DVOL` equal the registry. Not in this
   review's ticker pass. Nice-to-have. No result change.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `SEASMLV_MODE_REGISTRY` |
| Calendar | `target_weights`, `_mix` |
| Drift | `drifted_decision_weights` |
| Entry | `SeasMLV.run_daily_direct` |
| Test | `test_seasmlv_november_and_may_mix` |

The test checks that the 2019-10-31 row is 70% PDP and 30% DVOL, and
that 2019-04-30 is 30% PDP. That is the "October close sets November"
rule. PDP and DVOL come from the mode's ticker dict.
