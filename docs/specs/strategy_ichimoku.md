# Implementation Spec — Ichimoku Cloud Trend System

**File:** `strategy_ichimoku.py` (class `Ichimoku`)
**Source:** Ichimoku Kinko Hyo (Gochi Hosoda, 1960s), as ported in
sakshamverma2030/algorithmic-trading-framework-in-crypto-python (2026).
Standard components: Tenkan-sen (9), Kijun-sen (26), Senkou Span A/B
(52), displacement 26.
**Replication status:** labeled reconstruction — standard Hosoda rules
ported to the library framework with Convention-A close execution and a BIL cash
leg. No published CAGR/Sharpe to validate against.
**Spec scope:** the `Ichimoku` class and its 2 registry modes
(`ichi_trend`, `ichi_full`).

## 1. Modes

| Mode | Entry | Exit |
|---|---|---|
| `ichi_trend` | 100% SPY when close > cloud top **and** Tenkan > Kijun; else 100% BIL | Same condition evaluated daily (binary, no memory) |
| `ichi_full` | Above + **Chikou confirmation**: close[t] > close[t−26] | Close < cloud bottom **or** Tenkan crosses below Kijun (state machine with memory) |

Both modes: `tickers = {"equity": "SPY", "cash": "BIL"}`;
parameters `tenkan=9, kijun=26, senkou_b=52, disp=26` (standard Hosoda
parameters from the 6-day trading week, kept as-is).

## 2. Universe (exact tickers and roles)

- `equity`: **SPY** — the only risk asset.
- `cash`: **BIL**.
- Indicator inputs need SPY **High/Low/Close** (midpoint-based lines,
  not close-only moving averages).

## 3. Data inputs and point-in-time timing

- **OHLC:** when `run_daily_direct(prices_daily)` receives closes,
  synthetic OHLC is built via `taa_common.ohlc._ohlc_from_closes`
  (check that helper for the exact High/Low synthesis before
  re-implementing — the signal lines depend on High/Low). **In the
  runner path, `run(S)` calls `run_daily_direct(None)` and ignores `S`
  entirely**, self-loading `data/turtle_etf_ohlc.parquet` (real SPY
  OHLC) for the signals and `data/taa_prices.csv` for the return
  series. The strategy is **functionally self-loading** (no
  `SELF_LOADING` flag is set, but the runner's panel never reaches the
  engine).
- **Panel contract (Oct 18, 2026):** effectively **self-loaded** — the
  runner's `prepare_panel` trim has no effect on this strategy's data
  path. Track-record start is set by indicator warmup (§7).

## 4. Signal computation (per daily bar t)

**Step 1 — lines (midpoint-based):**
- `tenkan(t)` = (highest High over 9 + lowest Low over 9) / 2
- `kijun(t)` = (highest High over 26 + lowest Low over 26) / 2
- `span_a(t)` = ((tenkan + kijun)/2) computed at t−26, shifted forward
  26 (`shift(disp)`) — i.e. the cloud "visible" at t is the span
  computed 26 days earlier. **Causal:** no future data.
- `span_b(t)` = ((highest High over 52 + lowest Low over 52)/2) at
  t−26, shifted forward 26.
- `cloud_top(t)` = max(span_a, span_b); `cloud_bot(t)` = min(span_a, span_b).
- `chikou_ok(t)` = `close(t) > close(t−26)` — causal 26-day momentum
  confirmation (the Chikou span plotted 26 days behind, evaluated as a
  comparison, never using future data).

**Step 2 — conditions:**
- `above_cloud(t)` = `close(t) > cloud_top(t)` — **strict**.
- `tk_bull(t)` = `tenkan(t) > kijun(t)` — **strict**.
- `tk_cross_down(t)` = `tenkan(t) < kijun(t)` AND
  `tenkan(t−1) ≥ kijun(t−1)` (cross defined with ≥ on the prior bar).

**Step 3 — positions:**
- `ichi_trend`: `w(t)` = 1.0 iff `above_cloud & tk_bull`, else 0.0 —
  memoryless, re-evaluated daily. Rows where `cloud_top` is NaN are set
  NaN and trimmed (§7).
- `ichi_full`: state machine with memory — from flat, enter (1.0) iff
  `above_cloud & tk_bull & chikou_ok`; while in position, exit (0.0)
  iff `close(t) < cloud_bot(t)` **or** `tk_cross_down(t)` — **strict**
  `<` on the cloud-bottom break. Note the asymmetry: entry requires
  close above the cloud *top*; exit fires on close below the cloud
  *bottom* (a full cloud traversal), or the TK cross down.

## 5. Portfolio construction

- Binary: 100% SPY or 100% BIL (never split, never short, never levered).
- `B[SPY] = w`, `B[BIL] = 1 − w`; rows before the first valid cloud
  value are trimmed (NaN, not zero).
- Repo Convention A: B[t] = position decided at close t; the runner
  applies the single execution shift (T+1). The Oct 2026 execution-timing
  fix removed the old internal `w.shift(1)` — the extra shift had been
  delaying every daily signal by one day.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Cloud position | Strict `>` for above-top; strict `<` for below-bottom exit |
| TK cross | Strict `<` now with `≥` on the prior bar |
| Chikou | Strict `close(t) > close(t−26)` |
| Cloud displacement | Causally shifted: spans computed at t−26, visible at t |
| Pre-warmup | NaN → rows trimmed (track record starts at first valid cloud) |

## 7. Warmup, validity, and start of track record

- The binding warmup is the cloud: Senkou B needs 52 bars plus the
  26-day forward displacement → the first valid cloud value is ~78
  trading days in. `min_history_months=12` in the constructor is
  conservative/nominal.
- `B` is trimmed to start at the first row with a non-NaN equity weight;
  the return series is aligned to `B.index`.

## 8. Rebalance schedule and execution timing

- **Event-driven daily:** `ichi_trend` re-evaluates the binary condition
  every day; `ichi_full` changes state only on its entry/exit triggers.
  No calendar rebalance.
- **Signal → execution:** B[t] decided at close t, effective T+1 via the
  runner's single shift (effective from the next trading day). No lookahead; the cloud
  displacement is handled causally (§4).

## 9. Costs

- **None modeled.** `ichi_trend` can flip daily in chop (whipsaw cost is
  real but unmodeled); `ichi_full`'s state machine trades less.

## 10. Reference results (for validation, not for fitting)

Per `data/ichimoku_validation_20261012.csv` (written by `__main__` with
the runner's B.shift(1) convention):

- `ichi_trend`: **5.52% CAGR / 0.605 Sharpe / −28.26% MaxDD**
- `ichi_full`: **5.87% / 0.613 / −30.41%**

Classic trend-system profile: gives up ~4pp CAGR vs buy-and-hold but
roughly halves the drawdown. The Chikou confirmation adds a small edge
over the basic TK+cloud rule (fewer false entries). Late to exit
waterfall declines (cloud displacement lags); whipsawed in 2015–16 chop.

## 11. Known deviations from the source port

1. **Convention-A close execution** (signals at close t, positions
   effective from the next trading day) instead of the port's assumed execution.
2. **BIL cash leg** (the port is a signal framework; cash handling is ours).
3. **SPY only.**
4. **Synthetic OHLC fallback** (`_ohlc_from_closes`) when closes are
   passed directly — the runner path uses the real OHLC parquet, so this
   only affects direct `run_daily_direct(px)` calls.
5. The Oct 2026 internal-shift removal (Convention A alignment).

## 12. Pseudocode

```
INPUT: SPY daily OHLC (self-loaded parquet in the runner path; synthetic OHLC from closes otherwise)
tenkan = (HH9 + LL9)/2;  kijun = (HH26 + LL26)/2
span_a = ((tenkan + kijun)/2).shift(26)          # cloud visible at t computed at t−26 (causal)
span_b = ((HH52 + LL52)/2).shift(26)
cloud_top = max(span_a, span_b);  cloud_bot = min(span_a, span_b)
chikou_ok = close > close.shift(26)
above = close > cloud_top;  tk_bull = tenkan > kijun
if mode == ichi_trend:
    w = 1.0 where (above & tk_bull) else 0.0     # memoryless, daily
else:  # ichi_full — state machine
    in_pos = False
    for each bar t in order:
        if not in_pos and above(t) and tk_bull(t) and chikou_ok(t): in_pos = True
        elif in_pos and (close(t) < cloud_bot(t) or TK-cross-down(t)): in_pos = False
        w(t) = 1.0 if in_pos else 0.0
trim rows with NaN cloud; B = {SPY: w, BIL: 1−w} as decided-at-close (runner applies T+1)
```
