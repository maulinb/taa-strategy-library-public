# Full-Library Defensive Algorithm Ranking

**Date:** 2026-10-11 | **Scope:** all 828 strategy-mode rows → 800+ unique strategies after dedupe + crypto exclusion
**Sources:** `data/final_summary_report.csv`, `data/equity_curves.parquet` (503 stored curves, 1980→2026)
**Filters:** ≥3y history, |CAGR|<200%, |Sharpe|<5; crypto excluded per standing rule; rankings use ≥10y history (728 rows)

## Top 20 by Sharpe (≥10y history, deduped, no crypto)

| # | Strategy | CAGR | Sharpe | MaxDD | Crisis protection (of 3) |
|---|----------|------|--------|-------|--------------------------|
| 1 | CarlsonVanguardRotation [tactical_vanguard] | 6.4% | 1.53 | −6.8% | 3/3 |
| 2 | OvernightMomentum [overnight_mom_longshort] | 8.1% | 1.41 | −7.4% | 2/3 |
| 3 | DMSTriadPlusPlus [triad] | 14.4% | 1.37 | −12.0% | 2/3 |
| 4 | CDaROptimizer [cdar_90] | 5.4% | 1.36 | −12.2% | 2/3 |
| 5 | GlobalGrowthCycleEnhanced [ggce_standard] | 12.8% | 1.32 | −18.8% | 2/3 |
| 6 | PortfolioInsurance [cppi_14_daily] | 0.7% | 1.29 | −2.8% | 3/3 |
| 7 | AcceleratedDualMomentum [dynamic_bond] | 15.9% | 1.19 | −21.2% | 2/3 |
| 8 | OvernightStrategy [overnight_momentum] | 12.2% | 1.15 | −28.1% | 2/3 |
| 9 | InflationCompass [standard] | 21.9% | 1.14 | −23.7% | 3/3 |
| 10 | Lazy: Desert (Gyroscopic) | 6.5% | 1.14 | −16.2% | 1/3 |
| 11 | Adaptive6040 [standard] | 13.3% | 1.11 | −25.4% | 3/3 |
| 12 | LAA GT 60/40 | 7.2% | 1.11 | −18.7% | — |
| 13 | CorrelationRegime [corr_regime] | 8.2% | 1.11 | −17.0% | — |
| 14 | DeLongisRegime [tbills] | 7.6% | 1.08 | −19.4% | — |
| 15 | AcceleratedDualMomentum [classic] | 16.4% | 1.17 | −33.1% | 2/3 |
| 16 | DefensiveAssetAllocation | 8.8% | 1.06 | −14.4% | — |
| 17 | CommoditySatellite [8020] | 11.0% | 1.07 | −19.6% | — |
| 18 | DesertPortfolio [desert] | 6.7% | 1.03 | −18.8% | — |
| 19 | HAA Balanced [g9t4] | 11.3% | 1.02 | −15.9% | — |
| 20 | PermanentPortfolio [gave] | 6.7% | 1.02 | −10.6% | — |

Crisis protection = lost less than half of SPY's loss in GFC (−55%), COVID (−34%), 2022 (−25%).

## By category

**Best pure returns (CAGR, ≥10y):** InflationCompass 21.9% · AcceleratedDualMomentum 16.4% · DMSTriadPlusPlus 17.1% (plusplus) · GlobalGrowthCycleEnhanced 12.8% · Adaptive6040 13.3%

**Best drawdown protection (MaxDD closest to 0):** PortfolioInsurance −2.8% (but only 0.7% CAGR — it's cash-like) · CarlsonVanguardRotation −6.8% · OvernightMomentum LS −7.4% · PermanentPortfolio Gave −10.6% · CDaROptimizer −11% to −12%

**Best crisis detection (protected 3/3):** CarlsonVanguardRotation (GFC +1.0%, COVID −6.8%, 2022 −1.7%) · PortfolioInsurance (flat everywhere) · InflationCompass (GFC −8%, COVID −17%, **2022 +23%**) · Adaptive6040

**Best rally capture (COVID rebound 3/23/20→8/18/20):** InflationCompass +32% · Adaptive6040 +30% · DMSTriadPlusPlus +13–22% · DefensiveAssetAllocation +14%. (Tech-concentrated lazy portfolios did +67–177% but aren't defensive.)

**Most consistent (100% positive rolling 5y windows):** all top-20 except the tech-lazy ones.

## Non-obvious standouts (Sharpe>1.0, MaxDD>−20%, not a famous family)

1. **CarlsonVanguardRotation** — 6.4%/1.53/−6.8%. The single best risk-adjusted defensive strategy in the library. Protected in all 3 crises.
2. **CDaROptimizer** — 5.4%/1.36/−12%. Explicitly minimizes conditional drawdown-at-risk. Two variants 0.98 correlated — pick one.
3. **DMSTriadPlusPlus** — 14–17%/1.29–1.37/−12% to −17%. Best return-per-unit-risk among defensives. Three variants 0.95–0.99 correlated — pick ONE.
4. **GlobalGrowthCycleEnhanced** — 12.8%/1.32/−18.8%. Note: carries the real-time-data caveat (Sharpe 1.24→0.79 on as-published vintages per paper map).
5. **CorrelationRegime** — 8.2%/1.11/−17.0%. Regime-based, diversifying logic.
6. **DeLongisRegime** — 7.6%/1.08/−19.4%. Another regime approach.
7. **DefensiveRotation** — 3.3%/0.61/−10.4%. Low return but genuine ballast behavior; protected GFC/COVID.

## Redundancy flags (don't put both in a crowd)

- DMSTriadPlusPlus variants: 0.95–0.99 correlated → keep ONE
- CDaROptimizer cdar_90/95: 0.98 → keep ONE
- PortfolioInsurance cppi/tipp: 1.00 (identical) → keep ONE
- HAA Balanced vs HAA Simple: 0.98 (from prior analysis) → keep ONE
- Lazy tech (MATANA/Trends/FAANG): 0.78–0.93 → not defensive anyway

## CAA / RAA assessment (user asked)

- **ClassicalAssetAllocation [n8_core_tv5]** (strategy_caa.py): 6.5%/0.93/−15.9% since 2002. Solid, top-25 Sharpe. Worth a crowd slot.
- **RobustAssetAllocation [raa_balanced]** (strategy_robustaa.py): 4.5%/0.84/−7.9% but only since 2014 (<10y). Tiny drawdown, diversifying logic. Candidate with a history caveat.

## Recommended diverse 8–10 for the regime crowd

Picked for complementary logic + low mutual correlation + crisis track record:

| # | Algo | Why |
|---|------|-----|
| 1 | CarlsonVanguardRotation | Best crisis protector in library (3/3), −6.8% MaxDD |
| 2 | HAA Simple | Maulin's version; 6m momentum |
| 3 | HAA Gold | Caught COVID; gold diversifier |
| 4 | BAA G12 | Breadth-based; different signal family |
| 5 | GEM | 12m dual momentum US/intl; different lookback |
| 6 | GTAA | 10m SMA multi-asset rotation; different logic |
| 7 | InflationCompass | The 2022 hedge (+23%); regime-based |
| 8 | DAA | Keller defensive; canary universe |
| 9 | CAA [n8_core_tv5] | Classical allocation; 0.93 Sharpe since 2002 |
| 10 | VAA G12 or Adaptive6040 | VAA if conditional-weighting (Maulin's idea); Adaptive6040 if raw protection preferred |

**Dropped from current 17:** HAA Balanced (0.98 corr w/ Simple), HAA Cap Rotation (4th HAA), PAA Legacy/Breadth (keep one at most — consider conditional weighting per Maulin's amplifier idea), FAA (overlaps Keller family).

## Caveats

- Different start dates → not perfectly comparable; ≥10y filter mitigates but doesn't eliminate.
- GlobalGrowthCycleEnhanced uses revised (not vintage) macro data.
- RAA modes have <10y history.
- PortfolioInsurance is essentially a cash-plus product (0.7% CAGR) — great Sharpe, no return.
- "False positives" in prior work were shown to be early warnings (−1.52%/mo), not noise.

## Files

- `top20_sharpe.csv` — top 20 by Sharpe with crisis columns
- `top_by_sharpe.csv`, `top_by_cagr.csv`, `top_by_maxdd.csv` — top 40 each
- `top20_crisis.csv` — GFC/COVID/2022 returns + protection count
- `crisis_behavior.csv` — all 71 candidates, 6 crises + 4 rallies + consistency
- `composite_ranking.csv` — everything in one table
- `top_composite.csv` — z-score composite top 30
- `standouts.csv` — non-obvious (Sharpe>1, MaxDD>−20%, not famous)
- `candidate_correlations.csv` — full correlation matrix
- `redundancy_flags.csv` — top correlated pairs
- `rank_library.py`, `refine.py` — reproducible code
