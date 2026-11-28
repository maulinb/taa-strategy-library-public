# Implementation Spec — Asymmetric Stress/VRP (original combination)

**File:** `strategy_asymmetric.py` (class `AsymmetricStressVRP`)
**Source:** Original research (Oct 2026) — Bollerslev, Tauchen & Zhou (2009, RFS)
variance-risk-premium + the library's ensemble stress throttle
(`strategy_stress_ensemble.py` / `stress_overlay.py`). No URL; original combination.
**Replication status:** original research (unmapped in the paper map).
**Spec scope:** the single mode `asymmetric_stressvrp` in `ASYMMETRIC_MODE_REGISTRY`.
Note: the file defines **no** `MODE_REGISTRY` alias — only `ASYMMETRIC_MODE_REGISTRY`;
the runner's `registry_for_class` matches it via the `from_registry` source/probe.
Unrelated to `strategy_asymma.py` (Chu 2017 MA crossover) despite the similar
filename stem.

## 1. Modes

| Mode | `funds` | Construction |
|---|---|---|
| `asymmetric_stressvrp` | `["SPY", "BIL"]` | 100% SPY base with 0.5 stress throttle on the way down; throttle fully removed (100% SPY) when VRP exceeds its trailing 252d 80th percentile |

Constants: `THROTTLE = 0.5`, `RV_WINDOW = 21`, `Q_LOOKBACK = 252`, `ENTER_Q = 0.80`.
Declared `min_history_days=400`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Meaning |
|---|---|---|
| `equity` | `SPY` | Base holding; throttled by stress |
| `cash` | `BIL` | Receives the throttled-off weight |
| `vix` | `^VIX` | Implied-vol input to the VRP (downloaded live, see §3) |

DATA_SOURCES: yahoo `[BIL, SPY, ^VIX]`. `investable = sorted(funds)` = `[BIL, SPY]` —
`^VIX` is never a portfolio asset.

## 3. Data inputs and point-in-time timing

- **Prices:** `run(S)` first calls `self.strip_until_all_tickers_valid(S)` on the
  runner panel (self-trim to first all-valid date of SPY/BIL), then
  `run_daily_direct(S_clean)`.
- **Stress score:** `StressEnsemble().stress_score(prices=px)` on the stripped
  panel, reindexed/ffilled, NaN → 0. Scale 0–100.
- **VRP:** computed in `_vrp_series` —
  - `^VIX` is downloaded **live via `yfinance`** at run time
    (`yf.download("^VIX", start = px_start − 700 business days)`), reindexed to
    the panel and forward-filled. **Reproducibility caveat:** not a cached input;
    a data revision changes the signal. A failed or partial download now
    RAISES instead of degrading the VRP (Nov 2026 attempt-34 fix; the old
    flagged ambiguity in §12 is closed for the failure case).
  - `rv` = trailing-21-day variance of SPY log returns × 252 (`min_periods=21`).
  - `iv` = `VIX² / 10000`.
  - `VRP = iv − rv` (same construction as `strategy_vrp.py`).
- **All inputs causal:** rolling windows only look backward.

## 4. Signal computation (per day t)

1. `score[t]` = ensemble stress score (0–100; pre-warmup filled to 0).
2. `scale[t] = (1 − 0.5 × score[t]/100)` clipped to `[0, 1]`.
   Pre-warmup (`score = 0`) → `scale = 1.0` (full risk-on).
3. `thr[t]` = trailing-252-day 80th percentile of VRP (`min_periods=252`).
4. `bottom[t] = (VRP[t] > thr[t])` (strict; NaN → False). On bottom days
   `scale[t] = 1.0` — the throttle is **removed entirely**.
5. `B_t[SPY] = scale[t]`, `B_t[BIL] = 1 − scale[t]`.
6. Any row with `B_d.sum() < 1e-12` is set to 100% BIL (safety fallback).

The number of VRP-bottom days is recorded as `_n_bottom_days` (diagnostic).

## 5. Portfolio construction (per day t)

Continuous 2-asset blend: `w_SPY = scale ∈ [0.5, 1.0]` normally (score 100 →
0.5, score 0 → 1.0), forced to exactly 1.0 on VRP-bottom days. `w_BIL = 1 −
w_SPY`. Weights sum to 1.0 every day by construction.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| VRP bottom | strict `VRP > 80th pct`; equality → no override (throttle stays) |
| Stress scale | linear in score; clipped to [0, 1] |
| Zero-weight rows | fallback to 100% BIL |

## 7. Gates/filters

- **Stress throttle (always on):** the 0.5× throttle scales equity down as the
  ensemble stress score rises (assumption A1: same 0.5 as the library-wide
  stress test).
- **VRP override (binary, assumption A3):** VRP above its trailing 252d 80th
  percentile removes the throttle entirely — full risk-on at bottoms.

## 8. Warmup, validity, and start of track record

- **Warmup:** `min_history_days=400` declared; the stress score needs ~400 days
  and the VRP quantile needs 252 days. Before warmup completes the book is
  100% SPY by construction (score filled 0 → scale 1; VRP gate False).
- **`compute_valid_start_date`** returns `px.index[400]` (defined but not
  invoked on the runner path — documented as-is).
- **Track record start:** the self-trim date (first all-valid SPY/BIL);
  reference start **2007-05-30** (BIL inception).
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner trims to the common
  valid period, and the strategy additionally self-trims via
  `strip_until_all_tickers_valid`. Benign: all rolling warmups (400d stress,
  252d VRP quantile) restart at the self-trim date on either panel, so the
  pre-trim destroys nothing the strategy consumes. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily (continuous throttle; VRP override is daily).
- **Signal → execution:** Convention A (standardized Oct 12, 2026 — the old
  internal `B_t.shift(1)` was removed; it had stacked with the runner's shift
  into a two-day stale signal). `run_daily_direct` returns `B_d[t]` = weights
  decided at close t; the runner's `B.shift(1)` applies the one-day lag.
  `X_d = px.pct_change().add(1).fillna(1)`.

## 10. Worked example

Day t: stress score 60 → `scale = 1 − 0.5×0.60 = 0.70`. VRP = 0.03, trailing
252d 80th percentile = 0.05 → not a bottom day. Portfolio: 70% SPY / 30% BIL.
Day t+1: VIX spikes; VRP = 0.09 > 80th pct 0.05 → bottom day → `scale = 1.0`:
100% SPY / 0% BIL despite the stress score still reading 60.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by File):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `asymmetric_stressvrp` | 2007-05-30 → 2026-10-16 | 10.68% | 0.65 | −45.23% |

(File docstring standalone validation post-fix: 10.74%/0.64/−45.22%,
2007-05-30 → 2026-10-12 — consistent.)

## 12. Known deviations from the paper / caveats

1. **Original combination** — the asymmetric construction (stress throttle down,
   VRP full risk-on at bottoms) is ours; only the components are sourced.
2. **Assumptions (flagged in file):** A1 throttle = 0.5; A2 VRP exactly as in
   `strategy_vrp.py`; A3 binary VRP override; A4 daily signals, next-day
   application, no lookahead; A5 failed/empty ^VIX download raises (Nov 2026
   attempt-34 fix).
3. **Live ^VIX download:** `_vrp_series` downloads `^VIX` via yfinance at run
   time (700 business days before the panel start). Not a versioned cache —
   data revision changes the signal. A cached-VIX variant would be more
   reproducible (robustness note, not a correctness bug). A failed or
   partial download now RAISES instead of degrading the VRP (Nov 2026
   attempt-34 fix).

## 13. Pseudocode

```
INPUT: runner panel S with SPY, BIL
S_clean = strip_until_all_tickers_valid(S)     # self-trim
px = S_clean[[BIL, SPY]] sorted
B = 100% SPY book on px.index
score = StressEnsemble().stress_score(px) reindexed/ffilled, NaN->0   # 0..100
scale = (1 - 0.5*score/100).clip(0, 1)
vix = yf.download("^VIX", start=px.index[0]-700B)["Close"] reindexed/ffilled  # LIVE
rv = var(log(SPY/SPY.shift(1)), 21d) * 252
vrp = (vix^2/10000) - rv
thr = vrp.rolling(252, min_periods=252).quantile(0.80)
bottom = (vrp > thr).fillna(False)
scale[bottom] = 1.0
B_d = {SPY: scale, BIL: 1-scale}; zero-sum rows -> 100% BIL
X_d = gross daily returns
# Convention A: B_d[t] decided at close t; runner shifts one day
```
