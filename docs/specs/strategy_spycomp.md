# Implementation Spec — SPY-COMP / Bond-COMP (Paul Novell)

**File:** `strategy_spycomp.py` (class `SpyComp`)
**Source:** Paul Novell, "The top 6 indicators on the state of the economy"
(Investing for a Living, 2017) and "Building an investing system with the
top economic indicators"; AllocateSmartly replications "Paul Novell's
Flagship Strategy SPY-COMP" and "Paul Novell's Bond-COMP Tactical Bond
Strategy".
**Replication status:** labeled reconstruction — Novell's six indicators are
public but their construction is undisclosed; the leverage piece
(≈ KCFSI > 0) is OUR approximation (do NOT attribute to Novell).
**Spec scope:** both modes `spycomp_standard` and `bondcomp_standard`, which
share identical indicator logic and differ only in their risk-on/risk-off
baskets.

## 1. Modes

| Mode | Risk-on basket (equal-weight) | Risk-off basket (equal-weight) |
|---|---|---|
| `spycomp_standard` | 100% SPY | 100% IEF |
| `bondcomp_standard` | eq-wt HYG / LQD / BNDX / EMB | eq-wt IEF / TLT / GLD / BIL |

Both modes share `_TICKERS = {"trend": "SPY"}` (trend benchmark for the 200-day
SMA check), identical indicator triggers (§3), and the same decision tree
(§4). Per-mode parameters are exactly the `risk_on` / `risk_off` ticker lists
in `SPYCOMP_MODE_REGISTRY`.

## 2. Universe (exact tickers and roles)

| Role (per-algorithm) | Ticker |
|---|---|
| `trend` | SPY (200-day SMA trend benchmark; also in investable for spycomp) |

Mode baskets (literal tickers, not role-mapped — they live as `risk_on` /
`risk_off` lists in the registry):

- `spycomp_standard`: investable = {SPY, IEF}
- `bondcomp_standard`: investable = {HYG, LQD, BNDX, EMB, IEF, TLT, GLD, BIL}

All listed assets (plus the trend ticker) must exist in the price panel;
`compute_valid_start_date` raises `ValueError` on any missing asset.
`DATA_SOURCES["yahoo"] = ["BIL","BNDX","EMB","GLD","HYG","IEF","LQD","SPY","TLT"]`.

## 3. Indicator inputs (FRED, monthly, 1-month reporting lag)

`INDICATOR_SERIES = ["UNRATE", "GS10", "TB3MS", "KCFSI", "PERMIT", "IPDCONGD",
"RRSFS"]` — loaded via `data_loader.load_fred_with_fallback` in
`from_registry`; if any is unavailable, `from_registry` raises `ValueError`.
`DATA_SOURCES["fred"] = ["GS10","IPDCONGD","KCFSI","PERMIT","RRSFS","TB3MS","UNRATE"]`.

The monthly indicator frame (`_indicator_frame`): each series is resampled to
month-end-last, forward-filled, then **shifted 1 month** (1-month reporting
lag on every indicator). NOTE: this is latest-vintage FRED data, NOT
real-time vintages (flagged in the docstring).

**Triggers (`_compute_triggers`)**, evaluated per month-end; ANY ONE trigger
fires the composite (`comp = trig.any(axis=1)`):

| # | Indicator | Trigger condition (on lagged monthly frame) |
|---|---|---|
| 1 | Unemployment | UNRATE > 12-month SMA of UNRATE |
| 2 | Yield curve | (GS10 − TB3MS) < 0, **shifted 6 months forward** — evaluated as `spread[T−7m] < 0` at month-end T (the docstring's A3: 6-month forward shift on top of the 1-month reporting lag; code: `(spread < 0).shift(6)`) |
| 3 | Leverage / financial stress | KCFSI > 0 — OUR approximation (A1; Novell's construction undisclosed) |
| 4 | Housing permits | YoY % change of the 3-month SMA of PERMIT < −10% |
| 5 | Industrial production (durable consumer goods) | YoY % change of IPDCONGD < 0% (A2) |
| 6 | Real retail sales | YoY % change of RRSFS < 0% (A2) |

`rolling(12).mean()`, `shift(12)` etc. operate on the lagged monthly frame.
The first `len(trig) < 14` months of trigger history raise `ValueError`
(insufficient indicator history) in `compute_valid_start_date`.

## 4. Decision tree (per month-end T)

```
triggered = ANY of the six indicators fired at T (on lagged data)
trend_up  = SPY close(T) > 200-day SMA of SPY daily closes at T
if (not triggered) or trend_up:  risk-on basket, equal-weighted
else:                            risk-off basket, equal-weighted
```

- "No indicator signals recession → 100% risk-on regardless of price. Any one
  indicator signals → defer to trend (SPY vs 200-day SMA)."
- Equal weights: `1.0 / n_on` and `1.0 / n_off` on the mode's baskets.
- Rows where the trigger history or the 200-day SMA is unavailable at T emit
  NaN (skipped, no position) — the monthly frame is built with NaN rows and
  only valid rows receive weights.
- Weight-sum invariant: non-NaN monthly rows must sum to 1.0 (1e-6), else
  `RuntimeError`; same for the daily frame.

## 5. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at the close on the last trading day of
  each calendar month.
- **Execution:** Convention A — weights at month-end close T are the decision
  at T; the runner's `B.shift(1)` applies the one-day execution lag (next
  trading day). Targets are held constant intra-month (forward-filled).
- **FLAG — month-end label mismatch (code follows):** `_compute_monthly_weights`
  groups SPY by `to_period("M").tail(1)` (actual last trading day), but the
  trigger history is looked up by `mkey = ts + MonthEnd(0)` — calendar
  month-end. On weekends/holidays the trigger is read for the calendar
  month-end rather than the last trading day. The price side and the trigger
  side therefore can reference slightly different "T" values. This is the
  code's actual behavior; a builder reimplementing from this spec should
  replicate it: trend on last trading day, trigger on calendar month-end.

## 6. Warmup and panel contract

- `min_history_months = 14` (class-level).
- `compute_valid_start_date` requires: ≥210 valid daily SPY observations
  (first 200-day SMA), ≥14 months of trigger history (`trig.index[13]`), and
  all investable assets having data; returns the max of the three start
  dates.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`; it
  uses the runner's default panel (pre-trimmed to the common valid period via
  `strip_until_all_tickers_valid`). The indicator frame is built from FRED
  series independently of the price panel, and the 200-day SMA only needs the
  trimmed panel to start ≥210 days before the first live month-end — satisfied
  by construction. Pre-trim is benign here.

## 7. Reference results (for validation, not for fitting)

From the docstring (measured with next-trading-day execution):

- `spycomp_standard`: **11.27% CAGR / 0.84 Sharpe / −29.84% MaxDD**
  (2003 → 2026) vs SPY buy-and-hold 11.31% / 0.61 / −55.19% — matched return
  at ~half the drawdown.
- `bondcomp_standard`: **2.97% CAGR / 0.53 Sharpe / −21.94% MaxDD**
  (2014 → 2026).

## 8. Known deviations / assumptions (labeled A1–A6 in docstring)

1. **A1:** "Leverage in the economy" approximated by KCFSI > 0. Do not
   attribute to Novell.
2. **A2:** IP (durable consumer goods) and real retail sales triggers = YoY
   % change < 0% (Novell only confirms the −10% permits threshold explicitly;
   0% is the docstring's natural reading of "not near a recession trigger").
3. **A3:** Yield-curve trigger = inversion shifted 6 months forward; with the
   1-month reporting lag the code evaluates `spread[T−7m] < 0`. (See §5 flag:
   month-end labels differ between the price and trigger sides.)
4. **A4:** Bond-COMP risk-off basket = equal-weight IEF/TLT/GLD/BIL (AS lists
   the four assets without weights; equal weight is our choice).
5. **A5:** Bond-COMP trend confirmation uses SPY vs 200-day SMA ("same rules
   as SPY-COMP").
6. **A6:** PERMIT = new private housing units authorized (not HOUST starts).
7. Novell's original simulations held cash (0%) when defensive; AS uses IEF /
   treasuries-gold-cash — this implementation follows AS.
8. FRED data is revised (latest vintage), not real-time vintages.

## 9. Pseudocode

```
INPUT: daily adjusted closes (mode baskets + SPY); FRED monthly series
F = each FRED series -> month-end-last, ffill, shift(1)   # 1-month lag
trig.unrate     = UNRATE > rolling12mean(UNRATE)
trig.yieldcurve = ((GS10 - TB3MS) < 0).shift(6)            # fwd 6m, on lagged frame
trig.leverage   = KCFSI > 0
trig.permits    = (SMA3(PERMIT)/SMA3(PERMIT).shift(12) - 1) < -0.10
trig.ip         = (IPDCONGD/IPDCONGD.shift(12) - 1) < 0
trig.retailsales= (RRSFS/RRSFS.shift(12) - 1) < 0
fired(T) = any trigger true at month-end T
for each month-end T:
    trend_up = SPY(T) > SMA200(SPY daily, T)
    if (not fired(T)) or trend_up:  w = equal-weight risk-on basket
    else:                           w = equal-weight risk-off basket
    emit w for T
# daily: forward-fill monthly weights; month-end T weights held from T+1
```
