# Implementation Spec — Macro Regime Detection via K-Means (Oliveira et al. 2026)

**File:** `strategy_kmeansregime.py` (class `KMeansRegime`)
**Source:** Oliveira et al. (2026), Quantitative Finance — "macro regime
detection with k-means on the FRED-MD panel". Concept-level spec only:
"FRED-MD macro dataset + k-means clustering → discrete macro regimes →
regime-conditional return moments drive the allocation."
**Replication status:** LABELED RECONSTRUCTION. The authors' exact feature
set, k, distance/labeling conventions, and allocation rule are undisclosed;
every choice below is the builder's and is documented as such.
**Spec scope:** the single registry mode `kmeansregime` in
`KMEANSREGIME_MODE_REGISTRY`.

## 1. Modes

| Mode | Description |
|---|---|
| `kmeansregime` | FRED-MD panel → annual k-means refit → regime-conditional shrunk max-Sharpe over 5 assets, monthly rebalance |

## 2. Universe (exact tickers and roles)

**Ticker roles (from the registry entry):**
- `eq`: `SPY`
- `bond1`: `IEF`
- `bond2`: `TLT`
- `gold`: `GLD`
- `cash`: `SHY` (also used as the risk-free rate in the max-Sharpe objective)

No separate cash leg — SHY is both the cash sleeve and the rf proxy.
`self.investable = sorted(set(self.assets))` = [GLD, IEF, SHY, SPY, TLT].

**Macro panel:** `data/kmeans_fredmd.csv` — a REDUCED FRED-MD panel (~50
series, stationary transforms) pulled series-by-series from FRED because the
full FRED-MD vintage file is unreachable from this environment (HTTP 403).
See `data/pull_kmeans_fredmd.py` for the series list, transforms, and the
loud-failure contract.

## 3. Data inputs and point-in-time timing

- **Prices:** `data/taa_prices.csv` daily adjusted closes (loaded internally
  via `ensure_cache` — see §7).
- **Macro panel:** `data/kmeans_fredmd.csv`, shifted one month on load:
  **signal at month-end t uses macro data through t−1** (publication lag).
  **Caveat (load-bearing):** FRED serves *revised* values, so this is not a
  true real-time vintage — same class of caveat as the growthcycle strategy.
- **Signal calendar:** monthly; regime assignment happens at each month-end
  in the backtest index; the k-means model is refit once per calendar year
  (December), trained on the trailing 20 years through the prior December.
- Backtest window 2005-01 → present (GLD inception binds).

## 4. Signal computation

**Annual refit (each December, for year Y):**

1. Training window: `panel.loc[f"{Y-20}-01-31" : f"{Y-1}-12-31"]`
   (trailing 20 years; changed Oct 2026 from an expanding 1959→Y−1 window,
   which made each refit ~14s and the backtest appear hung for 13+ min).
   If the window has < 120 months, the refit is skipped for that year.
2. Column availability (no lookahead): drop series >10% NaN *in this window*
   (late starters: GS2 from 1976, MORTGAGE30US from 1971, TCU from 1967);
   fill remaining gaps with the **training-window mean**; z-score on
   training-window statistics only.
3. Fit k-means for each k ∈ `K_GRID = (2, 3, 4, 5, 6)` (`n_init=10`,
   `random_state=KMEANS_SEED=42`), choose k by **silhouette score**
   (documented builder choice; the paper's method is undisclosed).
   Skip k where `len(Z) < 4k` or the fit yields < 2 unique labels.
4. **Label stabilization:** re-sort clusters by centroid "growth score"
   (mean of the standardized INDPRO/PAYEMS/TCU components) so regime 0 is
   always the weakest-growth cluster — kills label-switching across refits.
5. **Regime-conditional moments:** from monthly asset returns through Dec Y−1
   (drop rows with any NaN):
   - `mu = 0.5 × regime-sample mean + 0.5 × grand mean` (`MU_SHRINK = 0.5`)
   - `cov = 0.7 × regime-sample cov + 0.3 × diag(sample cov)`
     (`COV_SHRINK = 0.3`)
   - Regimes with < `MIN_REGIME_MONTHS = 18` months of history fall back to
     grand moments; `rf` = regime (or grand) SHY mean.
6. **Allocation:** long-only max-Sharpe (SLSQP, bounds [0,1], sum-to-1,
   `rf` = regime SHY mean; 500 maxiter, ftol 1e-9). Optimizer failure →
   equal weights for that regime only, explicitly and counted
   (`res.opt_failures` / `res.opt_failure_dates`); the run raises if
   every regime fails in a single year or >25% of regime optimizations
   fail (`OPT_FAIL_MAX_RATE`, issue #26 / QF-04). If joint asset history
   ≤ 5 months, the whole year uses equal weight (data condition, QF-10 —
   not counted).

**Monthly assignment:** at each month-end m in year Y, assign the latest
lagged macro observation to the nearest centroid (training-window
standardization; missing features → training mean = 0). Portfolio = the
regime's max-Sharpe weights. **If the macro row for m is missing → hold the
previous month's weights** (first month with no history → 100% SHY).

## 5. Position sizing

Regime-conditional max-Sharpe weights (long-only, sum to 1.0) over the 5
assets. Verified in code: every active daily row sums to 1.0 (tol 1e-10;
violation raises `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| k-means ties | `random_state=42` fixed; `argmin` of squared distances (first centroid wins exact ties) |
| k selection | Max silhouette over {2..6} |
| Missing macro month | Hold previous month's weights |
| Optimizer failure | Equal weights for the failed regime only, counted; raise if a year loses all regimes or >25% of regime optimizations fail |

## 7. Warmup, validity, and start of track record

- The strategy's `run(S=None)` **ignores the price panel** and loads its own
  inputs: `panel, px = _load_inputs()` (both via `ensure_cache`, which
  rebuilds from source if missing). It is effectively self-loading.
- First signal year = 1959 + `MIN_TRAIN_YEARS = 10` → 1969, but the backtest
  index starts at the first month-end on/after `first_valid + MonthBegin(2)`
  where `first_valid` is the latest asset inception (GLD, 2004-11) → the
  track record effectively starts **2005-01**.
- Class-level warmup parameter: `min_history_months = 14` (largely vestigial
  given the internal loading path).
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — but it never consumes the runner's panel at all
  (self-loading via `_load_inputs`), so the default trim is irrelevant to
  its signals. Treat it as panel-exempt by construction.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (regime assignment at each month-end;
  the k-means model itself is refit only each December).
- **Signal → execution (Convention A):** `B_d[t]` = decision at t; the
  runner's `B.shift(1)` applies the one-day execution lag. No pre-shift in
  the strategy.
- **Between signals:** monthly targets are forward-filled daily and held
  constant.

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example

December 2021 refit: training window 2002-01 → 2021-12, silhouette picks
k=3. Growth-sorted labels: regime 0 = weak-growth (e.g. 2008-09, 2020-03),
regime 1 = mid, regime 2 = strong growth. Suppose the weak-growth regime's
conditional moments give max-Sharpe weights 8% SPY / 40% IEF / 15% TLT /
10% GLD / 27% SHY, and a mid-2022 month-end assigns to regime 0 → the
portfolio holds that mix through the next month-end.

## 11. Reference results (for validation, not for fitting)

No aggregate CAGR/Sharpe/MaxDD figures are recorded in the file; `main()`
writes per-mode stats to `data/kmeansregime_validation.csv` (columns: mode,
CAGR, Sharpe, MaxDD, start, end, k_values). The docstring cites in-sample
episodes: 2008 −2.9% vs SPY −37%; 2009 −5.1% (missed rebound); 2013 −9.8%;
2022 −2.4%; 2010 +25.7%.

**STALE / re-run before quoting:** regenerate `data/kmeansregime_validation.csv`
on the current data before quoting any number. The trailing-20y refits and
the Oct 2026 window change mean any older figure reflects different code.

## 12. Known deviations from the source

1. **Reduced FRED-MD panel** (~50 series, series-by-series FRED pull), not
   the full ~128-series vintage file (unreachable: HTTP 403).
2. **k by silhouette over {2..6}** — the paper's k-selection is undisclosed.
3. **Growth-sorted labeling** — ours (label stability), not the paper's.
4. **Shrinkage + max-Sharpe allocation** (0.5/0.5 mean, 0.7/0.3 cov, SLSQP
   long-only) — ours.
5. **Trailing-20y refit window** (was expanding 1959→Y−1) — ours, for speed.
6. **Revised (not real-time) FRED values** — lookahead-bias caveat stands.
7. **Backtest 2005-01 → present** (GLD inception binds) vs the paper's
   longer window.
8. **Missing-macro fallback** (hold previous weights) — ours.

## 13. Pseudocode

```
INPUT: (self-loaded) macro panel P (shifted 1 month), daily prices X for SPY/IEF/TLT/GLD/SHY
R_m = monthly returns of the 5 assets (month-end, last trading day)
backtest months = from 2005-01
for each year Y from 1969:
    train = P[Y-20-01-31 : Y-1-12-31]           # trailing 20y
    Z = standardize(train, train stats); drop cols >10% NaN; fill rest w/ train mean
    k* = argmax silhouette over k in {2..6} (n_init=10, seed 42)
    regimes = kmeans labels, re-sorted by centroid growth score (INDPRO/PAYEMS/TCU)
    hist = R_m through Dec Y-1, dropna(how='any')
    for each regime r:
        if regime months >= 18:
            mu = 0.5*mean_r + 0.5*grand_mean; cov = 0.7*cov_r + 0.3*diag(cov_r); rf = mean_r(SHY)
        else: mu, cov, rf = grand moments
        w_r = max-Sharpe long-only SLSQP(mu, cov, rf)  # None on failure -> equal weights for the regime, counted
    for each month m in year Y (in backtest):
        if macro row missing: hold previous weights (or 100% SHY)
        else: r = nearest-centroid(P[m]); w(m) = w_r
        assert sum(w) == 1.0 (tol 1e-10)
forward-fill w daily; runner applies B.shift(1) execution lag
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) - 1)
```
