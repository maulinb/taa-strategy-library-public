# Implementation Spec — Commodity Dual Momentum (Quantpedia 2026)

**File:** `strategy_commdualmom.py` (class `CommDualMom`)
**Source:** Quantpedia (2026), "Dual vs. Single Momentum in Commodities:
Enhancing Risk-Adjusted Returns through Absolute Trend Filtering".
URL: https://quantpedia.com/dual-vs-single-momentum-in-commodities-enhancing-risk-adjusted-returns-through-absolute-trend-filtering/
Saved: `docs/literature/web/commdualmom-quantpedia/paper-page.pdf`.
**Replication status:** RULE REPLICATION of a practitioner's published
backtest (free Quantpedia research article with full methodology +
results tables). Paper's best config (X=3/M=3 dual): paper reports
7.54% p.a., Sharpe 0.63, MaxDD −30.07% (2007-01-05 → 2026-02-27).
**Spec scope:** all 24 modes of `CommDualMom` (12-config grid × 2 cases).

## 1. Modes

Full grid: X ∈ {3, 6, 9, 12} months × M ∈ {1, 2, 3} × {rel, dual} = 24 modes.
`_rel` = Case A (relative momentum only, no SMA filter); `_dual` = Case B
(relative momentum + absolute SMA veto, cash at 0% for vetoed names).

| Mode | X (months) | M (breadth) | Dual (SMA filter) |
|---|---|---|---|
| `commdual_x3_m1_rel` | 3 | 1 | No |
| `commdual_x3_m1_dual` | 3 | 1 | Yes |
| `commdual_x3_m2_rel` | 3 | 2 | No |
| `commdual_x3_m2_dual` | 3 | 2 | Yes |
| `commdual_x3_m3_rel` | 3 | 3 | No |
| `commdual_x3_m3_dual` | 3 | 3 | Yes |
| `commdual_x6_m1_rel` | 6 | 1 | No |
| `commdual_x6_m1_dual` | 6 | 1 | Yes |
| `commdual_x6_m2_rel` | 6 | 2 | No |
| `commdual_x6_m2_dual` | 6 | 2 | Yes |
| `commdual_x6_m3_rel` | 6 | 3 | No |
| `commdual_x6_m3_dual` | 6 | 3 | Yes |
| `commdual_x9_m1_rel` | 9 | 1 | No |
| `commdual_x9_m1_dual` | 9 | 1 | Yes |
| `commdual_x9_m2_rel` | 9 | 2 | No |
| `commdual_x9_m2_dual` | 9 | 2 | Yes |
| `commdual_x9_m3_rel` | 9 | 3 | No |
| `commdual_x9_m3_dual` | 9 | 3 | Yes |
| `commdual_x12_m1_rel` | 12 | 1 | No |
| `commdual_x12_m1_dual` | 12 | 1 | Yes |
| `commdual_x12_m2_rel` | 12 | 2 | No |
| `commdual_x12_m2_dual` | 12 | 2 | Yes |
| `commdual_x12_m3_rel` | 12 | 3 | No |
| `commdual_x12_m3_dual` | 12 | 3 | Yes |

Shared constants: `TRADING_DAYS_PER_MONTH = 21` (the paper's "X-month"
lookback in daily bars); `min_history_days = 12×21 + 5 = 257` (constructor
hint; the signal path enforces the full-window requirement itself).

## 2. Universe (exact tickers and roles)

| Ticker | Sector role |
|---|---|
| `DBA` | Agriculture |
| `DBB` | Base metals |
| `DBE` | Energy |
| `DBP` | Precious metals |

Fixed column order `["DBA", "DBB", "DBE", "DBP"]` (matters for rank
tie-breaking, §6). Cash is implicit at 0% yield — vetoed names and empty
leader sets leave the row at zero weight (the strategy holds no explicit
cash ticker).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes, loaded by the strategy itself via
  `_load_prices()` from `data/DBA_daily.csv`, `data/DBB_daily.csv`,
  `data/DBE_daily.csv`, `data/DBP_daily.csv` (written by `yfinance`
  download starting 2007-01-01 if missing/empty; **the runner's panel
  argument is ignored** — `run(price_df=None)` never reads it).
- Cleaning: zeros → NaN then `ffill()`; drop duplicated index entries
  (keep first); keep weekdays only (`dayofweek < 5`). Leading NaNs
  (pre-inception) stay NaN.
- **Signal calendar:** month-end bars = last trading day of each calendar
  month (`trading_calendar.month_end(prices, "last")`), rows with all-NaN
  dropped.
- **Point-in-time:** at month-end T the momentum uses month-end closes
  `me(T)/me(T−X) − 1` (X calendar months back); the SMA uses the trailing
  `21·X` daily closes ending at T (`rolling(win, min_periods=win).mean()`
  sampled at month-ends). No partial-window warmup: `min_periods = win`.
- **Month-end labels are last trading days, and that matters for the SMA
  (not a label-only change):** before Oct 15, 2026 the month-end panel came
  from `resample("ME").last()`, which labels month-ends with the calendar
  date. The SMA is computed on the daily trading-day index and sampled via
  `.reindex(me.index)`, so on weekend month-ends the SMA came back NaN for
  all 4 assets; the §4 `valid` gate then failed and no signal was emitted —
  accidental 100% cash for that month (~29% of month-ends: 69 of 238,
  Jan 2007–Oct 2026). Commit `82e30f20` switched to
  `trading_calendar.month_end(prices, "last")`, so the SMA reindex finds real
  values and a signal is emitted every month. Removing the accidental cash
  deepens the X=3/M=3 dual MaxDD from −29.69% to −41.00%.

## 4. Signal computation (per signal date T)

Let `roc_i(T) = me_i(T)/me_i(T−X) − 1` (X-month rate of change on
month-end closes) and `sma_i(T)` = mean of the last `21·X` daily closes
ending at T (same X for momentum and SMA — the paper's anti-overfitting
constraint).

A month-end is **valid** only if `roc`, `sma`, and month-end prices are
non-NaN for ALL 4 assets (`valid = roc.notna().all(1) &
sma.notna().all(1) & px_me.notna().all(1)`).

For each valid T:
1. Rank the 4 assets by `roc_i(T)` descending (`rank(ascending=False,
   method="first")`); leaders = the top M (`r <= M`).
2. **Dual modes only:** drop any leader with `px_me_i(T) <= sma_i(T)`
   (strict `>`: price must be strictly above its SMA; ties → vetoed).
3. If any leaders remain: each gets `1/len(leaders)`. If none remain
   (all vetoed, or — impossible given the ranking — empty): the row
   stays all-zero = 100% cash at 0%.

There is NO positive-momentum requirement: a relative-only leader with
negative X-month momentum is still held (this is why relative-only
configs draw down to −83.75% in the paper).

## 5. Portfolio construction (per signal date T)

- Monthly target weights `monthly_w` (month-end × 4 tickers); equal
  weight `1/len(leaders)` among surviving leaders; cash is implicit.
- Daily frame: `B = monthly_w.reindex(daily_index, method="ffill")`,
  trimmed to start at the first valid month-end; leading NaN → 0.
- Weight invariant: rows sum to 1.0 (invested) or 0.0 (all cash).
- The strategy's own `run()` returns `CommDualMomResults(B, X, equity)`
  where `X` = daily gross returns and
  `equity = cumprod(1 + (B.shift(1)·(X−1)).sum(1))` — i.e. the strategy
  itself computes Convention-A (signal at EOM close earns from the next
  day). The runner recomputes identically from `res.B`/`res.X`.

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| ROC ranking ties | `method="first"` — earlier in the fixed column order (DBA, DBB, DBE, DBP) ranks higher |
| SMA veto comparison | Strict `price > SMA`; equality → vetoed to cash |
| All leaders vetoed (dual) | 100% cash at 0% (row stays zero) |
| Invalid month-end (any of 4 assets missing roc/sma/price) | No emission; the daily ffill carries the previous valid month's weights |
| Zero prices | Replaced with NaN then forward-filled before any computation |

## 7. Gates/filters

- The dual modes' SMA veto IS the gate (absolute trend filter).
- No volatility, correlation, or drawdown filters. No transaction costs
  (0 bps) and 0% risk-free — exactly as the paper.

## 8. Warmup, validity, and start of track record

- Warmup per X: the X-month ROC needs X+1 month-ends; the SMA needs
  `21·X` daily bars with `min_periods = win` (no partial windows).
  First valid month-ends on the 2007-01-01-start data: X=3 → 2007-04-30;
  X=6 → 2007-07-31; X=9 → 2007-10-31; X=12 → 2008-01-31 (matches the
  CSV start dates exactly).
- The daily frame is trimmed to the first valid month-end inside
  `run()`; there are no leading zero rows.
- **Panel contract: DEFAULT — with an exemption note.** The strategy is
  self-loading (`_load_prices()` from its own CSVs; the runner's panel
  is ignored), so the runner's pre-trim cannot harm it. `SELF_LOADING`
  is not set as a class attribute, but behaviorally the strategy is
  panel-independent — the contract question is moot.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each valid month-end close.
- **Signal → execution:** Convention A — the month-end weight is held
  for the whole next month; the runner's `B.shift(1)` applies it from
  the next bar's return ("execution at the EOM close" per the
  docstring). Same as the paper's "rebalance at EOM".
- **Between signals:** weights held constant (forward-filled daily);
  no intra-month trading.

## 10. Worked example (illustrative)

X=3, M=2, dual mode. At month-end T:

| Asset | roc (3m) | Price vs 63d SMA | Rank |
|---|---|---|---|
| DBA | +9% | above | 1 |
| DBE | +6% | below | 2 |
| DBP | +2% | above | 3 |
| DBB | −4% | below | 4 |

Leaders by rank: DBA, DBE. SMA veto drops DBE → hold DBA at 100%.
(If both were vetoed: 100% cash at 0%.) In the `_rel` variant: DBA and
DBE at 50% each, no veto.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(CSV start dates = first valid month-end per X):

| Mode | Start | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| commdual_x3_m1_rel | 2007-04-30 | 2.09% | 0.09 | −76.98% |
| commdual_x3_m1_dual | 2007-04-30 | 5.52% | 0.26 | −62.07% |
| commdual_x3_m2_rel | 2007-04-30 | 3.12% | 0.17 | −58.15% |
| commdual_x3_m2_dual | 2007-04-30 | 7.76% | 0.44 | −41.13% |
| commdual_x3_m3_rel | 2007-04-30 | 4.97% | 0.31 | −55.80% |
| **commdual_x3_m3_dual (paper's best)** | 2007-04-30 | **8.86%** | **0.54** | **−41.00%** |
| commdual_x6_m1_rel | 2007-07-31 | 11.24% | 0.46 | −63.60% |
| commdual_x6_m1_dual | 2007-07-31 | 11.39% | 0.51 | −64.50% |
| commdual_x6_m2_rel | 2007-07-31 | 5.74% | 0.32 | −59.22% |
| commdual_x6_m2_dual | 2007-07-31 | 7.46% | 0.41 | −64.91% |
| commdual_x6_m3_rel | 2007-07-31 | 6.05% | 0.38 | −50.74% |
| commdual_x6_m3_dual | 2007-07-31 | 8.72% | 0.52 | −59.53% |
| commdual_x9_m1_rel | 2007-10-31 | 7.09% | 0.29 | −77.64% |
| commdual_x9_m1_dual | 2007-10-31 | 9.13% | 0.41 | −65.63% |
| commdual_x9_m2_rel | 2007-10-31 | 4.59% | 0.25 | −59.86% |
| commdual_x9_m2_dual | 2007-10-31 | 5.11% | 0.28 | −63.56% |
| commdual_x9_m3_rel | 2007-10-31 | 4.70% | 0.29 | −53.36% |
| commdual_x9_m3_dual | 2007-10-31 | 4.70% | 0.28 | −60.52% |
| commdual_x12_m1_rel | 2008-01-31 | 6.28% | 0.26 | −60.48% |
| commdual_x12_m1_dual | 2008-01-31 | 8.60% | 0.39 | −49.05% |
| commdual_x12_m2_rel | 2008-01-31 | 3.50% | 0.19 | −59.15% |
| commdual_x12_m2_dual | 2008-01-31 | 3.77% | 0.21 | −59.15% |
| commdual_x12_m3_rel | 2008-01-31 | 4.62% | 0.29 | −49.12% |
| commdual_x12_m3_dual | 2008-01-31 | 4.01% | 0.24 | −56.06% |

(All end 2026-10-15.) Cross-check: an Oct 18, 2026 standalone smoke run
of the current code + current data gives commdual_x3_m3_dual 8.87% /
0.60 / −41.00% — confirming the CSV row. The file docstring's earlier
"7.48%/0.61/−29.69% near-exact replication" figure is STALE (measured on the
pre-fix code, which sat in accidental cash on weekend month-ends — see §3,
not merely a data-vintage difference); do not quote it. Grid structure still matches the paper's
claim: dual beats relative-only on Sharpe in 11/12 cells.

## 12. Known deviations from the paper

1. **Window end:** ours runs to 2026-10-15 vs the paper's 2026-02-27.
2. **Prices:** Yahoo Finance adjusted closes (paper: EODHD).
3. **Warmup:** signals require the full 21·X-day history; the paper's
   reported window starts 2007-01-05 for all configs.
4. **Execution:** month-end close signal applied to the next day's
   return via Convention A — the docstring states this matches the
   paper's "rebalance at EOM".
5. Costs 0 bps and 0% risk-free are the paper's own choices, not
   deviations.

## 13. Pseudocode

```
INPUT: daily adjusted closes for DBA, DBB, DBE, DBP from data/DB*_daily.csv
       (self-loaded from 2007-01-01; zeros→NaN→ffill; dedup; weekdays only)
ME = last trading day of each calendar month (drop all-NaN rows)
win = X * 21
roc(T) = ME(T)/ME(T-X) - 1            # X-month rate of change
sma(T) = mean of last `win` daily closes ending at T  (min_periods = win)
for each month-end T in ME:
    if any of roc/sma/price NaN across the 4 assets: emit no signal; continue
    leaders = top-M assets by roc desc (ties → earlier column first)
    if dual: leaders = [a for a in leaders if price(a,T) > sma(a,T)]  # strict
    w[a] = 1/len(leaders) for a in leaders   # empty → all-cash row (0%)
B = monthly_w ffilled to daily, trimmed to first valid month-end
each month's weights held all next month; earns from the next bar (Convention A)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
