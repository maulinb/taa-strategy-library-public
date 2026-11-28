# Implementation Spec — Spectral-Clustering Stat-Arb (Leung/Aligrithm)

**File:** `strategy_spectralarb.py` (class `SpectralArb`, book built by
`build_book()` / `_cluster_month()`)
**Source:** Raymond Leung's stat-arb grid, written up by Aligrithm
(Sep 2026), "Stat-Arb Is a Clustering Problem: Multi-View Spectral >
Any Signal". https://aligrithm.com/stat-arb-is-a-clustering-problem-multi-view-spectral-any-signal/
**Replication status:** LABELED RECONSTRUCTION (simplified clustering). The
article is a practitioner write-up of Leung's experiment grid, not a formal
paper; exact code was not published. We implement the described best book's
structure with documented simplifications.
**Spec scope:** the single mode `spectralarb`.

## 1. Modes

| Mode | Construction |
|---|---|
| `spectralarb` | Monthly rebalance on PIT S&P 500 members: multi-view spectral clustering (25 clusters), within-cluster 60-day residual z-score entry/exit (OU proxy), dollar-neutral 50/50 gross, 5bps half-turnover cost. |

## 2. Universe (exact tickers and roles)

No fixed ticker list — the universe is the **S&P 500 point-in-time
membership** on each signal date (via `members_on("sp500", T)`), filtered
to names with ≥ 200 valid daily observations (`MIN_PRICE_OBS = 200`) in
the trailing 252-trading-day price window AND complete PIT fundamental
features. The strategy is self-contained: `required_tickers()` returns a
benign `["SPY"]` only so the runner's non-empty-panel gate passes; the
frame itself is unused.

Candidate gate: clustering is skipped unless there are ≥ `2 × 25 = 50`
eligible names; cluster count `n_cl = min(25, max(2, n_candidates // 10))`.

## 3. Data inputs and point-in-time timing

- **Prices:** own PIT OHLCV panel (`stock_pit.load_ohlcv()` — constituent
  closes and opens), monthly month-ends as rebalance dates.
- **Fundamentals:** `data/fundamentals_ttm_pit.parquet` — PIT TTM
  fundamentals, indexed by month-end, (field, ticker) columns.
- **Fundamental features** (PIT month ≤ signal month-end T): log market
  cap, EBITDA margin, ROE, leverage, cash ratio.
- **Price view:** 252-trading-day trailing window, strictly through T
  (inclusive), log daily returns; correlation matrix clipped to [0, 1].
- **Fundamentals view:** RBF affinity on the cross-sectional feature matrix.

**Multi-view affinity:** `A = 0.6 × A_price + 0.4 × A_fund`
(`PRICE_WEIGHT = 0.6`, `FUND_WEIGHT = 0.4`), diagonal zeroed; plain
sklearn spectral clustering on the precomputed affinity
(`random_state=20260913`, `assign_labels="kmeans"`, `n_init=3`).

## 4. Signal computation (per month-end T)

Within each cluster with ≥ `MIN_CLUSTER_SIZE = 4` members:

- 60-day cumulative log-return (`RESID_WINDOW = 60`) per name; require full
  60-day coverage (no NaN-mixing).
- Residual = name's 60d cum-return minus the equal-weight cluster mean;
  `z = resid / std(resid)` across the cluster.
- **Entry:** long the laggard if `z ≤ −ENTRY_Z (−2.0)`; short the leader if
  `z ≥ +ENTRY_Z (+2.0)`; most-extreme first, capped at
  `MAX_PER_SIDE_CLUSTER = 10` names per side per cluster.
- **OU-style exit persistence:** keep a prior holding still dislocated —
  a prior long stays if `z ≤ −EXIT_Z (−0.5)`; a prior short stays if
  `z ≥ +EXIT_Z (+0.5)`.
- **Weighting:** dollar-neutral by construction — longs `+0.5 / n_long`,
  shorts `−0.5 / n_short` (50/50 gross); if either leg is empty, the month
  is cash.

**Costs:** 5bps charged per leg at entry and exit (`GAMMA = 0.0005`
half-turnover cost) — implemented in the shared next-open engine
(`stock_pit.execute_next_open`), used by BOTH the costed validation path
(`run_spectralarb()`/`main()`) and, since 2026-11-14 (fill-aware X,
#177), the runner-path `SpectralArb.run()` as well. The runner-facing
`X_d` encodes the EXACT costed daily return, so the runner reproduces
the current run's costed equity to machine precision.

## 5. Rebalance schedule and execution timing

- **Rebalance:** monthly, at month-ends. The monthly book is forward-filled
  onto the daily index.
- **Runner path:** B is signal-dated (month-end T decision); the runner's
  `B.shift(1)` executes from the next trading day (Convention A). Since
  2026-11-14 the runner path uses the same costed next-open engine as
  the validation path, and `X_d` encodes its exact daily returns
  (fill-aware X, #177) — the book is dollar-neutral, so the
  minimum-norm B-proportional encoding `X_i = 1 + R*b_i/sum(b_j^2)` is
  used (a uniform X contributes 0 when sum(B) == 0).
- **Costed validation path:** next-open execution with the 5bps/leg cost —
  this is the headline comparison against the paper's after-cost Sharpe
  0.83. The runner path now charges the same costs.

## 6. Warmup

Need `PRICE_WINDOW = 252` trading days of constituent closes plus at least
one PIT fundamental month. The measured OOS window starts **2016-03-01**
(2017-01 → 2026-09 in the deviation list; PIT fundamental coverage starts
2016-01).

## 7. Panel contract

**Self-contained — the runner's panel contract is moot.** `run(S)` ignores
the runner's shared price frame and loads its own PIT panels internally
(`_load_price_panels()`, `_load_fundamentals()`). It does NOT override
`Algo.prepare_panel` and does NOT set `SELF_LOADING`; the runner-supplied
frame is simply unused. Leading pre-signal rows are trimmed internally.

## 8. Reference results (for validation, not for fitting)

Paper's published figures (S&P 500 names, 2000–2022, best book,
co-regularized multi-view clustering, 5bps/leg): Sharpe 0.830 after costs
(pre-cost 1.166), +2.7%/yr mean excess return, 7.0% max drawdown; best
single-view book Sharpe 0.495; best distance-method book 0.187.

Measured own results (docstring SOURCE block), **2016-03-01 → 2026-10-09**,
AFTER 5bps/leg costs, per-mode CSV at `data/spectralarb_validation.csv`:

- `spectralarb`: **−3.31% CAGR / −0.23 Sharpe / −50.33% MaxDD** — does NOT
  replicate the published Sharpe 0.83; kept as a documented negative.
  Deterministic since the 2026-11-15 fix (`ok_price` sorted in
  `_cluster_month`): two runner trials on the same data are bit-identical
  (CAGR −3.31%, runner Sharpe −0.28, MaxDD −50.33%). Pre-fix figures
  (−2.42%/−0.16/−45.74% and the −2.08%/−3.02%/−3.61% trial draws) were
  individual seed-draws of a nondeterministic book, not comparable.

**Verdict (from docstring):** essentially never works in our window — only
2 of 10 full years positive (2019 +10.0%, 2023 +5.5%), monthly hit rate
48.0%, mean −0.23%/mo. Drawdown anatomy: not episodic — at 4.69x annual
turnover with 5bps/leg costs, costs compound the bleed; the 2025 year
(−13.4%, worst year) reflects clustering breakdown as the 60-day residual
proxy loses meaning.

## 9. Known deviations / ambiguity flags (all labeled in code)

1. Plain spectral clustering on a blended affinity, NOT co-regularized
   multi-view spectral clustering.
2. Daily bars, not the paper's intraday feature menu.
3. Monthly rebalance, not daily.
4. 60-day residual z-score as the OU proxy, not a fitted
   Ornstein-Uhlenbeck process.
5. No beta-neutralization of the spread.
6. Different window (2017-01 → 2026-09, limited by PIT fundamental coverage
   starting 2016-01) vs the paper's 2000–2022.
7. Equal-weight legs, no signal-magnitude weighting.
8. **Cost handling (unified 2026-11-14):** the 5bps/leg cost is charged in
   the costed validation path AND the runner path (same engine, same
   fill-aware X encoding). **Determinism (fixed 2026-11-15):** `_cluster_month`
   sorts `ok_price`, so the affinity-matrix row order no longer depends on
   the process hash seed (`PYTHONHASHSEED`); SpectralClustering has a fixed
   `random_state`. Two runner trials on the same data are bit-identical
   (CAGR −3.31%, runner Sharpe −0.28, MaxDD −50.33%; equity curves md5-identical).
   Previously (found 2026-11-15) the book was NOT reproducible run-to-run:
   same code + same data gave CAGR −2.42% (Oct 14 validation), −2.08%
   (Nov 14 trial), −3.02% (Nov 15 verify), −3.61% (Nov 14–15 full-library
   rerun) — all individual seed-draws, none a comparable baseline. The
   runner reproduces the CURRENT run's costed equity to machine precision
   (standalone equity vs runner curve: max abs diff 9.5e-15).

## 10. Pseudocode

```
INPUT: self-loaded PIT constituent closes/opens; PIT TTM fundamentals
for each month-end T (after 252 trading days + 1 fund month):
    members = S&P 500 PIT members on T
    cands = members with ≥ 200 valid obs in trailing 252d AND full fund features
    if len(cands) < 50: emit cash; continue
    A = 0.6 * clip(corr(252d log rets), 0, 1) + 0.4 * RBF(fund features)
    labels = SpectralClustering(precomputed A, n_clusters = min(25, max(2, n//10)),
                                random_state=20260913)
    for each cluster with ≥ 4 members:
        z = (60d cum log-ret - cluster mean) / cluster std
        new longs:  z <= -2 (most extreme first, ≤ 10/side/cluster)
        new shorts: z >= +2
        keep prior longs if z <= -0.5; keep prior shorts if z >= +0.5
    longs → +0.5/n_long; shorts → -0.5/n_short; empty leg → cash
# Monthly book ffilled daily; runner B.shift(1): positions effective next trading day.
# Costed validation: next-open execution, 5bps/leg entry and exit.
```
