# Implementation Spec — Macro Regime TAA (Oliveira et al. 2025)

**File:** `strategy_macroregime_taa.py` (class `MacroRegimeTAA`)
**Source:** Oliveira, Sandfelder, Fujita, Dong & Cucuringu (2025),
"Tactical Asset Allocation with Macroeconomic Regime Detection",
arXiv:2503.11499v2 [q-fin.PM]. (The Idea card references a 2026
Taylor & Francis version; the arXiv v2 is the readable preprint of
the same work.)
**Replication status:** LABELED RECONSTRUCTION. The paper's two-stage
clustering, probabilistic regime distributions, and mx position sizing
are implemented as described. Elbow-method details, ETF-universe
mapping, ridge lambda, and refit cadence are ours (documented below).
The ridge-forecasting (paper Sec 5.2.3) and Black-Litterman sizing
(paper Sec 5.3.2) variants are NOT implemented — labeled as
not-implemented, not as paper rules.

## 1. Modes

| Mode | Universe | Sizing |
|---|---|---|
| `macroregime_mx` | Paper's 10-ETF universe: SPY + 9 sector SPDRs (XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY) | mx: long-or-short when Regime 0 is the most likely next regime, long-only otherwise |
| `macroregime_lo` | Same 10-ETF universe | lo: long-only always (top-l regime-conditional Sharpe ETFs) |
| `macroregime_core5` | Our 5-ETF cross-asset variant (clearly labeled as OUR universe choice) | mx sizing on the core universe |

Per-mode tickers dicts (verbatim from `MACROREGIME_MODE_REGISTRY`):
- `macroregime_mx` / `macroregime_lo`: `{"SPY": "SPY", "XLB": "XLB",
  "XLE": "XLE", "XLF": "XLF", "XLI": "XLI", "XLK": "XLK", "XLP":
  "XLP", "XLU": "XLU", "XLV": "XLV", "XLY": "XLY"}` (identity roles).
- `macroregime_core5`: `{"eq": "SPY", "bond1": "IEF", "bond2":
  "TLT", "gold": "GLD", "cash": "SHY"}`.

## 2. Regime engine (paper Sec 3.1–3.3, as implemented)

**Macro panel:** `data/kmeans_fredmd.csv` — the REDUCED FRED-MD panel
(~46 series, stationary transforms), already built for
`strategy_kmeansregime.py`; the full 128-series FRED-MD is unreachable
(HTTP 403), so the reduced panel stands in (labeled deviation).
Loaded via `data/ensure_cache.py`; **shifted 1 month for publication
lag** (`panel.shift(1)`).

**Two-stage clustering** (`_fit_two_stage`):
1. Stage 1: l2 k-means with `N_OUTLIER_K = 2` on the standardized
   panel; the minority cluster = Regime 0 (outliers/crises).
2. Stage 2: cosine-distance k-means on the typical months, with r
   chosen by OUR kneedle-style elbow: maximum curvature of the inertia
   curve over `K_GRID = {2..6}` (cosine k-means via L2-normalized
   vectors + standard k-means; `random_state=0`, `n_init=10`).
3. Probabilistic regime distributions (paper Eq 1): P(C_i) ∝
   1 − d_i/Σd_j, renormalized; the two stages are combined per the
   paper (P(Regime 0) from the l2 stage; cosine probs over regimes
   1..r scaled by (1 − P(Regime 0))).
4. Transition matrix E from hard assignments; next-month distribution
   `p_next = p_now @ E` (paper Eq 7, Markov iteration); `i* = argmax
   p_next`.

**Refit cadence (OURS):** each December the engine refits on the
trailing `TRAIN_YEARS = 20` years of the panel (through November);
the December bundle applies to that December, and year y's bundle
applies to year y+1. The paper uses a 48-month walk-forward window —
20y is our choice (the 48-month window was judged too short for stable
multi-regime estimation on the reduced panel). Model-fit failures for
a year log a warning and skip the year; if the LATEST eligible year
failed to fit, a `RuntimeError` is raised (QF-05).

## 3. Forecasting and position sizing (per month-end)

- **Forecast ("naive", paper Sec 5.2.1):** the regime-conditional
  Sharpe per ETF — mean/std of its monthly returns using only history
  in the predicted regime. Historical months are assigned to regimes
  by hard argmax of the Sec 3.2 distribution (as for the transition
  matrix), using the CURRENT annual bundle for all of history — the
  labeled same-bundle approximation (per-bundle assignments are
  cached, so conditioning is O(months) per refit). An ETF with fewer
  than 12 assigned months gets forecast 0. (Before Nov 2026 the
  implementation used the UNCONDITIONAL trailing Sharpe and gated only
  the sizing on the forecasted regime, contradicting Sec 5.2.1;
  corrected — results changed.)
- **`lo` sizing** (`macroregime_lo`): top-`l` positive-forecast ETFs,
  weights proportional to forecasts. `TOP_L = 3` for the 10-ETF
  universe, `TOP_L_CORE5 = 2` for the 5-ETF universe (`top_l = 3 if
  len(etfs) > 5 else 2`). No position if no positive forecasts
  (zero-weight month).
- **`mx` sizing** (`macroregime_mx`, `macroregime_core5`): if `i* == 0`
  (Regime 0, "economic difficulty", most likely next): long-or-short —
  the `l` largest-|forecast| ETFs with weights proportional to the
  SIGNED forecasts (can be negative — the file's only shorting mode);
  otherwise the same long-only top-l rule as `lo`.
- Months with < 24 months of history are skipped (zero weights); the
  monthly weight frame is forward-filled to daily, with **pre-first-
  signal rows set to NaN** (no zero-fill through the warmup).
- Convention A: `B[t]` = weights decided at month-end t, applied from
  t+1 by the runner's shift (the code comments note "weights at
  month-end t apply to t+1 (runner lags)").

## 4. Data inputs and point-in-time timing

- **Macro:** monthly FRED-MD reduced panel with 1-month publication
  lag; standardization fit on the training window only (columns with
  >10% NaN dropped; remaining NaN → 0 after standardization).
- **Prices:** daily closes from `taa_prices.csv` for the mode's
  ETFs (ETFs missing from the file are dropped; < 2 available ETFs →
  `ValueError`). Returns are `pct_change()` of FORWARD-FILLED closes
  (Nov 18, 2026 fix — see §8 item 8): the daily panel carries
  weekend/holiday NaN gaps, and the ffill keeps the next trading
  day's return defined, preserving the validated pandas-2 behavior.
- **Causality:** the panel lag, the December refit on history through
  November, and the forecast using only history ≤ the month being
  scored keep the signal point-in-time (subject to the §3 forecast
  approximation).

## 5. Costs

No transaction-cost model in the code. Results are gross of costs.

## 6. Panel contract

This strategy has **no `run()` and no `run_daily_direct`** — the base
`Algo.run` delegates to `weights(X)`. `weights()` loads its own inputs
(`kmeans_fredmd.csv` and `taa_prices.csv`) via `ensure_cache` and
**ignores the runner's panel entirely**. The runner still calls the
default `prepare_panel` (common-period trim) on the passed sub-panel,
but it is unused.

Behaviorally this is **SELF_LOADING** (full untrimmed internal
panels), though the class does NOT set the `SELF_LOADING` flag —
⚠️ REVIEWER: confirm whether to add the flag, since the runner's
`prepare_panel` exemption for self-loading strategies is currently
not triggered and only the strategy's own ignoring of the panel saves
it from the common-period trim. (An audit note in the file confirms
`from_registry` was added Oct 15 2026 because the runner discovers
modes only through it.)

## 7. Reference results (for validation, not for fitting)

Runner figures exist (Nov 16 full-library baseline; Nov 2026 verdict
trial after the regime-conditional-Sharpe fix, offline on Nov-13
caches):

| mode | before fix (Nov 16, pandas 2, old code) | Nov 17 trial ("after fix") | validated pandas-2 (Nov 18) | pandas-3 unfixed (Nov 18) | pandas-3 + ffill fix (Nov 18) |
|---|---|---|---|---|---|
| macroregime_mx | 6.30% / 0.42 / −55.19% | 4.10% / 0.38 / −47.41% | 3.64% / 0.34 / −47.21% | 4.10% / 0.38 / −47.41% | 3.64% / 0.34 / −47.21% |
| macroregime_lo | 6.30% / 0.42 / −55.19% | 7.03% / 0.49 / −51.44% | 6.59% / 0.47 / −51.39% | 7.01% / 0.49 / −51.44% | 6.59% / 0.47 / −51.39% |
| macroregime_core5 | 2.48% / 0.59 / −12.27% | 1.65% / 0.62 / −12.85% | 1.65% / 0.61 / −13.08% | 1.65% / 0.62 / −12.85% | 1.65% / 0.61 / −13.08% |

(CAGR / Sharpe / MaxDD; all Nov 18 columns from `--strategy` runner
runs on the Nov-10 price cache, Start 1994-07-01, End 2026-11-10.)
mx and lo were identical before the fix because the unconditional
forecast fed both sizing rules the same ranking; they diverge once
the forecast is regime-conditional.

CORRECTION (Nov 18, 2026): the "Nov 17 trial" column is the
PANDAS-3-UNFIXED output, mislabeled as the validated baseline — it
matches the pandas-3 runner run of the unfixed file to 2 decimals
(mx 4.10 / lo 7.01 / core5 1.65) and does NOT reproduce under
pandas 2. The trial evidently ran under pandas 3 (the pandas-3 venv
was created Nov 17 05:34, hours before the trial commit). The TRUE
validated pandas-2 baseline is the "validated pandas-2" column, and
the ffill fix reproduces it BIT-IDENTICALLY under pandas 3
(CAGR/Sharpe/MaxDD/Vol agree to <1e-12 on all modes). The pandas-3
break INFLATES mx +0.46pp and lo +0.42pp (core5 +0.01pp) vs pandas 2
— the pre-fix adjudication's −0.43pp/−1.03pp deltas were measured on
the OLD unconditional code and do not apply here. The paper claims
outperformance vs equal-weight, buy-and-hold, and random-regime
benchmarks — not replicated here. The file's DRAWDOWN ANATOMY
section remains marked NEEDS REVIEW.

## 8. Known deviations from the paper

1. **Macro panel:** reduced ~46-series FRED-MD panel instead of the
   full 128-series FRED-MD (unreachable HTTP 403).
2. **ETF universe:** paper's 10-ETF sector universe kept for mx/lo;
   `core5` (SPY/IEF/TLT/GLD/SHY) is our addition.
3. **Elbow method:** kneedle-style max curvature over k∈{2..6} is our
   choice (paper: "simple k-means elbow heuristic", no details).
4. **Refit cadence:** 20-year December refit instead of the paper's
   48-month walk-forward.
5. **Forecast conditioning:** the naive forecast IS the paper's
   regime-conditional Sharpe (Sec 5.2.1); the remaining approximation
   is that historical months are assigned with the current annual
   bundle rather than the bundle in force at the time (same-bundle
   approximation, labeled).
6. Ridge forecasting and Black-Litterman sizing not implemented.
7. `l = 3` (10-ETF) / `2` (core5) in the H/L sets is our choice.
8. **Return computation (implementation detail, NOT a paper rule):**
   prices are explicitly forward-filled before `pct_change()`.
   pandas 2's `pct_change()` defaulted `fill_method='pad'`; pandas 3
   changed the default to `None`, which turned the daily panel's
   weekend/holiday NaN gaps into NaN returns (and a second NaN the
   next trading day), shrinking the regime-conditional Sharpe samples
   and flipping regime picks from Nov 2004 (32,502 cells differ on
   the 14-ETF panel). The explicit ffill preserves the validated
   pandas-2 behavior deliberately — NOT a pandas-3 adoption.
   Validated Nov 18, 2026 (targeted trials, pandas 3.0.6): see §7.

## 9. Pseudocode

```
INPUT: (self-loaded) macro panel P (1-month publication lag), price panel for mode ETFs
REFIT: each December, on trailing 20y of P through November:
    Stage1: l2 kmeans(k=2); minority cluster -> Regime 0
    Stage2: cosine kmeans on typical months, r = elbow over {2..6}
    probs: P(C_i) proportional to 1 - d_i/sum(d) per stage, combined (paper Sec 3.2.2)
    E = transition matrix from hard assignments
for each month-end m (with >= 24 months of history):
    bundle = December-refit for m's year
    p_now = regime_probs(bundle, P[m]); p_next = p_now @ E; i* = argmax(p_next)
    fc[e] = Sharpe of ETF e over history months assigned to regime i*   # paper Sec 5.2.1; hard assignments from the current bundle (cached)
    if mode == lo:            w = top-3 (top-2 for core5) positive fc, proportional
    else (mx): if i* == 0:    w = top-l by |fc|, proportional to signed fc   # may short
               else:           w = top-l positive fc, proportional
emit monthly weights; ffill to daily; pre-first-signal rows NaN
# B[t] decided at month-end t, applied from t+1 by the runner.
```
