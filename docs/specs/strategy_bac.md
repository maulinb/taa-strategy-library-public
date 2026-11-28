# Implementation Spec — Betting Against Correlation (Asness, Frazzini, Gormsen & Pedersen 2020)

**File:** `strategy_bac.py` (class `BettingAgainstCorrelation`)
**Source:** Cliff Asness, Andrea Frazzini, Niels Joachim Gormsen & Lasse He
Pedersen (2020), "Betting Against Correlation: Testing Theories of the
Low-Risk Effect", Journal of Financial Economics 135(3). SSRN 2913508.
**Replication status:** LABELED RECONSTRUCTION of the paper's core sort.
**Spec scope:** both registry modes.

## 1. Modes

| Mode | Construction |
|---|---|
| `bac_ls` | Long bottom correlation quintile / short top correlation quintile (the paper's factor framing) |
| `bac_long` | Long-only bottom quintile (investable variant) |

Shared parameters: `CORR_WINDOW=252` trading days for correlation
estimation, `QUINTILE=0.20`. `MODE_REGISTRY` carries `tickers` =
{universe: "S&P 500 daily closes (data/sp500_prices.parquet, 1995+)",
market: "SPY (correlation benchmark)", cash: "none: fully-invested long-short / long-only"}.

## 2. Universe (exact tickers and roles)

- **Stock universe:** all columns of `data/sp500_prices.parquet` (daily
  closes, S&P 500, 1995+). PIT-managed (`PIT_MANAGED_UNIVERSE = True`) —
  the runner does not pre-trim; the class manages its own panel.
- **Market benchmark:** SPY daily returns — first from
  `data/spy_prices.parquet` ("SPY" column), else `data/sp500_ohlcv.parquet`
  ("SPY" close / ("Close","SPY")), else falls back to the universe
  equal-weight mean daily return.
- No cash leg (fully invested).

## 3. Data inputs & point-in-time timing

- Daily closes of every stock (`sp500_prices.parquet`), daily SPY returns
  (per the fallback chain above).
- Signals at **month-end** (last-trading-day labels from
  `trading_calendar.month_end(px[px.notna().any(axis=1)], "last")`).
- All correlations use daily data through the formation month-end only —
  strictly PIT.

## 4. Signal computation (per signal date T = month-end m)

1. Daily returns `daily_rets = px.pct_change()`; SPY return series `spy_r`
   aligned to `px.index` (missing filled 0.0).
2. Estimation window: `[end − 403 calendar days, end]` where
   403 ≈ int(252 × 1.6). Skip the month if the window holds fewer than
   176 rows (252 × 0.7).
3. For each stock: Pearson correlation of its daily returns vs SPY over the
   window. A stock needs ≥ 252 valid observations, else its correlation is
   NaN (`c[~valid] = np.nan`).
4. Drop NaN correlations. Skip the month if fewer than 20 valid
   correlations remain.
5. Rank ascending (lowest correlation = rank 1). `nq = max(1, int(len(c) ×
   0.20))`. `low` = the nq lowest-correlation stocks, `high` = the nq
   highest.
6. Weights (Convention A — `Bm[m]` = weights **decided** at month-end m;
   they earn month m+1 via the runner's one-month shift):
   - `bac_ls`: `+1/len(low)` on low leg, `−1/len(high)` on high leg
     (equal-weighted within legs; gross exposure 2.0, net 0).
   - `bac_long`: `+1/len(low)` on the low leg only (fully invested).
7. Rows before the first month with non-zero weights are dropped
   (`Bm.iloc[first:]`).

Ties: `np.argsort` on correlation values (quicksort — not stable, but ties
in floating-point correlations are measure-zero; no explicit tie-break is
coded).

## 5. Portfolio construction

- `bac_ls`: dollar-neutral long/short, equal weight within each quintile leg.
- `bac_long`: 100% in the low-correlation quintile, equal-weighted.
- No volatility-matching across legs (the paper matches leg volatilities to
  isolate the correlation component — labeled simplification A1).
- Monthly rebalance.

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| Correlation ties in ranking | `np.argsort` order (no deterministic tie-break coded; float ties ~impossible) |
| < 20 valid correlations in a month | Month skipped (zero row, later dropped by first-nonzero truncation) |
| Stock with < 252 valid obs | Correlation set to NaN (excluded from that month's sort) |
| Window < 176 rows | Month skipped entirely |
| SPY data missing everywhere | Falls back to universe mean return as the market proxy |

## 7. Gates/filters

None — no defensive leg, no drawdown filter. `bac_ls` is always
dollar-neutral; `bac_long` always fully invested.

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- Warmup: 252 valid daily observations per stock for the correlation
  estimate → first signals 1996-01-31 on the 1995+ panel.
- `run_monthly_direct`: `r = me.pct_change()` on the Bm index; gross =
  `(Bm.shift(1) × r).sum(axis=1)` → month m+1 return (single one-month
  shift; the 2026-10-12 Convention-A fix removed a double-lag).
- **Panel contract:** EXEMPT — `PIT_MANAGED_UNIVERSE = True`; the runner
  must not pre-trim this strategy's panel. The class manages its own
  PIT universe.

## 9. Rebalance schedule & execution timing

- Monthly. `Bm[m]` decided at month-end close m earns the return of month
  m+1 (one-month shift in `run_monthly_direct`).
- `run_daily_direct` / `run` delegate to `run_monthly_direct`; the
  AlgoResult carries monthly weights and `res._equity`/`res._port`.

## 10. Worked example

At month-end T, 100 stocks have valid 252d correlations vs SPY. Sorted
ascending: the 20 lowest (nq = int(100 × 0.20) = 20) form the low leg, the
20 highest the high leg.

- `bac_ls`: each low-leg stock gets +1/20 = +5.0%; each high-leg stock gets
  −1/20 = −5.0%. Gross 200%, net 0.
- `bac_long`: each low-leg stock gets +5.0%; everything else 0.

These weights, decided at T's close, earn the return of month T+1.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), monthly,
1996-01-31 → 2026-10-09:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `bac_ls` | 1.98% | 0.15 | −44.34% |
| `bac_long` | 19.32% | 1.25 | −49.92% |

Consistent with the file's documented validation (`bac_long` 19.15% /
1.22 / −50.13%, `bac_ls` 1.92% / 0.21 / −44.43% on 1996–2026). Honest
verdict per the docstring: the long-short premium is NOT confirmed on
modern large-cap data with this simplified construction (no
volatility-matching, A1); the long-only low-correlation leg is strong
(survivorship caveat: current constituents backfilled).

## 12. Known deviations

1. No volatility-matching across legs (paper's identification trick;
   labeled simplification A1) — the largest known gap vs the paper.
2. S&P 500 large-cap universe, not the paper's broader cross-section.
3. 252-day correlation window is a documented assumption (A2); the paper's
   exact window was not extracted.
4. Simple (not log) return compounding for the spread.

## 13. Pseudocode

```
INPUT: daily closes px (sp500 panel), SPY daily returns spy_r
me = month_end(px[px.notna().any(axis=1)], "last")   # trading-day labels
rets = px.pct_change()
for each month-end m in me.index:
    window = rets.loc[m - 403 days : m]
    if len(window) < 176: continue
    c = window.corrwith(spy_r.loc[window.index])     # per-stock 252d corr
    c[count < 252] = NaN; c = c.dropna()
    if len(c) < 20: continue
    order = argsort(c.values)                        # ascending
    nq = max(1, int(len(c) * 0.20))
    low, high = first nq, last nq
    bac_ls:   Bm[m, low] = +1/nq; Bm[m, high] = -1/nq
    bac_long: Bm[m, low] = +1/nq
Bm = Bm.iloc[first_nonzero:]
# execution (run_monthly_direct): month m+1 return
r = me_panel.pct_change().loc[Bm.index].fillna(0)
gross = (Bm.shift(1) * r).sum(axis=1)
equity = (1 + gross).cumprod()
```
