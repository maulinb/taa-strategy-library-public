# Source: The End-Of-Month Effect in Value–Growth and Real-Estate–Equity Spreads

- **URL:** https://quantpedia.com/the-end-of-month-effect-in-value-growth-and-real%E2%80%91estate-equity-spreads/
- **Author:** Cyril Dujava, Quant Analyst, Quantpedia
- **Published:** ~2 Oct 2025 (article images dated 2025-10-02; data sample ends August 2025)
- **Captured:** 2026-10-27 (full article text in `article-text.md`; performance-table and equity-curve images saved as PNGs)
- **Full-page PDF:** NOT captured — no headless-browser PDF tool was available in the sandbox run (no chromium / wkhtmltopdf / weasyprint). Best-effort per the standing web-source rule.

## Claims (as stated in the article)

1. A month-end premium exists in style spreads, distinct from the canonical turn-of-the-month effect: the IVE–IVW (value–growth) and IYR–SPY (real-estate–broad-equity) spreads show positive daily returns on the last three trading days of each month (D-3 to D-1).
2. Quarter-ends (Mar/Jun/Sep/Dec) show the largest spikes; the quarter-end premium is additive to the baseline monthly cycle.
3. Only three calendar months have a negative spread on average: February, July, October (stated for the spread decomposition; the IVE–IVW leg is the primary exhibit).
4. Traded strategy (IYR–SPY only): long IYR, short SPY during the last 3 trading days of each month; open at the close of the 4th-to-last trading day, close at the close of the last trading day.
5. Published performance (annualised, from the article's performance-table image — verified directly 2026-10-27): Performance 3.27%, Volatility 5.43%, Sharpe ratio 0.60, Maximum drawdown −12.93%, Calmar ratio 0.25. Strategy invested only ~36 trading days/year.
6. The author asserts realised returns are "sufficiently large to survive conservative transaction-cost and slippage assumptions" — no cost numbers are given, and no borrow cost on the short leg is modelled.
7. Data: EODHD prices; longest available dataspan per ETF; sample ends August 2025.

## Implementation notes

- The IVE–IVW leg is documented descriptively (histograms by day/month) but never traded in the article; our `eom_iveivw` mode applies the identical window to that pair.
- Our independent reconstruction (Yahoo adjusted closes, run 2026-10-27) reproduces the headline closely: CAGR 3.85% / Sharpe 0.684 / MaxDD −12.90% (article window to Aug 2025) vs published 3.27% / 0.60 / −12.93%.
- Related library strategies (checked 2026-10-27, not duplicates): `strategy_turnmonth.py` (classic TOM window, long SPY only, BIL outside), `strategy_intramonth.py` (PreTOM WML), `strategy_electiondrift.py` (IYR–SPY leg only around US elections).
