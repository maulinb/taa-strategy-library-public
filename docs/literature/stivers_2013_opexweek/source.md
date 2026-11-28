# Source — Option-expiration week effect (Stivers and Sun 2013; Quantpedia summary)

- **Paper:** Chris T. Stivers and Licheng Sun, Journal of Banking & Finance, 2013. The journal PDF is not in this repo.
- **Public rule page:** https://quantpedia.com/strategies/option-expiration-week-effect (read 2026-11-08).
- **PDF:** the journal article was not obtainable. The public rule page above is the source that was read. No PDF was committed. SSRN 1571786 checked Nov 11, 2026 via live browser: the abstract page states "Not Available for Download" — the submitter never provided a PDF, so there is no SSRN file to fetch.
- **Index timing rule:** hold S&P 100 equities during the week of the third-Friday monthly option expiration; cash otherwise. OEF is the ETF proxy. The high option-activity stock sort is a different strategy and needs historical option open interest.
- **Quantpedia indicative figures, 1988-2010, stock-level, not an ETF backtest:** 9.3% per annum, vol 8.7%, max DD -15.14%, Sharpe 0.61. Built from a 0.528% average expiration-week stock return times 12, plus a cash assumption of about 4% on the other three weeks.
- **Timing gap:** the summary does not state the holiday-adjusted entry and exit. The implementation uses the standard equity-option rule (previous session if the third Friday is not a trading day) and discloses it.
