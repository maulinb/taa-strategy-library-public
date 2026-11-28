# Li & Ye (2026) — Robust Risk Parity (source record)

- **Paper:** Li, Yifan & Ye, Zhenjun, 2026. "Research on asset allocation
  strategies based on robust risk parity model," *Finance Research
  Letters*, Elsevier, vol. 92(C), March 2026, Article 109586.
- **DOI:** 10.1016/j.frl.2026.109586
- **RePEc handle:** RePEc:eee:finlet:v:92:y:2026:i:c:s1544612326001170
- **Abstract page (RePEc / IDEAS):**
  https://ideas.repec.org/a/eee/finlet/v92y2026ics1544612326001170.html
- **Publisher page:** ScienceDirect, *Finance Research Letters* vol. 92
  listing (article 109586, "Abstract only" — paywalled).
- **Captured:** 2026-10-20.

## Source actually obtained: ABSTRACT ONLY

Download attempts / sourcing hunt (2026-10-20, all logged here because
`docs/literature/DOWNLOAD_LOG.md` had another agent's unstaged changes
and was not edited):

1. Web search "Li Ye 2026 Robust risk parity Finance Research Letters" —
   found only the RePEc/IDEAS record and the ScienceDirect volume listing.
2. Web search '"Robust risk parity" Li Ye' and '"109586" "robust risk
   parity" Yifan Li' — same two sources; no PDF.
3. Web search for a working-paper version (SSRN / arXiv / RePEc working
   papers / Semantic Scholar / author pages): '"Yifan Li" "Zhenjun Ye"
   risk parity SSRN arxiv', '"Research on asset allocation strategies
   based on robust risk parity model" pdf', 'Semantic Scholar "Research
   on asset allocation strategies based on robust risk parity"' —
   **no working paper, preprint, or author copy found anywhere.**
4. RePEc page states verbatim: "Download full text from publisher — As
   the access to this document is restricted, you may want to [look] for
   a different version of it." No different version is listed.
5. ScienceDirect lists the article as "Abstract only".

Result: **full text NOT obtained.** The build in
`research/sandbox/sandbox_strategy_robriskparity.py` is an
**abstract-only reconstruction**: everything beyond the abstract text
below is a labeled inference, documented as deviations D1–D7 in that
file's SOURCE section.

## Abstract (verbatim, from the RePEc page captured 2026-10-20)

> Risk parity strategies are widely adopted in asset allocation for
> their risk-balanced advantage, yet they remain vulnerable to financial
> market uncertainty—a critical pain point for global investors amid
> volatile market conditions. Addressing dynamic market uncertainty
> remains a key challenge in optimizing risk parity performance. This
> study proposes a robust risk parity (RRP) asset allocation strategy.
> By integrating an adaptive perturbation mechanism and a robust
> covariance matrix estimation method within the traditional risk parity
> framework, the proposed strategy effectively addresses the impact of
> financial market uncertainty on investment portfolios. The RRP
> strategy dynamically adjusts the perturbation radius and employs the
> robustly estimated covariance matrix. This approach enhances portfolio
> resilience and stability while preserving the balanced allocation of
> risk across assets. Empirical analysis, based on data from the Chinese
> market spanning the period 2012 to 2024, compares the performance of
> the robust risk parity strategy against traditional risk parity (TRP),
> equal weight (EW), global minimum variance (GMV), global maximum
> return (MaxRet), and enhanced risk parity (ERP). Numerical results
> demonstrate that the RRP strategy outperforms the alternative models.
> Specifically, by incorporating GARCH volatility forecasting, market
> state identification, and factor-structured covariance estimation,
> the RRP strategy achieves higher returns and a superior Sharpe ratio,
> alongside lower volatility and maximum drawdown, resulting in an
> improved Calmar ratio. This strategy effectively enhances return
> robustness and reduces portfolio risk under uncertain market
> conditions, offering actionable insights for investors navigating
> global market volatility.

## What the abstract specifies (paper-specified) vs. does not

Paper-specified:
- Framework: traditional (equal) risk parity + robust covariance
  estimation + an adaptive perturbation mechanism whose radius is
  dynamically adjusted.
- Ingredients named: GARCH volatility forecasting, market state
  identification, factor-structured covariance estimation.
- Empirical design: Chinese market, 2012–2024; comparators TRP, EW,
  GMV, MaxRet, ERP.
- Claimed outcome (qualitative only — **no numbers are published in
  the abstract**): RRP beats all comparators on return and Sharpe,
  with lower volatility and maximum drawdown and a better Calmar ratio.

NOT specified (paywalled / not public):
- The perturbation-radius adaptation rule (the paper's core mechanism).
- The uncertainty set's exact form (ellipsoidal / box / other).
- The GARCH specification, the market-state variable / thresholds, the
  factor model (number of factors, identity), the shrinkage target.
- The Chinese-market universe (assets / indexes used), rebalance
  frequency, lookback window, transaction costs.
- **Every numerical result** (CAGR / Sharpe / vol / MaxDD / Calmar).

## References listed on the RePEc page (the paper's bibliography, partial)

1. Gambeta & Kwon (2020), "Risk Return Trade-Off in Relaxed Risk Parity
   Portfolio Optimization," *JRFM* 13(10).
2. Cesarone et al. (2020), "On the stability of portfolio selection
   models," *Journal of Empirical Finance* 59, 210–234.
3. Kolm, Tütüncü & Fabozzi (2014), "60 Years of portfolio optimization,"
   *EJOR* 234(2), 356–371.
4. Costa & Kwon (2019), "Risk parity portfolio optimization under a
   Markov regime-switching framework," *Quantitative Finance* 19(3).
5. Ledoit & Wolf (2004), "A well-conditioned estimator for
   large-dimensional covariance matrices," *J. Multivariate Analysis* 88.
6. Costa & Kwon (2020), "A robust framework for risk parity
   portfolios," *Journal of Asset Management* 21(5), 447–466. — the
   closest published antecedent for the robust-RP formulation.

## Our replication

- Sandbox: `research/sandbox/sandbox_strategy_robriskparity.py`
- Status: **ABSTRACT-ONLY RECONSTRUCTION** (see that file's SOURCE
  section, deviations D1–D7, for exactly which parts are inferred).
- Files in this folder: `source.md` (this file), `paper-page.md`
  (page copy of the RePEc abstract page), `paper-page.pdf` (PDF
  rendering of the same capture). There is no publisher PDF to save —
  it is paywalled and no open version exists (see attempts above).
