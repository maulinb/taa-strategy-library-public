# Implementation Spec — Persistent Coincidental Prediction (PCP)

**File:** `strategy_pcp.py` (class `PersistentCoincidentalPrediction`)
**Source:** Acanto (2026), "Persistent Coincidental Prediction"
(Adaptive All Asset 8) — practitioner whitepaper (not peer-reviewed).
**Replication status:** labeled reconstruction.
**Spec scope:** the single registry mode `pcp_riskparity`.

## 1. Modes

| Mode | Rule |
|---|---|
| `pcp_riskparity` | Monthly: rank 13-ETF universe by trailing 12m momentum, select top 6, weight by inverse trailing 36m volatility (normalized) |

Per-mode parameter table (from `PCP_MODE_REGISTRY`):

| Mode | `universe` | `lookback_months` | `vol_months` | `top_n` |
|---|---|---|---|---|
| `pcp_riskparity` | SPY, QQQ, EFA, EEM, TLT, IEF, GLD, DBC, VNQ, TIP, LQD, HYG, BIL | 12 | 36 | 6 |

## 2. Universe (exact tickers and roles)

The registry declares a role-less `universe` list (no per-algorithm
ticker roles in this file):

`SPY, QQQ, EFA, EEM, TLT, IEF, GLD, DBC, VNQ, TIP, LQD, HYG, BIL`

This is OUR 13-ETF subset of the paper's 22 (the paper's exact list was
not published in the abstract worked from — A1). There is no separate
cash leg: BIL competes inside the universe, and risk parity naturally
overweights it heavily whenever it makes the top 6 (A3 — expect
cash-heavy months in crises). `investable = sorted(set(universe))`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 13 tickers (Yahoo). All
  signals are computed from month-end closes: the last observed daily
  row within each calendar month (`.groupby(index.to_period("M")).tail(1)`),
  not `resample("ME")`.
- **Signal calendar:** month-end.

## 4. Signal computation (per month-end T)

Let P_i(T) be the month-end close of asset i.

1. **Momentum:** `mom12_i(T) = P_i(T).pct_change(12)` — trailing
   12-month total return on month-end closes.
2. **Volatility:** `vol_i(T) = std` of monthly returns over the trailing
   36 months (`mret.rolling(36).std()`; scale cancels in normalization).
3. **Selection:** rank assets by `mom12` descending; take the top 6 with
   valid vol (`notna` and `> 1e-12`). If no picks, the row stays all-zero
   (warmup).
4. **Risk-parity weights:** `w_i = (1/vol_i) / Σ_j (1/vol_j)` over the
   picks. The code asserts monthly rows with non-zero weight sum to 1.0
   (atol 1e-10; violation is a hard `RuntimeError`).
5. **Convention A:** the monthly weight matrix is decision-aligned; the
   runner applies `B.shift(1)` for next-trading-day execution (the
   Oct-13 cleanup removed the double-lagging internal `.shift(1)`).

## 5. Portfolio construction (per month-end)

- 100% of capital in the top-6 risk-parity sleeve; no cash filter, no
  absolute-momentum gate (correlated crashes: the rank still picks 6
  losers — by design of this reconstruction).
- Daily mapping: monthly weights ffill'd to trading days; active daily
  rows must sum to 1.0 (atol 1e-10, hard error otherwise).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Momentum ranking ties | `sort_values(ascending=False)` — pandas default (stable on the ranked index order) |
| Vol validity | Must be non-NaN and `> 1e-12` to be picked |
| Empty picks | Row left all-zero (no position) |

## 7. Not applicable

No recession gate, no cash filter.

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_months = max(12, 36) + 1 = 37`.
- `compute_valid_start_date`: every asset needs `need = 37` monthly
  observations; start = max over assets of the 37th monthly
  observation. Raises `ValueError` if any asset has fewer than 37.
- `run_daily_direct` restricts the daily panel to dates ≥ start; the
  vol window is the binding constraint (36 months of monthly returns
  ⇒ 37 monthly prices).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end closes.
- **Signal → execution:** month-end T's signal is decision-aligned and
  becomes effective on the next trading day (runner `B.shift(1)`).
  Between signals, weights are held constant (ffill) — no intra-month
  trading.

## 10. Worked example

At month-end T, trailing 12m returns rank GLD, QQQ, SPY, TLT, IEF, DBC
as the top 6 with valid 36m vols. Weights = inverse-vol normalized —
e.g. if BIL-like low-vol assets are among the picks they dominate the
weight. These weights take effect on the next trading day and are held
all month.

## 11. Reference results (for validation, not for fitting)

Not recorded in docstring — re-run before quoting ("ours not yet
validated"). The whitepaper claims **11.43% CAGR / 1.10 Sharpe /
−10.44% MaxDD** (22 ETFs, 18 years, vs S&P 500 11.01% / −46.33%) —
the paper's figures on the paper's universe, not ours.

## 12. Known deviations from the source

1. **Universe:** 13 liquid ETFs (our subset) vs the paper's 22 — A1.
2. **Top-6 and 36m vol window are OUR specification** — the paper
   describes "top-ranked assets" + "risk parity" without publishing the
   exact N or vol window — A2.
3. **Risk parity = inverse trailing volatility normalized to 1.0** (A3);
   overweights BIL heavily whenever it makes the top 6.
4. **AMBIGUITY (stale docstring section, follow the CODE):** the
   docstring's DRAWDOWN ANATOMY describes a *tail-hedge* strategy —
   "put spreads decay", "slow bleed (insurance premium)", "hedge
   failed to pay" — which does not match this file's momentum top-6 +
   risk-parity logic at all. This section is a copy-paste artifact and
   should be rewritten from a real PCP validation run; do not treat it
   as describing PCP behavior.

## 13. Pseudocode

```
INPUT: daily adjusted closes for the 13 tickers
Pm = month-end closes (last trading day of each month)
for each month-end T in Pm (need >= 37 monthly obs per asset):
    mom12 = Pm.pct_change(12).loc[T]
    vol   = Pm.pct_change().rolling(36).std().loc[T]
    if mom12 empty or vol all-NaN: emit zero row; continue
    picks = top 6 by mom12 among assets with vol notna and > 1e-12
    if no picks: emit zero row; continue
    w = (1/vol[picks]) / sum(1/vol[picks]); assert sum == 1.0
    emit w as target weights for T
B_d = monthly weights ffill'd to daily (decision-aligned)
runner: rets = (B.shift(1) * (X-1)).sum(axis=1)   # T+1 execution
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel` — the runner's
default (trim to the common valid period, `dropna(how="any")`) applies,
and the 12m momentum / 36m vol windows are computed on the trimmed
panel (warmup restarts at the trim date).

## 15. Notes for builders

- `DATA_SOURCES`: yahoo = the 13 tickers; no parquet/csv.
- `PRICE_TYPE = "absolute"`.
- Practitioner paper, not peer-reviewed — "validate, don't trust" (A4).
