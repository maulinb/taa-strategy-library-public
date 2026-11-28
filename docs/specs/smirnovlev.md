# Algorithm Strat Spec — smirnovlev (Smirnov & Smirnov Leveraged Classic)

Source: Mikhail Smirnov & Alexander Smirnov, "Robust Leveraged ETF
Portfolios Extending Classic 40/60 Portfolios and Portfolio
Insurance" (2020, SSRN); re-validated by CXO Advisory (updated
2026-10-06).
Sandbox file: `research/sandbox/sandbox_strategy_smirnovlev.py`
Literature: `docs/literature/web/smirnov-levclassic-cxo/`

## 1. Universe and data

- Real ETF prices only from `data/taa_prices.csv` (via
  `ensure_cache`): TQQQ, TMF, TLT (SPY for the control). No
  simulation of pre-inception leveraged performance — the authors'
  windows start mid-Aug 2005 with simulated data; ours start at
  TQQQ inception: first rebalance 2010-02-26, returns from
  2010-03-31.

## 2. Signal construction

None. This is a STATIC allocation — fixed target weights, no
signal, no timing. (Filed as a sandbox strategy for validation;
its natural home may be `lazy_portfolios.py` — Maulin's call.)

## 3. Portfolio formation

- Target weights reset at every month-end close and held through
  the following month (`w.shift(1) * rets`, summed across assets).
- Gross of costs in the headline. CXO's validation design applies
  a 0.5%-of-amount-traded monthly friction — noted as a
  sensitivity, not applied.

## 4. Mode configs

| Mode | Weights | Notes |
|---|---|---|
| smirnov_402040 | 40% TQQQ / 20% TMF / 40% TLT | the published "leveraged classic" |
| smirnov_2080 | 20% TQQQ / 80% TLT | the authors' conservative sibling |
| smirnov_ctrl6040 | 60% SPY / 40% TLT | unlevered control (context; not from the paper; starts Jul 2002) |

## 5. Validation (2026-10-23)

Authors' sample windows reproduce structurally on real ETFs
(2013→Mar 2020: arith 27.33% / vol 21.62% / MaxDD −30.18% vs
authors 32.0% / 21.8% / −33%; 2018→Mar 2020: 35.84% / 28.08% /
−30.18% vs 39.2% / 27.5% / −33%). Full real-ETF sample
(Mar 2010 → Oct 2026): 40/20/40 CAGR 22.31% / Sharpe 0.91 /
MaxDD −62.66% (2022 joint stock–bond crash, outside the authors'
sample). Verdict: VALIDATED-structural; published drawdown
figures are sample-bound. Full detail in the strategy docstring.
