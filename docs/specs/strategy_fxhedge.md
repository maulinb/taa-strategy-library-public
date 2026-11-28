# Implementation Spec — Dynamic FX Hedge (Castro et al.)

**File:** `strategy_fxhedge.py` (class `FXHedge`)
**Source:** Pedro Castro, Carl Hamill, John Harber, Campbell R. Harvey
& Otto Van Hemert, "The Best Strategies for FX Hedging," SSRN (posted
12 Dec 2024; revised 31 May 2025), Journal of Portfolio Management
51(9) (2025). URL: https://ssrn.com/abstract=5047797
(local PDF: `docs/literature/ssrn-5047797.pdf`).
**Replication status:** LABELED RECONSTRUCTION (ETF-implementable) —
the paper hedges with currency forwards over decades of G10
spot/rate/CPI data; none of its exact weighting/rebalance spec is public
in sufficient detail to replicate byte-for-byte, and the hedge is
implemented here with long-only currency ETFs instead of forwards.
`PRICE_TYPE = "absolute"`.

## 1. Modes

| Mode | Internal `mode` | Hedge ratio h |
|---|---|---|
| `fxhedge` | `dynamic` | 0 ≤ h ≤ 1 from carry + PPP-value + trend (§4) |
| `fxhedge_full` | `full` | h = 1 (fully hedged EFA baseline) |
| `fxhedge_none` | `none` | h = 0 (unhedged EFA baseline) |

`MODE_REGISTRY = {mode: FXHedge}` (mode → class); parameters live in
`MODE_PARAMS`. The two static modes are the paper's static-policy
comparison, on identical instruments.

## 2. Universe (exact tickers and roles)

`_TICKERS` (each mode gets the same dict):

- `equity`: **EFA** — unhedged international equity base.
- `fx_basket`: **[FXE, FXY, FXB]** — EUR / JPY / GBP currency ETFs
  (~60% of EFA's currency exposure).
- `us_3m`: **TB3MS** — FRED-MD US 3-month T-bill yield (the carry
  stand-in; a FRED series, not a traded ticker).

Portfolio legs are the synthetic pair **[EFA, EFA_HEDGED]** where the
hedged leg is a computed return series, not a traded ETF (see §4).
`DATA_SOURCES`: yahoo = EFA, FXB, FXE, FXY; fred = TB3MS;
csv = `fredmd_current.csv`, `taa_prices.csv`.

## 3. Data inputs and point-in-time timing

Self-loaded in `run()` (ignores the runner's panel):

- Prices: `taa_prices.csv`, columns `[EFA, FXE, FXY, FXB]`, then
  `dropna(how="any")` → common valid period.
- Carry input: `fredmd_current.csv` (via `ensure_cache`), column
  TB3MS; the loader skips the duplicated header row (row 1) that
  FRED-MD vintages ship, then `.dropna()`.
- Signals are computed on **month-end** rows (`trading_calendar.month_end`
  with `"last"`) of the FX basket closes and the TB3MS series — all
  inputs PIT at each month-end.

## 4. Signal computation (per signal month-end t)

**FX basket (equal-weight total return):** each of FXE/FXY/FXB is rebased
to 100 at the common start (`s / s.dropna().iloc[0] × 100`), then
`basket = mean(axis=1)`.

**Three signals (all z-scored, trailing windows, PIT):**

1. **CARRY:** `carry_z = (TB3MS − mean(TB3MS, 60m)) / std(TB3MS, 60m)`
   (min_periods=36). High US rates → carry favors USD → hedge MORE.
   (Documented proxy: the paper uses foreign-minus-domestic short-rate
   differentials per pair; we use the US 3M level vs its own 5y history
   because no PIT G10 rate cache exists in the repo.)
2. **PPP-VALUE:** `dev = log(basket) − mean(log(basket), 120m)`
   (the 10-year PPP anchor); `value_z = −(dev / std(dev, 60m))`
   (min_periods=24). Cheap foreign FX (negative dev) → positive
   `value_z` → hedge LESS. (Documented proxy: nominal basket vs its
   10y mean; the paper uses OECD PPP deviations with real rates — no
   PIT foreign-CPI cache exists.)
3. **TREND:** 12-1 convention — `r12 = basket.shift(1).pct_change(11)`
   (11 months of returns ending one month ago, all known at t);
   `trend_z = (r12 − mean(r12, 60m)) / std(r12, 60m)` (min_periods=36).
   Foreign-FX uptrend → hedge LESS.

**Hedge-ratio aggregation (OUR SPEC — the paper's exact signal-combination
weights are not public):**

h(t) = 0.5 + 0.5 × mean(tanh(clip(carry_z, ±3)), −tanh(clip(value_z, ±3)),
                        −tanh(clip(trend_z, ±3)))

i.e. `h = 0.5 + 0.5 × (zc − zv − zt)/3`, then **clipped to [0, 1]**.
The signal panel is `dropna()`-ed first, so h exists only where all
three signals are valid. `self._hedge_path` records h (diagnostic).

**Window constraint:** the 10-year PPP anchor needs 120 months of FX
basket history — FXE/FXY/FXB start Dec-2005/Feb-2007/Jun-2006, so the
PPP anchor is only available from Feb-2017; the validated window starts
2018-12-31 for comparability across modes.

## 5. Portfolio construction (per signal month-end t)

- **B["EFA"] = 1 − h(t)**; **B["EFA_HEDGED"] = h(t)**. Rebalanced monthly.
- **Synthetic hedged leg:** `r_hedged = r_EFA − r_FXbasket` (daily),
  where `r_FXbasket = pct_change(mean of FXE/FXY/FXB rebased to their
  first value)`. `EFA_HEDGED` price = `cumprod(1 + r_hedged)`. This is a
  computed return series — it has no ticker, no price feed, and no
  tradable counterpart.
- No costs modeled on the hedge leg (forward roll cost ≈ the rate
  differential, already in the return construction — documented
  assumption); EFA leg trades monthly at close.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| z-score clipping | Each z clipped to ±3 before tanh |
| Aggregation | Equal-weight mean of (carry, −value, −trend) via tanh |
| h bounds | [0, 1] inclusive (clip) |
| Baselines | h ≡ 1 / h ≡ 0 on the same synthetic legs |

## 7. Costs

None modeled (see §5).

## 8. Warmup, validity, and start of track record

- Effective warmup = max(120m PPP anchor, 60m carry/trend windows);
  the `dropna()` in `_signals` starts the track record at the first
  month-end with all three signals valid.
- Validated window: **2018-12-31 → 2026-10-12** (first B row trimmed
  to the first nonzero-weight day).
- **Panel contract — SPECIAL CASE:** `run()` **ignores the runner's
  panel entirely** and self-loads `taa_prices.csv` + FRED-MD. No
  `prepare_panel` override and no `PIT_MANAGED_UNIVERSE`/`SELF_LOADING`
  flag is declared — effective behavior is self-loading. Consequence:
  the runner's trim (and any freshness logic) never touches the data
  that enters the backtest; the signal panel is trimmed internally to
  common-valid via `dropna(how="any")` on [EFA, FXE, FXY, FXB].

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Signal → execution:** `B_m[t]` is **decision-date aligned**
  (Convention A, per the code comment) — "weights decided at month-end
  close t, unshifted". The standalone `run()` computes
  `res.equity_net = (1 + (B_d.shift(1) × (X_d − 1))).sum()).cumprod()`,
  i.e. it applies the one-day execution lag itself for standalone
  stats; under the shared runner the runner applies its own shift
  (the spec's honesty condition is: no signal ever earns the return
  from t's close to t+1's close).
- `X_d` = daily gross factors of the synthetic [EFA, EFA_HEDGED] panel.

## 10. Worked example

At month-end t: carry_z = +1.2 (US rates high vs 5y history), value_z =
−0.8 (foreign FX expensive vs 10y mean → dev positive → z negative),
trend_z = +0.5. tanh clips: zc=0.834, zv=−0.664, zt=0.462.
h = 0.5 + 0.5×(0.834 − (−0.664) − 0.462)/3 = 0.5 + 0.5×0.345 = 0.673 →
67.3% hedged, 32.7% unhedged EFA for the next month.

## 11. Reference results (for validation, not for fitting)

From `data/fxhedge_validation_20261013.csv` (2018-12-31 → 2026-10-12,
7.78 years):

| Mode | CAGR | Sharpe | MaxDD | avg h | h range |
|---|---|---|---|---|---|
| `fxhedge` (dynamic) | **11.24%** | **0.70** | **−32.90%** | 0.373 | [0.043, 0.663] |
| `fxhedge_full` | 12.15% | 0.756 | −33.12% | 1.0 | — |
| `fxhedge_none` | 10.67% | 0.648 | −33.93% | 0.0 | — |

The dynamic hedge sits between the two static baselines on
CAGR/Sharpe. The window (2017–2026, ETF proxies) is too short for a
real verdict vs the paper's decades-long claim — marked explicitly as
a comparison window, not a replication target. Paper map confirms:
"Ours fxhedge 11.24%/0.70/−32.90% vs full 12.15%…".

## 12. Known deviations from the paper

1. Forwards → FX ETF basket (FXE/FXY/FXB, ~60% of EFA's FX exposure);
   ETF implementation has tracking error vs true forwards (expense
   ratios, no interest-rate-differential accrual).
2. Carry: US 3M level vs its own 5y history (paper: foreign-minus-
   domestic differentials per pair).
3. PPP-value: nominal basket vs its 10y mean (paper: OECD PPP
   deviations, real rates).
4. Hedge-ratio aggregation (tanh of z-scores, equal weights) is our
   spec; the paper's exact combination is not public.
5. Window constraint: 10y PPP anchor only from Feb-2017; all modes
   start 2018-12-31 for comparability.

## 13. Pseudocode

```
INPUT: daily EFA, FXE, FXY, FXB closes (common-valid slice); monthly TB3MS
basket = mean over ETFs of (close / first close × 100)     # rebased TR
carry_z = (TB3MS − roll_mean(TB3MS,60)) / roll_std(TB3MS,60)
dev = log(basket) − roll_mean(log(basket),120)
value_z = −(dev / roll_std(dev,60))
r12 = basket.shift(1).pct_change(11)                        # 12-1m FX trend
trend_z = (r12 − roll_mean(r12,60)) / roll_std(r12,60)
sig = dropna(all three);  h = clip(0.5 + 0.5×(tanh±c(carry_z) − tanh±c(value_z) − tanh±c(trend_z))/3, 0, 1)
EFA_HEDGED price = cumprod(1 + r_EFA − r_basket)
B = {EFA: 1−h, EFA_HEDGED: h} at each month-end (decision-date aligned)
B_d = monthly B forward-filled to daily; first nonzero-weight day trims the start
apply one-day execution lag (Convention A); rebalance monthly
```
