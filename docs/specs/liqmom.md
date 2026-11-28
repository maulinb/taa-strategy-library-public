# Algorithm Strat: Liquidity-Filtered 12-1 Momentum — Jegadeesh & Titman (1993) + our filter (liqmom)

Source: Narasimhan Jegadeesh & Sheridan Titman, "Returns to Buying Winners and Selling Losers", Journal of Finance 48(1), 1993. The 12-1 variant (12-month return skipping the most recent month, after Jegadeesh 1990 on short-term reversal) is the modern workhorse. The liquidity screen is ORIGINAL RESEARCH (our addition, motivated by Daniel & Moskowitz 2016 on momentum crashes concentrating in illiquid names).
Literature: paper-map row `data/paper_algorithm_map.csv` line 400 (search "liqmom").
Build: `research/sandbox/strategy_liqmom.py` (sandbox-only; QUARANTINED, not promoted).
Status: SANDBOX, 2026-11-14. **ORIGINAL-RESEARCH VARIANT** — long-only 12-1 momentum with a liquidity filter; there is no paper benchmark for the level, only for the filter's marginal effect. Promotion is Maulin's call; the Nov 2026 #40 verdict is that the drift vs the Oct 15 baseline is price-panel data vintage (see Validation) — the gate can only close by re-baselining on a frozen snapshot (§5.5) + review.

## Data

- `data/sp500_prices.parquet` via `ensure_cache` (PIT S&P 500 daily closes, 1995+), resampled to month-end closes (last trading day).
- `data/sp500_ohlcv.parquet` via `ensure_cache` (daily closes + volumes for the dollar-volume screen).
- PIT membership from `data/membership/sp500.csv` — the survivorship control, replacing the paper's CRSP all-stocks universe.
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; the strategy self-loads the two caches above. Missing/empty cache fails loudly via `ensure_cache` (never silently degrades).
- Deviations (from the docstring): (A1) long-only (the paper's ~1%/month is long-short — validate the FILTER's marginal effect, not the raw number vs 1993); (A2) filtered and unfiltered modes share the same candidate universe, so the filter is isolated cleanly; (A3) dollar volume = 63-trading-day MEDIAN of (close x volume) — the median resists single-day volume spikes better than the mean; (A6) uninvested weight sits in 0 (cash at 0%).

## Signals (monthly, month-end formation)

- Momentum (A5): 12-1 return = month-end close(t-1) / close(t-13) - 1, i.e. the 12 monthly returns from t-12 through t-1, with the most recent month skipped (short-term reversal). (Fixed Oct 2026: was t-12, an 11-1 off-by-one.)
- Liquidity screen: for each stock, dollar volume = 63-trading-day rolling median of (close x volume); the filter keeps only stocks above the cross-sectional MEDIAN dollar volume that month.
- Candidate universe: 13 months of price history + 63 days of volume history + PIT membership at the formation month-end.
- Formation month-end F, held month F+1 (monthly rebalance; next-month execution under Convention A).
- The Oct 2026 month-end conversion is a value/label no-op for this file: month-end closes were already reindexed to last-trading-day labels by period before the change, so pre/post code are bit-identical on the same data on all 3 modes (verified Nov 2026, #40).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Per-mode parameters |
|---|---|---|
| `liqmom_top20` | 12-1 momentum, top 20 equal-weight, liquidity filter ON | top_n = 20, liquidity_filter = True |
| `liqmom_nofilter` | Identical momentum WITHOUT the liquidity filter (ablation) | top_n = 20, liquidity_filter = False |
| `liqmom_top10` | Filter ON, top 10 (concentration check) | top_n = 10, liquidity_filter = True |

Each mode carries its own `"tickers"` dict (cash role: none — long-only, uninvested weight sits in 0); logic reads config, never literals. `liqmom_nofilter` exists only to measure the filter's marginal contribution.

## Portfolio construction

- Monthly rebalance at month-end closes; equal-weight top-N; long-only; no leverage.
- Gross of transaction costs (monthly single-stock turnover is high — costs would bite).
- First position 2015-04-30 (after the 13-month momentum warmup + 63-day volume warmup); last close 2026-10-09.

## Validation (runner path, 2015-04-30 → 2026-10-09, re-measured Nov 2026)

| Mode | Ours CAGR / Sharpe / MaxDD | Oct 15 baseline | Δ vs baseline |
|---|---|---|---|
| `liqmom_top20` | 19.79% / 0.70 / -36.44% | 17.00% / 0.639 / -36.76% | +2.79pp — vintage, gate NOT closed |
| `liqmom_nofilter` | 19.12% / 0.69 / -39.59% | 17.31% / 0.643 / -39.82% | +1.81pp — vintage, gate NOT closed |
| `liqmom_top10` | 23.35% / 0.72 / -38.53% | 18.48% / 0.597 / -37.85% | +4.86pp — vintage, gate NOT closed |

Published (1965-1989 CRSP, long-short 6/6): ~1%/month. J-T's number is LONG-SHORT and not a level benchmark for this long-only large-cap sleeve.

What validates: the filter's marginal effect — top20 vs nofilter adds +0.67pp CAGR, +0.02 Sharpe and cuts MaxDD by 3.1pp on the same data. What does NOT close the gate: the drift vs the Oct 15 baseline (up to +4.86pp on top10) is price-panel data vintage, proven by three surviving pulls of the S&P 500 panel giving top20 19.79% (Oct 11 pull), 18.07% (Oct 15 23:41 pull) and 17.00% (baseline pull). Between the Oct 11 and Oct 15 pulls, 2.3M of 4.0M overlapping closes changed (24k cells by >1%, 409 of 503 tickers) — Yahoo dividend/split adjustments restate history between pulls, and the concentrated top-10 is the most sensitive. The baseline's exact pull is not among the survivors. No code change was made or is warranted; re-baseline on a frozen snapshot to close the gate.

Drawdowns (top20, re-measured Nov 2026): COVID peak 2020-02-19 → trough 2020-03-23, -36.44%, recovered 2020-07-22; mid-2026 rotation peak 2026-06-22 → trough 2026-07-29, -34.74%, NOT recovered by 2026-10-09; Q4 2018 peak 2018-10-01 → trough 2018-12-24, -29.59%, recovered 2019-08-29.

## Flags owed

- No paper benchmark for the level — the only testable claim is the filter's marginal effect (nofilter vs filtered). Do not present the CAGR as a replication of Jegadeesh & Titman.
- Panel-vintage sensitivity is structural for concentrated momentum: a re-pull of the price panel can move top10 CAGR by several pp. Any future baseline must name the panel pull (md5 + max date), or the gate is meaningless.
- The 12-1 fix (Oct 2026, 11-1 → true 12-1) predates the baseline; the docstring's earlier "Measured" paragraph conflated pre- and post-fix numbers and has been rewritten from the Nov 2026 measurement.
