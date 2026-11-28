# Implementation Spec — Industry Momentum (Moskowitz & Grinblatt 1999)

**File:** `strategy_sector_mg99.py` (class `IndustryMomentumMG99`)
**Source:** Moskowitz & Grinblatt (1999), "Do Industries Explain Momentum?",
Journal of Finance 54(4), 1249–1290 —
https://EconPapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:4:p:1249-1290
**Replication status:** verified replication (rules re-implemented on a
substituted universe).
**Spec scope:** the two registry modes. `main()` is a validation/plot
harness (out of scope).

## 1. Modes

| Mode | Rule |
|---|---|
| `mg99_longshort` | Paper rule: long top-3 / short bottom-3 industries, 6-month holding, overlapping monthly cohorts |
| `mg99_longonly` | Non-paper variant: top-3 long-only |

Per-mode parameters: `MODE_REGISTRY` entries carry only `mode` and the
`tiggers` dict (see §2) — no further per-mode parameters. Key constants:
`FORM_MONTHS = 6`, `HOLD_MONTHS = 6`, `N_LONG = 3`, `N_SHORT = 3`,
`MIN_VALID_INDUSTRIES = 12`, `COST_BPS = 0.0002`.

## 2. Universe (tickers and roles — special)

The "universe" is **not a ticker list**; it is the French 48-industry
value-weighted monthly return panel (`data/french_48_industry_vw.parquet`).
`MODE_REGISTRY` tickers are descriptive strings:

| Role | Value |
|---|---|
| universe | "French-48 VW industry panel (data/french_48_industry_vw.parquet)" |
| cash | "none: L/S mode is dollar-neutral; long-only mode is fully invested" |

`required_tickers()` returns `["SPY"]` — a benign ticker so the runner's
non-empty panel gate passes; the frame itself is unused. The traded
columns are the French 48 panel columns (industry names, not tickers).

## 3. Data inputs and point-in-time timing

- **Industry returns:** monthly French 48 value-weighted returns as decimals,
  1926-07 → 2026-08, from `data/french_48_industry_vw.parquet` (stored as
  percent; code divides by 100). Sentinel −99.99 → NaN.
- **Everything is monthly.** There is no daily leg: `run_monthly_direct`
  computes monthly weights and monthly net returns. The runner panel is
  ignored (`run(S)` → `run_monthly_direct()` with no use of S).
- **Timing:** formation at month-end f uses months [f−5, f]; the cohort
  earns months f+1 … f+6. Decision-month weight `B[m]` is the book *for*
  month m+1 (Convention A, monthly analogue: `gross = (Bm.shift(1) * r).sum()`).

## 4. Signal computation

**Cohort formation** (per formation month f, positional, f ≥ 5):
1. 6-month window = rows f−5 … f (inclusive, 6 months).
2. Industries with any NaN in the window are excluded; need
   ≥ `MIN_VALID_INDUSTRIES` (=12) valid industries, else skip.
3. 6-month cumulative return = Π(1+r) − 1 per valid industry.
4. Rank descending (`np.argsort(-cum6)`; deterministic via argsort).
5. Long leg: top-3, each +1/3. Short leg (`mg99_longshort` only): bottom-3,
   each −1/3. Long-only mode: top-3 only (+1/3 each).

**Decision-month weights:** `B[m]` = mean of cohorts with formation dates
fd ∈ [m−5, m] (each cohort earns fd+1 … fd+6, so at decision month-end m the
live book for m+1 is exactly those 6 cohorts). **Ramp-in:** months with
fewer than 6 available cohorts average over the available ones (documented;
no zero-filling through the warmup). Leading all-zero months are dropped
(`Bm.iloc[first:]`).

## 5. Portfolio construction

- Long/short mode is dollar-neutral (1/3 each leg → +1/−1 gross per cohort,
  averaged). Long-only is fully invested (1/3 × 3 = 1.0 per cohort).
- **No skip-month** (the paper's baseline formation has no 1-month skip;
  skip-1 was only a robustness check).
- Top-3/bottom-3 counts are kept as in the paper even though the industry
  count is 48 vs the paper's 20 (labeled substitution, A2).

## 6. Warmup and start of track record

- **Warmup = 6 formation months** (first formation at index 5; first
  decision month at index 5 → first earned returns in month 6+).
- Ramp-in: early months average over the cohorts available so far.

## 7. Panel contract

- **Effectively moot — the strategy self-loads its own panel.** It ignores
  the runner's daily price frame entirely (French 48 monthly panel, own
  source). Does not override `prepare_panel` (nothing to declare: the
  runner's panel is unused).
- `DATA_SOURCES["yahoo"] = ["SPY"]` exists only to satisfy the runner's
  data plumbing; SPY prices are not used in the strategy logic.

## 8. Rebalance schedule and execution timing

- **Monthly.** Each month 1/6 of the book is re-formed (overlapping
  cohorts); effective weight = average of the last 6 monthly cohorts.
- **Next-month execution:** `B[m]` (decision at close m) earns from month
  m+1 (`Bm.shift(1)`), no lookahead. (Oct 2026 fix: previously `B[m]` was
  the hold-during-m portfolio, which the runner's shift then held a month
  stale.)

## 9. Costs

- `COST_BPS = 0.0002` (2 bps) on traded value:
  `traded = Bm.diff().abs().sum(axis=1)` (first row uses `Bm.abs().sum()`);
  `net = gross − COST_BPS × traded`.

## 10. Reference figures (validation, own run, French 48 VW)

- `mg99_longshort` (1927-01 → 2026-08): **5.40% CAGR / 0.37 Sharpe /
  −89.82% MaxDD**, mean spread 0.638%/month.
- On the paper's exact window (1963-07 → 1995-07): **0.691%/month** vs the
  paper's claimed ~0.43%/month (same effect, stronger on the wider
  48-industry panel).
- `mg99_longonly` (non-paper, same window): **15.24% / 0.73 / −81.35%**.

## 11. Known deviations and ambiguity flags

1. Universe: paper used 20 value-weighted 2-digit SIC industries; we use
   the **French 48-industry VW panel** (the 20-SIC series is not publicly
   downloadable; French 48 is the closest standardized long-history
   substitute) — documented substitution, replication status "verified
   replication" only under this substitution.
2. Top-3/bottom-3 kept despite 48 industries (labeled, A2).
3. 2 bps costs (paper-era costs would have been higher) — documented.
4. Note: the drawdown anatomy in the docstring (−89.8% Great Depression
   episode, Apr 2009 −35% momentum crash) is measured on this same
   French-48 run.

## 12. Pseudocode

```
INPUT: monthly French-48 VW returns (decimals), -99.99 -> NaN
for each formation month f (index >= 5):
    window = months f-5..f; valid = industries with no NaN in window
    if valid < 12: continue
    cum6 = prod(1+r) - 1 over window, per valid industry
    rank descending; cohort weights: top-3 -> +1/3 each;
        (longshort) bottom-3 -> -1/3 each
    cohorts[f] = cohort weight series
for each decision month m (index >= 5):
    active = cohorts with fd in [m-5, m]
    B[m] = mean(active)          # ramp-in: mean of available (<6) early on
    drop leading all-zero months
earned return(m+1) = (B[m] * r[m+1]).sum() - 0.0002 * |dB| traded value
```
