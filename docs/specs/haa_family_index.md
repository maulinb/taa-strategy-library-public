# HAA strategy family index

This page is the navigation and status register for the repository's HAA-related
implementations. It separates canonical Keller–Keuning HAA, execution overlays,
BestFolio practitioner variants, and exploratory hybrids. Similar names do not
imply identical rules or comparable backtest windows.

## Core HAA and universes

| Module | Strategy | Status / distinction |
|---|---|---|
| `strategy_haa3.py` | HAA Standard, Balanced G8/T4, Balanced G9/T4, HAA-Simple SPY/QQQ, Sahm-gated and extended proxy modes | Canonical HAA family implementation; includes explicit research variants |
| `strategy_haa_gold.py` | HAA Gold | Gold-inclusive universe; see module registry/spec |
| `strategy_haa_altrev_hybrid.py` | HAA alternative-revenue hybrid | Research hybrid; distinct from standard HAA |
| `strategy_haa_baa_hybrid.py` | HAA × BAA hybrid | Promoted research implementation; original hybrid, not canonical HAA or a published BestFolio rule |
| `strategy_haasimpleupgrade.py` | HAA Simple Upgrade | BestFolio practitioner-rule implementation with disclosed assumptions and ETF-era validation limits |

## Leveraged execution overlays

| Module | Strategy | Execution distinction |
|---|---|---|
| `strategy_haa_simple2x.py` | HAA-Simple 2x | Unlevered signal; mapped 2x holding |
| `strategy_haa_simple3x.py` | HAA-Simple 3x UPRO | TIP + SPY 13612U gate; UPRO risk-on; IEF/BIL defense |
| `strategy_haa_gold2x.py` | HAA Gold 2x UGL | Gold score/holding substitution; includes separately labeled proxy mode |
| `strategy_haa_leveraged2x.py` | HAA G9/T4 2x | Real 2x substitutions where mapped; same capital weights |
| `strategy_haa_leveraged3x.py` | HAA G9/T4 3x | Selective real 3x substitutions; unmapped assets stay 1x |
| `strategy_haa_smartleverage.py` | HAA SmartLeverage 1.5x | Fully funded 2x-first, 3x-fallback capital allocation |

Leveraged ETF series are daily-reset products. Their histories must not be
backfilled with naive synthetic leveraged returns. Report the actual common
history window and compare only on matched dates.

## Distinct portfolio construction / return stacking

| Module | Strategy | Status / distinction |
|---|---|---|
| `strategy_haa_gated_triplet.py` | HAA Gated Triplet | BestFolio-inspired top-five then least-correlated-three selection; ETF-era proxy reconstruction |
| `strategy_haa_rsst.py` | HAA + RSST / UCITS return stack | Promoted live-ETF implementation; does not recreate synthetic 1987 history |
| `strategy_haa_quartet.py` | HAA Quartet | BestFolio TIP-canary switch over 20/20/30/30 NTSX/GDE/RSST/ZROZ; actual ETF history only |
| `strategy_smartstack.py` | SmartStack | BestFolio return-stacking ladder over four labeled base reconstructions; see dedicated spec and known VAA-G4 discrepancy |
| `strategy_haa_top5.py` | HAA Top 5 of 10 | Research-only; tested/not shipped source variant |
| `strategy_haa_top3of6.py` | HAA Top 3 of 6, 1x and partial 2x | Research-only; tested/not shipped source variant |
| `strategy_haavrp.py` | HAA volatility/risk-premium overlay | Separate research overlay; consult its own specification |

## Validation and interpretation rules

1. **Do not mix strategy definitions.** A G8/T4, G9/T4, Gold, Simple,
   Gated Triplet, RSST, and HAA×BAA result are different portfolios.
2. **Separate signal from execution.** Leveraged variants should score the
   unlevered underlying asset and use the mapped fund only for holding.
3. **Preserve timing.** Month-end decisions apply to the following period
   under the repository's one-and-only T+1 execution convention. Do not add
   a second shift inside an algorithm.
4. **Use actual instrument history.** No pre-inception leveraged ETF or
   return-stacking proxy chain unless a separate, explicitly labeled
   reconstruction is being tested.
5. **Compare matched windows and metrics.** State dates, frequency, fee
   assumptions, Sharpe convention, and whether drawdown is daily or
   month-end. BestFolio source claims are not local repository results.
6. **Treat research-only/rejected variants honestly.** A module's existence
   does not mean it is endorsed or has beaten the production baseline.

## Tests

Each module's focused unit tests live in `tests/test_haa_*.py`. The repository
also has global strategy discovery, import, documentation, and registry gates
in `tests/test_smoke.py`, `tests/test_import_gate.py`,
`tests/test_docs.py`, and `tests/test_registry.py`.

The newly added variants have committed focused tests and documentation. SmartStack's pure allocation ladder and base-signal builders are covered without requiring the shared historical cache; full historical performance remains a separate data-backed integration check.
GitHub Actions currently queues CI work; no test pass or CAGR/Sharpe/MaxDD
claim should be inferred until the jobs complete and a real data-backed
backtest is recorded.
