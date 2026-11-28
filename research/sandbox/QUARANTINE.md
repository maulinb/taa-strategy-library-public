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
`sandbox_strategy_<name>.py` copies in this directory. Two files moved
whole because they had nothing worth keeping (olps_relp, uis).
Return path for a split mode: merge its registry entries back into the
root file, remove its row here, and regenerate its golden fixture if it
was a first-mode. Return path for a whole file: the §Promotion rule above.

### Whole files moved (2 files, 3 modes)

| File | Modes | Reason |
|---|---|---|
| strategy_olps_relp.py | relp_adap1 | Ruined: -0.86% CAGR / -0.01 Sharpe / -95.8% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_olps_relp.py | relp_adap2 | Ruined: -25.31% CAGR / -0.39 Sharpe / -99.2% MaxDD, 2015-01-02→2026-10-09 (~11.8y) — negative return with a drawdown worse than −90%; equity effectively wiped out. |
| strategy_uis.py | uis | Equity flat 1.0 from a B/X column mismatch (forensic-audit CRITICAL, Oct 19, 2026) — quarantined until the fix decision lands. Oct 30 run: +0.00% CAGR / +0.00 Sharpe / 0.0% MaxDD, 2002-11-29→2026-10-30 (~23.9y). |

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
| naaim | strategy_naaim.py | `naaim_exposure.csv` missing; automated download blocked | STUDY_FAILURES |
| tlh_stock | strategy_tlh_stock.py | Snapshot has no 2015 per-stock prices; offline mode won't fetch live | STUDY_FAILURES |

## Differ from baseline (run fine, results moved)

### Big CAGR moves after code changes

| Strategy | File | Move | Note |
|---|---|---|---|
| ~~earnrev~~ | ~~strategy_earnrev.py~~ | ~~**+7.3pp** after month-end change~~ | **PROMOTED 2026-10-16:** investigation showed the month-end change was already reverted byte-identically Oct 15 — no +7.3pp move exists in current code; baseline gap was data vintage. See PROMOTED.md. Open: issue #12. |
| ivol | strategy_ivol.py | 3.5–5pp | Code change suspected |
| portfolioinsurance | strategy_portfolioinsurance.py | 3.5–5pp | Code change suspected |
| liqmom | strategy_liqmom.py | 3.5–5pp | Code change suspected |
| pead | strategy_pead.py | 3.5–5pp | Code change suspected |
| flexshort | strategy_flexshort.py | drift-cagr | |
| idiomom | strategy_idiomom.py | drift-cagr | |
| lethalcombo | strategy_lethalcombo.py | drift-cagr | |
| ma_triple | strategy_ma_triple.py | drift-cagr | |
| olps_ftl | strategy_olps_ftl.py | drift-cagr | |
| olps_modern | strategy_olps_modern.py | drift-cagr | |
| piotroski | strategy_piotroski.py | drift-cagr | |
| qlib_tra_daily | strategy_qlib_tra_daily.py | drift-cagr | |
| qmj | strategy_qmj.py | drift-cagr | |
| stockmom | strategy_stockmom.py | drift-cagr | |
| stockmom2 | strategy_stockmom2.py | drift-cagr | Lint commit 8b64db4 moved worst-mode CAGR 4.28pp — under investigation (issue #40). Oct 2026: strategy_stockmom3.py folded in as 18 mom3_* VFISX-cash modes (cash kwarg); stockmom3.py deleted — same engine, byte-identical results verified. |
| syyshort | strategy_syyshort.py | drift-cagr | |
| usdma | strategy_usdma.py | drift-cagr | |
| verma_hmm | strategy_verma_hmm.py | drift-cagr | |

### Start-date jumps (1–2 years later, no cause yet)

| Strategy | File | Note |
|---|---|---|
| tutor_student | strategy_tutor_student.py | Start 1–2y later than baseline |
| tutor_student_keller | strategy_tutor_student_keller.py | Start 1–2y later than baseline |
| vixbackreentry | strategy_vixbackreentry.py | Start 1–2y later than baseline |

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
