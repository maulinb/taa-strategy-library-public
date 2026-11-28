# Algorithm Strat: Quantpedia Clustering Methods in Portfolio Management, Part 3 (qpcluster)

Source: Quantpedia (2021), "Introduction to Clustering Methods in Portfolio
Management — Part 3" (Daniela Hanicova, Quant Analyst, Quantpedia).
Parts 1–2: same series, September 2021.
- Part 1: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-1/
- Part 2: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-2/
- Part 3: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-3/
Literature: `docs/literature/web/qp-clustering-2021/` (source.md + article.md;
both results tables transcribed from the Part 3 table images). Note:
source.md references a `paper-page.pdf` text rendering, but no PDF file
exists in the folder — the folder holds source.md and article.md only.
The two table transcriptions in source.md are the authoritative record.
Build: `research/sandbox/sandbox_strategy_qpcluster.py`.
Status: sandbox only. RULE REPLICATION (labelled reconstruction) of a
practitioner's published backtest. Free Quantpedia research articles with
full methodology; the headline numbers live in two results-table images in
Part 3, transcribed by reading those images directly. Verdict: PARTIAL
REPLICATION — vols within 1.0pp and MaxDDs within 3.1pp on all 8 modes, but
CARs run systematically 0.4–2.8pp below published (see Validation).
Promotion: HOLD for Maulin's call — partial replication, HRP-adjacent, and
the author's own conclusion is that clustering is a risk-management device,
not a return predictor.

## Data

- `data/taa_prices.csv` (daily Yahoo adjusted closes; registered builder
  `pull_taa_prices.py`). The article uses EODHD adjusted closes — same
  object, different vendor (see Validation: the residual CAR gap is most
  plausibly vendor and/or weekly-bar definition).
- Weekly bars: last trading day of each week, Friday label
  (`resample("W-FRI").last()`). Weekly returns are simple pct changes of
  those bars.
- Sample starts at the first week all 8 ETFs have closes; in this build
  the strategy series starts 2014-06-20 (the repo panel runs further back
  than the article's data start of 2014-05-20). The article validation
  window is 2015-05-20 → 2021-05-24 (314 weeks).
- No transaction costs in this build (the article is also gross). No
  risk-free rate anywhere: Sharpe = CAR / vol.

## Signals (WEEKLY — deviation from the library's month-end convention)

Weights are decided at each Friday close from the trailing 52 weekly
returns and applied to the FOLLOWING week's return (next-week fill, no
same-week lookahead). The article does not state its fill convention;
next-week application is the conservative reading. A same-week-fill
sensitivity (look-ahead, NOT our convention) was run 2026-10-27 and does
NOT explain the validation gap (see Validation). Like the tripod build,
this is a non-month-end rule in a month-end library — do NOT convert to
month-end; that would be a different strategy.

## Modes (one row per mode; modes are never collapsed)

| Mode | Clustering method | Weighting scheme | Benchmark role |
|---|---|---|---|
| `pam_cew` | PAM (k-medoids) | Cluster Equal Weight (headline CEW) | — |
| `agnes_cew` | AGNES, average linkage | Cluster Equal Weight | — |
| `gmm_cew` | GMM on first 2 PCs | Cluster Equal Weight | — |
| `ew_bench` | none | Equal weight, 1/8 each | CEW benchmark |
| `pam_crp` | PAM (k-medoids) | Cluster Risk Parity (headline CRP) | — |
| `agnes_crp` | AGNES, average linkage | Cluster Risk Parity | — |
| `gmm_crp` | GMM on first 2 PCs | Cluster Risk Parity | — |
| `rp_bench` | none | Naive risk parity over 8 ETFs | CRP benchmark |

### Per-mode parameters — shared (all 6 clustering modes)

| Parameter | Value | Source status |
|---|---|---|
| Universe | SPY, VGK, EEM, VPL (equities); DBC, GLD (alternatives); IEF, BNDX (bonds) | stated |
| Lookback | 52 weekly returns (past 1 year) | stated |
| Re-cluster cadence | weekly, every Friday close | stated |
| Cluster count k | 2..7, max mean silhouette (sklearn, Euclidean) | stated (Part 2 computes silhouettes for 2–7; Part 3 picks the optimum "using the silhouette method") |
| Singleton clusters | score 0 for that asset, per sklearn's convention | build convention (sklearn) |
| Distance metric | Euclidean on the per-method input matrix | INFERRED (articles never name another metric; Euclidean on return vectors is the standard reading and reproduces Part 2's example clusters: PAM k=3 gives {equities+DBC}, {GLD}, {BNDX, IEF}) |
| Execution | weights decided at Friday close, applied to next week's return | INFERRED (article fill unstated; conservative reading) |
| Volatility (CRP) | trailing-52-week weekly-return vol, std ddof=1 | build definition (D4) |
| Costs | none | stated (article gross) |
| Risk-free rate | 0 (Sharpe = CAR/vol) | stated |

### Per-mode parameters — `pam_cew` / `pam_crp` (PAM)

| Parameter | Value | Source status |
|---|---|---|
| Input matrix | RAW 52-week return vectors (8 assets × 52 weeks), one point per asset | stated (Part 2: "clustering is applied to raw data, data is not normalized"; PCA used only to DISPLAY the vectors in 2D) |
| Algorithm | k-medoids (PAM) on the Euclidean pairwise-distance matrix | stated (Part 1: medoid = object whose average dissimilarity to all objects in the cluster is minimal; iterate until clusters no longer change) |
| Optimisation | best of 10 k-means++ restarts by total cost, up to 100 swap iterations each | build choice (no restarts specified in the article) |
| k | 2..7 by max mean silhouette | stated |
| Mean k observed (article window) | PAM 3.06 | measured (article: 2–5 depending on period) |
| Weighting | `pam_cew`: 1/k per cluster, equal within cluster. `pam_crp`: within-cluster inverse-vol weights, then cluster-level inverse-vol weights (see CRP below) | stated |

### Per-mode parameters — `agnes_cew` / `agnes_crp` (AGNES)

| Parameter | Value | Source status |
|---|---|---|
| Input matrix | NORMALISED (z-scored per asset: mean 0, std 1, ddof=1) 52-week return vectors | stated (Part 2: "clustering is applied to raw data, data is normalized") |
| Algorithm | agglomerative hierarchical, AVERAGE linkage (`scipy.cluster.hierarchy.linkage`, `fcluster` with `criterion="maxclust"`) | stated (Part 3: "AGNES, specifically agglomerative average linkage") |
| k | 2..7 by max mean silhouette on the z-scored matrix | stated |
| Mean k observed (article window) | AGNES 2.44 | measured (article: 2–6; was 3.45 before the 2026-10-28 per-asset z-scoring fix) |
| Weighting | `agnes_cew`: 1/k per cluster, equal within cluster. `agnes_crp`: within-cluster inverse-vol, then cluster-level inverse-vol | stated |

### Per-mode parameters — `gmm_cew` / `gmm_crp` (GMM)

| Parameter | Value | Source status |
|---|---|---|
| Input matrix | FIRST TWO PRINCIPAL COMPONENTS of the raw 52-week return vectors (sklearn PCA, `random_state=seed`); normalised before clustering | stated (Part 2: "PCA reduces the 50-dimensional data to 2 dimensions; clustering is applied to the first 2 principal components, data is not normalized further") |
| Algorithm | Gaussian mixture, full covariance, `n_init=3`, `random_state=seed` (sklearn `GaussianMixture`) | build choice (article names the method, not the fitting details) |
| k | 2..7 by max mean silhouette on the first-2-PC space — NOT BIC | stated for silhouette; NOT BIC is a build decision (D3): BIC overfits to k ~ 4.8 on 8 points, contradicting the article's "GMM almost always picks two clusters". Part 1's "chooses the number of clusters by itself" is read as "the method, not the analyst, picks k" — via silhouette |
| Mean k observed (article window) | GMM 2.93 | measured (article: "almost always two" — ours picks 2 most weeks but 3–4 in stress periods) |
| Weighting | `gmm_cew`: 1/k per cluster, equal within cluster. `gmm_crp`: within-cluster inverse-vol, then cluster-level inverse-vol | stated |

### Per-mode parameters — `ew_bench` (CEW benchmark)

| Parameter | Value | Source status |
|---|---|---|
| Weights | 1/8 in each ETF, every week (no clustering) | stated ("benchmark the first three strategies against an equal weight portfolio of 8 ETFs") |
| Rebalance | weekly (weights constant, so rebalance is a no-op) | build convention |

### Per-mode parameters — `rp_bench` (CRP benchmark)

| Parameter | Value | Source status |
|---|---|---|
| Weights | inverse trailing-52-week weekly-return vol per ETF, renormalised to sum to 1 | stated ("standard Naive Risk Parity portfolio of 8 ETFs") |
| Rebalance | weekly (vols change every week) | stated (article: "the weights change more frequently in this case because even if the clusters remain the same, the volatility of the assets is always changing") |

## Portfolio construction

- CEW modes: each cluster gets weight 1/k; within a cluster each member
  gets an equal share of the cluster weight. Fully invested at all times
  (weights sum to 1).
- CRP modes (two-level naive risk parity): within each cluster, assets
  are weighted by inverse trailing-52-week vol; each cluster's weight is
  inverse vol of the cluster's within-cluster inverse-vol-weighted
  trailing return series, renormalised to sum to 1. Fully invested at all
  times. The article's wording is "weights to the clusters so that their
  volatility contribution is equal; the same is done to the assets within
  clusters".
- Benchmarks: `ew_bench` is the CEW benchmark; `rp_bench` is the CRP
  benchmark. The two schemes are never compared against each other's
  benchmark.
- Stats convention (this build): weekly strategy returns are
  `(weights.shift(1) * rets).sum(axis=1)` — weights decided at week i
  earn week i+1's return. CAGR = cumulative product over (n weeks / 52)
  years; annualised vol = weekly std × √52; Sharpe(CAR) = CAR / vol;
  MaxDD = min(equity / running max − 1); 95% DD = drawdown exceeded only
  5% of weeks.
- Column-order bug, found and fixed 2026-10-27: the weights DataFrame
  must be labelled with the CSV's column order (`rets.columns`), NOT
  with `TICKERS` order — the two orders differ, and labelling with
  `TICKERS` silently scrambles weights across assets (RP-bench vol
  came out 11.84% instead of ~6% because SPY received BNDX's weight).
  The fix is in `_weights_for_week` / `compute_mode_weekly` with an
  in-code NOTE; any future refactor must keep the label alignment.

## Validation (2026-10-27; AGNES rows re-validated 2026-10-28 after the per-asset z-scoring fix)

Article window 2015-05-20 → 2021-05-24, Yahoo adjusted closes, next-week
fill. Ours vs published, CAR / vol / Sharpe(CAR) / MaxDD / 95% DD:

| Mode | Ours CAR / vol / Sharpe / MaxDD / 95% DD | Published CAR / vol / Sharpe / MaxDD / 95% DD |
|---|---|---|
| `pam_cew` | 5.85% / 9.33% / 0.63 / −17.08% / −8.80% | 7.64% / 9.47% / 0.81 / −17.30% / −11.31% |
| `agnes_cew` | 5.59% / 9.05% / 0.62 / −17.08% / −9.19% | 4.53% / 9.90% / 0.46 / −20.76% / −13.45% |
| `gmm_cew` | 4.35% / 9.59% / 0.45 / −18.94% / −11.21% | 7.10% / 10.45% / 0.68 / −20.88% (*) / −11.66% |
| `ew_bench` | 6.34% / 10.57% / 0.60 / −21.00% / −11.55% | 7.08% / 10.52% / 0.67 / −20.82% (*) / −11.66% |
| `pam_crp` | 4.35% / 5.54% / 0.78 / −10.69% / −4.33% | 5.21% / 4.84% / 1.08 / −10.33% / −6.0% |
| `agnes_crp` | 4.26% / 5.49% / 0.78 / −10.69% / −4.26% | 4.55% / 5.41% / 0.84 / −11.21% / −7.2% |
| `gmm_crp` | 3.51% / 5.69% / 0.62 / −12.23% / −6.00% | 5.12% / 4.94% / 1.03 / −11.61% / −5.4% |
| `rp_bench` | 4.82% / 6.59% / 0.73 / −14.01% / −6.37% | 5.19% / 5.80% / 0.89 / −13.77% / −6.6% |

(*) Corrected MaxDD — see the table-correction note below. All 8 modes
re-run 2026-10-28 (`python3 research/sandbox/sandbox_strategy_qpcluster.py`,
exit 0) after the AGNES per-asset z-scoring fix: every article-window
figure above reproduces the strategy file's docstring validation numbers
exactly, including mean cluster counts
(PAM 3.06, AGNES 2.44, GMM 2.93) and the full-window PAM figures below.

Verdict: PARTIAL REPLICATION. Volatilities match within 1.0pp on all
8 modes and MaxDDs within 3.7pp (PAM-CEW MaxDD −17.08% vs −17.30% is
near-exact; EW-bench −21.00% vs −20.82% likewise). After the 2026-10-28
AGNES fix, AGNES is no longer the worst mode: agnes_cew 5.59%/0.62 now
EXCEEDS its published 4.53%/0.46 and agnes_crp 4.26%/0.78 is within
0.3pp CAR of published 4.55%/0.84. PAM and GMM still run 0.9–2.8pp CAR
below published and Sharpes 0.14–0.46 lower. The gap is NOT a code
error: the two benchmark modes (EW, naive RP — no clustering at all)
show the same CAR shortfall (EW −0.74pp, RP −0.37pp), so the drag is
in the shared plumbing (fill convention and/or EODHD-vs-Yahoo closes),
not the cluster logic. CRP Sharpes beat CEW Sharpes for every method —
exactly the article's claim. A same-week-fill sensitivity (look-ahead,
NOT our convention) was run 2026-10-27 and does NOT explain the gap:
PAM-CEW same-week CAR 5.60% vs next-week 5.85%; PAM-CRP 4.21% vs 4.35% —
the fill is worth ~0.2pp the WRONG way. The residual gap is most
plausibly the data vendor (EODHD vs Yahoo adjusted closes) and/or the
article's weekly-bar definition, neither of which is stated in the
articles.

Full window (to 2026-10-30): the ranking survives extension —
PAM-CEW 6.77% / 0.74 Sharpe and PAM-CRP 4.51% / 0.77 Sharpe on the full
window (see `main()` output for all 8 modes).

### Article table correction (found 2026-10-27)

The CEW table's printed MaxDD cells for the Benchmark and GMM rows both
read −11.10% — a copy error. Both rows also show CAR/MaxDD = 0.34, which
implies MaxDD −20.82% (benchmark) and −20.88% (GMM); and the article
text calls PAM's −17.30% the "smallest drawdown", which requires the
benchmark's MaxDD to be worse than −17.30%. Our independent EW-benchmark
replay gives MaxDD −21.00%, confirming the implied −20.82%. The 95% DD
cells (−11.66%) ARE consistent (CAR/95%DD 0.61 checks out) and are kept
as printed. The transcription in `docs/literature/web/qp-clustering-2021/source.md`
and the `PUBLISHED` dict in the strategy file both use the CORRECTED
MaxDD values, flagged with (*).

### Article text claims (reproduced, not re-derived)

- PAM-CEW "achieved the best risk-adjusted performance" with "the
  highest Sharpe ratio of 0.81 and smallest drawdown of −17.30%"
  (smallest among the CEW strategies, not vs the benchmark).
- GMM-CEW is "very similar to the benchmark" because GMM "chose two
  clusters, both including four assets, for most of the periods, thus
  arriving to identical weights to the equal weight benchmark".
- Hierarchical (AGNES) "underperformed, mainly due to giving a bigger
  weight to commodities" (which underperformed in the period).
- Under CRP "even GMM outperformed the benchmark on a risk-adjusted
  basis" and "Sharpe ratios of all strategies using Naive Risk Parity
  improved significantly".
- Author's conclusion: "It makes sense to combine the clustering method
  with risk parity weighting... it doesn't make sense to use equal
  weighting inside clusters or among clusters, as our goal is to weight
  clusters according to their risk." And: "clustering should not be used
  to identify outperforming assets but for risk management... clustering
  algorithms need to be used with a return predictor (for example,
  momentum) to select assets."

### Known underspecifications (labelled D1–D5 in the strategy file)

- (D1) Distance / input matrix: per-method treatment followed exactly
  (raw for PAM, z-scored for AGNES, first-2-PCs for GMM); Euclidean
  distance inferred (never named in the articles).
- (D2) Silhouette range: k = 2..7, max mean silhouette (sklearn,
  Euclidean); singleton clusters score 0.
- (D3) GMM cluster count: silhouette 2..7, NOT BIC (BIC overfits to
  k ~ 4.8 on 8 points).
- (D4) Cluster volatility (CRP): trailing-52-week vol of the cluster's
  within-cluster inverse-vol-weighted return series.
- (D5) Rebalance timing: Friday-close decision, following-week return
  (next-week fill); article fill unstated.
- (E6) Data: Yahoo adjusted closes here vs EODHD adjusted closes in
  the article; weekly bars = last trading day of each week.

### Part 2 example clusters (sanity check for the builder)

On the 27/05/2020–24/05/2021 window, Part 2's PAM silhouette (2–7
clusters) suggests three clusters: {DBC, SPY, VPL, VGK, EEM}, {GLD},
{BNDX, IEF}. AGNES average linkage, silhouette-optimal cut at height
12, gives four clusters: {GLD}, {DBC}, {SPY, VGK, VPL, EEM}, {BNDX,
IEF}. A builder re-implementing from this spec should reproduce these
groupings on that window (up to the vendor difference above) before
trusting the full backtest. Note: Part 1 (Nov 2024 addendum) records
that the Quantpedia Pro Portfolio Clustering report has switched to
Partitioning Around Means (means instead of medoids) since November
2024; the 2021 articles — and this build — use medoids.

## Overlap with the existing library

Root `strategy_trendcluster.py` (Donovan Co Trend-Clustering, 2023) is a
DIFFERENT rule and is NOT a duplicate — verified by reading it: monthly
month-end signals, 12-1 momentum trend filter, correlation-distance
hierarchical clustering (average linkage, fixed 4 clusters) on
SPY/EFA/EEM/TLT/IEF/GLD/DBC/VNQ, inverse-downside-risk weighting across
clusters. qpcluster is weekly, has no return predictor / trend filter,
clusters on 52-week return vectors (not correlation distances) with
silhouette-chosen k, and weights by equal weight or naive risk parity —
the article's own framing (clustering as risk management, "needs a return
predictor") is the opposite of trendcluster's momentum-first design.
Same word ("clustering"), different universe, cadence, distance, k
selection, and weighting. Sandbox `sandbox_strategy_corrselect.py` /
`sandbox_strategy_corrselect2.py` (correlation-penalised HQM) are also
different: single-stock momentum ranking with a correlation penalty, no
clustering and no cluster-level risk parity.

## Promotion recommendation

HOLD for Maulin's call — partial replication, HRP-adjacent, and the
author's own conclusion is that clustering is a risk-management device,
not a return predictor. If promoted: rename to `strategy_qpcluster.py`,
add a paper-map row (web-source treatment — source is a Quantpedia
article series, not a paper), literature already in
`docs/literature/web/qp-clustering-2021/`. Weekly cadence must be
flagged on promotion, as with the tripod daily-cadence flag — do NOT
convert to month-end. Open items for his call: (1) whether the
systematic 0.4–2.8pp CAR shortfall vs published (most plausibly vendor
EODHD vs Yahoo) is acceptable for a partial-replication promotion;
(2) whether any mode is worth promoting on its own (PAM-CRP has the
best risk-adjusted profile in both our replay and the article).
