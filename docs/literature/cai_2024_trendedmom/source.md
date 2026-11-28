# Source — Trended momentum (Cai, Li, Keasey 2024; Swedroe summary)

- **Summary:** Larry Swedroe, Alpha Architect, 3 May 2024. https://alphaarchitect.com/momentum-and-the-clarity-of-the-trend/ (read 2026-11-08).
- **PDF:** the journal article was not obtainable. The Alpha Architect summary is the source that was read. No PDF was committed.
- **Paper:** Charlie X. Cai, Peng Li, Kevin Keasey, "Trended Momentum", February 2024. PDF not in this repo.
- **Rule:** each month, momentum quintiles on the prior return from t-12 to t-1, skipping month t. Inside each quintile, quintiles of the R-squared from regressing daily PRICE on a time index over that window, minimum 200 observations. Hold six months, overlapping cohorts. The strategy of interest is the high-clarity winner minus the high-clarity loser.
- **Published EW result, broad US, 1927-2020:** high-clarity six-month return 5.67% (11.34% annualized) versus unconditional momentum 2.53% (5.06% annualized), t=8.11. Stronger in small stocks. Value-weight results are similar in sign.
- **This repo:** S&P 500 point-in-time membership only. Not the broad panel. No point-in-time market caps for value weights.
