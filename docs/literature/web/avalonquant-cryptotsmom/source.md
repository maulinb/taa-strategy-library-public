# Crypto Time-Series Momentum with Dynamic Volatility Targeting — AvalonQuant

- **URL:** https://avalonquant.com/blog/2026/10/i-backtested-crypto-time-series-momentum-with-dynamic-volatility-targeting-heres-what-happened.html
- **Capture date:** 2026-10-20
- **Published:** 2026-10-07 (page metadata: 2026-10-07T01:53:57+00:00; updated 2026-10-11)
- **Author/site:** AvalonQuant (independent quant research platform, avalonquant.com)
- **Type:** Practitioner backtest briefing (web article). Adapts Liu & Tsyvinski
  (2021), "Risks and Returns of Cryptocurrency", Rev. Financial Studies
  (doi:10.1093/rfs/hhaa113, linked on the page as the original paper).
- **Implementation:** research/sandbox/sandbox_strategy_cryptotsmom.py
  (LABELED SPOT APPROXIMATION — see that file's SOURCE section).

## Claims (from the page)

1. **Headline result (2019-10-12 → 2026-10-05):** CAGR **29.1%**, Sharpe
   **0.93**, MaxDD **−29.2%**, total return **+493.9%** ($10,000 → $59,392).
   No leverage (1x). Risk tier: "Aggressive tier · Steady compounder".
2. **Universe:** point-in-time **top 20 USDT-M perpetuals by trailing 30-day
   dollar volume**, chosen from every perpetual listed on that date,
   **including ones later delisted**. Price data: Binance USDT-M perpetual
   futures, daily bars, funding cost applied.
3. **Rule (weekly):** "Once a week, each coin gets two trend votes from its
   7-day and 28-day returns (+1 if positive, −1 otherwise). Coins whose
   average vote is positive are held long, weighted by the inverse of their
   30-day volatility, with total exposure capped at 1x; when no coin
   qualifies, the portfolio sits in cash. There is no leverage and no
   shorting."
4. **Execution/costs:** "Signals use completed daily closes, and trades are
   assumed to fill at the next day's open, with a **0.10% cost on every
   trade** and the actual historical funding payments."
5. **Yearly returns:** 2019 −6.1%, 2020 +48.5%, 2021 +205.9%, 2022 −18.5%,
   2023 +45.4%, 2024 +35.2%, 2025 +0.9%, 2026 −13.9% (partial year).
6. **Out-of-sample (2022-12-31 → 2026-10-05):** 15.3%/yr, MaxDD −29.2%
   (return/drawdown 0.523) vs Bitcoin 54.9% / −53.0% (1.036) — the strategy
   lagged the benchmark risk-adjusted out of sample.
7. **Bear-market episodes:** 2020 Feb–Mar −18.3% (Bitcoin −54.0%);
   calendar 2022 −23.9% drawdown figure quoted (Bitcoin −66.9%).
8. **Disclosed weaknesses (the page's own audits):** deflated Sharpe ratio
   **0.52** at 0.95 confidence — below threshold, so "the backtest result
   may be luck and cannot be ruled out as such"; the steady-compounder
   criterion was finalized after earlier screening results were seen, so
   selection bias cannot be ruled out; not forward-verified (paper-trading
   record still in progress); "cannot be deployed with live capital today".
9. **Steady-compounder framing:** vs a 28% Bitcoin / 72% cash mix scaled to
   the same −29.2% worst drop, which made 16.4%/yr over the same window.
10. **Named failure regimes:** choppy/sideways markets (weekly 7d/28d votes
    flip back and forth, paying costs to exit/re-enter just before
    reversals) and rapid V-shaped rebounds (cash position lags the bounce).

## Files in this folder

- `source.md` — this file.
- `page_text.md` — full text copy of the article (extracted from the page
  HTML, captured 2026-10-20).
- `page.html` — raw page HTML as fetched 2026-10-20.
- `paper-page.pdf` — full-page PDF rendered from the captured HTML via
  LibreOffice headless (2026-10-20); a rendering of the capture, not a
  print-service PDF.

## Capture notes

- The article is an AvalonQuant blog briefing, not a Substack post.
- Methodology details beyond the article text live at
  avalonquant.com/methodology (linked from the page; not captured here).
