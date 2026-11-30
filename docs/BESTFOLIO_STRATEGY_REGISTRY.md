# BestFolio Strategy Registry

**Purpose:** one canonical work queue for reconciling BestFolio strategy cards and variants with this repository. This is a coverage/implementation register, not an endorsement of any strategy or a claim that local results match BestFolio.

**Catalogue snapshot:** BestFolio's public strategy catalogue reported 114 strategies when checked on 2026-11-29. The New Research section and recent November 2026 additions are explicitly tracked below. This first registry pass is seeded from the repository's existing hunt log, literature map, HAA family index, current strategy tree, and BestFolio's current public pages. It is not yet a row-by-row reconciliation of all 114 cards.

## Status definitions

- **Implemented — validated:** local implementation exists and has a documented, reproducible validation result. This does not imply identical data or execution assumptions to BestFolio.
- **Implemented — reconstruction:** local code exists, but one or more universes, lookbacks, data histories, or other rules are inferred.
- **Implemented — review:** code exists; exact rule parity, tests, or current performance validation still needs review.
- **Research only:** prototype/sandbox exists, not a production strategy implementation.
- **Missing — rules available:** no production module found; source rules appear sufficiently disclosed to begin a faithful implementation.
- **Blocked — rules incomplete:** exact rules or required data are unavailable; do not invent them.
- **Covered — verify:** prior coverage ledger says covered, but this pass has not audited the module's implementation and tests.

## Current November 2026 / New Research queue

| Priority | BestFolio strategy / variant | Local module(s) | Current status | Main gap / next action |
|---|---|---|---|---|
| P1 | Olympus (GPA OG + R4) | `strategy_olympus.py`, `tests/test_olympus.py` | Implemented — partial reconstruction; CI pending | Live-ETF history mode, close-t signals / next-session-open execution, open-to-open returns, drift-until-flip sleeve accounting. Explicit assumptions remain for core high-vol split, R4 dip remainder, state priority, alternate-December anchor, and live-only history. Do not compare its metrics directly with BestFolio's close-fill proxy-chain backtest. |
| P1 | Buy the Dip (Volatility Switch) | `strategy_buythedip.py`; research source in `research/sandbox/sandbox_strategy_buythedip.py` | Implemented — reconstruction; focused tests added, runtime validation pending | AlgoResult adapter now exposes standard and labeled simulated modes. Verify live-data run, Convention-A timing, costs, and assumptions before marking validated. Keep distinct from Olympus R4 sleeve. |
| P1 | Sadek Diversified Momentum (S2) | `strategy_sadekdivmom.py` | Implemented — validated (per module header) | Re-run local test/backtest and independently verify reported parity; retain source universe, 40/30/20/10 score, top-four weights, 6-month-average cash gate. |
| P1 | HAA-Gated Triplet | `strategy_haa_gated_triplet.py`, `tests/test_haa_gated_triplet.py` | Implemented — source-audited reconstruction | Public rules captured: TIP 13612U gate; IEF/BIL defensive choice; risk-on top five of ten assets beating BIL, then lowest-correlation three at 1/3 each. Stand-in chain and BestFolio 10bp stress-cost assumption documented. Local ETF-only series intentionally omits pre-inception proxies; focused tests cover BIL fallback and one-step timing. Full local backtest/matched-window comparison remains outstanding. |
| P1 | HAA Simple Upgrade | `strategy_haasimpleupgrade.py`, `tests/test_haasimpleupgrade.py` | Implemented — source-audited reconstruction (A1 remains labeled) | Public rule checked: TIP + SPY 13612U gate; defensive IEF/BIL; BAA canaries SPY/IEFA/IEMG/AGG; conditional best-of SPY/QQQ/EEM by average 3/6/12m return. 13612W canary formula remains a documented assumption because the public methodology is truncated. Added no-forward-fill signal handling and regression coverage; existing full-panel test compares monthly decisions independently. ETF-only window and costs/execution gaps remain explicit. |
| P1 | HAA Quartet (TIP canary + Return Stacked Quartet) | `strategy_haa_quartet.py`; `tests/test_haa_quartet.py`; `docs/specs/strategy_haa_quartet.md` | Implemented — rule replication, live-ETF-only history | Confirmed 20% NTSX / 20% GDE / 30% RSST / 30% ZROZ when TIP 13612U > 0; otherwise 100% BIL. Exact focused tests exist; module's seven-section documentation repaired and tests added to CI. Do not compare live ETF-era results with BestFolio's synthetic 1987 chain. |
| P1 | SPY Band Timer + Out-of-Market (Sadek) | `strategy_sadekoom.py`; `tests/test_sadekoom.py` | Implemented — validated-structural; latest CI pending | Extracted daily timer state machine and added deterministic regression tests for +3%/-5% hysteresis, dead-band persistence, missing signals and close-t to next-session lag. Existing E2E checks still cover both OOM and timer-only modes. Recorded 2026-10-27 result remains 11.40% CAGR / 0.587 Sharpe above T-bills / -34.44% MaxDD; remaining published-result gaps are disclosed proxy/unpublished-rule assumptions. |
| P1 | SPY 200MA Band Timer (Sadek), timer-only | `strategy_sadekoom.py` (`sadektimer`) | Implemented — review | Confirmed as a distinct registered mode (`oom=False`) alongside `sadekoom` (`oom=True`); focused mode-construction and end-to-end OOM checks exist. Timer-only end-to-end test added to `tests/test_sadekoom.py` and CI. Separate recorded run: 10.71% CAGR / 0.566 Sharpe above T-bills / -33.87% MaxDD (2026-10-27; CI rerun pending). |
| P2 | Holy Grail Dual Momentum (Schwoerer / Hentea) | `strategy_holygraildm.py`; `tests/test_holygraildm.py`; `docs/specs/holygraildm.md` | Implemented — reconstruction; regression coverage expanded, CI wiring pending | Audit confirms separate `schwoerer` (100% BIL fallback) and `hentea` (100% TLT fallback) modes; the only published rule difference is the risk-off leg. Third `schwoerer_ext_gcf` remains a labeled gold-chain extension, not a published BestFolio variant. Added tests for no implicit forward-fill on missing month-end prices, gold-chain seam continuity, and end-to-end extension/original overlap; all three modes are now covered by the focused script. Ten-fund menu remains inferred from public categories. Do not confuse with Raschke's unrelated Holy Grail pullback setup (`strategy_holygrail.py`). |
| P2 | GGCEM As Published (first-release OECD data) | Source/spec captured: `docs/literature/web/bestfolio-ggcem-as-published/source.md`, `docs/specs/strategy_ggcem_as_published.md`; no production module yet | Blocked — vintage data acquisition | Distinct from `strategy_ggce.py`, which uses revised-vintage CLI and SPY/VXUS. BestFolio's selected Link Original variant is SPY/VEU + IEF/BIL (VEU uses EFA before 2007-03-08); its FAQ describes a second SPY/IEFA + AGG/BIL menu. Need OECD monthly first-release vintages from Apr 2006, including edition publication timestamps. Current repo CSVs are latest-vintage only; OECD revisions dataflow is identified, but API dimensions/complete archive still need validation. Do not substitute revised history or the 3-edition DataHub snapshot. |
| P2 | Weird Portfolio (Value Stock Geek) | `lazy_portfolios.py` (`Weird Portfolio (Value Stock Geek)` and five-fund variation); `docs/specs/strategy_lazy.md` §14; `tests/test_bestfolio_weird_portfolio.py` | Implemented — source-audited; focused regression coverage added, CI pending | Confirmed both exact allocations and GLDM correction (not GLD); both variants use annual 252-session drift-until-reset. Added a deterministic test of drift before the 252-session boundary and next-session reset timing. Local ETF-only window starts 2018-06-26; BestFolio's 1973 proxy-chain result is not reproducible from this panel. Local runner metrics are gross/no-cost and use its CAGR/vol Sharpe convention; BestFolio reports 10bp one-way-cost, T-bill-excess Sharpe, so figures are not directly comparable. |
| P2 | The 12% Solution (Carter) — 2026 variant | `strategy_carter12_2026.py`; `tests/test_carter12_2026.py`; `docs/specs/strategy_carter12_2026.md` | Implemented — labeled variant; missing-data regression added, CI pending | Kept separate from the 2017 book reconstruction. 2026 rules: top-1 SPY/QQQ/MDY at 60% (or SHY if no equity beats SHY); top-2 BIL/JNK/TLT/USDU at 20% each. Fixed two signal-integrity defects: require valid SHY 3m momentum (not merely a current SHY price), and preserve explicit zero weights for incomplete signal months instead of forward-filling stale holdings. Added deterministic regression coverage; BestFolio Pro metrics remain unavailable, so no published-result replication claim. |
| P2 | HAA-Gated Triplet / HAA Simple Upgrade source variants | Same modules as above | Implemented — review | Keep each as a distinct BestFolio card/variant even where they reuse shared HAA or triplet components. |

## Existing BestFolio coverage reported by prior repository sweep

These were listed as covered in `research/new_algo_hunt/bestfolio_portfoliodb_log.md` or the coverage ledgers. They are **not certified by this registry pass** until module, spec, focused test, and timing are checked.

| Strategy / family | Local module or mapping | Status |
|---|---|---|
| GPM | `strategy_gpm.py` | Covered — verify |
| GPMv | `strategy_gpmv.py` | Covered — verify; variant/reconstruction distinctions matter |
| PAA | `strategy_paa2.py` | Implemented — review; prior notes flag paper-rule deviations |
| DAA | `strategy_daa3.py` | Implemented — review; prior notes document deviations |
| EAA | `strategy_eaa.py` | Covered — verify |
| FAA | `strategy_faabestfolio.py` | Covered — verify |
| VAA | `strategy_vaa8.py` | Implemented — reconstruction |
| Momentum-Correlation Triplet | `strategy_mctriplet.py` | Implemented — reconstruction |
| Composite Momentum | `strategy_compositemomentum.py` | Implemented — reconstruction |
| Split-Lookback Momentum Pair | `strategy_splitlookback.py` | Implemented — reconstruction |
| HAA Gold | `strategy_haa_gold.py` | Covered — verify |
| HAA Leveraged 2x Gold | `strategy_haa_gold2x.py` | Covered — verify |
| HAA-Simple Leveraged 2x | `strategy_haa_simple2x.py` | Covered — verify |
| Triplet SmartLeverage 1.5x | `strategy_haa_smartleverage.py` / `strategy_triplet15x.py` | Covered — verify |
| Defensive Rotation | `strategy_defensiverotation.py` or related registered module | Covered — verify |
| VIX Adaptive Momentum | `strategy_vixadaptive.py` | Covered — verify |
| Five-Asset Momentum Rotation | `strategy_fiveasset.py` | Covered — verify |
| Chimeric Asset Allocation | `strategy_chimeric.py` | Covered — verify |
| AWEA | `strategy_awea.py` | Covered — verify |
| TQQQ/QQQ 200MA Band | `strategy_tqqqband.py` | Covered — verify |
| TQQQ Quadrant Stack | `strategy_quadrantstack.py` | Covered — verify |
| Trinity | `strategy_trinity.py` | Covered — verify |
| Permanent Portfolio (Gave) | `strategy_permgave.py` | Covered — verify |
| Permanent Portfolio (Lequeux) | `strategy_permlequeux.py` | Covered — verify |
| Inflation Compass | `strategy_inflationcompass.py` | Covered — verify |
| Piard Annual Seasonality | `strategy_piardseasonality.py` | Covered — verify |
| Faber Tactical Yield | `strategy_tacticalyield.py` | Covered — verify |
| Multi-Asset Momentum | `strategy_zambranomomentum.py` | Covered — verify |
| Tactical Permanent Portfolio | `strategy_tacticalpp.py` | Covered — verify |
| TQQQ/UPRO Trend SMA | `strategy_tqqquptrend.py` | Covered — verify |
| VIX Shield | `strategy_vixshield.py` | Covered — verify |
| Equity + Managed Futures | `strategy_equitymanagedfutures.py` | Covered — verify |
| Century Momentum | `strategy_centurymomentum.py` | Covered — verify |
| Risk Parity Momentum | `strategy_rpmomentum.py` | Covered — verify |
| Robust Asset Allocation | `strategy_robustaa.py` | Covered — verify |
| Weird Portfolio | To resolve from tree | Covered / missing — resolve |

## Blocked / do not implement without more source detail

| Strategy / variant | Why blocked | Revisit condition |
|---|---|---|
| Dynamic Macro Allocation (Sadek) | Prior source sweep says full construction rules are withheld/not public. | Full holdings, signals, weights, rebalance and fallback rules become available. |
| Low Initiative LETF V2 (Dual SMA + TIP) | Name/descriptor only; detailed rules behind Pro gate. | Full rule text and instrument mapping available. |
| 4-3-2-1 Dragon | Exact allocation not published. | Exact sleeves and weights published. |
| ADM SmartStack (Gold+MF) | Variant name only; construction not established. | Exact rule page or source supplied. |
| EAA Golden Offensive | Variant name only; rules not established. | Exact rule page or source supplied. |
| KISS 70/30 SmartLeverage | Variant name only; leverage and rebalance rules not established. | Exact rules published. |
| VIX Shield Leveraged | Variant name only; leverage mapping not established. | Exact rules published. |
| CDM (scoreboard label) | Ambiguous acronym; cannot safely map to an algorithm. | BestFolio defines the acronym and rules. |

## Required validation gates before a row can be marked validated

1. **Source fidelity:** capture the exact strategy page, variant, publication date, author, rule text, universe, lookbacks, thresholds, and fallback behavior.
2. **Implementation identity:** production module and registry entry exist; shared components do not collapse distinct variants into one strategy.
3. **Timing:** signal timestamp and execution timestamp are explicit. Preserve repository T+1 conventions unless the source explicitly requires a different execution assumption; never introduce a second shift.
4. **Data integrity:** point-in-time data where required; no look-ahead, survivorship leakage, or synthetic pre-inception ETF returns presented as live ETF history.
5. **Costs:** disclose transaction-cost/slippage assumptions and match source conventions only when possible.
6. **Tests:** focused deterministic unit tests for signals, weights, fallback states, rebalance dates, and edge cases; then smoke/import/registry/docs gates.
7. **Backtest report:** local CAGR, Sharpe, Sortino, MaxDD, Calmar, turnover, start/end dates, frequency, cost assumptions, and matched-window comparison. Separate local results from BestFolio's published figures.
8. **Status discipline:** no row becomes “validated” merely because the module imports or CI is queued.

## Maintenance

- Update this file whenever a BestFolio card or variant is discovered, implemented, materially corrected, or revalidated.
- Add source captures under `docs/literature/web/` and implementation specifications under `docs/specs/`.
- Keep `research/new_algo_hunt/bestfolio_portfoliodb_log.md` as the dated discovery log; this file is the current registry and work queue.
- The first follow-up task is to reconcile the complete 114-card catalogue row by row, then close P1 review items before creating more variants.
