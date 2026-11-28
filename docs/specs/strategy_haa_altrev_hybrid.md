# HAA-TIP-only-daily × Altrev comb_n5_bil Hybrid — Implementation Spec

**File:** `strategy_haa_altrev_hybrid.py` (root; promoted Nov 24, 2026 —
PR open, merge held for the attempt-38 full run)
**Class:** `HaaAltrevHybrid` (base `Algo`, `SELF_LOADING = True`)
**Status:** PARTIAL — HOLD (original research; see verdict in the build report)
**Origin:** hybrid/canary screen of 2026-11-24
(`hidden_files/hybrid_canary_screen_2026-11-24.md`); build report
`hidden_files/haa_altrev_hybrid_build_2026-11-24.md`. Sandbox original
kept at `research/sandbox/sandbox_strategy_haa_altrev_hybrid.py`.

## 1. What it is

A two-sleeve blend of two existing library strategies whose daily
returns are essentially uncorrelated (monthly correlation −0.005 on
the built window). The blend is formed at the **weight level**: each
parent's decision-weight frame B and relatives frame X are combined
over the union ticker set, and portfolio returns are produced by the
runner's own convention, `r[t] = Σ B[t−1] · (X[t] − 1)`
(Convention A). Nothing is curve-pasted: both parents are re-run
from their own code on every invocation.

## 2. Parents

| Leg | Source of code | Mode | Notes |
|---|---|---|---|
| HAA TIP-only daily | `strategy_haa3.py`, class `HybridAssetAllocation` (mode promoted by PR #260) | `haa_simple_daily_tiponly` | Daily-evaluated HAA-Simple: 13612U momentum on TIP (VIPSX) and SPY (VFINX); both positive → 100% VFINX, else the stronger-momentum defensive leg of VFISX / VFITX. The root class returns Convention-A decision weights, used directly (the sandbox build rebuilt decisions one-hot from the original's holding series because that class returned executed weights). Panel: `data/taa_prices.csv`, all-NaN rows dropped, ffilled — the runner's prepare_panel cleaning mirrored because this SELF_LOADING strategy ignores the runner panel. |
| Altrev reversal | `strategy_altrev.py`, `AltrevAlgo._mode_frames` | `comb_n5_bil` (native _bil twin on main) | Top/bottom-5 of 4 niche ETFs (DBMF, MNA, PBP, WTMF) by 5-day return, rebalanced daily, equal weight 1/n_active per side, shorts charged BIL financing inside the parent; the `_bil` twin adds idle cash to BIL: `W[BIL] += 1 − Σ|W[tickers]|`, applied natively by `_mode_frames` (the sandbox build applied the same adjustment by hand because its checkout predated the twins). The decision frame replicates `AltrevAlgo.run` exactly (`B = W.shift(−1)`, last row = last W, rows whose next day precedes ARTICLE_START 2007-12-27 zeroed). Verified against the attempt-37 runner row to <0.001pp CAGR and exact MaxDD. |

Union ticker set (columns of the blend B/X): VFINX, VFISX, VFITX,
DBMF, MNA, PBP, WTMF, BIL. VIPSX is a signal input only, never held.
The two legs' ticker sets are disjoint, so blend weights are a plain
weighted sum with no netting.

## 3. Blend construction

Common window: the intersection of the two legs' decision
calendars, from the Altrev leg's first decision date (2007-12-26,
the day before its first return) through its last return date
(2026-10-27, set by the Altrev daily caches) — 4,738 return days.
The parents' calendars coincide exactly on this window (verified:
zero mismatched days in either direction). Window-end limitation:
the window ends 2026-10-27 because the Altrev caches end there,
although the HAA leg alone runs to the latest panel close; the
window extends automatically when the Altrev caches refresh.

- **hybrid_5050:** `B = 0.5·B_haa + 0.5·B_altrev` every day
  (daily-rebalanced fixed mix).
- **hybrid_invvol:** `B = w·B_haa + (1−w)·B_altrev`, where the HAA
  weight `w` is reset monthly: for each month, `w` is computed from
  data through the **prior month-end** as
  `w = (1/σ_haa) / (1/σ_haa + 1/σ_alt)`, σ = standard deviation of
  each parent's daily returns over the trailing 60 observations
  (minimum 30, else w = 0.5). The schedule is causal: the weight
  applied to decisions made in month m uses only returns through
  the last day of month m−1. Built-window w: mean 0.44, range
  [0.19, 0.90].

## 4. Modes (each its own registry row)

| Mode | Blend | Vol window | Reset | Warmup weight |
|---|---|---|---|---|
| `hybrid_invvol` | inverse-volatility | 60d trailing daily σ, min 30 obs | monthly (prior month-end) | 0.5 |
| `hybrid_5050` | fixed 0.50 / 0.50 | — | daily (constant) | — |
| `haa_tiponly_ref` | parent 1 alone (w = 1) | — | — | — |
| `altrev_ref` | parent 2 alone (w = 0) | — | — | — |

## 5. Result contract

`run()` returns an `AlgoResult` over the union tickers carrying the
blend's B/X plus `blend_returns`, `blend_equity`, `blend_turnover`
and (invvol) `blend_weights`. `prepare_panel` is a passthrough
(SELF_LOADING). The test in `tests/test_haa_altrev_hybrid.py`
rebuilds returns from `res.B`/`res.X` with the runner's
`_portfolio_returns` formula and matches the mode returns to 0.0
for all four modes. The promotion-branch runner trial
(FILE_FILTER, Nov 24 2026) reproduced the build-report figures
exactly for all four modes.

Turnover convention: mean daily one-way decision-weight turnover,
`0.5·Σ|ΔB| × 252`, drift-free (target weights, not drifted
holdings) — an upper-bound-style churn measure dominated by the
Altrev leg's daily reversal rebalancing.

## 6. Validation (built window 2007-12-26 → 2026-10-27)

| Mode | CAGR | Sharpe | MaxDD | Screen figure |
|---|---|---|---|---|
| hybrid_invvol | 15.84% | 2.25 | −11.54% | 15.96% / 2.27 / −11.54% |
| hybrid_5050 | 17.02% | 2.18 | −12.09% | 17.06% / 2.18 / −12.09% |
| haa_tiponly_ref | 13.12% | 1.14 | −20.50% | 13.18% / 1.14 / −20.50% (on-window) |
| altrev_ref | 20.41% | 2.06 | −20.03% | = attempt-37 runner row, exact |

Residual differences vs the screen are attributed in the build
report (return-space curve mixing vs decision-date B/X weight
application; HAA leg data source). Statistics use the house
convention (`taa_common.metrics.perf_stats`, Sharpe = CAGR/Vol).

## 7. Maintenance note

Modifying the blend logic, the vol window/reset, either parent's
mode, or the window construction MUST update this spec and the
file's 7-section docstring together. If a parent is changed
upstream, re-verify: (a) the Altrev leg against the then-current
runner row, (b) the HAA B/X rebuild identity in the tests, before
quoting any blend figure. Stale docs are worse than no docs; mark
"needs review" over wrong.
