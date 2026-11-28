# Implementation Spec — SG Trend Indicator Replication

**File:** `strategy_sgtrend.py` (class `SGTrend`)
**Source:** Societe Generale Prime Services, "SG Trend Indicator" (ongoing).
SG publishes the trading rules openly; as summarized from SG's materials:
"When the 20-day moving average price is above its 120-day moving average
price, go long the asset (or market) in question. Otherwise go short. Trade
the most liquid future contracts or ETFs across all of the equity, bond,
currency, and commodity markets." (via Lake Hill Group, "The Trend is Your
Friend", 2022: https://lakehillgroup.com/static/files/The_Trend_is_Your_Friend.pdf)
The 20/120-day SMA crossover as "the Societe Generale Trend signal, a
reference among CTAs" is independently confirmed in Valeyre (2024),
"Breaking the Trend: How to Avoid Cherry-Picked Signals" (arXiv:2504.10914).
**Replication status:** LABELED RECONSTRUCTION. The crossover rule is public
and implemented exactly (simple MAs, 20/120 days, binary long/short). SG's
exact risk-budgeting implementation (volatility lookback, rebalancing
cadence, portfolio target vol) is NOT public; our choices are documented
below.
**Spec scope:** the single registry mode `sgtrend`.

## 1. Modes

| Mode | Rule | Parameters |
|---|---|---|
| `sgtrend` | Per market: long when 20-day SMA > 120-day SMA, else short; inverse-vol sizing within each asset class; equal conditional risk per class; 10% portfolio vol target | FAST=20, SLOW=120, VOL_DAYS=60, TARGET_VOL=0.10, GAMMA=0.0002 |

`MODE_PARAMS = {"sgtrend": {"tickers": {class: [members...]}}}`;
`MODE_REGISTRY = {k: SGTrend}`. The registry `tickers` dict carries the
four asset classes as roles (built from the module-level `ASSET_CLASSES`
default); the logic reads only this config (`self.tickers` /
`self.ticker_list`) — wired 2026-11-17, previously the dict was EMPTY and
the logic read the module literals directly. `required_tickers()` returns
the first member of the configured `equity` class (`SPY`) only (to give
the runner a non-empty panel; the strategy self-loads its data).

## 2. Universe (exact tickers and roles)

12 liquid ETF proxies across SG's four futures asset classes:

| Asset class | Tickers |
|---|---|
| equity | `SPY, EFA, EEM` |
| bonds | `TLT, IEF, LQD` |
| commodity | `GLD, USO, DBC` |
| fx | `FXE, FXY, UUP` |

(`TICKERS` = the 12 in class order.) Data: daily OHLC in
`data/sgtrend_etf_ohlc.parquet` (pulled by `data/pull_sgtrend_etf_ohlc.py`,
registered in `data/ensure_cache.py`). Cash earns zero; no short rebate.

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded daily OHLC (`ensure_cache("sgtrend_etf_ohlc.parquet")`);
  handles both (ticker, field) and (field, ticker) MultiIndex layouts.
- **Signals at month-end T** use daily closes THROUGH T only:
  - `ma_f` = SMA(20) with `min_periods=20` (full windows only, no partial MAs).
  - `ma_s` = SMA(120) with `min_periods=120`.
  - `vol` = trailing-60-trading-day std of daily simple returns,
    `min_periods=40`.
  - Each is sampled at month-ends (`month_end(..., "last")`) and aligned to
    the fast-MA month index.

## 4. Signal computation (per month-end T)

For each asset class, for each member ticker t:
1. Skip unless `mf`, `ms`, `vol` are all finite and `vol > 0` (markets with
   missing MA/vol are SKIPPED, not zero-filled — late inceptions like UUP
   join the book when their data starts; they do not gate the backtest).
2. `sig = +1.0` if `mf > ms`; `−1.0` if `mf < ms`; **0.0 (flat) if equal**
   — and a 0.0 signal is SKIPPED (continue), so in practice the book is
   long/short per SG's binary rule with flat only when data are insufficient.
3. Raw weight `a[t] = sig / vol` (inverse-vol within the class).
4. **Equal CONDITIONAL risk per class:** with k signaling markets in the
   class, `r_class = sqrt(k)`; final weight
   `w[t] = a[t] / r_class × TGT_CLASS_VOL`, where
   `TGT_CLASS_VOL = TARGET_VOL / sqrt(252) / 2.0` per day
   (= 10% annualized / 2, i.e. 5% annualized standalone risk per class;
   4 classes → ~10% book vol under the diagonal-vol approximation).
5. Rows with no signaling markets are dropped
   (`B.loc[(B != 0).any(axis=1)]`).

This deliberately differs from the library's Moskowitz TSMOM
(`strategy_tsmom_factor.py`): SG Trend uses a 20/120-day moving-average
CROSSOVER (a trend-state filter, not a return sign), goes long AND short,
and equalizes risk across asset CLASSES with inverse-vol sizing within.

## 5. Portfolio construction (`_execute`)

Month-end signals → **next-open execution** via the LOCAL `_execute` loop
(same Convention-A timing as `stock_pit.execute_next_open` — signal at close
T applies at the next trading day's open; gamma charged on half-turnover),
but WITHOUT the engine's net ±1 renormalization (which would destroy the
risk sizing and blow up on near-dollar-neutral months):

- For each signal month-end T: `trade_map[next trading day after T] = weights`.
- Daily loop from d=1: overnight `o_rel = O_d/P_{d−1}`, intraday
  `c_rel = P_d/O_d`; wealth accrues `b̂·o_rel + (1 − b̂.sum())` overnight,
  then on trade days `to = |w − b̂·o_rel|.sum()/2` (half-turnover),
  `W ×= (1 − gamma×to)`, `b̂ = w`; then `W ×= b̂·c_rel + (1 − b̂.sum())`
  intraday; `b̂ = b̂ × c_rel` (weights DRIFT with performance between
  rebalances; no renormalization).
- Cash earns zero; no short rebate (same assumptions as the engine).
- `gamma = GAMMA = 0.0002` (2 bps half-turnover).
- `res = AlgoResult(X_d, B_d)` with `res.execution = "open"`,
  `res.equity_net = eq`, `res.daily_turnover = to`.
  Note: the reported `B_d` is the ffilled month-end weight matrix
  (decision-date weights); the actual P&L comes from the local loop.
  **Runner accounting (fill-aware X, fixed 2026-11-14, #177 pattern):**
  `X_d` encodes the EXACT honest daily return on every day (not
  close-to-close), so the runner's `(B.shift(1)*(X-1))` reproduces
  `res.equity_net` to machine precision (verified: max |daily-return
  diff| 3.9e-16, terminal-wealth ratio 1.0000, `n_cash_mismatch_days = 0`).
  The encoding uses `abs(w_sum)` because this book is net-short ~36% of
  days (net sum −3.3…+3.7); a literal `w_sum > 0` guard would skip them.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| SMA20 == SMA120 | Signal 0.0 → market skipped (flat); SG's published rule has no flat state |
| MA/vol missing or vol ≤ 0 | Market skipped (not zero-filled) |
| Month-end sampling | Last non-null daily indicator value in the month |

## 7. Warmup, validity, and start of track record

- Constructor: `min_history_days=190` (first signal needs a full 120-day MA
  plus 60-day vol history).
- The book builds from **1993-08** with whichever ETFs have history at each
  month-end (markets with missing MA/vol skipped, not zero-filled).
- Rows with no signaling markets are dropped from the monthly weight matrix.

## 8. Rebalance schedule and execution timing

- **Monthly reconstitution** at month-end closes; **next-open execution**.
- Weights drift with performance between rebalances (no renormalization).
- Costs: 2 bps on half-turnover at each monthly rebalance (in the local
  loop). Monthly rebalance of 12 ETFs keeps realized turnover modest
  (~6.8x/yr measured).
- Re-measured 2026-11-14 (data through 2026-11-10, honest engine):
  **6.21% CAGR / 0.48 Sharpe / −35.99% MaxDD**; the runner path now
  reproduces these exactly (fill-aware X fix, §5) — before the fix the
  runner read 7.00% CAGR / −36.38% MaxDD.

## 9. Panel contract

- The strategy does NOT override `Algo.prepare_panel` and does NOT consume
  the runner's price panel: `run(S)` ignores `S` entirely and self-loads
  `data/sgtrend_etf_ohlc.parquet` via `ensure_cache`. The runner's panel
  contract is **moot**. (`required_tickers()` returns `["SPY"]` only to
  hand the runner a non-empty panel.)
- Signal frequency note: SG evaluates the indicator daily; this
  implementation trades MONTHLY per the library's Convention A (month-end
  signal, next open) — a deliberate slowdown vs SG's daily evaluation.

## 10. Reference results (for validation, not for fitting)

Measured Oct 13, 2026; PIT, next-open execution, 10% vol target:

- `sgtrend`: **6.37% CAGR / 0.49 Sharpe / −35.99% MaxDD / 6.8x turnover-yr
  (1993-08-02 → 2026-10-13)**.
- Crisis spot-checks: 2008 (Jan 2008 → Mar 2009) **+23.01%**; 2022
  **+44.91%** — matching the indicator's known crisis-alpha profile (SG's
  published indicator was +55% YTD through Sep 2022 per Lake Hill Group).
- 2017–2021: 5.74% annualized vs the indicator's ~3.5% over the 5y to Dec
  2021 — same order, ours modestly higher (ETF proxies, 10% vol target,
  monthly signals).
- Strategy-specific file: `data/sgtrend_validation_20261013.csv`.

## 11. Known deviations and ambiguity flags

1. **Futures → ETF proxies:** no leverage, no roll yield; long/short via
   the engine's signed-weight book with no short rebate.
2. **Signal frequency:** monthly (Convention A) vs SG's daily evaluation —
   deliberate.
3. **Risk budgeting:** 60-trading-day vol lookback and the diagonal-vol
   equal-risk math are our reconstruction; SG's exact scheme is undisclosed.
4. **Absolute scale:** 10% annualized vol target is our reconstruction
   choice; SG's exact target is undisclosed.
5. **Execution:** local next-open loop instead of the library engine's
   net-±1 renormalization (which would destroy the risk sizing).

## 12. Pseudocode

```
INPUT: daily OHLC for 12 ETFs (data/sgtrend_etf_ohlc.parquet)
for each month-end T:
    for each asset class C with members:
        a = {}
        for t in C:
            mf = SMA20(t) through T; ms = SMA120(t) through T
            v  = 60d std of daily returns through T (min 40 obs)
            if not finite or v <= 0: skip t
            sig = +1 if mf > ms else (-1 if mf < ms else 0)
            if sig == 0: skip t
            a[t] = sig / v
        if a: for t in a: B(T)[t] = a[t]/sqrt(|a|) * (0.10/sqrt(252)/2)
drop all-zero rows
# execution (local loop):
for each T: trade at next trading day's open with weights B(T)
between trades: wealth accrues overnight+intraday; weights drift (no renorm)
cost: 0.0002 * half-turnover on trade days; cash earns 0; no short rebate
```
