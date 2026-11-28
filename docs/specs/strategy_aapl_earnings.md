# Implementation Spec — AAPL Earnings Drift (Ride-the-Wave / PEAD on AAPL)

**File:** `strategy_aapl_earnings.py` (class `AAPLEarningsDrift`)
**Source:** Practitioner synthesis — StockEarnings.com "Ride-the-Wave"
rules applied to AAPL; academic foundation Bernard & Thomas (1989, JAE)
post-earnings announcement drift; Ball & Brown (1968, JAR) original
finding. kph3802/pead-scanner (GitHub) BULL-signal context.
**Replication status:** original research (labeled synthesis) — no
published AAPL-specific system to validate against. File docstring
verdict: **the drift is DEAD as a standalone system** (near-zero returns,
kept as a documented negative).
**Spec scope:** all 3 modes in `AAPL_EARN_MODE_REGISTRY`. The strategy
**ignores the runner panel**: `run(S)` reads its own
`data/taa_prices.csv` via `ensure_cache` (de-facto self-loading; no
`SELF_LOADING` attribute declared — §8).

## 1. Modes

| Mode | SUE entry threshold | Hold length | Label |
|---|---|---|---|
| `aapl_earn_10d` | SUE > 0 | 10 trading days | base Ride-the-Wave |
| `aapl_earn_7d` | SUE > 0 | 7 trading days | shorter window |
| `aapl_earn_sue1` | SUE > 1.0 | 10 trading days | strong surprise only |

Defaults: `HOLD_DAYS_DEFAULT = 10`, `SUE_THRESHOLD_DEFAULT = 0.0`.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `equity` | AAPL |
| `cash` | BIL (held 1.0 whenever AAPL is not held) |

SUE input: `data/pead_sue.parquet` (via `ensure_cache`), MultiIndex
columns `(metric, ticker)` → series `("sue", "AAPL")`, dropna, indexed by
**quarter-end**; the strategy adds the reporting lag itself (§3).
DATA_SOURCES: yahoo ["AAPL", "BIL"], parquet ["pead_sue.parquet"],
csv ["taa_prices.csv"].

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes from the strategy's OWN read of
  `data/taa_prices.csv` (`ensure_cache`); the runner panel `S` is
  ignored. Raises `ValueError` if AAPL is not in the price data.
- **SUE series:** `pead_sue.parquet` ("sue","AAPL"), a seasonal
  random-walk SUE proxy (same as `strategy_pead.py`, per docstring A1).
  The parquet index is treated as the **quarter-end**; **availability
  date = quarter-end + 45 calendar days** (conservative reporting lag,
  docstring A2).
- **Entry date** (per earnings event): `idx =
  trading_days.searchsorted(avail)` → first trading day ≥ availability;
  **entry = `trading_days[idx + 1]`** — i.e. the *second* trading day at
  or after the availability date (when availability itself is a trading
  day, this is the next trading day). Events whose `idx + 1` falls past
  the last trading day are skipped. No lookahead: entry is always
  strictly after the availability date.
- **Entry filter:** enter LONG only if `SUE > sue_threshold` (**strict**;
  SUE exactly 0.0 or 1.0 does NOT trigger).

## 4. Signal computation (per earnings event, not per calendar date)

For each (quarter-end qe, SUE value s) in the SUE series
(`zip(..., strict=True)`):

1. `avail = qe + 45 days`.
2. `entry = trading_days[searchsorted(avail) + 1]`; skip if out of range.
3. If `s ≤ threshold`: no trade (stay in BIL).
4. Else: hold **100% AAPL** on the `hold_days` trading days
   `[entry, entry + hold_days)` — `trading_days[entry_idx : entry_idx +
   hold_days]`, clipped at the end of the series.

⚠️ TIMING AMBIGUITY (flagged, not resolved — see §12): the weight
`1.0` on AAPL is *recorded* on the entry date itself, and the library's
Convention A (runner `B.shift(1)`) then makes the position effective the
*next* trading day — i.e. two trading days after availability. The
docstring's A3 ("entry at next open after availability date") reads as
if the code's built-in +1 day IS the execution. A reimplementation must
decide: (a) record the weight on `entry` and let the runner shift it
(current code behavior), or (b) treat `entry` as the effective date.
The reference numbers (§11) reflect (a).

## 5. Portfolio construction

- Default state: **100% BIL** (cash) on every day — the strategy sits in
  cash ~90% of the time.
- During a hold window: 100% AAPL, 0% BIL. Overlapping events are
  idempotent (re-setting 1.0/0.0).
- Weights always sum to 1.0 by construction (two-column frame).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| SUE exactly at threshold | strict `>` → no trade |
| Availability date falls on a trading day | entry = the *next* trading day (searchsorted lands on it, +1 moves past) |
| Availability after the last trading day | event skipped |
| Overlapping hold windows | idempotent overwrite (still 100% AAPL) |
| Cash column | included only if BIL is in the price panel; else single-column AAPL frame |

## 7. Gates/filters

The SUE threshold is the only gate (§4 step 3). No price-reaction
filter (unlike Ride-the-Wave's practitioner rule, which uses the
earnings-day move — we use SUE instead, per docstring), no short leg
(Ride-the-Wave has one; omitted here), no stop-loss, no transaction
costs modeled (A4).

## 8. Warmup, validity, and start of track record

- **Warmup:** none beyond data availability — the first event fires on
  the first SUE quarter whose availability + 1 day lands in the price
  panel.
- **Track-record start:** `compute_valid_start_date` = first date AAPL
  has valid price data → **1980-12-12**. The full 1980→2026 window is
  reported (the strategy is in BIL except during hold windows).
- **Panel contract:** DE-FACTO SELF-LOADING. `run(S)` ignores the
  passed panel and reads `ensure_cache("taa_prices.csv")` itself, so the
  runner's pre-trim cannot affect it. (No `SELF_LOADING` attribute is
  declared — the behavior comes from `run()` ignoring `S`. If a future
  refactor routes the runner panel into `run_daily_direct`, the contract
  must be re-declared explicitly — flagged as a maintenance note, not a
  code change.)

## 9. Rebalance schedule and execution timing

- **Event-driven, not calendar:** trades only on earnings events (~4/yr);
  no periodic rebalance. Position = 100% AAPL for exactly `hold_days`
  trading days, then back to 100% BIL.
- **Execution:** per §4's ambiguity note — weights recorded on the entry
  date, runner `B.shift(1)` applies the one-day lag (reference behavior).
- **Between events:** 100% BIL held constant.

## 10. Worked example

SUE series has quarter-end 2024-12-31 with s = +1.8 (mode
`aapl_earn_10d`, threshold 0.0): avail = 2025-02-14. Suppose 2025-02-14
is a Friday (trading day): `idx` = that Friday, entry = next trading
day = Tuesday 2025-02-18 (after the weekend/Monday holiday as
applicable). Since 1.8 > 0 → hold 100% AAPL on the 10 trading days from
2025-02-18; 100% BIL before and after. Under `aapl_earn_sue1`
(threshold 1.0): 1.8 > 1.0 → same trade. A quarter with s = +0.4 →
trade in the first two modes, no trade in `sue1`.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
window 1980-12-12 → 2026-10-17:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `aapl_earn_10d` | 0.09% | 0.01 | −31.33% |
| `aapl_earn_7d` | 0.28% | 0.06 | −29.45% |
| `aapl_earn_sue1` | 0.49% | 0.11 | −29.23% |

Smoke re-run 2026-10-18 (standalone, same code path) reproduces the
CSV numbers exactly. The file docstring's older figures (e.g. 10d:
0.46% / 0.10 / −27.86%, 1980-12-12 → 2026-10-11) are superseded — the
table above is the reference. **Documented verdict (file docstring):**
SUE-filtered 7–10 day holds produce near-zero returns with significant
drawdowns; the AAPL earnings drift is DEAD as a standalone system,
consistent with PEAD decay in mega-cap AAPL. Kept as a documented
negative.

## 12. Known deviations from the sources

1. **SUE filter instead of price-reaction filter** (Ride-the-Wave uses
   the earnings-day price move; we use SUE — cleaner and available in
   our data, same economic logic).
2. **No short leg** (Ride-the-Wave has one; omitted — AAPL rarely has
   large negative SUE worth shorting).
3. **No transaction costs** modeled.
4. **Timing ambiguity** (§4): weight recorded on entry date + runner
   shift(1) = effective entry two trading days after availability; the
   docstring reads as one. Reference numbers follow the code.
5. **Reporting basis** (docstring A6, disclosed Nov 17, 2026, verdict
   burn-down batch E1): the reported series uses close-to-close
   relatives under Convention A, so each trade's credited window
   opens at a close rather than at the stated next-open fill — it
   includes an overnight gap the fill would not have earned and does
   not credit the entry day's open-to-close move. At ≤4 events/yr
   behind a 45-day availability lag the substituted gap is
   sign-unbiased noise; no separate next-open series is maintained.

## 13. Pseudocode

```
INPUT: none from runner — px = ensure_cache("taa_prices.csv") (own read);
       sue = pead_sue.parquet[("sue","AAPL")].dropna() indexed by quarter-end
trading_days = px["AAPL"].dropna().index
weights = all-zero frame on px.index with columns {AAPL, BIL}; weights[BIL] = 1.0
for (qe, s) in sue.items():
    avail = qe + 45 calendar days
    idx = trading_days.searchsorted(avail)
    if idx + 1 >= len(trading_days):  continue
    entry = trading_days[idx + 1]
    if s <= threshold:  continue                      # strict >
    for d in trading_days[entry_idx : entry_idx + hold_days]:
        weights[d, AAPL] = 1.0; weights[d, BIL] = 0.0
start = first valid AAPL date (1980-12-12); B_d = weights from start
X_d = px.pct_change().add(1).fillna(1)
# Execution: weights recorded on entry date; runner B.shift(1) lags one day (§4)
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
