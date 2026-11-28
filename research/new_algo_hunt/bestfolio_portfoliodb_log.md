# BestFolio / PortfolioDB New-Strategy Hunt Log

Running log of sweeps for new strategy cards / leaderboard portfolios not yet
in the library. Newest entries first.

---

## 2026-10-11 sweep (subagent)

**Sources checked:**
- BestFolio strategies page (https://bestfolio.app/strategies — 101 strategies, 190 variants; "New Research" last-90-days section)
- BestFolio blog: "Five Momentum Strategies, One Backtested to 1928" (Sep 2026), TAA Scoreboard Aug 2026
- PortfolioDB changelog (https://portfoliodb.com/changelog) — no new portfolios since July 2026

### BUILT (1)

**Split-Lookback Momentum Pair** (BestFolio Research, 2026)
- File: `strategy_splitlookback.py` (mode: `splitlookback_standard`)
- Rules (from BestFolio blog, fully published): 50/50 capital split; slow half
  picks the 12m-momentum winner, fast half picks the mean(1/3/6m) winner, from
  a 6-asset menu (three equity funds, gold, long Treasuries, TIPS); a half
  whose winner has negative momentum sits in BIL. Monthly rebalance.
- Assumptions (labeled reconstruction): equity trio = SPY/EFA/EEM (card says
  only "three equity funds"; matches BestFolio house style); fast signal =
  mean of 1/3/6m returns; cash fallback = absolute momentum < 0.
- Results: **ours 7.57% CAGR / 0.46 Sharpe / -28.09% MaxDD (2005-12→2026-10-09,
  real-ETF data only)** vs BestFolio 12.0% / 0.87 / -28.8% (1986→2026-09-30,
  pre-ETF proxy chain). MaxDD matches closely; CAGR/Sharpe trail because our
  window excludes the 1986–2007 proxy-era bull run and starts just before the
  GFC. Sanity: 47.4% of months the clocks agree (concentrated), 6.2% of months
  at least one half in cash; zero NaN weights; daily weights sum to 0/1.
- Docs: 7-section docstring; LITERATURE.md row; paper_algorithm_map.csv row
  (appended surgically, 657 rows); covered_strategy_files.txt +
  covered_algorithms.txt updated.

### VERIFIED ALREADY COVERED (no action)

- Multi-Asset Momentum (Zambrano & Rizzolo, SSRN 4199648) → `strategy_zambranomomentum.py`
- TQQQ/QQQ 200MA Band (+4%/-3%) → `strategy_tqqqband.py`
- Tactical Permanent Portfolio (ReSolve, PortfolioDB) → `strategy_tacticalpp.py`
- Piard Annual Seasonality (published Oct 11, 2026) → `strategy_piardseasonality.py`
- Faber Tactical Yield (published Oct 11, 2026) → `strategy_tacticalyield.py`
- Defensive Rotation (Oct 7, 2026), FAA (Sep 25, 2026), VIX Adaptive, Five-Asset,
  Chimeric, AWEA, HAA Gold / HAA Leveraged 2x Gold, Permanent Portfolio (Lequeux),
  Triplet SmartLeverage 1.5x, Trinity, TQQQ Quadrant Stack, Permanent Portfolio
  (Gave), Inflation Compass, HAA-Simple Leveraged 2x → all in covered list
- PortfolioDB: newest tactical additions (Volatility-Weighted Global Momentum,
  Ben Felix Model Portfolio – Timing, Warren Buffett 90/10, JL Collins Wealth
  Preservation, Paul Merriman 4-Fund) all covered (Jul 2026 changelog or earlier)

### SKIPPED — rules not public (log per policy)

- **Low Initiative LETF V2 (Dual SMA + TIP)** (BestFolio, r/LETFs u/Low-Initiative-1327):
  only name + "Dual SMA + TIP" descriptor known; full rules behind Pro gate.
- **4-3-2-1 Dragon** (BestFolio, "Community Research", "4-3-2-1 Capital Efficient"
  variant): exact allocation not published; appears to be a capital-efficient
  Dragon Portfolio implementation. Static — would go in portfolios.py if rules surface.
- **ADM SmartStack (Gold+MF)** / **EAA Golden Offensive** / **KISS 70/30 SmartLeverage** /
  **VIX Shield Leveraged**: variant names only; construction rules not published.
- **CDM** ("Classic dual momentum", Aug 2026 scoreboard): unclear what this denotes;
  possibly a BestFolio internal label. No rule page found.
- **Dynamic Macro Allocation (Sadek)**: rules NOT public (withheld-rules card) — skip per policy.

### COMING SOON (re-check after launch)

- **Verdad Countercyclical** (scheduled end of Oct 2026): credit spread + Treasury
  yield curve pick Growth/Inflation/Slowdown mix; 200-day trend filter to Treasuries.
- **Holy Grail Dual Momentum (Schwoerer)** (scheduled end of Oct 2026): dual momentum
  across ten global funds; Schwoerer version holds cash on risk-off, Hentea original
  holds long Treasuries.

---

## Coverage ledger

- covered_strategy_files.txt: 323 stems (was 322; +splitlookback)
- covered_algorithms.txt: 123 mappings (was 122)
- paper_algorithm_map.csv: 657 rows (was 656)
