# Zhou, Zhu & Qiang (2012): historical data-source audit

**Status:** research/proxy audit; not a paper-exact replication and not production-promoted.  
**Working branch:** `main`  
**Primary paper:** “Asset allocation: can technical analysis add value?”

## Executive findings

The remaining Table 2 discrepancy is primarily a **data-series identification problem**, not an optimizer problem.

1. The public Schwert daily series is a splice: Dow Jones Composite through 1928-01-03, S&P Composite from 1928-01-04 through 1962-07-02. It is not a daily S&P 500 series over the full 1926–2011 paper sample.
2. The current post-1962 total-return reconstruction adds daily dividend accruals estimated from Shiller's monthly annualized dividend series. Shiller describes those monthly dividends as interpolated from S&P four-quarter totals; they are not actual daily cash distributions.
3. The daily Fama/French factor series begins 1926-07-01. Its market factor is the value-weighted return of eligible CRSP firms across NYSE, AMEX and Nasdaq, not an S&P 500-only return. The project's daily RF therefore cannot support the paper's January–June 1926 GMA excess-return observations without another risk-free source.
4. The paper's Table 2 unconditional column is calculated over the **full market-return sample**, independently of whether an MA signal is available. The old diagnostic incorrectly restricted the unconditional row to the signal-paired subset.
5. The old panel also delayed post-1928 signals twice: it blanked 199 S&P sessions and then waited another full MA lookback. This was replaced by an explicit Dow/S&P price-regime label and a segment-aware moving average.

## What the paper actually specifies

The paper defines the risky excess return as a continuously compounded log return less the risk-free return. For the full-sample U.S. application it states January 1926–March 2011, uses rolling GARCH(1,1) conditional-volatility estimates, calculates MA signals from ex-dividend prices, includes dividends in investment-rule returns, uses Treasury-bill rates as the risk-free proxy, and constrains equity weights to 0–100%. It ignores transaction costs.

Table 2 reports conditional market-return statistics for buy and sell days and a separate unconditional column. Its note says that the unconditional row reports the same statistics for unconditional returns; the same unconditional figures appear for all three MA lookbacks. The note does not explicitly spell out whether Table 2's descriptive “market returns” are simple or log returns. The diagnostic now uses gross log total returns as its primary interpretation, consistent with the paper's continuously compounded return definition, but simple-return sensitivity should remain visible when assessing exact replication.

## Source audit

| Input | What the source actually covers | Implication |
|---|---|---|
| Schwert daily returns | Dow Jones Composite through 1928-01-03; S&P Composite from 1928-01-04 through 1962-07-02; CRSP daily returns start 1962-07-03 | Useful public historical proxy, but not one continuous S&P 500 series |
| Shiller data | Monthly prices/dividends; since 1926, monthly dividend observations are derived from S&P four-quarter totals and linearly interpolated | Daily dividend accrual made from this series is an approximation |
| Fama/French daily factors | Daily series begins 1926-07-01; market return is broad CRSP eligible-stock universe across NYSE, AMEX and Nasdaq | Useful alternative CRSP market diagnostic, not an S&P 500 replacement; RF is unavailable for Jan–Jun 1926 |
| CRSP S&P 500 index product | CRSP offers S&P 500 universe index series; the research database is licensed/subscription access | Best candidate for the paper's stated S&P 500 universe if the original authors used this series; requires the exact licensed daily total-return and price-index extracts to confirm |

Primary source links:
- [Schwert daily stock-return data and splice dates](https://www.billschwert.com/dstock.htm)
- [Fama/French factor definitions and daily coverage](https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/Data_Library/f-f_factors.html)
- [Shiller monthly data definitions](https://shillerdata.com/)
- [CRSP Historical Indexes Database](https://indexes.morningstar.com/research-data-products/crsp-historical-indexes-database)

## Corrections made on `main`

- Historical market panel now starts at the first Schwert observation in January 1926, rather than truncating the market-return series to the first French RF observation in July 1926.
- RF and the alternative French CRSP market index remain missing before 1926-07-01. The strategy's normal panel validation drops those rows, so the GMA backtest does not invent a pre-July cash return. Table 2 can still use the complete January market-return sample.
- The panel now stores `PRICE_SEGMENT` (`dow` or `sp`). The MA calculation restarts at the 1928-01-04 source change, so a moving average never blends Dow and S&P price levels.
- Removed the artificial 199-session blank after the index change. Each MA lookback now warms up once, within its own source segment.
- Table 2 unconditional moments now use the complete available market-return sample, independently of the lagged MA signal. Buy/sell moments still pair the close-t signal with return t+1.
- Added `FRENCH_MKT_TR` as a separately labelled broad-CRSP comparison. It is diagnostic only and does not replace the S&P proxy.
- GARCH(1,1), causal estimation, the 0–100% allocation bound, and zero transaction costs remain unchanged.

Key implementation commits include `72a7a7b` (Table 2 convention/sample fix), `eaf4450` (segment-aware MA), `cf90e51` (price-source labels), `067db25` (January 1926 market sample), and `a818f16` (broad-CRSP comparison series).

## Rebuilt-panel diagnostics

The successful proxy-data rebuild in workflow run [46565746211](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46565746211) produced 22,590 daily rows from 1926-01-02 through 2011-03-31:
- 601 Dow-segment price observations and 21,989 S&P-segment observations
- no missing market total-return or ex-dividend price observations
- 149 missing RF and broad-French-market observations before 1926-07-01

Using the rebuilt panel, the full-sample gross log-market-return moments are 8.756% annualized mean, 18.221% annualized standard deviation, -0.426 skewness and 22.499 ordinary kurtosis. The paper's Table 2 unconditional targets are 8.33%, 18.19%, -0.01 and 20.01. Volatility is very close and the mean is within about 43 bp, but skewness and kurtosis remain materially different.

For comparison, simple total-return moments are 10.416%, 18.198%, -0.073 and 20.699. This reinforces that the Table 2 return convention matters: the paper's log-return definition makes gross log returns the more plausible primary reading, but the table note itself is not explicit enough to call this settled.

For the 200-day signal, gross log-return conditional means are 13.313% on buy days and -0.347% on sell days, versus the paper's 12.27% and 0.72%. The corresponding conditional standard deviations are 14.286% and 24.141%, closely matching the paper's 14.27% and 24.09%. The 20-day conditional means remain far from the paper's values. Thus the source-series mismatch is still consequential even after fixing the sample and signal alignment.

The French broad-CRSP alternative has lower unconditional volatility (about 17.02%) than the paper's 18.19%, which is another reason not to silently substitute it for the S&P series.

### Table 1 cross-check after the source-boundary correction

The completed proxy-backtest and rolling-GARCH sensitivity jobs in run [46565746211](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46565746211) also show that the 200-day, gamma=4 full-sample constrained GMA still collapses to pure MA. Across GARCH windows of 756, 1,260 and 1,890 sessions, the unconstrained coefficients remain approximately xi_fix=-0.153 to -0.156 and xi_mv=1.239 to 1.246; enforcing the paper's 0–100% stock bound therefore produces sell-state weight 0 and buy-state weight 1 in every case.

The reconstructed 200-day pure-MA/GMA result is 10.44% annualized mean, 11.47% volatility, 0.626 Sharpe and -42.02% max drawdown. The paper reports 10.16%, 11.58%, 0.70 and -40.85% for pure MA, and 8.57%, 9.28%, 0.70 and -32.29% for GMA. Pure-MA mean/volatility/drawdown are reasonably close, but Sharpe is lower; GMA remains materially different because the constrained coefficients saturate at the pure-MA endpoints.

The 20-day pure-MA result is a larger discrepancy: reconstructed annualized mean is 10.66% versus the paper's 6.94%. Its Table 2 conditional means are also far from the published 8.29% buy / 8.44% sell. The 200-day conditional standard deviations, by contrast, are very close to the paper. This pattern strengthens the case that the remaining problem is the exact historical price/return series or an unreported paper data convention, rather than the rolling-GARCH window choice.

## Remaining blockers and recommended next step

**The best next step is to obtain the exact daily CRSP S&P 500 universe series, ideally both total-return and ex-dividend price-index versions, for 1926-01 through 2011-03.** That would resolve the main universe, dividend and post-1962 splice uncertainty in one step. The current public proxy should remain labelled as such until this comparison is made.

Separately, obtain or reconstruct a documented daily Treasury-bill return series for 1926-01 through 1926-06 if the GMA estimation sample must exactly match the paper's January 1926 start. Do not fill this gap with zero RF or a forward-filled July rate. Record the source and daily conversion convention.

The focused test run on commit `77d1550` had 32 passes and one failure because the new synthetic fixture itself began in July 1926. The fixture was corrected to start in January in commit `8a36a51`; the corrected focused test job passed on run [46566066516](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46566066516). The proxy data rebuild also passed on that corrected run. Its proxy-backtest/GARCH rerun was still in progress when this audit was updated. The prior run [46565746211](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46565746211) completed both the proxy backtest and rolling-GARCH sensitivity successfully.

**Disposition:** keep this implementation in `research/sandbox/`. Do not promote it as a paper-exact S&P 500 replication until the CRSP S&P 500 daily series and the RF boundary are reconciled.


## Final closeout — 2026-11-30

The final corrected workflow rerun [46566066516](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46566066516) has now completed successfully: focused tests, proxy-data rebuild, and proxy backtest all passed. This resolves the earlier “rerun still in progress” note above. The implementation is closed as a research/proxy reconstruction; the unresolved CRSP S&P 500 and early-1926 RF inputs are explicitly accepted as unavailable rather than treated as an open coding task. No production promotion is authorized or implied.
