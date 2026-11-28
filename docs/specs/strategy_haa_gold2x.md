# Implementation Spec — HAA Gold Leveraged 2x

**File:** `strategy_haa_gold2x.py` (class `HAAGold2x(HAAGold)`)
**Source:** BestFolio (2026), "HAA Leveraged 2x Gold (UGL)" variant of HAA —
card published Sep 11, 2026: https://bestfolio.app/strategies/haa
("Scores GLDM and holds UGL through leveraged ETF substitution.");
Keller & Keuning (2023) HAA underneath.
**Replication status:** verified.
**Spec scope:** two registry modes: `haa_gold_2x_ugl` and the
extended-window proxy `haa_gold_2x_ugl_ext` (Nov 24, 2026; score GLD,
hold real UGL — see §1). The class
subclasses `HAAGold` and changes only the execution ticker for the gold
sleeve.

## 1. Modes

| Mode | Scoring | Execution | Rest of rule |
|---|---|---|---|
| `haa_gold_2x_ugl` | gold momentum scored on GLDM (1x) | any selected gold sleeve held via UGL (2x) | = HAA Gold (`haa_gold_standard`) |
| `haa_gold_2x_ugl_ext` | gold momentum scored on GLD (1x) | any selected gold sleeve held via real UGL (2x) | = HAA Gold (`haa_gold_standard_ext`) |

Exactly one registry mode. Rationale (from the card): scoring on the 1x
fund keeps the leveraged fund's volatility decay from distorting the
momentum rank.

**Extended mode `haa_gold_2x_ugl_ext` (Nov 24, 2026, defensive-extension
program, pushed to the honest limit per Maulin's Nov 24 amendment):**
score GLD, hold the real traded UGL. Carries the parent base's pushed
proxies (EFA for VEA, VFISX for BIL — the VFISX defensive-leg meaning
change applies). Window stays 2009-12-31: real UGL (Dec 2008) still binds.
A synthetic 2x-GLD leg before Dec 2008 is explicitly NOT built: measured
on the Dec 2008 → 2026 overlap, a naive synthetic (2× daily GLD − 0.95%
expense, no financing) overstates terminal wealth 1.71× vs real UGL
(+3.3pp/yr CAGR) before financing — NOT EXTENDABLE as this mode. The
original mode is unchanged.

## 2. Universe (exact tickers and roles)

The registry entry's `tickers` dict is purpose-built:
- `score` → `GLDM` (momentum signal asset for the gold sleeve)
- `hold` → `UGL` (leveraged execution asset)

The constructor merges these with the parent HAA-Gold role dict
(`{**parent_cfg["tickers"], **own["tickers"]}`), then performs the
**execution substitution**:

- Signals are computed on the full HAA-Gold universe (GLDM scored,
  `full_universe` includes GLDM).
- After the parent computes monthly weights, the GLDM column is renamed
  to UGL (`B.rename(columns={GLDM: UGL})`).
- `self.investable` = parent's investable **minus GLDM plus UGL**.
- `self.PANEL_UNIVERSE` = parent's PANEL_UNIVERSE **plus UGL** (the
  FX-HAA2X-01 fix: the parent's per-mode universe is built before the
  substitution, so UGL is added explicitly to keep the runner from
  dropping it; GLDM stays in the universe because it is still needed for
  scoring).

Held assets: the HAA-Gold 10-fund offensive + IEF/BIL, with UGL in place
of GLDM at execution time. Canary TIP (scored, not held). Cash-like BIL.

## 3. Data inputs and point-in-time timing

Inherited: daily adjusted closes; month-ends = actual last trading day of
each calendar month; 13612U on monthly closes; no lookahead. Both GLDM
(incepted Jul 2018) and UGL must be valid; the reference window starts
2019-07-31 (the 13th valid month-end after GLDM inception, per the inherited
`compute_valid_start_date`).

## 4. Signal computation (per signal month-end T)

Byte-identical to HAA Gold §4 — ranking, canary, and defensive logic run
on **GLDM** prices. The only change is post-computation: the GLDM weight
column is renamed to UGL before the daily forward-fill.

## 5. Portfolio construction / position sizing

25% per top-4 slot; 100% defensive when the canary is bad. If GLDM is
among the top 4 (with positive momentum), its 25% sleeve is executed via
UGL (2× gold exposure for that sleeve — no other leverage). Monthly sums
asserted at 1.0 by the parent.

## 6. Tie-breaking and comparison-edge summary (normative)

Inherited from HAA Gold / HAA (strict `> 0` momentum, `idxmax`/`nlargest`
tie order, NaN → defensive). The GLDM→UGL rename is a pure column rename
(no re-ranking).

## 7. Warmup, validity, and start of track record

Inherited (`min_history_months=12`, 13 month-ends required,
`compute_valid_start_date` = max of the 13th month-ends,
`strip_until_all_tickers_valid` in `run()`). Binding tickers: GLDM/UGL
(Jul 2018). Extended mode `haa_gold_2x_ugl_ext`: the parent's offensive
pool carries GLD (via `haa_gold_standard_ext`), so binding becomes real
UGL (Dec 2008) → first track-record date 2009-12-31.

## 8. Rebalance schedule and execution timing

Monthly rebalance; **Convention A** — decision-date weights, runner
applies the T+1 execution lag; forward-filled between signals.

## 9. Costs

No transaction costs, slippage, or fees modeled. Note: the 2× UGL sleeve
carries the leveraged ETF's internal volatility decay and higher expense
ratio in its *price series* (real UGL prices are used), but no additional
trading costs are modeled.

## 10. Panel contract

`HAAGold2x` does **not** override `Algo.prepare_panel` — **default
contract**: runner trims the mode's `PANEL_UNIVERSE` (parent's universe +
UGL) to the common valid period. Signals need only concurrently-valid
data; pre-trim is harmless.

## 11. Reference results (for validation, not for fitting)

- Ours: **18.44% CAGR / 1.312 Sharpe / −14.85% MaxDD**
  (2019-06-28 → 2026-10-09). **STALE — do not quote as current:** the window
  start is irreconcilable with the code (earliest possible track-record start
  is 2019-07-31 per `compute_valid_start_date`), and the figures predate the
  2026-10-15 Convention-A fix (#149) that removed the internal `.shift(1)`.
  Re-run post-fix on the honest window before quoting.
- Extended mode `haa_gold_2x_ugl_ext` (runner path, re-verified Nov 24,
  2026): **10.88% CAGR / 0.87 Sharpe / −15.45% MaxDD**
  (2009-12-31 → 2026-11-23). GLD-only intermediate: 11.22% / 0.90 /
  −15.45% same window (EFA/VFISX move holdings within the window;
  MaxDD identical). Original mode re-run on the same panel:
  16.99% / 1.22 / −14.85% (2019-06-28 → 2026-11-23; CAGR drift vs
  attempt-37's 16.60% is panel vintage; MaxDD identical).
- Card: "Scores GLDM, holds UGL on selection."

## 12. Known deviations from the source

None material per the docstring ("subclasses HAAGold; GLDM sleeve renamed
to UGL for execution"). T+1 execution is the library-wide convention.

## 13. Pseudocode

```
# = HAA Gold monthly weights computed on GLDM (strategy_haa_gold.md §13)
B = parent monthly weights on [SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF, TLT, GLDM] + defensives
B = B.rename(columns={GLDM: UGL})          # execution substitution
investable = (investable - {GLDM}) ∪ {UGL}  # daily returns use UGL prices
# Convention A daily forward-fill; runner applies T+1 lag
```
