# Implementation Spec — Analyst Revision Breadth (Earnings Breadth)

**File:** `strategy_earnings_breadth.py` (class `EarningsBreadth`)
**Source:** Womack (1996, JF, recommendation changes) and Chan, Jegadeesh &
Lakonishok (1996, JF 51(5), earnings momentum). Practitioner basis for the
recommendation-revision proxy; EPS-estimate history is unavailable, so this
is a labeled reconstruction on analyst RATING revisions, not a direct
replication of the EPS-revision literature.
**Replication status:** labeled reconstruction with a documented data proxy
(see §12).
**Spec scope:** the `EarningsBreadth` class and both registry modes
(`earnings_breadth`, `earnings_breadth_smooth`).

## 1. Modes

| Mode | Signal | Thresholds | Allocations |
|---|---|---|---|
| `earnings_breadth` | Monthly net upgrades − downgrades | net > +10 → risk-on; net < −10 → risk-off | >+10: 100% SPY; <−10: 100% BIL; else 70% SPY / 30% BIL |
| `earnings_breadth_smooth` | 3-month moving average of the monthly net | Same ±10 thresholds applied to the smoothed value | Same 100/0 / 0/100 / 70/30 schedule |

Both modes share universe, data, and execution; they differ only in whether
the raw or the 3-month-smoothed net is compared to the thresholds.

Per-mode parameter table:

| Mode | `tickers` (roles) | `funds` | UP_THRESH | DN_THRESH | Neutral mix |
|---|---|---|---|---|---|
| `earnings_breadth` | {risky: SPY, cash: BIL} | [SPY, BIL] | +10.0 | −10.0 | 70% SPY / 30% BIL |
| `earnings_breadth_smooth` | {risky: SPY, cash: BIL} | [SPY, BIL] | +10.0 | −10.0 | 70% SPY / 30% BIL |

## 2. Universe (exact tickers and roles)

- **Risky:** `SPY` (100% when breadth strongly positive; 70% in the neutral
  band).
- **Cash:** `BIL` (100% when breadth strongly negative; 30% in the neutral
  band).

The ranked universe behind the signal is the S&P 500 (current constituents
— see §12 A4), but only SPY and BIL are ever traded. If either is missing
from the price panel, the run fails via the strip/NaN path (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for SPY and BIL only.
- **Breadth source:** `data/analyst_grades_cache.csv` (via `ensure_cache`),
  FMP analyst grades: dated upgrade/downgrade actions across S&P 500
  constituents, 2011-12 → 2026-10 (~180k rows, 501 symbols). Only actions
  in `{"upgrade", "downgrade"}` count; `initiate`/`reiterate` are excluded.
- **Breadth construction (point-in-time):** each action is bucketed by its
  publication date into calendar months
  (`date.dt.to_period("M").dt.to_timestamp("M")` — calendar month-end).
  `net[m] = upgrades[m] − downgrades[m]`; `smooth3[m] = mean(net[m−2..m])`
  (3-month rolling mean, min 3 observations). A month-M value uses only
  action dates ≤ month-M end — no lookahead by construction.
- **No price history is needed for the signal** — the breadth series is
  entirely external to the price panel.

## 4. Signal computation (per signal date T)

Signal dates T are the **last tradable day of each calendar month** in the
price panel (`groupby(period).tail(1)`).

**Step 1 — signal series:** `earnings_breadth` uses `net`; the smooth mode
uses `smooth3` (NaN rows dropped).

**Step 2 — map to signal dates:** `sig_m = sig.reindex(months).ffill()`.
Because the breadth index is stamped at *calendar* month-ends while T is
the last *trading* day, the value used at T is the breadth row of the
**greatest calendar month-end ≤ T**. In months where the calendar month-end
is a non-trading day (weekend/holiday), the signal resolves to the **prior
month's** breadth — i.e. roughly a third of signal dates use a
one-month-stale value. This is the code's actual behavior and must be
reproduced exactly (see §7).

**Step 3 — threshold rule (strict inequalities):**

- `s > +10.0` → 100% SPY
- `s < −10.0` → 100% BIL
- otherwise (including `s == ±10.0` exactly) → 70% SPY / 30% BIL
- `s` NaN → 100% BIL (defensive default)

## 5. Portfolio construction (per signal date T)

- Monthly target weights per §4 Step 3, over `[SPY, BIL]`.
- Forward-filled to daily (`B_m.reindex(combined).ffill()`); any day whose
  weights sum to ~0 is set to 100% BIL (safety default).
- `X_d` = daily gross-return factors of SPY/BIL; `AlgoResult(X_d, B_d)`.
- The runner applies its `B.shift(1)`: the signal decided at close T is
  held from the next trading day. No transaction costs.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Threshold equality | `s == +10` or `s == −10` → neutral 70/30 (strict `>` / `<` only) |
| Missing signal | NaN → 100% BIL |
| Stale signal | ffill — last available breadth value, never interpolated |
| Weight sums | Always exactly 1.0 by construction |

## 7. Signal-date mapping quirk (must-reproduce)

The two-step `sig.reindex(months).ffill()` is **not** equivalent to "use
month M's breadth at month M's signal date". Because breadth rows are
calendar-month-end stamped, a signal date that precedes the calendar
month-end (month ends on a weekend) picks up month M−1's value. A builder
must implement the literal reindex-then-ffill on (calendar-month-end →
last-trading-day) alignment, not a period-based join, to match the
reference track record bit-for-bit.

## 8. Warmup, validity, and start of track record

- **Warmup:** the breadth series starts 2011-12; the smooth mode needs 3
  months. `compute_valid_start_date` takes
  `max(first valid smooth3, first all-valid price date)` for **both** modes
  (conservative — the plain mode could start a month earlier, but the code
  does not).
- **Track record:** starts 2012-02-29 (first valid `smooth3`), ends at the
  latest price date; leading zero-weight rows are trimmed.
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. Reasoning: the signal needs zero price history (it is built from
  the external grades cache), and the price panel exists only to price
  SPY/BIL. The runner's pre-trim (SPY+BIL common valid, ~2007) is far
  earlier than the breadth start (2011-12) and destroys nothing the signal
  uses. Pre-trim-analysis bucket (a), benign. No `prepare_panel` override
  exists and none is needed — **no code follow-up**.

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Signal decided at the last trading day's close of
  month M; the runner's `B.shift(1)` makes it effective the next trading
  day; held until the next signal.
- **Turnover:** ~6 signal changes/year (per the file's validation notes).

## 10. Worked example

Suppose the breadth table reads: Jan net = +42, Feb net = −5, Mar net = +8.
Smooth3 at Mar = (42 − 5 + 8)/3 = +15. At the March signal date
(last trading day of March): plain mode sees s = +8 → neutral → 70% SPY /
30% BIL; smooth mode sees s = +15 > 10 → 100% SPY. Both take effect the
next trading day. If March 31 is a Sunday (signal date Friday March 29),
the plain mode instead sees February's net (−5 → 70/30) and the smooth mode
sees smooth3 through February — the §7 stale-month rule.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `earnings_breadth`: **10.55% CAGR / 0.90 Sharpe / −24.48% MaxDD**
  (2012-02-29 → 2026-10-16).
- `earnings_breadth_smooth`: **10.55% CAGR / 0.88 Sharpe / −24.48% MaxDD**
  (2012-02-29 → 2026-10-16).

## 12. Known deviations from the paper / write-up

1. **Rating revisions, not EPS revisions:** FMP has no point-in-time
   historical EPS-estimate series, so the build uses analyst recommendation
   upgrades/downgrades as the proxy (Womack 1996 basis). Labeled honestly
   throughout the file.
2. **Thresholds ±10 are the file's own spec** (sample mean +1.5, std 38.7),
   not from any paper.
3. **Survivorship:** the grades cache covers *current* S&P 500 constituents
   (FMP constituent snapshot, not historical membership) — the backtest
   overstates slightly.
4. **Signal start 2011-12** (FMP grades history), not the papers' windows.
5. **§7 stale-month mapping** is an implementation quirk, not a design
   choice — but it is load-bearing for replication.

## 13. Pseudocode

```
INPUT: daily closes for SPY, BIL; grades cache G (date, action, symbol)
G2 = rows of G with action ∈ {upgrade, downgrade}
for each calendar month m: net[m] = #upgrades − #downgrades
smooth3[m] = mean(net[m−2], net[m−1], net[m])
sig = net  (plain)  or  smooth3.dropna()  (smooth)
months = last trading day of each calendar month in the price panel
sig_m = sig.reindex(months).ffill()     # §7 stale-month rule applies
for each T in months:
    s = sig_m[T]
    if isnan(s):            w = {SPY: 0, BIL: 1}
    elif s >  10:           w = {SPY: 1, BIL: 0}
    elif s < −10:           w = {SPY: 0, BIL: 1}
    else:                   w = {SPY: 0.7, BIL: 0.3}
B_d = monthly w forward-filled to daily; zero-sum days → 100% BIL
start = max(first valid smooth3, first all-valid price date); trim before
return AlgoResult(X_d, B_d)   # runner applies B.shift(1): T+1 execution
```
