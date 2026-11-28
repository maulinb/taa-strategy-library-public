# Trinity As Published (Faber, via BestFolio) — source record

- **Strategy page:** https://bestfolio.app/strategies/trinity-as-published
- **White paper:** Faber, "The Trinity Portfolio" (2016), https://mebfaber.com/wp-content/uploads/2017/10/Trinity_WP_122816_A.pdf
- **Weights source:** Faber podcast Episode #15, mebfaber.com, 2016-08-19 (weights read aloud by Faber)
- **Captured:** 2026-10-27 (page text; weights table and Signals tab NOT retrievable — see Retrieval note below)
- **Listed in:** BestFolio, "8 New Strategies for November, Plus 5 From October", https://bestfolio.app/blog/seven-new-strategies-november-2026 (2026-10-26).

## Rules + claims (verified against the retrieved page and podcast)

- 10 funds: SPY, EFA, EEM, LQD, TLT, BWX, TIP, DBC, GLD, VNQ (BestFolio stand-in list confirms the first 8; DBC/GLD are the only sensible commodities/gold funds).
- Static half (50%): Faber's global market portfolio weights as read aloud on the podcast: US stocks 18%, foreign stocks 18% (13.5% developed + 4.5% EM), corporate bonds 20%, 30-year bonds 14%, foreign bonds 15%, TIPS 2%, commodities 5%, gold 5%, REITs 5% — sums to 102% ("I'm rounding there"), normalized proportionally (labeled D1). Reset each December.
- Dynamic half (50%): monthly, rank all 10 funds by the average of their 1/3/6/12-month returns, take the top 5; each selected fund is held only if its close is above its 10-month SMA, otherwise that 10% sleeve goes to T-bills (BIL).
- Faber's value/momentum tilts on the stock funds are OMITTED — index funds cannot copy them; BestFolio credits them ~2pp/yr (labeled D2).
- Published numbers (BestFolio): 8.9% CAGR / 0.77 Sharpe / −21.5% MaxDD from Oct 1987 (full backtest 8.86%, −21.52%, 1987-10-30 → 2026-10-26). Faber's full version with tilts: 13.7%/yr, 1973–2015.

## Retrieval note (2026-10-27)

The BestFolio page's weights table did not render in the text fetch and the Signals tab is JS-rendered — both NOT retrievable in this session; no full-page PDF of the BestFolio page could be produced from this environment (no live browser / headless Chromium available to this worker). The Faber white-paper PDF was fetched (1,521 lines) but its weights table is in figures/images, not extractable text — hence the podcast weights above. The retrieved page text is saved in `page-text.md` in this folder.

The 1987–2008 portion of the published backtest uses simulated/index histories for funds that did not exist yet (BWX 2007, TIP 2003, VNQ 2004, EEM 2003). The build uses live funds only from ~2008-10: ours 7.72%/0.970/−14.22% vs published 8.9%/0.77/−21.5%. See the strategy file's SOURCE section.
