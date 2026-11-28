# Implementation Spec — TTM Squeeze volatility-breakout system (LazyBear reconstruction)

**File:** `strategy_ttmsqueeze.py` (class `TTMSqueeze`)
**Source:** John Carter, "Mastering the Trade" (Chapter 11), TTM Squeeze;
LazyBear's "Squeeze Momentum Indicator" on TradingView (Pine Script) —
the SQZMOM_LB strategy variant defines the entry/exit rules used here.
**Replication status:** LABELED RECONSTRUCTION — faithful port of the
squeeze-detection + momentum logic with next-open execution and a BIL
cash leg. No single published CAGR/Sharpe to validate against (many
vendor-specific backtests exist, none canonical).
**Spec scope:** the `TTMSqueeze` class and both registry modes.

## 1. Modes

| Mode | Direction | Ticker roles |
|---|---|---|
| `squeeze_long` | Long-only: enter on squeeze fire with positive momentum | `equity=SPY`, `cash=BIL` |
| `squeeze_both` | Long+short: enter on squeeze fire in the momentum direction | `equity=SPY`, `cash=BIL` |

Both modes share identical signal logic; they differ only in
`allow_short` (False/True).

## 2. Universe (exact tickers and roles)

- `equity` = **SPY** — the only traded risk asset.
- `cash` = **BIL** — the cash leg held when flat (and the funding leg
  for shorts, §5).

The OHLC signal panel is `data/turtle_etf_ohlc.parquet` (via
`ensure_cache`), filtered to the equity ticker by
`taa_common.ohlc._ticker_ohlc` (extracts Open/High/Low/Close from the
(ticker, field) MultiIndex, drops NaN rows, sorts). BIL daily closes
come from `data/taa_prices.csv`. If the runner passes a closes-only
`prices_daily` panel instead, OHLC is derived with O=H=L=C (see §7).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (BIL from `taa_prices.csv`); OHLC for SPY
  from `turtle_etf_ohlc.parquet` when run standalone (`main()` /
  `run_daily_direct(None)`).
- All indicators are causal: Bollinger/Keltner bands, ATR and the
  momentum slope use only data through day t (rolling windows ending
  at t). The squeeze state at t is known at t's close.
- **CODE-QUIRK — effective execution is T+2, not T+1:** the position
  loop evaluates the signal at bar `k−1` (`fired.iloc[k-1]`,
  `mom.iloc[k-1]`) but records the resulting position in `w.iloc[k]`
  (§4). Under the library-wide Convention A (`AlgoResult` applies
  `B.shift(1)` internally — B[t] = weights decided at close t, earning
  returns over (t, t+1]), the position decided from close-(k−1)
  information is held over (k, k+1]. So a squeeze that fires at close
  t is entered at the **open of t+2**, and an exit signaled at close t
  takes effect at the open of t+2. The in-code comment ("enter at open
  k") describes the position series as if no runner shift applied; the
  measured track record (`main()` → `res.equity`) reflects the T+2
  behavior. A builder replicating the *documented* "next-open"
  behavior would record the k−1 signal in B at k−1.

## 4. Signal computation (per bar k)

Constants: `BB_LEN=20`, `BB_MULT=2.0`, `KC_LEN=20`, `KC_MULT=1.5`,
`ATR_LEN=10`, `MOM_LEN=12`, `MAX_HOLD=20`.

- `basis` = 20-day rolling mean of close; `sd` = 20-day rolling std of
  close; `bb_up = basis + 2.0*sd`, `bb_dn = basis − 2.0*sd`.
- ATR: 10-day simple moving average of true range, where
  `TR = max(H−L, |H − C_{t−1}|, |L − C_{t−1}|)` (Wilder's TR, SMA —
  not Wilder smoothing — here).
- `kc_mid` = 20-day rolling mean of close; `kc_up = kc_mid + 1.5*ATR`,
  `kc_dn = kc_mid − 1.5*ATR`.
- **Squeeze** at t: `(bb_up < kc_up) & (bb_dn > kc_dn)` — Bollinger
  Bands entirely inside Keltner Channels (strict inequalities).
- **Fired** at t: `(~squeeze_t) & squeeze_{t−1}` (NaN squeeze shifted
  treated as False) — the first bar out of the squeeze.
- **Momentum:** OLS slope of close over the trailing 12 bars
  (`_linreg_slope`: demeaned x = 0..11, slope = Σx·y/Σx²).

Position state machine (loop starts at k=1; signal inputs read at
k−1, position written at k):

1. Exit first: if long and (`mom_{k−1} < 0` or `hold >= 20`) → flat;
   if short and (`mom_{k−1} > 0` or `hold >= 20`) → flat.
2. Entry (only when flat): if `fired_{k−1}`: `mom_{k−1} > 0` → long
   (`pos=1`, `hold=0`); `mom_{k−1} < 0` **and** `allow_short` →
   short (`pos=−1`, `hold=0`). `mom == 0` → no entry (strict
   comparisons both ways). Long-only mode never shorts on negative
   momentum.
3. If `pos != 0`: `hold += 1` (so the entry bar counts as hold=1;
   the `hold >= 20` exit fires after 20 bars in the position series).
4. `w.iloc[k] = pos`.

Order of operations within a bar: exit checks run before entry
checks, so a bar can both exit (on flip/timeout) and re-enter (on a
fresh fire) — exit is evaluated first.

## 5. Portfolio construction

B has columns `[equity, cash]`:

- `B[equity] = w` (+1 long / −1 short / 0 flat).
- `B[cash] = 2.0` where `w < 0`, else `1.0 − |w|`.
  I.e. long → (1.0 SPY, 0.0 BIL); flat → (0.0 SPY, 1.0 BIL);
  **short → (−1.0 SPY, 2.0 BIL)** — net weight 1.0 but gross
  exposure 3.0 (short proceeds + collateral both earning the BIL
  leg). This is the code as-is; it is not normalized to gross 1.0.

Daily returns use `rets = px_close[cols].pct_change().add(1.0)` and
`AlgoResult`'s internal shift — no additional shifting in this file.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Squeeze band containment | Strict `<` / `>` (touching bands = no squeeze) |
| Entry momentum | Strict `> 0` long / `< 0` short; exactly 0 → no trade |
| Exit on momentum flip | Strict `< 0` (long) / `> 0` (short); exactly 0 → hold |
| Max hold | `hold >= 20` bars in the position series |
| Short cash funding | `cash = 2.0` when short (code as-is; gross 3.0) |

## 7. Warmup, validity, and start of track record

- `w.iloc[:60] = np.nan`, then the frame is trimmed to the first
  non-NaN row. The first 60 trading days of the OHLC panel emit no
  weights (covers BB_LEN=20 + ATR_LEN=10 + MOM_LEN=12 + the
  squeeze `shift(1)` with margin). If no valid row exists, raises
  `RuntimeError("TTMSqueeze: no valid weights.")`.
- `self.investable` is initialized to `[]` in `__init__` and only set
  to `[equity, cash]` at the end of `_compute_weights`.
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. `run(S)` ignores S entirely and
  calls `run_daily_direct(None)`, which self-loads
  `turtle_etf_ohlc.parquet` + `taa_prices.csv` via `ensure_cache`.
  The runner's price panel is therefore never used by this strategy
  (runner data deps are effectively bypassed).
- **Closes-only path:** when `prices_daily` is passed,
  O=H=L=C is derived from closes (per `taa_common.ohlc`'s documented
  "fixture mode" — pattern fidelity reduced). Note the derived true
  range is then `max(0, |C−C_{t−1}|, |C−C_{t−1}|)` = the absolute
  close-to-close change, so the squeeze can still fire; it is not
  degenerate, just less faithful.
- Class-level warmup parameter: `min_history_months=12`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** daily — the state machine is evaluated
  every bar; positions change only on fire/exit events.
- **Signal → execution:** signal information at close t is recorded
  in B at t+1 and, via Convention A, earns returns over (t+1, t+2]
  — effective **T+2** execution (§3 quirk). The docstring's "next-open
  execution" describes T+1; the code delivers T+2.
- Between events the position is held constant (the state machine
  carries `pos`/`hold` forward bar to bar).

## 9. Worked example

Suppose at close t: 20-day BB = [585, 615] on SPY while 20-day KC =
[580, 620] → squeeze true at t. At close t+1 the bands print BB =
[583, 617], KC = [582, 618] → squeeze false → `fired` true at t+1.
The 12-bar regression slope of close at t+1 is +0.85 (> 0).
- Bar k = t+2 in the loop reads `fired`/`mom` at k−1 = t+1 → enters
  long: `w[t+2] = 1`. Under Convention A this earns SPY returns over
  (t+2, t+3] — i.e. the t+1-close signal executes at the open of t+3
  in return terms (two trading days after the fire bar's close).
- The long is held until the 12-bar slope prints negative at some
  close s (exit recorded at s+1, effective s+2) or 20 bars elapse.

## 10. Reference results (for validation, not for fitting)

From the docstring's DRAWDOWN ANATOMY (`python3
strategy_ttmsqueeze.py`; per-mode CSV at
`data/ttmsqueeze_validation_20261012.csv`; figures reflect the
as-coded T+2 execution):

- `squeeze_long`: **0.76% CAGR / 0.151 Sharpe / −24.42% MaxDD**.
- `squeeze_both`: **−2.18% CAGR / −0.255 Sharpe / −69.05% MaxDD**
  (the short side is catastrophic — shorting volatility expansions
  on SPY fights the long-term uptrend).

Verdict in the docstring: documented honest negative — the TTM
Squeeze is a useful volatility-regime indicator but does not work as
a standalone directional system on daily SPY.

## 11. Known deviations from the source

1. Next-open (in code: T+2, §3) execution throughout; the original
   stays in the instrument rather than rotating to a cash leg.
2. BIL cash leg when flat (original has no cash leg).
3. SPY daily only.
4. Simplified momentum = 12-bar linear-regression slope of close
   (LazyBear's momentum is the linreg of a composite; direction
   agrees in the common case).
5. 20-bar max-hold cap as a safety exit (not in the classic version).

## 12. Pseudocode

```
INPUT: daily OHLC for SPY (turtle_etf_ohlc.parquet), daily BIL closes
for each bar k = 1..N-1:                       # signal inputs read at k-1
    compute BB(20,2.0), KC(20, 1.5*ATR10), squeeze, fired, mom12 at k-1
    if pos==1 and (mom[k-1] < 0 or hold >= 20): pos = 0
    elif pos==-1 and (mom[k-1] > 0 or hold >= 20): pos = 0
    if pos==0 and fired[k-1]:
        if mom[k-1] > 0: pos, hold = 1, 0
        elif mom[k-1] < 0 and allow_short: pos, hold = -1, 0
    if pos != 0: hold += 1
    w[k] = pos
w[:60] = NaN; trim to first valid row
B[SPY] = w;  B[BIL] = 2.0 where w<0 else 1.0 - |w|
# effective execution: signal at close t -> position in B at t+1 ->
#   returns over (t+1, t+2]  (T+2 quirk, §3)
daily portfolio return: r(d) = B_shifted(d) . (X(d) - 1)
```
