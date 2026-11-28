# Implementation Spec — TQQQ/UPRO Trend SMA (BestFolio 2024)

**File:** `strategy_tqqquptrend.py` (class `TQQQUptrend`)
**Registry constant:** `TQQQUPTREND_MODE_REGISTRY` (single mode; not named
`MODE_REGISTRY` — discovered via the runner's `registry_for_class`).
**Source:** BestFolio (2024), "TQQQ/UPRO Trend SMA" card
(https://bestfolio.app/strategies/tqqq-trend); scoreboard row "TQQQ Trend Proxy".
**Replication status:** labeled reconstruction.
**Spec scope:** the single `tqqquptrend_standard` mode. Monthly 3-regime rotation:
defense basket vs QQQ-wins basket vs SPY-wins basket.

## 1. Modes

| Mode | Gate | Regimes |
|---|---|---|
| `tqqquptrend_standard` | SPY vs 200-day SMA, then QQQ vs SPY 60-trading-day relative performance | DEFENSE / QWIN / SWIN (allocations below) |

## 2. Tickers and roles

| Role group | Role → ticker |
|---|---|
| Signals | trend_signal=SPY, rs_signal_a=QQQ, rs_signal_b=SPY |
| Defense basket | defense_cta=CTA 15%, defense_kmlm=KMLM 15%, defense_ugl=UGL 10%, defense_iei=IEI 20%, defense_usmv=USMV 20%, defense_zroz=ZROZ 20% |
| QQQ-wins (QWIN) | qwin_tqqq=TQQQ 25%, qwin_upro=UPRO 10%, qwin_cta=CTA 32.5%, qwin_kmlm=KMLM 32.5% |
| SPY-wins (SWIN) | swin_ctap=CTAP 50%, swin_mate=MATE 50% |

`investable` = sorted union of the three baskets (CTA, CTAP, IEI, KMLM, MATE, TQQQ,
UGL, UPRO, USMV, ZROZ); `required` = investable + {SPY, QQQ}.
`DATA_SOURCES["yahoo"] = ["CTA","CTAP","IEI","KMLM","MATE","QQQ","SPY","TQQQ","UGL","UPRO","USMV","ZROZ"]`.

## 3. Signal computation (month-end m, held through m+1)

1. `monthly` = last trading day of each month (via `trading_calendar.month_end(...,
   "last")` on the full daily panel; the trailing partial month is dropped — its
   "month-end" label would lie in the future).
2. `sma200` = month-end value of the trailing **200-day SMA of daily SPY closes**
   (`spy.rolling(200).mean()` then month-end "last") — PIT at the signal date.
3. `ret_a` / `ret_b` = month-end value of the trailing **60-trading-day total
   return** (`pct_change(60)`) of QQQ / SPY — "60-day relative performance" is
   ASSUMED to mean 60-trading-day total return (documented; ties → QQQ).
4. Per month-end `dt` (skip if `sma200` or `ret_a` NaN):
   - `SPY(dt) < SMA200(dt)` → **DEFENSE**
   - else if `ret_a(dt) ≥ ret_b(dt)` → **QWIN**
   - else → **SWIN**

## 4. Execution timing

`run_daily_direct`: monthly weights reindexed onto the daily index with
forward-fill from the first date **all holdings exist** (`px[investable].dropna()`
— MATE launched 2025-12-17, so the honest all-real-data window starts Dec 2025).
**Convention A:** `B_d[t]` = decision at t; the runner's `B.shift(1)` applies the
one-day execution lag. **Crucially, `run()` does NOT strip to all-valid** —
signals are deliberately computed on the FULL panel (the 200-day gate needs long
SPY/QQQ warmup), while positions start only once every holding exists.

## 5. Warmup, validity, panel contract

- `min_history_days = 201`. Effective: 200d SMA + 60d returns for the gate.
- Real-data start bound by MATE inception (2025-12-17) — ~10 months of real data;
  the docstring reports this as-is rather than proxying.
- **Panel contract:** no `prepare_panel` override → runner default panel, but
  this strategy **relies on receiving the full untrimmed panel** and does its own
  holdings-based start inside `run_daily_direct`. Pre-trimming to a common valid
  window would destroy the signal warmup (same lesson as PAA's panel contract).

## 6. Rebalance schedule

Monthly: signal on the last trading day of the month; the chosen basket is held
through the following month (no lookahead).

## 7. Reference results (for validation, not for fitting)

- **Ours: 20.55% CAGR / 1.05 Sharpe / −11.42% MaxDD** (2025-12-17 → 2026-10-12;
  re-run 2026-10-12, `main()` uses the runner's t+1 formula). Real-data window
  only — the strategy cannot be meaningfully validated on real data yet.
- Scoreboard: Sep2026 ours 3.34% vs 5.10%; YTD2026 ours 12.92% vs 8.30% (partial).
- Strategy-specific: `data/bestfolio_october_replication_long.csv`,
  `data/letf_validation.csv`. Paper map: `data/paper_algorithm_map.csv`.

## 8. Known deviations / ambiguity flags

1. **Superseded figures:** "WHEN IT WORKS" quotes 20.41%/1.0441 (→ 2026-10-09) —
   superseded by the 2026-10-12 re-run in §7.
2. **"60-day relative performance"** = 60-trading-day total return is an assumption
   (flagged in the docstring); ties → QQQ is our choice.
3. **~10-month real-data window** — any quoted figures are provisional; do not
   present as a validated long-run replication.

## 9. Pseudocode

```
INPUT: full daily panel P (NOT pre-trimmed)
M = month-end closes (last trading day; drop trailing partial month)
for each month-end m in M:
    if SMA200(SPY, m) is NaN or ret60 NaN: skip
    if SPY(m) < SMA200(m): w = DEFENSE
    elif ret60(QQQ,m) >= ret60(SPY,m): w = QWIN
    else: w = SWIN
start = first date all basket holdings exist (MATE: 2025-12-17)
B_d = monthly weights ffilled onto trading days >= start
# runner: returns = (B.shift(1) * (X-1)).sum(axis=1)
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring sections per the file's maintenance note.
