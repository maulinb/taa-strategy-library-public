# Implementation Spec — SACEMS (CXO Advisory, Steve LeCompte)

**File:** `strategy_sacems.py` (class `SACEMSMomentum`)
**Source:** CXO Advisory, "Simple Asset Class ETF Momentum Strategy
(SACEMS)" — https://cxoadvisory.com/momentum-strategy/ (rules fully
public). Published results (gross, Feb 2007 – Sep 2026): Top 1: CAGR
10.9%, MaxDD −35% | EW Top 2: 12.6%, −21% | EW Top 3: 13.1%, −15%
(Sharpe uses 3m T-bill as risk-free; the library uses its own
convention).
**Replication status:** unmapped — implemented per the source spec with
labeled assumptions A1–A5 (the site's tracked model switched to a
paywalled inverse-VIX variable lookback in Sep 2026; this build uses the
long-standing fixed 4-month baseline, A3).
**Spec scope:** the `SACEMSMomentum` class and its 3 registry modes
(`sacems_top1`, `sacems_top2`, `sacems_top3`; `MODE_REGISTRY` is an alias
of `SACEMS_MODE_REGISTRY`).

## 1. Modes

| Mode | `n_pick` | Rule |
|---|---|---|
| `sacems_top1` | 1 | Hold the single top-ranked asset by 4m total return |
| `sacems_top2` | 2 | Equal-weight the top 2 |
| `sacems_top3` | 3 | Equal-weight the top 3 |

All three share universe, signal, and timing; they differ only in the
number of winners held (equal-weighted: 1/n_pick each).

## 2. Universe (exact tickers and roles)

9 assets, ranked every month-end by 4-month total return. The registry
declares **no ticker-role dict** (the universe is module-level; flagged
in §12). Working-frame assets (`ASSETS`):

| Slot | Construction |
|---|---|
| DBC | Commodities (Yahoo) |
| EM_SLOT | **Synthetic:** EEM through Dec 2007, EMB from Jan 2008, chained (A1) |
| EFA | Developed international equities (Yahoo) |
| GLD | Gold (Yahoo) |
| IWM | US small caps (Yahoo) |
| SPY | US large caps (Yahoo) |
| TLT | Long Treasuries (Yahoo) |
| VNQ | REITs (Yahoo) |
| CASH | **Synthetic:** 3-month T-bill total-return index built from FRED DTB3 (daily rate / 252, chained; A2) |

Real price tickers required from the panel (`required_tickers`):
DBC, EFA, GLD, IWM, SPY, TLT, VNQ, EEM, EMB. Missing any of DBC/EFA/GLD/
IWM/SPY/TLT/VNQ, or EEM/EMB, → `ValueError`.

**EM splice (A1):** daily-return series uses EEM returns before
2008-01-01 and EMB returns from 2008-01-01 onward, cumulated into one
continuous total-return index. (Docstring: "EEM until December 2007, EMB
thereafter" — the code's `EM_SWITCH = "2008-01-01"` cutover is the same
thing on a daily index.)

**Cash index (A2):** DTB3 (%, annualized) from `data/fred_cache.csv`
(self-loaded at runtime); daily return = DTB3/100/252. The index starts
at the first day with a real (non-zero) rate — no fake backfill. CXO
ranks "3-month Treasury bills (Cash)" as the 9th asset.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes of the 9 real tickers from the
  runner's panel (Yahoo). `DATA_SOURCES` declares `"yahoo": [DBC, EEM,
  EFA, EMB, GLD, IWM, SPY, TLT, VNQ]`, `"fred": ["DTB3"]`,
  `"csv": ["fred_cache.csv"]`.
- **FRED DTB3** is self-loaded from `data/fred_cache.csv` inside
  `build_working_frame` (partially self-loading: the CASH leg).
- **Signal calendar:** month-ends via `trading_calendar.month_end(...,
  "last")`, then **re-labeled to the last trading day** of each month
  (values unchanged; signal dates must be trading days). The signal
  value at T is the 4-month total return ending at T.
- **Signal:** 4-month total return per asset (`pxm.pct_change(4)` on the
  month-end frame, LOOKBACK_M = 4 — A3, the pre-Sep-2026 tracked
  baseline). Sep 2012 – Jan 2019 the tracked lookback was 5 months, not
  4 — not implemented.

## 4. Signal computation (per signal date T)

- MOM_a(T) = 4-month total return of working-frame asset a at T
  (dividend-adjusted closes; synthetic legs as in §2).
- A month-end is signal-valid only if **all 9 assets** have a valid 4m
  return (`mom.notna().all(axis=1)`); invalid month-ends emit no weights
  and are dropped from the monthly weight frame ("no pre-history weight
  emission").
- Picks = the `n_pick` assets with the largest MOM_a(T) (`nlargest`;
  deterministic tie-break by pandas order).
- w = 1/n_pick for each pick; 0 otherwise.

No absolute-momentum filter in the baseline (SMA-filter and stop-loss
variants are separate CXO studies, not built here — A5).

## 5. Portfolio construction (per signal date T)

- Equal-weight the top-n winners; monthly, fully rebalanced.
- Weights sum to 1.0 on active rows (hard `RuntimeError` otherwise).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Ranking | Descending 4m total return; ties by pandas `nlargest` order (deterministic) |
| Incomplete momentum | Month-end dropped (no partial signals) |

## 7. Warmup and start of track record

- Declared class-level warmup: `min_history_months = LOOKBACK_M + 1 = 5`.
- Effective start: the first month-end with complete 4m momentum for
  all 9 assets — ~end of Jun 2006, limited by DBC inception (Feb 2006).
  `compute_valid_start_date` returns the first valid signal month-end.
- `run()` does **not** strip the panel; the signal-validity gate is the
  warmup mechanism.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Execution:** `run_daily_direct` returns B with **Convention A** —
  monthly weights ffill'd onto the daily index with **no internal
  shift**; the runner's `_portfolio_returns` applies `B.shift(1)`, so
  weights from signal month-end T apply from T+1 (no lookahead), as the
  docstring states. (No double-shift in this class.)

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period before `run()`). It
**partially self-loads its data**: the CASH leg (FRED DTB3 → synthetic
T-bill total-return index) is read from `data/fred_cache.csv` at signal
time; the EM_SLOT splice is built from the panel's EEM/EMB. The panel
contract applies to the 9 real price tickers; the synthetic legs are
built inside `build_working_frame`.

## 10. Reference results (for validation, not for fitting)

Docstring validation (Oct 2026), **labeled per mode**. Aligned window
Feb 2007 → Sep 2026 (CXO's published window; gross):

| Mode | Ours (CAGR / MaxDD) | CXO published (CAGR / MaxDD) |
|---|---|---|
| `sacems_top1` | 8.78% / −36.8% | 10.9% / −35% |
| `sacems_top2` | 10.84% / −25.8% | 12.6% / −21% |
| `sacems_top3` | 9.23% / −23.0% | 13.1% / −15% |

MaxDDs close; CAGRs trail by 1.8–3.9pp. **Honest gap, explained:**
CXO's table is recomputed for the CURRENT tracked model, which since
Sep 2026 uses an inverse-VIX variable lookback (mapping paywalled).
Diagnostic: 12m-lookback Top 1 in calm-2024 returned +26.7% vs CXO
+20.2% vs our 4m −0.8% — the variable lookback runs LONG in low-VIX
markets (rides winners) and SHORT in high-VIX markets. Our fixed 4m
baseline whipsaws in trending calm years. Additionally Sep 2012–Jan
2019 the tracked lookback was 5 months, not 4. Exact replication of
CXO's table requires the paywalled VIX mapping.

## 11. Known deviations from source / assumptions (all labeled OUR SPEC)

- **A1:** EM splice method for the transition months is not specified by
  CXO; we chain daily returns at 2008-01-01.
- **A2:** Cash = synthetic T-bill index from FRED DTB3 (CXO: "3-month
  Treasury bills (Cash)").
- **A3:** Fixed 4-month lookback (pre-Sep-2026 tracked baseline); the
  current VIX-variable mapping is paywalled and not implemented.
- **A4:** Strategy starts at the first complete-4m month-end (~Jun
  2006); validation also reports the CXO-aligned window from Feb 2007.
- **A5:** No absolute-momentum filter in the baseline.

## 12. Honest ambiguity flags

1. **No per-mode ticker roles:** the registry carries no `"tickers"`
   dict — the universe is a module-level constant and EM_SLOT/CASH are
   synthetic slots, not tickers. This deviates from the library's
   ticker-role convention; documented as-is (follow the code).
2. The strategy will not exactly replicate CXO's published table
   without the paywalled VIX-variable lookback mapping (§10) — the
   fixed-4m baseline is the documented, reproducible spec.

## 13. Pseudocode

```
INPUT: daily price panel P (9 real tickers) + FRED DTB3 series
# build working frame:
for t in [DBC, EFA, GLD, IWM, SPY, TLT, VNQ]: W[t] = P[t] (ffill)
r = EEM daily returns; r[2008-01-01 onward] = EMB daily returns
W[EM_SLOT] = cumprod(1 + r)                      # chained EM index
cash_r = (DTB3/100/252), from first non-zero rate
W[CASH] = cumprod(1 + cash_r)                    # synthetic T-bill TR index
M = last-trading-day labels of each calendar month
pxm = W sampled at M
MOM = pxm.pct_change(4)                          # 4m total return
for each signal date T in M where MOM(T) all non-NaN:
    picks = nlargest(n_pick) of MOM(T)
    w[pick] = 1/n_pick
    emit w for T
# drop invalid month-ends; daily: ffill (no internal shift; runner shifts +1)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
