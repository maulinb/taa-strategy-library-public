# Source: AvalonQuant — "Kaufman Efficiency Index Strategy" (backtest page)

- URL: https://avalonquant.com/strategies/kaufman-efficiency-index
- Re-run: 2026-10-10 (current code, past prices)
- Captured: 2026-10-24 (text fetch, Korean original; full-page PDF not capturable
  from this environment)

## Rule as published (not disclosed)

- One-line rule (translated): "Pick one leveraged equity ETF based on how smooth
  its price movement is (efficiency)." In non-bull markets hold one of bonds /
  gold / cash-like assets. Daily stop-loss / account-drawdown-cutoff risk controls.
- The page states verbatim that the specific decision rules and parameters are NOT
  disclosed (Korean: 구체적인 판단 규칙과 파라미터는 공개하지 않습니다).
- Other disclosed mechanics: signals from completed daily closes only; fills at the
  next trading day's open; positions marked at close; 0.25% one-way cost per
  buy/sell (~0.50% on full replacement); slippage/spreads not modeled; hold one
  3x ETF at a time, vol-scaled weight with a cap, no margin.
- Known limitations (site's own): the efficiency indicator does not look at
  direction, so a steadily falling stock can be picked; the ETF was picked
  directly; parameters were set on the same backtest period (in-sample tuned).

## Published numbers

- 2016-10-24 → 2026-10-05 (9.9y): CAGR +25.2%, Sharpe 0.86, MaxDD −48.3%,
  total +833.1% vs SPY +322.2%. Worst MaxDD of the site's six strategies.
- Deepest drawdown: Jan 2018 peak → Aug 2019 trough, −48.3% over ~19 months,
  recovered Feb 2020 (~25 months); SPY was +1.9% over the same span.
- Calendar years: 2017 +64.1% (best), 2018 −25.4% (worst, SPY −4.6%);
  losing years 2018, 2022; beat SPY in 5 of 9 full calendar years.
- Up days: captured 148% of SPY's upside; down days: took 143% of SPY's downside
  (leveraged amplification both ways).

## Disposition

REJECTED 2026-10-24 (practitioner lane): rules not published + in-sample
parameter fitting. See research/sandbox/REJECTED.md.
