# Implementation Spec — Sector Momentum Edge (Finimize, Dec 2024)

**File:** `strategy_sector_finimize.py` (class `FinimizeSector`)
**Source:** Finimize, "Sector Momentum Edge" (Dec 2024; "after a strong month,
time to shake things up") —
https://finimize.com/content/strategies-update-december-2024-after-a-strong-month-time-to-shake-things-up
**Replication status:** fully specified per survey (builder reading of ambiguous
points documented in §10).
**Spec scope:** the single mode `finimize_sector` in `MODE_REGISTRY`. The file
also contains a `main()` validation harness, which is out of scope.

## 1. Modes

| Mode | Rule |
|---|---|
| `finimize_sector` | Top-3 of 11 US sectors by multi-horizon momentum composite, equal-weight; each winner must beat cash, else its 1/3 slot goes to the stronger of SHY/IEF |

Per-mode parameters (`MODE_REGISTRY["finimize_sector"]`):

| Parameter | Value |
|---|---|
| label | "Finimize Sector Momentum Edge (Dec 2024)" |
| tickers (roles) | cash → BIL, bond_short → SHY, bond_int → IEF |
| sectors | XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE (11) |
| top_n | 3 |

Note: the registry carries tickers as per-algorithm roles (`tickers`) and the
sector list under a separate `sectors` key. Algo logic reads both only from
`self.config`; there are no ticker literals in the signal logic.

## 2. Universe (exact tickers and roles)

- **Sector sleeve (11):** XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE.
- **Cash role:** BIL (beats-cash hurdle).
- **Bond fallback roles:** SHY (bond_short), IEF (bond_int).
- Total traded columns = 14. SPY is downloaded in `main()` only as a
  benchmark leg and is never traded or included in `self.tickers`.

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes for the 11 XL* ETFs from
  `data/sector_etf_prices_11.parquet` (`read_panel_parquet`), in-memory only.
- **Broad prices:** BIL, IEF, SHY (and SPY for the benchmark) via yfinance
  (`yf_closes(..., start="1998-01-01")`), in-memory only. In the runner these
  come from `DATA_SOURCES["yahoo"]` (`BIL, IEF, SHY, SPY, XLB, ..., XLRE`).
- **Signal calendar:** month-ends are the actual last trading day of each
  calendar month, computed positionally (`trading_calendar.month_end(px, "last")`),
  not `resample("ME")`.
- **Prices:** daily closes; the composite uses month-end closes. The file's
  `main()` uses the panel as-is (adjusted-close convention follows the shared
  parquet cache).

## 4. Signal computation (per signal month-end at positional index i)

`composite_score(px_m, cols, i)` = mean of the 3/6/9/12-month total returns,
each measured from month-end `i-1-k` to month-end `i-1` (k ∈ {3,6,9,12}) —
**the most recent month is excluded**. Per column, any leg with a<0 (not
enough history), NaN, or zero base price contributes NaN; the mean is
`np.nanmean` of the valid legs (NaN only if all four legs are NaN).

Signal loop (positional, over month-end index `me_idx`):

1. Skip unless `i >= max(LOOKBACKS)+1 = 13` (13 month-ends needed).
2. `scores` = composite score over the 11 sectors at index i, then `.dropna()`.
   Skip if fewer than `top_n` (=3) sectors score.
3. `hurdle` = BIL composite score at i (same construction). Skip if NaN.
4. Bond pick (`bonds = [IEF, SHY]`): composite-score both; if both valid, pick
   IEF iff its score `>=` SHY's score, else SHY (documented tie-break —
   **ties go to IEF**). If either bond score is NaN, fall back to whichever
   bond has a non-NaN price at month-end i, preferring IEF (`valid[0]` over
   `[IEF, SHY]` order). If neither has a price, skip the month. If the chosen
   bond has NaN price at i, skip.
5. `top` = the 3 highest-scoring sectors (`sort_values` descending, head 3).
6. For each winner s: if `scores[s] > hurdle` → row[s] = 1/3; else
   row[bond_pick] += 1/3. The beats-cash test is **strict `>`**.
7. Emit row (NaN for skipped months).

## 5. Portfolio construction

- Fully invested in the 14 traded columns on every non-skipped signal month:
  three 1/3 slots, each either in its sector winner or in the chosen bond.
  Weights sum to exactly 1.0 on signal months (0 pre-warmup; skipped months
  keep NaN, which becomes 0.0 after the daily fill).
- `run(S)` delegates directly to `run_daily_direct(S)` — no stripping; NaN-aware
  scoring is the eligibility mechanism.

## 6. Warmup and start of track record

- **Warmup = 13 month-ends** before the first signal (the 12-month leg of the
  composite ends at `i-1`, so month-ends `i-13 … i-1` must exist).
- **Eligibility (A4):** a sector is eligible only with 13 full month-ends of
  history ending before the signal month — XLC (inception 2018) and XLRE
  (2015) are excluded before inception via NaN scoring (they need <3
  scorers to still gate: a signal fires as long as ≥3 sectors score).
- No `min_history_months` is declared; the loop's positional guard is the
  warmup.

## 7. Panel contract

- **Does NOT override `Algo.prepare_panel`.** Relies on the runner's default
  panel contract (full panel handed to `run_daily_direct`). In standalone use
  (`main()`), the panel is built from the parquet cache + yfinance.
- Because scoring is NaN-aware per sector, a trimmed panel would only shift
  which month-ends have enough scorers; the code assumes it receives full
  history and must not be pre-trimmed.

## 8. Rebalance schedule and execution timing

- **Monthly.** Signals are computed at month-end i using closes through i.
- **Convention A:** `B_d[t]` = target weights decided at close t; the runner's
  `B.shift(1)` applies the one-day execution lag. The file's own net returns
  replicate this by computing `B_exec = B_d.shift(1)` internally.
- `init_weights()` returns all zeros for the `Algo.weights()` runner path
  (uninvested until the first signal fires).

## 9. Costs

- `COST_BPS = 0.0002` (2 bps) on one-way turnover:
  `turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0`;
  `port = (B_exec * (X_d - 1)).sum(axis=1) - turnover * COST_BPS`.

## 10. Reference figures (validation, not fitting)

- Source headline: **+25.8% YTD as of Nov 2024** — a YTD figure, not a
  backtest CAGR; no CAGR validation is possible against it.
- **Own-mode numbers are NOT recorded in the docstring — re-run before
  quoting.** (The docstring says "our full-window numbers are recorded below"
  but no numbers appear in the file; only `main()` prints them at runtime.)

## 11. Known deviations and ambiguity flags

1. "3/6/9/12-mo returns" is read as the **mean composite** (Faber-2010
   reparameterization per the survey's reparameterization map); the source
   does not define the aggregation.
2. Bond fallback SHY-vs-IEF is decided by the same composite score — a
   **documented tie-break; the source says only "bonds (SHY/IEF)"**.
3. "Cash" = BIL (builder reading).
4. **FLAG (code is authoritative):** the docstring promises full-window
   numbers "recorded below" but the file contains none — quote only the
   +25.8% YTD headline (labeled as YTD, not CAGR) until a run is made.

## 12. Pseudocode

```
INPUT: daily closes for 11 sectors + BIL/SHY/IEF
me = actual last trading day of each calendar month
for positional month-end i in me:
    if i < 13: skip
    scores[s] = mean over k in {3,6,9,12} of (P[i-1]/P[i-1-k] - 1), NaN-aware
    if <3 sectors score or BIL score is NaN: skip
    bond_pick = IEF if score(IEF) >= score(SHY) else SHY     # ties -> IEF
             (fallback: first of [IEF, SHY] with a price at i; skip if none)
    top3 = 3 highest scores
    for s in top3:
        if scores[s] > score(BIL): w[s] += 1/3
        else:                     w[bond_pick] += 1/3
    emit w at me[i]
weights effective from the next trading day (Convention A); held all month
port(d) = sum_i w_i(d-1)*(P_i(d)/P_i(d-1)-1) - turnover(d)*0.0002
```
