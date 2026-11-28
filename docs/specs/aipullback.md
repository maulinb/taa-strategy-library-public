# Algorithm Strat: AI-Assisted Multi-Asset Pullback — Quantpedia (2026) (aipullback)

Source: Quantpedia blog, 19 Jun 2026, "Testing an AI-Assisted Research Workflow for Multi-Asset Pullback Strategy Discovery".
Literature: `docs/literature/quantpedia_aipullback_2026/` (source.md + page-text capture; NO PDF).
Build: `strategy_aipullback.py` (promoted from `research/sandbox/sandbox_strategy_aipullback.py` on 2026-10-31; the sandbox file is retained as a record and is not edited).
Status: PROMOTED to repo root 2026-10-31 (uncommitted at promotion time; coordinator stages/commits). FAITHFUL RECONSTRUCTION (6 ETFs, Feb 2006–Oct 2026), verdict VERIFIED — independent Yahoo-data reconstruction reproduces the blog's headline numbers closely. Selection-bias flag retained (see below).

## Data

- `data/taa_prices.csv` (daily Yahoo adjusted closes; registered builder `pull_taa_prices.py`). History loaded from 2005-01-01 so the 200-day SMA is warm by Feb 2006.
- Panel hygiene (repo convention): all-NaN weekend rows dropped; rolling stats computed per ticker on valid closes only; a ticker with a missing close produces no signal that day.

## Signals (daily; buy at the signal close, exit at the next close — the blog's own convention, no t→t+1 lag)

- Trend filter: close > 200-day SMA.
- Trigger: last 2 (sweep-best) or 3 (recommended) daily returns negative.
- Hold: 1 day.

## Modes (one table per mode; modes are never collapsed)

Shared by all signal modes: universe SPY/EEM/IEF/FXE/GLD/DBC; trend filter close > 200-day SMA (computed per ticker on valid closes only); hold 1 day (buy at signal close, exit at next close); signal day t earns the close-to-close return t→t+1; uninvested capital is cash at 0%; no transaction costs; no monthly rebalance and no month-end logic (daily strategy).

### `dyn_ew_2d` — headline mode (sweep-best)

| Parameter | Value |
|---|---|
| Down days (consecutive negative daily returns) | 2 |
| Sizing | Dynamic EW: weight = 1 / N_active on each signalling ETF, 0 otherwise; total = 100% whenever ≥1 signal, 0% otherwise |

### `dyn_ew_3d` — recommended spec

| Parameter | Value |
|---|---|
| Down days | 3 |
| Sizing | Dynamic EW, as `dyn_ew_2d` |

### `voltarget_2d`

| Parameter | Value |
|---|---|
| Down days | 2 |
| Sizing | Per signalling ETF: 10% ÷ annualised 21-day realised vol (21-day return std, ddof=1, × √252). Raw weights are scaled proportionally so total exposure is capped at 100% (if raw total < 100%, weights stand as computed, i.e. under-invested) |

### `voltarget_3d`

| Parameter | Value |
|---|---|
| Down days | 3 |
| Sizing | Vol-targeted, as `voltarget_2d` |

### `ew_bh` — benchmark (no signals)

| Parameter | Value |
|---|---|
| Down days | — (no trigger) |
| Sizing | Equal-weight buy-and-hold: daily mean of the six ETFs' close-to-close returns (mean skips a missing ticker that day; days with no valid return are dropped) |

## Portfolio construction

- Dynamic EW: each day, active signals share 100% equally; uninvested capital is cash at 0%.
- Vol-targeted: each entering ETF sized 10% ÷ its 21-day realised vol; total exposure capped at 100% by proportional scaling (see per-mode tables).
- Execution timing: the blog's own convention — buy at the signal close, exit at the next close. The code implements this as signal at close t × next day's return (returns shifted by one day, NOT a weights shift). There is no B-weights series and no runner-applied lag in this SELF_LOADING implementation; see Panel contract.

## Panel contract (AGENT_PROCEDURES §4.4)

This strategy is SELF_LOADING and has no `prepare_panel` contract with the runner: it loads its own panel and ignores the runner panel. The panel it requires is the FULL untrimmed daily panel from 2005-01-01 (all six tickers, Yahoo adjusted closes, `data/taa_prices.csv` via `ensure_cache`), with all-NaN (weekend/holiday) rows dropped and rolling statistics computed per ticker on valid closes only. Ordering is compute-then-trim: signals, the 200-day SMA, and the 21-day vol are computed on the full panel, and only the resulting return series is trimmed to start 2006-02-01; the final panel day drops out (it has no next-day return). Trimming the panel to 2006-02-01 BEFORE computing would corrupt the 200-day SMA warmup (and the 21-day vol) and shift the track record — the full panel is therefore required, not optional. A ticker with a missing close produces no signal that day (no forward-fill).

## Validation (2026-10-24, Feb 2006–Oct 2026)

| Mode | Ours CAGR / Sharpe / MaxDD | Invested | Blog (Feb 2006–Dec 2025) |
|---|---|---|---|
| dyn_ew_2d | 9.07% / 0.909 / −24.26% | 45.2% | 8.96% / 0.95 / −25.11%, invested <50% |
| dyn_ew_3d | 5.66% / 0.784 / −15.92% | 21.9% | MaxDD −13.69%, invested 21% |
| voltarget_2d | 6.52% / 0.925 / −17.42% | 45.2% | 6.80% / 0.98 / −17.12% |
| voltarget_3d | 4.33% / 0.867 / −10.08% | 21.9% | — |
| ew_bh | 6.31% / 0.608 / −33.41% | 100% | MaxDD −33.28% |

Win rates: 2-day 56.2% (3,659 ETF-day trades), 3-day 58.3% (1,466). Blog trade counts (2,152 → 1,030) are portfolio-day counts, not ETF-day counts — same 2:1 ratio. Verdict VERIFIED on the numbers.

## Promotion smoke (2026-10-31, root file, data through 2026-10-30, `SKIP_PLOTS=1`)

Standalone run of `strategy_aipullback.py` after promotion (no logic change from the sandbox file; only root anchoring, `DATA_SOURCES`, and `ensure_cache` plumbing). Small drift vs the Oct 24 table is data vintage (panel extended Oct 21 → Oct 30), not a code change.

| Mode | Smoke CAGR / Sharpe / MaxDD | Invested | Trades / Win |
|---|---|---|---|
| dyn_ew_2d | 9.13% / 0.915 / −24.26% | 45.2% | 3,662 / 56.3% |
| dyn_ew_3d | 5.66% / 0.785 / −15.92% | 21.9% | 1,467 / 58.4% |
| voltarget_2d | 6.58% / 0.933 / −17.42% | 45.2% | 3,662 / 56.3% |
| voltarget_3d | 4.33% / 0.868 / −10.08% | 21.9% | 1,467 / 58.4% |
| ew_bh | 6.21% / 0.600 / −33.41% | 100% | — |

CI test `tests/test_aipullback.py` passes (all 5 modes construct via `from_registry`; headline sane-bounds only). Promotion context: Oct 31, 2026 post-split full-library run (data_as_of 2026-10-30, `data/final_summary_report.csv`, 1683 ran / 0 omitted / 25 quarantined) — this strategy was sandbox-only during that run and has no row in that CSV; the smoke numbers above are its standalone record at promotion.

## Selection-bias flag (do not remove)

The study was produced with ChatGPT/Claude and the "best" specification was chosen by a 600-backtest parameter sweep, selecting on the minimum Sharpe across the six ETFs. The 2-day headline is a best-of-sweep number; the close reproduction above validates the arithmetic, not the parameter choice. The 3-day recommended spec is the more conservative read.

## Page inconsistency (flagged, both built)

The page says "3 day row of negative returns" in the rule text but "2 Down Days" in Table 1/Figure 1's caption; the sweep's best is 2-day and the recommended spec is 3-day. Both are built as separate modes.
