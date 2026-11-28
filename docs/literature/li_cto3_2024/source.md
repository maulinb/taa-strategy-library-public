# Source — Li, Yihan (2024)

## Identification
- **Paper:** Yihan Li, "Trading on trends: How the ordering of historical volume predicts Chinese stock returns?", *International Review of Financial Analysis* 95(PC), 2024. DOI: 10.1016/j.irfa.2024.103518. OpenAlex W4401418303.
- **Cites:** Mohrschladt (2021) CRO — this paper extends the chronological-ordering idea from returns to *turnover* (volume).
- **Full text:** paywalled (Elsevier/ScienceDirect). NO PDF obtained. Design and headline numbers below are verified from the ScienceDirect article text itself (abstract, highlights, introduction, further analyses, conclusion — see `page-text.md`), which exposes the design, the sort procedure, and the headline long–short returns. The body tables (t-stats, US Section 7 numbers) were not exposed.

## Design (from the article text)
- **CTO (chronological turnover ordering):** the correlation between a stock's historical turnover and the time that has passed since the respective turnover observations — the turnover analog of Mohrschladt's CRO (correlation between historical returns and elapsed time). A high CTO means low recent turnover and high distant turnover (turnover declining over the window); a low CTO means high recent turnover and low distant turnover.
- **CTO3 / CRO3:** 3-month window of daily observations. **CTO1 / CRO1:** 1-month window.
- **Sort:** monthly decile sorts at month-end; long the highest decile / short the lowest decile; hold the subsequent month; equal- and value-weighted.
- **Sample:** all A-share stocks listed in Shanghai and Shenzhen, Jan 2000–Dec 2021, CSMAR data. Daily turnover = daily share volume / shares outstanding.
- **Mechanism (paper):** investors extrapolate trading volume and overvalue stocks with high recent trading volume and low distant trading volume; those stocks (low CTO) subsequently earn low returns. Low-CTO3 stocks show net buying (buy–sell imbalance BSI 0.0177 vs 0.0089 for high-CTO3), i.e. overvaluation via investor attention/trading.

## Headline numbers (China A-shares, monthly, long–short decile excess returns)
| Strategy | EW (%/mo) | VW (%/mo) |
|---|---|---|
| **CTO3** | **+1.479** | **+1.319** |
| CRO3 | +1.111 | +0.832 |

- **CRO1 / CTO1 (1-month window) are ineffective in China:** decile excess returns non-monotonic (CRO1 lowest decile 0.503% → fifth decile 1.397% → highest decile 0.974%). The 3-month window is the paper's window.
- **Robustness:** CTO3 survives Carhart 4-factor, Fama–French 5-factor, Liu et al. China 4-factor, and controlling for 16 characteristics (effect falls 33% after controlling for monthly turnover, still significant). CRO3 loses significance after controlling for REV and IVOL.
- **Heterogeneity:** CTO3 stronger in the second subsample (2011–2021), in high-sentiment months, and in high-attention stocks; also works with a 6-month window.
- **Section 7 covers US evidence** — the ScienceDirect text did not expose its numbers; do NOT quote US figures from this paper.
- **Related:** predictors related to the price trend perform worse, predictors related to liquidity perform better; a three-month window is used for both return-ordering and turnover-ordering variables.

## Adaptation note
The paper's numbers are China A-share numbers. Any US build is a **labeled US-PIT adaptation** (S&P 500 large caps), testing whether the turnover-ordering mechanism transfers — it is NOT a replication of the China figures. Validate directionally: sign and magnitude of the LS mean, EW vs VW ordering, CTO3 vs CTO1 (1-month should be weaker per the paper), CTO3 vs CRO3 (CTO3 > CRO3 in the paper).

## Dedup (Oct 24, 2026)
No chronological-turnover-ordering build exists in the library. `sandbox_strategy_cro.py` is return-ordering (CRO) only. `strategy_52wkhigh.py` is 52-week-high alone, not this triple sort. `sandbox_strategy_shorttermmom.py` uses monthly turnover as a *conditioner* on 1-month returns — a different mechanism.

## Files
- `source.md` — this file.
- `page-text.md` — ScienceDirect article text capture (abstract, highlights, introduction, further analyses, conclusion), Oct 24, 2026. No full-page PDF was capturable (Elsevier paywall; no headless-browser PDF tool in this environment).
