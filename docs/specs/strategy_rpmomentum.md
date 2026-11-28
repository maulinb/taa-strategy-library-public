# Implementation Spec — Risk Parity Momentum (Schwoerer / BestFolio)

**File:** `strategy_rpmomentum.py` (class `RiskParityMomentum`)
**Source:** Schwoerer (2026), "Risk Parity Momentum (BestFolio card)" —
BestFolio TAA Scoreboard Sep 2026:
https://bestfolio.app/blog/taa-scoreboard-2026-09
(Risk Parity Momentum, RP+Momentum (QQQ/GLD/TLT): +3.2% Sep, −0.4% YTD,
+2.3% 1Y).
**Replication status:** labeled reconstruction — the strategy's own
BestFolio card was unreachable at build time, so the rule template is
borrowed from the sibling RP Gold+SCV card
(https://bestfolio.app/strategies/schwoerer-rp-gold-scv), which
documents exactly this template (200d SMA filter, 60d rolling vol,
inverse-vol weighting, BIL fallback). The QQQ/GLD/TLT universe and the
"momentum filter" description are confirmed by BestFolio's walk-forward
portfolios post (https://bestfolio.app/blog/walk-forward-portfolios):
"risk parity over QQQ, GLD, TLT with a momentum filter".
**Spec scope:** the `RiskParityMomentum` class and its 2 registry modes
(`rp_momentum`, `rp_momentum_nofilter`). Code shape is identical to
`strategy_rpgoldscv.py`; only the universe differs.

## 1. Modes

| Mode | SMA filter (`use_filter`) | Description |
|---|---|---|
| `rp_momentum` | `True` | 200d SMA trend filter on; inverse-60d-vol among qualifiers; BIL if none qualify |
| `rp_momentum_nofilter` | `False` | No SMA filter; pure inverse-volatility risk parity over all three |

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
| `risky` (universe list, no per-asset roles) | QQQ (Nasdaq-100), GLD (gold), TLT (long Treasuries) |
| `cash` (named role) | BIL (cash fallback when no risky asset qualifies) |

If any of the 4 tickers is missing from the input panel,
`compute_valid_start_date` raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (dividend-/split-adjusted; Yahoo
  `auto_adjust=True`), declared via `DATA_SOURCES`
  (`"yahoo": [BIL, GLD, QQQ, TLT]`).
- **Signal calendar:** month-ends are the last row present in the panel
  within each calendar month (Convention A — last trading days). The code
  comment explicitly forbids `resample("ME")` labels (weekend month-end
  rows inject NaN into the SMA/vol series → spurious 100% BIL; fixed
  Oct 2026).
- 200d SMA and 60d vol computed on **daily** data, sampled at month-ends.

## 4. Signal computation (per signal date T)

**Step 1 — trend filter (filter mode only):**

Qualifying assets = { a ∈ risky :
  C_a(T) not NaN, SMA200_a(T) not NaN, **C_a(T) > SMA200_a(T)** }

Strict `>`; price exactly on the SMA does not qualify. (`nofilter` mode:
qualifiers = all risky assets with a valid vol reading.)

**Step 2 — vol gate (both modes):** drop qualifiers with NaN or
non-positive 60-day daily-return std.

**Step 3 — inverse-volatility weights:**

w_a(T) = (1/σ_a(T)) / Σ_{q ∈ qualifiers} (1/σ_q(T)),
σ = trailing-60-trading-day std of daily returns.

**Step 4 — empty qualifier set:** 100% BIL.

Weights always sum to 1.0 across the 4 tickers on active days
(hard `RuntimeError` otherwise, tolerance 1e-10).

## 5. Portfolio construction (per signal date T)

- Qualifiers get inverse-vol weights; BIL gets 1.0 iff the qualifier set
  is empty (else 0). Monthly, fully rebalanced.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| SMA filter | Strict `>` |
| Zero/NaN vol | Excluded (no division by zero) |
| No qualifiers | 100% BIL |

## 7. Warmup and start of track record

- **Warmup is panel-relative and post-trim:** `run()` strips via
  `strip_until_all_tickers_valid` first; the 200d SMA and 60d vol windows
  are measured on the trimmed panel.
- `compute_valid_start_date` requires `max(200, 60) + 5 = 205` daily
  observations per risky asset. All three risky assets predate BIL, so
  BIL (inception May 2007) binds → valid start ~March 2008
  (docstring validation window: 2008-03-20 → 2026-10-12).
- Declared class-level warmup: `min_history_months = 11`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly.
- **Execution lag — CODE BEHAVIOR (flag, §11):** `run_daily_direct`
  returns B already shifted one trading day (`.shift(1)` after ffill),
  and the runner's `_portfolio_returns` applies its OWN `.shift(1)`.
  **Net effect in the library path: T+2 execution** (pre-Convention-A
  pattern).

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period before `run()`), plus
`strip_until_all_tickers_valid` inside `run()`. Does not self-load any
data panel.

## 10. Reference results (for validation, not for fitting)

Docstring validation (Oct 2026, post Oct-12 weekend month-end signal
fix), **mode not labeled in the docstring** — almost certainly
`rp_momentum` (the filter-on variant); re-run per mode before quoting:

- Ours: **11.52% CAGR / 0.911 Sharpe / −22.01% MaxDD
  (2008-03-20 → 2026-10-12)**.
- Spot checks: Sep 2026 ours +3.32% vs Scoreboard +3.20% ✓;
  YTD 2026 ours −1.07% vs Scoreboard −0.40% (0.7pp gap; the pre-fix
  +8.7pp gap is EXPLAINED by the weekend month-end bug).

## 11. Known deviations from the source / write-up

The card was unreachable at build: the 200d-SMA / 60d-vol / inverse-vol /
BIL-fallback rule template is **borrowed from the sibling RP Gold+SCV
card** (assumption, labeled in the docstring and registry citations).

## 12. Honest ambiguity flags

1. **Validation mode unlabeled:** the 11.52%/0.911/−22.01% figures do not
   state which mode produced them.
2. **Double execution lag:** internal `.shift(1)` plus the runner's
   `B.shift(1)` gives T+2 in the library path; the standalone `__main__`
   validation double-shifts identically, so §10 reflects T+2.
3. The docstring's DRAWDOWN ANATOMY is generic trend-filter boilerplate
   (2015-16 whipsaw, 2020 V-recovery), not measured from this strategy's
   backtest — illustrative only.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for [QQQ, GLD, TLT, BIL]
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
