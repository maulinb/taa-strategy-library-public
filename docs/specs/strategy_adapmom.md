# Implementation Spec — Adaptive Momentum (AdapMom)

**File:** `strategy_adapmom.py` (class `AdaptiveMomentum`)
**Source:** Original research — user's 4m/4m momentum idea with vol-adaptive
overlay (Oct 10, 2026). No paper; all thresholds are OUR SPEC.
**Replication status:** original research (unmapped in the paper map).
**Spec scope:** all 9 registry modes.

## 1. Modes

All modes share the SPY/BIL binary pair, quarterly rebalance clock, and
crisis-override machinery (where applicable). Differences:

| Mode | Momentum signal (quarterly) | Crisis override |
|---|---|---|
| `adapmom_fixed` | Fixed 4m lookback: `mom4 > 0` | No |
| `adapmom_vol` | Vol-adaptive lookback: calm → `mom4`, normal → `mom8`, stressed → `mom12`, with 5% hurdle when stressed | No |
| `adapmom_crisis` | Fixed 4m: `mom4 > 0` | Yes (monthly; re-enter on `mom4 > 0`) |
| `adapmom_both` | Vol-adaptive lookback (as `adapmom_vol`) | Yes (monthly; re-enter on `mom4 > 0`) |
| `adapmom_13612_fixed` | Equal-weight 13612 score > 0 (Keller HAA convention) | No |
| `adapmom_13612_adaptive` | Vol-regime-weighted 13612 score > 0 | No |
| `adapmom_full` | Vol-regime-weighted 13612 score > 0 (quarterly) | Yes (monthly; re-enter on adaptive score > 0) |
| `adapmom_event` | Event-recency lookback: 12m default, 6m if event 2–3m ago, 3m if event ≤1m ago | No |
| `adapmom_event_full` | Event-recency lookback (as `adapmom_event`) | Yes (monthly; re-enter on event-momentum > 0) |

Labels/citations are per-mode in `ADAPMOM_MODE_REGISTRY` (all "Original
research"; 13612 modes cite the Keller HAA 13612U convention from
`strategy_haa3.py`).

## 2. Universe (exact tickers and roles)

| Role | Ticker | Purpose |
|---|---|---|
| equity | `SPY` | Risk asset: momentum signal source and the long leg |
| cash | `BIL` | T-bill cash: the defensive leg |
| vix | `^VIX` | Vol-regime signal: crisis override + event detection |

All modes use the same `_TICKERS` dict. If SPY or BIL is missing from the
input panel, `compute_valid_start_date` raises `ValueError`. VIX is loaded
frame-first (`_get_vix`): from the price panel if present, else
`data/vix_cache.csv`, else a yfinance download; if VIX is entirely missing,
the crisis override falls back to the SPY 3m-return leg only (§7).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for SPY/BIL (from the runner panel); VIX daily
  (frame-first, §2).
- **Signal calendar:** signals are computed at **month-ends** (actual last
  trading day: `groupby(index.to_period("M")).tail(1)`), but position
  changes only take effect at **quarter-ends** (Mar/Jun/Sep/Dec), carried
  forward between (§9). The crisis override is evaluated **monthly**.
- **All inputs trailing only:** momentum legs skip the most recent month;
  vol is a 63-trading-day rolling std; VIX is the month-end close ffill'd;
  event detection uses data known at month-end d. No lookahead.
- **No weights before sufficient history:** `sig_m` stays NaN until the
  momentum/vol legs are valid; the crisis override never emits weights
  during warmup (guarded to months where a quarterly signal exists).

## 4. Signal computation (per month-end d)

Let `spy_m` be SPY month-end closes (actual last trading days).

**Step 1 — momentum legs (1-month skip, 12-1 logic):**

- `mom3(d)` = P(d−1)/P(d−4) − 1 (months d−3..d−1)
- `mom4(d)` = P(d−1)/P(d−5) − 1 (months d−4..d−1)
- `mom6(d)` = P(d−1)/P(d−7) − 1
- `mom8(d)` = P(d−1)/P(d−9) − 1
- `mom12(d)` = P(d−1)/P(d−13) − 1

**Step 2 — 13612 legs (Keller convention, NO skip):**
`r1/r3/r6/r12` = 1/3/6/12-month pct changes; `score_eq = (r1+r3+r6+r12)/4`.
Valid only when all four legs are non-NaN.

**Step 3 — 3m realized vol (annualized, trailing):**
`vol(d)` = std of daily SPY returns over trailing 63 trading days × √252,
taken at month-end. Regimes: **calm** `vol < 15%`; **normal** 15–25%;
**stressed** `vol > 25%`. Before vol history exists → treated as normal
(equal weights / fixed 4m fallback, [A3]).

**Step 4 — vol-adaptive 13612 score** (`adapmom_13612_adaptive`,
`adapmom_full`): legs re-weighted by regime —
calm `[0.4, 0.3, 0.2, 0.1]`, normal `[0.25]×4`, stressed `[0.1, 0.2, 0.3, 0.4]`;
pre-vol-history → equal weights.

**Step 5 — event detection** (`adapmom_event`, `adapmom_event_full`;
all OUR SPEC, trailing only). At month-end d, an event fires if ANY of:

- SPY monthly return < −8% (major drop)
- SPY monthly return > +10% (parabolic gain)
- VIX up > 10 points month-over-month

Recency buckets: event at d or d−1 → **3m** window (`mom3`); event at d−2
or d−3 (but none more recent) → **6m** window (`mom6`); no event in the
last 3 months → **12m** window (`mom12`).

**Step 6 — per-mode monthly long signal** `sig_m(d) ∈ {0, 1, NaN}`
(1.0 = long SPY):

- `fixed`/`crisis`: `(mom4 > 0)`
- `vol`/`both`: lookback = `mom4` (calm) / `mom8` (normal) / `mom12`
  (stressed); hurdle = 0.05 when stressed else 0.0; signal =
  `(lookback_mom > hurdle)`; pre-vol-history → `mom4` with hurdle 0
- `13612_fixed`: `(score_eq > 0)`
- `13612_adaptive`/`full`: `(score_ad > 0)`
- `event`/`event_full`: `(mom_event > 0)` with the recency-picked window

`NaN` wherever the underlying legs are invalid (no signal emitted).

**Step 7 — quarterly clock:** `sig_m` is kept only at quarter-ends
(`month % 3 == 0`) and forward-filled: positions change only in
Mar/Jun/Sep/Dec.

**Step 8 — crisis override** (`crisis`, `both`, `full`, `event_full`;
evaluated MONTHLY): trigger = `VIX > 30` OR `SPY 3m return < −15%`.
A latch state machine enters crisis on trigger and releases only when
`VIX < 25` (or VIX missing) **AND** the mode's re-entry condition holds
(`mom4 > 0` for crisis/both; `score_ad > 0` for full; `mom_event > 0` for
event_full). Crisis months force the signal to 0.0 (100% BIL), but only
where a quarterly signal already exists (never during warmup).

## 5. Portfolio construction (per quarter-end)

Binary: `w_SPY = sig` (1.0 or 0.0), `w_BIL = 1 − sig`. No leverage, no
partial positions, no shorting. Rows with `sig_m = NaN` emit zero weights
(pre-signal warmup). Active rows always sum to 1.0 (verified to 1e-10).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| `mom == 0` / `score == 0` | Strict `> 0` — exactly 0.0 means BIL |
| `mom == hurdle` (stressed) | Strict `>` — equality means BIL |
| VIX exactly 30 / 25 | Trigger is `> 30` (30.0 does not trigger); release is `< 25` (25.0 does not release) |
| 3m return exactly −15% | `< −0.15` strict — −15.0% does not trigger |
| Vol exactly 15% / 25% | `calm = vol < 15%`, `stressed = vol > 25%`; exactly 15%/25% → normal |
| VIX exactly 15 / 25 (volregime n/a — this file) | n/a |
| VIX missing | Crisis uses the SPY 3m-return leg only; release VIX condition treated as satisfied |
| Vol history missing | Normal regime; `vol`-mode lookback falls back to `mom4`; adaptive-13612 weights fall back to equal |
| Event at exactly d−1 vs d−2 | d/d−1 → 3m; d−2/d−3 → 6m (inclusive boundaries as coded) |

## 7. Gates/filters

- **Crisis override** (4 modes, §4 Step 8): monthly-evaluated latch to
  100% BIL on VIX > 30 or 3m return < −15%; mode-dependent re-entry.
- **Stress hurdle** (`vol`/`both` modes): momentum must exceed +5% (not
  just 0) when vol is stressed.
- **Absolute gate:** implicit — every signal is `> 0` / `> hurdle`, so
  non-positive momentum always means BIL.

## 8. Warmup, validity, and start of track record

- `run()` first applies `strip_until_all_tickers_valid` (all panel columns
  — SPY, BIL, ^VIX; VIX from 1990 is non-binding, so BIL's 2007-05-30
  binds).
- `compute_valid_start_date` = the 14th valid month-end of SPY/BIL
  (`need = 14`: 12m lookback + skip margin + vol warmup).
- `run_daily_direct` computes monthly signals on the stripped panel and
  forward-fills to daily from that start date. The reference track records
  start **2008-06-30** (14th month-end after 2007-05-30) for all 9 modes.
- **Panel contract (Oct 18, 2026): DEFAULT — runner trims to the common
  valid period.** The strategy's own `run()` strips to first-all-valid
  (SPY/BIL) before computing anything, and the binding ticker (BIL) is the
  same under the runner's pre-trim — the trim is benign and identical
  either way. The strategy is panel-relative by design (momentum legs are
  computed on the panel as given; pre-signal months emit NaN/zero, never
  backfilled). No code follow-up needed. Note for builders: reference
  numbers assume the trimmed panel; feeding a longer panel would move the
  strip date only if an earlier common-valid date existed (it cannot —
  BIL starts 2007-05-30).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** quarterly. Signals are recomputed at
  Mar/Jun/Sep/Dec month-ends and carried forward (ffill) through the
  quarter. (The file docstring notes the user's "4-month hold" was
  implemented as quarterly 3-month rebalance per the task spec — labeled
  deviation [A1].)
- **Crisis override:** evaluated monthly — it can move the portfolio to
  BIL in any month, overriding the quarterly signal; re-entry also
  monthly.
- **Signal → execution (Convention A):** `B_d[t]` = weights decided at
  close t (unshifted monthly weights ffill'd to daily). The runner's
  `B.shift(1)` applies the one-trading-day execution lag. No lookahead.
- **Between signals:** target weights held constant (ffill) on each daily
  trading day.

## 10. Worked example

`adapmom_vol`, quarter-end d = 2020-03-31. 3m realized vol = 68%
(stressed) → lookback `mom12`, hurdle 0.05. `mom12(2020-03-31)` =
P(Feb-2020)/P(Feb-2019) − 1 = +0.021 → 0.021 < 0.05 → signal 0.0 → 100%
BIL for Q2 2020. (The docstring's showcase: the stressed 12m window
treated the crash as a blip; the quarterly clock then re-entered on the
next valid positive signal.)

`adapmom_event`, d = 2020-03-31: SPY March return −12.5% < −8% → event at
d → 3m window. `mom3` = P(Feb-2020)/P(Nov-2019) − 1 = −0.09 < 0 → 100% BIL.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(all modes 2008-06-30 → 2026-10-16):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `adapmom_fixed` | 7.87% | 0.55 | −38.17% |
| `adapmom_vol` | 10.68% | 0.71 | −33.72% |
| `adapmom_crisis` | 6.46% | 0.53 | −22.26% |
| `adapmom_both` | 8.77% | 0.74 | −22.26% |
| `adapmom_13612_fixed` | 8.74% | 0.62 | −33.72% |
| `adapmom_13612_adaptive` | 7.96% | 0.57 | −33.72% |
| `adapmom_full` | 8.17% | 0.70 | −19.35% |
| `adapmom_event` | 6.00% | 0.42 | −33.72% |
| `adapmom_event_full` | 6.93% | 0.57 | −19.60% |

**History:** the file docstring quotes `adapmom_vol` 11.47% / 0.74 /
−33.72% (2008-07 → 2026-10) vs SPY 10.77% / 0.55 / −55.19% from the
Oct-10 validation; the figures above supersede it (Convention A timing).

## 12. Known deviations from the source

Original research — no paper. Documented spec choices (all OUR SPEC):
1. **[A1]** The user's "4-month hold" is implemented as quarterly
   (3-month) rebalance per the task spec.
2. **[A2]** Crisis is evaluated monthly (risk override) while momentum is
   quarterly.
3. **[A3]** Before vol history exists, vol modes fall back to fixed 4m /
   equal 13612 weights.
4. **[A4]** Event detection (drop < −8%, gain > +10%, VIX jump > 10 pts)
   and the 12m/6m/3m recency windows are the user's insight with our
   thresholds.
5. 13612 uses the Keller HAA convention (no month skip), matching
   `strategy_haa3.py` and the rest of the library.

## 13. Pseudocode

```
INPUT: daily panel P for SPY, BIL, ^VIX   # runner-trimmed to common valid period (§8)
STRIP P to first all-valid date (BIL binds: 2007-05-30)
M = actual last trading day of each month in P
spy_m = SPY month-end closes
for each month-end d in M:
    momK(d) = spy_m(d-1)/spy_m(d-K-1) - 1 for K in {3,4,6,8,12}   # 1-month skip
    r1,r3,r6,r12 = 1/3/6/12m pct changes; score_eq = mean         # no skip
    vol(d) = std(daily SPY rets, trailing 63d) * sqrt(252)
    regime = calm (vol<15%) / normal / stressed (vol>25%)
    score_ad = regime-weighted mean of (r1,r3,r6,r12)
    event(d) = (ret1m < -8%) | (ret1m > +10%) | (VIX up > 10pts MoM)
    mom_event(d) = mom3 if event at d/d-1; mom6 if event at d-2/d-3; else mom12
    per mode: sig_m(d) = (mode's momentum > mode's hurdle), NaN if legs invalid
    keep sig_m only at quarter-ends (Mar/Jun/Sep/Dec); ffill
    # crisis override (monthly), modes crisis/both/full/event_full:
    latch: enter if VIX>30 or ret3m<-15%; exit if (VIX<25 or VIX missing)
           AND mode re-entry (mom4>0 / score_ad>0 / mom_event>0)
    if in crisis and sig_m(d) is not NaN: sig_m(d) = 0.0
B = 0; B[sig_m notna, SPY] = sig_m; B[sig_m notna, BIL] = 1 - sig_m
ffill B to daily from the 14th valid month-end (2008-06-30)
each month's weights take effect from the next trading day (runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
