# Implementation Spec — Larry Williams OOPS (Open into Opposite Price Side)

**File:** `strategy_oops.py` (class `OOPS`)
**Source:** Larry Williams, *Long-Term Secrets to Short-Term Trading* (Wiley,
1999), OOPS pattern chapter; also Williams' 1979 short-term trading writings.
Pattern description: https://brameshtechanalysis.com/2012/11/24/oops-trading-system/
Independent DAX replication: Unger Academy (tested OOPS, found it marginal
without filters). Local web-source conventions apply (`docs/literature/web/`),
though the PDF snapshot is not confirmed in this file — check before citing.
**Replication status:** rule adaptation (intraday → daily). Williams never
published aggregate backtest figures for the OOPS (discretionary pattern, not
a system), so no published figure is replicated; the honest test is hit rate
and mean trade return on SPY.
**Spec scope:** all three modes in `OOPS_MODE_REGISTRY`.

## 1. Modes

| Mode | Direction | Trigger at open | Gap filter | Position |
|---|---|---|---|---|
| `oops_long` | long-only | `open < prior day's low` | none (0.0) | +1.0 SPY at open, exit at close; cash otherwise |
| `oops_longshort` | long/short | long: `open < prior day's low`; short: `open > prior day's high` | none (0.0) | ±1.0 SPY at open, exit at close; cash otherwise |
| `oops_long_gap` | long-only | `open < prior day's low` | ≥0.5% (`GAP_FILTER = 0.005`) | +1.0 SPY at open, exit at close; cash otherwise |

Modes differ only in `long_short` and `gap_filter` flags.

⚠️ **Registry-name anomaly:** this file's registry is named
`OOPS_MODE_REGISTRY` — there is **no `MODE_REGISTRY` alias**. Any runner or
tooling that discovers strategies via a module-level `MODE_REGISTRY` will not
find these three modes. (Code: `from_registry(mode)` lowercases the key and
reads `OOPS_MODE_REGISTRY`.)

## 2. Universe (exact tickers and roles)

Ticker roles (per-algorithm, declared in `OOPS_MODE_REGISTRY`):
- `"risky": "SPY"` — the only traded asset.
- `"cash": "RF"` — the module constant `CASH_ANN = "RF"`; the daily risk-free
  rate series from the French library data.

## 3. Data inputs and point-in-time timing

- **OHLC:** `turtle_etf_ohlc.parquet` (via `data.ensure_cache`), `SPY`
  Open/High/Low/Close. The gap is defined against the prior day's **range**
  (high/low), not just the close — the defining OOPS feature.
- **Cash:** `french_rf_daily.parquet` via `taa_common.loaders.read_french_rf`,
  reindexed to the SPY trading calendar (missing → 0).
- **Signal timing:** the signal is known at day `t`'s **open** (`open_t` vs
  `low_{t−1}` / `high_{t−1}`); execution is at the open the same day; exit at
  the close. Flat every night — no overnight risk by construction.
- **Runner convention (Convention A, NOTE 2026-10-13):** the runner applies
  `B.shift(1)`, so the file places each day's position one row early:
  `B[t−1] = pos[t]` (code: `pos.shift(-1)`). The runner's shift then credits
  day `t`'s open-to-close return to day `t`'s signal — executable (signal at
  open, trade at open, exit at close), no lookahead. (`B[t] = pos[t]` would
  credit day `t+1`'s unrelated move.)
- **Gap size** (filter modes): `gap_down = (low_{t−1} − open_t)/close_{t−1}`,
  `gap_up = (open_t − high_{t−1})/close_{t−1}`; the trigger requires
  `gap > gap_filter` (strict).
- **Price relatives frame:** `X[SPY] = close_t/open_t` (open-to-close day
  trade), `X[RF] = 1 + rf_t`. `B[SPY] = pos`, `B[RF] = 1 − |pos|`
  (long-short: capital committed = |w|, so cash books `1 − |pos|`).

## 4. Signal computation (per day t)

```
buy_sig[t]  = (open_t < low_{t-1})  AND (gap_down[t]  > gap_filter)
sell_sig[t] = (open_t > high_{t-1}) AND (gap_up[t]    > gap_filter)
pos[t] = +1 if buy_sig; −1 if sell_sig and long_short; else 0
```
Both triggers cannot fire on the same day (open cannot be both below the
prior low and above the prior high); buy takes precedence by construction.
NaN rows (first day, missing data): `dropna()` on Open; `fillna(1.0)` on the
relative; comparisons with NaN are False → no trade.

## 5. Portfolio construction

- Pure **day trades**: ±100% of capital in SPY intraday, flat overnight.
- Cash leg earns the French-library daily risk-free rate on uncommitted capital.
- **No leverage**: |w| ≤ 1; no shorting in long-only modes.

## 6. Tie-breaking and comparison-edge summary

- `open < prev_low` / `open > prev_high` are strict; an open exactly at the
  prior low/high is not a trigger.
- The gap filter is strict `>`; a gap of exactly 0.5% does not pass in
  `oops_long_gap`.

## 7. Costs

⚠️ **No transaction costs are modeled.** The docstring states this explicitly:
"with ~2–4% of days traded, costs are small but nonzero." Builders must not
assume cost-free fills when interpreting results.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** none specified. The first trading day has NaN `prev_low` /
  `prev_high` → no signal. Effectively one day of warmup.
- **Rebalance:** daily (opportunistic — only on trigger days; cash otherwise).
  Position held open→close only; flat overnight.
- **Panel contract:** the strategy **self-loads** its inputs
  (`turtle_etf_ohlc.parquet`, `french_rf_daily.parquet`) inside
  `run_daily_direct(ohlc=None)`; `run(S)` ignores the runner panel entirely
  (`run` → `run_daily_direct()`). No `prepare_panel` override; the runner's
  panel contract is moot — the file declares `yahoo: ["SPY"]` in
  `DATA_SOURCES` but loads SPY OHLC from the parquet cache, not from the
  runner's Yahoo panel.
- The result frame `B` is **decision-aligned one row early** (§3); the runner
  must apply its standard `B.shift(1)` (Convention A) and must not double-shift.

## 9. Reference results (for validation, not for fitting)

The docstring records **drawdown episodes only** (observed, 1993–2026); no
own CAGR/Sharpe figures are quoted — **not recorded in docstring — re-run
before quoting** (run `python3 strategy_oops.py`, which prints per-mode
CAGR/Sharpe/MaxDD, trade counts, hit rate, and mean trade in bps).
- `oops_long`: peak 2008-10-24 → trough 2008-12-01, **−17.27%**, recovered
  2011-10-04 (GFC gap-and-go cascade).
- `oops_longshort`: peak 2008-10-24 → trough 2022-10-07, **−36.17%**, **NOT
  recovered by 2026-10-12**. Hit rate 48.7% (short leg) vs 52.7% (long-only)
  per the docstring — the short leg is structurally negative-expectancy on SPY.
- The docstring's lesson: long-only dominates on both return and drawdown;
  the short leg should be dropped.

## 10. Known deviations from Williams

1. **Daily adaptation** of an intraday stop-order pattern: Williams traded
   with buy/sell stops AT the prior day's low/high; this file fades the gap
   **immediately at the open** (a slightly worse entry, disclosed).
2. **SPY** instead of S&P futures (tracks the same index).
3. **1-day holding by construction**; Williams sometimes held longer.
4. **No transaction costs** modeled (disclosed).
5. The 0.5% gap-size filter follows the Unger Academy DAX finding (tiny gaps
   are noise) — a library extension, not Williams.

## 11. Pseudocode

```
INPUT: self-loaded SPY OHLC (turtle_etf_ohlc.parquet) + French daily RF
for each trading day t:
    if open_t < low_{t-1} and (low_{t-1} - open_t)/close_{t-1} > gap_filter:
        pos[t] = +1
    elif long_short and open_t > high_{t-1} and (open_t - high_{t-1})/close_{t-1} > gap_filter:
        pos[t] = -1
    else: pos[t] = 0
B[t-1] = pos[t]          # one row early: runner applies B.shift(1) (Convention A)
X[t] = [close_t/open_t (SPY), 1 + rf_t (RF)]; B[t] = [pos, 1 - |pos|]
equity from (B.shift(1) * (X - 1)).sum(axis=1)
result also reports n_trades, hit_rate, mean_trade_bps
```

## 12. Notes / ambiguity flags

- ⚠️ **No `MODE_REGISTRY` alias** — runner discovery via `MODE_REGISTRY` will
  miss this strategy; wire `OOPS_MODE_REGISTRY` explicitly.
- ⚠️ **Shift discipline is load-bearing:** the file relies on the runner
  applying exactly one `B.shift(1)`. Double-shifting (or no shift) credits the
  wrong day's open-to-close return. The NOTE 2026-10-13 in the docstring
  documents the fix from same-day weights (which were a 1-day lookahead).
- `main()` computes stats with the runner-convention `(res.B.shift(1) * (res.X
  - 1)).sum(axis=1)` — consistent with the file's alignment.
- The class has no `required_tickers()` and no `PIT_MANAGED_UNIVERSE`; it does
  not consume the runner's price panel at all.
