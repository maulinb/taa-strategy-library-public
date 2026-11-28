# Implementation Spec — Optimal Multifactor Portfolios and the Active Risk Target

**File:** `strategy_multifactor_risk.py` (class `MultifactorRisk`)
**Source:** Clarke, R., de Silva, H. & Thorley, S., "Optimal Multifactor Portfolios and the
Active Risk Target", Financial Analysts Journal, 2020 (doi: 10.1080/0015198x.2020.1756614).
**Replication status:** rule-replicated (paywalled paper; the closed-form active-risk solution is the
paper's public headline result; factor set/alphas per the build spec). No published
strategy-level figures exist to match.
**Spec scope:** the single registry mode `multifactor_risk`.

## 1. Modes

| Mode | Rule |
|---|---|
| `multifactor_risk` | Closed-form TE-targeted multifactor portfolio: `w_active = Σ⁻¹α / √(α′Σ⁻¹α) × TE_target`, TE target 4%, monthly |

Per-mode parameter table (from `MULTIFACTOR_RISK_MODE_REGISTRY`):

| Parameter | Value |
|---|---|
| `te_target` | 0.04 (annualized; converted to monthly by `/√12` in `__init__`) |
| `alpha_window` | 12 (trailing months of active returns for the alpha proxy) |
| `cov_window` | 36 (trailing months of active returns for the covariance) |
| `ridge` | 1e-6 (diagonal regularization of Σ) |
| `active_cap` | 0.30 (per-factor active-weight box guardrail, deviation D4) |

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (module `_TICKERS`, read from config; logic uses roles, never literals):

| Role | Ticker |
|---|---|
| `benchmark` | `SPY` |
| `value` | `VLUE` |
| `momentum` | `MTUM` |
| `size` | `SIZE` |
| `lowbeta` | `USMV` |
| `profitability` | `QUAL` |

`investable = [SPY] + [VLUE, MTUM, SIZE, USMV, QUAL]` (benchmark first, then the five
factor ETFs in `FACTORS = ["value","momentum","size","lowbeta","profitability"]` order).
Benchmark weight each month = `1 − Σ(active factor weights)`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's Yahoo panel
  (`DATA_SOURCES["yahoo"] = MTUM, QUAL, SIZE, SPY, USMV, VLUE`).
- **Returns:** daily closes → month-end closes (last trading day per calendar month;
  the final partial month is dropped: `if me[-1] != period-end: me = me[:-1]`),
  then monthly returns `pct_change` on month-ends.
- **Active returns:** `act = rets[factors] − rets[SPY]` (factor ETF minus benchmark),
  point-in-time at each month-end.

## 4. Signal computation (per signal month-end t)

For each month-end `t`, using history **strictly before t**
(`hist = act.loc[:t].iloc[:-1]` — the month ending at t is excluded so month t's
weights are fully trailing):

1. **Warmup gate:** skip (no emission) if `len(hist) < 36`, or if the trailing 36m
   window has ANY NaN (explicit gate — `mean()`/`cov()` skip NaN silently, so partial
   histories are refused, not imputed).
2. **Alpha (D1):** `α = mean(active returns over trailing 12m) × 12` (annualized).
   Forward-looking alphas proxied by trailing realized active returns.
3. **Covariance:** `Σ = cov(active returns over trailing 36m) + 1e-6 × I` (D3 ridge).
4. **Closed form:** solve `Σ⁻¹α`; `denom = α′Σ⁻¹α`.
   - If `denom` non-finite or `< 1e-12` → **100% SPY that month** (D3 fallback),
     ex-ante TE recorded as 0.0.
   - Else `w_active = Σ⁻¹α / √(denom) × TE_monthly` with `TE_monthly = 0.04/√12`.
     (The square root is REQUIRED for `w′Σw = TE²` exactly — the build spec's
     un-rooted version undershoots TE by `1/√denom`; this file implements it correctly.)
5. **Box guardrail (D4):** clip each active weight to **±0.30**. The paper's factors are
   dollar-neutral and weakly correlated; our long-only ETF proxies are ~0.9 correlated
   (D2), and the unconstrained solution blew up (observed |w| up to 660% in testing).
   Ex-ante TE then undershoots the 4% target and is reported as-is, never rescaled.

## 5. Portfolio construction

- Monthly `W` frame over `investable`; emitted rows only for months passing the gates.
- `W[t, factors] = clipped w_active`; `W[t, SPY] = 1 − Σ w_active`.
- **Weight invariant:** every emitted row sums to exactly 1.0 (`atol=1e-10`; violation
  raises `RuntimeError`).
- Ex-ante TE recorded per month: `√(w_active′ Σ w_active)` in `_te_exante`
  (monthly units).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Singular Σ | `LinAlgError` → skip month (no emission) |
| No distinguishable alpha | `denom < 1e-12` or non-finite → 100% SPY |
| Partial history | explicit NaN gate — refused, not imputed |
| Box clip | `np.clip(w_active, −0.30, +0.30)` per factor, no rescale after |

## 7. Warmup, validity, and start of track record

- `min_history_months` is NOT set in `__init__` → base-class default **0**. The effective
  warmup is the 36-month covariance gate (plus one excluded signal month): first emission
  needs 37 months of monthly data with all six tickers valid.
- `run_daily_direct` starts the daily panel at `monthly_weights.index[0] + 1 day`.
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel` — relies on
  the runner's default panel. `run(S)` passes the runner's frame straight to
  `run_daily_direct` (no `strip_until_all_tickers_valid`, no self-loading). The strategy
  needs no pre-trim history beyond the standard frame: its 36m warmup is computed on
  the panel it receives, and the NaN gate refuses partial histories loudly. The SIZE
  inception (2015) + 36m covariance warmup is the binding constraint (measured start
  2016-09-01).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Weights recomputed every month-end from trailing data.
- **Signal → execution (Convention A):** `B` is decision-aligned; the runner applies
  `B.shift(1)`, so the signal earns returns from the next trading day (T+1). No lookahead.
- **Between signals:** monthly weights forward-filled onto daily trading days.

## 9. Reference results (for validation, not for fitting)

Measured (docstring, 2016-09-01 → 2026-10-14):

- `multifactor_risk`: **17.51% CAGR / 1.08 Sharpe / −30.71% MaxDD**
- Ex-ante TE of the active book averages ~1.16% monthly (~4% annualized when the D4 box
  does not bind; the box binds on the correlated long-only proxies so realized ex-ante
  TE is lower); max |active weight| 30.00%; weights sum to 1.0 every month.
- No published strategy-level figures exist (paywalled paper) — these numbers stand
  alone as a rule-replication measurement, not a replication check.

## 10. Known deviations from the paper (D1–D4)

- **D1:** alpha proxied by trailing-12m realized active returns (paper: forward-looking alphas).
- **D2:** long-only factor ETFs proxy the paper's dollar-neutral long-short factor portfolios.
- **D3:** ridge 1e-6 on Σ's diagonal; fallback to 100% SPY when α′Σ⁻¹α < 1e-12.
- **D4:** ±30% per-factor active-weight box (paper needs none); ex-ante TE undershoots
  target, reported as-is.

## 11. Ambiguity flags (code is normative; say so)

1. **Annualization convention:** `α` is annualized (`× 12`) while `Σ` is the covariance
   of MONTHLY returns and `te_target` is converted to monthly units (`/√12`). The closed
   form is scale-consistent only because both sides use the same monthly/annual convention
   implicitly — a builder must reproduce the exact unit mix, not "fix" it.
2. **`main()` has a stray no-op line** `W.index[len(W) // 2]` (result discarded) — harmless.
3. **`min_history_months` unset** (base default 0): the class relies entirely on its own
   36-month gate. Do not add a redundant class-level warmup without checking the
   2016-09-01 start.

## 12. Pseudocode

```
INPUT: daily adjusted closes P for [SPY, VLUE, MTUM, SIZE, USMV, QUAL]
me = month-ends (drop trailing partial month); Rm = monthly returns
act(t) = Rm[factors](t) − Rm[SPY](t)
TE_m = 0.04 / √12
for each month-end t:
    hist = act strictly before t, last 36 months
    if len(hist) < 36 or any NaN: skip (no emission)
    α = mean(hist last 12m) × 12
    Σ = cov(hist 36m) + 1e-6·I
    try: s = Σ⁻¹α except LinAlgError: skip
    d = α·s
    if not finite(d) or d < 1e-12: w = 100% SPY; continue
    w_active = clip(s / √d × TE_m, −0.30, +0.30)
    w[factors] = w_active; w[SPY] = 1 − Σw_active
    assert sum(w) == 1.0
    emit w for t                       # decision-aligned; effective T+1 via runner shift
B_d = monthly weights ffilled to daily
daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
