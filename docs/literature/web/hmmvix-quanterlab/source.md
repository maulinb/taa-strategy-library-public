# Source: Quanter Lab — HMM vs VIX regime-aware factor portfolio

- **Title:** "Hidden Markov Model Against the VIX on a Regime-Aware Factor Portfolio"
- **Author/site:** Serhat Girgin, QuanterLab (quanterlab.com)
- **URL:** https://quanterlab.com/research/hidden-markov-model-against-the-vix-on-a-regime-aware-factor-portfolio
- **Surfaced via:** Quantocracy Quant Mashup roundup, 2026-10-18
- **Capture date:** 2026-10-23 (page text saved alongside as `page-text.txt`, full article, ~99 KB text)
- **paper-page.pdf:** NOT capturable in the worker environment (no wkhtmltopdf / headless Chromium / WeasyPrint / reportlab available). Full page text is saved instead.

## The rule (verbatim-faithful from the article)

One S&P 500 stock portfolio, run twice (two "arms") that differ ONLY in the regime signal (Rule 2). Everything else is identical.

**Rebalance:** Every quarter, on the first trading day of January, April, July and October.

**Universe:** The S&P 500 as its members stood on each selection day (point-in-time). Every member with a price history in their data is included.

**Factor scores (each family ranks all members cross-sectionally against each other):**
- Value = earnings ÷ price, from fundamentals as first reported.
- Quality = gross profits ÷ total assets.
- Momentum = return over the last twelve months, leaving out the most recent month (12-1).
- Earnings and gross profit count only from the day the company's filing was accepted by the SEC (acceptedDate-gated), so no choice could see a number before it was published.

**Rule 2 — the regime (the only difference between arms):**
- *VIX arm:* the latest VIX level against the lines at 16 and 25 — below 16 = calm, 25 or above = stressed, in between = choppy. (Platform defaults, never tuned.)
- *HMM arm:* a three-state Gaussian hidden Markov model fitted on the S&P 500's daily returns over the last 1,500 calendar days (~4 years), using each day's return over 1, 5 and 20 days. The state with the best return for the least swing is calm, the worst is stressed, the one in between is choppy. The regime is the state of the most recent day. The model is refitted every quarter, with only data up to that day.

**Combine the three ranks into one score, with the weights the regime sets:**
- Calm: momentum 54%, quality 23%, value 23%
- Choppy: momentum 20%, quality 47%, value 33%
- Stressed: momentum 7%, quality 53%, value 40%

These are the platform's default weights ("the same as in the first paper of this series. We never tuned them."). Note the article's methods section also describes the underlying composite sliders as 34/33/33 with the regime tilt applied at 100% strength, which produces the effective weights above.

**Portfolio:** Buy the 30 highest scores, equal weight, long only. Always fully invested — the regime changes *which* stocks are held, never the exposure; there is no cash arm. (In 14 of the 160 quarterly choices a portfolio held 29 stocks instead of 30.) Hold to the next quarter and re-select from scratch.

**Costs/accounting:** Every trade pays 0.1%; dividends reinvested (total returns, ex-date dividends credited). Twenty one-year walk-forward tests, January 2006 to December 2025, each written down and locked before it ran; joined end-to-end, both portfolios were fully invested on every day of the twenty years.

**Benchmark:** Equal-weight S&P 500, measured with RSP (dividends reinvested), first close of 2006 to last close of 2025.

## Published results (article's claims, 2006–2025)

| | HMM arm | VIX arm | Equal-weight S&P 500 (RSP) |
|---|---|---|---|
| $1 became | $8.26 | $7.19 | $6.56 |
| Return per year | 11.1% | 10.4% | 9.9% |
| Sharpe ratio | 0.57 | 0.55 | 0.54 |
| Worst fall (peak-to-trough) | −50% | −54% | −60% |

- All three bottomed on 9 March 2009.
- The two signals disagreed in 39 of 80 quarters; in those quarters the HMM portfolio did better 19 times and the VIX portfolio 20 times. The article's own verdict: "the fitted model did not read the market better than the free number… a lead of that size can come from luck alone" (a lead this large arises ~1 time in 4 by chance); most of the HMM lead came from two quarters (Oct 2017 +6.1 pts, Oct 2009 +5.1 pts vs the VIX arm).
- 2008: HMM arm −28.1%, VIX arm −31.8%, equal-weight S&P 500 −40.1%. 2022: HMM −8.8%, VIX −13.2%, EW −11.6%.
- Excluding 2008 and 2022: HMM 15.1%/yr vs VIX 14.9%/yr.
- Full year-by-year return tables for both arms and the benchmark (2006–2025) are in `page-text.txt` (Tables 1 and 2).

## Feasibility note for our library (research lane's assessment)

- VIX arm: trivial — VIX is in the repo's data.
- HMM arm: standard 3-state Gaussian HMM on SPY returns (1/5/20-day horizons, 1,500-calendar-day window, quarterly refit). Library precedents exist (`strategy_breadth_hmm.py`, `strategy_verma_hmm.py`); no deep-learning gating issue.
- Fundamentals caveat: the paper gates earnings and gross profit on SEC filing accepted dates. The repo has `data/fundamentals_pit_annual.csv` (~330 FMP symbols, annual frequency). A build would be a **labeled reconstruction**: annual PIT fundamentals carried forward to the quarterly rebalances, rather than the paper's filing-date-exact quarterly fundamentals.
- Universe caveat: repo PIT S&P 500 OHLCV panel starts 2015 (~786 tickers), so our validation window would be 2015+ rather than the paper's 2006–2025.
