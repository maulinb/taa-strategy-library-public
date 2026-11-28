# 10 Defensive Algos: Bear-Market Gate + Fast Reentry — Research Summary

**Date:** 2026-10-11
**Question:** (1) Can a bear-market confirmation gate reduce false defensive signals?
(2) Can the Sahm-gated backwardation reentry be applied to the 10 algos for faster rally capture?

## Data & method
- 10 algos: HAA, BAA, VAA, PAA, DAA, FAA, GEM, GTAA, VIXp80, CREDIT
- Signals: `research/fp_cleanup/algo_signals.csv` (monthly, 1995-2026)
- Backtest: month-end signal → next-month position (SPY risk-on, SHY defensive). **No lookahead** (a same-month bug was caught and fixed during this work).
- Crisis: SPY drawdown >15% from 12m peak OR VIX > 30 (55 months)
- Reentry tests: 2007+ only (VIX3M starts 2006-07)

## Goal 1: Bear-market gate — results

Gated defensive = algo_defensive AND gate. Blend (score>=50), full window:

| Gate | Hit | FP | n_def | CAGR | Sharpe | MaxDD |
|------|-----|-----|-------|------|--------|-------|
| none (baseline) | 0.84 | 0.095 | 77 | 10.70% | 0.95 | -24.2% |
| dd20 (dd≥20%) | 0.35 | 0.000 | 19 | 9.85% | 0.74 | -56.2% |
| below200 | 0.84 | 0.095 | 77 | 10.70% | 0.95 | -24.2% |
| trend+credit | 0.35 | 0.046 | 34 | 10.12% | 0.81 | -44.7% |
| **sahm (recession)** | **0.42** | **0.021** | **30** | **12.61%** | **0.94** | **-30.4%** |

- **below200 changes nothing**: every blend defensive month is already below the 200DMA.
- **dd20 destroys the strategy**: entry delayed until -20%, MaxDD nearly doubles.
- **sahm is the clear winner**: CAGR improves for **all 10 algos + blend** (+0.7pp to +3.7pp; HAA gains most at +3.7pp since it had the highest FP rate). FP drops ~80% (9.5%→2.1%).
- Cost: hit rate halves (84%→42%). The gate trades crisis protection for return — it aligns with Maulin's stated preference ("don't miss profitable periods").

## Goal 2: Sahm-gated backwardation reentry override — results

Override: keep algo's defensive ENTRY; while defensive, re-enter early on
(VIX/VIX3M > 1.0 AND NOT Sahm), sticky until algo naturally re-enters.
Blend, 2007+:

| | Hit | FP | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| native reentry | 0.74 | 0.106 | 8.95% | 0.84 | -24.2% |
| **override** | **0.06** | 0.029 | 8.93% | 0.66 | **-50.8%** |

- **Rally capture is perfect** (1.00 vs 0.01–0.34 native across COVID, 2018-Q4, 2011, GFC).
- **But crisis protection collapses** (hit 74%→6%, MaxDD doubles).
- The override was designed for a VIX-percentile defense (strategy_vixbackreentry.py, where it works: 11.37%/0.81/-23.26%). Bolted onto momentum/breadth-based algos, it fires too aggressively and guts the defense.
- **Verdict: DO NOT apply the backwardation override to the 10 algos.**

## Goal 3: Combined

| Variant (2007+) | Hit | FP | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| blend native | 0.74 | 0.106 | 8.95% | 0.84 | -24.2% |
| **blend + sahm gate** | **0.39** | **0.015** | **12.65%** | **0.95** | -23.9% |
| blend + override | 0.06 | 0.029 | 8.93% | 0.66 | -50.8% |
| blend + sahm gate + override | 0.39 | 0.015 | 12.65% | 0.95 | -23.9% |

- sahm gate + override **= sahm gate alone**: the override never fires during Sahm recessions (it's blocked by design), so the combination is redundant.
- A refined override (only within 3m of defensive entry) gives identical results — the override always fires early anyway.

## Recommendations

1. **Bear-market gate: YES — use the Sahm gate.** `gated_defensive = algo_defensive AND sahm_triggered`. Improves CAGR for every algo, cuts FP ~80%. Cost is halved crisis hit rate — acceptable given Maulin prioritizes not missing profitable periods.
2. **Reentry override: NO for the 10 algos.** Perfect rally capture but destroys drawdown protection. The override belongs with VIX-based defenses (where it was validated), not momentum-based algos.
3. **Combined winner: sahm-gated blend, native reentry** — 12.65% CAGR / 0.95 Sharpe / 1.5% FP / -23.9% MaxDD (2007+).

## Files
- `analyze.py` — data loading, features, gates, backtest (lookahead-fixed)
- `goal1_beargate.py` / `goal1_beargate.csv` — bear-gate tests
- `goal2_reentry.py` / `goal2_reentry.csv` / `goal2_rallycapture.csv` — reentry override tests
- `goal3_combined.py` / `goal3_combined.csv` — combined variants
- `features.csv` — bear gates, crisis, backwardation, Sahm series
