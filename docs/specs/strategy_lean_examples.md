# Implementation Spec — LEAN Example Strategies (ETF Global Rotation + CAPM Alpha)

**File:** `strategy_lean_examples.py` (class `LeanExamples`)
**Source:**
- ETF Global Rotation: QuantConnect LEAN
  `Algorithm.Python/ETFGlobalRotationAlgorithm.py` (Apache 2.0) — monthly
  rotation among 5 growth ETFs + 2 safety ETFs; score = (100 × 1-month return
  + 75 × 3-month return) / 175; each month hold 100% of the best ETF if its
  score > 0, else cash.
- CAPM Alpha Ranking: QuantConnect LEAN
  `Algorithm.Python/CapmAlphaRankingFrameworkAlgorithm.py` (Apache 2.0) —
  monthly top-N Dow 30 by 21-day CAPM alpha (regression intercept vs SPY),
  equal weight, 1% per-security stop in the original.
**Replication status:** LABELED RECONSTRUCTION for both (see §12 for
documented deviations).
**Spec scope:** the four modes in `MODE_PARAMS`/`MODE_REGISTRY`.

## 1. Modes

| Mode | Algo | Universe | Rule |
|---|---|---|---|
| `lean_grot` | grot | 5 growth + 1 safety ETF | Top-1 by (100·r21d + 75·r63d)/175 if score > 0, else cash; monthly |
| `lean_grot_safety` | grot_safety | 5 growth + 1 safety ETF | Best growth ETF if its score > 0; else the safety ETF if its score > 0; else cash; monthly |
| `lean_capm3` | capm | Dow 30 (PIT members at each signal date) | Top-3 by 21-day CAPM alpha vs SPY, equal weight; monthly |
| `lean_capm5` | capm | Dow 30 (PIT members at each signal date) | Top-5 by 21-day CAPM alpha vs SPY, equal weight; monthly |

(`lean_grot_safety` was described in the docstring but not implemented
before Nov 2026; implemented to the documented rule.)

## 2. Universe (exact tickers and roles)

**Ticker-role convention deviation:** registry entries carry
`"tickers": {"universe": "etf"}` (grot) or `{"universe": "dow30"}` (capm) —
a single string-valued key, not a ticker→role mapping. Actual tradables:

- **grot:** growth = `SPY, EFA, VNQ, GLD, USO`; safety = `TLT`.
  (Documented deviation: LEAN original uses MDY/IEV/EEM/ILF/EPP + EDV/SHY,
  none of which are in the library's ETF panel; mapped to available
  equivalents preserving the growth-vs-safety structure.)
- **capm:** PIT Dow members via `members_on("dow30", signal_date)` from
  `data/investable_universe.py`, evaluated at EACH monthly signal date,
  over the 53-name ever-member `dow30_ohlcv` panel. (Before Nov 2026 the
  code intersected a hardcoded list with membership at the single
  panel-start date, freezing a 26-stock universe for 2015-2026; the
  hardcoded list has been removed from the file.)
- **Cash leg (grot):** unallocated weight earns the BIL TOTAL return.
  Cash is an explicit `BIL` column in both B (cash weight) and X (Adj
  Close total-return relatives) — the runner computes returns from B×X
  and never reads the strategy's internal `equity_net` curve, so an
  unallocated weight would earn zero in the reported figures without
  this column (the pre-Nov-2026 defect). BIL's raw Close is flat by
  construction (~0%/yr; distributions are the yield), so the X column
  MUST be Adj Close. BIL is in `turtle_etf_ohlc.parquet` (builder
  `data/pull_turtle_etf_ohlc.py`, added Nov 2026; a newly added ticker
  gets a full-history backfill on top-up). Before BIL's 2007-05-30
  inception the X column is flat 1.0 (cash earns zero); no grot cash
  month falls before inception, so this never binds. If BIL is missing
  entirely the code falls back to zero-yield cash with a loud warning.

## 3. Data inputs and point-in-time timing

- **Self-loaded parquet panels** (`data/turtle_etf_ohlc.parquet` for grot,
  `data/dow30_ohlcv.parquet` for capm; both Open and Close). The strategy's
  `run(S)` **ignores the runner's price panel entirely** — `DATA_SOURCES`
  notes "Loads its own parquet panels; no yahoo price-panel columns are
  consumed."
- **Common-history alignment:** grot does `px.dropna()` — the backtest
  starts at the latest inception among the 6 ETFs. capm uses the full
  ever-member panel with no dropna; return accounting uses
  forward-filled prices (a held name that stops trading freezes at its
  last price until the next rebalance).
- **Signal calendar:** month-ends mapped to the last trading day ≤ the
  calendar month-end (`_month_ends` via `trading_calendar.month_end`).
- **Next-OPEN execution** (Maulin's rule; LEAN examples trade at market on
  the signal bar): the signal at month-end close t−1 is traded at the open
  of day t. The engine compounds `r_open(t) × r_close(t)` where
  `r_open = Open(t)/Close(t−1)` and `r_close = Close(t)/Open(t)`.

## 4. Signal computation

**grot (per month-end):**
1. `r1 = P(t−1)/P(t−1−21d) − 1` (21-trading-day return), `r3 =
   P(t−1)/P(t−1−63d) − 1` (63-trading-day return).
2. `score = (100·r1 + 75·r3) / 175` for each of the 6 ETFs.
3. `best = argmax(score)`; if `score[best] > 0` → 100% in that ETF; else
   100% cash (zero ETF weights; the cash weight is carried as a `BIL`
   column in B, earning the BIL Adj Close total return via the matching
   `BIL` column in X).

**capm (per month-end):**
1. Candidates are the PIT Dow members in force at the signal date
   (`members_on("dow30", signal_date)`). Over the trailing 21 trading
   days, regress each candidate's daily returns on SPY's daily returns
   (total returns; risk-free rate omitted — documented as negligible
   over the short window). `alpha = y.mean() − beta·x.mean()` (the
   intercept); candidates with any non-finite window are not selectable.
2. Top-N among the selectable candidates by alpha, equal weight over
   the selected names. Signals with fewer than 22 days of history keep
   the previous weights (initialized equal-weight over the PIT members
   at the panel start).

**Weight bookkeeping:** `W_held[i]` = weights held during day i, set by the
signal at close i−1. The returned frame is `W_out = W.shift(-1).fillna(0.0)`
so that the runner's `B.shift(1)` reproduces the engine's next-open timing
("Repo Convention A", fixed Oct 2026). `res.equity_net` carries the internal
next-open-compounded curve; `res.execution = "open"`.

## 5. Position sizing

- grot: 100% single ETF or 100% cash — fully concentrated by construction.
- capm: 1/3 or 1/5 equal weight among the selected names.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| grot best-score ties | `np.argmax` — first index wins |
| grot score cutoff | Strict `score > 0`; exactly 0.0 → cash |
| capm alpha ties | Stable sort over candidates — panel column order wins the top-N cutoff |
| capm missing SPY window | Signal block skipped (previous weights held); SPY is loaded once up front |

## 7. Warmup, validity, and start of track record

- grot: common-history start (`dropna`); the 63-day return needs ~3 months
  of history — early month-ends rank on partial windows via `max(0, ...)`
  indexing (no explicit warmup gate).
- capm: 21-day regression needs `i − 1 ≥ 21`; earlier month-ends hold
  the initial equal weight over the PIT members at the panel start.
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — but it never reads the runner's panel (self-loads
  its parquet files), so the default trim is irrelevant to its signals.
  Treat as panel-exempt by construction. The Oct 18 panel-contract change
  cannot alter this strategy's results.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (both algos).
- **Signal → execution:** signal at month-end close, traded at the NEXT
  open (`r_open × r_close` compounding). The returned `B` frame is shifted
  so the runner's single `B.shift(1)` reproduces this timing — no double
  shift.
- **Between signals:** weights held constant (forward-carried `cur_w`).

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example (grot)

Month-end T−1: 21d/63d returns give scores SPY +2.1, EFA +0.8, VNQ −1.2,
GLD +3.4, USO +1.0, TLT −0.5. Best = GLD (+3.4 > 0) → hold 100% GLD from the
next open through the next month-end. If all scores were ≤ 0 → 100% cash
(earns BIL). capm: 21-day alphas rank the Dow 30; top-3 (say JPM, MSFT,
UNH) get 1/3 each.

## 11. Reference results (for validation, not for fitting)

- Strategy-specific: `research/lean_examples_20261012.csv` (Oct 12, 2026
  validation run).
- Paper map: `data/paper_algorithm_map.csv` (search this filename).
- Full library run: `data/final_summary_report.csv`.

The file docstring is explicit that LEAN ships no published CAGR/Sharpe —
validation is honest/observational. Because the strategy self-loads its
panels, the Oct 12 figures are not affected by the Oct 18 panel-contract
change; still, re-run before quoting.

### 11a. Reconciliation — `lean_grot_safety` 9.37% (trial) vs 9.52% (full run)

- Trial figure: 9.37%/0.36/−57.39% — PR #168 (Nov 17, 2026) runner trial
  (FILE_FILTER, offline). The trial figures are exactly the figures of a
  `turtle_etf_ohlc.parquet` panel ending **2026-11-10** (see reproduction
  below).
- Full-run figure: 9.52%/0.37/−57.39% — attempts 32/33
  (`data/final_summary_report.csv`: CAGR 0.09522968, window 2006-04-10 →
  2026-11-13, MaxDD −57.39%). The run panel ended **2026-11-13**.
- Cause: **end-date difference, not code/config/fees/pandas.** The three
  extra sessions (Nov 11–13) include Nov 12, when the strategy's November
  holding (USO, picked at the Oct-30 month-end) gained +3.25% while every
  other menu ETF fell (SPY −0.35%, EFA −0.62%, VNQ −0.60%, GLD −2.82%,
  TLT −1.48%); final equity 6.3252 → 6.5099 (+2.9%), which is the whole
  +0.15pp CAGR gap (9.37% → 9.52%). MaxDD is exact in both because the
  drawdown episode is historical, untouched by the tail. The sibling
  `lean_grot` shows the same +0.15pp (8.56% trial → 8.71% run; reproduction
  gives 8.57% for the trial panel — 8.5654%, a 0.01pp reporting-rounding
  difference on the boundary), while `lean_capm3`/`lean_capm5` reproduce
  exactly (9.17%/9.03%) because their window ends 2026-10-09 and the Dow
  panel is identical across pulls.
- Excluded by direct reproduction (Nov 19–20, 2026, worktree trials on
  origin/main): pandas 2.2.3 vs 3.0.6 give identical figures on the same
  panel; the code is the single PR #168 commit (6662a49b), unchanged since;
  same mode/registry, gross of costs in both; the Nov-10 close revisions
  between pulls do not move CAGR — a trial on the snapshot panel with the
  Nov-10 row replaced by the pre-revision values reproduces the run CAGR
  bit-for-bit (0.09522968; Vol/Sharpe move only in the 5th decimal), because
  a mid-series close cancels in the open×close compounding once later
  closes exist; rounding cannot explain 0.15pp.
- Reproduction: truncating the frozen Nov-13 snapshot panel
  (`data/archives/frozen_snapshot_20261113.tar.gz`,
  `turtle_etf_ohlc.parquet`) to 2026-11-10 reproduces the trial figures in
  the runner (`lean_grot_safety` 9.37%, MaxDD −57.39%); the full snapshot
  panel reproduces the run figures bit-for-bit (CAGR 0.09522968). The
  golden's `lean_grot` 8.60% (PR #174) is a third convention, not a third
  data point: the test annualizes with 252/n and Sharpe = mean/std·√252,
  vs the runner's canonical calendar-year CAGR and Sharpe = CAGR/Vol —
  8.60% vs the runner's 8.58% on the same panel.
- Residual provenance note: why the C2 trial's panel copy ended Nov 10 is
  not established from surviving artifacts (the C2 worktree is deleted);
  the live checkout's own `turtle_etf_ohlc.parquet` still ends Nov 10
  (mtime Nov 10 16:59), while the Nov-13 panel survives only in the run
  trees and the frozen snapshot. The numbers themselves are fully
  reconciled; no code change follows from this item.

### 11b. Reconciliation — Nov 2026 cash-leg fix (zero-yield cash → BIL)

- Pre-fix figures were computed with a ZERO-YIELD cash leg, for two
  stacked reasons: (i) BIL was absent from `turtle_etf_ohlc.parquet`,
  so the code fell back to `cash_ret = 1.0`; (ii) the runner computes
  returns from B×X and never reads the strategy's internal
  `equity_net` curve, so an unallocated weight earns zero in the
  reported figures unless cash is an explicit B/X column. A panel-only
  fix changes nothing in the reported figures — verified: runner
  trials on the same Nov-10 panel gave figures bit-identical to the
  pre-fix run until the BIL B/X column was added.
- Fix (Nov 2026): BIL added to the panel builder (`TICKERS` in
  `data/pull_turtle_etf_ohlc.py`, with full-history backfill for newly
  added tickers on top-up; panel verified: BIL Adj Close 2007-05-30 →
  2026-11-19, CAGR 1.41% since inception, cross-checked against the
  independent `bil_cache.csv` to 0.34% max relative deviation) and cash
  carried as an explicit `BIL` column in B and X using Adj Close total
  return (raw BIL Close CAGR since inception is −0.002%/yr — flat by
  construction, so raw Close must never be used for the cash leg).
- Like-for-like runner trials (FILE_FILTER, 12 runs, 0 omitted) on the
  Nov-10 panel, before → after: `lean_grot` 8.5822% → 8.6280% (Sharpe
  0.3427 → 0.3446), `lean_grot_safety` 9.3909% → 9.4370% (Sharpe 0.3610
  → 0.3627), MaxDD unchanged (−39.84% / −57.39%); `lean_capm3` /
  `lean_capm5` bit-identical (9.1700% / 9.0295% — always fully
  invested, 0 BIL-weight days). Flat-BIL counterfactual (same code,
  BIL Adj Close held constant) reproduces the pre-fix figures exactly
  (8.5822% / 9.3909%), proving the code path. Cash exposure: 145 of
  5180 days (2.80%) fully in cash, in 7 months (2008-11, 2018-03,
  2020-11, 2022-07, 2022-09, 2022-10, 2023-03 — identical for both grot
  modes by construction); 0 cash days before BIL inception, so the
  pre-inception zero-yield limitation never binds. Realized BIL yield
  over the cash days: 1.52%/yr annualized (gross 1.0087); final wealth
  +0.87% for both modes.
- Current-vintage check (Nov-19 panel, same fixed code, 0 omitted):
  `lean_grot` 8.4738%, `lean_grot_safety` 9.2808% — lower than the
  Nov-10 figures because the Nov 11–19 sessions were down for the
  holdings, not because of the fix (+0.046pp vs the zero-yield cash
  figures on the same Nov-19 panel: 8.4282% / 9.2347%).
- Attempt 33 recorded the pre-fix figures (grot 8.71%, grot_safety
  9.52% on the Nov-13 panel); the corrected figures land on the next
  full-library run. Golden `tests/fixtures/expected/lean_examples.json`
  regenerated Nov 20, 2026 per AGENT_PROCEDURES §4.3 (legitimate logic
  change; test-metric CAGR 8.5954% → 8.4855% on the Nov-19 panel —
  the test metric annualizes 252/n, the runner calendar-year, so the
  two CAGRs differ by convention, not by data).

## 12. Known deviations from the source

1. **ETF universe mapping** — original MDY/IEV/EEM/ILF/EPP + EDV/SHY →
   SPY/EFA/VNQ/GLD/USO + TLT (documented in code).
2. **Next-open execution** per Maulin's rule; LEAN examples trade at market
   on the signal bar.
3. **Dow 30 universe** = PIT members at each monthly signal date
   (`members_on("dow30", signal_date)`), not a hardcoded list. (The
   Nov 2026 fix replaced a panel-start-frozen intersection that had
   silently kept a static 26-stock universe.)
4. **CAPM regression omits the risk-free rate** (short window).
5. **The 1% per-security stop is omitted** (a risk overlay, not the
   selection signal).
6. **Cash fallback** = BIL-earning cash leg in design, not the original's SHY safety
   rotation. FIXED Nov 2026 (Maulin's direction: a cash leg earning zero is a
   defect): BIL was added to the `turtle_etf_ohlc.parquet` basket
   (`data/pull_turtle_etf_ohlc.py`, with full-history backfill for newly added
   tickers), and cash is now an explicit `BIL` column in B and X using Adj
   Close total return. The defect had TWO layers: (i) BIL absent from the
   panel, so the code fell back to `cash_ret = 1.0`; (ii) even the internal
   `equity_net` curve was invisible to the runner, which computes returns
   from B×X — an unallocated weight earns zero there unless cash is a B/X
   column. A panel-only fix would have changed nothing in the reported
   figures (verified: identical figures before/after the panel fix until the
   B/X column was added). Raw BIL Close must never be used for the cash leg
   (flat, ~0%/yr since inception; verified Nov 2026). Pre-fix figures are
   recorded as a known discrepancy in §11b. (`lean_grot_safety` was
   implemented Nov 2026, PR #168; the earlier "mode does not exist in the
   registry" flag is closed.)

## 13. Pseudocode

```
INPUT: (self-loaded) parquet Open/Close panels; mode
if grot: tickers = [SPY, EFA, VNQ, GLD, USO, TLT]; px = closes.dropna() (common history)
else:    tickers = PIT dow30 members ∩ parquet columns
M = month-ends mapped to last trading day ≤ month-end
cur_w = 1/n (equal); W_held = zeros
for each day i ≥ 1:
    if day i-1 ∈ M:
        grot: score = (100·r21d + 75·r63d)/175; cur_w = 100% argmax if score>0 else zeros
        capm: alpha_j = 21d regression intercept vs SPY; cur_w = 1/N on top-N alphas (if i-1 ≥ 21)
    W_held[i] = cur_w
cash_w = 1 - sum(W_held[i]) carried as a BIL column in B; X carries BIL Adj Close
    total-return relatives; portfolio compounds Open(t)/Close(t-1) × Close(t)/Open(t)
    plus cash_w × BIL gross return (runner B×X accounting)
W_out = W_held shifted -1 (Convention A); res.execution = "open"
```
