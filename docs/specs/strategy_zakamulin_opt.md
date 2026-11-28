# Implementation Spec — Zakamulin Optimal Regime-Dependent Allocation (2026)

**File:** `strategy_zakamulin_opt.py` (class `ZakamulinOptimalRegime`)
**Source:** Valeriy Zakamulin (2026), "Rethinking Trend Following: Optimal
Regime-Dependent Allocation", SSRN 6376479 (https://ssrn.com/abstract=6376479);
summaries: Alpha Architect (2026-05-01), CXO Advisory "Regime-Optimal Trend
Following" (2026-04-22).
**Replication status:** labeled reconstruction. The paper's exact
Sharpe-maximization derivation is not public (abstract only); the allocation
rule is reconstructed from the mechanism CXO Advisory describes: "100% long
for the regime with the highest estimated Sharpe ratio and exposures scaled
down across other regimes according to their relative signal-to-noise
ratios. Regimes with sufficiently negative estimates may reach 100% short,
but regimes with weak/very noisy signals have weights close to zero." The
rule below reproduces exactly that behavior.
**Spec scope:** the `ZakamulinOptimalRegime` class and its 5 registry modes
in `ZAKAMULIN_OPT_MODE_REGISTRY`. The `zakamulin_opt_taa` multi-asset mode is
an ORIGINAL RESEARCH extension (not from the paper).

## 1. Modes

| Mode | `n_regimes` | `long_only` | `multi_asset` | Construction |
|---|---|---|---|---|
| `zakamulin_opt_2regime` | 2 | False | False | Single-asset (SPY), long/short, w ∈ [−1, +1] |
| `zakamulin_opt_2regime_longonly` | 2 | True | False | Single-asset (SPY), w ∈ [0, 1], rest in T-bills |
| `zakamulin_opt_4regime` | 4 | False | False | Single-asset (SPY), long/short, w ∈ [−1, +1] |
| `zakamulin_opt_4regime_longonly` | 4 | True | False | Single-asset (SPY), w ∈ [0, 1], rest in T-bills |
| `zakamulin_opt_taa` | 2 | True | True | Per-asset 2-regime optimal exposure on SPY/EFA/IEF/VNQ/GLD/DBC, long-only, normalized to 100% across assets, rest in T-bills |

Tickers per mode: single-asset modes use `{"equity": "SPY", "cash":
"T-bill (FF RF series)"}`; `zakamulin_opt_taa` uses
`{"universe": "SPY/EFA/IEF/VNQ/GLD/DBC", "cash": "T-bill (FF RF series)"}`.
`TAA_UNIVERSE = ["SPY", "EFA", "IEF", "VNQ", "GLD", "DBC"]`.

## 2. Universe and data inputs

- **Prices:** monthly returns built by `_load_monthly(tickers)` via
  `data_loader.load_prices_with_fallback` → daily prices, de-duplicated,
  forward-filled → `month_end(px, "last")` → `.pct_change()`. Yahoo tickers:
  DBC, EFA, GLD, IEF, SPY, VNQ.
- **Risk-free / excess-return basis:** French monthly `RF` (/100) from
  `data/french_ff5_monthly.parquet` (`_load_rf`). All regime detection and
  estimation is on **excess returns** `ex = r_asset − RF`, aligned to the
  monthly return index (RF reindexed, NaN → 0.0).
- **Panel contract: de facto SELF_LOADING (undeclared).** `run()` →
  `run_monthly_direct()` with no panel argument → `_load(None)` →
  `_load_monthly(required_tickers())`. The runner's daily panel `S` is
  **ignored** on the runner path. The class does not set `SELF_LOADING =
  True` and does not override `prepare_panel`; `required_tickers()` returns
  `["SPY"]` (single-asset) or the 6-ticker TAA universe so the runner still
  builds a panel for it. See §8.2 for the latent `run_daily_direct` hazard
  this creates.

## 3. Regime detection (per month-end m, from monthly excess returns)

Constants: `LOOKBACK_12M = 12`, `BURNIN_MONTHS = 60`, `MIN_REGIME_OBS = 12`,
`COST_BPS = 0.0002` (2 bps on traded value).

Signals at month m: `sig12[m]` = trailing-12m mean of monthly excess
(`rolling(12).mean()` ending at m); `sig1[m]` = month m's excess.

**2-regime** (Moskowitz-Ooi-Pedersen style): bull (state 0) iff
`sig12[m] >= 0`, else bear (state 1).

**4-regime** (Goulding-Harvey-Mazzoleni "dynamic speed" style; same state
definitions as the library's `momentumturningpoints`):

| sig12 | sig1 | State |
|---|---|---|
| ≥ 0 | ≥ 0 | 0 = bull |
| ≥ 0 | < 0 | 1 = correction |
| < 0 | < 0 | 2 = bear |
| < 0 | ≥ 0 | 3 = rebound |

All comparisons use `>= 0` for the non-negative branch — exactly 0.0 counts
as bull/up.

## 4. Regime-optimal exposure (per month-end m)

**Estimation window:** expanding pairs `(regime_s → excess_{s+1})` for
`s ∈ [BURNIN_MONTHS, m−1]`, built incrementally: for each m from 60 upward,
the history arrays are extended with newly eligible s (pairs use excess at
s+1 ≤ m, so no lookahead). A weight is emitted only when the history holds
≥ `MIN_REGIME_OBS` (12) pairs. Months with non-finite sig12/sig1 are
skipped (no pair appended — see §8.3 for the freeze quirk).

**Per-regime statistics** (`_optimal_weight`): for each regime r,
`xs` = next-month excess values observed in regime r; if `len(xs) < 12`,
fall back to the **pooled** all-regime history (shrinkage to the grand
mean). `mu_r = mean(xs)`; `sig_r = std(xs, ddof=1)` (NaN if ≤ 1 obs);
non-positive or non-finite sig_r → treated as NaN → Sharpe 0 for that
regime.

**Exposure formula:**

```
S_r  = |mu_r| / sig_r            # gross Sharpe per regime
w_r  = sign(mu_r) * S_r / max_j(S_j),  clipped to [-1, +1]
if long_only: w_r = max(0, w_r)
if max_j(S_j) <= 0: w = 0
```

The regime with the best estimated gross Sharpe gets ±100% (sign of its
mean); other regimes scale by relative signal-to-noise; sufficiently
negative regimes go short up to −100%; weak/noisy regimes sit near zero.
`sign(0) = 0` → zero weight.

**Weight placement:** `w.iloc[m + 1] = wt` — the exposure chosen from month
m's regime is recorded at **month m+1** (see §7/§8.1 on the timing
convention). First eligible m = 60 (burn-in); the loop runs
m ∈ [60, n−2], so no signal is emitted for the last month.

## 5. Portfolio construction

**Single-asset modes** (funded construction, monthly):

```
gross[m] = w[m] * r_a[m] + (1 - w[m]) * RF[m]
```

w in the asset, (1−w) in T-bills earning RF. For long/short modes w < 0
implies a cash weight > 1 (short proceeds plus cash — the code's funded
formulation, as written).

**TAA mode:** per-asset long-only optimal weights `W` (assets × months);
each row normalized: `W = W / max(row_sum, 0)` via
`W.div(tot.where(tot > 1e-12, NaN)).fillna(0)` — rows with zero total stay
zero. Rest in T-bills:

```
gross[m] = Σ_a W[m,a]*r_a[m] + (1 - Σ_a W[m,a]) * RF[m]
```

**Costs:** `net = gross − COST_BPS * traded`; single-asset
`traded = |Δw|` (first live month: `|w|` — entry pays full notional);
TAA `traded = Σ_a |ΔW_a|`. `equity = cumprod(1 + net)`.

**Output trim:** single-asset: `w.loc[first |w|>1e-12 :]`; TAA:
`W.loc[first row with Σ|W|>1e-12 :]` (TAA re-trims after normalization).
Single-asset raises `ValueError("Insufficient history for burn-in")` if no
weight is ever emitted.

**`AlgoResult` frames:** `X` = monthly gross-return factors
`(1 + m).fillna(1.0)`; `W` = monthly weights; `res._port_net` / `res._equity`
= strategy's own accounting (used by `main()`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Regime boundary | `>= 0` counts as bull/up (2- and 4-regime) |
| Thin regime (< 12 obs) | Pooled all-regime estimates |
| Zero/NaN regime Sharpe | Contributes 0; `max S ≤ 0` → w = 0 |
| Exposure ties | Exact ties share the max; both get ±100% — no tie-break needed (continuous formula) |
| `sign(0)` | 0 → zero weight |
| TAA zero-total row | Stays all-zero (100% T-bills that month) |

## 7. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; the exposure is recomputed every
  month-end from the expanding window (estimates evolve as history grows).
- **Signal → execution (CODE-BUG — convention violation, see §8.1):** the
  code records the weight chosen from month m's regime at **month m+1**
  (`w.iloc[m+1]`). The strategy's own accounting (`res._equity`, `main()`)
  applies it to month m+1's returns with no further lag. The runner applies
  Convention-A `B.shift(1)` to the monthly `B` frame — a **one-month** shift —
  so in the full-library run every allocation is held one month later than
  the strategy intends (signal at m earns month m+2).

## 8. Known bugs / quirks (flagged, as coded)

1. **CODE-BUG — extra month of lag in the runner (convention violation).**
   Weights are placed at the effective month (m+1) rather than the signal
   month m (Convention A: `B[t]` = decided at close t; the runner shifts).
   Runner-path results therefore carry one unintended extra month of lag vs
   the strategy's own `res._equity` / `main()` figures. Same class as the
   Zweig inner-shift fixed Oct 15, 2026 (#150), but at monthly granularity.
   Fix wave: record at signal month m and let the runner's shift apply the
   single intended lag.
2. **CODE-BUG (latent) — `run_daily_direct(prices_daily)` misinterprets a
   daily panel.** It forwards `prices_daily` to `run_monthly_direct` →
   `_load`, which stores a non-None panel **as-is** in `self._m` — i.e. a
   daily *price* panel would be treated as a monthly *return* series
   (excess = prices − monthly RF!). The runner never calls this path
   (it calls `run()` → self-loaded monthly), so current results are
   unaffected — but the public method would silently compute garbage if
   invoked with a daily panel. Needs a guard or removal in the fix wave.
3. **History-freeze on NaN signals.** In `_weights_single`, the incremental
   history builder `break`s out of its catch-up `while` loop at the first
   month s with non-finite sig12/sig1 — and retries the same s next month,
   so **history stops growing permanently after the first gap**. Benign in
   practice (post-burn-in signals on finite data are finite), but the loop
   as written cannot skip over a gap.
4. **Undeclared self-loading** (same as indrot): the runner builds a panel
   from `required_tickers()` that `run()` discards; no `SELF_LOADING = True`,
   no `prepare_panel` override.
5. `from_registry` pops `"label"` from the config copy before constructing
   (labels are display-only); extra kwargs update the config.

## 9. Worked example (schematic, 2-regime long/short)

At month-end m (m ≥ 60): trailing-12m mean excess = −1.2% → bear regime
(state 1). Expanding history: bull months (state 0) show mu_0 = +0.9%,
sig_0 = 3.1% → S_0 = 0.29; bear months show mu_1 = −0.4%, sig_1 = 5.2% →
S_1 = 0.077. max S = 0.29. w = sign(−0.4%) × 0.077/0.29 = −0.266 → recorded
at month m+1: 26.6% short SPY, 126.6% in T-bills (funded form). If instead
the bear regime's estimated mean were +0.2% (bear rallies dominate the
history — the paper's "mildly positive" case), w = +0.077/0.29 ≈ +0.27
long, not short.

## 10. Reference results (for validation, not for fitting)

From the docstring SOURCE block (SPY monthly, 1999-03-31 → 2026-10-31,
2 bps costs; strategy's own accounting):

- `zakamulin_opt_2regime`: **7.58% CAGR / 0.61 Sharpe / −32.43% MaxDD**
- `zakamulin_opt_2regime_longonly`: **7.86% / 0.69 / −30.23%**
- `zakamulin_opt_4regime`: **5.47% / 0.50 / −24.49%**
- `zakamulin_opt_4regime_longonly`: **5.70% / 0.57 / −24.49%**
- `zakamulin_opt_taa`: **5.41% / 0.54 / −30.42%**

**Paper (for context, not validation):** OOS 1998–2025 across 18 diversified
French-index datasets — 2-regime avg Sharpe 0.208 → 0.506 vs TSM; 4-regime
0.496 → 0.628 vs dynamic-speed momentum. **No SPY-ETF figure exists in the
paper**, so there is no direct published number to validate against; the
docstring notes our 2-regime Sharpe (0.61–0.69) sits in the same ballpark as
the paper's OPT range — reported plainly. (Note: these figures use the
strategy's own accounting without the runner's extra month of lag — §8.1.)

## 11. Known deviations from the paper

1. **SPY ETF + FF T-bill series** instead of the paper's French index
   portfolios.
2. **60-month burn-in** instead of the paper's fixed training windows
   (1926–1968 / through-1997 / through-2003).
3. **Long-only variants and the multi-asset TAA mode are our extensions**
   (original research), not in the paper.

## 12. Pseudocode

```
INPUT: monthly returns m[a] per asset a; monthly RF rf
       (both built by _load_monthly / _load_rf; runner panel ignored)
for each asset a in universe (single-asset: just SPY):
    ex = (m[a] - rf).dropna()                      # monthly excess
    sig12 = rolling(12).mean(ex);  sig1 = ex
    hist_reg, hist_next = [], []
    for mm in [60 .. T-2]:                          # T = len(ex)
        if sig12[mm] or sig1[mm] non-finite: continue
        r = detect_regime(sig12[mm], sig1[mm])      # §3
        while len(hist_reg) < mm - 60:              # catch-up; §8.3
            s = 60 + len(hist_reg)
            if s >= mm or signals non-finite at s: break
            hist_reg.append(detect_regime(s)); hist_next.append(ex[s+1])
        if len(hist_reg) < 12: continue
        for regime rr: xs = hist_next[hist_reg==rr] or pooled if <12
            mu[rr]=mean(xs); sg[rr]=std(xs,ddof=1); S[rr]=|mu[rr]|/sg[rr]
        w = sign(mu[r]) * S[r]/max(S) clipped to [-1,1]
        if long_only: w = max(0, w)
        W_a[mm+1] = w                                # effective month; §8.1
# single-asset: gross = W*r_a + (1-W)*rf ; TAA: normalize rows to 1, rest RF
net = gross - 0.0002 * traded ;  equity = cumprod(1+net)
```
