# Implementation Spec — Gayed-Bilello LRS (Leveraged ETF + 200d SMA)

**File:** `strategy_gayedlrs.py` (class `GayedLRS`)
**Source:** Michael A. Gayed & Charlie Bilello (2016), "Leverage for
the Long Run" (paper PDF bundled in the repo); implementation spec
from https://github.com/whiplash9102/Long-run-signal-LRS-strategy
(README; builds a backtesting engine around the paper).
**Replication status:** FAITHFUL PORT of the repo's fixed-rule core —
a long-term moving average gates leveraged-ETF exposure: LONG the
leveraged ETF when its price is above its 200-day SMA, otherwise rotate
to cash (T-bills). The repo's documented extension (per-ETF signaling —
each ETF's own price vs its own MA, rather than the paper's universal
SPY signal) is what is implemented.

## 1. Modes

| Mode | Leveraged ETF (`lev`) | Cash (`cash`) |
|---|---|---|
| `gayedlrs_sso` | SSO (2x S&P 500) | BIL (T-bills) |
| `gayedlrs_qqq` | QLD (2x Nasdaq-100) | BIL (T-bills) |

Each registry entry carries `tickers` (roles `lev`, `cash`), `label`,
`citation`. `PRICE_TYPE = "absolute"`.

## 2. Universe (exact tickers and roles)

- `lev`: **SSO** (`gayedlrs_sso`) or **QLD** (`gayedlrs_qqq`) — the
  2x leveraged ETF whose own 200-day SMA gates it (per-ETF signaling).
- `cash`: **BIL** — risk-off parking (matches the paper's cash).

`DATA_SOURCES` yahoo = BIL, QLD, SSO. `investable = [lev, cash]`
(assigned inside `_compute_monthly_weights`).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes. Standalone: `taa_prices.csv` (weekend rows
  dropped — "trading-days-only"); runner path: the runner's panel S
  (`run()` passes S straight through to `run_daily_direct`).
- **Signal:** **MA_WINDOW = 200** — 200-day simple moving average of
  daily closes of the leveraged ETF (`lev.rolling(200).mean()`),
  reindexed to the daily panel index.
- **Signal date:** each month-end `rdate` — the last daily row of the
  calendar month. The signal uses the last daily observation **on or
  before** the month-end (`d = max(index ≤ rdate)`) and the SMA value
  at that same day — no lookahead.

## 4. Signal computation (per signal month-end T = rdate)

- `first_valid` = first day the 200d SMA is non-NaN; month-ends before
  it are skipped (weight row stays 0).
- `s` = lev close at `d` (last daily ≤ month-end); `m` = SMA200 at `d`;
  skip the month-end if either is not finite.
- If `s > m` (**strict** — equality goes to cash): 100% leveraged ETF.
  Else: 100% BIL.
- After the loop: trim pre-first-signal rows
  (`B.loc[first_r:].reindex(months).ffill().fillna(0.0)`) — the signal
  persists (ffill) across skipped month-ends.
- Monthly weights are checked: active rows must sum to 1.0 within
  `1e-10` (hard `RuntimeError`).

## 5. Portfolio construction (per signal month-end T)

Binary: 100% SSO/QLD or 100% BIL. No partial exposure, no 3x.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Gate | Strict `close > SMA200`; equality → BIL |
| Signal calendar | Month-end only (not daily, unlike the repo's daily engine) |
| SMA type | 200-day simple (repo also tests EMA 180–210; SMA200 is the paper's canonical filter) |
| Skipped month-ends | Previous signal persists (ffill) |

## 7. Costs

None modeled (frictionless; the repo config supports costs, the
library convention does not).

## 8. Warmup, validity, and start of track record

- `min_history_months = 12` (constructor) but the effective warmup is
  the 200-trading-day SMA (~10 months): the track record starts at the
  first month-end on/after the first valid SMA200 value (2007-04-30 in
  the reference window), with the daily panel trimmed to
  `B_m`'s first active month-end.
- **Panel contract:** default — no `prepare_panel` override, and
  `run()` performs **no strip** (it passes S straight to
  `run_daily_direct`). The 200d SMA is therefore computed on whatever
  panel the runner hands over: under the runner's default trim the
  warmup is panel-relative on the *trimmed* panel, so the effective
  start = trim date + ~200 trading days. Standalone (`__main__`),
  `_load_prices()` reads the full `taa_prices.csv` history, so the
  warmup reaches into pre-trim history. **Reviewer note:** runner vs
  standalone effective start dates can differ for this strategy —
  verify the runner's trim semantics (global panel trim vs
  per-strategy required tickers) before comparing runner output to
  `data/gayedlrs_validation.csv`.
- `__main__` uses `algo.run(None)` (standalone path) for the
  validation CSV.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end; the position flips
  only when the gate flips (binary hold otherwise).
- **Signal → execution:** monthly weights are **decision-date aligned**
  (Convention A, per the code comment: "B_d[t] = weights decided at
  close t (no lookahead); the runner's B.shift(1) applies the one-day
  execution lag"). The standalone `main()` computes stats with
  `res.B.shift(1)` explicitly. Held constant (forward-filled) between
  signals.

## 10. Worked example

At month-end T: SSO close = 82.40, SSO 200d SMA = 78.10 → 82.40 >
78.10 → 100% SSO for the next month. Next month-end: SSO = 64.20,
SMA200 = 74.55 → 100% BIL. These take effect one trading day after
each month-end.

## 11. Reference results (for validation, not for fitting)

From `data/gayedlrs_validation.csv` (2007-04-30 → 2026-10-14,
standalone path):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `gayedlrs_sso` | **15.86%** | **0.697** | **−33.16%** |
| `gayedlrs_qqq` | **18.78%** | **0.583** | **−51.72%** |

Episode anatomy (from the file's SOURCE block, observed 2026-10-14):

- **2011 debt-ceiling whipsaw** (sso worst drawdown, −33.16%
  troughing 2011-08-10): the 200d SMA exited SSO late into the
  summer-2011 fall and re-entered into the chop — whipsaw on 2x notional.
- **2020 COVID** (qqq, −51.72% troughing 2020-03-20): the 200d SMA
  could not exit a 33-day crash on 2x Nasdaq notional — held QLD
  through most of the fall.
- **2008 GFC:** sso **+1.8%** calendar-2008 (filter fired early,
  parked in BIL — the intended behavior); qqq **−34.4%** — QLD's
  200d SMA broke months after SSO's because 2x leverage left price
  far above its own MA at the top. Per-ETF signaling is not uniformly
  safer than a universal SPY signal.

## 12. Known deviations from the source

1. Monthly month-end signals / next-open execution vs the repo's daily
   engine (library convention).
2. SMA200 fixed (repo also tests EMA 180–210; SMA200 is the paper's
   canonical filter).
3. 2x ETFs (SSO/QLD) rather than 3x TQQQ — a deliberately less extreme
   execution mapping (the repo README's headline TQQQ+EMA200 example:
   ~33% CAGR, MaxDD 82% → 58% with the filter).
4. No transaction costs modeled (repo config supports them; library
   convention is frictionless).

## 13. Pseudocode

```
INPUT: daily closes for lev (SSO/QLD) and BIL
sma200 = rolling(200).mean of lev daily closes, reindexed to panel index
months = last daily row of each calendar month
for each month-end rdate (chronological):
    if rdate < first valid sma200 date:  skip (weight row stays 0)
    d = last panel date <= rdate
    s = lev close at d; m = sma200 at d
    if not (finite(s) and finite(m)):  continue
    w = {lev: 1} if s > m else {cash: 1}          # strict >
trim to first active month-end; ffill across skipped month-ends
B_d = monthly weights forward-filled to daily (decision-date aligned)
each month's position takes effect one trading day after the month-end
```
