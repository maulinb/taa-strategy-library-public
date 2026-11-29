# Ouyang, Tong, Yuan, Zhou & Zhou (2026) — Unified Shrinkage source and implementation audit

**Paper:** Jialin Ouyang, Han Tong, Ming Yuan, Guofu Zhou, and Jason Zhou, “Unified Shrinkage for High-Dimensional Portfolio Choice,” SSRN 6959079, 94 pages. Primary user-supplied PDF: `ssrn-6959079.pdf` (June 20, 2026 cover date).

**Audit date:** 2026-11-29  
**Status:** Primary source recovered; paper equations extracted; first sandbox estimator, rolling Algo wrapper, French 100-portfolio data builder, tests, and focused workflow committed. The first focused workflow reached Ruff and failed because formatting was not clean; subsequent changes fixed formatting and the data-builder import path. Further commits corrected the Eq. (25) numerator, added direct equation tests for mean/weight and m/K, enforced the 240-month common warm-up, added FF3 cache building, built a 180-case U.S. rolling backtest grid, and added drift-aware turnover/next-month-cost timing tests. As of the latest check, focused run `46285328164` and Code Quality run `46285328158` were still queued; no passing pytest/CI result or empirical performance claim is confirmed.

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

The executable runner iterates over 2 U.S. panels × 4 estimation windows × 3 methods (`covariance`, `unified`, `unified_cov`) × 3 transaction-cost levels (0/10/20 bps), for **180 combinations**. Earlier references to a 36-case grid were arithmetic/documentation errors; the runner itself already generated all 180 combinations.


## Equal-weight benchmark grid correction — 2026-11-29

The runner now includes a fourth strategy, `naive_equal_weight`, in addition to Covariance, Unified, and Unified-Cov. It is volatility-targeted from the trailing sample covariance and uses the same common warm-up, next-month execution, drift-aware turnover, and transaction-cost assumptions. The resulting grid is 2 U.S. panels × 4 lookback windows × 4 strategies × 3 cost levels = **180 combinations**. The 72-combination count documented earlier referred to the pre-benchmark runner and is superseded.


## Full feasible shrinkage-variant grid — 2026-11-29

Expanded the backtest beyond the initial four-strategy subset to include all seven estimator variants implemented from the paper: Mean and Weight (only when T>N), Covariance, Unified, Unified-Raw, Unified-Cov, and Unified-Cov-Raw, plus the rolling 1/N benchmark. The runner omits Mean/Weight for T=60 because N=100 is not less than T. This yields 6 available strategies at T=60 and 8 at each of T=120/180/240, across 2 panels and 3 cost levels: (6 + 8 + 8 + 8) × 2 × 3 = **180 backtest cases**. Sample Tangency and GMV are not yet in this runner, so this is the full feasible shrinkage-family comparison plus naive benchmark, not a complete reproduction of every Table 4 row.
