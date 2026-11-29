# Neely, Rapach, Tu & Zhou (2014) — PC-TECH sandbox rule sheet

**Paper:** Christopher J. Neely, David E. Rapach, Jun Tu & Guofu Zhou (2014), “Forecasting the Equity Risk Premium: The Role of Technical Indicators,” *Management Science* 60(7), 1772–1791. DOI: 10.1287/mnsc.2013.1838. The Federal Reserve working-paper version is 2010-008H (revised Aug 2013).

Sources: [Federal Reserve working-paper PDF](https://files.stlouisfed.org/files/htdocs/wp/2010/2010-008.pdf); [INFORMS article](https://doi.org/10.1287/mnsc.2013.1838).

## Implementation status

**Sandbox reconstruction of PC-TECH, not a numerical replication.** The paper's sample is Dec 1950–Dec 2011 and uses S&P 500 total returns, Google Finance monthly volume, and historical predictor data. This sandbox uses Yahoo SPY adjusted close and volume from 1993 onward, plus a monthly TB3MS proxy. The initial 15-year estimation period therefore leaves a much shorter OOS period beginning around 2008/2009.

PC-ECON and PC-ALL are not implemented in this first pass. The original macro panel includes valuation ratios, issuance, rates, spreads and inflation; the complete vintage-correct set has not yet been assembled. Do not substitute a reduced FRED-MD panel and call it PC-ALL.

## Rules extracted

### Fourteen technical predictors

- MA(s,l): 1 when the s-month simple moving average of the S&P 500 price is at least the l-month average; s ∈ {1,2,3}, l ∈ {9,12}. (Equations 2–3)
- MOM(m): 1 when P_t ≥ P_(t-m); m ∈ {9,12}. (Equation 4 and Tables 2/4)
- VOL(s,l): OBV_t = sum(VOL_k × D_k), where D_k = +1 if price change is nonnegative and −1 otherwise. Signal is 1 when its s-month average is at least its l-month average; s ∈ {1,2,3}, l ∈ {9,12}. (Equations 5–7)

A figure caption appears to label MOM(6), while the equation and portfolio tables specify MOM(9). The implementation follows the equation and Tables 2/4 (MOM(9), MOM(12)) and records the discrepancy.

### PC-TECH forecast

- Standardize the 14 binary indicators and extract principal components.
- Forecast next month's log equity premium using OLS on the first K PCs.
- In-sample adjusted R² selects K=1 for PC-TECH. The recursive OOS procedure selects K by adjusted R² using information available through the current month; this implementation searches K=1..3.
- Initial estimation: Dec 1950–Dec 1965; OOS forecasts begin Jan 1966.
- At month t, PCA uses indicators through t. OLS pairs factor F_(s−1) with realized excess return r_s through month t. Forecast is for t+1. This prevents lookahead.
- Benchmark: expanding historical-average forecast.

### Portfolio sizing

At month-end t, next-month equity weight is w_t = (1/gamma) × (forecast simple equity premium / forecast variance), gamma=5. Variance uses a five-year moving window of monthly equity-premium returns. Constrain w_t to [0,1.5]; residual 1−w_t is allocated to risk-free bills. The paper evaluates 50 bp proportional transaction costs.

The sandbox uses expm1(forecast log excess return) as the simple-premium forecast, TB3MS/1200 as a monthly simple cash-return approximation, 50 bp AlgoResult fees, and close-of-month decisions with next-session execution.

## Published reference results (Jan 1966–Dec 2011)

- PC-TECH OOS R²: 0.65%.
- PC-TECH CER gain: 2.49% annualized before costs; 2.15% after 50 bp costs.
- Monthly Sharpe: 0.10.
- Relative monthly turnover: 3.58× the historical-average strategy.
- PC-ALL is stronger (OOS R² 1.79%, net CER gain 4.12%, monthly Sharpe 0.16), but requires the full macro predictor panel and is not implemented here.

These are author-reported targets, not results from this sandbox.

## Deviations / open validation

1. SPY replaces the S&P 500 index and starts in 1993.
2. SPY trading volume is not the paper's Google Finance index-volume series.
3. TB3MS/1200 approximates the monthly risk-free bill return.
4. The first OOS period is much later than the paper's 1966 start.
5. PC-TECH is isolated from macro predictors; PC-ALL is not claimed.

## Files

- Strategy: `research/sandbox/sandbox_strategy_neely_2014.py`
- Data builder: `research/sandbox/prepare_neely_2014_data.py`
- Tests: `tests/test_neely_2014_sandbox.py`
- Generated cache: `research/sandbox/data/neely_2014_spy_daily.csv` (not committed)

Focused tests cover signal count/definitions, warmup, forecast causality, weight bounds, and next-session execution. No backtest metrics are claimed until the tests and proxy workflow run successfully.
