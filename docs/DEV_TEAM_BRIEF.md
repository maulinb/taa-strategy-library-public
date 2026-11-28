# Dev team brief, updated Oct 15 2026 6:20 PM PT

## Library-wide rule: logging is required
Every strategy must log each exception it catches, with enough context to diagnose it: the strategy name, the date or rebalance step, the tickers involved and the error. Swallowing an error silently is a defect. It is never acceptable behavior. A strategy that can't produce valid weights must raise an error or return an explicit failure, never stale or zero weights.

## Priority order
1. **Merge fix-duplicate-columns first.** It changes data_loader so it returns only the requested tickers, and it adds atomic, locked cache writes.
2. **Then merge fix-exit1.** It covers the weight-sum, Triplet warmup and vixterm fixes, plus ensure_cache routing.
3. **HIGH: 22 strategies can fail quietly and still count as a pass.** They catch errors and carry on with no logging. Add logging and a real failure signal. The worst spots:
   - cvarconc:212
   - volume:188,219
   - maxddopt:182
   - herc:249
   - crowddiv:247
   - macroregime_taa:370,388
   - dga:228
   - kmeansregime:280
   - 14 others are listed in PASSED_FILES_QUALITY.md.
4. **HIGH: 3 files read prices from a temporary snapshot on one machine.** They read /tmp/taa_prices_frozen.csv in cjtu_downside:372, lemperiere:249 and weekend:186.
5. **HIGH: 1 file has a hardcoded user path.** profiler:301 adds /home/hatch to the import path.
6. **HIGH: 23 strategies ignore the runner's shared price data and load their own,** for example 200dmadefense:305.
7. **HIGH: unify the 8 different run() signatures** into the standard one.
8. **HIGH: replace the 142 blind `except Exception` blocks** with specific exceptions and logging.
9. **ensure_cache audit (unchanged):** add the 66 missing ensure_cache() calls across 48 strategy files. Skip the 2 fundamentals_pit_annual.csv files.
10. **MEDIUM: 10 files may skip rebalances on weekend or holiday month-ends.** Use the last trading day instead:
    - anomalyorient
    - barbelltrend
    - bulla_ms
    - carrytsmom
    - comcarry
    - concealedcarry
    - crowddiv
    - multiindicator
    - rpgoldscv
    - rpmomentum
11. **MEDIUM: 13 groups of copy-pasted functions.** Move them into shared helpers. Examples are run_daily_direct in 6 files and _above_sma in the GTAA files.
12. **MEDIUM: there is no logging in the library.** Replace its 1,476 print() calls with the logging module.
13. **MEDIUM: settings are changed when files load.**
    - 15 places in 12 files change registry settings at import time. They use shallow copies, so nested settings stay shared. Use deepcopy.
    - delongis and goldmanbb keep process-wide caches.
14. **LOW:**
    - Unused imports (51) and variables (56). Check macroregime_taa's warmup period, which is defined but never enforced.
    - Style and formatting.

The full details are in PASSED_FILES_QUALITY.md, HANDOFF_DUPCOL_AND_REVIEW.md and STUDY_FAILURES.md.
