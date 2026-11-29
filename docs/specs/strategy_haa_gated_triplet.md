# HAA-Gated Triplet

- **Source:** BestFolio HAA-Gated Triplet, https://bestfolio.app/strategies/haa-gated-triplet
- **Status:** first implementation / ETF-proxy reconstruction; not yet performance-validated against BestFolio.
- **Canary:** TIP 13612U = mean of 1, 3, 6 and 12-month returns.
- **Risk-off:** if TIP score <= 0, hold 100% of whichever of IEF or BIL has the higher 13612U score.
- **Risk-on:** score the ten configured risk assets by mean 3/6/12-month returns; retain assets whose score exceeds BIL's; take the top five; choose the three with the lowest average pairwise correlation over trailing 12 monthly returns; equal-weight 1/3 each.
- **Fallback:** if fewer than three assets pass the cash hurdle, hold BIL.
- **Timing:** signals use month-end closes and are carried into the following month. No same-close execution.
- **Universe reconstruction:** SPY, QQQ, IWM, VNQ, IEF, TLT, IEFA, EEM, PDBC, GLDM. These represent the described US large-cap, Nasdaq, small-cap, REIT, intermediate/long Treasury, developed/emerging, broad commodity and gold sleeves. The exact BestFolio stand-in history/universe needs a source-data audit; do not describe this as a bit-for-bit replication.
- **Data:** Yahoo adjusted prices; no synthetic backfill. TIP is a canary only, not a held risk asset. IEF is both an eligible risk asset and a defensive choice.
- **Validation:** unit tests cover the scoring, gate, defensive selection, and weights. A full history backtest and BestFolio scoreboard reconciliation remain outstanding.
