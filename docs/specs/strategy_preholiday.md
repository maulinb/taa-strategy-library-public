# Implementation Spec — Pre-Holiday Effect (Ariel 1990)

**File:** `strategy_preholiday.py` (class `PreHoliday`)
**Source:** Ariel, R. A. (1990), "High Stock Returns before Holidays:
Existence and Evidence on Possible Causes", *Journal of Finance* 45(5),
1611–1626. DOI: https://doi.org/10.1111/j.1540-6261.1990.tb03731.x
**Replication status:** RULE REPLICATION on a different sample. Ariel's
rule is the trading day before a market holiday; he tests NYSE value-
and equal-weighted indices 1963–1982, we test SPY 1993–2026. The
comparison is directional (are pre-holiday means a multiple of normal
days, as Ariel found?).
**Spec scope:** both modes in `PREHOLIDAY_MODE_REGISTRY`.

## 1. Modes

| Mode | Outside pre-holidays (`cash_mode`) | Rule |
|---|---|---|
| `prehol_spy` | `rf` — French daily RF | Hold SPY on pre-holiday trading days; cash (RF) otherwise |
| `prehol_spy_zero` | `zero` — uninvested (0) | Hold SPY on pre-holiday trading days; 0% otherwise (isolates the window's return contribution) |

Both modes share identical event-day machinery; only the cash leg differs.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles:

| Mode | `risky` | `cash` |
|---|---|---|
| `prehol_spy` | `SPY` | `RF` (French daily risk-free rate) |
| `prehol_spy_zero` | `SPY` | `None` (no cash leg; uninvested weight = 0) |

`RF` is a synthetic cash leg from `data/french_rf_daily.parquet` via
`taa_common.loaders.spy_with_rf` — same construction as
`strategy_prefomc.py`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily SPY closes from `data/taa_prices.csv`, via `ensure_cache`.
  `run_daily_direct` uses `prices_daily[["SPY"]].dropna()`.
- **Holiday calendar:** scheduled NYSE holidays from
  `data/nyse_scheduled_holidays.csv` (364 dates 1990–2030). **Special
  one-off closures (9/11/2001, Hurricane Sandy 2012, national days of
  mourning) are excluded** — the anomaly is about scheduled holidays, and
  surprise closures have no pre-holiday trading day by construction.
- **Pre-holiday definition:** the last trading day strictly before each
  holiday (`prev = dates[dates < h]; prehol.loc[prev[-1]] = True`, per
  holiday h). The calendar is known years in advance — **no lookahead**;
  the position for pre-holiday day T is set at close T−1.
- **No lookahead on prices:** only closes ≤ the decision date are used.

## 4. Signal computation

1. Build the boolean mask `hold` on the SPY trading-day index: `True` on
   each pre-holiday day (§3).
2. **Convention A encoding:** `dec = hold.shift(-1, fill_value=False)` —
   the decision to hold during pre-holiday day T is recorded at close T−1
   (same encoding as `strategy_prefomc.py`; marking the holding days
   directly would make the runner hold T+1 and miss the window).
3. `B[risky] = dec.astype(float)`; for `cash_mode == "rf"`,
   `B[cash] = 1 − dec`. For `cash_mode == "zero"` the cash column is
   omitted entirely — B has only the SPY column (uninvested weight 0).
   `B = B.astype(float)` (bool weights poison `AlgoResult`'s row sums).
4. `X_d`: SPY gross returns; RF leg (rf mode only) = 1 + French daily RF,
   preferring the runner panel's `RF` column when present, else the
   disk-loaded series reindexed to the SPY index (missing → 0.0).

## 5. Portfolio construction

Binary: 100% SPY on encoded pre-holiday days (~9/year), 100% RF cash
(`prehol_spy`) or 0% (`prehol_spy_zero`) otherwise. Event-driven; no
periodic rebalance. `res.event_frac` records the fraction of trading days
invested (~3.6%).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Holiday with no prior trading day in sample | Skipped (`if len(prev)`) |
| Two holidays sharing the same preceding trading day | The day is marked once (boolean mask) |
| RF source | Runner panel's `RF` column preferred; disk fallback |

## 7. Diagnostics (not part of the traded rule)

`_diagnostics()` (invoked by `main()`) reproduces Ariel's test on SPY
1993–2026: pre- vs normal-day mean returns in bps, the ratio, a
two-sample t-stat, the fraction of trading days that are pre-holidays,
and the fraction of SPY's cumulative log-return accruing on pre-holidays.
Paper benchmarks: Ariel 0.365% vs 0.026% (ratio > 14:1, 1963–1982);
Lakonishok & Smidt (1988) on the 90-year DJIA: 0.219% vs 0.0094%
(ratio > 23:1).

## 8. Warmup, validity, and start of track record

- No explicit warmup (`min_history_months` not passed; Algo default 0).
- Effective start = max(SPY's first valid close, first holiday-derived
  pre-holiday in 1990); the holiday file starts 1990, SPY 1993.
- **Panel contract:** no `prepare_panel` override, no
  `PIT_MANAGED_UNIVERSE` flag. The strategy consumes the runner's
  **default panel** (trim-to-common-valid-period); `run_daily_direct`
  extracts SPY and drops NaN. The RF leg prefers the panel column but
  falls back to disk, so the contract is moot for the cash leg.

## 9. Rebalance schedule and execution timing

- **No periodic rebalance.** Positions change only around scheduled
  holidays (~9/year).
- **Signal → execution:** Convention A — `B[t]` decided at close t, held
  from t+1 via the runner's `B.shift(1)`. The `shift(-1)` encoding means
  the buy executes at close T−1 and the position earns the pre-holiday
  day's close-to-close return.
- Between events the portfolio sits in cash (or at 0).

## 10. Worked example

Christmas 2025: NYSE closed Thursday 2025-12-25 (in the holiday file).
Pre-holiday day = Wednesday 2025-12-24 (last trading day strictly before).
`hold` is True on 2025-12-24; `dec` is True at close 2025-12-23.
B[2025-12-23] = 100% SPY; the runner holds it from 2025-12-24, earning
SPY's 12-23 → 12-24 return, then back to cash.

## 11. Reference results (for validation, not for fitting)

The docstring records **no per-mode strategy-level Sharpe/MaxDD** and no
full CAGR table. Stated figures: `prehol_spy_zero` earned **0.88% CAGR
over 33 years** (the anomaly harvest is a low-volatility return stream,
not a compounder); observed drawdown episodes (1993–2026): `prehol_spy`
−5.08% (2015-04-02 → 2016-01-15, recovered 2018-05-02); `prehol_spy_zero`
−7.86% (2000-12-22 → 2002-05-24, recovered 2007-08-31).

**Honest statement:** per-mode CAGR (except the 0.88% quoted for
`prehol_spy_zero`)/Sharpe/MaxDD are not recorded in the docstring —
**re-run before quoting** (run `python3 strategy_preholiday.py` for the
pre- vs normal-day diagnostics; full-library numbers in
`data/final_summary_report.csv` after the next full run).

## 12. Known deviations from the paper

1. **SPY 1993+** vs Ariel's NYSE indices 1963–1982 (different sample;
   comparison is directional).
2. **Scheduled NYSE holidays from the CSV** (364 dates 1990–2030);
   one-off closures excluded by construction.
3. **Long/flat tradable version**; the paper reports day-class means.

## 13. Pseudocode

```
INPUT: daily SPY closes; nyse_scheduled_holidays.csv; french_rf_daily.parquet
for each holiday h: prehol[last trading day strictly before h] = True
dec = prehol.shift(-1, fill_value=False)   # decide at close T-1 to hold during T
B[d] = (dec[d] in SPY, 1-dec[d] in RF)     # rf mode
B[d] = (dec[d] in SPY)                     # zero mode (no cash column)
X_d = SPY gross returns; RF gross = 1 + french daily rf (panel preferred, disk fallback)
# runner holds B[t] from t+1: position earns the pre-holiday close-to-close return
```

**Ambiguity flags:**
- The pre-holiday mask is purely mechanical from the CSV: a holiday whose
  listed date falls on a weekend makes the preceding Friday a "pre-holiday"
  (e.g. a Saturday holiday → Friday marked) unless the Friday observance is
  itself a listed holiday. The CSV is the source of truth; no weekend
  adjustment is applied in code.
- `run()` delegates to `run_daily_direct(_load_prices())`, ignoring its `S`
  argument (standalone path); under the runner, `run_daily_direct(S)` is
  called with the runner panel. Both paths share the mask logic.
