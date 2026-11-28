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
  in the predicted regime. ⚠️ APPROXIMATION (labeled in-code): the
  implementation uses the UNCONDITIONAL trailing Sharpe of each ETF
  (regime-weighting the history is O(n²) and was skipped), and the
  "regime conditioning" enters only through the mx/lo sizing gate.
  This is an approximation of paper Eq 9, not the paper rule.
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
- **Prices:** monthly returns from `taa_prices.csv` for the mode's
  ETFs (ETFs missing from the file are dropped; < 2 available ETFs →
  `ValueError`).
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

**None measured.** The file's in-code validation section prints only
the weight matrix tail. The paper claims outperformance vs
equal-weight, buy-and-hold, and random-regime benchmarks. ⚠️ Do not
quote any performance figures for these modes until the first full
run lands; the file's DRAWDOWN ANATOMY section is explicitly marked
NEEDS REVIEW ("worst episodes will be documented after the first full
run").

## 8. Known deviations from the paper

1. **Macro panel:** reduced ~46-series FRED-MD panel instead of the
   full 128-series FRED-MD (unreachable HTTP 403).
2. **ETF universe:** paper's 10-ETF sector universe kept for mx/lo;
   `core5` (SPY/IEF/TLT/GLD/SHY) is our addition.
3. **Elbow method:** kneedle-style max curvature over k∈{2..6} is our
   choice (paper: "simple k-means elbow heuristic", no details).
4. **Refit cadence:** 20-year December refit instead of the paper's
   48-month walk-forward.
5. **Forecast:** unconditional Sharpe gated by the mx rule instead of
   the true regime-conditional Sharpe (labeled approximation).
6. Ridge forecasting and Black-Litterman sizing not implemented.
7. `l = 3` (10-ETF) / `2` (core5) in the H/L sets is our choice.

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
    fc[e] = trailing Sharpe of ETF e   # APPROXIMATION: unconditional, not regime-conditional
    if mode == lo:            w = top-3 (top-2 for core5) positive fc, proportional
    else (mx): if i* == 0:    w = top-l by |fc|, proportional to signed fc   # may short
               else:           w = top-l positive fc, proportional
emit monthly weights; ffill to daily; pre-first-signal rows NaN
# B[t] decided at month-end t, applied from t+1 by the runner.
```
