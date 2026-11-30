# HAA-Gated Triplet

- **Source:** BestFolio HAA-Gated Triplet, designed by Baltassar (October 2026); public methodology page: https://bestfolio.app/strategies/haa-gated-triplet
- **Status:** first implementation / ETF-proxy reconstruction; not performance-validated against BestFolio.
- **Canary:** TIP 13612U = sum (equivalently, mean for ranking/sign) of 1, 3, 6 and 12-month returns. TIP score not above zero is defensive.
- **Risk-off:** hold 100% of whichever of IEF or BIL has the higher 13612U score.
- **Risk-on:** score the ten configured risk assets by average 3/6/12-month returns; retain assets whose score exceeds BIL's; take the top five; choose the three with the lowest average pairwise correlation over trailing 12 monthly returns; equal-weight 1/3 each.
- **Fallback:** if fewer than three assets beat BIL, hold BIL.
- **Timing:** signals use month-end closes. The BestFolio engine reports signal-day-close fills; this repository's AlgoResult convention applies the stored month-end decision to the next session. Do not compare these execution conventions as identical.
- **Universe:** SPY, QQQ, IWM, VNQ, IEF, TLT, IEFA, EEM, PDBC, GLDM. The ten categories are US large cap, Nasdaq-100, US small cap, US REITs, intermediate Treasuries, long Treasuries, developed ex-US, emerging markets, broad commodities and gold. The local universe uses current ETFs only; it does not yet reproduce BestFolio's pre-inception stand-ins.
- **BestFolio historical stand-ins:** PDBC uses DBC before 2014-11-07; IEFA uses EFA before 2012-10-24; VNQ uses VGSIX before 2004-09-29 (the source lists FRESX for the same VNQ sleeve/date); EEM uses VEIEX before 2003-04-14; TLT and IEF use VUSTX and VFITX respectively before 2002-07-26; SPY uses VFINX before 1993-01-29. Stand-in history is not the ETF's own return history.
- **Costs / published results:** BestFolio's published model uses 10 bps one-way, scaled up to 3x under stress. Its 2026-11-23 result is 15.3% CAGR, 0.98 Sharpe above T-bills, and -22.6% daily-close MaxDD from 1974-01-31. These are BestFolio model figures, not local results.
- **Local data:** Yahoo adjusted ETF prices; no synthetic backfill. TIP is a canary only, not a held risk asset. IEF is both an eligible risk asset and a defensive choice.
- **Tests:** focused tests cover scoring without gap-filling, no future-price leakage, defensive selection, risk-on equal weights, BIL fallback, missing daily prices, and single T+1 shift. Full history backtest and matched-window reconciliation remain outstanding.
