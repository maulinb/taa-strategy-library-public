#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Sepp, Artur, Hansen, Emilie & Kastenholz, Mika (2026),
    "Capital Market Assumptions and Strategic Asset Allocation Using
    Multi-Asset Tradable Factors" (MATF-CMA), working paper, SSRN
    6785958 (DOI 10.2139/ssrn.6785958). 27 pages; written May 17, 2026;
    posted May 28, 2026; last revised Oct 1, 2026; listed by the author
    as under revision at The Journal of Portfolio Management.
  - Replication status: LABELED RECONSTRUCTION OF A FRAMEWORK. This is
    not a replication of paper results and cannot be one: the paper is
    a capital-market-assumption (CMA) AUDIT framework, not a return
    strategy, and it publishes no portfolio backtest. Its published
    figures (SSRN abstract, the only paper text publicly available --
    the full text is SSRN-login-walled; delivery attempts on
    2026-10-20, the original build's plus one retry during the fix,
    both returned the HTML abstract page, not a PDF) are: four institutional providers
    and a survey consensus imply expected returns of 8.1% to 11.3% for
    the same Balanced mandate on the same risk model; the residual
    alphas of those five forecasts range from 0.02 to 0.72 in squared
    Sharpe (the largest alone supports an unconstrained Sharpe of
    0.85); capping the authors' own admitted alpha with an illustrative
    budget costs the Balanced mandate 28bp of expected return; under
    the 2022 stress scenario admitted alpha supplies 50 of the 114bp by
    which the Balanced book is expected to beat cash.
  - Public framework material (the build spec, all in the authors'
    MIT-licensed reference repo `optimalportfolios`,
    github.com/ArturSepp/OptimalPortfolios, cloned 2026-10-19 to
    ~/workspace/optimalportfolios-ref; searched first, per spec):
      * docs/research_papers.md states the paper's provider CMAs,
        factor configuration tables, licensed histories and replication
        code are NOT redistributed. Every gap below traces to that.
      * docs/app_cma_strategic_allocation.md +
        examples/docs/app_cma_strategic_allocation.py: a SYNTHETIC
        case study of the workflow (no paper data, no paper numbers).
        It pins down the construction this build follows: the CMA
        identity CMA_i = r_f + beta_i' lambda + adj_i and
        Sigma = B Sigma_F B' + D from ONE loading matrix; factors
        Equity / Rates / Credit / Commodities with premia
        4.5% / 1.0% / 1.5% / 2.0% and r_f = 3% (synthetic constants);
        and the strategic allocation maximise CMA'(w - w_bm) s.t.
        TE(w) <= tau, sum w = 1, w >= 0 against mandate benchmarks
        (Conservative / Balanced / Growth), with tau = 1% in the
        example. It also proves r_f cancels for fully-invested
        benchmark-relative programs (1'd = 0).
      * docs/gls_factor_premia.md + src/optimalportfolios/matf/: the
        audit machinery -- given loadings B and residual covariance D,
        any forecast mu reconciles exactly as
        mu = r_f*1 + w*a + B*lambda_hat + residual_alpha, with the GLS
        map lambda_hat = (B' D^-1 B)^-1 B' D^-1 (mu - r_f*1 - w*a);
        residual alpha is the part of a forecast the factor model
        cannot attribute to premia. Factor names in the matf tests
        ("Carry G10", "Carry EM") show the real MATF set splits carry
        by region; the full factor list is not published.
      * docs/app_rosaa_multi_asset_allocation.md (companion ROSAA
        paper, same authors): the shared MATF family is "seven
        multi-asset tradable factors built from futures and investable
        trackers, each targeted to 10% volatility: equity, rates,
        credit, carry, inflation, commodities and a private-equity
        premium factor", and the HCGL covariance machinery (EWMA 36m,
        group-LASSO lambda = 1e-5, Ward clusters) reused here via the
        strategy_rosaa.py port.
  - Literature saved: docs/literature/web/matf-cma/ (source.md with
    the full access-attempt log, paper-page.md = the SSRN abstract
    page copy, paper-page.pdf, ssrn-abstract-page.html).
  - REVISION 2026-10-20 (the fix; Maulin: "Can you fix Matf cma?"):
    the three fixable gaps were attacked -- (1) the audit now runs on
    REAL published provider CMAs, (2) all seven MATF factors are
    built, each vol-targeted to 10%, (3) a new mode spends the TE
    budget on the GLS-audited consensus premia of those providers.
    Provider documents saved under docs/literature/ and extracted
    2026-10-20: J.P. Morgan 2026 LTCMA full report (jpm_ltcma_
    2026.pdf; USD matrix pp. 82-83, Compound Return column);
    Horizon Actuarial Survey of Capital Market Assumptions 2026 ed.
    (horizon_actuarial_cma_survey_2026.pdf, Exhibit 4; the 2025 ed.
    also saved) -- the survey consensus, 43 advisors; BlackRock
    Investment Institute CMA data download, Aug 2026 vintage
    (blackrock_cma_2026.xlsx -- BlackRock publishes a spreadsheet,
    no PDF); Meketa 2026 CMAs (meketa_cma_2026.pdf, via the ERSRI
    Asset-Liability Study presentation); Callan 2026-2035 (PARTIAL:
    only US equity 7.25% and core bonds 4.75% are stated in Callan's
    public article text; the full table is JS/gated). Research
    Affiliates was NOT obtained (its expected-returns tool is a JS
    app unreachable from this environment; aggregator quotes were
    refused). Capture notes: docs/literature/web/matf-cma/
    providers_jpm_horizon.md and providers_blk_ra_other.md. New data
    caches (registered in data/ensure_cache.py): data/psp_daily.csv
    (PSP adjusted closes, Yahoo via data/pull_psp_cache.py) and
    data/fx_g10_carry_rates.csv (FRED OECD MEI 3M interbank rates
    via data/pull_g10_carry_rates.py).
  - What we implemented (the tradable core, quarterly rolling):
      (1) Tradable factor set: SEVEN monthly factor return series
          built from liquid ETFs/spreads (revision 2026-10-20, see
          D1), each vol-targeted to 10%.
      (2) Loadings: HCGL (hierarchical-cluster group-LASSO, ported
          from strategy_rosaa.py / the reference) of the 9-asset SAA
          universe on those factors, refit at each quarter-end on
          expanding point-in-time history; Sigma = B Sf B' + D.
      (3) Factor-implied expected returns: CMA = r_f + B lambda, with
          lambda the point-in-time EWMA(36m) trailing mean factor
          premium (annualised) and r_f the trailing mean SHY return
          (see D2). Since the 2026-10-20 revision, lambda ALSO has
          the paper's own form in one mode: the GLS-audited static
          consensus premia of real published provider CMAs
          (matfcma_saa_cma).
      (4) SAA portfolio: maximise CMA'(w - w_bm) s.t. TE <= tau,
          long-only, fully invested, vs a fixed Balanced benchmark
          (the case study's construction), re-solved quarterly.
      Plus the paper's audit applied to REAL published provider
      CMAs (D6, revision 2026-10-20) and to a stand-in forecast as a
      mechanics check, an equal-risk-budget control on the same
      covariance with NO factor-implied returns, and a fixed 60/40
      benchmark mode.
  - Deviations (ALL labeled, no silent substitutions):
      D1 factors: FIXED 2026-10-20 (originally five of seven, no
        vol targeting). All SEVEN MATF factors are now built, each
        targeted to 10% volatility: Equity (SPY), Rates (TLT),
        Credit (LQD-IEF spread), Inflation (TIP-IEF spread),
        Commodities (DBC), PEPremium (PSP minus SPY log returns --
        PSP, Invesco Global Listed Private Equity, inception
        2006-10-24, is the labeled LIQUID proxy for the private-
        equity premium; it is listed equity with PE-like exposure,
        not private equity), and CarryG10 (long the top half / short
        the bottom half of six G10 currencies ranked by their prior
        month-end 3M interbank rate differential vs USD, FRED OECD
        MEI; returns from the FXA/FXB/FXC/FXE/FXF/FXY ETF spreads).
        Vol-targeting convention (labeled; the reference repo ships
        NO factor construction or vol-targeting code -- the paper's
        factor histories are licensed -- so this follows the ROSAA
        doc's "each targeted to 10% volatility" statement): month
        t's factor return is scaled by 0.10 / sigma_{t-1}, sigma the
        annualised EWMA(36m) vol of monthly log returns through
        t-1, no leverage cap. Factors enter fits point-in-time as
        data allows (PEPremium first enters a fit 2009-12-31,
        CarryG10 2009-06-30; the panel is never truncated for them
        and nothing is backfilled before inception). Realised vols
        of the scaled series land at 0.10-0.13 -- on target given
        the one-month signal lag. STILL DEVIATING: "Carry EM" is NOT
        built -- the repo holds no EM currency vehicles at all (no
        CEW/DBV/BZF/ICN/FXS/CYB in taa_prices.csv), and inventing a
        proxy was refused; the G10 rate tails for GB/EZ are stale at
        the source (OECD publication lag: GB/EZ end 2026-01) and
        are forward-filled, labeled. Proxies remain ETFs/ETF
        spreads, not the paper's futures-based trackers. Credit and
        Inflation are tradable SPREAD returns: a spread is what a
        tradable credit/inflation factor is. Note SPY and DBC are
        simultaneously factors and universe assets (the ROSAA
        port's SPY/TLT precedent); the cross-asset information of
        the framework lives in the OTHER assets' loadings.
      D2 premia (WAS THE BIGGEST GAP; PARTIALLY FIXED 2026-10-20):
        the paper's lambda is a forward-looking object -- provider/
        consensus CMAs audited through the GLS map. That object now
        EXISTS here: the GLS audit of five real published provider
        CMAs (PROVIDER_CMAS) at the final fit yields an audited
        consensus lambda_hat, and mode matfcma_saa_cma runs the SAA
        on exactly it (static, vintage-labeled -- CMAs are annual
        publications). The HEADLINE modes still use the original
        trailing realised premium (12 x EWMA(36m) mean of monthly
        factor log returns, expanding point-in-time), kept
        deliberately so pre/post-fix results stay comparable and
        because only a trailing lambda is point-in-time honest over
        2009-2026: a 2026-vintage audited lambda_hat applied to
        2009 is an anachronism, so matfcma_saa_cma is the paper's
        OBJECT run through history as a mechanics/attribution
        exercise, NOT a live-faithful backtest before its vintage.
        The authors' own premia estimates on licensed data remain
        unavailable. The confidence grade stays LOW on this basis.
      D3 adjustments: adj_i = 0 throughout. In the paper/case study
        the adjustments are committee/provider inputs (the synthetic
        example uses -1% real estate / +1% hedge funds); none are
        public for the real framework, and inventing them would be
        fabrication. Our CMAs are purely factor-implied, so residual
        alpha of OUR OWN trailing forecast is zero by construction --
        the audit (D6) is therefore run on EXTERNAL forecasts.
      D4 universe/mandate: PARTIALLY FIXED 2026-10-20. The universe
        is still 9 liquid ETFs (the ROSAA build's universe, for
        comparability) standing in for the paper's provider asset
        classes. The mandate now ALSO includes the authors'
        synthetic case-study Balanced weights mapped onto the ETF
        universe (CASESTUDY_BENCH: Govt 20->IEF, IG 15->AGG, HY
        5->AGG -- HYG is not a held universe asset, HY risk enters
        via the Credit factor, labeled choice; DM equity 30->SPY 20
        + EFA 10; EM 10->EEM; real estate 5->VNQ; commodities
        5->DBC; hedge funds 10 have NO ETF -- redistributed pro rata
        over the other sleeves, x1/0.90, labeled). The invented
        35/35/30 Balanced benchmark is RETAINED for the headline
        modes (comparability with the pre-fix run); the case-study
        benchmark anchors matfcma_saa_cma and is the second
        expected-return column in the audit table.
      D5 cadence: the case study solves ONE synthetic date. A backtest
        needs a rolling rule; ours refits HCGL + premia and re-solves
        the SAA quarterly (the ROSAA SAA cadence), weights held
        between quarter-ends, T+1 execution, 10bp/trade. Labeled
        adaptation, not a paper rule.
      D6 audit target: FIXED 2026-10-20 (originally a naive
        stand-in). The paper audits the authors' five licensed
        provider forecasts (their identities/tables stay
        unavailable). We now audit the closest public analogue:
        five REAL published provider CMAs (J.P. Morgan LTCMA,
        Horizon Actuarial survey, BlackRock, Meketa, Callan
        partial) plus their cross-provider consensus, extracted
        from the providers' own documents (SOURCE), through the
        same GLS map at the final fit -- see the audit table in
        WHERE TO FIND RESULTS. Two labeled mechanics choices: (a)
        providers that publish fewer classes than factors leave
        the subset audit under-identified (any forecast on <= 7
        assets is exactly factor-attributable), so the table also
        reports a completed-vector audit with unpublished classes
        filled at the leave-one-out mean of the other providers;
        (b) forecasts are audited against OUR r_f (trailing SHY,
        2.37% at the audit date) rather than each provider's own
        cash assumption (2.8-3.7%). Horizons (10y vs JPM's 10-15y)
        and bases are NOT harmonized; they ride as labels. The
        naive stand-in audit (each asset's trailing EWMA(36m) mean
        through the same map, per fit) is RETAINED as a mechanics
        diagnostic only.
      D7 cash: r_f is the trailing EWMA(36m) mean SHY log return x12
        (SHY = 1-3y Treasury ETF, the repo's cash-like series with
        history from 2002; BIL starts 2007). By the case study's own
        identity r_f cancels in the benchmark-relative program, so
        this choice moves reported CMA levels only, never weights.
  - Library-path convention (as strategy_rosaa.py): run() returns
    AlgoResult(X, B), Convention A (B[t] decided at close t earns
    (t, t+1]); res.fee = 0.001 (10bp). The shared runner computes
    frictionless stats from B/X and ignores res.fee; net-of-cost
    numbers come from res.equity.

ALGORITHM INTUITION:
  Institutional CMAs are usually produced asset-by-asset and paired
  with a separately estimated covariance. The MATF-CMA claim is that
  this pairing is incoherent: any expected-return vector mu, audited
  on the loading matrix B of the risk model itself, splits into a
  factor part B*lambda (premia the model can price) and a residual
  alpha (expected return the model attributes to nothing). An
  optimizer handed mu trades on BOTH parts, so an unexamined residual
  alpha is an invisible active bet -- in the paper's five forecasts it
  is large (up to 0.72 in squared Sharpe). The framework's discipline
  is: build expected returns, covariance and stress scenarios from ONE
  matrix -- CMA = r_f + B*lambda (+ an explicit, budgeted adjustment)
  and Sigma = B Sigma_F B' + D -- so that whatever the portfolio
  believes, it believes through priced factor exposure, and any alpha
  beyond that is admitted, measured and budgeted on purpose.
  This reconstruction makes the framework tradable: B is estimated by
  HCGL on seven vol-targeted ETF tradable factors, lambda is either
  the trailing realised factor premium (headline modes) or the
  GLS-audited consensus premia of real published provider CMAs
  (matfcma_saa_cma -- the paper's own lambda object), and the
  strategic portfolio spends a small tracking-error budget (1%, the
  case study's budget; 3% in the sensitivity mode) around a Balanced
  benchmark in the direction the factor-implied CMAs point. The bet
  the BACKTEST (not the paper) makes is that trailing factor premia
  persist enough, and the benchmark-relative TE discipline is tight
  enough, that pricing the SAA through one coherent factor model
  beats both the raw benchmark (60/40 mode) and a return-blind risk
  budget on the same covariance (control mode). If premia do not
  persist, the headline mode should collapse to its benchmark minus
  costs -- which is itself the framework's audit point, made
  tradable. The audited-premia mode makes a different, weaker claim:
  that a static, currently-published consensus of institutional
  premia, spent through the same TE discipline, is a sane strategic
  anchor -- its in-sample history before the CMA vintage is an
  attribution exercise, not evidence.

WHEN IT WORKS:
  Slow, persistent factor regimes: long stretches where the trailing
  premia ordering (e.g. commodities/inflation bid in 2021-22, duration
  premium in disinflationary decades) keeps pointing the TE budget at
  exposures that continue to pay. The single-matrix coherence also
  helps in stress: covariance and expected returns cannot contradict
  each other, because both are B applied to the same factor world.

WHEN IT DOESN'T:
  Premia regime breaks: trailing EWMA(36m) premia are maximally wrong
  at turning points (duration premia estimated through 2021 were
  positive into the 2022 hiking cycle; equity premia estimated in
  early 2009 were deeply negative at the bottom). The 1% TE budget
  bounds the damage -- the headline mode can only drift so far from
  Balanced -- but the 3% mode wears it more fully. Fast V-shaped
  crashes (Mar 2020, Apr 2025) are benchmark-like drawdowns here: a
  quarterly strategic book cannot rotate inside them, by design.

PAPER-UNIQUE ITEMS:
  - The CMA identity itself: expected returns, covariance and stress
    scenarios from ONE tradable-factor loading matrix
    (CMA = r_f + B lambda + adj; Sigma = B Sigma_F B' + D). No
    separate expected-return model is allowed to disagree with the
    risk model.
  - The residual-alpha audit: GLS projection of ANY forecast onto B
    (lambda_hat = (B'D^-1 B)^-1 B'D^-1 (mu - r_f - w*a)) and the
    residual's squared Sharpe as the headline diagnostic; alpha is
    then ADMITTED under an explicit budget rather than banned (the
    paper prices its own admitted-alpha budget at 28bp of Balanced
    expected return). Since the 2026-10-20 revision this audit is
    run on real published provider CMAs -- the paper's actual
    object -- see the audit table in WHERE TO FIND RESULTS.
  - Multi-asset TRADABLE factors: premia are returns of investable
    factor portfolios (futures/trackers), not latent statistical
    factors, so a CMA can be implemented, not just believed.
  - SAA as alpha-over-tracking-error with the CMAs as the alpha and a
    mandate benchmark as the anchor (case-study construction), rather
    than unconstrained mean-variance on the CMAs.

DRAWDOWN ANATOMY:
  - No published drawdowns exist for this framework (the paper
    publishes CMA diagnostics, not a portfolio backtest). All episodes
    below [observed by us] on 2009-03-31 -> 2026-10-16, repo Yahoo
    adjusted closes, T+1 execution, net of the 10bp fee. (Refreshed
    2026-10-20 for the seven-factor vol-targeted revision; the
    pre-fix five-factor episodes were near-identical in character --
    saa Covid -20.35%, te3 -23.90%, control -19.11%, 60/40 -23.09%.)
  - Episode: Mar 2020 Covid crash -- the worst episode for BOTH
    trailing-premia SAA modes: matfcma_saa -20.06% (peak 2020-02-20
    -> trough 2020-03-18, recovered 2020-07-14); matfcma_saa_te3
    -21.19% (peak 2020-02-19 -> trough 2020-03-23, recovered
    2020-07-08). Mechanism: the quarterly strategic book cannot
    rotate inside a one-month crash, and the trailing premia into
    Feb 2020 favoured equities/commodities, so the SAA modes drew
    down slightly MORE than their own Balanced benchmark (static
    Balanced worst episode -19.14%, same peak/trough). The TE
    budget bounds the active part of the loss, not the benchmark
    part. Lesson: MATF-CMA is a strategic, not a crisis, framework;
    its drawdowns are its benchmark's drawdowns plus/minus a
    TE-bounded tilt.
  - Episode: 2022 rate-hike bear -- the worst episode for the
    control, the 60/40 AND the audited-premia mode:
    matfcma_rb_control -19.12% (peak 2021-11-09 -> trough
    2022-10-20, recovered 2024-08-23); matfcma_bal6040 -23.09%
    (peak 2021-12-27 -> trough 2022-10-14, recovered 2024-06-05);
    matfcma_saa_cma -22.86% (peak 2021-09-03 -> trough 2022-10-14,
    recovered 2024-08-19). The trailing SAA modes' 2022 window
    returns were -13.31% (saa) and -12.25% (te3) over Nov 2021-Oct
    2022 -- trailing premia had already cut the duration the
    risk-budget control kept holding. The audited mode's window
    return was -19.77%, WORSE than its own case-study static
    (-16.74%): a static audited lambda_hat whose largest premia
    are the PE premium (+10.7%) and Carry (+7.5%) keeps the book
    tilted to equity-like and duration exposure straight through
    the hiking cycle, and the 2026-vintage premia "know" the
    post-2022 yield world only in levels, not in path. [observed
    returns; mechanism inferred.] Lesson: the audited-premia
    object's risk is regime staleness -- a once-a-year static
    lambda cannot de-risk a hiking cycle.
  - Episode: Apr 2025 tariff shock -- saa -9.36%, te3 -13.03%,
    saa_cma -8.54%, control -5.62% window returns (2025-02-19 ->
    2025-04-08). Fast V; te3's wider budget was spent on equity
    tilts into the fall, the control's bond-heavy book cushioned
    it.
  - Structural: the trailing SAA modes' average tilts vs Balanced
    are persistent, not rotating (saa average weights: SPY 28% vs
    20% benchmark, GLD 11% vs 10%, TLT 8% vs 5%, EEM 4% vs 5%) --
    trailing premia ranked equities above core bonds for most of
    2009-2026, so the "active" return is largely one long regime
    bet. The audited mode's average book is different in kind (IEF
    24%, EFA 18%, SPY 17%, EEM 13% vs case-study 22/11/22/11): the
    GLS audit loads the providers' relatively high ex-US and EM
    forecasts onto the PE/Carry premia, and the optimizer spends
    its budget there. A decade in which premia rank bonds first
    would invert every sign above.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_matfcma.py
    (this file). Spec: docs/specs/sandbox_strategy_matfcma.md.
  - Literature: docs/literature/web/matf-cma/ (source.md,
    paper-page.md, paper-page.pdf, ssrn-abstract-page.html).
  - Reference clone: ~/workspace/optimalportfolios-ref (docs/
    app_cma_strategic_allocation.md, docs/gls_factor_premia.md,
    src/optimalportfolios/matf/).
  - Data: repo data/taa_prices.csv (Yahoo adjusted closes; binding
    start DBC 2006-02-06; first allocation needs 36m of premia
    history, so the report window starts 2009-03-31, matching the
    ROSAA build's fixed window); data/psp_daily.csv (PSP, from
    2006-10-24) and data/fx_g10_carry_rates.csv (FRED) for the
    PEPremium / CarryG10 factors.
  - Published figures to compare against: NONE for portfolio
    performance (see SOURCE). The paper's abstract diagnostics
    (provider CMA range 8.1-11.3%; residual-alpha squared Sharpe
    0.02-0.72) ARE now confronted with real provider CMAs -- see
    the audit table below.
  - Validation run 2026-10-20, POST-FIX (seven vol-targeted
    factors; full window 2009-03-31 -> 2026-10-16, T+1 execution,
    repo Yahoo adjusted closes). Figures are NET of the 10bp fee
    (res.equity via AlgoResult.fee); the shared runner records
    frictionless stats from B/X (ignores res.fee). Modes are NEVER
    collapsed -- one row per mode (pre-fix five-factor numbers in
    brackets where the mode existed):
      matfcma_saa:          9.11% CAGR / 0.93 Sharpe / -20.06% MaxDD
                            [pre-fix 9.17 / 0.93 / -20.35]
      matfcma_saa_te3:     10.22% CAGR / 0.94 Sharpe / -21.19% MaxDD
                            [pre-fix 10.01 / 0.90 / -23.90]
      matfcma_saa_cma:      7.76% CAGR / 0.79 Sharpe / -22.86% MaxDD
                            [NEW -- audited consensus premia]
      matfcma_rb_control:   5.90% CAGR / 0.88 Sharpe / -19.12% MaxDD
                            [pre-fix 5.86 / 0.88 / -19.11]
      matfcma_bal6040:      9.00% CAGR / 0.88 Sharpe / -23.09% MaxDD
                            [unchanged -- harness control]
    Context (NOT modes): static Balanced 35/35/30 (quarterly
    rebalanced, same cost path) 8.33% / 0.89 / -19.14% (unchanged
    from pre-fix); static case-study mapped benchmark 7.75% /
    0.84 / -19.81%. Realized TE vs own benchmark: saa 1.23%,
    te3 3.56%, saa_cma 1.21% (ex-ante budgets 1/3/1%). Mean active
    return vs own benchmark: saa +0.74%/yr, te3 +1.82%/yr,
    saa_cma +0.07%/yr. Reading: the factor-set fix barely moved the
    trailing modes (te3 improved: +0.21pp CAGR, MaxDD 2.7pp
    shallower -- the vol-targeted PE/Carry factors diversify the
    loadings); the audited-premia mode earned ~zero active return
    in-sample and carries the 2022 episode as its worst drawdown --
    an honest negative for the static-lambda object over this
    window (and, per D2, not a live-faithful test before 2026).
  - PROVIDER CMA AUDIT (Fix 1; final fit 2026-09-30, HCGL B/D on
    the seven vol-targeted factors, r_f = 2.37% trailing SHY).
    ER = implied Balanced-mandate expected return on the completed
    9-asset vector (unpublished classes filled at the leave-one-out
    mean of the other providers; every class has >= 2 publishers).
    s2(sub) = residual-alpha squared Sharpe on the provider's
    PUBLISHED subset (identified only when assets > 7 factors);
    s2(full) = same audit on the completed vector.
      provider (vintage; horizon; basis)        ER35/35/30  ERcase  s2(sub)  s2(full)
      J.P. Morgan AM (2026 LTCMA, pub. 2025-10-20; 10-15y; geom)   5.98%  5.89%  0.211  0.211
      Horizon survey (2026 ed., Aug 2026, 43 adv.; 10y; geom)      5.59%  5.63%  n/i    0.167
      BlackRock BII (Aug 2026, data 2026-06-30; 10y; geom)         6.47%  6.65%  n/i    0.090
      Meketa (2026, Jan 2026; 10y; geom)                           5.26%  5.29%  0.014  0.056
      Callan (2026-2035, article values only; 10y; nominal)        5.87%  5.91%  n/i    0.127
      CONSENSUS (cross-provider per-asset mean)                     5.83%  5.88%  0.124  0.124
    Audited consensus lambda_hat (the matfcma_saa_cma premia):
    Equity +3.16%, Rates +2.00%, Credit +3.50%, Inflation -4.74%,
    Commodities +0.99%, PEPremium +10.71%, CarryG10 +7.52%.
    VERDICT vs the abstract (provider range 8.1-11.3% expected
    return; residual alphas 0.02-0.72): expected returns NOT
    corroborated -- real 2025-26 public CMAs imply 5.3-6.7% for a
    Balanced mandate on our 9-ETF mapping, 1.5-6pp BELOW the
    paper's range on either benchmark weight set. Labeled possible
    causes: the paper's mandate carries PE/hedge-fund sleeves our
    universe cannot hold (their providers price those sleeves
    higher); the paper's four providers are not identified and may
    be more equity-bullish institutions than this public set; class
    definitions differ (e.g. JPM's REITs 8.8% vs Meketa real
    estate 5.9%). Residual alphas PARTIALLY corroborated: every
    identified/completed value (0.014-0.211) sits inside or a hair
    below the paper's 0.02-0.72 range -- same order of magnitude,
    at the LOW end, none near 0.72. Interpretation: real
    institutional forecasts ARE largely factor-attributable on a
    seven-factor model (the audit's discipline is doing real
    work), and the disagreement the paper prices is bigger in its
    licensed set than in this public one -- plausibly because a
    richer factor set (PE/carry premia included) absorbs more of
    the forecast. Caveats: horizons/bases unharmonized (labels in
    the table); audit uses our r_f, not providers' cash; subset
    identification per D6.
  - MECHANICS VERDICT: PASS on all checks (68 quarterly fits/solves
    per estimated mode, 2009-2026):
      (a) Ex-ante TE at budget: saa and saa_cma mean/max
          1.0000%/1.0000%, te3 3.0000%/3.0000% (the budget binds at
          every solve; the benchmark is always feasible).
      (b) Zero solver fallbacks in all SAA modes; weights sum to 1
          and are long-only at every quarter-end.
      (c) HCGL sanity: covariance PSD at every fit (min eigenvalue
          across fits 0.00008), mean 3.16 Ward clusters.
      (d) GLS audit identity exact: for an arbitrary test forecast,
          B*lambda_hat + residual alpha reconstructs the forecast
          to 0.0e+00 (the audit map is the reference's, verbatim
          form; pseudoinverse form since 2026-10-20, identical
          whenever G is full rank).
      (e) Control exactness: max |risk contribution - 1/9| = 0.0000
          across all 68 quarterly risk-budget solves.
      (f) Factor entry (point-in-time, observed): final fit uses
          all 7 factors; PEPremium first enters a fit 2009-12-31,
          CarryG10 2009-06-30; no truncation/backfill (PSP starts
          2006-10-24).
      (g) Naive stand-in audit (D6, mechanics only): residual-
          alpha squared Sharpe averaging 0.70 (max 3.97) across
          fits post-fix (pre-fix 2.44/9.76 on five factors) -- the
          richer vol-targeted factor set prices much more of the
          naive forecast, exactly the audit's point.
      (h) Harness controls: matfcma_bal6040 and the static Balanced
          context are byte-identical to the pre-fix run (the fix
          touched factors/premia/audit only, not the backtest
          engine).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import cvxpy as cp  # noqa: E402
from scipy.cluster.hierarchy import fcluster, ward  # noqa: E402
from scipy.spatial.distance import squareform  # noqa: E402

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401

# ------------------------------------------------------------------
# Universe, factors and labeled configuration (see SOURCE D1-D7).
# ------------------------------------------------------------------
UNIVERSE = [
    "SPY",
    "EFA",
    "EEM",  # equities
    "AGG",
    "IEF",
    "TLT",  # bonds
    "GLD",
    "VNQ",
    "DBC",
]  # alternatives

FACTOR_NAMES = ["Equity", "Rates", "Credit", "Inflation", "Commodities", "PEPremium", "CarryG10"]
# Extra tickers needed only to BUILD the tradable factors / cash rate.
FACTOR_TICKERS = ["LQD", "TIP"]  # credit (vs IEF), inflation (vs IEF)
CASH_TICKER = "SHY"  # 1-3y Treasury ETF (D7)
# G10 currency ETFs (in taa_prices.csv) for the Carry G10 factor; the
# carry SIGNAL is the 3M interbank rate differential vs USD (FRED OECD
# MEI via data/fx_g10_carry_rates.csv, builder pull_g10_carry_rates.py).
FX_ETF_BY_CCY = {"AU": "FXA", "GB": "FXB", "CA": "FXC", "EZ": "FXE", "CH": "FXF", "JP": "FXY"}
# PSP (Invesco Global Listed Private Equity, inception 2006-10-24) is
# NOT in taa_prices.csv: single-ticker cache data/psp_daily.csv
# (builder pull_psp_cache.py), the labeled liquid PE-premium proxy.
PE_PROXY_TICKER = "PSP"
PANEL_TICKERS = UNIVERSE + FACTOR_TICKERS + [CASH_TICKER] + list(FX_ETF_BY_CCY.values())

# --- Factor vol targeting (revision 2026-10-20, fixes D1) ---
# The paper's seven MATF trackers are each targeted to 10% volatility
# (companion ROSAA doc). Convention applied here (labeled): each
# factor's monthly return in month t is scaled by 0.10 / sigma_{t-1},
# where sigma is the annualised EWMA(36m) volatility of that factor's
# monthly log returns through t-1 (the framework's own 36m span). No
# leverage cap. A factor goes live after FACTOR_VOL_WARMUP months of
# raw returns; factors enter HCGL fits point-in-time once live with
# >= 24 joint monthly observations (the reference FactorCovarEstimator
# warmup_period=24 in the ROSAA doc configuration).
FACTOR_VOL_TARGET = 0.10
FACTOR_VOL_SPAN = 36
FACTOR_VOL_WARMUP = 12
FACTOR_FIT_MIN_ROWS = 24

# Balanced mandate benchmark (D4): bonds 35 / equities 35 / alts 30.
BALANCED_BENCH = {
    "SPY": 0.20,
    "EFA": 0.10,
    "EEM": 0.05,
    "AGG": 0.20,
    "IEF": 0.10,
    "TLT": 0.05,
    "GLD": 0.10,
    "VNQ": 0.10,
    "DBC": 0.10,
}
# Authors' synthetic case-study Balanced mandate (revision 2026-10-20,
# D4 partially fixed): sleeves Govt 20 / IG 15 / HY 5 / DM equity 30 /
# EM equity 10 / real estate 5 / hedge funds 10 / commodities 5, mapped
# onto the 9-ETF universe: Govt->IEF, IG->AGG, HY->AGG (HYG is not a
# held universe asset; HY risk enters via the Credit factor -- labeled
# choice), DM->SPY 20 + EFA 10, EM->EEM, RE->VNQ, Cmdty->DBC. Hedge
# funds have no ETF: their 10% is redistributed PRO RATA over the
# other sleeves (x 1/0.90), labeled. Computed, not hand-rounded.
_CASESTUDY_SLEEVES = {  # pre-redistribution, sums to 0.90
    "IEF": 0.20,
    "AGG": 0.20,
    "SPY": 0.20,
    "EFA": 0.10,
    "EEM": 0.10,
    "VNQ": 0.05,
    "DBC": 0.05,
}
CASESTUDY_BENCH = {a: _CASESTUDY_SLEEVES.get(a, 0.0) / 0.90 for a in UNIVERSE}

# --- Real published provider CMAs (Fix 1, revision 2026-10-20) ---
# Expected returns AS PUBLISHED (decimals), mapped class -> ETF:
# US large-cap equity -> SPY; developed ex-US equity -> EFA; EM
# equity -> EEM; US aggregate/core bonds -> AGG; US Treasuries ->
# IEF; US long Treasuries -> TLT; commodities -> DBC; gold -> GLD;
# US REITs/listed real estate -> VNQ. Only classes a provider
# actually publishes appear in its "mu" (the audit treats the rest
# as unforecast, never as zero). Horizons and arithmetic/geometric
# bases are NOT harmonized -- they ride as labels, per provider.
# Documents saved under docs/literature/ (see SOURCE).
PROVIDER_CMAS = [
    {
        "provider": "J.P. Morgan Asset Management",
        "vintage": "2026 LTCMA, 30th ed., published 2025-10-20 (estimates as of 2025-09-30)",
        "horizon_years": "10-15",
        "basis": "geometric (compound), nominal, USD",
        "source": "docs/literature/jpm_ltcma_2026.pdf (USD matrix, pp. 82-83, Compound Return column)",
        "mu": {
            "SPY": 0.067,
            "EFA": 0.075,
            "EEM": 0.078,
            "AGG": 0.048,
            "IEF": 0.040,
            "TLT": 0.049,
            "DBC": 0.046,
            "GLD": 0.055,
            "VNQ": 0.088,
        },
    },
    {
        "provider": "Horizon Actuarial (survey consensus)",
        "vintage": "Survey of Capital Market Assumptions, 2026 ed., Aug 2026 (43 advisors)",
        "horizon_years": 10,
        "basis": "geometric, nominal, USD (survey averages)",
        "source": "docs/literature/horizon_actuarial_cma_survey_2026.pdf (Exhibit 4, 10-year averages)",
        # us_agg_bonds = US Corporate Bonds - Core (Horizon's core
        # class); reits = general Real Estate; no Treasuries (its
        # only Treasury line is cash equivalents), no gold class.
        "mu": {"SPY": 0.0639, "EFA": 0.0684, "EEM": 0.0701, "AGG": 0.049, "DBC": 0.0466, "VNQ": 0.0631},
    },
    {
        "provider": "BlackRock Investment Institute",
        "vintage": "Capital market assumptions, Aug 2026 (data as of 2026-06-30), Starting point scenario",
        "horizon_years": 10,
        "basis": "geometric, nominal, USD",
        "source": "docs/literature/blackrock_cma_2026.xlsx (official CMA data download)",
        # eafe_equity = Global ex-US large cap (MSCI World ex-US);
        # BlackRock publishes no commodities or gold rows.
        "mu": {"SPY": 0.0897, "EFA": 0.0777, "EEM": 0.088, "AGG": 0.0488, "IEF": 0.0476, "TLT": 0.0539, "VNQ": 0.0743},
    },
    {
        "provider": "Meketa Investment Group",
        "vintage": "2026 CMA (published Jan 2026, data as of 2025-12-31; ERSRI SIC presentation 2026-02-25)",
        "horizon_years": 10,
        "basis": "geometric, nominal, USD",
        "source": "docs/literature/meketa_cma_2026.pdf (10-year geometric expected returns, pp. 40-45)",
        # us_agg_bonds = Investment Grade (Core) Bonds; TLT =
        # Long-term Government Bonds; no all-maturity Treasuries.
        "mu": {
            "SPY": 0.063,
            "EFA": 0.062,
            "EEM": 0.062,
            "AGG": 0.042,
            "TLT": 0.045,
            "DBC": 0.050,
            "GLD": 0.048,
            "VNQ": 0.059,
        },
    },
    {
        "provider": "Callan (partial)",
        "vintage": "2026-2035 Capital Markets Assumptions (Risky Business 2026 article)",
        "horizon_years": 10,
        "basis": "nominal, USD (article-stated values only; geometric basis not stated)",
        "source": "callan.com/blog/risky-business-2026 (full table "
        "is JS/gated; only US equity and core bonds are "
        "stated in text -- partial row, labeled)",
        "mu": {"SPY": 0.0725, "AGG": 0.0475},
    },
]
# Fixed 60/40 benchmark mode: 60% equities / 40% bonds, nothing else.
FIXED_6040 = {
    "SPY": 0.36,
    "EFA": 0.15,
    "EEM": 0.09,
    "AGG": 0.20,
    "IEF": 0.12,
    "TLT": 0.08,
    "GLD": 0.0,
    "VNQ": 0.0,
    "DBC": 0.0,
}

# --- HCGL (reference values, as ported in strategy_rosaa.py) ---
HCGL_REG_LAMBDA = 1e-5
HCGL_SPAN = 36  # months, EWMA span for clustering/regression
HCGL_WARMUP = 12  # months of history required per asset
HCGL_CUTOFF_FRACTION = 0.5  # dendrogram cut = 0.5 x max pairwise (1-rho)
FACTOR_COVAR_SPAN = 36  # months, EWMA span for the factor covariance
RESIDUAL_VAR_WEIGHT = 1.0  # full residual variance

# --- Premia (D2: trailing realised premia, labeled inference) ---
PREMIA_SPAN = 36  # months, EWMA span of the premia mean
PREMIA_WARMUP = 36  # months required before the first allocation

COST = 0.001  # 0.1%/trade (repo convention)
REPORT_START = "2009-03-31"  # fixed validation window (as ROSAA build)


# ============================================================
# MODE REGISTRY -- modes are NEVER collapsed; each mode is its
# own row everywhere (standing rule, Oct 18 2026).
# ============================================================
MATFCMA_MODE_REGISTRY = {
    "matfcma_saa": {
        "label": "MATF-CMA strategic allocation: maximise CMA'(w - w_bm) "
        "s.t. TE <= 1% (case-study budget) vs the Balanced "
        "benchmark; CMAs = r_f + B*lambda from HCGL loadings on "
        "7 vol-targeted tradable factors, trailing EWMA(36m) "
        "premia (D2), quarterly",
        "kind": "saa",
        "te_cap": 0.01,
        "citation": (
            "Sepp/Hansen/Kastenholz 2026 (SSRN 6785958), construction "
            "per the authors' public synthetic case study "
            "(optimalportfolios docs/app_cma_strategic_allocation.md): "
            "CMA = r_f + B*lambda, Sigma = B*Sf*B' + D, SAA maximises "
            "CMA-weighted active return within a 1% TE budget vs a "
            "mandate benchmark. Labeled reconstruction: premia are "
            "trailing realised (D2), factors are ETF proxies (D1), "
            "no published portfolio figures exist."
        ),
    },
    "matfcma_saa_te3": {
        "label": "MATF-CMA strategic allocation, TE budget 3% "
        "(labeled sensitivity): same CMAs and construction as "
        "matfcma_saa with a wider tracking-error budget",
        "kind": "saa",
        "te_cap": 0.03,
        "citation": (
            "Sepp/Hansen/Kastenholz 2026, sensitivity variant of "
            "matfcma_saa: the 3% budget is the author's labeled choice "
            "(the case study states 1% on synthetic inputs) to show how "
            "much of the factor view the 1% budget leaves unexpressed."
        ),
    },
    "matfcma_saa_cma": {
        "label": "MATF-CMA strategic allocation on AUDITED provider "
        "premia: maximise CMA'(w - w_bm) s.t. TE <= 1% vs the "
        "authors' case-study Balanced benchmark (mapped, D4); "
        "CMAs = r_f + B*lambda_hat with lambda_hat the STATIC "
        "GLS-audited consensus of real published provider CMAs "
        "(audit at the final fit; vintage labeled in "
        "PROVIDER_CMAS), quarterly",
        "kind": "saa_cma",
        "te_cap": 0.01,
        "citation": (
            "Sepp/Hansen/Kastenholz 2026 (SSRN 6785958), revision "
            "2026-10-20: the paper's own object -- provider/consensus "
            "CMAs audited through the GLS map (docs/gls_factor_premia.md) "
            "on the build's HCGL loadings. lambda_hat is a fixed "
            "audited vector (CMAs are annual publications); loadings, "
            "covariance and r_f still evolve point-in-time. Labeled "
            "counterfactual: today's audited consensus as the standing "
            "view. Providers, vintages, horizons and the class->ETF "
            "mapping are recorded in PROVIDER_CMAS and the docstring "
            "audit table; horizons/bases are NOT harmonized."
        ),
    },
    "matfcma_rb_control": {
        "label": "Control: equal-risk-budget (ERC) allocation on the "
        "SAME HCGL factor covariance, quarterly, with NO "
        "factor-implied expected returns",
        "kind": "rb",
        "citation": (
            "Control mode (author's design): isolates the CMA channel "
            "of Sepp/Hansen/Kastenholz 2026 -- identical universe, "
            "covariance and cadence as matfcma_saa, but the allocation "
            "is return-blind risk budgeting (the ROSAA SAA solver "
            "form), so any headline-vs-control gap is the premia/CMA "
            "machinery, not the covariance."
        ),
    },
    "matfcma_bal6040": {
        "label": "Benchmark: fixed 60/40 (60% SPY/EFA/EEM, 40% AGG/IEF/TLT), rebalanced quarterly to fixed weights",
        "kind": "fixed",
        "citation": (
            "Benchmark mode (author's design): a static 60/40-style "
            "reference on the same tickers and window; not part of "
            "Sepp/Hansen/Kastenholz 2026."
        ),
    },
}

MODE_REGISTRY = MATFCMA_MODE_REGISTRY


# ============================================================
# HCGL covariance estimator (ported from strategy_rosaa.py,
# which ported it from the MIT reference; see SOURCE).
# Three steps: (1) Ward clusters from EWMA(36m) correlations +
# row-group LASSO loadings; (2) EWMA(36m) factor covariance x12;
# (3) Sigma = B Sf B' + D, orthogonal residuals, weight 1.0.
# Generalised here to N assets x M factors (ROSAA: 9 x 2).
# ============================================================
def _span_to_decay(span: float) -> float:
    """EWMA decay lambda from a span: lambda = 1 - 2/(span+1)."""
    return 1.0 - 2.0 / (span + 1.0)


def _ewma_weights(n: int, span: float) -> np.ndarray:
    """Normalized EWMA weights, most recent last: w_t = l^{n-1-t}/sum."""
    lam = _span_to_decay(span)
    w = lam ** np.arange(n - 1, -1, -1, dtype=float)
    return w / w.sum()


def _ewma_mean_first_init(X: np.ndarray, span: float) -> np.ndarray:
    """Recursive EWMA mean with first-observation init (InitType.X0):
    mu_1 = x_1, mu_t = lam*mu_{t-1} + (1-lam)*x_t. X: (T, N)."""
    lam = _span_to_decay(span)
    mu = np.empty_like(X, dtype=float)
    mu[0] = X[0]
    for t in range(1, X.shape[0]):
        mu[t] = lam * mu[t - 1] + (1.0 - lam) * X[t]
    return mu


def _hcgl_clusters(Y: np.ndarray) -> np.ndarray:
    """Cluster discovery (reference defaults): Pearson EWMA(span=36)
    correlation of the EWMA-demeaned responses -> distance 1-rho ->
    Ward linkage -> cut at 0.5 x max pairwise distance.
    Y: (T, N) monthly log returns. Returns integer labels 1..G."""
    span = HCGL_SPAN
    Yd = Y - _ewma_mean_first_init(Y, span)
    w = _ewma_weights(Y.shape[0], span)
    C = (Yd * w[:, None]).T @ Yd  # EWMA-weighted second moment
    v = np.diag(C)
    denom = np.sqrt(np.outer(v, v))
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = np.where(denom > 0, C / np.maximum(denom, 1e-18), 0.0)
    corr = np.clip(corr, -1.0, 1.0)
    np.fill_diagonal(corr, 1.0)
    D = 1.0 - corr
    np.fill_diagonal(D, 0.0)
    Z = ward(squareform(D, checks=False))
    triu = D[np.triu_indices(D.shape[0], 1)]
    cut = HCGL_CUTOFF_FRACTION * (triu.max() if triu.size else 0.0)
    return fcluster(Z, t=cut, criterion="distance")


def _hcgl_betas(Y: np.ndarray, F: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """Row-group LASSO loadings (reference HCGL objective):
    min_B sum_t w_t ||y~_t - B f~_t||^2
          + 1e-5 * sum_g sqrt(|g|/G) * sum_{i in g} ||beta_i||_2,
    on EWMA(36m)-demeaned monthly log returns with normalized EWMA
    weights. Solved as a SOCP with CVXPY/CLARABEL (reference solver).
    Y: (T, N), F: (T, M). Returns (N, M) loadings."""
    span = HCGL_SPAN
    Yd = Y - _ewma_mean_first_init(Y, span)
    Fd = F - _ewma_mean_first_init(F, span)
    w = _ewma_weights(Y.shape[0], span)
    W = np.sqrt(w)[:, None]
    n, m = Y.shape[1], F.shape[1]
    B = cp.Variable((n, m))
    resid = cp.multiply(Yd - Fd @ B.T, W)
    loss = cp.sum_squares(resid)
    G = int(labels.max())
    pen = 0
    for g in range(1, G + 1):
        members = np.where(labels == g)[0]
        w_g = np.sqrt(len(members) / G)  # "normalized" group weight
        pen = pen + w_g * cp.sum(cp.norm(B[members, :], 2, axis=1))
    prob = cp.Problem(cp.Minimize(loss + HCGL_REG_LAMBDA * pen))
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if B.value is None:
        raise RuntimeError(f"HCGL group-LASSO solve failed ({prob.status})")
    return np.asarray(B.value, dtype=float)


def _ewma_factor_covar(F: np.ndarray) -> np.ndarray:
    """Annual factor covariance: 12 x EWMA(span=36) covariance of the
    EWMA-demeaned monthly factor log returns. F: (T, M)."""
    span = FACTOR_COVAR_SPAN
    Fd = F - _ewma_mean_first_init(F, span)
    w = _ewma_weights(F.shape[0], span)
    return 12.0 * (Fd * w[:, None]).T @ Fd


def _residual_variances(Y: np.ndarray, F: np.ndarray, B: np.ndarray) -> np.ndarray:
    """Annual orthogonal residual variances: v_i = 12 * sum_t w_t *
    (y~_{i,t} - beta_i' f~_t)^2, EWMA-demeaned, normalized weights."""
    span = HCGL_SPAN
    Yd = Y - _ewma_mean_first_init(Y, span)
    Fd = F - _ewma_mean_first_init(F, span)
    R = Yd - Fd @ B.T
    w = _ewma_weights(Y.shape[0], span)
    return 12.0 * (w[:, None] * R**2).sum(axis=0)


def _hcgl_covar(Y: np.ndarray, F: np.ndarray, asset_names):
    """Full HCGL fit on the (T, N)/(T, M) panels through one date.
    Returns (cov_annual, betas, labels, resid_var, n_clusters)."""
    n_valid = np.isfinite(Y).sum(axis=0)
    if bool((n_valid < HCGL_WARMUP).any()):
        bad = [asset_names[i] for i in np.where(n_valid < HCGL_WARMUP)[0]]
        raise RuntimeError(f"HCGL warmup: assets lack 12m history: {bad}")
    labels = _hcgl_clusters(Y)
    B = _hcgl_betas(Y, F, labels)
    Sf = _ewma_factor_covar(F)
    v = _residual_variances(Y, F, B)
    cov = B @ Sf @ B.T + RESIDUAL_VAR_WEIGHT * np.diag(v)
    cov = (cov + cov.T) / 2.0
    return cov, B, labels, v, int(labels.max())


# ============================================================
# Risk budgeting (control mode): reference solver form, equal
# budgets, long-only (as strategy_rosaa.py). min_y 0.5 y'Qy -
# lam sum_i b_i log(y_i), y >= 0, then w = y/sum(y).
# ============================================================
def _risk_budget_weights(sigma_ann: np.ndarray) -> np.ndarray:
    n = sigma_ann.shape[0]
    budgets = np.full(n, 1.0 / n)
    S = (sigma_ann + sigma_ann.T) / 2.0
    Q = S / np.max(np.diag(S))
    inv_vol = 1.0 / np.sqrt(np.diag(S))
    w0 = inv_vol / inv_vol.sum()
    lam = float(w0 @ Q @ w0)
    y = cp.Variable(n)
    obj = 0.5 * cp.quad_form(y, Q) - lam * cp.sum(cp.multiply(budgets, cp.log(y)))
    prob = cp.Problem(cp.Minimize(obj), [y >= 1e-12])
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if y.value is None:
        raise RuntimeError(f"risk-budgeting solve failed ({prob.status})")
    w = np.maximum(np.asarray(y.value).ravel(), 0.0)
    s = w.sum()
    if not np.isfinite(s) or s <= 0:
        raise RuntimeError("risk-budgeting produced a degenerate scale")
    return w / s


# ============================================================
# SAA: maximise CMA over tracking error (the case study's
# construction, via the reference TAA engine's hard-constraint
# form): max CMA'(w - w_bm) s.t. sqrt((w-w_bm)' S (w-w_bm)) <=
# tau, sum w = 1, w >= 0. The benchmark is always feasible
# (active weights 0), so on solver failure the fallback is the
# benchmark itself -- the only fallback that cannot breach tau.
# ============================================================
def _saa_alpha_over_te(cma: np.ndarray, w_bm: np.ndarray, sigma_ann: np.ndarray, te_cap: float) -> tuple:
    n = len(cma)
    S = (sigma_ann + sigma_ann.T) / 2.0
    w = cp.Variable(n)
    dw = w - w_bm
    prob = cp.Problem(cp.Maximize(cma @ dw), [cp.sum(w) == 1.0, w >= 0.0, cp.quad_form(dw, S) <= te_cap**2])
    prob.solve(solver=cp.CLARABEL, verbose=False)
    if w.value is not None:
        wv = np.maximum(np.asarray(w.value).ravel(), 0.0)
        s = wv.sum()
        if s > 0:
            return wv / s, prob.status
    return w_bm.copy(), f"FALLBACK({prob.status})"


# ============================================================
# Tradable factor construction (D1) and premia (D2).
# ============================================================
def _vol_target_scale(raw: pd.Series) -> pd.Series:
    """Point-in-time 10% vol-target scale for one factor (D1 fix):
    scale_t = FACTOR_VOL_TARGET / sigma_{t-1}, sigma the annualised
    EWMA(FACTOR_VOL_SPAN) volatility of the factor's monthly log
    returns strictly before t. NaN until FACTOR_VOL_WARMUP prior
    returns exist. No leverage cap (labeled)."""
    x = raw.to_numpy(dtype=float)
    scale = np.full(len(x), np.nan)
    for t in range(len(x)):
        hist = x[:t]
        hist = hist[np.isfinite(hist)]
        if len(hist) < FACTOR_VOL_WARMUP:
            continue
        w = _ewma_weights(len(hist), FACTOR_VOL_SPAN)
        mu = float((w * hist).sum())
        var = float((w * (hist - mu) ** 2).sum())
        sig = np.sqrt(12.0 * var)
        if sig > 1e-8:
            scale[t] = FACTOR_VOL_TARGET / sig
    return pd.Series(scale, index=raw.index)


def _carry_g10_log_returns(mc: pd.DataFrame, rates_me: pd.DataFrame) -> pd.Series:
    """Carry G10 factor (D1 fix, labeled construction): each month,
    rank the six G10 currencies (AU/GB/CA/EZ/CH/JP) by their 3M
    interbank rate differential vs USD observed at the PRIOR
    month-end; go long the top half / short the bottom half, equal
    weight; the factor return is the spread of the currency ETFs'
    monthly log returns (FX ETF USD total returns embed the foreign
    deposit rate, CurrencyShares structure, minus fund fees -- the
    labeled return proxy). The reference MATF set also has a
    "Carry EM": NOT built -- the repo holds no EM currency vehicles
    (no CEW/DBV/BZF/ICN in taa_prices.csv), documented in D1."""
    ccys = list(FX_ETF_BY_CCY)
    lr = np.log(mc[[FX_ETF_BY_CCY[c] for c in ccys]] / mc[[FX_ETF_BY_CCY[c] for c in ccys]].shift(1))
    lr.columns = ccys
    diff = rates_me[ccys].sub(rates_me["US"], axis=0).shift(1)
    out = pd.Series(np.nan, index=mc.index, dtype=float)
    for t in mc.index:
        s = diff.loc[t].dropna()
        r = lr.loc[t].dropna()
        common = s.index.intersection(r.index)
        if len(common) < 4:
            continue
        s, r = s[common], r[common]
        order = s.sort_values(ascending=False)
        k = len(order) // 2
        out[t] = float(r[order.index[:k]].mean() - r[order.index[-k:]].mean())
    return out


def _build_factor_log_returns(mc: pd.DataFrame, mc_psp: pd.Series, rates_me: pd.DataFrame) -> pd.DataFrame:
    """Monthly tradable-factor LOG returns from month-end prices,
    each scaled to the paper's 10% volatility target (D1 fix).

    Long-only trackers: Equity = SPY, Rates = TLT, Commodities = DBC
    (the ROSAA HCGL port's convention). Tradable SPREADS: Credit =
    LQD minus IEF, Inflation = TIP minus IEF (simple-return spreads
    converted via log(1 + r)); PE premium = PSP minus SPY log returns
    (listed private equity over public equity; PSP is the labeled
    liquid proxy, in the panel point-in-time from its 2006-10
    inception -- never backfilled). Carry G10: see
    _carry_g10_log_returns. Vol targeting is applied to every factor
    AFTER construction (spreads included -- a 10%-vol credit spread
    is a levered spread, which is what the paper's trackers are).
    """
    lr = np.log(mc / mc.shift(1))
    sr = mc.pct_change(fill_method=None)
    raw = pd.DataFrame(
        {
            "Equity": lr["SPY"],
            "Rates": lr["TLT"],
            "Credit": np.log1p(sr["LQD"] - sr["IEF"]),
            "Inflation": np.log1p(sr["TIP"] - sr["IEF"]),
            "Commodities": lr["DBC"],
            "PEPremium": np.log(mc_psp / mc_psp.shift(1)) - lr["SPY"],
            "CarryG10": _carry_g10_log_returns(mc, rates_me),
        },
        index=mc.index,
    )[FACTOR_NAMES]
    return raw * raw.apply(_vol_target_scale)


def _ewma_ann_mean(x: np.ndarray, span: float) -> float:
    """Annualised EWMA-weighted mean of monthly log returns:
    12 * sum_t w_t x_t with normalized EWMA weights (recent last)."""
    w = _ewma_weights(len(x), span)
    return float(12.0 * (w * x).sum())


def _gls_audit_sharpe2(B: np.ndarray, resid_var: np.ndarray, excess_fcst: np.ndarray):
    """The paper's residual-alpha audit (docs/gls_factor_premia.md):
    GLS-project a forecast's excess returns onto the loadings,
    lambda_hat = (B' D^-1 B)^-1 B' D^-1 y with D = diag(resid_var);
    residual alpha = y - B lambda_hat; return its squared Sharpe
    alpha' D^-1 alpha (annual units). When the forecast covers
    fewer assets than factors (a provider publishing a subset of
    classes), G is rank-deficient and lambda_hat is not identified;
    the Moore-Penrose pseudoinverse is used -- the residual alpha
    (the projection residual) is unique regardless, but it is
    mechanically compressed toward zero as coverage shrinks, which
    the audit table's asset count makes visible. None only for an
    empty forecast."""
    if B.shape[0] == 0:
        return None
    d_inv = 1.0 / np.maximum(resid_var, 1e-12)
    G = (B * d_inv[:, None]).T @ B
    A = np.linalg.pinv(G) @ (B * d_inv[:, None]).T
    lam = A @ excess_fcst
    resid = excess_fcst - B @ lam
    return float(resid @ (d_inv * resid)), lam


def _provider_cma_audit(B_df: pd.DataFrame, resid_var: pd.Series, rf: float, cma_implied: pd.Series) -> dict:
    """The paper's audit applied to REAL provider CMAs (Fix 1):
    GLS-project each provider's published forecast (mapped to the
    9-asset universe, PROVIDER_CMAS) onto the fit's loadings.
    Reported per provider:
      (a) implied Balanced-mandate expected returns (both benchmark
          weight sets) on a COMPLETED 9-asset vector: unpublished
          classes are filled at the leave-one-out mean of the OTHER
          providers publishing that class (a market fill, labeled;
          factor-implied CMA only if no other provider publishes
          the class -- does not occur in the current set, where
          every class has >= 2 publishers);
      (b) residual-alpha squared Sharpe on the PUBLISHED subset --
          identified only when the subset has more assets than
          factors (with <= n_factors assets any forecast is exactly
          factor-attributable and the statistic is trivially 0);
      (c) residual-alpha squared Sharpe on the completed vector
          (same fill as (a); the fill rows carry other providers'
          views, not this provider's, and are labeled as such).
    The consensus row audits the cross-provider per-asset mean on
    all 9 assets (every class has >= 2 publishers, so it needs no
    fill); its lambda_hat is the static audited premia vector used
    by matfcma_saa_cma. Horizons/bases are NOT harmonized across
    providers (labels ride in PROVIDER_CMAS and the printed table).
    Forecasts are audited against OUR r_f (trailing SHY); providers'
    own cash assumptions (2.8-3.7%) differ slightly -- labeled."""
    n_fac = B_df.shape[1]
    mu_frame = pd.DataFrame({rec["provider"]: pd.Series(rec["mu"], dtype=float) for rec in PROVIDER_CMAS}).reindex(
        UNIVERSE
    )
    table = []
    for rec in PROVIDER_CMAS:
        name = rec["provider"]
        mu_pub = mu_frame[name].dropna()
        assets = list(mu_pub.index)
        others = mu_frame.drop(columns=[name]).mean(axis=1)
        mu_full = mu_pub.copy()
        for a in UNIVERSE:
            if a not in mu_full.index:
                mu_full[a] = others[a] if pd.notna(others[a]) else cma_implied[a]
        mu_full = mu_full.reindex(UNIVERSE)
        s2_sub = None
        if len(assets) > n_fac:
            out = _gls_audit_sharpe2(
                B_df.loc[assets].to_numpy(), resid_var.loc[assets].to_numpy(), mu_pub.to_numpy() - rf
            )
            s2_sub = out[0] if out is not None else None
        out_full = _gls_audit_sharpe2(B_df.to_numpy(), resid_var.to_numpy(), mu_full.to_numpy() - rf)
        table.append(
            {
                "provider": name,
                "vintage": rec["vintage"],
                "horizon_years": rec["horizon_years"],
                "basis": rec["basis"],
                "n_assets": len(assets),
                "er_balanced_pct": 100.0 * float(sum(BALANCED_BENCH[a] * mu_full[a] for a in UNIVERSE)),
                "er_casestudy_pct": 100.0 * float(sum(CASESTUDY_BENCH[a] * mu_full[a] for a in UNIVERSE)),
                "resid_alpha_sharpe2": s2_sub,
                "resid_alpha_sharpe2_full": (out_full[0] if out_full else None),
            }
        )
    mu_cons = mu_frame.mean(axis=1)
    pub_assets = [a for a in UNIVERSE if pd.notna(mu_cons[a])]
    mu_cons_full = mu_cons.copy()
    for a in UNIVERSE:
        if a not in pub_assets:
            mu_cons_full[a] = cma_implied[a]
    mu_cons_full = mu_cons_full.reindex(UNIVERSE)
    out = _gls_audit_sharpe2(B_df.to_numpy(), resid_var.to_numpy(), mu_cons_full.to_numpy() - rf)
    s2_cons, lam_cons = out
    table.append(
        {
            "provider": "CONSENSUS (cross-provider mean)",
            "vintage": "see rows",
            "horizon_years": None,
            "basis": "mixed",
            "n_assets": len(pub_assets),
            "er_balanced_pct": 100.0 * float(sum(BALANCED_BENCH[a] * mu_cons_full[a] for a in UNIVERSE)),
            "er_casestudy_pct": 100.0 * float(sum(CASESTUDY_BENCH[a] * mu_cons_full[a] for a in UNIVERSE)),
            "resid_alpha_sharpe2": s2_cons,
            "resid_alpha_sharpe2_full": s2_cons,
        }
    )
    return {
        "table": table,
        "lam_consensus": pd.Series(lam_cons, index=B_df.columns),
        "mu_consensus": mu_cons_full,
        "filled_assets": [a for a in UNIVERSE if a not in pub_assets],
    }


# ============================================================
# Panel loading (SELF_LOADING: own panel from the repo's
# adjusted-close CSV, like the ROSAA build).
# ============================================================
def _load_panel() -> pd.DataFrame:
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"),
        usecols=["Date"] + PANEL_TICKERS,
        parse_dates=["Date"],
    ).sort_values("Date")
    df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
    px = df.set_index("Date")[PANEL_TICKERS]
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    return px.replace(0, np.nan)


def _month_end_trading_days(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Map each calendar month-end to the last trading day <= it."""
    me = pd.date_range(idx.min(), idx.max(), freq="ME")
    sel = sorted({idx[idx <= t].max() for t in me if (idx <= t).any()})
    return pd.DatetimeIndex(sel)


def _load_psp_month_end(me: pd.DatetimeIndex) -> pd.Series:
    """PSP month-end closes aligned to the panel's month-end trading
    days (last PSP close on or before each). NaN before PSP's
    2006-10-24 inception -- point-in-time, never backfilled."""
    path = ensure_cache("psp_daily.csv")
    df = pd.read_csv(path, parse_dates=["Date"]).sort_values("Date")
    s = df.set_index("Date")["Close"]
    s = s[~s.index.duplicated(keep="last")]
    return s.reindex(me, method="ffill")


def _load_g10_rates_month_end(me: pd.DatetimeIndex) -> pd.DataFrame:
    """G10 3M interbank rates (FRED OECD MEI) mapped to month-end
    dates: the rate dated with month-start in the same calendar month
    as each month-end, forward-filled across publication gaps
    (labeled: GB/EZ tails lag in the FRED MEI feed)."""
    path = ensure_cache("fx_g10_carry_rates.csv")
    df = pd.read_csv(path, parse_dates=["Date"]).sort_values("Date")
    rates = df.set_index("Date")
    rates.index = rates.index.to_period("M")
    out = rates.reindex(me.to_period("M")).ffill()
    out.index = me
    return out


class MatfCma(Algo):
    """MATF-CMA: HCGL loadings on tradable factors -> factor-implied
    CMAs -> alpha-over-TE strategic allocation (Sepp/Hansen/
    Kastenholz 2026, labeled reconstruction; see SOURCE).

    SELF_LOADING: loads its own panel from data/taa_prices.csv so the
    runner must not trim it (the expanding HCGL/premia windows reach
    back into pre-signal history by design).
    """

    SELF_LOADING = True

    def __init__(self, mode="matfcma_saa", **kwargs):
        super().__init__(**kwargs)
        if mode not in MATFCMA_MODE_REGISTRY:
            raise ValueError(f"Unknown MatfCma mode: {mode}")
        self.mode = mode
        self.cfg = MATFCMA_MODE_REGISTRY[mode]
        self.diag = {}
        self.audit_table = None
        self.lam_audited = None
        self._fixed_weights = None
        self.last_cma = None
        self.last_premia = None
        self.last_rf = None
        self.last_fit_date = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MatfCma":
        kwargs.pop("mode", None)
        return MatfCma(mode=mode, **kwargs)

    # ----------------------------------------------------------
    def _solve_signals(self):
        """Quarterly HCGL fits -> premia/CMAs -> per-mode weights.
        Returns (sig_quarterly_weights, daily_price_panel)."""
        px = _load_panel()
        idx = px.index
        me = _month_end_trading_days(idx)
        mc = px.loc[me]
        # Common valid period for the ASSET panel and the always-on
        # factor legs: DBC binds (2006-02-06). PSP and the FX ETFs are
        # deliberately NOT in this restriction -- their factors enter
        # point-in-time as their data becomes available (D1).
        core_tickers = UNIVERSE + FACTOR_TICKERS + [CASH_TICKER]
        mc = mc.loc[mc[core_tickers].notna().all(axis=1)]
        mc_psp = _load_psp_month_end(mc.index)
        rates_me = _load_g10_rates_month_end(mc.index)
        mlr = np.log(mc[UNIVERSE] / mc[UNIVERSE].shift(1))
        flr = _build_factor_log_returns(mc, mc_psp, rates_me)
        cash_lr = np.log(mc[CASH_TICKER] / mc[CASH_TICKER].shift(1))
        # Monthly returns panel: drop the first (all-NaN) row.
        mlr = mlr.iloc[1:]
        flr = flr.loc[mlr.index]
        cash_lr = cash_lr.loc[mlr.index]
        me_r = mlr.index

        kind = self.cfg["kind"]

        # Fixed benchmark mode: no estimation at all.
        if kind == "fixed":
            q_dates = [t for t in me_r if t.month in (3, 6, 9, 12)]
            w_fix = np.array([(self._fixed_weights or FIXED_6040)[a] for a in UNIVERSE])
            sig = pd.DataFrame(np.tile(w_fix, (len(q_dates), 1)), index=pd.DatetimeIndex(q_dates), columns=UNIVERSE)
            self.diag["rebalances"] = len(q_dates)
            return sig, px

        # --- Quarterly HCGL fits on expanding point-in-time history,
        #     gated on the premia warmup (36m, D2/D5). Factors enter
        #     a fit point-in-time: included once live (vol-target
        #     warmup done) with >= FACTOR_FIT_MIN_ROWS joint monthly
        #     observations through t (D1 fix). ---
        C_full = cash_lr.to_numpy(dtype=float)
        q_all = [t for t in me_r if t.month in (3, 6, 9, 12)]
        cov, cma_by_q = {}, {}
        B_by_q, v_by_q, incl_by_q, rf_by_q = {}, {}, {}, {}
        n_clusters, min_eigvals = [], []
        audit_s2 = []
        for t in q_all:
            k = me_r.get_loc(t)
            if k + 1 < PREMIA_WARMUP:
                continue
            Yw = mlr.iloc[: k + 1]
            Fw = flr.iloc[: k + 1]
            incl = [
                j
                for j in FACTOR_NAMES
                if Fw[j].notna().sum() >= FACTOR_FIT_MIN_ROWS and Fw[j].iloc[-FACTOR_VOL_WARMUP:].notna().all()
            ]
            if len(incl) < 2:
                continue
            rows = Fw[incl].notna().all(axis=1)
            if int(rows.sum()) < FACTOR_FIT_MIN_ROWS:
                continue
            Y = Yw.loc[rows, UNIVERSE].to_numpy(dtype=float)
            F = Fw.loc[rows, incl].to_numpy(dtype=float)
            c, B, labels, v, G = _hcgl_covar(Y, F, UNIVERSE)
            cov[t] = c
            B_by_q[t] = pd.DataFrame(B, index=UNIVERSE, columns=incl)
            v_by_q[t] = pd.Series(v, index=UNIVERSE)
            incl_by_q[t] = incl
            n_clusters.append(G)
            min_eigvals.append(float(np.linalg.eigvalsh(c).min()))
            # Premia (D2): trailing EWMA(36m) realised factor premia
            # over each included factor's available history through
            # t; cash (D7) the same for SHY. Point-in-time by slicing.
            lam = pd.Series({j: _ewma_ann_mean(Fw[j].dropna().to_numpy(), PREMIA_SPAN) for j in incl})
            rf = _ewma_ann_mean(C_full[: k + 1], PREMIA_SPAN)
            rf_by_q[t] = rf
            cma_by_q[t] = rf + B_by_q[t] @ lam  # adj = 0 (D3)
            # Audit (D6): naive stand-in forecast = each asset's own
            # trailing EWMA mean total return; audit its EXCESS over
            # r_f on this fit's loadings (mechanics diagnostic).
            naive = np.array(
                [_ewma_ann_mean(Yw.iloc[:, i].dropna().to_numpy(), PREMIA_SPAN) for i in range(Yw.shape[1])]
            )
            out = _gls_audit_sharpe2(B, v, naive - rf)
            if out is not None:
                audit_s2.append(out[0])
            self.last_cma = pd.Series(cma_by_q[t], index=UNIVERSE)
            self.last_premia = lam
            self.last_rf = rf
            self.last_fit_date = t
        q_list = sorted(cov.keys())
        self.diag["hcgl_fits"] = len(q_list)
        self.diag["hcgl_mean_clusters"] = float(np.mean(n_clusters))
        self.diag["hcgl_min_eigval"] = float(np.min(min_eigvals))
        self.diag["factors_final"] = incl_by_q[q_list[-1]]
        self.diag["factor_first_fit"] = {
            j: str(min(t for t in q_list if j in incl_by_q[t]).date())
            for j in FACTOR_NAMES
            if any(j in incl_by_q[t] for t in q_list)
        }
        if audit_s2:
            self.diag["audit_naive_mean_sharpe2"] = float(np.mean(audit_s2))
            self.diag["audit_naive_max_sharpe2"] = float(np.max(audit_s2))

        # --- Provider-CMA audit (Fix 1, D2/D6 revision): audit the
        #     REAL published provider CMAs (PROVIDER_CMAS) through
        #     the FINAL fit's GLS map. Per provider: GLS on its
        #     published asset subset -> residual-alpha squared
        #     Sharpe; implied Balanced expected return on the full
        #     9-asset vector with unpublished assets filled at the
        #     final factor-implied CMA (labeled fill). Consensus =
        #     cross-provider mean per asset -> audited lambda_hat,
        #     the static premia vector of matfcma_saa_cma. ---
        audit = _provider_cma_audit(B_by_q[q_list[-1]], v_by_q[q_list[-1]], rf_by_q[q_list[-1]], cma_by_q[q_list[-1]])
        self.audit_table = audit["table"]
        self.lam_audited = audit["lam_consensus"]
        self.diag["audit_date"] = str(q_list[-1].date())
        self.diag["audit_consensus_lam"] = {
            j: float(self.lam_audited[j]) for j in FACTOR_NAMES if j in self.lam_audited.index
        }

        sig = pd.DataFrame(np.nan, index=pd.DatetimeIndex(q_list), columns=UNIVERSE)
        if kind == "rb":
            rc_dev = []
            for t in q_list:
                w = _risk_budget_weights(cov[t])
                sig.loc[t] = w
                s = cov[t] @ w
                pv = float(w @ s)
                rc = w * s / pv if pv > 0 else w * 0.0
                rc_dev.append(float(np.abs(rc - 1.0 / len(UNIVERSE)).max()))
            self.diag["rb_max_rc_dev"] = float(np.max(rc_dev))
        else:  # "saa" / "saa_cma": alpha-over-TE
            tau = float(self.cfg["te_cap"])
            if kind == "saa_cma":
                bench = CASESTUDY_BENCH
            else:
                bench = BALANCED_BENCH
            w_bm = np.array([bench[a] for a in UNIVERSE])
            n_fallback = 0
            ex_ante_te, max_w = [], 0.0
            for t in q_list:
                if kind == "saa_cma":
                    # Static audited premia (Fix 1/3) on this fit's
                    # loadings; adj = 0 (D3).
                    lam_s = self.lam_audited.reindex(incl_by_q[t]).fillna(0.0)
                    cma_t = rf_by_q[t] + (B_by_q[t] @ lam_s).to_numpy()
                else:
                    cma_t = np.asarray(cma_by_q[t], dtype=float)
                w, status = _saa_alpha_over_te(cma_t, w_bm, cov[t], tau)
                if str(status).startswith("FALLBACK"):
                    n_fallback += 1
                sig.loc[t] = w
                dw = w - w_bm
                ex_ante_te.append(float(np.sqrt(max(dw @ cov[t] @ dw, 0.0))))
                max_w = max(max_w, float(w.max()))
            self.diag["saa_solves"] = len(q_list)
            self.diag["saa_fallbacks"] = n_fallback
            self.diag["saa_mean_exante_te"] = float(np.mean(ex_ante_te))
            self.diag["saa_max_exante_te"] = float(np.max(ex_ante_te))
            self.diag["saa_max_weight"] = max_w
        return sig, px

    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        """Library run path (Convention A): B[t] holds the weights
        decided at close t and earns returns over (t, t+1].

        The shared runner computes its summary stats frictionless from
        B/X and ignores res.fee; net-of-cost (10bp) numbers come from
        res.equity (precedent: strategy_rosaa.py).
        """
        sig, px_full = self._solve_signals()
        px = px_full[UNIVERSE]
        idx = px.index

        B = sig.reindex(idx, method="ffill")
        # No zero-filling through the warmup (standing rule): the track
        # record starts at the first valid signal date.
        first = B.dropna(how="all")
        B = B.loc[first.index.min() :].fillna(0.0)

        # NOTE: explicit ffill before pct_change is intentional (repo
        # convention): isolated NaN days are treated as no-price-change
        # and the gap return lands on the resumption day.
        Xg = px.ffill().pct_change(fill_method=None).add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]

        X = Xg.astype(np.float64)
        B = B.astype(np.float64)

        # Report on the fixed validation window.
        start = pd.Timestamp(REPORT_START)
        loc = int(X.index.searchsorted(start))
        X = X.iloc[loc:]
        B = B.iloc[loc:]

        res = AlgoResult(X, B)
        res.fee = COST
        res.mode = self.mode
        res.quarterly_w = sig  # signal-date target weights (diagnostics)
        return res


__all__ = ["MatfCma", "MATFCMA_MODE_REGISTRY", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        eq = eq.dropna()
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return (cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date())

    def _report(eq: pd.Series, tag: str):
        _c, _s, _d, _a, _b = _stats(eq)
        print(f"  {tag}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})", flush=True)

    # Full validation run: every mode its own row (standing rule).
    _eqs = {}
    _audit_algo = None
    for _m in MATFCMA_MODE_REGISTRY:
        _algo = MatfCma.from_registry(_m)
        if _m == "matfcma_saa":
            _audit_algo = _algo
        print(f"== {_m} ==", flush=True)
        print(f"   {MATFCMA_MODE_REGISTRY[_m]['label']}", flush=True)
        _res = _algo.run()
        assert isinstance(_res, AlgoResult), "run() must return AlgoResult"
        assert _res.fee is not None, "res.fee must be set (10bp convention)"
        _eqs[_m] = _res.equity
        _report(_res.equity, "net of 10bp fee")
        for _k, _v in _algo.diag.items():
            _val = f"{_v:.4f}" if isinstance(_v, float) else _v
            print(f"   diag.{_k} = {_val}", flush=True)
        if _algo.last_cma is not None:
            print(f"   last fit {_algo.last_fit_date.date()}: r_f={_algo.last_rf:.2%}", flush=True)
            print("   last premia: " + ", ".join(f"{k}={v:.2%}" for k, v in _algo.last_premia.items()), flush=True)
            print("   last CMA: " + ", ".join(f"{k}={v:.2%}" for k, v in _algo.last_cma.items()), flush=True)
    # Realized TE of the SAA modes vs the fixed 60/40 equity curve is
    # not the program's TE (that is vs Balanced, enforced ex-ante in
    # diag.saa_*); report realized vol of active returns vs the
    # Balanced buy-and-hold weights instead, computed in the run log.
    print("MODES: " + ", ".join(sorted(MATFCMA_MODE_REGISTRY)), flush=True)

    # Static benchmark contexts (NOT modes): the two Balanced anchors.
    for _name, _wts in (("Balanced 35/35/30", BALANCED_BENCH), ("CaseStudy mapped", CASESTUDY_BENCH)):
        _ba = MatfCma.from_registry("matfcma_bal6040")
        _ba._fixed_weights = _wts
        _report(_ba.run().equity, f"static {_name} (context)")

    # Provider-CMA audit table (Fix 1) from the headline mode's run.
    if _audit_algo is not None and _audit_algo.audit_table:
        print("== PROVIDER CMA AUDIT (final fit, GLS on HCGL B/D) ==", flush=True)
        for _row in _audit_algo.audit_table:
            _s2 = _row["resid_alpha_sharpe2"]
            _s2f = _row["resid_alpha_sharpe2_full"]
            _s2_txt = f"{_s2:.3f}" if _s2 is not None else "n/i (<=n_factors assets)"
            print(
                f"  {_row['provider']}: vintage={_row['vintage']} "
                f"horizon={_row['horizon_years']}y "
                f"basis={_row['basis']} assets={_row['n_assets']} "
                f"ER(Balanced)={_row['er_balanced_pct']:.2f}% "
                f"ER(CaseStudy)={_row['er_casestudy_pct']:.2f}% "
                f"residAlphaSharpe2(subset)={_s2_txt} "
                f"residAlphaSharpe2(full)={_s2f:.3f}",
                flush=True,
            )
        print(
            "  audited consensus lambda: "
            + ", ".join(f"{k}={v:.2%}" for k, v in _audit_algo.diag["audit_consensus_lam"].items()),
            flush=True,
        )
