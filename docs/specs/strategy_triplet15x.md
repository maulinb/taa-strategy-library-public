# Implementation Spec — Triplet SmartLeverage 1.5x (BestFolio variant)

**File:** `strategy_triplet15x.py` (class `TripletSmartLeverage15x`)
**Source:** BestFolio, "Triplet SmartLeverage 1.5x" variant of
Momentum-Correlation Triplet, published Aug 26, 2026
(https://bestfolio.app/strategies/momentum-correlation-triplet).
"The Standard triplet with a 1.5x exposure target. Selection is
unchanged and is still computed on the regular 1x ETFs."
**Replication status:** labeled reconstruction (LETF mapping prefers
3x — assumed; pre-inception sleeves fall back to 1x at 1/3 weight —
assumed).
**Spec scope:** the `TripletSmartLeverage15x` class and its single
registry mode `triplet_smartleverage_15x`. Selection is inherited
wholesale from `MomentumCorrelationTriplet`
(`strategy_mctriplet.py`, modes `triplet_standard` mechanics); only the
execution step is overridden. The parent's selection logic is
documented here as inherited behavior.

## 1. Modes

| Mode | Selection (inherited, on 1x ETFs) | Execution (overridden) |
|---|---|---|
| `triplet_smartleverage_15x` | Top 5 by composite momentum → the 3 with the lowest pairwise correlation; absolute-momentum filter vs BIL | Each chosen sleeve executed via 2x/3x LETF at `0.50/k` weight (k = leverage factor); sleeve notional remainder in BIL; 100% total notional, no margin |

## 2. Universe (exact tickers and roles)

- **1x selection universe (14 funds):** `SPY, QQQ, SCZ, EEM, VGK, EWJ,
  VNQ, RWX, TLT, IEF, TIP, BWX, GLD, DBC` (registry `"funds"`; the
  card names 11, +QQQ/GLD/DBC are assumed complements — inherited
  assumption from the parent).
- **Cash:** `BIL` (role `"cash"`).
- **LETF execution map** (1x fund → (LETF, k)):

| 1x fund | LETF | k |
|---|---|---|
| SPY | UPRO | 3 |
| QQQ | TQQQ | 3 |
| EEM | EDC | 3 |
| VNQ | DRN | 3 |
| TLT | TMF | 3 |
| IEF | TYD | 3 |
| GLD | UGL | 2 |

  The 3x preference is assumed (the 3x gold ETN was delisted, hence 2x
  UGL). Funds with NO leveraged equivalent (`SCZ, VGK, EWJ, DBC, TIP,
  BWX, RWX`) are held as 1x at the standard weight when selected.
- **Exposure target:** `1.5` (registry `"exposure_target"`).
- `investable` = 1x funds + BIL + the 7 LETFs. `DATA_SOURCES` declares
  all 22 yahoo tickers.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner panel.
- **Selection calendar:** month-end closes = last row of each calendar
  month (`groupby(index.to_period("M")).tail(1)`); monthly signals on
  month-end closes, positions applied to the NEXT month (no lookahead).
- **Momentum score:** mean of the 3-, 6-, and 12-month total returns
  (`prices_m.pct_change(m)` averaged) — trailing and causal.
- **Correlation:** 12-month trailing correlation of monthly total
  returns, causal (`rets_m.loc[:date].tail(12).corr()`).

## 4. Signal computation — selection (inherited from parent, per month-end T)

**Step 1 — composite momentum score:**

`score_i(T) = (ret3_i + ret6_i + ret12_i)/3` computed for the 14 funds
**and** BIL (BIL is scored too, as the absolute-momentum hurdle).

**Step 2 — absolute-momentum filter vs BIL:**

`qual = { i ∈ funds : score_i(T) > score_BIL(T) }` (strict `>`),
then the top 5 by score (`top_k = 5`).

**Step 3 — lowest-correlation triplet:**

If `len(qual) < 3` (`group_n = 3`) → the month is 100% BIL. If `3 ≤
len(qual) ≤ 5` but `group_n >= len(qual)` → hold all qualifiers
equal-weight. Otherwise: test every 3-combination of the top 5 (10
groups); the group's score = mean of its 3 pairwise trailing-12m
correlations (NaN pairs dropped); hold the group with the **lowest**
average pairwise correlation. If no group yields a valid average,
fall back to the first 3 qualifiers. Each chosen fund gets weight
`1/len(chosen)` (1/3 in the standard case).

Pre-start months (BIL score missing, or fewer than `group_n + 1`
valid scores) keep NaN rows ("undecided").

## 5. Portfolio construction — leveraged execution (the override, per month-end T)

The parent's 1x weight row (`B_1x`) is transformed sleeve by sleeve:

- **Undecided month** (parent row all-NaN, warmup): output row stays
  all-NaN (no position).
- **Parent says all cash** (`row[cash] > 0`): output 100% BIL.
- **Per chosen fund:**
  - If the fund maps to a LETF **and** that LETF has a real (non-NaN)
    month-end price at T (i.e. post-inception):
    `w_LETF = (exposure_target / group_n) / k = (1.5/3)/k = 0.50/k`.
    So UPRO/TQQQ/EDC/DRN/TMF/TYD sleeves get 1/6 ≈ 16.67%; UGL (k=2)
    gets 25%.
  - Otherwise (no mapped LETF, or pre-inception LETF): hold the 1x
    fund at the parent's weight (`row[fund]` = 1/3) — the month runs
    below the 1.5x exposure target.
- **Cash absorbs the notional remainder:**
  `w_BIL = max(0, 1 − Σ w)`. With three 3x-LETF sleeves: 3 × 1/6 =
  0.5 in LETFs + 0.5 BIL → 1.5x exposure on 100% notional, no margin
  by construction.
- Weight invariant: every decided row sums to exactly 1.0 (checked to
  1e-10; violation raises `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Momentum score ranking | `sorted(..., reverse=True)` on floats; ties broken by Python sort stability on the original `qual` order (universe order) — deterministic given equal scores |
| Correlation group ties | Strict `<` keeps the FIRST combination achieving the minimum (combination order from `itertools.combinations` over the score-ranked qualifier list) |
| Absolute-momentum filter | Strict `score > score_BIL`; exactly equal → excluded |
| LETF inception check | Strict non-NaN month-end price required; missing/pre-inception → 1x fallback at 1/3 |
| Cash remainder | `max(0, 1 − Σw)` — never negative by construction |

## 7. Crash-gated / leveraged-exposure notes

The 1.5x target is a **return dial, not a Sharpe improvement** (card's
own framing). Exposure accounting per sleeve: a 3x-LETF sleeve at 1/6
weight contributes 0.5x exposure; three such sleeves = 1.5x on half
the notional. Months holding any of SCZ/VGK/EWJ/DBC/TIP/BWX/RWX (no
LETF) or a pre-inception LETF run below the 1.5x target — by design.

## 8. Warmup, validity, and start of track record

- **Valid start (parent):** `compute_valid_start_date` needs
  `max(12, 12) + 1 = 13` monthly observations per 1x fund (score and
  correlation windows); returns the max over funds of the 13th monthly
  observation. Raises `ValueError` if any `investable` ticker
  (including the LETFs present in the panel) is missing as a column —
  but LETFs need NO history (only the 1x funds are checked for
  length). Note the missing-column check runs against the subclass's
  extended `investable` (funds + BIL + LETFs).
- **Panel contract:** runner default (no `prepare_panel` override).
  The subclass `run(S)` strips leading rows on the 1x universe + cash
  only (`strip_until_all_tickers_valid(S[funds + cash])` — LETFs may
  start later), then calls the parent's `run_daily_direct` on
  `S[funds + cash + available LETFs]` from the strip date. The parent
  then recomputes monthly weights (the overridden method) on that
  panel and trims the daily track record to the parent's valid start.
- **Undecided months stay NaN** through the ffill (the parent's
  `run_daily_direct` fills NaN→0 only on decided rows), so no stale
  position leaks into warmup.
- `min_history_months = 14` (inherited base-class attribute).

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly, full rebalance every month-end (selection
  recomputed from scratch; LETF/1x placement recomputed per sleeve).
- **Signal → execution:** month-end close signals; positions applied
  to the NEXT month (no lookahead). Monthly weights are reindexed onto
  the daily calendar and forward-filled; the daily return uses the
  previous day's weights (Convention A — the runner applies the t+1
  lag; the code does not pre-shift).
- **Between signals:** buy-and-hold — weights forward-filled constant
  each trading day until the next month-end.

## 10. Worked example

At month-end T the composite scores rank the top 5 as SPY, QQQ, GLD,
TLT, VGK, all beating BIL. Pairwise 12m correlations: the trio
{QQQ, TLT, GLD} has the lowest average pairwise correlation → chosen.
Execution: QQQ → TQQQ at (1.5/3)/3 = 1/6 ≈ 16.67%; TLT → TMF at 1/6;
GLD → UGL at (1.5/3)/2 = 25%. Sum = 58.33%; BIL = 41.67%. Portfolio
exposure = 3×(1/6) + 3×(1/6) + 2×(1/4) = 1.5x on 100% notional. If
instead the chosen trio were {SCZ, VGK, EWJ} (no LETFs), each is held
at 1/3 in 1x form and BIL = 0 — the month runs at 1.0x exposure.

## 11. Reference results (for validation, not for fitting)

From the docstring SOURCE/validation section:

- Ours: **16.59% CAGR / 0.9922 Sharpe / −21.16% MaxDD**
  (2008-12-31 → 2026-10-09).
- Card context: "+~4pp CAGR over Standard at deeper drawdown (~−25%
  vs −17.5% on daily prices since 1987, simulated history)". This
  replication uses real ETF/LETF data only.
- Strategy-specific: `data/bestfolio_october_replication.csv`; paper
  map: `data/paper_algorithm_map.csv`.

## 12. Known deviations from the paper / write-up

1. **LETF mapping prefers 3x** (UPRO, TQQQ, EDC, DRN, TMF, TYD; 2x
   UGL for gold) — assumed, the card does not specify.
2. **Pre-inception LETF sleeves fall back to the 1x fund at the
   standard 1/3 weight** (running below target) — assumed, so the
   backtest uses the full 1x window instead of starting at the latest
   LETF inception.
3. **14-asset selection universe partly assumed** (inherited from the
   parent: card names 11; +QQQ/GLD/DBC); **12m trailing correlation
   assumed** (card leaves it unspecified).

## 13. Pseudocode

```
INPUT: daily close panel P (14 1x funds + BIL + 7 LETFs)
INHERITED SELECTION (on 1x funds + BIL only):
M = last trading day of each calendar month in P
score[i,T] = mean(pct_change(M[i],3), pct_change(M[i],6), pct_change(M[i],12))
for each month-end T:
    qual = top-5 funds by score[T] with score > score_BIL[T]; NaN → undecided
    if len(qual) < 3: B_1x[T] = 100% BIL; continue
    chosen = 3-combination of qual (≤ top 5) with min mean pairwise 12m corr
             (fallback: first 3 qualifiers)
    B_1x[T, chosen] = 1/3 each
LEVERAGED EXECUTION (override):
for each month-end T with decided B_1x[T]:
    if B_1x[T] is all-cash: B[T, BIL] = 1.0; continue
    for each chosen 1x fund f:
        if f maps to (LETF, k) and LETF has a valid month-end price at T:
            B[T, LETF] = (1.5/3)/k
        else: B[T, f] = B_1x[T, f]          # 1x at 1/3, below target
    B[T, BIL] = max(0, 1 − Σ B[T])
    assert Σ B[T] == 1.0 (tol 1e-10)
ffill monthly rows onto daily index from valid start; undecided months stay NaN→0
returns: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)   # t+1 execution
```

## 14. Known code quirks / bugs (as-is behavior)

1. **`exposure_target` is read from the module-level
   `TRIPLET15X_MODE_REGISTRY` constant, not from `self.config`:**
   `self.exposure_target = float(cfg["exposure_target"])` where `cfg`
   is the class-level dict. A config-passed `exposure_target` override
   would be silently ignored. (Numerically identical for the shipped
   registry; flagged per the Oct 13 lookahead-audit note in the file.)
2. **`group_n` comes from the parent's defaults (3), not the
   registry:** the registry cfg carries no `group_n`; the LETF sleeve
   weight `(exposure_target/group_n)/k` therefore depends on the
   parent's default. A builder changing the parent's default would
   silently change the leverage math.
3. **`compute_valid_start_date` requires every LETF in `investable` to
   exist as a column** (missing-column check), while requiring history
   only for the 1x funds. If the input panel lacks a LETF column
   entirely, construction fails loudly rather than falling back to 1x
   for that sleeve.
4. **The all-cash test is `row.get(self.cash, 0.0) > 0`** on the
   parent's NaN-filled row — a decided month can never have a
   fractional cash weight from the parent, so this is exact in
   practice, but a builder should know the test is "any cash weight",
   not "all cash".
