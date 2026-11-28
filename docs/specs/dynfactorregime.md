# Algorithm Strat Spec — dynfactorregime (Dynamic Factor Allocation via Momentum-Based Regime Switching, Tai et al.)

Builder-grade implementation spec. Source of truth for the code:
`research/sandbox/sandbox_strategy_dynfactorregime.py` (sandbox only —
NOT promoted; no root file, no paper-map row).

Literature:
`docs/literature/tai_leung_jimenez_dynamic_factor_2026/tai_leung_jimenez_dynamic_factor_ssrn6224058.pdf`
(verified: 28 pages, 11,735,047 bytes, md5
`b147208ebafe4986248ff7a852ba7821`) + `source.md` in the same
folder. **Promotion note:** on promotion, this PDF must be checked
into this exact folder on main and verified committed there — not
left only in the sandbox working tree or the upload folder.

## 1. Source

- **Paper:** Tai, Leung & Jimenez, "Dynamic Factor Allocation via
  Momentum-Based Regime Switching", SSRN 6224058, 28 pp. (working
  draft, March 3, 2026).
- **Replication status:** LABELED RECONSTRUCTION. The signal
  (Sec. 4.2), universe (Table 1), views (+/-5%, Sec. 5.3), 50% cap,
  and backtest costs (Sec. 5.4) are paper-faithful. The
  Black-Litterman internals (tau, covariance estimator, risk
  aversion, numeric TE limit) are UNDISCLOSED in the paper and are
  filled with stated textbook defaults (R1-R4 in the file docstring)
  — they are not the paper's parameters. Previously REJECTED as
  rules-not-published; the full text discloses everything except
  those BL internals.
- **Validation verdict:** PARTIAL (see §9).

## 2. Modes

| Mode | Halflifes | Meaning |
|---|---|---|
| `dynfactorregime_bl6060` | 60/60 days | Headline (paper Table 4). BL reconstruction, +/-5% views, 50% cap, monthly month-end signals. |
| `dynfactorregime_bl2020` | 20/20 days | Paper Table 5 alternative — the paper's published negative: turnover eats the edge. |
| `dynfactorregime_ew` | 60/60 (signal computed, weights ignored) | Equal-weighted five-factor benchmark on the same window (paper's benchmark leg). |

Registry: `DYNFREGIME_MODE_REGISTRY` in
`sandbox_strategy_dynfactorregime.py`, aliased as `MODE_REGISTRY`.
Modes are never collapsed: each mode is its own row everywhere.
Per-mode `tickers` dict: `{"value": "VLUE", "size": "SIZE",
"momentum": "MTUM", "quality": "QUAL", "growth": "IWF",
"market": "SPY", "panel": "taa_prices.csv"}` — logic never
hardcodes tickers; it reads roles from the mode config. The market
role (SPY) is used only for active returns, never held.

## 3. Universe and data

- Paper universe: five US equity factors via MSCI/Russell indices
  (headline backtest) / ETFs (implementability backtest). Build
  uses the ETFs throughout (deviation D1).
- Data: `data/taa_prices.csv` via `ensure_cache` (registered
  builder `data/pull_taa_prices.py`; if the cache is missing and
  the builder fails, the run fails loudly — never silently
  degrades). Yahoo adjusted (total-return) closes.
- Panel: weekday grid only (weekend rows dropped), trimmed to the
  common valid period: 2013-07-18 (QUAL inception, binding) →
  2026-10-16. First monthly signal 2014-07-31 (after the 252-day
  burn-in, D4); holding from 2014-08-01.
- Yahoo adjusted closes do NOT deduct ETF expense ratios (~15–20
  bps/yr per the paper's ETF backtest), so gross figures are
  flattered by roughly that amount vs a live ETF implementation (D5).

## 4. Signal construction (per factor i, daily)

1. Daily simple returns `r = Close / Close_prev − 1` for all six
   tickers.
2. Active return `a(i,t) = r(i,t) − r(SPY,t)` (beta = 1 assumption,
   paper Sec. 4.1; estimated betas 0.96–1.06).
3. Trend `mu(i,t) = EWMA_halflife_H(a(i,·))`, recursive EWMA
   (`pandas ewm(halflife=H, adjust=False)`; R4).
4. Z-score `Z(i,t) = (mu(i,t) − expanding_mean(mu(i,·))) /
   expanding_SD(mu(i,·))` with sample SD (ddof=1), expanding
   window (no rolling lookback parameter exists by design).
5. Smoothed Z `S(i,t) = EWMA_halflife_H(Z(i,·))` (NaN-skipped,
   then reindexed to the full calendar).
6. Regime at month-end: Bull iff `S(i,t) >= 0`, else Bear.
   Threshold exactly 0; hyperparameters homogeneous across factors.

## 5. Portfolio formation

At each month-end with ≥ 252 trading days of history (D4):

1. If mode is EW: weights = 0.20 each.
2. Else Black-Litterman reconstruction (R1–R3):
   - `Sigma` = trailing-252-trading-day sample covariance of daily
     factor total returns × 252 (annualized), plus a 1e-10 ridge.
   - Prior `Pi = delta · Sigma · w_EW`, `delta = 2.5`,
     `w_EW = (0.2, …, 0.2)`.
   - `P = I`, `Q = +0.05` (Bull) / `−0.05` (Bear) annualized,
     `Omega = diag(tau · diag(Sigma))`, `tau = 0.05`.
   - Posterior mean `M = (inv(tau·Sigma) + inv(Omega))⁻¹
     (inv(tau·Sigma)·Pi + inv(Omega)·Q)`.
   - Raw weights `w = solve(delta·Sigma, M)`.
   - Cap-and-redistribute to [0, 0.50] summing to 1: clip, hand
     the shortfall to uncapped factors pro-rata (equally if none
     survives), repeat to convergence. (NOT clip-and-renormalize:
     that oscillates to a weight of 1.0 when only one factor
     survives clipping — caught and fixed during this build.)
   - NO numeric tracking-error cap is applied (paper states one
     exists but gives no number — R2); realized TE vs EW is
     reported instead.
3. Weights effective the next trading day (T+1, D3) and held until
   the next month-end signal. The paper re-optimizes on ANY regime
   change (daily-event-driven); the monthly adaptation (D2) should
   reduce turnover vs the paper, not increase it.

## 6. Parameters

| Parameter | Value | Source |
|---|---|---|
| Trend EWMA halflife | 60 days (headline) / 20 days (alt) | Paper Sec. 4.2 / Table 5 |
| Z-score EWMA halflife | 60 days / 20 days | Paper Sec. 4.2 / Table 5 |
| Z expanding window | full history, sample SD | Paper eq. (1) |
| Bull/Bear threshold | 0 on smoothed Z | Paper Sec. 4.2 |
| Views Q | +5% / −5% annualized | Paper Sec. 5.3 |
| Max weight | 50% per factor | Paper Sec. 5.3 |
| TE cap vs EW | none applied (undisclosed number) | R2 |
| BL tau / delta | 0.05 / 2.5 (textbook defaults) | R1 |
| Covariance window | trailing 252 trading days | R1 |
| Burn-in | 252 trading days before first signal | D4 (paper silent) |
| Costs (standalone net) | 5 bps one-way | Paper Sec. 5.4 |
| Execution | T+1 (paper: 1-day exec lag + 5-day rebalance lag, latter not modeled) | D3 |

## 7. Execution / timing asserts (verified in build)

- All daily weights in every mode are in [0, 0.50] and sum to 1
  (asserted in `_bl_weights`; verified post-fix: max weight exactly
  0.50 in both BL modes, 1293/3071 headline holding days at the cap).
- Weights are NaN-initialized before forward-filling so genuine
  0 weights from the BL clip survive (a 0.0-initialized frame
  would forward-fill over them).
- No signal is emitted before 252 trading days of common history.
- No zero-filling through warmup: holding starts 2014-08-01, the
  first effective date after the first signal.

## 8. Runner / import notes

- Sandbox only: invisible to the runner. Import gate verified
  2026-10-24: module imports, all three modes construct via
  `from_registry`, standalone run completes. No full-library run
  performed (per task scope).
- Standalone run (`python3 sandbox_strategy_dynfactorregime.py`
  from `research/sandbox/`) loads `data/taa_prices.csv` via
  `ensure_cache` and prints per-mode CAGR/vol/Sharpe/MaxDD/
  turnover/net-of-cost figures plus vs-EW monthly win rate,
  calendar-year win rate, realized TE, and cumulative relative
  return.

## 9. Validation — ours vs published

Paper Table 4 (1998–2025, MSCI/Russell indices) vs ours
(2014-08-01 → 2026-10-16, repo ETF panel, monthly signals, gross):

| Metric | Paper timing | Paper EW | Ours bl6060 | Ours EW | Ours bl2020 |
|---|---|---|---|---|---|
| CAGR | 12.98% | 11.26% | 14.04% | 13.75% | 13.57% |
| Vol | 19.54% | 19.20% | 17.93% | 17.96% | 18.24% |
| Sharpe (CAGR/vol) | 0.66 | 0.59 | 0.78 | 0.77 | 0.74 |
| MaxDD | −52.17% | −53.79% | −34.65% | −35.54% | −33.41% |
| Turnover | 3.12x/yr | 0.00x | 1.03x/yr | 0.00x | 2.80x/yr |
| Monthly win vs EW | 54.9% | — | 50.0% (73/146) | — | 47.3% (69/146) |
| Calendar-year win vs EW | 78.6% | — | 58.3% (7/12) | — | 58.3% (7/12) |
| Cumulative rel. vs EW | — | — | +3.12% | — | −1.86% |
| Realized TE vs EW | — | — | 2.38%/yr | — | 3.39%/yr |
| Net-of-5bps CAGR | — | — | 13.98% | 13.75% | 13.42% |

Paper Table 5 (20/20): 11.42% / 19.47% / 0.59 / −55.30% / 10.86x.

What replicates: portfolio ordering (60/60 > EW > 20/20 on CAGR)
and turnover ordering (20/20 >> 60/60), and a small positive
headline gap vs EW (+0.29pp CAGR). What does not: magnitudes
(paper gap +1.72pp; paper cal-year hit 78.6% vs ours 58.3%;
paper turnover 3.12x vs ours 1.03x — monthly adaptation D2).
Regime-level check (monthly horizon): next-month active return
−0.01%/mo in Bull months vs +0.03%/mo in Bear months (60/60) —
no monthly predictive separation, unlike the paper's daily
1-day-lag Table 2; the small portfolio edge on this window looks
like a persistent growth/quality tilt (QUAL Bull 99.9% of days,
IWF 85.7%) rather than validated regime timing. This monthly
diagnostic is not a direct falsification of the paper's daily
result, but it blocks a stronger verdict.

VERDICT: PARTIAL. Do not promote on this evidence alone.
