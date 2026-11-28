# Implementation Spec — RP Gold+SCV (Schwoerer / BestFolio)

**File:** `strategy_rpgoldscv.py` (class `RPGoldSCV`)
**Source:** Schwoerer (2025), BestFolio card —
https://bestfolio.app/strategies/schwoerer-rp-gold-scv
(BestFolio TAA Scoreboard Sep 2026: RP Gold+SCV (GLD/VIOV/IEF):
−6.2% Sep, −4.3% YTD, −1.6% 1Y —
https://bestfolio.app/blog/taa-scoreboard-2026-09).
**Replication status:** verified replication (card fully specified).
**Spec scope:** the `RPGoldSCV` class and its 2 registry modes
(`rp_gold_scv`, `rp_gold_scv_nofilter`). This is the template sibling of
`strategy_rpmomentum.py` (same code shape, different universe).

## 1. Modes

| Mode | SMA filter (`use_filter`) | Description |
|---|---|---|
| `rp_gold_scv` | `True` | 200d SMA trend filter on; inverse-60d-vol among qualifiers; BIL if none qualify |
| `rp_gold_scv_nofilter` | `False` | No SMA filter; pure inverse-volatility risk parity over all three |

Per-mode parameters (identical defaults for both modes):

| Parameter | Default | Meaning |
|---|---|---|
| `sma_days` | 200 | Trend-filter SMA window, daily closes |
| `vol_days` | 60 | Trailing daily-vol window (trading days) for inverse-vol weights |

## 2. Universe (exact tickers and roles)

The risky sleeve is a **role-less universe list** declared per mode
(`"risky"`, kept as-is and never merged into the tickers dict); only cash
is a named role:

| Name | Ticker(s) |
|---|---|
| `risky` (universe list, no per-asset roles) | GLD (gold), VIOV (S&P SmallCap 600 Value), IEF (7–10Y Treasuries) |
| `cash` (named role) | BIL (cash fallback when no risky asset qualifies) |

If any of the 4 tickers is missing from the input panel,
`compute_valid_start_date` raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (dividend-/split-adjusted; Yahoo
  `auto_adjust=True`), declared via `DATA_SOURCES`
  (`"yahoo": [BIL, GLD, IEF, VIOV]`).
- **Signal calendar:** month-ends are the last row present in the panel
  within each calendar month (Convention A — last trading days). The code
  comment explicitly forbids `resample("ME")` labels: a calendar month-end
  falling on a weekend has no price bar, and reindexing the daily SMA/vol
  series to it injects NaN, which made the SMA filter fail every asset →
  spurious 100% BIL for ~28% of months (fixed Oct 2026).
- Both the 200d SMA and the 60d vol are computed on **daily** closes/
  returns, then sampled at the month-end rows.

## 4. Signal computation (per signal date T)

**Step 1 — trend filter (filter mode only):**

Qualifying assets = { a ∈ risky :
  C_a(T) is not NaN, SMA200_a(T) is not NaN, **C_a(T) > SMA200_a(T)** }

Strict `>`: price exactly on the SMA does NOT qualify. (In `nofilter`
mode, the qualifier set is simply all risky assets with a valid vol
reading.)

**Step 2 — vol gate (both modes):**

Drop any qualifier with NaN or non-positive 60-day daily-return std.

**Step 3 — inverse-volatility weights:**

w_a(T) = (1/σ_a(T)) / Σ_{q ∈ qualifiers} (1/σ_q(T)),
σ = std of daily returns over the trailing 60 trading days.

**Step 4 — empty qualifier set:**

If no asset qualifies → **100% BIL** (no partial allocation, no
renormalization over fewer assets).

Weights across the 4 tickers always sum to 1.0 (verified to 1e-10 on
active days; violation is a hard `RuntimeError`).

## 5. Portfolio construction (per signal date T)

- Qualifiers get inverse-vol weights; BIL gets 1.0 iff the qualifier set
  is empty (otherwise 0).
- Monthly, fully rebalanced.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| SMA filter | Strict `>`: price above 200d SMA qualifies; equality fails |
| Zero/NaN vol | Excluded from qualifiers (no division by zero) |
| No qualifiers | 100% BIL |

## 7. Warmup and start of track record

- **Warmup is panel-relative and post-trim:** `run()` strips via
  `strip_until_all_tickers_valid` first; the 200d SMA and 60d vol are
  computed on the trimmed panel.
- `compute_valid_start_date` requires `max(200, 60) + 5 = 205` daily
  observations for each risky asset. In practice VIOV (inception
  Sep 2010) binds → the valid window starts ~mid-2011
  (docstring validation window: 2011-06-30 → 2026-10-12).
- Declared class-level warmup: `min_history_months = 11`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Execution lag — CODE BEHAVIOR (flag, §11):** `run_daily_direct`
  returns B already shifted one trading day (ffill'd monthly weights,
  then `.shift(1)`), and the runner's `_portfolio_returns` applies its
  OWN `.shift(1)`. **Net effect in the library path: T+2 execution.**
  (Pre-Convention-A pattern, same as robustaa/rp3/rpmomentum.)

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period before `run()`), plus
`strip_until_all_tickers_valid` inside `run()`. Does not self-load any
data panel — all prices from the runner's Yahoo panel.

## 10. Reference results (for validation, not for fitting)

Docstring validation (Oct 2026, post Oct-12 weekend month-end signal fix),
**mode not labeled in the docstring** — almost certainly `rp_gold_scv`
(the filter-on variant the scoreboard tracks); re-run per mode before
quoting:

- Ours: **4.02% CAGR / 0.417 Sharpe / −34.04% MaxDD
  (2011-06-30 → 2026-10-12)**.
- Spot checks: Sep 2026 ours −5.85% vs Scoreboard −6.20% ✓;
  YTD 2026 ours −3.69% vs Scoreboard −4.30% (0.6pp gap, was 2.8pp pre-fix).

## 11. Known deviations from the source / write-up

None — "None — fully specified on the card" (docstring). The weekend
month-end signal bug was fixed Oct 12, 2026 (Convention A month-ends,
§3).

## 12. Honest ambiguity flags

1. **Validation mode unlabeled:** the 4.02%/0.417/−34.04% figures do not
   state which mode produced them.
2. **Double execution lag:** the code's internal `.shift(1)` plus the
   runner's `B.shift(1)` gives T+2 in the library path; the standalone
   `__main__` validation double-shifts the same way, so §10 reflects T+2.
3. The docstring's DRAWDOWN ANATOMY (2015-16 whipsaw, 2020 V-recovery)
   is generic trend-filter boilerplate, not measured from this
   strategy's own backtest — treat as illustrative, not observed.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [GLD, VIOV, IEF, BIL]
# (runner pre-trims; run() strips to first all-valid date)
SMA200 = rolling(200).mean() of daily closes      # risky only
VOL60  = rolling(60).std()  of daily pct returns  # risky only
M = last row of P in each calendar month           # last trading days ONLY
for each signal date T in M:
    if use_filter:
        qual = {a : C_a(T) not NaN, SMA200_a(T) not NaN, C_a(T) > SMA200_a(T)}
    else:
        qual = {a : VOL60_a(T) not NaN}
    qual = {a in qual : VOL60_a(T) > 0}
    if qual empty: w[BIL] = 1.0
    else: w_a = (1/VOL60_a) / Σ_q (1/VOL60_q) for a in qual
    assert sum(w) == 1.0 (tol 1e-10)
    emit w for signal date T
# daily: ffill monthly weights, shift 1 trading day (runner shifts once more — §8)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
