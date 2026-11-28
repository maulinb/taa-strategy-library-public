# Algorithm Strat: Wang "trend_vol_target" (trendvoltarget)

## Source

- Wang, "trend_vol_target" strategy in the financial-agent project
  (fa-quant 1.3.0), Medium article Nov 2, 2026. Code repository:
  https://github.com/BichengWang/financial-agent — strategy source
  `src/financial_agent/quant/strategies/trend.py`, frozen configuration
  `examples/quant/paper.toml`. The rule below was verified against
  both files before the build; this spec restates the rule in the
  implementer's own words.
- Replication status: VERIFIED RULE, FROZEN CONFIG. This is not a
  published academic paper — it is a practitioner open-source
  strategy, and the "published" figures below are the author's own
  backtests.
- Literature: `docs/literature/web/wang-trend-vol-target/` —
  `source.md` (URL, capture date 2026-11-08, claims) plus a saved
  copy of the repository page text (`repo-page.md`). No full-page
  PDF: no live-browser PDF tool was available in the promotion run
  (recorded gap, same precedent as eomspread/sadekoom).

## Universe and data

- Price source: `data/taa_prices.csv` only (daily, Yahoo adjusted
  closes = total return), loaded via `ensure_cache("taa_prices.csv")`
  (registered cache, builder `data/pull_taa_prices.py`). The strategy
  is self-loading (`SELF_LOADING = True`): the runner passes no panel
  (it calls `run(None)`), so in the runner path it reads the CSV
  itself via `ensure_cache("taa_prices.csv")`. If a panel IS passed
  in, `run_daily_direct` uses it as-is (see Panel contract) — the
  strategy never forces a reload.
- Universe — exactly 11 ETFs, fixed (no selection, no point-in-time
  membership logic; the universe is the frozen config):

  | Role | Ticker | Asset |
  | --- | --- | --- |
  | us_lc | SPY | US large-cap equity |
  | us_nasdaq | QQQ | Nasdaq-100 equity |
  | us_sc | IWM | US small-cap equity |
  | intl_dev | EFA | Developed ex-US equity |
  | em | EEM | Emerging-markets equity |
  | lt_treas | TLT | Long Treasury |
  | int_treas | IEF | Intermediate Treasury |
  | ig_credit | LQD | Investment-grade credit |
  | gold | GLD | Gold |
  | commod | DBC | Broad commodities |
  | reit | VNQ | US real estate |

- Panel cleaning (in `_load_prices`, before any math):
  1. Read the CSV with the first column as a parsed date index,
     sort by date, cast to float.
  2. Keep trading days only (`dayofweek < 5`).
  3. Keep only the 11 universe columns; raise `ValueError` if any
     universe ticker is missing as a column (checked before the
     all-NaN drop). A missing or empty CSV raises `RuntimeError`
     naming the manual rebuild step (`python3 data/pull_taa_prices.py`).
  4. Drop rows where the whole universe is NaN (US market holidays
     when the market was fully closed, plus stub weekend/future
     rows). Without this, `pct_change` zeroes multi-day returns
     spanning holidays. (The weekday filter in step 2 runs first, so
     no weekend rows reach this step.) After the drop, raise
     `ValueError` if any universe ticker has no data at all.
- The binding constraint on history is DBC, incepted 2006-02-06.
  The first signal falls 2007-02-09, after the 253-session warmup
  (see below). No proxy is substituted for pre-DBC history.

## Signal computation

All quantities are computed on the full daily panel FIRST, then the
weight table is trimmed to the first nonzero signal week (see
Panel contract). Work in sessions (trading days), not calendar days.

1. **Daily returns.** `rets = px.pct_change(fill_method=None)` —
   simple returns, no fill across missing values.
2. **Volatility.** Per ETF, EWMA standard deviation of daily
   returns, halflife 42 sessions, annualized:
   `vol = rets.ewm(halflife=42).std() * sqrt(252)`.
   pandas `ewm` defaults (`adjust=True`, `bias=False`).
3. **Trend vote.** For each lag in (21, 63, 126, 252) sessions,
   `vote_lag = sign(close_t / close_{t-lag} - 1)` per ETF. The signal
   is the mean of the four votes, clipped below at 0:
   `signal = (sum(vote_21, vote_63, vote_126, vote_252) / 4).clip(lower=0)`
   (code: `sum(votes) / len(votes)` with `len(votes) = 4`; the `+`
   sum propagates NaN, unlike a NaN-skipping mean). A signal of 1
   means up over every horizon from one month to one year; 0.5 is a
   mean of one-half (e.g. up on two horizons and flat on two, or up
   on three and down on one); 0 (ineligible) means down on balance.
   Direction only — a +30% run and a +1% run vote identically on a
   given lag.
4. **Signal dates.** Monday-start calendar weeks: `week_start =
   date - timedelta(dayofweek)`. The signal date is the LAST trading
   session in each week (normally Friday). Signals are evaluated only
   on those dates.
5. **Warmup / missing-data gate.** For a signal position `p`
   (0-indexed into the panel):
   - Skip the week if `p < 252` — a signal needs closes at `t-252`,
     i.e. 253 sessions including `t` (`WARMUP = 253`).
   - Take `close_win = px.iloc[p-252 : p+1]` (253 closes) and
     `ret_win = rets.iloc[p-125 : p+1]` (126 return days). If EITHER
     window contains any NaN, skip the week entirely — no weights
     that week, no partial fills.
6. **Eligibility (per ETF, at the signal date).** Eligible iff ALL
   of: `signal > 0`, `vol` is not NaN, `vol > 0`, `vol` finite.
   Downtrend assets are excluded outright, never shorted.

## Portfolio construction

Per signal week, from the eligible set only:

1. **Risk-scaled raw score:** `raw_i = signal_i / vol_i` for
   eligible ETFs, 0 otherwise.
2. **Portfolio variance:** `cov = ret_win.cov() * 252` — the 126-day
   sample covariance of daily returns (pandas `DataFrame.cov`,
   `ddof=1`), annualized. `var = raw' . cov . raw`. If `var` is not
   finite or `<= 0`, the week is skipped (no weights).
3. **Vol-target scaling:** `w_i = raw_i * (0.12 / sqrt(var))`, so the
   portfolio's ex-ante volatility equals the 12% target
   (`TARGET_VOL = 0.12`, frozen `paper.toml` value — NOT the factory
   default 0.10).
4. **Per-asset cap:** `w_i = min(w_i, 0.25)` (`MAX_WEIGHT = 0.25`,
   frozen value — NOT the factory default 0.30). The cap is applied
   AFTER the vol scaling.
5. **Normalization:** if `sum(w) > 1`, divide all weights by the
   sum so they sum to 1. If `sum(w) <= 1`, weights are NOT scaled
   up — the residual is cash.
6. **Cash:** the residual (1 − sum(w)) is cash earning 0 return in
   this implementation. There is no T-bill leg; the author's
   treatment of idle cash is not specified in the frozen config.
   The author's 2% cash buffer is OMITTED from the return math
   (documented deviation; immaterial — it would scale all weights
   by 0.98). Whole-share rounding is omitted (fractional weights).
7. **All-cash weeks:** a week with no eligible ETF, or skipped by
   the gates above, carries explicit 0 weights — the book goes to
   cash that week (the zero row is a real value, so the daily
   forward-fill propagates 0, not the previous week's holdings).
8. **Costs:** 5 bp one-way on traded value — the author's sims used
   2 bp half-spread + 3 bp slippage per side. Cost in returns is
   `turnover * 0.0005`, where `turnover` is the one-way traded
   fraction: `turnover = B_s.diff().abs().sum(axis=1) / 2`
   (half the sum of absolute weight changes). Heavier than the 2 bp
   convention used by e.g. `strategy_carter12.py`, and material at
   ~14x/yr gross turnover.

## Rebalance schedule and execution timing

- Weekly rebalance: signals on the last trading day of each
  Monday-start week; the week's weights persist (forward-filled)
  until the next signal week.
- Convention A: `B` holds the weights DECIDED at each week-end
  close, unshifted. The single execution lag is applied once, in
  the returns: positions decided at week-end close earn returns
  from the next trading day (`B_s = B_d.shift(1).fillna(0.0)` in
  `run_daily_direct`). There is no inner shift on `B` anywhere —
  no double-shifting.
- Daily return math: `X_d = px[cols].pct_change(fill_method=None).add(1).fillna(1)`
  (11 universe columns only, no fill across missing values);
  `B_d = B_w.reindex(px.index).ffill().fillna(0)` (weekly weights
  forward-filled to daily); `port = (B_s * (X_d - 1)).sum(axis=1)
  - turnover * COST`.
- The weight table `B_w` is trimmed to start at its first signal week
  with total weight above 1e-12 (`B.sum(axis=1) > 1e-12`); the price
  panel is then trimmed to that same start date before daily returns
  are computed. No weights are emitted before the warmup completes
  (no zero-filling through warmup).

## Panel contract

- The strategy is self-loading: `run_daily_direct` reads
  `data/taa_prices.csv` itself when called with
  `prices_daily=None` (a panel passed in is used as-is). It must
  receive the FULL untrimmed daily panel, from the earliest
  available date (the CSV starts 1980-01-02; the binding
  constraint is DBC's first close 2006-02-06).
- Why full, not trimmed: the signal computation needs 253 sessions
  of closes before the first signal (the 252-lag vote) plus 126
  return days for the covariance. The code computes votes, EWMA
  vol, and all weekly weights on the full panel FIRST, and only
  then trims `B` to the first signal week above 1e-12 total weight
  and trims the price panel to that start date (compute-then-trim).
  If a caller pre-trimmed the panel to a common valid period (or to
  the first date all 11 ETFs exist, DBC inception 2006-02-06), the
  first-signal date would NOT move — it is anchored by the NaN gate
  (DBC inception + 252 sessions), not by the panel start. What
  would change slightly is the EWMA vol for the non-DBC ETFs,
  computed on a shorter history (small effect: the pre-2006 closes
  carry only ~1.5% tail weight at halflife 42). The normative rule
  stands regardless: pass the full untrimmed panel; do not pre-trim.
  (This is the PAA-precedent class of defect:
  spec-trim-before-compute vs code-compute-then-trim.)
- The runner must not pre-trim the panel for this strategy, and
  must not substitute a monthly panel: weekly signal dates and
  the 126-day covariance both need daily resolution.

## Per-mode parameter table

| Mode | Universe | Lags (sessions) | EWMA halflife | Cov window | Target vol | Max weight | Cost | Rebalance |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `trendvoltarget` | 11 ETFs (table above) | 21 / 63 / 126 / 252 | 42 | 126 days | 12% | 25% | 5 bp one-way | Weekly, last trading day |

There is exactly one mode. No other mode configs exist. The frozen
`paper.toml` values (12% / 25%) are the ones validated; the factory
defaults (10% / 30%) are NOT used.

## Measured results (builder's own vs author's backtests)

- Ours, sandbox window 2007-02-09 → 2026-10-30 (1007 nonzero
  signal weeks): **6.29% CAGR / 0.75 Sharpe / −13.95% MaxDD**,
  turnover 7.88x/yr one-way (15.75x/yr gross sum|dW|). SPY same
  window: 10.79% / 0.55 / −55.19%.
- Ours, promotion re-run Nov 8, 2026, data through 2026-11-06
  (1008 nonzero signal weeks): **6.14% / 0.74 / −13.95%**. The
  window-end drift is data-vintage drift, not a logic change:
  truncating the panel to the 2026-10-30 vintage reproduces
  6.28% / 0.75 / −13.95% (0.01pp CAGR rounding-level difference,
  consistent with a price revision in the refreshed CSV).
- Published (author full-period backtest, 2006-02-06 →
  2026-10-12): **5.625% CAGR / 0.740 net Sharpe / 16.533% MaxDD**,
  turnover 14.375x/yr. Sharpe matches to 0.01; CAGR is +0.67pp
  higher and MaxDD 2.6pp shallower, consistent with our window
  starting ~1 year later (missing the author's 2006–early-2007
  stretch) and with cost/definition details. Turnover matches on
  the gross basis (15.75 vs 14.375), so the author's 14.375x/yr
  is most plausibly a gross (sum|dW|) count, not one-way.
- Published frozen walk-forward out-of-sample (to Oct 27, 2026):
  Sharpe 0.704, MaxDD 13.7%, return 5.3%/yr vs SPY 13.5%/yr.
- Worst drawdown episodes (observed, 2007-02-09 → 2026-10-30;
  see the file's DRAWDOWN ANATOMY for the full list): Mar 2022 –
  Nov 2023 −13.95%; Mar–Oct 2008 −12.08%; Feb–Mar 2020 −10.17%.
  Calendar years: 2008 +3.56%, 2020 +9.21%, 2022 −7.38%; only
  losing calendar years in-window are 2015 (−5.63%) and 2018
  (−5.62%).

## Implementation notes / traps for the re-implementer

- The trend vote is the SUM of four signs DIVIDED BY 4, not a
  NaN-skipping mean: `sum(votes) / len(votes)`, each vote in
  {−1, 0, +1}. Clipping at 0 happens AFTER the mean, so an asset
  up on 1 of 4 lags and flat on the other three scores 0.25 and is
  eligible (with a small raw score), while an asset down on balance
  scores ≤ 0 and is excluded.
- `sign(0)` is 0 (a flat lag contributes 0 to the mean); `sign(NaN)`
  is NaN, which makes the mean NaN — but the warmup/missing-data
  gates skip those weeks before the signal is ever used.
- The covariance uses the 126 return days ENDING ON the signal
  date, inclusive. The close window for the missing-data gate is
  253 sessions ending on the signal date, inclusive. Off-by-one in
  either window changes the first signal date and the weights.
- The cap-then-normalize order matters: cap at 25% first, then
  normalize only if the capped sum exceeds 1. Normalizing before
  capping would give different weights.
- `B_s.diff()` for turnover is computed on the SHIFTED (held)
  weights: `turnover = B_s.diff().abs().sum(axis=1).fillna(0.0) / 2`
  (the `.fillna(0.0)` is applied after the row sum, not on the
  diff). The first day's turnover is 0 because `B_s` is 0 on the
  first signal date — but the initial entry IS charged, on the first
  held day, when `B_s` steps from 0 to the decided weights and
  `diff = w - 0`. The charge is deferred by one day, not omitted.
  This matches the carter12 convention.
- `AlgoResult.equity` is recomputed by the base class
  (`result.py`, `AlgoResult._recalculate`) from the same unshifted
  `B_d`/`X_d` with the same single shift (`B.shift(1)`), but with
  fee 0.0 — so it does NOT include this strategy's 5 bp
  turnover-cost deduction (day 0 is recorded flat). The
  authoritative return series is `res.port_rets_`, which the
  standalone `__main__` and the CI test both use.
- `min_history_months=12` is passed to the `Algo` base constructor;
  it does not gate the strategy's own warmup (253 sessions).
- Runner plumbing: `PRICE_TYPE = "absolute"`; `DATA_SOURCES`
  declares the 11 Yahoo tickers plus `taa_prices.csv` (no FMP,
  FRED, or parquet sources); `run(S)` forwards its argument to
  `run_daily_direct(S)`; `from_registry` lowercases the mode key
  and raises `ValueError` on an unknown mode; `required_tickers()`
  returns the 11 universe tickers.

## Maintenance

- Any change to logic, thresholds, universe, rebalance, or data
  MUST update this spec, the file's 7-section docstring, and
  the paper-map row together. Stale docs are worse than no docs.
