# Implementation Spec — Donovan Co Trend-Clustering (2023, labeled reconstruction)

**File:** `strategy_trendcluster.py` (class `TrendCluster`)
**Registry constant:** `TRENDCLUSTER_MODE_REGISTRY` (2 modes; not named
`MODE_REGISTRY`).
**Source:** Donovan Co, "A New Approach To Trend-Following," Aug 2023
(ResearchGate 373267634 / SSRN 4545551).
**Replication status:** LABELED RECONSTRUCTION — built from the abstract-level
description only. The paper's exact clustering parameters, distance definition,
and downside-risk metric are not public at the abstract level; every choice
below is ours, and the paper's name must not be attached to measured results.
**Spec scope:** both modes. Hierarchical clustering on a correlation-distance
matrix for multi-asset trend-following, then inverse-downside-risk weighting
across clusters.

## 1. Modes

| Mode | trend_filter | n_clusters | Behavior |
|---|---|---|---|
| `trendcluster_base` | True | 4 | Cluster only assets with positive 12-1 momentum; flat (0% invested) when none pass |
| `trendcluster_notrend` | False | 4 | Same clustering/weighting on all 8 assets; always fully invested — isolates the filter's value |

Plus 1 labeled low-drawdown extension mode (Nov 25, 2026; audit §3) —
NEW mode only, originals untouched (`trendcluster_notrend` is not
extended in this batch):

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `trendcluster_base_ext` | DBC ← PCRIX | 2006-02-06 | PROXY (different index) |

Same parameters as `trendcluster_base` (`trend_filter=True`,
`n_clusters=4`). The `_ext` mode is NOT auto-twinned with `_sahm` —
it is added after the Sahm loop in the file. Measured overlap cost
PCRIX vs DBC −0.53pp/yr (2006–2026, audit §3.2; tracking error
10.3%/yr). Earliest track start 2005-12-30 (runner-verified §8a).

## 2. Tickers and roles

Fixed universe (module-level `UNIVERSE`, used directly by the class — see §8
ambiguity): **SPY, EFA, EEM, TLT, IEF, GLD, DBC, VNQ**.
Registry roles: `{"universe": [...]}` per mode (identical for both modes).
`DATA_SOURCES`: yahoo = the 8 tickers; csv = `["taa_prices.csv"]`.

## 3. Data inputs and timing

- **Prices:** `run_daily_direct(prices_daily=None)` — if `None`, self-loads
  `taa_prices.csv` via `ensure_cache` (`_load_prices`, module-cached); otherwise
  uses `prices_daily[UNIVERSE]`.
- **Signal calendar:** month-end = last **trading day** of each month (weekend
  month-end bug handled by filtering to trading days first).
- **Trend signal:** 12-1 monthly momentum = `prices_m.pct_change(12).shift(1)` —
  PIT at the month-end signal date.
- **Feature windows (PIT, trading days, ending at the signal date):**
  `CORR_WINDOW = 60` trading days of daily returns (correlation distances);
  `SEMI_WINDOW = 252` trading days of daily returns (downside semideviation).
  Both sliced from days where the whole universe traded (weekend rows in
  `taa_prices.csv` are excluded BEFORE `tail(60/252)`).

## 4. Signal computation (per month-end signal date)

1. Require full feature windows for every asset (`len(r60.dropna()) ≥ 60`,
   `len(r252.dropna()) ≥ 252`) and non-NaN 12-1 momentum for all — else emit zero
   weights (no zero-fill through warmup). The first date meeting all requirements
   is the first valid signal (DBC binds: first valid signal month = **March 2007**).
2. `eligible` = assets with `mom > 0` (base mode) or all assets with valid mom
   (notrend mode). If empty → zero weights (flat month, earns nothing).
3. **Clustering:** distance = `sqrt(2 × (1 − corr))` on the trailing-60d daily
   returns of the eligible assets; average linkage (`scipy`); `fcluster` with
   `maxclust = min(4, n)`. Degenerate windows (NaN corr / non-finite / negative
   distances) → single cluster fallback; 1 asset → its own cluster (100%).
4. **Weighting:** cluster risk = mean downside semideviation of its held members
   (trailing-252d daily returns, negative deviations vs 0, `std(ddof=1)`,
   epsilon floor 1e-12, min 2 negative obs). Cluster weight ∝ 1/risk
   (normalized across clusters); within a cluster, equal weight per member.
5. Active monthly rows sum to exactly 1.0 (tolerance 1e-8), else `RuntimeError`.

## 5. Execution timing

`run_daily_direct`: monthly weights reindexed onto the daily index and
forward-filled from the first valid signal; daily panel filtered to weekdays
**before** `pct_change` (weekend rows are all-NaN; `fillna(1.0)` would zero out
every Monday's true return). **Convention A:** B holds DECISION-date weights
(unshifted); the runner applies `B.shift(1)` for next-open execution — the code
comment explicitly warns NOT to shift internally (double-lag). `run(S)` calls
`run_daily_direct(S)` with no strip.
Result extras: `res.start_date`, `res.invested_frac`.

## 6. Warmup, validity, panel contract

- `min_history_months = 13` (constructor). Effective: 13 monthly bars for 12-1
  momentum + full 60/252-trading-day feature windows + valid mom for all 8 →
  first valid signal March 2007 on real data.
- **Panel contract:** no `prepare_panel` override → runner default panel. The
  strategy additionally **self-loads its own price CSV** (`taa_prices.csv`) when
  called without a panel — in that path the runner panel contract is moot. When
  given a panel, it reads only the 8 UNIVERSE columns.
- Leading rows with zero weights are kept as-is (never emitted as positions).

## 7. Rebalance schedule

Monthly: signal at each month-end; weights forward-filled daily until the next
signal. Flat months (no asset passes the filter) stay flat all month.

## 8. Reference results

**Own figures: not recorded in the docstring — re-run before quoting.**
The docstring explicitly says: no published figures exist at the abstract level,
so there is nothing to validate against; run `python3 strategy_tqxdiversifier.py`'s
analog `python3 strategy_trendcluster.py` to print per-mode CAGR/Sharpe/MaxDD over
the full PIT window. Measured drawdown episodes (2007–2026, in DRAWDOWN ANATOMY —
episode depths, not full-sample figures):
- base: peak 2016-07-29 → trough 2019-01-03, **−16.20%**, recovered 2019-05-30;
  peak 2008-12-30 → trough 2009-06-10, −12.34%.
- notrend: peak 2008-07-14 → trough 2008-10-27, −20.14%, recovered 2009-11-16;
  peak 2020-02-21 → trough 2020-03-18, −12.40%.
**Caution (standing context, Oct 18 2026):** PR #65 bakes in a trendcluster
**−28% CAGR golden diff vs old pins with the cause still open** (py314 migration).
Do not quote any figures for this strategy until that is resolved and the file is
re-run on the merged pins.
- Paper map: `data/paper_algorithm_map.csv` (docstring notes: NOT YET ADDED —
  add a row on the next map update).

### 8a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.

- `trendcluster_base_ext`: **6.65% / 0.65 / −20.25% (−16.77% monthly)**
  (2005-12-30 → 2026-11-23). Proxy chain DBC←PCRIX (PROXY, seam
  2006-02-06). Overlap window reproduces the original to the digit
  (12-1 momentum, 60d corr and 252d semidev windows fully post-seam at
  the original's Mar 2007 start). NOTE: the strategy has no paper-map
  row yet (docstring: NOT YET ADDED) — the `_ext` mode's map row is
  added with this batch; the base row is still owed on a map update.

## 9. Known deviations / ambiguity flags

1. **Everything except the abstract-level idea is ours:** 60d correlation window,
   average linkage, maxclust=4, 12-1 momentum trend signal, downside-semideviation
   weighting, 252d semidev window — all labeled our choices. Do not present as a
   verified replication.
2. **Docstring/code tension on shifting:** the PAPER-UNIQUE ITEMS section says
   "daily B is the monthly weights ffilled and shifted by 1 (Convention A)" —
   the code comment says the opposite (B is decision-date, unshifted; runner
   shifts). **Follow the code:** B is unshifted; the docstring line is stale.
3. **Registry `tickers` role ignored by the class:** `from_registry` pops the
   `tickers` dict and sets `algo.tickers`, but `_monthly_signals` and
   `run_daily_direct` use the module-level `UNIVERSE` constant — both modes'
   role-declared universes are identical anyway, but a builder adding a mode with
   a different universe must wire it through.
4. **`main()` execution timing:** `main()` computes `rets = (res.B * (res.X - 1))`
   **without** the runner's `shift(1)` — any figures printed by `main()` are
   same-day (lookahead-inflated) relative to runner figures. Use the runner path.
5. Paper-map row missing (noted in docstring).

## 10. Pseudocode

```
INPUT: daily panel P (or self-load taa_prices.csv)
M = last-trading-day month-ends
mom = pct_change(12).shift(1) on monthly closes          # 12-1, PIT
for each month-end d in M:
    r60  = trailing 60  trading-day daily returns ending at d
    r252 = trailing 252 trading-day daily returns ending at d
    require full windows + valid mom for all 8, else zero weights
    eligible = {mom > 0} (base) or all (notrend); if empty: flat
    dist = sqrt(2*(1-corr(r60[eligible]))); Z = average-linkage
    clusters = fcluster(Z, maxclust=min(4,n))
    risk[c] = mean downside-semidev(r252, members of c)
    w[cluster c] = (1/risk[c]) / sum(1/risk); split equally within cluster
    assert sum(w) == 1
B_d = monthly weights ffilled onto weekdays from first valid signal
# runner: returns = (B.shift(1) * (X-1)).sum(axis=1)
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
