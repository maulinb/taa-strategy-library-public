# HAA-Simple + RSST (US and UCITS)

**Source:** BestFolio Research Team, “I blended the king of TAA (HAA) with the king of return stacking (RSST)” — https://bestfolio.app/blog/haa-rsst-ucits

**Status:** Promoted live-ETF implementation. This is not a replication of BestFolio's synthetic 1987 history.

## Signal and allocation

- Month-end 13612U is the arithmetic mean of 1, 3, 6 and 12-month returns.
- Risk-on requires both SPY and TIP 13612U momentum to be strictly positive.
- US version: 100% RSST when risk-on.
- UCITS version: 50% XS2D.L (USD-traded London listing of the 2x S&P 500 UCITS ETF) + 50% DBMF.L (USD-traded London listing of the managed-futures UCITS ETF) when risk-on.
- Risk-off: select the stronger of IEF and BIL only if its 13612U momentum is positive; otherwise hold BIL.
- Monthly decision weights are returned at the signal date; the framework applies its one-session execution lag.

## Data and limits

- No synthetic pre-inception returns or proxy backfills.
- US mode starts only after actual RSST prices exist and all 13612U inputs have warmed up.
- UCITS mode starts only after both London-listed USD legs have actual prices and the signal inputs have warmed up.
- Both UCITS legs are USD-traded listings, avoiding an unmodeled EUR/USD mismatch.
- 10 bps one-way turnover cost is attached to AlgoResult as described by the BestFolio article.
- The source's ~1987 backtest uses reconstructed managed-futures history; these ETF-only modes are deliberately shorter and are not directly comparable.

## Validation

Synthetic unit tests cover signal parity with the repository's HAA-Simple engine, defensive selection, warmup, complete weights, and turnover fee. Live-history CAGR/Sharpe/MaxDD validation is pending and must be run separately for the US and UCITS modes.
