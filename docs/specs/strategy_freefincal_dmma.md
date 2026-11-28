# Implementation Spec — freefincal Double-MA Timing (6MMA vs 12MMA)

**File:** `strategy_freefincal_dmma.py` (class `DoubleMATiming`)
**Source:** M. Pattabiraman (freefincal, Indian quant/personal-finance
blog), "This 'buy high, sell low' market timing strategy surprisingly
works!" (Jun 2020; updated May 2022),
https://freefincal.com/this-buy-high-sell-low-market-timing-strategy-surprisingly-works/
**Replication status:** verified replication (rules quoted verbatim from
the article).

## 1. Modes

| Mode | fast_months | slow_months | Rule |
|---|---|---|---|
| `dmma_6_12` | 6 | 12 | 6MMA > 12MMA → 100% equity; else 100% T-bills |

Single-mode strategy. Registry (`DMMA_MODE_REGISTRY`) carries `tickers`,
`fast_months`, `slow_months`, `label`, `citation`.

## 2. Universe (exact tickers and roles)

- `equity`: **SPY** (S&P 500; freefincal's primary test used Sensex TRI,
  the extended test we replicate used Shiller S&P 500 TRI).
- `safe`: **VFISX** (Vanguard Short-Term Treasury; stand-in for
  freefincal's 1Y Treasury — same short-duration government economics,
  longer history than BIL, history to 1991).

Binary 100/0 allocation — no partial weights, no ranking.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes.
- **Signal calendar:** month-end rows via `groupby(index.to_period("M"))`
  `.tail(1)` on rows with any valid price — the last observed daily row
  in each calendar month.
- **Signal:** month-end closes of the equity leg only. `ma_fast` =
  6-month rolling mean of SPY month-end closes; `ma_slow` = 12-month
  rolling mean. Both strictly point-in-time at the signal month-end.

## 4. Signal computation (per signal month-end T)

- `long_eq = (ma_fast > ma_slow)` — **strict** greater-than. A cross
  exactly at equality goes to the safe leg.
- If `ma_fast > ma_slow`: 100% SPY. Else: 100% VFISX.
- **Warmup rows** (slow MA still NaN — first 11 month-ends): 100% VFISX
  (`B.loc[ma_slow.isna(), safe] = 1.0`). Unlike most library strategies,
  the warmup is NOT zero-weighted — the strategy sits in the safe leg
  until the 12M MA exists.

## 5. Portfolio construction (per signal month-end T)

Binary: exactly one of SPY / VFISX at weight 1.0, the other at 0.0.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Equity condition | Strict `ma_fast > ma_slow`; equality → safe leg |
| Warmup | 100% safe leg (not zero) |

## 7. Costs

None modeled (frictionless).

## 8. Warmup, validity, and start of track record

- Effective warmup = 12 month-ends (slow MA needs 12 observations);
  rows before that hold 100% VFISX and ARE part of the track record.
- **Panel contract:** default — no `prepare_panel` override. `run()`
  additionally applies `strip_until_all_tickers_valid` on the
  `[SPY, VFISX]`-sliced panel (belt-and-braces over the runner's
  default trim).
- The track record starts at the first month-end of the common-valid
  panel (1993-01-29 in the reference window), holding VFISX through
  the warmup.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — but only on a cross: the portfolio
  holds the binary position until the MA relationship flips.
- **Signal → execution:** the month-end signal is decision-date aligned
  (Convention A); positions apply from the next trading day via the
  runner's `B.shift(1)`. (Note: `run_daily_direct` forward-fills the
  monthly row onto the same month-end date; the one-day lag is the
  runner's, not an inner shift.)
- Between signals, weights are held constant (forward-filled) on each
  trading day.

## 10. Worked example

At month-end T: SPY 6MMA = 5,120, 12MMA = 4,980 → 6MMA > 12MMA →
100% SPY for the next month. Next month-end: 6MMA = 4,850, 12MMA =
4,900 → flip → 100% VFISX. The signal at T uses closes through T only
and takes effect the next trading day.

## 11. Reference results (for validation, not for fitting)

- `dmma_6_12`: **12.00% CAGR / 0.89 Sharpe / −33.72% MaxDD**
  (1993-01-29 → 2026-10-11) vs the 50/50 systematic benchmark
  7.44%/0.88/−27.81% — +4.6pp CAGR at the same Sharpe, but DEEPER
  MaxDD (−33.7% vs −27.8%), confirming the source's own warning that
  timing raises, not lowers, drawdown risk. **Execution-lag note:** these
  figures come from the file's `main()`, which computes `res.B * (res.X − 1)`
  with NO execution lag; under the runner's T+1 (§9) the numbers shift
  slightly. The 50/50 benchmark in `main()` *does* get `Bsys.shift(1)`.
- Rolling-window audit (freefincal's methodology): tactical CAGR beats
  50/50 in **100.0% of 10Y windows (n=286)** and **100.0% of 15Y
  windows (n=226)**, vs published 90% (n=1336, from 1962) / 99%
  (n=1276) — stronger on our shorter, more bull-market-heavy window;
  same directional finding. (Our `__main__` uses a monthly-SIP
  comparison per the source; the code's `rolling_win_rate` uses
  lump-sum growth windows stepping monthly.)
- Paper map row states ours vs the source's claimed numbers.

## 12. Known deviations from the source

1. Equity leg = SPY (source's primary test: Sensex TRI; extended test we
   replicate: Shiller S&P 500 TRI).
2. Safe leg = VFISX (source: 1Y Treasury — same short-duration
   government economics).
3. Our window starts 1993 (SPY inception) vs the source's 1962/1900
   Shiller start.
4. Rolling audit uses lump-sum growth comparison; the source used
   monthly SIPs.

## 13. Pseudocode

```
INPUT: daily closes for SPY, VFISX
M = last observed trading-day row of each calendar month
ma6  = 6-month rolling mean of SPY month-end closes
ma12 = 12-month rolling mean of SPY month-end closes
for each signal month-end T:
    if ma12[T] is NaN:  w = {SPY: 0, VFISX: 1}        # warmup: safe leg
    elif ma6[T] > ma12[T]: w = {SPY: 1, VFISX: 0}     # strict >
    else:                  w = {SPY: 0, VFISX: 1}
B_d = monthly weights forward-filled to daily (decision-date aligned)
each month's position takes effect one trading day after T and is held
until the next signal
```
