# Implementation Spec — Factor Momentum on Factor ETFs (Ehsani & Linnainmaa 2022, tradable analog)

**File:** `strategy_factormom.py` (class `FactorMomentum`)
**Source:** Ehsani, S. & Linnainmaa, J.T. (2022), "Factor Momentum and the
Momentum Factor", Journal of Finance 77(3): 1877–1919. DOI:
10.1111/jofi.13131.
**Replication status:** labeled reconstruction — the paper uses academic
long-short factor portfolios (HML/SMB/RMW/CMA/UMD/STR/LTR…) from 1963; this
is a 5-ETF long-only tradable analog from 2013. Different universe, different
period, long-only — validation is directional, not numeric.
**Spec scope:** all three modes. Registry note: parameters live in
`MODE_PARAMS`; `from_registry` reads `MODE_PARAMS`; `MODE_REGISTRY` maps mode
names to the class.

## 1. Modes

| Mode | n | Formation | Rule |
|---|---|---|---|
| `top2_12m` | 2 | 12−1 month | Paper analog: long top 2 by trailing 12−1m return, equal weight |
| `top1_12m` | 1 | 12−1 month | Concentrated: long top 1 by trailing 12−1m return |
| `top2_6m` | 2 | 6−1 month | Shorter lookback: top 2 by 6−1m return (tests signal decay) |

All modes: monthly rebalance; month-end signal; traded at the NEXT trading
day's close.

## 2. Universe (exact tickers and roles)

| Role | Ticker | Description |
|---|---|---|
| `momentum` | MTUM | MSCI USA Momentum |
| `value` | VLUE | MSCI USA Value Factor |
| `quality` | QUAL | MSCI USA Quality Factor |
| `minvol` | USMV | MSCI USA Minimum Volatility |
| `size` | IJR | S&P SmallCap 600 |

`etfs = [tickers["momentum"], tickers["value"], tickers["quality"],
tickers["minvol"], tickers["size"]]` — role order from the config dict; logic
never uses ticker literals. Full traded universe = the 5 ETFs (no cash leg
by construction — factor momentum rotates within equity, it does not hedge
it).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`).
- **Weekday filter:** weekend rows are dropped (`index.weekday < 5`) — the
  panel keeps the raw Yahoo calendar.
- **Month-end closes:** `trading_calendar.month_end(px, "last")` on the
  weekday-filtered panel, then **relabeled to the last actual trading day**
  of each month (values unchanged; signal dates must be real trading days).
- **Formation return:** `mom = px.shift(skip) / px.shift(skip + lookback) − 1`
  on month-end closes — i.e. the return over months [T−skip−lookback, T−skip].
  With `skip = 1`: 12−1 for the paper analog (the most recent month is
  skipped — the standard Jegadeesh-Titman reversal guard), 6−1 for `top2_6m`.
- **All-5-valid rule:** a month-end emits weights ONLY if all five ETFs have
  a valid formation return (`len(r) == 5` after `dropna()`). No partial ranks,
  no NaN warmup weights — months failing the rule are skipped, and the
  monthly frame is trimmed to the first signal (`B.loc[first_signal:]`).
- **Costs:** `GAMMA = 0.0002` (2bps half-turnover, the library's standing
  realistic cost), charged on trade days on TARGET-weight turnover:
  `to = B_exec.diff().abs().sum(axis=1) / 2`, with `to.iloc[0] = 0` (nothing
  held before the first decision day). Intra-month drift is ignored — a
  documented approximation.

## 4. Signal computation (per signal date T)

1. Compute the formation return for all 5 ETFs at T.
2. If any ETF's formation return is NaN → emit nothing for T (skip).
3. Rank the 5 by formation return descending
   (`sort_values(ascending=False).head(n)`); take the top n.
4. `B[T, top] = 1/n` (equal weight within the top-N; the paper's
   volatility-scaled factor weights are NOT used — our spec).
5. Daily weights are trimmed to the first active day
   (`B_d.sum(axis=1) > 1e-12`); the internal net equity additionally shifts
   execution by one day (see §8).

## 5. Portfolio construction (per signal date T)

- **Risk sleeve:** top-n factor ETFs, 1/n each (n = 2 or 1).
- **No defensive leg:** 100% invested in equity-factor ETFs at all times once
  live; drawdowns are SPY-like by construction.
- Weights sum to exactly 1.0 on every live signal date (1/n × n).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Formation-return ties | `sort_values` order (deterministic given identical input) |
| Partial history | No partial ranks — month skipped unless all 5 formation returns are valid |
| Costs | 2bps half-turnover on target-weight turnover; first trade day costed at 0 |

## 7. Warmup, validity, and start of track record

- **Inception binding:** QUAL starts 2013-07-18; VLUE/MTUM 2013-04-18. No
  weights are emitted until ALL five ETFs have a full lookback+skip of
  history: the 12−1 modes start ~2014-08 (measured track record from
  2014-09-01), the 6−1 mode ~2014-02 (measured from 2014-03-03).
- Class-level `min_history_months = lookback + skip + 1` (14 for the 12m
  modes, 8 for the 6m mode).
- **Panel contract:** DEFAULT — `prepare_panel` is NOT overridden; the runner
  hands this strategy the standard trimmed panel (common valid period across
  the 5 ETFs). This is correct: the formation return is a trailing window
  defined relative to the panel received, and the strategy's own all-5-valid
  rule plus first-signal trimming locate the live start on that panel. The
  runner's pre-trim (at QUAL inception) costs nothing — the formation window
  needs 13 months of all-5 history that starts at the trim date anyway.
- `run(S)` → `run_daily_direct(S[etfs])`: no `strip_until_all_tickers_valid`
  call — the all-5-valid formation rule performs the equivalent function.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on month-end signals.
- **Signal → execution:** the month-end-T signal is traded at the **NEXT
  trading day's CLOSE** — `B_exec = B_d.shift(1)` inside `run_daily_direct`
  for the file's own net equity. This is a LABELED DEVIATION from the
  library's open-price convention: no daily open panel exists for these
  factor ETFs, so next-day close is the honest implementable choice. No
  lookahead: the signal uses only closes ≤ T. (The runner applies its own
  `B.shift(1)` to `res.B`, consistent with Convention A.)
- **Between signals:** weights held constant (forward-filled). No intra-month
  trading.
- `res.execution = "nextday_close"`; `res.equity_net` and
  `res.daily_turnover` are stored on the result.

## 9. Worked example

At month-end T, 12−1 formation returns: MTUM +18.2%, QUAL +12.5%,
USMV +9.1%, VLUE +4.3%, IJR −2.0%. `top2_12m`: MTUM and QUAL → 1/2 each.
If QUAL's formation return were NaN (insufficient history) → no weights
emitted for T at all (all-5-valid rule), even though the other four rank
cleanly.

## 10. Reference results (for validation, not for fitting)

Measured 2026-10-11, monthly rebalance, next-trading-day close execution,
2bps half-turnover:

| Mode | CAGR | Sharpe | MaxDD | Turnover/yr | Window |
|---|---|---|---|---|---|
| `top2_12m` | 11.26% | 0.68 | −33.80% | 2.0× | 2014-09-01 → 2026-10-09 |
| `top1_12m` | 13.63% | 0.75 | −34.60% | 2.7× | 2014-09-01 → 2026-10-09 |
| `top2_6m` | 12.36% | 0.74 | −34.84% | 2.9× | 2014-03-03 → 2026-10-09 |
| SPY B&H (same window) | 13.76% | 0.83 | −33.72% | — | 2014-09-01 → 2026-10-09 |

Directional verdict: the long-only 5-ETF analog roughly matches buy-and-hold
(`top1_12m` edges it at 13.63% vs 13.76%) but does NOT reproduce the paper's
~8%/yr long-short premium — expected, given long-only construction, 5 liquid
ETFs, and the 2014+ window vs academic long-short factors from 1963. Factor
rotation added no value vs cap-weight in this window; concentration (top-1)
helped. Full detail: `data/factormom_validation_20261011.csv`.

## 11. Known deviations from Ehsani & Linnainmaa (2022)

1. **Academic long-short factors → 5 liquid long-only factor ETFs** (no
   shorting, no academic construction).
2. **Equal weight within the top-N** vs the paper's volatility-scaled factor
   weights.
3. **Sample 2014+** (ETF-inception bound) vs the paper's 1963–2019.
4. **Next-trading-day-close execution** vs the library's open-price
   convention (labeled deviation — no open panel exists for these ETFs).
5. **Costs:** 2bps half-turnover on target-weight turnover; intra-month
   drift ignored (approximation).

## 12. Pseudocode

```
INPUT: daily adjusted-close panel P for the 5 factor ETFs
P = P[etfs], weekdays only; month-ends = last trading day of each month
  (labels = actual trading days; values = month-end closes)
for each signal date T in month-ends (chronological):
    mom[i] = P[i](T-1) / P[i](T-1-lookback) - 1      # skip most recent month
    r = mom.dropna()
    if len(r) != 5:  continue                          # all-5-valid rule
    top = n largest mom
    B[T, top] = 1/n
B = B.loc[first signal with weights:]                   # trim warmup
# Daily (Convention A for res.B; internal net equity shifts one more day):
B_d = monthly weights forward-filled to daily, trimmed to first active day
B_exec = B_d.shift(1).fillna(0)                          # next-day close
rets = (B_exec * (X_d - 1)).sum(axis=1)
to   = B_exec.diff().abs().sum(axis=1) / 2; to[0] = 0
equity_net = cumprod((1 + rets) * (1 - 0.0002 * to))
```
