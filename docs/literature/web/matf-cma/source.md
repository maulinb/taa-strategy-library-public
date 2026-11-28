# MATF-CMA — source record

- **Paper:** Sepp, A., Hansen, E. & Kastenholz, M. (2026), "Capital Market
  Assumptions and Strategic Asset Allocation Using Multi-Asset Tradable
  Factors", working paper, SSRN 6785958.
  URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6785958
  DOI: 10.2139/ssrn.6785958. 27 pages; date written May 17, 2026;
  posted 28 May 2026; last revised 1 Oct 2026. Author's page lists it as
  "Under revision at the Journal of Portfolio Management".
- **Captured:** 2026-10-20.
- **Our build:** research/sandbox/sandbox_strategy_matfcma.py
  (labeled reconstruction of the framework — see its SOURCE section).

## Access attempts (2026-10-20)

1. **SSRN abstract page** — FETCHED (HTTP 200). Abstract, keywords,
   citation and bibliographic record saved verbatim in `paper-page.md`;
   raw HTML saved as `ssrn-abstract-page.html`; PDF rendering saved as
   `paper-page.pdf`.
2. **SSRN full-text PDF** (Delivery.cfm?abstractid=6785958) — FAILED:
   the delivery endpoint returned an HTML page (60,533 bytes,
   text/html), not a PDF — SSRN requires sign-in / blocks anonymous
   delivery. No PDF obtained.
3. **Web search for full text** (SSRN mirrors, RePEc, author pages) —
   no full text found. The author's research page
   (artursepp.com/research) lists the paper with a BibTeX entry only,
   no PDF link.
4. **Authors' reference repository** (`optimalportfolios`, MIT,
   github.com/ArturSepp/OptimalPortfolios, cloned 2026-10-19 to
   ~/workspace/optimalportfolios-ref) — SEARCHED FIRST, per build spec.
   Findings:
   - `docs/research_papers.md` states explicitly: "The MATF-CMA and FAJ
     snapshots, configuration tables, licensed histories and replication
     code are not redistributed." The paper's provider CMAs, factor
     definitions and empirical results are LICENSED and unavailable.
   - `docs/app_cma_strategic_allocation.md` +
     `examples/docs/app_cma_strategic_allocation.py` — a SYNTHETIC case
     study of the workflow (no paper data, no paper numbers): 4 factors
     (Equity, Rates, Credit, Commodities), 8 asset classes, premia
     4.5%/1.0%/1.5%/2.0%, risk-free 3%, CMA identity
     CMA = r_f + B·lambda + adj, Sigma = B·Sigma_F·B' + D, and the SAA
     construction maximise CMA'(w − w_bm) s.t. TE(w) <= 1% vs mandate
     benchmarks (Conservative / Balanced / Growth). This is the closest
     public statement of the paper's construction and is what our
     headline mode follows.
   - `src/optimalportfolios/matf/` — production MATF module: GLS
     factor-premia inference (`gls_diagnostic/`), CMA diagnostics,
     CMA identification/uncertainty, Sharpe accounting. Factor names
     appearing in its tests include "Carry G10" and "Carry EM",
     indicating the real MATF set splits carry by region; the full
     factor list is not published in the repo.
   - `docs/gls_factor_premia.md` — the audit machinery: given loadings
     B and residual covariance D, any forecast mu reconciles as
     mu = r_f·1 + w·a + B·lambda_hat + residual alpha, with
     lambda_hat = (B'D^-1 B)^-1 B'D^-1 (mu − r_f·1 − w·a).
   - `docs/app_rosaa_multi_asset_allocation.md` (the companion ROSAA
     paper) — the shared factor family: "Seven multi-asset tradable
     factors built from futures and investable trackers, each targeted
     to 10% volatility: equity, rates, credit, carry, inflation,
     commodities and a private-equity premium factor", and the HCGL
     covariance machinery (EWMA 36m, group-LASSO lambda 1e-5, Ward
     clusters) that our build reuses via the strategy_rosaa.py port.

## What was obtained

**Abstract only** for the paper itself, plus the public framework
material above from the reference repository. No full text, no provider
CMA tables, no paper backtest of a portfolio exists in public sources:
the paper is a CMA *audit framework*, not a return strategy. Its
published figures (all from the abstract) are:

- Four institutional providers + a survey consensus imply expected
  returns of **8.1% to 11.3%** for the same Balanced mandate on the same
  risk model.
- Residual alphas of the five forecasts: **0.02 to 0.72 in squared
  Sharpe** (largest alone supports an unconstrained Sharpe of **0.85**).
- Capping the authors' own admitted alpha with an illustrative budget
  costs the Balanced mandate **28 bp** of expected return.
- Under the 2022 stress scenario, admitted alpha supplies **50 of the
  114 bp** by which the Balanced book is expected to beat cash.

There are **no published portfolio CAGR / Sharpe / MaxDD figures** to
validate a backtest against. Our sandbox build is therefore a labeled
reconstruction of the framework's tradable core (HCGL loadings on
tradable factor proxies -> factor premia -> factor-implied CMAs ->
alpha-over-TE strategic allocation), validated on mechanics only.

## Revision 2026-10-20 (the fix)

- SSRN delivery retried once: still the HTML abstract page, not a PDF.
  Full text remains walled; nothing was saved from the retry.
- Real provider CMAs obtained for the audit (Fix 1) — capture notes in
  `providers_jpm_horizon.md` (J.P. Morgan LTCMA 2026; Horizon
  Actuarial Survey 2025 + 2026) and `providers_blk_ra_other.md`
  (BlackRock BII Aug 2026; Meketa 2026; Callan partial; Research
  Affiliates NOT obtained — JS tool unreachable, aggregator quotes
  refused). Documents in `docs/literature/`: `jpm_ltcma_2026.pdf`,
  `horizon_actuarial_cma_survey_2025.pdf`,
  `horizon_actuarial_cma_survey_2026.pdf`, `blackrock_cma_2026.xlsx`
  (BlackRock publishes a spreadsheet, no PDF), `meketa_cma_2026.pdf`.
- Audit outcome (final fit 2026-09-30, build's HCGL B/D): providers
  imply Balanced expected returns of 5.26–6.47% (paper's range
  8.1–11.3% — NOT corroborated); residual-alpha squared Sharpes
  0.014–0.211 (paper's 0.02–0.72 — partially corroborated, low end).
  Full table in the strategy file's WHERE TO FIND RESULTS.
