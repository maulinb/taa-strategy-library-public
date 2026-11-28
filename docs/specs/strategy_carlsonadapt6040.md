# Implementation Spec — Carlson Adaptive 60/40

**File:** `strategy_carlsonadapt6040.py` (class `CarlsonAdaptive6040`)
**Source:** Tom Carlson (2025/26); construction rules per the
portfoliooptimizer.io review, Sep 2026
(https://portfoliooptimizer.io/blog/tom-carlson-adaptive-60-40-portfolio-momentum-based-selection-of-stock-diversifiers/).
**Replication status:** labeled reconstruction from the review's stated
construction rules (no code published by Carlson; the review is the primary
source).
**Spec scope:** the `CarlsonAdaptive6040` class and its single registry mode.

## 1. Modes

| Mode | Equity leg | Defensive sleeve | Lookbacks | Weights |
|---|---|---|---|---|
| `carlson_adaptive6040` | 60% SPY (static) | 40% in the single best of TLT / GLD / DBC | [1, 3, 6, 12] months | 0.60 / 0.40 |

`MODE_REGISTRY = CARLSON_ADAPTIVE6040_REGISTRY`. `from_registry` lowercases
the key and raises `ValueError` on unknown modes. `min_history_months=12`.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| equity | SPY (static 60% anchor — never adaptive) |
| bond | TLT (defensive candidate) |
| gold | GLD (defensive candidate) |
| commodity | DBC (defensive candidate) |

`investable = [SPY, TLT, GLD, DBC]`. The class reads tickers from
`self.config["tickers"]` (per-algorithm ticker roles), never literals.
`PRICE_TYPE = "absolute"`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 4 tickers.
- **Month-end closes:** `groupby(index.to_period("M")).tail(1)` — last
  trading day of each month.
- **Composite momentum** (`_composite_momentum`): for each defensive ticker,
  `score = mean over m ∈ {1,3,6,12} of (P_T / P_{T−m} − 1)` — the
  equal-weighted average of absolute total returns over 1/3/6/12 months
  (Keller-style 13612 composite). Computed on the defensive tickers only;
  all inputs use prices ≤ T.

## 4. Signal computation (per signal date T = month-end)

1. Compute the 13612 composite score for TLT, GLD, DBC at T (drop NaN).
2. **Winner-take-all:** `best = idxmax(score)` — the single highest-scoring
   defensive asset. If the score row is entirely empty (no valid scores),
   fall back to the first defensive ticker (TLT).
3. **Vanilla version: no absolute-momentum filter** — the winner is held
   even if its score is negative (merely the least-bad of the three);
   Carlson's separate "Defense First" framework adds a gate, which is NOT
   implemented here.
4. Weights: `w_SPY = 0.60`, `w_best = 0.40`, others 0. Row sums are
   asserted = 1.0 within `1e-10`, else `RuntimeError`.

## 5. Portfolio construction (per signal date T)

- Static 60% SPY anchor + 40% in exactly one defensive asset (never a
  blend). Fully invested, long-only, monthly rebalanced.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Best-defensive ties | `idxmax` — first occurrence in column order (TLT, GLD, DBC) wins exact ties |
| All-NaN score row | Fall back to the first defensive ticker (TLT) |
| Negative best score | Held anyway (no absolute-momentum gate in the vanilla version) |

## 7. Gates/filters

None in the vanilla version. (The review notes this explicitly: the
sleeve will hold a diversifier in a grinding downtrend if it is merely
the least-bad of the three.)

## 8. Warmup, validity, and start of track record

- **Warmup:** 13 valid month-end closes per asset
  (`compute_valid_start_date`: `need = max(lookbacks) + 1 = 13`; takes the
  max across the 4 tickers — DBC, incepted 2006-02-03, binds in the
  reference run → valid start ≈ 2007-02-28).
- **Track record:** `run_daily_direct` starts the daily panel at the valid
  start date; monthly weights are forward-filled to daily; active rows are
  asserted to sum to 1.0 within `1e-10`.
- **Panel contract:** DEFAULT (runner's `dropna(how="any")` pre-trim is
  benign). Reasoning: `run()` applies `strip_until_all_tickers_valid` on
  the mode's own 4 tickers and `compute_valid_start_date` enforces the
  13-month warmup — the runner's pre-trim converges to the same start, and
  the 12-month composite is measured panel-relative after the strip either
  way. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end. The full 40% sleeve is
  re-decided every month (winner-take-all rotation).
- **Signal → execution:** Convention A — monthly weights are decision-date
  weights; the runner's `B.shift(1)` makes them effective the next trading
  day. No lookahead.
- **Between signals:** weights held constant (forward-filled daily).

## 10. Worked example (illustrative)

At month-end T: composite scores TLT +2.1%, GLD +5.4%, DBC −1.2% →
best = GLD. Weights: SPY 60%, GLD 40%, TLT/DBC 0%. Effective next trading
day, held all month. Next month-end: scores TLT +6.8%, GLD +1.1%,
DBC +3.3% → best = TLT; the sleeve rotates 40% GLD → 40% TLT. Note the
vanilla rule holds the winner even when all three scores are negative.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_carlsonadapt6040.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `carlson_adaptive6040` | 2007-02-28 | 2026-10-16 | 12.77% | 0.97 | −35.33% |

Published (review, Feb 1989 → Aug 2026, proxy chains for TLT/GLD/DBC,
monthly): 12.3% CAGR / 10.7% vol / 1.14 Sharpe / −31.2% MaxDD. The review's
window uses proxies back to 1989 (secular bond bull market); ours uses real
ETF data only (DBC-constrained). Same-window static 60/40 (SPY/TLT):
8.59% / 0.69 / −29.92% — the adaptive sleeve beats static 60/40 by +4.2pp
CAGR / +0.16 Sharpe on the same window (see file `main()`). Sharpe figures
are no-rf (library convention).

## 12. Known deviations from the source

1. **Window:** real-ETF data only (from 2007); the review's 1989 start uses
   proxy chains we do not replicate.
2. **Execution:** T+1 (library no-lookahead convention); the review is
   monthly.
3. None vs the review's stated construction rules (winner-take-all 40%,
   13612 composite, no absolute-momentum filter, monthly).

## 13. Pseudocode

```
INPUT: daily close panel P with columns {SPY, TLT, GLD, DBC}
Pm = last trading day close of each calendar month in P
for each defensive c in {TLT, GLD, DBC}:
    score[c] = mean over m in {1,3,6,12} of (Pm[c]/Pm[c].shift(m) − 1)
B = zeros(index=Pm.index, columns=[SPY,TLT,GLD,DBC])
for each month-end T in Pm.index:
    row = score.loc[T].dropna()
    best = row.idxmax() if row not empty else TLT
    B.loc[T, SPY] = 0.60;  B.loc[T, best] = 0.40
assert all rows sum to 1.0 (tol 1e-10)
start = max over tickers of (13th valid month-end)
B_d = B ffill'd to daily from start onward; X_d = P.pct_change()+1
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (X_d[i](d) − 1)  # runner shift(1)
```
