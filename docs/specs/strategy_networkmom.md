# Implementation Spec — Network Momentum across Asset Classes

**File:** `strategy_networkmom.py` (class `NetworkMomentum`)
**Source:** Xingyue (Stacy) Pu, Stephen Roberts, Xiaowen Dong, Stefan Zohren,
"Network Momentum across Asset Classes", Oxford-Man Institute working paper, Aug 2023
(arXiv:2308.11294; open access, read via the arXiv HTML version).
**Replication status:** LABELED RECONSTRUCTION (simplified graph learning). The paper's
headline result — GMOM Sharpe 1.51 / 22% annualized at 15% vol target, 2000–2022 OOS on
64 continuous futures; raw-signal Sharpe 1.36 vs 0.94 for the own-momentum OLS baseline —
does NOT reproduce on our universe/period (documented negative, §9).
**Spec scope:** both registry modes (`networkmom`, `ownmom`).

## 1. Modes

| Mode | Graph | Role |
|---|---|---|
| `networkmom` | Lead-lag momentum-rank correlation network (annual refresh) | Reconstruction of the paper's GMOM |
| `ownmom` | Identity graph (no propagation) | Paper's LinReg individual-momentum baseline analog |

Both modes run the identical pipeline except for the propagation step (§4c) — this
isolates the network's value-add. The OLS refit cadence, features, and sizing are shared.

## 2. Universe (exact tickers and roles)

| Role | Value |
|---|---|
| `tickers.universe` | 17 liquid ETFs in 4 classes (fixed order): |
| equities | `SPY, QQQ, IWM, EFA, EEM` |
| rates | `TLT, IEF, SHY, LQD, HYG, TIP` |
| commodities | `GLD, DBC, USO` |
| fx | `UUP, FXE, FXY` |

`investable = universe` (all 17). No cash role — the book is long/short with gross
exposure normalized to 1.0 (§5).

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded `data/networkmom_inputs.csv` via `ensure_cache` (daily closes;
  cache built by `data/pull_networkmom.py`) — see §7.
- **Features (the paper's 8 individual momentum features, exact definitions):**
  - 5 volatility-scaled returns: `pct_change(d) / (EWM-60d vol × √d)` for d ∈ {1, 21, 63, 126, 252}.
  - 3 normalized MACDs: `macd(S,L) = EWM(1/S) − EWM(1/L)` for (S,L) ∈ {(8,24),(16,48),(32,96)};
    normalized by trailing-63d price-std, then divided by its own trailing-252d std.
  - All 8 winsorized at **±5 EWM standard deviations (half-life 252, min_periods 60)**.
- `DATA_SOURCES`: yahoo lists the 17 tickers (for the runner's downloader), csv lists
  `networkmom_inputs.csv` + the validation file. The strategy itself reads the CSV.

## 4. Signal computation

### 4a. Feature cube (daily)

`Uarr`: (day × 17 assets × 8 features). Composite momentum = NaN-aware mean over the 8
features. **Cross-sectional ranks** per day: `(argsort(argsort(comp)) + 1) / count_valid`
(NaN where the composite is NaN).

### 4b. Graph learning (annual, year-end refresh)

At **every** year-end y (graphs for years before `REFIT_START_YEAR` = 2011
are also learned — the OLS training in §4d needs the graph that was in
effect at each historical training month), on the trailing 252 trading days of
momentum ranks (window starts 504 business days before year-end, tailed to 252):

```
for each pair (i, j):
    A_ij = max(0, mean(corr(rank_i[t−1], rank_j[t]), corr(rank_j[t−1], rank_i[t])))  # 1-day lead-lag, both directions
assets with < 200 valid observations in the window are isolated (no edges)
keep top-5 neighbors per asset (GRAPH_TOPK), no self-edges
symmetrize: A = max(A, Aᵀ)
normalize: Ã = D^(−1/2) A D^(−1/2)   (paper eq. 6; isolated assets get 0)
```

This lead-lag rank-correlation graph REPLACES the paper's convex smooth-graph-learning
optimization (deviation (a) — causal but far cruder).

### 4c. Propagation (networkmom only)

`ũ = Ãu` via `_propagate`: rows whose own features are NaN, or that have a positive-weight
edge to a NaN-featured neighbor, come back all-NaN (skipped downstream); otherwise
`(A @ Uf)` exactly (invalid neighbors can only carry zero-weight edges by construction).
`ownmom` skips propagation (identity graph = own features).

### 4d. Pooled OLS (annual refit, expanding)

At each year-end y ≥ 2011: training month-ends through November of y. For each consecutive
month pair (p0, p1): features `Ud` (propagated iff networkmom) at p0; target =
next-month vol-scaled return `r(p0→p1) / (σ(p0) × √21)` per asset, where σ is the
EWM-60d vol. Rows kept iff features finite, target finite, σ > 0. Pooled OLS
(with intercept) over all assets × months; refit kept iff ≥ `36 × 5 = 180` training rows
(`OLS_MIN_MONTHS × 5`), else `betas[y] = None` (no signals that year).

**Causal propagation (fixed Nov 17, 2026):** for networkmom, each training
month p0's features are propagated with the graph in effect at p0 — the
same year-end graph the signal path (§4e) would have used for that month
(`yy_p = p0.year if p0.month == 12 else p0.year − 1`). Training rows whose
in-effect graph does not exist or has no edges are skipped. Before the
fix, ALL training months were propagated with the refit year's graph
(learned from data through Dec y) — a future-graph lookahead in
coefficient estimation; the out-of-sample signal path was already causal.

### 4e. Month-end signals

For each month-end t: use the graph and beta from the **latest completed year-end**
(`yy = t.year if t.month == 12 else t.year − 1`). If `betas[yy]` is None → no signal.
Forecast `ŷ = Ud·β[:8] + β[8]`; position `x = sign(ŷ)`; drop zero forecasts.
**Sizing (deviation (e)):** inverse-vol tilt —
`w_i = x_i / (σ_ann,i) / Σ_j 1/σ_ann,j`, so **gross exposure = 1.0**
(the paper uses `(1/N)·x_i·(0.15/σ_i)` with a 15% portfolio vol target; no portfolio-level
vol rescaling here, no transaction costs — repo gross convention).
Rows with no valid positions are dropped (`B.abs().sum > 1e-12`).

## 5. Portfolio construction

- `B` is month-end × 17 assets; entries are signed weights summing to gross 1.0
  (long/short, dollar-neutral-ish by construction of the inverse-vol normalization —
  not explicitly constrained to net zero).
- `X` in the returned `AlgoResult` is **monthly** (month-end closes `pct_change`),
  aligned to `B`'s index — this is a monthly-cadence strategy (deviation (c)), not daily.
  `main()` applies `B.shift(1)` (runner Convention A) before computing stats.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Graph top-5 | per-asset top-5 by weight; ties below the 5th weight cut together (`row[row < thr] = 0`) |
| Sign forecasts | `np.sign`; exact 0 → dropped (no position) |
| Missing beta year | no signal emitted for that year's months |
| NaN features/neighbors | asset skipped (all-NaN propagated row) |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 54`.
- Effective warmup: 252d feature warmup + 252d graph lookback + 36-month OLS training
  (`≥180` rows). First OOS month-end **2012-01** (limited by HYG/UUP/FXY inceptions +
  feature warmup + 36-month OLS training); measured window in the docstring starts
  **2011-12-30** (first signal month-end).
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel`. The strategy
  **self-loads its panel** (`_load_inputs()` → `ensure_cache("networkmom_inputs.csv")`)
  and `run(S)` ignores its argument entirely (`run_daily_direct(None)` loads inputs).
  The runner's trim-to-common-valid-period default is **moot**.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Graph and OLS beta refresh **annually** at year-ends;
  month-end signals within a year reuse the latest completed year-end's graph+beta.
- **Signal → execution:** month-end-T weights apply to the following month (T+1);
  `main()` implements this with `B.shift(1)` on the monthly frame. No lookahead.
- **Between signals:** weights held constant for the month.

## 9. Reference results (for validation, not for fitting)

Measured (docstring, monthly, 2011-12 → 2026-10, `__main__` path;
re-measured Nov 17, 2026 after the causal-propagation fix in §4d):

- `networkmom`: **1.82% CAGR / 0.52 Sharpe / −12.31% MaxDD**
  (pre-fix: 1.52% / 0.48 / −7.31%)
- `ownmom`: **1.18% CAGR / 0.37 Sharpe / −11.48% MaxDD** (unchanged by
  the fix — it never propagates)
- **The paper's 1.51 vs 1.13 Sharpe gap does NOT reproduce** — documented negative.
  A daily-frequency diagnostic on the pre-fix build was outright negative
  (networkmom −0.70 / ownmom −0.30 Sharpe); the 2021 monthly information
  coefficient averaged −0.016 on the pre-fix build (the lead-lag rank
  graph carries no demonstrated predictive power here). Likely causes: (1) 17 equity-beta-dominated
  ETFs vs the paper's 64 diverse futures; (2) 2012–2026 secular bull market with few
  crisis regimes; (3) the lead-lag proxy is far cruder than smooth graph learning.
  "Keep as a documented negative; do NOT present as a working strategy."
- Per-mode validation CSVs: `data/networkmom_validation_*.csv` (written by `__main__`).

## 10. Known deviations from the paper (all documented, all causal)

- **(a) Graph learning:** lead-lag rank-correlation network (annual) replaces the paper's
  convex optimization (daily, 5-lookback ensemble).
- **(b) Universe:** 17 ETFs in 4 classes vs 64 continuous futures.
- **(c) Rebalance:** month-end signals held a month (Convention A) vs daily trading.
- **(d) OLS:** refit annually (expanding, ≥36 months) vs every 5 years; target is
  next-MONTH vol-scaled return.
- **(e) Sizing:** gross normalized to 1.0 with inverse-vol tilt vs the paper's
  `(1/N)·x_i·(0.15/σ_i)` and 15% portfolio vol rescaling.
- **(f)** No transaction costs (repo gross convention).

## 11. Ambiguity flags (code is normative; say so)

1. **`_compute_monthly_weights` contains a stray no-op line** `len(assets)` (result
   discarded) — harmless; do not replicate as logic.
2. **Monthly, not daily, `AlgoResult`:** `X` and `B` are month-end frames. A builder
   wiring this into a daily engine must aggregate at month-ends; the `B.shift(1)` in
   `main()` shifts by one MONTH, not one day.
3. **`strict=True` in `zip(tr[:-1], tr[1:], strict=True)`** (and in the signal loop's
   `zip(month_ends, me_pos, strict=False)`) — Python 3.10+ semantics; the first is an
   assertion of equal length, the second tolerates mismatch.
4. **`run_daily_direct` raises `RuntimeError`** if no valid weights exist — fail loudly.

## 12. Pseudocode

```
INPUT: self-loaded daily closes P for 17 ETFs (networkmom_inputs.csv)
compute 8 momentum features daily (5 vol-scaled rets + 3 norm MACDs, winsorized ±5 EWM-sd)
each year-end y ≥ 2011:
    A_y = lead-lag rank-corr graph on trailing 252d (top-5/asset, symmetrized, D^-1/2AD^-1/2)
    train pooled OLS (intercept) on month pairs through Nov(y): target = next-month ret/(σ√21)
         keep beta iff ≥180 training rows
for each month-end t:
    (A, β) = latest completed year-end's
    U = features(t); if networkmom: U = propagate(U, A)  (NaN-safe)
    ŷ = Uβ + b; x = sign(ŷ) [drop zeros]
    w_i = x_i/σ_ann,i / Σ_j 1/σ_ann,j        # gross 1.0, inverse-vol
    emit w for t                              # applies to month t+1
```
