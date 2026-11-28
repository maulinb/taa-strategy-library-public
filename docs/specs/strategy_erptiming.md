# Implementation Spec — Equity Risk Premium (Fed-Model Gap) Tactical Timing

**File:** `strategy_erptiming.py` (class `ERPTiming`)
**Source:** the Asness–Maio debate — Cliff Asness (2003), "Fight the Fed
Model" (JPM) vs Paulo Maio (2013), "The 'Fed Model' and the Predictability
of Stock Returns" (Review of Finance 17(4)). No single paper's trading
rule is replicated; the four modes test the two sides of the debate.
**Replication status:** labeled reconstruction / original research —
a test harness for the debate, not a paper replication.
**Spec scope:** the `ERPTiming` implementation and all 4 modes in
`ERP_MODE_REGISTRY`. The class is `PIT_MANAGED_UNIVERSE` — it self-loads
its own monthly input panel and ignores the runner's price panel.

## 1. Modes

| Mode | Rule |
|---|---|
| `erp_gap_binary` | 100% stocks iff Fed-model gap > its expanding median, else 100% bonds (binary switch) |
| `erp_gap_scaled` | Continuous: w_stocks = clip(0.5 + 1.0 × z(gap, trailing 10y), 0, 1) |
| `erp_ey_value` | Asness control — ignore bond yields: 100% stocks iff E/P > its expanding median E/P, else 100% bonds |
| `erp_gap_mom` | `erp_gap_binary` AND 10-month stock momentum > 0 (HAA-style momentum gate) to hold stocks |

Mode 3 is the Asness control: if bond yields add nothing, it should match
or beat the gap modes. All thresholds (expanding median, z-score clip) are
our choices, not paper parameters.

## 2. Universe (exact tickers and roles)

There are no traded tickers. The strategy trades two synthetic index-level
legs:
- `STOCKS` — Shiller-implied S&P 500 total return (1950–1993) spliced with
  SPY (1993-02+).
- `BONDS` — duration-approximation 10Y bond total return from GS10
  changes with 7.5 duration (1950–2002-07) spliced with IEF (2002-08+).

`investable = ["STOCKS", "BONDS"]`. `required_tickers()` returns `["SPY"]`
solely to give the runner a non-empty panel; the panel is not used.

## 3. Data inputs and point-in-time timing

- **Input panel:** `data/erp_inputs.csv` (loaded via `ensure_cache` at
  import; columns: `P, D, E, gs10, ey` (trailing earnings yield),
  `gap` (ey − gs10), `stk_ret` / `bnd_ret` (monthly total returns), plus
  `*_src` source flags per column).
- **Data construction:** Robert Shiller's ie_data.xls — monthly S&P 500
  price (P), trailing-12m earnings (E), trailing-12m dividends (D), and
  the 10-year Treasury yield (Rate GS10); spliced from 2023-07 with
  multpl.com trailing S&P 500 P/E (monthly) and FRED DGS10 (monthly
  average of daily). Return legs as in §2. All splices cached with
  per-column source flags.
- **Point-in-time:** expanding statistics (median/mean/std) use values up
  to and including t only (`pandas expanding()`); the seed window starts
  1920-01-31, strictly before the 1950-01-31 backtest start — not
  lookahead. **Documented mild lookahead (not corrected):** Shiller's file
  is revised ex-post, so the backtest uses final rather than real-time
  vintage data for the last 1–2 months of earnings.
- **Signal calendar:** monthly. Shiller prices are monthly averages, not
  point month-end prices — adds noise, no bias.

## 4. Signal computation (per month-end t)

All statistics are computed with information available at month-end t.

**Step 1 — inputs.** gap(t) = ey(t) − gs10(t); stk_px(t) = 100 ×
cumprod(1 + stk_ret) (base 100 pre-seed); mom10(t) = stk_px(t)/stk_px(t−10)
− 1.

**Step 2 — expanding/trailing statistics (seeded from 1920-01-31).**
- gap_med_exp(t) = expanding median of gap, min_periods=60.
- ey_med_exp(t) = expanding median of ey, min_periods=60.
- gap_z(t) = (gap(t) − trailing-120m mean of gap) / trailing-120m std of
  gap, min_periods=60.

**Step 3 — mode signals.**
- `erp_gap_binary`: sig = 1 iff gap(t) > gap_med_exp(t), else 0.
- `erp_ey_value`: sig = 1 iff ey(t) > ey_med_exp(t), else 0.
- `erp_gap_scaled`: w_stocks(t) = clip(0.5 + 1.0 × gap_z(t), 0, 1).
- `erp_gap_mom`: sig = 1 iff (gap(t) > gap_med_exp(t)) AND (mom10(t) > 0),
  else 0.

**Step 4 — shift to holding month.** The month-t signal is shifted FIRST on
the full 1920-seeded series (`w.shift(1)`), THEN sliced to the backtest
window (1950-01-31+): the signal known at end of t−1 earns returns during
month t. Because signals are seeded from 1920, the 1949-12 signal exists,
so 1950-01 has a valid weight — no NaN, no zero-fill. Any NaN after the
shift is a hard `RuntimeError` (warmup leak).

## 5. Portfolio construction (per month t)

- w_STOCKS(t) = the shifted signal/scaled weight; w_BONDS(t) = 1 −
  w_STOCKS(t). Weights sum to exactly 1.0 (asserted in `main()`).
- **Turnover cost:** 2 bps one-way per unit of stock-weight change,
  applied via the native `res.fee` hook (`TCOST_BPS = 2.0`). Fee twins
  (2026-11-20): the cost is charged on the `<mode>_net` twins only;
  the plain modes declare `res.fee = 0` and are GROSS of cost.
- The 60/40 benchmark used in `benchmark_table()` gets the same 2bp cost
  treatment via monthly rebalancing.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Gap/momentum boundaries | Strict `>` (gap > median; mom10 > 0); equality → bonds |
| Scaled weight | Hard clip to [0, 1] (inclusive) |
| NaN weights after shift | Hard `RuntimeError` — never silently zero-filled |
| Expanding-stat seed | min_periods=60 on data from 1920; the 1950 backtest start always has stable stats |

## 7. Momentum gate, cost treatment, and the Maio diagnostic

- **Momentum gate** (`erp_gap_mom`): the HAA-style 10-month momentum gate
  mitigates the "expensive for a decade while prices grind higher"
  failure (2013–2021) at the cost of whipsaw.
- **Turnover cost** is first-class: `res.fee = 2bps` one-way on the
  rebalance trade (on the `<mode>_net` twins; the plain modes are
  gross); `benchmark_table()` also reports per-mode
  `turnover_1way_yr` and `pct_in_stocks`.
- **Maio diagnostic** (`maio_gap_predictability()`): correlation between
  month-t gap and the subsequent 12-month stock-minus-bond excess return,
  over 1950+ and 1993+ windows — the direct test of Maio (2013)'s
  predictability claim. It is a diagnostic, not a trading signal.

## 8. Warmup, validity, and start of track record

- **Warmup is the expanding-stat seed:** statistics are seeded from
  1920-01-31 (30 years of pre-history), so the 1950-01-31 backtest start
  has stable expanding medians and trailing-120m z-scores. There is no
  price-panel warmup at all.
- The track record starts 1950-01-31 by construction (first holding
  month); the synthetic price legs are based at 100 in 1949-12 so the
  first return month is 1950-01 (`X.iloc[0] = 1.0`).
- **Panel contract (Oct 18, 2026):** EXEMPT — `PIT_MANAGED_UNIVERSE =
  True`. The strategy self-loads its monthly input panel from
  `data/erp_inputs.csv` and ignores the runner's price panel entirely
  (it only requires a nominal `["SPY"]` panel to satisfy the runner's
  interface). No price-panel trim applies or could apply — the warmup
  history is the 1920-seeded input file itself, which no panel operation
  touches. No `prepare_panel` override needed; no code follow-up pending.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. This is a monthly engine, not a daily
  one: the signal at month-end t−1 is held during month t.
- **Signal → execution:** there is no daily execution lag to apply — the
  strategy returns a monthly `AlgoResult` on the two synthetic legs with
  `res.monthly_returns` and `res.monthly_weights` attached; the
  signal-at-t−1-end / hold-during-t convention replaces the library's
  daily next-open timing (documented deviation: signals are monthly on
  index-level data).
- Turnover cost (2bps one-way) is deducted via the fee hook on each
  rebalance (on the `<mode>_net` twins; the plain modes are gross).

## 10. Worked example

`erp_gap_binary`, month-end t = 2008-12-31. Suppose gap(t) = 3.2%
(E/P 5.5% − GS10 2.3%) and the expanding median gap_med_exp(t) = 1.1%.
3.2% > 1.1% → sig = 1 → w_STOCKS = 100%, w_BONDS = 0% for January 2009.
`erp_gap_scaled` with gap_z(t) = +0.8: w_stocks = clip(0.5 + 0.8) = 1.0 →
100% stocks. `erp_gap_mom` additionally requires mom10(t) > 0; in
Dec 2008 mom10 was deeply negative → 0% stocks despite the gap signal.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18). These are the GROSS figures — the plain
modes; the `<mode>_net` twins charge the 2bps cost (runner trial
Nov 20, 2026: 8.73% / 0.953 / −25.46%; 8.55% / 0.901 / −45.69%;
7.00% / 0.853 / −35.84%; 7.86% / 0.895 / −21.69%):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `erp_gap_binary` | 1950-01-31 → 2026-09-30 | 8.74% | 0.955 | −25.37% |
| `erp_gap_scaled` | 1950-01-31 → 2026-09-30 | 8.58% | 0.904 | −45.64% |
| `erp_ey_value` | 1950-01-31 → 2026-09-30 | 7.01% | 0.855 | −35.84% |
| `erp_gap_mom` | 1950-01-31 → 2026-09-30 | 7.88% | 0.897 | −21.66% |

No published return figure is replicated; the Maio correlation test and
the Asness horse race (mode 3 vs modes 1–2) are the validation targets.
Per-mode benchmark tables (vs 60/40 and 100% stocks, with turnover and
pct-in-stocks): `data/erp_timing_validation_20261010.csv` (written by
`__main__`). Docstring spot checks: the gap sat in bonds through the
late-1970s rate spike and rode the 1982+ bond bull market (12.7% CAGR for
the 1980s at 0.8% average stock weight); dodged 2008 (+17.9% vs −36.8%
for stocks); heavily in stocks for the 2010s (82.5% of months, 14.7%
CAGR that decade).

## 12. Known deviations from the paper / write-up

1. **Monthly-average Shiller prices** vs point month-end prices — adds
   noise, no bias.
2. **Pre-2002 bond returns** are a 7.5-duration approximation from GS10
   changes, not a traded index.
3. **Ex-post Shiller revisions:** the backtest uses final rather than
   real-time-vintage earnings (mild lookahead on the last 1–2 months of
   earnings — documented, not corrected).
4. **Monthly index-level execution** replaces "next-open" daily execution
   (signal-at-month-t−1-end / hold-during-month-t).
5. **Thresholds** (expanding median, z-score clip, 10m momentum gate) are
   our choices — this is a debate test harness, not a paper replication.

## 13. Pseudocode

```
INPUT: data/erp_inputs.csv (monthly, 1920+): P, D, E, gs10, ey, gap, stk_ret, bnd_ret
m = inputs from 1920-01-31
stk_px = 100 × cumprod(1 + stk_ret)
mom10(t) = stk_px(t)/stk_px(t−10) − 1
gap_med_exp(t) = expanding median of gap (min 60 obs)
ey_med_exp(t)  = expanding median of ey  (min 60 obs)
gap_z(t) = (gap(t) − trailing-120m mean)/(trailing-120m std)  (min 60 obs)
per mode:
    gap_binary: sig(t) = 1 iff gap(t) > gap_med_exp(t)
    ey_value:   sig(t) = 1 iff ey(t)  > ey_med_exp(t)
    gap_scaled: w(t) = clip(0.5 + gap_z(t), 0, 1)
    gap_mom:    sig(t) = 1 iff gap(t) > gap_med_exp(t) AND mom10(t) > 0
w_stocks = sig/w shifted by 1 month on the full 1920-seeded series, sliced to ≥1950-01-31
if any NaN: raise RuntimeError                              # warmup leak
B(t) = {STOCKS: w_stocks(t), BONDS: 1 − w_stocks(t)}        # monthly engine
X = monthly gross returns of the two synthetic legs (base 100 at 1949-12)
res.fee = 0.0002 one-way on _net modes, 0 on plain modes          # 2 bps turnover cost
```
