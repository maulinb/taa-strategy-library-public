# Implementation Spec — Dividend Growth Streak (S&P 500, ≥10y)

**File:** `strategy_divstreak.py` (class `DividendStreak`)
**Source:** Practitioner literature; the canonical tradable version is the
S&P 500 Dividend Aristocrats (S&P Dow Jones Indices, ≥25 years of
consecutive increases). This file implements a looser **≥10-year** streak
screen on the full S&P 500 point-in-time membership.
**Replication status:** ORIGINAL RESEARCH / community spec — the ≥10-year
cutoff is our choice (Aristocrats use 25; 10 widens the portfolio). No
published composite backtest is replicated.
**Spec scope:** the `DividendStreak` class and its single registry mode
(`divstreak_10y`).

## 1. Modes

| Mode | Index | Min streak | Rebalance | Weighting |
|---|---|---|---|---|
| `divstreak_10y` | S&P 500 (PIT) | ≥ 10 years | Annual, January | Equal-weight qualifiers |

Single mode. Registry: `tickers: {cash: BIL}`, `index: "sp500"`,
`min_streak: 10`, `rebalance_month: 1`.

## 2. Universe (exact tickers and roles)

The equity universe is **dynamic**: at each January rebalance, the
candidates are the S&P 500 point-in-time members as of the rebalance date R
itself (the last trading day of January, year Y):
`data.investable_universe.members_on("sp500", R)` — PIT, so no
survivorship bias). Prices come from the repo's own S&P 500 panels
(`sp500_prices.parquet` + `sp500_pit_prices.parquet` via
`main_plus_pit_panel`), not the runner's panel.

| Role | Ticker | Use |
|---|---|---|
| (dynamic) | S&P 500 PIT members | Screened equity universe |
| `cash` | `BIL` | 100% fallback when no stock qualifies in a year |

The streak screen itself comes from `data/divstreak_cache.csv`
(`(symbol, year) → streak`), built by `data/build_divstreak_cache.py` from
FMP `stable/dividends`; registered in `data/ensure_cache.py` so it builds
on demand. `DATA_SOURCES` declares yahoo `BIL`, parquet
`sp500_prices.parquet` + `sp500_pit_prices.parquet`, csv
`divstreak_cache.csv` + `taa_prices.csv`.

## 3. Data inputs and point-in-time timing

- **Prices:** the S&P 500 daily panel (main + PIT panels merged); BIL daily
  closes from `data/taa_prices.csv`.
- **Streaks:** `(symbol, year) → streak` from `divstreak_cache.csv`:
  trailing count of consecutive calendar years with **non-decreasing**
  split-adjusted annual DPS (a flat year does NOT break the streak —
  documented choice; a cut or omission resets to 0). Split-adjusted so
  stock splits never fake-break a streak.
- **PIT membership:** `members_on("sp500", R)` — the actual index
  members on the January rebalance date (a later vintage than Dec 31;
  no lookahead on the streak side: the year's final dividend is known by
  then).
- **Rebalance dates:** the actual last trading day of each January
  (`months` = last tradable day per calendar month; `rdates` = those with
  `.month == 1`).
- `run(S)` **ignores the passed panel entirely** (`run_daily_direct(None)`
  self-loads everything).

## 4. Signal computation (per rebalance date R = last trading day of January, year Y)

**Step 1 — candidate set.** `members` = S&P 500 PIT members as of the
rebalance date R itself (last trading day of January, year Y) —
`members_on(self.index, rdate.date().isoformat())`.

**Step 2 — streak screen.** A member t qualifies iff:
(a) t is in the price panel's columns, AND
(b) `streaks.get((t, Y−1), 0) >= 10` — its trailing streak of consecutive
calendar years with non-decreasing split-adjusted annual DPS, measured
through year-end Y−1, is at least 10.

**Step 3 — weighting.** If qualifiers exist: **equal-weight**,
`w = 1 / len(qual)`. If none qualify: **100% BIL** that year.

**Step 4 — monthly grid.** The rebalance row is written at R with the new
holdings (the row is first zeroed so forward-fill cannot merge old and new
holdings); non-rebalance months are NaN and forward-fill the holdings.
The first rebalance with a non-empty pick anchors the track record
(`first_r`); months before it are dropped.

Average portfolio size in the reference run: ~131–140 names.

## 5. Portfolio construction (per rebalance date R)

- Equal-weight across all qualifiers; no cap on the number of names; no
  sector/liquidity/market-cap screens beyond index membership.
- A flat-dividend year does not break a holding's streak; a cut removes it
  only at the *next* January rebalance — the screen holds cutters through
  the cut year (documented 2008–09 mechanism: BAC, C, GE).
- Empty qualifier set → 100% BIL (cash fallback, not an error).
- Monthly-row sums are asserted to 1.0 (`np.isclose`, atol=1e-10) or
  `RuntimeError`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Streak definition | Non-decreasing (≥), not strictly increasing — flat years extend the streak |
| Cut / omission | Resets streak to 0 (in the cache build) |
| Membership date | Rebalance-date PIT (`members_on(self.index, rdate.date().isoformat())` — R = last trading day of January, year Y) |
| Weighting | Exact 1/N equal-weight; no rounding to round lots |
| Empty screen | 100% BIL |
| Rebalance row | Zeroed before writing (ffill isolation between years) |

## 7. Streak definition and PIT discipline (detail)

The screen's integrity rests on two point-in-time pillars:

1. **PIT membership** (`data.investable_universe`): only stocks that were
   actually in the S&P 500 on the January rebalance date can be picked —
   backfilled "was once a member" universes would inject survivorship bias.
2. **Streaks from realized history** (`divstreak_cache.csv`): the streak
   for year Y−1 uses only dividends paid through Dec 31 of Y−1. The January
   rebalance therefore trades on fully known information.

The ≥10-year cutoff (vs the Aristocrats' 25) is our choice to widen the
portfolio; the January rebalance (vs S&P's Jan/Jul) is our choice. Both
are labeled, not sourced.

## 8. Warmup, validity, and start of track record

- **Warmup:** 10 years of dividend history before the first screen can
  qualify anyone (`min_history_months=15` is nominal; the binding warmup is
  the streak cache). First rebalance with picks: January 1996.
- Track record starts at the first non-empty January rebalance:
  **1996-01-31** in the reference data.
- **Panel contract (Oct 18, 2026):** SELF-LOADING / EXEMPT — the runner's
  panel is not consumed at all. `run(S)` ignores S and self-loads the S&P
  500 PIT panel, the streak cache, and BIL from `data/taa_prices.csv`.
  `prepare_panel` may return anything; the strategy never reads it. (Falls
  in the exempt bucket of `pretrim_analysis.md` — functionally
  PIT_MANAGED_UNIVERSE/SELF_LOADING.) No code follow-up needed: the class
  already ignores the runner panel.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** annual, in January, on the last trading day of
  the month. Holdings are bought-and-held for 12 months — no intra-year
  trading, no turnover except the January rotation.
- **Signal → execution:** the January month-end row is written as NaN/0.0
  signal weights and forward-filled onto the daily index; the runner's
  `B.shift(1)` convention applies the one-day execution lag (the
  docstring's validation applies `res.B.shift(1)` explicitly — the raw
  `res.equity` uses unshifted B and carries a 1-day lookahead, fixed in
  measurement 2026-10-12).
- **Between rebalances:** holdings forward-filled daily (drift with market
  moves).
- **Daily returns accounting:** r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1).

## 10. Worked example

At the January 2020 rebalance (screen year 2019): PIT members as of the
rebalance date R itself (the last trading day of January 2020) with
streak(2019) ≥ 10 — say 142 names including JNJ (streak
57), PG, KO — each gets 1/142 ≈ 0.704%. Held through December 2020. At
the January 2021 rebalance the screen re-runs on the January 2021
rebalance-date membership and
streak(2020); any 2020 cutter (streak reset to 0) drops out. If in some
year zero members reach a 10-year streak, the entire book sits in BIL for
12 months.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — Oct 17, 2026 full-library run
(runner path, window 1996-01-31 → 2026-10-09):

- `divstreak_10y`: **10.96% CAGR / 0.72 Sharpe / −43.11% MaxDD**
  (avg ~139.7 names; Tickers_Used reports only BIL — the equity legs are
  dynamic PIT names, not declared tickers)

Docstring validation (standalone, shifted/runner convention, same window):
10.96%/0.72/−43.11% — matches the CSV. Strategy-specific detail:
`data/divstreak_validation.csv` (written by `__main__`).

## 12. Known deviations from the paper / write-up

1. **≥10-year cutoff** vs the Aristocrats' ≥25 (our choice — labeled).
2. **January-only rebalance** vs S&P's Jan/Jul (our choice — labeled).
3. **No liquidity/market-cap screens** beyond index membership.
4. **Flat year extends streak** (non-decreasing, not strictly increasing —
   documented choice).
5. **Execution timing:** T+1 (library convention).

## 13. Pseudocode

```
INPUT: S&P 500 daily PIT panel P; streaks dict (symbol, year) → streak; BIL daily closes
M = actual last trading day of each calendar month in P
R = {d in M : d.month == 1}                      # January rebalances
B_m = NaN grid over M × (all panel tickers + BIL)
for each R in chronological order (year Y):
    members = PIT S&P 500 members as of R (the January rebalance date itself)
    qual = [t in members : t in P.columns and streaks.get((t, Y−1), 0) ≥ 10]
    B_m[R] = 0.0                                  # isolate from ffill
    if qual:  B_m[R][t] = 1/len(qual) for t in qual
    else:     B_m[R][BIL] = 1.0
first_r = first R with non-empty qual
B_m = B_m.loc[M ≥ first_r].ffill().fillna(0.0);  assert rows sum to 1.0 (1e-10)
# Daily expansion:
B_d = B_m reindexed onto P's daily index, forward-filled
each January's picks take effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
