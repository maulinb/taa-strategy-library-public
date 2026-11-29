# Xu, Li, Singh & Park (2025) — I-XTSM paper-specific strategy

**Paper:** “Cross-asset time-series momentum strategy: A new perspective,” *Accounting & Finance* 65(3), 2387–2419. DOI: 10.1111/acfi.70001.

## Exact signal and regime map

At formation month t, the stock signal uses the K-month return ending at t−2, deliberately skipping the most recent completed month t−1, as stated in paper footnote 2. In monthly price notation this is P[t−2] / P[t−K−2] − 1. The cross-asset signal is different: it is the immediately preceding one-month S&P GSCI Industrial Metals return (P_METALS[t−1] / P_METALS[t−2] − 1), regardless of K. The stock and metals timing must not be collapsed into one shared lag.

| Stock signal | Metals signal | Paper action |
|---|---|---|
| Positive | Positive | Long S&P 500 |
| Positive | Negative | Long S&P 500 |
| Negative | Negative | Short S&P 500 |
| Negative | Positive | Risk-free asset (“jump out”) |

The 25 paper portfolios combine K and H in {1, 3, 6, 12, 24} months. H > 1 uses overlapping monthly vintages averaged as in Jegadeesh–Titman. No volatility scaling.

## Implementation

- Module: `research/sandbox/sandbox_strategy_xu_2025_ixtsm.py`
- Class: `IXTSM2025(Algo)`
- Modes: all 25 (K, H) pairs.
- Financing: short sleeve is SPY=-1 and CASH=2, long sleeve SPY=1/CASH=0, cash sleeve SPY=0/CASH=1. Cash must be a risk-free total-return index.
- Transaction costs: `transaction_cost=0.005` applies 50bp to one-way turnover at rebalance. Default `0.0` is gross. This is an explicit implementation of the paper's 0.5%-per-trade assumption; exact Table 10 comparison still requires the official index series and the paper's precise turnover convention.
- Data: Yahoo Finance lists the S&P GSCI Industrial Metals spot index as `^SPGSIN`; the module now accepts this official index ticker directly. DBB remains a labeled investable proxy fallback. Yahoo availability and its earliest date still need to be checked in a data-build run. BIL is accepted as a tradable cash proxy; a paper replication requires the paper's risk-free series rather than BIL.
- The published sample is Jan 1990–Dec 2023. The index's stated first value date is 1976 and launch date is 1991, but Yahoo's actual historical coverage must be measured before claiming the sample can be reproduced.

## Validation gates

1. Four Table 2 states are unit-tested.
2. The cross-asset lookback remains 1 month for all K.
3. The stock signal excludes the most recent month.
4. H-month overlapping vintages are averaged and expire after H months.
5. Daily holdings drift between monthly rebalances; prior-close weights earn next-session returns.
6. Compare all 25 (K,H) cells against the published tables only when the official index data is obtained.

7. A nonzero transaction-cost run must charge only actual rebalances, not force daily target-weight resets.
