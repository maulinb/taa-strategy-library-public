# Implementation Spec — A-RVol Shifter (u/Wongkok 2024, via BestFolio)

**File:** `strategy_rvolshifter.py` (class `RVolShifter`)
**Source:** u/Wongkok (Reddit, 2024), "A-RVol Shifter (BestFolio card)" —
https://bestfolio.app/strategies/rvol-shifter
(BestFolio TAA Scoreboard Sep 2026, row "RVol Shifter Cash-Only":
Sep +8.7%, YTD +2.5%, 1Y −5.3% —
https://bestfolio.app/blog/taa-scoreboard-2026-09).
**Replication status:** labeled reconstruction — the card does not define
RVol, VR, or the credit tripwire, and is silent on the MODERATE→
AGGRESSIVE re-entry; all are assumptions (see §11).
**Spec scope:** the `RVolShifter` class and its 4 registry modes (all
"Cash-Only" variants — the defensive state holds BIL, not a TLT/GLD/XLU/
XLE rotation).

## 1. Modes

Each mode carries its own threshold set `"th"` plus (for `qqqrvol`) a
different RVol source. Tickers are identical across modes except
`signal_vol`.

| Mode | Label | `signal_vol` (RVol source) | Threshold set `th` |
|---|---|---|---|
| `rvolshifter_cashonly` | A-RVol Shifter Cash-Only (scoreboard variant) | SPY | tqqq_to_qld (18.0, 1.25, 0.97); qld_to_def (36.0, 1.40, −0.04); qld_to_aggr (18.0, 1.25, 0.97); def_to_qld (25.0, 0.985) |
| `rvolshifter_vrfix` | … VR tripwire recalibrated | SPY | (18.0, 2.00, 0.97); (36.0, 2.25, −0.04); (18.0, 1.50, 0.97); (25.0, 0.985) |
| `rvolshifter_qqqrvol` | … QQQ-based RVol | QQQ | (18.0, 1.25, 0.97); (36.0, 1.40, −0.04); (18.0, 1.25, 0.97); (25.0, 0.985) |
| `rvolshifter_novr` | … no VR tripwire | SPY | (18.0, None, 0.97); (36.0, None, −0.04); (18.0, None, 0.97); (25.0, 0.985) |

Tuple semantics: `tqqq_to_qld`/`qld_to_aggr` = (rvol%, vr, spy_band);
`qld_to_def` = (rvol%, vr, credit_60d); `def_to_qld` = (rvol%, spy_band).
`vr=None` disables the VR tripwire.

Shared constants: `SMA_DAYS = 200`, `RVOL_DAYS = 20`, `CREDIT_DAYS = 60`.

## 2. Universe (exact tickers and roles)

Per-algorithm roles, declared per mode in `RVOLSHIFTER_MODE_REGISTRY`
(identical tickers across modes except `signal_vol`):

| Role | Ticker |
|---|---|
| `aggressive` | TQQQ (3X Nasdaq-100) |
| `moderate` | QLD (2X Nasdaq-100) |
| `defensive` | BIL (T-bill cash) |
| `signal_equity` | SPY (trend signal source) |
| `signal_vol` | SPY (cashonly/vrfix/novr) or QQQ (qqqrvol) — RVol source |
| `vix` | ^VIX (spot VIX for the VR ratio) |
| `credit` | HYG (credit tripwire source) |

Traded universe = {TQQQ, QLD, BIL}; the other four are signal-only.
Required tickers (deduped): the 3 traded + SPY + signal_vol + ^VIX + HYG.
Missing any required ticker → `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (Yahoo `auto_adjust=True`), declared via
  `DATA_SOURCES` (`"yahoo": [BIL, HYG, QLD, QQQ, SPY, TQQQ, ^VIX]`).
- **Signal calendar:** DAILY. State is re-evaluated every trading day
  from that day's closes; at most **one state transition per day**.
- **Indicators (all trailing-only):**
  - SMA200 = 200-day simple moving average of SPY daily closes.
  - RVol = 20-trading-day std of daily returns of `signal_vol`,
    × √252 × 100 (annualized, in **percent**).
  - VR = spot VIX / RVol.
  - Credit = 60-trading-day total return of HYG (`pct_change(60)`);
    tripwire fires when < −4% (one-way; no credit condition on re-entry).
- No lookahead: the state recorded for day t uses data through t's
  close.

## 4. Signal computation — the 3-state machine (per day t)

States: AGGRESSIVE (100% TQQQ), MODERATE (100% QLD), DEFENSIVE (100%
BIL). Let rv = RVol, v = VR, cr = 60d HYG return, sp = SPY close,
sm = SMA200.

- **AGGRESSIVE → MODERATE** if `rv > t2q_rvol` **or** `v > t2q_vr`
  (if not None) **or** `sp < sm × t2q_band`.
- **MODERATE → DEFENSIVE** if `rv > q2d_rvol` **or** `cr < q2d_credit`
  **or** `v > q2d_vr` (if not None).
- **MODERATE → AGGRESSIVE** (re-entry, assumed mirror image) if
  `rv < q2a_rvol` **and** `sp > sm × q2a_band` **and** `v < q2a_vr`
  (if not None).
- **DEFENSIVE → MODERATE** if `rv < d2q_rvol` **and**
  `sp > sm × d2q_band` — **no VR condition** in the code (see §12.1).

Downshift conditions are checked before re-entry conditions within a
state; only one transition per day. Bands are multiplicative
(`sm × 0.97` = "SPY < SMA200 − 3%"; `sm × 0.985` = "−1.5%").

**Initial state:** AGGRESSIVE on the first valid date; transition logic
applies from day one.

## 5. Portfolio construction (per day t)

- 100% in the single ticker of the current state; everything else 0.
- Daily state machine; the position for day t+1 is the state decided at
  t's close (Convention A — the runner applies the T+1 lag).

## 6. Tie-breaking and comparison-edge summary

No ranking; thresholds are strict inequalities (`>`/`<`). Equality at a
threshold holds the current state.

## 7. Warmup and start of track record

- Declared class-level warmup: `min_history_days = SMA_DAYS + 1 = 201`.
- Code: `run_daily_direct` first does `prices[required].sort_index().
  dropna()` — the first usable date needs **all 7 required tickers**
  valid — then the first valid signal date is the first day with SMA200
  & RVol & VR & 60d HYG all non-NaN (~200 trading days later).
- Binding constraint: TQQQ (launched 2010-02-11) → the honest window
  starts late 2010 (docstring windows: 2010-11-24 → 2026-10-09 pre-fix;
  2010-11-26 → 2026-10-12 post-fix).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** daily (state evaluated every trading day;
  trades only on transitions).
- **Execution:** `run_daily_direct` returns B with **Convention A** —
  B[t] = state decided at close t (no internal shift; the Oct-15 #143
  fix removed the inner `.shift(1)` that used to double-lag with the
  runner). The runner's `_portfolio_returns` applies `B.shift(1)`: the
  position decided at t's close is effective from t+1. Docstring:
  "Signals computed on day t apply to day t+1 (no lookahead)."

## 9. Panel contract

Does **not** override `Algo.prepare_panel`. Relies on the runner's
default contract (trim to the common valid period before `run()`), plus
`strip_until_all_tickers_valid` inside `run()`, plus the additional
full-`dropna()` on required tickers inside `run_daily_direct`. Does not
self-load any data panel.

## 10. Reference results (for validation, not for fitting)

Docstring validation (Oct 2026), **labeled per mode** (post Oct-10 fix,
2026-10-12, window 2010-11-26 → 2026-10-12):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `rvolshifter_cashonly` | 18.82% | 0.582 | −74.53% |
| `rvolshifter_vrfix` | 27.53% | 0.641 | −78.90% |
| `rvolshifter_qqqrvol` | 24.80% | 0.708 | −52.29% |
| `rvolshifter_novr` | 30.92% | 0.663 | −77.82% |

Spot checks vs scoreboard: Sep 2026 ours −0.18% vs Scoreboard +8.70%
(defensive→QLD re-entry timing still differs — a threshold/timing
nuance); YTD 2026 ours +18.85% vs Scoreboard +2.50%.
Pre-fix figure (superseded): 5.59% / 0.2353 / −62.61%
(2010-11-24 → 2026-10-09) — do not use; the Oct-10 fix (defensive-state
trap: dropped VR from the DEF→QLD re-entry, commit a1aaf97) changed
behavior materially.

## 11. Known deviations from source / assumptions

1. **RVol = 20-trading-day realized vol of SPY, annualized, in percent**
   — assumed (card doesn't define). Validated against the scoreboard:
   SPY-based RVol gives YTD 2026 +3.1% vs published +2.5% (QQQ-based
   gives +43.8% — decisively rejected; TQQQ-based degenerates the TQQQ
   state). `qqqrvol` mode keeps the QQQ variant for comparison.
2. **VR = spot VIX / RVol** — assumed.
3. **"credit < −4%" = 60-trading-day total return of HYG below −4%**
   (one-way tripwire; no credit condition on re-entry, matching the
   card) — assumed.
4. **SMA = 200-day SMA of SPY** (the August scoreboard variant is named
   "Wongkok 200SMA") — assumed.
5. **MODERATE → AGGRESSIVE re-entry is the mirror image** of the
   downshift — assumed (card is silent).
6. **BUG NOTE (2026-10-10):** the card's VR tripwires (1.25/1.40) are
   miscalibrated against the empirical VR distribution — VR = spot VIX /
   20d SPY realized vol has median 1.35 (variance risk premium), so the
   downshift tripwire fired on 59% of days and the defensive tripwire on
   45% (138/154 AGGR→MOD and 914/1087 MOD→DEF downshifts were VR-alone;
   ~933 MOD↔DEF round trips). The `vrfix`/`qqqrvol`/`novr` variants
   address this (tail thresholds / QQQ-based RVol with VR median 1.07 /
   VR removed).

## 12. Honest ambiguity flags

1. **Docstring vs code on DEFENSIVE → MODERATE:** the module docstring's
   transition table says "→ MODERATE if RVol < 25% and VR < 1.10 and
   SPY > SMA200 − 1.5%", but the **code has no VR condition** on this
   transition — `def_to_qld = (25.0, 0.985)` is (rvol, spy_band) only,
   and `_compute_daily_weights` unpacks exactly two values. **Follow the
   code** (the Oct-10 fix dropped VR from the DEF→QLD re-entry;
   commit a1aaf97). The docstring table is stale on this point.
2. Re-entry timing vs the scoreboard still differs (Sep 2026: −0.18%
   vs +8.70%) — a threshold/timing nuance, flagged in the docstring.

## 13. Pseudocode

```
INPUT: daily close panel P for [TQQQ, QLD, BIL, SPY, (QQQ), ^VIX, HYG]
P = P.dropna() over required tickers
SMA200 = SPY.rolling(200).mean()
RVOL   = signal_vol.pct_change().rolling(20).std() × √252 × 100
VR     = VIX / RVOL
CREDIT = HYG.pct_change(60)
first = first day all four indicators are non-NaN
state = AGGRESSIVE at first
for each subsequent day t:
    rv, v, cr = RVOL(t), VR(t), CREDIT(t); sp, sm = SPY(t), SMA200(t)
    if state == AGGRESSIVE and (rv > t2q_rvol or (t2q_vr and v > t2q_vr)
                                or sp < sm × t2q_band): state = MODERATE
    elif state == MODERATE:
        if rv > q2d_rvol or cr < q2d_credit or (q2d_vr and v > q2d_vr): state = DEFENSIVE
        elif rv < q2a_rvol and sp > sm × q2a_band and (not q2a_vr or v < q2a_vr):
            state = AGGRESSIVE
    elif state == DEFENSIVE and rv < d2q_rvol and sp > sm × d2q_band: state = MODERATE
    emit 100% in state ticker for t          # Convention A; runner shifts +1 day
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
