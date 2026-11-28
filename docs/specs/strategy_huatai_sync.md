# Implementation Spec — Huatai Global Synchronized Timing Allocation

**File:** `strategy_huatai_sync.py` (class `HuataiSyncTiming`)
**Source:** 林晓明 (Lin Xiaoming) & 刘志成 (Liu Zhicheng) (2017-06-13),
《全球多市场择时配置初探》 ("A Preliminary Study on Global Multi-Market
Timing Allocation"), Huatai Securities quant research, cycle-timing
series. URL: crm.htsc.com.cn/doc/2017/10750101/128dcb8e-5319-4986-9f38-39e2e25b1f08.pdf.
The per-index YoY rule was verified against the report's full text
(p.24: "An > mean(An−1, An−2, An−3)时开仓，反之平仓").
**Replication status:** labeled reconstruction + adaptation (universe,
bar frequency, and cash leg adapted — see §11).
**Spec scope:** the `HuataiSyncTiming` class and its 2 registry modes.

## 1. Modes

| Mode | When breadth ≥ 5/10 bullish | When breadth < 5 |
|---|---|---|
| `huatai_sync` | Equal-weight all 10 ETFs (1/10 each) | 100% BIL |
| `huatai_sync_spy` | 100% SPY | 100% BIL |

`huatai_sync_spy` applies the same global breadth vote as a single-index
timer (report section 4: the unified signal). `MODE_REGISTRY` maps each
mode name → the `HuataiSyncTiming` class.

## 2. Universe (exact tickers and roles)

The report times 11 global indexes; 深证成指 (Shenzhen Component) has no
US-listed ETF proxy in the library's price file, so it is omitted and
the report's **absolute breadth threshold (≥ 5)** is kept on the
remaining 10:

`UNIVERSE = ["FXI", "EWH", "SPY", "DIA", "QQQ", "EWJ", "EWU", "EWQ", "EWG", "EWA"]`

(FXI = 上证综指 proxy, EWH = 恒生, SPY = 标普500, DIA = 道琼斯,
QQQ = 纳斯达克, EWJ = 日经225, EWU = 富时100, EWQ = CAC40,
EWG = DAX, EWA = 澳洲标普.)

**Cash:** `CASH = "BIL"`.

**Important:** both modes declare `self.tickers = UNIVERSE + [BIL]`
(11 tickers) — the breadth vote needs all 10 indexes even in the
SPY-only trading mode. There is no per-mode tickers dict in
`MODE_REGISTRY`; declaring only [SPY, BIL] for the spy mode starved
`_breadth()` of inputs (KeyError, fixed Oct 12, 2026). Documented in
code.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (total-return ETFs; the report used
  price indexes — our adaptation uses total-return ETF prices).
- **Signal calendar:** month-end closes = last tradable day of each
  calendar month in the panel (`_last_tradable_day_index`), forward-filled.
- **Panel contract (Oct 18, 2026):** the class does **not** override
  `Algo.prepare_panel` — the runner applies the **default trim** (common
  valid period across the 11 tickers). Inside the engine:
  `compute_valid_start_date` does `ffill().dropna()` over the 11 tickers
  (leading NaNs — pre-inception — dropped; later NaNs forward-filled),
  and the track record starts at the first overlapping valid date.
  `run(S)` → `run_daily_direct(S)` directly (no additional strip call).

## 4. Signal computation (per month-end n)

Constants: `YOY = 12` (months), `MA_WIN = 3`, `BULL_MIN = 5`.

**Step 1 — log YoY series:** `A_n = ln(P_n / P_{n−12})` per index, on
month-end closes.

**Step 2 — per-index timing signal (report p.24):** index is **bullish**
iff `A_n > mean(A_{n−1}, A_{n−2}, A_{n−3})` — **strict** greater-than.
Implemented as `(a > a.shift(1).rolling(3).mean())`; rows where either
side is NaN get NaN (no signal, no zero-filling).

**Step 3 — global breadth vote:** `breadth(n)` = count of bullish
indexes. If **any** of the 10 indexes lacks a valid signal that month,
breadth is NaN (`.where(sig.notna().all(axis=1))`) — the vote requires
all 10 inputs.

**Step 4 — risk-on/off:** `risk_on(n)` iff `breadth(n) ≥ 5` (NaN →
False, i.e. defensive).

**Warmup:** the first valid breadth needs 12m YoY + 3m MA + 1m shift =
**16 months** of month-end history; before the first valid breadth
reading, weights are zero (no zero-filling, no allocation).

## 5. Portfolio construction

- `huatai_sync`: risk-on → 1/10 in each of the 10 ETFs; risk-off →
  100% BIL.
- `huatai_sync_spy`: risk-on → 100% SPY; risk-off → 100% BIL.
- Monthly weights forward-filled onto the daily index, held constant
  between month-ends. Long-only; weights sum to 1.0 on every live
  month (0.0 before the first valid breadth).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Per-index bullish test | Strict `A_n > mean(...)`; equality → flat (not bullish) |
| Breadth threshold | `≥ 5` of 10 (absolute; kept from the report's 5-of-11) |
| Missing index signal | Whole-month breadth NaN → defensive (BIL) |
| Pre-warmup | Zero weights (no allocation before first valid breadth) |

## 7. Warmup, validity, and start of track record

- **16-month signal warmup** (12 YoY + 3 MA + 1 shift), panel-relative.
- Track record starts at `compute_valid_start_date` = first date with
  overlapping valid data across all 11 tickers (after ffill of interior
  NaNs). With BIL from 2007-05-30, the reference window starts
  2007-05-30.
- No positivity/validity check beyond non-NaN.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly; the full portfolio flips between risk-on and
  BIL on the breadth vote each month-end.
- **Signal → execution:** Convention A — B[t] = weights decided at
  close t; the runner applies the single execution shift (T+1).
  No lookahead. (Code comment notes next-day-open execution via the
  library's single-shift convention.)

## 9. Costs

- **None modeled.** Figures are gross; the strategy can flip the entire
  book monthly at breadth turning points (whipsaw cost is real but
  unmodeled).

## 10. Reference results (for validation, not for fitting)

Report (1996 → 2017, 11 price indexes, Wind):
global sync **7.32% CAGR / 8.75% vol / −26.62% MaxDD / Sharpe 0.8359**;
equal-weight 4.73% / 13.81% / −54.27% / 0.3428; risk parity
4.37% / 12.96% / −51.78% / 0.3375; unified signal on SPX 6.61% /
12.01% / −30.03% / 0.5502 vs SPX 6.53% / 19.42% / −56.78% / 0.3364.

Ours (10-ETF total-return universe, 2007-05-30 → 2026-10-12, BIL cash,
**fresh Yahoo pull Oct 12, 2026**):
- `huatai_sync`: **5.75% / 0.50 / −22.13%** (risk-on 131/250 months)
- `huatai_sync_spy`: **7.36% / 0.71 / −17.00%**
- EW10 benchmark on our window: 8.74% / 0.43 / −58.36%.

⚠️ **STALE / data-caveat flag:** on Oct 12, 2026 the library's
`data/taa_prices.csv` had EWH/EWU/EWQ/EWA/DIA **truncated at
2001-01-17** (bad Yahoo merge during a cache refresh). With those
columns dead, breadth can never reach 5 on recent data and the strategy
degenerates to 100% BIL. The figures above use the fresh direct pull
(`/tmp/huatai_etf.csv` — ephemeral; re-pull to reproduce). **Do NOT
trust huatai_sync results computed from the truncated panel — re-run
before quoting.**

The signature check holds across windows: Sharpe 0.50 vs 0.43 and MaxDD
−22.1% vs −58.4% (paper: −26.62% vs −54.27%) — the breadth filter
quarters the global drawdown. Breadth reaches both 10/10 and 0/10: the
vote genuinely detects synchronized regimes.

## 11. Known deviations from the report

1. **Universe:** 10 US-listed ETF proxies for the report's 11 indexes;
   Shenzhen Component omitted (no US ETF); absolute threshold kept at
   ≥ 5.
2. **Bar frequency:** the report is ambiguous on bar frequency for the
   YoY series — we implement the monthly library convention
   (last-tradable-day signals); total-return ETF closes instead of the
   report's price indexes.
3. **Cash leg:** BIL (the report's Wind backtests assume zero-rate
   cash).
4. **Execution:** next-day execution per library convention.
5. Windows and universes differ from the report, so our figures are a
   mechanism check, not a number match.

## 12. Pseudocode

```
INPUT: daily adjusted closes P for the 10 ETFs + BIL (runner-trimmed to common valid period)
M = last tradable day of each calendar month;  Pm = P.loc[M].ffill()
A = ln(Pm / Pm.shift(12))                                   # log YoY, per index
bullish = A > A.shift(1).rolling(3).mean()                  # strict; NaN where inputs missing
breadth = bullish.sum(axis=1); breadth = NaN unless all 10 valid
risk_on = (breadth ≥ 5).fillna(False)
first = first valid breadth (≈16 months in)
for each month-end n ≥ first:
    if mode == huatai_sync:  w = 1/10 each ETF if risk_on else {BIL: 1.0}
    else:                    w = {SPY: 1.0} if risk_on else {BIL: 1.0}
    emit w as decided-at-close-n weights (runner applies T+1)
forward-fill monthly weights onto the daily index from the valid start date
```
