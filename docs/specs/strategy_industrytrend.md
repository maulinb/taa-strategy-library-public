# Implementation Spec — Century Industry Trend-Following (Zarattini & Antonacci)

**File:** `strategy_industrytrend.py` (class `IndustryTrend`)
**Source:** Carlo Zarattini & Gary Antonacci, "A Century of Profitable Industry
Trends" (2025 Charles H. Dow Award winner; first version June 2024, this
version Oct 2025). PDF: `docs/literature/industry_trends_century_zarattini_antonacci_2025.pdf`.
**Replication status:** verified (rule replication of the paper's Timing Industry
portfolio, Sections 3-4).
**Spec scope:** both registry modes.

## 1. Modes

| Mode | kind | Description |
|---|---|---|
| `industrytrend_timing` | `timing` | Headline: Donchian/Keltner trend-following on 48 industries (paper's Timing portfolio) |
| `industrytrend_equalweight` | `equalweight` | Equal-weight 48-industry buy-and-hold (paper's Section 4.3 decomposition benchmark) |

Ticker roles per mode (from `INDUSTRYTREND_MODE_REGISTRY`, documented exactly):
- `industrytrend_timing`: `{"industries": "french_48_industry_vw_daily", "rf": "french_rf_daily"}`
- `industrytrend_equalweight`: `{"industries": "french_48_industry_vw_daily"}` (no RF use)

> **Sibling implementation:** `strategy_industry_trends.py` (class
> `IndustryTrends`, modes `indtrend_vw`/`indtrend_ew`) implements the same
> paper as an Oct-2026 verified replication. Key differences: that file uses a
> 20-day σ window (vs 14-day here), trims the track record at the first live
> position (vs a hard 60-day trim here), and credits
> "Gary Antonacci with Concretum Group" while this file credits
> "Carlo Zarattini & Gary Antonacci" — same paper, attribution wording
> differs (flag for the paper-map maintainer).

## 2. Universe

48 Kenneth French industry portfolios, daily value-weighted returns, in percent
units. Data file: `data/french_48_industry_vw_daily.parquet` (auto-built via
`data/pull_french_industry_daily.py` if missing). Price index constructed as
`cumprod(1 + r/100)`. Missing values (-99.99, -999, -99.9) → NaN; industries
with NaN cannot trigger entry (no look-ahead).

Cash: 1-month T-bill from French daily risk-free file
`data/french_rf_daily.parquet` (daily percent → decimal). Borrowing cost = RF
when leveraged above 100%.

## 3. Signal computation (timing mode)

Per industry, per day t:

**Entry:**
- `DonchianUp(20)` = max(close, 20 days)
- `KeltnerUp(20,2)` = EMA(close,20) + 1.4 × 2 × mean(|dClose|, 20)
  - 1.4 = paper's ATR proxy (ATR ≈ 1.4 × mean absolute daily change, measured
    on 20 years of OHLC; lets the paper use close-only data)
- `UpperBand` = min(DonchianUp(20), KeltnerUp(20,2))
- Enter long when `close_t >= UpperBand_{t-1}`. Long-only.

**Exit:**
- `DonchianDown(40)` = min(close, 40 days)
- `KeltnerDown(40,2)` = EMA(close,40) − 1.4 × 2 × mean(|dClose|, 40)
- `LowerBand` = max(DonchianDown(40), KeltnerDown(40,2))
- `TrailingStop_{t+1}` = max(TrailingStop_t, LowerBand_t) — never loosens
- Exit when `close_t < TrailingStop_t`

The asymmetric bands (20-day upper for quick entry vs 40-day lower for slow
exit) create a structural long bias. The Donchian/Keltner min/max combo creates
a "noise region" reducing churn.

## 4. Portfolio construction

Daily rebalanced. Per industry j:
- `sigma_j` = 14-day std of daily returns (min_periods=10)
- `w_j` = (1.5% / 48) / sigma_j — each position targets 1.5%/48 vol
- If sum(w) > 200%: rescale all to 200% (max leverage)
- Position = 0 if not in position (no entry signal or stopped out) or sigma invalid

Cash weight = 1 − gross leverage. Cash earns RF; leverage above 100% pays RF
on the borrowed portion. T+1 execution: weights set at close t apply to
returns t→t+1.

No transaction costs (matches paper's main 1926-2024 backtest; the paper
addresses costs separately in its ETF section).

## 5. Rebalance and execution timing

Daily. Signals computed on close t; positions for t+1. First 60 days trimmed
as band warmup (no zero-filling through warmup).

## 6. Per-mode parameters

| Parameter | `industrytrend_timing` | `industrytrend_equalweight` |
|---|---|---|
| kind | timing | equalweight |
| Entry band | Donchian(20)/Keltner(20,2) | n/a (always held) |
| Exit | 40-day trailing stop | n/a |
| Sizing | Vol-target 1.5%/48 | Equal weight 1/N_valid |
| Max leverage | 200% | 100% |

## 7. Panel contract and warmup

SELF_LOADING. The class sets `SELF_LOADING = True`, so the runner's
`prepare_panel` returns the panel **untrimmed** (the honored exception in
`Algo.prepare_panel`). In practice the strategy ignores the runner's price
panel entirely: `run()` calls `_load_data()` (parquet via `ensure_cache`, so
TAA_DATA_DIR/offline sync is honored). Declared in DATA_SOURCES (parquet).
No `prepare_panel` override needed (no runner panel used).

Warmup: bands need 40 days, σ needs 14 (min_periods=10), and the reported
track record is hard-trimmed at `port_ret.index[60]` — no zero-filling through
warmup. `min_history_days=252` is passed to `Algo.__init__`.

## 7a. Comparison-edge summary (normative)

| Decision | Rule (as coded) |
|---|---|
| Entry comparison | `close_t >= UpperBand_{t-1}` (≥) |
| Exit comparison | `close_t < TrailingStop_t` (<) |
| Stop update | `max(prev_stop, LowerBand_t)` — never moves down; NaN bands ignored |
| σ validity | `rolling(14, min_periods=10)`; invalid → weight 0 |
| Late-start industries | NaN → cannot enter; explicitly NOT backfilled (PIT-safe) |

## 8. Reference results

`industrytrend_timing`: 18.09% CAGR / 12.31% vol / Sharpe 1.36 / MaxDD −30.28%
(1926-09-14 → 2026-08-31). Paper Table 1 (1926-2024, no costs): 18.2% IRR,
12.6% vol, Sharpe 1.39, MaxDD 33%, alpha 10.9%, beta 0.5.

## 9. Deviations from paper

(a) Value-weighted French file (paper: market-cap weighted, rebalanced
annually — same thing). (b) Missing values → NaN; NaN industries cannot enter.
(c) RF: French daily RF percent → decimal daily rate directly. (d) No costs
(matches paper's main backtest).

## 10. Maintenance note

Modifying bands, lookbacks, sizing, leverage cap, or universe requires updating
this spec and the 7-section docstring, then re-running validation against
paper Table 1.

## 11. Pseudocode

```
INPUT: French 48 daily returns (percent) -> px = cumprod(1 + r/100); daily RF
upper = min(rolling_max(px,20), EMA20 + 2.8*mean(|dpx|,20))
lower = max(rolling_min(px,40), EMA40 - 2.8*mean(|dpx|,40))
for each day i (from 1):
    entry:  close_i >= upper_{i-1} and not in position
    held:   stop = max(stop, lower_i)      # never loosens
    exit:   in position and close_i < stop
    w_j = (0.015/48)/σ_14d if in position and σ finite else 0
    if Σw > 2.0: w *= 2.0/Σw
    w_exec = w shifted +1 day             # T+1 execution
    port = Σ(w_exec·rets) + max(0,1-Σ|w_exec|)·RF - max(0,Σ|w_exec|-1)·RF
trim first 60 days; equity = cumprod(1+port)
# store B = w (decision-day weights, Convention A); internal equity uses w_exec
```
