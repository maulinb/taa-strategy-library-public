# Implementation Spec — Insider Sentiment (Lakonishok & Lee 2001, aggregate buy-ratio market timing)

**File:** `strategy_insider.py` (class `InsiderSentiment`)
**Source:** Lakonishok & Lee (2001), "Are Insiders' Trades Informative?",
Journal of Finance; doi: 10.1111/0022-1082.00326. Opportunistic mode per
Cohen, Malloy & Pomorski (2012, JF).
**Replication status:** verified replication (market-timing construction is
our spec — L&L studied stock selection, not market timing; flagged A6).
**Spec scope:** the `InsiderSentiment` class and its 3 registry modes.
`load_insider_signal` / `load_opportunistic_signal` build the monthly
quintile series; `main` is validation-only.

## 1. Modes

| Mode | Rule (equity % by quintile) |
|---|---|
| `insider_contrarian` | Q5 → 100% SPY; Q1 → 100% BIL; Q2–Q4 → 60% SPY / 40% BIL |
| `insider_tilt` | graduated: 40% + 8% × quintile (Q1=48%, Q2=56%, Q3=64%, Q4=72%, Q5=80%), rest BIL |
| `insider_opportunistic` | same quintile ladder as contrarian, but on the Cohen/Malloy/Pomorski filtered signal (routine traders discarded; cluster events 3+ buyers/30d counted 2x) |
| `insider_opportunistic_ext` | Same quintile ladder and filtered signal as `insider_opportunistic`; cash leg is the DTB3-accrued TBILL series (§13) |

Ticker roles per mode (identical for all 3, from `INSIDER_MODE_REGISTRY`):
`{"equity": "SPY", "cash": "BIL"}` — `self.funds = [equity, cash]`
(positional `[funds[0], funds[1]]` replaced by named roles).

## 2. Universe (exact tickers and roles)

- `"equity"`: `SPY`; `"cash"`: `BIL`. Only these two are ever held.
- The signal universe is the S&P 500 constituents (insider transactions),
  aggregated to one market-wide series — constituents are never traded.

## 3. Data inputs and point-in-time timing

- **Prices:** daily SPY/BIL closes (Yahoo in `main`; runner panel in library
  runs).
- **Insider signal** (`load_insider_signal`):
  1. `data/insider_stats_cache.csv` (FMP per-constituent quarterly stats, via
     `ensure_cache`; module-level `_safe_ensure_cache` never raises at import
     — if `FMP_API_KEY` is missing the loader raises a clear error **at run
     time** so the runner skips the strategy).
  2. Data-quality filters: years ∈ [2000, current year], quarters 1–4,
     quarters with zero total transactions dropped.
  3. **Equal-weighted** mean of each constituent's `acquiredDisposedRatio` per
     quarter (A1; dollar-weighting was tested and rejected — mega-cap
     dominated).
  4. Quarter-end month mapped to month-end (Q1→Mar … Q4→Dec), then **1-month
     lag** after quarter-end: `sig_date = quarter_end + MonthEnd(1)` (A3).
  5. **Expanding-window quintile vs trailing 20 quarters** (`Q_HISTORY = 20`,
     no lookahead): `q = ceil(percentile_rank(cur within window) × 5)`,
     clamped to 1..5. First 20 quarters emit nothing.
- **Opportunistic signal** (`load_opportunistic_signal`):
  `data/insider_opportunistic.csv` (from `data/build_opportunistic.py`);
  `score = opp_buy_count + cluster_symbols`; same 1-month lag and same
  trailing-20Q quintile construction. Raises `FileNotFoundError`-equivalent
  until the cache is built.

## 4. Signal computation (per month-end)

The monthly quintile series is reindexed to the price month-ends and
forward-filled (`q.reindex(month_ends).ffill()`); pre-signal months get NaN.

- contrarian / opportunistic: equity% = 1.00 if Q5, 0.00 if Q1, 0.60
  otherwise (NaN → parked 100% in cash).
- tilt: equity% = 0.40 + 0.08 × Q (NaN → parked 100% in cash).

## 5. Portfolio construction

- `B[SPY] = equity%`, `B[BIL] = 1 − equity%`; pre-signal rows are 100% BIL
  (never emit equity exposure before the signal history exists).
- In `run_daily_direct`, the first daily rows (before the ffill lands) sum
  to 0 and are re-parked in cash.
- **Costs:** none modeled.

## 6. Comparison-edge summary (normative)

| Decision | Rule (as coded) |
|---|---|
| Quintile mapping | `ceil(percentile × 5)`, clamped 1..5 |
| Signal lag | 1 month after quarter-end (conservative; filings lag ~2 business days) |
| History window | trailing 20 quarters, expanding (no lookahead) |
| Pre-signal | 100% cash, never equity |
| Aggregation | equal-weighted across constituents (A1) |

## 7. Warmup, validity, and start of track record

- `compute_valid_start_date` = max(first all-valid price date,
  first quintile date). **Ambiguity for the reviewer:** it calls
  `load_insider_signal()` regardless of mode — the opportunistic mode's
  valid start uses the standard signal's history, not the opportunistic
  cache's. (In practice the caches cover the same era.)
- `run()` calls `strip_until_all_tickers_valid(S)` first.
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `prepare_panel` and sets neither `PIT_MANAGED_UNIVERSE` nor `SELF_LOADING`,
  so the runner applies the **default contract — trim to the common valid
  period** (`panel.dropna(how="any")`). The quintile history is a quarterly
  series independent of the price panel, so default trim is correct.

## 8. Rebalance schedule and execution timing

- **Monthly** (month-end signals, applied the following month; the class
  stores decision-month weights and the runner shifts for execution — A5).
  Signal changes at most quarterly (plus the 1-month lag); between signals
  the allocation is static.
- No intra-month trading.

## 9. Worked example

Q3 2024 aggregate buy ratio = 0.62; trailing-20Q percentile = 87% →
`ceil(0.87×5) = 5` → Q5. Signal dated 2024-10-31 (Q3 end Sep + 1 month).
- contrarian: 100% SPY from November 2024.
- tilt: 0.40 + 0.08×5 = 80% SPY / 20% BIL.

## 10. Reference results (for validation, not for fitting)

- `insider_contrarian`: **8.09% CAGR / 0.67 Sharpe / −35.97% MaxDD
  (2007-05 → 2026-10)** vs SPY B&H 10.77%/0.55/−55.19% — cuts DD ~19pp,
  costs ~2.7pp CAGR; a defensive diversifier. (Paper-map row.)
- `insider_tilt`: **8.02% / 0.62 / −41.16% (2007-05 → 2026-10)** — similar to
  contrarian, slightly deeper DD. (Paper-map row; the header docstring only
  quotes the contrarian figures.)
- Paper-map rows: `data/paper_algorithm_map.csv` (search `strategy_insider.py`).
- Source data: `data/insider_stats_cache.csv`; opportunistic cache
  `data/insider_opportunistic.csv` (absent until built — mode raises at run
  time until then).

## 11. Known deviations from the source

1. L&L studied stock selection; the market-timing quintile ladder and both
   mode rules are **our spec** (A6).
2. **A1** equal-weighted aggregation (dollar-weight tested, rejected).
3. **A2** quintile cutoffs vs trailing 20Q, expanding window.
4. **A3** 1-month post-quarter-end lag is conservative.
5. **A4** insider selling is polluted by compensation-related sales; the sell
   side is mostly noise. Market-level U-shape observed: both heavy buying AND
   heavy selling beat middle quintiles.

## 12. Pseudocode

```
INPUT: daily SPY/BIL closes; quarterly insider stats cache
agg_q = equal-weighted mean(acquiredDisposedRatio) per quarter   # filtered
for each quarter q (chronological):
    sig_date = quarter_end(q) + 1 month
    if fewer than 20 prior quarters: emit nothing; continue
    quint(sig_date) = ceil(percentile(agg_q within trailing 20Q) * 5), clamp 1..5
for each month-end M (last trading day):
    Q = quint reindexed to M, ffilled
    contrarian: eq = 1.0 if Q==5 else 0.0 if Q==1 else 0.60
    tilt:       eq = 0.40 + 0.08*Q
    if Q is NaN: eq = NaN -> parked 100% cash
    B[M] = {SPY: eq, BIL: 1-eq}
daily: ffill; start at compute_valid_start_date; runner shifts for execution
```

## 13. Low-drawdown `_ext` mode (Nov 25, 2026, batch D1)

Same quintile ladder and the same Cohen/Malloy/Pomorski filtered
signal as `insider_opportunistic`; only the cash leg changes from
BIL to TBILL, the synthetic DTB3-accrued T-bill series (FRED DTB3,
monthly rate accrued at the prior month-end rate, spread
geometrically over the month's trading days — the `strategy_ivy.py`
pattern; DTB3 in `data/fred_cache.csv` covers 1954-01-04→2026-11-06).
TBILL earns 1.52%/yr vs BIL 1.41%/yr over 2007-05-30→2026-11-23
(gross). The runner's panel never contains TBILL; `run_daily_direct`
injects it at the top (covering `_compute_monthly_weights` and
`compute_valid_start_date`, which loads the contrarian signal for the
start date), dispatches on the base mode name
(`self.mode.removesuffix("_ext")`), and `run()` strips on the mode's
own fund set only — the runner may hand extra columns (e.g. BIL,
kept by row-scoped panel prep), and stripping on those would re-bind
the `_ext` to BIL inception.

| Mode | Cash | Full window (total-return leg) | Overlap window 2007-05-30→2026-11-23 |
|---|---|---|---|
| `insider_opportunistic_ext` | TBILL | 7.20% / 0.75 / −21.31% / −16.27%, 2005-05-02→2026-11-23 | 7.50% / −21.31% / −16.27% vs original 7.47% / −21.27% / −16.36% (+0.04pp) |

Figures are CAGR / Sharpe / MaxDD-daily / MaxDD-monthly from the
FILE_FILTER trial grading output (55 ran, 0 omitted). Graded start
2005-05-02 (first ranked quintile, first trading day of May 2005),
two days after the build list's 2005-04-30.
