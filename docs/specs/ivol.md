# Algorithm Strat: Idiosyncratic Volatility — Ang, Hodrick, Xing & Zhang (2006) (ivol)

Source: Andrew Ang, Robert J. Hodrick, Yuhang Xing & Xiaoyan Zhang, "The Cross-Section of Volatility and Expected Returns", Journal of Finance 61(1), 2006, pp. 259-299.
Literature: paper-map row `data/paper_algorithm_map.csv` line 985 (search "ivol").
Build: `research/sandbox/strategy_ivol.py` (sandbox-only; QUARANTINED, not promoted).
Status: SANDBOX, 2026-11-14. **LABELED RECONSTRUCTION** — market-model residuals instead of the paper's FF3 residuals (A1). Promotion is Maulin's call; the Nov 2026 #40 fix restores the strategy to within 0.5pp of the Oct 15 baseline on both modes (see Validation), but promotion still needs the frozen-snapshot pass (§5.5) + review.

## Data

- `data/sp500_prices.parquet` via `ensure_cache` (PIT S&P 500 daily closes, 1995+), resampled to month-end closes (last trading day).
- Market returns: SPY daily returns from `data/sp500_ohlcv.parquet` (the `get_spy_returns` helper reads the `("Close", "SPY")` series; falls back to a `SPY` column).
- PIT membership from `data/membership/sp500.csv` — the survivorship control, replacing the paper's CRSP all-stocks universe (D3). The price panel holds current constituents + survivors only; delisted historical constituents without price history cannot be picked.
- Panel contract (§4.4): SELF_LOADING — the runner's panel is ignored; the strategy self-loads the two caches above. Missing/empty cache fails loudly via `ensure_cache` (never silently degrades).
- Deviations (from the docstring): (A1) market-model residuals, not FF3 residuals (the paper uses Fama-French 3-factor; rankings are highly correlated but not identical); (A2) 252-trading-day estimation window (the paper rebalances monthly on 1-month daily windows for the 1/0/1 strategy and also reports 12m/12m; 252d is our documented choice); (A3) S&P 500 large-cap universe, not CRSP all-stocks.

## Signals (monthly, month-end formation)

- For each stock, at each month-end M, regress its daily returns on SPY daily returns over the trailing 252 trading days (OLS, market model: r_i = alpha + beta * r_SPY + eps).
- IVOL = standard deviation of the regression residuals over that window. A stock needs a near-complete 252-day history (stocks with insufficient history are skipped).
- Rank all eligible stocks by IVOL ascending (lowest first). Quintile cutoffs: bottom 20% = low-IVOL, top 20% = high-IVOL.
- Formation month-end M, held month M+1 (monthly rebalance; next-month execution under Convention A — the runner's `B.shift(1)` applies each rebalance to the correct month).
- Decision-month relabel (Nov 2026 #40 fix): the monthly weight frame is relabeled by positional shift — decision month = previous row's label (first label kept as `Bm.index[0] - MonthEnd(1)`). The earlier arithmetic relabel (`Bm.index - MonthEnd(1)`) assumed calendar month-end labels and landed on non-trading calendar month-ends in 113/381 months, so the runner's X reindex missed those rows and recorded them flat (runner ivol_low fell to 7.84% while the standalone `_equity` still printed 12.69%, which is why the Oct 15 "same-data unchanged" check missed it).

## Modes (one row per mode; modes are never collapsed)

| Mode | Rule | Per-mode parameters |
|---|---|---|
| `ivol_low` | Long-only lowest-IVOL quintile, equal-weight | Bottom 20% by IVOL; fully invested long-only; no cash leg |
| `ivol_ls` | Long lowest-IVOL quintile / short highest-IVOL quintile (the paper's spread), equal-weight within legs | Bottom 20% long, top 20% short; dollar-neutral |

Each mode carries its own `"tickers"` dict (universe/market/cash roles); logic reads config, never literals. Both modes share the same IVOL signal; only the legs differ.

## Portfolio construction

- Monthly rebalance at month-end closes; equal-weight within each leg; no leverage beyond the 100%/100% long-short in `ivol_ls`.
- Gross of transaction costs and (for the short leg) borrow costs.
- First position 1996-02-29 (after the 252-day estimation warmup); last close 2026-09-30 (price panel ends 2026-10-09; 368 monthly formations).

## Validation (runner path, 1996-02-29 → 2026-09-30, re-measured Nov 2026 after the #40 fix)

| Mode | Ours CAGR / Sharpe / MaxDD | Oct 15 baseline | Δ vs baseline |
|---|---|---|---|
| `ivol_low` | 12.60% / 1.01 / -35.65% | 12.45% / 0.996 / -36.99% | +0.15pp — WITHIN the 0.5pp gate |
| `ivol_ls` | -17.70% / -0.76 / -99.74% | -18.18% / -0.787 / -99.78% | +0.49pp — WITHIN the 0.5pp gate |

Published (1963-2000 CRSP, value-weighted): high-minus-low IVOL spread ≈ -1.06%/month — high-IVOL stocks dramatically underperform.

What validates: `ivol_low` is a solid low-volatility anomaly sleeve (12.60%/1.01), consistent with the paper's direction. What does NOT validate on this dataset: `ivol_ls` (-17.70%) does not reject Ang et al. — it is invalidated by survivorship bias: the panel holds current constituents only, so bankrupt high-IVOL stocks are missing while surviving lottery-winners (TSLA/NVDA-type names) remain, mechanically crushing the short leg. The LS result on this dataset is uninterpretable as a test of the paper.

Before/after the Nov 2026 #40 fix (same data, runner path): buggy HEAD code gave ivol_low 7.84%/0.73/-26.91% (Oct 16 rerun: 7.71%) and ivol_ls -13.59%/-0.68/-98.99%; the fix restores 12.60% and -17.70% respectively. The residual fixed-vs-pre-change difference is negligible (CAGR +0.001pp, MaxDD -0.10pp — estimation-window edges shifting 1-3 days with the label change).

## Flags owed

- `ivol_ls` is uninterpretable on this panel (survivorship bias, see above) — never present it as a replication of the paper's spread.
- FF3 residuals (not total vol) is the known improvement — upgrading residuals to FF3 needs daily FF factors and re-validation against the paper's -1.06%/month spread; not implemented.
- The Oct 15 "same-data unchanged" check for the month-end conversion used the standalone `_equity` (unaffected by the relabel bug) instead of the runner path — the lesson is recorded in §7.7: separate code effects from data drift by rerunning on the same data through the runner path.
