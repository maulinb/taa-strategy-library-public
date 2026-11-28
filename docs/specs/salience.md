# Algorithm Strat: Salience Theory and Stock Prices — Cosemans & Frehen, JFE 140 (2021) (salience)

Source: Cosemans, Mathijs & Frehen, Rik, "Salience theory and stock prices: Empirical evidence", Journal of Financial Economics 140(2), 2021, pp. 460–483. DOI 10.1016/j.jfineco.2020.12.012. SSRN 2887956 (70 pp.).
Literature: `docs/literature/cosemans_frehen_salience_2021/` (SSRN PDF + source.md).
Build: `research/sandbox/sandbox_strategy_salience.py`.
Status: sandbox only. FAITHFUL RECONSTRUCTION of the paper's stated traded rule; verdict honest NEGATIVE on the repo's large-cap panel — the paper's effect does not survive out-of-sample on S&P 500 stocks 2015–2026 (see Validation). Do not promote on these numbers.

## Data

- `data/sp500_ohlcv.parquet` — daily closes (split-adjusted, Yahoo-style), 2015-01-02 to 2026-10-09, 786 ever-member tickers. All caches registered in `data/ensure_cache.py`; the strategy calls `ensure_cache` at import.
- `data/membership/sp500.csv` — PIT index membership; member on [date_added, date_removed] inclusive (repo convention, same as `sandbox_strategy_athbreakout.py`). Members: 500 on 2015-01-30, 506 on 2026-08-31.
- `data/fundamentals_pit_q.csv` — PIT diluted shares outstanding (`weightedAverageShsOutDil`, latest `acceptedDate` <= formation date) for value weights. Coverage at formation: 99.7% of D1 stocks, 99.6% of D10 stocks.
- `data/french_ff5_monthly.parquet` + `data/french_mom_monthly.parquet` — French monthly factors through Aug 2026 (used only for FF5/FF6 alpha regressions in `main()`; the Sep 2026 holding month is excluded from the regressions, n=139).
- Holding months Feb 2015–Sep 2026 (140 months). The partial edge month (Oct 2026, panel ends Oct 9) is excluded by the completeness rule: a holding month counts only if its last trading day is within 3 calendar days of month-end.

## Signals (monthly, month-end; no lookahead)

1. State space: for formation month t, each stock's daily close-to-close returns over the calendar month (the return dated day s uses close_s / close_{s-1} − 1, so the first day of the month uses the prior month-end close — CRSP convention). Each day equally likely, π_s = 1/St.
2. Benchmark return r̄_s: equal-weighted mean return of index members with a valid return on day s (repo proxy for the paper's EW CRSP index — deviation D1; the paper itself redefines the benchmark to the choice set in subsample analyses, fn. 7).
3. Salience per day: σ_is = |r_is − r̄_s| / (|r_is| + |r̄_s| + θ), θ = 0.1 (paper Eq. 8).
4. Rank the month's days by salience, k=1 most salient (average ranks on ties; fractional k is fine in δ^k — ties occur only on zero-return days and are labeled in the code).
5. Salience weights (paper Eq. 3): ω_is = δ^{k_is} / Σ_{s'} δ^{k_{is'}} π_{s'}, δ = 0.7. With equal π this gives subjective probabilities π̃_s = δ^{k_s} / Σ δ^{k_s}.
6. ST (paper Eq. 9): ST_i,t = cov(ω, r) = salience-weighted mean daily return − equal-weighted mean daily return over the formation month. E[r] = −ST: high ST predicts low next-month returns.
7. Filters (paper §3): index member on the formation month-end; month-end close ≥ $5 (applied on split-adjusted closes — deviation D3); ≥ 15 valid daily returns in the formation month. A stock's state space is its own valid days; interior missing days are dropped from that stock's state space. Mean eligible: 468 stocks/formation month (min 395, max 506). Mean ST: D1 −2.388%/day, D10 +2.460%/day.
8. Sort eligible stocks into deciles by ST ascending (rank-based, near-equal sizes, ~47 stocks/decile; deterministic stable sort, ties broken by ticker order). D1 = lowest ST (salient downsides → long); D10 = highest ST (salient upsides → short).
9. Holding return: close-to-close over the holding month (last trading day of t+1 / last trading day of t − 1). A stock with no valid close at either end is dropped from that month's decile return (zero such gaps in this run — deviation D5 vs the paper's CRSP monthly returns incl. delisting returns).
10. Value weights (deviation D4): formation-month-end close × latest PIT diluted shares outstanding. Stocks with no PIT shares record are excluded from the VW legs only.

## Modes (one row per mode; modes are never collapsed)

| Mode | Legs | Weighting | Monthly return |
|---|---|---|---|
| `st_ew` | Long D1 / short D10 | Equal-weighted legs | D1 EW − D10 EW |
| `st_vw` | Long D1 / short D10 | Value-weighted legs (PIT mcap) | D1 VW − D10 VW |
| `st_longonly` | Long D1 only | Equal-weighted | D1 EW |

No fixed tickers: the universe is cross-sectional (S&P 500 PIT members in the panel). Each `MODE_REGISTRY` entry carries its own `"tickers": {}` plus `weighting`/`legs` config; Algo logic reads config, never literals.

## Portfolio construction

- Monthly rebalance at month-end; 1-month hold; 100% monthly turnover of both legs. Gross of transaction costs and short borrow (neither modeled; the paper also reports gross figures).
- Long-short equity is (1 + monthly H-L return) compounded — a $1-long/$1-short notional convention, labeled as such. `st_longonly` is 100% invested in the D1 decile each month.
- No cash leg, no leverage, no risk controls.

## Validation (2026-10-28; two runs, identical figures — deterministic)

Holding months Feb 2015–Sep 2026 (140). Ours-vs-published (our sign is long-low/short-high = −(paper H-L), so a positive mean here corresponds to the paper's negative H-L spread; FF5/FF6 alphas are ours, plain OLS t-stats — the paper uses Newey-West):

| Mode | Ours mean/mo (t) | Ours CAGR / Sharpe / MaxDD | Ours FF5 / FF6 alpha | Paper-implied long-low/short-high |
|---|---|---|---|---|
| st_ew | −0.16% (t=−0.57) | −2.56% / −0.166 / −51.40% | −0.50% (t=−1.72) / −0.45% (t=−1.55) | +1.28%/mo; FF5 +1.44%, FF6 +1.32% |
| st_vw | −0.25% (t=−0.66) | −4.19% / −0.193 / −64.12% | −0.54% (t=−1.40) / −0.44% (t=−1.14) | +0.60%/mo; FF5 +0.80%, FF6 +0.64% |
| st_longonly | +1.00% (t=+1.93) | +10.16% / +0.566 / −33.58% | −0.34% (t=−1.78) / −0.24% (t=−1.37) | — (no paper counterpart) |

Decile EW mean monthly returns: D1 +1.00, D2 +0.79, D3 +0.81, D4 +0.63, D5 +0.71, D6 +0.73, D7 +0.88, D8 +0.61, D9 +1.08, D10 +1.15 (%/mo) — flat, not the paper's monotone decline (paper VW deciles: 0.92% D1 → 0.32% D10).

Subperiods (H-L legs): 2015-02..2019-12 EW +0.58%/mo (t=+1.58), VW +0.55%/mo (t=+1.56) — right sign, insignificant, ~half the paper's magnitude. 2020-01..2026-09 EW −0.70%/mo (t=−1.76), VW −0.84%/mo (t=−1.39) — sign flipped. Yearly EW H-L means: 2015 +0.27, 2016 +0.39, 2017 +0.27, 2018 +0.44, 2019 +1.52, 2020 −0.63, 2021 +0.76, 2022 −1.15, 2023 +0.05, 2024 −0.71, 2025 −1.53, 2026 −2.01 (%/mo).

Reevaluation audit (2026-10-28, second look; /tmp diagnostics, not committed): headline figures reproduce exactly on re-run. Variants (all EW H-L): θ/δ sensitivity (δ 0.5/0.9, θ 0.05/0.20) −0.29 to −0.35%/mo; quintile sorts −0.23%/mo; value-weighted benchmark −0.39%/mo; plain 1-month reversal H-L −0.04%/mo full-sample (+0.71% in 2015–2019, −0.58% in 2020–2026); ST residualized on the past-month return −0.04%/mo full-sample, −0.13% in 2015–2019 and +0.02% in 2020–2026 — the 2015–2019 "right-way" +0.58% was ST's reversal component, not salience; the salience-specific component is ~zero in both subperiods. A small-cap-universe test is data-blocked: no small-cap price panel exists in the repo (only S&P 500 / Nasdaq-100 / Dow-30 panels).

Independent replication (Kim, Donghoon — replication of Cosemans & Frehen; found via web search 2026-10-28): 1927–2020 EW H-L −1.21% (t=−8.97), VW −0.46% (t=−3.15); 1962–2020 VW H-L −0.07% (t=−0.40), VW alpha −0.28% (t=−1.64) — the value-weighted effect vanishes in the modern sample. Our S&P 500 result is consistent with that: the effect lives in small caps, which our panel excludes by construction.

## Drawdowns (observed)

- st_ew: peak 2020-01-31 → trough 2026-06-30, −51.40%, not recovered. 6.5-year grind (see docstring DRAWDOWN ANATOMY). Worst months: Nov 2024 −11.26%, Feb 2026 −10.38%, May 2026 −9.37%.
- st_vw: same episode, −64.12%, not recovered. Worst months: Nov 2024 −19.90%, Mar 2020 −14.90%, Feb 2024 −11.27%.
- st_longonly: −33.58% (Dec 2019 → Mar 2020, COVID crash, recovered Nov 2020); −28.80% (Dec 2021 → Sep 2022, recovered Feb 2024). Market drawdowns (FF5 R² = 0.879), not ST-specific.

## Caveats (do not remove)

- Honest NEGATIVE on this panel/sample. Do not promote on these numbers. The paper's claim was estimated on all CRSP stocks 1926–2015 including micro-caps; our test is large-cap-only, 2015–2026, with no overlap — a fair test of the paper's claim would need a small-cap universe.
- The 2015–2019 subperiod points the right way but is insignificant; the post-2019 sign flip is the result, not a data error (construction verified: ST magnitudes, decile ordering, and the synthetic hand-check in `tests/test_salience.py` all check out).
- Gross of costs; monthly turnover is 100% of both legs, so a live version would pay full round-trip costs plus short borrow on the high-ST leg.
- Deviations D1–D6 (benchmark, universe, adjusted-price $5 filter, diluted-shares VW, close-to-close holding returns, sample) are labeled in the strategy docstring; the VW leg's diluted-shares approximation is approximately right but not exact.
- FF alphas use plain OLS t-stats (paper: Newey-West) and 139 months (factor data ends Aug 2026).
