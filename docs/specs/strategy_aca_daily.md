# Implementation Spec — Stoken's ACA Daily [Dynamic Bond] (BestFolio card)

**File:** `strategy_aca_daily.py` (class `ACADailyDynamicBond`, subclass of
`StokenACADaily` from `strategy_aca.py`)
**Source:** BestFolio, "Stoken's ACA — Daily [Dynamic Bond]", published
Jul 28, 2026 (https://bestfolio.app/strategies/aca); underlying Dick
Stoken (2012), *Active Combined Asset*.
**Replication status:** verified replication.
**Spec scope:** the single registry mode `aca_daily_dynamic_bond`.
**This file is a thin, attributed subclass: no logic is reimplemented.**
All signal, channel, weighting, and timing behavior is inherited from
`StokenACADaily(mode="baseline")` — for the full builder-grade detail,
see `docs/specs/strategy_aca.md` (the `baseline` mode sections). This
spec records only what this file adds or pins.

## 1. Modes

| Mode | Maps to | Pairs | Weight each | Cash |
|---|---|---|---|---|
| `aca_daily_dynamic_bond` | `StokenACADaily(mode="baseline")` | SPY/IEF, GLD/TLT, VNQ/IEF | 1/3 | BIL |

`from_registry("aca_daily_dynamic_bond")` → `ACADailyDynamicBond(config=cfg)`
→ `StokenACADaily.__init__(mode="baseline", cash="BIL", config=cfg)`.
`run()` calls the parent's `run()` and relabels `res.mode =
"ACADailyDynamicBond"`.

## 2. Universe (exact tickers and roles)

Identical to `strategy_aca.py` baseline: SPY/IEF (126d upper / 252d
lower; IEF 252d defensive lower), GLD/TLT (252d upper / 126d lower; TLT
126d defensive lower), VNQ/IEF (126d / 252d; IEF 252d defensive lower),
cash BIL. DATA_SOURCES yahoo: BIL, GLD, IEF, SPY, TLT, VFISX, VNQ.

## 3. Data inputs and point-in-time timing

Inherited unchanged — see `strategy_aca.md` §3. (Note: this file's
DATA_SOURCES lists VFISX, but the baseline path never requires it.)

## 4. Signal computation (per trading day d)

Inherited from `StokenACADaily(mode="baseline")` — see
`strategy_aca.md` §4. Summary: per pair, risk-on above the prior
upper-lookback high, risk-off below the prior lower-lookback low,
hysteresis inside the channel (state starts risk-on); risk-off sleeve
goes to the defensive bond iff the bond holds its own lower Donchian
channel, else to BIL. Strict `>`/`<` breakouts; `>=` for the bond gate.

## 5. Portfolio construction

Inherited: three 1/3 sleeves; each third in exactly one of {risk,
defensive bond, BIL}; weights sum to 1.0 on every valid day (asserted
1e-10).

## 6. Tie-breaking and comparison-edge summary (normative)

Inherited — see `strategy_aca.md` §6 (strict breakout comparisons,
hysteresis, bond `>=`, initial risk-on state, `keep="last"` dedup).

## 7. Gates/filters

The defensive-bond channel gate (bond must hold its lower Donchian
channel or the sleeve goes to BIL) — the "dynamic bond" of the card name.
Inherited; see `strategy_aca.md` §7.

## 8. Warmup, validity, and start of track record

Inherited: ~252-trading-day channel warmup; track record trimmed to
first non-zero-weight date. Reference start: **2008-05-16** (identical
to `strategy_aca.py` baseline — the runner row is byte-identical, §11).
**Panel contract:** same as parent — FULL PANEL IN, self-trim,
**code follow-up pending** (see `strategy_aca.md` §8 for reasoning).

## 9. Rebalance schedule and execution timing

Inherited: daily signal checks; trades only on pair state switches
(card: "averages ~3 trades/year"); Convention A recording with the
runner's one-day shift. See `strategy_aca.md` §9.

## 10. Worked example

Identical mechanics to `strategy_aca.md` §10 (baseline): e.g. SPY above
its prior 126d high → 1/3 SPY; GLD inside its channel holding a prior
risk-off state with TLT above its 126d low → 1/3 TLT; VNQ above its
126d high → 1/3 VNQ.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`),
window 2008-05-16 → 2026-10-16:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `aca_daily_dynamic_bond` | 8.80% | 0.79 | −26.90% |

Byte-identical to `strategy_aca.py` `baseline` (same code path, as
expected for the thin subclass). File docstring's older figure
(9.35%/0.8201/−26.83%, 2005-11-18 → 2026-10-09) predates the current
runner path and is superseded.

## 12. Known deviations from the source

None — thin subclass of the verified baseline; no logic reimplemented.
The BestFolio card's "averages ~3 trades/year" is card context, not a
coded parameter.

## 13. Pseudocode

```
See docs/specs/strategy_aca.md §13 (baseline mode) — this file adds no logic.
Construction only:
  algo = ACADailyDynamicBond.from_registry("aca_daily_dynamic_bond")
       = StokenACADaily(mode="baseline", cash="BIL", config=registry_cfg)
  res = algo.run(prices)          # parent run(); res.mode relabeled "ACADailyDynamicBond"
```
