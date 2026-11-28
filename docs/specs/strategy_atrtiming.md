# Implementation Spec — ATR Volatility Timing (TradeIntel 2026)

**File:** `strategy_atrtiming.py` (class `ATRTiming`)
**Source:** TradeIntel (Substack), "ATR backtests on SPY and QQQ worth a look"
(2026-10-03); saved at `docs/literature/web/atrtiming-tradeintelligent/paper-page.pdf`.
**Replication status:** rule-replicated from the article text (NOT verified
replication of their numbers — the article's own backtest figures appear only as
chart images). Documented NEGATIVE validation of the article's headline claim
(see §11).
**Spec scope:** both modes in `ATRTIMING_MODE_REGISTRY`. Note: the file defines
**no** `MODE_REGISTRY` alias — the runner's `registry_for_class` matches
`ATRTIMING_MODE_REGISTRY` via the `from_registry` source/probe.

## 1. Modes

| Mode | `risky` | `cash` | Timed asset |
|---|---|---|---|
| `atrtiming_spy` | `SPY` | `BIL` | S&P 500 |
| `atrtiming_qqq` | `QQQ` | `BIL` | Nasdaq-100 |

Constants (module-level, overridable via constructor kwargs): `ATR_PERIOD = 14`
(Wilder's smoothing — the article gives no number; standard default),
`REF_N = 50` ("its own recent average" = 50-day SMA of ATR(14)),
`CONFIRM_DAYS = 5` (enter after ATR above its average for 5 straight days).
Declared `min_history_days = 50 + 14 + 10 = 74`.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Meaning |
|---|---|---|
| `risky` | `SPY` / `QQQ` | Timed index (per mode) |
| `cash` | `BIL` | T-bill leg when flat |
| (fallback) | `SHY` | Cash fallback pre-2007-05 (BIL inception); 0% (implicit) pre-2002-07 |

DATA_SOURCES: yahoo `[BIL, QQQ, SHY, SPY]`; parquet `[substack_ohlc.parquet,
turtle_etf_ohlc.parquet]`; csv `[taa_prices.csv]`. `required_tickers()` returns
`[risky, BIL, SHY]`.

## 3. Data inputs and point-in-time timing

- **OHLC (self-loaded):** `_load_ohlc_ticker(t)` reads `High/Low/Close` for the
  timed ticker from `substack_ohlc.parquet` (columns `High_<t>` etc.), falling
  back to `turtle_etf_ohlc.parquet` (`(ticker, field)` MultiIndex) if absent.
- **Cash (self-loaded):** `taa_prices.csv` columns BIL, SHY, forward-filled.
- **Index:** `idx` = intersection of the OHLC and cash indexes, restricted to
  **trading days with real quotes** (`cl.notna()`).
- The runner panel `S` is **ignored** (`run(S=None)` signature) — the strategy
  is fully self-loading.
- All indicators are causal (Wilder ewm, rolling means); no lookahead.

## 4. Signal computation (per day d)

1. **True range:** `TR = max(High − Low, |High − prevClose|, |Low − prevClose|)`.
2. **Wilder ATR(14):** `TR.ewm(alpha = 1/14, min_periods=14, adjust=False).mean()`.
3. **Reference:** `ref = ATR.rolling(50).mean()` (50-day SMA of ATR).
4. `elevated = (ATR > ref)` — strict.
5. **Entry:** `consec = elevated.rolling(5).sum()`; `enter = (consec == 5)` —
   ATR strictly above its 50-day average for **5 consecutive trading days**
   (through today).
6. **Exit:** `exit_ = (ATR < ref)` — ATR falls back below its average
   ("range starts to compress") — strict.
7. **State machine:** start flat. `if not in_pos and enter[d]` → enter
   (`n_trades += 1`, hold counter reset). `elif in_pos and exit_[d]` → exit
   (hold length recorded). `long[d] = in_pos`. ATR == ref is neither elevated
   nor an exit (strict comparisons both ways).

## 5. Portfolio construction (per day d)

Daily weight frame over `[risky, BIL, SHY]`:

- `long[d]` True → 100% `risky`.
- `long[d]` False → 100% BIL if BIL has a valid price that day, else 100% SHY.
- Frame trimmed to start at `first_sig` = first non-NaN `ref` date.

Weights always sum to 1.0 (single 100% sleeve). Trade count, average hold
(days), and exposure fraction are recorded as result diagnostics
(`res.n_trades`, `res.avg_hold`, `res.exposure`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Elevated | strict `ATR > ref`; `ATR == ref` → not elevated |
| Exit | strict `ATR < ref`; `ATR == ref` → no exit |
| Entry | exactly 5 consecutive elevated days (`rolling(5).sum() == 5`) |

## 7. Gates/filters

None — the article's optional VIX-filter layer is explicitly NOT implemented
(mentioned as an add-on, not the core rule).

## 8. Warmup, validity, and start of track record

- **Warmup:** 14 (Wilder seed) + 50 (reference SMA) + 5 (confirmation); the
  weight frame starts at the first non-NaN `ref`.
- **Validity:** signals require real quotes on the timed asset; cash leg falls
  back BIL → SHY → implicit 0%.
- **Track record start:** `first_sig`; reference starts 1993-04-29 (SPY) /
  1999-06-08 (QQQ).
- **Panel contract (Oct 18, 2026):** SELF-LOADING — `run()` ignores the runner
  panel and self-loads OHLC + cash; the runner's pre-trim is irrelevant to this
  strategy. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily (state machine evaluated daily; trades only on
  enter/exit transitions).
- **Signal → execution:** `W` holds **decision-date** weights; the runner's
  `B.shift(1)` executes next day (Convention A). `X_d` = daily gross returns
  for `[risky, BIL, SHY]` from the self-loaded closes.

## 10. Worked example

SPY (illustrative): ATR(14) crosses above its 50-day average on Mon and stays
above Tue–Fri → `consec == 5` on Friday → enter at Friday's close (position
effective Monday). The position is held while ATR ≥ its average. Three weeks
later ATR dips below the average → `exit_` fires → flat into BIL at that day's
close (effective next day). The article's "5-day wait" means the strategy buys
the stabilization after the shock, not the panic itself.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by File).
OURS (gross, daily, next-day):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `atrtiming_spy` | 1993-04-29 → 2026-10-13 | 4.70% | 0.33 | −39.97% |
| `atrtiming_qqq` | 1999-06-08 → 2026-10-13 | 3.26% | 0.18 | −46.93% |

Standalone diagnostics (file docstring): SPY 124 trades / 27d avg hold / 39%
exposure; QQQ 114 trades. Crash diagnostic (our 10%+ SPY peak-to-trough episodes
since 1994): 15 episodes — clearly caught (held >50% and lost >2%) in 8,
partially exposed in 3 more, avoided 4. The article's headline (85 trades,
~3-month avg hold, caught in only 3 of 14 crashes) does NOT replicate with the
rule as stated — kept as a documented negative; the stated rule ENTERS after
volatility spikes, so it is long INTO unfolding crashes by design.

## 12. Known deviations from the paper

1. ATR(14) and the 50-day reference average are OUR documented defaults — the
   article specifies neither.
2. The article's optional VIX filter layer is not implemented.
3. Sensitivity (documented Oct 14, 2026): 100d/200d reference → 107/92 trades
   (closer to 85) but WORSE crash avoidance (9–12 of 15 caught); slower exits
   → 53–81 trades / 53–108d holds but 13–15 of 15 crashes caught.

## 13. Pseudocode

```
INPUT: self-loaded OHLC for risky t; self-loaded BIL/SHY closes
idx = intersection of OHLC and cash indexes, cl.notna() only
TR = max(H-L, |H-prevC|, |L-prevC|)
ATR = TR.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
ref = ATR.rolling(50).mean()
elevated = ATR > ref
enter = (elevated.rolling(5).sum() == 5)
exit_ = ATR < ref
first_sig = first non-NaN ref date
in_pos = False
for each day d in idx:
    if not in_pos and enter[d]: in_pos = True; n_trades += 1
    elif in_pos and exit_[d]: in_pos = False
    long[d] = in_pos
W[risky] = 1 where long else 0
W[BIL] = 1 where (not long and BIL valid) else 0
W[SHY] = 1 where (not long and BIL invalid) else 0
W = W.loc[first_sig:]
# B = decision-date weights; runner shift(1) executes next day
```
