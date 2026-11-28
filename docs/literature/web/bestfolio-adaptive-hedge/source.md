# Adaptive Hedge (Renevier, BestFolio) — source record

- **Strategy page:** https://bestfolio.app/strategies/adaptive-hedge
- **Title:** "Adaptive Hedge"
- **Author:** Renevier (BestFolio; original publication 2026-09-15)
- **Captured:** 2026-10-27 (page text; Signals tab NOT retrievable — see Retrieval note below)
- **Listed in:** BestFolio, "8 New Strategies for November, Plus 5 From October", https://bestfolio.app/blog/seven-new-strategies-november-2026 (2026-10-26): "a momentum strategy that always holds the two best-performing hedge funds, switching positions when a new hedge fund shows stronger momentum and the current hedge fund fails a trend test."

## Rules + claims (verbatim from the retrieved page)

- Universe: TLT, PDBC, GLDM, UUP, FXF, SH.
- Score: "mean of the 1/3/6/9/12-month returns".
- Hold: "top 2" at 50% each.
- Trend test: a held fund keeps its slot only while "at least 3 of the 5 lookback returns are positive"; a failing slot goes to T-bills.
- Incumbency: "an incumbent hedge keeps its place while it still ranks in the top 3".
- Published numbers: full history since 1973: 9.3%/yr, −32.0% MaxDD; since SH launch (Jun 21, 2006): 6.1%/yr, −32.0% MaxDD; blog: since 1983 ~6.4%/yr. No Sharpe or trade counts published.

## Retrieval note (2026-10-27)

The page's Signals tab and weights tables are JS-rendered and were NOT retrievable in this session; no full-page PDF could be produced from this environment (no live browser / headless Chromium available to this worker). The retrieved page text is saved in `page-text.md` in this folder.

The 1973/1983 windows use simulated pre-inception histories for all six funds and are not reproducible from live funds. The build uses live funds only (DBC stand-in for PDBC pre-2014-11; GLD for GLDM pre-2018-06; SH from inception) and validates against the "since SH launch" anchor on the overlapping window: ours 4.37%/0.424/−28.35% (2008-03–2026-10) vs published 6.1%/yr, −32.0%. See the strategy file's SOURCE section.
