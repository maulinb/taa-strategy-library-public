# Implementation Spec — Risk-Conscious & Investor-Centric Portfolio Optimization

**File:** `strategy_riskconscious.py` (class `RiskConscious`)
**Source:** Sharifa Dafer Alqarni, Mehdi Mrad, Munevver Mine Subasi,
"Risk-Conscious and Investor-Centric Stock Portfolio Optimization Models",
ISAIM 2026 (International Symposium on AI and Mathematics).
URL: https://isaim2026.cs.ou.edu/papers/Risk-concious_Alqarni.pdf
("conscious" is misspelled in the source URL; read 2026-10-14). The publicly
posted PDF is a one-page extended abstract; the FULL paper text (with the
exact ILP formulations) is NOT publicly available.
**Replication status:** LABELED RECONSTRUCTION — do NOT attribute the
mathematical details to the paper. Faithful to every claim the abstract
makes: two novel ILP models (Risks-Return multi-objective; Max-Return
constrained); no short selling; losses = shortfalls below the risk-free
rate; DJIA universe; "distinct risk-return profiles"; robustness/
efficiency/adaptability claims.
**Spec scope:** both registry modes (`riskconscious_risksreturn`,
`riskconscious_maxreturn`) — monthly MILP optimization over point-in-time
DJIA members, solved with HiGHS via `scipy.optimize.milp`.

## 1. Modes

| Mode | Model | Key parameters | Description |
|---|---|---|---|
| `riskconscious_risksreturn` | 1 (multi-objective) | scenario_weeks = 52; w_downside = w_lossfreq = w_maxloss = w_return = 0.25; solver_time_limit = 30s | Risks-Return: minimize weighted sum of normalized downside risk, loss frequency, largest loss minus expected return |
| `riskconscious_maxreturn` | 2 (constrained) | scenario_weeks = 52; lossfreq_max = 0.30; downside_max = 0.008; maxloss_max = 0.08; solver_time_limit = 30s | Max-Return: maximize expected return subject to caps on loss frequency, mean downside shortfall, largest loss |

Both: `index = "dow30"`, `tickers = {cash: BIL}` (BIL is the risk-free
reference only — never held; the MILP is always 100% invested in PIT DJIA
stocks).

## 2. Universe (exact tickers and roles)

- **Stock universe:** point-in-time DJIA members from
  `data/investable_universe.py` (`members_on(index="dow30", iso_date)`) —
  the eligible set is recomputed at every month-end signal date. Tickers
  are the Dow-30 constituents as of each date (not a fixed list).
- **Role `cash` = `BIL`:** the risk-free benchmark for loss definitions
  (realized weekly T-bill rate over the scenario window). BIL is never a
  holding — it appears only in the loss/shortfall computations.

## 3. Data inputs and point-in-time timing

- **Prices:** `data/dow30_ohlcv.parquet` ("Close") for the stock panel;
  BIL from `data/taa_prices.csv` (`DATA_SOURCES`: yahoo `["BIL"]`,
  parquet `["dow30_ohlcv.parquet"]`, csv `["riskconscious_validation.csv",
  "taa_prices.csv"]`).
- **Self-loading:** `run(S)` ignores S and calls `run_daily_direct(None)`,
  which loads both series from disk. (`run_daily_direct` accepts an
  explicit panel for the stock prices and takes BIL from its cash column
  if present, else from disk — used by tests/harness.)
- **Scenario construction (per signal month-end T):** the trailing 52
  weekly returns (`W-FRI` resample, `.last()`) ending on/before T for each
  eligible PIT member; `rf` = mean of the trailing 52 weekly BIL returns.
  Expected return = sample mean of the 52 weekly scenario returns (D5).
- **Eligibility:** a member is included only if it has all 52 weekly
  returns (no NaN); ≥2 names required, else the month is skipped.

## 4. The monthly MILP (per signal month-end T)

Variables (S = 52 scenarios, N names), in order:
`[w_1..N | d_1..S (per-scenario shortfalls) | y_1..S (loss indicators, BINARY) | L (largest loss)]`.

Let `R` be the S×N scenario-return matrix, `rf` the weekly risk-free rate,
`M_s` the per-scenario big-M = max(max_j R_sj − rf, rf − min_j R_sj) + 1e-6.

**Constraints (all causal, in-sample):**
- `−w_j ≤ 0` (no short selling); `Σ_j w_j = 1` (fully invested).
- `d_s ≥ rf − R_s(w)` and `d_s ≥ 0` (shortfall below rf).
- `y_s = 1` if `R_s(w) < rf`, else `0` (big-M indicator pair with `M_s`).
- `L ≥ d_s` for all s (largest loss magnitude).

**Model 1 (risksreturn) — weighted normalized scalarization:**
min `wD·(Σd/S) + wF·(Σy/S) + wL·L − wR·μ`,
μ = sample-mean scenario return; default investor weights
(0.25, 0.25, 0.25, 0.25), configurable per registry entry. (D3: the
paper says only "investor-defined weights"; normalization is ours.)

**Model 2 (maxreturn) — constrained:**
max μ subject to:
- `Σy ≤ floor(0.30·S)` — loss frequency ≤ 30% of scenarios
- `Σd ≤ 0.008·S` — mean weekly shortfall ≤ 0.8%
- `L ≤ 0.08` — largest weekly shortfall ≤ 8%
(D4: the paper says "constraints on the same risk dimensions", no numbers;
tighter bounds are infeasible in most months.)

**Risk-term definitions (D2 — paper gives names only):**
- downside risk = Σ_s max(rf − R_s, 0) (L1 lower partial moment)
- loss frequency = COUNT of scenarios with R_s < rf (binary big-M)
- largest loss = max_s max(rf − R_s, 0)

**Solver:** HiGHS via `scipy.optimize.milp`, `time_limit = 30s`.
**Infeasibility handling (D7):** an infeasible/failed solve falls back to
equal-weight PIT members for that month, counted in `self._fallbacks`
(never hidden). Model 2 is feasible ~89% of months (2016–2026);
infeasible months (COVID aftermath, 2022–23 bear market) fall back.

## 5. Portfolio construction

- The month's MILP solution (or the equal-weight fallback) is the target
  weight vector over that month's PIT members; weights are renormalized
  to sum 1 (post-clip).
- Monthly weights forward-filled to daily (`B_m.reindex(px.index).ffill()`),
  held all month; no pre-shift inside the strategy — the runner (or the
  standalone `main()`, explicitly) applies the Convention-A `B.shift(1)`
  execution lag: signal at month-end close T, effective T+1.
- Columns are restricted to names present in the price panel; the daily
  B asserts Σw = 1 (atol 1e-8) on active rows.
- No transaction-cost term (the abstract mentions costs as motivation;
  the models have none).

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| MILP solver timeout/failure | Equal-weight PIT members; counted as fallback |
| Infeasible Model-2 bounds | Equal-weight PIT members; counted as fallback |
| < 2 eligible names in a month | Month skipped (no weights) |
| < 52 weekly scenarios available | Month skipped |
| Weight normalization | `w/Σw` after clipping negatives to 0 |
| Weight-sum violation | `RuntimeError` |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 13`, but the effective warmup in code
  is longer: signals start only after `first_valid_price_date +
  52·5·1.6 ≈ 416 trading days` (~20 months) — 52 weekly scenarios must
  exist and the 52×5-day buffer must clear. **The 13-month class
  parameter understates the true warmup; follow the code (§14 note 1).**
- The track record starts at the first month-end with a solved month
  (2016-02-29 in the validation run).
- **Panel contract:** effectively moot — the strategy does NOT override
  `Algo.prepare_panel`, and `run()` ignores the runner's panel entirely,
  self-loading its own data (Dow-30 parquet + BIL from disk). Runner-side
  trim choices have no effect.

## 8. Rebalance schedule and execution timing

- **Frequency:** monthly, last trading day of each month (~116 rebalances
  over the validation window).
- **Signal → execution:** month-end close T → T+1 (Convention A; applied
  by the runner, or explicitly in the standalone `main()`).
- **Computational note:** 52 weekly scenarios (not 252 daily) — D1: a
  252-binary MILP did not solve to optimality in reasonable time (HiGHS
  hit a 60s limit on random data); 52 scenarios solve in ~1.5–4s, keeping
  the monthly backtest tractable.

## 9. Worked example

At month-end T, PIT DJIA has 30 members; after the 52-week completeness
filter, 28 are eligible. Model 1 solves: weights concentrate on ~12 names
with high sample means and thin left tails (avg in-sample loss scenarios
9.3/52). The 12-name vector is the March target, effective the next
trading day, held all month. Model 2 on the same date solves a different
program: it maximizes the sample mean subject to ≤15 loss scenarios
(floor(0.30·52)), mean shortfall ≤0.8%/wk, worst shortfall ≤8% — typically
concentrating on ~5 names; if no feasible long-only portfolio exists
(e.g. 2022-09), that month falls back to equal-weight 28 and is counted.

## 10. Reference results (for validation, not for fitting)

The abstract publishes NO exact figures — there is nothing to replicate.
Internal validation instead: (a) the two models MUST produce distinct
risk-return profiles (the paper's central empirical claim); (b) Model 2
MUST respect its in-sample risk bounds on every month solved to optimality.

Measured 2016-02-29 → 2026-10-09 (run 2026-10-14; monthly rebalance;
signal at month-end close, executed next trading day):

- `riskconscious_risksreturn`: **7.06% CAGR / 0.45 Sharpe / −24.23% MaxDD**;
  129/129 months solved to optimality, 0 fallbacks, avg 11.9 names, avg
  in-sample loss scenarios 9.3/52 (17.9%).
- `riskconscious_maxreturn`: **8.22% CAGR / 0.36 Sharpe / −37.30% MaxDD**;
  129 months, 115 optimal + 14 equal-weight fallbacks (infeasible loss
  budgets: COVID aftermath + 2022–23 bear market), avg 4.8 names, avg
  in-sample loss scenarios 15.0/52 (28.8%), in-sample risk-bound
  compliance 115/115.

The paper's central empirical claim holds: DISTINCT risk-return profiles —
the multi-objective model diversifies (12 names, lower return, shallower
drawdown); the constrained model concentrates (5 names, higher return,
deeper drawdown). Full table: `data/riskconscious_validation.csv`.

## 11. Known deviations / labeled assumptions (from the docstring)

D1. 52 WEEKLY scenarios (not 252 daily) — solver tractability.
D2. Exact risk-term definitions (paper gives names only).
D3. Model 1 scalarization = weighted sum of NORMALIZED terms, default
    weights (0.25, 0.25, 0.25, 0.25).
D4. Model 2 default bounds: loss frequency ≤ 30%, mean weekly shortfall
    ≤ 0.8%, largest weekly loss ≤ 8%; infeasible → equal-weight fallback.
D5. Expected return = sample mean of trailing 52 weekly returns.
D6. Risk-free rate = realized BIL weekly rate over the scenario window.
D7. Infeasible MILP → equal-weight fallback, counted.

## 12. Pseudocode

```
INPUT: self-loaded Dow-30 daily closes panel; BIL daily series
for each month-end T (last trading day):
    if T < first_price_date + 416 trading days:  continue
    members = PIT DJIA members on T               # members_on("dow30", T)
    rw = trailing 52 W-FRI weekly returns ending ≤ T
    if fewer than 52 weeks:  continue
    rf = mean trailing 52 weekly BIL returns
    elig = members with all 52 weekly returns non-NaN;  need ≥ 2
    build MILP [w | d | y binary | L] per §4 with (R, rf)
    solve with HiGHS (time_limit 30s)
    if infeasible/failed:  w = equal-weight(elig); fallbacks += 1
    else:                  w = clip(solution, 0)/sum
    emit w for T
B_d = monthly weights ffilled to daily from first solved month
# runner (or main): returns use B.shift(1)  (Convention A, effective T+1)
r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 13. Data sources

- Parquet: `data/dow30_ohlcv.parquet` ("Close") — the stock panel.
- CSV: `data/taa_prices.csv` (BIL series), `data/riskconscious_validation.csv`
  (validation output).
- Yahoo: `BIL` (per `DATA_SOURCES`; the runner downloads the name).
- `data/investable_universe.py` — PIT DJIA membership.

## 14. Notes / ambiguities

1. **Warmup mismatch:** class-level `min_history_months=13` vs the
   code's effective ~20-month warmup (416-trading-day buffer). Follow
   the code; the 13 is stale/understated.
2. **Fully self-loading:** `run()` → `run_daily_direct(None)` ignores any
   panel the runner passes — including the runner's trim. The strategy's
   warmup and membership logic are entirely internal.
3. **Solver determinism:** results depend on HiGHS via
   `scipy.optimize.milp`; exact reproduction needs the same scipy/HiGHS
   versions. The 30s time limit is part of the spec.
4. **The abstract is the entire source:** no published backtest figures
   exist, so the "validation" is the internal two-model distinctness
   test plus Model-2 bound compliance — label any comparison accordingly.
5. DRAWDOWN ANATOMY episodes in the docstring are explicitly
   inferred/partially unmeasured ("needs review") — not per-episode
   measured attributions.
