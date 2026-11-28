# Implementation Spec — ACA Gold Sleeve (GLD/TLT) Standalone

**File:** `strategy_aca_goldsleeve.py` (classes `ACASingleSleeve` →
`ACAGoldSleeve`, subclassing `StokenACADaily` from `strategy_aca.py`)
**Source:** BestFolio, "ACA Gold Sleeve (GLD/TLT)" variant of Stoken's
ACA — Daily [Dynamic Bond], published Aug 7, 2026
(https://bestfolio.app/strategies/aca); underlying Dick Stoken (2012).
**Replication status:** verified replication.
**Spec scope:** the single registry mode `aca_gold_sleeve`. The file
generalizes the parent's pair loop to an arbitrary pair list at equal
weight (here: one pair at 100%); channel mechanics are inherited
helpers from `strategy_aca.py`.

## 1. Modes

| Mode | Pair | Weight | Upper lookback | Lower lookback | Defensive lower lookback | Cash |
|---|---|---|---|---|---|---|
| `aca_gold_sleeve` | GLD / TLT | 100% | 252d (12-month high) | 126d (6-month low) | 126d | BIL |

Gold's **inverted lookbacks** (long upper window, short lower window)
are the card-specified parameters. `run()` sets `res.mode =
"ACAGoldSleeve"`.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `risk` | GLD |
| `defensive` | TLT |
| `cash` | BIL |

`get_signals` raises `ValueError` if any of the three is missing from
the price panel. DATA_SOURCES yahoo: BIL, GLD, TLT.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes from the runner panel
  (deduped `keep="last"`, sorted).
- **Channels strictly causal:** `upper = P[GLD].shift(1).rolling(252,
  min_periods=252).max()`; `lower = P[GLD].shift(1).rolling(126,
  min_periods=126).min()`; defensive `lower = P[TLT].shift(1).rolling(126,
  min_periods=126).min()` — today's close never enters its own channel;
  warmup is NaN, never zero-filled. (Reuses `StokenACADaily`'s
  `_previous_high` / `_previous_low` helpers.)
- **valid_signal:** date valid only if GLD's upper and lower channels,
  TLT's lower channel, and both prices are non-NaN. Invalid dates emit
  zero weights.
- **Convention A:** weights decided at close d recorded at d; the
  runner's `B.shift(1)` applies the one-trading-day lag (the Oct-15
  #161 fix removed a double-lagging inner shift).

## 4. Signal computation (per trading day d)

Single-pair state machine, `state` initialized risk-on (True):

- If P_GLD(d) > max{GLD closes over [d−252, d−1]} → risk-on → 100% GLD.
- Elif P_GLD(d) < min{GLD closes over [d−126, d−1]} → risk-off.
- Else → hold prior state (**hysteresis**).

If risk-off:
- If P_TLT(d) ≥ min{TLT closes over [d−126, d−1]} (both non-NaN) →
  100% TLT.
- Else → 100% BIL (dynamic bond fallback to cash).

Breakout comparisons strict `>` / `<` (exactly on the channel → hold
prior state); defensive gate `>=`. The single pair's weight `w_each =
1.0/len(pairs) = 1.0`. Per-date weight-sum asserted to 1.0 (tol 1e-10),
else `ValueError`.

## 5. Portfolio construction (per trading day d)

100% in exactly one of {GLD, TLT, BIL}. Fully invested every valid day;
zero weights on warmup/invalid days.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| GLD exactly on its 252d high / 126d low | strict `>`/`<` → hold prior state |
| TLT exactly on its 126d low | `>=` → TLT held |
| Initial state | risk-on (100% GLD) |
| Duplicate index rows | `keep="last"` |

## 7. Gates/filters

The TLT lower-channel gate (dynamic bond → BIL). No momentum gate in
this mode (the VFISX momentum path is not used — this subclasses the
baseline mechanics only).

## 8. Warmup, validity, and start of track record

- **Warmup:** 252 trading days (binding: GLD's 252d upper channel).
- **Track-record start:** `run()` trims to the first date with non-zero
  weights. Reference: **2008-05-16**.
- **Panel contract:** FULL PANEL IN, self-trim — **code follow-up
  pending**. Reasoning: the 252-trading-day Donchian window legitimately
  consumes pre-trim history; the runner's `dropna(how="any")` pre-trim
  would restart the channel warmup at the trim date and delay the first
  valid signal (pretrim bucket (b), heuristic). The strategy already
  self-trims (`valid_signal` mask + trim to first active date). The
  runner should hand this strategy the **untrimmed panel** (via the
  `prepare_panel` contract / WARMUP_CORRECT-style opt-out) and let it
  trim its own track record. **Do NOT modify the strategy code in this
  task** — flagged for the runner-side change per AGENT_PROCEDURES §7.1.

## 9. Rebalance schedule and execution timing

- **Signal cadence:** daily; trades only when the GLD state switches
  (hysteresis keeps positions between switches).
- **Execution:** signal at close d recorded at d; runner `B.shift(1)`
  → effective d+1, no lookahead.

## 10. Worked example

Day d: GLD close 238, prior-252d high 235 → 238 > 235 → risk-on →
100% GLD. Later, GLD close 210, prior-252d high 240, prior-126d low 215
→ 210 < 215 → risk-off: TLT close 91, prior-126d low 93 → 91 < 93 →
bond fails → 100% BIL. If TLT had closed at 94 (≥ 93) → 100% TLT.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
window 2008-05-16 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `aca_gold_sleeve` | 7.58% | 0.47 | −42.30% |

(File docstring's older figure 9.27%/0.5407/−42.30%, 2005-11-18 →
2026-10-09, predates the current runner path — note the start-date
change from 2005-11-18 to 2008-05-16 — and is superseded; the table
above is the reference.)

## 12. Known deviations from the source

None material — subclasses `StokenACADaily`; the card fully specifies
the (inverted) lookbacks. The card calls this "one third of the combined
strategy, not a standalone recommendation" — we implement it standalone
at 100% as the card's analytical sleeve view specifies.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P from runner (dedup keep="last", sort)
upper = P[GLD].shift(1).rolling(252, min_periods=252).max()
lower = P[GLD].shift(1).rolling(126, min_periods=126).min()
dlow  = P[TLT].shift(1).rolling(126, min_periods=126).min()
valid[d] = upper, lower, dlow, P[GLD], P[TLT] all non-NaN at d
state = True
for each trading day d (chronological):
    if not valid[d]:  emit zero; continue
    if P[GLD,d] > upper[d]:      state = True
    elif P[GLD,d] < lower[d]:    state = False
    # else: hold state (hysteresis)
    if state:                    w = {GLD: 1.0}
    elif P[TLT,d] >= dlow[d]:    w = {TLT: 1.0}
    else:                        w = {BIL: 1.0}
    assert sum(w) == 1.0 (tol 1e-10)
    emit w at d            # Convention A: decided at close d; runner shifts 1 day
trim to first nonzero-weight date; X = P.pct_change().add(1)
```
