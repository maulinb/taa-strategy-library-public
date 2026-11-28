# Implementation Spec — Vrba Macro-Timing (Improving on Buy and Hold)

**File:** `strategy_vrba.py` (class `Vrba`)
**Source:** Georg Vrba, P.E. (2010), "Improving on Buy and Hold: Asset
Allocation Using Economic Indicators," Advisor Perspectives (Aug 24,
2010); and the 2013 update, "Improving on Buy and Hold: Updated Model
Description" (Feb 27, 2013). Local PDF:
`docs/literature/Improving-on-Buy-and-Hold-Model-Desription-2-27-13.pdf`.
**Replication status:** LABELED RECONSTRUCTION (not a verified
replication). The paper's signal logic (all EMAs, slopes, thresholds)
is implemented as published, BUT the ECRI WLI/WLIg data is proprietary
and replaced by a FRED composite proxy [R1–R3].
**Spec scope:** all 3 registry modes (`vrba_lei_proxy`, `vrba_2010`,
`vrba_2013`). `vrba_lei_proxy` and `vrba_2010` are the same 2010 spec
(two registry labels, identical code path).

## 1. Modes

| Mode | Spec | Type-A sell |
|---|---|---|
| `vrba_lei_proxy` | 2010 | Fixed 13-week (65-trading-day) delay after basic sell |
| `vrba_2010` | 2010 | Same as `vrba_lei_proxy` (identical behavior) |
| `vrba_2013` | 2013 | Fires the day after 30-day CCI(SPX) > 100 for 3 consecutive days, within 65 days of the basic sell; cancelled by a buy first |

All modes: binary 100% SPY / 100% cash (cash = BIL as the Fed-Funds leg,
[R5]), daily signals, one shared state machine.

## 2. Universe (exact tickers and roles)

- `funds = investable = ["SPY", "BIL"]`. Roles: `SPY` = equity leg;
  `BIL` = cash leg (the paper's "cash at Fed Funds" is modeled as BIL —
  [R5], basis-points difference, documented not adjusted).
- The S&P 500 price input is `prices_daily["SPY"]` (with dividends; the
  paper used the price index ex dividends — [R5]).
- Macro inputs are NOT tickers — they come from FRED/file caches (§3).

## 3. Data inputs and point-in-time timing

Macro inputs (all daily or ffilled to daily on the price index `idx`):

- **Fed Funds (DFF, daily; falls back to FEDFUNDS monthly)**, decimal.
- **DGS10 / DGS2 (daily)**; **[R3]:** pre-1976-06-01 the 1-year yield
  (DGS1/GS1) substitutes for the 2-year in FRR2-10.
- **WLI proxy [R1] (OUR SPEC):** built at WEEKLY (W-FRI) frequency, then
  ffilled to daily. Components, each z-scored on a trailing 5-year
  (260-week) window, equal-weighted, then 4-week-MA smoothed:
  1. inverted ICSA initial claims (weekly, at native frequency from
     `data/fred_cache.csv` — NO live download),
  2. log of the S&P 500 weekly close (from the price panel's SPY),
  3. yield spread DGS10 − TB3MS (weekly mean of the cached monthly
     series, ffilled to weekly — DGS10/TB3MS are monthly in the cache,
     so the spread is a monthly step function, where the pre-fix code
     used live daily yields),
  4. log building permits PERMIT (monthly, from `data/fred_cache.csv`).
  `WLI_used = proxy_z + 5.0` (shift is OUR SPEC; level lands ~2–8 vs the
  paper's (WLI−50)/10 range ~0–10). **Fail-loud (audit D1, Nov 2026):**
  a missing component raises RuntimeError — the composite NEVER runs
  degraded. (Pre-fix, the three FRED components were fetched live via
  `pandas_datareader` and silently dropped on failure; the Nov 14–15
  rerun ran all 3 modes on a stocks-only proxy.)
- **WLIg proxy [R2]:** ECRI's reverse-engineered formula at daily
  frequency — `MA1 = 20d MA of WLI_used`, `MA2 = 260d MA of MA1`,
  `WLIg = 100×((MA1/MA2)^2.0 − 1)`, `WLIg_used = WLIg/200 + 1`.
- **2013 spec only:** CPI YoY (CPIAUCSL, monthly, ffilled) and TB3MS for
  `real_rate = avg(3m, 2y, 10y) − inflation`; ^GSPC OHLC from
  `data/gspc_ohlc_cache.csv` (falls back to live yfinance download; in
  offline/snapshot mode raises RuntimeError instead) for the 30-day CCI.
- **FRED cache:** `data/fred_cache.csv` (monthly, except ICSA/CLAIMSx
  at native weekly frequency; built by `data/pull_fred_cache.py`, which
  pulls ICSA + AMDMNOx/CLAIMSx/CMRMTSPLx — audit D1/D13, Nov 2026).
  `vrba_proxy_cache.csv` is declared in DATA_SOURCES and as `VRBA_CACHE`
  but is **never read by the code — dead declaration**.
- `DATA_SOURCES` fred: CPIAUCSL, DFF, DGS1, DGS10, DGS2, FEDFUNDS, ICSA,
  PERMIT, TB3MS; csv: fred_cache.csv, gspc_ohlc_cache.csv,
  vrba_proxy_cache.csv; yahoo: BIL, SPY, ^GSPC.

## 4. Signal computation (per trading day i, state machine)

Paper EMA alphas (daily): FRR 0.015, SPX 0.050, WLI-long 0.010,
WLI-short 0.100, WLIg-long 0.050, WLIg-short 0.400. EMA via
`ewm(alpha, min_periods=1, adjust=False)`.

Derived series:
- `FRR2-10 = {[(1+i10)^10/(1+i2)^2]^(1/8) − 1} / i10` (yields decimal,
  clipped ≥ 1e−6).
- Slopes as RATIOS `s_t/s_{t−n}` (>1 = rising): 20d of
  [long-EMA(WLI)+1], 5d/20d/120d of [long-EMA(WLIg)+1]; SPX slope as
  dollar change `EMA(SPX).diff(35)`.
- Crosses: `cross_down` = short-EMA(WLIg) crosses below long-EMA(WLIg);
  `cross_up` = crosses above. Bottoms: local minima of the short EMAs
  (lower than both neighbors), searched back 60 days for buys.
- Fed Funds: 6m max = rolling-126d max (min_periods 60); **5y max =
  rolling-1260d max (min_periods 600) — [P0-2 FIX], the paper's 5-year
  high, not 20 months**; 2013 X-range: `X = max130 − min650`,
  `X > max130(X) − 0.005`.

A day is skipped (position stays NaN) until ALL of short/long
EMA(WLIg), EMA(FRR), Fed Funds, 120d WLIg slope, and the 6m Fed-Funds
max are non-NaN.

### SELL side

**Basic sell** (once per 100 days — later basic sells within 100 days
eliminated):
- Common: `cross_down` AND `long-EMA(WLIg) > 1.0` (positive growth) AND
  declining vs prior day.
- 2010: AND (`EMA(FRR) ≤ 1.00` OR `EMA(FRR) > 1.175`) AND
  `FedFunds > 6m-max − 0.005`.
- 2013: AND (`EMA(FRR) ≤ 1.00` OR `real_rate < −0.01`) AND the X-range
  condition.
- Recorded in `basic_sell_dates`.

**Type A:**
- 2010: 65 trading days (13×5) after each basic sell → sell if in
  market.
- 2013: from the basic sell, watch the 30-day CCI of ^GSPC
  (`(TP − SMA30)/(0.015 × mean-deviation)`, Lambert's 0.015 constant);
  if CCI > 100 on days i−1, i−2, i−3 → sell on day i (the day AFTER the
  3rd day). Watch expires 65 days after the basic sell. A buy signal
  cancels the watch.

**Type B:** after a basic sell (within 365 days): the 5d slope of
[long-EMA(WLIg)+1] CROSSES below the 20d slope (was ≥, now <) → sell if
in market. Must be a crossing, not just a level.

**Type C:** the 120d slope of [long-EMA(WLIg)+1] crosses below 1.015
(from ≥ 1.015); then if it falls below 0.980 within 252 days while
`35d-$ slope of EMA(SPX) > 0.005 × EMA(SPX)` (market modestly rising) →
sell if in market; otherwise the 1-year watch expires.

### BUY side (only when out of market)

**Type A:** `cross_up` AND short-EMA(WLIg) < 1.000 AND it bottomed
within 60 days AND 20d slope of [long-EMA(WLIg)+1] > 1.000 AND 20d
slope of [long-EMA(WLI)+1] ≤ 1.000 (WLI flat/declining) AND short-EMA
(WLI) bottomed within 60 days AND `FedFunds ≤ 5y-max − 0.025` (dropped
≥ 2.50% from the 5-year high — [P0-2 FIX]). 100-day elimination between
buys.

**Type B:** Type-A WLIg conditions (ex Fed Funds) AND `EMA(FRR) >
1.050` AND 20d slope of [long-EMA(WLI)+1] > 1.000 (WLI rising — the
"later recovery" variant; replaces Type A's flat/declining WLI
condition). No Fed-Funds condition.

**Type C:** 120d slope of [long-EMA(WLIg)+1] is between 0.975 and 1.010
AND above long-EMA(WLIg) AND `(long-EMA(WLIg) − short-EMA(WLIg)) < 0.005`
— [P0-1 FIX]: the paper's "short minus long > −0.005" means the EMAs
are close together, implemented as `(long − short) < 0.005`.

### [R7] Minimum 30-day holding period (OUR SPEC — the paper has none)

No signal (buy or sell) fires unless `i − last_signal_idx ≥ 30`. This
dampens proxy-noise whipsaws.

## 5. Portfolio construction

- `pos[i]` ∈ {1.0 in, 0.0 out} from the state machine (NaN before
  inputs valid). Weights: `SPY = pos`, `BIL = 1 − pos`, only on valid
  (non-NaN) days.
- Binary 100/0 — no partial exposure, no leverage.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Basic-sell repeats | Eliminated within 100 days |
| Buy repeats | Type A/B eliminated within 100 days |
| Sell-then-buy / buy-then-sell | 30-day minimum between ANY signals [R7] |
| Type C 1.015/0.980 | Cross-through (≥→<), not touch; 1-year expiry |
| 2013 Type-A CCI | Strictly > 100 on all 3 prior days |

## 7. Warmup, validity, and start of track record

- `min_history_months = 36` (constructor).
- `compute_valid_start_date` = first valid SPY date + **7×365 days**
  (covers the 260d WLIg MA2 + 5y z-score warmup + EMA/slope warmup).
- The state machine additionally requires all decision variables
  non-NaN (so effective start can be later).
- Position starts "in market" once signals are valid (`in_market =
  True` initial) — the paper's 10/20/66 trend-model initial buy [R6] is
  NOT replicated.

## 8. Rebalance schedule and execution timing

- **Daily** signals; position changes on the signal day.
- **CODE QUIRK — self-applied lag:** `run_daily_direct` returns
  `daily_weights.shift(1)` — the strategy bakes a one-day lag into B
  itself ([R4] "positions apply from the next trading day"). Under the
  current runner, which applies its unconditional `B.shift(1)`, this
  produces a **2-day total execution lag** from the signal day. A
  builder reproducing runner behavior must apply both shifts.
- The file's own `main()` stats use `(B.shift(1) * (X − 1))` on the
  already-shifted B — again the runner-equivalent 2-day lag.

## 9. Panel contract

- **Runner default** — no `prepare_panel` override — but the strategy is
  heavily self-loading: the FRED cache CSV only (no live FRED downloads
  — audit D1, Nov 2026) and the ^GSPC OHLC cache. The runner's price
  panel supplies only SPY/BIL closes.
- `DATA_SOURCES` declares the fred series and cache CSVs (§3).
- Offline/snapshot mode: missing ^GSPC cache → RuntimeError (no live
  Yahoo download).

## 10. Reference results (for validation, not for fitting)

- Paper claims: 13.48%/yr (1966→2013, ex dividends, cash at Fed Funds
  when out); 15.06%/yr from 1980; 13.78%/yr from 1990; invested 71% of
  the time.
- Ours (audit D1 re-measurement, Nov 15 2026 — targeted vrba-only
  runner trial, exit 0, 3/3 modes, data as-of 2026-11-10, SPY/BIL):
  `vrba_lei_proxy` (2010 spec) **9.57% / 0.67 / −33.72%**
  (2014-05-28→2026-11-10); `vrba_2010` identical **9.57% / 0.67 /
  −33.72%**; `vrba_2013` **8.93% / 0.62 / −33.72%**. The Nov 14–15
  full-library rerun figures (5.91% / 0.47) ran on a silently degraded
  stocks-only WLI proxy (live FRED downloads failed under
  TAA_OFFLINE=1) and are NOT canonical.
- **Appendix C signal-date match (honest negative):** 2/25 (2010 spec),
  1/25 (2013 spec) at ±60 calendar days, same side — the FRED proxy
  does not reproduce ECRI-driven signals. (The SOURCE header's "0/19"
  line is superseded by these figures; do not quote 0/19 as current.
  Note the denominator changed 19→25 with the updated 2013 Appendix C
  list.)
- **P0-bug note:** fixing the Oct 2026 P0 bugs REDUCED CAGR from 9.77%
  to 8.68% — the bugs were accidentally beneficial on proxy data. Do
  not chase the 9.77%.

## 11. Known deviations from the source

1. [R1] WLI/WLIg proprietary → FRED composite proxy (inverted claims +
   SPX + yield spread + permits, z-scored, +5.0 shift); WLIg via
   reverse-engineered ECRI formula [R2]. **Signal dates will NOT match
   Appendix C.**
2. [R3] 1y yield proxies the 2y pre-1976 in FRR2-10.
3. [R4] Next-trading-day execution (library standard) vs the paper's
   signal-day trading; the code self-applies one shift (§8 quirk).
4. [R5] Cash at Fed Funds modeled as BIL; equity leg is SPY total
   return vs the paper's price index ex dividends.
5. [R6] The 10/20/66 initial trend-model buy is not replicated.
6. [R7] 30-day minimum holding period (our spec; the paper has none).
7. RecessionAlert RFE not implemented (paid; paper shows +0.19–0.28%/yr).
8. `vrba_proxy_cache.csv` is declared but never read (dead file reference).

## 12. Pseudocode

```
INPUT: daily SPY/BIL closes; FRED series (fred_cache.csv only — no live downloads); ^GSPC OHLC (2013)
Build WLI_used (weekly composite, [R1]) -> WLIg_used ([R2], daily)
EMAs (alphas .015/.050/.010/.100/.050/.400); slopes as ratios; FRR2-10
for each trading day i (skip until all inputs valid):
    BASIC SELL? cross_down(WLIg) & longWLIg>1 declining & curve & FedFunds
        -> record date (100d elimination)
    TYPE A: 2010: 65 trading days after basic sell -> sell
            2013: CCI30 > 100 on i-1,i-2,i-3 within 65d of basic sell -> sell (buy cancels)
    TYPE B: 5d-slope crosses below 20d-slope within 365d of basic sell -> sell
    TYPE C: 120d-slope <1.015 then <0.980 within 252d, SPX rising -> sell
    TYPE A BUY: cross_up & shortWLIg<1 & bottoms & slopes & FedFunds <= 5y max - 2.5%
    TYPE B BUY: same ex-FedFunds & FRR>1.050 & WLI slope>1
    TYPE C BUY: 0.975<slope120<1.010 & slope>longWLIg & (long-short)<0.005
    any signal requires >= 30 days since last signal [R7]
    pos = 1 (SPY) / 0 (BIL)
OUTPUT: B = daily_weights.shift(1)   # strategy's own lag; runner shifts again
```
