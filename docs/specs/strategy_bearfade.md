# Implementation Spec — BearFade ("Trade the Fakes")

**File:** `strategy_bearfade.py` (class `BearFade`)
**Source:** ORIGINAL RESEARCH — Maulin's idea (2026-10-11): trade every
oversold bounce in bear markets with tight stops; accept a low win rate for
high payoff on winners. No paper; no published figures to validate against.
Component conventions: RSI(2) — Larry Connors & Cesar Alvarez, "Short Term
Trading Strategies That Work" (Wilder's RSI, 2-period); RSI(2) > 70 exit —
Connors' overbought convention; Bollinger %b — John Bollinger, "Bollinger on
Bollinger Bands" (2001).
**Replication status:** original research (not a replication).
**Spec scope:** all 60 registry modes.

## 1. Modes

60 modes = 5 entries × 4 exits × 3 sizes. Mode key =
`{entry}_{exit}_{int(size×100)}`, e.g. `rsi2vix_stoptarget_25`.

**Entries** (signal evaluated on day-t close; all require the bear filter):

| Entry key | Condition (day-t close) | Label |
|---|---|---|
| `rsi2` | RSI(2) < 10 (Wilder's RSI, 2-period, ewm alpha=1/2) | RSI(2)<10 |
| `downdays` | ≥ 5 consecutive down days (close < prior close) | 5+ consec down days |
| `ma10` | close > 8% below 10-day SMA, i.e. (SMA10 − close)/SMA10 > 0.08 | >8% below 10d MA |
| `rsi2vix` | RSI(2) < 10 AND VIX > 35 | RSI(2)<10 & VIX>35 |
| `boll` | Bollinger %b < 0 (close below 20-day 2-sigma lower band) | Bollinger %b<0 |

**Exits:**

| Exit key | Rule |
|---|---|
| `rsi70` | Exit when RSI(2) > 70 (computed on today's close → exit at NEXT open); 20-day max hold |
| `target12` | Exit at +12% profit target (intraday vs high/low); 20-day max hold; no stop |
| `firstdown` | Exit at close of first down day after entry (executed at next open); 20-day max hold |
| `stoptarget` | −5% stop-loss / +15% profit target (intraday vs high/low) / 20-trading-day max hold |

**Sizes:** 10%, 25%, 50% of portfolio per trade (fixed fractional).
One position at a time; new signals ignored while in a trade.

Fixed parameters: `RSI_PERIOD=2`, `RSI_OVERSOLD=10`, `RSI_OVERBOUGHT=70`,
`DRAWDOWN_FILTER=0.10`, `DRAWDOWN_LOOKBACK=252`, `CONSEC_DOWN_DAYS=5`,
`MA10_DEVIATION=0.08`, `VIX_PANIC=35`, `BOLL_PERIOD=20`, `BOLL_SIGMA=2`,
`STOP_PCT=0.05`, `TARGET_PCT=0.15`, `TARGET12_PCT=0.12`,
`MAX_HOLD_DAYS=20`, `TCOST_BPS=2.0` (half-turnover per leg).

## 2. Universe (exact tickers and roles)

- **Trade instrument:** `SPY` daily OHLC (self-loaded from
  `data/spy_ohlc_daily.parquet`, FMP, 1999→2026).
- **Panic filter:** VIX daily from `data/vix_cache.csv` (forward-filled to
  trading days).
- **Cash:** `TBILL` — a computed series, not a ticker: daily rate from FRED
  `TB3MS` (monthly, forward-filled, /252) via `data/fred_cache.csv`. Idle
  cash earns the T-bill rate on ALL days, including during trades (Nov 20,
  2026 cash-leg fix; previously cash held *during* a trade earned 0% —
  a zero-yield cash leg, fixed per the Nov 19 cash-leg principle).
- Registry `tickers = {"equity": "SPY", "cash": "TBILL"}`.

## 3. Data inputs & point-in-time timing

- SPY open/high/low/close daily; VIX daily; T-bill daily rate.
- All indicators are trailing (no lookahead): RSI(2) via Wilder's ewm on
  closes through t; consecutive-down-day run length via change-point
  groupby; SMA10/SMA20/std20 rolling through t; bear filter =
  `close / trailing-252d max − 1 < −0.10` (strict).
- Signal on day-t close → **enter at day-t+1 open** (no lookahead).

## 4. Signal computation (trade simulation engine)

Shared engine `_simulate` (for `stoptarget` / `target12` / `firstdown`) and
`_simulate_with_rsi_exit` (for `rsi70`). Walk day by day:

**Entry:** if flat and entry signal true on day i (and i+1 < n): enter at
open[i+1]; entry price = open × (1 + tc). Set stop = open × 0.95,
target = open × 1.15, target12 = open × 1.12. Jump to the entry day; exit
checks start that day. (Entry-day exits are possible: same-day stop-out.)

**Exits** (checked each day i in position; `days_held = i − entry_idx`):
- `stoptarget`: if low[i] ≤ stop → exit at stop (or at open[i] if open
  gapped below stop); elif high[i] ≥ target → exit at target (or at
  open[i] if gapped above). **If both hit the same day, the stop takes
  precedence** (conservative).
- `target12`: if high[i] ≥ target12 → exit at target12 (or open if gapped
  above).
- `firstdown`: if i > entry_idx and close[i] < close[i−1] → exit at
  open[i+1] (or close[i] if no next day).
- `rsi70`: if i > entry_idx and RSI(2)[i] > 70 → exit at open[i+1] (signal
  needs today's close, so same-day close exit would be lookahead).
- **Timeout (all exits):** if days_held ≥ 20 → exit at close[i].

Exit price is multiplied by (1 − tc); trade return =
exit_px/entry_px − 1. Only one position at a time; signals while in a trade
are ignored.

**Daily equity:** idle days earn the T-bill daily gross; active days earn
`1 + size × sleeve_day_return + (1 − size) × tbill_d`, where the sleeve
return is marked to close on interior days and uses the cost-inclusive
entry/exit prices on event days (see code for the exact event-day
accounting). The idle cash earns T-bill on active days too (Nov 20, 2026
cash-leg fix; previously the `(1 − size)` term was 0 on active days).

## 5. Portfolio construction (Convention-A B/X mapping)

`run_daily_direct()` maps simulated trades onto B/X so the runner reproduces
the simulated equity to machine precision:

- `B`: for each trade with entry day ei (decision made at close ei−1) and
  exit day xi, decision-date rows `[ei−1, xi−1]` carry
  `B["SPY"] = size`, `B["TBILL"] = 1 − size`. All other rows: SPY 0, TBILL 1.
- `X`: `X["SPY"]` = SPY close-to-close relatives, **except on active days
  [ei, xi]** where it is the strategy-realized PURE sleeve return backed
  out of the simulated equity: `1 + (strat_ret[d] − (1−size)×cash[d]) /
  size` (intraday stops/targets cannot be represented in close-to-close
  relatives). `X["TBILL"]` = 1 + T-bill daily rate on ALL days (Nov 20,
  2026 cash-leg fix; previously forced to 1.0 on active days).
- The runner's `B.shift(1)` applies the one-day execution lag. Runner
  return on an active day = `size×pure + (1−size)×cash` = `strat_ret`,
  so the runner reproduces the simulated equity to machine precision
  (verified ~1e-14 on one mode per exit type, Nov 20, 2026).

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| Stop and target hit same day | Stop wins (conservative) |
| Open gaps beyond stop/target | Exit at the open (slippage modeled) |
| Entry signal on the last day (no next open) | Ignored (no trade) |
| RSI exactly 10 / VIX exactly 35 / drawdown exactly −10% | Strict inequalities → no signal |
| Consecutive down days counted with `close < prior close` | Equal closes break the run |
| Bollinger band width zero | %b → NaN → no signal |

## 7. Gates/filters

- **Bear-market filter (all modes):** only trade when SPY is more than 10%
  below its trailing-252-day high. Bull-market pullbacks are excluded by
  design (covered by `strategy_rsi2.py` instead).
- `rsi2vix` additionally requires VIX > 35 (confirmed panic).

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- Warmup: 252 trading days for the bear filter (dominant) + 20d for
  Bollinger + 10d SMA. Track record starts **1999-01-04**.
- **Panel contract:** SELF-LOADING — `run(S)` accepts the runner panel for
  interface compatibility but ignores it, loading its own SPY OHLC, VIX,
  and T-bill series (fail loudly if missing). The runner's pre-trim has no
  effect.

## 9. Rebalance schedule & execution timing

- Event-driven (daily simulation), not calendar-rebalanced. Entries at
  next-day open; exits per §4 (intraday stops/targets, next-open for
  close-based exits).
- 2 bps half-turnover cost per trade leg, applied to entry and exit prices.

## 10. Worked example

Mode `rsi2vix_stoptarget_25`. On day t, SPY is 12% below its 252d high
(bear filter true), RSI(2) = 7.3 < 10, VIX = 41 > 35 → signal. Enter at
next open: open = $400.00 → entry_px = 400 × 1.0002 = $400.08.
stop = 400 × 0.95 = $380.00; target = 400 × 1.15 = $460.00.
Day t+3: low = $379.50 ≤ 380 → exit at $380.00 (open $381 gapped below? no —
open $381 > stop, so exit at stop $380.00) × (1 − 0.0002) = $379.92.
Trade return = 379.92/400.08 − 1 = −5.04%. Portfolio impact at 25% size:
1 + 0.25 × (−0.0504) + 0.75 × tbill_d that day on the sleeve portion; idle cash
earned T-bill on flat days (and, since Nov 20, 2026, on active days too).

## 11. Reference results

Nov 20, 2026 cash-leg fix trial (runner FILE_FILTER, panel through
2026-11-20), daily, 1999-01-04 → 2026-11-20. All 60 modes: CAGR +1.85%
→ +3.81%, MaxDD −0.9% → −21.9% (pre-fix Oct-17 run: +1.78% → +3.74%).
Key modes (before → after):

| Mode | CAGR | Sharpe | MaxDD | n trades (docstring) |
|---|---|---|---|---|
| `rsi2_target12_25` | +2.36% → +2.66% | 0.69 → 0.78 | −9.28% → −8.89% | 67, 60% win, E=+1.01%/trade |
| `rsi2vix_stoptarget_25` | +2.74% → +2.77% | 1.44 → 1.44 | −7.86% → −7.84% | 30, 47% win, E=+2.73%/trade — best full-history CAGR @25% |
| `ma10_rsi70_25` | +2.47% → +2.48% | 1.98 → 1.97 | −5.87% → −5.87% | 11, 82% win, E=+3.83%/trade |
| `ma10_target12_25` | +2.40% → +2.42% | 1.64 → 1.63 | −7.68% → −7.67% | 8, 75% win, E=+4.34%/trade (small sample) |
| `downdays_rsi70_10` | +2.19% → +2.22% | 3.30 → 3.29 | −1.34% → −1.33% | highest Sharpe |

All 60 modes' CAGRs rose +0.00 to +0.36pp (mean +0.08pp); all 60
MaxDDs improved slightly; no mode fell. Per-trade expectancy/win-rate
figures are unchanged (trade lists verified identical pre/post fix).
Golden regression (`tests/fixtures/expected/bearfade.json`, mode
`rsi2_rsi70_10`): CAGR 2.23% → 2.37%, Sharpe 2.14 → 2.27, MaxDD
−2.62% → −2.60%, final equity 1.8449 → 1.9176 (n_periods 6990 → 7015
on refreshed SPY OHLC) — regenerated with disclosure, per
AGENT_PROCEDURES §4.3.

Cash (T-bill) benchmark: +2.05% CAGR; SPY buy-hold: +6.87% / −56.5%. At
25% size the modes run +1.97% to +2.96% CAGR; the best beat cash by up
to ~0.9pp. Full 60-mode table: `data/bearfade_validation.csv` (regenerated
2026-11-20); per-trade detail: `data/bearfade_trades_best.csv`.

## 12. Known deviations

N/A — original research, no paper. Design rationale (labeled): RSI(2) < 10
(Connors' "high conviction" threshold; < 5 too rare in SPY, < 15 too noisy);
10% drawdown filter (conventional "correction" threshold); −5%/+15% = 3:1
reward:risk (a 25% win rate breaks even before costs); 20-day max hold
(prevents a sideways "fake" from becoming buy-and-hold). 2026-10-15: engine
unchanged; `BearFade` became an `Algo` subclass returning `AlgoResult`
(#132) so the runner can execute it — the B/X mapping (§5) reproduces the
simulated equity to machine precision.

## 13. Pseudocode

```
INPUT: SPY OHLC (daily), VIX (daily), T-bill daily rate
sig = indicators: rsi2 (Wilder ewm a=1/2), consec_down (run length),
      below_ma10 = (SMA10-close)/SMA10, pct_b (20d 2-sigma),
      drawdown = close/trailing252d_max - 1, in_bear = drawdown < -0.10
entry_sig = entry_condition(sig) AND in_bear
# --- simulation ---
for each day i (flat and i+1 < n and entry_sig[i]):
    enter at open[i+1] (+2bps); stop=0.95*open; tgt=1.15*open; tgt12=1.12*open
    for each day j >= entry day:
        stoptarget: low<=stop -> exit stop (or open if gapped below; stop wins ties)
                    high>=tgt -> exit target (or open if gapped above)
        target12:   high>=tgt12 -> exit tgt12 (or open if gapped above)
        firstdown:  j>entry and close[j]<close[j-1] -> exit open[j+1]
        rsi70:      j>entry and rsi2[j]>70 -> exit open[j+1]
        timeout:    j-entry >= 20 -> exit close[j]
        exit_px *= (1-2bps); record trade; break
        else: remain in position
equity: flat days *= (1+tbill_d); active days *= (1+size*sleeve_ret+(1-size)*tbill_d)
# --- Convention-A B/X (§5) ---
for each trade (entry ei, exit xi):
    B[ei-1 : xi-1] = (size, 1-size)          # decision-date rows
    X[ei : xi, SPY] = 1 + (sim_ret - (1-size)*tbill_d)/size  # PURE sleeve return
    X[ei : xi, TBILL] = 1 + tbill_d          # cash earns T-bill on all days
runner: equity = cumprod(1 + (B.shift(1) * (X-1)).sum(axis=1))
```
