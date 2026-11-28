# Implementation Spec — Varadi Percentile Channels

**File:** `strategy_percentilechannels.py` (class `PercentileChannels`)
**Source:** David Varadi (CSS Analytics) via AllocateSmartly, "David
Varadi's Percentile Channels"
(https://allocatesmartly.com/david-varadis-percentile-channels/);
original: CSS Analytics (Varadi, 2015)
(https://cssanalytics.wordpress.com/2015/02/08/a-simple-tactical-asset-allocation-portfolio-with-percentile-channels-for-dummies/);
weighting formula per Kapler/Systematic Investor replication
(https://systematicinvestor.github.io/Channel-Breakout).
**Replication status:** verified replication (rules fully specified by
AllocateSmartly).
**Spec scope:** the single registry mode `pctchannel_standard`.

> ⚠️ **As coded, this strategy never emits weights** (see §4 bug flag: the
> composite accumulator is NaN-initialized, so `_channel_states` returns
> all-NaN, every month is skipped, and `B` is all-NaN). The mode tables
> below describe the **intended** algorithm.

## 1. Modes

| Mode | Rule |
|---|---|
| `pctchannel_standard` | 60/120/180/252-day percentile channels per asset; +1 above 75th pct / −1 below 25th pct with hysteresis; composite = mean of 4 states; 1/vol20d risk parity among non-negative composites; remainder in SHY |

Per-mode parameter table (from `PCTCHANNEL_MODE_REGISTRY`):

| Mode | `universe` | `lookbacks` | `entry_q` | `exit_q` | `vol_days` | cash role |
|---|---|---|---|---|---|---|
| `pctchannel_standard` | `[SPY, VNQ, LQD, DBC]` | `[60, 120, 180, 252]` | 0.75 | 0.25 | 20 | `cash: SHY` |
| `pctchannel_standard_ext` | `[SPY, VNQ, LQD, DBC←PCRIX]` | `[60, 120, 180, 252]` | 0.75 | 0.25 | 20 | `cash: SHY` |

Plus 1 labeled low-drawdown extension mode (Nov 25, 2026; audit §3) —
NEW mode only, original untouched: `pctchannel_standard_ext` — same
parameters as `pctchannel_standard`; DBC leg chain-linked from PCRIX
(PIMCO CommodityRealReturn, 2002-07-01) at DBC's first valid date
2006-02-06 (PROXY, different index: PCRIX tracks the Bloomberg
Commodity index vs DBC's DBIQ Optimum Yield index — never called a
splice). Measured overlap cost PCRIX vs DBC −0.53pp/yr (2006–2026,
audit §3.2; tracking error 10.3%/yr). The `_ext` mode is NOT
auto-twinned with `_sahm` — it is added after the Sahm loop in the file.
Earliest track start 2005-10-14 (runner-verified §11a).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| (universe) | SPY | US equities |
| (universe) | VNQ | REITs |
| (universe) | LQD | investment-grade credit |
| (universe) | DBC | commodities |
| `cash` | SHY | 1–3y Treasury ETF; receives all residual weight |

`investable = sorted({SPY, VNQ, LQD, DBC, SHY})`. Missing any of the
five raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the five tickers (Yahoo).
- **Signal calendar:** daily channel states are computed on the full
  daily panel; month-end snapshots (last observed trading day of each
  calendar month) drive the monthly weights.
- **Volatility:** 20-trading-day standard deviation of daily total
  returns (scale cancels in normalization — A2).

## 4. Signal computation (as coded — see bug flag below)

> ⚠️ **SUSPECTED CODE BUG (do not reimplement as-is):** `_channel_states`
> initializes the composite accumulator as **all-NaN**
> (`states = pd.DataFrame(np.nan, ...)` at line 214) and accumulates each
> lookback's signal with `states += sig` (line 226). Since NaN + any number =
> NaN, the accumulator stays **all-NaN forever** — the composite returned is
> entirely NaN regardless of the (correctly computed) per-lookback `sig`
> frames. The intended algorithm (per-lookback ±1 hysteresis states, ffill'd,
> 0.0 before the first cross, composite = mean over the 4 lookbacks in
> [−1, +1]) is NOT what the code produces. The one-character-class fix
> (initialize `states` to 0.0) belongs to the code fix wave; this spec
> documents the code's actual behavior.

Per-lookback signal construction (correct part of the code):

1. For each lookback L ∈ {60, 120, 180, 252}: rolling quantiles of
   daily closes **including the current bar**:
   `q_hi = px.rolling(L).quantile(0.75)`, `q_lo = px.rolling(L).quantile(0.25)`.
2. Crosses are defined **vs the prior bar**:
   `cross_up = (px[t] > q_hi[t]) & (px[t−1] ≤ q_hi[t−1])`;
   `cross_dn = (px[t] < q_lo[t]) & (px[t−1] ≥ q_lo[t−1])`.
3. `sig`: +1.0 on cross_up, −1.0 on cross_dn, carried forward between
   crosses (`ffill`), 0.0 before the first cross. This part works as
   intended — but its values are added into an all-NaN accumulator and
   destroyed (see bug flag).

`_compute_monthly_weights` (per month-end T) — actual behavior:

1. `composite` is all-NaN, so `comp_m` (rows with any non-NaN) is
   **empty**; the `date not in comp_m.index` guard skips **every** month.
2. `B` is returned entirely NaN — **the strategy never emits any weights**
   (no risk-parity rows, no SHY fallback rows). A builder implementing the
   spec's formerly-described §4.3/§4.4/§5 algorithm would build a working
   strategy that differs from the actual code.

## 5. Portfolio construction (as coded — vacuous)

The intended design was a risk-parity sleeve across non-negative-composite
assets with all residual (including negative composites' share) in SHY, on
a decision-aligned `B_d` (month-end snapshots ffill'd to daily, no internal
shift; runner's `B.shift(1)` gives T+1 execution). Because of the
§4 bug, `_compute_monthly_weights` returns an all-NaN `B` — **no portfolio
is ever constructed**. The §5/§6/§10/§13 descriptions of risk-parity math,
tie-breaking, and the worked example below describe the intended algorithm,
not the code.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Cross definition | vs prior bar: `px[t] > q[t]` and `px[t−1] ≤ q[t−1]` (A1) |
| Channel window | Includes the current bar |
| Negative composites | Zero weight; share flows to cash, not redistributed |
| `|composite|/vol` infinities | Replaced with 0 |

## 7. Not applicable

No regime gate.

## 8. Warmup, validity, and start of track record

- Class-level warmup: `min_history_months = 13`.
- `compute_valid_start_date`: each of the 5 assets needs
  `max(lookbacks) + 21 = 273` daily observations; start = max over
  assets of the 273rd observation. Raises `ValueError` below that.
- No weights are emitted before 252 trading days of history exist (no
  zero-filling); early month-end rows are skipped (warmup).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Daily states are computed, but only
  the month-end snapshot sets weights; held until the next month-end.
- **Signal → execution:** month-end T's close → effective next trading
  day (runner `B.shift(1)`). No lookahead.

## 10. Worked example (intended algorithm only — NOT emitted by the code)

Given the §4 bug, the code emits no weights, so no real example exists.
The following is the intended algorithm's arithmetic, for reference after
the code is fixed: at month-end T, composites SPY +1.0, VNQ +0.5, LQD
−0.25, DBC 0.0 with 20d vols 0.010, 0.012, 0.004, 0.015. raw = 100, 41.7,
62.5, 0 → Σraw = 204.2; w = 0.490, 0.204, 0.306, 0. LQD's 0.306 is zeroed
(negative composite) → SPY 0.490, VNQ 0.204, SHY 0.306. Held all next
month.

## 11. Reference results (for validation, not for fitting)

Not recorded in docstring — re-run before quoting. (AllocateSmartly
reports the lowest annualized volatility of any strategy they track on
1988+ index data; our real-ticker window starts ~2007 given DBC's Feb
2006 inception — A3.)

### 11a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.

- `pctchannel_standard_ext`: **6.73% / 0.98 / −17.61% (−6.92% monthly)**
  (2005-10-14 → 2026-11-23). Proxy chain DBC←PCRIX (PROXY, seam
  2006-02-06). KNOWN DISCREPANCY: overlap-window dCAGR −0.0446pp (orig
  6.57% vs _ext 6.52%), 134 divergent days, first 2007-02-22 — the
  channel states are cumulative, so the _ext's DBC composite differs at
  the original's start (Dec 2006: orig 0.75 vs _ext 1.0; Jan 2007: orig
  −0.75 vs _ext −1.0) and the risk-parity weights differ Feb–Jul 2007.
  See the file docstring for the mechanism.

## 12. Known deviations from the source

None material. Real-ticker start ~2007 (DBC inception) vs
AllocateSmartly's 1988 index-data test (A3).

## 13. Pseudocode (intended algorithm — NOT what the code executes)

> See the §4 bug flag. The code executes only the shell below: `_channel_states`
> returns all-NaN, so `comp_m` is empty, every month is skipped, and `B` is
> returned entirely NaN. The intended pseudocode follows for the code fix wave.

```
INTENDED:
INPUT: daily adjusted closes for SPY, VNQ, LQD, DBC, SHY
states = 0.0 (BUG: code initializes to NaN, destroying everything below)
for each L in [60,120,180,252]:
    q_hi = rolling(L).quantile(0.75); q_lo = rolling(L).quantile(0.25)  # incl. current bar
    state_L = +1 on (px>q_hi & px.shift(1)<=q_hi.shift(1)),
              -1 on (px<q_lo & px.shift(1)>=q_lo.shift(1)), ffill, 0 before first cross
    states += state_L
composite = states / 4 in [-1,+1]
vol20 = rolling(20).std of daily returns
for each month-end T (need 273 daily obs):
    if composite/vol snapshot incomplete or vol<=0: skip (warmup)
    raw = |composite|/vol20; w = raw/sum(raw)
    w[composite<0] = 0                       # share -> cash, not redistributed
    B[T, assets] = w[assets]; B[T, SHY] = 1 - w.sum()
B_d = B ffill'd to daily (decision-aligned)
runner: rets = (B.shift(1) * (X-1)).sum(axis=1)
```

## 14. Panel contract

The strategy does **not** override `Algo.prepare_panel` — the runner's
default (trim to the common valid period, `dropna(how="any")`) applies,
and the 252-day channels are computed on the trimmed panel (warmup
restarts at the trim date).

## 15. Notes for builders

- `DATA_SOURCES`: yahoo `[DBC, LQD, SHY, SPY, VNQ]`; no parquet/csv.
- `PRICE_TYPE = "absolute"`.
