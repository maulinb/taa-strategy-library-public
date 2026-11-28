# Implementation Spec — Turnaround Tuesday effect

**File:** `strategy_turntuesday.py` (class `TurnTuesday`)
**Source:** Practitioner research — TradeQuantiX, "Market Effect
Research: Turnaround Tuesday Effect" (2026) and "Building the Market
Effect Mini-Portfolio" (2026)
(https://www.tradequantixnewsletter.com/p/market-effect-research-turnaround).
**Replication status:** RULE REPLICATION of the practitioner's
published research. TradeQuantiX buckets Tuesday returns by prior
Friday/Monday direction and reports: Friday down AND Monday down →
+0.33% average Tuesday; Friday up AND Monday down → +0.10%; Monday up
(either Friday) → −0.03%. This file reports the same bucketed Tuesday
means on SPY 1993–2026 for direct comparison (`_bucket_stats`).
**Spec scope:** the `TurnTuesday` class and all three registry modes.

## 1. Modes

| Mode | Signal Tuesday | Out-of-window leg |
|---|---|---|
| `tatue_basic` | Tuesday after a **down Monday** (any Friday) | French daily RF ("RF") |
| `tatue_strong` | Tuesday after **down Friday AND down Monday** | French daily RF ("RF") |
| `tatue_zero` | Same signal as `tatue_basic` | uninvested (0) |

`tatue_basic`/`tatue_zero` map to the practitioner's Monday-down
bucket (+0.10% published); `tatue_strong` to the Friday-down-and-
Monday-down bucket (+0.33% published). Binary in/out — no Monday
scale-in sizing.

## 2. Universe (exact tickers and roles)

- `risky` = **SPY** (all modes).
- `cash` = **"RF"** — the Ken French daily risk-free rate column
  (percent→decimal via `taa_common.loaders.read_french_rf`) for
  `tatue_basic` / `tatue_strong` (`cash_mode="rf"`); `None` for
  `tatue_zero` (`cash_mode="zero"`).
- Data loaders: `_load_prices()` = `taa_common.loaders.spy_with_rf(
  ensure_cache("taa_prices.csv"),
  ensure_cache("french_rf_daily.parquet"), "RF")` — SPY closes from a
  taa_prices-style CSV **left-joined** with French daily RF.

## 3. Data inputs and point-in-time timing

- **Prices:** daily SPY closes; daily RF rate. `spy =
  px["SPY"].dropna()`; `rets = spy.pct_change()` (first row NaN).
- **Signal mask** (`_signal_mask`): for each Tuesday at position i
  (weekday == 1):
  - skip if `i < 2`;
  - require `dates[i−1].weekday() == 0` (the previous trading day is
    actually a Monday — guards holiday-shortened weeks);
  - require Monday's return **strictly < 0** (`mon_ret < 0`; exactly
    0.0 is not "down");
  - if `require_friday_down` (`tatue_strong`): additionally require
    `dates[i−2].weekday() == 4` (Friday) and `fri_ret < 0` (strict).
  - All inputs (Friday/Monday returns) are known at Monday's close —
    no lookahead.
- **Execution timing (explicit, Convention-A-aware):** the signal
  Tuesday at position i sets `B.iloc[i−1] = 1.0` — i.e. the weight is
  recorded on **Monday** (the decision day). The runner's/library's
  `B.shift(1)` then lands the position on **Tuesday** (decision at
  Monday close, executed at Tuesday open). The in-code comment states
  this design explicitly, and it is correct as coded.
- **CASH-LEG QUIRK (document as-is):** `run_daily_direct` builds the
  RF leg only `if self.cash_mode == "rf" and self.cash in px.columns`.
  The "RF" column exists only when the panel came from
  `_load_prices()` (the French-RF join). If the runner passes a plain
  close-price panel (no RF column), `tatue_basic`/`tatue_strong`
  silently degrade: `Bmat` has only the SPY column and non-signal days
  are **uninvested (0 return), not RF** — i.e. they behave like
  `tatue_zero` under the runner. **Behavioral quirk, needs review.**
- **RF-tail quirk:** `X[CASH_ANN] = px[CASH_ANN].fillna(0.0) + 1.0` —
  after the French file's end the cash leg earns flat 0% (fillna(0),
  not forward-fill of the last rate).

## 4. Signal computation (per Tuesday)

```
signal(i) = is_tuesday(i) AND i >= 2
            AND weekday(dates[i-1]) == Monday
            AND rets[i-1] < 0
            AND (NOT require_friday_down
                 OR (weekday(dates[i-2]) == Friday AND rets[i-2] < 0))
```

Position: `B[i−1] = 1.0` on SPY for each signal Tuesday i
(decision-day recording per §3); all other days 0 on SPY and
`1 − B` on the cash leg (when the RF column is present).

## 5. Portfolio construction

- `cols = [SPY]` (+ `[RF]` when the cash leg is present).
- `X[SPY] = spy.pct_change() + 1.0`; `X[RF] = RF.fillna(0) + 1.0`.
- `Bmat[SPY] = B` (0/1); `Bmat[RF] = 1.0 − B` when present.
- Weights sum to 1.0 on every row when the RF column exists; sum to
  0/1 (uninvested on non-signal days) otherwise (§3 quirk).
- No `run()` override: the base `Algo.run(S)` delegates to
  `run_daily_direct(S)` (`hasattr` dispatch in `algo.py`).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| "Down" day | Strict `< 0`; exactly 0.0 → not down |
| Holiday-shortened weeks | Weekday labels verified (Mon must be i−1, Fri must be i−2); mismatches skip the signal |
| First two rows | Skipped (`i < 2`) |

## 7. Warmup, validity, and start of track record

- No explicit warmup parameter and no `strip_until_all_tickers_valid`
  in `run_daily_direct` — the mask simply yields no signals before
  enough history exists (needs i ≥ 2 with valid weekday labels).
- In practice SPY data starts 1993; the first signal Tuesdays appear
  in the first week of the panel.
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. `run_daily_direct(None)` self-loads
  via `ensure_cache`; `run_daily_direct(S)` uses the passed panel
  (subject to the §3 RF-column quirk).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** event-driven — positions change only on
  signal Tuesdays (~52/year max, fewer in practice).
- **Signal → execution:** decision recorded Monday (B[i−1]), held
  Tuesday via Convention A shift (decision at Monday close →
  executed at Tuesday open). Correct as coded (§3).

## 9. Worked example

SPY daily returns: Fri 2026-10-09 = −0.8%, Mon 2026-10-12 = −1.2%,
Tue 2026-10-13 = ?. For `tatue_strong`: i = Tuesday 10-13, i−1 =
Monday 10-12 (weekday 0 ✓, ret −1.2% < 0 ✓), i−2 = Friday 10-09
(weekday 4 ✓, ret −0.8% < 0 ✓) → signal. Code sets B[Mon 10-12, SPY]
= 1.0 (and B[Mon 10-12, RF] = 0.0); the runner's shift holds 100%
SPY over (Mon close → Tue close), earning Tuesday 10-13's return.
All other days: 100% RF (or 0 for `tatue_zero`).

## 10. Reference results (for validation, not for fitting)

- Practitioner's published bucket means: Fri-down+Mon-down **+0.33%**
  | Fri-up+Mon-down **+0.10%** | Mon-up **−0.03%** per Tuesday.
- This file's `_bucket_stats()` reproduces the same three buckets on
  SPY 1993–2026 for direct comparison (run `python3
  strategy_turntuesday.py`).
- No strategy-level CAGR/Sharpe/MaxDD is printed or stored by
  `main()` (it prints bucket means + a per-mode "registry OK" line
  only); strategy-level validation figures live in the paper map /
  full library run.

## 11. Known deviations from the source

1. SPY 1993+ vs the practitioner's sample window.
2. Long/flat tradable version; the source reports day-class means.
3. No Monday scale-in sizing — binary in/out.
4. Cash leg is French daily RF (tradability assumption), not modeled
   with a bill ETF.

## 12. Pseudocode

```
INPUT: SPY daily closes (+ French daily RF column "RF" when available)
rets = SPY.pct_change()
for each Tuesday at position i (i >= 2):
    require dates[i-1] is Monday and rets[i-1] < 0
    if require_friday_down: require dates[i-2] is Friday and rets[i-2] < 0
    if pass: B[i-1, SPY] = 1.0        # decision recorded Monday
B[other days, SPY] = 0
if "RF" in columns: B[:, RF] = 1 - B[:, SPY]     # else: uninvested (§3 quirk)
X[SPY] = 1 + rets;  X[RF] = 1 + RF.fillna(0)
# Convention A: B[i-1] (Monday) --shift--> held over Tuesday
daily return: r(d) = B.shift(1)(d) . (X(d) - 1)
```
