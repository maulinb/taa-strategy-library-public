# Implementation Spec — Volume Indicators II (Arms EMV)

**File:** `strategy_volume2.py` (class `Volume2Strategy`)
**Source:** Richard W. Arms Jr., Ease of Movement (EMV) indicator
(published); the SPY/BIL long-cash trading rule is the file's own
standard practitioner reading.
**Replication status:** labeled "indicator-rule (practitioner)" — NOT a
verified paper replication. Curated 2026-10-09: only the corrected EMV
mode retained; five modes omitted after the evidence screen (see §11).
**Spec scope:** the single retained mode `emv`.

## 1. Modes

| Mode | Rule |
|---|---|
| `emv` | Long SPY when the 14-day **simple** moving average of 1-period EMV > 0; otherwise BIL. Daily. |

## 2. Universe (exact tickers and roles)

`MODE_PARAMS["emv"]["tickers"] = ["SPY", "BIL"]`.
- Role: `SPY` = signal + holding; `BIL` = cash.
- `self.tickers` / `investable` / `all_assets` = `["SPY", "BIL"]`.

## 3. Data inputs and point-in-time timing

- **OHLCV self-loaded:** `_get_ohlcv_data("SPY")` downloads
  `yf.download("SPY", start="2005-01-01", auto_adjust=True)` LIVE at run
  time, keeps Open/High/Low/Close/Volume. MultiIndex columns are
  flattened to level 0. Raises ValueError on empty download.
- **If OHLCV unavailable:** `ValueError("No OHLCV available for SPY")` —
  fail loudly; there is no Close-only/volume=0 fallback (a silent
  always-BIL fallback was removed under QF-07).
- **BIL closes:** from the runner's `prices_daily` when it contains both
  SPY and BIL; otherwise BIL's own live yfinance OHLCV download.
- The two price sources are aligned (`sort_index`, dedup, ffill); the
  signal is reindexed to the price index with `fillna(False)` (→ BIL).

## 4. Signal computation (daily, per close t)

1-period EMV (divisor = 10000.0):

- `mid = (High + Low) / 2`
- `mid_move_t = mid_t − mid_{t−1}`
- `box_t = (Volume_t / 10000) / (High_t − Low_t)`; a zero `High − Low`
  is replaced with NaN.
- `emv_t = mid_move_t / box_t`; ±inf → NaN.
- Smoothed: `emv.fillna(0.0).rolling(14).mean()` — **canonical
  correction (2026-10-09): 14-period SIMPLE moving average, not EMA.**
- Signal: `long_t = SMA14(emv)_t > 0` (strict).
- Weights: `B_d[long, SPY] = 1.0`; `B_d[~long, BIL] = 1.0`.

**Warmup quirk:** `fillna(0.0)` is applied BEFORE the 14-day rolling
mean, so the first 13 days average zeros rather than being NaN — early
signals are biased toward 0 (→ BIL via strict `> 0`) instead of being
undefined. The effective warmup is ~15 days (1 for mid_move + 14 for
the SMA), but those days produce defined (mostly False) signals.

## 5. Portfolio construction

- Binary daily weights: 100% SPY or 100% BIL. Rows always sum to 1.0.
- No transaction costs modeled.
- Cash (BIL) earns its own close-to-close return in X (A5).
- Pre-inception BIL weight earns 0% — samples are NOT truncated to BIL
  inception (2007) per A6, "consistent with the repo CASH = flat 1.0
  convention."

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| EMV SMA == 0 | Strict `> 0`; exactly 0 → BIL |
| Zero high−low range | → NaN → filled 0 before smoothing |
| Signal/price index mismatch | Signal reindexed to price index, `fillna(False)` |

## 7. Warmup, validity, and start of track record

- The returned track record is trimmed to start at the first row with
  non-zero weights (`held.idxmax()`; both SPY and BIL rows are non-zero
  from the first defined signal, so the record effectively starts at
  the first signal date after OHLCV begins, 2005-01-01 plus warmup).
- `PRICE_TYPE = "absolute"`.
- `run(S)` is a thin wrapper (`strategy_haa3.py` style): calls
  `run_daily_direct(S)`; OHLCV is fetched inside the file regardless.

## 8. Rebalance schedule and execution timing

- **Daily** signals at Close_t.
- **Convention A (fixed Oct 12, 2026):** `B_d[t]` = weights decided at
  close t; NO internal shift; the runner's `B.shift(1)` applies the one
  trading-day execution lag, so the signal earns from t+1
  close-to-close. (The code previously shifted here AND the runner
  shifted → 2-day lag in library numbers; that is fixed.)
- The file's own `main()` applies `res.B.shift(1)` itself when
  computing stats — consistent with Convention A.

## 9. Panel contract

- **Runner default** — no `prepare_panel` override — BUT the strategy is
  effectively self-loading: the indicator inputs (OHLCV) are always
  downloaded live from yfinance inside the file; only the SPY/BIL return
  closes may come from the runner's panel.
- `DATA_SOURCES` declares yahoo: BIL, SPY.
- Offline runs will raise (no cached OHLCV path exists).

## 10. Worked example

On day t: High=600, Low=595, prev mid=594, Volume=80M.
`mid_move = 597.5 − 594 = 3.5`; `box = (80,000,000/10,000)/(600−595) =
8000/5 = 1600`; `emv = 3.5/1600 ≈ 0.00219`. If the trailing 14-day SMA
of such values is > 0 → 100% SPY at close t, effective t+1.

## 11. Reference results (for validation, not for fitting)

- Retained after the 2026-10-09 evidence screen; no CAGR/Sharpe/MaxDD
  is quoted in-file — see `data/paper_algorithm_map.csv` and
  `data/final_summary_report.csv`.
- **Omitted modes (2026-10-09 evidence screen, local 2005–2026 run,
  documented in-file):**
  - `elder_force` — 2.21% CAGR, −40.68% MaxDD gross; −4.66% at 5bp; 139× turnover.
  - `nvi_smart_money` — 8.92% gross / 8.85% at 5bp but −57.86% MaxDD (fails the drawdown screen).
  - `nvi_pvi_confirm` — 1.65% CAGR, −10.14% MaxDD; in BIL ~92–94% of the time.
  - `klinger` — 2.04% gross, −49.79% MaxDD; −1.70% at 5bp; whipsaw-prone.
  - `vpt` — 4.52% gross, −37.41% MaxDD; 1.81% at 5bp.

## 12. Known deviations from the source

1. The trading rule (SPY/BIL long-cash on the zero cross) is the
   file's practitioner spec, not Arms's.
2. Warmup zeros are filled before smoothing (biases early signals to
   BIL rather than leaving them undefined).

## 13. Pseudocode

```
INPUT: SPY OHLCV (yfinance, live); SPY/BIL closes (runner panel or yfinance)
for each trading day t:
    mid_move = (H+L)/2 - prev((H+L)/2)
    box = (V/10000) / (H - L)          # 0 range -> NaN
    emv = mid_move / box               # ±inf -> NaN
    sig = SMA14(emv filled 0) > 0      # strict; 14-period SIMPLE MA
    w = 100% SPY if sig else 100% BIL  # decided at close t
DAILY: runner applies t+1 execution lag (B.shift(1))
```
