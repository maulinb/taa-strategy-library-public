# Implementation Spec — Sector Time-Series Predictability (Park & Newaz 2023)

**File:** `strategy_sectorts.py` (class `SectorTSPredictability`)
**Source:** Jin Suk Park & Mohammad Khaleq Newaz, "Time-Series Predictability
for Sector Investing", Financial Analysts Journal 79(3), 136-154 (2023).
DOI: 10.1080/0015198X.2023.2208028.
Open PDF: https://pure.coventry.ac.uk/ws/files/65345131/Time_Series_Predictability_for_Sector_Investing.pdf
**Replication status:** LABELED RECONSTRUCTION — the paper identifies
INDICATORS of sector-level time-series predictability (volatility, downtrends,
trading volume, dividend yield, ...) and shows selection on the indicators
"can generate economic benefits", but publishes no single turnkey rotation
rule with headline backtest figures. The rotation rule below is our
construction on their indicators.
**Spec scope:** the single registry mode `sectorts`.

## 1. Modes

| Mode | Rule | Parameters |
|---|---|---|
| `sectorts` | Rank 9 sector SPDRs by trailing 12m realized vol (predictability screen); take top-5; hold those with positive trailing 12m own time-series momentum, equal-weighted; rest in BIL | top_n=5, vol_months=12, mom_months=12 |

Parameters are registry-configurable (`top_n`, `vol_months`, `mom_months`)
with the constructor defaults above (A2 — our choices; the paper does not
specify a rotation parameterization).

## 2. Universe (exact tickers and roles)

| Role | Tickers |
|---|---|
| `sectors` | `XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY` — the 9 Select Sector SPDRs with full history (XLC excluded: inception 2018, per A4) |
| `cash` | `BIL` (residual weight) |

`investable = sorted(sectors ∪ {cash})` (10 columns). `required_tickers()`
returns all 10. DATA_SOURCES declares yahoo: the 9 sectors + BIL.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner's price panel
  (Yahoo tickers; strategy does NOT self-load).
- **Month-ends:** `prices_m` = last row with any data in each calendar month
  (`groupby(to_period("M")).tail(1)` on rows with `notna().any(axis=1)`);
  no forward-fill across month-ends for signal inputs.
- **Predictability score:** trailing 12-month realized volatility =
  `rets_d.rolling(21 × vol_months).std() × sqrt(252)` (252 trading days for
  vol_months=12), sampled at month-ends, reindexed to the month-end index.
- **Own TS momentum:** `prices_m[sectors].pct_change(mom_months)` (12-month
  total return on month-end closes).

## 4. Signal computation (per month-end date T)

For each month-end T in the month-end index:
1. `vrow` = vol row at T (drop NaN); `mrow` = momentum row at T (drop NaN);
   `common` = sectors with both available. If none, the row stays all-zero
   except cash (see below).
2. `top` = the `top_n`=5 sectors of `common` with the **highest** trailing
   realized vol (`sort_values(ascending=False).head(5)`). Vol-ranking ties:
   pandas `sort_values` default (quicksort, not stable) — unspecified.
3. `pos` = `[s for s in top if mrow[s] > 0.0]` — STRICTLY positive own
   12m momentum. Sectors in the top-5 with momentum ≤ 0 are NOT held.
4. If `pos` non-empty: each gets `1.0 / len(pos)`; `n_held` diagnostic
   records `len(pos)`.
5. `row[cash] = 1.0 − row[sectors].sum()` — the residual ALWAYS parks in
   BIL, including when `pos` is empty (then 100% BIL) or when no sector
   has data (row all-zero except cash = 1.0).
6. Hard invariant: every monthly row must sum to 1.0 within 1e-10, else
   `RuntimeError`.

No market-wide gate (A3 — unlike Faber sector RS): a sector can be held
while the broad market is weak, as long as its own trend is up. Long-only;
no shorting.

## 5. Portfolio construction

`run_daily_direct(prices_daily)`:
- Computes monthly weights B; computes `start_date` via
  `compute_valid_start_date` (first month where ALL sectors have valid vol
  AND valid momentum); truncates the price panel to `start_date:`.
- `B_d` = monthly weights ffilled onto the daily index
  (`reindex(combined).ffill().reindex(px.index)`), columns reordered to
  `investable`, NaN→0.
- Daily weight-sum check on active rows (sum > 1e-12): must equal 1.0 within
  1e-10, else `RuntimeError`.
- Returns `AlgoResult(X_d, B_d)`; `X_d` = daily gross returns of the 10
  investable columns. **No explicit turnover cost is charged** (unlike most
  library strategies — follow the code; costs would have to be added by the
  runner if applied).
- `run(S)` first calls `self.strip_until_all_tickers_valid(S)` (drops rows
  before the first date ALL 10 tickers are valid), then `run_daily_direct`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| Vol ranking ties | pandas `sort_values` default — unspecified for exact ties |
| Momentum gate | Strict `> 0.0`; exactly 0.0 does NOT qualify |
| Empty `pos` | 100% BIL that month (not zero weights) |
| Row-sum invariant | 1.0 ± 1e-10, hard error |

## 7. Warmup, validity, and start of track record

- Constructor: `min_history_months = max(vol_months, mom_months) + 1 = 13`.
- Effective start: `compute_valid_start_date` = first month-end where vol
  (252 daily obs) and mom (13 month-end closes) are valid for ALL 9 sectors.
  XLE/XLB/XLU (1998-12 inception) bound the start: first live month ≈ 2000-01.
- Before that date, rows are excluded from the daily record (panel starts at
  `start_date`); monthly weight rows before it still exist in B but are not
  used.

## 8. Rebalance schedule and execution timing

- **Monthly rebalance:** the month-end-T signal is ffilled forward; the
  runner applies its `B.shift(1)` before daily returns (B_d[t] = weights
  DECIDED at close t — Convention A; the file docstring notes standalone
  `AlgoResult` equity reads are not timing-safe without the shift).
- No intra-month trading; no turnover cost charged in-code.

## 9. Panel contract

- The strategy does NOT override `Algo.prepare_panel`; it consumes the
  runner's price panel (Yahoo tickers per DATA_SOURCES).
- `run(S)` applies `strip_until_all_tickers_valid` itself, so the runner's
  default trim-to-common-valid-period is consistent with (and redundant to)
  the strategy's own trimming. No panel-contract subtlety.

## 10. Reference results (for validation, not for fitting)

**No strategy-level figures exist to validate against** (labeled
reconstruction — the paper publishes indicator evidence, not a turnkey rule).
The docstring records no own-numbers: **not recorded in docstring —
re-run before quoting.**

## 11. Known deviations and ambiguity flags

1. **Our construction:** top-5, 12m vol window, 12m momentum window are OUR
   choices (A2); the paper gives no rotation parameterization.
2. **Single indicator:** only trailing realized volatility is implemented.
   The paper's volume / dividend-yield / downtrend-dummy / term-spread
   indicators are documented but NOT used (A1): no published
   portfolio-construction weights for them, and sector-ETF volume/yield
   histories are inconsistent.
3. **No market-wide gate** (A3) — a deliberate divergence from e.g.
   Faber sector RS.
4. **No turnover cost** is charged in-code; any cost assumption must be
   applied externally (the runner's), unlike sectordef/sgtrend where costs
   are in-code.
5. Closest cousins in-repo: `strategy_fabersectorrs.py` (pure momentum +
   market gate), `strategy_sectordef.py` (valuation), `strategy_conover.py`
   (macro regime), `strategy_bfsector.py` (momentum-scored), 
   `strategy_sector_compass.py` (inflation regime). This file is the only
   one screening on a predictability proxy.

## 12. Pseudocode

```
INPUT: daily adjusted closes for 9 sectors + BIL
prices_m = month-end closes (last trading day per calendar month)
vol_m(T)  = std of trailing 252 daily returns * sqrt(252), sampled at month-ends
mom12(T)  = prices_m(T)/prices_m(T-12) - 1, per sector
for each month-end T:
    top5 = 5 sectors with largest vol_m(T) among those with vol+momentum available
    pos  = [s in top5 if mom12(T)[s] > 0]
    B(T)[s] = 1/|pos| for s in pos; B(T)[BIL] = 1 - sum
    (if pos empty: B(T)[BIL] = 1.0)
start = first T with vol_m and mom12 valid for ALL 9 sectors
daily: ffill B onto trading days >= start; runner applies B.shift(1)
```
