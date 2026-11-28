# Implementation Spec — Commodity Momentum Satellite (Stadtmueller–Auer–Schuhmacher 2024)

**File:** `strategy_commsat.py` (class `CommoditySatellite`)
**Source:** Stadtmueller, Auer & Schuhmacher (2024), "Core-satellite
investing with commodity futures momentum", Journal of Asset Management
25(3).
**Replication status:** LABELED RECONSTRUCTION (validation vs paper
figures not yet done — status corrected Oct 12, 2026; previously claimed
verified replication while also saying not-yet-validated).
**Spec scope:** the single mode `commsat_8020`.

## 1. Modes

| Mode | Core | Satellite | Satellite pool | Signal |
|---|---|---|---|---|
| `commsat_8020` | 80% × (60% SPY / 40% AGG) | 20% sleeve | DBC, GLD, USO | score = z(12m momentum) − z(36m reversal) + z(36m skewness); hold top-2 at 50/50 of the sleeve |

Shared parameters:

| Parameter | Value |
|---|---|
| `core_weight` | 0.80 |
| core mix | 0.60 SPY / 0.40 AGG (of the core sleeve) |
| `mom_months` | 12 |
| `reversal_months` | 36 |
| `skew_months` | 36 |
| `top_n` | 2 |
| Warmup need | max(12, 36, 36) + 1 = 37 monthly observations per fund |

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `core_equity` | `SPY` |
| `core_bond` | `AGG` (also the warmup parking asset) |
| Satellite pool | `DBC`, `GLD`, `USO` |

`self.funds = sorted(set(core) | pool)` = [AGG, DBC, GLD, SPY, USO].
If any fund is missing from the panel → `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the 5 funds from the runner's panel.
- **Signal calendar:** month-end = last row of each calendar month
  (`groupby(index.to_period("M")).tail(1)`).
- Monthly inputs on month-end closes: `mom = pool.pct_change(12)`,
  `rev = pool.pct_change(36)`, `skew = r_m.rolling(36).apply(_skew)`
  where `r_m` = monthly simple returns of the pool and `_skew` is the
  sample-corrected skewness
  `(n/((n−1)(n−2)))·Σ(((x−m)/sd)³)`, requiring ≥ 12 observations
  (else NaN; sd = 0 → 0.0).
- **Point-in-time:** at month-end T all three signal legs use data ≤ T.

## 4. Signal computation (per signal date T)

1. Fixed core sleeve: `w(SPY) = 0.8×0.6 = 0.48`, `w(AGG) = 0.8×0.4 = 0.32`.
2. Read `mom(T)`, `rev(T)`, `skew(T)` for the 3 pool assets.
   - If ANY of the 9 values is NaN (warmup): the whole 20% satellite
     sleeve parks in the core bond — `w(AGG) += 0.20`.
   - Else: `score_i = z(mom_i) − z(rev_i) + z(skew_i)`, where `z()` is
     the cross-sectional z-score over the 3 pool assets at date T
     (`(s − mean)/std`; std = 0/NaN → all zeros).
3. Rank score descending; `picks` = first `top_n` = 2 names with
   `score > 0` (strictly positive).
   - If no name has a positive score: hold the single best name
     (`ranked.index[0]`) at 100% of the sleeve.
   - Each pick gets `0.20 / len(picks)`.
4. **Hard invariant:** every monthly row sums to 1.0 (atol 1e-10), else
   `RuntimeError`.

## 5. Portfolio construction (per signal date T)

- Always 48% SPY + 32% AGG core; satellite 20% allocated per §4
  (or parked in AGG during warmup → 48% SPY / 52% AGG).
- Daily: monthly weights forward-filled onto the daily index from
  `compute_valid_start_date`; Convention A via the runner's `B.shift(1)`.
- Daily invariant re-checked (active rows sum to 1.0, atol 1e-10).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Score ranking ties | `sort_values(ascending=False)` — pandas default; exact ties measure-zero |
| Positive-score gate | Strict `score > 0`; exactly 0.0 does not qualify |
| All scores ≤ 0 | Hold the single highest-scoring name (not cash) |
| z-score with zero cross-sectional std | All z = 0 → scores all 0 → falls into the all-non-positive branch (hold best) |
| Any signal NaN (warmup) | Satellite parks in AGG (core bond) |
| Missing fund in panel | `ValueError` (fail loudly) |

## 7. Gates/filters

- The z-score construction (momentum − reversal + skewness) is the only
  selection mechanism; the skewness leg implements the paper's
  "prefer positive skew".
- No separate regime/volatility gate.

## 8. Warmup, validity, and start of track record

- `compute_valid_start_date`: per fund, the 37th valid monthly
  observation; the track record starts at the max across funds. Binding
  fund: USO (listed 2006-04-10) → 37th month-end ≈ 2009-04-30 (matches
  the CSV start).
- `run()` additionally calls `strip_until_all_tickers_valid(S)` before
  `run_daily_direct` (same effective date).
- The warmup parking (satellite → AGG) only matters for dates before
  the valid start — it never enters the reported track record.
- **Panel contract: DEFAULT (runner trims to common valid period) —
  benign.** The trim date for this 5-ticker universe is USO's inception
  (2006-04-10); the 36-month indicators need month-ends back to
  2006-04, which exist post-trim. Nothing the signal needs is destroyed.
  The strategy also self-strips and self-trims via
  `compute_valid_start_date`.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end.
- **Signal → execution:** Convention A — month-end weights
  forward-filled to daily; the runner's `B.shift(1)` applies them from
  the next trading day (earn from T+1).
- **Between signals:** weights held constant; no intra-month trading.
- Note (inherited quirk, documented in `strategy_commsat_defrot.py`):
  an earlier blend-level extraction used the sleeve's returns without
  the shift (1-day lookahead); the runner path applies `shift(1)`,
  so the library numbers have no lookahead. Measured impact of the old
  quirk on the standalone sleeve: −0.04pp CAGR, +0.45pp MaxDD
  (noise-level).

## 10. Worked example (illustrative)

At month-end T (all signals valid):

| Asset | z(12m mom) | z(36m rev) | z(36m skew) | score |
|---|---|---|---|---|
| DBC | +1.10 | −0.40 | +0.20 | +1.70 |
| USO | +0.30 | +0.90 | −0.10 | −0.70 |
| GLD | −1.40 | −0.50 | −0.10 | −0.80 |

Top-2 positive: only DBC (1.70 > 0) → DBC gets 100% of the sleeve.
Portfolio: 48% SPY, 32% AGG, 20% DBC. (If DBC's score were −0.1 instead:
no positive → hold DBC alone at 20% anyway, as the best name.)

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**:

- `commsat_8020`: **11.03% CAGR / 1.08 Sharpe / −19.23% MaxDD**
  (2009-04-30 → 2026-10-16).

Not yet validated against the paper's figures (labeled reconstruction).

## 12. Known deviations from the paper

1. **A1:** Core = 60/40 SPY/AGG (paper: passive multi-asset core).
2. **A2:** Satellite weight fixed at 20% (paper: low fixed weight).
3. **A3:** Commodity sleeve = DBC/GLD/USO ETF proxies (paper: commodity
   futures).
4. **A4:** Satellite score = z(12m) − z(36m) + z(36m skew) is our ETF
   adaptation of the paper's momentum + long-term reversal + skewness
   enhancement.
5. Warmup parking in AGG is an implementation choice (no paper spec).

## 13. Pseudocode

```
INPUT: daily closes for SPY, AGG, DBC, GLD, USO (runner panel)
ME = last trading day of each calendar month
mom = pool.pct_change(12); rev = pool.pct_change(36)
skew = monthly pool returns .rolling(36).apply(sample-skewness)
for each month-end T in ME:
    w = {SPY: 0.48, AGG: 0.32}
    if any of mom/rev/skew at T is NaN (any pool asset):
        w[AGG] += 0.20                                    # warmup parking
    else:
        score_i = zscore(mom_i) - zscore(rev_i) + zscore(skew_i)  # cross-sectional
        ranked = score desc; picks = first 2 with score > 0
        if not picks: picks = [ranked best]
        w[p] += 0.20/len(picks) for p in picks
    assert sum(w) == 1.0 (1e-10)
S = max over funds of 37th valid month-end (≈ 2009-04-30, USO binding)
B_d = monthly weights ffilled on daily dates ≥ S; earn from T+1 (runner shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
