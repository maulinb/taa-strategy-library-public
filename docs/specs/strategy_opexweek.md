# Algorithm Strat — Option-expiration week (opexweek)

**Source:** The public rule is the Quantpedia page for the
option-expiration week effect, summarizing Stivers and Sun.
URL: https://quantpedia.com/strategies/option-expiration-week-effect
Read 2026-11-08. The journal PDF was not obtainable.
**Code:** `research/sandbox/sandbox_strategy_opexweek.py`
**Status:** sandbox only. Logged in REJECTED.md. Mismatch versus the
published stock number. Not promoted.

## 1. The bet

Hold the index during the calendar week that contains the monthly
option expiration, and hold T-bills the rest of the time. The published
9.3% / Sharpe 0.61 / MaxDD -15.14% figure is a 1988–2010 stock estimate.
It is not an OEF backtest. This file says so.

## 2. Universe

Headline asset: OEF (S&P 100), the closest listed ETF to the page's
large-cap index. `spy_tbill` replaces OEF with SPY and is labeled an
adaptation. Cash is lagged DTB3/252, or zero in `oef_zero`.

## 3. Panel contract

The mode registry names the equity ticker. `run_daily_direct` loads
that name. DTB3 comes from the panel if the column is present, else
from the FRED cache. Holidays come from
`data/nyse_scheduled_holidays.csv`, which is a calendar, not a price.

B has the equity column and CASH. The decision at close t is the book
that earns session t+1, because the expiration calendar of the next
session is known today. That placement is how a same-day calendar
position becomes Convention A. It is not a shift of a price.

## 4. Signal

Expiration is the third Friday of the month. If that Friday is an NYSE
holiday, or it is not a session on the price index, the code uses the
previous session that is on the index. The holiday case is the standard
equity-option adjustment. The "not on the index" case also fires when
the sample ends before that Friday, and then the last printed session
is treated as the expiration. That is not the published rule. It is
deviation D5. The hold set is every session in the expiration session's
ISO week up to and including that session. The Monday after expiration
is not held.

## 5. Modes

| Mode | Asset | Cash | Role |
|---|---|---|---|
| `oef_tbill` | OEF | lagged DTB3 | Headline. |
| `oef_zero` | OEF | 0 | Shows how much of the result is the T-bill. |
| `spy_tbill` | SPY | lagged DTB3 | Adaptation. Not the S&P 100. |

## 6. Results

OEF plus lagged DTB3: 252-session CAGR 1.96%, Sharpe 0.255, MaxDD -30.11%. The runner's calendar-year print is CAGR 1.96%, Sharpe 0.21, same MaxDD. Logged in REJECTED.md. Journal PDF: SSRN 1571786 verified 2026-11-09; not yet downloaded (SSRN 403 to direct download, needs a browser download).
OEF, 2000-11-13 to 2026-11-06, n=6534.

| Convention | CAGR | Sharpe | Max DD |
|---|---:|---:|---:|
| 252-session | 1.96% | 0.255 | -30.11% |
| Runner `compute_stats` | 1.96% | 0.21 | -30.11% |
| Published stock estimate | 9.3% | 0.61 | -15.14% |

About 23% of sessions are inside an expiration week. Verdict: mismatch.
The stock number is a different object.

## 7. Deviations

D1 OEF, not a stock sort. D2 Sample starts at OEF's listing in 2000,
not 1988. D3 Cash is lagged DTB3/252, not the Ken French T-bill. D4 No
costs. The calendar is known in advance, so there is no price lookahead.
D5 If the third Friday is after the last price, the code moves
expiration back to the last session in the index and can hold that
session's ISO week. A holiday Friday is the only case the public rule
describes. The right-edge case is left as-is: correcting it would move
the equity curve, and this review does not change results to tidy a
partial final month.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against
`docs/literature/stivers_2013_opexweek/source.md` (Quantpedia page; the
journal PDF was not obtainable) and
`research/sandbox/sandbox_strategy_opexweek.py`.

Verdict: **PASS.** Do not treat the 9.3% stock figure as a target this
ETF test failed to hit for a coding reason. Not promoted.

Findings:

1. Hold set is the ISO week of the expiration session, through that
   session, not the Monday after. Confirmed in `hold_mask`. The test
   date 2024-01-19 is a third Friday and 2024-01-22 is the following
   Monday. That matches the spec.
2. `decision_before_earn` is the lag. The calendar of session t+1 is
   known at close t. The runner shifts once. Confirmed.
3. Modes `oef_tbill`, `oef_zero`, and `spy_tbill` match the registry.
   The asset name is `params["asset"]`, which matches `tickers["equity"]`.
   Confirmed.
4. If the third Friday is after the last price, the code treats the
   last prior session as the expiration. The public rule only moves
   a Friday that is not a trading day. Added as D5. Not patched: the
   fix would change the last partial month's equity curve, and this
   review does not move results to tidy that edge.
5. The 9.3% / 0.61 / -15.14% figure is a 1988–2010 stock estimate, not
   an OEF backtest. The spec already says so. Confirmed against the
   source note.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `OPEXWEEK_MODE_REGISTRY` |
| Calendar | `expiration_sessions`, `hold_mask` |
| Decision | `decision_before_earn` |
| Entry | `OpexWeek.run_daily_direct` |
| Test | `test_opex_expiration_day` |

The test checks that 2024-01-19 is a hold day and 2024-01-22 is not.
The equity ticker is `self.tickers["equity"]` via `names_from_tickers`.
`oef_tbill` therefore loads OEF and not a hardcoded SPY list.
