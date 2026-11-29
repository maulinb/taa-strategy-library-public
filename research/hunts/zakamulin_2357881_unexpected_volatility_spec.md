# Zakamulin (2014) — Unexpected-volatility allocation

## Source and evidence grade

Valeriy Zakamulin, “Dynamic Asset Allocation Strategies Based on Unexpected Volatility,” *The Journal of Alternative Investments* 16(4), 37–50 (2014), DOI 10.3905/jai.2014.16.4.037; SSRN 2357881.

The SSRN record says the article is not available for download. The University of Agder author page links a research-archive record, but its handle redirects to an inaccessible NVA record. The original article's full text and source data/code have not yet been obtained. This is not a full paper replication.

## Rule supported by the CFA digest

The digest describes two active policies:
1. Continuous policy anchored at 50% equity when unexpected volatility is at its historical mean. A +1 SD surprise maps to 16% equity and a -1 SD surprise maps to 84% equity. The implemented linear mapping is clip(0.50 - 0.34*z, 0, 1).
2. Switching policy: 100% equity when unexpected volatility is below its historical mean, otherwise 100% cash.

The economic direction differs from ordinary inverse-volatility targeting: reduce equity after a positive unexpected-volatility shock, and increase it after a negative surprise.

## Implemented variants

- linear: CFA-digest linear rule.
- switch: CFA-digest all-equity/all-cash rule.
- normal_cdf: related reconstruction documented in a 2015 University of Agder master's thesis supervised by Zakamulin; not asserted to be the original article's exact formula.

## Explicit proxy / limitations

- Daily SPY/BIL prices from existing data/taa_prices.csv.
- Monthly realized volatility is sqrt(sum of daily squared returns), annualized by sqrt(12).
- Expected volatility is a 60-month trailing mean of realized monthly volatility, not the original paper's verified forecast estimator. Unexpected volatility is realized minus expected.
- Historical mean/standard deviation used to map surprise into weights are rolling 60-month estimates; all estimates exclude the current month.
- Month-t signals are applied to month t+1 returns. 5bp one-way cost is charged on changes in equity weight.
- This is an investable SPY/BIL adaptation, not the article's exact universe, forecasting model, or reported backtest.

## Validation status

Tests cover unexpected-volatility arithmetic, realized-volatility construction, bounded weights, future-perturbation causality, current-month exclusion, and next-month execution. Tests are committed but not run. Do not report performance until local/CI test and backtest outputs are captured.

## Sources

- SSRN abstract: https://ssrn.com/abstract=2357881
- CFA Institute digest: https://rpc.cfainstitute.org/research/cfa-digest/2014/07/dynamic-asset-allocation-strategies-based-on-unexpected-volatility-digest-summary
- University of Agder 2015 thesis (secondary implementation details): https://uia.brage.unit.no/uia-xmlui/bitstream/handle/11250/298708/David%20Borkner%20Grimsrud.pdf?sequence=1
