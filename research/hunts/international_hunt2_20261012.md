# International TAA Hunt #2 — Oct 12, 2026

Target: TAA algorithms from INTERNATIONAL sources not checked in prior
sweeps — Latin American managers/newsletters, Asia-Pacific (ex-Japan) quant
shops, European boutiques, Canadian/Australian tactical managers,
emerging-market TAA with public rules — plus DAILY-trading algorithms from
these sources.

Baseline: 332 strategy files. Cross-checked
research/new_algo_hunt/covered_algorithms.txt + covered_strategy_files.txt
before building. Prior international builds: strategy_nordea.py (Nordea
2016 deck), strategy_robeco_dsa.py (Robeco).

## BUILT (3 files, 8 modes — all smoke-tested, runner-discovered)

### 1. strategy_quantpedia_gtaa.py — Active Dual Momentum GTAA (SLOVAKIA)
- Source: Quantpedia (Bratislava), Sona Beluska, "Active Dual Momentum
  GTAA Strategy", Apr 2026. https://quantpedia.com/active-dual-momentum-gtaa-strategy/
- Rules (fully public): 9-ETF universe (SHY/IEF/UUP/GLD/USO/SPY/EFA/QQQ/
  EEM); weekly Wednesday-close rebalance; top-3 by 10-week RoC + top-3 by
  25-week RoC, positive-RoC absolute filter, 1/3 equal weights, 50/50
  sleeve blend; filtered sleeves sit in 0%-rate cash.
- Modes: gtaa_blend (final), gtaa_10wk, gtaa_25wk.
- Ours (2007-08-29→2026-10-09): blend 11.91%/0.916/−15.44%; 10wk
  10.44%/0.750/−18.84%; 25wk 13.13%/0.949/−24.28%.
- Validation vs paper (2008-02-21→2026-03-25 window): ours paper-adj
  Sharpe 0.81 / Calmar 0.66 vs paper's "~0.9 / ~0.9". Sharpe close,
  Calmar softer (our MaxDD −15.44% vs implied ~11%). VERIFIED
  REPLICATION (direction + Sharpe level match; Calmar gap documented —
  weekly bars vs our 50/125 trading-day RoC + execution timing).
- Distinct from covered compositemomentum (monthly, SPY-gate, 8m mom) and
  splitlookback — this is weekly, Wednesday-close, 9-ETF, RoC-based.

### 2. strategy_capitalmind_chase.py — Capitalmind Chase (INDIA, DAILY)
- Source: Capitalmind (Deepak Shenoy, Mumbai). Public rule from Podcast
  #31: 10-day vs 60-day MA crossover on Nifty — long if 10d>60d, short if
  reverse. Structure from 2021 review: passive always-long Nifty ETF +
  active long/short futures; "2x leverage only on the upside... the
  purpose of the short trade is to hedge". Net: 200% long / 0% hedged.
- Reconstruction on INDA (Nifty futures don't exist in repo); 2x via
  futures-margin weights (2.0/−1.0 vs BIL). Daily signals, next-day exec.
- Modes: chase_2x (faithful), chase_1x (our unlevered variant).
- Ours (2012-04-30→2026-10-09): 2x 8.12%/0.294/−59.01%; 1x 5.81%/0.420/
  −34.93%.
- Directional validation vs their period reviews: 2021 ours +29.69% vs
  INDA +21.08% (outperformed ✓); in-year MaxDD −13.87% vs reported ~−19%
  ✓. 2023 ours +32.20% vs INDA +16.71% ✓.
- Honest caveat in docstring: the published rule alone does NOT survive
  2014-16 at 2x (−59%, 6 years underwater) — their live version must do
  something undisclosed (vol sizing/discretion). Labeled reconstruction.

### 3. strategy_saltydog.py — Saltydog Investor tiered momentum (UK, WEEKLY)
- Source: Saltydog Investor (Richard Webb, UK). Public methodology:
  IA sectors grouped into risk tiers (Safe Haven / Slow Ahead / Steady
  as She Goes / Full Steam Ahead Dev/EM); weekly 4-week returns; "only
  invest in more volatile groups when they are giving higher returns"
  than Slow Ahead; Slow Ahead only when beating Safe Haven money market;
  else money market.
- Reconstruction with US-ETF tier proxies (BIL/IEF/SPY/QQQ/EEM —
  documented). Friday-close weekly signals, next-day exec.
- Modes: saltydog_4wk, saltydog_4wk_12wk (our agreement variant,
  defensive tie-break).
- Ours (2007-08-24→2026-10-09): 4wk 6.35%/0.381/−39.66%; 4wk_12wk
  6.86%/0.480/−35.24%.
- Episode checks: 2008: 4wk −8.76%, 12wk +14.04% vs SPY −36.24% ✓;
  2020: +20.37%/+18.17% vs SPY +17.24% ✓; 2009: +19.16%/+16.67% vs SPY
  +22.65%. Crash protection works (late on 4wk); 2022 correlated bear
  is the failure mode (−39.66%, ladder never reaches Safe Haven cleanly).
- No published rules-based backtest to match — labeled reconstruction.

## REJECTED / SKIPPED (with reasons)

- Atrium Investment Management (Australia) — discretionary "risk premium"
  views + risk overlays; no public systematic rule. REJECT (views-only).
- Empiricus (Brazil) — discretionary analyst model portfolios (60/25/15
  etc.); no systematic rules. REJECT (discretionary).
- Suno Research (Brazil) — dividend/fundamental, discretionary. REJECT.
- BTG Pactual ESG carteira (Brazil) — analyst stock picks. REJECT.
- The Finance Ghost (South Africa) — commentary/education, no systematic
  rule. REJECT.
- RBC/DFA/TD Canada systematic funds — proprietary factor models.
  REJECT (proprietary).
- Capitalmind Adaptive Momentum PMS (India) — proprietary composite
  momentum scoring. REJECT (proprietary).
- WeekendInvesting Mi ST ATH / Mi EverGreen / Mi NNF 10 (India) — weekly
  momentum with public-ish rules, but need Indian single-stock data not
  in repo; ATH concept overlaps covered faber_nearhigh. REJECT (data).
- Nifty 200 Momentum 30 Index (India) — public NSE methodology, but needs
  Indian single-stock data. REJECT (data).
- Ossiam minimum-variance indices (France) — public methodology, but needs
  European single-stock data; static smart-beta, not TAA. REJECT (data).
- Solactive Flight to Safety index (Germany) — public, but static
  inverse-vol defensive index, not a tactical rotation. SKIPPED (not TAA).
- Capital Spectator vol-target model (James Picerno) — US source, not
  international. SKIPPED (out of scope).
- Banker on Wheels (Netherlands) — no specific TAA rules found (lazy
  portfolios only). SKIPPED.
- Investment Moats / Dr Wealth (Singapore) — static factor tilts, no
  tactical rule. REJECT.
- Australian newsletters (Eureka Report, Livewire, InvestSMART) — all
  discretionary/views-only; no systematic tactical with public rules
  found. REJECT (views-only).
- The Robust Trader (Tomas Nesnidal, Czech) — systematic content is
  course/paywalled; no free public rule set. REJECT (paywalled).
- ivrwealth-ui/trading-library (Indian GitHub) — educational dual-momentum
  write-ups, derivative of Antonacci (covered: gem4). SKIPPED (duplicate).

## Docs updated
- research/new_algo_hunt/covered_algorithms.txt (+3), covered_strategy_files.txt (+3)
- data/paper_algorithm_map.csv (+3 rows, appended surgically — file has
  other uncommitted changes, left uncommitted for coordinator)
- This log: research/international_hunt2_20261012.md

## Validation summary
| file | modes | window | CAGR/Sharpe/MaxDD | vs published |
|---|---|---|---|---|
| strategy_quantpedia_gtaa.py | gtaa_blend / 10wk / 25wk | 2007-08-29→2026-10-09 | 11.91/0.916/−15.44 (blend) | paper-adj Sharpe 0.81 vs ~0.9 ✓-ish; Calmar 0.66 vs ~0.9 (gap noted) |
| strategy_capitalmind_chase.py | chase_2x / chase_1x | 2012-04-30→2026-10-09 | 8.12/0.294/−59.01 (2x) | 2021 +29.7% vs INDA +21.1% ✓; 2023 +32.2% vs +16.7% ✓ |
| strategy_saltydog.py | 4wk / 4wk_12wk | 2007-08-24→2026-10-09 | 6.86/0.480/−35.24 (12wk) | 2008 +14.04% vs SPY −36.24% ✓ (no published backtest to match) |

All 8 modes: import + from_registry + run smoke-tested; weights sum to 1
(chase_2x uses 2.0/−1.0 futures-margin representation); runner
registry_for_class discovers all three registries.
