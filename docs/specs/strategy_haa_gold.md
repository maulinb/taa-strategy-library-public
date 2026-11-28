# Implementation Spec — HAA Gold

**File:** `strategy_haa_gold.py` (class `HAAGold(HybridAssetAllocation)`)
**Source:** BestFolio (2026), "HAA Gold (GLDM slot)" variant of
Keller & Keuning (2023) HAA — card published Sep 11, 2026:
https://bestfolio.app/strategies/haa; local PDF:
`docs/literature/priority/bestfolio-haa.pdf`.
**Replication status:** verified.
**Spec scope:** two registry modes: `haa_gold_standard` and the
extended-window proxy `haa_gold_standard_ext` (Nov 24, 2026; GLD for
GLDM — see §1). The class subclasses `HybridAssetAllocation`
(`strategy_haa3.py`) and inherits its entire signal/rebalance
machinery — this spec documents only what the subclass changes
(universe, roles, cash-like resolution).

## 1. Modes

| Mode | Offensive pool | Top-N | Defensive | Canary |
|---|---|---|---|---|
| `haa_gold_standard` | SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF, TLT, GLDM | 4 | IEF, BIL | TIP |
| `haa_gold_standard_ext` | SPY, QQQ, IWM, EFA, VWO, VNQ, DBC, IEF, TLT, GLD | 4 | IEF, VFISX | TIP |

Exactly one registry mode. The 10-fund offensive pool is the ETF mapping
of the MF G9/T4 universe (VFINX→SPY, QQQ, NAESX→IWM, VGTSX→VEA, VEIEX→VWO,
VGSIX→VNQ, PCRIX→DBC, VFITX→IEF, VUSTX→TLT) **plus GLDM** as the tenth
candidate, momentum-ranked alongside the other nine and held only in the
top four.

**Extended mode `haa_gold_standard_ext` (Nov 24, 2026, defensive-extension
program, pushed to the honest limit per Maulin's Nov 24 amendment):**
identical rules with three labeled substitutions — **GLD** for GLDM
(same gold bullion, 1x; −0.30pp/yr = the expense-ratio gap, overlap corr
0.9986), **EFA** for VEA (developed ex-US), and **VFISX** for BIL in the
defensive leg. Steps: GLD alone → 2008-07-31 (VEA binds); +EFA →
2008-05-30 (BIL binds); +VFISX → 2007-02-28 (DBC binds next — the honest
limit with ETF proxies; DBC→PCRIX would go further but is a mutual-fund
proxy, not taken). RETURNS to the GFC set (Feb 2007 start). **VFISX
meaning change:** the defensive leg is now ~2y duration, not 1–3mo bills
(defensive months hold VFISX; defensive pick is best-of-IEF/VFISX by
momentum). The original mode is unchanged.

## 2. Universe (exact tickers and roles)

Registry `_TICKERS` for this file:

- `canary_trend` → `^GSPC` (inherited parent role; only used if the
  optional `use_sma_filter` is ever enabled)
- `cash_like_preferred` → `VFISX` (inherited parent role; not in this
  mode's defensive set)
- `cash_like` → `BIL` — **this subclass passes `cash_like_asset=BIL`
  explicitly** to the parent constructor (unlike `haa_standard`, which
  resolves it as `defensive_assets[0]`).

Resolved roles:
- **offensive_assets:** `SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF, TLT, GLDM`
- **defensive_assets:** `IEF, BIL`
- **canary_assets / non_investable_assets:** `TIP` (scored, not held)
- **cash_like_asset:** `BIL` (explicit)

Full investable set = 10 offensive + IEF/BIL + TIP (canary, scored only).
`PANEL_UNIVERSE` = investable + TIP.

## 3. Data inputs and point-in-time timing

Inherited from `HybridAssetAllocation`: daily total-return closes;
month-ends = actual last trading day of each calendar month; 13612U
momentum on monthly closes; no lookahead. GLDM (incepted Jul 2018) is the
binding ticker — the reference window starts 2019-07-31 (the 13th valid
month-end after GLDM inception; the code's `compute_valid_start_date`
returns `s.index[12]`).

## 4. Signal computation (per signal month-end T)

Identical to `strategy_haa3.py` §4 (parent logic, unchanged):

1. **Defensive pick:** D\*(T) = higher-13612U of IEF vs BIL **iff its
   momentum > 0**, else BIL.
2. **Canary:** TIP 13612U ≤ 0 or NaN → defensive.
3. **Risk-on:** top 4 of the 10 offensive funds by 13612U, 25% each; any
   pick with non-positive momentum falls back to D\*(T).

## 5. Portfolio construction / position sizing

25% per top-4 slot (selected fund or defensive fallback); 100% to D\*(T)
when the canary is bad. No leverage. Monthly weight sums asserted at 1.0.

## 6. Tie-breaking and comparison-edge summary (normative)

Inherited from the parent: `idxmax` on defensive ties; `nlargest`
keep-first on ranking ties; strict `> 0` momentum conditions; NaN
canary/momentum → defensive.

## 7. Warmup, validity, and start of track record

Inherited: `min_history_months=12`; 13 valid month-ends required per
asset; `compute_valid_start_date` = max of the 13th month-ends; `run()`
calls `strip_until_all_tickers_valid(S)`. Binding: GLDM (Jul 2018).
Extended mode `haa_gold_standard_ext`: binders in sequence VEA (Jul 2007)
→ BIL (May 2007) → DBC (Feb 2006) as proxies are added; pushed window
starts 2007-02-28.

## 8. Rebalance schedule and execution timing

Monthly rebalance; **Convention A** — `B_d[t]` holds weights decided at
close t, no internal shift; the runner applies the single T+1 execution
lag. Forward-filled between signals.

## 9. Costs

No transaction costs, slippage, or fees modeled (gross returns; library
convention).

## 10. Panel contract

`HAAGold` does **not** override `Algo.prepare_panel` (nor does its
parent) — **default contract**: runner trims the mode's `PANEL_UNIVERSE`
panel to the common valid period. Signals need only concurrently-valid
data, so pre-trim is harmless.

## 11. Reference results (for validation, not for fitting)

- Ours: **16.12% CAGR / 1.3627 Sharpe / −15.64% MaxDD**
  (2019-06-28 → 2026-10-09). **STALE — do not quote as current:** the window
  start is irreconcilable with the code (earliest possible track-record start
  is 2019-07-31 per `compute_valid_start_date`), and the figures predate the
  2026-10-15 Convention-A fix (#149) that removed the internal `.shift(1)`.
  Re-run post-fix on the honest window before quoting.
- Extended mode `haa_gold_standard_ext` (runner path, re-verified Nov 24,
  2026): **10.72% CAGR / 0.89 Sharpe / −15.70% MaxDD**
  (2007-02-28 → 2026-11-23). Intermediates: GLD-only 10.98% / 0.94 /
  −15.66% (2008-07-31 → 2026-11-23); EFA-only 10.49% / 0.90 / −15.78%
  (2008-05-30 → 2026-11-23). Original mode re-run on the same panel:
  14.73% / 1.26 / −15.64% (2019-06-28 → 2026-11-23; CAGR drift vs
  attempt-37's 14.34% is panel vintage — Nov 20–23, 2026 moves on the
  short 2019 window; MaxDD identical).
- Card: GLDM from Jul 2018; card notes "headline neutral, deeper
  protection in 2000–02 and 2008" (pre-GLDM episodes; ours uses real
  GLDM only).

## 12. Known deviations from the source

None material per the docstring ("subclasses the codebase HAA"). T+1
execution is the library-wide convention. Note the class resolves
`cash_like_asset` explicitly to BIL rather than via the parent's preferred
logic — same result as the parent would give for `[IEF, BIL]`, but pinned
rather than inferred.

## 13. Pseudocode

```
# = HAA (strategy_haa3.py §14) with:
offensive = [SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF, TLT, GLDM]; N = 4
defensive = [IEF, BIL];  canary = [TIP];  cash_like = BIL
for each month-end T:
    D* = higher-13612U(IEF, BIL) if its 13612U > 0 else BIL
    if TIP_13612U(T) <= 0 or NaN:  emit 100% D*; continue
    top4 = top 4 of the 10 offensive by 13612U
    for j in top4:  w[ j if 13612U[j] > 0 else D* ] += 0.25
# Convention A daily forward-fill; runner applies T+1 lag
```
