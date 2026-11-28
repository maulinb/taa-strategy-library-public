# Implementation Spec — AQR "Sin a Little" (Mild Factor Timing)

**File:** `strategy_sinalittle.py` (class `SinALittle`)
**Source:** Clifford Asness, Antti Ilmanen & Thomas Maloney, "Market Timing:
Sin a Little" (AQR; Journal of Investment Management 2017; white paper 2015).
https://www.aqr.com/Insights/Research/Journal-Article/Market-Timing-Sin-a-Little
**Replication status:** labeled reconstruction (the paper's headline design is
a Shiller-E/P-vs-median value signal on the equity market with 50%/150%
floors/caps; this ETF implementation is an honest proxy of its "mild
contrarian value tilt + momentum conflict resolution" idea).
**Spec scope:** the single mode `sinalittle_base`.

## 1. Modes

| Mode | Base | Tilt |
|---|---|---|
| `sinalittle_base` | 60/40 SPY/AGG | contrarian value-spread tilt of up to ±15pp, momentum-gated |

Per-mode parameter table:

| Parameter | Value |
|---|---|
| `base_equity` | 0.60 |
| `max_tilt` | 0.15 (±15pp contrarian tilt — "sin a little") |
| `spread_months` | 12 (trailing window for the value spread) |
| `z_months` | 60 (trailing history for the z-score) |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Use |
|---|---|---|
| `stocks` | SPY | equity leg of the 60/40 base (and the momentum-gate asset) |
| `bonds` | AGG | bond leg of the 60/40 base |
| `value` | IVE | value leg of the spread (signal-only, never held) |
| `growth` | IVW | growth leg of the spread (signal-only, never held) |

**Registry note / ambiguity flag:** `MODE_REGISTRY = {k: SinALittle for k in
MODE_PARAMS}` — the registry maps mode name → the **class**, not a config
dict; the per-mode config lives in `MODE_PARAMS`. Follow the CODE: callers
must route through `SinALittle.from_registry(mode)`, which copies
`MODE_PARAMS[mode]`. This is inconsistent with the library's normal
mode-name → config-dict registry convention.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for SPY, AGG, IVE, IVW (Yahoo via
  the runner's panel).
- **Monthly panel:** trading-days-only daily frame (weekend rows dropped),
  reduced to the last trading close of each month, forward-filled.

All spread/momentum quantities are causal at each month-end t:

1. **Value spread:** `S(t) = R12(IVE, t) − R12(IVW, t)`
   (trailing-12m total return of value minus growth) — our proxy for the
   paper's Shiller E/P deviation from median.
2. **Z-score:** `z(t) = (S(t) − mean(S[t−60…t−1])) / std(S[t−60…t−1])`
   (60-month trailing history of PRIOR months only — no lookahead).
3. **Contrarian tilt:** `tilt(t) = −0.15 × clip(z(t), −1, +1)`
   (cheap value ⇔ spread low ⇔ z<0 ⇒ tilt>0 ⇒ MORE equity).
4. **Momentum gate:** `m(t)` = SPY return from t−13 to t−1 (12-1 momentum,
   skipping the most recent month). If `sign(m(t)) ≠ sign(tilt(t))` and
   `tilt(t) ≠ 0`: `tilt(t) *= 0.5` (momentum opposes the value signal →
   halve the sin). If z or m is NaN, or the spread history's std is 0:
   tilt = 0.
5. **Weights:** `w_SPY = clip(0.60 + tilt(t), 0.45, 0.75)`; `w_AGG = 1 − w_SPY`.
   IVE/IVW are signal-only and never held (their B columns stay 0).
- Monthly rebalance; the strategy asserts active-day weights sum to 1.0
  (tolerance 1e-10).

## 4. Execution timing

**Convention A:** B[t] = weights decided at month-end t's close; the
runner's `B.shift(1)` applies the one-day execution lag. Daily positions
are the monthly weights forward-filled onto the daily index.

## 5. Warmup

First live signal requires **72 months of all-investable-valid monthly
history** (`need = spread_n + z_n = 12 + 60`) before the first month-end
signal. No `min_history_months` is set on the class — the 72-month gate is
enforced internally in `_compute_monthly_weights` (raises "Insufficient
history for z-window" if never satisfied).

## 6. Panel contract

**Runner default panel.** `run()` calls `self.strip_until_all_tickers_valid(S)`
(trim to the common valid period for all four tickers) before computing —
the runner's default panel contract. No `prepare_panel` override, no
self-loading.

## 7. Reference results (for validation, not for fitting)

**Not recorded in the docstring — re-run before quoting.** The docstring
states only: "Validation: measured in main() on first clean run; figures
to be recorded here". The paper's own verdict is pessimistic and is the
qualitative target: pure value timing Sharpe 0.37 vs 0.38 buy-and-hold
(1900–2015), value+momentum 0.43 — expect at best a modest improvement over
60/40, and treat outperformance with skepticism.

## 8. Known deviations / ambiguity flags

1. **Value proxy:** IVE/IVW spread as the value proxy (paper: Shiller E/P
   deviation from median) — our specification.
2. **60-month z-window, ±15pp tilt cap, linear z-to-tilt mapping, 12-1
   momentum gate with 50% haircut:** all our specification (paper: 50%/150%
   floors/caps on a different signal).
3. **Registry shape:** `MODE_REGISTRY` maps mode → class, not mode → config
   dict (see §2 flag).
4. **No own-numbers in the docstring** (see §7).

## 9. Pseudocode

```
INPUT: daily closes SPY, AGG, IVE, IVW (runner panel)
px_m = last trading close of each month (weekday-only, ffilled)
for each month-end t (after 72 valid months):
    S(t)   = R12(IVE,t) - R12(IVW,t)
    z(t)   = (S(t) - mean(S[t-60..t-1])) / std(S[t-60..t-1])
    tilt   = -0.15 * clip(z, -1, +1)
    m(t)   = SPY return from t-13 to t-1          # 12-1 momentum
    if tilt != 0 and sign(m) != sign(tilt): tilt *= 0.5
    w_SPY  = clip(0.60 + tilt, 0.45, 0.75); w_AGG = 1 - w_SPY
    B[t]   = (w_SPY SPY, w_AGG AGG; IVE/IVW 0)
# Runner B.shift(1): one-day execution lag; ffilled between month-ends.
```
