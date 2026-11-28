# Morning summary — autofix overnight

**As of:** 2026-10-16 ~5:52 AM PDT

## Where things stand
- **All four prerequisites are done and pushed:** refactor (RF0–RF4), approved fixes (crowddiv, 7Twelve, double lag, virag), haa3/daa fixes, independent tests.
- **Cross-section gate passed:** 70-strategy sample, **97.1% strict (67/69)**. See `docs/CROSS_SECTION_RESULTS.md`.
- **Full rerun (started 3:02 AM PT on `e13414f`):** light done; heavy lane still running (stockpick_pit ~2h50 in; 11 remaining incl. OLPS/ML; do not kill). Done **506/517**. **486/506 = 96.0% pass-or-explained**. Live report: `docs/FULL_RERUN_2026-10-16.md`.
- Remaining open: ~19 CAGR drifts with code-since-baseline (ticketed >1.5pp or under review); 1 start drift (tutor_student_keller, ticketed); 11 heavy jobs pending.

## Fixed / explained ~5:50 AM
| ID | Commit | What | Results change |
|----|--------|------|----------------|
| FX-SNAPDATA-02 | (data only) | `vfisx_daily.csv`, `finra_shortinterest.parquet`, `spf_recession_tbond.csv` into testdata_snapshot; unblocks stockmom3 + shortinterest | n/a (data) |
| FX-EXPLAIN-DSVINTAGE-04 | (docs / FX-DOCS-24) | stockmom3 / shortinterest / lazy tip≡63a70cd class; vintage vs 10-15 BL (worst 4.81 / 3.34 / 0.89pp) | n/a (explain) |
| Tip confirm | (no new code) | haa_gold2x/simple2x, dmscatalyst/dynamicmacro/inflationcompass, spfrecession pass on tip+snapshot | confirms prior FIXED_AFTER |

## Fixed / explained ~5:15 AM
| ID | Commit | What | Results change |
|----|--------|------|----------------|
| FX-EXPLAIN-DSVINTAGE-03 | (docs / FX-DOCS-22) | 8 lint/path/QF-tagged <=1.5pp drifts tip==63a70cd on snapshot (breakdown, jump01, gzkelly, dfzweig, gtaa4, dynmom, volume2, shootingstar). 0 mismatches. | n/a (explain) |

## Fixed / explained ~5:00 AM
| ID | Commit | What | Results change |
|----|--------|------|----------------|
| FX-EXPLAIN-DSVINTAGE-02 | (docs / FX-DOCS-21) | 13 pure-DATA_SOURCES <=1.5pp drifts tip==63a70cd on snapshot (babcrash, kalmantrend, elm, rvolshifter, goldsilver, quantmom_fip, ma_hull, nightmom, shorttrend, quantpedia_gtaa, ma_adaptive, tqqqband, vixadaptive). Skipped path/lint/QF. 0 mismatches. | n/a (explain) |

## Fixed / explained ~4:55 AM
| ID | Commit | What | Results change |
|----|--------|------|----------------|
| FX-EXPLAIN-DSVINTAGE-01 | (docs / FX-DOCS-20) | Sampled 5 DATA_SOURCES-listed drifts (adaptiveaa, openmomentumtrio, ma_guppy, bab, 52wkhigh): tip==63a70cd on snapshot → data vintage not 5fa559b | n/a (explain) |
| PANEL scan | (no code) | eaa/haavrp pass; vaa8 pass-nobl; openmom not start-truncation | none |

## Fixed ~4:50 AM
| ID | Commit | What | Results change |
|----|--------|------|----------------|
| FX-TUTOR-BL-01 | `0abfc97` (regression-baselines) | Refresh 6 tutor_student baseline rows; tutors = baa4 g12 / daa3 | baseline only |

No new CAGR code fix (scanned usdma/openmom/ma_triple — no clear PANEL/SELF_LOADING). tutor_student now **pass** vs refreshed BL on local render.

## Fixed / explained ~4:20 AM (see CHANGE_LOG ~4:20 AM entry)
| ID | Commit | What | Results change |
|----|--------|------|----------------|
| FX-AAHIDE-01 | `27e69d2` | aahide SELF_LOADING + DATA_SOURCES; common-start had cut 10m sleeve MA warm-up (3.46%→4.04%) | yes — restores baseline (+0.00pp snapshot) |
| FX-PAA2-01 | `9e6b978` | ProtectiveAssetAllocation PANEL_UNIVERSE; start 2009-05→2008-02 restored | yes — +0.00pp snapshot |
| FX-EXPLAIN-START-01 | (docs) | wdppo/newfound/volretro + stale-baseline start explains; 3 tickets (tutor_student*) | n/a |
| FX-EXPLAIN-ME-01 | (docs) | 18 strategies with month-end label commits and <=1.5pp CAGR drift explained as approved last-trading-day labelling; comcarry pre-ME confirm; idiomom NOT explained (pre-ME already drifted) | n/a (explain) |

Tickets: ME-keep >1.5pp (ivol/liqmom/pead/syyshort); DS/path >1.5pp (portfolioinsurance/flexshort/usdma/lethalcombo/ma_triple/qmj/stockmom); idiomom pre-ME data-vintage.

### Fixed ~4:00 AM (see CHANGE_LOG ~4:00 AM entry)
| ID | Commit | What | Results change |
|----|--------|------|----------------|
| FX-T5YIE-01 | `9362722` | dmscatalyst/dynamicmacro/inflationcompass local FRED caches in snapshot | no (live unchanged; snapshot ~0.1pp) |
| FX-SNAPDATA-01 | data only | `fredmd_full.csv` into snapshot | taamacro25 6.67% vs 7.53% (vintage) |

Triage: 17 start drifts = panel common-start (baseline `91dc45b` predated latest asset). tlh_stock snapshot PIT ticket.

### Fixed ~3:20 AM (each its own commit; see CHANGE_LOG ~3:20 AM entry)
| ID | Commit | What | Results change |
|----|--------|------|----------------|
| FX-DSJUNK-01 | `a7184ea` | CAPE/CORP labels truncated 4 strategies to 2022 | yes — back to baseline |
| FX-DSJUNK-02 | `977d657` | physmom/sop J/P tokens; SELF_LOADING | no |
| FX-DSJUNK-03 | `a1d2e04` | sector_andreu/xsmom/breakdown J/P | no |
| FX-DSJUNK-04 | `e688529` | metatrader_nn META label | yes — review |
| FX-TACYLD-01 | `6c98a75` | tacticalyield FRED month align | yes — review |
| FX-HAA2X-01 | `a392ab2` | haa_gold2x/haa_simple2x PANEL_UNIVERSE | no — matches baseline |
| FX-TESTDATA-SYNC-01 | `79200e3` | snapshot sync vs required_tickers.csv | no |
| FX-SPF-01 | `6d23795` | spfrecession curated SPF file | yes — unblocks (7.25%) |

## Still to do
- Finish heavy lane (stockpick_pit + olps_relp); finalize FULL_RERUN.
- **tutor_student baselines refreshed** on regression-baselines `0abfc97` (FX-TUTOR-BL-01). Work remaining: ~40 CAGR drifts (ticketed >1.5pp); **1** start drift (tutor_student_keller faa_student). tutor_student/vixbackreentry closed.
- **7 deferred decisions** still OPEN (ADOPTION_GUIDE options already thorough; leave open): tqqquptrend MATE, month-end hand conversions, olps_meta survivorship, olps_pattern runtime, maxddopt QF-12, dmsblends short history, regimes pre-2006.
- Disk ~85%.

## Prior tonight

## Prior tonight

**As of:** 2026-10-16 2:16 AM PDT


## Done tonight (this push)

| ID | Commit | What |
|----|--------|------|
| FX-PATH-03 | `55d454f` | 23 strategies: bare ensure + data/ hardpath (and join-around-ensure) → ensure_cache return |
| FX-DOCS-13 | (this commit) | CHANGE_LOG + ADOPTION + MORNING |

### Snapshot sample (PATH-03)
| Strategy | Key result | Notes |
|----------|------------|-------|
| bondintl | bnd 2.57% from 2014-06-30 | exact vs baseline; keep |
| bondintl | em 1.79% from 2014-06-30 | start vs baseline 2008-12-31 = panel/VWOB; path-only |
| erbmom | ts12 1.24% / ts6 4.43% | ~0.16pp vs baseline; same-file path-only |
| defrot | 4tier 8.63% / 2tier 13.64% / with_bil 8.73% from 2013-07-31 | exact vs baseline |
| feargreed | trend 7.39% / contrarian 9.70% / sso 12.83% from 2011-01-03 | exact vs baseline |

Reverts: **none**. 23 PATH files. §7.6 clean on touched.

### Indep / gate
- **qlib_tra finished 3/3 pass** (FX-INDEP-05 / DOCS-14): tra_k1 **12.92%**, tra_k4 **14.87%**, mom50_tra20 **14.04%**; start **2018-02-01**.
- Heavy indep list complete; lookahead done. Gate readiness documented on tip — **CROSS_SECTION / full suite / stockpick_pit NOT started**.
- **7 deferred decisions** still OPEN. LINT-F841 resolved on tip (`d0aaadc`). Untouched this push.
- Disk ~84%.

## Prior tonight

## Done tonight (this push)

| ID | Commit | What |
|----|--------|------|
| FX-LINT-F841-01 | `d0aaadc` | 14 files: delete unused locals (11 LINT-F841 tickets); `_w_eq` unpack |
| FX-INDEP-05 | (docs) | qlib_tra 3/3 pass after rc=143; parquet ticket closed |
| FX-DOCS-14 | (this commit) | CHANGE_LOG + ADOPTION + MORNING + tickets + INDEPENDENT_TESTS |

### Indep / gate
- **qlib_tra complete:** 3/3 pass (tra_k1 12.92% / tra_k4 14.87% / mom50_tra20 14.04%); prior timeout `rc=143` then success `rc=0`.
- **Heavy indep list complete** (olps_pattern, mlrank, metatrader_nn, qlib_tra, olps_meta/relp, soxlsoxspair post-fix). Lookahead lane done.
- **Gate readiness (document only):** refactor RF0–RF4 pushed; triage approved fixes pushed; indep heavy complete including qlib_tra. **CROSS_SECTION / full suite / stockpick_pit NOT started this run** (another agent may own the gate; prefer not to start here).
- **LINT-F841:** all 11 tickets `[RESOLVED d0aaadc]`.
- **7 deferred decisions** still OPEN (ADOPTION Deferred writeups intact). DEDUPE still `[IN PROGRESS]` (near-duplicates).
- Disk ~84%. PATH-03 executor owns `/workspace/wt-autofix-run` (untouched).

## Prior tonight

## Done tonight (this push)

| ID | Commit | What |
|----|--------|------|
| FX-PATH-02 | `1b14cd9` | 30 strategies: bare ensure + DATA hardpath → ensure_cache return |
| FX-PATH-02b | `0fd9b3a` | cboe `_with_data` ensure_cache import (F821); piotroski import tidy |
| FX-OLPS-PATH-01 | `e442a0b` | olps_pattern `_load_ohlcv` via ensure_cache return |
| FX-DOCS-12 | (this commit) | CHANGE_LOG + ADOPTION + MORNING |

### Snapshot sample (PATH-02)
| Strategy | Key result | Notes |
|----------|------------|-------|
| awesome | cross/zero 6.34% from 2007-05-30 | path-only, keep |
| bollinger | revert 5.64% / breakout 1.58% / w 0.94% from 1993-02-26 | keep |
| oops | long 3.65% / longshort 2.60% / gap 3.42% from 1993-01-29 | matches paper map |
| keltner | revert 3.64% / breakout 4.93% / mid 3.84% from 1993-01-29 | keep |

Reverts: **none**. 30 PATH files + 1 OLPS path file.

### Indep / gate
- **olps_pattern** finished (`rc=0` in indep progress).
- **Lookahead lane** done (la_progress complete).
- **Heavy lane:** re-running `qlib_tra` (prior attempt `rc=143` timeout; currently live ~12+ min). Gate **not** clear — no CROSS_SECTION / full suite / stockpick_pit restart.
- Do **not** edit `ensure_cache.py` or `strategy_qlib_tra.py` while indep owns qlib.
- **7 deferred decisions** still open. LINT-F841 + olps identical-modes (#94) open. Untouched.
- Disk ~84%.

## Prior tonight

## Done tonight (this push)

| ID | Commit | What |
|----|--------|------|
| FX-PATH-01 | `650d484` | 16 strategies: taa_prices (+ sibling caches) via ensure_cache return |
| FX-REGPROXY-429-01 | `a30706d` | regime_proxies retry×3 + taa_prices SPY/QQQ fallback |
| FX-DOCS-11 | (this commit) | CHANGE_LOG + ADOPTION + MORNING + tickets |

### Snapshot sample (PATH-01)
| Strategy | Key result | Notes |
|----------|------------|-------|
| preholiday | 3.30% / 0.89% from 1993-01-29 | keep |
| turntuesday | basic 6.57% / strong 4.98% / zero 4.20% | keep |
| vixburst | −1.01% / Sh −0.04 / MaxDD −81.50% | matches docstring |
| ixtsm | 12m 9.07% / Sh 1.02 from 2008-05-30 | matches STUDY_FAILURES |
| regproxy | compileall only | — |

Reverts: **none**. All 16 PATH files changed.

### Tickets this push
- `[RESOLVED]` Registry probe noisy → FX-REGPROBE-01 `499670c`.
- DEDUPE `[IN PROGRESS]`: RF0–RF4 stage-1 (loaders/metrics/month-end) done on tip; keep open for near-duplicates / globals helpers.
- Yahoo-429 row: regime_proxies closed via REGPROXY-429-01.
- Deferred OPEN President + LINT-F841 untouched.

### Tip / gate
- Tip after this push: see `git rev-parse origin/fix-exit1`.
- **Gate still blocked:** independent tests still RUNNING. Do not edit strategy_olps_pattern.py / tools/indep_harness.py / strategy_tlh_stock.py. No CROSS_SECTION / full suite.
- **7 deferred decisions** still open. Untouched.
- Disk ~84%.
- **Skipped:** minervini nondeterminism; QLibTRA; empty-write ensure_cache validation.

## Prior tonight

## Done tonight (this push)

| ID | Commit | What |
|----|--------|------|
| FX-ATOM-31 | `74264d8` | pull_pcr flock via `atomic_write_preamble_csv` |
| FX-JET-02 | `77ff12d` | jetsholiday ensure_cache return paths |
| FX-ELECTION-02 | `27bdc59` | electiondrift ensure_cache return path |
| FX-RTRC-STRAT-01 | `1e9197a` | rtrc taa_prices via ensure_cache return |
| FX-NAAIM-02 | `739ae05` | naaim CSV via ensure_cache returns |
| FX-SECTOR-429-01 | `24c02f1` | sector_etf_11 retry + taa_prices fallback |
| FX-DOCS-10 | (this commit) | CHANGE_LOG + ADOPTION + MORNING + tickets |

### Snapshot smokes
| Strategy | Result |
|----------|--------|
| jetsholiday (main, paper window) | pre 8.87% / full 16.85% / spread 8.83% — path-only, keep |
| electiondrift (main, paper window) | 0.47% / 0.08% / ief 0.35% — path-only, keep |
| rtrc | 6.84% / Sh 0.59 / MaxDD -27.13% from 2002-07-31 — keep |
| naaim | compile OK; snapshot lacks naaim_exposure.csv → offline import fail (noted) |
| sector_etf_11 | compileall only |

### Tickets this push
- `[RESOLVED]` load_prices_with_fallback shared-cache write (already flock+temp+replace; cite data_loader).
- `[RESOLVED]` Atomic-write coverage (ATOM-31 closes pull_pcr).
- `[RESOLVED]` Yahoo-429 sector builders (SECTOR-429-01 + prior REG-01).
- Deferred OPEN President + LINT-F841 untouched.

### Tip / gate
- Tip after this push: see `git rev-parse origin/fix-exit1`.
- **Gate still blocked:** independent tests still RUNNING. Do not edit strategy_olps_pattern.py / tools/indep_harness.py / strategy_tlh_stock.py / strategy_waffr.py. No CROSS_SECTION / full suite.
- **7 deferred decisions** still open. Untouched.
- Disk ~84%.
- **Skipped:** FX-QLIB-01 (no sp500_ohlcv hardpath anti-pattern in strategy_qlib_tra.py).

## Prior tonight

## Done tonight (this push)

| ID | Commit | What |
|----|--------|------|
| FX-RTRC-01 | `620d561` | local-first Shiller ie_data.xls (TAA_DATA_DIR / data/) before network |
| FX-ATOM-30 | `b54e0fc` | 29 TMP+replace cache builders → atomic_io flock writers |
| FX-DOCS-09 | (this commit) | CHANGE_LOG + ADOPTION_GUIDE + MORNING_SUMMARY + proposed_tickets |

### RTRC smoke
- `TAA_DATA_DIR=/workspace/testdata_snapshot` → local `/workspace/testdata_snapshot/data/ie_data.xls` (1845×4, TRCAPE 1725 non-null). Binary not committed.

### ATOM-30
- 29 files converted; **skipped** `pull_pcr.py` (custom header write). train_finrl/analyze_* untouched.
- compileall + ruff clean. No network builds / no result change.

### Tickets this push
- `[RESOLVED]` Pre-existing ruff format drift → FX-FMT-01 `4f2de60`.
- `[RESOLVED]` RTRC Shiller timeout → FX-RTRC-01 `620d561`.
- Atomic-write coverage: ATOM-30 noted; **stays open** only for pull_pcr (+ non-cache writers).
- Deferred OPEN President rows untouched.

### Tip / gate
- Tip after this push: see `git rev-parse origin/fix-exit1`.
- **Gate still blocked:** independent tests still RUNNING in `/workspace/wt-indep` (olps_pattern + lookahead). Do not edit strategy_olps_pattern.py / tools/indep_harness.py / strategy_tlh_stock.py / strategy_waffr.py. No CROSS_SECTION / full suite.
- **7 deferred decisions** still open. Untouched.
- Disk ~84%.
- Optional FX-SECTOR-429-01 **skipped** (no clear empty-frame crash + safe taa_prices fallback without ensure_cache edits).

## Prior tonight

## Done tonight

### FMT / REGPROBE / CSV / DOCS (this push)
| ID | Commit | What |
|----|--------|------|
| FX-FMT-01 | `4f2de60` | ruff format `data_loader.py` + `run_all_strategies.py` (AST-identical) |
| FX-REGPROBE-01 | `499670c` | registry probe failures → debug; one warning if none matched |
| FX-CSV-01 | `e2f8162` | `tools/check_csv_columns.py` + ensure_cache sample; §7.6 step 7 |
| FX-DOCS-06 | (this push) | CHANGE_LOG + MORNING_SUMMARY + 9 tickets [RESOLVED] + ADOPTION rows |

### Tip note
Rebased onto `9087dcf` (FX-INDEP-02/03) before push.

### Triage / Turtle / Atom (already on tip)
| Item | Result |
|------|--------|
| QF-06 crowddiv | landed `18b30ee` (+ docs `1b75542`): raise on unreadable `carry_divyields.csv` |
| TURTLE-01 / 01b / 01c | `79b0c54` / `155907b` / `57a2eed` ensure_cache return paths |
| ATOM-26/27 | `3cf9aed` build_divyield_cache + build_rtrc_cache atomic CSV |

### **Blocker for refactor**
FX-RF2 in `wt-refactor` replaced turtlesoup/turtle_multi `run()` MultiIndex guard with `return self.run_daily_direct(S)`, causing `KeyError ('SPY','High')` on close panels. Tip still has the correct guard; **refactor must restore it before push/rebase**.

### Tickets marked [RESOLVED] this push
soxlsoxspair VIX (`FX-SOXL-01`), mag7 asserts (`FX-MAG7-01`×2), yfinance offline (`FX-OFF-01/01b`), pull_regimes IndexError (`FX-REG-01`), pull_sector_pe constituents (`FX-SPE-01`), tlh_stock offline Yahoo (`FX-TLH-01`), vrba offline (`FX-VRBA-01`), corrupt CSV audit (`FX-CSV-01`). Crowddiv QF-06 already FIXED in QUALITY_FIX_TICKETS. Atomic-write *coverage* and Yahoo-429 *retry* tickets left open (incomplete). Deferred/OPEN President rows untouched.

## Prior tonight

### Turtle / OHLC path + atomics (earlier)
| ID | Commit | What |
|----|--------|------|
| FX-TURTLE-01 | `79b0c54` | turtlesoup: read OHLC/prices via ensure_cache return |
| FX-TURTLE-01b | `155907b` | turtle_multi: same for OHLC |
| FX-TURTLE-01c | `57a2eed` | atrtiming + donchian_ma: same for substack/turtle/prices |
| FX-ATOM-26/27 | `3cf9aed` | build_divyield_cache + build_rtrc_cache atomic CSV |
| FX-SUB-01 | note only | builder has SPY; snapshot substack_ohlc lacks High_SPY — refresh on next testdata build |
| FX-DOCS-05 | (this push) | CHANGE_LOG + MORNING_SUMMARY |

Snapshot turtlesoup: 4/4 modes OK, CAGR match snapshot baseline (0.0pp).

**s1pre note for refactor:** KeyError `('SPY','High')` on wt-refactor is from `run()` always forwarding close panel `S` into `run_daily_direct`; not from missing SPY in turtle_etf parquet.

### Triage / President decisions 5,7,8,9 (`18b30ee`)
| Item | Result |
|------|--------|
| QF-06 crowddiv | raise RuntimeError on unreadable `carry_divyields.csv`; missing → None (labelled proxy). Snapshot: start 1997-06-02, CAGR **4.54%**, Sharpe **0.373** (baseline 4.64%/0.379; readable cache → behaviour unchanged aside from data drift). |
| 7Twelve | already 12 funds on tip (`fd01d47`); confirmed. |
| double lag | russelldms/goldxmomentum/mctriplet/dmsltgain — no inner `B_d.shift(1)` on tip; confirmed. |
| virag | already `trading_calendar.month_end`; confirmed. |
| Deferred 1,2,3,4,6,10,11 | marked `[OPEN - President to decide later]` in proposed_tickets / QF-12. |

Note: triage landed as one combined commit `18b30ee` (not separate FX-QF06-01 / FX-DOCS-TRIAGE) because it was already on origin/fix-exit1 when the restart finished; no force-rewrite.

## Prior tonight


### REG / SPE / TLH (this push)
| ID | Commit | What |
|----|--------|------|
| FX-REG-01 | `472c2cc` | pull_regimes_macro: empty Yahoo+FMP → RuntimeError (no IndexError) |
| FX-SPE-01 | `511583f` | pull_sector_pe: ensure_cache constituents; atomic CACHE write |
| FX-TLH-01 | `c82c336` | strategy_tlh_stock: refuse live Yahoo offline/snapshot |
| FX-FMT-01 | skipped | data_loader / run_all busy under wt-refactor |
| FX-DOCS-04 | (this push) | CHANGE_LOG + MORNING_SUMMARY + ADOPTION_GUIDE |


### Atomic builders (`fix-exit1`)
| ID | Commit | Files |
|----|--------|-------|
| FX-ATOM-01 | `8bae938` | `data/atomic_io.py` (new helper) |
| FX-ATOM-02 | `33d1a3a` | `pull_reliefgate.py` |
| FX-ATOM-03 | `5af8a17` | `pull_turtle_etf_ohlc.py` |
| FX-ATOM-04 | `17984f9` | `pull_vixterm_cache.py` (+ refuse header-only) |
| FX-ATOM-05 | `fea8440` | `pull_soxlsoxs.py` (+ refuse empty/partial) |
| FX-ATOM-06 | `95ba912` | `pull_substack_ohlc.py` |
| FX-ATOM-07 | `207aca6` | `pull_vix3m_cache.py` |
| FX-ATOM-08 | `2bdcc5e` | `pull_ovx_cache` / `pull_bil_cache` / `pull_dbb_cache` |
| FX-ATOM-09 | `7ff0db5` | `pull_volcarry_cache.py` |
| FX-ATOM-10 | `2582aaf` | `pull_sgtrend_etf_ohlc` / `pull_regime_proxies` |
| FX-ATOM-11 | `4017c8b` | `pull_tqxdiv_ohlcv.py` |
| FX-ATOM-12 | `be84245` | `pull_cboe_optidx.py` |
| FX-ATOM-13 | `b35735d` | `pull_fx_g10.py` |
| FX-ATOM-14 | `9eb2d61` | `pull_ohlcv.py` |
| FX-ATOM-15 | `5fbef00` | `pull_feargreed.py` |
| FX-ATOM-16 | `f0bb1df` | `pull_finra_shortinterest.py` |
| FX-ATOM-17 | `3c744a1` | `pull_13f.py` |
| FX-ATOM-18 | `5bc0518` | `pull_missing_tickers.py` (unavailable list) |
| FX-ATOM-19 | `326d465` | `pull_baml_spread` + `pull_tips_yield` |
| FX-ATOM-20 | `0d835e2` | `pull_cashoverlay` + `pull_networkmom` |
| FX-ATOM-21 | `2028d94` | `pull_country_etf_panel` |
| FX-ATOM-22 | `991e6ae` | `pull_french_industry_daily` |
| FX-ATOM-23 | `080c651` | `pull_fredmd_full` + `goldmanbb` + `kmeans_fredmd` |
| FX-ATOM-24 | `8cea54b` | `pull_blitzvv_valuation` |
| FX-ATOM-25 | `a293920` | `pull_nordea_prices` |

Pattern: `data.atomic_io` temp+`os.replace` under flock; refuse empty/header-only/partial so a failed download never clobbers a prior good cache.

### Offline / VRBA
| ID | Commit | What |
|----|--------|------|
| FX-OFF-01 / 01b | `3d888ec` / `64e5c4c` | data_loader: offline/snapshot → cache-only; `_yf_close` hard-raises |
| FX-VRBA-01 | `ba3700d` | strategy_vrba: missing gspc cache offline → RuntimeError (vrba_2013 fail-loud) |

### Strategy / baselines (earlier tonight)
| ID | Commit | What |
|----|--------|------|
| FX-SOXL-01 | `49377bf` | SoxlSoxsPair: map runner-panel `^VIX`/RF |
| FX-MAG7-01 | `15cff13` | Mag7Regime: clearer RuntimeError on empty history / no weights |
| FX-BAA4-01 | code on fix-exit1 + baseline `5bfb073` | baa4 per-mode `PANEL_UNIVERSE` |
| FX-SENT-01 | baseline `2239f9e` | sentiment_canary baselines |

### Docs
| ID | Commit | What |
|----|--------|------|
| FX-DOCS-01 | `9913f67` / `fa2a1a1` | ADOPTION_GUIDE, CHANGE_LOG, MORNING_SUMMARY |
| FX-DOCS-02 | `be4f48f` | Refresh + ATOM-08..18 |
| FX-DOCS-03 | `1c38b7d` | ATOM-19..25 + OFF/VRBA + AGENT_PROCEDURES §8.7 |
| FX-DOCS-04 | (this push) | REG/SPE/TLH + ADOPTION_GUIDE rows |

## Already on origin/fix-exit1 (other agents)
- dedupe stage 1 `taa_common` (`9f46bce`)
- Independent tests: 6 strategies (`73a7810`)
- CLEANUP/SPEEDUP/SIGNALS proposals (`f463ab8`)

## Pass rates / gates
- Full-suite and ~60-strategy 90% sample gate: **NOT started** (blocked until refactor + triage + indep + haa3/daa finish).
- Disk: **~84%** (`/workspace` ~100G/126G used).

## Still open — President deferred decisions (ADOPTION_GUIDE)
1. tqqquptrend MATE
2. Month-end hand conversions
3. olps_meta survivorship
4. olps_pattern runtime
5. maxddopt QF-12
6. dmsblends short history
7. regimes pre-2006 / FMP truncation

## What's left / blockers
- Wait for live worktrees before sample gate / full rerun.
- Do not push main / force-push / open PRs.
- Remaining non-atomic builders: scan again later if any `pull_*.py` still write in-place.
- FX-FMT-01 (ruff format data_loader/run_all) deferred until refactor idle.

## Parallel note
Autofix did not touch crowddiv / proposed_tickets / QUALITY_FIX_TICKETS (triage `18b30ee` did). Autofix also left indep_harness / commdualmom / ensure_cache call sites / loader ticker aliases / touch.txt strategies alone.
