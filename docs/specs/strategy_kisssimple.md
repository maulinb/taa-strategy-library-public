# Implementation Spec — KISS Simple Momentum (12-month cross-sectional)

**File:** `strategy_kisssimple.py` (class `KissSimple`)
**Source:** "KISS" (Keep It Simple, Stupid) momentum — the generic
practitioner shorthand for plain 12-month cross-sectional momentum across
asset classes. There is no single canonical "KISS simple" paper; the rule
is the textbook cross-sectional momentum sort (Jegadeesh & Titman 1993, JF)
applied to a 6-asset-class universe. Distinct from `strategy_kissmomentum.py`
(the BestFolio dual-system card).
**Replication status:** labeled reconstruction / original-research synthesis.
No single published number to match; the honest test is (a) top-3 vs the
equal-weight-all baseline and (b) filtered vs unfiltered.
**Spec scope:** all three modes in `KISSSIMPLE_MODE_REGISTRY`.

## 1. Modes

| Mode | Lookback | Skip | Absolute filter | Description |
|---|---|---|---|---|
| `kisssimple_top3` | 12m | 0 | No | Base: top-3 by 12m return, equal-weight, fully invested |
| `kisssimple_top3_skip1` | 12m | 1 | No | 12-1 variant: skips the most recent month (Jegadeesh-Titman reversal skip) |
| `kisssimple_filtered` | 12m | 0 | Yes | Top-3 must also have positive 12m return, else that sleeve sits in BIL |

All three share the same universe and weighting; they differ only in
`skip_months` and `abs_filter`.

## 2. Universe (exact tickers and roles)

**Ticker roles (identical in all three registry entries):**
- `us_equity`: `SPY`
- `intl_equity`: `EFA`
- `em_equity`: `EEM`
- `bonds`: `AGG`
- `reits`: `VNQ`
- `commodities`: `DBC`
- `cash`: `BIL`

Rotation assets = the six non-cash roles. If any of the 7 is missing from
the input panel, `compute_valid_start_date` raises `ValueError` (fail
loudly — never silently drops a ticker).

**Parameters (per registry entry):** `lookback_months = 12` (all modes),
`skip_months = 0 / 1 / 0`, `top_n = 3` (all modes),
`abs_filter = False / False / True`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted). The
  strategy forms its own month-end series internally: group by calendar
  month (`to_period("M")`), take the last row of each group.
- **Momentum measure:** month-end to month-end price ratio over the lookback:
  `mom_a(T) = C_a(T − skip) / C_a(T − skip − 12) − 1`. No dividend
  reinvestment assumption beyond what the adjusted closes carry.
- **DBC inception (Feb 2006) and BIL inception (May 2007) bind the start;**
  the 12m lookback puts first signals at mid-2007 (unfiltered) /
  mid-2008 (filtered needs BIL history). Documented in the file's A4.

## 4. Signal computation (per month-end T, index i in the month-end series)

- Warmup: if `i < lookback_months + skip_months` (i.e. i < 12 for base/filtered,
  i < 13 for skip1), emit zero weights for that month-end.
- Otherwise compute `mom_a` for the 6 rotation assets from the two
  month-end closes; drop NaN.
- Rank descending, take the top 3.
- **`abs_filter` modes:** discard picks with `mom ≤ 0` (strictly positive
  required). If none survive, hold 100% BIL.

## 5. Portfolio construction (per month-end T)

- Equal weight: each surviving pick gets `1 / (number of survivors)`.
- If `abs_filter` and fewer than 3 picks survive, the unfilled sleeves sit
  in cash: `w[cash] = 1 − w × (number of picks)`.
- Non-filtered modes are always fully invested in the top 3 (1/3 each).
- Integrity: every non-warmup monthly row must sum to 1.0 (verified to
  1e-10; violation raises `RuntimeError`); warmup rows sum to 0.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3 ranking ties | `sort_values(ascending=False)` on momentum — pandas stable sort; no explicit universe-order tie-break in code |
| Absolute filter | Strict `mom > 0`; exactly 0.0 does not survive |
| Fewer than top_n pass (filtered) | Equal weight among survivors; remainder in BIL |

## 7. Warmup, validity, and start of track record

- `compute_valid_start_date` returns the latest first-valid daily date across
  the 7 tickers (requires ≥ 252 daily observations per ticker, else
  `ValueError`).
- The monthly warmup `i < lookback + skip` is **panel-relative**: it counts
  from the first month-end of the panel the strategy receives.
- Class-level warmup parameter: `min_history_months = lookback_months + 2 = 14`.
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — the runner's default contract applies (trim to the
  common valid period). This is safe here: `run()` re-strips via
  `strip_until_all_tickers_valid`, and both the 12-month lookback and the
  warmup counter are computed panel-relatively on the panel actually
  received. Any month-end ≥ start has its full 12-month (or 13-month, skip1)
  window inside the trimmed panel, so trimming does not alter any emitted
  signal (verified by construction, not by a dedicated test).

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Top-3 re-sorted every month-end.
- **Signal → execution (Convention A):** `B[t]` = weights decided at close t;
  the runner/consumer applies the single execution shift `B.shift(1)`. The
  strategy does not pre-shift.
- **Between signals:** monthly targets are forward-filled daily and held
  constant. No intra-month trading.

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example

At month-end T, 12m returns: SPY +14%, EFA +9%, EEM +6%, AGG −4%, VNQ +11%, DBC +18%.
- `kisssimple_top3`: picks DBC, SPY, VNQ → 1/3 each.
- `kisssimple_top3_skip1`: same procedure on 12-1 returns (month-ends T−1 vs T−13).
- `kisssimple_filtered`: suppose DBC's 12m is +18% (passes), SPY +14% (passes),
  VNQ +11% (passes) → 1/3 each. If instead only DBC and SPY were positive →
  DBC 50%, SPY 50%. If all three top picks had negative 12m → 100% BIL.

## 11. Reference results (for validation, not for fitting)

No published benchmark exists for this synthesis; validate against the two
internal comparisons the docstring names: (a) top-3 vs equal-weight-all-6
baseline, (b) filtered vs unfiltered. The file's `main()` prints per-mode
CAGR/Sharpe/MaxDD from `data/taa_prices.csv` — regenerate via
`python3 strategy_kisssimple.py` and do not quote figures that were not
reproduced on the current panel-contract path.

**DRAWDOWN ANATOMY is marked "needs review" in the file** — expected
episodes (momentum-crash months 2009-03, 2020-03/04; 2022 correlated
drawdown for the unfiltered mode) are inferred, not yet populated from a
validation run.

## 12. Known deviations from the source

1. **Universe is ours (A1):** [SPY, EFA, EEM, AGG, VNQ, DBC] — "major asset
   classes" per the builder; no paper prescribes it. Cash role = BIL.
2. **12-0 lookback** in the base mode (no 1-month skip); the 12-1 skip is a
   comparison mode, not the default.
3. **Equal-weight top-3, monthly rebalance** — the canonical stock-level
   Jegadeesh-Titman sort is cross-sectional deciles; this is the
   asset-class adaptation.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 7 tickers
S = strip leading rows until all 7 tickers non-NaN
M = trading-day month-ends of S
lb = 12; sk = 0 or 1 (mode); top_n = 3
for i, T in enumerate(M):
    if i < lb + sk: emit zero weights; continue
    mom[a] = C[a](M[i-sk]) / C[a](M[i-sk-lb]) - 1 for the 6 rotation assets
    picks = top 3 by mom (drop NaN)
    if abs_filter: picks = {a in picks: mom[a] > 0}
    if picks empty: w = 100% BIL
    else: w[a] = 1/len(picks) for a in picks; w[BIL] += 1 - sum (filtered only)
    assert sum(w) == 1.0 (tol 1e-10) for non-warmup rows
track record starts at latest first-valid daily date across the 7 tickers
forward-fill w daily; consumer applies B.shift(1) execution lag
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) - 1)
```
