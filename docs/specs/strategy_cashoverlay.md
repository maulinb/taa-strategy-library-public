# Implementation Spec — Continuous Cash-Overlay Filters (Slow-Tail + V-Shape)

**File:** `strategy_cashoverlay.py` (class `CashOverlay`)
**Source:** "Continuous Cash-Overlay Filters for a Static Growth-Defensive
Risk Sleeve: Slow-Tail Compensation, V-Shape Crash Brakes, Walk-Forward
Validation, and Max-Cash Combination", arXiv:2606.09025v2 (q-fin.PM, June
2026). Full text read via ar5iv.
**Replication status:** FAITHFUL RECONSTRUCTION of both published modules
with the paper's selected full-sample configurations.
**Spec scope:** the `CashOverlay` class and its 4 registry modes
(`sleeve_only`, `slowtail`, `vshape`, `maxcash`).

## 1. Modes

| Mode | Cash weight | Description |
|---|---|---|
| `sleeve_only` | 0 (benchmark) | 100% risky sleeve R, no overlay |
| `slowtail` | wC_slow | Slow-tail compensation filter only (paper selected config `direct_slow_187`) |
| `vshape` | wC_vshape | V-shape crash brake only (paper selected brake config) |
| `maxcash` | max(wC_slow, wC_vshape) daily | Max-cash combination (paper headline policy) |

Paper-selected parameters (grid winners, not ours):

| Module | Params |
|---|---|
| Slow-tail | alpha_comp=0.67, lambda_rate=0.50, lambda_path=0.25, MaxCash=1.00, tau=1.25, gamma=2.0 |
| V-shape | alpha_vix=0.50, lambda_rate=0.25, lambda_credit=0.25, MaxCash=0.75, tau=1.00, gamma=5.0 |
| Trading | materiality gate 0.30, exit smoothing eta=0.25/day (both modules) |

All modes: `min_history_months=15`; ticker roles `{"sleeve": [...10 ETFs...], "cash": "BIL"}`.

## 2. Universe (exact tickers and roles)

**Risky sleeve R (10 ETFs, 50/50 growth/defensive — exactly the paper's
sleeve):** growth/tech basket `QQQ, XLK, VGT, SPYG, VUG` + defensive
income/value basket `SCHD, VYM, VTV, FDVV, COWZ`.
**Cash leg:** `BIL` (cash-leg P&L uses BIL total return; the paper accrues
the contemporaneous cash yield — documented substitution).
**Signal-only inputs** (from `data/cashoverlay_inputs.csv`, never traded):
`HYG, SHY` (credit pair), `VIX` (spot), `TNX` (^TNX 10y yield), `IRX`
(^IRX 13-week T-bill yield, the cash-yield series), `HY_OAS` (ICE BofA US
HY OAS, daily, from the repo's `fred_daily_cache.csv` — substituted for
the paper's monthly-only Moody's BAA–AAA spread).

## 3. Data inputs and point-in-time timing

- **Inputs:** `data/cashoverlay_inputs.csv` via `ensure_cache`, loaded by
  `_load_inputs()` — **SELF_LOADING**: `run(S)` ignores the runner panel
  and calls `run_daily_direct(None)`.
- **Signals are computed on the FULL inputs panel first** (code comment is
  explicit): long-history inputs (VIX from 2010, TNX/IRX from 2010, HY
  spread from 1996) feed the nested expanding z-scores; only the final
  weights are trimmed to dates where the 10-ETF sleeve is fully tradable.
- **Signal frequency:** DAILY. All z-scores are causal (one-day lag before
  use, §4).
- Backtest is **gross of the paper's 10 bp one-way cost** (documented).

## 4. Signal computation (per trading day t)

**Expanding z-score** `ez(x)`: `((x − expanding_mean) / expanding_std).shift(1)`
with 252-trading-day warmup (`min_periods=252`) and a **one-day lag** before
any z-score is used (paper eq. 3). Nested `ez(ez(a)·ez(b))` therefore carries
two daily lags — the literal reading of the paper's construction.

**Shared primitives** (sleeve price `r` = equal-weight mean of the 10 sleeve
ETFs; `uw = r_cum/r_cum.cummax − 1 ≤ 0`; `dd_raw = −uw`):

- `RS = ez(63d sleeve return)`; `LVOL = ez(−63d realized vol, annualized)`;
  `LV = ez(−VIX 756d percentile)`; `CH = ez(IRX level)`; `CR = ez(IRX.diff(21))`
  ("CashRise")
- `RH = ez(TNX.diff(21))`; `VS_s = ez(VIX.diff(21))`;
  `CRO = ez(−(HYG.pct_change(21) − SHY.pct_change(21)))`;
  `RU = ez(uw)`; `DD = ez(dd_raw)`
- VIX 756d percentile: `rolling(756).apply(rank(pct).iloc[-1])` computed on
  the **dropna** VIX series and reindexed back (NaN windows don't poison it).

**Slow-tail module:**

```
LCP      = mean( ez(RS·LVOL), ez(RS·LVOL·LV), ez(RS·LV), ez(CH·RS·LV), ez(CH·RS·LVOL) )
CompCore = 0.67·CR + 0.33·LCP
RPS      = mean( ez(RH·VS_s), ez(RH·CRO), ez(RH·RU), ez(DD·RH·CRO) )
SlowScore = CompCore + 0.50·RH + 0.25·RPS
SlowZ    = ez(SlowScore)
CashRaw_slow = 1.00 · sigmoid(SlowZ / 1.25)^2
```

**V-shape module:**

```
VL = ez(VIXpctl);  VS10 = ez(VIX.diff(10));  RR = ez(−TNX.diff(21))
RL10 = ez(−sleeve 10d return);  CW = ez(HY_OAS.diff(21))
BrakeVIXLevel = ez(VL);  BrakeVIXSpike = ez(VS10)
RatePanic   = 0.5·ez(RR·RL10·VL) + 0.5·ez(RR·CRO)
CreditPanic = ez(VS10·CW)
VIXCore    = 0.50·BrakeVIXLevel + 0.50·BrakeVIXSpike
BrakeScore = VIXCore + 0.25·RatePanic + 0.25·CreditPanic
BrakeZ     = ez(BrakeScore)
CashRaw_vshape = 0.75 · sigmoid(BrakeZ / 1.00)^5
```

**Materiality gate + smooth exit** (`_apply_gate`, causal loop): scanning
days in order, if `CashRaw ≥ 0.30` the traded cash weight **jumps** to
`CashRaw` immediately; otherwise it **decays toward 0 at 25%/day**
(`prev × 0.75`). NaN `CashRaw` days are skipped (weight stays NaN → later
trimmed). Sigmoid is the standard logistic `1/(1+e^{−z})`.

**Code ambiguity (flagged):** `ez(-vix.diff(5))` and `ez(hygshy_5)` are
computed in `_compute_cash_weights` and **discarded** (the paper's VR5/CA5
terms are not wired into the selected-config `BrakeScore`). If the paper's
selected brake config truly omits them this is correct; otherwise two
brake inputs are silently dropped.

## 5. Portfolio construction (per trading day t)

- `wC`: 0.0 (`sleeve_only`), gated `wC_slow`, gated `wC_vshape`, or
  `max(wC_slow, wC_vshape)` (`maxcash`, NaN-aware max), clipped to [0, 1].
- Valid only where `wC` is not NaN **and** all 10 sleeve ETFs have valid
  prices; otherwise the row is dropped. Trimmed to the first valid date;
  all-NaN rows (calendar artifacts from joining sources) dropped.
- Each sleeve ETF gets `(1 − wC)/10`; BIL gets `wC`. Weight sums asserted
  1.0 (atol 1e-10); violation raises `RuntimeError`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Gate entry | `CashRaw >= 0.30` (≥ trades; below decays) |
| Max-cash | Element-wise max of the two gated cash weights |
| Exit | Multiplicative decay ×0.75/day, never a hard switch |
| Sleeve split | Equal 1/10 each — no ranking, no ties |

## 7. Gates/filters

The 30% materiality gate + 25%/day exit smoothing (§4) per module, and the
max-cash combination rule. No other filters.

## 8. Warmup, validity, and start of track record

- **Warmup is structural:** 252-trading-day expanding-z warmup + 756-day
  VIX percentile + one-day lags, all on the **full** inputs panel
  (compute-first). The nested construction means the V-shape brake needs
  roughly 756 + 252 trading days of VIX history before its inputs are
  valid.
- **Track-record trim (after signal computation):** weights start at the
  first date with valid cash weight **and** a fully-tradable 10-ETF sleeve.
  Per the Oct 17, 2026 run: `sleeve_only` 2016-12-22 (COWZ/FDVV inception
  binds), `vshape`/`maxcash` 2019-03-06, `slowtail` 2020-04-23 (its nested
  warmup starts it later — it missed the COVID crash itself).
- **Panel contract:** SELF_LOADING. The runner panel is ignored; signals
  are computed on the full `cashoverlay_inputs.csv` history and only the
  final weights are trimmed. The runner must NOT substitute a trimmed panel
  (it can't — the code doesn't read it). No `prepare_panel` override; none
  needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** DAILY (continuous cash-weight path, not monthly).
- **Signal → execution:** Convention A — `B_d[t]` holds the weights decided
  at close t (the pre-2026-10-13 inner `.shift(1)` was removed because it
  double-lagged signals to t+2 under the runner); the runner's `B.shift(1)`
  applies the single one-day execution lag. (The standalone `main()` applies
  the shift explicitly to match the runner convention.)

## 10. Worked example

A stylized stress day: VIX spikes to its 99th 756d percentile while the
sleeve falls 4% in 10 days and HY OAS widens.

- `VL = ez(VIXpctl)` ≈ +2.5, `VS10 = ez(VIX.diff(10))` ≈ +3.0 →
  `BrakeVIXLevel` ≈ +2.4, `BrakeVIXSpike` ≈ +2.9 → `VIXCore` ≈ +2.65.
- `RatePanic`/`CreditPanic` turn positive (yields spiking into a falling
  market; VIX spike coinciding with spread widening) → `BrakeScore` ≈ +3.2
  → `BrakeZ` ≈ +3.0 → `CashRaw_v = 0.75·sigmoid(3.0)^5` ≈ 0.75·0.953^5 ≈
  0.59 ≥ 0.30 → **wC_vshape jumps to ~0.59 immediately**.
- Slow-tail on the same day: compensation signals move slower
  (`CashRaw_slow` maybe 0.10 < 0.30) → `wC_slow` keeps decaying toward 0.
- `maxcash`: wC = max(0.59, ~0) = 0.59 → 59% BIL, 4.1% each sleeve ETF.
  As stress fades and `CashRaw_v` drops below 0.30, wC decays 25%/day back
  toward 0 (smooth re-entry, no hard switch).

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `sleeve_only` | 2016-12-22 → 2026-10-12 | 16.52% | 0.90 | −36.73% |
| `slowtail` | 2020-04-22 → 2026-10-12 | 14.05% | 1.09 | −20.30% |
| `vshape` | 2019-03-06 → 2026-10-12 | 17.20% | 1.02 | −24.94% |
| `maxcash` | 2019-03-06 → 2026-10-12 | 12.84% | 0.95 | −18.66% |

Strategy-side validation (window-matched 2019-03-08 → 2026-10-12):
sleeve_only 17.39%/0.89/−36.73%, vshape 17.25%/1.02/−24.94%, maxcash
12.89%/0.96/−18.66% — consistent. The V-shape brake is the drawdown hero
(0% cash through 2022, spiking to 75% in the COVID crash); slow-tail
averaged 46% cash in 2022. **Staleness note:** the file's docstring warns
that `data/cashoverlay_validation_20261012.csv` figures pre-date the
2026-10-13 double-shift fix — re-validate before quoting that file; the
table above (Oct 17 run) is post-fix and canonical. Paper headline for
context (2017–2026, net of 10 bp costs): max-cash 18.83% CAGR vs 16.62% for
100% R, MaxDD −18.05% vs −33.59% — our window starts later (data-limited)
and trails on CAGR in the post-2022 rebound, which the paper itself
documents as the expected cost ("lower drawdown but lower CAGR during a
strong risky-sleeve rebound").

## 12. Known deviations from the paper

1. **Credit spread:** ICE BofA US HY OAS (daily) substituted for Moody's
   BAA–AAA (monthly-only on FRED).
2. **Cash leg:** BIL total return substituted for contemporaneous cash-yield
   accrual.
3. **Costs:** our backtest is gross of the paper's 10 bp one-way cost.
4. **Window:** paper 2017–2026; ours starts at first fully-valid signal
   (~2019, limited by the 756-day VIX percentile on post-2016 ETF data and
   COWZ/FDVV inceptions).
5. **Dropped terms (flagged):** VR5/CA5 z-scores computed but not wired into
   the selected-config brake score (§4).

## 13. Pseudocode

```
INPUT: full daily panel from data/cashoverlay_inputs.csv
       (10 sleeve ETFs + BIL + HYG + SHY + VIX + TNX + IRX + HY_OAS)
ez(x) = ((x - expanding_mean(x; min_periods=252)) / expanding_std(x; min_periods=252)).shift(1)
vixp = 756d rolling percentile rank of VIX (on dropna VIX, reindexed back)
r    = equal-weight mean of the 10 sleeve ETF prices; uw = r_cum/cummax - 1
# slow-tail (§4 formulas)
CashRaw_s = 1.00 * sigmoid(ez(CompCore + 0.50*RH + 0.25*RPS) / 1.25)^2
# v-shape (§4 formulas)
CashRaw_v = 0.75 * sigmoid(ez(VIXCore + 0.25*RatePanic + 0.25*CreditPanic) / 1.00)^5
_apply_gate(CashRaw):  # causal loop
    w = NaN; prev = 0
    for each day in order:
        if isnan(CashRaw): continue
        prev = CashRaw if CashRaw >= 0.30 else prev * 0.75
        w = prev
wC = 0 | w_slow | w_vshape | max(w_slow, w_vshape)   # per mode; clip [0,1]
keep days where wC not NaN AND all 10 sleeve prices valid; trim to first valid; drop all-NaN rows
B[t, sleeve_i] = (1 - wC[t])/10;  B[t, BIL] = wC[t]   # Convention A: runner's shift(1) executes
assert all row sums == 1.0
```
