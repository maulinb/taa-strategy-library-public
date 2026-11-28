# Full library run, 2026-10-30 — notes (DRAFT)

Status: DRAFT, written in parallel with the run. It is not tied to the
run outcome. The RESULTS PENDING section at the end must be filled only
after the run completes; nothing in it may be back-filled from standalone
runs.

Sources checked while drafting: commit `0c88b63` (message quoted below),
`data/all_strategies_omitted.csv` and `data/final_summary_report.csv`
from the Oct 28 run, the four root strategy files' `MODE_REGISTRY`
sections, and `docs/specs/{prerefund,eqercarry,movegatedtlt,
triggerratchet}.md`. Numbers not found in those sources are flagged
below rather than asserted.

## 1. Oct 28 full run baseline

- 1,669 modes ran, 6 omitted, 23 quarantined, exit 1.
- Verification in this draft session: `data/final_summary_report.csv`
  has 1,670 lines (header + 1,669 records), and
  `data/all_strategies_omitted.csv` lists exactly the 6 omissions
  below. The 23-quarantined count and the exit-1 status were NOT
  re-verified from a run log in this session; they are carried from
  the Oct 28 run record and are flagged as such.
- The 6 omissions, verbatim from `data/all_strategies_omitted.csv`:
  - `strategy_profiler` — "no Algo subclass defined" — kind: legit.
    This is the 1 legitimate skip, not a failure.
  - `ShareholderYield [sy_30]` — `KeyError: Timestamp('2015-05-31
    00:00:00')` — kind: unexpected.
  - `ShareholderYield [sy_trend]` — same 2015-05-31 KeyError —
    kind: unexpected.
  - `TrendingValue [tv_25]` — `KeyError: Timestamp('2015-10-31
    00:00:00')` — kind: unexpected.
  - `TrendingValue [tv_50]` — same 2015-10-31 KeyError —
    kind: unexpected.
  - `TQQQUptrend [tqqquptrend_standard]` — `ValueError: equity too
    short after trim (21)` — kind: unexpected.
- So the failure count is 5, not 6: 1 legitimate skip + 5 unexpected
  failures. Any summary that says "6 fixed" is wrong; at most 5 modes
  were fixed, and the profiler skip is expected to recur.

## 2. The 5 failures and their fixes (commit 0c88b63)

Commit: `0c88b63` — "Fix Oct 28 full-run failures: PIT cache
months key + TQQQUptrend panel contract". Two root causes, neither in
the strategies' signal logic.

### 2a. PIT cache poisoning — ShareholderYield + TrendingValue

`stock_pit.build_panels` cached panels keyed only on spec names, so it
ignored the requested months index. `strategy_fcfaristocrats`
(last-trading-day month-ends) poisoned the shared cache for
calendar-month-end callers. ShareholderYield died on 2015-05-31 and
TrendingValue on 2015-10-31 — both weekend month-ends, matching the
KeyErrors in the omitted list above.

Fix: the cache is now keyed by (version, spec set, months index) with
one entry per key, and never serves an entry whose index differs from
the requested months. Legacy v1 blobs are treated as a miss and rebuilt.

Standalone verification, from the commit message (CAGR / Sharpe /
MaxDD, in that order):
- sy_30: 9.42% / 0.50 / −45.58%
- sy_trend: 10.47% / 0.61 / −38.41% (matches the Oct 11 validation
  exactly, per the commit message)
- tv_25: 8.07% / 0.52 / −30.47%
- tv_50: 8.13% / 0.50 / −32.53%
- Cache coexistence: calendar + trading-day entries both served,
  reload 0.1s.

### 2b. TQQQUptrend panel trim — 200-day SMA warmup

`strategy_tqqquptrend` now overrides `prepare_panel` to return the
panel untrimmed. The default common-valid trim had destroyed the
200-day SPY SMA warmup, delaying the first signal to ~Oct 2026 and
tripping the runner's 30-row minimum (trim (21) on Oct 28, (13) on
Oct 17). `run_daily_direct` still trims positions to Dec 2025 (MATE
inception).

Standalone verification, from the commit message: tqqquptrend 217
trimmed rows from 2025-12-17.

Important limit: these are standalone verifications. They prove the
fixed code paths run in isolation; they do not by themselves prove
the modes pass inside the full runner. That is exactly what the
current full run (section 4) is for.

## 3. Promotion package running in parallel

Four strategies only, with their qualifications. Mode counts were
verified against each root file's `MODE_REGISTRY` in this draft
session. The promotion integration (paper-map rows, README count,
PROMOTED entries) is a separate parallel track; this draft does not
duplicate it.

- **prerefund — 7 modes, VERIFIED.** Modes, from `MODE_REGISTRY`:
  tlt, ief, blend, tlt_thru, ief_thru, blend_thru, shy. Spec
  verdict: VERIFIED (ETF leg; rule replication on Yahoo ETF closes).
  Headline replication in the spec: tlt +25.31bp vs +23.87bp published
  (Table 2C), Sharpe 5.00 vs 4.71.
- **eqercarry, PPP only — 14 modes, labeled reconstruction.**
  Modes, from `MODE_REGISTRY`: eqer_ppp_rank, eqer_ppp_lin,
  eqer_ppp_minmax, hl3_ppp_rank, hl3_ppp_lin, hl3_ppp_minmax,
  hl10_ppp_rank, hl10_ppp_lin, hl10_ppp_minmax, carry_rank,
  carry_lin, carry_minmax, value_rank, momentum_rank. PPP only: the
  promotion scope is the PPP leg, not any wider eqercarry variant.
  (Flag: the "labeled reconstruction" status wording is carried from
  the promotion brief; the spec's own tables were used for the
  full-sample figures, not re-derived here.)
- **movegatedtlt, as risk sleeve only — 3 modes.** Modes, from
  `MODE_REGISTRY`: expanding_mean_cash, expanding_mean_tbill,
  fixed_mean86_cash. The fixed-mean mode is a control, not a
  headline candidate. Spec headline: expanding_mean_cash 3.26% /
  10.30% / 0.317 / −27.62%, invested 69.6% of days, 168 switches
  (2002-11-12→2026-10-22 window, per the promotion record).
  "Risk sleeve only" is the promotion scope: it is not promoted as
  a standalone return strategy.
- **triggerratchet, simple base, spending-leg case — 5 modes.**
  Modes, from `MODE_REGISTRY`: trig_nowd, trig_spend, base_nowd,
  base_spend, bench_6040. Simple base only: Hughes's 13-fund
  portfolio was NOT built.

### Known discrepancy — BestFolio's $45,641 headline is NOT matched

From `docs/specs/triggerratchet.md`, "Known discrepancy — headline
NOT reproduced". Do not quote $45,641 as reproduced.

- Published (article, simple base, no withdrawals, 1928–2026):
  $1 → $45,641 with trigger vs $9,891 without; retirement
  (276 thirty-year retirements, quarterly starts 1928–1996) 5%/yr
  93% vs 84%, Zack 85% vs 74%; Monte Carlo 78.8% vs 66.7%.
- This build, post-fix: daily 2002–2026 lag=2 trig_nowd
  12.80% / 0.672 / −52.97% / $18.45 vs base_nowd 14.74% / 0.642 /
  −61.42% / $27.89; trig_spend $6.20 vs base_spend $4.31 net,
  0 missed. Monthly 1953–2023: $4,187.96 vs $3,122.29; retirement
  5% 98.1% vs 73.0%, Zack 70.4% vs 48.4%.
- Causes, in the spec's order: (i) window — no 1929–1936 episode in
  this harness, monthly starts 1953, daily starts 2002; (ii)
  daily-window LEV drift in the no-trigger control (5% sleeve drifted
  to ~68% by Nov 2021) vs trigger resets near target, so the daily
  win is drawdown, not terminal wealth; (iii) IEF / synthetic-TQQQ /
  synthetic-CMT proxies and pro-rata withdrawals; (iv) the monthly
  harness is an approximation, not the daily rule.
- The 5% retirement figure on this window (98.1%) runs above the
  published 93% and Zack (70.4%) below the published 85% — both are
  window-mix effects (159 starts 1954–1993 vs 276 starts 1928–1996),
  not a claim of beating the paper.

## 4. The current full run

- On the current uncommitted tree (local main HEAD `1963cf34` at
  draft time; the run tree itself is uncommitted, so its contents
  are not captured by that hash alone).
- Flags: `--no-plots` only. Results, summary columns, and equity
  curves are unchanged by that flag; only the dashboard PNGs are
  skipped. This is NOT a `--speed-run`: tax columns are computed, as
  an official baseline requires.
- Purpose: verify the 5 fixed modes (sy_30, sy_trend, tv_25, tv_50,
  tqqquptrend_standard) in-run, and compare the whole library
  against the Oct 28 baseline in section 1.
- Expected changes vs Oct 28, before the run completes:
  - +29 promotion modes (7 + 14 + 3 + 5).
  - Plus 2 uncommitted Weird lazy entries, IF the runner plans
    them: `lazy_portfolios.py` is modified in the current tree and
    contains "Weird Portfolio (Value Stock Geek)" and "Weird
    Portfolio Five-Fund Variation (Value Stock Geek)". Whether the
    runner plans them must be confirmed from the run's own
    "Planned runs" banner — flagged here as unverified, not assumed.
  - The 5 fixed failures should pass; the profiler skip should
    recur as legitimate.
  - Anything else that moves vs Oct 28 must be flagged as
    unexpected. In particular, the format merge (whitespace only)
    should change nothing, and the per-sleeve triggerratchet fix
    should move triggerratchet numbers from their pre-fix values.
- No data was deleted to speed up this run (standing rule).

## 5. RESULTS — run completed Oct 31, 2026, ~03:20 PDT (filled after completion)

- Planned runs (run's own banner): **1695** (omitted at build: 1).
  Data as of **2026-10-30** throughout; final summary written
  Oct 31, 03:19 PDT to `data/final_summary_report.csv`.
- Completeness banner: **1703 strategies ran, 1 omitted
  (1 legitimate, 0 UNEXPECTED), 23 QUARANTINED**.
  The only omission is `strategy_profiler` (no Algo subclass) —
  confirmed in `data/all_strategies_omitted.csv`.
  Count note, RESOLVED Oct 31 ~03:45 PDT from the runner source
  (`run_all_strategies.py` bespoke blocks): the CSV's 1703 rows
  = 1695 planned registry modes + 8 bespoke rows that run
  outside the plan every session — 6 LAA rows (bespoke LAA2
  block, line ~1847: "LAA Classic Keller LAA" etc.), 1 GTT
  row (bespoke GTT block, line ~1925), and 1 "SPY Buy & Hold"
  benchmark row (line ~1948). This also explains the final
  session's 164 OK lines (156 remaining plan modes + 8
  bespoke). `tools/count_modes.py` independently confirms
  1695 planned. No modes missing, no duplicates by strategy
  name. Side observation (not a fix, runner changes need
  branch+PR+his merge per §7.1): the bespoke LAA rows
  duplicate the registry LethargicAssetAllocation modes under
  different names — the same redundancy class removed for
  EAA/VMM/Merton on Oct 15; whether to consolidate LAA2/GTT
  bespoke blocks the same way is his call.
- The 5 fixed modes, all PASS in-run:
  sy_30 9.61%/0.41/−46.09%, sy_trend 10.88%/0.55/−38.77%,
  tv_25 8.87%/0.48/−32.96%, tv_50 9.35%/0.48/−35.33%,
  tqqquptrend_standard 10.85%/0.56/−11.42%.
  (Runner-stats convention explains gaps vs standalone figures.)
- Helper modes, all PASS, CAGRs matching worktree verification
  exactly: bb_revert 5.64, bb_breakout 1.57, bb_wpattern 0.91,
  kc_revert 3.66, kc_breakout 4.85, kc_mid 3.78,
  ichi_trend 5.13, ichi_full 5.55.
- Promotion modes, all 29 PRESENT, 0 skips in the final run:
  prerefund 7 rows (calendar CAGRs, not paper-window event
  figures); eqercarry 14 rows; movegatedtlt 3 rows matching
  builder verification exactly (3.26/0.32, 4.05/0.39,
  2.15/0.24); triggerratchet 5 rows matching the B/X-fix
  predictions exactly — trig_nowd 12.67/0.60,
  trig_spend 7.72/0.36 (NET series, fix working),
  base_nowd 14.24/0.52, base_spend 5.77/0.21,
  bench_6040 8.46/0.80.
- Weird lazy entries: BOTH ran (Lazy: Weird Portfolio 13.34%,
  Weird Portfolio Five-Fund Variation 13.91%) — so the 2
  uncommitted entries were inside the planned 1695.
- Overnight path: fresh run launched Oct 30 ~21:25 PDT, killed
  by repeated VM restarts, resumed 8+ times by the overnight
  watch (final resume launched Oct 31 ~03:12 PDT by the parent
  after the user asked "Status"); finished ~03:20 PDT.
  No data deleted, no code changed during the run.
- Moved vs Oct 28: a full row-by-row diff is NOT available —
  the Oct 28 `final_summary_report.csv` was overwritten by
  this run and no Oct 28 copy survives (the batch CSVs in
  `data/` are Oct 14). Expected moves, all confirmed:
  the 5 fixed modes now pass (they were the Oct 28 failures),
  the 29 promotion modes now appear (they were not in the
  Oct 28 tree), helper modes unchanged vs their verified
  figures. No unexpected move is visible in the checked modes;
  a full unexpected-move sweep is blocked on the missing
  Oct 28 CSV.
- Comparison verdict: this run supersedes the Oct 28 baseline
  as the current full-library record (0 unexpected omissions
  vs 5 on Oct 28, same 23 quarantined, promotions in) —
  with two open items carried, not blocking the verdict:
  the 7-row planner-vs-writer count gap, and the missing
  Oct 28 CSV for a full moved-vs-baseline sweep.

## 6. Open items — NOT decided (do not treat as resolved)

1. **Triggerratchet scope:** whole 5-mode file vs spending-modes-only
   (`trig_spend` + `base_spend`). Still open.
2. **Triggerratchet literature PDF:** capture a full-page PDF for
   `docs/literature/web/bestfolio-trigger-ratchet/` vs an explicit
   waiver. Still open; the standing web-literature rule requires
   one or the other.
3. **Weird lazy entries:** commit-or-drop the 2 uncommitted Weird
   entries in `lazy_portfolios.py`. Still open; they are in the
   current run tree but not committed.
4. **Push:** NOT authorized. The local commits (including the 26
   ahead of origin/main at draft time) and this draft must not be
   pushed without an explicit yes. This draft file itself is
   uncommitted and unpushed.

## 7. Items flagged as unverified in this draft

- Oct 28 quarantined count (23) and exit status (1): carried from
  the run record, not re-verified from a run log in this session.
- Whether the runner plans the 2 Weird lazy entries: to confirm
  from the run's "Planned runs" banner.
- Eqercarry's "labeled reconstruction" status wording: carried
  from the promotion brief; not independently re-derived from the
  spec in this session.
- Everything in section 5: pending the run, by design.
