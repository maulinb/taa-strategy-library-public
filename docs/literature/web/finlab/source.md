# FinLab — ETF Rotation Strategy Backtest: One Risk-On/Risk-Off Signal, Two Leverage Levels

- **URL:** https://finlab.finance/en/blog/us-etf-rotation-strategy
- **Captured:** 2026-10-18
- **Author:** FinLab Quant Research (reviewed by a quantitative researcher)
- **Published:** 2026-06-24; backtest window 2016-06 to 2026-06; benchmark QQQ total return

## Strategy (as published)

**Regime signal** (read entirely from QQQ, checked at monthly rebalance):
- Risk-on when QQQ closes above its 200-day moving average **AND** its trailing
  126-day return is positive; risk-off otherwise.

**Conservative (2x):**
- Risk-on: rank QLD (2x Nasdaq-100) vs SSO (2x S&P 500) by 126-day return; hold
  both (top 2 of 2 → effectively 50/50).
- Risk-off: rank IEF / GLD / SHY by 3-month-minus-1-month momentum; hold the
  single strongest.
- 6% touched stop on the held ETF.

**Aggressive (3x):**
- Risk-on: rank TQQQ (3x Nasdaq-100) vs TECL (3x technology) by
  3-month-minus-1-month momentum; hold the single strongest.
- Risk-off: same defensive sleeve as conservative.
- 10% touched stop on the held ETF.

Monthly rebalance at the close. Transaction costs not modeled. Leverage decay is
in the price series (real leveraged ETF data).

## Published results (2016-06-01 → 2026-06-12)

| Metric | Conservative | Aggressive | QQQ | SPY |
|---|---|---|---|---|
| CAGR | 30.5% | 55.1% | 20.6% | 13.4% |
| MaxDD | −17.9% | −29.3% | −35.6% | −34.1% |
| Monthly Sharpe | 1.38 | 1.33 | 1.11 | 0.90 |
| Monthly Sortino | 3.31 | 3.29 | 1.75 | 1.27 |

Out-of-sample (2022–present, calibrated on 2016–2021): conservative 27.4%/1.45,
aggressive 57.8%/1.47, QQQ 14.1%/0.84.

Key insight from the article: the signal does NOT predict lower returns in
risk-off months (risk-off next-month QQQ return was actually higher, 24.7% vs
19.1% ann.). It predicts volatility (26.6% vs 15.6%), which is what makes
leveraged-ETF compounding survivable.

## Files
- `finlab_us_etf_rotation_strategy.html` — full page copy
- Strategy code + data.csv available for download on the page (not captured;
  rules above are complete for replication)
