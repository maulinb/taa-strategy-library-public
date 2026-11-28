# Implementation Spec — Adaptive Canary (regime-conditional canary vote)

**File:** `strategy_adaptive_canary.py` (class `AdaptiveCanary`)
**Source:** Original research (Oct 2026) — regime-conditional canary
weights built on measured hit/miss patterns across 8 episodes (2008 GFC,
2010 flash, 2011 debt, 2015 China, 2018 Q4, 2020 COVID, 2022 bear,
2025 tariff). Related: `strategy_multicanary.py` (static vote),
`strategy_stress_ensemble.py` (stress score).
**Replication status:** original research.
**Spec scope:** the single `adaptive_canary` registry mode.

## 1. Modes

| Mode | funds | investable | non_investable | Rule |
|---|---|---|---|---|
| `adaptive_canary` | [SPY, BIL, TIP, IEF] | [SPY, BIL] | [TIP, IEF] | 4-canary weighted vote with regime-conditional weights; ≥ 0.60 → 100% SPY, ≤ 0.35 → 100% BIL, else 50/50 |

One mode only. Label: "Adaptive canary (regime-conditional weights)".

## 2. Universe (exact tickers and roles)

| Role | Ticker | Purpose |
|---|---|---|
| equity | `SPY` | The risk leg (100% when the vote is bullish) |
| cash | `BIL` | The defensive leg (100% when bearish) |
| canary | `TIP` | iShares TIPS Bond ETF — 13612U momentum canary (signal only, never held) |
| (signal) | `IEF` | Passed in `funds` but unused by the vote logic (legacy slot) |
| vix | `^VIX` | VIX-level vote + high-vol regime detection (loaded via `_load_vix`: yfinance download from 400 business days before panel start, ffill'd) |

`DATA_SOURCES` declares yahoo `[BIL, IEF, SPY, TIP, ^VIX]` and fred
`[BAA, BAMLH0A0HYM2, GS10, TB3MS]` (HY spread + yield curve). If SPY/BIL
is missing from the panel, downstream indexing raises.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for SPY/BIL/TIP (runner panel); VIX daily via
  `_load_vix` (yfinance, ffill'd to the panel calendar). A failed/empty
  ^VIX download raises instead of degrading the vote (Nov 2026
  attempt-34 fix).
- **FRED series** (via `data_loader.load_fred_with_fallback`, ffill'd):
  - HY spread: `BAMLH0A0HYM2`, spliced with a `BAA − GS10` proxy where the
    primary is missing (primary wins where it has > 100 observations).
  - Yield curve: `GS10 − TB3MS`.
  - **One-month publication lag (FIX 2026-10-12):** FRED monthly series are
    released after month-end, so the signal at month-end M uses the **M−1**
    observation (`_month_end(series).shift(1)`). No lookahead.
- **Signal calendar:** monthly, at actual last trading days
  (`month_end_by_period` → monthly Period index).
- **Votes are causal:** TIP 13612U on trailing month-ends; stress score
  from `StressEnsemble.stress_score` on SPY prices through month-end;
  VIX vs its trailing 252d 75th percentile; HY spread vs its trailing
  24m (504d, min_periods 252) median.

## 4. Signal computation (per month-end d)

**Step 1 — regime detection** (causal; FRED legs lagged one month):

- **INFLATION** if `curve(d) = GS10 − TB3MS < 0` (strict) →
  weights `W_INFLATION = (TIP 0.00, stress 0.35, VIX 0.25, HY 0.40)`,
  stress threshold 45.
- Else **HIGH-VOL** if `VIX(d) > 25` (strict) →
  weights `W_HIGHVOL = (0.20, 0.30, 0.10, 0.40)`, stress threshold 45.
- Else **NORMAL** → weights `W_NORMAL = (0.25, 0.25, 0.25, 0.25)`,
  stress threshold 60.

(TIP weight → 0 in inflation: TIPS fell with bonds in 2022, so the TIP
canary is conceptually broken there. Curve inversion is a late but
precise trigger — 2022 remains a known weakness.)

**Step 2 — the four votes** (each 1.0 = bullish/risk-on, 0.0 = bearish):

- (a) TIP 13612U momentum > 0 — `mom_13612u` = mean of 1/3/6/12-month
  returns on TIP month-end closes (Keller convention, no skip).
- (b) stress score < regime threshold (60 normal / 45 stressed).
- (c) VIX < trailing 252d 75th percentile (strict; tighter than median).
- (d) HY spread < trailing 24m median (strict; both legs 1-month lagged).

**Step 3 — weighted score.** `score = Σ w_i·vote_i`, `wsum = Σ w_i` over
the votes with non-NaN inputs (missing votes are excluded and the score
is renormalized: `s = score/wsum`). If `wsum < 1e-9` (no vote available)
→ 100% BIL.

**Step 4 — position mapping:**

- `s ≥ 0.60` → 100% SPY
- `s ≤ 0.35` → 100% BIL
- else → 50% SPY / 50% BIL

## 5. Portfolio construction (per month-end d)

Ternary: 100% SPY, 100% BIL, or 50/50 — driven solely by the normalized
vote score (§4 Step 4). TIP/IEF are never held. Rows always sum to 1.0
(`run_daily_direct` additionally forces any all-zero daily row to 100%
BIL as a safety net).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| `s == 0.60` | Bullish — 100% SPY (`>=`) |
| `s == 0.35` | Bearish — 100% BIL (`<=`) |
| `curve == 0` | Not inflation (strict `< 0`); falls to VIX check |
| `VIX == 25` | Not high-vol (strict `> 25`) |
| `TIP mom == 0`, `VIX == q75`, `HY == median` | Strict inequalities — equality votes bearish (0.0) |
| `stress == threshold` | Strict `<` — equality votes bearish |
| Missing vote input | Vote excluded; score renormalized over available votes |
| All votes missing | 100% BIL |

## 7. Gates/filters

- **Regime gate:** the inflation/high-vol/normal regime selects both the
  vote weights and the stress threshold (§4 Step 1).
- **Regime-aware stress threshold:** 60 in normal regimes, 45 in
  inflation/high-vol regimes (catches 2011/2015/2018-scale drawdowns the
  60 threshold misses).
- No separate absolute-momentum or volatility filter beyond the vote.

## 8. Warmup, validity, and start of track record

- `run()` applies `strip_until_all_tickers_valid` (BIL binds: 2007-05-30).
- `compute_valid_start_date` = the 525th trading day (`25 × 21`) of the
  stripped panel → **2009-06-03**. All indicators need ≤ 504 trading days
  (252d VIX quantile, 504d HY median), so every vote is defined from the
  start date.
- `run_daily_direct` forward-fills monthly weights to daily from that
  start date.
- **Panel contract (Oct 18, 2026): DEFAULT — runner trims to the common
  valid period (benign).** The strategy self-strips (BIL binding) and its
  525-day valid start exceeds every indicator's lookback, so the runner's
  pre-trim to the same date destroys nothing: all signals for dates ≥
  2009-06-03 are bit-identical on the full vs trimmed panel. No code
  follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The vote is recomputed at each
  month-end; the ternary position is held all month.
- **Signal → execution:** monthly weights are ffill'd to daily
  (decision-aligned, unshifted); the runner's `B.shift(1)` applies the
  one-trading-day execution lag. No lookahead (FRED legs carry the
  one-month publication lag, §3).
- **Between signals:** target weights held constant (ffill) on each daily
  trading day.

## 10. Worked example

Month-end d = 2022-09-30. Curve (Aug observation, lagged) = −0.35 < 0 →
INFLATION regime: weights (0.00, 0.35, 0.25, 0.40), stress thr 45.
Votes: TIP 13612U = −0.04 → 0 (weight 0.00 anyway); stress = 52 ≥ 45 → 0;
VIX 31.2 vs 75th pct 28.4 → 0; HY 5.1% vs 24m median 4.6% → 0.
score = 0, wsum = 1.0 → s = 0.00 ≤ 0.35 → 100% BIL for October 2022.

Month-end d = 2019-06-30. Curve positive, VIX 15.1 → NORMAL:
weights 0.25×4, stress thr 60. Votes: TIP mom +0.02 → 1; stress 22 < 60
→ 1; VIX 15.1 < q75 17.8 → 1; HY 4.3% < median 4.5% → 1. s = 1.00 ≥ 0.60
→ 100% SPY for July 2019.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**:

- `adaptive_canary`: **11.99% CAGR / 0.94 Sharpe / −19.30% MaxDD**
  (2009-06-03 → 2026-10-16).

**History:** the file docstring quotes 11.31% / 0.85 / −20.50%
(2009-06 → 2026-10) vs the static multi-canary 9.46% / 0.82 / −19.34%
from the Oct-2026 validation — consistent with the above (the complexity
earned +1.85pp CAGR mainly via fewer VIX-noise false alarms).

## 12. Known deviations from the source

Original research — no paper. Documented spec choices (all OUR SPEC):

1. Regime cutoffs (curve < 0, VIX > 25, stress 45/60, VIX 75th pct,
   score 0.60/0.35) chosen from the 8-episode analysis (assumption A1).
2. HY spread splice (BAMLH0A0HYM2 + BAA−GS10 proxy) and VIX feed as in
   `strategy_multicanary.py` (A2).
3. One-month FRED publication lag on HY spread and curve (FIX 2026-10-12;
   the old code used M's average at M's close, 2–3 days before FRED
   publishes it).
4. IEF is carried in `funds` but unused by the vote (legacy slot).

## 13. Pseudocode

```
INPUT: daily panel P for SPY, BIL, TIP (+ VIX via yfinance, HY/curve via FRED)
STRIP P to first all-valid date (BIL binds: 2007-05-30)
M = month-ends as Period index
for each month-end d in M:
    curve = (GS10 - TB3MS) at d, 1-month lagged
    if curve < 0:                w = (0.00,0.35,0.25,0.40); thr = 45   # inflation
    elif VIX(d) > 25:           w = (0.20,0.30,0.10,0.40); thr = 45   # high-vol
    else:                       w = (0.25,0.25,0.25,0.25); thr = 60   # normal
    votes = [TIP_13612U(d) > 0,
             stress(d) < thr,
             VIX(d) < quantile(VIX, trailing 252d, 0.75),
             HY(d, lagged) < median(HY, trailing 504d, lagged)]
    score = sum(w_i * vote_i) over non-NaN votes; wsum = sum of available w_i
    if wsum < 1e-9: pos = 100% BIL
    else:
        s = score / wsum
        pos = 100% SPY if s >= 0.60 else 100% BIL if s <= 0.35 else 50/50
    emit pos as target weights decided at month-end d
start = 525th trading day of stripped panel (2009-06-03)
ffill monthly positions to daily from start; each month's position takes effect next trading day
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
