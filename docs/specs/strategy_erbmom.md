# Implementation Spec — Erb & Harvey Tactical Commodity Momentum

**File:** `strategy_erbmom.py` (class `ErbHarveyMom`)
**Source:** Claude B. Erb & Campbell R. Harvey, "The Tactical and Strategic
Value of Commodity Futures" (NBER Working Paper w11222, March 2005;
Financial Analysts Journal 62(2), 2006) — tactical Strategy 2:
"Go long the GSCI for one month if the previous one year excess return has
been positive or go short the GSCI if the previous one year excess return
has been negative." https://ssrn.com/abstract=693083
**Replication status:** verified rule description (long/flat ETF adaptation
of the paper's long/short futures rule).
**Spec scope:** the `ErbHarveyMom` implementation and both modes in
`ERBMOM_MODE_REGISTRY` (aliased as `MODE_REGISTRY`).

## 1. Modes

| Mode | `lookback_months` | Rule |
|---|---|---|
| `erb_ts12` | 12 | 100% DBC iff trailing 12m DBC total return > 0, else 100% BIL (the paper's specification) |
| `erb_ts6` | 6 | Same rule with a 6-month trailing return — faster regime response at the cost of more whipsaw (robustness check) |

Both modes share universe, timing, and construction; only the lookback
differs.

## 2. Universe (exact tickers and roles)

Per the Oct 10, 2026 ticker-role convention, roles live in the registry:

- `commodity` = **DBC** (broad commodity ETF; proxy for the paper's GSCI).
- `cash` = **BIL** (the flat leg).

`investable = [DBC, BIL]`. Missing either ticker → `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for DBC and BIL.
- **Signal calendar:** actual last trading day of each calendar month
  (groupby `to_period("M")`, tail(1)) on the DBC series.
- **No external inputs.** The signal is the sign of DBC's own trailing
  N-month total return — no macro data, no cross-sectional ranking.

## 4. Signal computation (per signal date T)

**Step 1 — month-end closes.** Take the last-trading-day close of DBC for
each calendar month.

**Step 2 — trailing N-month total return.**
trail_ret(T) = C_DBC(T) / C_DBC(T−N) − 1, via `pct_change(N)` on the
month-end series. (The signal month's own return is included in the
window; the position starts the next month — no lookahead.)

**Step 3 — boolean signal.** sig(T) = True iff trail_ret(T) > 0.0
(strict); NaN where trail_ret is NaN (warmup — fewer than N month-ends of
DBC history).

## 5. Portfolio construction (per signal date T)

- sig(T) = True → w_DBC = 1.0, w_BIL = 0.0 (hold the commodity index next
  month).
- sig(T) = False → w_DBC = 0.0, w_BIL = 1.0 (sit in T-bills).
- sig(T) = NaN → no position (warmup; the month is skipped).
- **Weight invariant:** every non-zero monthly row sums to exactly 1.0
  (checked to 1e-10; hard `RuntimeError` otherwise); the same check is
  applied to active daily rows.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trailing return exactly 0.0 | Strict `> 0.0` → exactly zero goes to BIL (flat) |
| NaN trail return | Warmup — no position, never treated as a signal |
| Weight sums | Hard error on deviation beyond 1e-10 (monthly and daily) |

## 7. Long/flat adaptation (not long/short)

The paper's Strategy 2 is long/short on the GSCI (long if prior 12m excess
return positive, short if negative, Dec 1982–May 2004). This implementation
is long/flat because (a) the library's ETF framework does not short, and
(b) DBC is the closest liquid ETF proxy for the GSCI-style broad commodity
basket over the sample. The paper's term-structure strategies are NOT
implemented — they require futures-curve (backwardation/contango) data
unavailable at the ETF level.

## 8. Warmup, validity, and start of track record

- **Warmup is the lookback itself:** no signal before N month-ends of DBC
  history (`min_history_months=13` at the class level).
- `compute_valid_start_date` = max(first month-end with a valid (non-NaN)
  signal, first valid BIL date). The daily track record is sliced to start
  there; the signal series itself is computed on the full input panel
  (`run()` calls `run_daily_direct` directly with no pre-strip; only the
  price frame for X is stripped to first-all-valid).
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the strategy needs the
  FULL UNTRIMMED panel. Reason: the trailing 12m/6m DBC return consumes
  genuine pre-trim history (DBC exists from Feb 2006; the common-valid
  trim is bound by BIL at 2007-05-30). Trimming before signal computation
  restarts the lookback at the trim date and delays the first signal by up
  to N months — the Oct 17 runner output starts 2008-06-02 for `erb_ts12`
  vs the strategy's own full-panel 2007-05-31 start. The strategy computes
  signals on full history and trims its own track record via
  `compute_valid_start_date`. **Code follow-up pending:** a
  `prepare_panel` override requesting the full panel. Do NOT modify
  strategy code.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The binary DBC/BIL position is
  re-decided every month-end.
- **Signal → execution:** the month-end signal applies to the following
  month. `run_daily_direct` returns decision-date-aligned B (Convention
  A) — the inner `.shift(1)` was removed 2026-11-14 (Pattern-B
  double-lag fix, cf. #81/PR #83); the runner's single `B.shift(1)`
  supplies the one-day execution lag. Previously the file baked the lag
  into B AND the runner shifted again (2-trading-day lag under the
  runner). A builder reimplementing from this spec should pick exactly
  one execution lag (Convention A).
- **Between signals:** position held constant (forward-filled) daily; no
  intra-month trading.
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

`erb_ts12` at month-end T = 2008-06-30. DBC month-end closes:
C(2008-06-30) = 45.00, C(2007-06-29) = 32.00 (12 month-ends earlier).
trail_ret = 45.00/32.00 − 1 = +40.6% > 0 → sig = True →
w_DBC = 100%, w_BIL = 0% for July 2008 (effective the next trading day).
Had trail_ret been −5%, the portfolio would sit 100% in BIL.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18). NOTE: these windows reflect the runner's
pre-trim path (§8); the strategy's own full-panel numbers (docstring) are
also given for comparison.

| Mode | Window (runner) | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `erb_ts12` | 2008-06-02 → 2026-10-16 | 1.32% | 0.097 | −56.65% |
| `erb_ts6` | 2007-12-03 → 2026-10-16 | 4.50% | 0.321 | −52.94% |

Standalone full-panel (docstring, 2007-05-31 → 2026-11-14, post-fix):
`erb_ts12` 3.77% / 0.30 / −52.76%; `erb_ts6` 5.16% / 0.41 / −48.80%.
Both beat DBC buy-and-hold (deeply negative over the window) via the
cash leg, but the 12-month detection lag lets much of the 2008 commodity
collapse through before the sign flips — the −53% MaxDD is the cost of
the slow filter.

Post-fix runner trial 2026-11-14 (data asof 2026-11-13, same vintage as
the pre-fix trial): `erb_ts12` 1.26% / 0.09 / −52.76% (was 0.81% / 0.06 /
−56.64%), `erb_ts6` 4.35% / 0.31 / −48.80% (was 3.98% / 0.28 / −52.93%).
The paper publishes no single-number backtest for Strategy 2 alone (it
reports the tactical family beats long-only on return and risk); our
CAGR/Sharpe/MaxDD are reported standalone.

## 12. Known deviations from the paper / write-up

1. **Long/flat instead of long/short** (framework has no shorting).
2. **DBC for the GSCI** — both production-weighted energy-tilted baskets,
   but DBC's exact composition differs from the GSCI.
3. **Total-return sign instead of excess-return sign** — over monthly
   horizons the T-bill leg's return is small, so the sign rarely differs.
4. **N-month trailing return on month-end closes** vs the paper's monthly
   futures settlement prices — equivalent cadence.
5. **Execution:** month-end signal applied the next trading day (the paper
   is silent); the §9 double-lag was fixed 2026-11-14 (Convention A).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [DBC, BIL]        # FULL panel — §8
M = actual last trading day of each calendar month in P
C = DBC month-end closes on M
for each signal date T in M:
    if fewer than N+1 month-ends ≤ T:  emit zero weights (warmup); continue
    trail = C(T)/C(T−N) − 1
    if trail > 0:  w = {DBC: 1.0, BIL: 0.0}
    else:          w = {DBC: 0.0, BIL: 1.0}
    emit w for T
# track record: first valid signal month AND BIL valid (compute_valid_start_date);
# daily ffill, decision-date aligned (Convention A — the inner .shift(1)
# was removed 2026-11-14; the runner's B.shift(1) supplies the one-day lag — see §9)
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
