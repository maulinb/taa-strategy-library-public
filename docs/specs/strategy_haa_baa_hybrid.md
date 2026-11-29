# HAA-TIP-only-daily × BAA (baa_g4_t / baa_g4) Hybrid — Implementation Spec

**File:** `strategy_haa_baa_hybrid.py` (promoted research implementation; not canonical HAA)
**Class:** `HaaBaaHybrid` (base `Algo`, `SELF_LOADING = True`)
**Status:** PROMOTED RESEARCH IMPLEMENTATION — original research, not a published paper rule; performance figures are historical research results and require a fresh reproducible run before any endorsement
**Origin:** Keller family extension of the hybrid/canary screen of 2026-11-24
(`hidden_files/hybrid_canary_screen_2026-11-24.md`); build report
`hidden_files/haa_baa_hybrid_build_2026-11-24.md`.

## 1. What it is

A two-sleeve blend of two Keller canary systems whose monthly
returns correlate +0.46 — family resemblance, not doubling. The
blend is formed at the **weight level**: each parent's
decision-weight frame B and relatives frame X are combined over
the union ticker set, and portfolio returns are produced by the
runner's own convention, `r[t] = Σ B[t−1] · (X[t] − 1)`
(Convention A). Nothing is curve-pasted: both parents are re-run
from their own code on every invocation. The blend's edge is
arithmetic: BAA's standalone CAGR on the pair window exceeds
HAA's, so the mix raises return while the imperfect correlation
and BAA's basket structure cut the drawdown.

## 2. Parents

| Leg | Source of code | Mode | Notes |
|---|---|---|---|
| HAA TIP-only daily | `research/sandbox/sandbox_strategy_haa_daily.py`, class `HaaDaily` (the original build of the mode promoted into `strategy_haa3.py` by PR #260; this checkout's `strategy_haa3.py` predates the merge) | `haa_simple_daily_tiponly` | Daily-evaluated HAA-Simple: 13612U momentum on TIP (VIPSX) and SPY (VFINX); both positive → 100% VFINX, else the stronger-momentum defensive leg of VFISX / VFITX. Decision weights are rebuilt one-hot from the parent's daily holding series (its B is the executed frame). Panel: `data/taa_prices.csv`, truncated at its LAST_CLOSE 2026-11-19, all-NaN rows dropped, ffilled. |
| BAA Bold Asset Allocation | `strategy_baa4.py`, class `BoldAssetAllocation` | `baa_g4_t` (primary), `baa_g4` | Monthly Keller (2022) BAA: 4-asset canary (VFINX/VEIEX/VGTSX/VBMFX) on 13612W absolute momentum gates offensive/defensive; SMA(12) relative momentum ranks offensive Top-1 (G4 universe QQQ/VEIEX/VGTSX/VBMFX) and defensive Top-3, with sub-VFISX-momentum defensive picks replaced by VFISX. The `_t` mode adds a 200-day ^GSPC trend filter on the offensive regime. Run the way the runner runs it: the mode's `PANEL_UNIVERSE` subset of `data/taa_prices.csv` (weekday rows), `prepare_panel` (the Algo panel contract), then `algo.run(panel)`. Its result B is already the Convention-A decision frame; X is its daily relatives frame. |

Union ticker set (columns of the blend B/X): VFINX, VFISX, VFITX,
QQQ, VEIEX, VGTSX, VBMFX, VIPSX, PCRIX, VUSTX, VWESX. VIPSX and
^GSPC are signal inputs only (^GSPC never enters the frames).
VFISX and VFITX are held by **both** parents; their relatives
agree in the two legs on every session that carries a position
(asserted in the tests — the sole exception is the window's
first row, where BAA's X is its `fillna(1.0)` boundary value and
no in-window decision precedes it), so blend weights on the
shared columns are a plain weighted sum with no netting
convention.

## 3. Blend construction

Common window: the intersection of the parents' decision
calendars, from the BAA legs' first decision date (2003-07-31,
the first month-end signal; its weights earn the next session's
return) through the last shared date (2026-11-19, set by the
HAA leg's LAST_CLOSE truncation) — 5,865 sessions.

- **5050 forms:** `B = 0.5·B_haa + 0.5·B_baa` every day
  (daily-rebalanced fixed mix).
- **invvol forms:** `B = w·B_haa + (1−w)·B_baa`, where the HAA
  weight `w` is reset monthly: for each month, `w` is computed
  from data through the **prior month-end** as
  `w = (1/σ_haa) / (1/σ_haa + 1/σ_baa)`, σ = standard deviation
  of each parent's daily returns over the trailing 60
  observations (minimum 30, else w = 0.5). The schedule is
  causal: the weight applied to decisions made in month m uses
  only returns through the last day of month m−1. Built-window
  w (primary): mean 0.53, range [0.26, 0.92].

## 4. Modes (each its own registry row)

| Mode | BAA parent | Blend | Vol window | Reset | Warmup weight |
|---|---|---|---|---|---|
| `hybrid_invvol` | baa_g4_t | inverse-volatility | 60d trailing daily σ, min 30 obs | monthly (prior month-end) | 0.5 |
| `hybrid_5050` | baa_g4_t | fixed 0.50 / 0.50 | — | daily (constant) | — |
| `hybrid_invvol_g4` | baa_g4 | inverse-volatility | 60d trailing daily σ, min 30 obs | monthly (prior month-end) | 0.5 |
| `hybrid_5050_g4` | baa_g4 | fixed 0.50 / 0.50 | — | daily (constant) | — |
| `haa_tiponly_ref` | — | parent 1 alone (w = 1) | — | — | — |
| `baa_ref` | baa_g4_t | parent 2 alone (w = 0) | — | — | — |

## 5. Result contract

`run()` returns an `AlgoResult` over the union tickers carrying
the blend's B/X plus `blend_returns`, `blend_equity`,
`blend_turnover` and (invvol forms) `blend_weights`.
`prepare_panel` is a passthrough (SELF_LOADING). The runner
trial in `tests/test_haa_baa_hybrid.py` rebuilds
returns from `res.B`/`res.X` with the runner's
`_portfolio_returns` formula and matches the mode returns to
0.0 for all six modes.

Turnover convention: mean daily one-way decision-weight
turnover, `0.5·Σ|ΔB| × 252`, drift-free (target weights, not
drifted holdings).

## 6. Validation (built window 2003-07-31 → 2026-11-19)

| Mode | CAGR | Sharpe | MaxDD | Screen figure |
|---|---|---|---|---|
| hybrid_invvol (g4_t) | 13.53% | 1.31 | −12.73% | 13.38% / 1.32 / −12.69% |
| hybrid_5050 (g4_t) | 13.34% | 1.29 | −13.12% | 13.32% / 1.31 / −13.12% |
| hybrid_invvol_g4 | 13.58% | 1.31 | −15.05% | 13.42% / 1.32 / −15.19% |
| hybrid_5050_g4 | 13.36% | 1.29 | −15.04% | 13.36% / 1.31 / −15.04% |
| haa_tiponly_ref | 12.85% | 1.12 | −20.50% | 12.84% / 1.14 / −20.50% (on-window) |
| baa_ref (g4_t) | 13.38% | 1.06 | −19.42% | 13.35% / 1.08 / −19.42% (attempt-37 row) |

Residual differences vs the screen are attributed in the build
report (return-space curve mixing vs decision-date B/X weight
application for the invvol forms; HAA leg data source and the
one-session window end for the rest). Statistics use the house
convention (`taa_common.metrics.perf_stats`, Sharpe = CAGR/Vol).

## 7. Maintenance note

Modifying the blend logic, the vol window/reset, either parent's
mode, or the window construction MUST update this spec and the
file's 7-section docstring together. If a parent is changed
upstream, re-verify: (a) each BAA leg against the then-current
runner row, (b) the HAA B/X rebuild identity and the shared-X
agreement in the tests, before quoting any blend figure. Stale
docs are worse than no docs; mark "needs review" over wrong.


## 8. Promotion boundary

The root module is included for discovery and reproducible research. It deliberately retains the original HAA daily TIP-only parent and the BAA G4/G4-trend parent. This is **not** Keller & Keuning's canonical HAA, nor a BestFolio-published HAA variant. The parent HAA implementation is loaded from the retained sandbox source because its daily-canary rule is Maulin's own variant. Do not merge its results into canonical HAA leaderboards without labeling the hybrid and using a matched window. Focused production-path tests are in `tests/test_haa_baa_hybrid.py`; CI status is tracked independently.
