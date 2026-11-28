# Implementation Spec — Risk Premia Timing

**File:** `strategy_riskpremia.py` (class `RiskPremia`)
**Source:** Damodaran (2024), "Implied Equity Risk Premium" (NYU Stern,
updated monthly), https://pages.stern.nyu.edu/~adamodar/ — Damodaran
publishes the ERP; the timing rule is OUR SPEC. Campbell & Thompson
(2008, RFS) sensible-restriction logic (bounded, sign-restricted timing)
for the `riskpremia_ct` variant.
**Replication status:** labeled reconstruction.
**Spec scope:** all three modes (`riskpremia_equity`, `riskpremia_multi`,
`riskpremia_ct`) — graduated (not binary) exposure driven by three
premia: equity risk premium, credit excess spread, term premium.

## 1. Modes

| Mode | Funds | Formula | Description |
|---|---|---|---|
| `riskpremia_equity` | SPY, BIL | Equity% = 30% + 10% × ERP(pp), clamped [30%, 80%]; rest BIL | Damodaran-style ERP timing: ERP 2% → 50%, 4% → 70%, 5% → 80% (clamp) |
| `riskpremia_multi` | SPY, HYG, BIL | One bullish vote per premium (ERP > 3%, excess > 3%, term > 1%): 3 votes → 80% SPY / 20% HYG; 2 → 60% SPY / 40% BIL; 1 → 40% SPY / 60% BIL; 0 → 100% BIL | Three-premium vote ladder |
| `riskpremia_ct` | SPY, BIL | Equity% = 30% + 10% × max(0, ERP), clamped [30%, 80%]; rest BIL | Campbell–Thompson: truncate forecasted ERP at 0 (never negative); never below the 30% floor on valuation grounds alone |

Ticker roles per mode (from the registry `tickers` dict):
- `riskpremia_equity` / `riskpremia_ct`: equity = SPY, cash = BIL
- `riskpremia_multi`: equity = SPY, credit = HYG, cash = BIL

(`funds` = the tradable legs, same lists; `tickers` = the role map used
by the weight code.)

## 2. The three premia (monthly, month-end indexed)

All series are month-end indexed; a **1-month publication lag** is applied
by the caller (`_premia_signals` does `.reindex(month_ends).ffill().shift(1)`):
the signal at end of month m uses data dated m−1 (A1 — conservative;
covers FRED monthly-average timing and CPI release lag).

1. **Equity Risk Premium (Damodaran-style simplified):**
   `ERP = Earnings Yield − 10Y real yield`
   - Earnings Yield = 100 / CAPE (%, from `data/cape_monthly.csv` via
     `strategy_equity_pct.load_cape`, 1871 → 2026).
   - 10Y real yield = DFII10 (FRED 10Y TIPS, 2003+) where available,
     else GS10 − trailing-12m CPI YoY (CPIAUCSL).
   - OUR SPEC thresholds: ERP > 4% → overweight; ERP < 2% → underweight;
     3% = bullish/bearish vote boundary.
2. **Credit Excess Spread:** `Excess = HY OAS (BAMLH0A0HYM2) − expected
   default loss`. Expected default loss fixed at 2.0pp (A2: Moody's
   long-run HY default ~3.5% × 60% LGD; OUR SPEC constant).
   OUR SPEC: excess > 4% → credit cheap; < 2% → expensive; 3% = vote
   boundary.
3. **Term Premium (simple spread version):** `TermPrem = GS10 − TB3MS`.
   OUR SPEC: > 1% → duration compensated; inverted (< 0) → avoid duration.

The DFII10-vs-proxy splice for the real yield is a measurement splice,
not a return splice — labeled, no lookahead (each month uses only data
available with the 1m lag; A6).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the mode's funds (Yahoo).
- **Macro:** FRED monthly series GS10, TB3MS, CPIAUCSL, DFII10
  (`data/fred_cache.csv`); HY OAS BAMLH0A0HYM2
  (`data/bamlh0a0hym2_full.csv` via `ensure_cache`); CAPE
  (`data/cape_monthly.csv` via `strategy_equity_pct.load_cape`).
  `DATA_SOURCES`: yahoo `["BIL","HYG","IEF","SPY"]` (IEF is downloaded
  for the harness baselines, not held by any mode), fred
  `["BAMLH0A0HYM2","CPIAUCSL","DFII10","GS10","TB3MS"]`, csv
  `["bamlh0a0hym2_full.csv","fred_cache.csv"]`.
- **Signal calendar:** the last trading day of each calendar month.
- **Pre-signal months park in BIL** (A5: never emit premia weights before
  all three series exist; `run_daily_direct` additionally forces any
  zero-weight row to 100% cash).

## 4. Signal computation (per month-end signal date T)

```
sig(T) = premia row for month T−1  (1-month publication lag), ffilled
have   = all three premia non-NaN at T
equity mode:  eq = clip(0.30 + 0.10 × sig.erp, 0.30, 0.80);  w = (eq SPY, 1−eq BIL)
ct mode:      eq = clip(0.30 + 0.10 × max(0, sig.erp), 0.30, 0.80)
multi mode:   votes = (erp>3) + (credit_excess>3) + (term>1)
              3 → (0.80 SPY, 0.20 HYG, 0.00 BIL)
              2 → (0.60 SPY, 0.00 HYG, 0.40 BIL)
              1 → (0.40 SPY, 0.00 HYG, 0.60 BIL)
              0 → (0.00 SPY, 0.00 HYG, 1.00 BIL)
if not have:  w = 100% BIL
```

- ERP is in percentage points in the formula (ERP = 4 → 0.30+0.40 = 0.70).
- All comparisons strict `>`; the vote ladder is OUR SPEC (A3/A4 —
  including "60/40" for 2 votes = 60% SPY / 40% BIL).
- Monthly weights forward-filled to daily, held all month. **No
  pre-shift inside the strategy** — B is decision-at-close; the runner's
  Convention-A `B.shift(1)` applies the 1-day execution lag.

## 5. Portfolio construction

- Graduated exposure (no binary switches): equity weight moves
  continuously with ERP in the equity/ct modes; stepwise in the multi
  mode.
- Fully invested across the mode's funds at all times (after the
  pre-signal BIL park); no leverage, no shorting.
- `compute_valid_start_date` = max(first common price date, first
  all-premia month + 2 months) — the daily track record starts there.

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| Vote boundaries (3%, 3%, 1%) | Strict `>`; exactly 3.0% is NOT bullish |
| ERP formula clamp | `.clip(0.30, 0.80)` — hard bounds |
| Missing premia at T | 100% BIL (never emit premia weights early) |
| Zero-weight daily rows | Forced to 100% cash (belt-and-braces) |

## 7. Warmup, validity, and start of track record

- `min_history_months = 0` — the warmup is carried by the premia files
  (CAPE from 1871; DFII10 from 2003; HY OAS history), not by a class
  parameter. Effective binding constraint for the tradable backtest is
  the funds' common history (BIL/HYG inception 2007) plus the premia
  availability + 2 months.
- **Panel contract:** no `prepare_panel` override — the runner default
  (trim to the common valid period) applies; `run()` additionally strips
  via `strip_until_all_tickers_valid`.
- **Validation harness note:** the module's harness (`_run_case`) splices
  pre-2007 BIL from TB3MS-implied T-bill returns — HARNESS ONLY, never in
  the strategy (real tickers only in the weight code).

## 8. Rebalance schedule and execution timing

- **Frequency:** monthly, at the last trading day of each month
  (signal uses premia dated the prior month-end).
- **Signal → execution:** T+1 via the runner's Convention-A shift.
- **Daily accounting:** r(d) = Σᵢ wᵢ(d−1)·(Pᵢ(d)/Pᵢ(d−1) − 1).
- Turnover is meaningful (docstring: 156 trades over 2007 → 2026 for the
  reported run — see §10 ambiguity).

## 9. Worked example (`riskpremia_equity`)

At month-end T, premia dated T−1: CAPE = 30 → EY = 3.33%; DFII10 = 1.80%
→ ERP = 1.53pp. Equity% = 30% + 10% × 1.53 = 45.3% → 45.3% SPY /
54.7% BIL for the following month, effective T+1. (`riskpremia_ct`:
identical here since ERP > 0. `riskpremia_multi` with excess = 2.0%,
term = 0.5%: votes = 0+0+0 → 100% BIL.)

## 10. Reference results (for validation, not for fitting)

From the docstring: **Ours 8.01% CAGR / 0.66 Sharpe / −36.19% MaxDD
(2007 → 2026, 156 trades)** vs 60/40 SPY/IEF 8.43% / 0.75 / −31.39%;
"adding bond yield does NOT beat CAPE-only timing (kitces 8.57%/0.80)".

⚠️ **Ambiguity:** the docstring attributes these figures to "Ours"
without naming the mode. The 2007 start and the trade count most
plausibly correspond to `riskpremia_equity` (the primary mode; also the
mode in the harness's extended 1993+ run), but `riskpremia_multi` is
also run on the same 2007 window in the harness. Treat the figures as
unassigned-to-mode until re-measured per mode — re-run before quoting
per-mode numbers.

## 11. Known deviations from the sources

1. Formula and clamp are OUR SPEC, not Damodaran's — he publishes ERP,
   not a timing rule.
2. 1-month publication lag on all macro series.
3. Current ERP −0.48% noted in the docstring ("stocks expensive vs
   bonds") — a point-in-time remark, not a parameter (see §14 note 3).
4. Vote boundaries (ERP 3%, excess 3%, term 1%), the equity-mode formula
   (30% + 10%×ERP, clamp [30,80]), and the multi-mode ladder are all
   OUR SPEC.

## 12. Pseudocode

```
INPUT: daily adjusted closes for the mode funds (common-valid panel)
PREM = monthly DataFrame {erp, credit_excess, term}  (month-end indexed; §2)
for each month-end T:
    sig = PREM row for month(T) − 1 month, ffilled        # 1m publication lag
    if any premia NaN:  w = 100% BIL; continue
    equity:  eq = clip(0.30 + 0.10×sig.erp, 0.30, 0.80)
    ct:      eq = clip(0.30 + 0.10×max(0, sig.erp), 0.30, 0.80)
    multi:   votes = (erp>3)+(excess>3)+(term>1); ladder per §4
    emit w for T
start = max(first common price date, first all-premia month + 2 months)
B_d = monthly weights ffilled to daily from start; zero rows → 100% BIL
# runner: returns use B.shift(1)  (Convention A, effective T+1)
r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 13. Data sources

- Yahoo: `SPY, BIL, HYG` (+ `IEF` for harness baselines only).
- FRED: `GS10, TB3MS, CPIAUCSL, DFII10` (`data/fred_cache.csv`);
  `BAMLH0A0HYM2` (`data/bamlh0a0hym2_full.csv`).
- CSV: `data/cape_monthly.csv` (via `strategy_equity_pct.load_cape`).

## 14. Notes / ambiguities

1. **Unassigned validation figure:** 8.01% / 0.66 / −36.19% (2007→2026,
   156 trades) names no mode — flagged in §10; most plausibly
   `riskpremia_equity`.
2. **Status-label tension:** PAPER-UNIQUE ITEMS says "Replication status:
   assumed." while SOURCE says "labeled reconstruction" — the latter is
   the operative label; the "assumed" line is stale phrasing in the
   file.
3. **"Current ERP −0.48%"** is a dated point-in-time remark with no
   as-of date in the file — do not treat it as a live input; recompute
   ERP from current CAPE/DFII10.
4. **Harness-only BIL splice:** `_spliced_bil` (TB3MS-implied pre-2007
   BIL) lives only in the module's validation harness — the strategy
   itself never synthesizes prices.
5. `riskpremia_ct`'s floor: with ERP floored at 0, the formula minimum
   is exactly 30% — the mode "never goes below the 30% floor on
   valuation grounds alone" (it can still sit at 30% for years when ERP
   is negative).
