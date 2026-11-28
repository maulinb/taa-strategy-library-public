# Implementation Spec — Golden Cross Rotation (goldencross)

**File:** `strategy_goldencross.py` (class `GoldenCross`)
**Source:** practitioner literature — no single canonical paper. The golden
cross (50d MA crossing above 200d MA) is the standard long-term
trend-following signal (Murphy, "Technical Analysis of the Financial
Markets", 1999; Siegel's survey of trend signals). This file implements the
classic single-stock rotation: hold S&P 500 members while their 50d MA
exceeds their 200d MA.
**Replication status:** ORIGINAL RESEARCH / community spec — a faithful
implementation of the textbook rule, not a replication of a specific
published backtest. No published composite number is claimed.
**Spec scope:** the single mode `goldencross_50_200` in
`GOLDENCROSS_MODE_REGISTRY` (with top-level `MODE_REGISTRY` alias).
⚠️ DE-FACTO SELF-LOADING (reviewer flag, §8): `run(S)` **ignores the
runner's panel entirely** — it loads the S&P 500 PIT price panel and BIL
itself — but the class does NOT declare `SELF_LOADING=True` (nor
`PIT_MANAGED_UNIVERSE=True`).

## 1. Modes

| Mode | Index | Fast MA | Slow MA | Selection | Cash |
|---|---|---|---|---|---|
| `goldencross_50_200` | sp500 (PIT membership) | 50d | 200d | 50d MA > 200d MA, equal-weight all qualifiers | 100% BIL when zero qualify |

## 2. Universe (exact tickers and roles)

Per-mode `"tickers"` dict: `{"cash": "BIL"}` — only the cash role is
declared. The equity universe is the **point-in-time S&P 500 membership**
(`data.investable_universe.members_on("sp500", date)`), priced from the
shared PIT panel (`main_plus_pit_panel(sp500_prices.parquet,
sp500_pit_prices.parquet)` — the same panel as `strategy_stockmom.py` /
`strategy_minervini.py`). No survivorship bias by construction.

DATA_SOURCES declares yahoo: BIL; parquet: sp500_pit_prices.parquet,
sp500_prices.parquet; csv: goldencross_validation.csv, taa_prices.csv.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes. Loaded by the strategy itself via
  `load_stock_panel()` = `main_plus_pit_panel(ensure_cache("sp500_prices.parquet"),
  ensure_cache("sp500_pit_prices.parquet"))`; the cash leg (BIL) is read
  from `data/taa_prices.csv` when called standalone (`run(None)`), or from
  the passed `prices_daily` frame otherwise. **The runner's panel S is
  ignored** (`run()` calls `run_daily_direct(None)`).
- **Signal calendar:** last valid trading day of each calendar month
  (groupby-period tail(1), "signal dates must be trading days").
- **Membership:** PIT S&P 500 membership **on the signal date**
  (`members_on(index, rdate)`), evaluated month by month — no forward
  membership knowledge.
- **Signal inputs:** 50-day and 200-day rolling means of daily closes
  (causal `.rolling(n).mean()`), evaluated at the last daily bar on or
  before the month-end.

## 4. Signal computation (per month-end t)

1. Skip t if t precedes the first date on which ANY ticker's 200d MA is
   defined (`first_valid = ma_s.dropna(how="all").index.min()`).
2. `members` = PIT S&P 500 members on date t.
3. `d` = last daily bar ≤ t; `mf, ms` = 50d/200d MA values at d.
4. Qualifiers = members present in the price panel with finite mf and ms
   and **`mf > ms` (strict)**.
5. If qualifiers: weight = `1.0 / len(qual)` each (equal-weight, uncapped —
   can be 300+ names in bull markets, effectively an index tilt).
   Else: 100% BIL.
6. Monthly weights asserted to sum to 1.0 (atol 1e-10) on active months;
   violation raises `RuntimeError`.

Note the Oct-15 note: validation was **re-measured 2026-10-15 after the
#102 `_recalculate` lookahead fix** — the current rule is the fixed one.

## 5. Portfolio construction

Equal-weight all qualifying PIT members each month; 100% BIL in months
with zero qualifiers. No cap on names, no stop, no ranking beyond the
binary 50d > 200d screen.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Qualification | strict `ma_50 > ma_200`; equality does not qualify |
| Weighting | equal-weight over all qualifiers; no selection among them |
| Zero qualifiers | 100% BIL (cash leg) |
| Missing MA values | member excluded from qualifiers (not zero-weighted — excluded) |
| Weight invariant | active monthly rows sum to 1.0 within 1e-10, else hard error |

## 7. Gates/filters

The golden-cross screen IS the filter; there is no separate regime gate,
Sahm gate, or vol cap in this file.

## 8. Warmup, validity, and start of track record

- Constructor: `min_history_months=12`.
- The 200d MA is the operative warmup: no signal before the first date on
  which any ticker's 200d MA is defined; monthly rows before that are
  skipped and the monthly frame is ffill'd from the first valid signal.
- **Panel contract (Oct 18, 2026):** ⚠️ REVIEWER FLAG — GoldenCross does
  **not** override `Algo.prepare_panel`, so the runner's default trim
  (`dropna(how="any")`) applies to the runner's panel — **but the panel is
  discarded**: `run(S)` calls `run_daily_direct(None)`, which loads the
  full S&P 500 PIT panel from `ensure_cache(...)` and BIL from
  `data/taa_prices.csv`. The strategy is de facto SELF_LOADING
  (point-in-time universe, own data) without declaring `SELF_LOADING=True`
  or `PIT_MANAGED_UNIVERSE=True`. The runner's trim is harmless today only
  because S is unused; if the runner ever relies on the panel being
  consumed, declare the contract explicitly. The 200d-MA warmup is
  computed on the self-loaded full panel, so it is unaffected by any
  runner-side trimming.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (last trading day of month).
- **Execution:** monthly weights forward-filled onto the daily index with
  **decision-date convention** (no internal shift — "the runner's
  B.shift(1) applies each month-end decision from the next trading day",
  per the code's Convention A comment). The daily frame starts at the
  first active month-end.
- Between decisions the target is held constant (no drift engine).

## 10. Worked example (month-end t)

PIT S&P 500 membership = 503 names. 280 members have 50d MA > 200d MA at
the last bar ≤ t → each gets 1/280 ≈ 0.357%. The other 223 get 0.
If zero members qualify → 100% BIL.

## 11. Reference results (for validation, not for fitting)

Re-measured 2026-10-15 after the #102 lookahead fix:

- `goldencross_50_200`: **12.23% CAGR / 0.70 Sharpe / −56.07% MaxDD,
  avg ~200 names** (1995-10-31 → 2026-10-09).

No published composite backtest exists; the numbers stand alone.
Strategy-specific output: `data/goldencross_validation.csv` (written by
`__main__`, which also records average name count).

## 12. Known deviations from the paper

1. **No single source paper** — textbook rule; deviations are design
   choices: no cap on names, no stop-loss, equal-weighting of all
   qualifiers (the textbook rule has no cap and no stop either, but real
   implementations usually rank or cap).
2. Monthly check (rather than daily cross detection) — the cross is
   evaluated once per month-end.
3. BIL cash slot when no members qualify (our specification).

## 13. Pseudocode

```
INPUT: (runner panel S is IGNORED)
panel = main_plus_pit_panel(sp500_prices.parquet, sp500_pit_prices.parquet)  # ensure_cache
bil   = BIL daily closes from data/taa_prices.csv
ma_f = panel.rolling(50).mean(); ma_s = panel.rolling(200).mean()
first_valid = first date any ticker's ma_s is defined
for each month-end t >= first_valid:
    members = PIT S&P 500 membership on date t          # members_on("sp500", t)
    d = last daily bar <= t
    qual = [m in members, in panel, mf[m](d) and ms[m](d) finite, mf > ms]
    B_m[t] = 1/len(qual) on qual  OR  1.0 on BIL if qual empty
assert active rows sum to 1.0
px = panel + BIL column, trimmed to first active month-end
B_d = B_m ffwd onto daily index (decision-date; runner shifts 1)
X_d = daily gross returns
```
