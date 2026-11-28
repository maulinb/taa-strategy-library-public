# Algorithm Strat — Risk-budgeted mean-variance (rbmv)

**Source:** Riva, Targino, and Freitas Paulo da Costa, 6 April 2025.
Conference page: https://doity.com.br/anais/25ebfin/trabalho/438378
PDF, one copy: `docs/literature/riva_2025_rbmv.pdf`.
**Code:** `research/sandbox/sandbox_strategy_rbmv.py`
**Status:** sandbox only. ETF adaptation. Mismatch versus CRSP Table 2.
Logged in REJECTED.md. Not promoted.

## 1. The bet

Raise a return floor without lifting a volatility cap. Definition 3
minimizes variance of nonnegative exposures subject to a risk-budget
entropy constraint, a return floor, and a volatility cap. Weights are
the normalized exposures. If the written cap is below the attainable
minimum variance, this build holds cash. It does not lift the cap.

## 2. Universe

Nine sector ETFs, from the mode registry: XLB, XLE, XLF, XLI, XLK, XLP,
XLU, XLV, XLY. Not the paper's CRSP top 50 by market cap. There is no
point-in-time top-50 market-cap file in this repo that matches the
paper's sample. Pretending the sectors are that sample would be a
different paper.

## 3. Panel contract

`prices_daily` is the nine closes. `None` loads them from the price
cache via the names on `self.tickers`. Infeasible cohorts earn lagged
DTB3 through a CASH column. Moments use the prior two calendar years
of daily simple returns ending on the formation close, and the window
must contain at least 400 returns. A shorter window abstains. The
solver is CLARABEL. A solver failure abstains. It does not fall back
to equal weight (§8.6). The full panel is kept. The two-year window
is taken inside the formation loop, not by trimming the panel first.

## 4. Program

Each last trading day of the month, on the trailing window: annualized
mean and covariance (`* 252` on daily simple returns). The paper forms
on the first trading day of the month. This file uses the month-end
close. That is deviation D5. Minimum-variance long-only portfolio, then
`sigma_max = min(sigma_min + 0.02, 0.20)`. If that cap is below
`sigma_min`, abstain. Otherwise maximize return subject to the cap to
get `mu_mv`. `mu_min = min(mu_mv - 0.05, cap)` with cap 0.10
(conservative) or 0.20 (greedy). Then Definition 3 with equal risk
budget `b_i = 1/N` (N is 9 here, 50 in the paper) and exposure floor
`v_i >= 1e-4` so the log is defined. A covariance ridge of `1e-8` is
added before the Cholesky factor. The cohort is held 12 month-ends and
drifted. Overlapping cohorts are equal-weighted. B at the formation
close is the new cohort's mix, and later days store the drifted
end-of-day mix so the runner's one shift matches the cohort return.
The first session of a cohort is the session after the formation close.

## 5. Modes

| Mode | mu_min cap | Role |
|---|---:|---|
| `conservative` | 0.10 | Headline. Table 2's conservative column, on the wrong universe. |
| `greedy` | 0.20 | The paper's other column. Same universe limitation. |

## 6. Results

Nine sector ETFs, 1999-01-04 to 2026-11-06. The 20% cap was not lifted.
Infeasible months are cash.

| Book | CAGR | Vol | Sharpe | Max DD |
|---|---:|---:|---:|---:|
| `conservative`, 252-session | 8.68% | 16.01% | 0.600 | -48.46% |
| `conservative`, runner print | 8.66% | — | 0.54 | -48.45% |
| `greedy`, earlier run | 8.68% | 16.07% | 0.598 | -48.50% |
| Table 2 conservative, CRSP top 50 | 10.29% | 15.98% | 0.86 | — |

316 formations solved, 19 were short windows, 0 had the cap below
minimum variance on this ETF sample. Verdict: mismatch. The volatility
is close. The Sharpe is not. The universe is the reason to say so,
not a bug to patch by lifting the cap.

## 7. Deviations

D1 Nine ETFs, not CRSP top 50, 1990–2022. D2 Yahoo adjusted closes.
D3 Infeasible months earn DTB3, and the cap is not lifted. D4 No costs.
D5 Formation is the last trading day of the month. The paper selects
the top 50 names and estimates moments at the first trading day.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against `docs/literature/riva_2025_rbmv.pdf`
(Definition 3 and §4.1) and `research/sandbox/sandbox_strategy_rbmv.py`.

Verdict: **PASS.** Mismatch versus Table 2 because the universe is
nine sector ETFs, not the CRSP top 50. Not promoted.

Findings:

1. Definition 3 in the code matches the PDF: minimize `sigma(R(v))`
   subject to `sum b_i log v_i >= 0`, `mu >= mu_min * sum v`, and
   `sigma <= sigma_max * sum v`, then normalize. `b_i = 1/N`. The
   `v_i >= 1e-4` floor and the `1e-8` covariance ridge were missing
   from the spec. Added. Nice-to-have for a reimplementation; the
   floor is required for the log.
2. `mu_min` caps 0.10 and 0.20 and `sigma_max = min(sigma_min+0.02, 0.20)`
   match §4.1 and the mode table. Confirmed. Abstaining when the cap
   sits under minimum variance is the disclosed choice. The PDF does
   not show a lifted cap. Not a bug.
3. The PDF forms portfolios at the start of the month. The code forms
   on the last trading day. Added as D5. Not patched: moving the
   formation day would change the equity curve, and the file is
   already an ETF adaptation rather than the CRSP experiment.
4. B stores the formation weight on the formation close and the
   drifted end-of-day weight afterward, so one runner shift matches
   the cohort return. Cohorts overlap for 12 month-ends and are
   averaged. Confirmed in `compute_returns`.
5. The panel is not trimmed before the signal. Each formation slices
   its own two-year window and abstains below 400 returns. Confirmed.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `RBMV_MODE_REGISTRY` |
| Program | `_rbmv`, `_min_var`, `_max_return`, `formation_weights` |
| Book | `compute_returns` |
| Entry | `RBMV.run_daily_direct` |
| Test | `test_rbmv_toy_weights_sum_to_one` |

The toy test solves Definition 3 on a 2-asset covariance and checks
that weights sum to 1 and are nonnegative. It does not hit the network.
Sector names come from the mode registry.
