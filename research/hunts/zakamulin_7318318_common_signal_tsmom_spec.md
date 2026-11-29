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

## Full-text rules verified (2026-11-28)

The 34-page PDF has been extracted and read. The paper's ten datasets are:
- Four univariate value-weighted decile datasets: Size, Book-to-Market, Operating Profitability, and Investment (10 portfolios each).
- Six bivariate value-weighted 5x5 datasets: Size×B/M, Size×OP, Size×Investment, B/M×OP, B/M×Investment, and OP×Investment (25 portfolios each).

Exact portfolio rules:
1. Own Momentum and Market Momentum are arithmetic averages of current and preceding eleven monthly excess returns.
2. Market Momentum is the CRSP value-weighted market excess return and is common to every portfolio in a dataset.
3. Signal at month t is applied to month t+1.
4. Long-short exposure is +1 when the signal is positive and -1 otherwise.
5. Long-only exposure is +1 when the signal is positive and 0 otherwise; inactive capital remains in RF and is not redistributed.
6. The paper compares five base strategies—buy-and-hold, Own Momentum long-short, Own Momentum long-only, Market Momentum long-short, and Market Momentum long-only—with and without volatility scaling (ten variants).
7. Daily volatility is estimated from daily portfolio excess returns using EWMA decay delta=60/61 and annualization factor 261. Daily observations through the final trading day of signal month t are available to the t decision.
8. Volatility scaling multiplies each sleeve by 10% divided by its EWMA annualized volatility. The baseline has no leverage cap.
9. Dataset returns are equal-weighted across their 10 or 25 constituent portfolios.
10. Main evaluation sample is January 1990-December 2025. Full-sample robustness is July 1963-December 2025.
11. The paper reports mean excess return, total-return volatility, Sharpe, and six-factor alpha. Its Sharpe is annualized mean excess return divided by annualized total-return volatility (not excess-return volatility). CAGR and drawdown are useful additional library diagnostics, not the paper's primary reported metrics.

The current French Data Library daily files cover the sample. Note its documented CRSP FIZ-to-CIZ methodology change beginning with the January 2025 release; preserve the downloaded vintage when comparing results.

## Repository overlap and implementation plan

Existing library candidates to compare at signal / sizing / execution level:
- `strategy_volweightedmom.py`
- `strategy_fko_voltime.py`
- `strategy_volmanaged.py`
- `strategy_targetvol.py`
- existing TSMOM and market-timing strategies.

Do not create another generic TSMOM strategy. The paper's unique contribution is the common market signal applied across multiple equity portfolios, with a clean factorial comparison of long-only / long-short and volatility scaling / no scaling.

Required ten sandbox modes:
- buy-and-hold;
- buy-and-hold with volatility timing;
- Own Momentum long-short, unscaled and volatility-scaled;
- Own Momentum long-only, unscaled and volatility-scaled;
- Market Momentum long-short, unscaled and volatility-scaled;
- Market Momentum long-only, unscaled and volatility-scaled.

Keep the ten-dataset paper implementation separate from the 30-industry single-universe extension and from any additional SPY/ETF experiments.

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

The initial 30-industry implementation at `research/sandbox/zakamulin_common_signal_tsmom.py` is explicitly a single-universe extension; the 30-industry universe is not one of the paper's ten datasets. Its focused tests are in `tests/test_zakamulin_common_signal_tsmom.py`.

The paper-faithful ten-dataset implementation is now present at `research/sandbox/zakamulin_ten_dataset_tsmom.py`. Its ten daily French value-weighted source files are built by `data/pull_french_tsmom_daily.py` and registered in `data/ensure_cache.py`. It includes all ten strategy variants, the main 1990-2025 sample, the July 1963-2025 full-sample robustness window, and annualized six-factor alpha (monthly OLS intercept × 12). Focused tests are in `tests/test_zakamulin_ten_dataset_tsmom.py`; the strategy-only CI and French-data backtest workflow include the new module. The focused CI and full-data backtest completed successfully in GitHub Actions run `46267584631` (commit `b10666184e3fc893b89c514d514fb6f85fd0ae4d`). The artifact `zakamulin-7318318-ten-dataset-results` contains the per-dataset CSV; ten datasets and all ten strategy variants ran. Results are summarized below.

## Full-text verification (2026-11-28)

The ten dataset definitions and exact trading rules are listed above. The full text also specifies daily EWMA volatility based on daily excess portfolio returns, not raw total returns. The paper's main sample is January 1990-December 2025; July 1963-December 2025 is the full-sample robustness window. See [four-paper full-text audit](zakamulin_four_papers_fulltext_audit_20261128.md).

## Market excess-return compounding correction — 2026-11-29

The ten-dataset runner now reconstructs daily total market returns as daily `Mkt-RF + RF`, compounds those total returns within each calendar month, and subtracts compounded monthly RF to form the monthly common Market Momentum input. It no longer compounds daily `Mkt-RF` directly, which is not algebraically equivalent to a monthly excess return. The same monthly total-return-minus-RF convention is used for constituent portfolios; daily EWMA volatility continues to use daily total portfolio returns less daily RF.

The focused test now checks this exact identity with nonzero daily RF. The ten-dataset French-data backtest workflow was retriggered by this correction; wait for its artifact before accepting the final ten-universe results.


## Parser repair and reproducible run gate — 2026-11-28

The French univariate archive parser defect is repaired on `main` (commit `a6df576b2b965c133c603fabf745d59a60005a57`). The current French archives may expose a 19-column combined partition table; the builder now selects the exact ten decile columns (`Lo 10`, `Dec 2`–`Dec 9`, `Hi 10`) by header name and preserves their source ordering. Regression fixtures now verify both that the 19-column univariate input resolves to exactly the ten decile portfolios and expected values, and that all 25 bivariate portfolios remain in source order.

A dedicated main-branch workflow was added in commit `e0066e9b742f6b4531c83a9515f25288ad2d5f8d`: `.github/workflows/zakamulin-7318318-ten-dataset.yml`. It compiles the data builder and implementation, runs both focused test modules, downloads the French daily panels through the registered cache builders, executes the complete ten-dataset / ten-variant run, and uploads the per-dataset CSV. The workflow result and historical performance output are still pending; the parser regression test has been authored but is not yet independently confirmed as passing in this environment.


The parser regression suite was extended on main (commit `a944ad6414369bf67d9ff76fd10125209257faaf`) with a synthetic 25-column bivariate archive fixture, checking all 25 portfolio labels and values survive in source order. This test has been added but has not yet been executed in this environment.


## Ten-dataset empirical results — 2026-11-29

Dedicated workflow: [run 46267584631](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46267584631), successful. Artifact: `zakamulin-7318318-ten-dataset-results` (90-day retention). The report gives arithmetic averages of the ten dataset-level metrics, not a single pooled time series.

| Main OOS, 1990–2025 | CAGR | Sharpe | MaxDD |
|---|---:|---:|---:|
| Buy-and-hold | 11.33% | 0.578 | -53.10% |
| Buy-and-hold + vol timing | 8.07% | 0.606 | -19.80% |
| Market Momentum long-only | 11.05% | 0.669 | -31.40% |
| Market Momentum long-only + vol timing | 7.99% | 0.657 | -19.95% |
| Own Momentum long-only | 9.44% | 0.630 | -21.98% |
| Own Momentum long-only + vol timing | 7.21% | 0.626 | -14.53% |
| Own Momentum long-short | 6.50% | 0.345 | -39.89% |
| Own Momentum long-short + vol timing | 6.15% | 0.476 | -17.76% |
| Market Momentum long-short | 9.66% | 0.484 | -48.74% |
| Market Momentum long-short + vol timing | 7.71% | 0.565 | -26.50% |

Full-sample robustness (July 1963–December 2025) arithmetic averages: buy-and-hold 11.84% CAGR / 0.498 Sharpe / -53.10% MaxDD; Market Momentum long-only 11.29% / 0.558 / -31.82%; Own Momentum long-only 10.52% / 0.542 / -27.60%; Own Momentum long-only + vol timing 8.61% / 0.489 / -21.01%.

Interpretation: the own-signal long-only variant does **not** beat buy-and-hold on CAGR, but substantially reduces drawdown and improves Sharpe in the main OOS window. The common Market Momentum long-only variant is closer to buy-and-hold CAGR, with higher Sharpe and materially lower drawdown. Volatility scaling further reduces drawdown, but at a meaningful CAGR cost. The long-short variants are weaker on the ten-universe average. These are useful portfolio-allocation adaptations, not evidence that the paper's own long-short TSMOM premium transfers cleanly to all ten U.S. characteristic portfolios.

Important limits: the reported summary is an arithmetic average of per-dataset metrics; it is not a pooled investable portfolio. No trading costs, market impact, borrow fees, or capacity constraints are included. CAGR/MaxDD are library diagnostics, not the paper's primary metrics. Six-factor alpha values are included in the artifact, but no alpha significance tests are reported here. Keep the implementation in the research sandbox pending cost-aware tests and independent replication.
