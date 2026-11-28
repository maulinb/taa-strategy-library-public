# Implementation Spec — Shooting Star Bearish-Reversal System (SPY)

**File:** `strategy_shootingstar.py` (class `ShootingStar`)
**Source:** je-suis-tm/quant-trading, "Shooting Star backtest.py"
(https://github.com/je-suis-tm/quant-trading), 2018. Implements the classic
shooting-star candlestick pattern per Investopedia: small real body near the
day's low, long upper wick (≥ 2x body), little/no lower wick, appearing
after an uptrend = bearish reversal.
**Replication status:** LABELED RECONSTRUCTION — faithful port of the
pattern logic to the library's framework with next-open execution and a BIL
cash leg. No published CAGR/Sharpe to validate against.
**Spec scope:** both registry modes (`star_short`, `star_defensive`).

## 1. Modes

| Mode | Rule | Parameters |
|---|---|---|
| `star_short` | −100% SPY (short) for 7 days after a CONFIRMED shooting star; +100% SPY otherwise | hold_days=7 |
| `star_defensive` | 100% SPY normally; 100% BIL for 7 days after a confirmed shooting star | hold_days=7 |

Registry `tickers`: {equity: SPY, cash: BIL} for both modes.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| `equity` | `SPY` | pattern detection + position leg |
| `cash` | `BIL` | defensive leg (`star_defensive`); short-proceeds leg (`star_short`: 2.0 weight when short, so weights sum to 1.0) |

Pattern detection requires daily OHLC: `data/turtle_etf_ohlc.parquet`
(via `ensure_cache`); returns computed from closes in `data/taa_prices.csv`.
DATA_SOURCES declares yahoo: ["BIL", "SPY"], parquet:
["turtle_etf_ohlc.parquet"], csv: ["shootingstar_validation_20261012.csv",
"taa_prices.csv"].

## 3. Data inputs and point-in-time timing

- **Pattern bars:** SPY daily OHLC from `data/turtle_etf_ohlc.parquet`
  (extracted via `taa_common.ohlc._ticker_ohlc(df, "SPY")`).
- **Returns:** daily closes for SPY/BIL from `data/taa_prices.csv`
  (or the passed `prices_daily` — see the critical caveat in §9).
- All pattern conditions at bar t use data ≤ t (no lookahead).

## 4. Signal computation (per daily close t)

### Pattern detection (`_detect_pattern`, all at bar t)

Let O/H/L/C = open/high/low/close at t; body = |O − C|;
upper_wick = H − max(O,C); lower_wick = min(O,C) − L.

1. **Red body:** O ≥ C AND body > 0.
2. **Long upper wick:** upper_wick ≥ 2.0 × body (stricter than the common
   "long upper shadow" heuristic — this 8-condition codification is
   je-suis-tm's).
3. **Small lower wick:** lower_wick ≤ body.
4. **Uptrend:** C > 20-day SMA of closes (RELAXED from the original's rigid
   2-consecutive-up-days — the file notes the author found the strict
   definition fires too rarely to be useful).

### Confirmation (known at close t)

`confirmed[t] = pattern[t−1] AND H[t] ≤ H[t−1] AND C[t] ≤ C[t−1]`
(the next day's high ≤ pattern day's high AND next day's close ≤ pattern
day's close — verifies sellers remain in control).

Timeline vs the pattern day p: pattern detected at close p; confirmation
known at close p+1; position enters at open p+2 (see §8).

### Hold window

`hold[t] = (confirmed.rolling(hold_days=7, min_periods=1).max() > 0)` —
active iff a confirmation fired within the trailing 7 calendar bars
(including t). No trailing shift: B is decision-date weights (Convention A;
fixed Oct 13 2026 — was delayed 2 days past the intended entry by a double
shift).

### Weights

- `star_short`: w = −1.0 when hold (short), +1.0 otherwise.
  B[SPY] = w; B[BIL] = 2.0 when w < 0 else 0.0 (short proceeds sit in cash;
  weights sum to 1.0). Long: +1.0 / 0.0.
- `star_defensive`: w = 1.0 normally, 0.0 when hold.
  B[SPY] = w; B[BIL] = 1.0 − w.
- **Warmup:** `w.iloc[:60] = NaN` (60 trading days for stable pattern
  detection); the record starts at the first non-NaN date.
  Note: the constructor also declares `min_history_months=12`, but the
  binding warmup in code is the 60-day NaN prefix (flagged in §11).

## 5. Portfolio construction

`run_daily_direct(prices_daily=None, initial_wealth=1.0)`:
- Builds B and the OHLC frame in `_compute_weights`; raises `RuntimeError`
  if no valid weights.
- `rets` = daily gross returns of SPY/BIL on B's index
  (`pct_change().add(1.0).fillna(1.0)`).
- Returns `AlgoResult(rets, B, initial_wealth)`; `res.mode` set.
- `run(S)` calls `self.run_daily_direct(None)` — S is ignored.
- **No turnover cost charged in-code** (pattern fires ~76 times in 23
  years, 0.9% of days — turnover is negligible by construction).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule (code) |
|---|---|
| Body color | `O ≥ C` (doji-like O == C excluded by body > 0) |
| Upper wick | `≥ 2.0 × body` (strict) |
| Lower wick | `≤ body` |
| Uptrend | Strict `C > SMA20` |
| Confirmation | Strict `≤` on both next-day high and close vs pattern day |
| Hold | Trailing 7-bar rolling max of confirmed > 0 |

## 7. Warmup, validity, and start of track record

- Code warmup: first 60 trading days NaN'd; record starts at the first
  non-NaN weight date (~3 months into the OHLC history).
- Constructor declares `min_history_months=12` (not the binding constraint
  in practice — flag in §11).

## 8. Rebalance schedule and execution timing

- **Event-driven, not calendar:** positions change only when a confirmed
  pattern fires (rare: ~76 events in 23 years) plus the 7-day hold expiry.
- **Execution:** Convention A decision-date weights; the runner's single
  `B.shift(1)` applies the one-day lag. Pattern day p → confirmed at close
  p+1 → B[p+1] active → effective p+2 (matches the docstring's "detect at
  close t, confirm at close t+1, enter at open t+2").
- Deviations from the original: next-open execution throughout (the
  original used `shift(−1)` confirmation conditions — lookahead); fixed
  7-day hold instead of the original's intraday ±5% stop loop; BIL cash leg;
  SPY only (original: single stock VOD.L).

## 9. Panel contract

- The strategy does NOT override `Algo.prepare_panel`. `run(S)` ignores S
  and `run_daily_direct(None)` self-loads OHLC + closes via `ensure_cache`
  — the runner's panel contract is **moot** for the library run path.
- **CRITICAL CAVEAT (follow the code):** if `run_daily_direct` IS passed a
  `prices_daily` panel, it derives OHLC as open = high = low = close, so
  body = 0 everywhere and the pattern can NEVER fire (`cond_body` requires
  body > 0). In that path `star_short` degenerates to permanent +100% SPY
  and `star_defensive` to permanent 100% SPY. Any reimplementation or
  runner integration must call the self-loading path (OHLC from the
  parquet) for the strategy to function at all.

## 10. Reference results (for validation, not for fitting)

Docstring (DRAWDOWN ANATOMY, from the validation run):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `star_short` | 9.62% | 0.538 | −57.66% |
| `star_defensive` | 9.79% | 0.552 | −56.41% |

**STALE-DATA WARNING (from the file itself):** "FIX Oct 13 2026: B converted
to Convention A (decision-date weights; was delayed 2 days past the intended
entry by a double shift) — **re-run pending; pre-fix CSV numbers are
stale.**" The figures above are the pre-fix numbers. **Do not quote them as
current — re-run before quoting.** Validation CSV:
`data/shootingstar_validation_20261012.csv` (pre-fix).

Docstring lesson: candlestick patterns on a broad index are too rare and
noisy to time (76 fires in 23 years, 0.9% of days) — essentially SPY
buy-and-hold with occasional overlays; the short leg adds volatility
without clear benefit.

## 11. Known deviations and ambiguity flags

1. **Stale reference numbers** (§10) — re-run pending after the Oct 13
   Convention-A fix.
2. **prices_daily degeneracy** (§9) — passing closes instead of OHLC
   silently disables the strategy. The library path (`run()` →
   `run_daily_direct(None)`) is safe.
3. **Warmup inconsistency:** `min_history_months=12` declared, but the
   binding warmup is the 60-trading-day NaN prefix. Follow the code.
4. **Uptrend relaxation:** close > 20-day SMA replaces the original's
   rigid 2-consecutive-up-days (documented in code; the strict version
   fired too rarely).
5. Original's intraday ±5% stops dropped; fixed 7-day hold kept.

## 12. Pseudocode

```
INPUT: daily OHLC for SPY (turtle_etf_ohlc.parquet); daily closes SPY, BIL
for each bar t (t >= 60):
    body = |O(t)-C(t)|; uw = H(t)-max(O,C); lw = min(O,C)-L(t)
    pattern(t) = (O>=C and body>0) and (uw >= 2*body) and (lw <= body) and (C > SMA20(t))
    confirmed(t) = pattern(t-1) and H(t)<=H(t-1) and C(t)<=C(t-1)
    hold(t) = any confirmed in [t-6, t]
    star_short:     B(t) = (-1.0 SPY, 2.0 BIL) if hold else (+1.0 SPY, 0 BIL)
    star_defensive: B(t) = (0 SPY, 1.0 BIL)    if hold else (+1.0 SPY, 0 BIL)
first 60 bars: NaN (warmup); start record at first valid
runner applies B.shift(1) -> effective entry at open p+2 vs pattern day p
```
