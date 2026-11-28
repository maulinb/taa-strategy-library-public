# Implementation Spec — Minervini Volatility Contraction Pattern (VCP) Breakout, monthly

**File:** `strategy_vcp.py` (class `VCPAlgo`)
**Source:** Mark Minervini, "Trade Like a Stock Market Wizard" (2013) and
"Think & Trade Like a Champion" (2017) — practitioner books, not academic
papers. Rule provenance: SEPA/VCP community summaries of the trend
template (8 rules) and VCP anatomy (2–4 tightening contractions, pivot
breakout on +40–50% volume, 5–8% stop).
**Replication status:** LABELED RECONSTRUCTION of a practitioner method —
original research implementation; no published backtest to validate
against. Minervini's +33,500% (1995–99 US Investing Championship) is an
unaudited anecdote, not a validatable figure.
**Spec scope:** the `VCPAlgo` class and its 2 registry modes. The
`_load_panels` cache, plotting-free `main()` validation, and module-level
detection helpers are described as used by the class.

## 1. Modes

| Mode | `use_trend_filter` | Description |
|---|---|---|
| `vcp_base` | True | Full rule set: Stage-2 filter + contraction + breakout + exits |
| `vcp_notrend` | False | Identical but WITHOUT the Stage-2 trend filter (measures the filter's marginal contribution) |

Shared params: `top_n = 20`, `stop_pct = 0.08`, ticker roles
`{"cash": None}` (long-only; uninvested weight sits in 0, A5).

## 2. Universe (exact tickers and roles)

- **Self-loaded point-in-time S&P 500 panel** (PIT_MANAGED_UNIVERSE=True):
  - `data/sp500_ohlcv.parquet` → Close/High/Volume (column labels cleaned
    `"." → "-"`); the 30-day contraction window and volume filter run on
    this panel.
  - `data/sp500_prices.parquet` → long (1995+) closes for the 50d/200d
    SMA trend filter and trailing exit.
- **Eligible set at month-end M:** `data.investable_universe.members_on("sp500", M.date())`
  — the PIT S&P 500 membership on that date.
- **Investable columns:** all tickers in the OHLCV close panel
  (`self.investable` = close.columns).
- `required_tickers()` returns `["SPY"]` so the runner supplies a
  non-empty frame; the strategy ignores it and loads its own panels
  (`run(S)` ignores S).

## 3. Data inputs and point-in-time timing

- `_load_panels()` reads both parquet caches via `ensure_cache`,
  sorts by date, and memoizes in a module-level dict.
- **Signal calendar:** actual last trading day of each calendar month of
  the OHLCV close panel (`groupby(to_period("M")).tail(1)` on rows with
  any non-null close) — signal dates are trading days by construction.
- **Lookback discipline:** every window used at month-end M ends at M
  (30d closes/highs, 21d/50d volume means, 50d/200d SMAs on the long
  panel, 126d history gate). No lookahead.
- **Panel contract:** PIT-managed self-loading; no `prepare_panel`;
  the runner's panel is unused.

## 4. Signal computation

### 4a. Contraction detection — `_is_vcp(w, h)` on one ticker

Inputs: `w` = 30 daily closes (oldest→newest, newest = month-end M),
`h` = 30 daily highs. Any NaN → (False, NaN).

1. Local peaks: `_local_peaks(w, order=3)` — index i is a peak iff
   w[i] ≥ max(w[i−3:i]) and w[i] > max(w[i+1:i+4]) (first of ties wins).
2. Contraction legs: for each peak p, depth = max peak-to-trough decline
   before a higher high (or window end): (w[p] − min(w[p+1:end])) / w[p].
3. Require ≥ 2 legs. Let (d_prev, d_last) = depths of the last two legs:
   - 0.02 ≤ d_prev ≤ 0.40 (first leg must be a real pullback, not a crash).
   - 0.005 ≤ d_last ≤ 0.75 × d_prev (final leg ≥25% tighter).
4. Pivot = max(h[:-3]) — highest high of the pattern excluding the last
   3 days (breakout zone).
5. Breakout: pivot ≤ close ≤ pivot × 1.03 (within 0–3% above pivot).
6. Returns (True, tightness = close/pivot − 1).

### 4b. Monthly screen — `_screen_month(M, pit)`

Skip (return []) unless M is in the close index and its position
idx ≥ 50.

1. History gate (A6): ≥ 100 valid closes in the trailing 126 trading days.
2. Trend filter (`vcp_base` only): on the long panel intersected with the
   OHLCV columns — close(M) > SMA50(M) > SMA200(M) AND SMA200(M) >
   SMA200(M shifted 21 trading days). Tickers missing from the long panel
   get NaN → fail the filter. (`vcp_notrend`: all True.)
3. Volume filter: trailing-21d mean volume > trailing-50d mean volume
   (strict; both non-NaN). (Minervini's 40–50% surge is approximated by
   this 21d-vs-50d comparison.)
4. Eligible = PIT members ∩ panel ∩ history gate ∩ trend ∩ volume.
5. Run `_is_vcp` per eligible ticker; collect (ticker, tightness); sort by
   tightness ascending (tightest breakout first).

## 5. Portfolio construction — `_compute_monthly_weights`

For each signal month-end M (chronological):

1. **Exits first** (monthly approximation of Minervini's risk rules):
   for each holding (ticker → entry close):
   - drop if price missing/non-positive;
   - **8% stop:** drop if close(M) < 0.92 × entry close;
   - **trailing exit:** drop if close(M) < 50d SMA(M) (long panel).
2. **Entries:** iterate `_screen_month(M, pit)` tightest-first; add names
   not already held (entry close = close(M)) until holdings reach 20.
3. Weights: 1/len(holdings) each (fully invested across survivors;
   the book may hold fewer than 20 names).
4. `_entries` counts lifetime entries (turnover accounting).

**FLAGGED — stop-vs-execution mismatch (A3, documented in the
docstring):** the stop is computed against entry = the signal-day (T)
month-end close, but the position takes effect the next trading day via
Convention A — so the stop references a price the strategy never
transacted at. This is a labeled approximation, not a silent bug, but a
builder replicating daily-accurate stops must use T+1 closes instead.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Local-peak ties | first of ties wins (`>=` left, `>` right) |
| Entry priority | tightest breakout first (tightness ascending) |
| Fill order | exits evaluated before entries each month |
| Stop comparison | strict `<` (0.92 × entry; close < SMA50) |
| Missing exit data | name dropped (delisted / data gap) |

## 7. Warmup, validity, and start of track record

- `compute_valid_start_date`: first month-end on/after
  `prices_daily.index[63]` — the 64th daily row of the OHLCV panel
  (comment: volume filter needs 50 trading days; OHLCV from 2015-01-02).
- In `run()`, the passed panel is the self-loaded OHLCV close panel, so
  the effective track record starts at the first month-end ≥ that date
  (≈ 2015-04-30 in the reference data).
- `_screen_month` additionally requires idx ≥ 50 within the close panel.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly at signal month-ends; the full exit/entry logic
  runs every month.
- **Signal → execution:** Convention A — B_m[T] is the decision at T's
  close; `run_daily_direct` maps month-ends onto the daily index by
  reindex+ffill with NO inner shift; the runner's `B.shift(1)` applies
  the t+1 lag.
- **Between signals:** holdings carried at 1/len(holdings); no
  intra-month trading. Uninvested weight sits in 0 (0% cash); no costs
  charged.

## 9. Worked example

At month-end M, ticker XYZ: last two contraction legs d_prev = 0.18
(18% pullback), d_last = 0.09 (≤ 0.75×0.18 = 0.135 ✓, ≥ 0.005 ✓).
Pivot = max(highs ex last 3d) = $102; close(M) = $103.50 → within
0–3% above pivot ✓. 21d avg volume > 50d avg volume ✓; close > SMA50 >
SMA200 with SMA200 rising ✓; PIT S&P 500 member ✓ → enters holdings at
entry $103.50, tightness 1.47%. Two months later close(M+2) = $94.20 <
0.92×103.50 = $95.22 → stopped out at the month-end check.

## 10. Reference results (for validation, not for fitting)

Measured 2015-04-30 → 2026-10-09 (re-run 2026-10-12 after the
Convention-A `main()` timing fix; `main()` now uses the runner's t+1
formula):

- `vcp_base`: **5.40% CAGR / 0.33 Sharpe / −37.75% MaxDD**
  (233 entries, ~20/yr).
- `vcp_notrend`: **3.45% CAGR / 0.21 Sharpe / −31.53% MaxDD**
  (230 entries).
- Superseded: the pre-timing-standardization 8.76% / 0.55 / −36.51% —
  do NOT quote.
- No published backtest exists; Minervini's +33,500% is an unaudited
  anecdote.

## 11. Known deviations from Minervini's method (all labeled, A1–A6)

1. **A1:** monthly cadence approximates a daily pattern (screen, entries,
   exits at month-end; entries may lag the true breakout by up to a
   month).
2. **A2:** the 8% stop is checked on month-end closes only; intra-month
   stop-outs ignored (this drove the −37.75% COVID drawdown: Feb-2020
   breakouts fell 20–30% before the March check).
3. **A4:** trend template reduced to the moving-average stack
   (close > SMA50 > SMA200, SMA200 rising); 52-week high/low and
   RS-rating rules omitted.
4. Volume surge approximated by 21d > 50d average volume (not 40–50%
   above average on the breakout day).
5. Equal weight 1/len(holdings) with up to 20 names (not Minervini's
   concentrated pyramiding).
6. No earnings/RS overlay.

## 12. Pseudocode

```
INPUT: self-loaded S&P 500 PIT OHLCV panel (C,H,V) + long close panel (1995+)
M = actual last trading day of each calendar month in C
holdings = {}   # ticker -> entry close
for each T in M (chronological):
    pit = members_on("sp500", T.date())
    # exits
    for t, entry in holdings.items():
        px = C[t](T)
        if px invalid: drop; continue
        if px < 0.92*entry: drop; continue            # 8% stop (monthly check)
        if px < SMA50_long[t](T): drop; continue      # trailing exit
    # entries
    for (t, tight) in screen(T, pit) sorted by tightness:   # §4
        if len(holdings) == 20: break
        if t not in holdings: holdings[t] = C[t](T); entries += 1
    B[T, t] = 1/len(holdings) for t in holdings
# daily: B_m reindexed to trading days, ffill; runner B.shift(1) => t+1 execution
```

## 13. Panel contract and data dependencies

- **PIT_MANAGED_UNIVERSE = True; self-loading.** The runner's panel is
  ignored (`run(S)` uses only the self-loaded close panel);
  `required_tickers()` returns `["SPY"]` to keep the runner frame
  non-empty.
- **parquet:** `sp500_ohlcv.parquet` (OHLCV), `sp500_prices.parquet`
  (1995+ closes) — both via `ensure_cache`.
- **yahoo** (declared): SPY only.
- Point-in-time membership via `data.investable_universe.members_on`.
