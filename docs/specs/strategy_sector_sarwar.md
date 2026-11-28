# Implementation Spec — Five-Factor Alpha Sector Rotation (Sarwar, Mateus & Todorovic 2018)

**File:** `strategy_sector_sarwar.py` (class `SectorSarwarAlgo`)
**Source:** Sarwar, Mateus & Todorovic, "US sector rotation with five-factor
Fama-French alphas", Journal of Asset Management 19(2), 116–132 (2018;
online 2017); DOI 10.1057/s41260-017-0067-2; full text via
https://openaccess.city.ac.uk/id/eprint/18733/
**Replication status:** labeled reconstruction. Forensic verdict (2026-10-10):
WINDOW-MISMATCH — the paper's 4x/10x Sharpe headlines rest on 1999–2014
(two historic crashes crushing the S&P benchmark) plus an infeasible ETF
start; direction replicates (beats market, recession switch helps, L/S
worse), magnitude doesn't.
**Spec scope:** the three registry modes. `main()` is a validation/plot
harness (out of scope).

## 1. Modes

| Mode | Rule |
|---|---|
| `sarwar_longonly` | Buy ALL positive-alpha sectors, equal-weighted (100% T-bills if none) |
| `sarwar_recession` | Same as longonly, but 100% T-bills in "recession" months |
| `sarwar_longshort` | Long +alpha / short −alpha, 100/100 dollar-neutral (100% cash if either side empty) |

Per-mode parameters (`MODE_REGISTRY`): all three share `tickers = {"cash": "BIL"}`
(see §2 and the cash-substitution flag); they differ only in the weight
builder called in `_prepare` and in `label`.

Key constants: `ALPHA_WINDOW = 36`, `ALPHA_SKIP = 2`, `SMA_DAYS = 200`,
`COST_BPS = 0.0002`. `__init__` declares
`min_history_months = ALPHA_WINDOW + ALPHA_SKIP + 1 = 39`.

## 2. Universe (tickers and roles — with substitutions)

Traded columns = 11 SPDR sector ETFs + cash:

| Role | Declared ticker | Actual implementation |
|---|---|---|
| sectors | (module list) XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE | direct ETF closes |
| cash | "BIL" | **synthetic daily T-bill series built from the FF5 monthly RF column — NOT the BIL ETF** (see §3) |
| market (recession proxy only) | — | equal-weight mean of the 9 original sector ETFs (XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY), named after no ticker |

Paper used 10 FF US industry portfolios, 1964–2014; we map to the 11 SPDR
sector ETFs traded directly (XLRE has no 10-industry counterpart; included,
documented).

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`
  (self-loaded; clean builds fall back to `load_prices_with_fallback`). In
  the runner, `_with_sector_panel` keeps the supplied panel only if it
  already has all 11 sector ETFs; otherwise it joins the sector panel with
  the supplied non-sector columns.
- **FF5 factors + RF:** `data/french_ff5_monthly.parquet`, index normalized
  to month-end (`to_period("M").to_timestamp("M")`).
- **Cash series (substitution):** `build_cash_daily` — the FF5 monthly RF
  (in decimals) is spread evenly across that month's trading days:
  r_d = (1+RF_M)^(1/n_M) − 1; missing tail months use the last observed RF.
  The cumprod becomes a price column named "BIL". **This is a daily T-bill
  proxy, not the BIL ETF (BIL starts 2007 only)** — flag in §11.
- **Signal calendar:** month-ends are the actual last trading day of each
  calendar month (`trading_calendar.month_end(..., "last")`); FF5 alpha
  signals are computed on the intersection of sector and FF5 month-ends.

## 4. Signal computation — rolling FF5 alpha (per month-end t)

`ff5_alpha_panel`: at signal month-end t (positional index i), OLS of sector
excess returns on the 5 factors (Mkt-RF, SMB, HML, RMW, CMA) over the **36
months ending 2 months before t** — slice `i−37 … i−2` (36 months).
**Alpha = intercept** (monthly units). NaN unless all 36 months are valid
for that sector. PIT-safe by construction (uses only data available with
publication lag at t).

**Deviation note:** the paper specifies 36m rolling FF5 OLS alpha with NO
skip; the 2-month skip is AllocateSmartly's documented modification (FF
publication-lag rationale), NOT the paper's spec. Forensic: skip-2 vs
no-skip immaterial on the paper window (1.29x vs 1.21x Sharpe ratio) —
kept skip-2 to match AS.

## 5. Recession flag (documented proxy)

`sarwar_recession` only: month-end flag = True when the S&P-proxy
(equal-weight mean of the 9 original sector ETFs) closed below its 200-day
SMA (min 200 obs). **This is a bear-market proxy, NOT true NBER dating**
(the NBER recession series is absent from the shared data). A 200d-SMA
version with actual NBER dating tested at 11.68%/0.92 in forensics.

## 6. Portfolio construction (per month-end t)

`months` = month-ends with at least one valid alpha (all-NaN columns never
traded; "no pre-history weights"):

- **sarwar_longonly:** `pos` = sectors with alpha > 0 at t; `w = 1/len(pos)`
  on pos; if none → 100% cash.
- **sarwar_recession:** if recession flag at t → 100% cash; else as longonly.
- **sarwar_longshort:** longs = alpha > 0 (EW to 100%), shorts = alpha < 0
  (EW to −100%), dollar-neutral; if either side empty → 100% cash
  (degenerate month → flat/cash).
- Months outside `months` get zero weights (rows filtered to
  `Bm.abs().sum(axis=1) > 1e-12`).

## 7. Warmup and start of track record

- **Warmup = 36 + 2 = 38 months of FF5 + sector history** before the first
  alpha (class declares `min_history_months = 39`). First live month-end is
  the first month with ≥1 valid alpha.
- Per-sector eligibility is inside the alpha panel: a sector with any NaN
  in its 36m window gets NaN alpha and is not selectable — XLC/XLRE join
  naturally as their history builds.

## 8. Panel contract

- **Does NOT override `Algo.prepare_panel`.** `_prepare` merges the
  self-loaded sector panel with the runner's frame when needed; the
  docstring explicitly warns NOT to strip (XLC/XLRE start late; per-sector
  eligibility is handled inside the alpha panel). Relies on the runner
  handing the full panel; the NaN-aware alpha panel is the warmup
  mechanism.

## 9. Rebalance schedule and execution timing

- **Monthly.** Alpha at month-end t → positions held from the next trading
  day (Convention A: `B_d[t]` = decision at t; the file's own `port_rets_`
  uses `B_exec = B_d.shift(1)`). (Oct 13 2026 fix removed a double shift.)

## 10. Costs

- `COST_BPS = 0.0002` (2 bps) on one-way turnover:
  `turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0`.

## 11. Reference figures (validation, 2026-10-10; monthly, 2bps, next-day)

Own run (2002-02 → 2026-10):

| Mode | Ours (CAGR/Sharpe) | Market-relative Sharpe | Paper claim |
|---|---|---|---|
| `sarwar_longonly` | 10.41% / 0.56 | 1.03x | ~4x (1964–2014, FF10) |
| `sarwar_recession` | 9.42% / 0.76 | 1.40x | ~10x (NBER version) |
| `sarwar_longshort` | 0.31% / 0.03 | — | worse than long-only (agrees) |

Forensic on the paper's ETF window (6 SPDRs, exact paper spec: 36m no-skip,
NBER, Dec 2001 → Dec 2014): long-only 9.17%/0.68 = 1.21x (paper Table 10:
3.31x); recession 11.21%/0.92 = 1.63x (paper: 6.41x). Subperiods: 2002–2007
bull 0.80x (underperforms); the edge is entirely GFC loss-avoidance
(−1.2% vs −9.7% market). Post-2014: 0.95x/1.07x — edge gone.

## 12. Known deviations and ambiguity flags

1. 11 SPDR ETFs vs the paper's 10 FF industry portfolios (documented).
2. **36m alpha with 2-month skip** — AllocateSmartly's modification, NOT
   the paper's no-skip spec (immaterial in forensics, kept to match AS).
3. **Recession = 200d-SMA bear proxy, NOT NBER** (documented; NBER version
   tested separately at 11.68%/0.92).
4. **FLAG (substitution):** the "cash"/"BIL" role is a synthetic daily
   T-bill series built from FF5 RF, not the BIL ETF. Any reimplementation
   must build it exactly as `build_cash_daily` (§3) — buying BIL would
   shift inception and returns.
5. L/S sized 100/100 dollar-neutral is our spec (paper's L/S construction
   not precisely specified).
6. **FLAG:** DRAWDOWN ANATOMY in the file is a placeholder ("to be filled
   by run") — no observed episodes recorded.

## 13. Pseudocode

```
INPUT: daily closes for 11 XL* ETFs; monthly FF5 (Mkt-RF, SMB, HML, RMW, CMA, RF)
cash_ret(d) = (1 + RF_month(d))^(1/n_days_in_month) - 1     # daily T-bill proxy
px["BIL"] = cumprod(1 + cash_ret)                           # synthetic, NOT BIL ETF
pxm = month-end closes; ret_m = pxm.pct_change()
for each month-end t (index i):
    window = months i-37..i-2  (36 months, 2-month skip)
    for each sector with all 36 months valid:
        alpha = intercept of OLS(sector_excess ~ 1 + 5 factors) on window
    (sectors with any NaN in window -> NaN alpha, not selectable)
rec_flag(t) = EW9_mean(t) < 200d_SMA(EW9_mean)(t)            # bear proxy, NOT NBER
for each t with >=1 valid alpha:
    longonly:   pos = {alpha > 0}; w = 1/|pos| on pos, else 100% cash
    recession:  rec_flag ? 100% cash : as longonly
    longshort:  longs={alpha>0} EW to +100%, shorts={alpha<0} EW to -100%;
                either side empty -> 100% cash
effective next trading day (Convention A); 2bps on turnover
```
