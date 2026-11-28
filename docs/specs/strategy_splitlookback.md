# Implementation Spec — Split-Lookback Momentum Pair (BestFolio)

**File:** `strategy_splitlookback.py` (class `SplitLookbackMomentumPair`)
**Source:** BestFolio Research (2026), "Split-Lookback Momentum Pair"
(BestFolio card); blog: https://bestfolio.app/blog/five-momentum-strategies-1928.
**Replication status:** labeled reconstruction (the card names the menu only as
"three equity funds, gold, long Treasuries and TIPS" — the equity trio is
assumed).
**Spec scope:** the single mode `splitlookback_standard`.

## 1. Modes

| Mode | Parameters |
|---|---|
| `splitlookback_standard` | `slow_months = 12`; `fast_months = [1, 3, 6]`; 50/50 split; cash fallback BIL |

All other fields are shared constants (see §2). No parameter variations exist
in the registry.

## 2. Universe (exact tickers and roles)

The `_TICKERS` dict (module-level, referenced by every registry entry):

| Role (per-algorithm) | Ticker |
|---|---|
| `us_equity` | SPY (assumed — card says only "three equity funds"; matches BestFolio house style) |
| `dev_equity` | EFA (assumed, same basis) |
| `em_equity` | EEM (assumed, same basis) |
| `gold` | GLD |
| `long_treasuries` | TLT |
| `tips` | TIP |
| `cash` | BIL (fallback when a half's winner has negative momentum) |

The selection menu = [SPY, EFA, EEM, GLD, TLT, TIP] in that fixed order.
Investable = menu ∪ {BIL}. All 7 must be present in the panel or
`compute_valid_start_date` raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`).
  `DATA_SOURCES["yahoo"] = ["BIL", "EEM", "EFA", "GLD", "SPY", "TIP", "TLT"]`;
  no FRED/parquet/CSV.
- **Signal calendar:** month-end closes via `groupby(to_period("M")).tail(1)` —
  actual last trading day of each calendar month.
- **Momentum definitions (computed on month-end closes):**
  - Slow clock: 12-month total return — `pct_change(12)` per menu asset.
  - Fast clock: mean of 1/3/6-month total returns —
    `(pct_change(1) + pct_change(3) + pct_change(6)) / 3` per menu asset
    (assumed; the card only says "a blend of 1, 3 and 6-month momentum").
- **Execution:** Convention A — monthly weights at month-end t are the
  decision at t; the runner's `B.shift(1)` puts them into effect the next
  trading day. Between signals the targets are held constant (ffill, no
  intra-month trading).

## 4. Signal computation (per month-end T)

For each of the two clocks (slow, fast):
1. Compute that clock's momentum for all 6 menu assets. If ANY menu asset's
   value is NaN for that clock on date T (`len(srow) < 6` or `len(frow) < 6`),
   emit zero weights for T (warmup / insufficient data).
2. `winner = idxmax()` — the menu asset with the highest momentum score.
   Tie-breaking: `idxmax()` returns the FIRST occurrence in the menu column
   order (SPY, EFA, EEM, GLD, TLT, TIP); the code relies on pandas `idxmax`
   tie behavior, not an explicit tie-break rule. (Flagged: see §8.)
3. Cash fallback: if the winner's momentum is `> 0`, the half takes the
   winner; otherwise it takes BIL. The comparison is STRICT (`> 0`): a
   winner with exactly 0.0 momentum falls back to BIL.

**Weighting:** each half is 50%. If both halves pick the same asset it gets
1.0 (concentrated); if they differ each gets 0.5. Cash can receive 0.5 or
1.0 when a half falls back. Weight-sum invariant (1e-10) is checked on the
daily frame (monthly weights sum to 1.0 by 0.5+0.5 construction).

## 5. Warmup and panel contract

- `min_history_months = 14` (class-level; slow clock needs 13, code keeps 14).
- `compute_valid_start_date`: needs `max(12, 6) + 1 = 13` valid month-ends for
  EACH of the 6 menu assets (BIL excluded from the check), returning the max
  of their 13th valid dates. The 12-month slow momentum needs 13 month-end
  closes (base + 12 changes).
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`; it
  uses the runner's default panel (pre-trimmed to the common valid period via
  `strip_until_all_tickers_valid`, called in `run()`). The longest lookback
  (12m) is satisfiable inside the trimmed panel by construction — the runner's
  trim starts at the 13th valid month-end, and the code's own start-date check
  requires exactly the same 13. Pre-trim is benign here.

## 6. Reference results (for validation, not for fitting)

From the docstring, measured on real-ETF data only (no proxies), with the
runner's next-trading-day execution convention:

- Ours: **7.57% CAGR / 0.46 Sharpe / −28.09% MaxDD** (2005-12 → 2026-10-09)
- BestFolio (1986 → 2026-09-30, with pre-ETF proxy chain): 12.0% / 0.87 / −28.8%

MaxDD matches closely; CAGR/Sharpe trail because the measured window excludes
the 1986–2007 proxy-era bull run and starts just before the GFC, and the
equity trio is assumed.

## 7. Known deviations / assumptions

1. Equity trio (SPY/EFA/EEM) is assumed — the card says only "three equity
   funds" (BestFolio house style, cf. Pragmatic AA stand-ins).
2. Fast signal = simple mean of 1/3/6-month returns — assumed; the card says
   only "a blend".
3. Negative-momentum fallback is absolute (`momentum ≤ 0` → BIL), not vs cash.
4. **FLAG — tie-breaking ambiguity:** the docstring does not document
   winner-selection ties; the code uses pandas `idxmax()`, which returns the
   first column in menu order (SPY, EFA, EEM, GLD, TLT, TIP). Follow the code:
   earlier-in-menu-order wins ties. This is deterministic but undocumented in
   the strategy's own prose — note it for the builder.
5. DRAWDOWN ANATOMY in the docstring: Mar 2020 half-book whipsaw and the 2022
   correlated crash (labeled observed/inferred per episode).

## 8. Pseudocode

```
INPUT: daily adjusted closes for [SPY, EFA, EEM, GLD, TLT, TIP, BIL]
M = last trading day of each calendar month
slow[a](T) = close[a](T)/close[a](T-12m) - 1
fast[a](T) = mean(close[a](T)/close[a](T-k) - 1 for k in {1,3,6})
for each month-end T:
    if any menu asset's slow or fast momentum is NaN: emit zeros; continue
    picks = []
    for clock in (slow, fast):
        w = argmax over menu (ties -> first in menu order)
        picks.append(w if clock[w] > 0 else BIL)
    B[ picks[0] ] += 0.5; B[ picks[1] ] += 0.5
    emit B for T              # sums to 1.0
# daily: forward-fill; month-end T weights held from T+1 (runner shift)
```
