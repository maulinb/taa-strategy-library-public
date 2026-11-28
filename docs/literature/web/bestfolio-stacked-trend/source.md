# Stacked Trend Allocator (r/LETFs, via BestFolio) — source record

- **Strategy page:** https://bestfolio.app/strategies/stacked-trend-allocator
- **Title:** "Stacked Trend Allocator"
- **Origin:** r/LETFs, Aug 2026 (per the BestFolio page); "Established Funds" default
- **Captured:** 2026-10-27 (page text; Signals tab NOT retrievable — see Retrieval note below)
- **Listed in:** BestFolio, "8 New Strategies for November, Plus 5 From October", https://bestfolio.app/blog/seven-new-strategies-november-2026 (2026-10-26).

## Rules + claims (verbatim from the retrieved page)

- Gates: each of SPY/GLD/IEF is ON if its close is above 1.03× its 200-day SMA, OFF if below 0.97× its 200-day SMA, unchanged otherwise.
- Holdings: 1 on → that fund alone; 2 on → stocks+gold = GDE, stocks+Treasuries = NTSX, gold+Treasuries = 50/50 GLD+IEF; 3 on → 50% NTSX + 50% GDE; 0 on → T-bills.
- Published numbers: 13.7% CAGR / 0.63 Sharpe / −45.1% MaxDD from 1973 (full backtest 13.53%, −45.08%, 1973-01-02 → 2026-10-26).

## Composites (verified against WisdomTree fund pages, 2026-10-27)

- GDE (WisdomTree Efficient Gold Plus Equity Strategy Fund, inception 2022-03-17) = 90% US large-cap equities + 90% gold futures (1.8× notional).
- NTSX (WisdomTree U.S. Efficient Core Fund, inception 2018-08-02) = 90% equities + 60% Treasury futures (1.5× notional).
- Composite proxies before launch: GDE ≈ 0.9×SPY + 0.9×GLD; NTSX ≈ 0.9×SPY + 0.6×IEF (total-return, monthly).

## Retrieval note (2026-10-27)

The page's Signals tab is JS-rendered and was NOT retrievable in this session; no full-page PDF could be produced from this environment (no live browser / headless Chromium available to this worker). The retrieved page text is saved in `page-text.md` in this folder.

The published −45.1% MaxDD is a March 1980 gold event and is unreproducible on any window starting after GLD's 2004 launch; the 1973–2004 portion uses simulated gold/Treasury histories. The build validates on live funds from 2005-09: live mode 13.35%/0.980/−28.60% vs published 13.7%/0.63/−45.1%. See the strategy file's SOURCE section.
