# Implementation Spec — HAA-Simple Leveraged 2x (QLD)

**File:** `strategy_haa_simple2x.py` (class `HAASimple2x(HybridAssetAllocation)`)
**Source:** BestFolio (2026), "HAA-Simple Leveraged 2x (QLD)" variant of
HAA — card published Aug 25, 2026 ("added by subscriber request"):
https://bestfolio.app/strategies/haa; local PDF:
`docs/literature/priority/bestfolio-haa.pdf`.
**Replication status:** verified (with the simulated-episode caveat, §12).
**Spec scope:** the single registry mode `haa_simple_2x_qld`. Subclasses
`HybridAssetAllocation` (`strategy_haa3.py`) as a single-asset HAA-Simple
on SPY, with the selected equity sleeve executed via QLD.

## 1. Modes

| Mode | Signal | Execution | Defense |
|---|---|---|---|
| `haa_simple_2x_qld` | TIP canary + SPY 13612U momentum (1x underlying) | QLD (2x Nasdaq-100) when risk-on | best of IEF/BIL by 13612U (unleveraged) |

Exactly one registry mode. The gate reads the broad market (SPY 1x), not
the Nasdaq: the equity sleeve is held via QLD only while both the TIP
canary and SPY's own 13612U momentum are positive.

## 2. Universe (exact tickers and roles)

The file's `_TICKERS` role dict:

- `signal` → `SPY` (momentum signal asset, 1x underlying)
- `hold` → `QLD` (leveraged hold asset, 2x Nasdaq-100)
- `cash` → `BIL` (cash-like asset / defensive fallback)

Registry entry lists:
- **offensive_assets (signal):** `[SPY]`, `top_offensive = 1`
- **defensive_assets:** `[IEF, BIL]`
- **canary_assets / non_investable_assets:** `[TIP]` (scored, not held)

The constructor passes `offensive_assets=[SPY]`, `defensive_assets=[IEF,
BIL]`, `canary_assets=[TIP]`, `non_investable_assets=[TIP]`,
`top_offensive=1`, `cash_like_asset=BIL` (explicit), then performs the
**execution substitution**: `investable = (investable − {SPY}) ∪ {QLD}`;
monthly weights' SPY column is renamed to QLD
(`B.rename(columns={SPY: QLD})`); `PANEL_UNIVERSE` gains QLD (same
FX-HAA2X-01 pattern as gold2x; SPY stays in the universe for scoring).

## 3. Data inputs and point-in-time timing

Inherited: daily adjusted closes; month-ends = actual last trading day of
each calendar month; 13612U on monthly closes; no lookahead. QLD (incepted
Jun 2006) is the binding ticker — the reference window starts 2008-05-30.

⚠️ `compute_valid_start_date` (inherited) checks the 13-month history of
SPY/IEF/BIL/TIP only — **not QLD**. Under the runner's default panel
contract the mode's panel (which includes QLD via `PANEL_UNIVERSE`) is
trimmed to the common valid period anyway, so the effective track record
starts at QLD inception; but the class's own validity check would not
catch a missing/late QLD.

## 4. Signal computation (per signal month-end T)

Parent HAA-Simple logic with the single-asset offensive pool:

1. **Defensive pick:** D\*(T) = higher-13612U of IEF vs BIL iff momentum
   > 0, else BIL.
2. **Canary:** TIP 13612U ≤ 0 or NaN → 100% D\*(T).
3. **Risk-on:** the single offensive slot — if SPY 13612U > 0 → 100% SPY
   (renamed to QLD for execution); if SPY 13612U ≤ 0 or NaN → its slice
   falls back to D\*(T).

In words: hold QLD iff (TIP momentum > 0) AND (SPY momentum > 0);
otherwise hold the best defensive pick.

## 5. Portfolio construction / position sizing

Binary: 100% QLD when risk-on, 100% D\*(T) when risk-off. No leverage
beyond the embedded 2× of QLD itself. Monthly sums asserted at 1.0.

## 6. Tie-breaking and comparison-edge summary (normative)

Inherited: strict `> 0` on all momentum gates (at exactly 0 → defensive);
NaN → defensive; defensive `idxmax` order. The SPY→QLD rename is a pure
column rename.

## 7. Warmup, validity, and start of track record

Inherited: `min_history_months=12`; 13 valid month-ends required per
checked asset; `run()` calls `strip_until_all_tickers_valid(S)`. Effective
binding: QLD inception (Jun 2006) via the trimmed panel (§3 caveat).

## 8. Rebalance schedule and execution timing

Monthly rebalance; **Convention A** — decision-date weights, runner
applies the T+1 execution lag; forward-filled between signals.

## 9. Costs

No transaction costs, slippage, or fees modeled. The 2× QLD sleeve's
volatility decay and expense ratio live in its price series (real QLD
prices), but no trading costs are modeled.

## 10. Panel contract

`HAASimple2x` does **not** override `Algo.prepare_panel` — **default
contract**: runner trims the mode's `PANEL_UNIVERSE` (SPY, IEF, BIL, TIP +
QLD) to the common valid period. Signals need only concurrently-valid
data; pre-trim is harmless.

## 11. Reference results (for validation, not for fitting)

- Ours: **25.87% CAGR / 0.905 Sharpe / −37.68% MaxDD**
  (2008-05-30 → 2026-10-09).
- Card: signal on SPY 1x, holds QLD; risk-on = QLD, risk-off =
  unleveraged IEF/BIL.

## 12. Known deviations from the source

1. **Real-ETF window vs simulated history:** the card's −79% (2000–02)
   episode (eleven consecutive months holding the Nasdaq sleeve through
   the dot-com unwind; −53% second episode 1983–87) predates QLD's June
   2006 inception and is simulated by BestFolio. This replication uses
   **real QLD history only**, so the reported window starts in 2007–08
   and those episodes are absent.
2. **IEF risk-off leg requires positive momentum** (shared HAA-Simple
   convention; inherited from the parent's deviation #1).
3. T+1 execution is the library-wide convention.

## 13. Pseudocode

```
# HAA-Simple (strategy_haa3.py) with offensive=[SPY], N=1,
# defensive=[IEF, BIL], canary=[TIP], cash_like=BIL
for each month-end T:
    D* = higher-13612U(IEF, BIL) if its 13612U > 0 else BIL
    if TIP_13612U(T) <= 0 or NaN:      emit 100% D*; continue
    if SPY_13612U(T) > 0:              emit 100% SPY
    else:                              emit 100% D*
B = B.rename(columns={SPY: QLD})   # execution substitution
# Convention A daily forward-fill; runner applies T+1 lag
```
