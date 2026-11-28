# Implementation Spec — Short TQQQ/SQQQ Volatility-Decay Harvest

**File:** `research/sandbox/sandbox_strategy_shortletfdecay.py` (class `ShortLetfDecay`)
**Source:** Belobrad, David & Kalus, Filip (Quantpedia), "Shorting Leveraged ETFs:
The Role of Borrowing Costs and Rebalancing in Volatility-Decay Strategies",
Quantpedia blog, published 2026-10-23, captured 2026-10-23.
URL: https://quantpedia.com/shorting-leveraged-etfs-the-role-of-borrowing-costs-and-rebalancing-in-volatility-decay-strategies/
**Replication status:** LABELED RECONSTRUCTION. Core rule exact (50/50 short,
periodic rebalance); borrow-cost series is image-only in the paper, so a constant
1.8%/yr fee is OUR calibration (A1). **Validation: MIXED** — the weekly and
tranche specifications replicate; the headline daily-EOD benchmark (3.92%/yr,
5.1% vol) DOES NOT replicate from real ETF data (ours: 0.36%/yr, 1.09% vol)
and is documented as a likely paper-side backtest artifact (see §7).
**Literature:** `docs/literature/web/quantpedia-short-letfs/` (source.md, page
text copy).
**Panel contract:** SELF_LOADING. Loads TQQQ from `data/taa_prices.csv` via
`data/ensure_cache.py` plus SQQQ adjusted closes from Yahoo (first close
2010-02-09). Drops the panel's stale trailing edge before ffill (NaN guard).

## 1. Modes (never collapsed — one row per mode)

| Mode | Rebalance | Borrow fee | Paper target (2015-07-13 → 2026-08-08) | Ours (same window) |
|---|---|---|---|---|
| `shortletf_daily_benchmark` | every trading day, EOD, to −50/−50 | 0 | 3.92%/yr, Sharpe 0.77, vol 5.1% (Table 1) | 0.36%/yr, 0.33, vol 1.09% — DOES NOT REPLICATE |
| `shortletf_daily_fees` | every trading day, EOD, to −50/−50 | 1.8%/yr | 2.09%/yr, Sharpe 0.41 (Table 1) | −1.50%/yr, −1.37 — inherits benchmark artifact |
| `shortletf_weekly5_fees` | every 5th trading day ("Day 1" phase), drift between | 1.8%/yr | 0.66%/yr, Sharpe 0.11, vol 6.0% (Table 4, Day-1 row) | 1.63%/yr, 0.26, vol 6.37% — REPLICATES (inside paper's 0.66–2.87% start-day range) |
| `shortletf_tranche10_fees` | 10 staggered sub-books, each rebalanced every 10 trading days on its own phase; book = equal-weighted mean | 1.8%/yr | 2.19%/yr, Sharpe 0.34, vol 6.5% (Table 6) | 2.38%/yr, 0.32, vol 7.52% — REPLICATES |

All modes: weights set at a rebalance date's close apply from the NEXT trading day
(repo Convention A). Gross of transaction costs and taxes.

## 2. Data

- TQQQ: `data/taa_prices.csv` (adjusted closes). SQQQ: Yahoo `auto_adjust=True`.
- Both normalized to `datetime64[ns]` (repo datetime-resolution convention).
- No bad-tick cleaning on SQQQ/TQQQ: for 3x ETFs, >20% reversing days (e.g.
  2020-03-12/13) are genuine volatility, not bad prints; cleaning them corrupts
  the decay measurement.
- Sample start: first common trading day with both legs valid (2010-02-12).
  Validation slice: 2015-07-13 → 2026-08-08.

## 3. Backtest engine (`_run_short_book`)

Drift-aware long-short recursion, exact for negative weights:

```
w_eff ← (−0.5, −0.5) at each rebalance date's close (effective next day)
each day i:  port_r = w_eff · r_i − fee_annual/252
             equity[i] = equity[i−1] × (1 + port_r)
             w_eff ← w_eff × (1 + r_i) / (1 + port_r)     # drift update
```

- Daily mode: `rebalance_every=1` → weights reset every day; reduces exactly to
  `r_p = −0.5·r_TQQQ − 0.5·r_SQQQ − fee/252`.
- Weekly mode: `rebalance_every=5, phases=(0,)` → rebalance at index positions
  0, 5, 10, …; the book drifts between (this drift is what lets a sustained
  trend concentrate the losing leg — the paper's mechanism for weekly
  underperformance vs daily).
- Tranche mode: `rebalance_every=10, phases=(0,…,9)` → 10 staggered sub-books;
  book equity = mean of sub-book equities. Faithful to the paper's "execute
  1/N of the required adjustment each day".

## 4. Borrow-fee model (A1)

Constant `BORROW_FEE = 1.8%/yr`, deducted daily from the full book (gross short
notional = 100% of equity). Calibrated so the fee drag on the daily benchmark
matches the paper's (3.92% → 2.09% ≈ 1.83pp/yr). The paper's true fee series is
time-varying (Figure 1, image-only); ours is a flat approximation — disclosed,
not the authors'.

## 5. What the paper claims vs what replicates

- The paper's headline benchmark (3.92%/yr, 5.1% vol, Sharpe 0.77) is
  irreproducible: real TQQQ/SQQQ daily returns correlate at −0.9994, so a
  daily-rebalanced −50/−50 book has ~1.1% vol and earns ~0.35%/yr (the
  financing-spread residual). The paper's 5.1% vol implies ρ ≈ −0.82, which no
  real data supports. Treat the benchmark as a backtest artifact, not a target.
- The paper's substantive specifications — weekly rebalancing (start-day
  sensitivity) and tranche-based rebalancing — replicate within tolerance and
  carry the paper's real message: after costs the premium is ~1–2.4%/yr at
  Sharpe 0.1–0.3, concentrated in crisis episodes (COVID, Ukraine, Liberation
  Day), "largely neutral during ordinary market conditions".

## 6. Drawdown anatomy (observed 2026-10-23)

- Benchmark: worst −8.55%, peak 2022-11-30 → trough 2026-10-21 — a four-year
  sideways bleed, the paper's "neutral in ordinary markets" observed
  out-of-sample past its window end.
- Tranche-10 fees: −14.12% (peak 2022-12-15 → trough 2025-04-08); weekly-5d
  fees: −12.47%. Sustained trends let the short-SQQQ leg compound against the
  book for months while fees accrue daily.

## 7. Maintenance contract

Modifying logic / thresholds / universe / rebalance / data MUST update the
matching docstring sections in `sandbox_strategy_shortletfdecay.py` (§7
7-section standard); stale docs are worse than no docs; mark "needs review"
over wrong. If the paper's authors ever publish the borrow-fee series
numerically, replace the constant A1 fee and re-run validation — the
`daily_fees` mode verdict depends on it.
