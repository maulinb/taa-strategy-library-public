# Single-stock selection hunt — 2026-10-12

Goal: find published single-stock screens/systems with explicit rules NOT already
in the library (332 strategy files), build → test → validate → commit → push.

## Existing single-stock coverage (verified by reading docstrings)

| System | File | Status |
|---|---|---|
| Piotroski F-score x momentum 3x2 | strategy_piotroski.py | covered |
| Mohanram G-score | strategy_gscore.py | covered |
| Greenblatt Magic Formula (quality/cheap/combo) | strategy_magicquality.py | covered |
| Asness QMJ | strategy_qmj.py / strategy_qvm.py | covered |
| Novy-Marx profitability sorts | strategy_profitability.py | covered |
| PEAD (SUE drift) | strategy_pead.py | covered |
| Cross-sectional momentum | strategy_stockmom{,2,3}.py, strategy_liqmom.py, strategy_secmom.py | covered |
| Minervini Stage-2 + VCP | strategy_minervini.py, strategy_vcp.py | covered |
| Connors RSI(2) | strategy_rsi2.py | covered |
| Insider (Lakonishok & Lee) | strategy_insider.py | covered |
| Golden cross | strategy_goldencross.py | covered |
| AAPL earnings | strategy_aapl_earnings.py | covered |
| Acquirer's Multiple | strategy_acquirers_multiple.py | covered |
| Overnight momentum (Haghani et al) | strategy_nightmom.py | covered |
| Industry momentum (Moskowitz-Grinblatt) | strategy_indmom.py | covered |
| Richman 2026 cap rotation | strategy_richman2026.py | covered |
| Betting-against-beta | strategy_bab.py | covered |
| Turtle/Donchian | strategy_donchian.py | covered |
| Dogs of the Dow | strategy_dogsofthedow.py | covered |
| 52-week high (George & Hwang) | strategy_52wkhigh.py | covered |
| Long-term reversal (De Bondt & Thaler) | strategy_longterm_reversal.py | covered |
| Shareholder yield | strategy_shareholder_yield.py | covered |
| Dividend streak | strategy_divstreak.py | covered |
| QVM factor screen | strategy_qvm.py | covered |
| QuantMom FIP | strategy_quantmom_fip.py | covered |
| Trending value | (in library) | covered |

## Gaps identified → build list

1. **O'Shaughnessy** (What Works on Wall Street, 4th ed 2012): Tiny Titans,
   Cornerstone Value, Cornerstone Growth — explicit rules, published numbers.
   → strategy_oshaughnessy.py
2. **CAN SLIM** (O'Neil) — quantifiable C/A/N/S/L + M gate. → strategy_canslim.py
3. **Weinstein stage analysis** (1988) — 30-wk MA 4-stage model. → strategy_weinstein.py
4. **Darvas box** (1960) — box breakout on volume. → strategy_darvas.py
5. **Elder Triple Screen** (1993) + **Pring KST** — weekly trend + daily trigger.
   → strategy_elder.py
6. **Sloan (1996) accruals anomaly** — long low / short high accrual deciles.
   → strategy_accruals.py
7. **Cooper-Gulen-Schill (2008) asset growth** — long low / short high.
   → strategy_assetgrowth.py
8. **Graham net-nets** (Oppenheimer 1986 validation) — P < 2/3 NCAV.
   → strategy_netnet.py

## Rejects (with reasons)

- **Piotroski standalone high-B/M screen**: F-score engine already in
  strategy_piotroski.py (3x2 + f_only sleeve); a pure-Piotroski-2000 mode would
  duplicate. Skipped.
- **Pring KST as standalone file**: folded in as modes of strategy_elder.py
  (same indicator family, one SOURCE section each).
- **Tiny Titans micro-cap band ($25–250M)**: no micro-cap price panel exists;
  implemented as S&P SmallCap 600 adaptation (P/S<1 + top-25 momentum), band
  documented as dropped.
- **CAN SLIM "I" (institutional sponsorship)**: no fund-ownership data; omitted,
  documented.
- **O'Shaughnessy utility exclusion / industry medians**: no PIT industry map;
  omitted, documented.

## Shared infrastructure

- data/build_fundamentals_ttm_pit.py → data/fundamentals_ttm_pit.parquet
  (registered in data/ensure_cache.py): monthly PIT TTM flows
  (rev/ni/cfo/gp/oi/ebitda/eps) + PIT balance-sheet levels
  (ta/ca/cl/debt/equity/shares/cash) + quarterly eps_q, merge_asof on
  acceptedDate. All 8 strategies read this one cache.

## Validation results (2026-10-12, FINAL)

| Mode | Window | CAGR | Sharpe | MaxDD | Note |
|---|---|---|---|---|---|
| os_cornerstone_value | 2017→2026 | 9.19% | 0.59 | −40.85% | vs book 15.78% (1952-2003); growth-regime window |
| os_cornerstone_growth | 2018→2026 | 8.61% | 0.50 | −44.86% | |
| os_tiny_titans | 2021→2026 | 27.68% | 1.02 | −28.62% | S&P 600 adaptation; UPPER BOUND |
| canslim | 2019→2026 | 3.55% | 0.30 | −22.31% | M gate hurt (cash in narrow rally); strict screen 0.3 passers/mo |
| canslim_nogate | 2019→2026 | 7.96% | 0.53 | −22.31% | |
| canslim_sm | 2024→2026 | 8.48% | 0.53 | −23.94% | 0.1 passers/mo — strict screen ≈ watchlist |
| weinstein_stage2 | 2015→2026 | 9.55% | 0.61 | −39.60% | 7.2x turnover |
| weinstein_stage24_ls | 2015→2026 | 0.19% | 0.06 | −19.73% | honest ~zero after lookahead fix |
| darvas_box | 2016→2026 | 10.80% | 0.70 | −32.12% | 11x turnover |
| darvas_box_tight | 2016→2026 | 11.35% | 0.71 | −25.00% | tight stop improves MaxDD 7pp |
| elder_triple | 2016→2026 | 2.52% | 0.33 | −18.63% | 50x turnover eats the edge |
| elder_triple_ls | 2016→2026 | −0.84% | −0.15 | −17.22% | honest negative after lookahead fix |
| kst_trend | 2015→2026 | 9.76% | 0.58 | −35.57% | |
| accruals_ls | 2018→2026 | 3.94% | 0.84 | −7.36% | vs Sloan 10.4%/yr — decayed |
| accruals_long | 2018→2026 | 12.96% | 0.71 | −38.20% | |
| assetgrowth_ls | 2017→2026 | 0.06% | 0.04 | −15.50% | vs CGS 13%/yr — DEAD on large caps |
| assetgrowth_long | 2017→2026 | 11.35% | 0.65 | −38.99% | |
| netnet / netnet_half | 2015→2026 | 0.00% | — | — | ZERO S&P 500 qualifiers 2016-2026 (genuine) |
| netnet_sc | 2021→2026 | −21.24% | −0.31 | −89.69% | 0.5 avg names (GPMT/LGIH) — distressed, honest negative |

Standouts: Tiny Titans adaptation (27.68%/1.02), Darvas tight (11.35%/0.71/−25%),
accruals long-only (12.96%/0.71). Honest negatives kept: asset-growth LS
(0.06%), Elder LS (−0.84%), net-nets on 2020+ data (−21% sc / empty large-cap),
CAN SLIM strict as watchlist.

## Bugs found & fixed (all before commit)

1. **CRITICAL — same-day lookahead in LS engine**: `_run_ls` (pead-style
   AlgoResult-direct) applied signal-day weights to the SAME day's return.
   For price-derived signals (Elder Stochastic triggers) this harvested the
   trigger move itself: elder_triple_ls printed a fabricated **80.69% CAGR /
   6.72 Sharpe / −0.07% MaxDD** (shorts credited with the plunge that
   triggered them, often the entire 0.5 leg on 1 stock). Fix: `B.shift(1)` —
   signal at t takes effect t+1 — in strategy_elder.py, strategy_accruals.py,
   strategy_assetgrowth.py, strategy_weinstein.py. Documented in code.
   (Long-only modes were always clean: next-open execution via searchsorted.)
2. **Darvas tight stop impossible**: `close > box_top` can never hold (box top
   is a 60d HIGH max ≥ close). Rewrote as breakout-level stop: the broken
   box-top carried forward 20d; qualifier = close still above it.
3. **CAN SLIM leap-year KeyError**: `T - DateOffset(months=36)` → Feb 28 vs
   panel anchor Feb 29. Switched to positional lags months[i-12/24/36].
4. **Momentum on daily vs monthly**: oshaughnessy computed 12-1 on daily
   closes (KeyError on month-ends); moved to monthly.
5. **Panel column mismatch**: PIT members in price panel but missing from
   divyield/fundamentals panels → safe `_row` reindex helper + fcols filter.
6. **Elder perf**: vectorized the per-stock state machine
   (maximum.accumulate trick) and the daily ranking loop.
7. **LS equity dating**: trim leading flat pre-signal period for clean CAGRs.
8. **FutureWarnings**: `.fillna(False).astype(bool)` on shifted bool frames.

## Commit / push

- Commit 406b913 "Single-stock selection hunt (Oct 12): 8 new strategies,
  20 modes" — pushed to maulinb/taa-strategy-library main (c7582b2..406b913).
- Includes: 8 strategy files, data/build_fundamentals_ttm_pit.py,
  research/singlestock_hunt_20261012.md.
- data/paper_algorithm_map.csv (8 rows), docs/PAPER_ALGORITHM_MAP.md
  (regenerated), data/ensure_cache.py (registry line) were swept into the
  concurrent worker's commit c7582b2 (verified present in HEAD).
- NOT committed (repo convention): data/*_validation_20261012.csv
  (gitignored autogenerated data), data/fundamentals_ttm_pit.parquet
  (29MB, regenerable via registered builder).
- All 20 modes executed pre-commit (import + from_registry + full run);
  MODE_REGISTRY verified resolvable for run_all_strategies.py discovery.
