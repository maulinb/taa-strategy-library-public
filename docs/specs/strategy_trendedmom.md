# Algorithm Strat — Trended momentum (trendedmom)

**Source:** Cai, Li, and Keasey, summarized by Larry Swedroe at Alpha
Architect, 3 May 2024.
URL: https://alphaarchitect.com/momentum-and-the-clarity-of-the-trend/
The journal PDF was not obtainable. Read 2026-11-08.
**Code:** `research/sandbox/sandbox_strategy_trendedmom.py`
**Status:** sandbox only. Mismatch versus the broad-US number. Logged
in REJECTED.md. Not promoted.

## 1. The bet

Among stocks with strong 12-1 momentum, prefer the ones whose price
path was a straight line. The published broad-US equal-weight
high-clarity winner-minus-loser is about 11.34% annualized. This file
is the S&P 500 point-in-time adaptation, which is a different universe.

## 2. Universe

Point-in-time S&P 500 members on the signal date.
`data.investable_universe.members_on`: added on or before the date,
removed strictly after. Adjusted closes from
`data/litscan_sp500_ohlcv.parquet`, built by
`data/pull_litscan_sp500.py`. That builder raises if Yahoo and FMP
leave names missing, unless `LITSCAN_ALLOW_PARTIAL=1` is set. The
existing research cache was built before that gate and is missing 415
of 1177 historical names. FMP returned HTTP 429 and filled none.
The list is `docs/notes/litscan_sp500_yahoo_missing.txt`, not under
`docs/literature`.

## 3. Panel contract

`prices_daily is None` loads the parquet through `ensure_cache` and
uses the close field. A supplied frame must already be a wide close
panel (date index, ticker columns). B is the average of the active
cohorts' long and short weights. A name with no print contributes
nothing in the runner sum. The earlier -6.67% long-short figure
dropped those names and renormalized the leg. That is a different
calculation. The runner number does not renormalize.

Cohorts are set at the signal close and the runner starts them the
next session. They run through month-end m+6. Overlapping cohorts are
averaged. No borrow fee.

## 4. Signal

Signal month m, the last trading day of the month. Momentum is
P(m-1) / P(m-13) - 1, so the last return month is skipped. Clarity is
the R-squared of daily price on a time index over the sessions after
m-13 through m-1. Non-finite prices are dropped before the regression,
so the time index counts remaining observations rather than calendar
gaps. At least 200 finite observations are required. Momentum quintile
4 (winners) and 0 (losers) are each split by clarity. Quintile labels
come from `qcut` on `rank(method="first")`, five bins, 0 the lowest.
The long leg is high-momentum and high-clarity. The short leg is
low-momentum and high-clarity. A month with fewer than 50 finite
names, or a momentum quintile with fewer than 5 names, forms no
cohort. The long-short book puts +1/2 on the long leg and -1/2 on the
short leg, equal weight inside each leg, so the two legs are dollar
neutral. Cohorts are averaged. Rebalance is monthly. The cohort is
known at the signal close and `decision_weights` places it on the
prior row of B, so the runner's one shift starts it the next session
and carries it through month-end m+6 inclusive.

## 5. Modes

| Mode | Book | Role |
|---|---|---|
| `ls_ew` | long winners, short losers, equal weight, dollar neutral across the two legs | Headline adaptation. |
| `longonly_ew` | long winners only | Separates the short leg. |

## 6. Results

1997-03-03 to 2026-11-06. Runner `compute_stats`.

| Book | CAGR | Sharpe | Max DD |
|---|---:|---:|---:|
| `ls_ew` | -2.57% | -0.20 | -72.24% |
| `longonly_ew` | 11.18% | 0.51 | -52.93% |
| Published broad-US high-clarity WML | about 11.34% | — | — |

The long-only winners look like a plain large-cap momentum book. The
long-short does not reproduce 11.34%. The earlier -6.67% / -94.9% pair
was the renormalized-leg version. Verdict: mismatch. The universe and
the missing 415 names are disclosed. They are not a silent success.

## 7. Deviations

D1 S&P 500 point-in-time, not broad US. D2 415 names absent after a
429 from FMP. D3 No borrow cost. D4 Equal weight, not value weight.
D5 The runner does not renormalize a leg when today's close is missing.

Long-short runner: CAGR -2.57%, Sharpe -0.20, MaxDD -72.24%. Long-only: CAGR 11.18%, Sharpe 0.51, MaxDD -52.93%. The earlier -6.67% long-short figure dropped names with no print that day and renormalized the leg. The runner skips a missing print instead. Logged in REJECTED.md. Journal PDF: SSRN 4740445 verified 2026-11-09; not yet downloaded (SSRN 403 to direct download, needs a browser download).
## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against
`docs/literature/cai_2024_trendedmom/source.md` (Alpha Architect
summary; the journal PDF was not obtainable) and
`research/sandbox/sandbox_strategy_trendedmom.py`.

Verdict: **PASS.** Mismatch versus the published broad-US figure.
Kept and logged. Do not promote.

Findings:

1. Momentum is P(m-1)/P(m-13)-1. Clarity is the R-squared of price on
   a time index over that window, minimum 200 finite observations.
   Gaps are dropped before the regression, so the clock is the count
   of prints. The summary does not mention gaps. Disclosed in the
   signal section. Not a bug relative to a complete price panel.
2. Quintiles are `qcut` on ranks, labels 0..4. Long is momentum 4 and
   clarity 4. Short is momentum 0 and clarity 4. A month with fewer
   than 50 names, or a momentum quintile with fewer than 5 names,
   forms no cohort. Confirmed in `_cohorts`.
3. Modes `ls_ew` and `longonly_ew` match the registry. The long-short
   legs are +1/2 and -1/2, equal weight inside the leg, cohorts
   averaged. Confirmed in `decision_weights`.
4. The cohort that earns day t was chosen at the prior close:
   `decision_weights` shifts the earn-date book back one row, and the
   runner shifts once. Hold runs through month-end m+6 inclusive.
   Confirmed. The panel is not trimmed before the sort; months that
   fail the sample gates simply form no cohort.
5. A missing close contributes nothing in the runner sum and the leg
   is not renormalized. That is why the runner number is not the old
   -6.67% figure. Confirmed against `runner_simple_returns`
   (`min_count=1`, NaNs skipped, weights left as written).
## Implementation map

| Piece | Where |
|---|---|
| Registry | `TRENDEDMOM_MODE_REGISTRY` |
| Cohorts | `_cohorts` |
| Weights | `decision_weights` |
| Entry | `TrendedMom.run_daily_direct` |
| Builder | `data/pull_litscan_sp500.py` |

`main()` no longer mentions `research/sandbox/_pull_litscan_sp500.py`.
That path was removed. FMP names, when a pull is allowed to fill them,
are on `data_loader.LAST_FMP_FILLED` and printed by `fmp_report()`.
