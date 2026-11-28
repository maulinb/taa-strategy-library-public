# Implementation Spec — Graph-Centrality Sector Rotation (Goveas, Sahu & Tiwari 2026)

**File:** `strategy_sector_graph.py` (class `GraphCentrality`)
**Source:** Goveas, Sahu & Tiwari (2026), "Limitations of Topological Signals
in Mega-Cap Momentum Markets: An Iterative Network Analysis of Sector
Rotation" (submitted to Physica A); authors' code:
https://github.com/saint-broseph/sector-rotation-via-graph-centrality
(verified live; construction mirrors their `graph_builder.py`/`backtester.py`).
**Replication status:** verified line-by-line against the authors' repo
(signal and month-by-month holdings identical).
**Spec scope:** the six registry modes and the shared graph machinery.
`main()` is a validation/plot harness (out of scope).

## 1. Modes

| Mode | Rule | Cost | Cash |
|---|---|---|---|
| `graph_centrality` | Paper rule: MST eigenvector centrality, top-2 equal-weight, monthly | 2 bps | 0% (paper) |
| `graph_flightsafety` | Paper rule + regime switch: XLU or XLP in top-2 → 100% cash | 2 bps | 0% (paper) |
| `graph_price_momentum` | Paper's baseline: top-2 by 60-trading-day momentum, EW, monthly | gross (0) | 0% (paper) |
| `graph_centrality_bil` | Same rule as `graph_centrality` | 2 bps | BIL (3m T-bill rate) |
| `graph_flightsafety_bil` | Same rule as `graph_flightsafety` | 2 bps | BIL |
| `graph_price_momentum_bil` | Same rule as `graph_price_momentum` | gross (0) | BIL |

Per-mode parameters (`MODE_REGISTRY`): all six share the same sector
tickers (see §2); the `_bil` twins differ only in the cash role
(`"BIL"` instead of `"CASH_SYNTH"`). The signal dispatch in
`build_monthly_targets` normalizes the mode name (strips a trailing
`_bil`) so each twin runs its paper twin's rule — a Nov 20, 2026 fix:
the first `_bil` trial ran all three twins as plain centrality because
the dispatch compared the full mode name.

Key constants: `CORR_LB = 60` (correlation window, trading days),
`MOM_LB = 60` (momentum lookback, trading days), `TOP_N = 2`,
`EC_MAXITER = 1000`, `EC_TOL = 1e-8`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Note |
|---|---|---|
| materials | XLB | |
| comm | XLC | |
| energy | XLE | |
| financials | XLF | |
| industrials | XLI | |
| tech | XLK | |
| staples | XLP | also a flight-to-safety trigger |
| utilities | XLU | also a flight-to-safety trigger |
| healthcare | XLV | |
| discretionary | XLY | |
| realestate | XLRE | |
| cash | CASH_SYNTH | **synthetic zero-return series, not a tradable ticker** (see §4) — paper modes only |
| cash | BIL | 3-month T-bill rate via the BIL fund — `_bil` modes only (library cash principle, Nov 20, 2026) |

SPY appears in `DATA_SOURCES["yahoo"]` but is benchmark-only in `main()`;
it is not in the traded universe.

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`
  (`read_panel_parquet`); when a `prices_daily` frame is supplied to
  `_prepare` it is used as-is (must contain the 11 sector columns).
- **Cash leg:** after target weights are built, a cash column is appended
  to the price frame. Paper modes: `CASH_SYNTH` with price 1.0 —
  synthetic zero-return cash. The paper used a literal 0.0 monthly cash
  return; ours is a builder deviation (documented). `_bil` modes: the
  BIL column from the panel (runner includes BIL via DATA_SOURCES);
  standalone (11-ETF parquet, no BIL) loads BIL closes from
  `data/taa_prices.csv` via `ensure_cache` and fails loudly if none
  exist. The `_bil` track record starts at max(first month-end, BIL's
  first valid date 2007-05-30) so the cash leg never silently earns 0%
  before BIL's inception.
- **Returns:** continuous log returns r = ln(P_t / P_{t-1}) for the graph;
  the accounting leg uses simple daily gross returns.
- **Returns:** continuous log returns r = ln(P_t / P_{t-1}) for the graph;
  the accounting leg uses simple daily gross returns.
- **Signal calendar:** actual last trading day of each calendar month
  (groupby calendar month, `.tail(1)`).

## 4. Signal computation (per month-end dt)

**Common window:** `win` = last 60 trading days of daily log returns through dt.

- `graph_centrality` / `graph_flightsafety`:
  1. Eligible columns: ≥ 60 valid log-returns in `win`. Fewer than 2 → no picks.
  2. Pearson correlation of the window → adjacency A_ij = (1+ρ_ij)/2,
     diagonal zeroed.
  3. Maximum spanning tree via Kruskal (edges sorted descending, union-find,
     N−1 edges).
  4. Weighted eigenvector centrality = principal eigenvector of the MST
     adjacency via power iteration (start uniform 1/n; tol 1e-8; max 1000
     iters; `np.abs` of result). Rank by centrality descending → top-2.
- `graph_price_momentum` (paper's `run_momentum_baseline`):
  1. `mom60` = 60-trading-day rolling **sum** of daily log returns
     (pandas `rolling(MOM_LB).sum()`, default min_periods=60, so 60 valid
     observations required — this enforces the XLC/XLRE pre-inception
     eligibility exactly as the authors' code).
  2. At month-end dt, `m = mom60.loc[dt].dropna()`; top-2 by value if ≥2
     available.

**Weighting:** top-2 → 1/2 each; `<2` picks (or the flight-to-safety trigger)
→ 100% cash. Flight-to-safety trigger: any of the top-2 ∈ {XLU, XLP}.
Months with no target are dropped from `Bm` entirely
(`Bm[(Bm.abs().sum(axis=1) > 1e-12)]`).

## 5. Portfolio construction

- `Bm` is reindexed onto the daily index with forward-fill; `B_d[t]` =
  decision at close t (Convention A); the runner's `B.shift(1)` applies the
  one-day execution lag. The file's own `port_rets_` uses `B_exec = B_d.shift(1)`.
- Targets are held constant between month-ends (full monthly rebalance).

## 6. Warmup and start of track record

- **Warmup ≈ 60 trading days** before the first signal (60 log-returns needed
  per eligible sector; momentum mode needs 60 valid observations per sector).
- XLC (from Jun 2018) and XLRE (from Oct 2015) join when their history allows;
  never backfilled. First live signal is the first month-end with ≥2
  eligible sectors.

## 7. Panel contract

- **Does NOT override `Algo.prepare_panel`.** In standalone use (`main()` /
  `_prepare` with `prices_daily=None`) it self-loads the sector parquet.
  When the runner supplies a frame it is used directly. The NaN-aware
  eligibility rules are the warmup mechanism, so no trimming declaration
  is needed; the code expects the full panel.

## 8. Rebalance schedule and execution timing

- **Monthly.** Month-end signal → effective from the next trading day
  (Convention A; Oct 13 2026 fix removed a double one-day shift).
- `compute_valid_start_date()` returns the first month-end in `Bm`.

## 9. Costs

- Centrality/flightsafety: `COST_BPS = 0.0002` (2 bps, builder deviation —
  paper is gross, ~10–15 bps round-trip noted).
- Baseline (`graph_price_momentum`): 0 (gross, to match the paper).

## 10. Reference figures (validation, 2026-10-11; monthly signals)

Paper window 2015–2023 gross; our centrality figures net of 2 bps:

| Mode | Full sample | 2015–2023 | Paper claim (2015–23 gross) |
|---|---|---|---|
| `graph_centrality` | 11.36% / 0.54 / −49.47% | 13.74% / 0.69 / −35.38% | 10.35% / 0.45 / −30.59% |
| `graph_flightsafety` | 10.57% / 0.54 / −50.12% | 13.57% / 0.79 / −27.01% | 10.31% / 0.45 / −30.59% |
| `graph_price_momentum` | 9.57% / 0.49 / −51.62% | 13.18% / 0.68 / −33.10% | 11.81% / 0.57 / −21.08% |

(Figures are CAGR / Sharpe / MaxDD, daily-sampled. The paper-window MaxDD
gaps are a measurement artifact: the paper samples equity at month-end and
misses the Mar-23-2020 intra-month trough; our month-end-sampled MaxDD is
−18.38% vs the paper's −21.08%. Forensic re-run of the authors' exact code
on our panel reproduces 11.97%/0.60/−21.08%.)

Dual-cash trial (Nov 20, 2026; runner FILE_FILTER, Nov-20 panel —
the live panel had refreshed past Nov 10 by this strategy's turn;
6 ran, 0 omitted; 2018-06-29 → 2026-11-20). Paper modes
bit-identical to the pre-change trial:

| Mode | CAGR | Sharpe | MaxDD | ΔCAGR vs paper twin |
|---|---|---|---|---|
| `graph_centrality_bil` | 17.35% | 0.84 | −35.37% | +0.06pp |
| `graph_flightsafety_bil` | 18.46% | 1.02 | −26.32% | +0.18pp |
| `graph_price_momentum_bil` | 11.70% | 0.57 | −33.10% | +0.06pp |

(Paper twins in the same trial: 17.29%/0.84/−35.37%, 18.28%/1.01/
−26.32%, 11.64%/0.57/−33.10%.) Cash is rare here — mean BIL weight
2.99% for centrality/momentum (63 days, the Jul–Sep 2018 warmup
before the 60-day window filled) and 13.08% for flightsafety
(276 days incl. the triggers) at a 1.76%/yr realized BIL yield on
cash days (0.81%/yr for flightsafety, whose cash days include the
2020–21 low-rate stretch) — so the deltas land near the "10bps"
expectation, unlike the cash-heavy strategies in this job.

## 11. Known deviations and ambiguity flags

1. 2 bps turnover cost on centrality modes (paper gross) — documented.
2. Synthetic zero-return cash (paper: literal 0.0 monthly) — documented.
3. Window extended past 2023 to Oct 2026 — documented.
4. **FLAG (code is authoritative):** the docstring's "Modes" line describes
   the baseline as "top-2 by 12m momentum" and the registry label says
   "top-2 by 60-day momentum"; the code implements the authors'
   `backtester.py` exactly — **60-trading-day rolling sum of daily log
   returns**. The "12-month" figure caption in the paper is wrong; the
   code is authoritative. Follow the 60-day rule.
5. MaxDD comparisons with the paper must be month-end-sampled
   apples-to-apples (see §10); daily-sampled figures are the more honest
   risk read.
6. **Dual cash (Nov 20, 2026):** the `_bil` modes are a library-principle
   variant, NOT the paper's rule — the authors used a literal 0.0
   monthly cash return. The paper modes keep synthetic zero-return
   cash bit-identically. First `_bil` trial bug (fixed before merge):
   the signal dispatch compared the full mode name, so all three
   `_bil` twins ran plain centrality (identical 17.35% figures);
   the dispatch now strips a trailing `_bil`.

## 12. Pseudocode

```
INPUT: daily closes for 11 XL* ETFs (+ BIL in _bil modes)
logrets = ln(P/P.shift(1))
for each month-end dt (actual last trading day):
    win = logrets.loc[:dt].tail(60)
    base_mode = mode with trailing "_bil" stripped
    if base_mode in (centrality, flightsafety):
        eligible = cols with >= 60 valid log-returns in win
        if len(eligible) < 2: w = 100% cash; continue
        corr = win[eligible].corr(); A = (1+corr)/2; diag(A) = 0
        MST = kruskal_max_spanning_tree(A)
        ec = principal eigenvector of MST adjacency (power iteration)
        picks = top-2 by ec
    else:
        mom60 = logrets.rolling(60).sum()          # 60 TRADING days, not 12m
        m = mom60.loc[dt].dropna()
        picks = top-2 of m if >=2 available else []
    if base_mode == flightsafety and any(p in {XLU, XLP} for p in picks): w = 100% cash
    elif picks: w[p] = 1/2 for p in picks
    else:       w = 100% cash
effective next trading day; held to next month-end
costs: 2bps on turnover (centrality modes); gross baseline
```
