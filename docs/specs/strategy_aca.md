# Implementation Spec — Stoken's Active Combined Asset (ACA), Daily Donchian

**File:** `strategy_aca.py` (class `StokenACADaily`)
**Source:** Dick Stoken (2012), *Survival of the Fittest for Investors*
(book).
**Replication status:** verified replication. No paper figure on file;
file docstring compares vs SPY buy-and-hold and SPY-200D on the same
window.
**Spec scope:** both modes in `ACA_MODE_REGISTRY` (`baseline`,
`vfisx_momentum`). Daily Donchian state-machine with hysteresis — NOT a
monthly strategy. (The monthly-comparison framing in the file's top
docstring refers to the `__main__` comparison script, not the signal
cadence.)

## 1. Modes

| Mode | Defensive sleeve when risk-off | Extra condition on the defensive bond | Registry `tickers` |
|---|---|---|---|
| `baseline` | IEF (for SPY, VNQ) / TLT (for GLD); else BIL | defensive bond must hold its own lower Donchian channel, else sleeve → BIL | `{"cash": "BIL", "fallback_cash": "VFISX"}` |
| `vfisx_momentum` | IEF / TLT; else VFISX | bond must hold its lower channel **AND** its 1/3/6/12m composite momentum ≥ VFISX's, else sleeve → VFISX | same |

Result `mode` labels set by `run()`: `baseline` →
`"StokenACABaseline"`; `vfisx_momentum` →
`"StokenACADailyDynamicBondVFISX"`.

## 2. Universe (exact tickers and roles)

Three risk/defensive pairs (hardcoded in `self.pairs`; tickers are
literals in the pair definitions, cash roles come from the registry):

| Pair | Risk | Defensive | Upper lookback | Lower lookback | Defensive lower lookback |
|---|---|---|---|---|---|
| stocks | SPY | IEF | 126d | 252d | 252d |
| gold | GLD | TLT | 252d | 126d | 126d |
| REITs | VNQ | IEF | 126d | 252d | 252d |

Cash: `cash` = BIL (baseline), `fallback_cash` = VFISX (vfisx_momentum
fallback). `_required_tickers()` = SPY, IEF, GLD, TLT, VNQ, BIL (+ VFISX
in vfisx mode); `get_signals` raises `ValueError` if any is missing.
DATA_SOURCES yahoo: BIL, GLD, IEF, SPY, TLT, VFISX, VNQ.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes from the runner panel
  (`run(prices)`; deduped `keep="last"`, sorted).
- **Channels are strictly causal:** upper/lower = prior-day-shifted
  rolling max/min (`series.shift(1).rolling(L, min_periods=L)`), so the
  channel value at date d uses closes d−L…d−1 only — today's close is
  never in its own channel. `min_periods=L` → warmup is NaN, never
  zero-filled.
- **valid_signal mask:** a date is a valid signal date only if ALL of
  the following are non-NaN: each risk asset's upper and lower channel,
  each defensive bond's lower channel, each risk and defensive price
  (and in vfisx mode: composite momentum of IEF, TLT, VFISX). Dates
  failing the mask are skipped with zero weights — missing channel
  history is NEVER read as "risk-on" (the old bug this mask fixed).
- **Convention A:** `B[t]` = weights DECIDED at close t; the runner's
  `B.shift(1)` applies the one-trading-day execution lag (the Oct-15
  #140 fix removed an inner shift that had double-lagged by two days).

## 4. Signal computation (per trading day d)

Per pair (risk R, defensive D), with state `S_R(d)` ∈ {risk-on,
risk-off}, initialized **True** (risk-on) for SPY, GLD, VNQ:

- Upper_R(d) = max close of R over [d−upper_lookback, d−1]
- Lower_R(d) = min close of R over [d−lower_lookback, d−1]
- If P_R(d) > Upper_R(d) → risk-on.
  Elif P_R(d) < Lower_R(d) → risk-off.
  Else → hold previous state `S_R(d−1)` (**hysteresis** — no signal
  inside the channel).
- State persists across days (a single `state` dict over the whole
  history; per-pair).

If risk-on → sleeve weight 1/3 on R.
If risk-off:
- `defensive_valid` = Lower_D(d) and P_D(d) non-NaN AND P_D(d) ≥
  Lower_D(d) (bond holds its own lower channel).
- baseline: `defensive_valid` → 1/3 on D, else 1/3 on BIL.
- vfisx_momentum: additionally `momentum_valid` =
  `comp_mom_D(d) ≥ comp_mom_VFISX(d)` (both non-NaN), where
  `comp_mom_X(d) = mean( ret21_X(d), ret63_X(d), ret126_X(d),
  ret252_X(d) )` with `skipna=False` (ALL four horizons must be valid).
  `defensive_valid and momentum_valid` → 1/3 on D, else 1/3 on VFISX.

Comparisons are strict `>` / `<` for the breakout (exactly on the
channel → hold prior state); `>=` for the defensive bond holding its
lower channel and for the momentum comparison.

Each pair contributes exactly 1/3; on valid dates the three sleeves sum
to 1.0 (asserted to 1e-10 per date, else `ValueError`).

## 5. Portfolio construction (per trading day d)

Equal-weight thirds across the three pairs; each third is in exactly one
of {risk asset, defensive bond, cash}. Fully invested every valid day —
no residual. On invalid (warmup) days: zero weights (no position).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Price exactly on upper/lower channel | strict `>`/`<` → hold prior state (hysteresis) |
| Defensive bond exactly on its lower channel | `>=` → bond held (valid) |
| Composite momentum exactly equal | `>=` → defensive bond held |
| Initial state before any breakout | risk-on (True) for all three pairs |
| Composite momentum with any NaN horizon | NaN overall (`skipna=False`) → date invalid (vfisx mode) |
| Duplicate index rows | `keep="last"` |

## 7. Gates/filters

- **Defensive-bond channel gate** (both modes): the bond must hold its
  own lower Donchian channel or the sleeve goes to cash — the "dynamic
  bond" mechanism.
- **VFISX momentum gate** (vfisx_momentum only): bond's 1/3/6/12m
  composite momentum must be ≥ VFISX's, else the sleeve goes to VFISX.
- No portfolio-level gate.

## 8. Warmup, validity, and start of track record

- **Warmup:** the binding channel is the 252-trading-day lower/upper
  window → ~252 trading days before the first valid signal date; vfisx
  mode additionally needs 252 days for the 12m momentum horizon (same
  binding length).
- **Track-record start:** `run()` trims to `first_active` = first date
  with non-zero weights. Reference: **2008-05-16** (both modes).
- **Panel contract:** FULL PANEL IN, self-trim — **code follow-up
  pending**. Reasoning: the Donchian channels are 126/252-trading-day
  rolling windows that legitimately consume pre-trim history; the
  runner's `dropna(how="any")` pre-trim would restart every channel
  warmup at the trim date and delay the first valid signal by up to 252
  trading days (pretrim bucket (b), heuristic). The strategy already
  self-trims correctly (`valid_signal` mask + trim to `first_active`).
  The runner should hand this strategy the **untrimmed panel** (via the
  `prepare_panel` contract / WARMUP_CORRECT-style opt-out) and let it
  trim its own track record. **Do NOT modify the strategy code in this
  task** — flagged for the runner-side change per AGENT_PROCEDURES §7.1.

## 9. Rebalance schedule and execution timing

- **Signal cadence:** DAILY — channels are checked every trading day;
  trades occur only when a pair's state switches (file docstring: "Averages
  ~3 trades/year" per the BestFolio card).
- **Execution:** signal decided at close d recorded in `B` at d; the
  runner's `B.shift(1)` applies the one-trading-day lag (effective d+1,
  no lookahead).
- **Hysteresis** means positions persist for months/years between
  switches; there is no periodic rebalancing.

## 10. Worked example

Day d: SPY close 505, prior-126d high 498 → 505 > 498 → SPY sleeve
risk-on → 1/3 SPY. GLD close 240, prior-252d high 245, prior-126d low
225 → inside channel → hold prior state (suppose risk-off from an
earlier breakdown): check TLT — TLT close 92, prior-126d low 90 →
92 ≥ 90 → defensive valid → 1/3 TLT (baseline). VNQ close 88,
prior-126d high 85 → 88 > 85 → risk-on → 1/3 VNQ. Portfolio: SPY 1/3,
TLT 1/3, VNQ 1/3. In vfisx_momentum mode, the TLT third would
additionally require comp_mom(TLT) ≥ comp_mom(VFISX), else 1/3 VFISX.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
window 2008-05-16 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `baseline` | 8.80% | 0.79 | −26.90% |
| `vfisx_momentum` | 8.34% | 0.78 | −18.77% |

(File docstring's older baseline figure 8.94%/0.7744/−26.34% from
2008-06-02 → 2026-10-08 predates the current runner path and is
superseded — the table above is the reference.)

## 12. Known deviations from the source

Verified replication per the file; no paper figure on file to deviate
from. Execution is T+1 (library no-lookahead convention).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P from runner (dedup, keep="last", sort)
pairs = [(SPY,IEF,126,252,252), (GLD,TLT,252,126,126), (VNQ,IEF,126,252,252)]
for (R, D, U, L, DL) in pairs:
    upper[R] = P[R].shift(1).rolling(U, min_periods=U).max()   # strictly causal
    lower[R] = P[R].shift(1).rolling(L, min_periods=L).min()
    lower[D] = P[D].shift(1).rolling(DL, min_periods=DL).min()
if vfisx mode: compMom[X] = mean(ret21, ret63, ret126, ret252) for X in {IEF,TLT,VFISX}  # skipna=False
valid[d] = all channels non-NaN and all R/D prices non-NaN (and compMoms non-NaN in vfisx mode)
state = {SPY: True, GLD: True, VNQ: True}
for each trading day d (chronological):
    if not valid[d]:  emit zero weights; continue
    for (R, D, U, L, DL) in pairs:
        if P[R,d] > upper[R,d]:      s = True
        elif P[R,d] < lower[R,d]:    s = False
        else:                        s = state[R]        # hysteresis
        state[R] = s
        if s:  w[R] += 1/3
        else:
            bondOK = P[D,d] >= lower[D,d]               # defensive holds its channel
            if baseline:      w[D if bondOK else BIL] += 1/3
            else:  momOK = compMom[D,d] >= compMom[VFISX,d]
                   w[D if (bondOK and momOK) else VFISX] += 1/3
    assert sum(w) == 1.0 (tol 1e-10)
    emit w at d            # Convention A: decided at close d; runner shifts 1 day
trim to first date with nonzero weights; X = P.pct_change().add(1)
```
