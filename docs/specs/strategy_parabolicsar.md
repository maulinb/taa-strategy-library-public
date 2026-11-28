# Implementation Spec — Parabolic SAR Trend System (Wilder 1978)

**File:** `strategy_parabolicsar.py` (class `ParabolicSAR`)
**Source:** je-suis-tm/quant-trading, "Parabolic SAR backtest.py"
(https://github.com/je-suis-tm/quant-trading), 2018 — community
implementation of Welles Wilder's Parabolic SAR (Wilder 1978, "New
Concepts in Technical Trading Systems").
**Replication status:** labeled reconstruction — faithful port of the
repo's signal rule (long when SAR < close, flat when SAR > close) with
next-day execution and a BIL cash leg. No published CAGR/Sharpe to
validate against.
**Spec scope:** both registry modes in `SAR_MODE_REGISTRY`.

## 1. Modes

| Mode | AF schedule (start / step / cap) | Behavior |
|---|---|---|
| `sar_longflat` | 0.02 / 0.02 / 0.20 | Textbook Wilder SAR, long/flat |
| `sar_tight` | 0.02 / 0.02 / 0.10 | Wilder SAR with 0.10 AF cap (fewer flips, later exits) |

Per-mode parameter table (from `SAR_MODE_REGISTRY`):

| Mode | `tickers` | `af_start` | `af_step` | `af_max` |
|---|---|---|---|---|
| `sar_longflat` | `{equity: SPY, cash: BIL}` | 0.02 | 0.02 | 0.20 |
| `sar_tight` | `{equity: SPY, cash: BIL}` | 0.02 | 0.02 | 0.10 |

Both modes are binary long/flat: 100% SPY when SAR < close, else 100% BIL.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `equity` | SPY | the only traded equity leg |
| `cash` | BIL | 1–3 month T-Bill ETF, the flat leg |

The SAR is computed on SPY daily OHLC only. BIL appears only as the
cash column in the weight matrix / returns panel.

## 3. Data inputs and point-in-time timing

- **Signal OHLC:** daily High/Low/Close for SPY. When the runner calls
  `run(S)`, the passed panel is **ignored**; `_load_ohlc(None)` reads
  `data/turtle_etf_ohlc.parquet` (via `ensure_cache`). When a price panel
  IS passed (tests), OHLC is reconstructed from closes via
  `taa_common.ohlc._ohlc_from_closes`.
- **Returns panel:** when `prices_daily` is None, daily closes are read
  from `data/taa_prices.csv` (via `ensure_cache`); otherwise the passed
  panel's closes are used. Gross returns = `pct_change().add(1).fillna(1)`.
- **Prices:** split- and dividend-adjusted closes (Yahoo `auto_adjust`
  convention upstream).
- **Signal calendar:** every trading day (daily strategy, not month-end).

## 4. Signal computation (per trading day t)

`_parabolic_sar(high, low, close, af_start, af_step, af_max)` — textbook
Wilder recursion, vectorized loop over the panel:

- Initialize long: `bull=True`, `af=af_start`, `ep=h[0]`, `sar[0]=l[0]`.
- **Long state** at bar i: `s = prev_sar + af*(ep − prev_sar)`;
  ratchet: `s = min(s, l[i−1], l[i−2])` (SAR can never move against the
  trend / above the prior two lows). If `l[i] < s` → flip to short:
  `s = ep` (Wilder: SAR set to prior extreme point on reversal),
  `ep = l[i]`, `af = af_start`. Else if `h[i] > ep`: `ep = h[i]`,
  `af = min(af + af_step, af_max)`.
- **Short state** is the mirror: `s = max(s, h[i−1], h[i−2])`; flip to
  long if `h[i] > s` (SAR set to prior EP, `ep = h[i]`, AF reset); else
  `ep = min(ep, l[i])`, AF steps up on new extremes.
- Position signal: `w_sig = (sar < close)` → 1.0 long when the SAR dots
  sit below price (uptrend), 0.0 otherwise. `w_sig` is NaN wherever SAR
  is NaN (only bar 0 in practice); leading rows before the first valid
  signal are dropped from the weight matrix.
- **Convention A:** the weight matrix is decision-aligned (`w_sig[t]`
  formed at day t's close); the runner applies `B.shift(1)` for
  next-trading-day execution. No internal shift (the Oct-13 cleanup
  removed the double-lagging internal `.shift(1)`; `main()` mirrors the
  runner with `res.B.shift(1)`).

## 5. Portfolio construction (per trading day)

- `B[SPY] = w_sig`, `B[BIL] = 1 − w_sig`. Weights always sum to 1.0.
- No costs, no slippage modeled.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| SAR vs close | Strict `<`: long iff `sar < close`; equality → flat |
| NaN SAR | Signal NaN; rows before the first valid signal are dropped |

## 7. Not applicable

No regime gate, no secondary filter. (The docstring's "What we
implemented" paragraph mentions a `sar_ls` short-leg mode — see §12.)

## 8. Warmup, validity, and start of track record

- Class-level warmup parameter: `min_history_months = 12` (Algo base).
- The SAR recursion itself starts at bar 0 of the loaded panel
  (`bull=True`, `sar[0]=l[0]`, `ep=h[0]`) — there is no explicit
  indicator warmup; the first bars' SAR values are initialization
  artifacts by construction.
- The track record starts at the first bar with a valid (non-NaN)
  signal; earlier rows are dropped from B.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily. The signal is re-evaluated every
  trading day; the position flips whenever SAR crosses the close.
- **Signal → execution:** signal formed at day t's close is
  decision-aligned in B; the runner's `B.shift(1)` makes it effective
  on the next trading day (T+1). No lookahead.
- **Daily returns accounting:** portfolio gross return on day d =
  Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)), weights shifted one trading day
  against gross returns.

## 10. Worked example

SAR dots below SPY's close through a rally → 100% SPY each day. On the
day SPY's low prints below the SAR dot, the system flips: `s = ep`
(prior extreme), AF resets to 0.02, and the position goes 100% BIL
effective the next trading day. `sar_tight` (AF cap 0.10) trails
farther from price, so it flips later and less often.

## 11. Reference results (for validation, not for fitting)

Not recorded in docstring — re-run before quoting. (`main()` writes
per-mode CAGR/Sharpe/MaxDD to
`data/parabolicsar_validation_20261012.csv`; the docstring states
there is no published figure to validate against.)

## 12. Known deviations from the source

1. **Execution:** next-trading-day execution (original repo: same-day).
2. **AF schedule:** standard Wilder (0.02/0.02/0.20); the original repo's
   custom loop matches Wilder's within rounding.
3. **Cash leg:** BIL (the original had no cash-leg concept in the port).
4. **AMBIGUITY (stale docstring, follow the CODE):** the docstring's
   "What we implemented" describes a `sar_ls` mode ("short leg ...
   kept for API symmetry") that **does not exist** in
   `SAR_MODE_REGISTRY` — the registry contains only `sar_longflat`
   and `sar_tight`, both long/flat. The `sar_ls` text is stale; do not
   implement a short leg.

## 13. Pseudocode

```
INPUT: daily SPY OHLC (turtle_etf_ohlc.parquet or reconstructed from closes);
       daily closes panel for returns (taa_prices.csv or passed panel)
sar = WilderSAR(high, low, close, af_start, af_step, af_max)   # §4
w_sig[t] = 1.0 if sar[t] < close[t] else 0.0      # NaN where sar NaN
B = decision-aligned daily weights: B[SPY]=w_sig, B[BIL]=1-w_sig
drop leading rows before first valid signal
runner: rets(d) = (B.shift(1) * (X-1)).sum(axis=1)   # T+1 execution
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel` — the runner's
default (trim to the common valid period, `dropna(how="any")`) would
apply to the panel it is handed. **However, the contract is effectively
moot:** `run()` ignores the passed panel entirely and loads its own
data (`turtle_etf_ohlc.parquet` for the signal, `taa_prices.csv` for
returns). Note it does not set `SELF_LOADING = True` despite
self-loading — a future runner change that routes on that flag would
need to account for this file.

## 15. Notes for builders

- `DATA_SOURCES`: yahoo `[SPY, BIL]`; parquet
  `[turtle_etf_ohlc.parquet]`; csv `[parabolicsar_validation_20261012.csv,
  taa_prices.csv]`.
- `PRICE_TYPE = "absolute"`. `investable` is set to `[SPY, BIL]` after
  `_compute_weights`.
- The `_ohlc_from_closes` fallback path (tests) reconstructs OHLC from
  closes; SAR values from that path are approximations of the
  parquet-OHLC path.
