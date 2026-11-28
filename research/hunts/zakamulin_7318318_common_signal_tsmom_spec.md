# Zakamulin Paper 3 — Common-Signal Time-Series Momentum in Equity Portfolios

Source: Valeriy Zakamulin (2026), “Rethinking Time-Series Momentum in Equity Portfolios: Common Signals, Long-Only Positioning, and No Need for Volatility Timing”
- SSRN: https://ssrn.com/abstract=7318318
- DOI: https://doi.org/10.2139/ssrn.7318318
- Posted: 20 August 2026; date written 10 August 2026; 34 pages.
- License shown on SSRN: Creative Commons Attribution 4.0.

## Why this is the next candidate

The paper directly studies TSMOM implementation when many traded portfolios are constituents of the same equity market. Its key comparison is whether the signal should be portfolio-specific or a common market-level momentum signal. It also separates three independent implementation choices:
1. common market-level momentum versus portfolio-specific momentum;
2. long-only versus long-short positioning;
3. inverse-volatility scaling versus no volatility scaling.

The abstract reports that common market momentum is systematically more effective than portfolio-specific momentum. Market-Momentum Long-Only has the strongest Sharpe ratio, while Market-Momentum Long-Short performs best on six-factor alpha. Nonpositive market momentum is associated with lower but still positive expected returns and materially higher risk; its factor-adjusted expected return is negative. Volatility timing adds little to the strongest specifications and mainly helps weaker long-short variants.

This is a promising candidate for a controlled multi-portfolio TAA experiment because the signal, position direction, and volatility-scaling choice can be varied independently.

## Facts established from the accessible paper record

- Universe: a broad set of U.S. characteristic-sorted equity portfolios.
- Signal comparison: conventional portfolio-specific momentum versus a common market-level momentum signal.
- Position comparison: long-only versus long-short.
- Risk scaling comparison: inverse-volatility scaling versus no inverse-volatility scaling.
- Reported ranking by objective:
  - strongest Sharpe: Market-Momentum Long-Only;
  - strongest six-factor alpha: Market-Momentum Long-Short.
- State result: nonpositive market momentum means lower, but still positive, expected returns and substantially higher risk; factor-adjusted expected return is negative.
- Volatility timing is not necessary for the strongest specifications; it mainly improves weaker long-short variants.

Primary source: SSRN abstract, https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7318318

## Exact full-text extraction required before coding

Do not infer these details from the abstract:

1. Exact market momentum definition: lookback, cumulative vs average return, excess vs raw return, and whether the current month is included.
2. Exact portfolio-specific momentum definition and whether it is calculated on the same horizon and basis.
3. Whether the common market signal is the CRSP value-weighted market, an equal-weighted market, or another market proxy.
4. Exact characteristic-sorted portfolios, number of portfolios, weighting scheme, and sample start/end dates.
5. Exact long-only mapping in nonpositive-momentum states: cash, T-bills, zero equity exposure, or another residual asset.
6. Exact long-short mapping and whether gross exposure is 100%, 200%, or otherwise normalized.
7. Volatility estimator, lookback, scaling target, leverage cap, and timing convention.
8. Six-factor alpha model, factor set, and whether the reported alpha uses monthly or another frequency.
9. In-sample / out-of-sample split, initial training period, recursive or rolling estimation, and rebalancing schedule.
10. Transaction costs, turnover treatment, implementation lags, and robustness tests.
11. Author-reported tables/figures for CAGR, volatility, Sharpe, alpha, drawdown, and turnover.
12. Whether the result is robust across portfolio definitions and sample periods, including post-2000 and post-2008 subperiods.

## Repository overlap and implementation plan

Existing library candidates to compare at signal / sizing / execution level:
- `strategy_volweightedmom.py`
- `strategy_fko_voltime.py`
- `strategy_volmanaged.py`
- `strategy_targetvol.py`
- existing TSMOM and market-timing strategies.

Do not create another generic TSMOM strategy. The paper's unique contribution is the common market signal applied across multiple equity portfolios, with a clean factorial comparison of long-only / long-short and volatility scaling / no scaling.

Proposed sandbox modes after full-text review:
- portfolio-specific signal, long-short, unscaled;
- common market signal, long-short, unscaled;
- common market signal, long-only, unscaled;
- common market signal, long-short, inverse-volatility scaled;
- common market signal, long-only, inverse-volatility scaled;
- matching portfolio-specific signal variants where the paper reports them.

Only implement modes that are actually specified and evaluated in the paper. Keep the paper's benchmark design separate from any additional SPY/ETF extensions.

## No-lookahead and test requirements

- At decision month t, all momentum and volatility inputs must be observable by the close of t.
- Month-t signals may affect returns no earlier than month t+1.
- A future-perturbation test must prove that changing returns after t cannot alter signal or weights at t.
- Test the common market signal is identical across portfolio columns at a given date.
- Test long-only constraints, long-short gross/net exposure, and volatility-scaling caps.
- Test missing histories and warm-up periods without zero-filled synthetic signals.
- Test exact alignment of portfolio returns, market signal, factor series, and RF.
- Compare the strategy's own accounting with `AlgoResult` under the repository's single monthly execution lag.
- Report CAGR, volatility, Sharpe, max drawdown, six-factor alpha, turnover, exposure, and results by regime/state.

## Status

A full-text research sandbox now exists at `research/sandbox/zakamulin_common_signal_tsmom.py`, with unit tests at `tests/test_zakamulin_common_signal_tsmom.py`. It implements the eight-way Own/Market × Long-Short/Long-Only × Vol-Scaled/Unscaled factorial on the French daily 30-industry dataset. The daily EWMA uses delta=60/61, annualization=261, a 10-year truncation, and the paper's uncapped 10% target-vol multiplier. The 30-industry run is one of the paper's 18 datasets, not a reproduction of the full 18-dataset average. Strategy-only CI and the French-data backtest workflow now include this sandbox; results are pending.

## Full-text verification (2026-11-28)

The 34-page PDF is now extracted and read. Exact rules: own and market Momentum are arithmetic averages of current plus preceding 11 monthly excess returns; Market Momentum is common to all portfolios. Signals at month t apply to month t+1. Long-short is +1 if signal >0 else -1; long-only is +1 if >0 else 0, with inactive allocations left in risk-free and not redistributed. Portfolio dataset return is equal-weighted across constituent portfolios. EWMA daily variance uses decay `delta=60/61`, annualization factor 261, and only daily returns through the end of signal month; inverse-vol target is 10%, with no leverage cap in the baseline. See [four-paper full-text audit](zakamulin_four_papers_fulltext_audit_20261128.md).
