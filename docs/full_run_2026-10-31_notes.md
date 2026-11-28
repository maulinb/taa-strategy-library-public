# Full library run, 2026-10-31 — notes (FINAL)

Status: FINAL. The run completed Oct 31, 2026, ~18:18 PDT. Nothing in
this doc is back-filled from standalone runs. Sources: the run log
(`~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/full_run_20261031_postsplit.log`),
`data/final_summary_report.csv`, `data/run_provenance.json`, the
checkpoint `data/checkpoint/state.json`, and commits `9290f504`
(split) and `2d608294` (promotion bundle).

## 1. Completion

- Launched Oct 31, 2026, ~12:05 PDT: `python3 run_all_strategies.py
  --no-plots`, fresh (not a speed run), tax columns computed, no
  `--rebuild-site`.
- Completed Oct 31, 2026, ~18:18 PDT. Final segment per
  `data/run_provenance.json`: `run_started_utc 2026-11-01T01:04:01Z`,
  `run_completed_utc 2026-11-01T01:18:39Z`, `checkpoint_resumed_n
  1377`, `n_ran 1683`, `n_omitted 0`, `n_quarantined 25`,
  `data_asof 2026-10-30`, `refresh_data false`,
  `rebuild_stale_caches false`, `preflight_ran true`,
  `strategy_filter null`.
- Log line, verbatim: "RUN COMPLETENESS: 1683 strategies ran, 0
  omitted (0 legitimate, 0 UNEXPECTED), 25 QUARANTINED".
- `data/final_summary_report.csv`: 1,684 lines (header + 1,683 rows).
- Checkpoint meta: `git_commit 9290f5046c99f89d1c14d9e86e05bf134c0468aa`,
  `n_planned 1673`, `completed 1673`, vintage verified. No runner is
  alive. The run watch cron was removed on completion.

## 2. Row reconciliation — 1,683 rows vs 1,673 planned modes (+10, verified)

The +10 rows decompose exactly as follows (verified against the CSV,
the runner source, and the log):

- 6 bespoke LAA rows (`strategy_laa2.py`): "LAA Classic Keller LAA",
  "LAA LAA Paper", "LAA LAA GT", "LAA LAA GT 60/40", "LAA LAA GT
  Permanent Portfolio", "LAA LAA GT Dual Momentum". These DUPLICATE
  the 6 `LethargicAssetAllocation` registry modes (classic_laa, paper,
  gt, gt60, gtpp, gtdual), which have their own rows. Consolidation of
  the bespoke rows into the registry path is his call (standing open
  item; the runner's DGA/EAA/VMM bespoke blocks were already removed
  on the same grounds).
- 1 bespoke GTT row: "GTT_Strategy" (`strategy_gtt.py`, runner bespoke
  block). The registry modes "GTT_Strategy [original]" and
  "GTT_Strategy [redux]" are separate rows.
- 1 SPY Buy & Hold benchmark row (File empty).
- 2 STALE restored rows — NOT Oct 31 runs, do not cite as such:
  - `XSMomAlgo [xsmom_6m_shortonly]` — CAGR −23.94%, MaxDD −99.98%,
    ends 2026-10-09.
  - `XSMomAlgo [xsmom_6m_shortonly_gated]` — CAGR −11.20%, MaxDD
    −97.56%, ends 2026-10-09.
  - Both are quarantined modes removed from root by the split (§3).
    The final summary restored 1,695 records from the Oct 30
    checkpoint (log: "final summary: restored 1695 mode records from
    checkpoint"); these two beyond-plan records leaked into the CSV
    as-is. The log flags both STALE, 15 sessions behind (lines
    7803–7804). Strictly, then: 1,681 fresh rows + 2 stale restores =
    1,683 rows, and the runner's "1683 strategies ran" line counts
    rows, not fresh runs.

## 3. Split context

Commit `9290f504` (Oct 31, 2026): 22 modes out of root — 18 ruined
(negative CAGR, MaxDD worse than −90%) + 4 flat (canslim_sm, netnet,
netnet_half, uis). Planned modes 1,695 → 1,673; root files 534.
Manifest: `research/sandbox/QUARANTINE.md`.

## 4. Interruption / resume history (condensed)

The run was killed repeatedly and resumed by the watch cron with
`--resume`; no results were lost, and the final segment completed
cleanly:

- VM restart ~12:33 PDT killed the fresh run (uptime-proven; no
  OOM evidence; runner RSS ~1.1 GB of 7.7 GB). Watch resumed ~12:45
  (restored 404/1,673; checkpoint held stale Oct-30-plan records,
  mismatched records re-run).
- VM reboot ~14:32 PDT killed the second segment; watch relaunched,
  then that segment died; watch relaunched restoring 1,197/1,673.
- A segment died ~15:20 PDT with NO reboot (boot still 14:32), no
  traceback — cause undetermined. Coordinator relaunched ~15:33 PDT.
- VM restart ~16:32 PDT killed a segment. Watch relaunches at 16:44
  (restored 1,197) and 17:14 (restored 1,377) and 17:44 followed; the
  17:44 segment died silently before 18:01 PDT (no traceback, no
  reboot). Coordinator relaunched ~18:01 PDT (restored 1,377/1,673,
  vintage verified); that segment completed 18:18 PDT.
- Log progress lines lag the checkpoint count all day because Python
  stdout is block-buffered when redirected to a file — buffered lines
  are lost on SIGKILL while checkpoint writes survive. That explains
  checkpoint (1,377) ahead of log progress (1,025); it does not
  explain the silent deaths.

## 5. Promotion bundle landed after the run (commit 2d608294)

Eight sandbox strategies were promoted to root AFTER this run
completed (commit `2d608294`, "Promote 8 sandbox strategies to root
(Oct 31 bundle)", 28 files, 5,710 insertions): eomspread,
preelection, eomtreas, aipullback, aaacashfilter (own root file, not
folded into adaptiveaa), holygraildm, sadekoom, tripod — 26 modes
total. New library counts: 542 files / 1,699 modes.

These 8 were sandbox-only during this run and therefore have NO rows
in this CSV. Their standalone validation numbers remain authoritative
until the next full run includes them. Do NOT cite this CSV as
evidence for any of the 8.

qpcommport was HELD OUT of the bundle: 3 of its 5 modes are
near-identical re-implementations of root `strategy_commshock.py`
(same Quantpedia article, same 10-ETF universe); only comm_ma24 and
comm_top2_voltarg are new. Decision owed before the next full run:
(a) promote as-is, (b) fold the 2 new modes into commshock, or
(c) drop. Built files preserved at
`~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/qpcommport_held_out/`.
An undecided root copy must not be left in place — the runner and
`tools/count_modes.py` pick up any root `strategy_*.py` file, so it
would silently enter the next full run.

## 6. Dashboard rebuild status — REBUILT, NOT COMMITTED (blocked)

A rebuild was attempted Nov 1, 2026: `python3
data/rebuild_site_data.py` then `python3 generate_dashboard.py`
both completed. The rebuilt HTML (12,692,030 bytes) carries the
correct provenance values (data as of 2026-10-30, refreshed: no,
caches rebuilt: no, preflight: yes), and the 8 newly promoted
strategies appear with null metrics (graceful — no rows or curves
yet). Desktop/mobile rendering and console errors were NOT verified
(a browser check is owed; the rebuild was done without browser
tools).

The dashboard commit is HELD for a known defect, do not ship this
build as-is:

- **Carry-forward bug.** `data/rebuild_site_data.py` loads the
  existing detail JSON "for preservation + attribution fallback"
  (~lines 473–485, re-emitted ~line 582), so entries for modes that
  left the library are carried into the new build. Verified in the
  rebuilt HTML: removed modes persist — canslim_sm (12 mentions),
  netnet_half (11), uis-file entries, olps_relp — although none of
  them has a row in this run's CSV. (The 2 stale xsmom rows in §2
  are a separate, CSV-level artifact; the other ~20 removed modes
  come from this carry-forward.) Fix + final rebuild pending
  (parent-tracked): the fix must clear the repo dashboard file (this
  rebuild), the Dynamic view (rescan after the data fix), and the
  shareable snapshot (rebuild after the dashboard commit).
- **Unmatched pair on disk.** `data/library_master.json` and
  `data/library_strategy_detail.json` were rewritten by a concurrent
  process at 02:28 UTC, after this rebuild's 02:11 UTC JSONs, so the
  on-disk JSONs and HTML are not a matched pair. Do not commit them
  as a set until the fixed rebuild regenerates both together.
- This run doc is written but left UNCOMMITTED so it can ride with
  the fixed dashboard commit. The hosted artifact rebuild
  (`artifact.edit`, verbatim "Rebuild") and the Dynamic rescanOutputs
  action remain parent steps after that commit.

## 7. Open items carried forward

- qpcommport decision (§5) — before the next full run.
- §4.2 step 3b throwaway-branch runner validation for the 8 promoted
  files — deferred to the next full run (no runner invocations were
  permitted during the promotion).
- aaacashfilter panel watch item: on the raw `taa_prices.csv` union
  panel the strategy reads ~6% CAGR because the panel carries 1,441
  all-NaN weekend rows in-window and the strategy counts its 126/63-
  day windows in rows; dropping all-NaN rows (the runner's panel
  behavior) reproduces validation (~12.5%). Verify the next full
  run's aaacashfilter numbers land near 12.5%, not ~6%.
- Bespoke LAA/GTT consolidation (§2) — his call.
- Whether to strip the 2 stale xsmom rows from future CSVs — do not
  silently edit run output; any strip needs disclosure.
