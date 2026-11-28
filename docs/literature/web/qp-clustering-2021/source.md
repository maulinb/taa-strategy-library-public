# Clustering Methods in Portfolio Management, Parts 1–3 (Quantpedia, 2021)

- **Author:** Daniela Hanicova, Quant Analyst, Quantpedia
- **Published:** September 2021 (Parts 1–3; the series introduces the Quantpedia Pro Portfolio Clustering report, launched October 2021)
- **Captured:** 2026-10-27
- **URLs:**
  - Part 1: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-1/
  - Part 2: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-2/
  - Part 3: https://quantpedia.com/introduction-to-clustering-methods-in-portfolio-management-part-3/
- **Text capture:** `article.md` (in this folder; Part 3 in full + Parts 1–2 methodology excerpts + both results tables transcribed from the Part 3 table images)
- **PDF:** `paper-page.pdf` (text-rendered capture — no headless browser or PDF renderer was available in this environment, so the PDF is a paginated rendering of the captured article text, not a browser print-to-PDF)
- **Used by:** research/sandbox/sandbox_strategy_qpcluster.py (sandbox only, not promoted)

## What the source claims

- Universe of 8 ETFs: SPY, VGK, EEM, VPL (equities), DBC, GLD (alternatives), IEF, BNDX (bonds). Weekly re-cluster on past 1-year weekly returns; optimal cluster count by the silhouette method. Three clustering methods (PAM, AGNES agglomerative average linkage, GMM) × two weighting schemes (Cluster Equal Weight; Cluster Risk Parity = naive risk parity within and across clusters) = six strategies. Data window 20/05/2014–24/05/2021.
- Per-method data treatment (Part 2): PAM clusters RAW 52-week return vectors (PCA only to display in 2D); AGNES clusters NORMALISED (z-scored) return vectors; GMM clusters the FIRST TWO PRINCIPAL COMPONENTS and normalises before clustering, choosing the cluster count itself.
- Silhouette range: Part 2 computes silhouettes for 2–7 clusters (PAM example: 3 clusters optimal on 27/05/2020–24/05/2021; AGNES average-linkage example: 4 clusters at height 12).

## Published numbers (Part 3 results tables, transcribed from the table images)

TABLE CORRECTION (found 2026-10-27, in the validation): the CEW table's
MaxDD cells for the Benchmark and GMM rows both read -11.10% — a copy
error in the article's table. Both rows also show CAR/MaxDD = 0.34, which
implies MaxDD -20.82% (benchmark) and -20.88% (GMM); and the article text
calls PAM's -17.30% the "smallest drawdown", which requires the benchmark's
MaxDD to be worse than -17.30%. Our independent EW-benchmark replay gives
MaxDD -21.00%, confirming the implied -20.82%. The 95% DD cells (-11.66%)
are consistent (CAR/95%DD 0.61 checks out) and are kept as printed. The
transcription below uses the CORRECTED MaxDD values, flagged with (*).

Cluster Equal Weight (6Y CAR p.a. / 6Y volatility p.a. / Sharpe / Max DD / 95% DD):

| | CAR | Vol | Sharpe | MaxDD | 95% DD |
|---|---|---|---|---|---|
| Benchmark (EW 8-ETF) | 7.08% | 10.52% | 0.67 | -20.82% (*) | -11.66% |
| PAM | 7.64% | 9.47% | 0.81 | -17.30% | -11.31% |
| Hierarchical (AGNES) | 4.53% | 9.90% | 0.46 | -20.76% | -13.45% |
| GMM | 7.10% | 10.45% | 0.68 | -20.88% (*) | -11.66% |

Cluster Risk Parity:

| | CAR | Vol | Sharpe | MaxDD | 95% DD |
|---|---|---|---|---|---|
| Benchmark (naive RP) | 5.19% | 5.80% | 0.89 | -13.77% | -6.6% |
| PAM | 5.21% | 4.84% | 1.08 | -10.33% | -6.0% |
| Hierarchical (AGNES) | 4.55% | 5.41% | 0.84 | -11.21% | -7.2% |
| GMM | 5.12% | 4.94% | 1.03 | -11.61% | -5.4% |

- Article text: PAM-CEW "achieved the best risk-adjusted performance" (Sharpe 0.81, "smallest drawdown of -17.30%" among the CEW strategies); GMM-CEW "very similar to the benchmark" because GMM "chose two clusters, both including four assets, for most of the periods"; hierarchical "underperformed, mainly due to giving a bigger weight to commodities"; under CRP "even GMM outperformed the benchmark on a risk-adjusted basis" and "Sharpe ratios of all strategies using Naive Risk Parity improved significantly".
- Cluster-count behaviour (Part 3, Fig. 16): GMM almost always picks two clusters (lowest count); hierarchical picks 2–6; PAM picks 2–5 depending on the period.

## Author's own conclusion (verbatim substance)

- "It makes sense to combine the clustering method with risk parity weighting... it doesn't make sense to use equal weighting inside clusters or among clusters, as our goal is to weight clusters according to their risk."
- "The clustering algorithm is not a cure-all method. It doesn't always increase the performance or Sharpe ratio... clustering should not be used to identify outperforming assets but for risk management... clustering algorithms need to be used with a return predictor (for example, momentum) to select assets we want to have in the portfolio."

## Known underspecifications (labelled in the build)

- The articles publish no code and never name the distance metric on the return vectors; the build uses Euclidean on the per-method input matrix (raw / z-scored / first-2-PCs) and reproduces Part 2's example clusters.
- The fill convention is unstated; the build applies weights decided at the Friday close to the following week's return.
- Cluster volatility for CRP is defined in the build as trailing-52-week vol of the cluster's within-cluster inverse-vol-weighted return series.
- Sharpe in the tables equals CAR/vol (risk-free 0); the build reports Sharpe(CAR) for validation.
