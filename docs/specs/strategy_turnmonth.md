# Implementation Spec — Turn-of-the-Month (TOM) seasonality

**File:** `strategy_turnmonth.py` (class `TurnMonthAlgo`)
**Source:** Ariel (1987), "A Monthly Effect in Stock Returns", Journal
of Financial Economics 18; Lakonishok & Smidt (1988), "Are Seasonal
Anomalies Real? A Ninety-Year Perspective", Review of Financial
Studies 1.
**Replication status:** rule replication of the classic TOM window
definitions on SPY total-return prices. The anomaly's *direction*
replicates (in-window daily mean ≈ 2× out-of-window) but is attenuated
vs the papers' "bulk of the monthly return" claim — consistent with
post-publication decay. Labeled anomaly, not risk-based.
**Spec scope:** the `TurnMonthAlgo` class and all three registry modes.

## 1. Modes

| Mode | Window | Out-of-window leg |
|---|---|---|
| `tom_4d` | last 1 + first 3 trading days of month | 100% BIL |
| `tom_6d` | last 2 + first 4 trading days of month | 100% BIL |
| `tom_spy_only` | last 1 + first 3 trading days of month | uninvested (0) |

All modes hold 100% SPY inside the window; they differ only in window
width and in what the out-of-window weight is (`cash_mode` "bil" vs
"zero").

## 2. Universe (exact tickers and roles)

- `equity` = **SPY** (both modes: `{"equity": "SPY", ...}`).
- `cash` = **BIL** for `tom_4d` / `tom_6d`; `None` for `tom_spy_only`
  (`cash_mode="zero"` — out-of-window weight sits in 0, uninvested).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/taa_prices.csv` (see §7 quirk —
  the strategy self-loads this file; the runner's panel is ignored).
- **The window is a pure calendar construction** on the trading days
  actually present in the panel: for each calendar month, the last
  `last_days` trading days present and the first `first_days` trading
  days present are flagged (A1: a month whose last trading day is the
  29th still counts that day as "last"). Month boundaries are known ex
  ante — no lookahead by construction.
- **EXECUTION-TIMING QUIRK (document as-is):** the code builds W with
  the window weight on day t itself ("calendar-known weights (A4)",
  `res.execution = "open"`) and passes W unshifted to `AlgoResult`.
  `AlgoResult` applies the library-wide Convention A shift (`B[t]`
  decided at close t earns returns over (t, t+1]) internally. The
  realized track record is therefore the TOM calendar **delayed by one
  trading day**: the weight meant for day t earns the return from t's
  close to t+1's close. The docstring's claim ("applied directly to
  the day's return … setting the position at the prior close /
  trading at the open") does not match the as-coded behavior — the
  code as written needs the weight placed on day t−1 to achieve the
  documented open execution. **CODE-BUG, needs fix wave.**

## 4. Signal computation (per trading day t)

```
in_window(t) = t is among the last `last_days` trading days of its
               calendar month  OR  among the first `first_days`
               trading days of its calendar month
```

- `tom_4d` / `tom_spy_only`: `last_days=1`, `first_days=3`.
- `tom_6d`: `last_days=2`, `first_days=4`.

Weights:

- `in_window(t)` → `W[t, SPY] = 1.0`.
- otherwise → `W[t, BIL] = 1.0` (`cash_mode="bil"`) or nothing
  (`cash_mode="zero"` — row sums to 0).

No estimation, no thresholds, no tie-breaking — the mask is
deterministic given the panel's trading calendar.

## 5. Portfolio construction

- Binary 100%/0% allocation: exactly one of SPY / BIL / (nothing) is
  held each day. Weights sum to 1.0 on every row for the `bil` modes;
  0.0 on out-of-window rows for `tom_spy_only`.
- No transaction costs modeled (A2); ~8–12 round trips/year.

## 6. Warmup, validity, and start of track record

- `compute_valid_start_date`: `max(first-valid-SPY, first-valid-BIL)`
  for the `bil` modes ⇒ valid start is **BIL inception**
  (2007-05-30); for `tom_spy_only` (cash=None) ⇒ SPY inception
  (1993-01-29). Then `px.dropna()` requires **both** legs valid on
  every kept row (A3).
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. **Quirk:** `run(S)` ignores the
  passed panel entirely and calls `self.run_daily_direct(px)` with
  `px` loaded from `data/taa_prices.csv` via `ensure_cache`
  (`_load_prices`, module-level cache). The runner's panel,
  panel-contract trimming, and any alternate price source never
  reach the strategy. Only `run_daily_direct(prices_daily)` honors a
  passed panel.
- No lookback warmup beyond the valid-start trim (the window needs
  only the current month's trading days).

## 7. Rebalance schedule and execution timing

- **Rebalance frequency:** daily — the calendar mask is evaluated for
  every trading day; the portfolio flips between SPY and BIL (or 0)
  at each window boundary.
- **Signal → execution (as coded):** W[t] carries day t's calendar
  weight; `AlgoResult`'s internal `B.shift(1)` makes it effective
  over (t, t+1] — one trading day later than the documented "open"
  execution (§3 quirk).

## 8. Worked example

Take October 2026: trading days present include Wed 2026-09-30
(last trading day of September) and Thu 2026-10-01 … Mon 2026-10-05
(first three trading days of October; weekend 10-03/04 excluded).
`tom_4d` sets W = 100% SPY on 09-30, 10-01, 10-02, 10-05 and 100%
BIL on all other October trading days. As coded, the 09-30 weight
earns the return from 09-30's close to 10-01's close (one-day delay
per §3).

## 9. Reference results (for validation, not for fitting)

From the docstring's SOURCE block (SPY 1993-01-29 → 2026-10-09
diagnostics; strategy windows as stated):

- Anomaly diagnostics (4-day window): in-window mean **8.0 bps/day**
  vs out-of-window **4.0 bps/day**; **34.4%** of SPY's cumulative
  log-return accrues in-window (19.1% of trading days). 6-day window:
  47.9% of cumulative log-return in 28.7% of days.
- `tom_4d` (2007-05-30 → 2026-10-09): **3.69% CAGR / 0.45 Sharpe /
  −15.81% MaxDD** (Nov 11 run, after the Nov 14 #100 fix).
- `tom_6d` (2007-05-30 → 2026-10-09): **4.28% / 0.41 / −32.85%**.
- `tom_spy_only` (1993-01-29 → 2026-10-09): **3.55% / 0.45 / −18.36%**.

Execution fix (Nov 14, 2026; #100 Pattern-A): A4 says the weights are
calendar-known and applied directly to the day's return, but the
runner's B.shift(1) made them earn the day AFTER the window (the
runner reported tom_4d 3.60% / 0.41 / −27.72%, tom_6d 3.43% / 0.34 /
−29.59%, tom_spy_only 4.35% / 0.53 / −28.96%). Now each day's weights
are recorded one day early (B[d] = W[d+1]) so the runner's shift lands
them on the correct day, and res.equity_net is the honest A4 equity
(verified to machine precision). The MaxDDs above match the documented
A4 figures exactly. This is a B-recording fix, not fill-aware X (see
the docstring's EXECUTION NOTE for why fill-aware X cannot encode
tom_spy_only's window-entry days).

Verdict in the docstring: the anomaly's direction replicates but is
attenuated vs the papers' "bulk" claim.

## 10. Known deviations from the papers

1. SPY instead of the papers' value-weighted CRSP/DJIA index.
2. BIL as the out-of-window leg (papers measure raw window returns).
3. No cost model (A2).
4. Trading-day (exchange calendar) windows, not calendar-day (A1).

## 11. Pseudocode

```
INPUT: daily closes (taa_prices.csv; self-loaded, §6 quirk)
start = max(first valid SPY, first valid BIL)   # bil modes; SPY-only -> SPY inception
px = closes from start onward, drop any row with NaN in a held leg
for each calendar month in px.index:
    flag last `last_days` trading days present + first `first_days` trading days present
W[t, SPY] = 1.0 on flagged days
W[t, BIL] = 1.0 on unflagged days          # bil modes
# tom_spy_only: unflagged rows sum to 0
X = daily price relatives
res = AlgoResult(X, W)   # internal B.shift(1): realized = calendar delayed 1 day (§3)
```
