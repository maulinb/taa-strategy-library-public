# Implementation Spec — BCM Sector Rotation Portfolios

**File:** `strategy_sector_bcm.py` (class `BCMSectorRotation`)
**Source:** Beaumont Capital Management, "BCM Sector Rotation
Portfolios" brochure (~2023, GIPS-verified).
URL: https://etf.investbcm.com/hubfs/Brochures/BCM%20Sector%20Brochure.pdf
**Replication status:** labeled reconstruction — process specified;
exact trend parameters not extracted (trend test + tier math are ours,
documented). **Do not attribute exact numbers to BCM.**
**Spec scope:** the `BCMSectorRotation` class and its single registry
mode (`MODE_REGISTRY` — note: this file names it `MODE_REGISTRY`).

## 1. Modes

| Mode | Rule |
|---|---|
| `bcm_sector` | The brochure rule as reconstructed: 11 XL* sectors each trend on/off; equal-weight "on" sectors with 20% cap; <5 on → +25% SPY; <4 on → SHY in 25% steps; long-only; monthly |

Per-mode parameters (module constants):

| Parameter | Value | Meaning |
|---|---|---|
| `SMA_D` | 200 | trend SMA window (trading days) |
| `MOM_MONTHS` | 6 | total-return momentum window (calendar months) |
| `VOL_D` | 60 | realized-vol window (trading days) |
| `VOL_MED_D` | 252 | trailing median window for the vol test (trading days) |
| `ELIG_DAYS` | 312 (= 60 + 252) | minimum trading-day history for a sector to be eligible |
| `SECTOR_CAP` | 0.20 | per-sector weight cap |
| `COST_BPS` | 0.0002 | 2bps on one-way turnover |

## 2. Universe (exact tickers and roles)

- **11 XL* sector ETFs** (fixed list `SECTORS_11`, stored in
  `config["sectors"]` — not in the ticker-role dict): XLB, XLC, XLE,
  XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE.
- Registry ticker roles (`config["tickers"]`):

| Role | Ticker | Meaning |
|---|---|---|
| `equity` | SPY | +25% broad-equity step when <5 sectors on |
| `short_bond` | SHY | defensive steps when <4 sectors on |

> **Flag:** the 11 sector tickers are NOT ticker roles — they live in
> `config["sectors"]` as a hardcoded list. Only `equity`/`short_bond`
> are roles. A reimplementation must keep this split.

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes for the 11 XL* ETFs from
  `data/sector_etf_prices_11.parquet` (`read_panel_parquet`).
- **Broad prices:** SPY/SHY daily closes. `main()` loads them via
  yfinance (`yf_closes(..., start="1998-01-01")`) and joins to the
  sector panel. **`run_daily_direct(prices_daily)` does NOT self-load
  them** — it indexes `prices_daily[cols]` directly and raises
  `KeyError` if SPY/SHY are missing. The runner must supply all 13
  columns (`DATA_SOURCES["yahoo"]` lists them).
- **Signal calendar:** month-end signals on actual last trading days
  (`month_end(px, "last")`); daily trend booleans are sampled at
  month-ends via forward-fill.

## 4. Signal computation (per month-end me)

Let n = number of "on" sectors. A sector s is **trend-on** iff ALL of:

1. **Price > 200d SMA:** `close_s(me) > SMA200_s(me)` (daily rolling,
   min_periods=200, sampled at me).
2. **6m momentum > 0:** `px_m[s](me)/px_m[s](me−6mo) − 1 > 0` (strictly;
   NaN → off).
3. **Low vol:** 60d realized vol (std of daily log returns) <
   trailing-252d median of itself (both sampled at me).
4. **Eligibility:** ≥ 312 trading days of history.

The brochure's "momentum + volatility + volume" becomes tests 1–3;
**volume is omitted** (shared panel has closes only — documented).

**Tier math** (labeled reconstruction of "<5 on → +25% SPY; <4 on →
SHY in 25% steps"; let n = on-count):

- **n ≥ 5:** 100% in on-sectors, equal-weight with 20% cap:
  `w = min(1/n, 0.20)` each. (The cap binds exactly at n=5; any dust
  goes to SHY — in practice unreachable since 1/n ≤ 0.20 for n ≥ 5.)
- **1 ≤ n ≤ 4:** 25% SPY; on-sectors share 25%×n equal-weight with
  20% cap each (`w_each = min(0.25, 0.20) = 0.20`); cap leftover
  (5%×n) goes to SHY; SHY takes the rest:
  `w_SHY = (0.75 − 0.25·n) + 0.05·n = 0.75 − 0.20·n`.
- **n = 0:** 25% SPY + 75% SHY.

Every row sums to 1.0. **Exception — see §14 flag 1:** at n=4 the
formula gives `w_SHY = −0.05` (25% SPY + 80% sectors − 5% SHY).

Also: a month-end is skipped (no row) if all sector momenta are NaN or
if SPY/SHY has no price that month-end.

## 5. Portfolio construction

Monthly target frame `Bm` (month-end rows, 13 columns). In
`run_daily_direct` it is forward-filled to daily (`B_d`); the file's
own `port_rets_` uses `B_exec = B_d.shift(1)` (Convention A); the
runner applies its own shift. No strip-until-valid: the eligibility
filter is the warmup mechanism — sectors join as their history builds
(XLRE 2015, XLC 2018); stripping would discard 15+ years.

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| Momentum exactly 0.0 | Off (strict `> 0`) |
| Vol exactly at its median | Off (strict `<`) |
| Close exactly at 200d SMA | Off (strict `>`) |
| n = 4 | Code yields −5% SHY — see §14 |

## 7. Costs

2bps on one-way turnover:
`turnover = B_exec.diff().abs().sum(axis=1)/2`;
`port = (B_exec·(X_d−1)).sum() − turnover·COST_BPS`.

## 8. Warmup, validity, and start of track record

- Binding: 312 trading days (vol-median eligibility) + 6 calendar
  months of momentum. XLRE/XLC join late via the eligibility filter.
- **Panel contract:** no `prepare_panel` override. The strategy does
  **not** self-load inside `run_daily_direct` — it consumes the
  supplied `prices_daily` (13 columns required). `main()` self-loads
  the sector parquet + yfinance broad prices and joins them before
  calling. In production the runner supplies the full panel
  (`DATA_SOURCES["yahoo"]` covers all 13 tickers).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end close; the full
  portfolio is rebuilt every month from the on/off snapshot.
- **Signal → execution:** Convention A — `B_d[t]` is the target decided
  at close t; positions held from the **next trading day**
  (`B_d.shift(1)` in the file's own path; runner shifts `res.B`).

## 10. Worked example

Month-end me, on-sectors = {XLE, XLF, XLI, XLK, XLU, XLV} (n=6):
each 1/6 ≈ 16.67%; SPY 0; SHY 0.

Month-end me, on-sectors = {XLE, XLF} (n=2): SPY 25%; XLE 20%, XLF
20%; SHY = 0.75 − 0.40 = 35%. (Sums to 100%.)

Month-end me, n=4: SPY 25%; four sectors at 20% each = 80%; SHY =
0.75 − 0.80 = **−5%** (see §14 — the code's arithmetic, faithfully
implementing the docstring's formula, goes short SHY here).

## 11. Reference results (for validation, not for fitting)

**No full-window headline CAGR/Sharpe/MaxDD is recorded in the
docstring — re-run before quoting.** The docstring says "our
full-window numbers recorded below honestly" and "Validated: ours
printed below (full window 2003-2026)" but **no numbers appear** —
flagged in §14. `main()` prints them per run but they are not
recorded in the file.

## 12. Known deviations from the source

1. Trend-on test is OUR reconstruction (brochure: "momentum +
   volatility + volume", no parameters): close > 200d SMA AND 6m
   momentum > 0 AND 60d vol < trailing-252d median.
2. Volume component omitted (no volume data in the shared panel).
3. Tier arithmetic is our labeled reconstruction (see §4).
4. 2bps costs (not in the brochure).

## 13. Pseudocode

```
INPUT: daily closes P for 11 XL* + SPY + SHY
px_m = month-end closes (last trading day)
mom6 = px_m[sec]/px_m[sec].shift(6) - 1
sma200 = P[sec].rolling(200).mean()
vol60  = std(log returns, 60d);  vol_med = vol60.rolling(252).median()
elig   = count(notna, 312d) >= 312
for each month-end me:
    if mom6[sec](me) all NaN: continue
    if SPY or SHY NaN at me: continue
    on = [s : elig and P[s]>sma200 and mom6[s]>0 (not NaN) and vol60<vol_med]
    n = len(on)
    if n >= 5:  row[on] = min(1/n, 0.20);  dust -> SHY
    elif n>=1:  row[SPY]=0.25; row[on]=0.20;
                row[SHY] = 0.75 - 0.20*n        # = -0.05 at n=4
    else:       row[SPY]=0.25; row[SHY]=0.75
    Bm[me] = row
B_d = Bm forward-filled to daily
# Convention A: positions from next trading day via B.shift(1)
```

## 14. Notes / honest ambiguity flags

1. **n=4 short-SHY (code governs):** at n=4 the implemented tier math
   yields 25% SPY + 80% in on-sectors − 5% SHY (105% gross, net
   100%). The docstring's own formula (`0.75 − 0.25·n + cap leftover`)
   produces the same −5%, so the code faithfully implements the
   documented formula — but the docstring's "long-only; no leverage"
   (A5) does NOT hold for the n=4 case. A reimplementation must
   reproduce the −5% (or document a change); do not silently floor at
   zero.
2. **Missing reference figures:** the docstring twice promises
   recorded full-window numbers ("recorded below honestly",
   "Validated: ours printed below (full window 2003-2026)") but
   contains none. Treat as **not recorded — re-run before quoting**.
3. **Sector tickers are not roles** (§2) — they are a hardcoded list in
   `config["sectors"]`.
4. **`run_daily_direct` requires SPY+SHY in the input panel**
   (`prices_daily[cols]` raises `KeyError` otherwise); only `main()`
   self-loads them via yfinance. The runner must supply all 13
   columns.
