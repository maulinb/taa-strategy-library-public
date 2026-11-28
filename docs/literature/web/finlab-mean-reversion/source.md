# FinLab — Short-Term Mean Reversion Trading Strategy Backtest

- **URL:** https://finlab.finance/en/blog/us-mean-reversion-strategy
- **Captured:** 2026-11-14 (page text via text fetch; article last updated 2026-10-31)
- **Author:** FinLab Quant Research (reviewed by a quantitative researcher)
- **Published:** 2026-06-26; updated 2026-10-31; backtest window 2016-05-02 to 2026-10-26; benchmark QQQ total return
- **Family:** strategy #02 of the ten-strategy family compared at https://finlab.finance/en/blog/us-quant-trading-strategies (finlab 2.2.20)

## Strategy (as published)

Three layers, applied monthly with a single holding at all times:

1. **Regime filter:** risk-on when QQQ closes above its 200-day moving average **AND** its 6-month (126-day) return is positive. Risk-on covered 77.4% of trading days since May 2016.
2. **Reversal rule:** in risk-on, hold whichever of TQQQ or TECL **lagged** over the last 3 trading days.
3. **Defensive sleeve:** in risk-off, hold the strongest of IEF, GLD, or SHY by 3-month-minus-1-month momentum.

Execution (shared family engine): monthly rebalance, one position, an 8% intramonth touched stop on the leveraged leg (`sim(position, resample="M", position_limit=1, stop_loss=0.08, touched_exit=True, trade_at_price="close")`). Signals are taken at the month-end close and filled at the next trading day's close (e.g. signal 2025-11-28, entry 2025-12-01). No transaction costs in the default run (finlab US defaults: zero commission, zero tax); the cost check charges 0.1% per side. Stop-losses exit the same day, at the 8% level or worse when the price gaps through it.

## Published results (2016-05-02 → 2026-10-26)

| Metric | This strategy | QQQ (buy & hold) | SPY (buy & hold) | TQQQ (naive hold) |
|---|---|---|---|---|
| CAGR | 51.9% | 20.7% | 15.1% | 40.6% |
| Monthly Sharpe | 1.30 | 1.09 | 1.01 | 0.87 |
| Monthly Sortino | 4.00 | 1.75 | 1.45 | 1.46 |
| Max drawdown | −27.8% | −35.1% | −33.7% | −81.7% |
| Annualized volatility | 34.1% | 22.0% | 17.5% | 65.2% |

$1 → ~$80 (QQQ ~7.2×, SPY ~4.4×, naive TQQQ ~$35). Monthly Sharpe with a 2% risk-free rate: 1.24. Research (May 2016–2021): 63.3% / 1.62 / −26.2% (QQQ 27.2%). Out-of-sample (2022–present): 39.6% / 1.04 / −27.8% (QQQ 13.3% / 0.82). Family-highest CAGR of the ten.

**Event study** (95 risk-on month-ends): 3-day laggard +4.18% vs leader +3.51% vs QQQ +1.49% avg next month; spread +0.67pp/mo, t-stat 1.25 (below significance). Laggard beat leader in 55.8% of risk-on months, positive next month 61.1% of the time. The article's own conclusion: "the regime engine does most of the work"; the reversal tilt is a modest layer on top.

**Robustness (all three checks PASSED):** 9/9 neighbouring parameters beat QQQ (laggard lookback 2/3/4 days × QQQ trend average 150/200/250 days; daily Sharpe vs QQQ 0.95; the 4-day variants only just beat QQQ at 0.96–1.02); both halves beat QQQ (first 1.62 vs 1.20, second 1.13 vs 0.71, daily Sharpe); 0.1% per-side costs give CAGR 49.7% and daily Sharpe 1.34 vs QQQ 0.95.

**Holding shares** (share of trading days): TECL 37.8%, TQQQ 35.8%, GLD 12.1%, SHY 6.5%, IEF 3.9%, cash 3.9%. Turnover ~6.4×/yr, 107 trades.

**Worst drawdown** (−27.8%, Dec 10 2025 → Apr 29 2026) came while QQQ was RISING (+5.7%): two 8% stop-outs on TECL plus a risk-off reading that kept the book in gold through April while QQQ recovered. Regained the previous high May 26 2026.

**What changed since the June version:** the Oct 2026 data refresh (FinLab price corrections + finlab 2.2.20 stop-costing change) cut the headline CAGR from 67.4% to 51.9% (−15.5pp, the LARGEST drop in the family). Every family CAGR fell; no parameters were changed to bring figures back over the line.

**Academic grounding (cited by the article):** Jegadeesh (1990); Lehmann (1990); Da, Liu & Schaumburg (2014) — reversal profits as compensation for absorbing temporary order-flow imbalances (liquidity provision).

## Files

- `page-text.md` — full article text as fetched 2026-11-14 (figures are linked, not embedded; see the image URLs at the end of that file)
- `source.md` — this file
- `data.csv` — NOT captured (see gap below)
- `paper-page.pdf` — NOT captured (see gap below)

## Gaps (recorded, not hidden)

- **No `paper-page.pdf`:** no headless PDF tool is available in this environment (no Chromium / wkhtmltopdf / WeasyPrint / pandoc), so no full-page PDF could be produced. Same recorded gap as the trendvoltarget / prometheustrend / sadekoom promotions. A browser-capable pass can print the article page to PDF and add it here.
- **No `data.csv`:** the author's downloadable daily equity curves (https://finlab.finance/blog/us-mean-reversion-strategy/data.csv — columns date, strategy, QQQ, SPY, TQQQ_naive; 2016-05-02 → 2026-10-26) were read during the sandbox build (2026-11-14) and the month-end values used for validation are embedded in `strategy_finlabmeanrev.py` as `AUTHOR_MONTH_ENDS`, but the file itself was not saved to disk. A browser-capable pass can download it (5,382 lines) and add it here as `data.csv`.
