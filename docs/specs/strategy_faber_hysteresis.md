# Implementation Spec — Faber 10m-SMA Timing with Percentile-Band (Hysteresis) and Relative-Strength-Gated Variants

**File:** `strategy_faber_hysteresis.py` (class `FaberHysteresis`)
**Source:** practitioner variants of Meb Faber's 10-month SMA timing rule ("A
Quantitative Approach to Tactical Asset Allocation," 2007), as discussed on
Capital Spectator (James Picerno).
**Replication status:** labeled reconstruction — Capital Spectator discusses
the concepts; the band/gate parameters below are the implementation's own
specification.
**Spec scope:** both modes. Registry note: parameters live in `MODE_PARAMS`;
`from_registry` reads `MODE_PARAMS`; `MODE_REGISTRY = {mode: FaberHysteresis}`
maps mode names to the class.

## 1. Modes

| Mode | Rule |
|---|---|
| `faber_hysteresis_base` | Per-asset 10m-SMA timing with a percentile hysteresis band: BUY only when P/SMA10 exceeds its trailing-36m 70th percentile; SELL only when it falls below its trailing-36m 30th percentile; HOLD prior state between |
| `faber_rsgated` | Per-asset 10m-SMA timing with a relative-strength gate: new BUY needs SMA-buy AND top-half trailing-10m performance; SELL needs SMA-sell AND bottom-half; else hold prior state |

Both modes: five equal 1/5 legs; each leg sits in its asset when "in", in
BIL (T-bills) when "out". Monthly rebalance. Initial state: all legs OUT
(all in BIL) until the first BUY trigger — a conservative, documented choice.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `us_stocks` | SPY |
| `foreign` | EFA |
| `bonds` | AGG |
| `reits` | VNQ |
| `commodities` | DBC |
| `bills` | BIL |

(`ASSET_ROLES = ("us_stocks", "foreign", "bonds", "reits", "commodities")`;
`investable = sorted(set(assets) | {bills})`.) Roles come from each mode's
`tickers` dict; logic reads from `self.config["tickers"]`, never literals.
If any of the 6 tickers is missing from the panel, downstream indexing raises
(fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Month-end closes:** `_monthly_close` drops weekend rows
  (`dayofweek < 5`), then takes the last trading close of each month via
  `trading_calendar.month_end(px, "last")`, forward-filled and sorted.
- **SMA10:** rolling mean of the last 10 month-end closes INCLUDING the signal
  month (`rolling(10, min_periods=10).mean()`).
- **Hysteresis bands (base mode):** ratio = P(t)/SMA10(t); the percentile
  history uses months t−36..t−1 ONLY — `ratio.shift(1)` then
  `rolling(36, min_periods=36).quantile(0.70 / 0.30)` — the current month
  never enters its own benchmark (no lookahead).
- **RS ranking (rsgated mode):** trailing-10m total return
  (`pct_change(10)` on month-end closes) ranks the 5 assets
  (`rank(ascending=False, method="min")`); top half = rank ≤ ceil(5/2) = 3;
  bottom half = rank > floor(5/2) = 2 (i.e. ranks 4–5).

## 4. Signal computation (per signal month T)

State per asset is a persistent in/out boolean carried forward month to month
(memory = the hysteresis).

**`faber_hysteresis_base`:**
- r = P(T)/SMA10(T); qb = trailing-36m 70th percentile (through T−1);
  qs = trailing-36m 30th percentile (through T−1).
- If any of r/qb/qs is NaN → hold prior state (starts False = out).
- If r > qb (strict) → IN. Elif r < qs (strict) → OUT. Else hold prior.

**`faber_rsgated`:**
- sig = P(T) > SMA10(T) (strict; NaN → hold prior).
- rk = asset's trailing-10m-performance rank among the 5 (1 = best).
- If currently IN: SELL only if (not sig) AND rk > 2.
- If currently OUT: BUY only if sig AND rk ≤ 3.
- Else hold prior state.

## 5. Portfolio construction (per signal month T)

- Each of the 5 legs = 1/5 of the portfolio.
- Leg in an IN asset → 1/5 in that asset; leg in an OUT asset → 1/5 in BIL.
- Weights sum to exactly 1.0 every month (each leg lands in exactly one of
  asset/BIL; the 1e-10 sum check in `run_daily_direct` enforces it).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Hysteresis band edges | Strict `>` for buy, strict `<` for sell; ratio exactly on a percentile holds prior state |
| RS gate edges | BUY needs rank ≤ 3; SELL needs rank > 2 (rank 3 is neutral — neither buys nor sells) |
| SMA cross | Strict `>`; exactly-on-the-average holds prior state |
| RS rank ties | `method="min"` (tied assets share the best rank) |
| Initial state | All legs OUT (100% BIL) until first BUY |

## 7. Warmup, validity, and start of track record

- **Warmup is panel-relative and explicit:** `need = sma_n + band_n`
  (`10 + 36 = 46` months, base) or `sma_n + rs_n` (`10 + 10 = 20` months,
  rsgated). `start_month` = first month at which the cumulative count of
  months with all 5 assets valid reaches `need` AND BIL is valid. Monthly
  weights before `start_month` are discarded ("Drop leading all-cash rows so
  the backtest never measures pre-data periods").
- **Panel contract:** DEFAULT — `prepare_panel` is NOT overridden; the runner
  hands this strategy the standard trimmed panel (common valid period). This
  is correct: `run()` calls `strip_until_all_tickers_valid` first and all
  signals (SMA10, 36m band history, 10m RS window) are trailing windows
  defined relative to the panel received; the internal warmup logic then
  locates the first valid signal on that panel. No pre-trim history is needed.
- Execution frame: daily prices from the first day of `start_month` onward.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the month-end signal calendar; fully
  rebalanced every month.
- **Signal → execution:** Convention A — `B_d[t]` = weights decided at close
  t; the runner's `B.shift(1)` applies the one-day execution lag. No
  pre-shift inside this file (the code comments state this explicitly).
- **Between signals:** weights held constant (forward-filled). No intra-month
  trading.
- **Costs:** none modeled.

## 9. Worked example (base mode)

At month-end T for the SPY leg: P(T) = 410, SMA10(T) = 395 → r = 1.038.
Trailing-36m (through T−1) percentiles of r: q70 = 1.045, q30 = 0.972.
r (1.038) is between q30 and q70 → HOLD prior state (if the leg was in,
it stays in; if out, stays out). Next month, if r prints 1.050 > q70
(recomputed through the new T−1) → BUY.

RS-gated example: SPY above its SMA10 (sig True) but ranked 4th of 5 on
trailing-10m performance → no BUY (needs rank ≤ 3); a leg already in SPY
with sig False and rank 4 → SELL (bottom-half + SMA-sell).

## 10. Reference results (for validation, not for fitting)

- **No figures on file.** The docstring states: "Validation: measured in
  `main()` on first clean run; figures to be recorded here" — that
  measurement has not been recorded [flagged for reviewer/author: run
  `main()` and record CAGR/Sharpe/MaxDD per mode].
- Expected qualitative behavior (documented, inferred from the rule type):
  the hysteresis band should cut whipsaw in choppy markets (2015-16, 2018)
  at the cost of delayed exits in V-crashes (Mar 2020); the RS gate should
  ride leaders longer but lag at regime breaks.

## 11. Known deviations from the source

1. **Band percentiles (70/30)** and the **36-month band history** are
   reconstruction choices, not from a published spec.
2. **RS window (10m)** and the **top-half/bottom-half split convention**
   (rank ≤ 3 / rank > 2) are reconstruction choices.
3. **Initial state flat (all in BIL)** until the first BUY — a conservative
   documented choice, not from the source.
4. **BIL as the out-leg** (T-bill ETF) rather than synthetic cash.
5. Execution timing: month-end signal applied from the next trading day
   (library no-lookahead convention).

## 12. Pseudocode

```
INPUT: daily adjusted-close panel P for the 6 tickers
P = strip_until_all_tickers_valid(P)          # run() strips first
PM = last trading close of each month (weekdays only), ffilled
for each mode:
    SMA10 = PM[assets].rolling(10, min_periods=10).mean()
    if mode == base:
        ratio = PM[assets] / SMA10
        hist  = ratio.shift(1)                                     # months t-36..t-1
        q70   = hist.rolling(36, min_periods=36).quantile(0.70)
        q30   = hist.rolling(36, min_periods=36).quantile(0.30)
    else:
        above = PM[assets] > SMA10
        perf  = PM[assets].pct_change(10)
    in_pos = {a: False for a in assets}                           # start flat
    for each month T in PM.index (chronological):
        for each asset a:
            if mode == base:
                r, qb, qs = ratio, q70, q30 at (T, a)
                if any NaN: continue                              # hold prior
                if r > qb: in_pos[a] = True
                elif r < qs: in_pos[a] = False
            else:
                if above(T,a) is NaN: continue                    # hold prior
                rk = rank of perf(T) descending, method="min"
                if in_pos[a] and not above and rk > 2:  in_pos[a] = False
                if not in_pos[a] and above and rk <= 3: in_pos[a] = True
        w[a] = 1/5 if in_pos[a] else 0; w[BIL] += 1/5 for each out leg
        emit w for month T   # sums to 1.0 by construction
    # Warmup trim (panel-relative):
    need = 46 (base) or 20 (rsgated)
    start = first month with cumsum(all-assets-valid months) >= need and BIL valid
    discard monthly weights before start
# Daily: forward-fill monthly weights (Convention A — runner shifts 1 day)
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
