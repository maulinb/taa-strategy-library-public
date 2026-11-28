> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# Performance-statistics variants (FX-RF3)

The strategy files compute CAGR / Sharpe / max drawdown with **65 separate functions** (excluding
ones already imported from `taa_common`). FX-RF3 merged only the 9 pairs that were byte-identical
(same AST) into `taa_common/metrics.py`; everything else differs in ways that can change reported
numbers, so it was left in place. This file lists the differences so the dev team can decide on one
canonical definition (ticket: "Standardise CAGR/Sharpe/MDD definitions" in docs/proposed_tickets.csv).

## Dimensions on which the copies differ

| Dimension | Variants seen | Effect |
|---|---|---|
| CAGR horizon | `years = days/365.25` (calendar) vs `years = n_obs/252` (trading days) vs monthly `n/12` | Calendar vs bar-count years differ when the series has holidays/gaps or weekend rows; typically 0.0–0.3pp CAGR. |
| CAGR vs arithmetic | geometric CAGR vs `mean(daily)*252` | Arithmetic overstates by ~σ²/2 (≈1–2pp for equity-like vol). |
| Sharpe annualisation | `sqrt(252)` daily, `sqrt(12)` monthly, or CAGR/vol (utils_plotting.compute_stats) | Monthly vs daily Sharpe differ through autocorrelation; CAGR/vol ≠ mean/std. |
| Risk-free | 0% vs FRED/French RF subtracted (several sources: TB3MS, French RF daily, BIL/SHV returns) | RF-adjusted Sharpe is lower by roughly RF/vol. |
| Std dev | pandas default ddof=1 vs numpy/ddof=0 | Tiny (<0.1% relative) on long samples. |
| Equity construction | given equity vs `cumprod(1+r)` from returns, with/without dropping the first NaN | Can shift start date by one bar. |
| Max drawdown | from running peak of equity (all) — but on daily vs month-end sampled equity | Month-end MDD understates intra-month troughs. |
| Edge cases | return 0.0 vs NaN when std==0 / years<=0 | Affects only degenerate runs. |
| Extras | some add Sortino, Calmar, vol, win-rate, trade stats | No effect on the core three. |

## Feature counts (heuristic, from source scan)

| Count | Features |
|---|---|
| 9 | years=days/365.25; sharpe*sqrt252; MDD from equity peak |
| 9 | years=days/365.25; monthly(12); MDD from equity peak |
| 8 | (other) |
| 7 | delegates utils_plotting.compute_stats; equity=cumprod(1+r) |
| 3 | RF-adjusted |
| 3 | years=days/365.25; sharpe*sqrt252; RF-adjusted; MDD from equity peak |
| 3 | years=n/252; sharpe*sqrt252; MDD from equity peak |
| 2 | delegates utils_plotting.compute_stats; years=days/365.25; equity=cumprod(1+r) |
| 2 | years=days/365.25; RF-adjusted; MDD from equity peak |
| 2 | delegates utils_plotting.compute_stats |
| 2 | years=n/252; sharpe*sqrt252; MDD from equity peak; equity=cumprod(1+r) |
| 2 | years=days/365.25; sharpe*sqrt252; MDD from equity peak; equity=cumprod(1+r) |
| 1 | delegates utils_plotting.compute_stats; years=days/365.25; RF-adjusted; equity=cumprod(1+r) |
| 1 | delegates utils_plotting.compute_stats; MDD from equity peak |
| 1 | monthly(12); MDD from equity peak; equity=cumprod(1+r) |
| 1 | years=days/365.25; sharpe*sqrt252; MDD from equity peak; ann.ret=arith mean*252 |
| 1 | years=n/252; sharpe*sqrt252; MDD from equity peak; ann.ret=arith mean*252 |
| 1 | years=days/365.25; RF-adjusted; MDD from equity peak; equity=cumprod(1+r) |
| 1 | sharpe*sqrt252; MDD from equity peak |
| 1 | delegates utils_plotting.compute_stats; years=days/365.25; sharpe*sqrt252; MDD from equity peak |
| 1 | sharpe*sqrt252 |
| 1 | RF-adjusted; MDD from equity peak; equity=cumprod(1+r) |
| 1 | monthly(12); MDD from equity peak; sortino; calmar |
| 1 | sharpe*sqrt252; RF-adjusted |
| 1 | sharpe*sqrt252; MDD from equity peak; equity=cumprod(1+r) |

## Per-function inventory

| Strategy | Function | Lines | Detected features | AST hash |
|---|---|---|---|---|
|adapmom|_stats_from_weights|15|delegates utils_plotting.compute_stats; years=days/365.25; equity=cumprod(1+r)|03093cb|
|adaptivemom|_net_stats|29|delegates utils_plotting.compute_stats; years=days/365.25; RF-adjusted; equity=cumprod(1+r)|4728d9b|
|barbelltrend|_metrics|10|years=days/365.25; sharpe*sqrt252; MDD from equity peak|864dd44|
|bearfade|_stats|14|years=days/365.25; sharpe*sqrt252; MDD from equity peak|17ac451|
|bearfade|_trade_stats|17|(other)|9b31f2d|
|blitzvv|monthly_stats|14|years=days/365.25; monthly(12); MDD from equity peak|dbeecdc|
|breakdown|_window_stats|9|delegates utils_plotting.compute_stats; MDD from equity peak|5cf60ab|
|carlsonvanguard|_stats|14|years=days/365.25; sharpe*sqrt252; MDD from equity peak|a236892|
|condvol|_monthly_stats|43|(other)|570e593|
|downsidevol|_monthly_stats|42|(other)|62fba78|
|eaa|compute_performance|11|years=days/365.25; RF-adjusted; MDD from equity peak|a494a9f|
|erptiming|_stats|9|monthly(12); MDD from equity peak; equity=cumprod(1+r)|eda38a4|
|fxcondmom|_metrics|11|years=days/365.25; monthly(12); MDD from equity peak|107b867|
|fxcondmom|_perf_fee|18|RF-adjusted|f53efc5|
|indmom|monthly_stats|18|years=days/365.25; monthly(12); MDD from equity peak|83da1cd|
|industry_trends|daily_stats|10|years=days/365.25; sharpe*sqrt252; MDD from equity peak; ann.ret=arith mean*252|e5536fb|
|inflationthreshold|_stats_from_weights|7|delegates utils_plotting.compute_stats; equity=cumprod(1+r)|77d82f3|
|istec|_metrics|9|years=days/365.25; monthly(12); MDD from equity peak|44e13dc|
|jump01|_stats_runner_consistent|15|(other)|8e4c7b4|
|kmeansregime|_max_sharpe|33|RF-adjusted|f22e844|
|lethalcombo|_metrics|4|delegates utils_plotting.compute_stats|304806c|
|merton_rule|get_stats|12|years=days/365.25; sharpe*sqrt252; MDD from equity peak|4d2522d|
|merton_rule2|get_stats|17|years=days/365.25; sharpe*sqrt252; MDD from equity peak|b3097cb|
|mlrank|trend_regression_stats|28|(other)|6df3e95|
|momscale|_equity_and_stats|14|delegates utils_plotting.compute_stats; years=days/365.25; equity=cumprod(1+r)|fe53731|
|neville|_stats|10|years=n/252; sharpe*sqrt252; MDD from equity peak; ann.ret=arith mean*252|98aa5f1|
|newfound_duration|_stats_from_weights|11|delegates utils_plotting.compute_stats; equity=cumprod(1+r)|d668b45|
|openmomentumtrio|monthly_stats|9|years=days/365.25; monthly(12); MDD from equity peak|2d73d67|
|oshaughnessy_mlv|_metrics|9|years=days/365.25; sharpe*sqrt252; MDD from equity peak|1a0de78|
|paa2|calculate_metrics|55|years=days/365.25; RF-adjusted; MDD from equity peak; equity=cumprod(1+r)|26d1045|
|profitability|_stats|8|sharpe*sqrt252; MDD from equity peak|35109a1|
|qlib_tra_daily|compute_stats|10|delegates utils_plotting.compute_stats; years=days/365.25; sharpe*sqrt252; MDD from equity peak|a545ec1|
|quantpedia_gtaa|_paper_metrics|8|years=days/365.25; sharpe*sqrt252; RF-adjusted; MDD from equity peak|2396ada|
|racontrarian|daily_stats|10|years=days/365.25; sharpe*sqrt252; MDD from equity peak|27f81a5|
|regimeswitch|_hypothetical_ls_sharpe|9|sharpe*sqrt252|91416d5|
|regimeswitch|_max_sharpe_long_only|20|(other)|b6939a2|
|sector_blacklitterman|_max_sharpe_weights|25|(other)|2fc8464|
|sector_graph|_window_stats|7|delegates utils_plotting.compute_stats; equity=cumprod(1+r)|a52e12f|
|sector_mg99|monthly_stats|16|years=days/365.25; monthly(12); MDD from equity peak|9497ebc|
|shu_jump|_sharpe_01|15|RF-adjusted|dd2e328|
|shu_jump|_perf_summary|9|years=days/365.25; sharpe*sqrt252; RF-adjusted; MDD from equity peak|30b83c7|
|sts|_stats|9|years=n/252; sharpe*sqrt252; MDD from equity peak|20b5b52|
|turbulence|_stats|11|years=n/252; sharpe*sqrt252; MDD from equity peak; equity=cumprod(1+r)|9a55d83|
|turntuesday|_bucket_stats|31|(other)|ef77c56|
|uis|monthly_stats|13|RF-adjusted; MDD from equity peak; equity=cumprod(1+r)|d297f14|
|v19d|_metrics|8|years=days/365.25; sharpe*sqrt252; MDD from equity peak; equity=cumprod(1+r)|2268f96|
|vaa8|calculate_metrics|51|years=n/252; sharpe*sqrt252; MDD from equity peak; equity=cumprod(1+r)|b1ff906|
|vanguard_dual2|pv_summary_stats|23|monthly(12); MDD from equity peak; sortino; calmar|7845d64|
|vmm|compute_performance|11|years=days/365.25; RF-adjusted; MDD from equity peak|fbf4da3|
|volretro|_stats|9|delegates utils_plotting.compute_stats; equity=cumprod(1+r)|939222f|
|taa_common/metrics|_metrics|9|years=days/365.25; sharpe*sqrt252; MDD from equity peak|1a0de78|
|taa_common/metrics|monthly_stats|10|years=days/365.25; monthly(12); MDD from equity peak|c8a30c8|
|taa_common/metrics|compute_perf_summary|9|years=days/365.25; sharpe*sqrt252; RF-adjusted; MDD from equity peak|f8a2314|
|taa_common/metrics|monthly_stats_v2|13|years=days/365.25; monthly(12); MDD from equity peak|7c0835e|
|taa_common/metrics|_stats_from_weights|7|delegates utils_plotting.compute_stats; equity=cumprod(1+r)|94ffe1a|
|taa_common/metrics|monthly_stats_v3|15|years=days/365.25; monthly(12); MDD from equity peak|bb27d01|
|taa_common/metrics|qp_sharpe|6|sharpe*sqrt252; RF-adjusted|696ab55|
|taa_common/metrics|stats_9abae25|9|sharpe*sqrt252; MDD from equity peak; equity=cumprod(1+r)|32e4310|
|taa_common/metrics|stats_from_weights_6414771|7|delegates utils_plotting.compute_stats; equity=cumprod(1+r)|5a819f4|
|taa_common/metrics|stats_from_weights_c4de839|11|delegates utils_plotting.compute_stats; equity=cumprod(1+r)|d900974|
|taa_common/metrics|stats_550c74a|7|years=days/365.25; sharpe*sqrt252; MDD from equity peak; equity=cumprod(1+r)|08890bf|
|taa_common/metrics|stats_95661df|3|delegates utils_plotting.compute_stats|f6a2b62|
|taa_common/metrics|stats_d0205d6|10|years=n/252; sharpe*sqrt252; MDD from equity peak|c5c3cc8|
|taa_common/metrics|stats_2e707b8|8|years=n/252; sharpe*sqrt252; MDD from equity peak|946afe0|
|taa_common/metrics|metrics_d961f46|9|years=days/365.25; sharpe*sqrt252; MDD from equity peak|a33aefa|

`taa_common/metrics.py` rows are the shared copies (stage 1 + FX-RF1 + FX-RF3).

## Recommendation
Pick one canonical `perf_stats(equity, rf=None, periods=252, years="calendar")` in
`taa_common/metrics.py`, make the variant dimensions explicit keyword arguments, and migrate files
one at a time with a before/after rebaseline. Results **will** move for files whose current variant
differs from the canonical defaults, so this needs President/dev-team sign-off (it is not a pure refactor).
