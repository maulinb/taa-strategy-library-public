# Implementation Spec — Momentum-Correlation Triplet (BestFolio 2024)

**File:** `strategy_mctriplet.py` (class `MomentumCorrelationTriplet`)
**Source:** BestFolio Research (2024), "Momentum-Correlation Triplet
(BestFolio card)" (https://bestfolio.app/strategies/momentum-correlation-triplet);
BestFolio TAA Scoreboard Sep 2026
(https://bestfolio.app/blog/taa-scoreboard-2026-09) — Triplet Standard:
+1.5% Sep, +19.2% YTD, +25.3% 1Y.
**Replication status:** labeled reconstruction — the card leaves the
14-asset universe, the correlation window, and several edges unspecified
(assumptions documented below and in §11).
**Spec scope:** the `MomentumCorrelationTriplet` class and its 2 registry
modes. Note: the mode registry is named **`MCTRIPLET_MODE_REGISTRY`** —
there is no module-level `MODE_REGISTRY` alias in this file (the runner
matches any module-level `*REGISTRY` dict to the class via
`registry_for_class`).

## 1. Modes

| Mode | `group_n` | Rule |
|---|---|---|
| `triplet_standard` | 3 | Score 14 assets by avg(3/6/12m); absolute filter vs BIL; top 5 → hold the lowest-correlation triplet, equal weight (1/3 each). Monthly rebalance. |
| `triplet_top5_equal` | 5 | Comparison variant: hold the top 5 equal-weight (1/5 each), skipping the lowest-correlation triplet selection. Monthly rebalance. |

Shared parameters: `score_months = [3, 6, 12]`, `top_k = 5`,
`corr_months = 12`.

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dict (identical for both modes):

| Role | Ticker |
|---|---|
| `cash` | BIL (cash fallback when fewer than `group_n` assets qualify) |

The 14 scored assets come from the per-mode **`funds`** list (not the
`tickers` dict):

`SPY, QQQ, SCZ, EEM, VGK, EWJ, VNQ, RWX, TLT, IEF, TIP, BWX, GLD, DBC`

**Assumption (card leaves this unspecified):** the card's stand-in list
names 11 unique tickers (SCZ, BWX, RWX, VGK, VNQ, TIP, EEM, TLT, IEF,
EWJ, SPY); **QQQ, GLD and DBC are the implementer's natural complements
to reach 14** — flagged for the reviewer. Declared in
`DATA_SOURCES["yahoo"]`: the 14 funds + BIL (15 tickers).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for
  the 15 declared tickers.
- **Signal calendar:** month-end closes = last trading day of each
  calendar month (`groupby(index.to_period("M")).tail(1)` on the full
  daily panel — note: NOT pre-filtered to any-valid rows here, unlike
  some sibling strategies).
- **Momentum score:** `score_a(T) = mean(pct_change(3), pct_change(6),
  pct_change(12))` — the mean of the 3-, 6- and 12-month total returns
  at month-end T (causal).
- **Correlation input:** 12-month trailing correlation of **monthly**
  total returns ending at T (`rets_m.loc[:T].tail(12).corr()`),
  recomputed fresh each month-end.
- Monthly signals on month-end closes; positions applied to the NEXT
  month (no lookahead).

## 4. Signal computation (per month-end T)

1. `srow` = momentum scores for the 14 funds + BIL, `.dropna()`. If
   BIL's score is missing or fewer than `group_n + 1` scores are valid
   → skip the month (pre-start).
2. **Absolute-momentum filter:** keep funds with `score > BIL's score`
   (strict; ties with cash do NOT qualify).
3. **Top-k:** sort qualifiers by score descending, keep the top 5.
4. If fewer than `group_n` (= 3) qualify → **100% BIL** for the next
   month.
5. If `group_n >= len(qual)` (the `triplet_top5_equal` case: 5 ≥ 5) →
   hold all qualifiers.
6. Else (`triplet_standard`): test every C(5,3) = 10 triplet; a
   triplet's score = mean of its 3 pairwise trailing correlations (NaN
   pairs dropped; triplets with no valid pair skipped); hold the
   triplet with the **lowest** average pairwise correlation
   (`avg_c < best_val`, strict — first-best wins ties).
7. Weights: `1/len(chosen)` each (1/3 for the standard triplet).
8. Monthly rows for skipped months stay NaN; a defensive ffill-guard in
   `run_daily_direct` zeroes unlisted columns on decided months so the
   ffill cannot carry last month's weights into a column the current
   month didn't select (weights would otherwise sum > 1).

## 5. Portfolio construction

- Each month holds either the selected triplet/top-5 (equal weight) or
  100% BIL. Fully invested at all times; no leverage.
- Daily `B_d` = monthly weights forward-filled onto the daily trading
  index from the valid start date; active daily rows must sum to 1.0
  (tolerance 1e-10, else `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Score ranking ties | Deterministic — Python stable sort over `funds` list order |
| Score == BIL score | Does NOT qualify (strict `>`) |
| Triplet correlation ties | First-best wins (strict `<`); deterministic given correlation values |
| Triplet with all-NaN pairs | Skipped; falls back to first `group_n` qualifiers if none valid |
| Fewer than 3 qualifiers | 100% BIL |
| Skipped month (pre-start) | Row stays NaN; never enters the live track record |

## 7. Warmup, validity, start of track record, and panel contract

- `min_history_months = 14` (class-level).
- **Binding constraint:** `compute_valid_start_date` — per fund needs
  `max(max(score_months), corr_months) + 1 = 13` monthly observations;
  the start is the max over funds of each fund's 13th month-end. In the
  reference data: **2009-01-02** (binding: SCZ inception Jul 2007 +
  12-month score/correlation warmup).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: runner trims to the
  common valid period (`dropna(how="any")` over the 15 declared
  columns). `run(S)` additionally calls `strip_until_all_tickers_valid
  (S)` (keyed off `S.columns`) — redundant under the runner,
  load-bearing standalone.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, full rebalance every month-end.
- **Signal → execution (Convention A):** `B[t]` = weights decided at
  month-end close t; the runner applies the single execution shift
  `B.shift(1)` — no internal shift in the strategy.

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (monthly rotation among up to 5 ETFs + BIL; turnover is
  unmodeled).

## 10. Reference results (for validation, not for fitting)

File docstring (validation window 2009-01-02 → 2026-10-08):

- `triplet_standard`: **13.15% CAGR / 1.0406 Sharpe / −17.01% MaxDD**.
- Sep 2026: ours +2.84% vs Scoreboard +1.50%; YTD 2026: ours +15.12% vs
  Scoreboard +19.20% — "moderate miss both".

**Provisional — re-run before quoting.** The figures are dated Oct 8/9,
2026 and predate the Oct-13 library-wide T+1 execution standardization;
the file carries no explicit shift-fix note, so it cannot be confirmed
the quoted figures are on the present code path. Do not quote
13.15%/1.0406/−17.01% as current until regenerated.

## 11. Known deviations from the source

- **14-asset universe partly assumed:** the card names 11 unique
  tickers; QQQ, GLD and DBC are the implementer's complements to reach
  14 (card-unspecified).
- **Absolute-momentum filter** (asset qualifies only if its momentum
  score exceeds BIL's at the same month-end): implementer's reading of
  the card's "filter by absolute momentum vs BIL".
- **Correlation:** 12-month trailing correlation of monthly total
  returns; group score = mean of the 3 pairwise correlations —
  card-unspecified, implementer's assumption.
- **Fewer than 3 qualify → 100% BIL:** implementer's assumption.
- `triplet_top5_equal` is a comparison variant, not from the card.

## 12. Pseudocode

```
INPUT: daily closes for the 14 funds + BIL (default-trimmed panel)
px_m = last trading day of each calendar month
score_a(T) = mean(pct_change(3), pct_change(6), pct_change(12)) for a in funds+BIL
rets_m = monthly pct changes of the 14 funds
for each month-end T:
    srow = scores(T).dropna()
    if BIL missing from srow or len(srow) < group_n+1: skip   # pre-start
    qual = [a in funds: srow[a] > srow[BIL]]                  # strict
    qual = top 5 of qual by score (stable sort)
    if len(qual) < group_n: chosen = [BIL]
    elif group_n >= len(qual): chosen = qual                  # top5_equal path
    else:
        corr = rets_m.loc[:T].tail(12).corr()
        chosen = argmin over C(qual,3) of mean(pairwise corr, NaN dropped)
    B[T, chosen] = 1/len(chosen)
start = max over funds of 13th monthly observation   # 2009-01-02 in reference data
B_d = monthly weights (NaN-safe ffill) on trading days >= start
# runner applies B.shift(1): month-end-T weights effective from next trading day
portfolio daily return: r(d) = sum_i B_d[i](d-1) * (P_i(d)/P_i(d-1) - 1)
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_mctriplet.py`; stale docs are worse than no docs — mark "needs
review" over wrong.
