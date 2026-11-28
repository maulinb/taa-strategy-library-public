# Implementation Spec — Hierarchical Risk Parity (HRP)

**File:** `strategy_hrp.py` (class `HRP`)
**Source:** Marcos López de Prado (2016), "Building Diversified
Portfolios that Outperform Out of Sample," Journal of Portfolio
Management 42(4). Read from the open-access preprint (no local PDF);
formulas transcribed 2026-10-12, following the paper's Sections 2–4
and the well-known mlfinlab reference implementation.
**Replication status:** reconstruction from paper text. The paper is a
*framework* paper (Monte Carlo horse-races vs CLA), not a single
backtest recipe — lookback, rebalance frequency, and universe are OUR
choices; there is no single published number to replicate. Validation is
internal (unit test + mode-level CSV).
**Spec scope:** the `HRP` class and its 3 registry modes (`hrp_252`,
`hrp_126`, `hrp_63`).

## 1. Modes

| Mode | Covariance lookback | Character |
|---|---|---|
| `hrp_252` | 252 trading days | Slowest, most stable |
| `hrp_126` | 126 trading days | More responsive |
| `hrp_63` | 63 trading days | Most responsive |

Each registry entry carries `tickers = {"universe": "sp500"}` (the PIT
index whose members form the allocation set) and a `lookback`; the
label records the lookback and monthly cadence.

## 2. Universe (exact tickers and roles)

- **Ticker roles:** `tickers = {"universe": "sp500"}` per registry entry.
- **Allocation set:** PIT S&P 500 members **at the first date of the
  loaded panel** (`members_on("sp500", start)`), intersected with names
  having **complete open AND close history** over the whole panel (any
  ticker with any NaN in open or close is dropped). This is a fixed
  membership set for the run (membership as of the start date, not
  re-selected monthly) — documented as matching the approach in
  `strategy_olps_modern.py`.
- The class sets `PIT_MANAGED_UNIVERSE = True`.

## 3. Data inputs and point-in-time timing

- **Prices:** `data/sp500_ohlcv.parquet` (Open **and** Close), self-loaded
  in `run()` when no `opens` argument is passed (`_load_ohlcv`); the
  runner may pass `S` as closes with `opens` supplied.
- **Returns for covariance:** daily **LOG** returns over the trailing
  lookback window ending ON the signal date (inclusive).
- **Signal calendar:** the **last trading day of each calendar month**,
  derived from the price index itself
  (`groupby(index.to_period("M")).tail(1)`).
- **Panel contract (Oct 18, 2026):** `PIT_MANAGED_UNIVERSE = True`, so
  `Algo.prepare_panel` returns the panel **untrimmed** — the strategy
  manages its own universe and warmup. The engine raises if fewer than 2
  tickers survive the complete-history filter.

## 4. Signal computation (per month-end signal date d)

Constants: `lookback` ∈ {252, 126, 63}; `GAMMA = 0.0002` (2 bps, §9).

**Step 1 — eligibility:** skip d if `d < px.index[lookback]`
(first signal needs `lookback` days of history).

**Step 2 — covariance:** `cov = np.cov` of the trailing `lookback` daily
log-returns (window `[i−lookback+1, i]` inclusive of d). Drop
zero-variance names (guard; shouldn't happen after the
complete-history filter); skip the month if fewer than 2 remain.

**Step 3 — HRP weights (`hrp_weights`):**
1. Drop zero/non-finite-variance assets; if fewer than 2 remain,
   fall back to uniform over valid assets (degenerate guard).
2. Correlation distance `d_ij = sqrt(0.5 × (1 − rho_ij))` (clipped,
   NaN → 0, diagonal 0).
3. **Single-linkage** hierarchical clustering on the distance matrix.
4. **Quasi-diagonalization:** leaf ordering from the linkage tree
   (`_quasi_diag_order`).
5. **Recursive bisection:** at each binary split of the ordered list,
   allocate between the halves in **inverse proportion to their cluster
   variances**, where each cluster's variance is computed with
   **inverse-variance (1/diag) weights inside the cluster**:
   `a1 = 1 − v1/(v1+v2)`; `w[c1] *= a1`, `w[c2] *= (1−a1)`.
6. Normalize to sum 1.0. **No matrix inversion anywhere** — the paper's
   load-bearing property.

**Step 4 — unit test:** `__main__` verifies that on a diagonal
covariance the weights equal inverse-variance weights to 1e-10, are
non-negative, and sum to 1.

## 5. Portfolio construction (next-open execution with share accounting)

Unlike the weight-frame strategies, HRP simulates **share holdings**:

- Signal at month-end close d → trade at the **open of the next trading
  day** (Maulin's next-open rule). `exec_dates` maps each signal date to
  the next trading day.
- On an execution day: compute drifted pre-trade weights from current
  shares at the open; **turnover** = ½ × Σ|w_target − w_pre|;
  shares = (w_target × current_value) / open_price.
- Between rebalances: shares are held constant (**drift** — the daily
  weight frame `B_d` records drifted weights, not the static targets).
- The record starts at the first tradable open after the first signal
  (`self._start_date`); before allocation, equity = initial wealth.
- **Net returns:** gross equity path with `GAMMA` (2 bps) charged on the
  turnover series: `rets_net = gross_rets × (1 − gamma × turnover)`;
  day 1 return = 1.0 (no cost on inception). `res.equity_net` carries
  the net-of-cost path; `res.daily_turnover` the turnover series.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Linkage | Single linkage (paper's choice) |
| Leaf ordering | Deterministic quasi-diagonalization of the linkage tree |
| Bisection splits | `len // 2` split of the ordered list; `a1 = 1 − v1/(v1+v2)` (0.5 if v1+v2 = 0) |
| Zero-variance assets | Dropped before clustering |
| < 2 valid assets | Degenerate uniform fallback; < 2 tickers in universe → ValueError |

## 7. Warmup, validity, and start of track record

- **Signal warmup:** `lookback` trading days of log-returns (252/126/63).
- **Universe warmup:** the allocation set requires complete open+close
  history over the loaded panel — names listing mid-panel are excluded
  (documented design choice, not a bug).
- Track record starts at the first tradable open after the first
  month-end signal.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly, at each month-end signal; traded at the next
  open. Full rebalance to HRP targets each month (shares recomputed).
- **Between rebalances:** buy-and-hold drift (share-constant).
- **No lookahead:** the signal uses log-returns through the signal
  close (inclusive); execution is at the next open.

## 9. Costs

- **2 bps per unit of turnover** (`GAMMA = 0.0002`), charged on the
  one-way turnover series: `rets_net = gross × (1 − 0.0002 × turnover)`.
  This is one of the few library strategies with an explicit cost model
  in the engine (`res.equity_net`).

## 10. Reference results (for validation, not for fitting)

- Paper map row 708: `hrp_252` **8.21% CAGR / 0.60 Sharpe / −36.18%
  MaxDD** (2016 → 2026, sp500, 2 bps, open execution). The paper's Monte
  Carlo claim (HRP > CLA out of sample) has no direct numeric
  comparison; this is our backtest, not a replication figure.
- Docstring DRAWDOWN ANATOMY (2016–2026, 2 bps, open execution):
  COVID crash −36.36% on hrp_252 (peak 2020-02-14 → trough 2020-03-23,
  recovered 2020-08-10); MaxDD −35.0% to −36.4% across modes (vs −55%
  for cap-weighted SPY on the same window). Exact per-mode depths:
  `data/hrp_validation_20261012.csv`.
- ⚠️ **STALE flag:** the docstring notes "post-fix re-run pending at
  time of writing" — re-run before quoting any of these figures.

## 11. Known deviations from the paper

1. **Lookback/rebalance/universe are ours:** monthly rebalance, S&P 500
   PIT members with complete history, 252/126/63d covariance (the paper
   uses expanding-window Monte Carlo comparisons; it is silent on live
   estimator details).
2. **Covariance estimator:** daily LOG returns over the trailing
   lookback — our choice.
3. **Execution:** next-open (the paper assumes close-to-close).
4. **Costs:** 2 bps on turnover (the paper has no cost model).
5. **Universe membership** is fixed at the panel's first date (PIT at
   that date) rather than re-selected monthly.

## 12. Pseudocode

```
INPUT: SPY... S&P 500 daily Open/Close (self-loaded sp500_ohlcv.parquet); panel UNTRIMMED (PIT_MANAGED_UNIVERSE)
tickers = PIT S&P 500 members at first panel date ∩ complete open+close history
logret = daily log returns
M = actual last trading day of each calendar month
for each signal date d in M with d ≥ index[lookback]:
    cov = np.cov(logret over trailing `lookback` days ending at d)
    w = hrp_weights(cov)      # single-linkage → quasi-diag order → recursive bisection (§4.3)
    schedule trade at open of next trading day after d
simulate share holdings from first execution open:
    on execution day: turnover = ½Σ|w_target − w_pre|; shares = w_target × value / open
    between: hold shares (drift); B_d = drifted weights
    equity_gross from shares × close; rets_net = gross × (1 − 0.0002 × turnover)
report res.equity_net (net of 2bps turnover cost)
```
