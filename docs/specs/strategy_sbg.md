# Implementation Spec — SBG Simple Dynamic Stock/Bond/Gold Portfolios

**File:** `strategy_sbg.py` (class `SBG`)
**Source:** Devanathan, Tzikas & Boyd (2026), "Simple Dynamic
Stock/Bond/Gold Portfolios", arXiv:2609.07946 [q-fin.PM], plus the
paper's open-source replication code
(github.com/cvxgrp/simple-portfolio-code).
**Replication status:** VERIFIED REPLICATION for the two vol-control
modes (exact rule from paper text + replication code); the simple
Markowitz is the same convex problem with a scipy solver instead of
CVXPY/Clarabel (deviations in §12). The paper's full Markowitz
(ridge-regression alpha on FRED/Fama-French features) is NOT
implemented.
**Spec scope:** the `SBG` class and its 3 registry modes
(`SBG_MODE_REGISTRY`).

## 1. Modes

| Mode | `kind` | `w_tgt` (stocks, bonds, gold) | Rule |
|---|---|---|---|
| `sbg_vc6040` | `vc` | (0.6, 0.4, 0.0) | Vol-controlled 60/40, 7% vol target |
| `sbg_vc503020` | `vc` | (0.5, 0.3, 0.2) | Vol-controlled 50/30/20, 7% vol target |
| `sbg_simple_markowitz` | `markowitz` | (0.5, 0.3, 0.2) | Anchored Markowitz (EWMA momentum alpha, 7% vol cap) |

Per-mode parameter table (shared constants across modes):

| Parameter | Value | Meaning |
|---|---|---|
| `SIGMA_TGT` | 0.07 | annualized vol target |
| `VOL_WINDOW` | 11 | trailing trading days for vol / covariance estimates |
| `ALPHA_HALFLIFE` | 252 | trading days, EWMA half-life for the momentum alpha |
| `ALPHA_MINP` | 63 | min periods for the EWMA alpha |
| `TRADING_SPREAD` | 0.0005 | 5bp cost term inside the Markowitz objective |
| `ANCHOR` | (0.5, 0.3, 0.2) | 50/30/20 anchor for the deviation constraint |

## 2. Universe (exact tickers and roles)

Roles are per-algorithm, declared identically in every mode's registry
entry (`_TICKERS`):

| Role | Ticker | Meaning |
|---|---|---|
| `stocks` | SPY | equity leg |
| `bonds` | AGG | bond leg |
| `gold` | GLD | gold leg |
| `cash` | SHY | cash leg (paper: cash accrues at fed funds; SHY total return is the repo's standard cash proxy — documented deviation) |

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo: SPY, AGG, GLD, SHY;
  `DATA_SOURCES["yahoo"]`; the file's own `_load_prices` reads
  `data/taa_prices.csv` and raises on missing tickers).
- **Signal calendar:** month-end signals on the **last trading days**
  (`trading_calendar.last_trading_days`).
- **No lookahead in estimation:** the Markowitz branch excludes the
  signal day from every trailing window (`hist = r.loc[:date].iloc[:-1]`).

## 4. Signal computation

### 4a. Vol-control modes (`sbg_vc6040`, `sbg_vc503020`) — paper eq. (1)

At each month-end t:

1. Benchmark daily returns: `bench_rets = Σ_role w_tgt[role] · r_role`
   (daily simple returns of the three risk assets).
2. `sigma_t = std(bench_rets over trailing 11 trading days) × √252`
   (annualized). If NaN or < 1e-12 → no signal that month.
3. `scale = min(1, 0.07 / sigma_t)`.
4. Weights: `w_role = scale × w_tgt[role]`; `w_cash = 1 − scale`.

The relative mix never changes; only the cash dilution moves.

### 4b. Simple Markowitz (`sbg_simple_markowitz`) — paper problem (3)

At each month-end t, solve (scipy SLSQP on a smooth l1-reformulation;
same mathematics as the paper's CVXPY/Clarabel):

```
max   alpha'w + r_cash·(1 − 1'w) − (s/2)·||w − w_prev||_1
s.t.  w ≥ 0,  1'w ≤ 1,
      ||w − (1'w)·anchor||_1 ≤ 1'w,      # stay near 50/30/20
      √(w'Σw) ≤ 0.07                      # 7% vol cap
```

- `alpha` = EWMA(halflife 252d, min_periods 63) of daily returns × 21
  (monthly units; paper text and replication code agree).
- `Σ` = empirical covariance of the trailing 11 trading days'
  daily returns (signal day excluded), **annualized (×252)** to match
  the 7% target, plus 1e-10·I ridge.
- `s` = 0.0005 (5bp) cost term inside the objective.
- `r_cash` = trailing-21-trading-day SHY gross return (monthly scale);
  0.0 if fewer than 21 days of cash history (signal day excluded).
- l1 epigraphs: variables x = [w(3), u(3), v(3)] with
  −u ≤ w−w_prev ≤ u, −v ≤ w−(1'w)anchor ≤ v, 1'v ≤ 1'w;
  bounds w ∈ [0,1], u,v ∈ [0,2].
- Feasible start: vol-scaled anchor
  `w0 = anchor × min(1, 0.07/√(anchor'Σ_ann anchor))`.
- **On solver failure:** fall back to the vol-scaled anchor
  (counted in `B.attrs["solver_fallbacks"]`; documented).
- `w_prev` starts at `w_tgt` and is updated to the solved w each month.
- Cash leg: `w_cash = max(0, 1 − Σw)`.

## 5. Portfolio construction

- VC modes: `w = scale·w_tgt` on the three risk assets, remainder in
  SHY; rows sum to 1.0; long-only; no leverage.
- Markowitz: solved w on the three risk assets, remainder in SHY;
  long-only by constraint.
- Monthly signal frame `B` (month-end rows) is forward-filled to daily
  in `run_daily_direct`.

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| `sigma_t` NaN or < 1e-12 | No VC signal that month (row stays 0) |
| Markowitz alpha NaN (EWMA warmup) | Skip month |
| Markowitz `len(hist) < VOL_WINDOW + 1` | Skip month |
| Optimizer failure | Vol-scaled anchor fallback (counted) |

## 7. Costs

No trading-cost deduction in the backtest (paper's numbers are net of
5bp; the 5bp term appears only inside the Markowitz objective —
documented deviation). Monthly 3-ETF turnover keeps the drag small.

## 8. Warmup, validity, and start of track record

- Constructor passes `min_history_months=1` to `Algo` (library-level).
- Binding signal requirements: VC needs 11 trading days of returns;
  Markowitz needs 63 trading days (EWMA min_periods) + 12 for the
  covariance + 21 for the cash rate. The docstring notes the
  Markowitz backtest starts 2005-02-28 for the EWMA warmup, and the
  strategy backtest from 2006-01-31 (first month-end; GLD/AGG history
  from 2004).
- **Panel contract:** no `prepare_panel` override. `_daily_panel()`
  internally does `dropna(how="any")` over the 4 tickers — the
  strategy trims to the common-valid panel itself; otherwise it relies
  on the runner's default panel. No zero-filling through the warmup.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end close.
- **Signal → execution:** month-end signal applied the **next trading
  day** (no lookahead); `run_daily_direct` forward-fills the monthly
  frame to daily and the runner/`AlgoResult` applies `B.shift(1)`.
  (Paper: same-day rebalance — documented deviation to the library
  convention.)
- Between signals weights are held constant.

## 10. Worked example

`sbg_vc503020` at month-end t: trailing-11d annualized vol of the
50/30/20 benchmark = 10%. `scale = min(1, 0.07/0.10) = 0.7`.
Weights: SPY 0.35, AGG 0.21, GLD 0.14, SHY 0.30. If vol were 5%,
scale = 1 → full 50/30/20, SHY 0.

`sbg_simple_markowitz`: same month, EWMA alphas (monthly) SPY +0.8%,
AGG +0.1%, GLD +0.5%; optimizer returns e.g. w = (0.55, 0.20, 0.15)
within the 7% vol cap and anchor band; SHY = 0.10.

## 11. Reference results (for validation, not for fitting)

Docstring validation (2026-10-10/12; monthly signals; runner-convention
execution; **gross of costs; Sharpe vs 0% risk-free**; window
2004-12-31 → 2026-10-12):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `sbg_vc6040` | 6.51% | 1.05 | −13.94% |
| `sbg_vc503020` | 7.25% | 1.17 | −13.49% |
| `sbg_simple_markowitz` | 8.51% | 1.11 | −13.28% (from 2005-02-28) |

Realized vol lands near the 7% target for both VC modes (6.20%).
Paper's conventional Sharpes for comparison: 60/40 0.56, 50/30/20
0.70, 60/40 VC 0.71, 50/30/20 VC 0.82, simple Markowitz 0.91.

## 12. Known deviations from the paper

1. scipy SLSQP (smooth l1-reformulation) instead of CVXPY/Clarabel —
   same mathematics, different solver.
2. Signal applied next trading day vs the paper's same-day rebalance
   (library convention).
3. No trading-cost deduction in the backtest (paper net of 5bp).
4. SHY as the cash leg (paper: fed funds); `r_cash` proxied by
   trailing-21d SHY return (paper: fed funds compounded over 21d).
5. Full Markowitz (ridge-regression alpha) not implemented — needs a
   FRED/Fama-French pipeline outside the repo's framework.

## 13. Pseudocode

```
INPUT: daily closes P for SPY, AGG, GLD, SHY; daily simple returns r
M = last trading day of each month
# --- VC modes ---
for each month-end t in M:
    bench = r[SPY,AGG,GLD] @ w_tgt            # daily, trailing
    sigma = std(bench[t-10..t]) * sqrt(252)
    if NaN or ~0: continue
    scale = min(1, 0.07/sigma)
    B[t, risk] = scale * w_tgt;  B[t, SHY] = 1 - scale
# --- Markowitz mode ---
w_prev = w_tgt
for each month-end t in M:
    hist = r[SPY,AGG,GLD] up to day before t   # no lookahead
    if len(hist) < 12: continue
    Sigma = cov(hist last 11d) * 252 + 1e-10*I
    alpha = EWMA(hl=252d, minp=63)(r)[t] * 21
    if any NaN: continue
    r_cash = prod(1 + r_SHY[t-21..t-1]) - 1  (0 if <21d)
    w = solve max alpha'w + r_cash(1-sum w) - 0.0005/2*|w-w_prev|_1
            s.t. w>=0, sum w<=1,
                 |w - sum(w)*anchor|_1 <= sum(w),
                 sqrt(w' Sigma w) <= 0.07
    on failure: w = anchor * min(1, 0.07/sqrt(anchor' Sigma anchor))
    B[t, risk] = w;  B[t, SHY] = max(0, 1 - sum(w));  w_prev = w
B_d = B forward-filled to daily
# runner/AlgoResult: positions held from next trading day via B.shift(1)
```

## 14. Notes / honest ambiguity flags

1. `SBG.from_registry(mode)` requires `mode` positionally (no default),
   unlike most strategies' `mode=<default>` — callers must pass it.
2. The docstring's Sharpe figures are vs 0% risk-free and gross of
   costs; the paper's are vs fed funds and net of 5bp — compare with
   care (the docstring states this).
3. Solver-fallback months are counted, not hidden
   (`B.attrs["solver_fallbacks"]`, also written to the validation CSV).

## 15. `_ext_gcf` modes (low-drawdown extension, Nov 25, 2026)

Same rules; all three legs that bind before 2004 are CHAIN-LINKED
series in `run()` via `_splice_gold_prices` / `_splice_bond_prices` /
`_splice_cash_prices` (generalised `_splice_chain`): gold GC=F ->
GLD (seam 2004-11-18), bonds VBMFX -> AGG (seam 2003-09-29,
same Bloomberg US Aggregate index), cash VFISX -> SHY (seam
2002-07-30, close-duration proxy — see KNOWN DISCREPANCY in the
docstring). Post-seam levels equal the ETF exactly on every leg.
`_TICKERS_GCF = {"stocks": "SPY", "bonds": "BONDS", "gold": "GOLD",
"cash": "CASH"}`; DATA_SOURCES yahoo += VBMFX, VFISX.

| Mode | New start | CAGR / Sharpe / MaxDD-d / MaxDD-m | Overlap vs original |
|---|---|---|---|
| `sbg_vc6040_ext_gcf` | 2000-09-29 | 6.09% / 0.823 / -16.87% / -14.98% | digit-exact (dCAGR ±0.00pp, 0 diff days) — PASS |
| `sbg_vc503020_ext_gcf` | 2000-09-29 | 7.02% / 0.959 / -14.78% / -13.88% | digit-exact — PASS |
| `sbg_simple_markowitz_ext_gcf` | 2000-11-30 | 9.37% / 1.045 / -15.52% / -14.56% | dCAGR +0.13pp, dMaxDD 0.00pp — PASS (within 0.3pp bar); EWMA-alpha + w_prev estimation-history effect, not a splice defect (truncated-history control: +0.13pp -> -0.01pp) |

Window end 2026-11-23 for all three. Figures standalone,
runner-equivalent panel, canonical `compute_stats`; runner-trial verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran, 0 omitted). Starts match the audit's predicted starts exactly.
