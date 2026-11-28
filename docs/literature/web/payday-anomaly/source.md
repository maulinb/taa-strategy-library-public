# Source — Payday Anomaly (Ma & Pratt, via Quantpedia)

- **Source paper:** Ma, Aixin and Pratt, William Robert: "Payday
  Anomaly" (SSRN). Abstract: abnormal returns exist in the middle
  of the month; the 16th day statistically and economically
  outperforms all other calendar days except the 1st and 2nd. As
  institutions transition into bi-weekly pay schedules, the
  mid-month payday anomaly becomes less prominent.
- **Quantpedia strategy page:** https://quantpedia.com/strategies/payday-anomaly
  (read in full 2026-10-27; rule + source-paper performance table
  are in text).
- **Related Quantpedia articles:** "Case study – How to use
  Quantpedia" (composite of 4 calendar anomalies with trend
  filter: 7.47% p.a., MaxDD 10%) and "Calendar / Seasonal Trading
  and Momentum Factor" (buy SPY at close on the 15th, sell at
  close the next day).
- **Status:** not in the library before this build (grep for
  "payday" / "tax day" across root + sandbox + REJECTED.md found
  nothing). No login gate on the strategy page.

## Claims captured (Quantpedia strategy page, text)

- Rule: "Simply, buy and hold the index during the 16th day in
  the month during each month of the year." Universe: S&P 500.
- Source-paper performance, backtest 1980–2010: indicative
  performance 2.57% (annualised mean return 0.214% from Table 4,
  Panel B); estimated volatility 4.31% (from t-stat 3.07);
  maximum drawdown −12.06% (not stated); Sharpe ratio 0.6.
- 16th-day mean return significantly above other days: t = 2.62,
  p = 0.01 (1950s–2010s); t = 3.07, p = 0.00 (1980s–2010s).
- The 16th rose in rank monotonically every decade from the 1950s
  through the 2000s; reduced prominence in the 2010s.
- Mechanism: semi-monthly paychecks on the 15th; retirement
  contributions reach institutions at end of day and are invested
  on the 16th.
- Not a hedge: long-only equity timing, not suitable as a
  bear-market hedge.

## Implementation built from this source

`sandbox_strategy_payday.py` — 2 modes (plain 16th; 200-day-SMA
trend-filtered). Validation vs published: per-event mean +0.206% /
+0.215% vs +0.214% (matched); annualised 1.73% vs 2.57% (gap =
paper annualises x12 but only ~8.4 tradable 16ths/year).
Verdict: PARTIAL. See `docs/specs/payday.md`.
