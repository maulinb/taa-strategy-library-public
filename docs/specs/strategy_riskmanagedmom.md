# Implementation Spec — Risk-Managed Momentum

**File:** `strategy_riskmanagedmom.py` (class `RiskManagedMomentum`)
**Source:** Barroso & Santa-Clara (2015), "Momentum Has Its Moments"
(SSRN abstract=2041429); Nucera (2017), "Risk-Managed Momentum: the Effect
of Leverage Constraints" (SSRN abstract=3008530); Daniel & Moskowitz
(2016), "Momentum Crashes," JFE 122, 221–247
(local: `docs/literature/daniel-moskowitz-2016-momentum-crashes-published.pdf`).
**Replication status:** labeled reconstruction (mechanism) — a long-only,
single-asset (SPY) time-series adaptation of the papers' cross-sectional
WML framework; NOT validated vs the papers' figures.
**Spec scope:** all three modes (`riskmanagedmom_barroso`,
`riskmanagedmom_semivar`, `riskmanagedmom_panic`).

## 1. Modes

| Mode | scaler | Key parameters | Description |
|---|---|---|---|
| `riskmanagedmom_barroso` | `variance` | 12m momentum; 126d realized variance; 12% vol target; clip [0,1] | Barroso & Santa-Clara: SPY 12m excess momentum scaled by trailing 6m realized volatility |
| `riskmanagedmom_semivar` | `positive_semivariance` | 12m momentum; 126d POSITIVE semi-variance; 12% vol target; clip [0,1] | Nucera: scale by past realized positive semi-variance (leverage-constrained refinement) |
| `riskmanagedmom_panic` | `panic_gate` | 12m momentum; panic = 24m SPY total return < 0 AND 126d vol > trailing 5y median | Daniel–Moskowitz: 12m momentum, forced to 100% cash in panic states |

All three share the ticker config; they differ only in the `scaler`.

## 2. Universe (exact tickers and roles)

Per-algorithm roles (shared `_TICKERS` dict; algo reads `config["tickers"]`):

- `equity`: `SPY` — the momentum asset (12m excess over cash).
- `cash`: `BIL` — cash / the vol-scale remainder.

All three modes are always fully invested across SPY + BIL (weights sum to 1).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY and BIL (Yahoo;
  `DATA_SOURCES`: yahoo `["BIL", "SPY"]`).
- **Momentum signal:** sign of the trailing 12-month SPY total-return
  EXCESS over BIL (compounded, not arithmetic — A1): daily excess returns
  compounded within each month, then `(1+r_m)` compounded over the
  trailing 12 months minus 1. Long (signal = 1) if > 0, else 100% cash.
- **Volatility:** trailing 126-trading-day realized variance of daily SPY
  excess returns (mean of squared excess; annualized ×√252). Positive
  semi-variance = mean of squared POSITIVE daily excess returns over the
  same 126d window (zeros on negative days), annualized ×√252.
- **Panic state (Daniel–Moskowitz, Table 5):** `IB = 1` if trailing 24-month
  cumulative SPY total return < 0; panic = IB AND trailing-126d realized
  vol > trailing 5-year median of the trailing-126d vol series. All
  trailing, no lookahead; the monthly 24m indicator is forward-filled to
  the daily grid. (Long-only: the paper's short leg is not taken; the
  crash is dodged by exiting to cash.)

## 4. Signal computation (per month-end signal date T)

```
excess(d) = SPY_ret(d) − BIL_ret(d)                      # daily, BIL reindexed/ffilled to SPY
mom12(T)  = Π_{last 12 months}(1 + monthly compounded excess) − 1
if mom12(T) ≤ 0 or NaN:      w = 100% BIL
elif scaler == panic_gate:
    if panic(T):             w = 100% BIL
    else:                    w = 100% SPY
else:
    vol(T) = sqrt(252 × mean(excess² over trailing 126d))            # barroso
           | sqrt(252 × mean((excess⁺)² over trailing 126d))          # semivar
    if vol invalid/≈0:  no position
    scale = 0.12 / vol(T);  w_SPY = clip(scale, 0, 1);  w_BIL = 1 − w_SPY
```

- 12% vol target (Barroso footnote — A4); position = clip(scale × signal,
  0, 1) — long-only, no leverage (the papers' "No Lev" regime; the "Full
  Lev" upside is not captured).
- **Volatility scaling is by volatility, not variance:** the code takes
  `sqrt(252 × variance)` and divides the 12% target by it — i.e. the
  standard Barroso `w = target/vol` scaling. (The docstring's SOURCE
  section calls this out explicitly to preempt misreading.)

## 5. Portfolio construction

- `barroso`/`semivar`: `w_SPY ∈ [0,1]` from the vol scaler, remainder BIL.
- `panic`: binary 100% SPY (momentum positive, no panic) or 100% BIL
  (momentum negative OR panic).
- Monthly weights forward-filled to daily, held all month, fully
  rebalanced at each month-end close.

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| mom12 == 0.0 | `>` required → 100% BIL (strictly positive to be long) |
| vol ≈ 0 (or NaN) | No position emitted (row stays NaN → 0 after fill) |
| 24m return == 0.0 | `< 0` required → not a bear state |
| 126d vol == 5y median | `>` required → not panic |
| panic indicator NaN | No position emitted |
| Weight-sum violation | `RuntimeError` on monthly and daily weights |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 13`, but the binding constraint is
  `compute_valid_start_date`: 252 + 21 = 273 trading days (~13 months) for
  barroso/semivar; `5·252 + 126 + 21 = 1407` trading days (~5.6 years) for
  panic. **The panic mode's true warmup is ~5.6 years — follow the code.**
- `run_daily_direct` slices the panel to start at the valid start date;
  monthly weights before that are dropped (no zero-fill through warmup).
- **Panel contract:** no `prepare_panel` override — the runner default
  (trim to the common valid period) applies; `run()` additionally strips
  via `strip_until_all_tickers_valid`. Warmup is trim-relative.

## 8. Rebalance schedule and execution timing

- **Frequency:** monthly, at the last trading day of each month.
- **Signal → execution: 2-trading-day effective lag — see §14 note 1.**
  `run_daily_direct` pre-applies `.ffill().shift(1)` to the monthly
  weights (B decided at month-end T takes effect on T+1 *inside the
  returned B*), and the runner then applies its own Convention-A
  `B.shift(1)` on top. The module's `main()` likewise does
  `res.B.shift(1)`, matching the runner path. Net effect under the
  runner: the new month's target starts earning returns on the SECOND
  trading day of the month. The docstring prose ("Month-end signals apply
  to the following month (no lookahead)") describes intent, not the
  double-shift mechanics — a reimplementation must reproduce the code.
- **Daily accounting:** r(d) = Σᵢ wᵢ(d−1)·(Pᵢ(d)/Pᵢ(d−1) − 1).

## 9. Worked example (`barroso`)

At month-end T: 12m SPY excess over BIL = +9% (> 0 → long leg active).
Trailing-126d realized vol of daily excess = 16% ann. → scale =
0.12/0.16 = 0.75 → 75% SPY / 25% BIL, effective per §8 timing, held all
month. If realized vol were 10% → scale = 1.2 → clipped to 100% SPY.
(`panic` mode on the same date: 24m SPY return +40% → no panic →
100% SPY / 0% BIL, regardless of the vol scaler.)

## 10. Reference results (for validation, not for fitting)

From the docstring — canonical runner 2026-10-14
(`data/final_summary_report.panic.csv`):

- `riskmanagedmom_panic`: **10.68% CAGR / 0.72 Sharpe / −33.72% MaxDD**
  (2012-11-13 → 2026-10-14)
- `riskmanagedmom_barroso`: **6.42% CAGR / 0.64 Sharpe / −22.95% MaxDD**
  (2008-06-19 → 2026-10-14)
- `riskmanagedmom_semivar`: **7.42% CAGR / 0.66 Sharpe / −24.21% MaxDD**
  (2008-06-19 → 2026-10-14)

Papers' figures (their cross-sectional long/short WML, NOT this
adaptation): Barroso & Santa-Clara — WML Sharpe 0.53 → 0.97,
maxDD −96.69% → −45.20% (1927–2011); Nucera — WMLvar+ Sharpe 1.08 vs WML
0.52 (1927–2016).

⚠️ **Ambiguity — two different panic-mode MaxDDs in the docstring:**
DRAWDOWN ANATOMY cites a smoke run (2012-12-27 → 2026-10-14) with panic
MaxDD **−21.14%** and notes the panic gate fired zero months in 2013–2026
(all 39 historical panic months fall in 2001–2003 and 2008–2010), while
WHERE TO FIND RESULTS cites the canonical runner with **−33.72% MaxDD**
over 2012-11-13 → 2026-10-14. The windows, start dates, and execution
timing differ between the two measurements; the −21.14% smoke figure and
the −33.72% canonical figure are not directly comparable — flagged, not
reconciled. (Smoke-run panic MaxDD came from the 12m momentum signal in
the 2022 bear market, NOT from a panic episode.)

## 11. Known deviations from the papers

1. Long-only SPY time-series adaptation — the papers are cross-sectional
   long/short WML with leverage; "No Lev" regime only (cap at 1.0).
2. Panic mode skips the paper's short leg — the crash is dodged by
   exiting to cash rather than shorting losers.
3. FRED/BIL data is revised (latest vintage).
4. The momentum leg is simplified (sign of 12m excess) vs the papers'
   WML construction.

## 12. Assumptions (flagged in the docstring)

- A1: momentum = sign of 12m SPY total-return excess over BIL
  (compounded, not arithmetic average).
- A2: realized variance = mean of squared daily excess returns over
  126 trading days; annualized ×√252.
- A3: positive semi-variance = mean of squared positive daily excess
  returns over 126 trading days (zeros for negative days).
- A4: 12% annualized vol target (Barroso footnote).
- A5: long-only, no leverage (cap scale at 1.0).

## 13. Pseudocode

```
INPUT: daily adjusted closes for SPY, BIL (common-valid panel)
excess = SPY_ret − BIL_ret  (daily)
mom12(T) = compounded 12m excess through month-end T
vol126(T) = sqrt(252 × mean(excess² over trailing 126d))      # or positive semi-variance
panic(T) = (24m SPY total return < 0) AND (vol126(T) > trailing-5y median of vol126)
for each month-end T:
    if mom12(T) ≤ 0 or NaN:            w = (0 SPY, 1 BIL)
    elif mode == panic:
        w = (0, 1) if panic(T) else (1, 0)
    else:
        if vol126(T) invalid:  emit nothing; continue
        w_SPY = clip(0.12 / vol126(T), 0, 1);  w = (w_SPY, 1 − w_SPY)
    assert sum(w) == 1
B_d = monthly weights, ffilled to daily, then shifted 1 day   # §8 double-shift note
# runner/main: returns use B.shift(1)
r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 14. Notes / ambiguities

1. **Double-shift execution (verified in code):** `run_daily_direct`
   returns B already shifted one day (`.ffill().shift(1)`), and the
   runner applies `B.shift(1)` unconditionally (Convention A). Effective
   lag = 2 trading days. `strategy_riskparitytf.py` and
   `strategy_robeco_dsa.py` share this pattern; most other strategies
   (e.g. regimeswitch, reliefgate, richman2026) emit decision-at-close B
   and rely on the runner's single shift. A builder must reproduce the
   per-strategy behavior, not "normalize" it.
2. **Two conflicting panic-mode figures** (§10) — smoke vs canonical
   runner; not reconciled in the source file.
3. **Panic warmup ~5.6 years** vs class-level `min_history_months=13` —
   follow `compute_valid_start_date`.
4. `mom12` uses monthly-compounded excess (`groupby(month).apply((1+x).prod()−1)`
   then rolling-12 `(1+x).prod()−1`), not a 252d daily compound — the
   two differ slightly at month boundaries; reproduce the monthly form.
5. The standalone `main()` downloads from yfinance (start 2005-01-01)
   and reports avg SPY weight and % months scaled below 100%.

## 15. Data sources

Yahoo: `SPY, BIL`. No FRED/FMP/parquet inputs. `main()` uses yfinance
directly.
