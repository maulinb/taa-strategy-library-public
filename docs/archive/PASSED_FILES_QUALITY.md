# Code-quality sweep: strategy files that passed (report only)

This covers 282 strategy files with status==pass in the main, p2, p3 and p3-rerun CSVs (283 unique names; one name has no matching file). They were read from a fresh clone of origin/main @ db75392. No code was changed. The tools run were ruff (broad rule set, 8,193 findings), vulture (80% confidence or higher), and a custom AST/regex scan.
Passing a run doesn't mean the code is correct; the structural items are listed first.

## HIGH
1. **Silently swallowed exceptions: 24 sites in 22 files.** A broad or bare except that does pass, continue or return None/empty without logging. A failed optimizer or fit quietly yields stale or zero weights while the run still reports "pass". Worst cases: `strategy_cvarconc.py:212` (bare except around the CVaR optimizer, which falls through to a fallback with no trace), `strategy_volume.py:188,219` (bare except returns None/pass on volume data), `strategy_maxddopt.py:182` and `strategy_crowddiv.py:247` (return empty), `strategy_macroregime_taa.py:370,388`, `strategy_herc.py:249`, `strategy_ocrp.py:384`, `strategy_opttrend.py:282` (continue skips months).
2. **Hardcoded /tmp price file: `strategy_cjtu_downside.py:372`, `strategy_lemperiere.py:249`, `strategy_weekend.py:186`.** They read `/tmp/taa_prices_frozen.csv`, a non-repo, machine-local frozen snapshot, so results depend on whatever happens to be in /tmp.
3. **Hardcoded user path: `strategy_profiler.py:301`.** `sys.path.insert(0, "/home/hatch/workspace/user/files")`.
4. **`run(S)` ignores its input in 23 files.** For example, `strategy_200dmadefense.py:305` does `return self.run_daily_direct(None)`, so the runner-supplied price panel S is discarded and the strategy reloads its own prices. That gives inconsistent data between strategies and makes the runner's data injection a no-op.
5. **Inconsistent run() interface: 8 different signatures.**
- `run(self,S,n_jobs,log_progress)`: 235 files (e.g. `strategy_200dmadefense.py`)
- `run(self,S)`: 7 files (e.g. `strategy_fastslow.py`)
- `run(self,prices,initial_wealth)`: 5 files (e.g. `strategy_aca.py`)
- `run(self,price_df)`: 5 files (e.g. `strategy_fxxsmr.py`)
- `run(self,S,initial_wealth)`: 2 files (e.g. `strategy_absorption.py`)
- `run(self,S,div_yield,yield_curve,n_jobs,log_progress)`: 1 files (e.g. `strategy_dga.py`)
- `run(self,prices_daily,mode,ue_rate)`: 1 files (e.g. `strategy_laa2.py`)
- `run(self,S,log_progress)`: 1 files (e.g. `strategy_vanguard_dual2.py`)
6. **Blind `except Exception`: 142 sites (BLE001).** Many re-raise or log, but error handling is inconsistent across the library. Most per file: `strategy_vanguard_dual2.py` (5), `strategy_gh_credit.py` (4), `strategy_adapmom.py` (4).
7. **Persistent signal cache with no invalidation: `strategy_bulla_ms.py:231-240`.** The HMM probabilities are cached by ticker and window only and reused forever. A price revision or a code change won't recompute them, and a corrupt cache is swallowed (`except Exception: pass`).

## MEDIUM
8. **Calendar month-end index used as rebalance dates: 10 files.** `resample("ME").last().index`: `strategy_anomalyorient.py`, `strategy_barbelltrend.py`, `strategy_bulla_ms.py`, `strategy_carrytsmom.py`, `strategy_comcarry.py`, `strategy_concealedcarry.py`, `strategy_crowddiv.py`, `strategy_multiindicator.py`, `strategy_rpgoldscv.py`, `strategy_rpmomentum.py`. Each needs checking for the weekend/holiday month-end skip that the paper-review ticket already found. 145 calendar-ME resample sites across 82 files overall; most only aggregate returns and are fine. `strategy_adm6.py:171,236` also uses the deprecated `"M"` alias.
9. **Copy-pasted logic: 13 groups of identical function bodies (8+ lines) across 3 or more files.** A fix in one copy won't reach the others:
- 6 copies: `strategy_200dmadefense.py:run_daily_direct`, `strategy_aahide.py:run_daily_direct`, `strategy_asymma.py:run_daily_direct`, `strategy_cashtranche.py:run_daily_direct`, `strategy_ern12.py:run_daily_direct`, `strategy_gayedlrs.py:run_daily_direct`
- 4 copies: `strategy_elm.py:run`, `strategy_herc.py:run`, `strategy_hfea_real.py:run`, `strategy_ltdchrp.py:run`
- 4 copies: `strategy_fastslow.py:compute_perf_summary`, `strategy_gem4.py:compute_perf_summary`, `strategy_tscsblend.py:compute_perf_summary`, `strategy_volmanaged_multifactor.py:compute_perf_summary`
- 4 copies: `strategy_gem_em.py:compute_valid_start_date`, `strategy_quintswitch.py:compute_valid_start_date`, `strategy_trendbonds.py:compute_valid_start_date`, `strategy_uscam.py:compute_valid_start_date`
- 4 copies: `strategy_gtaa13.py:_above_sma`, `strategy_gtaa5.py:_above_sma`, `strategy_gtaa_agg3.py:_above_sma`, `strategy_gtaa_agg6.py:_above_sma`
- 3 copies: `strategy_2ytrend.py:run_daily_direct`, `strategy_efaspyspread.py:run_daily_direct`, `strategy_skewtrade.py:run_daily_direct`
- 3 copies: `strategy_adts.py:_get_strategy_returns`, `strategy_aggregate.py:_get_strategy_returns`, `strategy_metatrader_nn.py:_get_strategy_returns`
- 3 copies: `strategy_carrytsmom.py:__init__`, `strategy_comcarry.py:__init__`, `strategy_concealedcarry.py:__init__`
- 3 copies: `strategy_carrytsmom.py:run`, `strategy_comcarry.py:run`, `strategy_concealedcarry.py:run`
- 3 copies: `strategy_defensiverotation.py:compute_valid_start_date`, `strategy_spillover.py:compute_valid_start_date`, `strategy_yccm.py:compute_valid_start_date`
- 3 copies: `strategy_dualgate.py:run_daily_direct`, `strategy_rvolshifter.py:run_daily_direct`, `strategy_tqqqband.py:run_daily_direct`
- 3 copies: `strategy_faber_nearhigh.py:run_daily_direct`, `strategy_highvix.py:run_daily_direct`, `strategy_vixbackreentry.py:run_daily_direct`
- 3 copies: `strategy_investclock.py:monthly_stats`, `strategy_nordea.py:monthly_stats`, `strategy_zakamulin_opt.py:monthly_stats`
10. **Dead parameter `n_jobs` in 236 files.** The run() signature accepts it, but it's never used (vulture, 100% confidence).
11. **print instead of logging: 1,476 print() calls in 281 of 282 files; none use `logging`.** Output can't be filtered by level or silenced in batch runs.
12. **Module-level globals: `strategy_delongis.py:192` and `strategy_goldmanbb.py:244`.** `global _MACRO_CACHE` is process-wide mutable state, unsafe for parallel or repeated runs.
13. **Registry mutated at import time: 15 sites in 12 files.** For example, `strategy_baa4.py:277` adds `*_sahm` variants. They copy with `dict()` (shallow only), so nested values (lists or dicts in a config) stay shared. Others: `creditime, daa3, faa2, gem4, gtaa4, haa3, highvix, paa2, lazy, tutor_student_keller, volretro`.
14. **Unused variables (F841): 56.** Several look like logic that was dropped: `strategy_ma_hull.py:167 vfactor`, `strategy_macroregime_taa.py:343 min_history` (a defined but unenforced warm-up), `strategy_taamacro25.py:343 cur_out_c`.
15. **`raise` without `from` inside except (B904): 9.** The original traceback is lost.
16. **Loop variables unused or redefined (B007: 24, PLW2901: 5).**
17. **`zip()` without `strict=` (B905): 26.** Misaligned asset lists truncate silently.

## LOW
- Unused imports (F401): 51. For example, `strategy_adm6.py:75` (DateFormatter, YearLocator), `strategy_macroregime_taa.py:208`, `strategy_rsi2.py:102`.
- Naming: N806 uppercase locals 1,785 and N803 uppercase args 330 (the `S`, `B_m`, `X_d` math convention, so a consistent style choice), N802 function names 7, E741 ambiguous names 6.
- Imports inside functions (PLC0415): 424. Imports not at top (E402): 34.
- Magic numbers (PLR2004): 776. Long exception messages (TRY003): 934.
- Complexity: PLR0915 too many statements 55, PLR0912 too many branches 47, PLR0913 too many arguments 61.
- Formatting: E501 2,085, W293/W291 150, E702 semicolons 40, W292 10, UP009 utf-8 header 273.
- Commented-out code (ERA001): 31. f-strings without placeholders: 10. Duplicate set value (B033): 1. Identical if-arms (SIM114): 4.
- TODO/FIXME: none.
- Mutable default arguments: none.

---
Footnote: not included is the separate ensure_cache audit: the direct-read pattern matched 26 sites in 22 of these passed files.
