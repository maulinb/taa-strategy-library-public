# Implementation Spec — Faber 12-Month-High Switch (Donchian trend filter)

**File:** `strategy_faber12mhigh.py` (class `Faber12mHigh`)
**Source:** Meb Faber, "What is the Safest Investment Asset?" (SSRN
abstract_id=5271323, posted May 2025, written Feb 2024); Meb Faber Research
Ep. 493 and Ep. 452 discussions of the 12-month-breakout variant.
**Replication status:** faithful to the paper's rule — no published performance
numbers exist in the cited sources (abstract gives none), so figures are
reported standalone.
**Spec scope:** both registry modes of `Faber12mHigh`.
**DEPRECATION (Oct 14, 2026):** this file is superseded by
`strategy_faber_nearhigh.py`, which implements the identical 5%-band near-high
rule from the same paper and additionally carries an all-time-high variant.
Differences vs the kept file: cash ticker BIL here vs SHY there; universe uses
AGG (bonds) here vs GLD (gold) there. Retained for backtest-history continuity
per repo policy; new work belongs in the nearhigh file.

## 1. Modes

| Mode | Rule |
|---|---|
| `faber12m_base` | Strict breakout filter; 100% BIL if no asset passes (`cash_when_none=True`) |
| `faber12m_nocash` | Same filter; if no asset passes, hold all five equal-weight (1/5 each) (`cash_when_none=False`) — isolates the cash-switch contribution |

Both modes share universe, signal, and weighting; they differ only in the
no-qualifier fallback.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `us_equity` | SPY |
| `intl_equity` | EFA |
| `bonds` | AGG |
| `reits` | VNQ |
| `commodities` | DBC |
| `cash` | BIL |

Universe = the 5 risk assets; investable = universe + BIL. Roles come from each
mode's `tickers` dict; logic never uses ticker literals. Note the deviation
from the paper's tested set (US stocks, foreign equities, commodities, REITs,
gold): this implementation ADDS bonds (AGG) and DROPS gold — a documented
diversified-universe choice (assumption A2). If any of the 6 tickers is missing
from the input panel, the implementation raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** the **actual last trading day of each calendar month**
  (last observed daily row within each calendar month — NOT `resample("ME")`).
- **Trailing high (Donchian upper band):** for each universe asset,
  `px.rolling(lookback_days, min_periods=lookback_days).max().shift(1)` with
  `lookback_days = 252` — the trailing 252-trading-day high **excluding the
  signal day's own close** (pure Donchian reading, assumption A4). Warmup:
  rows where the trailing high is not computable are masked to NaN so they
  emit no position.
- **Signal:** hold asset i iff
  `close_M(i) / trailing_252d_high(i) >= 0.95`
  (within 5% of the trailing 12-month high — Faber's 5% tolerance band,
  assumption A1; `252 trading days = 12 months` is assumption A3). NaN
  comparisons yield False and are restored to NaN via the mask, so warmup
  months emit no position.

## 4. Signal computation (per signal date T)

1. Compute the boolean hold-signal frame: True = asset within 5% of its
   trailing 252-trading-day high; False = to cash; NaN row = insufficient
   history.
2. If any asset's signal is NaN on T → skip T (no position emitted; the daily
   track record has no weights until all five signals are computable).
3. `holders` = assets with True. If non-empty: each holder gets
   `1/len(holders)`.
4. If no holders:
   - `faber12m_base`: 100% BIL.
   - `faber12m_nocash`: all five universe assets at 1/5 each.
5. Monthly weights must sum to 1.0 (verified to 1e-10 on non-zero rows;
   violation is a hard `RuntimeError`).

## 5. Portfolio construction (per signal date T)

- **Risk sleeve:** equal-weight among qualifying assets (1/n_holders).
- **Cash leg:** BIL receives 100% when no asset qualifies (base mode only).
- Weights sum to exactly 1.0 on every live signal date.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Near-high gate | `close / trailing_high >= 0.95` (boundary inclusive) |
| No qualifier | base → 100% BIL; nocash → 1/5 each |
| Warmup | NaN signals → zero weights (no position) |

## 7. Warmup, validity, and start of track record

- **Warmup is intended to be panel-absolute, not trim-relative:** monthly
  signals are computed on the FULL price frame (`_compute_monthly_weights`
  runs before `strip_until_all_tickers_valid` in `run_daily_direct`); the
  daily execution frame is stripped to all-tickers-valid separately.
- `compute_valid_start_date` = max(first month-end with a computable
  (non-warmup) signal, first valid BIL date). BIL starts 2007-05-30, which
  binds (the 252-day signal is computable from ~1994 on SPY history).
- Class-level `min_history_months = 13`.
- **Panel contract — FLAGGED, see §10:** the code is written
  compute-on-full-then-strip (comments: "Monthly signals are computed on the
  FULL frame so the 252-day lookback is not cut off by the strip below").
  For the code's intended behavior, the runner must hand this strategy the
  **FULL untrimmed panel** — i.e. the class MUST override `prepare_panel` to
  return the panel as-is (the PAA pattern). **The override is currently
  missing.** Under the runner's default `prepare_panel` (trim to common valid
  period, BIL-bound at 2007-05-30), the trailing 252-day high restarts at the
  trim date and the first live signal shifts ~252 trading days later
  (≈ 2008-05-30 instead of 2007-05-30) — the same class of silent warmup
  restart the panel-contract hook was built to prevent. **Reviewer action
  required:** either add the `prepare_panel` override, or formally accept the
  trim-path behavior (first live signal ≈ 2008-05-30) and record it as the
  reference.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; fully rebalanced every month-end.
- **Signal → execution:** the signal computed from month-end T's close is
  applied from the **next trading day** (T+1) — no lookahead. The file
  returns decision-date-aligned B (Convention A) — the internal
  `.shift(1)` in `run_daily_direct` was removed 2026-11-14 (Pattern-B
  double-lag fix, cf. #81/PR #83); the runner's single `B.shift(1)`
  supplies the one-day lag. Previously the file pre-shifted AND the
  runner shifted again (T+2 under the runner). The "reviewer action
  required" flag is resolved by this fix.
- **Between signals:** target weights held constant (forward-filled) until the
  next signal. No intra-month trading.
- **Costs:** none modeled.

## 9. Worked example

At month-end T, trailing-252d highs and closes:

| Asset | Close | Trailing 252d high (excl. T) | Close/High | ≥ 0.95? |
|---|---|---|---|---|
| SPY | 410 | 420 | 0.976 | hold |
| EFA | 68 | 75 | 0.907 | → cash |
| AGG | 99 | 101 | 0.980 | hold |
| VNQ | 88 | 95 | 0.926 | → cash |
| DBC | 24 | 24.5 | 0.980 | hold |

Holders: SPY, AGG, DBC → 1/3 each. Base mode has no fallback branch here;
if none held, base → 100% BIL, nocash → 1/5 each of the five.

## 10. Reference results (for validation, not for fitting)

- No headline CAGR/Sharpe/MaxDD recorded in the file — the docstring states
  "Validation: no published performance numbers exist in the cited sources —
  our CAGR/Sharpe/MaxDD are reported standalone", but no figures are on file
  vs the paper [needs review]. Post-fix runner trial 2026-11-14 (data asof
  2026-11-13): faber12m_base 6.31% / 0.69 / −16.48% (was 5.29% / 0.58 /
  −16.89%), faber12m_nocash 5.96% / 0.57 / −27.66% (was 4.58% / 0.43 /
  −28.41%). Standalone full panel (2007-05-31 → 2026-11-14): base 7.50% /
  0.88 / −16.48%, nocash 6.65% / 0.70 / −27.66%. Observed episodes
  (post-fix, base mode, from DRAWDOWN ANATOMY): 2008 (−16.5%, peak
  2008-07-02 → trough 2008-10-10, 50% DBC / 50% AGG at the peak);
  COVID (−15.8%, 2020-02-14 → 2020-03-18); 2022-23 (−14.5%,
  2022-06-09 → 2023-02-24, 100% DBC at the peak); 2011 (−13.8%,
  2011-04-29 → 2011-08-08). The pre-fix episode list (2021-22 −18.0%,
  Mar-2022 −13.1%, 2013-14 −10.3%, 2008 +1.2% / −2.0%) is contradicted
  by the measured curve and is removed from the docstring.

## 11. Known deviations from the source

1. **Universe:** adds AGG (bonds), drops gold vs the paper's tested set.
2. **Trailing-high convention:** excludes the signal day's close (pure
   Donchian reading) — assumption A4.
3. **252 trading days = 12 months** — assumption A3.
4. **`faber12m_nocash`** is a library diagnostic mode, not in the paper.
5. **Execution:** month-end signal applied from the next trading day
   (library no-lookahead convention); the paper's frequency/timing is
   described qualitatively. The §8 double-lag was fixed 2026-11-14
   (Convention A).

## 12. Pseudocode

```
INPUT: daily adjusted-close panel P for SPY, EFA, AGG, VNQ, DBC, BIL
       (FULL panel — see §7 panel-contract flag)
M = actual last trading day of each calendar month in P
for each signal date T in M (chronological):
    for each universe asset i:
        H[i] = max daily close over the 252 trading days strictly before T
        # (rolling(252, min_periods=252).max().shift(1)); NaN if < 252 days
    if any H[i] is NaN:  emit zero weights; continue        # warmup
    holders = [i : close_i(T) / H[i] >= 0.95]
    if holders:            w[i] = 1/len(holders) for i in holders
    elif mode == base:     w[BIL] = 1.0
    else:                  w[i] = 1/5 for all five universe assets
    assert sum(w) == 1.0  (tolerance 1e-10)
    emit w for signal date T
# Trim AFTER signal computation:
S = max(first computable signal date, first valid BIL date)   # ≈ 2007-05-30
daily track record = stripped all-tickers-valid frame from S;
monthly weights forward-filled, decision-date aligned (Convention A —
the internal .shift(1) was removed 2026-11-14; the runner's B.shift(1)
supplies the one-day lag — see §8)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
