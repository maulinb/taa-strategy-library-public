# Practitioner-source hunt log

Running log for the practitioner-blogs/working-papers sweep (Philosophical
Economics, Alpha Architect, AQR, AllocateSmartly blog, Muscular Portfolios,
Leuthold/Ramsey, GestaltU/Hoffstein, working papers 2024-2026).

## 2026-10-11 — sweep 1 (Valeriy Zakamulin 2026 papers via Alpha Architect + CXO)

**Checked:**
- Alpha Architect TAA archive + "Rethinking Trend Following: Optimal
  Regime-Dependent Allocation" (2026-05-01) — NEW, built.
- CXO Advisory technical-trading category (2026 posts): "Regime-Optimal
  Trend Following" (2026-04-22, same Zakamulin paper); "Picking Industries
  According to Market State" (2026-06-29, Zakamulin May 2026 paper) — NEW,
  built. OFR-FSI timing (2009+; vintage-instability caveat; underperforms
  post-2009 — skipped, negative finding). Estrada "Buy the Dip? Not So
  Fast" (May 2026; BTD vs BHR/B&H — findings section paywalled; concept
  overlaps library dip-buying work — skipped). SACEMS/SACEVS combo (already
  covered: sacems, sacevs). "Sector Breadth as Market Return Indicator"
  (May 2026; findings paywalled — revisit if full text surfaces).
- AllocateSmartly blog: Meb Faber "Tactical Yield" (already covered:
  tacticalyield), HAA/HAA-Simple (covered), LAA/lethargic (covered: laa2),
  Adaptive Asset Allocation (covered: adaptiveaa). No new builds.
- GestaltU/Hoffstein: return-stacking product news only, no new concrete
  algorithm. Newfound "trend timing luck / rebalance-day" research is
  execution insight, not an algorithm — not built.
- Philosophical Economics: no new 2025-2026 timing posts found (GTT already
  covered). Jesse Livermore blog hits were unrelated (trader biography /
  youtube content farms).
- GitHub johngavin/historical issue #123 (Zakamulin OPT investigation plan)
  — confirmed our reading of the mechanism; their Phase 2/3 not yet done.

**Built (2 files, 7 modes, all tested, committed 2026-10-11):**
1. `strategy_zakamulin_opt.py` — "Rethinking Trend Following: Optimal
   Regime-Dependent Allocation" (Zakamulin 2026, SSRN 6376479). Labeled
   reconstruction: 2-regime (TSM 12m sign) + 4-regime
   (bull/correction/bear/rebound via 12m+1m speeds) detection on SPY excess
   over T-bills; per-regime mu/sigma on expanding window;
   w_r = sign(mu_r)*S_r/max(S), S_r = |mu_r|/sigma_r; 60m burn-in;
   long/short faithful modes + long-only TAA variants + zakamulin_opt_taa
   (original multi-asset extension, SPY/EFA/IEF/VNQ/GLD/DBC).
   Ours (1999-03-31->2026-10-31, 2bps): 2regime 7.58%/0.61/-32.43%;
   2regime_longonly 7.86%/0.69/-30.23%; 4regime 5.47%/0.50/-24.49%;
   4regime_longonly 5.70%/0.57/-24.49%; taa 5.41%/0.54/-30.42%.
   Paper: OOS 1998-2025 avg Sharpe 0.208->0.506 (2-regime vs TSM),
   0.496->0.628 (4-regime vs DSM) on 18 French-index datasets — no SPY-ETF
   figure in the paper, so no direct published number to validate against.
2. `strategy_zakamulin_indrot.py` — "Industry Rotation Using Market-State
   Similarity" (Zakamulin 2026, via CXO summary; paper findings paywalled).
   Labeled reconstruction: market state = 120m z-score of French Mkt-RF;
   20% most similar states over trailing 480m excl. latest 36m; expected
   industry return = mean subsequent (s+1) return over similar states;
   long-only (equal-weight positives, else T-bills) + long-short
   (100%/100% zero-net) on 48 French VW industries.
   Ours (2003-08-01->2026-08-01, 2bps): longonly 11.46%/0.76/-50.72%;
   longshort 3.76%/0.30/-54.73%. No published figure to validate against
   (CXO findings paywalled). Notable: long-short's short leg is a
   structural headwind in secular bulls (observed -54.7% Feb 2018-Jun 2026).

**Blocked / deferred:**
- CXO "Sector Breadth as Market Return Indicator" (2026-05-29) and Estrada
  BTD (2026-06-30): findings sections paywalled ($17.99/mo) — revisit if a
  public summary appears.
- Zakamulin OPT full paper: SSRN abstract only; allocation formula is our
  reconstruction from the published mechanism description. If the full text
  becomes available, verify w_r against the paper's derivation.
- Crypto-adjacent items in CXO feed (pairs trading in crypto) — excluded
  per crypto rule.

**Docs updated:** docs/LITERATURE.md (2 rows), data/paper_algorithm_map.csv
(2 rows), covered_strategy_files.txt / covered_algorithms.txt (+2 each).
Plots: plots/strategy_zakamulin_opt_*.png (5), plots/strategy_zakamulin_indrot_*.png (2).
