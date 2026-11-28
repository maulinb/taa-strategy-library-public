# Implementation Spec — Transaction-Cost Optimization (TCO) and Reweighted Price Relative Tracking (RPRT)

**File:** `strategy_olps_tco.py` (class `OLPSTco`)
**Source:**
- TCO: "Transaction Cost Optimization for Online Portfolio Selection" (Lai, Tan et al.; SMU SIS research paper). Local PDF: `docs/literature/priority/transactioncost.pdf`.
- RPRT: Zhao-Rong Lai, Pei-Yi Yang, Liangda Fang, Xiaotian Wu, "Reweighted Price Relative Tracking System for Automatic Portfolio Optimization," 2018 (IEEE).

**Replication status:** LABELED RECONSTRUCTION — ported from the Marigold/universal-portfolios open-source implementations (MIT-licensed) into the Algo framework with next-open execution. No published CAGR/Sharpe to validate against (papers report on 1962–2010 benchmark datasets).
**Spec scope:** all five modes in `MODE_REGISTRY` (`TCO_MODE_REGISTRY` alias).

## 1. Modes

| Mode | Algorithm | Predictor `x~` | eta | trx_fee | eps | theta | w |
|---|---|---|---|---|---|---|---|
| `tco1_reversal` | TCO1 | reversal: `p_{t−1}/p_t` | 10.0 | 0.0002 | — | — | — |
| `tco1_trend` | TCO1 | trend: `p_t/p_{t−1}` | 10.0 | 0.0002 | — | — | — |
| `tco2_w5` | TCO2 | OLMAR-style MA: `mean(P_{t−4..t})/p_t` | 10.0 | 0.0002 | — | — | 5 |
| `rprt` | RPRT | MA: `mean(hist)/p_t` | — | — | 50.0 | 0.8 | 5 |
| `rprt_w10` | RPRT | MA: `mean(hist)/p_t` | — | — | 50.0 | 0.8 | 10 |

## 2. Universe (exact tickers and roles)

Ticker role (per-algorithm, declared in `MODE_REGISTRY`): `"universe": "sp500"`.
At run time: PIT S&P 500 members as of the panel's first date, intersected with
complete Open/Close history tickers in `data/sp500_ohlcv.parquet`. Requires
≥2 tickers. Static.

## 3. Data inputs and point-in-time timing

- **Prices:** daily Open and Close from the self-loaded `data/<index>_ohlcv.parquet`.
- TCO/RPRT states receive both the day's close-to-close relatives `x` and the
  day's close prices (for prediction). No lookahead: predictions use prices
  through close `t` only.

## 4. Signal computation (per day t)

**TCO (`_TCOState`):** keeps trailing closes (`maxw = 2` for reversal/trend,
`maxw = w` for MA). Prediction `x_pred`:
- reversal: `prices[-2] / close_t` (falls back to `close_t/close_t = 1` on day 1);
- trend: `close_t / prices[-2]`;
- ma (TCO2): `mean(prices[-w:]) / close_t`.
Update: drifted weights `updated_b = b·x / (b·x)` (fallback: keep `b` if
`b·x < 1e-16`); `vt = x_pred / (updated_b·x_pred)`;
`b_1 = eta·(vt − mean(vt))`; soft-threshold
`b_ = updated_b + sign(b_1)·max(0, |b_1| − lambda)`, `lambda = 10·trx_fee_pct`
`= 10 × 0.0002 = 0.002`; then `simplex_proj`. The soft-threshold zeroes out
low-conviction nudges — the transaction-cost-aware filter.

**RPRT (`_RPRTState`, Lai et al. 2018):** keeps trailing `window` closes.
Reweighted relative tracker: `phi` init `= hist[1]/hist[0]`; each day:
`x_pred = mean(hist)/close_t`; `last_rel = close_t/close_{t−1}`;
`gamma = theta·last_rel / max(theta·last_rel + phi, 1e-16)`;
`phi ← gamma + (1 − gamma)·phi/last_rel`. PA-style update:
`d = phi − mean(phi)`; `lam = max(0, (eps − b·phi)/(d·d))` (0 if `d·d < 1e-16`);
if `lam > 0`: `b_ = b + lam·diag(x_pred)·d`, clipped to ±1e10, then
`simplex_proj`.

## 5. Portfolio construction

Both states return simplex vectors — **long-only, fully invested**.
RPRT's `eps=50` is deliberately aggressive (predicted relatives deviate far
from 1) and can concentrate the book.

## 6. Tie-breaking and comparison-edge summary

- TCO soft-threshold: `max(0, |b_1| − lambda)` — a nudge exactly at lambda is zeroed.
- RPRT: `lam` uses `max(0, ...)`; degenerate `d·d` holds.
- No cross-asset ranking; universe order has no effect.

## 7. Costs

`gamma = 0.0002` (2 bps): `r_net = (1 + r_gross)·(1 − gamma·turnover) − 1`,
`turnover = Σ|b_next − b_open| / 2`. (TCO's internal `trx_fee_pct = 0.0002` is
the *planning* cost for the soft-threshold; the backtest applies gamma on
actual turnover separately.)

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** first `WARMUP = 20` trading days held uniform `1/n` while the
  state steps (TCO states need 2/w prices before their first prediction).
- **Rebalance:** daily, **next-open**: `b_{t+1}` decided at close `t` (state
  stepped on `X[t]` **after** the trade accounting each day); overnight on old
  weights; trade at `open_{t+1}` paying gamma; intraday on new weights.
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`; the strategy
  **self-loads** `data/<index>_ohlcv.parquet`. No `prepare_panel` override;
  the runner's default panel contract is effectively moot.
- Result: `mode`, `execution = "open"`, `daily_turnover`, `equity_net`,
  `tickers_used`.

## 9. Reference results (for validation, not for fitting)

Runner after the Nov 14 #100 fill-aware-X fix (Nov 11 data vintage;
verified to reproduce the honest next-open equity_net to machine
precision):

- `tco1_trend`: **0.83% CAGR / −93.99% MaxDD** (2015-01-02 → 2026-10-09).
  Before the fix the runner reported 12.12% / −93.91% (the old
  close-to-close X overstated it by 11.3pp).
- `tco2_w5`: **6.59% CAGR / −89.69% MaxDD**. Before: 9.50% / −88.20%.

No own CAGR/Sharpe/MaxDD figures are recorded in the module docstring —
**not recorded in docstring — re-run before quoting**. The docstring's
DRAWDOWN ANATOMY is marked "(observed — fill after first validation run)".
Per-mode validation CSV: `data/olps_tco_validation_20261012.csv`.

## 10. Known deviations from the papers

1. **Execution:** next-open vs papers' close-to-close.
2. **Universe:** PIT S&P 500 ∩ complete-history tickers, not the papers'
   1962–2010 benchmark datasets.
3. **TCO's `trx_fee_pct = 0.0002`** is set to the 2bp test cost, so the
   soft-threshold `lambda = 10·trx_fee_pct = 0.002` follows the paper's formula.
4. **Warmup:** 20 days uniform; papers specify none.

## 11. Pseudocode

```
INPUT: self-loaded Open/Close panel (data/<index>_ohlcv.parquet)
U = PIT sp500 members at panel start ∩ complete-history tickers
state = TCO(pred, w, eta, trx) | RPRT(window, eps=50, theta=0.8)     # by mode
hold uniform for first 20 days while state steps on (X, closes)
for each day t from 20 to T-2:
    b_next = state.b
    overnight = open_{t+1}/close_t; trade at open, gamma cost
    intraday  = close_{t+1}/open_{t+1}; hold b_next
    state.step(X[t], P[:, t+1])       # observe day t+1's move for tomorrow
r_net(d) = (overnight*intraday - 1) with (1 - gamma*turnover) drag
```

## 12. Notes / ambiguity flags

- ⚠️ **TCO predictor edge on the first state step:** the reversal/trend
  predictors fall back to `x_pred = 1` when only one close is buffered
  (`prev = p`), so day-1 steps are passive. Behavior as coded.
- `lambda = 10·trx_fee_pct` is the paper's formula — do not "simplify" it
  (maintenance note in the docstring).
- RPRT's `phi` tracker is initialized from the first two closes and then
  updated daily; `phi` is a vector over assets.
- Module `__main__` block: construction smoke tests + synthetic finiteness /
  simplex-validity tests for TCO (reversal, ma) and RPRT.

## Quarantined modes (Oct 31, 2026)

tco1_reversal, rprt, rprt_w10 moved to `research/sandbox/sandbox_strategy_olps_tco.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
