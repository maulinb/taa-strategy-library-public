# Implementation Spec — Capitalmind Chase (index trend-following)

**File:** `strategy_capitalmind_chase.py` (class `CapitalmindChase`)
**Source:** Capitalmind (Deepak Shenoy et al., Mumbai), public blog/podcast
descriptions of the Chase strategy, 2021–2023: Podcast #31 ("How trend
following can make buy and hold better" — the 10d/60d MA rule);
"Capitalmind Chase in 2021: Euphoria to despair and back again" (conditional
2x leverage on the upside only); "Whacked by whipsaws in Chase" (Apr 2021).
**Replication status:** LABELED RECONSTRUCTION — the signal rule (10d vs 60d
SMA crossover), the passive+active structure, and the conditional-2x
leverage are public; futures-roll mechanics, vol sizing, and the later
options overlay are not. Every mapping choice (INDA proxy, futures-margin
weight representation, BIL financing) is ours and documented.
**Spec scope:** the `CapitalmindChase` class and both registry modes.

## 1. Modes

| Mode | Leverage k | Bullish (10d > 60d) | Bearish |
|---|---|---|---|
| `chase_2x` | 2.0 | INDA 2.0 / BIL −1.0 (200% long, futures-style) | 100% BIL (fully hedged) |
| `chase_1x` | 1.0 | INDA 1.0 / BIL 0.0 (unlevered long) | 100% BIL |

`chase_2x` is the faithful reconstruction; `chase_1x` is our unlevered
variant for leverage attribution (not theirs). `from_registry` lowercases
the key and raises `ValueError` on unknown modes. Constants: `FAST = 10`,
`SLOW = 60`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| equity | INDA | iShares MSCI India ETF (incepted 2012-02-03); proxies the Nifty 50 futures + Nifty ETF of the original |
| cash | BIL | Financing leg (bullish 2x: −1.0 weight = borrow at BIL) and hedge leg (bearish: 100% BIL) |

The class reads tickers from the mode config (`tickers: {equity, cash}`);
logic never hardcodes literals. The original trades Nifty futures; INDA
tracks MSCI India 25/50, not Nifty 50 — close but not identical.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for INDA and BIL.
- **Panel prep (`_panel`):** the 2-column panel is sorted and
  `dropna(how="any")` — full-history panel, no zero-filling. (This
  row-drop is equivalent to the runner's pre-trim; see §8.)
- **Moving averages:** `ma_fast` = 10-day SMA, `ma_slow` = 60-day SMA of
  INDA closes, both with `min_periods` = full window (no partial windows).
  All inputs at day t use closes ≤ t.

## 4. Signal computation (per trading day t)

1. `bullish(t) = (ma_fast(t) > ma_slow(t))`, strict `>`; NaN comparisons →
   `False` (via `fillna(False)`).
2. Weights at t:
   - Bullish: `w_INDA = k`, `w_BIL = 1 − k` (k = 2.0 → 2.0/−1.0; k = 1.0 →
     1.0/0.0). The 2.0/−1.0 representation is futures-margin style:
     portfolio return = 2·r_INDA − r_BIL (synthetic leverage, BIL as the
     financing rate). Weights sum to 1.0.
   - Bearish: `w_BIL = 1.0` (the active short leg exactly cancels the
     passive long — hedged to zero, never net short).
3. **No signal before the slow MA exists:** rows where `ma_slow` is NaN
   (first 59 trading days) are forced to 0.0 (both legs).

## 5. Portfolio construction (per trading day t)

- Binary state machine: 200% long / hedged (2x mode) or 100% long / cash
  (1x mode). No partial or volatility-scaled positions.
- The short leg is a hedge, never a net short — the strategy refuses to
  bet against India structurally; the asymmetry (2x up, 0x down) is the
  documented philosophy.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Crossover comparison | Strict `ma_fast > ma_slow`; equality (to the tick) → bearish |
| MA warmup | `min_periods` = full window; no signal until 60 valid closes |
| Missing data | `dropna(how="any")` on the 2-col panel — no forward-fill across gaps |

## 7. Gates/filters

None. There is no volatility/chop filter — whipsaws are the documented
enemy ("Whacked by whipsaws", Apr 2021): the 2x sizing doubles the cost
of every false flip.

## 8. Warmup, validity, and start of track record

- **Warmup:** 60 trading days of INDA history (slow MA). No weights before
  that (rows zeroed, not filled).
- **Track record:** `run_daily_direct` starts at the first day with
  non-zero weights (`active[0]`); raises `ValueError` if none. With INDA
  incepted 2012-02-03, the reference start is 2012-04-26 (≈60 trading
  days later).
- **Panel contract:** DEFAULT (runner's `dropna(how="any")` pre-trim is
  benign). Reasoning: `_panel` applies the identical `dropna(how="any")`
  itself, and the 60-day MA warmup is measured panel-relative after the
  drop either way — the runner's pre-trim and the strategy's own panel
  prep converge to the same start. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. The 10d/60d crossover is re-evaluated
  every trading day; the position flips whenever the signal flips
  (whipsaw-prone by design).
- **Signal → execution:** Convention A (fixed Oct 13, 2026) — `B_d[t]`
  carries the signal decided at close t (the old in-code `.ffill().shift(1)`
  was removed because it stacked with the runner's shift into a two-day
  stale signal); the runner's `B.shift(1)` applies the one-day execution
  lag. No lookahead.
- **Between signals:** constant weights (daily frame, forward-filled).

## 10. Worked example (illustrative)

Day t: INDA closes give 10-day SMA = 52.40, 60-day SMA = 51.10 →
bullish. Mode `chase_2x`: `w_INDA = 2.0`, `w_BIL = −1.0` recorded at t,
effective t+1: a +1% INDA day with flat BIL earns ≈ +2.0%. Two weeks later
the 10-day SMA crosses below the 60-day → bearish: `w_BIL = 1.0`,
`w_INDA = 0.0` — fully hedged, earning the BIL return until the next
bullish cross. Mode `chase_1x`: same signals, but bullish = 100% INDA.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by
File column `strategy_capitalmind_chase.py`):

| Mode | Start | End | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|---|
| `chase_2x` | 2012-04-26 | 2026-10-16 | 8.55% | 0.32 | −59.86% |
| `chase_1x` | 2012-04-26 | 2026-10-16 | 6.01% | 0.44 | −35.60% |

The file docstring's older standalone figures (8.12%/−59.01%,
5.81%/−34.93%, 2012-04-30 → 2026-10-09) predate the Oct-13 Convention-A
timing fix; the table above is the reference. Directional checks vs
Capitalmind's published period reviews (2021, 2023) are in the file's
`main()`.

## 12. Known deviations from the source

1. **INDA ETF instead of Nifty futures** — no futures basis/roll; INDA
   tracks MSCI India 25/50, not Nifty 50.
2. **Financing at BIL total return** — the paper-era Indian T-bill/futures
   implied financing differs.
3. **No options overlay** (which Capitalmind later tested).
4. **`chase_1x`** is our unlevered variant, not theirs.
5. **Execution:** T+1 (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily close panel P with columns {INDA, BIL}; leverage k
px = P[[INDA, BIL]] sorted, dropna(how="any")
e = px[INDA]
ma_fast = e.rolling(10, min_periods=10).mean()
ma_slow = e.rolling(60, min_periods=60).mean()
bullish = (ma_fast > ma_slow).fillna(False)
B = zeros(index=px.index, columns=[INDA, BIL])
B.loc[bullish, INDA] = k;  B.loc[bullish, BIL] = 1 - k
B.loc[~bullish, BIL] = 1.0
B.loc[ma_slow.isna()] = 0.0                          # no signal before 60d
first = first index with |B|.sum(axis=1) > 1e-12
B_d = B ffill'd from first onward; X_d = px.pct_change()+1
portfolio daily return: r(d) = Σ_i B_d[i](d-1) × (X_d[i](d) − 1)  # runner shift(1)
```
