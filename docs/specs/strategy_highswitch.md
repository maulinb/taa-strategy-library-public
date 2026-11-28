# Implementation Spec — Faber's 12-Month High Switch (BestFolio card)

**File:** `strategy_highswitch.py` (class `FaberHighSwitch`)
**Source:** Meb Faber (2019) via the BestFolio strategy card
(bestfolio.app/strategies/faber-12m-high); Dynamic Bond rationale from
Faber's "Where is the Yield?!" (mebfaber.com). Card verified Oct 9, 2026.
**Replication status:** verified replication (docstring: "fully specified
on the card, no assumptions"; Dynamic Bond primary variant).
**Spec scope:** the `FaberHighSwitch` class and its single registry mode
`faberhigh_dynamic_bond`.

## 1. Modes

| Mode | Rule |
|---|---|
| `faberhigh_dynamic_bond` | Each of 5 risky assets within 5% of its 252d high → 20% each; remainder → IEF if IEF passes the same test, else BIL |

## 2. Universe (exact tickers and roles)

- **Risky assets** (`risky_assets`, a ticker-list universe, not roles):
  `["SPY", "EFA", "VNQ", "PDBC", "IEF"]` — US equity, intl equity,
  REITs, commodities, bonds.
- **Ticker roles:** `tickers = {"bond": "IEF", "cash": "BIL"}`.
- `self.investable` = sorted union = `[BIL, EFA, IEF, PDBC, SPY, VNQ]`.
- If any required asset is missing from the input panel, the code raises
  `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes.
- **Signal calendar:** month-ends = actual last trading day of each
  calendar month **derived from the price index itself**
  (`groupby(index.to_period("M")).tail(1)`), never calendar month-end
  labels.
- **12-month high:** trailing **252-trading-day** rolling max of daily
  closes, `min_periods=252` (no partial windows — a month-end without
  252 prior closes gets no signal).
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `Algo.prepare_panel` — the runner applies the **default trim** (common
  valid period). `run()` additionally calls
  `self.strip_until_all_tickers_valid(S)`. The 252-day rolling high is
  computed on the trimmed panel; an extra internal gate,
  `compute_valid_start_date`, requires **252 + 21** daily observations
  per asset (raising `ValueError` otherwise) and the track record starts
  at the latest 252nd observation across assets.

## 4. Signal computation (per month-end T)

Constants: `lookback_days = 252`, `threshold = 0.95`, slice = 1/5 = 20%.

**Step 1 — 12m-high test (per risky asset a):**
`pass_a(T)` iff `close_a(T) ≥ 0.95 × max(close_a over prior 252 trading days)`.
Note the window is the trailing 252 closes (`.rolling(252)` evaluated at
T, i.e. including T's close — the rolling max ending at T), min 252
valid observations.

**Step 2 — allocation:** each passing asset gets `slice_w = 1/5`.
Non-passing assets get 0.

**Step 3 — remainder (Dynamic Bond):** `remainder = 1 − 0.2 × (#passing)`.
The same 95%-of-12m-high test is applied to IEF: if IEF passes,
the remainder goes to IEF; otherwise to BIL (cash).
(Edge case: IEF is both a risky asset and the bond test asset — if IEF
passes it already holds 20% and can also receive the remainder.)

**Step 4 — weight-sum invariant:** every month-end row must sum to
exactly 1.0 (checked to 1e-10; violation is a `RuntimeError`, never a
silent renormalize). Pre-warmup month-ends (all-NaN `passes` rows) are
dropped via `B.loc[B.sum(axis=1) > 1e-12]`.

## 5. Portfolio construction

- Target weights per month-end as in §4; forward-filled onto the daily
  index and held constant between month-ends.
- Long-only; weights sum to 1.0 on every live month-end (verified
  1e-10); the daily frame re-checks the invariant on active days.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Nearness test | `close ≥ 0.95 × 252d-high` (≥, so exactly at 95% passes) |
| IEF dynamic-bond test | Same test on IEF: pass → remainder to IEF; fail → remainder to BIL |
| Missing `passes` row (pre-warmup) | Month-end skipped; row stays NaN, dropped |
| NaN in a single asset's `passes` value | `.dropna()` on the row — asset not counted as held |

## 7. Warmup, validity, and start of track record

- Each asset needs **252 trading days** before its first test; the
  engine requires **252 + 21** observations per asset or raises.
- Track record starts at the latest 252nd valid observation across all
  6 assets. With PDBC starting Nov 2014, the live window is
  2015-11-09 → present (this bounds the backtest, per the card's own
  caveat).
- `min_history_months=13` is set in the constructor; the binding gate
  is the 252-day high window.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly; fully rebalanced every month on the signal
  schedule whether or not positions changed.
- **Signal → execution:** Repo Convention A — B[t] = weights decided
  at close t; the runner applies the single execution shift (T+1).
  The old internal extra shift was removed Oct 2026; no double-shift.
- Between signals: weights held constant daily; no intra-month trading.

## 9. Costs

- **None modeled.** Figures are gross.

## 10. Reference results (for validation, not for fitting)

- File docstring: **4.7% CAGR / 0.74 Sharpe / −8.17% MaxDD**
  (2015-11-09 → 2026-10-08).
- ⚠️ **Ambiguity for the reviewer:** `data/paper_algorithm_map.csv`
  row 62 lists "?/0.69/? (2015-11-09→2026-10-08)" — CAGR and MaxDD are
  unknown there and its Sharpe (0.69) disagrees with the docstring's
  0.74. Use the docstring's figures provisionally; re-run before
  quoting either.

## 11. Known deviations from the source

None — the card fully specifies the Dynamic Bond variant (docstring:
"Our deviations: None"). Library conventions only: next-day execution,
adjusted closes.

## 12. Pseudocode

```
INPUT: daily adjusted closes P for [BIL, EFA, IEF, PDBC, SPY, VNQ] (runner-trimmed to common valid period)
hi_a(T) = max(P_a over 252 trading days ending at T)   # min_periods=252
M = actual last trading day of each calendar month
for each month-end T in M (T ≥ each asset's 252nd observation):
    held = [a in [SPY,EFA,VNQ,PDBC,IEF] : P_a(T) ≥ 0.95 × hi_a(T)]
    w[a] = 0.20 for a in held; 0 otherwise
    rem = 1 − 0.20 × |held|
    w[IEF] += rem  if IEF passed its own test else w[BIL] += rem
    assert sum(w) == 1.0 (1e-10)
    emit w as decided-at-close-T weights (runner applies T+1)
forward-fill monthly weights onto the daily index
```
