# Implementation Spec — WDPPO (Weekly-and-Daily PPO) Rotation Signal

**File:** `strategy_wdppo.py` (class `WDPPO`)
**Source:** strategy spec at https://github.com/vipvipvip/
swingtraderandoptimizer (FINDINGS.md). Note: FINDINGS.md was not
directly reachable at build time (HTTP 404 on the raw path); the rule
follows the formula given in the build task, which quotes FINDINGS.md
verbatim.
**Replication status:** FAITHFUL PORT of the stated rule.
**Spec scope:** both registry modes, `wdppo_spy` and `wdppo_rotation`.

## 1. Modes

| Mode | Universe | Rule |
|---|---|---|
| `wdppo_spy` | SPY | 100% SPY when SPY's PPO > 0, else 100% BIL |
| `wdppo_rotation` | SPY, QQQ, IWM, DIA, EFA, EEM | Rank the 6 ETFs by PPO; hold up to the top 3 with PPO > 0, equal-weighted; unfilled slots sit in BIL |

The rotation mode's "hold top 3 when PPO > 0" is the file's documented
interpretation of the source phrasing.

## 2. Universe (exact tickers and roles)

- `wdppo_spy`: tickers `{"equity": "SPY", "cash": "BIL"}`,
  `universe = ["SPY"]`, `top_n = 1`.
- `wdppo_rotation`: tickers `{"equity": "SPY", "cash": "BIL",
  "universe": ROTATION_UNIVERSE}`, `universe = ["SPY", "QQQ", "IWM",
  "DIA", "EFA", "EEM"]` (`ROTATION_UNIVERSE`), `top_n = 3`.
- Roles are per-algorithm (read from config in `from_registry`).
- `investable` = `universe + [cash]` (set in `_compute_monthly_weights`).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes. When the runner supplies `prices_daily` it
  is used; otherwise `_load_prices()` reads `data/taa_prices.csv`,
  drops weekend rows (`weekday < 5`), and requires the universe +
  cash columns (missing → `ValueError`).
- **Weekly closes:** last trading-day close of each calendar week
  (`daily.resample("W").last()`).
- **PPO formula** (per FINDINGS.md, percent units):
  `WeeklyAndDailyPPO = (EMA60wk − EMA130wk)/EMA130wk × 100
  + (EMA12d − EMA26d)/EMA130wk × 100`
  - Weekly EMAs: `ewm(span=60/130, adjust=True)` on weekly closes.
  - Daily EMAs: `ewm(span=12/26, adjust=True)` on daily closes.
  - **CODE CHOICE:** `adjust=True` throughout (not the recursive
    `adjust=False` form); document as the code's behavior.
  - **Warmup:** `WK_WARMUP = 130` — the weekly EMAs are masked until
    130 weekly closes exist (`valid_wk = cumsum(notna) >= 130`); PPO is
    NaN before that.
  - **No lookahead:** weekly EMAs are reindexed to daily dates with
    `ffill`, so each daily date sees only the most recent COMPLETED
    week's values.
- **Signal calendar:** actual last trading day of each calendar month
  (`groupby(to_period("M")).tail(1)` on the panel). For each month-end,
  `d = last panel date ≤ month-end` (the month-end itself), and
  `PPO(t).loc[d]` is read; non-finite → ticker skipped that month.

## 4. Signal computation (per month-end T, date d = last panel date ≤ T)

- Compute PPO per universe ticker; keep finite values.
- `qualifying` = tickers with PPO > 0 (strict), sorted by PPO
  descending, first `top_n`.
- If none qualify → 100% BIL (cash).
- If some qualify: equal weight `1/len(qualifying)` each; in rotation
  mode (`top_n > 1`) with fewer than 3 qualifiers, the remainder goes
  to BIL (`BIL = 1 − w×len(qualifying)`). Single-ticker mode is 100% or
  0%.
- **No absolute-momentum gate beyond PPO > 0**; binary 0/1 — no
  scaling, no partial exposure.
- Weight invariant: every ACTIVE month-end row sums to 1.0 (asserted
  within 1e-10, else `RuntimeError`).

## 5. Portfolio construction

- Monthly target frame `B` on month-ends; trimmed to start at the first
  active month-end, then `reindex(all month-ends).ffill().fillna(0)`.
- Columns: universe + cash.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| PPO == 0 | Strict `> 0` → BIL |
| PPO ranking ties | Python `sorted` (stable; ties keep universe order) |
| Non-finite PPO | Ticker skipped for that month |
| `< top_n` qualifiers | Unfilled slots → BIL (rotation mode) |

## 7. Warmup, validity, and start of track record

- `min_history_months = 12` (constructor).
- Effective warmup: 130 weekly closes (~2.5 years) before EMA130wk is
  trusted; earlier month-ends produce no signal (rows stay 0, then the
  frame is trimmed to the first active month-end).
- The returned track record starts at the first active month-end.
- `PRICE_TYPE = "absolute"`.

## 8. Rebalance schedule and execution timing

- **Monthly** rebalance on actual last trading days; fully rebalanced
  each month.
- **Convention A:** `run_daily_direct` forward-fills monthly weights to
  daily with NO internal shift (`B_m.reindex(px.index).ffill()`); the
  runner's `B.shift(1)` applies the one-day execution lag. (The
  docstring's "monthly month-end signals / next-open execution" is the
  library's monthly convention phrased loosely; the code implements
  decision-at-close with the runner's t+1 lag.)
- The file's own `main()` computes stats with `res.B.shift(1)` —
  consistent with Convention A. `main()` writes
  `data/wdppo_validation.csv`.

## 9. Panel contract

- **Runner default** — no `prepare_panel` override. Uses the runner's
  `prices_daily` when supplied; otherwise self-loads
  `data/taa_prices.csv`.
- `DATA_SOURCES`: yahoo BIL, DIA, EEM, EFA, IWM, QQQ, SPY; csv
  taa_prices.csv, wdppo_validation.csv.

## 10. Worked example

Rotation mode at month-end T: PPOs — SPY +2.1, QQQ +5.4, IWM −1.2,
DIA +0.8, EFA −0.5, EEM +3.3. Qualifiers (PPO > 0): QQQ, EEM, SPY
(top 3 by value) → 1/3 each ≈ 33.33%; DIA's +0.8 misses the cut.
If only QQQ and EEM were positive → 50% each... **no**: equal weight
over qualifiers = 1/2 each, and the unfilled third slot → BIL gets
`1 − 2/2 = 0`? Recompute: `w = 1/2`, BIL = `1 − 0.5×2 = 0`. BIL gets
weight only when `len(qualifying) < top_n`: with 2 qualifiers of 3
slots, `w = 1/2`, BIL = `1 − 1.0 = 0.0`. (The slot math is per-weight,
not per-slot: BIL fills only if `w×len < 1`, which with `w =
1/len(qualifying)` is always exactly 1.0 — so **the BIL-fill branch is
dead code as written**: qualifying weights always sum to 1.0. Flagged
as a code quirk: with 1 qualifier, `w = 1.0` and BIL = 0, contrary to
the docstring's "unfilled slots sit in BIL".) In practice, then:
qualifiers split 100% equally; zero qualifiers → 100% BIL.

## 11. Reference results (for validation, not for fitting)

Observed (2026-10-14, in-file):
- 2020 COVID crash (`wdppo_spy`): MaxDD −33.72% troughing 2020-03-23;
  full-year 2020 +17.5%. SPY PPO was +6.04 at Feb-29 and still +1.46 at
  Mar-31 — the weekly EMAs never flipped; the strategy rode SPY down
  and reaped the rebound fully long ("the predicted slow-signal
  failure, exactly as theorized").
- 2008 GFC: `wdppo_spy` −17.4% calendar-2008 (PPO −5.05 by Dec-08 —
  exited mid-crisis); `wdppo_rotation` −38.3% calendar-2008, MaxDD
  −54.47% troughing 2008-10-27.
- Full stats: `data/wdppo_validation.csv` (written by `__main__`).

## 12. Known deviations from the source

1. Monthly month-end signals (library convention) vs the source repo's
   intraday/minutely swing system.
2. Weekly-EMA warmup (≥ 130 weekly closes) — documented choice.
3. No transaction costs (library convention).
4. EWM uses `adjust=True` (code choice; the source formula does not
   specify the recursion form).
5. **Code quirk:** the rotation mode's "unfilled slots sit in BIL"
   branch is unreachable — equal weights over qualifiers always sum to
   1.0, so 1–2 qualifiers still split 100% among themselves. The
   docstring overstates the cash behavior.

## 13. Pseudocode

```
INPUT: daily closes P (universe + BIL; runner panel or taa_prices.csv, weekends dropped)
for each universe ticker t:
    wk = P[t].resample("W").last()
    ew60/ew130 = ewm(span=60/130, adjust=True) on wk, masked until 130 weekly closes
    ed12/ed26  = ewm(span=12/26, adjust=True) on daily P[t]
    PPO[t] = ((ew60-ew130)/ew130 + (ed12-ed26)/ew130)*100   # weekly EMAs ffill'd to daily
M = actual last trading day of each month
for T in M (from first active):
    d = last panel date <= T
    qualifying = top min(top_n) tickers with finite PPO[d] > 0, desc
    w = 1/len(qualifying) each if any else 100% BIL
    # (BIL top-up branch is dead code: weights already sum to 1)
DAILY: ffill monthly targets; runner applies t+1 execution lag
```
