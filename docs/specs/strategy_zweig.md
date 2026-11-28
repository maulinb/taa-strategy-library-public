# Implementation Spec — Zweig Breadth Thrust (1986)

**File:** `strategy_zweig.py` (class `ZweigThrust`)
**Source:** Martin Zweig (1986), *Winning on Wall Street* — the Zweig
Breadth Thrust. Validated in Kirkpatrick & Dahlquist, *Technical Analysis*
(3rd ed., 2016): thrusts preceding rallies averaging 24.6% over 11 months
(1940–2010). Zweig's original: 14 thrusts 1945–2000, average gain +24.6%
over ~11 months following each.
**Replication status:** labeled reconstruction — the NYSE advance/decline
input is a labeled SPY up-day **proxy** (no reliable free daily NYSE A/D
feed; assumption A1).
**Spec scope:** the `ZweigThrust` class and its single registry mode
`zweig_thrust` (`ZWEIG_MODE_REGISTRY`).

## 1. Modes

| Mode | Equity | Cash | Rule |
|---|---|---|---|
| `zweig_thrust` | SPY | BIL | 100% SPY for ~11 months after a breadth thrust; else 100% BIL |

One mode only. Ticker roles: `{"equity": "SPY", "cash": "BIL"}`.

## 2. Universe (exact tickers and roles)

- **Equity:** `SPY`. **Cash:** `BIL`.
- `DATA_SOURCES`: yahoo `["BIL", "SPY"]`; csv `["nyse_ad.csv"]` (optional —
  see §3; the file does **not** currently exist in the repo, verified
  2026-10-18).
- `self.investable = [BIL, SPY]` (sorted); `self.funds = [SPY, BIL]`.

## 3. Data inputs: the advance/decline series (and its proxy)

`load_ad_series(prices_daily, equity_ticker="SPY")` returns
`(ad_ratio_series, source_label)`, trying in order:

1. **`data/nyse_ad.csv`** (columns `date, advances, declines`) if the file
   exists → `ratio = advances / (advances + declines)`. **Not present in the
   repo** — this path is currently dead. Dropping a real NYSE A/D series
   into that path switches the strategy to true breadth with no code
   change.
2. **SPY up-day proxy** (the live path, LABELLED everywhere):
   `up = (SPY.pct_change() > 0).astype(float)` — the **raw daily 1/0
   up-day indicator**. Flat days count as down (strict `> 0`); the first
   row is 0.0 (NaN → False).

**Smoothing (single, as of the Oct 2026 fix):** the caller applies ONE
10-day EMA — `ad_ratio.ewm(span=EMA_SPAN=10, adjust=False).mean()` — to the
raw ratio. A prior version pre-smoothed with a 10-day rolling mean inside
the loader too (double smoothing, ~10 extra days of lag vs the paper's
10-day EMA of the A/D ratio); removed Oct 2026 as unintentional. Both paths
feed the EMA a raw daily ratio.

**Reindex note:** `ad_ratio.reindex(px.index)` — if a real `nyse_ad.csv`
with gaps were ever dropped in, missing dates become NaN and propagate
through the EMA (NaN EMA → no thrust). Currently moot (proxy path has no
gaps).

## 4. Signal computation (per trading day d)

Constants: `THRUST_LO = 0.40`, `THRUST_HI = 0.615`, `THRUST_WINDOW = 10`
trading days, `EMA_SPAN = 10`, `HOLD_DAYS = 231` (~11 months).

```
ema[d]    = 10-day EMA (span=10, adjust=False) of the daily A/D ratio
thrust[d] = (rolling-10-day min of ema < 0.40) AND (ema[d] > 0.615)
```

- `rolling(THRUST_WINDOW, min_periods=THRUST_WINDOW).min()` — needs a full
  10 observations; fewer → NaN → False. This is assumption A2's encoding of
  "moves from below 0.40 to above 0.615 **within 10 trading days**":
  `min(ema[d−9 … d]) < 0.40` and `ema[d] > 0.615`.
- All comparisons strict. `thrust` is boolean, NaN-filled → False.
- `self._thrust_dates` records every firing date (used by `main()` for the
  forward-11m-return diagnostic).

## 5. Portfolio construction (per trading day d)

```
in_hold = False for all d
for each thrust date t: in_hold[t : t + 231 business days] = True
B[d] = 100% SPY  if in_hold[d]
       100% BIL  otherwise
```

- **Hold window:** `t + pd.offsets.BDay(231)`; the `.loc[t:end]` slice
  covers all trading days in between (end need not be a trading day).
  Overlapping thrusts merge (the union stays True) — a second thrust inside
  a hold extends the 100%-SPY window.
- **Pre-signal / zero rows:** `_compute_daily_weights` emits 0/0 rows only
  if a day is somehow neither in nor out of hold (cannot happen — the two
  branches partition the index); `run_daily_direct` additionally forces any
  residual all-zero row to BIL (`zero = sums < 1e-12 → BIL`).
- `self._ad_source` records which A/D source was used (surfaced by
  `main()`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Thrust trigger | Strict `< 0.40` on the 10-day EMA minimum; strict `> 0.615` on current EMA |
| `ema == 0.40` / `== 0.615` | Does NOT fire |
| Overlapping thrusts | Union of hold windows (extends the SPY hold) |
| Flat SPY day (proxy) | Counts as down (`pct_change() > 0` strict) |
| Missing A/D data | Proxy path: none possible; real-CSV path: NaN EMA → no thrust |

## 7. Warmup, validity, and start of track record

- `min_history_days = EMA_SPAN + THRUST_WINDOW + 5 = 25` (constructor;
  informational via the Algo base).
- `compute_valid_start_date` = the **25th daily row** of the
  all-tickers-valid panel (`px.dropna().index[need − 1]`, need = 25).
- `run()` strips with `strip_until_all_tickers_valid(S)` first, so the
  track record starts 25 trading days after SPY and BIL are both valid
  (BIL inception 2007 binds on Yahoo panels).
- No thrust can fire before 10 EMA observations exist (rolling
  `min_periods=10`), so the 25-day start is safely past any partial-window
  artifact.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** event-driven daily. Positions change only on
  thrust dates (→ SPY) and hold expirations (→ BIL). No periodic rebalance.
- **Signal → execution (Convention A — fixed Oct 15, 2026, issue #150):**
  `B[t]` = position **decided** at close t; **no inner shift** in the
  strategy — the runner's `B.shift(1)` applies the single one-trading-day
  execution lag. (Before the #150 fix the code baked `.shift(1)` into the
  returned B and the runner double-lagged by two days; the fix removed the
  inner shift.) A thrust firing at close d → 100% SPY effective the next
  trading day; the hold window is anchored at the thrust bar d itself.
- **Daily returns accounting:** `X_d = px.pct_change().add(1.0).fillna(1.0)`;
  runner: `(B.shift(1) * (X − 1)).sum(axis=1)`.
- **The 1984–2009 drought is real** (A5): expect long 100%-BIL stretches;
  this is the strategy's documented behavior, not a data problem.

## 9. Worked example

Daily SPY closes produce up-day indicator 1,1,1,0,1,1,1,1,1,1,… — the 10-day
EMA of the ratio climbs. Suppose on day d the EMA crosses above 0.615 while
its trailing-10-day minimum was 0.38 (< 0.40): thrust fires at close d.
Position: 100% SPY from the next trading day through d + 231 business days
(~11 months), then back to 100% BIL until the next thrust. `main()` also
reports the realized forward 231-day SPY return after each thrust
(mean/median/%-positive) as a diagnostic against Zweig's +24.6%/11mo.

## 10. Reference results (for validation, not for fitting)

- **Literature (the only hard numbers):** Zweig (1986): 14 thrusts
  1945–2000, average **+24.6% over ~11 months** following each thrust.
  Kirkpatrick & Dahlquist (2016) validate thrusts preceding rallies
  averaging 24.6% over 11 months (1940–2010).
- **Ours:** no strategy-level CAGR/Sharpe/MaxDD is quoted in the docstring
  or the paper map (both empty) — the validation hook is `main()`'s
  forward-11m-return diagnostic per thrust, not a full backtest figure. Do
  not invent one.
- Strategy-specific data pointer: `data/bestfolio_october_episodes.csv`
  (docstring WHERE TO FIND RESULTS).

## 11. Known deviations from the source

1. **SPY up-day proxy for NYSE breadth** (A1) — the central labeled
   deviation. The paper's 0.40/0.615 thresholds were calibrated on true
   NYSE advances/(advances+declines); the proxy's distribution differs
   (binary up-day fraction), so thrust frequency/timing will differ from
   true-breadth implementations. Drop a real series into
   `data/nyse_ad.csv` to remove this.
2. **"Within 10 trading days"** encoded as `min(ema[d−9..d]) < 0.40 AND
   ema[d] > 0.615` (A2).
3. **11-month hold = 231 trading days** (A3).
4. **T+1 execution** via the runner's shift (A4); the paper/tradition
   implies acting on the signal day.

## 12. Known quirks (documented as-is)

- **Hold anchored at the thrust bar:** the 231-BDay window starts at d, but
  with T+1 execution the position is live from d+1 — the effective hold is
  ~231 trading days starting the next session. As coded.
- **`in_hold.loc[d:end] = True`** with `d` a Timestamp and `end` possibly a
  non-trading day: the label slice still covers exactly the trading days in
  [d, end]. Correct as written.
- **No thrust ever fires on a flat/degenerate EMA** (NaN → False) — safe
  under data gaps on the proxy path.

## 13. Pseudocode

```
INPUT: daily closes P for SPY, BIL
if data/nyse_ad.csv exists:
    ratio[d] = advances[d] / (advances[d] + declines[d])   # currently absent
else:
    ratio[d] = 1 if SPY[d]/SPY[d-1] - 1 > 0 else 0         # raw up-day proxy
ema = ratio.ewm(span=10, adjust=False).mean()
thrust[d] = (min(ema[d-9..d]) < 0.40) and (ema[d] > 0.615) # strict; 10 obs min
in_hold = OR over thrust dates t of [t, t + 231 business days]
B[d] = 100% SPY if in_hold[d] else 100% BIL                # decided at close d
# Runner's B.shift(1): position effective next trading day (Convention A —
# inner shift removed by the Oct-15-2026 #150 fix; do not re-add)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
