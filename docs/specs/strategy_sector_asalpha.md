# Implementation Spec — AllocateSmartly Sector Rotation with Fama-French Alphas

**File:** `strategy_sector_asalpha.py` (class `SectorAsAlphaAlgo`)
**Source:** AllocateSmartly, "Sector Rotation with Fama-French Alphas"
(~2018; a test of Sarwar, Mateus & Todorovic 2017 — paper name withheld
by AS). URL: https://allocatesmartly.com/sector-rotation-fama-french-alphas/
(read live 2026-10-10; rule text verified).
**Replication status:** verified (rule); **verdict negative**
(documented below — the strategy is kept as a faithful negative
result).
**Spec scope:** the `SectorAsAlphaAlgo` class and its single registry
mode (`MODE_REGISTRY` — note: this file names it `MODE_REGISTRY`).

## 1. Modes

| Mode | Rule |
|---|---|
| `asalpha` | Trailing-36m (skip 2) FF5 alpha; buy ALL positive-alpha sectors equal-weighted; hold one month |

Per-mode parameters (module constants):

| Parameter | Value | Meaning |
|---|---|---|
| `ALPHA_WINDOW` | 36 | trailing month-ends for the FF5 alpha OLS (AS-specified) |
| `ALPHA_SKIP` | 2 | most recent month-ends skipped (AS-specified FF-publication-lag fix) |
| `COST_BPS` | 0.0002 | 2bps on turnover |
| `min_history_months` | 39 (= 36 + 2 + 1) | Algo-level warmup passed to `super().__init__` |

## 2. Universe (exact tickers and roles)

- **10 SPDR sector ETFs** (AS says "10 SPDR ETFs" without naming them;
  we use 11 minus XLC — XLC launched Jun 2018 and cannot have 36m
  history for most of the test; XLRE kept — documented assumption):
  XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE.
- Registry ticker roles: `{"cash": "BIL"}`. The cash leg is filled from
  a **synthetic daily T-bill series built from the FF5 RF column**
  (BIL ETF starts 2007 only): `r_d = (1 + RF_M)^(1/n_M) − 1` spread
  evenly over the trading days of month M; missing tail months use the
  last observed RF. The synthetic series is appended as a `"BIL"`
  column to the price panel.

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`
  (self-loaded; on clean builds without the parquet, falls back to the
  shared price cache via `data_loader.load_prices_with_fallback`).
- **Factors:** `data/french_ff5_monthly.parquet` (FF5 factors + RF),
  indexed to month-ends.
- **Signal calendar:** month-end signals (`month_end(px, "last")`).

## 4. Signal computation (per signal month-end t)

`ff5_alpha_panel`: at signal month-end t, OLS of each sector's excess
returns on the 5 factors over the 36 months **ending 2 months before
t** — i.e. for common-index position i (i ≥ 36+2−1), the regression
window is rows `[i−37, i−2]`:

- `y` = sector excess returns (total return − RF), `X` = [1, Mkt-RF,
  SMB, HML, RMW, CMA] (all in decimal monthly units).
- `alpha = coef[0]` (intercept, monthly units) via `lstsq`.
- NaN unless all 36 months are valid for that sector; a month with any
  NaN factor row is skipped for all sectors.

`build_weights`: at each month-end with any valid alpha:

- `pos` = sectors with alpha > 0 (strictly). If none → **100% T-bills**
  (our spec for AS's unspecified edge case; **never triggered in the
  full 2002–2026 sample**).
- Else equal-weight: `1/len(pos)` in each positive-alpha sector.
- Held exactly **one month**; monthly rebalance.

## 5. Portfolio construction

Monthly target frame `Bm` (month-end rows, 11 columns = 10 sectors +
cash), decision weights per Convention A. `run_daily_direct`
forward-fills to daily (`B_d`); the runner/`AlgoResult` applies the
one-day execution shift. The file's own `port_rets_` uses
`exec_w = B_d.shift(1)` — consistent with Convention A (unlike the
compass file's unshifted path).

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| Alpha exactly 0.0 | Not positive → excluded (strict `> 0`) |
| Zero positive-alpha sectors | 100% T-bills (never observed in-sample) |
| Sector with < 36 valid months | NaN alpha → unpickable |
| XLRE pre-2015 | Handled per-sector by the NaN rule (no panel strip — see §8) |

## 7. Costs

2bps on one-way turnover:
`turnover = exec_w.diff().abs().sum(axis=1)/2`;
`port = (exec_w·(X_d−1)).sum() − turnover·COST_BPS`.

## 8. Warmup, validity, and start of track record

- First valid signal needs 36 + 2 month-ends of joint sector+FF5
  history → first live month-end **2002-02-28** in the reference data.
- `min_history_months = 39` at the Algo level.
- **Panel contract:** no `prepare_panel` override. The strategy
  **self-loads** the sector parquet + FF5 parquet. `_with_sector_panel`
  keeps a supplied `prices_daily` only if it already contains all 10
  sector ETFs; otherwise it uses the self-loaded sector panel and
  left-joins the supplied panel's non-sector columns. The runner panel
  contract is effectively moot.
- The code explicitly does NOT strip-until-all-tickers-valid: XLRE
  (starts 2015) joins via the per-sector NaN rule, and stripping would
  discard 15+ years of history.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end close; the full
  portfolio is rebuilt every month (all positive-alpha sectors,
  equal-weighted).
- **Signal → execution:** Convention A — `B[t]` decided at close t,
  held from the **next trading day** (runner/`AlgoResult` `B.shift(1)`;
  the file's own `exec_w` matches). This was the 2026-10-15 #144 fix:
  previously an inner `.shift(1)` baked the lag into the returned B and
  the runner double-lagged by two days.

## 10. Worked example

Signal month-end t = 2021-06-30. Trailing-36m (through 2021-04-30)
FF5 alphas: XLE +0.31%/mo, XLF +0.12%, XLK +0.08%, XLI −0.05%,
others negative or NaN. Positive set = {XLE, XLF, XLK} → each 1/3 at
the June month-end close; held through July; T-bills 0. August signal
re-runs the 36m OLS on the window shifted one month forward.

## 11. Reference results (for validation, not for fitting)

Docstring validation (2026-10-10 and 2026-10-11; monthly signals; 2bps;
next-trading-day):

| | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `asalpha` | 2002-02-28 → 2026-10-09 | **10.74%** | **0.58** | **−49.84%** |
| EW-10 benchmark | same | 9.92% | 0.55 | −52.53% |

Edge over benchmark: +0.82pp CAGR, +0.03 Sharpe. Active-return t-stat
**0.87** (297 months) — edge indistinguishable from noise. Matches
AS's claimed "marginally perhaps" / "do not appear to have significant
predictive ability" — **documented negative, faithfully replicated**.

## 12. Known deviations from the source

1. "10 SPDR ETFs" — AS does not name them; we use 11 minus XLC
   (documented assumption).
2. AS tested from 1993 (impossible for ETFs; presumably FF industry
   portfolios pre-1999) — we start at ETF inception (1998-12-22).
3. Zero-positive-alpha fallback to T-bills is our spec (edge case
   unspecified by AS).
4. Cash = daily T-bill proxy from FF5 RF (BIL ETF starts 2007 only).
5. 2bps costs (not in AS's test description).

## 13. Pseudocode

```
INPUT: daily sector closes P (10 ETFs), monthly FF5 factors F (+RF)
cash_d = daily T-bill returns from RF spread evenly within each month
P["BIL"] = cumprod(1 + cash_d)                    # synthetic cash column
pxm = month-end closes; ret_m = pct_change(pxm)
common = ret_m.index ∩ F.index
for each month-end i in common with i >= 36+2-1:
    window = rows [i-37, i-2]                      # 36m, skipping 2
    for each sector with 36 valid excess returns:
        alpha[i, s] = OLS intercept of (ret-RF) on [1, Mkt-RF, SMB, HML, RMW, CMA]
for each month-end t with any valid alpha:
    pos = {s : alpha[t,s] > 0}
    Bm[t] = 1/len(pos) on pos  (or 100% BIL if pos empty)
B_d = Bm forward-filled to daily
# Convention A: runner/AlgoResult applies B.shift(1) — next-day execution
port = (B_d.shift(1) * (X_d - 1)).sum() - turnover*0.0002
```

## 14. Notes / honest ambiguity flags

1. The drawdown anatomy notes the cash fallback **never triggered**
   in 2002–2026 — the strategy was effectively always fully invested,
   so its −49.84% MaxDD is unmitigated sector beta (AS's own
   conclusion: a trend overlay would fix the drawdowns but "that would
   really be a test of trend-following, not this factor model
   approach").
2. The 10-ETF membership (excluding XLC) is our documented assumption,
   not AS's specification — a reimplementation choosing a different 10
   (e.g. excluding XLRE instead) will get different numbers.
