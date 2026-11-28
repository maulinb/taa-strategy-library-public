# Implementation Spec — HEC Lausanne Macro-Driven Sector Rotation

**File:** `strategy_sector_hec.py` (class `HECMacroSector`)
**Source:** HEC Lausanne, "Macro-Driven Sector Rotation Strategy"
(flashlasagna, Fall 2025, Advanced Data Analytics course project) —
https://github.com/flashlasagna/alternative-investments-sector-rotation-strategy
**Replication status:** VERIFIED NEGATIVE. Forensically diffed line-by-line
against the strategy's actual published code (not its README); 8
README-vs-code contradictions corrected. The macro engine shows no
out-of-sample predictive power — kept as a DOCUMENTED NEGATIVE.
**Spec scope:** the single mode `hec_macro`. `HEC_MODE_REGISTRY` keys map to
the class in the module-level `MODE_REGISTRY`.

## 1. Modes

| Mode | Rule |
|---|---|
| `hec_macro` | Macro-driven long/short market-neutral sector rotation via rolling Ridge exposures, hysteresis ranking, water-fill sizing, vol targeting, crisis filter |

Per-mode parameters (`HEC_MODE_REGISTRY["hec_macro"]`):

| Parameter | Value |
|---|---|
| ridge_alpha | 4.0 |
| beta_lookback / beta_min | 36 months / 24 months |
| z_window / z_min_periods | 24 / 12 |
| entry_rank / exit_rank | 3 / 6 |
| dwell_min | 2 |
| min_bucket | 4 |
| gross_long / gross_short | 0.20 / 0.20 |
| cap_long / cap_short | 0.25 / 0.15 |
| vol_target | 0.12 |
| vol_lookback_months / vol_smooth_months | 12 / 3 |
| vol_clip_lo / vol_clip_hi | 0.25 / 4.0 |
| crisis_pct / crisis_window | 0.70 / 120 |
| crisis_min_on / crisis_min_off | 1 / 3 |
| crisis_cut | 0.50 |
| tcost_bps | 0.0 |
| tickers (roles) | 11 sector roles (see §2) |

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| materials | XLB |
| energy | XLE |
| financials | XLF |
| industrials | XLI |
| technology | XLK |
| staples | XLP |
| utilities | XLU |
| healthcare | XLV |
| discretionary | XLY |
| realestate | XLRE |
| comms | XLC |

Note: the authors' own `config.py` used 9 sectors (XLRE/XLC commented out);
this implementation keeps 11 for comparability with the rest of the library
(documented substitution).

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`;
  resampled to month-end (`resample("ME").last()`), monthly pct returns.
- **Macro:** monthly series from `data/hec_macro_fred.csv` (used as-is, not
  regenerated): VIX (VIXCLS), credit spread (HY OAS spliced series, see §11),
  10Y–2Y spread, UMICH headline sentiment, copper (HG=F), oil (WTI), DXY,
  Fed balance sheet (WRESBAL), gold (GC=F), copper/gold ratio, PMI proxy
  (INDPRO 12m % change). Interior ≤2-month gaps linearly interpolated;
  trailing-edge NaNs not filled.
- **Feature engineering (faithful to their `signal_processing.py`):** 42
  features = 11 raw levels + 7 `LOG_*` (safe log, NaN where not strictly
  positive) + 9 raw 1-month diffs `D1_*` + 9 raw 3-month diffs `D3_*` +
  6 yield-curve regime dummies (YC_EXPANSION/CONTRACTION/DEEP_INVERSION/
  MILD_INVERSION/FLAT/STEEP on the 1-month-lagged spread; thresholds ±0.50).
  **1-month availability lag applied to everything** (post-dummy shift).
- **Z-scoring:** 24m rolling window, min_periods=12; binary dummies NOT
  z-scored (kept 0/1).

## 4. Signal computation (per month-end me)

1. **Eligibility:** the month's z-scored feature row must be fully valid
   (`zrow.isna().any()` → skip month). Investable sectors = trailing
   36-month window **including me** (`df.loc[:me].tail(36)`) with ≥24
   observations AND valid return at me. Need ≥ 2×min_bucket (=8) sectors.
   Feature-adaptive: only features with valid z-scores this month are used
   (≥10 required; macro panel has structural start-date gaps, e.g. DXY
   from 2006).
2. **Ridge forecasts:** per sector, OLS-via-`Ridge(alpha=4.0)` of sector
   monthly returns on the z-features over the common `dropna(how="any")`
   regression sample (≥24 of 36 months). Forecast
   `f_hat = intercept + coef · z(me)`.
3. **Dense ranking** of forecasts descending (ties share ranks;
   mergesort for determinism). Hysteresis on bucket membership:
   - long: enter if rank ≤ 3; exit if rank ≥ 6 and dwell ≥ 2 months.
   - short: enter if rank ≥ n−2 (n = ranked count); exit if rank ≤ n−6+1
     and dwell ≥ 2 months.
   - dwell increments while staying; resets on transition.
4. **Min-bucket fill:** top up longs to 4 by rank, then shorts to 4 from the
   worst by rank, skipping sectors already in EITHER bucket (neutrality fix —
   the builder had a long/short double-count bug).
5. **Water-filling:** longs sized to exactly 20% gross with per-sector cap
   25%; shorts to exactly 20% gross with per-sector cap 15%. Iterative
   cap-redistribution then renormalization to exact gross.
6. **Crisis cut:** if the crisis flag is on at me → × 0.50.
7. **Vol targeting:** 12% vol target on 12m trailing monthly realized vol of
   the sized book; raw scaler clipped to [0.25, 4.0]; 3-month smoothed
   (min_periods=1); in crisis months scaler capped at 1.0×.

**Crisis filter (faithful):** VIX AND credit spread **strictly above** the
70th percentile of the trailing 120 months **excluding the current month**;
AND logic; state machine: 1 month to enter, 3 months to exit (counters reset
on transition).

## 5. Portfolio construction

- Market-neutral long/short book: +20% gross long / −20% gross short before
  vol scaling and crisis cut (leverage via the vol scaler, capped 4× raw).
- Monthly weights forward-filled to daily; execution at next open per house
  convention (`B_d` monthly → daily ffill; the file computes `X_d` daily and
  sets `res.fee = 0`).
- No zero-filling through warmup (months skipped stay flat/zero).

## 6. Warmup and start of track record

- Ridge needs 36m history (24m min) **including** the signal month;
  z-scores need 24m; crisis filter needs 120m trailing history; vol target
  needs 12m. The effective warmup is ~120 months of macro history.
- Ridge uses the common `dropna(how="any")` regression sample each month,
  so structural start-date gaps (e.g. DXY from 2006) are handled honestly
  rather than zero-filled.

## 7. Panel contract

- **Does NOT override `Algo.prepare_panel`.** The monthly signal loop is
  NaN-aware (XLRE pre-2015 etc.); `run(S)` delegates directly to
  `run_daily_direct(S)` and the docstring explicitly warns that stripping
  would discard history. Relies on the runner handing the full untrimmed
  price panel. The macro panel is self-loaded from CSV (moot for the
  panel contract).

## 8. Rebalance schedule and execution timing

- **Monthly.** Month-end signals; next-open execution per house convention
  (the authors' code trades at month-end close — same signal timing, one
  convention difference, documented).
- Vol targeting is re-applied to each month's book from that month's
  trailing data (no lookahead: scaler computed from `rets_m.loc[:me]`).

## 9. Costs

- `tcost_bps = 0.0` — ZERO costs per the authors' code (`TCOST_BPS = 0` in
  their backtest). The house 2 bps is deliberately NOT applied (documented
  deviation from house convention, following the source).

## 10. Reference figures (validation — VERIFIED NEGATIVE)

- Authors' claim (Mar 2010–Dec 2024): 3.17% / 0.7082 / −6.72%, beta −0.05 —
  **does NOT replicate**.
- Faithful-code replication, same window, re-measured 2026-11-14 (data to
  2026-10-29; Convention-A Bm relabel below): monthly-sampled **0.22% /
  0.04 / −17.65%** (our 11-ticker universe; daily-sampled 0.22% / 0.04 /
  −18.78%); full window 2009-03-31 → 2026-10-29: 0.23% / 0.04 / −18.78%.
  The previously recorded 0.68% / 0.16 / −8.30% (monthly) and 0.68% /
  0.11 / −12.45% (daily) do NOT reproduce from the current code on the
  stated window — the true old code gives 0.23% / 0.04 / −18.71% daily
  and 0.23% / 0.04 / −17.58% monthly, so the gap is pre-existing, not
  caused by the timing fix (which moves the paper window by ~0.01pp);
  the forensic reference implementation is no longer available to
  re-derive the 0.68% figure from. The 0.52% / 0.07 / −21.42% figure for
  their 9-ticker universe is likewise superseded.
- Rank-IC ≈ 0.0075, t-stat 0.27 over 210 months — the forecasts are noise.
  (An interim 2.11%/0.37/−17.53% figure from the forensic handoff was not
  reproducible from the final faithful code and is superseded.)
- Full-window MaxDD: −18.78% (2009–2026, daily, our replication).

## 11. Known deviations and ambiguity flags

1. **VERIFIED NEGATIVE** — kept as a documented negative; do not delete. The
   failure mode (data-snooped 42-feature macro model on 24–36m windows) is
   instructive.
2. Macro series assembled locally with known unfixable data deviations:
   UMICH headline sentiment (theirs: Expectations sub-index); INDPRO 12m %
   change proxy for PMI (theirs: ISM PMI diffusion; NAPM removed from FRED
   Jun 2016); HY OAS spliced series (theirs: HY-minus-IG two-leg spread, IG
   leg unavailable with history on FRED).
3. Universe: 11 sectors vs their 9 (documented; forensic shows the
   difference is immaterial to the negative verdict).
4. Execution: next-open vs their month-end close (documented). Fixed
   2026-11-14 (forensic audit batch 2): `Bm` was built on calendar
   month-end labels (raw `resample("ME")`), so the runner's shift landed
   new weights one trading day late per month vs documented next-open
   execution. `Bm` is now relabeled to the last trading day at/before
   each calendar month-end after the vol-targeting block (which still
   uses calendar labels). Effect on the paper window: ~0.01pp.
5. Costs: 0 vs house 2 bps — per their code, documented.
6. `main()` previously computed its own port as `(res.B * (res.X - 1))`
   (unshifted) and read a dead `res.equity_curve` branch; it now uses
   the runner-convention `port = (res.B.shift(1) * (res.X - 1)).sum`
   and `res.equity`.

## 12. Pseudocode

```
INPUT: monthly sector returns; monthly macro panel (11 raw series)
feats = [11 raw, 7 log, 9 D1 raw-diffs, 9 D3 raw-diffs, 6 YC dummies]
feats = feats.shift(1)                                  # 1m availability lag
z = 24m rolling z-score of feats (min_periods=12; dummies kept 0/1)
crisis(me): VIX > pct70(VIX, t-120..t-1, strict) AND
            spread > pct70(spread, t-120..t-1, strict), 1m-on / 3m-off hysteresis
for each month-end me:
    if z(me) incomplete: skip
    X = z over last 36m incl. me (features valid this month only, >=10)
    for each eligible sector (>=24 obs in 36m):
        beta = Ridge(4.0) of sector rets on X (common dropna, >=24 rows)
        f_hat = intercept + beta . z(me)
    dense-rank f_hat descending
    hysteresis buckets (entry 3 / exit 6 / dwell 2 / min bucket 4, both sides)
    longs = water_fill(bucket longs, 20% gross, 25% cap)
    shorts = water_fill(bucket shorts, 20% gross, 15% cap)
    if crisis(me): weights *= 0.5
    scaler = clip(0.12 / trailing-12m realized vol, 0.25, 4.0); smooth 3m
    if crisis(me): scaler = min(scaler, 1.0)
    weights *= scaler
monthly -> daily forward-fill; next-open execution; ZERO costs
```
