# Liu, Zhou & Zhu — Genetic Programming Sharpe Strategy (research sandbox)

## Primary-paper rule recovered

Paper: Yang Liu, Guofu Zhou, Yingzi Zhu, *Maximizing the Sharpe Ratio: A Genetic Programming Approach* (SSRN 3726609; current SSRN revision 12 July 2026).

- Each GP individual is an expression tree mapping lagged firm characteristics to a stock-level expected-return score.
- At each month, rank stocks by the score and form a value-weighted top-decile minus bottom-decile spread.
- Fitness is the Sharpe ratio of that spread, not a return-prediction MSE.
- Function primitives reported in the paper include ADD, MINUS, NEGATIVE, MULTIPLY, DIVIDE, SIN, COS, ABS, and a boolean CMP operator. The main text limits maximum tree depth to 30.
- Five independent GP runs are ensembled; the average of the top five training-Sharpe models is the model for a population/generation setting.
- Population candidates: 100, 200, 400; generation candidates: 10, 20, 40. Hyperparameters are selected using a separate validation period.
- Main characteristic set: size, one-month reversal, 12-to-2 momentum, 60-to-13 long-term reversal, and 11 price/MA signals with 3, 5, 10, 20, 50, 100, 200, 400, 600, 800, 1000-day horizons.
- Main US split: training 1945:01–1980:12; validation 1981:01–1990:12; OOS 1991:01–2021:12. The paper excludes non-common-stock securities and stocks priced below $5.

## Implementation status

The sandbox module implements the central expression-tree / direct-spread-Sharpe objective, value-weighted decile spread, five-run ensemble, and validation-only hyperparameter selection. It currently uses tournament selection, protected division, and a reduced primitive set without CMP. Those are explicit reconstruction conventions because the full online appendix and exact stochastic-selection details have not been verified. It is not a full replication.

Input contract: one row per asset-month with `date`, `asset`, `next_ret`, `mcap`, and lagged characteristic columns. `next_ret` must represent the subsequent holding-period return; no same-month feature/return alignment is inferred. The panel builder and CRSP point-in-time security filters are not included.

No CAGR, Sharpe, or MaxDD is claimed until a point-in-time CRSP-style panel and full walk-forward evaluation are supplied. The paper's reported OOS spread Sharpe of 1.21 and MaxDD of 22.56% are paper results, not this sandbox's results.

## Follow-up gates

1. Recover the current online appendix and verify CMP semantics, terminal constants, initialization, selection, crossover/mutation probabilities, and the ensemble's top-model aggregation.
2. Build point-in-time CRSP monthly returns, market equity, share-code/exchange/price filters, and the 15 lagged characteristics.
3. Reproduce the paper's training/validation/OOS split, then compare monthly spread returns and annualized metrics.
4. Add transaction-cost and turnover reporting only after confirming the paper's portfolio turnover convention.
