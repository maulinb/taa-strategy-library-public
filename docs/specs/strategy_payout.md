# Implementation Spec — Net Payout Yield Market Timing

**File:** `strategy_payout.py` (class `PayoutTiming`)
**Source:** Boudoukh, Michaely, Richardson & Roberts (2007, Journal of
Finance), "On the Importance of Measuring Payout Yield: Implications
for Asset Pricing" (https://doi.org/10.1111/j.1540-6261.2007.01216.x).
**Replication status:** academic basis verified; the trading rule is
OUR SPEC (labeled) — the paper studies return predictability, not a
trading rule.
**Spec scope:** the single registry mode `payout_timing`.

## 1. Modes

| Mode | Rule |
|---|---|
| `payout_timing` | Tercile 3 (top) → 100% SPY; tercile 2 (mid) → 80% SPY / 20% BIL; tercile 1 (bottom) → 50% SPY / 50% BIL |

Per-mode parameter table (from `PAYOUT_MODE_REGISTRY`):

| Mode | `tickers` | `funds` |
|---|---|---|
| `payout_timing` | `{equity: SPY, cash: BIL}` | `[SPY, BIL]` |

Constants: `Q_HISTORY = 16` (trailing quarters for the tercile
ranking).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `equity` | SPY | equity leg |
| `cash` | BIL | cash leg |

The payout signal itself is market-wide (cap-weighted aggregate across
S&P 500 constituents); only SPY/BIL are traded.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for SPY, BIL (Yahoo).
- **Payout signal:** `data/payout_cache.csv` (built by
  `data/pull_payout.py` via `ensure_cache` at import; the strategy
  never calls FMP itself). Per-quarter rows: `year`, `quarter`,
  `net_payout_yield` = cap-weighted aggregate of
  (dividends + repurchases − issuances) / market cap across S&P 500
  constituents, from FMP quarterly cash-flow statements. Historical
  market caps use the price-ratio method
  (mktcap(t) = mktcap(now) × price(t)/price(now)); ~5y of FMP quarterly
  history, so the 10y ranking window from the paper's spirit is
  infeasible (A2).
- **Signal calendar:** quarterly signal mapped to trading month-ends.

## 4. Signal computation

`load_payout_signal()`:

1. Read the cache; keep rows with `year` 2000..current and
   `quarter` 1..4; sort chronologically.
2. Quarter-end month → signal date = quarter-end **+ 3 calendar months**
   (1-quarter 10-Q filing lag; conservative).
3. Expanding-window tercile vs trailing `Q_HISTORY = 16` quarters:
   for quarter i (i ≥ 16): `p = (window ≤ cur).mean()` where
   `window` = the prior 16 quarters' net payout yields.
   `tercile = 1 if p < 1/3 else (3 if p ≥ 2/3 else 2)`.
   The first 16 quarters emit no tercile.
4. The tercile series is **ffill-reindexed** (not exact-reindexed) onto
   trading month-ends — ~2/7 of quarter-end signal dates fall on
   weekends and would otherwise be silently dropped, leaving a stale
   tercile (fixed 2026-10-12). A weekend signal takes effect at the
   next trading month-end; the signal is never used before its signal
   date (no lookahead).

`_equity_pct_monthly(month_ends)`: equity weight = 0.80 default (mid
tercile); 1.00 where tercile == 3; 0.50 where tercile == 1; NaN where
the tercile is NaN (pre-signal history).

## 5. Portfolio construction (per month-end)

- `B[SPY] = eq.fillna(0.0)`, `B[BIL] = 1 − B[SPY]`; where `eq` is NaN
  (no tercile yet), the row is forced to 100% BIL.
- Daily mapping: `B_d = B_m.reindex(combined).ffill().reindex(px.index)`;
  rows with zero weight-sum are forced to 100% BIL.
- **Convention A:** B is decision-aligned (month-end signal, next-month
  application); the runner's `B.shift(1)` provides the single execution
  lag. No internal shift.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Tercile cutoffs | Strict: `p < 1/3` → tercile 1; `p ≥ 2/3` → tercile 3; else 2 |
| Weekend signal dates | ffill to the next trading month-end (no lookahead) |

## 7. Not applicable

No regime gate beyond the tercile itself.

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_months = 0`.
- The binding warmup is the tercile: 16 trailing quarters + 1-quarter
  filing lag → the first tercile appears ~17 quarters after the
  cache's 2000 start.
- `compute_valid_start_date` = max(first all-valid price date, first
  tercile date). `run_daily_direct` restricts the price panel to dates
  ≥ that start.
- No zero-filling through the warmup: pre-signal rows are 100% BIL,
  and the track record starts at the valid start date.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The quarterly tercile is held
  constant between quarter-ends (ffill).
- **Signal → execution:** the tercile known at month-end M sets the
  weights applied during the following month; the runner's `B.shift(1)`
  makes each monthly position effective from the next trading day.
  No lookahead (A7).

## 10. Worked example

At a month-end, the latest known quarter (lagged one quarter) has net
payout yield above the 66.7th percentile of its trailing 16 quarters →
tercile 3 → that month-end's row is 100% SPY / 0% BIL, held (ffill)
through the next month until the next signal.

## 11. Reference results (for validation, not for fitting)

Not recorded in docstring — re-run before quoting. (The paper
documents return predictability; there is no strategy backtest to
match.)

## 12. Known deviations from the source

1. **Ranking window:** 16 trailing quarters, not 40 (FMP quarterly
   cash-flow history covers ~5y; 10y infeasible) — labeled A2.
2. **AMBIGUITY (docstring disagrees with itself; follow the CODE):**
   the docstring's "Signal construction" section says "terciles vs
   trailing 40 quarters (10y)", but A2 and the code (`Q_HISTORY = 16`)
   use 16 quarters. **The code (16) governs.**
3. **Historical market caps:** price-ratio method (A5); assumes shares
   outstanding roughly constant (conservative, understates past yields
   slightly).
4. **Trading rule:** the entire tercile→allocation mapping is our spec
   (A6); the paper studies predictability, not a rule.

## 13. Pseudocode

```
INPUT: payout_cache.csv (quarter, net_payout_yield); daily SPY/BIL closes
sig_date(q) = quarter_end(q) + 3 calendar months          # 1Q filing lag
for each quarter i >= 16:
    p = mean(trailing_16_quarters <= cur)
    tercile[i] = 1 if p < 1/3 else (3 if p >= 2/3 else 2)
terc_m = tercile ffill-reindexed onto trading month-ends
eq = 0.80; eq[terc_m==3] = 1.00; eq[terc_m==1] = 0.50; eq[NaN] -> 100% BIL row
B_d = monthly B ffill'd to daily; zero rows -> 100% BIL
track record from max(price start, first tercile date)
runner: rets = (B.shift(1) * (X-1)).sum(axis=1)
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel` — the runner's
default (trim to the common valid period, `dropna(how="any")`) applies.
The tercile signal is computed from the cache (not the panel), so the
trim only affects the price panel.

## 15. Notes for builders

- `DATA_SOURCES`: yahoo `[SPY, BIL]`; csv `[payout_cache.csv]`
  (FMP-sourced upstream via `data/pull_payout.py`; the strategy itself
  never calls FMP).
- `PRICE_TYPE = "absolute"`. `funds` must be exactly `[equity, cash]`.
- A4: buybacks collapse in crashes — this is a slow valuation overlay,
  NOT a crash hedge; do not expect drawdown protection.
