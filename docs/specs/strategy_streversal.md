# Implementation Spec — Short-Term Reversal (Jegadeesh 1990 / Lehmann 1990)

**File:** `strategy_streversal.py` (class `ShortTermReversal`; also aliased
registry name `MODE_REGISTRY = STREVERSAL_MODE_REGISTRY`)
**Source:** Narasimhan Jegadeesh (1990), "Evidence of Predictable Behavior of
Security Returns", *Journal of Finance* 45(3) (weekly reversal, 1934-1987
NYSE/AMEX); Bruce N. Lehmann (1990), "Fads, Martingales, and Market
Efficiency", *QJE* 105(1) (contrarian arbitrage portfolios, 1962-1985).
**Replication status:** LABELED RECONSTRUCTION — the papers used CRSP
all-stocks; we use S&P 500 PIT members 2015-2026, decile sorts,
weekly/monthly cadence. Our large-cap universe is the deliberately hard
version of the test (the papers' profits were strongest in small stocks).
**Spec scope:** all 5 modes. The strategy self-loads its own OHLCV panel via
`stock_pit.load_ohlcv()` and runs an honest next-open execution engine with
transaction costs (`stock_pit.execute_next_open`, `GAMMA` = 2bp
half-turnover).

## 1. Modes (5)

| Mode | formation_days | freq | Long leg | Short leg |
|---|---|---|---|---|
| `weekly_ls` | 5 | weekly | bottom decile (0.5 gross) | top decile (-0.5 gross) |
| `weekly_longonly` | 5 | weekly | bottom decile (1.0) | none |
| `monthly_ls` | 21 | monthly | bottom decile (0.5 gross) | top decile (-0.5 gross) |
| `monthly_longonly` | 21 | monthly | bottom decile (1.0) | none — short-leg capital parked in BIL |
| `monthly_reframed` | 21 | monthly | bottom decile (0.5 gross, every month) | top decile (-0.5 gross) ONLY when the SPY 6m momentum gate is open |

Registry fields per mode: `label`, `tickers = {"cash": "BIL"}`,
`index = "sp500"`, `formation_days`, `freq`, `long_only` (False / True /
"gated"). `DATA_SOURCES`: yahoo = [BIL, SPY]; csv =
[streversal_validation.csv, taa_prices.csv].

## 2. Universe and roles

No static per-algorithm stock tickers. The sort universe at each signal date
T = **PIT S&P 500 members on T** via `data.investable_universe.members_on`
(no survivorship bias). Only members with a full formation window of valid
closes are eligible; if fewer than 100 eligible names, the signal is skipped
(too thin for deciles).

Role map: `cash = BIL` (used only by `monthly_longonly`, where the short-leg
notional is parked in BIL per the registry label; in the code's L/S book the
long-only mode assigns losers weight `1.0/len(losers)`). `SPY` appears in
`DATA_SOURCES["yahoo"]` and `taa_prices.csv` supplies SPY daily closes for the
reframed mode's momentum gate.

## 3. Data inputs and point-in-time timing

- **Prices:** self-loaded via `stock_pit.load_ohlcv()` — the runner's frame
  is ignored (`run(S=None)` takes no panel). Daily closes AND opens
  (opens are needed for the honest engine).
- **SPY for the gate:** `data/taa_prices.csv` daily closes (weekdays only).
- **Signal dates:** last TRADING day of each week / calendar month —
  `s.groupby(s.dt.to_period("W"/"M")).tail(1)`, sorted unique. (The code
  explicitly avoids `resample`, which can land on non-trading days.)
- **Formation return:** close(T) / close(T - f) - 1 over the f-trading-day
  window, measured close-to-close ending at the signal date. NO skip-day
  (the papers test with/without; our choice).

## 4. Signal computation (per signal date T)

1. If position index i < f (no full formation window): skip (warmup).
2. Eligible = PIT members on T with no NaN in `closes[i-f : i+1]`.
   If len(eligible) < 100: skip.
3. Formation return per eligible ticker; sort ascending. Decile size
   `d = max(1, n // 10)`; losers = bottom d, winners = top d.
   (Sort ties: pandas `sort_values` default — NOT quicksort-guaranteed;
   follow the code's `sort_values()` behavior.)
4. **Momentum gate (reframed mode only):** `_momentum_gate(dates)` — SPY
   trailing 6-month return at T = `SPY(T)/SPY(T-126 trading days) - 1`;
   short leg ON iff return <= +15% (PIT: evaluated from `taa_prices.csv`
   history through T). If the gate has no history, defaults to ON (True).
   Long-losers leg identical to `monthly_ls` every month; when the gate is
   off, the short notional sits in implicit cash.
5. Signal-date target weights (rows of B_sig):
   - L/S: `+0.5/len(losers)` on losers, `-0.5/len(winners)` on winners
     (0.5/0.5 gross, dollar-neutral, daily-reset book).
   - long_only: `1.0/len(losers)` on losers.
   - gated with gate off: `0.5/len(losers)` on losers.
   - Skipped (all-zero) signal rows are DROPPED (`B = B.loc[B.abs().sum(axis=1)
     > 1e-12]`) — never trade to cash by accident.

## 5. Execution engine (the honest engine)

`run()` calls `sp.execute_next_open(closes, opens, B_sig, gamma=GAMMA)`:
- **Execution at the next trading day's OPEN** (not close-to-close).
- **2bp half-turnover cost** (GAMMA) on each rebalance; no short rebate, no
  borrow fee modeled.
- The engine returns net equity (`self._eq_net`) and daily turnover
  (`self._turnover`); the `AlgoResult` B/X frames are the gross
  close-to-close approximation (`res.execution = "open"` is stamped on the
  result).
- **Runner accounting (fill-aware X, fixed 2026-11-14, #177 pattern):**
  the returned `X_d` now encodes the EXACT honest daily return on every
  day, so the runner's `(B.shift(1)*(X-1))` reproduces `res.equity_net`
  to machine precision (verified all five modes: max |daily-return diff|
  ≤ 6.3e-17, terminal-wealth ratio 1.0000, `n_cash_mismatch_days = 0`).
  The L/S modes are dollar-neutral (sum w = 0 every day), so a uniform X
  cannot encode a nonzero return there; zero-net days use the
  minimum-norm encoding `X_i = 1 + R*w_i/||w||^2` (exact by construction).
  The B/X frames are now sliced to `eq_net.index` (first traded day).

Observed (docstring): true next-open execution beats the shifted
close-to-close approximation by ~1-1.4pp/yr GROSS (`weekly_ls` 4.75% vs 3.33%
at zero cost) — the reversal payoff concentrates around the open (last week's
losers keep sliding into Monday's open, then bounce intraday). Headline
numbers use the honest (net) engine. The returned AlgoResult B frame is
trimmed to the first signaled day (no zero-filling through the warmup).

## 6. Rebalance schedule

- **Frequency:** weekly (every Friday-close signal) or monthly (month-end
  signal), fully rebalanced each signal date whether or not picks changed.
- Weekly modes churn the whole ~100-name book every 5 trading days —
  turnover is the strategy's binding constraint (see Section 7; the docstring
  reports annual turnover and cost drag per mode in `main()`).

## 7. Warmup and panel contract

- Constructor: `min_history_months=3` (base default); effective warmup = a full
  formation window (5 or 21 trading days) before the first signal.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`
  and effectively IGNORES the runner's panel — `run()` self-loads OHLCV via
  `stock_pit.load_ohlcv()` (the runner's default pre-trim is moot). The B/X
  frames returned are trimmed to the first signaled day internally.

## 8. Reference results (for validation, not for fitting)

No per-mode headline table in the docstring — run `main()` to regenerate;
results are written to `data/streversal_validation.csv` (NET: CAGR/Sharpe/
MaxDD, GROSS: CAGR, cost drag in pp, annualized turnover, rebalance count,
avg names/signal, window).

Measured reference points quoted in the docstring (2015-01 -> 2026-10, net of
2bp costs, next-open execution, PIT):

- `weekly_ls` gross: 4.75% vs 3.33% close-to-close approximation (execution
  note; zero-cost gross).
- Re-measured 2026-11-14 (data through 2026-10-09, honest net engine;
  runner path now reproduces these exactly — fill-aware X fix, §5):
  `weekly_ls` 3.82%/0.40/−31.37%, `weekly_longonly` 14.72%/0.67/−58.85%,
  `monthly_ls` −0.72%/−0.02/−32.44%, `monthly_longonly` 8.99%/0.47/−51.33%,
  `monthly_reframed` 3.03%/0.31/−29.49%. Before the fix the runner read
  3.23%, 13.61%, −0.41%, 9.29%, 1.81% respectively — the docstring's
  ~1–1.4pp/yr gap is closed on all five modes.
- Drawdown anatomy (observed, net): COVID crash `weekly_ls` peak 2019-08-06
  -> trough 2020-03-18 (-31.4%), recovered 2020-04-28; `weekly_longonly`
  COVID peak 2020-01-16 -> trough 2020-03-18 (-58.8%), recovered 2020-06-08
  (the long-only leg is a crash-magnifier); 2015-16 grind `weekly_ls` peak
  2015-11-18 -> trough 2016-07-06 (-12.4%), recovered 2018-10-04 (weekly
  churn bled through false snap-backs).

Expect results FAR weaker than the papers' (small-stock phenomenon) and
possibly negative net of weekly churn — "the turnover section is the point
of this build."

## 9. Known deviations / ambiguities

1. S&P 500 large-cap 2015+ instead of CRSP all-stocks 1934-1987 (deliberate).
2. Decile sorts instead of Lehmann's arbitrage-portfolio weights.
3. No skip-day in formation (our choice; papers test both).
4. No bid-ask spread / market-impact costs beyond the repo-standard 2bp
   half-turnover charge; costs bite THIS strategy hardest (see turnover
   report). No short rebate, no borrow fee.
5. `monthly_reframed` (our addition, Oct 2026, approach B): short leg gated
   on SPY trailing 6m <= +15% at the signal date — shorts bleed most in
   runaway momentum regimes.
6. **FLAG — monthly_longonly cash:** the registry label says "short-leg
   capital parked in BIL", but the code assigns `1.0/len(losers)` to losers
   and never writes a BIL column (BIL is not a column of B_sig — the frame
   only spans stock tickers). Per the conflict rule, follow the CODE: the
   mode is 100%-in-losers with no explicit cash leg (the "BIL" is implicit
   uninvested notional). The label overstates the construction.
7. Sort-tie behavior for the decile cut (`sort_values()` default kind) is not
   pinned by the code — decile membership at exact ties is pandas-version
   dependent. Flagged for the builder (use a deterministic tie-break when
   reimplementing).

## 10. Pseudocode

```
INPUT: self-loaded daily closes + opens (stock_pit.load_ohlcv()); SPY closes (taa_prices.csv)
for each signal date T (last trading day of week/month):
    if T has < f prior trading days: skip
    members = PIT S&P 500 members on T
    elig = members with full f-day close window; if len(elig) < 100: skip
    fret = close(T)/close(T-f) - 1 per eligible
    losers = bottom decile; winners = top decile
    if mode == gated and SPY_6m(T) > 15%: short_off = True
    B_sig[T, losers] = 0.5/len(losers) (or 1.0/len for long_only)
    B_sig[T, winners] = -0.5/len(winners)   # L/S modes, gate open
# drop all-zero signal rows
# HONEST ENGINE: execute each signal at T+1 open, 2bp half-turnover cost
# AlgoResult B/X: gross close-to-close approximation, trimmed to first signal
```
