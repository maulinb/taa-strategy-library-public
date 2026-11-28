# Implementation Spec — Pre-FOMC Announcement Drift (Lucca & Moench 2015)

**File:** `strategy_prefomc.py` (class `PreFOMC`)
**Source:** Lucca, D. O. & Moench, E. (2015), "The Pre-FOMC Announcement
Drift", *Journal of Finance* 70(1), 329–371.
DOI: https://doi.org/10.1111/jofi.12196
**Replication status:** RULE ADAPTATION (timing). The paper measures the
drift on intraday data (+49bp on average in the 24h before scheduled FOMC
announcements, 2pm day-before → 2pm announcement day, t-stat > 4.5, 131
observations 1994–2011, ~80% of the equity premium in the sample). We do
not have intraday data, so the strategy trades the close-to-close proxy.
**Spec scope:** both modes in `PREFOMC_MODE_REGISTRY`.

## 1. Modes

| Mode | Holding window (`window`) | Rule |
|---|---|---|
| `prefomc` | `annc_day` | Hold SPY during the scheduled announcement day T only (buy close T−1, sell close T); cash otherwise |
| `prefomc_wide` | `preday_and_annc` | Hold SPY during T−1 AND T (buy close T−2, sell close T); cash otherwise |

Both modes share identical machinery; only the holding window differs.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (from `MODE_REGISTRY`, identical for both modes):
`{"risky": "SPY", "cash": "RF"}`.

- `risky` → `SPY` (the paper uses the SPX cash index; SPY tracks it).
- `cash` → `RF`, the **French daily risk-free rate** (covers 1994+; BIL
  starts 2007). `RF` is not a traded ticker — it is a synthetic cash leg
  loaded from `data/french_rf_daily.parquet` via `taa_common.loaders.spy_with_rf`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily SPY closes from `data/taa_prices.csv` (Yahoo-sourced),
  via `ensure_cache`. `run_daily_direct` uses
  `prices_daily[["SPY"]].dropna()` — the track record starts at SPY's first
  valid close.
- **Event calendar:** scheduled FOMC announcement dates from
  `data/fomc_dates.csv`: 263 scheduled announcements 1994-02-04 →
  2026-09-16, built from the returnandrisk scrape of federalreserve.gov
  (1994–2015) and the MIT-licensed drecompounds/fomc-diff statement dataset
  (2016–2026); the two sources agree exactly on their 2016–2018 overlap.
  **Inter-meeting/unscheduled announcements are EXCLUDED** (the paper's
  result is for scheduled meetings).
- **No lookahead:** the scheduled calendar is known in advance; an
  announcement date that falls on a non-trading day is dropped
  (`loc = loc[loc >= 0]`).

## 4. Signal computation

1. Build the event-day mask `hold` on the SPY trading-day index: `True` on
   trading days the strategy holds SPY — the announcement day T for
   `annc_day`; T−1 and T for `preday_and_annc`.
2. **Convention A encoding:** `dec = hold.shift(-1).fillna(0.0)` — the mask
   is shifted BACKWARD one day, so the decision to hold during event day T
   is recorded at close T−1. (Marking the holding days directly would make
   the runner hold T+1 and miss the event window.)
3. `B[risky] = dec`, `B[cash] = 1 − dec`. Weights always sum to 1.0.
4. `X_d`: SPY gross returns (`pct_change().add(1).fillna(1)`); cash leg
   `X_d[RF] = 1 + rf` with the French daily RF rate reindexed to the SPY
   index (missing → 0.0).

## 5. Portfolio construction

Binary: 100% SPY on encoded event days, 100% RF cash otherwise. There is no
rebalance schedule — the portfolio is event-driven, invested only ~8 days
per year (`res.event_frac` records the fraction of trading days invested).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Announcement on a non-trading day | Dropped from the mask (no position) |
| `preday_and_annc` when T−1 is out of sample | `prev = prev[prev >= 0]` — only in-sample days marked |
| Cash rate | French daily RF; missing values → 0.0 |

## 7. Diagnostics (not part of the traded rule)

`_diagnostics()` (invoked by `main()`) reproduces the paper's test: mean
event-day return in bps and its t-stat on 1994–2011 (in-sample overlap)
AND 1994–2026 (extended), plus the fraction of SPY's cumulative log-return
accruing on event days, and the 1994–2011 vs 2012–2026 subwindow split
(the post-2011 literature finds the drift attenuated — reported straight).

## 8. Warmup, validity, and start of track record

- No explicit warmup (`min_history_months` not passed; Algo default 0).
- Effective start = max(SPY's first valid close, first FOMC date
  1994-02-04); the RF series covers 1994+.
- **Panel contract:** no `prepare_panel` override and no
  `PIT_MANAGED_UNIVERSE` flag. `run()` **ignores the runner panel** `S`
  entirely and self-loads via the memoized `_load_prices()` (both the SPY
  closes and the French-RF cash series) — the runner's default panel is
  moot for this strategy. `run_daily_direct` extracts SPY from the
  self-loaded frame and drops NaN.

## 9. Rebalance schedule and execution timing

- **No periodic rebalance.** Positions change only around scheduled FOMC
  dates (~8/year).
- **Signal → execution:** Convention A — `B[t]` is the target decided at
  close t; the runner holds it from t+1 via `B.shift(1)`. The
  `shift(-1)` encoding in §4 means the buy executes at close T−1 and the
  position earns the close-to-close return into the event window
  (T−1 → T for `prefomc`; T−2 → T for `prefomc_wide`).
- **Documented deviation:** the paper's window is 2pm → 2pm intraday; the
  close-to-close proxy adds the post-announcement afternoon (2pm → 4pm)
  and drops the 2pm → 4pm slice of the day before. This is the standard
  adaptation in the replication literature (e.g. returnandrisk.com).

## 10. Worked example

Scheduled FOMC announcement Wednesday 2026-09-16 (a trading day).
- `prefomc`: `hold` is True on 2026-09-16; `dec` is 1.0 at close
  2026-09-15. B[2026-09-15] = 100% SPY; the runner holds it from
  2026-09-16, earning SPY's 09-15 → 09-16 close-to-close return, then
  back to 100% RF cash.
- `prefomc_wide`: `hold` is True on 2026-09-15 and 2026-09-16; `dec` is
  1.0 at closes 2026-09-14 and 2026-09-15 — two days of SPY exposure.

## 11. Reference results (for validation, not for fitting)

The docstring records **no strategy-level CAGR/Sharpe/MaxDD** for either
mode — it reports event-day diagnostics vs the paper (printed by `main()`:
mean event-day return in bps, t-stat, fraction of SPY's cumulative return
on event days, 1994–2011 vs 2012–2026 subwindows) and two observed
drawdown episodes (DRAWDOWN ANATOMY, 1993–2026): `prefomc` −4.19%
(2022-09-20 → 2022-12-14, hawkish-surprise FOMC days in the 2022 hiking
cycle); `prefomc_wide` −10.41% (2001-12-07 → 2002-12-09, extra T−1 day
doubled the dot-com-unwind pain).

**Honest statement:** per-mode CAGR/Sharpe/MaxDD are not recorded in the
docstring — **re-run before quoting** (run `python3 strategy_prefomc.py`
for the diagnostics; full-library numbers land in
`data/final_summary_report.csv` after the next full run).

## 12. Known deviations from the paper

1. **Close-to-close proxy** for the 2pm → 2pm intraday window (§9).
2. **SPY** instead of the SPX cash index.
3. **Cash accrues the French daily RF rate**, not T-bills (covers 1994+).
4. The paper reports day-class means; this file trades a long/flat
   version of the rule.

## 13. Pseudocode

```
INPUT: daily SPY closes; fomc_dates.csv (scheduled announcements); french_rf_daily.parquet
fomc_trading = announcement dates present in the SPY trading-day index
hold[d] = 1 if d == T for some T in fomc_trading            # annc_day
hold[d] = 1 if d in {T-1, T} for some T in fomc_trading     # preday_and_annc
dec = hold.shift(-1).fillna(0)        # decision at close T-1 to hold during T (Convention A)
B[d] = (dec[d] in SPY, 1-dec[d] in RF)
X_d = SPY gross returns; RF gross = 1 + french daily rf
# runner holds B[t] from t+1: position earns the event-day close-to-close return
```

**Notes / code warts:**
- `run_daily_direct` contains a stray no-op statement `close.index[0]`
  (result unused) — harmless, noted for cleanup, not behavior.
- `hold.shift(-1).fillna(0.0)` (here) vs `hold.shift(-1, fill_value=False)`
  in the sibling `strategy_preholiday.py` — identical effect.
