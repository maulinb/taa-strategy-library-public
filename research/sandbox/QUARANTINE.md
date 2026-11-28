# Quarantine: strategies under repair (2026-10-16)

These strategies were moved here from the repo root because the
2026-10-16 full-library rerun did not pass them against the fixed-window
baselines. They are **invisible to the runner** (it only globs
`strategy_*.py` in the repo root) and to CI, so the main library stays
green while the research team fixes them here.

**Do not silently skip them.** The runner's final report has an explicit
QUARANTINED section listing every file in this directory.

## Promotion rule

A quarantined strategy moves back to the repo root when:
1. It passes on the frozen data snapshot against the fixed-window baseline
   (CAGR within 0.5pp, start within 35 days, or a documented explanation), and
2. Its fix is reviewed (paper-vs-code disputes resolved against the source paper).

Record the promotion in `PROMOTED.md` with the before/after numbers.


## Performance-quarantined modes (Oct 31, 2026)

22 modes pulled out of the root library after the Oct 30, 2026 full run
(data_as_of 2026-10-30; benchmark SPY Buy & Hold 10.74%/0.59/−55.19%).
Unlike the files above, these are MODE-level moves: the strategy files
stay in root with their kept modes, and the pulled modes live in
`sandbox_strategy_<name>.py` copies in this directory. One file moved
whole because it had nothing worth keeping (olps_relp).
(strategy_uis.py was the second whole-file move; promoted back via PR #271 (branch promote/uis) — see PROMOTED.md.)
Return path for a split mode: merge its registry entries back into the
root file, remove its row here, and regenerate its golden fixture if it
was a first-mode. Return path for a whole file: the §Promotion rule above.

### Whole files moved (1 file, 2 modes)

| File | Modes | Reason |
|---|---|---|
| strategy_olps_relp.py | relp_adap1 | Ruined: -0.86% CAGR / -0.01 Sharpe / -95.8% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_relp.py | relp_adap2 | Ruined: -25.31% CAGR / -0.39 Sharpe / -99.2% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |

### Split modes (14 files, 19 modes)

| File | Mode | Sandbox copy | Reason |
|---|---|---|---|
| strategy_52wkhigh.py | 52wkhigh_longshort | sandbox_strategy_52wkhigh.py | Ruined: -8.07% CAGR / -0.59 Sharpe / -93.1% MaxDD, 1996-01-31→2026-10-09 (~30.7y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_breakdown.py | breakdown_shortonly_3pct | sandbox_strategy_breakdown.py | Ruined: -7.65% CAGR / -0.38 Sharpe / -94.1% MaxDD, 1996-02-29→2026-10-09 (~30.6y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_canslim.py | canslim_sm | sandbox_strategy_canslim.py | Screen never fires on S&P 500 (0 nonzero months; binding leg A: TTM EPS +25% YoY in each of last 3 years) — flat 0% is a design gap, not a data gap. Oct 30 run: +0.00% CAGR / +0.00 Sharpe / 0.0% MaxDD, 2019-01-02→2026-10-09 (~7.8y). |
| strategy_dualthrust.py | dualthrust_spy | sandbox_strategy_dualthrust.py | Ruined: -6.44% CAGR / -0.35 Sharpe / -90.0% MaxDD, 1993-01-29→2026-10-29 (~33.7y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_netnet.py | netnet | sandbox_strategy_netnet.py | Screen never fires on S&P 500, 2016–2025 (cheapest P/NCAV 1.75–2.42 vs the 0.667 buy bar; never even below 1.0). Oct 30 run: +0.00% CAGR / +0.00 Sharpe / 0.0% MaxDD, 2015-01-02→2026-10-09 (~11.8y). |
| strategy_netnet.py | netnet_half | sandbox_strategy_netnet.py | Screen never fires on S&P 500, 2016–2025 (same as netnet; 1/2-NCAV variant). Oct 30 run: +0.00% CAGR / +0.00 Sharpe / 0.0% MaxDD, 2015-01-02→2026-10-09 (~11.8y). |
| strategy_olps_extended.py | rmr | sandbox_strategy_olps_extended.py | Ruined: -4.23% CAGR / -0.06 Sharpe / -95.0% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_finol.py | ppt_w5 | sandbox_strategy_olps_finol.py | Ruined: -6.66% CAGR / -0.08 Sharpe / -92.1% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_meanreversion.py | olmar | sandbox_strategy_olps_meanreversion.py | Ruined: -7.53% CAGR / -0.10 Sharpe / -96.1% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_recent.py | wmmr | sandbox_strategy_olps_recent.py | Ruined: -2.59% CAGR / -0.04 Sharpe / -95.0% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_recent2.py | load_k8 | sandbox_strategy_olps_recent2.py | Ruined: -3.52% CAGR / -0.05 Sharpe / -90.3% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_tco.py | tco1_reversal | sandbox_strategy_olps_tco.py | Ruined: -11.29% CAGR / -0.16 Sharpe / -96.3% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_tco.py | rprt | sandbox_strategy_olps_tco.py | Ruined: -10.02% CAGR / -0.12 Sharpe / -97.6% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_tco.py | rprt_w10 | sandbox_strategy_olps_tco.py | Ruined: -10.54% CAGR / -0.13 Sharpe / -97.6% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_shortinterest.py | si_short | sandbox_strategy_shortinterest.py | Ruined: -16.90% CAGR / -0.92 Sharpe / -96.1% MaxDD, 2010-04-30→2026-10-09 (~16.4y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_tco.py | tco1 | sandbox_strategy_tco.py | Ruined: -11.89% CAGR / -0.17 Sharpe / -96.3% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_tco.py | tco1_notc | sandbox_strategy_tco.py | Ruined: -11.89% CAGR / -0.17 Sharpe / -96.3% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_xsmom.py | xsmom_6m_shortonly | sandbox_strategy_xsmom.py | Ruined: -23.94% CAGR / -0.79 Sharpe / -100.0% MaxDD, 1996-02-01→2026-10-09 (~30.7y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_xsmom.py | xsmom_6m_shortonly_gated | sandbox_strategy_xsmom.py | Ruined: -11.20% CAGR / -0.44 Sharpe / -97.6% MaxDD, 1996-02-01→2026-10-09 (~30.7y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |

**Golden refreshes in this bundle (disclosed, §4.3):** three fixtures were
regenerated because their mode left root and the test pins the first registry
mode — dualthrust (spy → spy_lf), olps_finol (ppt_w5 → ppt_w10), olps_tco
(tco1_reversal → tco1_trend). Two more were refreshed for pre-existing staleness
verified identical on HEAD before this split: breakdown (final_equity 2.199597 →
2.199599, 2e-6 float drift, n_periods unchanged) and uis (n_periods 6008 → 6018,
taa_prices.csv grew 10 rows since Oct 17; values unchanged, equity still flat
1.0). Old values survive in git history.

**Sandbox-copy path notes:** sandbox copies anchor `HERE` at the repo root (two
levels up) and the canslim/netnet/shortinterest copies point their
`ensure_cache` import at root `data/`, so they behave exactly as when they
lived in root. The moved uis/olps_relp tests ride along in this directory with
their fixtures (including a copy of the shared `market_panel.parquet`); run
them from here with the repo root on `PYTHONPATH`.

## Data-blocked (fail to run — missing data, not broken code)

| Strategy | File | Reason | Ticket / ref |
|---|---|---|---|
| tlh_stock | strategy_tlh_stock.py | Snapshot has no 2015 per-stock prices; offline mode won't fetch live | STUDY_FAILURES |

## Differ from baseline (run fine, results moved)

### Big CAGR moves after code changes

| Strategy | File | Move | Note |
|---|---|---|---|
| ~~earnrev~~ | ~~strategy_earnrev.py~~ | ~~**+7.3pp** after month-end change~~ | **PROMOTED 2026-10-16:** investigation showed the month-end change was already reverted byte-identically Oct 15 — no +7.3pp move exists in current code; baseline gap was data vintage. See PROMOTED.md. Open: issue #12. |
| ivol | strategy_ivol.py | 3.5–5pp | Code change suspected — **RESOLVED 2026-11-18 (issue #43 investigation):** REAL CODE BUG — the Oct 2026 execution-timing relabel (`Bm.index - pd.offsets.MonthEnd(1)`) landed on non-trading calendar month-ends (~30% of months); the runner reindexed those rows to all-1.0 flat months. Fix ALREADY on main via PR #132, commit 1328deb5 (positional shift). Independent fixed trial reproduces the spec exactly: ivol_low 12.60%/1.01/−35.65%. File remains quarantined — promotion still gated on the frozen snapshot (§5.5) + review. |
| ~~portfolioinsurance~~ | ~~strategy_portfolioinsurance.py~~ | ~~3.5–5pp~~ | **PROMOTED 2026-11-15 (#41/#43):** REAL BUG - Oct 16 2026 annual 252-day reset (a00f85e6) contradicted MDPI Risks 2023 11:105 Eqs 3-4 (no reset; 1y horizon is the bootstrap evaluation design). Reset removed; Trial B cppi_14 1.25% (bl 1.26), cppi_4 5.61% (bl 5.82), tipp_14 1.25%, eppi 1.22%; MaxDDs match baseline exactly. Paper-map updated. |
| liqmom | strategy_liqmom.py | 3.5–5pp | Code change suspected — **RESOLVED 2026-11-18 (issue #43 investigation):** data vintage, NO fix warranted — three surviving S&P 500 panel pulls give top20 19.79%/18.07%/17.00% (Yahoo restatements); trials bit-identical across pandas 2/3 and PYTHONHASHSEED 0/1, reproducing the #40 verdict (commit 5b4c4277). Gate closes only by re-baselining on a frozen snapshot (§5.5). File remains quarantined — promotion is Maulin's call. |
| ~~flexshort~~ | ~~strategy_flexshort.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** baseline anomaly - Trial A == Oct 16 run (-13.66% vs -13.64%); version test proves the #137 double-lag fix moves results ~0.03pp, not the -2.55pp gap; inputs frozen since Oct 11-13. Docstring/paper-map already quote Trial A. |
| idiomom | strategy_idiomom.py | drift-cagr | |
| ~~lethalcombo~~ | ~~strategy_lethalcombo.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** baseline anomaly - Trial A lethal_short -13.43% (bl -16.41, +2.98pp); Oct 16 worst +2.97pp. Docstring/paper-map already quote Trial A. |
| ~~ma_triple~~ | ~~strategy_ma_triple.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage - Trial A 2.99%/6.07%/7.65%/6.35% (binary +1.03pp vs baseline); filter inert, no logic diff. Paper-map updated to Trial A. |
| ~~olps_ftl~~ | ~~strategy_olps_ftl.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage - Trial A bcrp 32.39% (bl 30.81, Oct 16 exact), ftl 9.63%, ftrl 7.33%, vrp_w60 9.63%. DATA_SOURCES placeholder fixed (documentary). |
| ~~olps_modern~~ | ~~strategy_olps_modern.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage - Trial A worst +1.12pp (kals -18.48% vs bl -19.60%); MaxDDs identical to baseline on all 5 modes. DATA_SOURCES placeholder fixed (documentary). |
| ~~piotroski~~ | ~~strategy_piotroski.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** baseline anomaly - Trial A mom_3x2 17.30% (bl 14.80); standalone re-measured Nov 15 16.95% (Oct 10: 16.04%). Root/sandbox copies had DIVERGED (root had DATA_SOURCES + Oct 18 annotations; sandbox had the datetime64 + DATA-dir fixes) - reconciled into one root file (both sets of changes kept). Docstring Validation is the Oct 10 record + Nov 15 re-measurement note. |
| ~~qlib_tra_daily~~ | ~~strategy_qlib_tra_daily.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage - Trial A tra_d_k1 22.24% (Oct 16 exact), tra_d_k4 23.65%, mom_d 21.19% (+1.77pp vs baseline), bh_ew 12.24%. MaxDDs identical to baseline on all 4 modes. |
| ~~qmj~~ | ~~strategy_qmj.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage - Trial A longshort -0.74%, longonly 12.11% (bl 9.26, +2.85pp), qualitymom -0.72%. Paper-map updated to Trial A. |
| ~~stockmom~~ | ~~strategy_stockmom.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage + DATA_SOURCES added (was unrunnable - no DATA_SOURCES, no PIT/SELF flags; runner failed it loudly). Runner Trial A (2026-10-09): 12 modes, worst +1.95pp (lb3 17.71% vs bl 15.76%), Oct 16 worst 1.85pp; starts exact. Paper-map updated to Trial A. Promoted together with stockmom2 (which imports from it). |
| ~~stockmom2~~ | ~~strategy_stockmom2.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage + DATA_SOURCES added + REAL BUG FIXED: 3 mom3 dow30_n20 modes skipped ('weights do not sum to 1.0' - only 18 of 20 DOW30 members had valid momentum on 1996-01-31, weights summed 18/20=0.90). Fix in parent _compute_monthly_weights: w = 1.0/len(picks). Runner Trial B (2026-10-09): 73 modes, 0 skips (Trial A 70 + 3 fixed); other 70 modes bit-identical to Trial A. Fixed modes: lb6 10.54%/0.75/-32.28%, lb13612u 10.51%/0.80/-19.79%, lb13612w 10.20%/0.80/-19.77%. Worst drift vs baseline +5.22pp (lb5_n10 23.45% vs 18.23%) is data vintage (standalone also ~23.4%; inputs frozen Oct 11; baseline panels irreproducible). Oct 2026: strategy_stockmom3.py folded in as 18 mom3_* VFISX-cash modes (cash kwarg); stockmom3.py deleted — same engine, byte-identical results verified. |
| syyshort | strategy_syyshort.py | drift-cagr | **RESOLVED 2026-11-18 (issue #43 investigation):** data vintage in the fundamentals panel, NO fix — controlled panel swaps prove fundamentals alone drive the whole spread (price panel inert); the Oct 15 baseline −25.92% is NOT reproducible from any surviving panel combination (surviving span −23.36% to −21.32%). Fundamentals pulls overwrite in place. Stays a documented negative on this window. Gate: re-baseline on a frozen snapshot (§5.5) + review. |
| ~~usdma~~ | ~~strategy_usdma.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage - Trial A 10.37% (bl 8.22, +2.15pp); Oct 16 run 10.50%. No logic diff. Paper-map updated to Trial A. |
| ~~verma_hmm~~ | ~~strategy_verma_hmm.py~~ | ~~drift-cagr~~ | **PROMOTED 2026-11-15 (#41/#43):** data vintage - Trial A hmm_top1 8.69% (bl 8.82), hmm_6040 7.38%, hmm_rl 13.46% (+0.56pp), hmm_top1_insample 19.62%. DATA_SOURCES placeholders cleaned. |

### Start-date jumps (1–2 years later, no cause yet)

| Strategy | File | Note |
|---|---|---|
| ~~tutor_student~~ | ~~strategy_tutor_student.py~~ | ~~Start 1–2y later than baseline~~ | **PROMOTED 2026-11-15 (#41/#43):** start shift EXPLAINED - commit 6683eb1 (Oct 16, Keller BAA/DAA paper-deviation fix) changed the tutors; baseline predates it. Trial A baa_tutor 8.33% (bl 9.43), daa_tutor 8.81% (bl 7.91); daa student start 2008-09-30 -> 2010-09-30 (first valid prediction after tutor fix). |
| tutor_student_keller | strategy_tutor_student_keller.py | Start 1–2y later than baseline |
| ~~vixbackreentry~~ | ~~strategy_vixbackreentry.py~~ | ~~Start 1–2y later than baseline~~ | **PROMOTED 2026-11-15 (#41/#43):** start-jump EXPLAINED - Oct 16 jump was a snapshot-data artifact (short VIX3M cache in snapshot; live data has longer history). Trial A starts EXACT baseline (2007-07-31/2006-07-31); base 9.54% (bl 9.77), reentry 10.54%, reentry_sahm 11.07%, unconditional 1.76%. Paper-map updated to Trial A. |

### OLPS gaps — RESOLVED 2026-10-16: data vintage, not code

The data-vs-code check (rerun on older code + same data) reproduced the
gaps identically, so the 0.6–2.5pp differences come from the newer data
snapshot, not the code changes. All four promoted back to the repo root
2026-10-16: olps_classic, olps_finol, olps_recent, olps_recent2.

## Resolved (not quarantined)

- **taamacro25**: was failing on a missing FRED file; file rebuilt, now runs (gap is newer FRED data).
- **tacticalyield**: 0% → 3.54% after FRED month-alignment fix (result-changing, needs team review, but in library).
- **equity_pct, goldmanbb**: histories now start 2022 after the label-word fix removed a bad ticker. Fix is correct; 20y of backtest lost to a data limitation. Stay in library; consider a long-history proxy.
- **mlrank**: finished cleanly, all 6 modes OK.
- **stockpick_pit, qlib_tra**: finished the full rerun 2026-10-16 — both pass (stockpick_pit 36 modes, qlib_tra 3 modes). Stay in library.
