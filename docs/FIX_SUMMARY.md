> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# FIX_SUMMARY: fix-exit1 at a glance

Single-page index tying [STUDY_FAILURES.md](STUDY_FAILURES.md) entries to commits. Branch diverged from main at `ee6defb`; main merged back in [abe9694](https://github.com/maulinb/taa-strategy-library/commit/abe9694) . Times are PT, 2026-10-15. Figures come from the logs; "not recorded" means no source has the number.

## 1. Top summary

| Item | Status |
|---|---|
| Clean-build study (20:09) | 517 strategies: **399 pass, 110 fail, 8 timeout** ([merged CSV](study_results/strategy_study_merged.csv)) |
| Previously "fixed" but failing in study | 62; reran 58 → **51 pass, 6 fail, 1 timeout** [a90ce23](https://github.com/maulinb/taa-strategy-library/commit/a90ce23)  |
| Data-blocked strategies | 20 of 21 pass (stockpick/stockpick_pit time out); all 9 on the three shared files pass [4e56663](https://github.com/maulinb/taa-strategy-library/commit/4e56663) [e69417a](https://github.com/maulinb/taa-strategy-library/commit/e69417a)  |
| Ruff | **1,715 → 0**, 47 justified `# noqa` (2 I001 regressions fixed in [1b2fb6b](https://github.com/maulinb/taa-strategy-library/commit/1b2fb6b) ) |
| High items (FULL_QUALITY.md) | **6 of 6** fixed, behaviour unchanged |
| QF tickets | Fixed: QF-01–04 (on main, [817629c](https://github.com/maulinb/taa-strategy-library/commit/817629c), merged via [abe9694](https://github.com/maulinb/taa-strategy-library/commit/abe9694)), QF-05, QF-07, QF-08, QF-10, QF-11. Closed no change: QF-09. Ticketed: QF-06 (owner decision), QF-12 (changes 2022) |
| Data unblocked | sector_etf_prices_11, regime_proxies, sgtrend_etf_ohlc installed; fundamentals 330 → 1,177 symbols (76,113 rows); Yahoo→FMP/FRED fallbacks |

## 2. Fix table

| Area | What was wrong | Change | Commit(s) | Files | Test / result | Status |
|---|---|---|---|---|---|---|
| lint | 59 repeated keys in lazy_portfolios (F601) | Dedupe; restore 12-fund 7Twelve | [fd01d47](https://github.com/maulinb/taa-strategy-library/commit/fd01d47)  | 1 | 7Twelve 5.89% → 6.83% CAGR (intended) | fixed |
| lint | B023 closures (canslim, defcyc), F811, B006, E722 bare excepts, F403/F405 | Bind defaults, logging, explicit imports | [1d1cee3](https://github.com/maulinb/taa-strategy-library/commit/1d1cee3)  | 16 | Sample strategies identical | fixed |
| lint | B904/B905 | `from` chaining, zip strict= | [4ffd047](https://github.com/maulinb/taa-strategy-library/commit/4ffd047)  | 97 | not recorded | fixed |
| lint | Safe autofixes: whitespace, F541, E401, F401, I001 | ruff --fix (safe) | [3b3d2e0](https://github.com/maulinb/taa-strategy-library/commit/3b3d2e0) [6b16c04](https://github.com/maulinb/taa-strategy-library/commit/6b16c04) [0acd446](https://github.com/maulinb/taa-strategy-library/commit/0acd446) [98ef5a7](https://github.com/maulinb/taa-strategy-library/commit/98ef5a7) [6cf777a](https://github.com/maulinb/taa-strategy-library/commit/6cf777a)  | 28 / 20 / 10 / 127 / 442 | AST-safe | fixed |
| lint | E701/E702, F601 BUSLOANS, B033 | Split statements, dedupe | [75e927d](https://github.com/maulinb/taa-strategy-library/commit/75e927d) [f577ef5](https://github.com/maulinb/taa-strategy-library/commit/f577ef5) [875fa28](https://github.com/maulinb/taa-strategy-library/commit/875fa28)  | 40 / 3 / 2 | AST identical | fixed |
| lint | W291/W293 in docstrings, F401/I001/B028 | Strip, noqa, stacklevel=2 | [a48c8c0](https://github.com/maulinb/taa-strategy-library/commit/a48c8c0) [8da2a1d](https://github.com/maulinb/taa-strategy-library/commit/8da2a1d)  | 8 / 3 | AST identical | fixed |
| lint | F841/B007/B018 unused vars | Remove; 19 possible dropped-logic vars noqa + ticketed | [8b64db4](https://github.com/maulinb/taa-strategy-library/commit/8b64db4)  | 131 | 7 of 9 samples pass (defcyc data, metatrader_nn timeout) | fixed |
| lint | I001 from incoming commits | Sort imports | [1b2fb6b](https://github.com/maulinb/taa-strategy-library/commit/1b2fb6b)  | 2 | ruff 0 | fixed |
| High | Machine-specific hardcoded paths | Repo-relative paths / env vars | [e48695b](https://github.com/maulinb/taa-strategy-library/commit/e48695b)  | 6 | compile/ruff clean | fixed |
| High | data_loader.py:94 silent cache overwrite | Back up to .bak + warn | [be830ec](https://github.com/maulinb/taa-strategy-library/commit/be830ec)  | 1 | 20 reruns load cache | fixed |
| High | Runner silent catches (8 sites) | log.warning with name+error | [ffdda09](https://github.com/maulinb/taa-strategy-library/commit/ffdda09)  | 1 | behaviour unchanged | fixed |
| High | Silent catches in 11 strategy files + stock_pit.py | logging.warning, control flow unchanged | [9830468](https://github.com/maulinb/taa-strategy-library/commit/9830468)  | 12 | behaviour unchanged | fixed |
| High | Repeated keys, closure bugs | Verified, not redone | [fd01d47](https://github.com/maulinb/taa-strategy-library/commit/fd01d47) [1d1cee3](https://github.com/maulinb/taa-strategy-library/commit/1d1cee3)  | – | 0 F601, closures bound | fixed |
| runner | Missing tickers not recorded | Missing_Tickers + Warnings_Logged columns; opt-in strict mode; QF-08 logging | [93bc2b9](https://github.com/maulinb/taa-strategy-library/commit/93bc2b9)  | 1 | not recorded | fixed |
| QF | QF-01–04 optimizer failures fell back silently (cvarconc, maxddopt, herc, ltdchrp, ocrp, opttrend, kmeansregime, cdaropt, cefmarkov) | Raise RuntimeError | [817629c](https://github.com/maulinb/taa-strategy-library/commit/817629c) (main), merged [abe9694](https://github.com/maulinb/taa-strategy-library/commit/abe9694) | 9 | not recorded | fixed |
| QF | QF-05 macroregime_taa partial history | Raise if latest fit fails | [b944b6a](https://github.com/maulinb/taa-strategy-library/commit/b944b6a)  | 1 | macroregime_mx 6.27%, Sharpe 0.41 | fixed |
| QF | QF-07 volume/volume2 synthetic fallbacks | Raise instead | [63c40fa](https://github.com/maulinb/taa-strategy-library/commit/63c40fa)  | 2 | 5 volume variants + volume2 emv run | fixed |
| QF | QF-10 kmeansregime matmul, QF-11 profitability 0% | Fixed | [aca2608](https://github.com/maulinb/taa-strategy-library/commit/aca2608)  | 5 | see QF CSV | fixed |
| QF | QF-05..09, QF-12 docs | Status + patches | [e852dd4](https://github.com/maulinb/taa-strategy-library/commit/e852dd4)  | 1 | – | doc |
| data | 13F prices, sp500 retry/--repair, PIT runner | Build/repair | [2e828e4](https://github.com/maulinb/taa-strategy-library/commit/2e828e4)  | 10 | tlh_stock clipped to 2015-01-02; tlh_stock_5pct 13.95% | fixed |
| data | Shared files, fundamentals, Yahoo 429 | Install files; FMP/FRED fallbacks; qvm drop unpriced | [4e56663](https://github.com/maulinb/taa-strategy-library/commit/4e56663)  | 7 | profitability 18.61/19.08%; mag7_regime 14.98%; volcarry 1.35%; bl_sector 12.30%; crisisrot 9.49%; fidcycle 9.65% | fixed |
| data | regimes KeyError Mkt-RF | Always self-load factor panel | [e69417a](https://github.com/maulinb/taa-strategy-library/commit/e69417a)  | 2 | regimes_similar 1.44%, combined 1.56%; qvm_base 13.02% | fixed |
| strategy fix | awesome, heikinashi KeyError on dates | Align on shared dates | [d6cbb58](https://github.com/maulinb/taa-strategy-library/commit/d6cbb58)  | 3 | awesome 7.29%/0.68; ha_maru3 6.22%/0.60; ha_maru1 9.31%/0.73 | fixed |
| strategy fix | sector_blacklitterman missing data | Shared cache fallback | [217b836](https://github.com/maulinb/taa-strategy-library/commit/217b836)  | 2 | bl_sector 12.34%/0.87 (12.30% in the 20:50 shared-file rerun) | fixed |
| speed | stockpick, olps_pattern, olps_relp, mlrank slow | BLAS single-thread, caches, vectorizing | [67043b3](https://github.com/maulinb/taa-strategy-library/commit/67043b3) [5ca341c](https://github.com/maulinb/taa-strategy-library/commit/5ca341c)  | 5 | outputs identical; stockpick still >900s | partial |
| month-end | Calendar month-end labels | trading_calendar.month_end helper | [6da0e4c](https://github.com/maulinb/taa-strategy-library/commit/6da0e4c)  | 1 | – | fixed |
| month-end | a–m batch | Last-trading-day labels | [29d202b](https://github.com/maulinb/taa-strategy-library/commit/29d202b) [b66b160](https://github.com/maulinb/taa-strategy-library/commit/b66b160) [82e30f2](https://github.com/maulinb/taa-strategy-library/commit/82e30f2) [8b02048](https://github.com/maulinb/taa-strategy-library/commit/8b02048) [5c2cc28](https://github.com/maulinb/taa-strategy-library/commit/5c2cc28) [b4f4c13](https://github.com/maulinb/taa-strategy-library/commit/b4f4c13) [8314e5f](https://github.com/maulinb/taa-strategy-library/commit/8314e5f) [bed0179](https://github.com/maulinb/taa-strategy-library/commit/bed0179) [3d75632](https://github.com/maulinb/taa-strategy-library/commit/3d75632)  | ~70 files | same-data deltas <1pp kept | fixed (6 reverted, below) |
| month-end | n–z batch | In progress | not yet committed | – | – | open |
| docs | Logs | STUDY_FAILURES / tickets | [b707c3a](https://github.com/maulinb/taa-strategy-library/commit/b707c3a) [bf8c263](https://github.com/maulinb/taa-strategy-library/commit/bf8c263) [a90ce23](https://github.com/maulinb/taa-strategy-library/commit/a90ce23) [9b2501c](https://github.com/maulinb/taa-strategy-library/commit/9b2501c) [fb777f9](https://github.com/maulinb/taa-strategy-library/commit/fb777f9) [4fa898a](https://github.com/maulinb/taa-strategy-library/commit/4fa898a)  | – | – | – |
| data | Bare currency codes (CAD/AUD/...) slipped into ticker lists | tools/check_tickers.py, pre-push step 6 (§7.6) | [cb9882c](https://github.com/maulinb/taa-strategy-library/commit/cb9882c) | – | 314 tickers / 431 files clean; throwaway file caught 4/4 | fixed |
| data | Yahoo drops delisted history (WBA) | FMP fallback only after Yahoo retries, logged by name, TAA_FMP_FALLBACK | [6f7443a](https://github.com/maulinb/taa-strategy-library/commit/6f7443a) | – | SPY Yahoo; WBA FMP 1980..2025-08-28; ZZZZQ reported missing | fixed |
| data | check_tickers gaps: bare USD/EUR, lowercase | Flag them; --resolve live Yahoo candidate search | [fda8af8](https://github.com/maulinb/taa-strategy-library/commit/fda8af8) | – | 342 tickers: 341 OK, WBA only | fixed |
| data | WBA in finrl | Keep via FMP history (President's decision) | [97f7051](https://github.com/maulinb/taa-strategy-library/commit/97f7051) | – | ticket closed | closed |
| data | Stale caches not detected | Freshness preflight, cache checks, --refresh-data, snapshot rebuild, end-of-run data_report.csv | [cbb9f4f](https://github.com/maulinb/taa-strategy-library/commit/cbb9f4f) | 2 | see STUDY_FAILURES | fixed |
| docs | Freshness / snapshot docs | AGENT_PROCEDURES §8.10, testdata README, STUDY_FAILURES | this commit | 4 | – | – |
| month-end | Calendar month-end labels in 9 files (gpm/gpmv daily loops skipped rebalances whose month-end had no panel row) | trading_calendar.month_end / last_trading_days / relabel_month_end | [903e5c5d](https://github.com/maulinb/taa-strategy-library/commit/903e5c5d) | 9 (+9 specs) | 21 modes, 0 omitted; gpm 6.44->7.45%, gpmv 6.35->8.01% (restored rebalances, signals bit-identical); 19 modes <=0.22pp; investclock unchanged | fixed |

## 3. Reverted and not-committed changes

| File | Same-data result | Outcome | Ticket |
|---|---|---|---|
| dga | 14.65 → 19.13 | reverted [6434ad5](https://github.com/maulinb/taa-strategy-library/commit/6434ad5)  | [row 70](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L70) |
| dmbear | 14.65 → 11.16 | reverted [6434ad5](https://github.com/maulinb/taa-strategy-library/commit/6434ad5)  | [row 71](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L71) |
| earnrev | earnrev_long_3m 8.06 → 2.87 | reverted [6434ad5](https://github.com/maulinb/taa-strategy-library/commit/6434ad5)  | [row 72](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L72) |
| gpm | 6.22 → 7.54 | reverted [6434ad5](https://github.com/maulinb/taa-strategy-library/commit/6434ad5)  | [row 73](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L73) |
| gpmv | 6.14 → 8.20 | reverted [6434ad5](https://github.com/maulinb/taa-strategy-library/commit/6434ad5)  | [row 74](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L74) |
| investclock | about −1.2pp | reverted [6434ad5](https://github.com/maulinb/taa-strategy-library/commit/6434ad5)  | [row 75](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L75) |
| merton_rule | merton1_standard 4.26 → 0.00 (FRED rf relabeled off price months) | never committed | [row 69](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L69) |
| magicquality | magic_combo −1.1pp | not committed | [row 76](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L76) |
| movement | +0.9pp | not committed | – |
| accruals, assetgrowth, conservative, dynmom | KeyError | not committed | [row 77](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L77) |
| 52wkhigh, acquirers_multiple, eydynamic | 0 tickers | not committed | [row 78](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L78) |
| lethalcombo, mag7_regime, bondui1, crisisrot, defcyc, fidcycle, fxcondmom, istec, metatrader_nn | data/timeouts | not committed | [row 79](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L79) |

Reason: a one-day label shift should not move results >1pp; these files likely join calendar-month and trading-day frames.

## 4. Behaviour changes to know about

- **7Twelve** restored to 12 funds: 5.89% → 6.83% CAGR [fd01d47](https://github.com/maulinb/taa-strategy-library/commit/fd01d47) .
- **Raise instead of fallback:** QF-05 [b944b6a](https://github.com/maulinb/taa-strategy-library/commit/b944b6a)  and QF-07 [63c40fa](https://github.com/maulinb/taa-strategy-library/commit/63c40fa)  now raise. QF-01–QF-04 optimizer failures now raise RuntimeError ([817629c](https://github.com/maulinb/taa-strategy-library/commit/817629c), 9 files, merged via [abe9694](https://github.com/maulinb/taa-strategy-library/commit/abe9694)).
- **Runner strict mode is opt-in** (REQUIRED_TICKERS attr or TAA_STRICT_TICKERS=1) [93bc2b9](https://github.com/maulinb/taa-strategy-library/commit/93bc2b9) .
- **regimes:** SPX history now starts 2006-11, not 1970 (FMP fallback) [4e56663](https://github.com/maulinb/taa-strategy-library/commit/4e56663) .
- **sp500_prices:** 15 columns filled from OHLCV Close, may not be dividend-adjusted (DWDP still empty).
- **Baseline drift from newer data, not code:** earnrev, pead, bac, consensus_canary (size not recorded in logs); goldhaven +2–3pp, ivol −4.8pp (same-data check shows no code delta).

## 2b. Pre-freeze main-branch fixes (merged 2026-10-16)

Fixes landed on main between the branch point (`ee6defb`) and the merge; the branch re-did or extended most of this work, but these rows are kept for the record.

| Area | What was wrong | Change | Commit(s) | Files | Test / result | Status |
|---|---|---|---|---|---|---|
| lint | 59 repeated keys in lazy_portfolios (F601) | Dedupe; restore 12-fund 7Twelve | [fd01d47](https://github.com/maulinb/taa-strategy-library/commit/fd01d47)  | 1 | 7Twelve 5.89% → 6.83% CAGR (intended) | fixed |
| lint | B023 closures (canslim, defcyc), F811, B006, E722 bare excepts, F403/F405 | Bind defaults, logging, explicit imports | [1d1cee3](https://github.com/maulinb/taa-strategy-library/commit/1d1cee3)  | 16 | Sample strategies identical | fixed |
| lint | B904/B905 | `from` chaining, zip strict= | [4ffd047](https://github.com/maulinb/taa-strategy-library/commit/4ffd047)  | 97 | not recorded | fixed |
| lint | Safe autofixes: whitespace, F541, E401, F401, I001 | ruff --fix (safe) | [3b3d2e0](https://github.com/maulinb/taa-strategy-library/commit/3b3d2e0) [6b16c04](https://github.com/maulinb/taa-strategy-library/commit/6b16c04) [0acd446](https://github.com/maulinb/taa-strategy-library/commit/0acd446) [98ef5a7](https://github.com/maulinb/taa-strategy-library/commit/98ef5a7) [6cf777a](https://github.com/maulinb/taa-strategy-library/commit/6cf777a)  | 28 / 20 / 10 / 127 / 442 | AST-safe | fixed |
| lint | E701/E702, F601 BUSLOANS, B033 | Split statements, dedupe | [75e927d](https://github.com/maulinb/taa-strategy-library/commit/75e927d) [f577ef5](https://github.com/maulinb/taa-strategy-library/commit/f577ef5) [875fa28](https://github.com/maulinb/taa-strategy-library/commit/875fa28)  | 40 / 3 / 2 | AST identical | fixed |
| lint | W291/W293 in docstrings, F401/I001/B028 | Strip, noqa, stacklevel=2 | [a48c8c0](https://github.com/maulinb/taa-strategy-library/commit/a48c8c0) [8da2a1d](https://github.com/maulinb/taa-strategy-library/commit/8da2a1d)  | 8 / 3 | AST identical | fixed |
| lint | F841/B007/B018 unused vars | Remove; 19 possible dropped-logic vars noqa + ticketed | [8b64db4](https://github.com/maulinb/taa-strategy-library/commit/8b64db4)  | 131 | 7 of 9 samples pass (defcyc data, metatrader_nn timeout) | fixed |
| lint | I001 from incoming commits | Sort imports | [1b2fb6b](https://github.com/maulinb/taa-strategy-library/commit/1b2fb6b)  | 2 | ruff 0 | fixed |
| High | Machine-specific hardcoded paths | Repo-relative paths / env vars | [e48695b](https://github.com/maulinb/taa-strategy-library/commit/e48695b)  | 6 | compile/ruff clean | fixed |
| High | data_loader.py:94 silent cache overwrite | Back up to .bak + warn | [be830ec](https://github.com/maulinb/taa-strategy-library/commit/be830ec)  | 1 | 20 reruns load cache | fixed |
| High | Runner silent catches (8 sites) | log.warning with name+error | [ffdda09](https://github.com/maulinb/taa-strategy-library/commit/ffdda09)  | 1 | behaviour unchanged | fixed |
| High | Silent catches in 11 strategy files + stock_pit.py | logging.warning, control flow unchanged | [9830468](https://github.com/maulinb/taa-strategy-library/commit/9830468)  | 12 | behaviour unchanged | fixed |
| High | Repeated keys, closure bugs | Verified, not redone | [fd01d47](https://github.com/maulinb/taa-strategy-library/commit/fd01d47) [1d1cee3](https://github.com/maulinb/taa-strategy-library/commit/1d1cee3)  | – | 0 F601, closures bound | fixed |
| runner | Missing tickers not recorded | Missing_Tickers + Warnings_Logged columns; opt-in strict mode; QF-08 logging | [93bc2b9](https://github.com/maulinb/taa-strategy-library/commit/93bc2b9)  | 1 | not recorded | fixed |
| QF | QF-01–04 optimizer failures fell back silently (cvarconc, maxddopt, herc, ltdchrp, ocrp, opttrend, kmeansregime, cdaropt, cefmarkov) | Raise RuntimeError | [817629c](https://github.com/maulinb/taa-strategy-library/commit/817629c) (main), merged [abe9694](https://github.com/maulinb/taa-strategy-library/commit/abe9694) | 9 | not recorded | fixed |
| QF | QF-05 macroregime_taa partial history | Raise if latest fit fails | [b944b6a](https://github.com/maulinb/taa-strategy-library/commit/b944b6a)  | 1 | macroregime_mx 6.27%, Sharpe 0.41 | fixed |
| QF | QF-07 volume/volume2 synthetic fallbacks | Raise instead | [63c40fa](https://github.com/maulinb/taa-strategy-library/commit/63c40fa)  | 2 | 5 volume variants + volume2 emv run | fixed |
| QF | QF-10 kmeansregime matmul, QF-11 profitability 0% | Fixed | [aca2608](https://github.com/maulinb/taa-strategy-library/commit/aca2608)  | 5 | see QF CSV | fixed |
| QF | QF-05..09, QF-12 docs | Status + patches | [e852dd4](https://github.com/maulinb/taa-strategy-library/commit/e852dd4)  | 1 | – | doc |
| data | 13F prices, sp500 retry/--repair, PIT runner | Build/repair | [2e828e4](https://github.com/maulinb/taa-strategy-library/commit/2e828e4)  | 10 | tlh_stock clipped to 2015-01-02; tlh_stock_5pct 13.95% | fixed |
| data | Shared files, fundamentals, Yahoo 429 | Install files; FMP/FRED fallbacks; qvm drop unpriced | [4e56663](https://github.com/maulinb/taa-strategy-library/commit/4e56663)  | 7 | profitability 18.61/19.08%; mag7_regime 14.98%; volcarry 1.35%; bl_sector 12.30%; crisisrot 9.49%; fidcycle 9.65% | fixed |
| data | regimes KeyError Mkt-RF | Always self-load factor panel | [e69417a](https://github.com/maulinb/taa-strategy-library/commit/e69417a)  | 2 | regimes_similar 1.44%, combined 1.56%; qvm_base 13.02% | fixed |
| strategy fix | awesome, heikinashi KeyError on dates | Align on shared dates | [d6cbb58](https://github.com/maulinb/taa-strategy-library/commit/d6cbb58)  | 3 | awesome 7.29%/0.68; ha_maru3 6.22%/0.60; ha_maru1 9.31%/0.73 | fixed |
| strategy fix | sector_blacklitterman missing data | Shared cache fallback | [217b836](https://github.com/maulinb/taa-strategy-library/commit/217b836)  | 2 | bl_sector 12.34%/0.87 (12.30% in the 20:50 shared-file rerun) | fixed |
| speed | stockpick, olps_pattern, olps_relp, mlrank slow | BLAS single-thread, caches, vectorizing | [67043b3](https://github.com/maulinb/taa-strategy-library/commit/67043b3) [5ca341c](https://github.com/maulinb/taa-strategy-library/commit/5ca341c)  | 5 | outputs identical; stockpick still >900s | partial |
| month-end | Calendar month-end labels | trading_calendar.month_end helper | [6da0e4c](https://github.com/maulinb/taa-strategy-library/commit/6da0e4c)  | 1 | – | fixed |
| data | Bare currency codes (CAD/AUD/...) slipped into ticker lists | tools/check_tickers.py, pre-push step 6 (§7.6) | [cb9882c](https://github.com/maulinb/taa-strategy-library/commit/cb9882c) | – | 314 tickers / 431 files clean; throwaway file caught 4/4 | fixed |
| data | Yahoo drops delisted history (WBA) | FMP fallback only after Yahoo retries, logged by name, TAA_FMP_FALLBACK | [6f7443a](https://github.com/maulinb/taa-strategy-library/commit/6f7443a) | – | SPY Yahoo; WBA FMP 1980..2025-08-28; ZZZZQ reported missing | fixed |
| data | check_tickers gaps: bare USD/EUR, lowercase | Flag them; --resolve live Yahoo candidate search | [fda8af8](https://github.com/maulinb/taa-strategy-library/commit/fda8af8) | – | 342 tickers: 341 OK, WBA only | fixed |
| data | WBA in finrl | Keep via FMP history (President's decision) | [97f7051](https://github.com/maulinb/taa-strategy-library/commit/97f7051) | – | ticket closed | closed |
| data | Stale caches not detected | Freshness preflight, cache checks, --refresh-data, snapshot rebuild, end-of-run data_report.csv | [cbb9f4f](https://github.com/maulinb/taa-strategy-library/commit/cbb9f4f) | 2 | see STUDY_FAILURES | fixed |
| docs | Freshness / snapshot docs | AGENT_PROCEDURES §8.10, testdata README, STUDY_FAILURES | this commit | 4 | – | – |

## 5. Open tickets

- **Needs President's decision:** QF-06 owner decision, QF-12 changes 2022 results ([QF CSV](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/QUALITY_FIX_TICKETS.csv)); merge fix-exit1 → main.
- **Month-end hand conversions:** [rows 69–79](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L69).
- **Runner:** fail-on-missing ([row 66](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L66)), :371 noise ([row 67](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L67)).
- **Speed:** stockpick/stockpick_pit >900s ([row 53](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L53)).
- **Data:** regimes SPX truncation ([row 54](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L54)), tlh_stock membership ([row 68](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L68)).
- **Possible dropped logic (F841):** [rows 55–65](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L55).
- **Copy-paste cleanup:** DEDUPE ([row 80](https://github.com/maulinb/taa-strategy-library/blob/fix-exit1/docs/proposed_tickets.csv#L80)).

## 6. Remaining work

1. Month-end n–z batch: rerun with full data, same-data check, revert >1pp moves (trendycmacro, qmj flagged).
2. stockpick, stockpick_pit, olps_meta, mlrank's remaining 4 modes: one-at-a-time reruns.
3. Full library rerun on fix-exit1 + final ruff check.
4. President's yes on merging into main.
