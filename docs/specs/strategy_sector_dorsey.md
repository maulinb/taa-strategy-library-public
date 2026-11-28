# Implementation Spec — Dorsey Wright (2016) Industry Momentum Quintiles

**File:** `strategy_sector_dorsey.py` (class `DorseySectorRotation`)
**Source:** Dorsey Wright (Dec 2016), "The Ups and Downs of Sector
Rotation" (white paper).
URL: https://docs.pro.dorseywright.us-east-1.aws.nasdaq.com/X/j/f/Xjfmu27UfLzGUoP5.pdf
**Replication status:** labeled reconstruction — the formation window
was not extracted from the paper (see §14 flag 1).
**Spec scope:** the `DorseySectorRotation` class and its 2 registry
modes (`MODE_REGISTRY` — note: this file names it `MODE_REGISTRY`).
**Frequency note:** this is a **monthly** strategy
(`run_monthly_direct`); there is no daily signal path.

## 1. Modes

| Mode | Selection | Rule |
|---|---|---|
| `dorsey_topq` | top quintile | Long top 10 of 48 industries by momentum, equal-weighted |
| `dorsey_bottomq` | bottom quintile | Long bottom 10 of 48 industries by momentum, equal-weighted |

Per-mode parameters (module constants, shared):

| Parameter | Value | Meaning |
|---|---|---|
| `FORM_MONTHS` | 6 | formation window (months) — **OUR ASSUMPTION** (paper window not extracted) |
| `QUINTILE_N` | 10 | top/bottom 10 of 48 ≈ quintile (48/5 = 9.6, rounded) |
| `MIN_VALID_INDUSTRIES` | 20 | minimum industries with full formation-window data |
| `COST_BPS` | 0.0002 | 2bps on traded value |

## 2. Universe (exact tickers and roles)

- **French 48 industries, value-weighted**, from
  `data/french_48_industry_vw.parquet` — **monthly returns in percent**;
  the −99.99 sentinel is treated as missing (→ NaN), then /100 to
  decimals.
- Registry ticker roles (`_TICKERS`, descriptive — not tradable
  tickers):

| Role | Value |
|---|---|
| `universe` | `"French-48 VW industry panel (data/french_48_industry_vw.parquet)"` |
| `cash` | `"none: fully-invested quintile portfolios (no defensive leg in paper)"` |

- The class sets **`PIT_MANAGED_UNIVERSE = True`** (it loads its own
  panel; the runner supplies only a minimal frame) and
  `required_tickers()` returns `["SPY"]` purely so the runner's
  non-empty-panel gate passes (the frame itself is unused;
  `DATA_SOURCES["yahoo"] = ["SPY"]`).

## 3. Data inputs and point-in-time timing

- **Input is already monthly returns** (not prices): `load_french48_vw`
  reads the parquet, replaces −99.99 with NaN, divides by 100.
- If `prices_daily` is supplied it is used as-is (expected to be the
  same monthly-return frame); otherwise the parquet is self-loaded.
- **Signal calendar:** month index of the French panel (month-ends).

## 4. Signal computation (per month index m)

For m ≥ `FORM_MONTHS`:

1. Formation at `f = m − 1`: window = rows `[f−5, f]` (6 monthly
   returns ending at f).
2. Keep industries with no NaN anywhere in the window; need ≥ 20.
3. `cum = Π(1 + window) − 1` per valid industry.
4. Rank descending (`np.argsort(−cum)`); `dorsey_topq` takes the first
   10, `dorsey_bottomq` the last 10.
5. `Bm[f, sel] = 1/10` — decision weights recorded at the close of
   formation month f.

Rows before the first signal are trimmed.

## 5. Portfolio construction

`Bm[f]` = weights decided at close of formation month f, **earning
month m = f+1** (next-month execution; the Oct 2026 Convention-A fix
moved the recording from the earning month to the formation month so
the runner's shift applies exactly once). Fully invested,
equal-weighted, long-only; Σw = 1.

## 6. Tie-breaking and edge cases

| Decision | Rule |
|---|---|
| Cumulative-return ties | `np.argsort(−cum)` — quicksort, no deterministic tie-break documented |
| < 20 valid industries in window | Month skipped |
| −99.99 sentinel | Treated as missing (industry unrankable that window) |

## 7. Costs

2bps on traded value:
`traded = Bm.diff().abs().sum(axis=1)` (first row = full initial
trade); `net = gross − COST_BPS·traded`.

## 8. Warmup, validity, and start of track record

- Binding: 6 formation months → first live formation 1927-01+ in the
  reference data; the docstring's window starts **1927-01**.
- **Panel contract:** no `prepare_panel` override.
  `PIT_MANAGED_UNIVERSE = True` — the strategy **self-loads**
  `data/french_48_industry_vw.parquet` and works in monthly frequency;
  the runner's daily panel contract is effectively moot.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; 1-month holding — the full
  quintile is re-formed every month.
- **Signal → execution:** `Bm[f]` decided at close of month f, earns
  month f+1. The file's own `run_monthly_direct` computes net returns
  with `Bm.shift(1)` internally — consistent with the runner/
  AlgoResult Convention A (decision weights in `res.B`; the consumer
  shifts exactly once).

## 10. Worked example

Month m = 2008-10-31 → formation f = 2008-09-30, window 2008-04..2008-09.
Cumulative 6m returns: top industries e.g. Food +4%, Utilities +1%,
…, bottom: Banks −38%, Insurance −35%, … `dorsey_topq`: 10% each in
the 10 highest-cum industries, recorded at 2008-09-30, earning October
2008. `dorsey_bottomq`: 10% each in the 10 lowest.

## 11. Reference results (for validation, not for fitting)

Docstring validation (monthly; 2bps; window 1927-01 → 2026-08):

| Mode | CAGR | Sharpe | MaxDD | Claimed |
|---|---|---|---|---|
| `dorsey_topq` | **13.96%** | **0.75** | **−82.34%** | 14.1% ann. — remarkably close on the headline |
| `dorsey_bottomq` | **7.33%** | **0.40** | **−87.27%** | 7.7% |

(Paper headline: top quintile 14.1% annualized vs bottom 7.7% vs
market 9.5%; top-quintile vol 26.2% vs market 20.2%.)

## 12. Known deviations from the source

1. **Formation window = 6 months is OUR ASSUMPTION** — the paper's
   exact window was not extracted (flagged in ASSUMPTIONS).
2. 2bps transaction costs (not in the paper).
3. Monthly rebalance with 1-month holding (assumed cadence).

## 13. Pseudocode

```
INPUT: monthly returns R (48 French industries, decimals; -99.99 -> NaN)
for each month index m >= 6:
    f = m - 1
    window = R[f-5 .. f]                       # 6 monthly returns
    valid = industries with no NaN in window; need >= 20
    cum = prod(1 + window) - 1  per valid industry
    order = argsort(-cum)
    sel = first 10 (topq) or last 10 (bottomq)
    Bm[f, sel] = 1/10                          # earns month m = f+1
trim leading all-zero rows
# consumer shifts Bm once (next-month execution); costs 2bps on traded value
```

## 14. Notes / honest ambiguity flags

1. **Formation window assumed:** the single most important parameter
   (6 months) is not from the paper — it was not extracted from the
   white paper. A different window (e.g. 12 months) is a different
   strategy; the 13.96% figure is conditional on this assumption.
2. This is a **monthly-frequency** strategy on a monthly-return panel
   — a builder must not implement a daily price path.
3. The −99.99 sentinel handling and the 20-industry minimum are code
   choices documented in the file, not paper facts.
