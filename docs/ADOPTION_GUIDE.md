> **Ticket-system retirement (2026-10-16):** `docs/proposed_tickets.csv`,
> `docs/QUALITY_FIX_TICKETS.csv`, and `docs/problem_reports.db` are **retired** —
> kept for history only, do not add to them. GitHub Issues is the system of
> record. References to these files below are historical.

# Adoption Guide — `origin/fix-exit1` since `origin/main`

Generated 2026-10-16 ~2:16 AM PT for Spark / the President. Groups every non-merge commit on `origin/fix-exit1` that is not yet on `origin/main` (see `git log origin/main..origin/fix-exit1`). Metrics and statuses are taken from `docs/FIX_SUMMARY.md`, `docs/STUDY_FAILURES.md`, and commit messages — not invented.

**How to use:** each row can be cherry-picked or reverted on its own where dependencies allow. Prefer adopting Set 1 first, then tooling (Set 3), then review Set 2 with baselines, then docs.

**Baseline branch:** intentional result refreshes live on `regression-baselines` (`docs/baselines/strategy_baselines_2026-10-15.csv`), not on `fix-exit1`.

---

## 1. Behaviour unchanged (safe to adopt)

Lint / logging / path / report-column changes that keep strategy math the same (AST-identical or explicitly "control flow / outputs unchanged").

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `55d454f` | FX-PATH-03: 23 strategies caches via ensure_cache return (snapshot: bondintl/erbmom/defrot/feargreed; defrot+feargreed exact) | none | **adopt** |
| (FX-DOCS-13) | CHANGE_LOG/ADOPTION/MORNING for PATH-03 | none | **adopt** |
| `d0aaadc` | FX-LINT-F841-01: remove unused locals in 14 strategies (11 tickets); `_w_eq` unpack | none | **adopt** |
| (FX-DOCS-14 / FX-INDEP-05) | qlib_tra indep 3/3 pass; LINT tickets closed; gate readiness note (no CROSS_SECTION) | none | **adopt** |
| `0fd9b3a` | FX-PATH-02b: cboe _with_data ensure_cache import + piotroski import tidy | none | **adopt** |
| `1b14cd9` | FX-PATH-02: 30 strategies caches via ensure_cache return (snapshot sample: awesome/bollinger/oops/keltner) | none | **adopt** |
| `e442a0b` | FX-OLPS-PATH-01: olps_pattern _load_ohlcv via ensure_cache (compile/import smoke) | none | **adopt** |
| (FX-DOCS-12) | CHANGE_LOG/ADOPTION/MORNING; indep olps_pattern rc=0; qlib_tra heavy retry; lookahead done | none | **adopt** |
| `650d484` | FX-PATH-01: 16 strategies taa_prices (+ sibling caches) via ensure_cache return (snapshot sample match / sane starts) | none | **adopt** |
| `a30706d` | FX-REGPROXY-429-01: regime_proxies retry + taa_prices fallback (compileall) | none | **adopt** |
| `4f2de60` | FX-FMT-01: ruff format data_loader + run_all (AST-identical) | none | **adopt** |
| `499670c` | FX-REGPROBE-01: quieter registry probe (debug + one warn) | none | **adopt** |
| `80e5ff3` | FX-INDEP-02: soxlsoxspair cash leg = French RF (was Regions Financial price -> inf CAGR) | none | **adopt** |
| `8c13f80` | FX-ISTEC-02: istec load_inputs via ensure_cache return paths (snapshot CAGR match 1.51%/0.59%) | none | **adopt** |
| `4b275b4` | FX-VIXTERM-02: vixterm four caches via ensure_cache return (snapshot exact match) | none | **adopt** |
| `68b3283` | FX-CROWDDIV-02: crowddiv taa_prices + carry_divyields via ensure_cache (QF-06 kept; 4.5415% match) | none | **adopt** |
| `797a15e` | FX-BEARFADE-02: bearfade fred_cache via ensure_cache (spy_ohlc not in BUILDERS; sample match) | none | **adopt** |
| `77ff12d` | FX-JET-02: jetsholiday prices/holidays via ensure_cache return (snapshot main ~16.85% full) | none | **adopt** |
| `27bdc59` | FX-ELECTION-02: electiondrift prices via ensure_cache return (path-only) | none | **adopt** |
| `1e9197a` | FX-RTRC-STRAT-01: rtrc taa_prices via ensure_cache return (smoke 6.84%) | none | **adopt** |
| `739ae05` | FX-NAAIM-02: naaim CSV constants from ensure_cache returns (compile; snapshot lacks naaim) | none | **adopt** |
| (FX-INDEP-03) | proposed_tickets/STUDY_FAILURES closures; snapshot data refresh (9 caches) | none | **adopt** |
| `73a7810` (= FX-INDEP-01; commit message lacks the prefix) | FX-INDEP-01: turtlesoup/turtle_multi OHLC, sacevs + oshaughnessy_mlv month labels, commdualmom empty cache; indep harness | none | **adopt** |
| (FX-INDEP-DOCS) | INDEPENDENT_TESTS.md, STUDY_FAILURES rows | none | **adopt** |
| `75e927d` | lint(E701,E702): split one-line statements (AST-identical) | none | **adopt** |
| `f577ef5` | lint(F601,B033): drop duplicate BUSLOANS key / set items | none | **adopt** |
| `a48c8c0` | lint(W291,W293): docstring trailing whitespace (AST identical modulo spaces) | none | **adopt** |
| `875fa28` | lint(E701): split last 3 one-line else/except bodies (AST identical) | none | **adopt** |
| `8da2a1d` | lint(F401,I001,B028): unused import / warnings stacklevel | none | **adopt** |
| `8b64db4` | lint(F841,B007,B018): unused vars; noqa+ticket 19 possible dropped-logic vars | none (tickets filed for F841 review) | **adopt** (review F841 tickets separately) |
| `3b3d2e0` | lint(W291,W292,W293): whitespace, 28 files | none | **adopt** |
| `6b16c04` | lint(F541): f-strings without placeholders, 20 files | none | **adopt** |
| `0acd446` | lint(E401): split multiple imports, 10 files | none | **adopt** |
| `98ef5a7` | lint(F401): unused imports, 127 files | none | **adopt** |
| `6cf777a` | lint(I001): sort imports, 442 files | none | **adopt** |
| `1b2fb6b` | lint(I001): sort imports from incoming commits | none | **adopt** |
| `4ffd047` | lint(B904,B905): exception chaining / zip strict= | none | **adopt** |
| `1d1cee3` | lint: B023 closures, F811, B006, E722 (+logging), F403/F405 | none | **adopt** |
| `e48695b` | replace machine-specific hardcoded paths with env vars | none | **adopt** |
| `be830ec` | data_loader: back up unreadable cache to `.bak` before overwrite | none | **adopt** |
| `ffdda09` | runner: log warnings for previously silent catches (behaviour unchanged) | none | **adopt** |
| `9830468` | log blind `except Exception` swallows (control flow unchanged) | none | **adopt** |
| `93bc2b9` | runner: `Missing_Tickers` + `Warnings_Logged` columns; opt-in strict tickers | none | **adopt** |
| `815ef6f` | fxcondmom: bare ISO → Yahoo FX symbols (`CAD=X`, …); results identical | `cb9882c` helpful | **adopt** |
| `67043b3` | perf: single-thread BLAS; stockpick / olps_pattern / olps_relp / mlrank caches (outputs verified identical on synthetic) | none | **adopt** (olps_pattern still slow — see Deferred) |

Note: `fd01d47` (7Twelve restored to 12 funds) is **not** in this set — CAGR moved 5.89%→6.83%; President already approved keeping 12 funds (see Set 2).

---

## 2. Results change (needs review)

Strategy math, data panels, or ranking that moves CAGR / MaxDD / Start beyond noise, or unblocks a previously failing mode.

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `2e828e4` | Data-gap rerun: 13F prices-only, sp500 repair, PIT runner; tlh_stock clipped to 2015-01-02 | data files | **review** (tlh_stock now runs; no prior baseline row) |
| `d6cbb58` | awesome / heikinashi: align weights & returns on shared dates | none | **review** (awesome 7.29%/0.68; ha_maru3 6.22%; ha_maru1 9.31%) |
| `217b836` | sector_blacklitterman: shared price cache fallback | shared sector cache | **review** (bl_sector ~12.3%) |
| `b944b6a` | QF-05: macroregime_taa raises if latest yearly fit fails | none | **review** (macroregime_mx 6.27%) |
| `63c40fa` | QF-07: volume/volume2 raise instead of synthetic / 100% SPY fallbacks | none | **review** |
| `6da0e4c` | Add `trading_calendar.month_end` helper | none | **adopt** (helper only; consumers below) |
| `29d202b` … `3d75632` / `9c7781b` | month-end a–m + n–z batches: last-trading-day labels (~70+56 files) | `6da0e4c` | **review** (same-data deltas &lt;1pp kept; see reverts) |
| `6434ad5` | **revert** month-end in dga, dmbear, earnrev, gpm, gpmv, investclock (&gt;1pp) | month-end batches | **adopt** with those batches (restores pre-change numbers) |
| `4e56663` | Shared sector/regime/sgtrend files; Yahoo→FMP/FRED; qvm drop unpriced | President's data files | **review** |
| `1f75b3c` | Commit President's data files (regime_proxies, sector_etf_11, sgtrend parquet) | none | **adopt** (data prerequisite for several passes) |
| `e1a7ef0` | Full FMP annual fundamentals (909 symbols / 76,113 rows) | none | **adopt** (unblocks profitability / qvm from clean checkout) |
| `10a0b06` | Normalize fundamentals_pit_annual.csv line endings for §7.6 | `e1a7ef0` | **adopt** |
| `e69417a` | regimes: always self-load factor panel (fixes KeyError Mkt-RF) | regimes cache | **review** (regimes_similar 1.44%, combined 1.56%) |
| `fd01d47` | lint F601 + **restore 12-fund 7Twelve** (CAGR 5.89%→6.83%) | none | **adopt** (President approved 2026-10-16) |
| `ba7d8ad` | runner: drop "GEM"/"CAGR" junk discovery tokens; opt-in `PANEL_UNIVERSE` (gem4) | none | **review** (gem4 starts move; baselines refreshed on `regression-baselines`) |
| `acf9d3e` / `f24f7ee` / `63a70cd` | ticker-discovery leak closed (NON_TICKERS + definition-aware discovery) | none | **review** (eaa junk V/R fixed; 48/48 snapshot validation incl. gem4) |
| `5fa559b` | `DATA_SOURCES` on 451 strategies; runner routes sources | discovery commits | **review** (download set changes; Yahoo-only deferred) |
| `08afb62` | haa3 per-mode `PANEL_UNIVERSE`; snapshot sync skips saved reports; daa3 +0.97pp traced to `6683eb1` | `ba7d8ad`, testdata | **review** (haa3 10/10 match; daa3 baseline refreshed) |
| `6f7443a` | data_loader: FMP fallback only after Yahoo retries (delisted WBA etc.) | none | **review** (President: keep WBA via FMP through 2025-08-28) |

Month-end batch commit list (for cherry-pick order after `6da0e4c`): `29d202b`, `b66b160`, `82e30f2`, `8b02048`, `5c2cc28`, `b4f4c13`, `8314e5f`, `bed0179`, `3d75632`, `9c7781b`, then `6434ad5` revert.

---

## 3. Infrastructure / tooling

Runner, loader, freshness, testdata, and check scripts. Prefer adopting with Set 1; some change which tickers download (pair with Set 2 review for affected strategies).

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `e2f8162` | FX-CSV-01: check_csv_columns + ensure_cache column-count sample; §7.6 step 7 | none | **adopt** |
| `80a81d1` | FX-ATOM-28: atomic_write_parquet for keller_ensemble / fundamentals_ttm_pit / pead_sue / earnrev_revision | `8bae938` | **adopt** |
| `18c2248` | FX-ATOM-29: insider_sentiment atomic_write_csv | `8bae938` | **adopt** |
| `b54e0fc` | FX-ATOM-30: 29 TMP+replace builders → atomic_io (skip pull_pcr) | `8bae938` | **adopt** |
| `74264d8` | FX-ATOM-31: pull_pcr flock via atomic_write_preamble_csv | `8bae938` | **adopt** |
| `24c02f1` | FX-SECTOR-429-01: sector_etf_11 retry×3 + taa_prices fallback | none | **adopt** |
| `620d561` | FX-RTRC-01: local-first Shiller ie_data.xls | none | **adopt** |
| `326d465` | FX-ATOM-19: baml_spread + tips_yield atomic CSV | `8bae938` | **adopt** |
| `0d835e2` | FX-ATOM-20: cashoverlay + networkmom atomic CSV | `8bae938` | **adopt** |
| `2028d94` | FX-ATOM-21: country_etf_panel atomic parquet | `8bae938` | **adopt** |
| `991e6ae` | FX-ATOM-22: french_industry_daily atomic parquet | `8bae938` | **adopt** |
| `080c651` | FX-ATOM-23: fredmd/goldmanbb/kmeans atomic CSV | `8bae938` | **adopt** |
| `8cea54b` | FX-ATOM-24: blitzvv_valuation atomic CSV | `8bae938` | **adopt** |
| `a293920` | FX-ATOM-25: nordea_prices atomic parquet | `8bae938` | **adopt** |
| `3d888ec` / `64e5c4c` | FX-OFF-01: offline yfinance hard guard + cache-only | none | **adopt** |
| `ba3700d` | FX-VRBA-01: vrba refuse live Yahoo GSPC offline | none | **adopt** |
| `472c2cc` | FX-REG-01: regimes_macro fail-loud empty Yahoo+FMP SPX | none | **adopt** |
| `511583f` | FX-SPE-01: sector_pe ensure_cache constituents + atomic CACHE | none | **adopt** |
| `c82c336` | FX-TLH-01: tlh_stock refuse live Yahoo offline/snapshot | none | **adopt** (raise path only) |
| `ba6b100` | Frozen snapshot mode (`TAA_DATA_DIR` / `TAA_OFFLINE`), `build_testdata.py` | none | **adopt** |
| `2b7babf` | `tools/collect_tickers.py` → `required_tickers.csv`; loader retry; runner preflight | none | **adopt** |
| `b787c5d` | `pull_fred_cache` fills missing SERIES; (FX aliases later dropped per President) | none | **adopt** (FRED fill); ignore FX alias if reverted by `815ef6f` path |
| `cb9882c` | `tools/check_tickers.py` pre-push Yahoo symbol check (§7.6 step 6) | none | **adopt** |
| `fda8af8` | check_tickers: bare USD/EUR, `--resolve`, `--universe` | `cb9882c` | **optional** |
| `cbb9f4f` | Data freshness preflight + `--refresh-data`; snapshot rebuild; `data_report.csv` | `ba6b100` | **adopt** |
| `1432862` | Include `MANIFEST.json` inside snapshot tarball | `cbb9f4f` | **adopt** |

---

## 4. Docs only

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| (FX-DOCS-11) | CHANGE_LOG/ADOPTION/MORNING; Registry probe RESOLVED; DEDUPE RF0–RF4 stage-1 note | none | **adopt** |
| `b707c3a` | Resolve leftover merge conflict in LITERATURE_DOWNLOAD_LIST | none | **adopt** |
| `bf8c263` | Log final study results / full quality sweep | none | **optional** |
| `a90ce23` | Final rerun summary (51/58 pass) | none | **optional** |
| `9b2501c` | Log High-item fixes; ticket runner :799 / :371 / tlh_stock | none | **adopt** |
| `e852dd4` | QF-05..09, QF-12 status + suggested patches | none | **adopt** |
| `fb777f9` | Log QF-05/07/08, Missing_Tickers, tlh_stock | none | **optional** |
| `2e52b7f` / `e654ff2` / `feaea33` | FIX_SUMMARY.md index + corrections | none | **adopt** |
| `5ca341c` | mlrank long rerun result | none | **optional** |
| `4fa898a` | Month-end same-data check, reverts, MONTHEND/DEDUPE tickets | none | **adopt** |
| `a9325d6` | Ticket olps_pattern O(T²) timeout | none | **adopt** |
| `903c63c` / `0634c45` / `fef4c59` | n–z month-end log; timeout perf log; whitespace for §7.6 | none | **optional** |
| `09f89f3` | AGENT_PROCEDURES §7.6–7.9, §8.5–8.6 | none | **adopt** |
| `9445019` / `c6cc042` | ogu_agg look-ahead review + olps_meta survivorship ticket; CRLF normalize | none | **adopt** |
| `97f7051` | Close WBA ticket (keep finrl PHASE1 via FMP) | President decision | **adopt** |
| `2d3571d` | Docs for freshness / snapshot rebuild / data report | `cbb9f4f` | **adopt** |
| `861b71d` | Triage open tickets vs Oct 16 fixes | none | **adopt** |
| (FX-DOCS-07) | CHANGE_LOG / ADOPTION / MORNING / STUDY_FAILURES for ISTEC-02 + ATOM-28 | none | **adopt** |
| (FX-DOCS-08) | CHANGE_LOG / ADOPTION / MORNING / tickets for VIXTERM/CROWDDIV/BEARFADE/ATOM-29; baa4+sent baselines RESOLVED | none | **adopt** |
| (FX-DOCS-09) | CHANGE_LOG / ADOPTION / MORNING / tickets for RTRC-01 + ATOM-30; ruff-format + RTRC RESOLVED | none | **adopt** |
| (FX-DOCS-10) | CHANGE_LOG / ADOPTION / MORNING / tickets: load_prices flock + Atomic-write + SECTOR-429 RESOLVED | none | **adopt** |

---

## Deferred decisions (President)

**DECISION OPEN** for each item below. Do not implement until Maulin chooses. Options and leans come from `docs/proposed_tickets.csv` (retired 2026-10-16; historical reference only), `docs/STUDY_FAILURES.md`, and the 2026-10-16 triage notes.

### 1. tqqquptrend MATE

- **Problem:** `MATE` only exists since Dec 2025. `run_daily_direct` starts when all holdings exist; the runner also `dropna`s before `run()`, so equity is trimmed to ~12 days → fail.
- **Options:**
  - (A) Keep as-is / accept "too new" until MATE has history.
  - (B) Proxy MATE pre-inception (e.g. CTAP-only swin) and rebaseline.
  - (C) Mark `PIT_MANAGED_UNIVERSE` so the runner keeps full history and the strategy handles missing names.
- **Risk:** (B) invents history; (C) changes runner contract for one file.
- **Lean:** (C) if other PIT strategies already use it; else (A). **DECISION OPEN.**

### 2. Month-end hand conversions

- **Problem:** Mechanical `resample('ME')` → `trading_calendar.month_end` failed or moved CAGR &gt;1pp when price months were joined to macro/fundamentals still on calendar labels. Not committed (or reverted).
- **Files** (from `proposed_tickets.csv` MONTHEND rows — retired 2026-10-16, historical):
  `merton_rule`, `dga`, `dmbear`, `earnrev`, `gpm`, `gpmv`, `investclock`, `magicquality`, `accruals`, `assetgrowth`, `conservative`, `dynmom`, `52wkhigh`, `acquirers_multiple`, `eydynamic`, `lethalcombo`, `mag7_regime`, `bondui1`, `crisisrot`, `defcyc`, `fidcycle`, `fxcondmom`, `istec`, `metatrader_nn`.
- **Options:**
  - (A) Keep calendar month-ends in these files (document exception).
  - (B) Hand-convert **all** monthly frames in each file (prices **and** macro/fundamental joins) to last-trading-day, then same-data check vs pre-change commit and rebaseline.
  - (C) Convert prices only; leave macro on calendar (usually wrong — caused the &gt;1pp / KeyError cases).
- **Risk:** (B) is careful work; mixed labels ((C)) caused the bad deltas already seen.
- **Lean:** (B) file-by-file. **DECISION OPEN.**

### 3. olps_meta survivorship

- **Problem:** `_universe()` keeps only PIT members at the **first** date that have non-NaN Open **and** Close over the **whole** sample → survivorship bias. Signal timing itself is clean. Inflates e.g. `ogu_agg` CAGR ~37.55%.
- **Options:**
  - (A) Keep as-is; document survivorship.
  - (B) Rolling PIT membership; delisted names exit (cash / redistribute on last valid close); rebaseline all 7 modes.
  - (C) Require history only up to each decision date; rebuild `n` periodically; rebaseline.
- **Risk:** (B)/(C) large result changes; universe design decision.
- **Lean:** (B). **DECISION OPEN.**

### 4. olps_pattern runtime

- **Problem:** After `67043b3` perf fixes (outputs identical on synthetic), first variant still &gt;12 min. Per-day `_select()` is O(T² · w · n) over ~400 stocks / 12 variants. Also: `wts.sum()==0` → NaN cum (guard suggested).
- **Options:**
  - (A) Keep as-is; exclude from timed study / raise timeout.
  - (B) Cap searchable history to last H windows (e.g. H=1000); rebaseline.
  - (C) Refresh bh quantile bins / std scaler every 5–21 days (RELP-style); rebaseline.
  - (D) Shrink universe (e.g. top 100 by cap); rebaseline.
- **Risk:** (B)–(D) change results; (A) leaves study gap.
- **Lean:** (C) then guard underflow. **DECISION OPEN.**

### 5. maxddopt QF-12

- **Problem:** Drawdown-constraint LP infeasible on 2022-08-31, 2022-09-30, 2022-10-31 when `rho=0` and every asset has negative trailing-252d mean; code reuses July weights for 3 months.
- **Options:**
  - (A) Keep reusing previous weights (current).
  - (B) Relax `rho` to `mu.max()` once when status==2 and `mu.max() < rho`; log; then fall back. **Changes 2022 results.**
  - (C) Go to cash for those months.
- **Risk:** (B)/(C) change 2022 path; (A) silently holds stale weights.
- **Lean:** (B) per QF ticket. **DECISION OPEN.**

### 6. dmsblends short history

- **Problem:** DMSLowkey Sharpe ~2.55 (start 2025-04-30), DMSPermanentPortfolio ~1.81 (2025-04), DMSQuietCompounding ~2.13 (2023-10). Look-ahead check found **no** leak; short window during a strong market (SPY ~25.7% same window).
- **Options:**
  - (A) Keep as-is.
  - (B) Flag short-history / exclude from rankings until longer common history.
  - (C) Splice proxies for young ETFs (HFGM etc.).
- **Risk:** (C) invents history; (A) can mislead league tables.
- **Lean:** (B). **DECISION OPEN.**

### 7. regimes pre-2006 / FMP truncation

- **Problem:** When Yahoo 429s, `pull_regimes_macro` falls back to FMP `^GSPC`, which returns 5000 rows → SPX starts ~2006-11 instead of 1970; similarity history is shorter. Separate ticket: IndexError on empty Yahoo frame.
- **Options:**
  - (A) Accept shorter similarity history when FMP fallback is used.
  - (B) Page FMP by date range **or** use shared SPY/`^GSPC` cache for pre-2006; keep FMP only as gap-fill.
  - (C) Fail hard if Yahoo empty (no FMP) — forces retry later.
- **Risk:** (A) changes regime features vs full history; (C) blocks study during 429 windows.
- **Lean:** (B). **DECISION OPEN.**

---

## Already decided (2026-10-16, for context — not open)

Recorded so Spark does not re-litigate: crowddiv fail-on-unreadable (QF-06) **fix**; 7Twelve **keep 12 funds**; drop double lag in `russelldms` / `goldxmomentum` / `mctriplet` / `dmsltgain`; virag **last-trading-day** rebalancing. (Implementation status may still be in-flight on other worktrees.)

---

## Parallel workstreams (do not collide)

As of this guide's generation: `wt-refactor` (taa_common / discovery), `wt-triage` (crowddiv + proposed_tickets), `wt-indep` (independent harness) own their files. Full ~60-strategy 90% sample gate and full `run_all_strategies` rerun wait until those four finish and push. Baseline refreshes go to `regression-baselines` only.

---

## Addendum — commits landed after the initial guide draft (same night)

| Commit | Set | Summary | Recommendation |
|--------|-----|---------|----------------|
| `8bae938`…`207aca6` | 3 tooling | FX-ATOM-01..07 atomic CSV/parquet writers for builders | **adopt** |
| `2bdcc5e`…`5bc0518` | 3 tooling | FX-ATOM-08..18 more pull_* atomic writers + empty/partial refuse | **adopt** |
| `d1ed42c` | 4 docs | CHANGE_LOG for FX-ATOM | **adopt** |
| `49377bf` | 2 results | FX-SOXL-01: map `^VIX`/RF on runner-panel path | **review** (unblocks soxlsoxspair) |
| `15cff13` | 1 unchanged maths | FX-MAG7-01: clearer RuntimeError on empty Mag7 history | **adopt** (raise path only) |
| `0d611d4` | 4 docs | CHANGE_LOG / FIX_SUMMARY for SOXL/MAG7 | **adopt** |
| `421445c` | 2 results | FX-BAA4-01: baa4 per-mode `PANEL_UNIVERSE` (g4 start restored) | **review** (pair with baseline `5bfb073`) |
| `9f46bce` | 1/3 | dedupe stage 1: `taa_common` 10 AST-identical helpers → 41 files; 40/40 snapshot match | **adopt** (behaviour unchanged; depends on import path) |
| `f463ab8` | 4 docs | CLEANUP / SPEEDUP / SIGNALS_LIBRARY proposals | **optional** |
| `9913f67` / `fa2a1a1` | 4 docs | FX-DOCS-01 ADOPTION_GUIDE + CHANGE_LOG + MORNING_SUMMARY | **adopt** |
| `472c2cc` / `511583f` / `c82c336` | 3 tooling | FX-REG-01 / SPE-01 / TLH-01 | **adopt** |
| (FX-DOCS-04) | 4 docs | CHANGE_LOG / MORNING_SUMMARY / ADOPTION_GUIDE refresh | **adopt** |

Baseline refreshes on `regression-baselines` (not cherry-picked to main/fix-exit1 code): eaa, gem4, daa3, **baa4** (`5bfb073` FX-BAA4-01), **sentiment_canary** (`2239f9e` FX-SENT-01; EPU vote active — results change vs old baseline, data completeness).

### Addendum — refactor stage 2 (FX-RF1..RF4, ~1:40 AM PT) — Set 1, behaviour unchanged

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `40b3d35` | FX-RF1: mom_13612u / drawdown_episodes / qp_sharpe into taa_common (9 files, identical before/after) | stage 1 `9f46bce` | **adopt** |
| `839f3f8` | FX-RF2: taa_common/loaders.py, 8 path-in loaders, 29 files; ensure_cache calls untouched (identical before/after) | stage 1 | **adopt** |
| `735cc6c` | FX-RF3: 9 byte-identical stats pairs into taa_common.metrics (17 files) + docs/STATS_VARIANTS.md + possible-PR ticket | stage 1 | **adopt**; ticket = review |
| `9622a62` | FX-RF4: trading_calendar month-end helpers, 11 files delegate (identical before/after) | none | **adopt** |

### Addendum — ~3:20 AM PT run (DATA_SOURCES junk, tacticalyield, haa 2x, snapshot sync, gate docs)

Found by the cross-section gate and the first ~230 strategies of the full rerun. Details and before/after in `docs/CHANGE_LOG.md` (~3:20 AM PT entry).

**Set 1 — behaviour unchanged (safe to adopt)**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `977d657` | FX-DSJUNK-02: physmom/sop drop param tokens J/P from DATA_SOURCES, mark SELF_LOADING (identical) | `5fa559b` | **adopt** |
| `a1d2e04` | FX-DSJUNK-03: sector_andreu/xsmom/breakdown drop J/P from DATA_SOURCES (identical) | `5fa559b` | **adopt** |
| `a392ab2` | FX-HAA2X-01: haa_gold2x/haa_simple2x add the 2x execution ticker to PANEL_UNIVERSE (KeyError → matches baseline 18.40% / 25.85%) | `08afb62` | **adopt** |

**Set 2 — results change (needs review)**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `a7184ea` | FX-DSJUNK-01: drop CAPE/CORP label tokens; equity_pct/goldmanbb/robeco_dsa/tsmboundaries back to 2007 starts and baseline CAGRs (were truncated to 2022 by the CAPE ETN) | `5fa559b` | **adopt** (restores baseline; regression fix) |
| `6c98a75` | FX-TACYLD-01: tacticalyield maps FRED flags by calendar month (0.00% → 3.54% from 2007-05-31) | `9c7781b`; start date from `a7184ea` | **review** |
| `6d23795` | FX-SPF-01: restore curated `data/spf_recession_tbond.csv` (untracked by `38f19e1`); spfrecession fail → 7.25% | none | **adopt** |
| `e688529` | FX-DSJUNK-04: metatrader_nn drop output label META (9.46% from 2012-05-18 → 11.12% from 2007-05-30) | `5fa559b` | **review** (baseline stale; DM Bear ticket open) |

**Set 3 — infrastructure / tooling**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `79200e3` | FX-TESTDATA-SYNC-01: snapshot sync no longer overwrites tracked `data/required_tickers.csv` | `cbb9f4f` (snapshot mode) | **adopt** |

**Set 4 — docs only**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `30237e7` | FX-GATE-01: `docs/CROSS_SECTION.csv` (70-strategy sample) + baseline copy | none | **adopt** |
| (FX-DOCS-15, this commit) | CROSS_SECTION_RESULTS + runs, CHANGE_LOG, ADOPTION, MORNING, FIX_SUMMARY, STUDY_FAILURES, 4 tickets, FULL_RERUN (in progress) | `30237e7` | **adopt** |

Deferred decisions above are unchanged; nothing in this addendum touches them.

### Addendum — ~4:00 AM PT run (T5YIE snapshot gap, fredmd snapshot data, start-drift triage)

Details and before/after in `docs/CHANGE_LOG.md` (~4:00 AM PT entry).

**Set 1 — behaviour unchanged (safe to adopt)**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `9362722` | FX-T5YIE-01: dmscatalyst/dynamicmacro/inflationcompass read T5YIE and CPIAUCSL from local FRED caches in offline/snapshot mode only; live path unchanged; snapshot runs land within 0.1pp of baseline | `ba6b100` (taa_testdata.offline) | **adopt** |

**Set 2 — results change (needs review):** none this run.

**Set 3 — infrastructure / tooling:** FX-SNAPDATA-01 added `fredmd_full.csv` to the test-data snapshot (data only, no commit). Recommendation: **optional** — include it whenever the snapshot is rebuilt.

**Set 4 — docs only**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| (FX-DOCS-16, this commit) | CHANGE_LOG, ADOPTION, MORNING, FIX_SUMMARY, STUDY_FAILURES, FULL_RERUN refresh (17 start drifts explained by panel common start), tlh_stock ticket, T5YIE ticket resolved | none | **adopt** |

Deferred decisions are unchanged.

### Addendum — ~4:20 AM PT (FX-AAHIDE-01, FX-EXPLAIN-ME-01)

Details in `docs/CHANGE_LOG.md` (~4:20 AM PT entry).

**Set 1 — behaviour unchanged (safe to adopt):** none this batch (aahide restores baseline maths but is a results change vs the broken tip).

**Set 2 — results change (needs review)**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `27e69d2` | FX-AAHIDE-01: SELF_LOADING + DATA_SOURCES; restores 4.04% baseline (was 3.46% after common-start truncated sleeve MA) | runner common-start / `5fa559b` era | **adopt** (regression fix; snapshot +0.00pp) |

**Set 3 — infrastructure / tooling:** none.

**Set 4 — docs only**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| (FX-EXPLAIN-ME-01 / FX-DOCS-17) | 18 month-end <=1.5pp CAGR drifts explained; FULL_RERUN refresh; 3 tickets for >1.5pp / idiomom; MORNING + STATE | none | **adopt** |

**Deferred decisions:** re-read 2026-10-16 ~4:20 AM PT — all 7 still have options, risk, and leave-open recommendation; **no code**; leave open.

### Addendum — ~4:30 AM PT (FX-PAA2-01, FX-EXPLAIN-START-01)

Details in `docs/CHANGE_LOG.md` (~4:20–4:30 AM PT entries).

**Set 2 — results change (needs review)**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `9e6b978` | FX-PAA2-01: ProtectiveAssetAllocation PANEL_UNIVERSE; restores 2008-02-29 start / 7.05% CAGR | module ticker union / common-start | **adopt** (regression fix; snapshot +0.00pp) |

**Set 4 — docs only**

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| (FX-EXPLAIN-START-01 / FX-DOCS-17) | start-drift explains (wdppo/newfound/volretro/stale-baseline); 3 tickets (tutor_student, tutor_student_keller faa_student, vixbackreentry); FULL_RERUN 435/478 | none | **adopt** |


### Addendum — ~4:40 AM PT (FX-TUTOR-01, FX-EXPLAIN-VIXBACK-01)

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `f1bad24` | FX-TUTOR-01: tutor_student per-mode PANEL_UNIVERSE; daa_tutor start restored; tutors bit-match baa4/daa3 post-6683eb1 | none | **adopt** (panel isolation); **baseline refreshed** `0abfc97` on regression-baselines (FX-TUTOR-BL-01) |
| (FX-EXPLAIN-VIXBACK-01) | vixbackreentry start = VIX3M cache 2007-12-04 + 252d warmup → 2008-12-31 | none | **docs only** (explained.csv) |

Set: FX-TUTOR-01 is panel isolation (same class as FX-PAA2/HAA3). Tutor CAGR vs old tutor_student baseline is expected after `6683eb1` (already refreshed for baa4/daa3). Students follow tutors — not a separate regression.

### Addendum — ~4:50 AM PT (FX-TUTOR-BL-01)

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| `0abfc97` (regression-baselines) | FX-TUTOR-BL-01: refresh 6 tutor_student baseline rows from snapshot after.csv; tutors = baa4 g12 / daa3 | `f1bad24` | **adopt** (baselines branch only; pair with FX-TUTOR-01) |

No new strategy code on fix-exit1 this wave. CAGR >1.5pp tickets unchanged (no clear PANEL/SELF_LOADING win).


### Addendum — ~4:55 AM PT (FX-EXPLAIN-DSVINTAGE-01 / PANEL scan)

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| (FX-EXPLAIN-DSVINTAGE-01 / FX-DOCS-20) | 5 DATA_SOURCES-listed drifts explained as snapshot vintage (tip==63a70cd): adaptiveaa, openmomentumtrio, ma_guppy, bab, 52wkhigh; PANEL scan no code fix | none | **docs only** (explained.csv) |

No strategy code. Remaining DS-only drifts not mass-explained. >1.5pp tickets unchanged. Deferred 7 still open.


### Addendum — ~5:00 AM PT (FX-EXPLAIN-DSVINTAGE-02)

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| (FX-EXPLAIN-DSVINTAGE-02 / FX-DOCS-21) | 13 more pure-DATA_SOURCES <=1.5pp drifts explained as snapshot vintage (tip==63a70cd): babcrash, kalmantrend, elm, rvolshifter, goldsilver, quantmom_fip, ma_hull, nightmom, shorttrend, quantpedia_gtaa, ma_adaptive, tqqqband, vixadaptive | none | **docs only** (explained.csv) |

No strategy code. Skipped non-pure notes (path/lint/QF). >1.5pp tickets and deferred 7 unchanged.


### Addendum — ~5:15 AM PT (FX-EXPLAIN-DSVINTAGE-03)

| Commit | Summary | Dependencies | Recommendation |
|--------|---------|--------------|----------------|
| (FX-EXPLAIN-DSVINTAGE-03 / FX-DOCS-22) | 8 lint/path/QF-tagged <=1.5pp drifts explained as snapshot vintage (tip==63a70cd, all modes identical): breakdown, jump01, gzkelly, dfzweig, gtaa4, dynmom, volume2, shootingstar | none | **docs only** (explained.csv) |
| FX-DOCS-23 (e3a3cb5) | FULL_RERUN re-render 474/489 after olps_pattern and olps_extended passed; MORNING_SUMMARY count | none | optional (docs only) |

No strategy code. This confirms FX-PATH-01, FX-PATH-02, dedupe stage 1, the 8b64db4 lint pass and DATA_SOURCES are result-neutral for these 8. >1.5pp tickets and deferred 7 unchanged.

### Addendum — FX-SNAPDATA-02 / FX-DOCS-24 (~5:50 AM PT)

**Set 3 — infrastructure / tooling:** FX-SNAPDATA-02 added `vfisx_daily.csv`, `finra_shortinterest.parquet`, and `spf_recession_tbond.csv` to the test-data snapshot (data only, no commit). Recommendation: **optional** — include them whenever the snapshot is rebuilt (builders: `data/pull_vfisx_daily.py`, `data/pull_finra_shortinterest.py`; SPF file from FX-SPF-01).

**Set 4 — docs only:**

| Commit / ID | Summary | Dependencies | Recommendation |
|-------------|---------|--------------|----------------|
| FX-DOCS-24 | FULL_RERUN 486/506; MORNING/CHANGE_LOG; DSVINTAGE-04 explains (stockmom3, shortinterest, lazy) | SNAPDATA-02 data | optional (docs only) |
