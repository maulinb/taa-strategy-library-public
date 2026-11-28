# Implementation Spec — MATF-CMA (Sepp/Hansen/Kastenholz 2026)

**File:** `research/sandbox/sandbox_strategy_matfcma.py` (class `MatfCma`)
**Source:** Sepp, Artur, Hansen, Emilie & Kastenholz, Mika (2026),
"Capital Market Assumptions and Strategic Asset Allocation Using
Multi-Asset Tradable Factors", working paper, SSRN 6785958
(DOI 10.2139/ssrn.6785958). Abstract only in public sources (full text
SSRN-login-walled; delivery retried 2026-10-20, still walled);
framework material from the authors' MIT reference repo
`optimalportfolios` (cloned to `~/workspace/optimalportfolios-ref`):
`docs/app_cma_strategic_allocation.md`,
`examples/docs/app_cma_strategic_allocation.py`,
`docs/gls_factor_premia.md`, `src/optimalportfolios/matf/`.
**Replication status:** LABELED RECONSTRUCTION OF A FRAMEWORK. The paper
is a CMA audit framework and publishes no portfolio backtest; its
provider CMAs, factor configuration tables and replication code are
licensed and not redistributed (per `docs/research_papers.md` in the
reference repo). Mechanics-validated only. **Revision 2026-10-20:** the
audit now runs on real published provider CMAs (§8), all seven MATF
factors are built with 10% vol targeting (§4), and a new mode runs on
the audited consensus premia (§1, §6). Confidence remains LOW.
**Literature:** `docs/literature/web/matf-cma/` (source.md,
paper-page.md, paper-page.pdf, ssrn-abstract-page.html,
providers_jpm_horizon.md, providers_blk_ra_other.md); provider
documents in `docs/literature/` (`jpm_ltcma_2026.pdf`,
`horizon_actuarial_cma_survey_2025.pdf`,
`horizon_actuarial_cma_survey_2026.pdf`, `blackrock_cma_2026.xlsx`,
`meketa_cma_2026.pdf`).
**Panel contract:** SELF_LOADING. Loads its own panel from
`data/taa_prices.csv` (plus `data/psp_daily.csv` and
`data/fx_g10_carry_rates.csv` via `data/ensure_cache.py`); the
expanding HCGL/premia windows reach back into pre-signal history by
design, so the runner must not trim it.

## 1. Modes (never collapsed — one row per mode)

| Mode | Kind | TE budget (ann.) | Expected returns | Benchmark |
|---|---|---|---|---|
| `matfcma_saa` | SAA alpha-over-TE | 1% (case-study budget) | CMA = r_f + B·λ (trailing premia, D2) | Balanced (§3) |
| `matfcma_saa_te3` | SAA alpha-over-TE | 3% (labeled sensitivity) | same CMAs as `matfcma_saa` | Balanced (§3) |
| `matfcma_saa_cma` | SAA alpha-over-TE | 1% | CMA = r_f + B·λ̂, λ̂ = static GLS-audited consensus of real provider CMAs (§6, §8; vintage 2025–26 publications, audit at final fit) | Case-study mapped (§3) |
| `matfcma_rb_control` | Risk budgeting (ERC) | — | none (return-blind control) | — |
| `matfcma_bal6040` | Fixed weights | — | none | — (is a benchmark) |

All estimated modes share: the 9-ETF universe, the HCGL covariance
refit quarterly on expanding history, T+1 execution (Convention A),
10 bp/trade (`res.fee = 0.001`; net stats from `res.equity`).
`matfcma_saa_cma` is NOT point-in-time honest before its CMA vintage
(a 2026 audited λ̂ applied to 2009 is an anachronism); it is the
paper's λ object run through history as a mechanics/attribution
exercise. The trailing-λ modes are the PIT-honest headline.

## 2. Universe and factor tickers

| Role | Tickers | Purpose |
|---|---|---|
| `equities` | `SPY, EFA, EEM` | SAA asset universe |
| `bonds` | `AGG, IEF, TLT` | SAA asset universe |
| `alternatives` | `GLD, VNQ, DBC` | SAA asset universe |
| `factor-only` | `LQD, TIP` | credit / inflation spread legs (not held) |
| `pe-proxy` | `PSP` | private-equity premium factor leg (`data/psp_daily.csv`, inception 2006-10-24; not held) |
| `fx` | `FXA, FXB, FXC, FXE, FXF, FXY` | Carry G10 return legs (not held) |
| `cash` | `SHY` | r_f series (D7) |

B/X columns in the result: the 9 universe ETFs. `DBC` binds the panel
start (2006-02-06); first monthly return 2006-03-31. PSP and the FX
tickers never restrict the asset panel; factors built from them enter
fits point-in-time (§4). Carry signals come from
`data/fx_g10_carry_rates.csv` (FRED OECD MEI 3M interbank rates,
builder `data/pull_g10_carry_rates.py`; GB/EZ tails stale at source —
OECD lag, GB/EZ end 2026-01 — forward-filled, labeled).

## 3. Benchmarks (fixed weights, labeled D4)

Balanced (the trailing modes' SAA anchor; invented 35/35/30, retained
for pre/post-fix comparability): SPY .20, EFA .10, EEM .05, AGG .20,
IEF .10, TLT .05, GLD .10, VNQ .10, DBC .10.
Case-study mapped (revision 2026-10-20; the authors' synthetic
Balanced mandate Govt 20 / IG 15 / HY 5 / DM equity 30 / EM equity 10 /
real estate 5 / hedge funds 10 / commodities 5): Govt→IEF .20, IG→AGG
.15, HY→AGG .05 (HYG is not a held universe asset — labeled; HY risk
enters via the Credit factor), DM→SPY .20 + EFA .10, EM→EEM .10,
RE→VNQ .05, Cmdty→DBC .05; hedge funds have no ETF — their 10% is
redistributed pro rata (×1/0.90). Result: IEF/AGG/SPY ≈ .2222,
EFA/EEM ≈ .1111, VNQ/DBC ≈ .0556, GLD/TLT 0.
60/40 mode: SPY .36, EFA .15, EEM .09, AGG .20, IEF .12, TLT .08,
GLD/VNQ/DBC 0.

## 4. Tradable factors (D1 — fixed 2026-10-20)

Monthly log returns, all SEVEN MATF factors, each vol-targeted to 10%:

| Factor | Construction (monthly, pre-scaling) |
|---|---|
| Equity | log return of SPY |
| Rates | log return of TLT |
| Credit | log(1 + r_LQD − r_IEF), r = simple returns (tradable spread) |
| Inflation | log(1 + r_TIP − r_IEF) (tradable spread) |
| Commodities | log return of DBC |
| PEPremium | log return of PSP − log return of SPY (labeled liquid proxy) |
| CarryG10 | EW long top-half / short bottom-half of {AU, GB, CA, EZ, CH, JP} ranked by prior month-end 3M interbank differential vs USD; return = mean(long FX-ETF log rets) − mean(short) |

**Vol targeting (labeled convention):** the reference repo ships no
factor construction/vol-targeting code (licensed histories), so per
the ROSAA doc's "each targeted to 10% volatility": month t's return is
scaled by `0.10 / σ_{t−1}`, σ = annualised EWMA(36m) vol of monthly log
returns through t−1 (`FACTOR_VOL_TARGET = 0.10`, `FACTOR_VOL_SPAN =
36`), no leverage cap. A factor goes live after 12 raw months
(`FACTOR_VOL_WARMUP`).
**Point-in-time entry:** a factor joins HCGL fits once it has ≥ 24
joint monthly observations through the fit date and no gap in the last
12 months (`FACTOR_FIT_MIN_ROWS = 24`, the reference
FactorCovarEstimator warmup); fit rows are the months where all
included factors are observed. Observed first entries: base five
2009-03-31, CarryG10 2009-06-30, PEPremium 2009-12-31; final fit uses
all 7. The panel is never truncated for a factor's later start and
nothing is backfilled.
**Carry EM: NOT built** — the repo holds no EM currency vehicles
(no CEW/DBV/BZF/ICN/FXS/CYB in `taa_prices.csv`); an invented proxy
was refused (documented non-fix, D1).

## 5. HCGL covariance (ported from strategy_rosaa.py / the reference)

Refit at each quarter-end on expanding point-in-time monthly log
returns Y (T×9) and the fit's included factor returns F (T×k, k ≤ 7):

1. **Clusters:** EWMA(36m)-demeaned returns → EWMA Pearson correlations
   → distance 1−ρ → Ward linkage → cut at 0.5 × max pairwise distance.
2. **Loadings:** row-group LASSO
   min_B Σ_t w_t‖ỹ_t − B f̃_t‖² + 1e-5 · Σ_g √(|g|/G) · Σ_{i∈g}‖β_i‖₂,
   EWMA(36m) demeaning and normalized weights, no ℓ1 term, zero prior;
   CVXPY/CLARABEL SOCP. Solve failure raises loudly.
3. **Factor covariance:** Sf = 12 × EWMA(36m) covariance of demeaned
   monthly factor log returns.
4. **Assembly:** Σ = B·Sf·B′ + diag(v), v_i = 12 × EWMA-weighted mean
   squared residual (orthogonal residuals, weight 1.0). Symmetrized.

Parameters: `HCGL_REG_LAMBDA = 1e-5`, `HCGL_SPAN = 36`,
`HCGL_WARMUP = 12`, `FACTOR_COVAR_SPAN = 36`,
`RESIDUAL_VAR_WEIGHT = 1.0`.

## 6. Premia and CMAs (D2, D3, D7)

At each fit date t (data through t only), for the trailing modes:
- λ_j = 12 × EWMA(36m)-weighted mean of factor j’s monthly log returns
  (`PREMIA_SPAN = 36`, expanding history, normalized weights,
  most-recent-last).
- r_f = same statistic on SHY log returns.
- CMA = r_f + B·λ (adjustments adj = 0, D3).
- First allocation requires ≥ 36 monthly returns (`PREMIA_WARMUP = 36`)
  → first fit 2009-03-31; report window `REPORT_START = 2009-03-31`.

For `matfcma_saa_cma`: λ = λ̂, the STATIC audited consensus premia from
§8 (computed once at the final fit from the latest provider set;
r_f and B still roll quarterly). Labeled with its vintage in the mode
registry.

## 7. Portfolio construction

- **SAA modes:** max_w CMA′(w − w_bm) s.t. (w−w_bm)′Σ(w−w_bm) ≤ τ²,
  Σw = 1, w ≥ 0; τ = 1% (`matfcma_saa`, `matfcma_saa_cma`) or 3%
  (`matfcma_saa_te3`). Fallback on solver failure = the benchmark
  (always feasible). Re-solved quarterly; weights held between
  quarter-ends.
- **Control:** risk budgeting, equal 1/9 budgets, long-only, on the
  same Σ: min_y ½ y′Qy − λ Σ b_i log y_i, w = y/Σy, Q = Σ/max diag(Σ),
  λ = variance of the inverse-vol start (reference solver form).
- **60/40:** fixed weights of §3 at every quarter-end.

## 8. Audits (D6 — fixed 2026-10-20)

**Provider audit (the paper's object).** `PROVIDER_CMAS` holds expected
returns AS PUBLISHED (decimals), mapped class→ETF (US LC→SPY,
dev ex-US→EFA, EM→EEM, Agg/core→AGG, Treasuries→IEF, long
Treasuries→TLT, commodities→DBC, gold→GLD, REITs/real estate→VNQ),
with per-provider vintage / horizon / basis labels — NOT harmonized:

| Provider | Vintage | Horizon | Basis | Classes mapped |
|---|---|---|---|---|
| J.P. Morgan AM LTCMA | 2026 ed., pub. 2025-10-20 | 10–15y | geometric, nominal, USD | 9/9 |
| Horizon Actuarial survey | 2026 ed., Aug 2026 (43 advisors) | 10y | geometric, nominal, USD | 6/9 (core = corp core; no Treasuries/gold) |
| BlackRock BII | Aug 2026 (data 2026-06-30) | 10y | geometric, nominal, USD | 7/9 (EFA = World ex-US; no cmdty/gold) |
| Meketa | 2026 (Jan 2026) | 10y | geometric, nominal, USD | 8/9 (Agg = IG core; no Treasuries) |
| Callan (partial) | 2026–2035 | 10y | nominal, USD (article-stated) | 2/9 (full table JS/gated) |

Research Affiliates: not obtained (JS tool unreachable; aggregator
quotes refused). At the final fit, each provider's forecast is
GLS-projected on B with D = diag(resid var):
λ̂ = (B′D⁻¹B)⁺B′D⁻¹(μ − r_f·1) (pseudoinverse; equals the inverse when
full rank); residual alpha = y − Bλ̂; statistic = α′D⁻¹α (squared
Sharpe). Reported per provider: (a) implied Balanced expected return
on a completed 9-asset vector — unpublished classes filled at the
leave-one-out mean of the other providers (every class has ≥ 2
publishers); (b) residual-alpha s² on the published subset —
identified only when published assets > 7 factors; (c) residual-alpha
s² on the completed vector. The consensus row audits the
cross-provider per-asset mean on all 9 assets; its λ̂ is
`matfcma_saa_cma`'s premia vector. Forecasts are audited against our
r_f (trailing SHY; 2.37% at the audit date), not providers' own cash
assumptions (2.8–3.7%) — labeled.

**Naive stand-in audit (retained, mechanics only).** Per fit, each
asset’s trailing EWMA(36m) mean total return, excess over r_f, is
projected the same way; post-fix mean s² 0.70 (max 3.97) across fits.
Diagnostics only; never traded.

## 9. Validation (2026-10-20 post-fix, net of 10 bp, 2009-03-31 → 2026-10-16)

| Mode | CAGR | Sharpe | MaxDD | Pre-fix (5 factors) |
|---|---|---|---|---|
| `matfcma_saa` | 9.11% | 0.93 | −20.06% | 9.17% / 0.93 / −20.35% |
| `matfcma_saa_te3` | 10.22% | 0.94 | −21.19% | 10.01% / 0.90 / −23.90% |
| `matfcma_saa_cma` | 7.76% | 0.79 | −22.86% | — (new) |
| `matfcma_rb_control` | 5.90% | 0.88 | −19.12% | 5.86% / 0.88 / −19.11% |
| `matfcma_bal6040` | 9.00% | 0.88 | −23.09% | unchanged (harness control) |

Static contexts (not modes): Balanced 35/35/30 8.33% / 0.89 / −19.14%
(unchanged); case-study mapped 7.75% / 0.84 / −19.81%. Realized TE /
mean active vs own benchmark: saa 1.23% / +0.74%/yr; te3 3.56% /
+1.82%/yr; saa_cma 1.21% / +0.07%/yr.

**Provider audit (final fit 2026-09-30)** — verdict vs the abstract's
8.1–11.3% / 0.02–0.72: expected returns NOT corroborated (real
providers imply 5.26–6.47% Balanced on this mapping); residual alphas
PARTIALLY corroborated (0.014–0.211, inside/at the low end of the
paper's range):

| Provider | ER (Balanced) | ER (case-study) | s² subset | s² full |
|---|---|---|---|---|
| J.P. Morgan AM | 5.98% | 5.89% | 0.211 | 0.211 |
| Horizon survey | 5.59% | 5.63% | n/i (6 ≤ 7) | 0.167 |
| BlackRock BII | 6.47% | 6.65% | n/i (7 ≤ 7) | 0.090 |
| Meketa | 5.26% | 5.29% | 0.014 | 0.056 |
| Callan (partial) | 5.87% | 5.91% | n/i (2 ≤ 7) | 0.127 |
| Consensus | 5.83% | 5.88% | 0.124 | 0.124 |

Audited consensus λ̂: Equity +3.16%, Rates +2.00%, Credit +3.50%,
Inflation −4.74%, Commodities +0.99%, PEPremium +10.71%, CarryG10
+7.52%.

Mechanics: ex-ante TE at budget every solve (all SAA modes); 0
fallbacks; PSD at all 68 fits (min eig 0.00008); GLS identity exact;
control risk contributions exact; factor PIT entry per §4; bal6040 +
static Balanced byte-identical to the pre-fix run.
Full detail in the strategy file’s WHERE TO FIND RESULTS.

**Case-study reproduction verified (2026-10-20).** The authors’
published synthetic case study (optimalportfolios-ref
docs/app_cma_strategic_allocation.md + canonical script: 8 asset
classes, 4 factors Equity/Rates/Credit/Commodities, premia
4.5/1.0/1.5/2.0%, r_f 3%, adjustments −1% real estate / +1% hedge
funds, TE budget 1%) was run through THIS build’s machinery
(`_saa_alpha_over_te`, `_gls_audit_sharpe2`) on the case study’s own
inputs — not the ETF universe. Result: MATCH WITHIN ROUNDING.
CMA construction and the GLS audit map agree to machine precision
(max deviation 9e-16; feeding the factor-implied CMA back through
the audit map returns λ̂ = the published premia to 4e-17 with
residual-alpha Sharpe² ≈ 0). SAA active weights vs the published
Balanced table: max deviation 0.045pp with adjustments and 0.041pp
factor-implied-only — inside the table’s 0.05pp rounding; vs the
authors’ own active-set closed form our solver agrees to ≤0.003pp,
inside the 0.005pp tolerance the authors state for their own
solver. TE binds at 1.0000% in all six solves; expected active
return 0.287% (published 0.29%), adjustments contributing 0.084%
(published 0.08%, 29%). Conclusion: our machinery reproduces the
authors’ workflow exactly on shared inputs; the audit gap vs the
paper’s headline figures (8.1–11.3% ERs, Sharpe² to 0.72) sits in
the licensed provider inputs, which the authors do not publish
(“licensed consensus/JPM data and exact replication bundles remain
local” — research_papers.md).
