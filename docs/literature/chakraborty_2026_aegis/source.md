# Source — AEGIS (Chakraborty and Singh, arXiv 2604.09060)

- **URL:** https://arxiv.org/abs/2604.09060 (HTML read 2026-11-08).
- **PDF:** docs/literature/chakraborty_2026_aegis.pdf (arXiv, fetched 2026-11-09).
- **Rule:** annually, each GICS sector's return leader; rank leaders by 12-1 momentum over annualized volatility; lock the top three. Greedily add names that minimize the maximum absolute correlation to the current basket, out to 50 stocks. Monthly long-only Sortino weights. Algorithm 3 and the allocation-engine figure cap a name at 5% (`w_i <= 0.05`). The 24% sentence is the Nasdaq-100 index's own weight cap, not a second AEGIS constraint. The hurdle is a fixed 4% risk-free rate.
- **Universe:** union of S&P 500/400/600, Nasdaq-100, and the Dow, with sector labels.
- **Published summary in the HTML:** CAGR 15.41%, vol 16.44%, Sharpe 0.72. 2008 net -20.94%, max DD that year -28.00%. 2013 net +51.24%.
- **Not built.** This repo has PIT membership for the S&P 500, Nasdaq-100, Dow, and S&P 600. It does not have S&P 400 membership or point-in-time GICS. An ETF version would not be the paper.
