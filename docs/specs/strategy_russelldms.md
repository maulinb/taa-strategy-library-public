# Implementation Spec — The Russell (Dual Momentum Systems)

**File:** `strategy_russelldms.py` (class `RussellDMS`)
**Source:** Dual Momentum Systems (Randy) (2021), "The Russell (DMS fact
sheet)" — Antonacci-inspired USA momentum rotation —
https://www.docdroid.net/file/download/QtkTKyc/dms-strategies-2021-september-pdf.pdf
(BestFolio TAA Scoreboard Sep 2026: The Russell (DMS): −5.3% Sep,
−0.2% YTD, +2.1% 1Y — https://bestfolio.app/blog/taa-scoreboard-2026-09).
**Replication status:** labeled reconstruction — the fact sheet leaves
"best performer", "positive momentum", and "outsized drawdown"
unspecified; all three are assumptions (see §11).
**Spec scope:** the `RussellDMS` class and its single registry mode
(`russell_standard`).

## 1. Modes

| Mode | `use_leverage` | `mom_months` | `dd_lookback_days` | `dd_trigger` |
|---|---|---|---|---|
| `russell_standard` | `True` | 12 | 252 | 0.20 |

Only one mode exists. A second mode, `russell_no_leverage`, was **removed
from the registry on 2026-10-09** (Round-2 Repair 3.5): a leverage
diagnostic counted 0 leverage months on real yfinance data (2005–2026),
so standard and no-leverage monthly weights were byte-identical and the
pair reported one backtest twice. `russell_standard` (with its wired
`use_leverage` logic intact) is the sole registry entry; re-add a 1X
alias only if the trigger is redesigned and actually fires.

## 2. Universe (exact tickers and roles)

| Name | Ticker(s) |
|---|---|
| `funds` (rotation universe, no per-asset roles) | IWB (Russell 1000), IWP (Russell MidCap Growth), IWM (Russell 2000) |
| `lev_map` (2X mapping) | IWB → SSO (2X S&P 500), IWP → QLD (2X Nasdaq-100), IWM → UWM (2X Russell 2000) |
| `defensive` (named role) | TLT (Long Term Treasuries) |

**Ambiguity flag (follows the code/docstring as specified):** the fact
sheet maps IWP → QLD, i.e. the "2X version" of Russell MidCap Growth is
a 2X Nasdaq-100 fund — QLD does not track the Russell MidCap Growth
index. The code implements the mapping exactly as specified.

If any of IWB/IWP/IWM/TLT is missing from the panel,
`compute_valid_start_date` raises `ValueError`. (The 2X tickers are NOT
required — see §4.)

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (dividend-/split-adjusted; Yahoo
  `auto_adjust=True`), declared via `DATA_SOURCES`
  (`"yahoo": [IWB, IWM, IWP, QLD, SSO, TLT, UWM]`).
- **Signal calendar:** month-ends are the last row present in the panel
  within each calendar month (`groupby(period("M")).tail(1)` on the
  1X-funds frame), i.e. last trading days.
- **Momentum** is computed from month-end closes; **drawdown** from the
  daily panel (trailing 252-day rolling high).

## 4. Signal computation (per signal date T)

**Step 1 — momentum:** MOM_a(T) = 12-month total return of each 1X fund a
(`prices_m.pct_change(12)` on month-end closes). Rows with any NaN MOM
emit no weights (warmup).

**Step 2 — selection:**

- best = argmax of MOM over the three funds (ties → first in column
  order IWB, IWP, IWM — `idxmax`).
- If MOM_best(T) ≤ 0 → **100% TLT** (defensive). "Positive momentum" =
  strictly positive 12m return vs zero (assumed; not vs T-bills).
- Else → hold `best`.

**Step 3 — Smart Leverage (only if `use_leverage`):**

- d(T) = C_best(T) / max(C_best over trailing 252 trading days) − 1
  (daily drawdown vs the 252d high).
- If d(T) ≤ −0.20 (strictly "20% below", i.e. ≤ −20%) AND the mapped 2X
  ticker exists in the panel AND has a non-NaN close on/before T →
  hold the **2X version**; otherwise hold the 1X version.
- Pre-inception fallback: leveraged tickers (SSO/QLD Jun 2006, UWM Jan
  2007) have no data before launch → the 1X fund is held (documented in
  code).
- The 2X position persists month to month while the same index remains
  selected and in drawdown ("hold until a natural change of
  investment"); it is re-evaluated every month.

**Step 4 — decided-month zero-fill:** months with no decision have all
columns NaN; decided months are zero-filled in unlisted columns before
the daily ffill, so last month's weights cannot leak into a decided
month (explicit guard in `run_daily_direct`).

Concentration: 100% in a single ticker each month (no splitting).

## 5. Portfolio construction (per signal date T)

- 100% in the selected ticker (1X fund, 2X fund, or TLT); everything
  else 0. Monthly, fully rebalanced.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Best performer | Highest trailing 12m total return; ties → first in [IWB, IWP, IWM] order |
| Positive momentum | Strict `> 0` vs zero (assumed) |
| Leverage trigger | Drawdown ≤ −20% vs trailing 252d high (i.e. strictly at-or-beyond 20%) |
| Leveraged ticker unavailable | Fall back to the 1X fund |

## 7. Warmup and start of track record

- Declared class-level warmup: `min_history_months = mom_months + 2 = 14`.
- `compute_valid_start_date` requires `(12 + 1) × 21 = 273` daily
  observations for each of the 1X funds + TLT. The 252-day drawdown
  lookback is computed on the (trimmed) panel — early drawdown readings
  are partial by construction (rolling max over available history).
- The track record starts at the first decided month-end on/after the
  valid start date (docstring validation window: 2008-02-25 → 2026-10-08;
  the late start reflects TLT + the 1X funds' common history plus the
  12-month momentum warmup).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Execution:** `run_daily_direct` returns B with **Convention A** — no
  internal shift: B[t] = weights decided at close t (the zero-filled
  decided months are ffill'd onto the daily index as-is). The runner's
  `_portfolio_returns` applies `B.shift(1)` for the T+1 execution lag.
  (No double-shift in this class.)

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period before `run()`), plus
`strip_until_all_tickers_valid` inside `run()`. Does not self-load any
data panel.

## 10. Reference results (for validation, not for fitting)

Docstring validation (Oct 2026), single mode:

- Ours: **9.20% CAGR / 0.49 Sharpe / −36.72% MaxDD
  (2008-02-25 → 2026-10-08)**.
- Spot checks: Sep 2026 ours −5.21% vs Scoreboard −5.30% ✓;
  **YTD 2026 ours +9.20% vs Scoreboard −0.20% — gap UNEXPLAINED**
  (+9.2pp; flagged in the docstring).

## 11. Known deviations from source / assumptions

1. **"Best performer" = highest trailing 12-month total return**
   (Antonacci/DMS dual-momentum convention) — assumed.
2. **"Positive momentum" = 12m return > 0** (vs zero, not vs T-bills) —
   assumed.
3. **"Outsized drawdown" = selected index > 20% below its trailing
   252-day high at the signal date** — assumed.
4. **IWP → QLD mapping** as specified (QLD tracks Nasdaq-100, not
   Russell MidCap Growth) — implemented verbatim from the fact sheet.
5. **Leverage never fired in-sample:** the Oct-9 diagnostic counted 0
   leverage months on real yfinance data 2005–2026, which is why
   `russell_no_leverage` was removed (it was a duplicate). The
   `use_leverage` logic remains wired but dormant.

## 12. Honest ambiguity flags

1. **YTD 2026 gap unexplained:** +9.20% ours vs −0.20% scoreboard —
   September matches (−5.21% vs −5.30%) but YTD does not; the docstring
   flags this as UNEXPLAINED. Do not quote YTD figures as validated.
2. **Smart leverage is effectively dead code** on the observed window
   (0 firings 2005–2026) — the "Smart Leverage" in the mode name
   describes logic that never triggered.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [IWB, IWP, IWM, SSO, QLD, UWM, TLT]
# (runner pre-trims; run() strips to first all-valid date)
Pm = last row of P[[IWB,IWP,IWM]] in each calendar month
MOM = Pm.pct_change(12)                                    # 12m total return
ROLLHIGH = P[[IWB,IWP,IWM]].rolling(252).max()             # daily
DD = P[[IWB,IWP,IWM]] / ROLLHIGH − 1
for each signal date T in Pm.index (after warmup):
    mrow = MOM(T) with NaN dropped; if empty: emit nothing; continue
    best = argmax(mrow)                                    # ties → IWB,IWP,IWM order
    if mrow[best] <= 0: w[TLT] = 1.0; emit; continue
    hold = best
    if use_leverage:
        d = DD(best) sampled at T
        lev = lev_map[best]
        if d ≤ −0.20 and lev in P.columns and P[lev] has data on/before T:
            hold = lev
    w[hold] = 1.0                                          # 100% concentration
    emit w for T
# daily: decided months zero-filled, ffill onto trading days (no internal shift;
# runner applies B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
