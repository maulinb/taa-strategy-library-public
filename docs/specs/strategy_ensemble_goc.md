# Implementation Spec — GOC Ensemble (GGCE / Overnight / CDaR blend)

**File:** `strategy_ensemble_goc.py` (class `GOCEnsemble`)
**Source:** ORIGINAL RESEARCH — ensemble study conducted 2026-10-12
(`research/ensemble_study_20261012.md`). Not a replication of any published
paper; the three component sleeves are cited individually below.
**Replication status:** n/a (original research); sleeve modes pinned to the
study (`ggce_standard`, `overnight_momentum`, `cdar_90`).
**Spec scope:** the `GOCEnsemble` implementation and both modes in
`MODE_REGISTRY`. The ensemble holds no direct positions — it blends the
sleeves' realized daily portfolio returns at fixed weights.

## 1. Modes

| Mode | Sleeves (weight) | Study result (2012-02 → 2026-10, curve blend) |
|---|---|---|
| `goc_equal` | 1/3 GGCE + 1/3 Overnight + 1/3 CDaR | 9.99% CAGR / 1.70 Sharpe / −10.21% MaxDD |
| `goc_ggce50_overnight50` | 1/2 GGCE + 1/2 Overnight (no CDaR) | 12.43% / 1.58 / −14.53% |

Sleeve weights must sum to 1.0 (hard error otherwise). The study grid-searched
50/50, 60/40, 70/30, 80/20 and found no stable optimum; equal weight was the
most robust across windows (never underperformed the best single sleeve by
more than 0.004 Sharpe in any window). Trailing-Sharpe adaptive weighting
underperformed static in the pilot (1.05 vs 1.44 Sharpe) and was rejected.

## 2. Universe (exact tickers and roles)

The ensemble holds no direct positions; its investable set is the union of
the three sleeve universes (used for data provisioning only):

- **GGCE sleeve** (`GlobalGrowthCycleEnhanced`, mode `ggce_standard`):
  `SPY / VXUS / IEF / BIL`.
- **Overnight sleeve** (`OvernightStrategy`, mode `overnight_momentum`):
  sector ETFs `XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLRE, XLU, XLV, XLY`
  (plus OHLCV data, fetched internally when not supplied).
- **CDaR sleeve** (`CDaROptimizer`, mode `cdar_90`):
  `SPY / IEF / GLD / BIL`.

Union (16 tickers): `SPY, VXUS, IEF, BIL, GLD, XLB, XLC, XLE, XLF, XLI, XLK,
XLP, XLRE, XLU, XLV, XLY`. Sleeves are imported and run unmodified; each
strips to its own universe internally.

## 3. Data inputs and point-in-time timing

- **Prices:** the runner-supplied daily close panel covering the 16-ticker
  union. Sleeves run against this panel; the file reads no data files
  itself.
- **Sleeve timing is per-sleeve:** GGCE (monthly dual-momentum + OECD CLI
  diffusion regime), Overnight (21-day overnight momentum, top-3 sectors,
  close-to-open leg), CDaR (monthly LP minimizing 90% CDaR subject to a 6%
  annual return target). Each sleeve's signals use only data available at
  its own decision points — no lookahead; the blend averages only realized
  returns.
- **Date alignment:** sleeves have different warmups (GGCE starts 2012-02
  on the standalone full panel, Overnight 2005, CDaR 2009); the blend is
  computed on the **inner join** of the sleeve return indexes, so the
  ensemble's start is set by the latest-starting sleeve (GGCE).
  A sleeve missing a common date is filled with a gross return of 1.0
  (flat) for that date.

## 4. Signal computation (per day d)

There is no ensemble-level signal. For each sleeve s with registry weight
w_s, run the sleeve independently (`_run_sleeve`) to get its daily gross
return series r_s(d):

- **GGCE** (`exec: "convention_a"` since 2026-11-14; was `"pre_shifted"`):
  `run_daily_direct` now returns decision-date-aligned B, so `res.r` is
  re-paired inside `_run_sleeve` exactly like the other sleeves (weights
  shifted, not returns). Before the fix the ggce sleeve double-lagged:
  ggce's own B_d was pre-shifted AND `_recalculate` shifted B again, so
  the ggce decision first earned from t+2. (The `"pre_shifted"` concept
  is retired; all sleeves are Convention-A.)
- **Overnight** and **CDaR** (`exec: "convention_a"`): the sleeve returns
  B[t] = weights DECIDED at close t. Because the ensemble blends `res.r`
  directly and never passes through the runner's `B.shift(1)`, the
  decision-date weights are re-paired with next-day returns here:
  r_s(d) = Σ_i B_i(d−1) × (X_i(d) − 1) + 1.0, with NaN filled to 1.0.
  Merely shifting the return series would only relabel dates while keeping
  each signal day's own return paired with signal-day knowledge (the
  lookahead would survive); the re-pairing is the actual fix (audit
  2026-10-12; the first attempted `r.shift(1)` fix was wrong and was
  superseded).

The ensemble's daily gross return is then the fixed-weight blend:

r_ensemble(d) = w_ggce × r_ggce(d) + w_on × r_on(d) + w_cdar × r_cdar(d)

## 5. Portfolio construction

- **Construction = return blending, not weight blending.** The sleeves have
  disjoint universes, so weight-level blending is undefined; the blend is
  on realized daily gross returns (a daily-rebalanced portfolio of the
  three sleeve equity curves).
- The result is packaged as a synthetic single-asset `AlgoResult`:
  X = one column `GOC_BLEND` holding the blended gross returns, B = 1.0 on
  the common date index, so `AlgoResult._recalculate` reproduces the
  blended returns exactly.
- Sleeve modes are pinned to the study — changing a sleeve mode
  invalidates the SOURCE validation numbers. Changing blend weights
  creates a new mode; never edit in place.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Sleeve date coverage | Inner join of sleeve indexes; a sleeve missing a common date contributes 1.0 (flat) |
| Sleeve-weight normalization | Registry weights must sum to 1.0 (hard error); no renormalization |
| Execution honesty | All sleeves `convention_a` (since 2026-11-14): re-paired (weights shifted, not returns); the `pre_shifted` tag is retired |
| Empty overlap | No common dates → `RuntimeError` (fail loudly) |

## 7. Sleeve pinning and execution honesty

The 2026-10-12 audit found the CDaR sleeve earned its own signal
month-end's return (1-day lookahead) because the ensemble bypasses the
runner's `B.shift(1)`. The attempted fix (shifting the return series)
only relabeled dates — the lookahead survived. The actual fix re-pairs
decision-date weights with next-day returns, i.e. the runner's
`(B.shift(1) × (X − 1))` convention applied inside `_run_sleeve`.
Audit-measured impact on `goc_equal`: 10.4445%/1.7904/−10.4498% →
10.4419%/1.7897/−10.5347% (2012-02-01 → 2026-10-12) — the lookahead
flattered the blend by ~0.00pp CAGR; MaxDD deepens 0.08pp without the
signal-day cushion. The 151 affected days are exactly the monthly signal
dates.

2026-11-14 (Pattern-B double-lag, cf. #81/PR #83): the ggce sleeve was
tagged `"pre_shifted"` because strategy_ggce.py pre-shifted its own B_d —
but `_recalculate` shifted B again, so `res.r` (used as-is) already
carried a double lag (decision first earned from t+2). The ggce B_d is
now decision-date aligned and the sleeve is retagged `"convention_a"`;
`_run_sleeve` re-pairs it from B and X exactly like the other sleeves
(verified: re-paired r identical to res.r, max abs diff 0.0 over 5124
rows). Runner trial (data asof 2026-11-13): goc_equal 11.11% / 1.67 /
−9.54% (was 11.25% / 1.70 / −9.29%), goc_ggce50_overnight50 14.16% /
1.55 / −14.08% (was 14.37% / 1.58 / −14.08%).

## 8. Warmup, validity, and start of track record

- The ensemble's start is the inner join of the sleeves' valid dates:
  GGCE is binding (2012-02 on the standalone full panel; the study's curve
  blend starts 2012-02).
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the ensemble needs the
  FULL UNTRIMMED panel. Reason: the runner's default trim (first all-valid
  date of the 16-ticker union) is driven by the latest-inception peripheral
  ticker (XLC, Jun 2018), which destroys GGCE's 13-month warmup and ~7
  years of ensemble history: the Oct 17 runner output starts 2019-06-28
  (11.38% CAGR) while the strategy's own full-panel computation starts
  2012-01-31 (9.40% CAGR / 1.64 Sharpe / −11.47% MaxDD) — different
  windows, different numbers, same code. The sleeves each trim their own
  universes internally; the ensemble's track record is then defined by the
  sleeve inner join. **Code follow-up pending:** a `prepare_panel`
  override requesting the full panel. Do NOT modify strategy code.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** daily (return-level). The blend weights are
  fixed; no threshold rebalancing.
- **Signal → execution:** per-sleeve (see §4); the ensemble itself adds no
  lag beyond the sleeves' own execution-shifted returns. All sleeves are
  now Convention-A (the ggce `"pre_shifted"` tag was retired 2026-11-14;
  see §4/§7). The synthetic `GOC_BLEND` asset has B = 1.0, so the
  runner's `B.shift(1)` is harmless (shifting a constant-1.0 weight frame
  changes nothing).

## 10. Worked example

`goc_equal` on day d. Sleeve gross returns: GGCE 1.0012, Overnight 0.9987,
CDaR 1.0001.
r_ensemble(d) = (1/3)(1.0012) + (1/3)(0.9987) + (1/3)(1.0001) = 1.000000.
The blend's daily loss/gain is the average of three weakly-correlated
returns (GGCE↔Overnight daily correlation 0.16), which is why the blend's
Sharpe (1.64–1.70) exceeds every sleeve's standalone Sharpe.

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv` — the Oct 17, 2026 full-library run
(file written 2026-10-18). NOTE: these windows start 2019-06-28, reflecting
the runner's 16-ticker pre-trim (§8), NOT the strategy's own 2012 start.

| Mode | Window (runner) | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `goc_equal` | 2019-06-28 → 2026-10-16 | 11.38% | 1.720 | −9.29% |
| `goc_ggce50_overnight50` | 2019-06-28 → 2026-10-16 | 14.53% | 1.600 | −14.08% |

Strategy's own full-panel computation (standalone, 2012-01-31 →
2026-10-12): `goc_equal` 9.40% CAGR / 1.64 Sharpe / −11.47% MaxDD;
`goc_ggce50_overnight50` 12.43% / 1.58 / −14.53% (study runner-up). The gap
between the two rows is the pre-trim information loss described in §8 —
use the standalone figures as the strategy's intended baseline. Both
standalone figures were measured pre-fix and need re-measurement
post-fix (the ggce sleeve timing changed; see §7).

Post-fix runner trial 2026-11-14 (data asof 2026-11-13, same runner
windows): `goc_equal` 11.11% / 1.67 / −9.54% (was 11.25% / 1.70 /
−9.29% on the pre-fix trial), `goc_ggce50_overnight50` 14.16% / 1.55 /
−14.08% (was 14.37% / 1.58 / −14.08%).

## 12. Known deviations from the paper / write-up

There is no source paper — this is original research (ensemble study
2026-10-12). Design choices from the study: (a) fixed weights, not
adaptive; (b) daily return blending, not weight blending; (c) equal
weights for the 3-way; (d) 50/50 GGCE/Overnight as the pair runner-up;
sleeve modes pinned to `ggce_standard` / `overnight_momentum` / `cdar_90`.

## 13. Pseudocode

```
INPUT: daily close panel P covering the 16-ticker sleeve union (+ OHLCV, optional)
for each sleeve spec (class, mode, weight, exec) in the mode's registry entry:
    sleeve = class.from_registry(mode)
    res = sleeve.run_daily_direct(P)          # sleeves strip own universes internally
    r = gross-return series from res
    if exec == "convention_a":                 # all sleeves since 2026-11-14
        # re-pair decision-date weights with next-day returns (the lookahead fix)
        r = (res.B.shift(1) * (res.X - 1)).sum(axis=1) + 1.0
        r = r.fillna(1.0)
    # (the retired "pre_shifted" branch — GGCE used res.r as-is — was removed
    # 2026-11-14: ggce's B_d is now Convention-A; see §4/§7)
common = intersection of all sleeve r indexes, sorted     # GGCE start is binding
blended(d) = Σ_sleeves weight_s × r_s(d)  (missing date → 1.0)
X = DataFrame({"GOC_BLEND": blended});  B = 1.0 on the same index
return AlgoResult(X, B)                                    # single synthetic asset
```
