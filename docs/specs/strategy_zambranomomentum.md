# Implementation Spec — Zambrano/Vitral Long-Only Multi-Asset Momentum (2022)

**File:** `strategy_zambranomomentum.py` (class `ZambranoMomentum`)
**Source:** Enrique A. Zambrano & Carlos Rizzolo (Vitral Advisors),
"Long-only multi-asset momentum: searching for absolute returns"
(SSRN 4199648, Sept 2022). Local PDF: `docs/literature/ssrn-4199648.pdf`.
Paper backtest: daily observations 12/31/2003 → 05/31/2022, Bloomberg
total-return indexes (pre-inception ETF history spliced with underlying
index total returns), no transaction costs/fees.
**Replication status:** labeled reconstruction — one vol metric matches the
paper exactly (scores 1/2: 11.60% = 11.60%), but full validation vs paper
figures is not done ("needs review" per the docstring).
**Spec scope:** the `ZambranoMomentum` class and its 5 registry modes in
`ZAMBRANO_MODE_REGISTRY`. Throughout, the implementation uses the paper's
PREFERRED specification: the "scores approach" aggregation with the
DIVISIVE correlation adjustment (alternative #2). Pure-momentum (no
adjustment) and the multiplicative adjustment (alternative #1) tables are
not modeled. Ensemble+protection combinations (paper Table 6 "Ensemble,
low/mid protection") are not implemented.

## 1. Modes

| Mode | `aggregation` | `neg_threshold` | `protection_q` | Paper table row |
|---|---|---|---|---|
| `zambrano_scores_half` | scores | 0.5 | None | Table 4 divisive, scores 1/2 |
| `zambrano_scores_third` | scores | 1/3 | None | Table 4 divisive, scores 1/3 (conservative) |
| `zambrano_ensemble` | ensemble | 0.5 | None | Table 4 divisive, ensemble |
| `zambrano_protect_low` | scores | 0.5 | 0 | Table 6, scores 1/2 low |
| `zambrano_protect_mid` | scores | 0.5 | 1 | Table 6, scores 1/2 mid |

`top_n = 5` (TOP_N) for all modes. `from_registry()` accepts keyword
overrides of `aggregation`, `neg_threshold`, `protection_q`.

## 2. Universe (exact tickers and roles)

**Risk-on (13, fixed order):**
`SPY, QQQ, IWM, VGK, EWJ, EEM, VNQ, DBC, DBA, GLD, LQD, HYG, TLT`
(order matters for deterministic tie-breaking, §6).

**Risk-off (2):** `SHV` (cash), `IEF` (medium-term Treasuries).

Full traded universe = 15 Yahoo tickers (`DATA_SOURCES` yahoo list;
`INVESTABLE = sorted(set(...))`). `compute_valid_start_date` raises
`ValueError` if any of the 15 is missing from the panel. SHV incepted Jan
2008, so the ETF backtest starts ~Feb 2009 (vs the paper's Dec 2003).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`; the
  paper's Bloomberg total-return indexes are proxied, NOT spliced
  pre-inception — clean real tickers only, A6).
- **Month-end definition:** the actual last trading day of each calendar
  month — `groupby(index.to_period("M")).tail(1)` on rows where any ticker
  is non-NaN — NOT `resample("ME")`. `mpx` = month-end closes; rows are
  consecutive calendar months.
- **Panel contract:** no `prepare_panel` override — the runner's default
  trims to the common valid period. `run()` calls
  `strip_until_all_tickers_valid(S)` before `run_daily_direct`.
- **No lookahead:** every signal at month-end t uses only closes/returns ≤ t;
  the month-t signal is recorded at t and applied to month t+1 (§7).

## 4. Signal computation (per month-end t)

`SPECS` = 9 (measure, lookback) pairs: `("TR",3), ("TR",6), ("TR",12),
("PMA",50), ("PMA",100), ("PMA",200), ("RA",3), ("RA",6), ("RA",12)` —
TR/RA lookbacks in **calendar months**, PMA lookbacks in **trading days**.

Let `t` be month-end t (index k in the month-end list `me`), `P` daily
closes, `mpx` month-end closes.

**Measure 1 — total-return momentum (TR), n ∈ {3,6,12} months:**
requires k ≥ n. `t0 = me[k−n]` (formation start, exclusive).
`r = mpx[t] / mpx[t0] − 1`.

**Measure 2 — price minus moving average (PMA), n ∈ {50,100,200} days:**
`sma_n(t)` = trailing-n-day simple moving average of daily closes.
`r = P[t] / sma_n(t) − 1`.

**Measure 3 — risk-adjusted momentum (RA), n ∈ {3,6,12} months:**
requires k ≥ n. `num = ln(mpx[t] / mpx[t0])`;
`den = Σ |daily log returns|` over the window (t0, t];
`den = NaN` where the sum is 0 (zero-variance guard → `r = NaN`).
`r = num / den` (efficiency-ratio style: penalizes "inefficient" trends).

**Correlation adjustment (paper's preferred "alternative #2", divisive):**
`rho` = correlation of the asset's **daily simple returns** with the
**equally-weighted 13-asset risk-on portfolio's** daily returns, over the
signal's formation window ((t0, t] for TR/RA; last n trading days for PMA).
`rho = NaN → 0.0` (degenerate zero-variance guard).
`phi = r / (1 + rho)` — positive rho penalizes, negative rho enhances.
The same `phi` is computed for the 2 risk-off assets (rho vs the same
13-asset portfolio) — assumption A3; the paper does not define the risk-off
ranking.

All three frames per spec are stored: `raw` (r, 13 risk-on),
`phi` (adjusted, 13 risk-on), `phi_o` (adjusted, 2 risk-off). Any NaN in a
month-end row = warmup/insufficient data.

## 5. Portfolio construction

### 5a. Scores approach (`zambrano_scores_half`, `zambrano_scores_third`,
`zambrano_protect_low`, `zambrano_protect_mid`)

1. **Aggregate scores** (assumption A1 — the paper describes the scores
   approach but not the point scheme): per signal, rank the 13 risk-on
   assets by `phi` descending (average-rank ties); points = `14 − rank`
   (13 for #1 … 1 for #13); sum points across the 9 signals → `total`.
2. **Absolute-momentum filter:** `neg[a]` = # of the 9 **raw** (pre-adjustment)
   signals with `r < 0` for asset a (A5 — sign is unchanged by the divisive
   adjustment since 1+rho > 0). Strict "more than" threshold:
   `is_neg[a] = neg[a] > neg_threshold × 9` → threshold 0.5 ⇒ **≥ 5 of 9**;
   threshold 1/3 ⇒ **≥ 4 of 9**.
3. **Top-5 selection:** `picks` = 5 assets with largest `total`
   (`nlargest(5)`; ties → earlier in RISK_ON order, §6).
4. **Risk-off substitution:** each pick with `is_neg` is replaced by
   `best_off[t]` — the risk-off asset with the highest aggregate score,
   computed as: per signal rank `phi_o` descending, points = `3 − rank`,
   summed across 9 signals, `idxmax` (A3). Substituted weight accumulates:
   two substituted picks → 2/5 in the same risk-off asset.
   Base row: `row[leg] += 1/5` per pick (leg = pick or its substitute).
5. **Protection layer** (`protect_low`/`protect_mid` only):
   `n_neg[t]` = # of risk-on assets with `is_neg` (all 13, not just picks);
   `E[t] = max(1 − n_neg[t] / (13 − q×13/4), 0)` —
   q=0: `E = 1 − n_neg/13`; q=1: `E = 1 − n_neg/9.75`.
   Final row = `E × w_base`; `row[best_off[t]] += 1 − E` (A4).

### 5b. Ensemble approach (`zambrano_ensemble`)

Each of the 9 signals is its own sub-strategy: top-5 by that signal's `phi`
(1/5 each); a pick with that signal's raw `r < 0` is replaced by **that
signal's** best risk-off asset (`phi_o` `idxmax` for the spec; all-NaN
warmup rows filled with −inf, guarded by the `valid` mask). The 9
allocation vectors are averaged — each sub-strategy contributes
`(1/5)/9` per pick. `neg_threshold` 0.5 is registered but the ensemble
branch uses a per-signal `raw < 0` test (equivalent to "≥ 1 of 1").

### 5c. Validity gate and weight invariant

A month-end is valid only if **every** signal is defined for **all 15**
assets (`_valid_months`); invalid month-ends get zero weights (warmup, no
zero-filling of signals). On every valid month-end, weights sum to exactly
1.0 (checked to 1e-10; violation raises `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-5 ranking ties (scores) | `nlargest` — earlier in RISK_ON order wins (pandas keeps order of appearance) |
| Per-signal rank ties | `rank()` default average method → `14 − rank` points shared |
| Negative-momentum count | Strict `raw r < 0` per signal; strict `> threshold×9` |
| Best risk-off ties | `idxmax` — first max in column order (SHV before IEF) |
| Zero-variance windows | `rho → 0`, RA denominator → NaN (signal undefined) |

## 7. Warmup, validity, and start of track record

- `min_history_months = 13` (constructor).
- Binding signal requirements: TR/RA need k ≥ 12 month-ends; PMA needs 200
  trading days of history. `compute_valid_start_date` = first month-end
  where all 9 signals are defined for all 15 assets (raises `ValueError` if
  none). With SHV from Jan 2008, the first valid month-end is ≈ Jan 2009;
  the docstring states the backtest starts Feb 2009.
- `run()` strips the panel to all-tickers-valid first, so the signal loop
  never sees ragged inception edges.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Fully rebalanced every month-end.
- **Signal → execution (CODE-BUG — double lag, see §11.1):** the monthly
  weights decided from month-end M's signals are recorded at M. `B_d` is
  then built as `monthly_weights.reindex(combined).ffill().shift(1)` — an
  **inner one-trading-day shift baked into the strategy**. The runner
  *additionally* applies its Convention-A `B.shift(1)` in
  `_portfolio_returns`. Net effect: the allocation decided at month-end M
  first earns returns on the **second** trading day of month M+1, not the
  first — one extra day of lag vs the library convention (and vs the
  docstring's "signals at month-end M apply to month M+1"). `main()` also
  double-shifts (`res.B.shift(1)` on the already-shifted frame), so its
  printed validation figures embed the same extra day. This is the same bug
  class as the Zweig inner-shift fixed Oct 15, 2026 (#150) — Zambrano still
  has it.
- **Between signals:** target weights held constant (forward-filled) each
  trading day until the next month-end. No intra-month trading.
- **Daily returns accounting:** `X_d = px.pct_change(fill_method=None)
  .add(1.0).fillna(1.0)`; runner: `(B.shift(1) * (X − 1)).sum(axis=1)`.

## 9. Worked example (scores_half, schematic)

At month-end t, the 9-signal aggregate `total` ranks: QQQ, SPY, GLD, IWM,
EEM top-5. Raw-signal negative counts: GLD 6/9 (is_neg, threshold ≥5),
others ≤4. `best_off[t]` = IEF. Base row: QQQ 1/5, SPY 1/5, IWM 1/5, EEM
1/5, IEF 1/5 (GLD substituted). For `protect_low` (q=0): suppose 4 of the
13 risk-on assets are `is_neg` → E = 1 − 4/13 ≈ 0.692; final = 0.692 × base
row, plus (1 − 0.692) ≈ 0.308 added to IEF. (Recorded at t; effective per
§8's double-lag caveat.)

## 10. Reference results (for validation, not for fitting)

Paper-map `results_comparison` (ours: 2008-05 → 2026-10, ETF, no costs;
paper: 12/31/2003 → 05/31/2022, Bloomberg TR, no costs; format CAGR/MaxDD
vol):

- `zambrano_scores_half`: ours **8.91% / −22.44% vol 11.60%** vs paper
  11.08% / −22.30% vol 11.60% — **volatility EXACT match**
- `zambrano_scores_third`: ours **9.01% / −19.46% vol 11.33%** vs paper
  12.01% / −14.47% vol 11.22%
- `zambrano_ensemble`: ours **7.86% / −23.05% vol 10.62%** vs paper
  9.75% / −17.74% vol 10.55%
- `zambrano_protect_low`: ours **8.05% / −11.92% vol 9.03%** vs paper
  9.51% / −11.66% vol 8.81%
- `zambrano_protect_mid`: ours **7.65% / −9.42% vol 8.53%** vs paper
  8.95% / −10.29% vol 8.27%

Paper appendix (2010–2019): regular ~8.2% CAGR, protective ~7.4% (`main()`
prints the 2010–2019 sub-window for comparison). Paper's own risk metrics:
P(1Y rolling return > 0%) and P(1Y > −5%) (`main()` computes both).

## 11. Known bugs / quirks (flagged, as coded)

1. **CODE-BUG — double execution lag (§8).** Inner `.shift(1)` in
   `run_daily_direct` stacks with the runner's `B.shift(1)`: positions go
   live one trading day late vs Convention A and vs the docstring. Fix
   wave: remove the inner shift (as done for Zweig, #150) so the runner's
   shift is the single lag.
2. **Dead code:** the dict comprehension `{d: k for k, d in
   enumerate(me)}` in `_compute_signals` is built and discarded;
   `_ensemble_weights` calls `self._best_risk_off(sig)` and discards the
   result. Harmless but confusing — cleanup candidate.
3. **Ensemble negative test vs registry threshold:** the ensemble branch
   substitutes on per-signal `raw < 0` (1 of 1), not on the registered
   `neg_threshold` (0.5). Documented as coded; the registry's 0.5 is
   effectively unused by the ensemble path.
4. **Docstring status:** DRAWDOWN ANATOMY is "needs review — populate from
   a validation run"; full paper-vs-code validation is open (only the
   scores-half vol matches exactly).

## 12. Known deviations from the paper

1. **ETF window vs spliced history:** no pre-inception splicing with
   underlying indexes (clean real tickers only, A6) — backtest starts Feb
   2009, not Dec 2003.
2. **Scores point scheme** (14−rank, summed equally) is our assumption (A1);
   the paper describes the approach without the point details.
3. **rho measurement window** = the signal's own formation window vs the
   13-asset EW portfolio (A2); the paper only shows 12-month average
   correlations descriptively.
4. **Risk-off ranking** (3−rank points on `phi_o`) is our assumption (A3).
5. **Protection interaction** `E·w_base + (1−E)·best_risk_off` is our
   formalization (A4).
6. **Month-end = last trading day of calendar month;** 3/6/12m lookbacks in
   calendar months; 50/100/200-day SMAs and correlations in trading days
   (A7).

## 13. Pseudocode

```
INPUT: daily closes P for 15 tickers (13 risk-on R, SHV/IEF risk-off)
me = actual last trading day of each calendar month; mpx = P[me]
logret = daily log returns; simpret = daily simple returns
ew = mean(simpret[R], axis=1)                        # 13-asset EW portfolio
for (measure, n) in SPECS:                           # 9 signals
    for k, t in enumerate(me):
        if measure in (TR, RA):
            if k < n: continue
            t0 = me[k-n]; r = P[t]/P[t0]-1  (TR)  or  ln(P[t]/P[t0])/Σ|logret| (RA)
            win = (t0, t]; rho = corr(simpret[win], ew[win])
        else:  # PMA
            r = P[t]/sma_n(t) - 1
            win = last n trading days; rho = corr(simpret[win], ew[win])
        rho = fillna(0);  phi = r/(1+rho)            # also for SHV/IEF
# scores approach:
total = Σ_specs (14 - rank_desc(phi[spec]))          # per-signal points
neg[a] = Σ_specs (raw[spec][a] < 0);  is_neg = neg > threshold*9
picks = nlargest(5, total)                            # ties → RISK_ON order
best_off = idxmax over Σ_specs (3 - rank_desc(phi_o[spec]))
w = 0; for a in picks: w[best_off if is_neg[a] else a] += 1/5
if protection_q is not None:
    E = max(1 - Σ_a is_neg[a]/(13 - q*13/4), 0)
    w = E*w;  w[best_off] += 1-E
# ensemble approach:
w = mean over specs of (top-5 by phi[spec], 1/5 each,
     per-spec raw<0 picks → that spec's best risk-off)
record w at month-end t                               # then §8 double-lag
# Daily: ffill w; runner (B.shift(1)) — plus the code's inner shift(1):
# position live from the 2nd trading day of month t+1 (CODE-BUG §11.1)
```
