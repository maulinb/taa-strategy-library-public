# Profit Growth and Expected Stock Returns — access note

- Authors: Byung Hyun Ahn, Stanley Black, Mia Huang, Tom Lord, Savina Rizova, Namiko Saito (Dimensional Fund Advisors)
- SSRN abstract_id=7549838; 44 pp.; posted 2 Oct 2026, revised 9 Oct 2026; date written 1 Oct 2026.
- SSRN page: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7549838
- Access status SUPERSEDED (2026-10-24): the full PDF was uploaded directly (~/workspace/user/files/ssrn-7549838.pdf) and verified complete — pdfinfo: 44 pages, 1,059,673 bytes, PDF 1.7, Adobe InDesign 21.6 / PDF Library 18.0, created 6 Oct 2026. (Note: the `file` utility oddly reports "0 page(s)" for this PDF; pdfinfo page count + full pdftotext extraction of 16,471 words across all 44 pages confirm it is complete, not truncated.) A byte-identical copy is saved here as ssrn-7549838.pdf. The 2026-10-23 SSRN paywall note above is stale and retained only for provenance.
- Abstract (verbatim core): "Current profit growth predicts future profit growth over the next three quarters. As a result, current profit growth predicts short-term future profitability and returns, even after controlling for current profitability. Profit growth provides a cleaner but less frequently updated signal about future profit growth, while price momentum provides a continuously updated but noisier signal. The two, therefore, complement each other... These findings hold across US, developed ex US, and emerging markets."
- Signal definition (from AdvisorAnalyst 2026-10-22 + QuantSeeker recaps): profit growth = year-on-year change in quarterly operating profits scaled by book equity. US sample Jul 1974–Dec 2024; international Jan 2005–Dec 2024. Strongest in small caps.

## Full-text extraction (2026-10-24, from the verified PDF)

- Construction (Sec. 3 + App. A): profits = operating profits before depreciation and amortization, less interest expense. Profitability = trailing-four-quarter profits / most recent book equity (book equity includes minority interest). Profit growth = (most recent quarter profits − same quarter a year ago) / book equity as of latest quarter-end. New quarterly data enter at end of month of announcement date (or 3 months after report date if announcement unavailable); 3-month-lagged robustness is qualitatively similar. Variables trimmed at 1st/99th percentiles monthly (momentum/reversal only 99th). Universe: all caps excl. REITs, tracking stocks, investment companies. US: CRSP/Compustat Jul 1974–Dec 2024; ex-US/EM: Bloomberg Jan 2005–Dec 2024. Size groups by cumulative market cap (US: mega top 60%, large next 20%, mid next 12%, small next 4%, micro next 4%).
- Sorts (Sec. 5.2, Ex. 4): monthly rebalance; eligible stocks sorted on profit growth into bottom 30% / mid 40% / top 30%; cap-weighted groups.
- Headline US numbers (Ex. 4, Panel A): LARGE cap — market 12.00% compound / 15.60% vol; bottom 30% 10.00% / 16.41%; top 30% 14.93% / 17.59%; spread 4.93pp compound, 0.39%/mo avg, spread vol 9.31%, t = 3.53. SMALL cap — market 12.93% / 20.90%; bottom 6.01% / 22.91%; top 19.97% / 22.58%; spread 13.96pp, 1.04%/mo avg, spread vol 7.64%, t = 11.57.
- Momentum comparison (Ex. 5): large-cap momentum spread 5.58pp, vol 15.40%, t = 2.30; small-cap 11.52pp, vol 15.78%, t = 4.40. 2009: small-cap momentum premium ≈ −99% vs PG premium ≈ −17%.
- Double sorts (Ex. 9, avg monthly %): large cap low-PG/low-mom 0.88, low-PG/high-mom 1.08, high-PG/low-mom 1.00, high-PG/high-mom 1.27; diagonal 0.39%/mo, t = 2.69. Momentum-matched PG spread (Ex. 10, large): 2.88pp compound, 0.23%/mo, t = 3.04.
- Return regression (Ex. 3): PG coefficient 0.16%/decile/month, t = 18.62, controlling for size, book-to-market, profitability, investment, momentum, reversal. Fresh-data firms: momentum coefficient collapses to 0.00 (t = 0.07) once PG is controlled; stale-data firms: 0.06 (t = 3.35).
- International sorts (Ex. 17, Jan 2005–Dec 2024): developed ex US large spread 1.46pp (t = 0.99), small 6.10pp (t = 4.93); emerging large 5.05pp (t = 3.48), small 12.98pp (t = 11.84).
- Costs: none stated; disclaimer says results are hypothetical and do not reflect costs/fees of an actual investment.
- Build: research/sandbox/sandbox_strategy_profitgrowth.py (6 modes:
  pg_top30, pg_bottom30, pg_longshort, pg_combo — 2026-10-24 — plus
  pgmom_diag and pgmom_matched, Exhibit 9/10 momentum-controlled
  arms added 2026-10-28). Spec: docs/specs/profitgrowth.md.
  CI test: tests/test_profitgrowth.py.
- Our validation (2026-10-24, PIT S&P 500 large caps, Oct 2012–Oct 2026, operatingIncome proxy): top 15.82% vs bottom 16.00%, spread −0.18pp compound, mean monthly −0.02% (t = −0.07) — honest NEGATIVE at implementation level; see the strategy file's WHERE TO FIND RESULTS. The paper itself is NOT refuted (premium concentrated in small caps over 50 years); the large-cap PIT implementation is what fails.
- Oct 28 2026 addendum (two momentum-controlled arms, same PIT S&P 500
  panel, operatingIncome proxy, through 26 Oct 2026, two runs
  byte-identical): pgmom_diag (independent 2x2 PG × momentum within
  median-mcap halves, averaged) CAGR +0.25% / Sharpe 0.08 / vol 11.63% /
  MaxDD −28.73% — large half +0.18%/mo (t = 0.67) vs paper large
  diagonal +0.39%/mo (t = 2.69); median-split "small" half −0.06%/mo
  (t = −0.23), NOT the paper's small-cap diagonal (+0.99%/mo, t = 7.33).
  pgmom_matched (PG terciles within each momentum decile, top−bottom
  averaged) CAGR +1.60% / Sharpe 0.26 / vol 6.83% / MaxDD −18.02% —
  mean monthly +0.15% (t = 0.99, hit 56%), spread vol 6.89% vs paper
  large matched +0.23%/mo (t = 3.04), 2.88pp compound, spread vol 6.32%.
  Verdict for the two arms: PARTIAL — same sign as the paper, ~half to
  two-thirds the magnitude, spread vols reproduced, neither significant.
  Overall file verdict unchanged: honest NEGATIVE for the univariate
  sort, PARTIAL for the momentum-controlled arms; do not promote on
  large-cap evidence.
