# Implementation Spec — Greenwood & Hanson Credit Rotation (gh_credit)

**File:** `strategy_gh_credit.py` (class `GHCredit`)
**Source:** Greenwood & Hanson (2013), "Issuer Quality and Corporate Bond
Returns," Review of Financial Studies (NBER WP 17197) — the paper is a
**forecasting** result (univariate R² up to 30% at 3-year horizon for excess
corporate bond returns), NOT a packaged backtest. There is NO published
strategy CAGR/Sharpe/MaxDD to replicate.
**Replication status:** **labeled reconstruction / our adaptation** — the
strategy wrapper, signal proxy, thresholds, and three-zone map are our
design (flagged A1–A5 in the file).
**Spec scope:** the single mode `gh_credit` in `GH_MODE_REGISTRY` (with
top-level `MODE_REGISTRY = {k: GHCredit for k in GH_MODE_REGISTRY}` mapping
mode names to the class).
⚠️ UNUSUAL ENGINE: the class overrides **`weights(X)`**, not `run()` — the
base `Algo.run()` path converts prices and calls `weights()` directly.

## 1. Modes

| Mode | Signal | Allocation |
|---|---|---|
| `gh_credit` | BAML HY OAS (spliced) vs trailing-24m median | three-zone credit/Treasury rotation (§4) |

## 2. Universe (exact tickers and roles)

Per-mode `"tickers"` dict: `{"hy": "HYG", "ig": "LQD", "treasury": "IEF"}`.

Roles: `hy` = HYG (high-yield credit leg), `ig` = LQD (investment-grade
credit leg), `treasury` = IEF (defensive Treasury leg).

⚠️ The download universe `ALL_COLS = ["HYG", "LQD", "IEF", "BIL", "SPY",
"TLT", "SHY"]` is wider than the traded universe — BIL/SPY/TLT/SHY are
carried in the panel but the strategy logic only ever assigns weight to the
three role tickers. (The file's `main()` additionally loads BIL for its own
bookkeeping.)

DATA_SOURCES declares yahoo: BIL, HYG, IEF, LQD, SHY, SPY, TLT; fred: BAA,
BAMLH0A0HYM2, DGS10; csv: fred_cache.csv, fred_daily_cache.csv.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes; `weights(X)` receives the base-class-converted
  price frame and selects `ALL_COLS ∩ X.columns`.
- **Signal calendar:** month-end (`trading_calendar.month_end(..., "last")`).
- **Credit-spread signal** (`_load_hy_spread`, causal and spliced, A5):
  - Primary: BAML HY OAS (`BAMLH0A0HYM2`, daily) from
    `data/fred_daily_cache.csv` — FRED restricts full history on this
    series, so it covers only recent history (~2023+).
  - Proxy for longer history: Moody's BAA yield minus 10Y Treasury
    (`BAA − DGS10`, monthly `data/fred_cache.csv`, 1962+), ffill'd to daily.
  - Splice: HY OAS (reindexed to the price index, ffill'd) preferred;
    the BAA−10Y proxy fills earlier history via `combine_first`. Both are
    in percentage points; the vs-24m-median regime is self-normalizing.
  - ⚠️ LIVE-FETCH FALLBACK: if the cached OAS is thin/stale, the code
    attempts a `pandas_datareader` FRED pull (`need_full` check) and
    rewrites the cache — with printed warnings on failure. A builder
    re-running this offline must have the caches populated.
- **Month-end spread (causal):** `spread_m = month_end(spread.dropna,
  "last")` reindexed to the price month-ends and ffill'd — the last
  available daily value at each month-end (1-day publication lag tolerated,
  A3).
- **Regime baseline:** trailing-24m median of the month-end spread:
  `med24 = spread_m.rolling(24, min_periods=12).median()` (expanding before
  24m is available, A4).

## 4. Signal computation (per month-end)

`BUFFER_BPS = 100` → `buf = 1.0` percentage point (OAS is in %). For each
month-end with valid spread and median:

- `sp > med24 + 1.0` → **stress**: 100% IEF (Treasuries).
- `sp < med24` → **healthy issuance**: 60% HYG / 40% LQD.
- otherwise (**neutral zone**) → 30% HYG / 20% LQD / 50% IEF.

NaN spread or NaN median → month skipped (zero weights).
**Validity guard:** no weights before 12 valid spread observations
(`cumsum >= 12`) and before the spread's first valid index.

All thresholds (+100bps buffer) and the three-zone map are OUR choice, not
the paper's (A2). Note the timing inversion vs the paper (A1): the paper
finds high junk-share issuance PREDICTS poor subsequent returns; we use
spread LEVELS vs history as the regime gauge.

## 5. Portfolio construction

Monthly target weights (sum to 1.0 by construction: 1.0 / 0.6+0.4 /
0.3+0.2+0.5). Forward-filled onto the daily index; held all month. No
leverage, no shorting.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Stress trigger | strict `sp > med24 + 1.0` |
| Healthy trigger | strict `sp < med24` |
| Boundary values | `sp == med24 + 1.0` or `sp == med24` → neutral zone (both strict comparisons fail) |
| Missing signal/median | month skipped (zero weights) |
| Warmup | zero weights before 12 valid spread observations |

## 7. Gates/filters

The spread-vs-median regime IS the gate; there is no separate equity,
Sahm, or trend filter in this file.

## 8. Warmup, validity, and start of track record

- **Panel contract (Oct 18, 2026):** GHCredit does **not** override
  `Algo.prepare_panel` — the runner's default trim applies
  (`dropna(how="any")`). The class overrides `weights(X)`; the base
  `Algo.run()` calls `weights(X)` on the converted panel. The strategy's
  own guards (12 valid spread observations; zero weights before) determine
  the live start, not the panel trim.
- No `min_history_*` is declared on the class; the 12-observation spread
  guard and the 24m (min 12) median window set the effective warmup.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The monthly target applies to the next
  month ("applied next month (no lookahead)" per the file docstring).
- **Execution:** `weights()` returns decision-date monthly weights
  forward-filled on the daily index; the runner's standard evaluation
  applies the execution lag. No intra-month trading.

## 10. Worked example (month-end t)

Month-end HY OAS = 5.2%, trailing-24m median = 4.0%.
`5.2 > 4.0 + 1.0` → stress → 100% IEF.
If OAS = 3.5% < 4.0% → 60% HYG / 40% LQD.
If OAS = 4.5% (in the [4.0, 5.0] band) → 30% HYG / 20% LQD / 50% IEF.

## 11. Reference results (for validation, not for fitting)

⚠️ Thin on file. The SOURCE block cites "Correct 2008/2020 behavior per Oct
10 notes; 4.00%/0.72" (CAGR/Sharpe — **window unstated [needs review]**).
No published paper figures exist to validate against (the paper is a
forecasting result, not a backtest).

## 12. Known deviations from the paper

1. **Adaptation, not replication:** the paper forecasts excess corporate
   bond returns from issuer quality; our strategy wraps a spread-level
   regime gauge in a three-zone ETF rotation. All thresholds are our design
   (A2).
2. **Signal proxy inversion (A1):** HY OAS level-vs-median proxies the
   paper's junk-share-of-issuance signal; the timing logic is slightly
   inverted relative to the paper's predictive framing.
3. **Spliced signal (A5):** BAML HY OAS (~2023+) spliced with Moody's
   BAA−10Y (1962+) — two different series, self-normalized by the
   median-relative regime.

## 13. Pseudocode

```
INPUT: daily price frame X (ALL_COLS tickers); FRED caches
spread = spliced HY OAS signal, causal daily (HY OAS preferred, BAA-10Y proxy fills)  # §3
spread_m = last daily spread value at each month-end, ffill'd to price month-ends
med24 = spread_m.rolling(24, min_periods=12).median()
for each month-end t:
    sp, md = spread_m[t], med24[t]
    if either NaN:  continue
    if sp > md + 1.0:       w = {IEF: 1.0}
    elif sp < md:           w = {HYG: 0.6, LQD: 0.4}
    else:                   w = {HYG: 0.3, LQD: 0.2, IEF: 0.5}
zero all weights before the 12th valid spread observation
B = monthly weights ffwd onto the daily index (decision-date; runner applies lag)
```
