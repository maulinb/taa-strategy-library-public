# Implementation Spec — Vol-of-Vol Regime Timing

**File:** `strategy_volofvol.py` (class `VolOfVol`)
**Source:** NONE — ORIGINAL SYNTHESIS authored for this library (Oct
2026); replicates no published strategy. The vol-of-vol concept
(instability of implied vol as a stress marker) is standard
options-market lore, but no paper prescribes "63-day std of daily VIX
log-changes, top-quartile of trailing 2-year history" as an
equity-timing gate.
**Replication status:** not applicable (original research). Validation
means end-to-end tests (no lookahead, weights sum to 1, no NaN emissions
in warmup) plus comparison against SPY buy-and-hold on the same sample.
**Spec scope:** the `VolOfVol` implementation and its 3 registry modes.

## 1. Modes

| Mode | Style | Defensive state | Risk-on state |
|---|---|---|---|
| `vov_defensive_bil` | binary | vol-of-vol ≥ 75th pct → 100% BIL | else 100% SPY |
| `vov_defensive_ief` | binary | vol-of-vol ≥ 75th pct → 100% IEF | else 100% SPY |
| `vov_scaled` | scaled | — (continuous) | SPY weight = 1 − percentile, rest BIL |
| `vov_scaled_ext` | scaled | — (continuous) | SPY weight = 1 − percentile, rest TBILL (DTB3-accrued) |

Registry: `VOLOFVOL_MODE_REGISTRY` (each entry: `tickers`, `label`,
`style`, `defensive`, `citation`). `MODE_REGISTRY = {k: VolOfVol}` maps
all three modes to the class. A separate `MODE_PARAMS = {mode:
{"tickers": ALL_TICKERS}}` exists alongside the registry (runner
discovery convention); logic reads roles from `config["tickers"]`.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (shared `_TICKERS` dict):

| Role | Ticker | Purpose |
|---|---|---|
| `equity` | `SPY` | risk asset held in calm regimes |
| `cash` | `BIL` | defensive holding (bil/scaled modes) / blend leg |
| `bond` | `IEF` | defensive holding for the ief mode |
| `vix` | `^VIX` | vol-of-vol signal (never held) |

`ALL_TICKERS = ["SPY", "BIL", "IEF", "^VIX"]`;
`INVESTABLE = ["SPY", "BIL", "IEF"]` (B and X columns, in this order);
`^VIX` is a signal asset only (`self.non_investable_assets =
["^VIX"]`). `DATA_SOURCES` yahoo = `BIL, IEF, SPY, ^VIX`; csv =
`vix_cache.csv`.

## 3. Data inputs and point-in-time timing

- **VIX source (assumption A6, layered):** base = the repo's
  `data/vix_cache.csv` (daily, 1990-01-02 →; "adapmom convention"),
  read as the first column; overlaid on overlapping dates by any
  `^VIX` column already in the daily price frame ("freshest prints
  win"); if BOTH are absent, falls back to a yfinance download of the
  vix ticker from 30 days before the panel start. The cache is NEVER
  overwritten by this file (unlike adapmom). The resulting series is
  ffilled (but NOT reindexed to the price calendar before signal
  computation — trailing-window signals are computed on the full
  history first).
- **Design intent:** the deep 1990+ VIX history keeps the full ~2.25-year
  signal warmup even when the price frame starts later (e.g. the runner
  strips rows before the first date all investable tickers trade).
- **Signal calendar:** month-ends for the signal are taken on the VIX
  series' own calendar (`groupby(period).tail(1)`), then reindexed to the
  investable price calendar's month-ends (`px[investable]` grouped by
  period, tail(1)) in `_monthly_weights`.
- Note the price panel is ffilled in `run_daily_direct`
  (`px = prices_daily.sort_index().ffill()`), so weekend/holiday rows
  carry Friday's prices and their daily returns are 0.
- Runner default panel contract (no `prepare_panel` override); `run()`
  additionally applies `strip_until_all_tickers_valid(S)` on the passed
  panel's own columns.

## 4. Signal computation (per month-end T)

Parameters (all OUR SPEC, assumptions A1–A4):

| Parameter | Value | Meaning |
|---|---|---|
| `VOL_WINDOW` | 63 | trailing trading days for the vol-of-vol std |
| `HIST_WINDOW` | 504 | trailing trading days of vol-of-vol history (~2 years) |
| `TRIGGER_Q` | 0.75 | top-quartile trigger |

1. `logchg(d) = ln(VIX(d) / VIX(d−1))` — daily log changes; ±inf from
   zero/negative VIX prints are replaced with NaN (defensive; "never
   observed"). **Note:** log changes are computed on consecutive ROWS
   of the VIX index, whatever their calendar spacing — if the cache
   index is calendar-daily, weekend rows (ffilled) contribute ~0 log
   changes.
2. `vov(d) = std(logchg, trailing 63, ddof=1)`.
3. `pct(d)` = fraction of the trailing-504-day `vov` history STRICTLY
   LESS than the current value: `(w.iloc[:-1] < w.iloc[-1]).mean()`,
   requiring ALL 504 values non-NaN (else NaN). A series at an all-time
   high scores 1.0.
4. Month-end snapshot: `pct_m(T)`, `trig_m(T) = (pct_m ≥ 0.75)`.

NaN until 63 + 504 = 567 trading days (~2.25 years) of VIX history
exist (assumption A5). Comparisons: trigger uses `≥` (inclusive —
top quartile includes the 75th-percentile boundary).

Rules per mode (rows with NaN percentile are skipped → zero weights):

- **binary:** `trig` → 100% defensive (BIL or IEF per mode), else 100%
  SPY. No hysteresis band.
- **scaled:** `w_SPY = clip(1 − pct, 0, 1)`; `w_BIL = 1 − w_SPY`. No
  leverage, no defensive equity exposure.

## 5. Portfolio construction (per month-end T)

- Binary modes: 100/0 rows (defensive vs SPY).
- Scaled: linear blend SPY/BIL.
- `run_daily_direct` hard-checks: X and B finite; live rows sum to 1.0
  within atol 1e-10 (`RuntimeError` otherwise).
- `res.monthly_weights` (B_m) and `res.monthly_percentile` (pct_m)
  are attached to the result as metadata.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| `pct == 0.75` exactly | Defensive (trigger is `≥`) |
| Percentile computation | Fraction *strictly less* than current; all-time high = 1.0 |
| VIX cache vs frame overlap | Frame (`^VIX` column) wins on overlap; cache supplies deep history |
| Both VIX sources absent | yfinance fallback download |

## 7. No additional gate

No recession gate. The vol-of-vol percentile is the only signal.

## 8. Warmup, validity, and start of track record

- Class-level `min_history_months = 27` (~27 calendar months ≈ 567
  trading days).
- Warmup month-ends carry **zero weights, never NaN** (A5).
  `run_daily_direct` raises `ValueError` if no month-end ever goes
  active.
- **First-live behavior:** because `get_vix` uses the deep 1990+ cache,
  the percentile is already valid at the first investable month-end —
  `B = B_m.reindex(px.index, method="ffill").fillna(0.0)` then trims to
  `first_sig` (first nonzero row). In the runner path (panel stripped to
  first all-investable date, e.g. SPY 1993), the strategy is live from
  essentially the first month-end. In the standalone `main()` path
  (yfinance from 1990, no strip), the ~2.25y VIX warmup binds and
  `main()` additionally trims the portfolio window to the first date
  SPY/BIL/IEF all trade ("Drop the pre-SPY era").

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Signal at month-end T; the daily frame is
  `B_m.reindex(px.index, method="ffill")` — each day carries the most
  recent month-end signal (decided at that month-end close); no
  intra-month trading.
- **Signal → execution:** Convention A — B is decision-date; the
  runner's `B.shift(1)` (and `main()`'s `(res.B.shift(1) × (res.X−1))`)
  executes from the next trading day. No pre-shift in the code.
  (Docstring: "Trades execute on the next trading day's open price
  (standard repo convention)".)
- `X = px[investable].pct_change().add(1.0).fillna(1.0)` on the
  trimmed window.
- `main()` uses `taa_common.metrics.stats_550c74a` for stats and prints
  per-mode CAGR/Sharpe/MaxDD plus 2008 and 2020 calendar-year returns
  vs SPY buy-and-hold.

## 10. Worked example

Month-end T: trailing-63d std of VIX log-changes = 0.42; its percentile
within the trailing 504d history = 0.81 ≥ 0.75 → unstable regime.

- **vov_defensive_bil:** 100% BIL from the next trading day.
- **vov_defensive_ief:** 100% IEF from the next trading day.
- **vov_scaled:** SPY = 1 − 0.81 = 19%, BIL = 81%.

Same setup with percentile = 0.40 → binary modes 100% SPY; scaled 60%
SPY / 40% BIL.

## 11. Reference results (for validation, not for fitting)

- Strategy-specific: run `python3 strategy_volofvol.py` (prints
  per-mode CAGR/Sharpe/MaxDD and 2008/2020 returns vs SPY).
- Full library run: `data/final_summary_report.csv` (auto-discovers
  `MODE_REGISTRY`).
- Expected behavior (docstring DRAWDOWN ANATOMY, marked
  **expected-to-be-confirmed** by the `__main__` run, not observed):
  2008 — substantially shallower than SPY's −55%; 2020 — gate triggers
  at the Feb month-end and holds through March (rebound partially
  missed as the 63d std stays high into April); 2010/2011 — partial or
  late protection. No numeric baselines are quoted in the file.

## 12. Known deviations / assumptions (from ASSUMPTIONS A1–A7)

1. Vol-of-vol definition (63d std of VIX log-changes) — our spec.
2. 504-trading-day history window; percentile = fraction strictly less.
3. Trigger at ≥ 75th percentile, no hysteresis — our spec.
4. Scaled mapping `1 − pct`, clipped [0,1] — our spec.
5. No signal until 63+504 trading days of VIX history; warmup rows zero.
6. VIX source layering (cache → frame overlay → yfinance fallback);
   cache never overwritten.
7. Month-end signals from data through the month-end close, held from
   the next trading day (via B.shift(1)).

## 13. Pseudocode

```
INPUT: daily closes SPY, BIL, IEF (+ optional ^VIX column)
vix = ffill( overlay(vix_cache.csv [1990+], frame ^VIX, yfinance fallback) )
logchg(d) = ln(vix(d)/vix(d−1));  ±inf → NaN
vov(d) = std(logchg, trailing 63, ddof=1)
pct(d) = mean(vov over trailing 504d strictly < vov(d))   # NaN unless all 504 valid
for each month-end T (on the investable price calendar):
    p = pct snapshot at T
    if p is NaN: emit zero row; continue
    binary: W = {defensive: 1.0} if p ≥ 0.75 else {SPY: 1.0}
    scaled: W = {SPY: clip(1−p,0,1), BIL: 1 − clip(1−p,0,1)}
# B is monthly decision-date; ffill to daily; execution t+1 via runner's B.shift(1)
# warmup rows are zero; track record trimmed to first nonzero row
portfolio daily return: r(d) = Σ_i B_i(d−1) × (X_i(d) − 1)
```

**CODE QUIRKS (as-is):**
- Both `VOLOFVOL_MODE_REGISTRY` and `MODE_PARAMS` exist; the runner's
  discovery convention reads `MODE_PARAMS` (tickers only) while the
  class reads `VOLOFVOL_MODE_REGISTRY` (roles/labels) — two sources of
  truth for the mode list that must be kept in sync manually.
- The month-end calendar used for the signal (`vix` series' own
  calendar) and the one used for alignment (`px[investable]` calendar)
  can differ (e.g. weekend rows in the cache index); `pct_m` is
  reindexed across them, which forward/backward-aligns by label match —
  dates present in one calendar but not the other yield NaN → zero row.
- `main()`'s stats import is `taa_common.metrics.stats_550c74a` — an
  opaque hash-suffixed name; works, but not self-describing.

## _ext modes (Nov 25, 2026 — low-drawdown batch D2)

Held BIL cash legs are replaced by the synthetic DTB3-accrued T-bill series
(`TBILL`, built from FRED DTB3 via `load_fred_with_fallback(force_local=True)`,
monthly rate DTB3%/12 spread geometrically across trading days, PIT-fixed;
same construction as `strategy_shu_jump.py`). Signals, thresholds and
allocations are identical to the originals; the only changes are the cash
leg (and, where noted, same-index fund swaps). Originals untouched.
All figures are total-return legs from the trial-2 FILE_FILTER grading run
(end 2026-11-23); overlap is the overlap-window (original's window) CAGR
difference vs the original's throttled runner figure.

| Mode | Window | CAGR / Sharpe / MaxDD-d | Overlap dCAGR | Notes |
|---|---|---|---|---|
| `vov_scaled_ext` | 1993-01-29->2026-11-23 | 6.39% / 0.6860 / -36.52% | +0.05pp | No discrepancy. |
