# Implementation Spec — FX-Equity Regime Switch

**File:** `strategy_fxequity.py` (class `FXEquity`)
**Source:** Original synthesis of (1) Ranaldo & Soderlind (2010), "Safe
Haven Currencies," Review of Finance 14(2); (2) De Bock & de Carvalho
Filho (2013/2015), "The Behavior of Currencies during Risk-Off
Episodes," IMF WP; (3) Brunnermeier, Nagel & Pedersen (2008), "Carry
Trades and Currency Crashes," NBER Macro Annual 2008; (4) Asness,
Moskowitz & Pedersen (2013), "Value and Momentum Everywhere," JF 68(3).
**Replication status:** original synthesis — the papers document
safe-haven FX behavior and cross-asset momentum commonality; none
publishes a tradable strategy rotating BETWEEN currencies and equities.
Distinct from `strategy_fx_safehaven.py` (which rotates WITHIN FX);
here the defensive leg is currencies and the offensive leg is equities.

## 1. Modes

| Mode | Variant | Risk-on leg | Defensive leg | Gate |
|---|---|---|---|---|
| `fxeq_spy12m` | `spy12m` | 100% SPY | 50/50 FXY/FXF | SPY 12m < 0 |
| `fxeq_spy12m_usd` | `spy12m_usd` | 100% SPY | 50/50 FXY/UUP | SPY 12m < 0 |
| `fxeq_dollar` | `dollar` | 100% SPY | 50/50 FXY/FXF | SPY 12m < 0 AND UUP 12m > 0 |
| `fxeq_qqq` | `qqq` | 100% QQQ | 50/50 FXY/FXF | SPY 12m < 0 |

All four use the monthly SPY-12m-momentum gate; the regime proxy is kept
on SPY even in the `qqq` mode. `PRICE_TYPE` is not set on the class
(default).

## 2. Universe (exact tickers and roles)

Per-mode ticker roles (exact, from the registry):

- `fxeq_spy12m`: `{equity: SPY, safe1: FXY, safe2: FXF, regime: SPY}`.
- `fxeq_spy12m_usd`: `{equity: SPY, safe1: FXY, safe2: UUP, regime: SPY}`
  (UUP leg for dollar-funding-squeeze episodes, e.g. Mar 2020).
- `fxeq_dollar`: `{equity: SPY, safe1: FXY, safe2: FXF, dollar: UUP,
  regime: SPY}` (UUP is a confirmation input, never held).
- `fxeq_qqq`: `{equity: QQQ, safe1: FXY, safe2: FXF, regime: SPY}`
  (growth-tilted risk-on leg).

`investable` = sorted unique {equity, safe1, safe2}; `_need` adds
`REGIME_TICKER` (SPY) and `DOLLAR_TICKER` (UUP, `dollar` variant only).
`DATA_SOURCES` yahoo = FXF, FXY, QQQ, SPY, UUP.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes.
- **Signal calendar:** month-end rows via `groupby(index.to_period("M"))`
  `.tail(1)`.
- **Gate signal:** `mom12 = prices_m.pct_change(12)` — SPY (and UUP for
  the `dollar` mode) 12-month total return, month-end to month-end,
  known at the signal date, applied to the next month (no lookahead).

## 4. Signal computation (per signal month-end T, index i)

For i < 13 (warmup): 100% equity leg (stripped from the track record
anyway, see §8).

- `spy_mom = mom12[SPY].iloc[i]`; NaN → **not defensive** (default
  risk-on).
- `spy12m` / `spy12m_usd` / `qqq` variants: defensive iff `spy_mom < 0`
  (strict).
- `dollar` variant: defensive iff `spy_mom < 0` **AND** `uup_mom` is not
  NaN **AND** `uup_mom > 0` (dollar strength must confirm the risk-off
  regime).
- If defensive: hold the safe basket, restricted to members with valid
  prices at the signal date (`avail`); `1/len(avail)` each. If none
  available → fall back to 100% equity leg (should essentially never
  trigger).
- If not defensive: 100% equity leg.

## 5. Portfolio construction (per signal month-end T)

Binary: either 100% the equity leg, or 50/50 the two defensive
currencies. Monthly weights are checked: nonzero rows must sum to 1.0
within `1e-10` (hard `RuntimeError`).

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Defensive trigger | Strict `spy_mom < 0`; NaN → risk-on |
| Dollar confirmation | Strict `uup_mom > 0` AND not NaN; dollar-weak risk-off stays in equities |
| Unavailable defensive members | Excluded; fallback 100% equity |

## 7. Costs

None modeled (frictionless).

## 8. Warmup, validity, and start of track record

- `min_history_months = 13` (constructor). `compute_valid_start_date`
  requires 14 monthly observations per needed ticker (index[13]).
- `run_daily_direct` zeroes all weights before `first_sig = Bm.index[13]`
  (the 14th month-end) — the warmup rows parked in the equity leg never
  earn returns.
- **Panel contract:** default — no `prepare_panel` override. `run()`
  applies `strip_until_all_tickers_valid(S)` on the runner's (default-
  trimmed) panel.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; fully rebalanced every month.
- **Signal → execution:** monthly weights are decision-date aligned;
  the runner applies the single one-day lag (`B.shift(1)` — the file's
  `__main__` computes stats with `res.B.shift(1)` explicitly). Held
  constant (forward-filled) between signals.

## 10. Worked example

At month-end T: SPY 12m = −15.0%, UUP 12m = +6.0%.
- `fxeq_spy12m`: defensive → 50% FXY + 50% FXF.
- `fxeq_dollar`: SPY<0 AND UUP>0 → defensive → 50% FXY + 50% FXF.
- `fxeq_qqq`: defensive → 50% FXY + 50% FXF.
Next month-end: SPY 12m = +5.0% → all modes back to 100% equity
(SPY, or QQQ for `fxeq_qqq`). If instead UUP 12m = −2.0%, the `dollar`
mode stays 100% SPY through the drawdown (dollar never confirms).

## 11. Reference results (for validation, not for fitting)

Measured 2008-03-31 → 2026-10-09 (from the file's DRAWDOWN ANATOMY; no
published source figures exist for this synthesis):

- **GFC (Sep 2008 − Mar 2009):** `fxeq_spy12m` MaxDD only **−10.39%**,
  **+12.41%** total 2007-2009 while SPY lost ~−50%. The `spy12m_usd`
  variant did even better: **+17.63%**, −8.94% MaxDD (dollar rallied).
- **Mar 2020 COVID:** MaxDD **−33.72%** — the strategy's WORST
  drawdown (gate held 100% SPY through the crash, flipped defensive
  for the choppy recovery). Full-year 2020 only +3.91%.
- **2022 bear:** −12.74% total, −21.71% MaxDD (`fxeq_spy12m`); UUP
  variant −12.61%, −18.22% MaxDD (dollar strength helped).
- Full-window per-mode CAGR/Sharpe/MaxDD: regenerate via the file's
  `__main__` (prints per-mode stats incl. crisis subperiods).

## 12. Known deviations from the papers

1. Papers are spot-FX / cross-country regressions; this is long-only
   currency ETFs vs equity ETFs (no shorts, no leverage).
2. Ranaldo & Soderlind identify risk-off from daily equity/bond/FX-vol
   regressions; the gate is the coarse monthly SPY 12m momentum sign —
   tradeable but slow.
3. Asness et al. document momentum commonality across asset classes;
   it is used only to justify ONE momentum gate spanning FX and
   equities, not to build their long-short factors.
4. Practitioner concepts (dollar-smile theory) are cited as motivation
   only, with no published backtest.

## 13. Pseudocode

```
INPUT: daily closes for SPY, QQQ, FXY, FXF, UUP
M = month-end rows; mom12 = pct_change(12) of M
for each signal month-end T (index i):
    if i < 13:  w = {equity: 1}                            # warmup (stripped)
    else:
        spy_mom = mom12[SPY][i]
        defensive = (spy_mom is not NaN and spy_mom < 0)
        if variant == dollar:
            uup_mom = mom12[UUP][i]
            defensive = defensive and (uup_mom is not NaN and uup_mom > 0)
        if defensive:
            avail = safe-basket members with valid price at T (fallback: equity)
            w = 1/len(avail) each
        else: w = {equity: 1}
B_d = monthly weights ffill to daily; rows before M[13] zeroed
each month's weights take effect one trading day after T and are held all month
```
