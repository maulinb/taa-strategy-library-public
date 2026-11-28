# Implementation Spec — SPF Recession Probability (Sun / AllocateSmartly)

**File:** `strategy_spfrecession.py` (class `SPFRecession`)
**Source:** AllocateSmartly, "Navigating Economic Downturns with Survey-Based
Recession Indicators" (reinterpretation of Yulong Sun's SSRN paper
"Navigating Economic Downturns: Insights from Survey-Based Recession
Indicators"); survey data from the Federal Reserve Bank of Philadelphia
Survey of Professional Forecasters (SPF), `prob.xlsx` (mean probability
fields RECESS2..5) and `meanLevel.xlsx` (mean Treasury level forecasts
TBOND3..6 / TBILL3..6).
**Replication status:** verified replication (rules).
**Spec scope:** the single mode `spf_recession` and the `SPFRecession` class.
No `Algo.prepare_panel` override; SPF survey data is self-loaded from a
bundled CSV (no network at run time).

## 1. Modes

| Mode | Description |
|---|---|
| `spf_recession` | Quarterly SPF recession-probability timing: risk-on = 60% SPY / 40% bond leg; risk-off = 100% bond leg |
| `spf_recession_ext` | Same rule; cash leg TBILL (DTB3-accrued) instead of BIL; stress throttle 0.5 inherited from the original |

The registry `SPF_MODE_REGISTRY` holds exactly one entry. There are no
parameter variations.

## 2. Universe (exact tickers and roles)

| Role (per-algorithm) | Ticker |
|---|---|
| `equity` | SPY |
| `bond` | IEF |
| `cash` | BIL |

All three tickers must be present in the input price panel — a `ValueError`
is raised during the valid-start check (`compute_valid_start_date`, called
from `run_daily_direct`) if any is missing (fail loudly, never silently
drop).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted Yahoo
  closes, `auto_adjust=True`). `DATA_SOURCES["yahoo"] = ["BIL", "IEF", "SPY"]`.
- **SPF survey:** bundled at `data/spf_recession_tbond.csv`, covering 1968Q4 →
  2026Q3, columns `YEAR, QUARTER, RECESS2..5, TBOND3..6, TBILL3..6`
  (`DATA_SOURCES["csv"] = ["spf_recession_tbond.csv"]`). Read via
  `SPFRecession._load_spf_frame()`; indexed on `(YEAR, QUARTER)`. The strategy
  reads the bundled file and never the network. SPF is point-in-time survey
  data (not revised).
- **Signal calendar:** quarterly. The survey for quarter Q is assumed released
  in month 2 of quarter Q (`SIGNAL_QUARTER = {2: 1, 5: 2, 8: 3, 11: 4}`).
  Signals update **only at the close on the last trading day of months 2, 5,
  8, 11**; positions are held between updates. Monthly signal frames are the
  actual last trading day of each calendar month (`groupby(period "M").tail(1)`
  on the daily panel — NOT `resample("ME")`).
- **Execution:** signals at month-end T apply to month T+1 (no lookahead).
  Convention A: `B_d[t]` = decision at t; the runner applies the one-day lag
  via `B.shift(1)` (fixed Oct 13, 2026 — was pre-shifted, which the runner
  then shifted a second day).
- **Trailing guard:** the last quarterly signal holds only through the end of
  its 3rd holding month (`valid_end = last_signal_month + MonthEnd(3)`); the
  strategy does not forward-fill past that.

## 4. Signal computation

On a signal month (T in {Feb, May, Aug, Nov}), with survey quarter
Q = SIGNAL_QUARTER[T.month]:

**Risk signal** (`_risk_signal`, True = risk-on):
```
cur  = avg(RECESS2, RECESS3, RECESS4) for (year, Q)
prev = avg(RECESS3, RECESS4, RECESS5) for the PREVIOUS quarter
risk_on = (cur <= prev)
```
This quarter's recession expectations for the next 1–3 quarters vs last
quarter's expectations for those same 3 quarters. If any field is missing
(cur or prev NaN), the signal is `None` and the **previous signal is held**
(A4); no lookahead fill.

**Bond-leg signal** (`_bond_signal`, True = hold IEF, False = hold cash):
```
if (year, Q) >= (1992, 1):  prefix = "TBOND"
elif (year, Q) >= (1981, 3):  prefix = "TBILL"   (1981Q3–1991Q4)
else:  return True            (before Q3 1981: always IEF)
cur  = avg(prefix3, prefix4, prefix5) for (year, Q)
prev = avg(prefix4, prefix5, prefix6) for the PREVIOUS quarter
bond_ief = (cur <= prev)
```
If not computable, the previous bond-leg state is held. The bond-leg state is
seeded `True` (IEF) before the first computable comparison (A5).

Averages (`_qavg`) are strict: if ANY field is NaN, the average is NaN and the
comparison is held.

## 5. Portfolio construction

For every month-end after the first computable signal (risk_on seeded):

| State | Weights |
|---|---|
| risk-on | SPY 0.60, bond-leg ticker 0.40 |
| risk-off | bond-leg ticker 1.00 |

Bond-leg ticker = IEF when the bond signal is True, else BIL.
Non-signal months re-emit the last computed weights (hold). Months before the
first computable signal emit zero weights (no zero-filling through warmup —
weights are never forward-filled from before the first signal; A7: weight
history starts at the first computable signal, end of Feb 1969).

Weight-sum invariant: active daily weights sum to 1.0 within 1e-6, else a
`RuntimeError` is raised.

## 6. Warmup and panel contract

- `min_history_months = 1` (class-level).
- `compute_valid_start_date` scans month-ends for the first month in
  {2,5,8,11} with a computable risk signal; the track record starts at the
  **first day of the following month** (`MonthBegin(1)` — the signal month's
  weights apply from month T+1, matching "signals at month-end T apply to the
  following month").
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`; it
  uses the runner's default panel (pre-trimmed to the common valid period via
  `strip_until_all_tickers_valid`, called in `run()`). The SPF survey CSV is
  loaded independently of the price panel. Because signals are quarterly and
  depend on external survey vintages rather than long price lookbacks, the
  pre-trim is benign here. No warmup history beyond one month-end is needed.

## 7. Reference results (for validation, not for fitting)

Not recorded in the docstring — re-run before quoting. The docstring notes
only that AllocateSmartly charts results 1970 → 05/2025 (strategy chart only;
no tabular CAGR/Sharpe published) and that the implementation is gross while
AllocateSmartly's figures are net of transaction costs (immaterial at
quarterly cadence).

## 8. Known deviations / assumptions (labeled in docstring, A1–A7)

1. **A1:** SPF MEAN responses are used throughout; the article names the
   fields but not mean vs median (mean is the Philly Fed headline series).
2. **A2:** In the 1981Q3–1991Q4 TBILL era, the bond-leg comparison uses
   TBILL3..5 vs lagged TBILL4..6 (same horizon structure as the TBOND rule;
   the article only says "TBILL survey results were used").
3. **A3:** "Cash" = BIL (1–3 month T-bill ETF), the library's standard cash
   proxy.
4. **A4:** Missing quarterly comparisons hold the previous signal.
5. **A5:** The pre-Q3-1981 "always IEF" rule seeds the initial bond-leg state.
6. **A6:** The runner applies target weights to daily returns (continuous
   rebalancing); AllocateSmartly rebalances monthly. Immaterial at quarterly
   signal cadence.
7. **A7:** Weight history starts at the first computable signal (end of Feb
   1969); AllocateSmartly's chart starts 1970.
8. **DRAWDOWN ANATOMY** in the docstring is "needs review — populate from a
   validation run" (as of Oct 2026).

## 9. Pseudocode

```
INPUT: daily adjusted closes for [SPY, IEF, BIL]; SPF frame indexed (YEAR, QUARTER)
M = last trading day of each calendar month in the panel
risk_on = None; bond_ief = True          # bond-leg seeded IEF (A5)
for each month-end T in M (chronological):
    if T.month in {2,5,8,11}:
        Q = SIGNAL_QUARTER[T.month]
        r = _risk_signal(year, Q)          # None if fields missing
        if r is not None: risk_on = r
        b = _bond_signal(year, Q)          # None if fields missing
        if b is not None: bond_ief = b
    if risk_on is None:  emit zero weights; continue
    leg = IEF if bond_ief else BIL
    w = {SPY: 0.6, leg: 0.4} if risk_on else {leg: 1.0}
    emit w for month-end T
# execution: weights at month-end T apply from the first day of month T+1
# trailing: do not forward-fill past the last signal month + 3 months
```

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `spf_recession_ext` | 2002-09-02->2026-11-23 | 6.38% / 0.9367 / -12.79% | +0.05pp | Throttle 0.5 inherited; decomposition reproduces runner curve to 0.0 max|diff|. |
