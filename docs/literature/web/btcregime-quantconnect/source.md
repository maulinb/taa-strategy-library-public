# Bitcoin Regime Signal for Growth Equities — QuantConnect Research

- **URL:** https://www.quantconnect.com/research/21195/bitcoin-regime-signal-for-growth-equities/
- **Capture date:** 2026-10-19
- **Author/poster:** Derek Melchin (per heatmap image filename `derek-melchin_1786468450.jpg`)
- **Type:** QuantConnect Research article (practitioner research, ~Aug 21, 2026 per sweep brief)

## Claims (verbatim-in-spirit, from the page)

1. **Rule:** Hold Invesco QQQ Trust (QQQ) only while Bitcoin trades above its
   50-day simple moving average AND has positive 20-day momentum (20-day rate
   of change > 0). If EITHER condition fails, rotate 100% into iShares 1-3 Year
   Treasury Bond ETF (SHY). BTC is signal-only — never held. "The algorithm
   trades these two US Equity ETFs but makes its trading decisions based purely
   on Bitcoin's price movements."
2. **Evaluation cadence:** The trading rule is evaluated only at the start of
   each week (8 AM ET, first trading day), "to reduce churn" — NOT daily.
3. **Window:** Backtested January 2014 → August 2026 (~3 Bitcoin epochs;
   Bitfinex BTCUSD feed).
4. **Headline result:** Strategy Sharpe **0.838** vs SPY buy-and-hold **0.564**
   vs QQQ buy-and-hold **0.682** over the same period. "The strategy
   outperformed the benchmarks" on risk-adjusted terms.
5. **Robustness grid:** SMA 30–70 (step 10) × ROC 10–30 (step 5), 25 combos:
   25/25 (100%) beat SPY Sharpe; 23/25 (92%) beat QQQ Sharpe. Default (50, 20)
   chosen as the heatmap's center of mass, not the best cell. Grid median
   Sharpe 0.812. Strongest 50-day-column cells: 0.895 (10d ROC), 0.898 (30d
   ROC), trough 0.747 (25d ROC); 70-day SMA column lowest (0.629–0.76).
6. **Named residual risk:** A Crypto-specific shock (exchange failure,
   regulatory crackdown) driving BTC into a downtrend while Equities stay
   healthy → portfolio exits QQQ for non-Equity reasons.
7. **Background citations:** Faber (2007) trend rule; Liu & Tsyvinski (2021)
   Bitcoin time-series momentum; Iyer (2022, IMF) BTC→Equity spillovers
   (~14–18% of Equity vol variation, ~17% S&P 500).

## Files in this folder

- `source.md` — this file.
- `page_text.md` — full text copy of the research page (captured 2026-10-19).
- `heatmap.jpg` — the parameter-sensitivity Sharpe heatmap from the page
  (the red circle marks the chosen (50, 20) default).

## Capture notes

- Full-page PDF capture (`paper-page.pdf` per the web-literature rule) was
  NOT available in this environment (no live-browser PDF tool); the page text
  is preserved instead. Recorded here rather than silently omitted.
- QC backtest print code on the page: `self.sma(btc, 50)`, `self.roc(btc, 20)`,
  scheduled `week_start` at 8 AM ET, `set_holdings(qqq if btc.price >
  btc.sma.current.value and btc.roc.current.value > 0 else shy, 1, True)`.
