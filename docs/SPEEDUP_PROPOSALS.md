# Speedup Proposals (strategy suite runtime)

**Date:** 2026-10-16 PT  
**Branch:** `fix-exit1` (docs only; no runner changes here)  
**Evidence sources:**
1. `docs/study_results/strategy_study_merged.csv` — wall seconds for **517** strategies (main study).
2. `cProfile` on snapshot (`TAA_DATA_DIR=/workspace/testdata_snapshot`, `SKIP_PLOTS=1`, `TAA_SKIP_FRESHNESS=1`, `TAA_OFFLINE=1`, `--skip-preflight`):
   - **haa3** (light TAA, 10 modes): **47.9s** total; `get_tax_stats` **26.4s**, strategy compute **~8.2s**, `load_prices_with_fallback` **5.2s**, `time.sleep` **3.0s** (Yahoo rate-limit retries despite OFFLINE), plots **~0.06s**.
   - **olps_meanreversion**: **47.2s**; strategy `_run_open` **~12.8s**, tax **14.3s**, load **6.4s**.
   - **metatrader_nn** (sklearn MLP): **73.4s**; backprop/safe_sparse_dot dominate (**~43s** in `_backprop` path); load **5.7s**.
3. Synthetic microbench of olps_pattern window growth (distance over full history each day).

**Study shape:** sum ≈ **6.0 hours** sequential; median **9s**; mean **42s**; **top 10 = 40%** of wall; **41 strategies >60s = 74%** of wall. Timeouts at 900s: `olps_meta`, `olps_relp`, `olps_pattern`, `olps_modern2`, `stockpick`, `stockpick_pit`, `buffetteffect`, `insider`.

---

## Ranked top ideas (value / effort)

| Rank | Idea | Est. suite speedup | Effort | Result risk |
|------|------|-------------------|--------|-------------|
| 1 | Skip / defer `get_tax_stats` in suite runs | **~30–50%** on multi-mode TAA (haa3: 26/48s) | S | None if optional column |
| 2 | Shared parquet panel + no mid-run Yahoo | **~10–20%** typical; removes sleep/retry tails | M | Low with frozen panel |
| 3 | Incremental hash-based reruns | **~80–95%** on fix iterations (only dirty strats) | M | None |
| 4 | Cap / vectorize / approximate `olps_pattern` (and kin) | Removes **4×900s** timeouts from critical path | M | Med (need rebaseline) |
| 5 | Process pool (2 workers) + memory caps | **~1.6–1.9×** on the long tail if RAM-safe | M | Med (cache races) |
| 6 | Mode batching (one load, many modes) | **~20–40%** inside multi-mode files | S–M | Low |
| 7 | SKIP_PLOTS default in suite (already mostly free) | Small in runner; large for `__main__` | S | None |
| 8 | Signal cache (monthly momenta) | **~10–30%** on Keller-family after signals lib | M | Low if keyed |
| 9 | Vectorize remaining Python day-loops (OLPS) | **2–10×** per heavy OLPS | L | Med–High |
| 10 | numba on hot numeric kernels | **2–5×** on selected loops | M | Med |
| 11 | float32 panels | **~20–40%** RAM → enables 2-wide sooner; CPU modest | M | Med (parity) |
| 12 | Freshness check once per suite | Small–medium when online | S | None |

---

## 1. Skip or defer tax stats (highest measured ROI)

**Evidence:** haa3 profile: `algo.get_tax_stats` **26.4s / 47.9s (55%)** across 10 modes; olps_meanreversion **14.3s / 47.2s**. Called unconditionally from `run_all_strategies.py` ~L900 when present.

**Est. speedup:** Suite-wide rough cut: if half of wall in “pass” strategies is post-process tax on multi-year daily weights, expect **~25–40%** full-suite reduction; larger on HAA/GEM-like files.

**Effort:** S — `TAA_SKIP_TAX=1` or `--skip-tax` (default on for study, off for research reports).

**Result risk:** None for CAGR/Sharpe/MaxDD; tax columns empty.

**Steps:** Gate the call; document; keep tax in a separate `tools/tax_report.py` pass.

---

## 2. Load prices once as shared parquet panel

**Evidence:** Every profiled run spent **5–6.5s** in `load_prices_with_fallback` plus **~3s** `time.sleep` from yfinance rate limits even with `TAA_OFFLINE=1`. Study CSV shows many ~6–10s “pass” strategies — dominated by startup/load. Snapshot `taa_prices.csv` is **58MB** / **1115** columns (CSV parse shows in `c_parser_wrapper.read`).

**Est. speedup:** **~1–2s → <0.3s** per process after first parquet map; eliminate Yahoo sleeps → **~3s/run**. Full suite: tens of minutes. Aligns with planned shared loader.

**Effort:** M.

**Result risk:** Low if values identical to CSV path (compare checksums).

**Steps:** Build `taa_prices.parquet` beside CSV; loader prefers parquet; runner holds one `DataFrame` and slices by ticker list; never rewrite cache mid-suite (`TAA_PRICES_FROZEN` / offline).

---

## 3. Incremental runs (hash-based)

**Evidence:** Full suite ~6h; overnight fixes touch few files. No content-hash skip today (`FILE_FILTER` / `--strategy` are manual).

**Est. speedup:** On a typical fix touching 5 strategies: rerun **~minutes instead of hours** (~90%+ saved).

**Effort:** M — hash `(file bytes, data panel fingerprint, runner version, key env)`; store last metrics in `data/run_cache.json`.

**Result risk:** None if hash includes data fingerprint (stale data forces rerun).

**Steps:** `tools/run_incremental.py` wrapping runner; CI uses it for PRs; full suite on main/nightly.

---

## 4. `olps_pattern` O(T²) / timeout family

**Evidence:** Study: `olps_pattern`, `olps_meta`, `olps_relp`, `olps_modern2` all **900s timeout**. Code comment in `strategy_olps_pattern.py` (~L265–267) already fixed list→array rebuild; remaining cost is **per-day distance over full history** + optimizer + many modes. Microbench: growing-history distance at T=800 ≈0.15–0.36s for the kernel alone; at multi-year daily × modes × scipy optimize → wall hits 15min cap.

**Est. speedup:** Rolling history cap (e.g. 5y) or approx NN → **finish in minutes** instead of timeout (effective **∞ → finite** for suite). Exact algo with vectorized batch still O(T²) but lower constants.

**Effort:** M.

**Result risk:** Med — capping history changes results (President’s open decision); keep uncapped mode for research.

**Steps:** Add `max_history_days` param; suite uses 5y; document; rebaseline capped modes.

---

## 5. Per-strategy process pool (2-wide on 15GB)

**Evidence:** Box policy already “at most 2 heavy runs”; BLAS threads default 1. Sequential study sum 6h → theoretical ~3h at 2-wide if perfect. Risk: shared `data/taa_prices.csv` writes (proposed_tickets already notes races); OLPS/stockpick need solo.

**Est. speedup:** **~1.6–1.9×** wall for the mid-tier (7–60s) if heavies stay serial; overall suite maybe **~1.5×** after excluding solo list.

**Effort:** M — `ProcessPoolExecutor(2)` over strategy files; file locking on cache writes (FX-ATOM atomic_io helps).

**Result risk:** Med without locks; Low with frozen panel + no writes.

**Steps:** Classify `SOLO_STRATEGIES`; pool the rest; RSS cap via `resource` / kill on >6GB/worker; smoke with 20-file batch.

---

## 6. Smarter mode batching

**Evidence:** haa3: 10× `run_algo` shares one download but **recomputes** overlapping monthly momenta / tax per mode. Many registries share the same price panel.

**Est. speedup:** **~20–40%** inside multi-mode modules when signals are computed once per ticker set.

**Effort:** S–M (natural follow-on to signals library).

**Result risk:** Low if outputs matched mode-by-mode.

**Steps:** `run_all_modes(panel)` API; compute score matrix once; slice top-N per mode.

---

## 7. Skipping plots

**Evidence:** With `SKIP_PLOTS=1`, plot cumtime **~0.06s** in haa3. **68** strategies still plot from `__main__` without checking `SKIP_PLOTS`.

**Est. speedup:** Negligible in runner path; **seconds–tens of seconds** per direct `python strategy_*.py` and less RSS.

**Effort:** S.

**Result risk:** None.

**Steps:** Honor `SKIP_PLOTS` in template `__main__`; default `SKIP_PLOTS=1` in study scripts (already common).

---

## 8. Cache computed signals

**Evidence:** Keller-family / canary strategies recompute 1/3/6/12 month returns every mode. After `taa_common.signals` exists, a disk/memory cache keyed by `(panel_fp, lookbacks, sampling, skip_month)` amortizes.

**Est. speedup:** **~10–30%** on that family; small globally until adoption is wide.

**Effort:** M.

**Result risk:** Low if values bitwise-equal to live compute in tests.

**Steps:** Optional `SignalCache` behind env; disable by default until parity tests pass.

---

## 9. Vectorize Python loops (OLPS, rolling)

**Evidence:** OLPS files use explicit `for t in range(WARMUP, n_days)`; meanreversion `_run_open` **~12.8s** of 47s. stockpick timeouts are data/loop heavy (not profiled fully — 900s cap).

**Est. speedup:** **2–10×** on loop body where logic allows; suite impact concentrated in ~15 OLPS/stock files.

**Effort:** L.

**Result risk:** Med–High (easy to introduce lookahead).

**Steps:** One algorithm at a time; byte-identical equity on fixture window; prefer numpy sliding windows over Python.

---

## 10. numba

**Evidence:** Hot numeric kernels (distances in pattern matching, MLP not applicable — sklearn/C). Best fit: custom loops that remain after vectorization attempts.

**Est. speedup:** **2–5×** on those kernels; optional dependency complexity.

**Effort:** M per kernel.

**Result risk:** Med (float associativity).

**Steps:** Isolate pure functions; `njit` behind try/import; parity tests.

---

## 11. float32 panels

**Evidence:** 1115-ticker CSV panel ~58MB; float64→float32 halves RSS for the price matrix, helping 2-wide on 15GB beside OLPS peaks.

**Est. speedup:** CPU often neutral/slightly better; **enables** safer parallelism (RAM), which is the real win.

**Effort:** M.

**Result risk:** Med — must prove metrics within tolerance (1e-4 or 0.5pp policy).

**Steps:** Cast after load in runner only; compare 20-strategy sample.

---

## 12. Avoid repeated downloads / freshness checks

**Evidence:** Freshness/preflight skipped via flags in profiles; online suite still hits Yahoo (`YFRateLimitError` in haa3 log). `load_prices_with_fallback` merge/write path can run per missing ticker.

**Est. speedup:** Removes multi-minute rate-limit stalls; freshness once = seconds saved × N strategies.

**Effort:** S.

**Result risk:** None for offline study; freshness still on `--refresh-data`.

**Steps:** Suite defaults: `TAA_OFFLINE=1`, `TAA_SKIP_FRESHNESS=1`, single preflight at start; never call Yahoo inside per-strategy loop.

---

## Memory limits for 2-way parallelism (15GB box)

| Class | Examples | Rule |
|-------|----------|------|
| Solo | `olps_*` heavy, `stockpick*`, `mlrank`, `metatrader_nn`, `qlib_tra*` | `max_workers=1` |
| Light pair | Most TAA <30s study | 2 workers, BLAS=1, RSS soft cap ~6GB |
| Panel | Shared read-only parquet | memmap / copy-on-write; no writes |

Also: skip tax + skip plots before enabling 2-wide (drops peak RSS from matplotlib/tax lot maps).

---

## Suggested order of attack

1. `TAA_SKIP_TAX` + suite offline defaults (same day).  
2. Parquet panel + frozen prices (with shared loader).  
3. Incremental hash runner for fix loops.  
4. OLPS history cap / suite quarantine.  
5. Process pool for light strategies only.  

Re-profile haa3 + one OLPS + one ML after each step; update this doc’s numbers.
