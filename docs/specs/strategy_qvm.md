# Implementation Spec — Quality-Value-Momentum (QVM) Stock Screen

**File:** `strategy_qvm.py` (class `QVMScreen`)
**Source:** practitioner factor literature — Asness, Frazzini & Pedersen
("Quality Minus Junk", 2013) for quality; Greenblatt's Magic Formula
("The Little Book That Beats the Market", 2005/2010) for value (EBIT/EV);
Jegadeesh-Titman (1993) for momentum.
**Replication status:** ORIGINAL RESEARCH / community spec — no single
published composite backtest is replicated; the measured numbers stand alone.
**Spec scope:** the single registry mode on the S&P 500 PIT universe.

## 1. Modes

| Mode | Universe | Rebalance | Quality gates | Value cut | Momentum leg |
|---|---|---|---|---|---|
| `qvm_base` | S&P 500 PIT members | Annual, May | Top 70% OCF/Debt, top 70% gross margin, bottom 70% accruals | Top 20% by OCF/Assets (cash ROA) | Top half by 12-1 momentum |

`QVM_MODE_REGISTRY` has exactly one mode (`MODE_REGISTRY = QVM_MODE_REGISTRY`).
Config: `quality_pct = 0.70`, `value_pct = 0.20`, `mom_lookback = 12`,
`index = "sp500"`.

## 2. Tickers and roles

- Per-algorithm ticker role: **`"cash"` → `BIL`** (declared in
  MODE_REGISTRY; BIL is read from `data/taa_prices.csv` in `run_daily_direct`
  unless the passed panel already has a BIL column — in practice the panel is
  self-loaded, so BIL comes from `taa_prices.csv`).
- **Stock universe:** dynamic — S&P 500 point-in-time membership
  (`data.investable_universe.members_on("sp500", date)`) intersected with
  `data/fundamentals_pit_annual.csv` coverage (330 FMP-covered symbols, a
  subset of ~500 members — documented coverage limit). Candidates are the
  intersection; **there is no fixed ticker list.**

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_prices.parquet` + `data/sp500_pit_prices.parquet`
  (combined via `main_plus_pit_panel`), daily, via `ensure_cache`.
- **Fundamentals:** `data/fundamentals_pit_annual.csv` — annual, PIT-labeled;
  one row per (symbol, fiscalYear); fields used: grossProfit, revenue,
  operatingCashFlow, netIncome, totalDebt, totalAssets.
- **Cash leg:** `data/taa_prices.csv` (BIL column).
- **No lookahead:** rebalance uses the fiscal year ENDING IN THE PRIOR
  CALENDAR YEAR (`fyear = rdate.year − 1`, evaluated at the May month-end;
  the conservative PIT convention — 10-Ks assumed available by ~March).
- **Labeled proxies (do NOT present as pure replications):**
  - `OCF/Debt` = operatingCashFlow / totalDebt — FCF/Debt proxy (cached
    panel has no capex field; OCF used for FCF).
  - `gross_margin` = grossProfit / revenue.
  - `accruals` = (netIncome − operatingCashFlow) / totalAssets (Sloan 1996).
  - `cash_roa` = operatingCashFlow / totalAssets — EBIT/EV proxy (cached
    panel has neither EBIT nor market-cap/EV fields).

## 4. Signal computation (per annual rebalance date R = May month-end)

1. Candidates = PIT S&P 500 members at R with fundamentals for
   `fyear = R.year − 1`; drop rows missing any of the 4 metrics; **bail
   (skip rebalance) if fewer than 10 candidates.**
2. **Quality gates, sequential** (order matters — value is computed only on
   quality survivors):
   - keep top 70% by `ocf_debt` (≥ the 30th percentile);
   - keep top 70% by `gross_margin` (≥ the 30th percentile);
   - keep the lowest 70% by `accruals` (≤ the 70th percentile);
   - bail if fewer than 10 survive after any gate.
3. **Value:** keep top 20% by `cash_roa` (≥ the 80th percentile).
4. **Momentum leg:** among the QV survivors with valid 12-1 momentum
   (`px_m.shift(1) / px_m.shift(mom_lookback+1) − 1`), drop names without a
   price column (delisted names like KMG — logged warning, not an error);
   **skip rebalance if fewer than 4 valid momentum readings;**
   keep `n_keep = max(4, len(mrow) // 2)` (top half, minimum 4).
5. Equal-weight survivors: w = 1/len(picks) each. A full zero row is written
   at R first (so ffill cannot merge old + new holdings), then the picks.

**Hard failure rule:** if NO rebalance ever produced holdings, raise
`RuntimeError` — never emit a silent all-zero "pass".

## 5. Rebalance and execution timing

- **Rebalance frequency:** annual, at May month-end closes (`d.month == 5`
  over month-end labels from `trading_calendar.month_end(..., "last")`
  mapped to real trading-day month-ends).
- **Execution:** monthly-weight rows are ffill'd to daily; the standard
  library Convention A applies — the runner's `B.shift(1)` means positions
  are effective the next trading day. The file's own `run_daily_direct`
  records decision-date weights (`B_d[t]` = decision at close t).
- **Momentum validity gate:** rebalance dates before
  `mom.dropna(how="all").index.min()` are skipped (need 13 month-ends of
  price history).

## 6. Warmup and start of track record

- `min_history_months = 15` (constructor).
- Weights start at the first May rebalance with ≥4 valid momentum
  survivors; the monthly frame is trimmed to `first_r` (first rebalance
  that produced picks), ffill'd, and leading NaNs become 0.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`
  — the contract is effectively MOOT. `run(S)` **ignores the runner's panel
  entirely** (`run_daily_direct(None)`), self-loading its own price panel,
  fundamentals, and BIL. The runner's default trim never applies.
- Reference track record starts **2022-05-31** (fundamentals coverage
  limits history; avg 4.0 names).

## 7. Reference results (for validation, not for fitting)

From the file docstring (measured):

- `qvm_base`: **5.63% CAGR / 0.30 Sharpe / −20.89% MaxDD, avg 4.0 names**
  (**2022-05-31 → 2026-10-09**).
- Short window and concentrated portfolio reflect the sparse fundamental
  coverage (59–101 candidates/year); treat as a proof-of-concept, not a
  full-history backtest. Details in `data/qvm_validation.csv`.

## 8. Known deviations from the source

1. Annual (not monthly) rebalance because fundamentals are annual.
2. OCF proxies for FCF; cash-ROA proxies for EBIT/EV (panel lacks cape
...[truncated 1409 chars]