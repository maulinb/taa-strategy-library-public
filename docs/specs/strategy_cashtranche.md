# Implementation Spec — Cash-Deploy Tranches (tactical cash reserve)

**File:** `strategy_cashtranche.py` (class `CashTranche`)
**Source:** valuecodes/market-simulation-lab ("Portfolio Research Lab",
MIT) — README feature "Tactical cash deployment": hold a cash reserve,
deploy it into stocks in tranches as the market falls from its highs, drip
it back to target on recovery. The repo's engine (`cash_deploy.py`) plus a
Bayesian optimizer over the tranche parameters.
**Replication status:** FAITHFUL PORT of the concept with FIXED, DOCUMENTED
parameters (the repo optimizes them per-run via Optuna walk-forward; we fix
them — see §1).
**Spec scope:** the `CashTranche` class and its single registry mode
`cashtranche_base`.

## 1. Modes

| Mode | Base | Reserve | Deployment rule |
|---|---|---|---|
| `cashtranche_base` | 80% SPY / 20% BIL | 20% of portfolio | +5% equity per 5% drawdown from trailing 252d high; max 4 tranches (full reserve → 100% equity at −20%) |

Parameters (fixed documented defaults, not fitted):

| Parameter | Value |
|---|---|
| `BASE_EQUITY` | 0.80 |
| `RESERVE` | 0.20 |
| `TRANCHE_STEP` | 0.05 (+5% equity deployed per tranche) |
| `DD_STEP` | 0.05 (per 5% of drawdown) |
| `HIGH_WINDOW` | 252 (trading days, trailing-high window) |
| `min_history_months` | 12 |

## 2. Universe (exact tickers and roles)

`equity` = **SPY** (the reserve deploys into it); `cash` = **BIL** (the
T-bill reserve). Missing columns raise `ValueError`. The strategy is always
between 80% and 100% equity — a tilt, not a timing system.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. Standalone: `data/taa_prices.csv` via
  `_load_prices()`; in the library, the runner panel (`run(S)` →
  `run_daily_direct(S)`).
- **Calendar:** `px[px.index.weekday < 5]` — trading days only (weekend rows
  dropped).
- **Signal calendar:** the last valid row of each calendar month
  (`groupby(period("M")).tail(1)` on rows with any valid price).
- **Signal input:** SPY's daily series only (`eq = px[SPY].dropna()`); the
  trailing high is the 252-trading-day rolling max, strictly causal.

## 4. Signal computation (per signal date T = month-end)

1. `d` = last daily panel date ≤ T; `p` = SPY close at d,
   `h` = trailing-252d max at d (`eq.rolling(252).max()` reindexed to the
   daily panel). If either is non-finite or `h ≤ 0`, the month is skipped.
2. `dd = (h − p)/h ≥ 0` by construction (the drawdown from the trailing
   high — the ONLY signal; no moving averages, no momentum, no valuation).
3. `tranches = floor(dd / 0.05 + 1e-9)` — the 1e-9 epsilon puts an
   exactly-on-boundary drawdown (e.g. precisely 5.00%) INTO the tranche.
4. `deployed = min(4, max(0, tranches)) × 0.05`, where
   `max_tranches = round(0.20/0.05) = 4`.
5. `w_SPY = 0.80 + deployed`; `w_BIL = 1.0 − w_SPY`.

Recovery is symmetric and automatic: as the market recovers, `dd` shrinks,
fewer tranches qualify, and deployed capital drips back to the 80/20
target — no separate exit signal.

## 5. Portfolio construction (per signal date T)

- `B[T, SPY] = w_SPY`, `B[T, BIL] = 1 − w_SPY`. Sums asserted 1.0 on active
  months (atol 1e-10); violation raises `RuntimeError`.
- **No transaction costs** (the source repo is frictionless here too).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Tranche boundary | `floor(dd/0.05 + 1e-9)` — exact 5% multiples count the tranche |
| Drawdown sign | `dd ≥ 0` by construction (high ≥ price); negative clamped via `max(0, …)` |
| Cap | `min(4, tranches)` — full reserve deployed at −20%, never more |

## 7. Gates/filters

None — the tranche schedule is the whole strategy. There is no regime
filter and no all-to-cash state.

## 8. Warmup, validity, and start of track record

- **Warmup:** no weights before the first month-end on/after `first_valid`
  = the first date with a valid trailing-252d high (252 trading days of SPY
  history). Pre-history months are trimmed.
- **The runner's trim truncates the honest window (flagged):** the
  trailing-252d high is a rolling indicator that legitimately consumes
  pre-trim SPY history. The runner trims the panel to the common valid
  period (BIL's 2007-05-30 inception binds) *before* the strategy computes,
  so the first valid signal slips to **2008-05-30** instead of ~1995 on the
  strategy's own full-history path (the file's documented validation window
  starts 1994-01-31). For all dates ≥ trim + 252 trading days the 252d
  window never reaches into the trimmed region, so signal *values* from
  2008-05-30 onward are identical — the effect is track-record truncation,
  not signal distortion — but the published window (2008-05-30 →) differs
  from the strategy's documented validation window (1994-01-31 →).
- **Panel contract (recommended):** COMPUTE-FIRST — the strategy should
  receive the **untrimmed** panel, compute the trailing high on full
  history, and trim its own track record to `first_valid` (which it already
  does). This matches the pre-trim analysis recommendation (opt-out for
  warmup-correct strategies). **Code follow-up pending:** the class does not
  yet declare a `prepare_panel` override; do not modify the code — the
  declaration is for the parent to schedule.
- Class-level `min_history_months = 12`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the §3 signal calendar.
- **Signal → execution:** Convention A — `B_d[t]` holds the weights decided
  at close t (unshifted); the runner's `B.shift(1)` applies the one-day
  execution lag. (The standalone `main()` applies the same single shift.)
- Between signals, weights are forward-filled daily; no intra-month trading.

## 10. Worked example

At month-end T, SPY's trailing-252d high is 500 and its close is 440:
`dd = (500 − 440)/500 = 12%`. `tranches = floor(0.12/0.05 + 1e-9) = 2` →
`deployed = 2 × 0.05 = 0.10` → **90% SPY / 10% BIL**, effective next trading
day. If SPY then recovers to 490 (`dd = 2%`): `tranches = 0` → back to
**80% SPY / 20% BIL** automatically. At `dd ≥ 20%`: 4 tranches → **100%
SPY / 0% BIL**.

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`,
post-trim window):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `cashtranche_base` | 2008-05-30 → 2026-10-16 | **10.06%** | **0.58** | **−49.71%** |

Strategy-side validation on the **full-history** path (1994-01-31 →
2026-10-14, observed): 9.54% / 0.59 / −48.64% vs static 80/20 at 9.36% /
0.64 / −42.08% on the same data — the tranche rule earns ≈ +18 bps/yr of
dip-buying premium at the cost of ~6.5pp deeper MaxDD and slightly lower
Sharpe (dip-buying holds *more* equity at the lows; it is not protection).
The two windows are not comparable; §8 explains the truncation.

## 12. Known deviations from the source

1. **Fixed parameters** (20% reserve, 5%-per-5% tranches) instead of the
   repo's Bayesian-optimized per-run parameters — documented defaults, not
   fitted.
2. **Monthly** month-end signals with next-day execution vs the repo's daily
   simulation engine (library convention).
3. **No transaction costs** (same as the source here).

## 13. Pseudocode

```
INPUT: daily closes for SPY, BIL (trading days only)
eq = SPY daily closes, dropna
trail_high = eq.rolling(252).max()            # strictly causal trailing high
M = last valid row of each calendar month      # signal dates
first_valid = first date with non-NaN trail_high
for each T in M with T >= first_valid:
    d = last daily date ≤ T
    p, h = eq[d], trail_high[d]
    if not (isfinite(p) and isfinite(h) and h > 0):  continue
    dd = (h - p)/h                             # >= 0
    tranches = floor(dd/0.05 + 1e-9)
    deployed = min(4, max(0, tranches)) * 0.05
    w_SPY = 0.80 + deployed;  w_BIL = 1 - w_SPY
    assert w_SPY + w_BIL == 1.0
    emit w as signal-date weights for T         # Convention A: runner's shift(1) executes
trim pre-first_valid months; ffill monthly weights to daily
# PANEL CONTRACT (recommended, code follow-up pending): runner passes the UNTRIMMED panel;
# the strategy computes trail_high on full history and trims its own track record to first_valid.
```
