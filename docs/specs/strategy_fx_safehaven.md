# Implementation Spec — FX Safe-Haven Rotation / Currency Momentum

**File:** `strategy_fx_safehaven.py` (class `FXSafeHaven`)
**Source:** (1) Ranaldo & Soderlind (2010), "Safe Haven Currencies,"
Review of Finance 14(2), 385–407; (2) De Bock & de Carvalho Filho
(2013/2015), "The Behavior of Currencies during Risk-Off Episodes,"
IMF WP; (3) Brunnermeier, Nagel & Pedersen (2008), "Carry Trades and
Currency Crashes," NBER Macro Annual 2008; (4) Menkhoff, Sarno,
Schmeling & Schrimpf (2012), "Currency Momentum Strategies," JFE 106(3).
**Replication status:** original synthesis for the two safe-haven modes
(the papers document the phenomenon; none publishes a tradable ETF
strategy); labeled reconstruction for the `fx_momentum` mode.

## 1. Modes

| Mode | Variant | Risk-off leg | Risk-on / momentum leg |
|---|---|---|---|
| `safehaven_binary` | `safehaven` | 50/50 FXY/FXF (JPY/CHF) | 1/3 FXA/FXC/FXE (AUD/CAD/EUR) |
| `safehaven_usd` | `safehaven_usd` | 50/50 FXY/UUP (JPY/USD) | 1/3 FXA/FXC/FXE (AUD/CAD/EUR) |
| `fx_momentum` | `fx_momentum` | — | top-2 of 7 currency ETFs by 12-1m total return, equal-weight |

Gate for the two safe-haven modes: risk-off iff **SPY 12-month
total-return momentum < 0** at month-end; else risk-on. `fx_momentum` is a
long-only adaptation of Menkhoff et al. (2012) and is ungated.
`top_n_mom = 2` (constructor, used only by `fx_momentum`).

## 2. Universe (exact tickers and roles)

Module constants: `FX_UNIVERSE = [FXE, FXY, FXB, FXA, FXC, FXF, UUP]`;
`SAFE_HAVEN = [FXY, FXF]`; `SAFE_HAVEN_USD = [FXY, UUP]`;
`RISK_ON = [FXA, FXC, FXE]`; `REGIME_TICKER = SPY`.

Per-mode ticker roles (exact, from the registry):

- `safehaven_binary`: `{safe1: FXY, safe2: FXF, risk1: FXA, risk2: FXC,
  risk3: FXE, regime: SPY}` — investable = [FXA, FXC, FXE, FXF, FXY, UUP].
- `safehaven_usd`: `{safe1: FXY, safe2: UUP, risk1: FXA, risk2: FXC,
  risk3: FXE, regime: SPY}` — investable = [FXA, FXC, FXE, FXF, FXY, UUP].
- `fx_momentum`: `{fx1: FXE, fx2: FXY, fx3: FXB, fx4: FXA, fx5: FXC,
  fx6: FXF, fx7: UUP}` — investable = the 7 FX ETFs.

`DATA_SOURCES` yahoo = FXA, FXB, FXC, FXE, FXF, FXY, SPY, UUP.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes.
- **Signal calendar:** month-end rows via `groupby(index.to_period("M"))`
  `.tail(1)`.
- **Safe-haven gate signal:** `mom12 = prices_m.pct_change(12)` — SPY's
  12-month total return, month-end to month-end, known at the signal
  date, applied to the next month (no lookahead).
- **FX-momentum signal:** 12-1m total return = `prices_m[i-1] /
  prices_m[i-12] − 1` (formation skips the most recent month).

## 4. Signal computation (per signal month-end T, index i)

For i < 13 (warmup): 100% UUP (stripped from the track record anyway,
see §8).

**Safe-haven variants:**

- `spy_mom = mom12[SPY].iloc[i]`.
- NaN `spy_mom` → default **risk-on**.
- `spy_mom < 0` (strict) → risk-off basket: `SAFE_HAVEN` (= FXY, FXF)
  for `safehaven_binary`; `SAFE_HAVEN_USD` (= FXY, UUP) for
  `safehaven_usd`. Otherwise → `RISK_ON` (= FXA, FXC, FXE).
- Only basket members with **valid prices at the signal date** are
  held: `avail = [t for t in basket if price valid]`; weight =
  `1/len(avail)`. If none available → 100% UUP (safehaven modes) or
  `investable[0]` — a defensive fallback that should essentially never
  trigger.

**`fx_momentum`:**

- `mom121 = prices_m[investable].iloc[i-1] / prices_m[investable].iloc[i-12] − 1.0`,
  NaNs dropped; if fewer than 2 valid → 100% UUP fallback.
- Hold the **top-2** by `mom121` (`nlargest(2)`), 50/50.
- Tie-break: pandas `nlargest` default ordering for ties — not specified
  as deterministic (code relies on pandas' internal order).

## 5. Portfolio construction (per signal month-end T)

- Safe-haven modes: 50/50 the chosen 2-currency basket, or 1/3 each of
  the 3 risk-on currencies.
- `fx_momentum`: 50/50 the top-2 currencies.
- Monthly weights are checked: nonzero rows must sum to 1.0 within
  `1e-10` (hard `RuntimeError`).

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Risk-off trigger | Strict `spy_mom < 0`; NaN → risk-on (not defensive) |
| Momentum top-2 ties | pandas `nlargest` default (no documented tie-break) |
| Unavailable basket members | Excluded; remaining split equally; total fallback 100% UUP |

## 7. Costs

None modeled (frictionless).

## 8. Warmup, validity, and start of track record

- `min_history_months = 13` (constructor). `compute_valid_start_date`
  requires 14 monthly observations per needed ticker (index[13]).
- `run_daily_direct` zeroes all weights before `first_sig = Bm.index[13]`
  (the 14th month-end) — the warmup rows parked in UUP never earn
  returns.
- **Panel contract:** default — no `prepare_panel` override. `run()`
  applies `strip_until_all_tickers_valid(S)` on the runner's (default-
  trimmed) panel.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; fully rebalanced every month.
- **Signal → execution:** monthly weights are decision-date aligned;
  the runner applies the single one-day lag (`B.shift(1)` — the
  file's `__main__` computes stats with `res.B.shift(1)` explicitly).
  Held constant (forward-filled) between signals.

## 10. Worked example

At month-end T: SPY 12m return = −8.2% → risk-off. `safehaven_binary`
holds 50% FXY + 50% FXF for the next month; `safehaven_usd` holds 50%
FXY + 50% UUP. Next month-end: SPY 12m = +3.1% → back to 1/3 FXA, 1/3
FXC, 1/3 FXE. For `fx_momentum` at the same T with 12-1m returns
FXA +14%, FXE +9%, FXY +2%, FXB −1%, FXC −3%, FXF −4%, UUP −6%:
hold 50% FXA + 50% FXE.

## 11. Reference results (for validation, not for fitting)

Measured 2008-04-30 → 2026-10-09 (from the file's DRAWDOWN ANATOMY):

- `safehaven_binary`: full-period CAGR **−0.77%**, but crisis alpha is
  real: **+8.60%** (2008-04-30 → 2009-12-31, MaxDD −10.39%);
  **+4.49%** in 2020 (MaxDD −10.93%). Slow bleed in calm periods
  overwhelms crisis gains — the docstring's verdict: a hedge/sleeve,
  NOT a standalone strategy.
- `safehaven_usd`: full-period **−1.14%**; GFC **+8.85%** (−8.94%
  MaxDD); 2020 **+4.62%**.
- `fx_momentum`: **FAILED in the GFC** — −19.07% (2008-04-30 →
  2009-12-31), MaxDD −24.99%. The 12-1m formation ranked AUD/CAD as
  winners into Sep 2008 and held them into Lehman — documented negative
  for this configuration.
- No published per-mode CAGR/Sharpe/MaxDD figures exist to match
  against for the safe-haven modes (original synthesis); validate the
  crisis subperiods via the file's `__main__`.

## 12. Known deviations from the papers

1. Papers are spot-FX / long-short; this is long-only currency ETFs
   (no shorting, no leverage).
2. Ranaldo & Soderlind identify risk-off from daily equity/bond/FX-vol
   regressions; the gate here is the coarse monthly SPY 12m momentum
   sign — tradeable but slow.
3. Menkhoff et al. form 1m-formation/1m-hold long-short portfolios;
   ours is 12-1m formation, monthly hold, long-only top-2.

## 13. Pseudocode

```
INPUT: daily closes for the 7 FX ETFs + SPY
M = month-end rows
mom12 = pct_change(12) of M
for each signal month-end T (index i):
    if i < 13:  w = {UUP: 1}                            # warmup (stripped)
    elif variant is safehaven:
        spy_mom = mom12[SPY][i]
        basket = risk-off basket if (spy_mom is not NaN and spy_mom < 0) else RISK_ON
        avail = basket members with valid price at T (fallback: UUP)
        w = 1/len(avail) each
    else:  # fx_momentum
        r12_1 = M[i-1]/M[i-12] - 1 per currency, NaN dropped
        top2 = nlargest(2); w = 0.5 each  (fallback: UUP if < 2 valid)
B_d = monthly weights ffill to daily; rows before M[13] zeroed
each month's weights take effect one trading day after T and are held all month
```
