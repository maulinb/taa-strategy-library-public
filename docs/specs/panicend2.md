# PANIC END x2 (Quantora "Q Market Breadth") — Builder-Grade Spec

**File:** `research/sandbox/sandbox_strategy_panicend2.py` (class `PanicEnd2`)
Source: Quantora, "Q Market Breadth" (TradingView indicator, open-source script),
https://www.tradingview.com/script/l8YeBG3G-Q-Market-Breadth/ — surfaced via
Quantocracy Quant Mashup, Oct 2026. Labeled reconstruction: the source publishes
the complete rule but no headline performance (only a live track-record table
whose values are not in the page text), so there is no return-level replication
target — validation is structural (cycle count, cycle gains, B&H context).

## Panel contract

PIT_MANAGED_UNIVERSE. The strategy ignores the runner's panel and loads its own
data: `data/taa_prices.csv` via `ensure_cache` plus `data/membership/sp500.csv`
(read directly, not via `ensure_cache`). No panel trimming is applied by the
runner (the PIT-managed exemption), because the strategy manages its own
universe and warmup.

## Universe

- Breadth universe: POINT-IN-TIME S&P 500 membership from
  `data/membership/sp500.csv` (date_added / date_removed, from 1996-01-01).
  A ticker counts toward breadth on day d when it is a member that day AND
  has a valid close AND a valid 50-day SMA. Days with fewer than 100 valid
  members return NaN breadth.
- Traded funds: SPY (`panicend2_spy`, the published fund) and QQQ
  (`panicend2_qqq`; the indicator calculates the same cycle live on QQQ too).
  SPY prices from 1993-01-29, QQQ from 1999-03-10 in `taa_prices.csv`.
- Prices: `taa_prices.csv` (1980+) ONLY — daily closes, trading days only
  (`dayofweek < 5`), rows with SPY NaN dropped. Datetime keys normalized to
  datetime64[ns]. Note: panel closes are dividend-adjusted; all gains, the
  52-week high, and the stop are computed on adjusted closes consistently.

## Signals (daily, event-driven — NOT month-end)

The indicator is daily by design; the build keeps its daily cadence.

1. **Breadth.** For each member, 50-trading-day SMA via
   `rolling(50, min_periods=40).mean()` (min_periods=40, not 50: the panel's
   weekend rows are NaN, and a strict 50 returns all-NaN — verified in
   testing). Breadth(d) = 100 * (# members with close > SMA) / (# members
   with valid close and SMA), NaN when fewer than 100 valid members.
   First valid breadth: 1996-01-02.
2. **Decision breadth (D2).** All decisions use `bdec[d] = breadth[d-1]`
   (breadth read from the previous daily close, per the indicator).
3. **PANIC END.** Day d is a PANIC END when `bdec[d] > 20` and
   `bdec[d-1] <= 20`.
4. **Chain.** The first PANIC END starts a chain (`count=1`, `first_end=d`).
   A second PANIC END within 60 calendar days of the first is the x2
   candidate. Three consecutive days with `bdec >= 30` between the ends
   resets the chain (`count=0`). If the second end arrives more than 60
   days after the first, the chain restarts with the second end as the
   new first (`count=1`). (D7) If the second end arrives in-window but
   SPY is NOT >= 10% below its 52-week high, the pair is spent and the
   second end starts a fresh chain.
5. **Correction filter.** On the x2 candidate day, SPY close must be
   `<= 0.90 * rolling-252-trading-day max of SPY close (min_periods=200)`.
   No entry while the 52-week high is NaN.
6. **Entry.** On a qualifying x2 day, the position is decided at close d
   (B[d] = 1.0 in the fund). Per repo Convention A it earns from d+1, i.e.
   entry is effectively one trading day later than the indicator's
   "close of the x2 day" (D3, labeled).
7. **Hold.** While in a cycle, a new dip of breadth below 20 does NOT end
   it. Each day update `peak = max(peak, close)`.
8. **Breadth-60 exit.** On the first day with `bdec >= 60`: gain =
   `close/entry_px - 1`. If gain < 2%, the cycle ends that day. Else the
   stop is armed at `entry_px * (1 + 0.5 * (peak/entry_px - 1))` (D4); if
   the close is already below the stop that day, the cycle ends that day.
9. **Armed exit.** Once armed, the cycle ends on the first day where
   `close < stop` OR `bdec < 20` (D5: "the next PANIC").
10. **Costs.** 0.2% per cycle, deducted from the portfolio return on the
    first earned day of the cycle (the day after the entry decision).
11. **Cash.** Out of cycle the portfolio is 100% CASH earning 0% (D6).
    A real implementation would earn the T-bill rate; full-window CAGRs
    here are a floor.

## Modes

| Mode | Fund | Notes |
|---|---|---|
| `panicend2_spy` | SPY | The published fund. 14 completed cycles, 1996-2026. |
| `panicend2_qqq` | QQQ | Same breadth cycle, same SPY correction filter. 13 completed cycles (the 1998 cycle is absent: QQQ prices start 1999-03-10). |

## Validation (run 2026-10-24, net of 0.2%/cycle, cash at 0%)

- `panicend2_spy`: CAGR 2.10% / Sharpe 0.33 / Vol 7.18% / MaxDD -26.68%
  (1996-01-02 -> 2026-10-21). SPY B&H same window: 10.45% / 0.62 / -55.19%.
  Worst episode: peak 1999-07-16 -> trough 2002-07-23 (-26.68%).
- `panicend2_qqq`: CAGR 2.82% / Sharpe 0.33 / Vol 9.92% / MaxDD -32.81%.
  QQQ B&H same window: 10.77% / 0.52 / -82.96%.
- Cycle log (SPY): 14 completed, 11/14 positive, mean cycle gain +4.98%:
  1998-09-14 -> 1999-09-24 +25.38% (panic); 2002-06-28 -> 2002-08-23 -4.41%
  (breadth-60, gain < 2%); 2002-10-14 -> 2003-01-24 +2.57% (stop);
  2003-02-19 -> 2003-03-31 -0.12% (stop); 2008-07-23 -> 2008-08-11 +1.98%
  (breadth-60, gain < 2%); 2008-12-08 -> 2009-01-07 +0.45% (stop);
  2010-07-08 -> 2010-08-11 +2.00% (stop); 2011-09-08 -> 2011-10-11 +1.07%
  (breadth-60, gain < 2%); 2015-09-28 -> 2016-01-08 +2.69% (stop);
  2020-04-13 -> 2020-05-01 +2.59% (stop); 2022-05-25 -> 2022-07-26 -1.21%
  (breadth-60, gain < 2%); 2022-10-19 -> 2022-11-02 +1.73% (stop);
  2023-03-17 -> 2023-09-22 +11.17% (panic); 2025-04-23 -> 2026-03-23
  +23.81% (panic). No completed cycle 2016-2019.
- Cycle-count gap (DISCLOSED, not tuned away): ours 14 completed cycles in
  1996-2026 vs the indicator's published 9 since 1993. Plausible causes:
  (a) our breadth is computed from the repo PIT panel, not S&P's S5FI;
  (b) the D7 chain-restart reading may be looser than the author's
  implementation; (c) the author's "9" may reflect the history loaded on
  a particular chart. The rule was NOT tuned to force 9.
- Verdict: PARTIAL-STRUCTURAL. The rule is complete and implemented
  literally; the cycle count does not match the published 9, and there is
  no published return target. Both modes trail buy-and-hold by ~8pp/yr:
  the rule is in the market only ~10% of days. The indicator makes no
  B&H-beating claim; the honest read is that PANIC END x2 is a selective
  turning-point marker, not a return engine. Promotion recommendation:
  HOLD in sandbox unless Maulin wants a documented rare-event timing
  sleeve — the negative-vs-B&H profile should be stated plainly on any
  promotion.

## How to reproduce

```
python3 research/sandbox/sandbox_strategy_panicend2.py
```

Runtime ~15 s. No new data files are created (uses `taa_prices.csv` +
`membership/sp500.csv`, both already in the repo).
