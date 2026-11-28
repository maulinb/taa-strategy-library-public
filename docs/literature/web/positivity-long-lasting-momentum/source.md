# Source capture — Chen, Jiang, Liu & Zhu, "Positivity and long-lasting momentum" (Journal of Empirical Finance 87, 2026, art. 101694)

- **Source:** Chen, Jingjing & Jiang, George J. & Liu, Chenye & Zhu, Dongming, "Positivity and long-lasting momentum", Journal of Empirical Finance 87 (2026), art. 101694. DOI: 10.1016/j.jempfin.2026.101694.
- **URL:** https://www.sciencedirect.com/science/article/abs/pii/S0927539826000095
- **Captured:** 2026-10-26 (abstract + introduction + section snippets read in full; full text is paywalled — no PDF obtained).
- **Surfaced via:** Daily research sweep, ScienceDirect lane (Journal of Empirical Finance), Oct 26, 2026.

## Rule (verified from the abstract / introduction / section snippets)

- POS = percentage of trading days with non-negative returns over the past 3 / 6 / 12 months, skipping the most recent month.
- Each month, stocks sorted into quintiles on POS (formation windows months t-3 to t-2, t-6 to t-2, t-12 to t-2); long top quintile / short bottom quintile; holding periods 3 / 6 / 12 / 36 / 60 months in Jegadeesh-Titman overlapping portfolios (60 overlapping portfolios for the 60-month hold; 1/60 rebalanced monthly).
- Universe: CRSP common stocks on NYSE/AMEX/NASDAQ, delisting-adjusted (Shumway 1997); factors from Kenneth French's data library.
- Robustness: consistent including/excluding price < $1 stocks; robust controlling for past returns, daily return consistency, firm characteristics; stronger post-2001; not subsumed by industry momentum, monthly return consistency, information discreteness, continuing overreaction, or idiosyncratic momentum.
- High-POS stocks: young small-medium value firms, lower daily turnover, higher earnings/sales growth, higher ROE/ROA, lower institutional and mutual-fund ownership, more long-term/quasi-indexer holders, lower short interest.
- Cross-market: positivity momentum significant in China (3/6/12-month holds) despite no conventional momentum there; no evidence in Japan; significant across asset classes (US/global equity, US/global bond, commodity, digital currency).
- Seasonality: high-POS beats low-POS in January (unlike conventional momentum); strongest in February and September, Q1/Q3.

## Published numbers

- 12-month POS, top-minus-bottom, monthly FF5 alpha: 0.90% / 0.86% / 0.75% / 0.52% / 0.36% over 3- / 6- / 12- / 36- / 60-month holding periods. No CAGR published.

## Corrigendum (checked 2026-10-26)

- "Corrigendum to 'Positivity and Long-Lasting Momentum' [Journal of Empirical Finance, volume 87 (2026)/101694]", Journal of Empirical Finance 88 (2026), DOI: 10.1016/j.jempfin.2026.101744, RePEc handle eee:empfin:v:88:y:2026:i:c:s0927539826000587. No abstract available; text paywalled — content UNVERIFIED. It is unknown whether it corrects the POS definition, a table, or only a typo. The build implements the definition as published in the original article. If the corrigendum text becomes readable and changes the definition, the build must be updated and re-validated.

## Build

Sandbox build: `research/sandbox/sandbox_strategy_positivitymom.py` (modes `pos12_h3`, `pos12_h6`, `pos12_h12`, `pos12_h36`, `pos12_h60`, `pos6_h12`, `pos3_h12`). Spec: `docs/specs/positivitymom.md`.

Our numbers (run 2026-10-26; PIT S&P 500 proxy universe, 57 holding months 2022-01 → 2026-09): FF5 alphas +0.02 / −0.05 / −0.13 / −0.36 / −0.31 %/mo vs published 0.90 / 0.86 / 0.75 / 0.52 / 0.36 — gaps of −0.88/−0.91/−0.88/−0.88/−0.67pp. January spread reversed (−2.73%/mo over 5 Januarys vs the paper's positive January).

Verdict: HONEST NEGATIVE on the proxy universe. Promotion recommendation: HOLD — do not promote. The effect, if real, lives in the young small-medium firms the S&P 500 proxy excludes; a CRSP-based test would be needed to falsify the paper itself.
