# Ouyang, Tong, Yuan, Zhou & Zhou (2026) — Unified Shrinkage source and implementation audit

**Paper:** Jialin Ouyang, Han Tong, Ming Yuan, Guofu Zhou, and Jason Zhou, “Unified Shrinkage for High-Dimensional Portfolio Choice,” SSRN 6959079, 94 pages. Primary user-supplied PDF: `ssrn-6959079.pdf` (June 20, 2026 cover date).

**Audit date:** 2026-12-02  
**Status:** Primary source recovered; equations, estimators, U.S./international French panel builders, tests and rolling replication harness are committed. The latest sandbox run [46335775739](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46335775739) fails closed at source-panel validation because the U.S. Size/Investment panel has a missing BIG LoINV cell in July 1976 and the Asia-Pacific ex-Japan Size/BM/OP panel contains missing observations. No full U.S. or international portfolio grid results are confirmed; no empirical performance claim is made.

## Source recovery

The primary 94-page PDF was supplied directly in this conversation. This supersedes the prior HTTP 403 access blocker. The prior audit's abstract-only status is obsolete.

## Exact contribution and rule

This is a monthly mean-variance portfolio-construction estimator, not a tactical timing signal. Section 2.3 Eq. (12) jointly shrinks (i) covariance via ridge `lambda_1`, (ii) expected returns toward a common-return component via `lambda_2`, and (iii) portfolio weights toward equal weights via `lambda_3`:

`w_hat = (1/gamma) * [(Sigma_hat + lambda_1 I)^(-1)(mu_hat + lambda_2 1) + lambda_3 1/N]`.

Sections 5.2–5.3 Eqs. (26)–(31) supply feasible data-driven tuning. The covariance-only rule selects `lambda_1` by maximizing the sample deterministic-equivalent Sharpe ratio (Eq. 28). Fully Unified chooses `lambda_1` by maximizing `m_hat' K_hat^(-1) m_hat` (Eq. 29), then derives `lambda_2=u_2/u_1`, `lambda_3=u_3/u_1` where `u=K_hat^(-1)m_hat` (Eq. 30). Unified-Cov fixes `lambda_1` at the covariance-only optimum and conditionally computes the other two parameters (Eq. 31). The paper's projected variants replace `lambda_2` and `lambda_3` by positive parts.

Unified-Cov is the practical lead because the paper emphasizes finite-sample tuning error in the full three-dimensional optimization. Sections 7.1–7.3 use rolling windows 60/120/180/240 months, next-month application, 4% target volatility, and 0/10/20 bps proportional L1 trading costs. U.S. empirical sets include 100 size/BM and 100 size/investment portfolios; international sets contain 128 portfolios.

## Existing-code overlap

The existing Kan–Wang–Zhou (2022) risky-only optimal-combining implementation is related but not equivalent. It combines GMV and zero-investment portfolios using a different estimator and objective. The new Ouyang code is separate; no existing module is relabeled.

## New implementation committed to main

- `research/sandbox/sandbox_strategy_ouyang_2026_unified_shrinkage.py`: mean-only, weight-only, covariance-only, full Unified, Unified-Raw, Unified-Cov, and Unified-Cov-Raw estimators; target-volatility scaling; N>T support for covariance-regularized modes. Mean-only and weight-only correctly require N<T. The Eq. (25) weight-shrinkage numerator was independently checked against the PDF and corrected to `N*eta*(theta2*(1' mu)+1' mu)`.
- `research/sandbox/ouyang_2026_unified_shrinkage_algo.py`: rolling monthly Algo wrapper; weights estimated through month t are applied to t+1; common 240-month warm-up; RF residual sleeve; drift-aware L1 turnover and transaction-cost accounting.
- `research/sandbox/run_ouyang_2026_unified_shrinkage_backtest.py`: repeatable two-panel, four-window, three-method, three-cost U.S. backtest grid; writes a CSV result artifact.
- `data/pull_french_ouyang_2026.py`: downloads the 100 monthly U.S. Size/BM and Size/Investment portfolio panels from Ken French's Data Library.
- `data/pull_french_ff3_monthly.py`: downloads the long-history RF series; the focused workflow now builds this cache explicitly before the Algo smoke test.
- `data/ensure_cache.py`: registers both source caches.
- `tests/test_ouyang_2026_unified_shrinkage.py`: equation-level m/K and one-channel tuning checks, N>T, target-volatility, projection, no-lookahead, drift-aware turnover, and next-month cost timing tests.
- `.github/workflows/test-ouyang-2026-unified-shrinkage.yml`: focused tests and strict changed-file Ruff checks.
- `docs/research/ouyang_2026_unified_shrinkage_rule_sheet.md`: equation and empirical-design audit.

## Explicit numerical/data conventions

The paper prescribes a positive one-dimensional `lambda_1` maximization but does not specify finite numerical endpoints. The implementation uses a logarithmic grid from max(0.01 times average variance, 0.001) when N>=T, or max(1e-7 times average variance, 1e-6) when N<T, up to 0.01 (expanded if needed), followed by local refinement. The positive lower bound for N>=T respects Theorem 5.3's compact-domain condition; these numerical endpoints are explicit conventions, not paper-specified parameters. The source data builder uses the current French Data Library return vintage; the authors' precise CRSP vintage and the full international/anomaly panels still need reconciliation. No production registry entry is added.

## Validation gate

Focused workflow `46283709538` failed at `ruff format --check`; formatting fixes and follow-up equation corrections are committed on main. The latest focused run `46285328164` (commit `d56cefdb`) and Code Quality run `46285328158` were still queued at the latest poll. The focused workflow builds both 100-portfolio panels plus French FF3, smoke-tests the rolling Algo and costs, runs the estimator tests, runs the 180-case U.S. rolling grid, uploads the CSV artifact, and smoke-tests both 100-asset inputs. A later formatting-only commit `a78f9a63` and audit/progress updates were subsequently pushed; their CI runs also need to complete. Do not mark the estimator test-validated until a green focused run is observed. Remaining gates: validate the two archive URLs and panel shapes, run rolling paper-window backtests for both U.S. panels at 0/10/20 bps, reconcile the paper's Table 4 Sharpe ratios and Table 5 maximum shorts, inspect turnover/weight stability, and document any vintage/convention differences. Do not claim strict paper replication until published tables are matched.


## Source inconsistency to resolve before empirical replication

Section 7.1 (PDF p. 42) says all strategies use rolling windows 60/120/180/240 months, defines `Tmax = 240`, and evaluates t+1 returns for t ranging from Tmax to the final observation. However, Section 7.2 (PDF p. 43) describes the U.S. 100-portfolio out-of-sample period as July 1963–December 2025. The current Ken French Data Library lists the 100 Size/BM monthly panel from July 1926, but the 100 Size/Investment monthly panel only from July 1963. A 240-month initial estimation period cannot produce July 1963 out-of-sample returns for the Size/Investment panel from that data source. This is a paper/data-period inconsistency, not something to silently paper over. Preserve both readings in the validation report and obtain clarification or reproduce the stated Section 7.1 common-start protocol separately from the Table 4 date label.

Official source metadata:
- Size/BM monthly history: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_100_port_sz.html
- Size/Investment monthly history: https://mba.tuck.dartmouth.edu/pages/faculty/Ken.french/Data_Library/det_100_port_szme_inv.html


## Grid-count correction — 2026-11-29

The executable runner originally iterated over 2 U.S. panels × 4 estimation windows × 3 methods (`covariance`, `unified`, `unified_cov`) × 3 transaction-cost levels (0/10/20 bps), for 72 combinations. This count was superseded by the later benchmark and full-variant expansions.


## Executable grid-count correction — 2026-11-29

The current runner has seven estimator variants (`mean`, `weight`, `covariance`, `unified`, `unified_raw`, `unified_cov`, `unified_cov_raw`) plus `naive_equal_weight`. The two one-channel estimators require T>N and are omitted for T=60 (N=100). With `PAPER_WINDOWS = (60, 120, 180, 240)`, each dataset runs 6 methods at T=60 and 8 methods at each of T=120/180/240, each at 0/10/20 bps: (6+8+8+8) × 3 = 90 cases per dataset, or **180 combinations across both U.S. panels**. Earlier 72- and 96-case counts describe superseded runner versions.


## Table 4 baseline coverage and high-dimensional ambiguity — 2026-11-29

The source's Table 4 (PDF p. 44) includes three conventional baselines in addition to the shrinkage estimators: sample Tangency, sample GMV, and naive 1/N. The current runner implements only the 1/N baseline. Table 4 reports Tangency and GMV even for T=60 with N=100, where the ordinary sample covariance matrix is singular (rank at most 59). The empirical-design discussion on PDF pp. 42–43 does not, in the material inspected for this audit, specify the singular-covariance convention used to construct those two sample baselines. A Moore–Penrose inverse, ridge regularization, or another convention can materially change their weights, turnover, and net Sharpe. Do not silently choose one and call it a paper replication; add these baselines only after locating the paper's explicit implementation convention or clearly label a documented sensitivity analysis.

The paper's Table 4 Unified-Cov reference Sharpe ratios (ordered T=60/120/180/240) remain the main replication target:
- Size/BM, 0/10/20 bps: 0.928/1.181/1.393/1.333; 0.851/0.956/1.257/1.242; 0.774/0.707/1.118/1.151.
- Size/Investment, 0/10/20 bps: 0.897/0.589/0.909/1.012; 0.799/0.306/0.828/0.948; 0.700/0.025/0.746/0.884.

These are source targets, not current run results. The public-data 240-month warm-up versus July 1963 OOS start conflict remains unresolved.

## International 128-portfolio replication targets — 2026-11-29

Direct inspection of the supplied PDF, Section 7.3 (PDF pp. 46–48), establishes the following design:
- N=128, assembled from four regional panels of 32 portfolios each: Europe, Japan, Asia Pacific excluding Japan, and North America.
- Panel A is the Size × Book-to-Market × Operating Profitability combination; Panel B is Size × Investment × Operating Profitability.
- Rolling windows are T=60/120/180/240, target volatility 4%, costs 0/10/20 bps, and the stated OOS span is July 1990–December 2025.
- Table 6 is the Sharpe-ratio target and Table 7 is the maximum-short-position target. These are source targets only; no international implementation or measured result is claimed yet.

Table 6 Unified-Cov Sharpe targets (T=60/120/180/240):
- Panel A, 0/10/20 bps: 1.333/1.568/1.694/1.549; 1.243/1.510/1.620/1.489; 1.151/1.453/1.545/1.428.
- Panel B, 0/10/20 bps: 1.198/1.522/1.778/1.833; 1.101/1.468/1.646/1.731; 1.004/1.415/1.512/1.628.

Table 7 Unified-Cov maximum short positions (T=60/120/180/240):
- Panel A: 0.216/0.189/0.250/0.208.
- Panel B: 0.174/0.168/0.322/0.296.

The official Ken French Data Library lists regional 32-portfolio Size/BM/OP and Size/Investment/OP panels for the four named regions. However, the archive URLs and first-month metadata must be resolved and verified from the individual regional detail pages before adding a downloader. Do not infer archive filenames from the U.S. naming pattern or substitute a developed-markets aggregate for the four regional panels.

Source: supplied SSRN 6959079 PDF, Section 7.3, Tables 6–7 (PDF pp. 46–48); official Ken French Data Library, International/Developed Markets returns listings: https://mba.tuck.dartmouth.edu/pages/faculty/Ken.French/data_library.html.

## Regional French source links verified — 2026-11-29

The official Ken French Data Library page lists the exact four regional 32-portfolio panels for each of the paper's two international constructions:
- Size × Book-to-Market × Operating Profitability: European, Japanese, Asia Pacific ex Japan, North American.
- Size × Operating Profitability × Investment: European, Japanese, Asia Pacific ex Japan, North American.

The downloader resolves the TXT/ZIP URL by matching the named construction and region in the official library HTML table row. This deliberately avoids hard-coded or inferred archive filenames. It expects July 1990 as the first monthly observation, consistent with the paper's stated international OOS period; the CI data-build step will verify this assumption against the downloaded archive rather than silently shifting dates.

Official source: Ken French Data Library, Developed Markets three-way sorts, regional panels: https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html (rows for 32 portfolios formed on Size/BM/OP and Size/OP/Investment).


## 2026-12-02 data-grid failure follow-up

- Inspected the full focused job log for [46335775739](https://github.com/maulinb/taa-strategy-library-public/actions/runs/46335775739), job `141575658279`.
- U.S. builder `data/pull_french_ouyang_2026.py` stopped in `_validate_and_trim_panel`: `size_investment` first incomplete month **1976-07-31**, missing column **BIG LoINV**. The validator permits trimming only leading incomplete Size/BM observations to preserve its 240-month pre-OOS warm-up; it refuses internal missing months because dropping them would make a rolling monthly window nonconsecutive.
- The same job then stopped in `data/pull_french_ouyang_2026_international.py`: `asia_pacific_ex_japan_size_bm_op` contains missing values. The log does not expose the raw sentinel token or every affected row; do not claim that the latest log independently proves the exact raw value `-99.99`.
- This is currently a **source-data completeness blocker**, not a demonstrated optimizer defect. Do not impute `-99.99`, fill missing returns, drop interior months, or shift the 240-month common warm-up to force a run.
- Exact next action: inspect the downloaded official French archive rows and parser output around the first incomplete cells for the U.S. Size/Investment and Asia-Pacific ex-Japan panels; determine whether they are documented French missing-value sentinels or genuinely unavailable portfolios. Then choose only a paper-supported complete-case/sample rule or obtain a verified complete source vintage. Re-run the U.S. 180-case and international 168-case grids only after the data contract passes.
