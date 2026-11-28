# Source record — TQQQ/BTAL anti-beta pair

Captured: 2026-10-22 (sandbox worker, daily research sweep, portfolio-aggregator lanes).
Sandbox build: `research/sandbox/sandbox_strategy_tqqqbtal.py`
(modes `tqqqbtal_annual`, `tqqqbtal_tqxre`).

## 1. Original 2-ETF rule (EXACT — the verified replication)

- Author: Algomatic Trading Database (Substack newsletter).
- Article: "Strategy #2: This Simple 2-ETF Strategy Has Outperformed the
  Nasdaq for 13 Years"
- URL: https://algomatictrading.substack.com/p/this-simple-2-etf-strategy-has-outperformed
- Published: 2025-05-07.
- Concept origin: a chart posted by @thechartist on X; backtests run by
  the author on PortfolioVisualizer (total return).
- Rules (verbatim): 67% BTAL (AGFiQ U.S. Market Neutral Anti-Beta ETF) +
  33% TQQQ (3x Nasdaq 100); "once a year, first trading day of January
  I restore those weights."
- Published numbers (verbatim, 2012–2025):
  - Annual rebalance:    19.57% CAGR / −15.72% MaxDD / 1.14 Sharpe
    ("8 of 13 years beat the Nasdaq")
  - Quarterly rebalance: 17.28% CAGR / −23.45% MaxDD / 1.06 Sharpe
  - Monthly rebalance:   16.24% CAGR / −25.09% MaxDD / 1.03 Sharpe
- Footnote in article: "Backtests run on PortfolioVisualizer, January
  2012 - May 2025, total return series."
- Key mechanism claim (author): annual beats quarterly/monthly because
  BTAL spikes are lumpy (frequent rebalancing clips them) and TQQQ
  volatility decay is amplified by rebuying after pullbacks.

## 2. Re-engineered 5-ETF variant (LABELED RECONSTRUCTION)

- Author: TradeQuantiX ("Systematic Trading with TradeQuantiX" newsletter).
- Article: "Increasing Robustness & Smoothing Returns: Re-engineering
  The 2-ETF Trading Strategy"
- URL: https://www.tradequantixnewsletter.com/p/this-strategy-is-stable-during-adverse
- Published: 2025-06-17.
- Rules as published: universe QLD (2x Nasdaq, replaces TQQQ) + GLD +
  TLT + DBC + BTAL; volatility-based (equal-risk) position sizing;
  every asset EXCEPT BTAL is held only while its close is above its
  200-day moving average (BTAL always held as pure diversifier);
  signals evaluated weekly (every Monday); yearly rebalance built in
  as a fallback.
- Published numbers: NONE — article charts are image-only with no
  readable values. Claims are directional only (avoids TQQQ wipeout
  risk, diversifies across macro regimes, trend filter dodges
  2008/2022-style left tails).
- Gaps we labeled (see sandbox docstring A1–A4): vol window (we use
  60d), excluded-asset weight handling (re-normalize), weekly = first
  trading day of week, yearly reset subsumed by weekly signals.

## 3. Related (not built from)

- BestFolio strategy card "Carlson's Orthogonal Alpha (BTAL/QLD)" by
  Thomas Carlson — listed Sharpe 0.90 as of 2026-10-22 (related-strategy
  link on https://bestfolio.app/strategies/tqqq-trend). Card URL not
  indexed; signals Pro-gated. Same BTAL-as-orthogonal-alpha sleeve
  idea; no independent rule recovery attempted.

## Page copies

- `algomatic-2etf-page.md` — full text of the Algomatic article.
- `tradequantix-reengineered-page.md` — full text of the TradeQuantiX article.

## Outstanding

- RESOLVED 2026-10-22: full-page PDFs captured via live browser and archived
  here as `algomatic-page.pdf` (798 KB) and `tradequantix-page.pdf` (2.0 MB).
