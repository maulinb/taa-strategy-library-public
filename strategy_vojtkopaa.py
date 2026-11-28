#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vojtko & Javorska, "Pragmatic Asset Allocation Model for Semi-Active
Investors" (SSRN 4715415, posted Feb 18, 2024; Quantpedia overview).

A staggered-tranche tactical allocation: the portfolio is divided into
four tranches of 25% each, each rebalanced once per year, with exactly
one tranche trading each quarter (Jan/Apr/Jul/Oct), a 1-month signal
lag, a yield-curve gate choosing between a risk and a defensive
sleeve, 12-month momentum/mean selection inside each sleeve, and a
stop-loss that ejects long-held assets that fall below their 12-month
moving average.

THIS IS NOT Keller & Keuning's PAA. Keller & Keuning's Protective
Asset Allocation (library root strategy_paa2.py) is a different
strategy: a single monthly portfolio ranked on 12-month momentum with
a crash-protection cash rule. Vojtko & Javorska's Pragmatic Asset
Allocation (PAA in their paper's own naming, hence the confusion) is
the four-tranche, quarterly-staggered, yield-curve-gated model built
here. Do not confuse the two, and do not merge this file into
strategy_paa2.py.

SOURCE:
  - Paper: Vojtko & Javorska, "Pragmatic Asset Allocation Model for
    Semi-Active Investors", SSRN 4715415 (posted Feb 18, 2024).
  - Replication status: PARTIAL -- labeled reconstruction
    (modern-window, ETF proxies). The rules below were verified
    against the FULL PAPER (docs/literature/ssrn-4715415.pdf, read
    Nov 8, 2026) -- the six steps, tranche calendar, 1-month lag,
    yield-curve gate, hedging portfolio, and stop-loss all check
    against the paper text; the one rule deviation found (BIL placed
    in zero-return cash per AllocateSmartly) was corrected to holding
    BIL (see defensive-selection note below). The paper's own numbers
    are over Dec 1927-Aug 2023 and unreachable with ETF proxies:
    our window (2009-2026) does not overlap the paper window, so no
    replication is claimed -- directionally consistent only (see
    Validation).
  - CANONICAL STATUS: mode "vojtkopaa" (class VojtkoPAA) is the
    CANONICAL Pragmatic Asset Allocation implementation -- the most
    paper-faithful: four 25% tranches, one re-set per quarter,
    signals Dec 31/Mar 31/Jun 30/Sep 30, invest one month later
    (Jan 31/Apr 30/Jul 31/Oct 31), 12-month minimum hold, six steps
    verified against the full paper. Two earlier root implementations
    of the same paper are preserved here as modes, not as separate
    files (duplicate rule, AGENT_PROCEDURES §4.1):
      * PragmaticAA modes pragmatic_aa_original / pragmatic_aa_amended
        / pragmatic_yc12m (formerly strategy_pragmaticaa.py). They
        invest about one month earlier than the paper's signal-to-
        invest lag, and when only one hedge candidate passes its
        trend filter they put 100% of the hedge sleeve in that
        single qualifier (the paper and the canonical mode split
        half-of-remainder instead; see the spec's "Differences
        from the legacy modes" section).
      * PragmaticAssetAllocation modes paa_mom_only / paa_mom_trend
        / paa_full (formerly strategy_pragmatic_aa.py). Step-ablation
        stack; cash is the BIL sleeve (Nov 2026 cash-leg fix; was
        synthetic CASH, 0% return); the yield-curve
        gate reads data/treasury_inputs.csv.
    Each legacy mode keeps its class name and registry key so
    dashboard labels (PragmaticAA [mode], PragmaticAssetAllocation
    [mode]) and from_registry() calls still resolve. Their engines
    are unchanged; only the file that holds them moved.
  - Paper typos (worked tranche example): the paper writes "The same
    is done for 31.7.1928, held until 31.7.1929, and finally,
    31.10.1928" in the signal-date position of its parallel
    construction ("in 31.3.1928, we calculate the signal ... then
    30.4.1928 is being invested"); 31.7 and 31.10 are the INVEST
    dates, one month after the Jun 30 / Sep 30 signals, as the
    paper's own rebalancing list (31.1, 30.4, 31.7, 31.10)
    confirms. Implemented as signals Dec 31/Mar 31/Jun 30/Sep 30
    -> invests Jan 31/Apr 30/Jul 31/Oct 31.
    Earlier verification (Nov 3, 2026) used the AllocateSmartly
    replication writeup (allocatesmartly.com/pragmatic-asset-
    allocation-from-vojtko-and-javorska-of-quantpedia/) and the
    Quantpedia article, which corrected an earlier
    staggered-monthly misreading (see tranche note below).
  - What was implemented:
    - Four tranches of 25% of total portfolio each, rebalanced once
      per year each. Exactly one tranche trades per quarter, at the
      Jan/Apr/Jul/Oct month-ends (the paper's "4x tranche, 12-month
      holding period, quarterly rebalancing", verified against the
      Quantpedia article itself on Nov 3, 2026: tranche 1 signal
      Dec -> invest Jan, held 1 year; tranche 2 signal Mar ->
      invest Apr; tranche 3 signal Jun -> invest Jul; tranche 4
      signal Sep -> invest Oct). An earlier draft of this file
      implemented a staggered-monthly calendar (a tranche trading
      every month); that was WRONG — it traded up to 50% of the
      portfolio in a month and produced 9.57%/0.60/-31.63% — and
      was corrected to the paper's one-tranche-per-quarter design
      before this file was reported. The corrected numbers are in
      Validation below.
    - Signal timing: a tranche trading at the close on the last
      trading day of month M uses signals computed as of the close
      of the previous month (M-1) -- a 1-month lag. The same
      previous-month-end signals drive that month's stop-loss
      checks for the non-trading tranches.
    - Yield-curve gate (from previous month-end): if the 10-year
      Treasury rate exceeded the 3-month rate (curve NOT inverted),
      select risk assets; otherwise select defensive assets. Data:
      repo data/fred_cache.csv columns TB3MS and GS10 (monthly
      FRED series; the authors used FRED TB3MS/GS10 monthly
      averages, and using the cache's monthly values is
      paper-faithful). AllocateSmartly instead used month-end
      values and found a near-identical long-term effect; that
      variant is not implemented here.
    - Risk selection (ETF proxies): global stocks ACWI, Nasdaq-100
      QQQ, emerging markets EEM. Compute the 12-month price change
      (month-end close at signal month / month-end close 12 months
      earlier - 1) and the 12-month moving average (mean of the 12
      month-end closes ending at the signal month). Rank by
      12-month change descending; allocate 12.5% of total portfolio
      (half the tranche) to each of the top two IF that asset
      closed above its 12-month MA as of the signal month. If
      fewer than two risk assets qualify, the remainder of the
      tranche goes to defensive selection (below).
    - Defensive selection (ETF proxies): intermediate Treasuries
      IEF, gold GLD, T-Bills BIL. Same sort/test; allocate half of
      the remaining tranche to each of the top two candidates that
      closed above their 12-month MA, otherwise to cash. Cash is
      HELD AS BIL (T-Bill ETF, earning T-bill returns): the paper's
      hedging portfolio selects 2 of (Gold, US10Y, Cash) by
      performance, so cash is a return-bearing asset in the paper's
      factor database. An earlier draft of this file followed
      AllocateSmartly and placed BIL-destined funds in zero-return
      cash instead; that understated returns by ~0.36pp CAGR on the
      modern window and was corrected Nov 8, 2026 after reading the
      full PDF (see Validation). Stop-loss proceeds are likewise
      parked in BIL (the paper is silent on the destination; the
      root implementation's A2 agrees; the tranche stays fully
      allocated).
    - Stop loss (authors' term, not conventional): at each trading
      month (Jan/Apr/Jul/Oct), for each NON-trading tranche, check
      each asset it holds: using previous-month-end signals, if
      the asset closed below its 12-month MA AND it has been held
      continuously for more than 12 months, move that portion to
      BIL (cash) until this tranche trades again. Holding entry month
      per tranche-asset is tracked; an asset re-selected at its
      tranche's trading month keeps its original entry month
      (continuous holding), and an asset dropped (by selection or
      by stop-loss) clears its entry. A holding can exceed 12
      months only by being re-selected at its tranche's annual
      trade, which is exactly when the stop-loss can then act on
      it at later quarterly checks. BIL itself is never
      stop-lossed (cash is the parking asset).
    - Monthly rebalance to target percentages is automatic in this
      construction (portfolio weights = sum of tranche targets
      each month). The only uninvested weight is the remainder of
      a tranche whose defensive selection has fewer than two
      qualifying candidates (a non-qualifying slot is not
      reallocated); selected cash is held as BIL, not zero cash.
    - No weights before full 12-month history exists for the traded
      assets (no zero-filling). ACWI starts 2008-03-28 in the
      panel, so the first signal month is 2009-03 and the first
      trading month is 2009-04 (see Validation below).
    - Costs: 0 bps in the smoke run (AllocateSmartly's replication
      is net of unspecified transaction costs); documented, not
      assumed away silently.
    - Execution: weights decided at month-end close apply from the
      next trading day (single B_d.shift(1)); no double-shifting
      (Convention A, as in strategy_carter12.py).
    - All-NaN panel rows (US market holidays when the market was
      fully closed, plus stub weekend/future rows) are dropped
      before return math, as in strategy_carter12.py.
  - Validation (verdict PARTIAL): authors' backtest Dec 1927-Aug
    2023: 10.73%/yr, Sharpe 0.93, MaxDD -23.98% (per the Quantpedia
    article) -- UNREACHABLE with ETF proxies (ACWI from 2008), so
    our numbers are a modern-window labeled reconstruction, NOT a
    replication of the paper window; the windows do not overlap.
    AllocateSmartly's 1970+ replication numbers are chart-only and
    not citable. Ours, promotion window (first trading month-end
    2009-04-30, equity curve 2009-04-30 -> 2026-10-30, 0 bps costs,
    single B_d.shift(1), holiday rows dropped): CAGR 10.30% /
    Sharpe 0.76 / MaxDD -22.68%; SPY same window: CAGR 14.94% /
    Sharpe 0.91 / MaxDD -33.72%. Same run extended to the latest
    data (equity curve -> 2026-11-06): CAGR 10.14% / Sharpe 0.75 /
    MaxDD -22.68%; SPY same window: CAGR 14.74% / Sharpe 0.89 /
    MaxDD -33.72%. Diagnostics (to 2026-11-06): 71 tranche trades
    (one per quarter, as designed), 20 stop-loss events, 211 gate
    signal months (181 risk / 30 defensive); average invested weight
    not printed in this run.
    Nov 8, 2026 correction (full-PDF audit, SSRN 4715415 now read
    in full): cash is HELD as BIL (was zero-return cash per
    AllocateSmartly). The pre-fix build was re-run and reproduced
    before the change (9.85%/0.73/-22.86% to 2026-10-30 vs 9.86%
    in the old docstring -- 0.01pp, rounding/data vintage); the
    fix lifts the same window to 10.30%/0.76/-22.68% (+0.45pp
    CAGR, MaxDD 0.18pp shallower). The strategy trails SPY on CAGR
    over this equity-bull-dominated window while cutting drawdown
    by ~11.0pp -- directionally consistent with the paper's claim
    (10.73%/0.93/-23.98% per the Quantpedia article over
    1927-2023), though the windows do not overlap and no
    replication is claimed.
    CHANGE NOTE (2026-11-20, cash-leg fix): the tranche modes'
    cash role is now BIL (was synthetic CASH, flat 1.0, 0%
    return). The Nov 8, 2026 full-PDF audit fixed the main
    PragmaticAA engine to BIL but left the tranche modes on
    zero-return cash; this completes that fix for paa_mom_only /
    paa_mom_trend / paa_full. Signals unchanged; only cash days'
    returns move (cash mean weight: paa_mom_only 0%, paa_mom_trend
    ~17%, paa_full ~24% over 2009-2026, so paa_mom_only is
    unaffected). Full-window runner trial (2009-04-30→2026-11-20,
    Nov-10 panel): paa_mom_only 12.79%/0.6923/-31.10% unchanged;
    paa_mom_trend 9.86%/0.6046/-30.64% -> 10.16%/0.6232/-30.64%
    (+0.30pp CAGR); paa_full 8.38%/0.6771/-19.56% ->
    8.85%/0.7152/-19.56% (+0.47pp CAGR). All other modes in this
    file bit-identical (control group).
    EXTENDED MODES (2026-11-24, defensive-extension program; audit
    ~/workspace/goals/full-strategy-library-run-and-ranked-results/
    hidden_files/defensive_extension_audit_2026-11-24.md §4):
    vojtkopaa_ext (canonical engine) and paa_full_ext (tranche
    engine) are labeled proxy modes that extend the window back to
    Jan 2006: VGTSX proxies ACWI and VFISX proxies BIL, so GLD
    (first valid 2004-11-18) becomes the binder. PANEL_UNIVERSE
    (Nov 24, 2026): every mode in this file sets
    self.PANEL_UNIVERSE to its own universe, so the runner trims
    the panel to the mode's tickers only -- without this the
    runner's per-run ticker discovery (which merges every mode's
    tickers in the file) silently truncated the _ext modes to the
    original 2009/2010 windows in the FILE_FILTER trial. Original
    modes unaffected (their universes already bind on ACWI/BIL). Re-verified on the
    runner path (prepare_panel -> algo.run, ffilled weekday panel;
    never run_daily_direct on raw taa_prices.csv): vojtkopaa_ext
    2006-01-31->2026-11-23: 7.84%/0.58/-34.56%; paa_full_ext
    2006-01-31->2026-11-23: 8.49%/0.72/-19.93%. The original modes
    are unchanged. FIDELITY WARNING: VGTSX is ex-US only
    (developed + EM, no US) while ACWI is ~60% US, so the "global"
    leg becomes a pure ex-US leg and US exposure collapses to QQQ
    alone; overlap monthly-return corr 0.961 but annualised mean
    return 4.62% vs 8.09% (-3.47pp/yr). Overlap-window proxy cost:
    vojtkopaa -0.67pp CAGR, +1.30pp MaxDD; paa_full -0.79pp CAGR,
    +0.37pp MaxDD. vojtkopaa_ext's deeper MaxDD (-34.56% vs
    -22.68%) is mostly the GFC entering the window (May-Oct 2008
    episode), not proxy damage. VFISX-for-BIL is minor (+0.26pp/yr
    mean return). MORE FAITHFUL ALTERNATIVE (documented, NOT
    implemented -- needs a decision): a synthetic ~60% VFINX +
    ~40% VGTSX blend for ACWI (same GLD-bound start dates, much
    lower fidelity cost) -- a constructed index, not a single-ticker
    swap. Both extended modes return to the strict GFC-window set
    (start <= 2007-12-31).
    FURTHER EXTENSION TO THE HONEST LIMIT (2026-11-24 amendment:
    "extend algorithms to pre GFC too" -- do not stop at Dec 2007):
    GC=F gold futures proxy GLD, so EEM (first valid 2003-04-14)
    binds instead of GLD. GC=F is legitimate pre-2004 gold: the
    repo already splices GLD <- GC=F for pre-2004 gold
    (strategy_smartstack.py, labeled) and holds GC=F as the gold
    leg in strategy_paa2.py; overlap vs GLD (monthly returns,
    Nov 2004 -> Nov 2026, 264 months) corr 0.9922, mean +0.41pp/yr,
    vol 17.30% vs 17.38%, max monthly diff 2.97%. The _ext_gcf
    modes hold futures for the whole window (not a splice -- the
    GLD tier above keeps the real bullion ETF). Re-verified on the
    runner path: vojtkopaa_ext_gcf 2004-07-30->2026-11-23:
    9.46%/0.69/-34.43%; paa_full_ext_gcf 2004-08-02->2026-11-23:
    10.21%/0.83/-21.50%; pragmatic_aa_original_ext_gcf
    2005-04-01->2026-11-23: 9.37%/0.68/-26.06%;
    pragmatic_aa_amended_ext_gcf: 9.78%/0.76/-26.38%;
    pragmatic_yc12m_ext_gcf: 9.31%/0.71/-26.38%. These are the
    earliest honest starts: the next binder would be EEM itself.
    CHECKED AND REJECTED: SGGDX (in-panel since 1993-08-31) is a
    gold-MINERS fund, not bullion -- corr 0.8554 vs GLD, vol 29.51%
    vs 17.38%, max monthly diff 22.57% -- not a legitimate gold
    proxy; SCGDX is not in the panel at all. No gold series is
    synthesized. NEXT BINDER (his call, NOT implemented): EEM
    could be proxied by VEIEX (Vanguard EM index, from 1994) --
    the same MSCI-vs-FTSE index question the defensive-extension
    audit already flagged as needing his call for GEM -- which
    would move the binder to IEF (Jul 2002).
    BUG FIX (2026-11-24): tranche-date matching in the PragmaticAA
    legacy engine (pragmatic_aa_original / pragmatic_aa_amended /
    pragmatic_yc12m). Annual signal dates were built as calendar
    anniversaries (first_signal + DateOffset(months=12k)) and
    matched EXACTLY against trading-day month-ends, so any
    anniversary landing on a weekend/holiday never fired: on the
    baseline anchor the old match hit only 52/71 annual signals
    (13/13/14/12 per tranche of 18/18/18/17), and on the extended
    Dec-2005 anchor only 37/84 (tranche 0: 4/21, tranche 1: 3/21),
    leaving tranches holding 2005-07 picks for years. The match is
    now by month/period (71/71 baseline, 84/84 extended). This is
    a defect fix, NOT tuning: the paper requires one annual re-set
    per tranche. It moves the published figures (MaxDD unchanged):
    baseline window to 2026-11-20 (attempt-37 window): original
    7.38%/0.58/-23.24% -> 8.97%/0.65/-23.24% (+1.59pp), amended
    7.93%/0.68/-19.80% -> 9.52%/0.75/-19.80% (+1.59pp), yc12m
    7.89%/0.65/-19.80% -> 9.47%/0.72/-19.80% (+1.58pp); full window
    to 2026-11-23: original 7.76% -> 9.36%/0.68/-23.24%, amended
    8.14% -> 9.73%/0.76/-19.80%, yc12m 8.10% ->
    9.69%/0.73/-19.80%. The audit's defect-embedded extended
    figures (original 6.97%/0.82/-15.80%, amended 7.46%/0.93/
    -13.84%, yc12m 6.09%/0.84/-13.84% over 2008-10-01->2026-11-23)
    are SUPERSEDED -- their flattering MaxDDs came from stale
    defensive tranches (original's mean VFISX weight 47.7%).
    PRAGMATIC AA EXTENDED MODES (2026-11-24): with the fix, the
    Dec-2005 anchor fires all tranches, so the three legacy modes
    gain labeled _ext modes (VGTSX for ACWI, VFISX for BIL/cash;
    same proxy fidelity warning as above). Re-verified on the
    runner path: pragmatic_aa_original_ext 2006-10-02->2026-11-23:
    8.27%/0.62/-26.30%; pragmatic_aa_amended_ext:
    8.70%/0.70/-26.57%; pragmatic_yc12m_ext: 8.21%/0.65/-26.57%.
    Effective equity start Oct 2006 (first trading day Oct 2) --
    inside the strict GFC-window set, not Oct 2008 as the
    defect-embedded audit expected. The original modes are
    unchanged apart from the bug fix above.

ALGORITHM INTUITION:
  A semi-active investor should not have to trade the whole portfolio
  every month, and should not have to decide every month whether risk
  is on or off. Splitting capital into four quarterly-staggered
  tranches spreads each decision across time (any single quarter's
  signal moves exactly one quarter of the portfolio),
  while the 1-month signal lag removes the temptation -- and the
  look-ahead -- of trading on the freshest print. The yield curve is
  the regime switch: a non-inverted curve says risk assets are the
  default, an inverted curve says hide in Treasuries, gold, or cash.
  Inside each sleeve, 12-month momentum ranked against a 12-month
  moving-average filter buys only strength that is still above its
  own trend. The stop-loss is the slow-bleed guard: an asset held for
  over a year that slips below trend is ejected between rebalances
  instead of being carried to the next quarterly trade. The bet is
  that curve regime + 12-month trend persist for a quarter, and that
  staggering diversifies signal timing risk.

WHEN IT WORKS:
  Curve regimes that persist for quarters (long non-inverted stretches
  riding ACWI/QQQ momentum; long inverted stretches parked in IEF/GLD
  -- e.g. the 2022-2023 inversion, when the defensive sleeve sidestepped
  much of the equity drawdown). Trending equity markets where the top-2
  momentum picks stay above their 12-month MAs for consecutive quarters
  (the 2010s QQQ-led stretches). Slow regime turns, where the 1-month
  lag and quarterly stagger cost little.
WHEN IT DOESN'T:
  Equity bull markets with a persistently non-inverted curve (most of
  2009-2026): the strategy holds risk assets but dilutes them with
  defensive remainders and cash (failed qualifiers),
  trailing buy-and-hold SPY on CAGR -- exactly what the validation
  window shows (10.14% vs 14.74%). Fast V-shaped crashes and recoveries:
  the 1-month lag plus quarterly stagger is mid-crash before the
  defensive gate fires and slow to re-risk (Mar 2020). Whipsaw
  momentum: a top-2 pick that reverses just after its tranche's trade
  is held up to a quarter (or longer if continuously re-selected)
  before the stop-loss can act, and the stop-loss itself only fires
  after 12 months of continuous holding. Rising-rate bears where IEF
  falls alongside equities (2022): the defensive sleeve's Treasury
  leg offers no shelter, leaving gold and cash to carry the tranche.

PAPER-UNIQUE ITEMS:
  - Four 25% tranches, each rebalanced once per year, exactly one
    tranche trading per quarter (Jan/Apr/Jul/Oct) with a 1-month
    signal lag -- not a single monthly portfolio. (An earlier
    staggered-monthly draft was wrong; see SOURCE.)
  - Yield-curve gate on FRED TB3MS vs GS10 monthly averages: risk
    sleeve if GS10 > TB3MS, defensive sleeve otherwise. No other
    macro input.
  - Two-asset sleeves: exactly the top two by 12-month change, each
    gated by its own 12-month MA; half-tranche each; shortfalls flow
    to the defensive sleeve, then to cash.
  - Cash held as BIL: the T-Bill sleeve's share is a real holding
    earning T-bill returns (the paper's cash is a performance-ranked
    asset); stop-loss proceeds likewise park in BIL.
  - Stop-loss on NON-trading tranches only, at trading months only,
    conditioned on BOTH below-MA and >12 months continuous holding
    -- a slow, deliberate eject, not a conventional price stop.
  - No leverage, no shorting, no weights before 12 months of history.
  - Legacy modes in this same file (not the canonical engine):
    pragmatic_aa_original (quarterly stop-loss), pragmatic_aa_amended
    (monthly stop-loss), pragmatic_yc12m (12-month yield-curve
    validity), paa_mom_only, paa_mom_trend, paa_full. See the class
    docstrings above the engines. Cash for the PragmaticAA modes is
    the registry role tickers["cash"] (BIL). The tranche modes read
    roles from their own tickers dict; the cash role is BIL since the
    Nov 2026 cash-leg fix (was synthetic CASH, 0% return — the Nov 8
    full-PDF audit fixed the main engine but left the tranche modes
    on zero-return cash).


DRAWDOWN ANATOMY (all [observed], first trading month-end
2009-04-30, equity curve 2009-04-30 -> 2026-11-06, 0 bps costs,
single shift in returns, holiday rows dropped; episodes are
peak-to-trough as printed by __main__):
  - Nov 2021 - Oct 2022: -22.68% (peak 2021-11-19, trough
    2022-10-14; the worst episode, and the strategy's overall
    MaxDD). Cause: 2022 inflation/rate-shock bear. Mechanism:
    risk tranches that traded before the curve inverted carried
    equity losses, and the defensive sleeve's IEF leg fell with
    rising rates, leaving gold and cash to cushion. Lesson: the
    gate protects against equity bears, not against joint
    stock/bond selloffs — and the paper's own MaxDD (-23.98%
    over 1927-2023) sits in the same range.
  - Jul 2011 - Oct 2011: -19.70% (peak 2011-07-26, trough
    2011-10-03). Cause: 2011 debt-ceiling / euro-crisis selloff.
    Mechanism: risk picks selected on 12-month strength reversed
    together, and quarterly staggering delayed rotation; the
    curve gate (not inverted through most of 2011) kept tranches
    in the risk sleeve. Lesson: the gate is a curve signal, not a
    volatility or breadth signal, and offers no shelter in
    non-curve-driven equity selloffs.
  - Jan 2018 - Dec 2018: -16.83% (peak 2018-01-26, trough
    2018-12-24). Cause: 2018 correction culminating in the Q4
    selloff. Mechanism: the 1-month lag and annual tranche cycle
    kept risk exposure through the drawdown; the stop-loss
    (requiring >12 months continuous holding plus below-MA)
    could not eject fast enough. Lesson: the stagger smooths
    decisions but leaves within-year crash exposure essentially
    unhedged.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv, "vojtkopaa" row
    (strategy_vojtkopaa.py; CANONICAL Pragmatic AA; PARTIAL --
    ours 10.30%/0.76/-22.68% to 2026-10-30 vs paper
    10.73%/0.93/-23.98% over Dec 1927-Aug 2023, windows do not
    overlap); EXTENDED rows "vojtkopaa_ext" (7.84%/0.58/-34.56%,
    2006-01-31->2026-11-23), "paa_full_ext" (8.49%/0.72/-19.93%,
    2006-01-31->2026-11-23), "pragmatic_aa_original_ext"
    (8.27%/0.62/-26.30%), "pragmatic_aa_amended_ext"
    (8.70%/0.70/-26.57%), "pragmatic_yc12m_ext" (8.21%/0.65/
    -26.57%, all three 2006-10-02->2026-11-23); the "_ext_gcf"
    rows push to the honest limit with GC=F gold futures for GLD:
    "vojtkopaa_ext_gcf" (9.46%/0.69/-34.43%, 2004-07-30->
    2026-11-23), "paa_full_ext_gcf" (10.21%/0.83/-21.50%,
    2004-08-02->2026-11-23), "pragmatic_aa_original_ext_gcf"
    (9.37%/0.68/-26.06%), "pragmatic_aa_amended_ext_gcf"
    (9.78%/0.76/-26.38%), "pragmatic_yc12m_ext_gcf" (9.31%/0.71/
    -26.38%, all three 2005-04-01->2026-11-23); the three legacy
    "Pragmatic AA — Original/Amended/YC 12m validity" rows carry
    the Nov 24, 2026 tranche-date BUG FIX figures (9.36% / 9.73% /
    9.69% to 2026-11-23)
  - Spec: docs/specs/strategy_vojtkopaa.md (builder-grade Algorithm
    Strat spec, per AGENT_PROCEDURES §4.4)
  - Full library run: data/final_summary_report.csv (after the next
    full-library run picks this file up; runner result TBD at
    promotion)
  - Strategy-specific: this file's __main__ output (validation
    numbers in SOURCE above; no validation CSV is written)
  - Plots: none in this build (print-only __main__)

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
from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.metrics import perf_stats  # noqa: E402
from trading_calendar import month_end  # noqa: E402

# Ensure required data is available (both caches are registered in
# data/ensure_cache.py; no-op when present and valid).
ensure_cache("taa_prices.csv")
ensure_cache("fred_cache.csv")
# Legacy tranche modes (paa_*) read the month-end curve spread from this
# cache. Canonical and PragmaticAA modes use fred_cache.csv (TB3MS/GS10).
ensure_cache("treasury_inputs.csv")

DATA_SOURCES = {
    # Union of the canonical mode and the two legacy engines. The runner
    # keeps each run's own discovered names that are declared here (§8.10).
    "yahoo": ["ACWI", "BIL", "EEM", "GC=F", "GLD", "IEF", "QQQ", "SPY", "VFISX", "VGTSX"],
    "fmp": [],
    "fred": ["GS10", "TB3MS"],
    "parquet": [],
    "csv": ["fred_cache.csv", "taa_prices.csv", "treasury_inputs.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = HERE  # repo root: this file lives at the root (the sandbox copy used 3x dirname)
DATA = os.path.join(ROOT, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")
FRED_CACHE = os.path.join(DATA, "fred_cache.csv")

COST_BPS = 0.0  # 0 bps (AllocateSmartly replication net of unspecified costs)

# Per-algorithm ticker roles (roles are per-algorithm, not global).
_TICKERS = {
    "risk_global": "ACWI",  # global stocks, risk sleeve
    "risk_nasdaq": "QQQ",  # Nasdaq-100, risk sleeve
    "risk_em": "EEM",  # emerging markets, risk sleeve
    "def_treasury": "IEF",  # intermediate Treasuries, defensive sleeve
    "def_gold": "GLD",  # gold, defensive sleeve
    "def_bills": "BIL",  # T-Bills, defensive sleeve -- HELD as cash (paper's cash is a return-bearing asset)
}
RISK_ROLES = ["risk_global", "risk_nasdaq", "risk_em"]
DEF_ROLES = ["def_treasury", "def_gold", "def_bills"]
TRANCHE_W = 0.25  # each of the four tranches

# Portfolio trading months: Jan/Apr/Jul/Oct month-ends. Exactly ONE
# tranche trades at each trading month, cycling 0,1,2,3,0,...; each
# tranche therefore trades once per year and holds ~12 months (the
# paper's "4x tranche, 12-month holding period, quarterly
# rebalancing": Quantpedia — tranche 1 signal Dec -> invest Jan,
# tranche 2 signal Mar -> invest Apr, tranche 3 signal Jun/Jul ->
# invest Jul, tranche 4 signal Sep -> invest Oct; each held 1 year).
# Stop-loss checks for non-trading tranches run at trading months
# only (AllocateSmartly: "at the close of trading months 1, 4, 7
# and 10, for all tranches other than the current one").
TRADE_MONTHS = {1, 4, 7, 10}

# Extended-mode ticker sets (Nov 24, 2026, defensive-extension program).
# _ext: VGTSX proxies ACWI, VFISX proxies BIL; GLD still binds (Jan 2006).
# _ext_gcf: as _ext, plus GC=F gold futures proxy GLD, so EEM (Apr 2003)
# binds instead (Jul 2004 / Apr 2005 starts). See the module docstring.
_TICKERS_EXT = {
    **_TICKERS,
    # Extended mode (Nov 24, 2026): VGTSX proxies ACWI and VFISX
    # proxies BIL so the window reaches back to Jan 2006 (GLD
    # binds). See the module docstring's EXTENDED MODES section
    # for the fidelity warning; the original mode is unchanged.
    "risk_global": "VGTSX",
    "def_bills": "VFISX",
}
_TICKERS_EXT_GCF = {
    **_TICKERS_EXT,
    # Further extension (Nov 24, 2026 amendment): GC=F gold futures
    # proxy GLD. Repo-precedented pre-2004 gold (smartstack splices
    # GLD <- GC=F; paa2 holds GC=F as its gold leg); overlap vs GLD
    # corr 0.9922, mean +0.41pp/yr, vol 17.30% vs 17.38%. The gold
    # leg is futures, not bullion ETF, for the whole window.
    "def_gold": "GC=F",
}

VOJTKOPAA_MODE_REGISTRY = {
    "vojtkopaa": {
        "tickers": _TICKERS,
        "label": (
            "Vojtko & Javorska Pragmatic Asset Allocation (SSRN 4715415): "
            "4 x 25% quarterly-staggered tranches, 1-month signal lag, "
            "TB3MS/GS10 curve gate, top-2 by 12m change above 12m MA "
            "(risk ACWI/QQQ/EEM, defensive IEF/GLD/BIL held as cash), "
            "stop-loss on non-trading tranches (>12m held + below MA)"
        ),
        "citation": (
            "PARTIAL labeled reconstruction, verified against the full "
            "paper (SSRN 4715415, Nov 8, 2026); authors claim 10.73%/yr, "
            "Sharpe 0.93 over Dec 1927-Aug 2023 -- unreachable with ETF "
            "proxies (ACWI from 2008); ours is a modern-window "
            "reconstruction. CANONICAL Pragmatic AA implementation."
        ),
    },
    "vojtkopaa_ext": {
        "tickers": dict(_TICKERS_EXT),
        "label": (
            "Vojtko & Javorska Pragmatic Asset Allocation, EXTENDED "
            "(labeled proxy mode): same 4-tranche canonical engine as "
            "vojtkopaa, with VGTSX for ACWI and VFISX for BIL; window "
            "starts Jan 2006 (GLD binds)"
        ),
        "citation": (
            "PARTIAL labeled reconstruction, EXTENDED proxy mode "
            "(Nov 24, 2026): VGTSX is ex-US only while ACWI is ~60% US, "
            "so the 'global' leg becomes a pure ex-US leg; see the "
            "module docstring for the measured overlap cost. Original "
            "vojtkopaa mode unchanged."
        ),
    },
    "vojtkopaa_ext_gcf": {
        "tickers": dict(_TICKERS_EXT_GCF),
        "label": (
            "Vojtko & Javorska Pragmatic Asset Allocation, EXTENDED to "
            "the honest limit (labeled proxy mode): same 4-tranche "
            "canonical engine as vojtkopaa, with VGTSX for ACWI, VFISX "
            "for BIL, and GC=F gold futures for GLD; window starts "
            "Jul 2004 (EEM binds)"
        ),
        "citation": (
            "PARTIAL labeled reconstruction, EXTENDED proxy mode "
            "(Nov 24, 2026 amendment): VGTSX is ex-US only while ACWI "
            "is ~60% US; the gold leg is COMEX gold futures (GC=F), "
            "not a bullion ETF, for the whole window (overlap vs GLD "
            "corr 0.9922). See the module docstring. Original vojtkopaa "
            "mode unchanged."
        ),
    },
}

# No bare MODE_REGISTRY alias: that name is a substring of every
# *_MODE_REGISTRY, and run_all_strategies.registry_for_class() matches
# by substring. Each engine below names its own registry.


class VojtkoPAA(Algo):
    """Vojtko & Javorska Pragmatic Asset Allocation, labeled reconstruction."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode="vojtkopaa", **kwargs):
        key = mode.lower()
        if key not in VOJTKOPAA_MODE_REGISTRY:
            raise ValueError(f"Unknown VojtkoPAA mode: {mode}")
        cfg = VOJTKOPAA_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return VojtkoPAA(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="vojtkopaa", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.risk_tickers = [self.tickers[r] for r in RISK_ROLES]
        self.def_tickers = [self.tickers[r] for r in DEF_ROLES]
        self.universe = self.risk_tickers + self.def_tickers
        # Runner panel contract (Nov 24, 2026): scope the runner's panel
        # to THIS mode's own universe. Without this, the runner hands
        # each mode a panel trimmed to the common valid period of the
        # whole module's tickers (its per-run ticker discovery merges
        # every mode's tickers), so the _ext modes -- whose universe
        # excludes ACWI/BIL -- were silently truncated to the original
        # 2009 window (verified in the FILE_FILTER trial: ext starts
        # came back 2009-04-30 / 2010-01-01). Same PANEL_UNIVERSE
        # opt-in as gem4/defrot; zero fidelity cost (the original
        # modes' universes already bind on ACWI/BIL, so their panels
        # are unchanged).
        self.PANEL_UNIVERSE = set(self.universe)

    def required_tickers(self):
        return list(self.universe)

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)
        px = px.sort_index().astype(float)
        px = px[px.index.dayofweek < 5]  # trading days only
        missing = [t for t in self.universe if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing columns: {missing}")
        px = px[self.universe]
        px = px.dropna(how="all")
        if px[self.universe].isna().all().any():
            empty = [t for t in self.universe if px[t].isna().all()]
            raise ValueError(f"taa_prices.csv has no data for: {empty}")
        return px

    def _load_fred(self):
        """Return {Period('M'): (TB3MS, GS10)} from fred_cache.csv."""
        fred = pd.read_csv(FRED_CACHE, index_col=0, parse_dates=True)
        fred = fred.sort_index()
        out = {}
        for dt, row in fred.iterrows():
            tb3, gs10 = row.get("TB3MS"), row.get("GS10")
            if pd.notna(tb3) and pd.notna(gs10):
                out[pd.Period(dt, freq="M")] = (float(tb3), float(gs10))
        return out

    def _select_tranche(self, mom_row, ma_row, close_row, risk_gate):
        """Selection for one tranche from signal-month rows.

        Returns {ticker: weight (share of TOTAL portfolio)}; the
        remainder of the 25% tranche is uninvested cash (zero
        weight). BIL is held as cash when selected and qualifying
        (the paper's cash is a return-bearing asset).
        """
        holdings = {}
        remaining = TRANCHE_W
        if risk_gate:
            # Risk first: top-2 by 12m change, each gated by its MA.
            ranked = mom_row[self.risk_tickers].dropna().sort_values(ascending=False)
            for ticker in ranked.index[:2]:
                if pd.notna(close_row[ticker]) and pd.notna(ma_row[ticker]) and close_row[ticker] > ma_row[ticker]:
                    holdings[ticker] = TRANCHE_W / 2.0
                    remaining -= TRANCHE_W / 2.0
        # Defensive selection on whatever remains (full tranche if the
        # gate is defensive, remainder if the gate is risk).
        if remaining > 1e-12:
            ranked = mom_row[self.def_tickers].dropna().sort_values(ascending=False)
            for ticker in ranked.index[:2]:
                if pd.notna(close_row[ticker]) and pd.notna(ma_row[ticker]) and close_row[ticker] > ma_row[ticker]:
                    # BIL is held as cash (paper's cash earns T-bill returns).
                    holdings[ticker] = holdings.get(ticker, 0.0) + remaining / 2.0
            # Any unallocated remainder (non-qualifiers) is uninvested cash.
        return holdings

    def _compute_monthly_weights(self, px):
        # Last tradable day of each month = month-end dates.
        valid = px[px.notna().any(axis=1)]
        months = valid.groupby(valid.index.to_period("M")).tail(1).index
        mc = px.loc[months]
        mom = mc / mc.shift(12) - 1.0  # 12m change on month-end closes
        ma = mc.rolling(12).mean()  # 12m MA of month-end closes
        fred = self._load_fred()

        cols = list(self.universe)
        B = pd.DataFrame(0.0, index=months, columns=cols)
        # State per tranche: holdings {ticker: weight}, entry {ticker: Period}.
        holdings = [dict() for _ in range(4)]
        entries = [dict() for _ in range(4)]
        n_stop_events = 0
        n_trades = 0
        gate_hist = []
        rotation = 0  # next tranche to trade at a trading month

        for i, d in enumerate(months):
            if i == 0:
                continue  # no previous month-end signals yet
            s = months[i - 1]  # signal date = previous month-end
            s_period = pd.Period(s, freq="M")
            mom_row, ma_row, close_row = mom.loc[s], ma.loc[s], mc.loc[s]
            if mom_row[self.universe].isna().any() or ma_row[self.universe].isna().any():
                # Insufficient 12m history: state unchanged (no weights yet
                # on first pass; holdings persist once established).
                pass
            else:
                gate = fred.get(s_period)
                if gate is None:
                    # No FRED values for the signal month: hold state.
                    pass
                else:
                    risk_gate = gate[1] > gate[0]  # GS10 > TB3MS: not inverted
                    gate_hist.append((s, risk_gate))
                    is_trade_month = d.month in TRADE_MONTHS
                    trading = [rotation] if is_trade_month else []
                    if is_trade_month:
                        rotation = (rotation + 1) % 4
                    cur_period = pd.Period(d, freq="M")
                    for t in range(4):
                        if t in trading:
                            new_hold = self._select_tranche(mom_row, ma_row, close_row, risk_gate)
                            # Continuous holdings keep their entry month.
                            new_entries = {tk: entries[t].get(tk, cur_period) for tk in new_hold}
                            holdings[t] = new_hold
                            entries[t] = new_entries
                            n_trades += 1
                        elif is_trade_month:
                            # Stop-loss (trading months only): below MA +
                            # held > 12 months -> park in BIL (cash).
                            bills = self.tickers["def_bills"]
                            for tk in list(holdings[t]):
                                if tk == bills:
                                    continue  # cash is never stop-lossed
                                entry = entries[t].get(tk)
                                below = pd.notna(close_row[tk]) and pd.notna(ma_row[tk]) and close_row[tk] < ma_row[tk]
                                aged = entry is not None and (cur_period - entry).n > 12
                                if below and aged:
                                    w = holdings[t].pop(tk)
                                    entries[t].pop(tk, None)
                                    holdings[t][bills] = holdings[t].get(bills, 0.0) + w
                                    entries[t].setdefault(bills, cur_period)
                                    n_stop_events += 1
            row = pd.Series(0.0, index=cols)
            for t in range(4):
                for tk, w in holdings[t].items():
                    row[tk] += w
            B.loc[d] = row

        self._diag = {
            "stop_events": n_stop_events,
            "tranche_trades": n_trades,
            "gate_months": len(gate_hist),
            "risk_gate_months": sum(1 for _, g in gate_hist if g),
        }
        self._last_tranche_holdings = [dict(h) for h in holdings]
        self._last_tranche_entries = [dict(e) for e in entries]

        # Trim pre-history: no weights before the first valid row.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:]
        sums = B.sum(axis=1)
        bad = (sums > 1e-12) & (sums > 1.0 + 1e-10)
        if bad.any():
            raise RuntimeError(f"VojtkoPAA weights exceed 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        cols = list(self.universe)
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Convention A: B_d[t] holds the weights DECIDED at close t
        # (unshifted). The single execution lag is applied once, in the
        # returns: positions decided at month-end close earn returns from
        # the next trading day. NOT double-shifted.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        B_s = B_d.shift(1).fillna(0.0)
        turnover = B_s.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_s * (X_d - 1.0)).sum(axis=1) - turnover * COST_BPS
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


__all__ = [
    "VojtkoPAA",
    "VOJTKOPAA_MODE_REGISTRY",
    "PragmaticAA",
    "PRAGMATICAA_MODE_REGISTRY",
    "PragmaticAssetAllocation",
    "TRANCHEPAA_MODE_REGISTRY",
]


# =============================================================================
# LEGACY ENGINES (same paper, different behaviour — kept as modes)
# =============================================================================
# Moved here from strategy_pragmaticaa.py and strategy_pragmatic_aa.py so
# the library has one Pragmatic Asset Allocation file (AGENT_PROCEDURES
# §4.1). The numerical engines are the previous implementations. Mode keys,
# class names, and ticker roles are unchanged, so existing registry and
# dashboard labels still resolve:
#   PragmaticAA [pragmatic_aa_original|pragmatic_aa_amended|pragmatic_yc12m]
#   PragmaticAssetAllocation [paa_mom_only|paa_mom_trend|paa_full]


# ============================================================
# PRAGMATIC AA MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for
# PragmaticAA. Equity/hedge sleeves are role-less universe lists (kept as
# module constants, never merged into the tickers dict); only cash is a
# named role. Algo logic reads it from self.config["tickers"], never from
# literals.
_PRAGMATICAA_TICKERS = {
    "cash": "BIL",  # fallback cash destination (stop-loss sales, A4)
}

PRAGMATICAA_MODE_REGISTRY = {
    "pragmatic_aa_original": {
        "tickers": _PRAGMATICAA_TICKERS,
        "label": "Pragmatic AA - Original (Vojtko & Javorska)",
        "stop_loss": "quarterly",
        "citation": (
            "Vojtko & Javorska 2024 (SSRN 4715415): 6-step model, 4 "
            "tranches, annual re-set; stop-loss checked quarterly, "
            "sold at next month-end"
        ),
    },
    "pragmatic_aa_amended": {
        "tickers": _PRAGMATICAA_TICKERS,
        "label": "Pragmatic AA - Amended (Vojtko & Javorska)",
        "stop_loss": "monthly",
        "citation": (
            "Authors' suggested amendment: stop-loss checked monthly and sold right away (no extra month of delay)"
        ),
    },
    "pragmatic_yc12m": {
        "tickers": _PRAGMATICAA_TICKERS,
        "label": "Pragmatic AA - YC 12-month validity (Quantpedia 2024 amendment)",
        "stop_loss": "monthly",
        "yc12m": True,
        "citation": (
            "Quantpedia 2024 amendment to Vojtko & Javorska: the "
            "yield-curve inversion signal is valid for only 12 months; "
            "after 12 months, if the curve is still inverted but the MA "
            "trend signal is positive, ignore the YC veto and re-enter "
            "equities. Labeled reconstruction."
        ),
    },
    # Extended modes (Nov 24, 2026; see the module docstring's EXTENDED
    # MODES section and the tranche-date BUG FIX note): same legacy
    # engines, with VGTSX for ACWI and VFISX for BIL/cash. The original
    # modes are unchanged. Only addable once the tranche-date match was
    # fixed to month/period (below) -- on the old exact-date match the
    # Dec-2005 anchor fired only 4/21 and 2/21 annual signals.
    "pragmatic_aa_original_ext": {
        "tickers": {"cash": "VFISX"},
        "label": "Pragmatic AA - Original, EXTENDED (labeled proxy mode)",
        "stop_loss": "quarterly",
        "equity_tickers": ["QQQ", "VGTSX", "EEM"],
        "hedge_tickers": ["GLD", "IEF", "VFISX"],
        "citation": (
            "Vojtko & Javorska 2024 (SSRN 4715415), EXTENDED proxy mode "
            "(Nov 24, 2026): VGTSX for ACWI, VFISX for BIL/cash; "
            "quarterly stop-loss. See the module docstring for the "
            "fidelity warning; original mode unchanged."
        ),
    },
    "pragmatic_aa_amended_ext": {
        "tickers": {"cash": "VFISX"},
        "label": "Pragmatic AA - Amended, EXTENDED (labeled proxy mode)",
        "stop_loss": "monthly",
        "equity_tickers": ["QQQ", "VGTSX", "EEM"],
        "hedge_tickers": ["GLD", "IEF", "VFISX"],
        "citation": (
            "Authors' suggested amendment (monthly stop-loss), EXTENDED "
            "proxy mode (Nov 24, 2026): VGTSX for ACWI, VFISX for "
            "BIL/cash. See the module docstring for the fidelity "
            "warning; original mode unchanged."
        ),
    },
    "pragmatic_yc12m_ext": {
        "tickers": {"cash": "VFISX"},
        "label": "Pragmatic AA - YC 12-month validity, EXTENDED (labeled proxy mode)",
        "stop_loss": "monthly",
        "yc12m": True,
        "equity_tickers": ["QQQ", "VGTSX", "EEM"],
        "hedge_tickers": ["GLD", "IEF", "VFISX"],
        "citation": (
            "Quantpedia 2024 amendment (12-month YC validity), EXTENDED "
            "proxy mode (Nov 24, 2026): VGTSX for ACWI, VFISX for "
            "BIL/cash. See the module docstring for the fidelity "
            "warning; original mode unchanged."
        ),
    },
    # Further extension (Nov 24, 2026 amendment): as the _ext modes,
    # plus GC=F gold futures for GLD, so EEM (Apr 2003) binds and the
    # track record reaches Apr 2005. GC=F is the repo-precedented
    # pre-2004 gold series (smartstack splice; paa2 gold leg); overlap
    # vs GLD corr 0.9922. The gold leg is futures, not bullion ETF,
    # for the whole window. SGGDX (miners fund, 1993) was checked and
    # REJECTED as a gold proxy (corr 0.8554 vs GLD, vol 29.51% vs
    # 17.38% — a different asset).
    "pragmatic_aa_original_ext_gcf": {
        "tickers": {"cash": "VFISX"},
        "label": "Pragmatic AA - Original, EXTENDED to the honest limit (labeled proxy mode)",
        "stop_loss": "quarterly",
        "equity_tickers": ["QQQ", "VGTSX", "EEM"],
        "hedge_tickers": ["GC=F", "IEF", "VFISX"],
        "citation": (
            "Vojtko & Javorska 2024 (SSRN 4715415), EXTENDED proxy mode "
            "(Nov 24, 2026 amendment): VGTSX for ACWI, VFISX for "
            "BIL/cash, GC=F gold futures for GLD; quarterly stop-loss. "
            "See the module docstring; original mode unchanged."
        ),
    },
    "pragmatic_aa_amended_ext_gcf": {
        "tickers": {"cash": "VFISX"},
        "label": "Pragmatic AA - Amended, EXTENDED to the honest limit (labeled proxy mode)",
        "stop_loss": "monthly",
        "equity_tickers": ["QQQ", "VGTSX", "EEM"],
        "hedge_tickers": ["GC=F", "IEF", "VFISX"],
        "citation": (
            "Authors' suggested amendment (monthly stop-loss), EXTENDED "
            "proxy mode (Nov 24, 2026 amendment): VGTSX for ACWI, "
            "VFISX for BIL/cash, GC=F gold futures for GLD. See the "
            "module docstring; original mode unchanged."
        ),
    },
    "pragmatic_yc12m_ext_gcf": {
        "tickers": {"cash": "VFISX"},
        "label": "Pragmatic AA - YC 12-month validity, EXTENDED to the honest limit (labeled proxy mode)",
        "stop_loss": "monthly",
        "yc12m": True,
        "equity_tickers": ["QQQ", "VGTSX", "EEM"],
        "hedge_tickers": ["GC=F", "IEF", "VFISX"],
        "citation": (
            "Quantpedia 2024 amendment (12-month YC validity), EXTENDED "
            "proxy mode (Nov 24, 2026 amendment): VGTSX for ACWI, "
            "VFISX for BIL/cash, GC=F gold futures for GLD. See the "
            "module docstring; original mode unchanged."
        ),
    },
}

EQUITY_PRAGMATICAA_TICKERS = ["QQQ", "ACWI", "EEM"]  # Nasdaq-100, MSCI ACWI, MSCI EM
HEDGE_PRAGMATICAA_TICKERS = ["GLD", "IEF", "BIL"]  # gold, US 10Y, cash
INVESTABLE = EQUITY_PRAGMATICAA_TICKERS + HEDGE_PRAGMATICAA_TICKERS

_QE_MONTHS = {3, 6, 9, 12}  # quarter-end signal months


# ============================================================
# PRAGMATIC AA
# ============================================================
class PragmaticAA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, yc_3m=None, yc_10y=None, **kwargs) -> "PragmaticAA":
        key = mode.lower()
        if key not in PRAGMATICAA_MODE_REGISTRY:
            raise ValueError(f"Unknown PragmaticAA registry mode: {mode}")
        cfg = PRAGMATICAA_MODE_REGISTRY[key].copy()
        # The runner calls from_registry(mode) with no yield-curve args.
        # Default to the local FRED cache (TB3MS / GS10); if that is also
        # unavailable the veto degrades to off (see _monthly_signals).
        if yc_3m is None or yc_10y is None:
            try:
                from data_loader import load_fred_with_fallback

                _cache = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "fred_cache.csv")
                if yc_3m is None:
                    yc_3m = load_fred_with_fallback("TB3MS", csv_path=_cache)
                if yc_10y is None:
                    yc_10y = load_fred_with_fallback("GS10", csv_path=_cache)
            except Exception as e:
                print(f"  [pragmaticaa] FRED yield-curve load failed ({e}); yield-curve veto degrades to off")
        return PragmaticAA(
            mode=key,
            stop_loss=cfg["stop_loss"],
            yc12m=cfg.get("yc12m", False),
            equity_tickers=cfg.get("equity_tickers"),
            hedge_tickers=cfg.get("hedge_tickers"),
            yc_3m=kwargs.pop("yc_3m", yc_3m),
            yc_10y=kwargs.pop("yc_10y", yc_10y),
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        mode="pragmatic_aa_original",
        stop_loss="quarterly",
        yc12m=False,
        yc_3m=None,
        yc_10y=None,
        config=None,
        equity_tickers=None,
        hedge_tickers=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.stop_loss = stop_loss  # "quarterly" (original) or "monthly" (amended)
        self.yc12m = bool(yc12m)  # Quantpedia 2024: YC signal valid 12 months
        self.yc_3m = yc_3m
        self.yc_10y = yc_10y
        # Per-mode universe: the originals use the module constants
        # (QQQ/ACWI/EEM + GLD/IEF/BIL); the _ext modes override ACWI with
        # VGTSX and BIL with VFISX via the registry (Nov 24, 2026).
        self.equity_tickers = list(equity_tickers or EQUITY_PRAGMATICAA_TICKERS)
        self.hedge_tickers = list(hedge_tickers or HEDGE_PRAGMATICAA_TICKERS)
        self.investable = self.equity_tickers + self.hedge_tickers
        # Runner panel contract (Nov 24, 2026): scope the runner's panel
        # to THIS mode's own universe -- see VojtkoPAA.__init__ for why.
        # Without this the _ext modes were silently truncated to the
        # original 2010 window in the FILE_FILTER trial (the runner's
        # per-run ticker discovery merges every mode's tickers).
        self.PANEL_UNIVERSE = set(self.investable)
        self._start_date = None

    def required_tickers(self):
        return list(self.investable)

    # --------------------------------------------------------
    # SIGNALS
    # --------------------------------------------------------
    def _monthly_signals(self, prices_daily: pd.DataFrame):
        """Month-end momentum / trend / yield-curve signals (no lookahead)."""
        px = prices_daily[self.investable]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        mom12 = prices_m / prices_m.shift(12) - 1.0
        sma12 = prices_m.rolling(12).mean()
        uptrend = (prices_m > sma12) & sma12.notna()

        if self.yc_3m is None or self.yc_10y is None:
            # No yield-curve data (FRED unavailable): the inversion veto
            # defaults to OFF (no inversion assumed) instead of failing.
            yc_stop = pd.Series(False, index=prices_m.index)
        else:
            t3m = month_end(self.yc_3m.sort_index(), "last").ffill()
            t10 = month_end(self.yc_10y.sort_index(), "last").ffill()
            # Align calendar month-end labels to last trading days
            # (Convention A): a plain reindex() to the trading-day signal
            # index misses the ~28% of months whose calendar month-end is
            # a weekend, silently falling back to the PRIOR month's curve
            # (fixed Oct 2026 -- same bug family as the Oct 12 weekend
            # month-end fix in rpgoldscv/rpmomentum).
            _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
            _td_by_p = pd.Series(_td.values, index=_td.to_period("M"))

            def _to_td(s):
                s = s.copy()
                s.index = pd.DatetimeIndex(
                    [_td_by_p.get(p, d) for d, p in zip(s.index, s.index.to_period("M"), strict=True)]
                )
                return s

            t3m, t10 = _to_td(t3m), _to_td(t10)
            yc_stop = (t3m > t10).reindex(prices_m.index).ffill()
            yc_stop = yc_stop.fillna(False).astype(bool)

        if self.yc12m:
            # Quantpedia 2024 amendment (labeled reconstruction): the YC
            # inversion signal is valid for only 12 months. Track
            # consecutive inverted months; once the inversion is older
            # than 12 months AND the MA trend signal is positive, ignore
            # the veto. "Trend positive" = our definition: >= 2 of the 3
            # equity legs above their 12m SMA.
            consec = 0
            months_since = []
            for v in yc_stop:
                consec = consec + 1 if bool(v) else 0
                months_since.append(consec)
            months_since = pd.Series(months_since, index=yc_stop.index)
            trend_pos = uptrend[self.equity_tickers].sum(axis=1) >= 2
            yc_veto = yc_stop & ~((months_since > 12) & trend_pos)
            self._months_since_inv = months_since
            self._trend_pos = trend_pos
            self._yc_stop_raw = yc_stop  # raw inversion flag (pre-override)
        else:
            yc_veto = yc_stop
            self._yc_stop_raw = yc_stop

        return prices_m, mom12, uptrend, yc_veto

    # --------------------------------------------------------
    # TRANCHE ALLOCATION (one annual re-set from signals at t)
    # --------------------------------------------------------
    @staticmethod
    def _hedge_sleeve(mom12_t: pd.Series, uptrend_t: pd.Series, cash_ticker: str, hedge_tickers=None) -> dict:
        """Top-2 of (gold, 10Y, cash) by 12m momentum, uptrend-filtered."""
        hedge_tickers = list(hedge_tickers or HEDGE_PRAGMATICAA_TICKERS)
        ranked = mom12_t[hedge_tickers].dropna().sort_values(ascending=False)
        picks = [t for t in ranked.index[:2] if uptrend_t.get(t, False)]
        if not picks:
            return {cash_ticker: 1.0}  # A4 fallback
        w = 1.0 / len(picks)
        return {t: w for t in picks}

    def _tranche_allocation(self, mom12_t, uptrend_t, yc_veto_t) -> dict:
        """Full tranche weight dict (sums to 1.0) from signals at month-end t.

        yc_veto_t is the EFFECTIVE yield-curve veto: for the original /
        amended modes it is the raw inversion flag; for pragmatic_yc12m
        it is the inversion flag with the 12-month-expiry override
        applied (see _monthly_signals).
        """
        cash = self.config["tickers"]["cash"]
        hedge = self._hedge_sleeve(mom12_t, uptrend_t, cash, self.hedge_tickers)
        alloc = {}

        if bool(yc_veto_t):
            for t, w in hedge.items():
                alloc[t] = alloc.get(t, 0.0) + w
            return alloc

        ranked = mom12_t[self.equity_tickers].dropna().sort_values(ascending=False)
        picks = list(ranked.index[:2])
        kept = [t for t in picks if uptrend_t.get(t, False)]

        for t in kept:
            alloc[t] = alloc.get(t, 0.0) + 0.5
        n_dropped = len(picks) - len(kept)
        if n_dropped:
            # Unfilled equity weight -> hedging portfolio (steps 3+5).
            for t, w in hedge.items():
                alloc[t] = alloc.get(t, 0.0) + w * (0.5 * n_dropped)

        total = sum(alloc.values())
        if not np.isclose(total, 1.0):
            raise RuntimeError(f"Tranche allocation sums to {total}, not 1.0")
        return alloc

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (tranche state machine)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m, mom12, uptrend, yc_veto = self._monthly_signals(prices_daily)
        me_idx = prices_m.index
        cash = self.config["tickers"]["cash"]

        # First month-end with full 12m history on every ticker.
        valid = mom12.notna().all(axis=1)
        if not valid.any():
            raise ValueError("No month-end with full 12m momentum history.")
        s0 = me_idx[valid][0]

        # Tranche 0: first quarter-end >= s0; tranches staggered +3/+6/+9m.
        qe = [d for d in me_idx if d >= s0 and d.month in _QE_MONTHS]
        if not qe:
            raise ValueError("No quarter-end signal date in sample.")
        first_sig = [qe[0] + pd.DateOffset(months=3 * k) for k in range(4)]

        # Per-tranche annual signal months, matched by PERIOD (month),
        # not by exact calendar date.
        #
        # BUG FIX (2026-11-24, defensive-extension audit defect 2): the
        # old code built annual signal dates as calendar anniversaries
        # (first_signal + DateOffset(months=12k)) and matched them
        # EXACTLY against trading-day month-ends. A calendar month-end
        # that falls on a weekend shifts the trading month-end by 1-3
        # days, so the anniversary never matched and the tranche skipped
        # that year's re-set: on the extended Dec-2005 anchor (Dec 30,
        # 2005 -- Dec 31 was a Saturday) tranche 0 fired only 4/21
        # annual signals and tranche 1 only 2/21, holding 2005-07 picks
        # for years. The defect bit the baseline too, mildly (baseline
        # anchors hit 12-14/17-18). Matching on the month (Period 'M')
        # fires each tranche once per year in its own quarter-end month,
        # on that month's last trading day, whatever weekday the
        # calendar month-end falls on. This moves the published figures
        # for the three original modes (see the module docstring's
        # BUG FIX note); it is a defect fix, not tuning.
        sig_periods = []
        last_period = pd.Period(me_idx[-1], freq="M")
        for k in range(4):
            p = pd.Period(first_sig[k], freq="M")
            periods = set()
            while p <= last_period:
                periods.add(p)
                p = p + 12
            sig_periods.append(periods)

        holdings = [dict() for _ in range(4)]  # ticker -> tranche weight
        purchase = [dict() for _ in range(4)]  # ticker -> purchase month-end
        pending = {}  # (tranche, ticker) -> execute at month-end (original mode)
        live_from = [None] * 4
        vetoed = [False] * 4  # tranche currently in YC-defensive posture

        B = pd.DataFrame(0.0, index=me_idx, columns=self.investable)

        def months_between(a, b):
            return (b.year - a.year) * 12 + (b.month - a.month)

        for t in me_idx:
            # (a) annual re-set for tranches whose signal month is t
            t_period = pd.Period(t, freq="M")
            for k in range(4):
                if t_period in sig_periods[k]:
                    veto_t = bool(yc_veto.loc[t])
                    alloc = self._tranche_allocation(mom12.loc[t], uptrend.loc[t], veto_t)
                    vetoed[k] = veto_t
                    holdings[k]
                    new_purchase = {}
                    for ticker in alloc:
                        new_purchase[ticker] = purchase[k].get(ticker, t)  # A9
                    holdings[k] = alloc
                    purchase[k] = new_purchase
                    # defensive: a re-set cancels any pending sale
                    for key in [key for key in pending if key[0] == k]:
                        del pending[key]
                    if live_from[k] is None:
                        live_from[k] = t

            # (b) execute due stop-loss sales (original mode: 1-month delay).
            # NOTE: compare with <= (not ==): DateOffset(months=1) from a
            # quarter-end need not land on a trading month-end.
            for (k, ticker), _exe in [i for i in pending.items() if i[1] <= t]:
                w = holdings[k].pop(ticker, 0.0)
                purchase[k].pop(ticker, None)
                if w > 0:
                    holdings[k][cash] = holdings[k].get(cash, 0.0) + w
                    purchase[k].setdefault(cash, t)
                del pending[(k, ticker)]

            # (c) stop-loss check
            check = (t.month in _QE_MONTHS) if self.stop_loss == "quarterly" else True
            if check:
                for k in range(4):
                    if live_from[k] is None:
                        continue
                    for ticker in [x for x in holdings[k] if x != cash and holdings[k][x] > 0]:
                        if months_between(purchase[k][ticker], t) < 12:
                            continue  # A1: 12-month minimum holding
                        if not uptrend.loc[t].get(ticker, True):
                            if self.stop_loss == "quarterly":
                                pending[(k, ticker)] = t + pd.DateOffset(months=1)
                            else:
                                w = holdings[k].pop(ticker, 0.0)
                                purchase[k].pop(ticker, None)
                                if w > 0:
                                    holdings[k][cash] = holdings[k].get(cash, 0.0) + w
                                    purchase[k].setdefault(cash, t)

            # (c2) yc12m only: a tranche sitting defensively on an expired
            # YC veto re-enters equities at the month-end the override
            # first holds -- even between annual signals. The override can
            # only lift a veto while the curve is STILL inverted past 12
            # months with a positive trend (the amendment's literal case);
            # if the inversion simply ended, the tranche keeps its signal
            # allocation until its next annual re-set (paper behavior).
            if self.yc12m:
                raw_inv = bool(self._yc_stop_raw.loc[t])
                for k in range(4):
                    if live_from[k] is None or not vetoed[k]:
                        continue
                    if t_period in sig_periods[k]:
                        continue  # (a) already handled this month
                    if raw_inv and not bool(yc_veto.loc[t]):
                        alloc = self._tranche_allocation(mom12.loc[t], uptrend.loc[t], False)
                        purchase[k] = {
                            ticker: purchase[k].get(ticker, t)  # A9
                            for ticker in alloc
                        }
                        holdings[k] = alloc
                        vetoed[k] = False
                        # a re-entry cancels any pending sale
                        for key in [key for key in pending if key[0] == k]:
                            del pending[key]

            # (d) portfolio row = equal-weight mean of tranches
            if all(live_from):
                row = pd.Series(0.0, index=self.investable)
                for k in range(4):
                    for ticker, w in holdings[k].items():
                        row[ticker] += w / 4.0
                B.loc[t] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly PragmaticAA weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        self._first_live = live_from[3]
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = (self._first_live + pd.Timedelta(days=1)).normalize()
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B holds DECISION-date weights (unshifted); the
        # runner applies B.shift(1). The old .shift(1) here double-lagged
        # every signal by an extra day in the library run.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily PragmaticAA weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# PRAGMATIC AA MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
_PAA_TICKERS = {
    "nasdaq": "QQQ",  # Nasdaq-100 (tech/high-beta leg)
    "acwi": "ACWI",  # MSCI All-Country World (core equity)
    "em": "EEM",  # MSCI Emerging Markets (cyclical leg)
    "ust10y": "IEF",  # US 10Y Treasury (hedging-sleeve leg)
    "gold": "GLD",  # gold (hedging-sleeve leg)
    # Cash leg (Nov 2026 fix): BIL, the T-bill ETF — the paper's cash is a
    # return-bearing asset, and the main PragmaticAA modes already hold
    # BIL. Was synthetic CASH (flat 1.0, 0% return); the Nov 8, 2026
    # full-PDF audit fixed the main engine but left the tranche modes on
    # zero-return cash. Fixed here for the tranche modes.
    "cash": "BIL",  # cash (hedging-sleeve leg + fallback)
}

TRANCHEPAA_MODE_REGISTRY: Dict[str, Dict] = {
    "paa_mom_only": {
        "label": "Pragmatic AA (momentum only)",
        "tickers": dict(_PAA_TICKERS),
        "steps": ["momentum"],
        "citation": (
            "Quantpedia 2023 PAA step 1: 12M momentum top-2 of "
            "Nasdaq/ACWI/EM per tranche; published 11.84% CAR / "
            "-67.31% MaxDD, 1927-2023"
        ),
    },
    "paa_mom_trend": {
        "label": "Pragmatic AA (momentum + trend)",
        "tickers": dict(_PAA_TICKERS),
        "steps": ["momentum", "trend"],
        "citation": (
            "Quantpedia 2023 PAA steps 1-2: + 12M trend filter; published 9.73% CAR / -41.45% MaxDD, 1927-2023"
        ),
    },
    "paa_full": {
        "label": "Pragmatic AA (full: Mom+Trend+YC+Hedg+SL)",
        "tickers": dict(_PAA_TICKERS),
        "steps": ["momentum", "trend", "cash", "yc", "hedging", "stoploss"],
        "citation": (
            "Quantpedia 2023 PAA full six-step stack; published "
            "10.73% CAR / 0.93 Sharpe / -23.98% MaxDD, Dec "
            "1927-Aug 2023"
        ),
    },
    "paa_full_ext": {
        "label": "Pragmatic AA (full: Mom+Trend+YC+Hedg+SL), EXTENDED (labeled proxy mode)",
        "tickers": {**_PAA_TICKERS, "acwi": "VGTSX", "cash": "VFISX"},
        "steps": ["momentum", "trend", "cash", "yc", "hedging", "stoploss"],
        "citation": (
            "Quantpedia 2023 PAA full six-step stack, EXTENDED proxy mode "
            "(Nov 24, 2026): VGTSX for ACWI, VFISX for BIL/cash; window "
            "starts Jan 2006 (GLD binds). VGTSX is ex-US only while ACWI "
            "is ~60% US -- see the module docstring for the fidelity "
            "warning; original paa_full mode unchanged."
        ),
    },
    "paa_full_ext_gcf": {
        "label": "Pragmatic AA (full: Mom+Trend+YC+Hedg+SL), EXTENDED to the honest limit (labeled proxy mode)",
        "tickers": {**_PAA_TICKERS, "acwi": "VGTSX", "gold": "GC=F", "cash": "VFISX"},
        "steps": ["momentum", "trend", "cash", "yc", "hedging", "stoploss"],
        "citation": (
            "Quantpedia 2023 PAA full six-step stack, EXTENDED proxy mode "
            "(Nov 24, 2026 amendment): VGTSX for ACWI, VFISX for "
            "BIL/cash, GC=F gold futures for GLD; window starts Jul 2004 "
            "(EEM binds). GC=F is the repo-precedented pre-2004 gold "
            "series (overlap vs GLD corr 0.9922); the gold leg is futures, "
            "not a bullion ETF, for the whole window. Original paa_full "
            "mode unchanged."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "PragmaticAA": [
        "pragmatic_aa_original",
        "pragmatic_aa_amended",
        "pragmatic_yc12m",
        "pragmatic_aa_original_ext",
        "pragmatic_aa_amended_ext",
        "pragmatic_yc12m_ext",
        "pragmatic_aa_original_ext_gcf",
        "pragmatic_aa_amended_ext_gcf",
        "pragmatic_yc12m_ext_gcf",
    ],
    "PragmaticAssetAllocation": [
        "paa_mom_only",
        "paa_mom_trend",
        "paa_full",
        "paa_full_ext",
        "paa_full_ext_gcf",
    ],
    "VojtkoPAA": ["vojtkopaa", "vojtkopaa_ext", "vojtkopaa_ext_gcf"],
}

# Tranche invest months (month-end): Jan/Apr/Jul/Oct -> tranche index.
_INVEST_MONTH_TO_TRANCHE = {1: 0, 4: 1, 7: 2, 10: 3}


@dataclass
class PragmaticAAResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class PragmaticAssetAllocation(Algo):
    """Tranched semi-active GTAA: momentum + trend + YC gate + hedging
    sleeve + stop-loss, executed in four annual 25% tranches."""

    def __init__(self, tickers=None, steps=None, name="PragmaticAA", **kwargs):
        cfg = dict(tickers or _PAA_TICKERS)
        super().__init__(min_history_days=14 * 30, **kwargs)
        self.config = {"tickers": cfg}
        self.steps = list(steps or ["momentum", "trend", "cash", "yc", "hedging", "stoploss"])
        self.name = name
        # Runner panel contract (Nov 24, 2026): scope the runner's panel
        # to THIS mode's own universe -- see VojtkoPAA.__init__ for why.
        # Without this paa_full_ext was silently truncated to the
        # original 2009 window in the FILE_FILTER trial.
        self.PANEL_UNIVERSE = set(self.required_tickers())
        self._yc = None  # month-end spread series (loaded lazily)

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "PragmaticAssetAllocation":
        key = mode.lower()
        if key not in TRANCHEPAA_MODE_REGISTRY:
            raise ValueError(f"Unknown PragmaticAssetAllocation mode: {mode}")
        cfg = {k: v for k, v in TRANCHEPAA_MODE_REGISTRY[key].items() if k != "citation"}
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        t = self.config["tickers"]
        # BIL included (Nov 2026 fix): the cash leg must be in the panel
        # so it earns the T-bill rate; the runner excludes synthetic CASH.
        return [t["nasdaq"], t["acwi"], t["em"], t["ust10y"], t["gold"], t["cash"]]

    # ---------- helpers ----------
    @staticmethod
    def _mom12(px: pd.DataFrame) -> pd.DataFrame:
        return px / px.shift(12) - 1.0

    @staticmethod
    def _uptrend(px: pd.DataFrame) -> pd.DataFrame:
        ma12 = px.rolling(12, min_periods=12).mean()
        return (px > ma12) & ma12.notna() & px.notna()

    def _load_yc(self) -> pd.Series:
        """Month-end (DGS10 - DGS3MO) spread; inverted <=> < 0."""
        if self._yc is not None:
            return self._yc
        here = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(here, "data", "treasury_inputs.csv")
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            from data.ensure_cache import ensure_cache

            path = ensure_cache("treasury_inputs.csv")
        df = pd.read_csv(path, index_col=0, parse_dates=True)
        df.index = pd.to_datetime(df.index)
        self._yc = df["spread"].sort_index()
        return self._yc

    def _hedging_sleeve(self, pxm: pd.DataFrame, s: pd.Timestamp, t) -> Dict[str, float]:
        """50/50 top-2 of Gold/US10Y/Cash by 12M mom, trend-filtered."""
        cands = [t["gold"], t["ust10y"]]
        mom = {c: pxm[c].loc[s] / pxm[c].shift(12).loc[s] - 1.0 for c in cands}
        up = {c: bool(self._uptrend(pxm[[c]]).loc[s, c]) for c in cands}
        # cash: mom 0, always passes trend
        ranked = sorted(cands, key=lambda c: mom[c], reverse=True)
        picks = [c for c in ranked if up[c]][:2]
        w = {t["gold"]: 0.0, t["ust10y"]: 0.0, t["cash"]: 0.0}
        for c in picks:
            w[c] += 0.5
        w[t["cash"]] += 1.0 - sum(v for k, v in w.items() if k != t["cash"])
        # Cash leg is BIL (Nov 2026 fix): the residual earns the T-bill
        # rate instead of sitting in flat 0%-return CASH.
        return w

    def _tranche_target(self, pxm: pd.DataFrame, s: pd.Timestamp, t, yc: pd.Series) -> Dict[str, float]:
        """Target weights (summing to 0.25) for one tranche at signal s."""
        risky = [t["nasdaq"], t["acwi"], t["em"]]
        w = {c: 0.0 for c in [t["nasdaq"], t["acwi"], t["em"], t["ust10y"], t["gold"]]}
        cash_w = 0.0

        mom = self._mom12(pxm[risky]).loc[s]
        up = self._uptrend(pxm[risky]).loc[s]
        if mom.isna().any() or up.isna().any():
            return w, cash_w  # insufficient history -> all cash
        ranked = list(mom.sort_values(ascending=False).index)
        top2 = ranked[:2]
        n_down = int((~up).sum())

        use_trend = "trend" in self.steps
        use_yc = "yc" in self.steps
        use_hedg = "hedging" in self.steps

        if not use_trend:
            # Step 1 only: top-2 at 12.5% each.
            for c in top2:
                w[c] = 0.125
            return w, cash_w

        yc_inv = False
        if use_yc and s in yc.index:
            yc_inv = bool(yc.loc[s] < 0)

        def add_hedging(frac: float):
            hw = self._hedging_sleeve(pxm, s, t)
            for c in (t["gold"], t["ust10y"]):
                w[c] += frac * hw[c]
            return frac * hw[t["cash"]]

        if use_hedg and (yc_inv or n_down == 3):
            cash_w += add_hedging(0.25)
        elif use_hedg and n_down == 2:
            lone = up[up].index[0]
            w[lone] = 0.125
            cash_w += add_hedging(0.125)
        else:
            for c in top2:
                if up[c]:
                    w[c] = 0.125
                else:
                    # D3: omitted sleeve sits in cash.
                    cash_w += 0.125
        return w, cash_w

    # ---------- main ----------
    def run(self, price_df: pd.DataFrame) -> PragmaticAAResults:
        t = self.config["tickers"]
        cols = [c for c in self.required_tickers() if c in price_df.columns]
        if len(cols) < len(self.required_tickers()):
            missing = set(self.required_tickers()) - set(cols)
            raise ValueError(f"Missing tickers in price data: {missing}")
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()
        # Cash accounting (Oct 13 2026 audit): the cash role is BIL, held
        # explicitly so monthly targets sum to 1.0 instead of silently
        # discarding the defensive cash sleeve. (Nov 2026 fix: was
        # synthetic CASH, flat 1.0 / 0% return.)
        cash_col = t["cash"]
        if cash_col not in prices.columns:
            # Never silently fall back to a flat 0%-return series: the
            # cash leg must earn the 3-month T-bill rate (Nov 2026 fix).
            raise ValueError(f"Tranche PAA needs {cash_col} prices (BIL in panel)")
        if cash_col not in cols:
            cols = cols + [cash_col]
        X = prices.pct_change().add(1.0).fillna(1.0)

        pxm = prices[prices.notna().any(axis=1)].resample("ME").last()
        yc = self._load_yc() if "yc" in self.steps else pd.Series(dtype=float)

        # Monthly tranche bookkeeping: 4 tranches x weight dict.
        months = pxm.index
        W = pd.DataFrame(0.0, index=months, columns=cols)
        tranches = [{c: 0.0 for c in cols} for _ in range(4)]
        use_sl = "stoploss" in self.steps
        risky = [t["nasdaq"], t["acwi"], t["em"]]

        for m in months[12:]:  # need 13 months of history
            if m.month not in _INVEST_MONTH_TO_TRANCHE:
                # No action month: carry previous targets.
                prev = months[months < m].max()
                W.loc[m] = W.loc[prev].values
                continue
            s = m - pd.offsets.MonthEnd(1)  # signal = prior quarter-end
            if s not in pxm.index:
                prev = months[months < m].max()
                W.loc[m] = W.loc[prev].values
                continue
            ti = _INVEST_MONTH_TO_TRANCHE[m.month]
            # 1) anniversary tranche: full recompute
            tw, cash_w = self._tranche_target(pxm, s, t, yc)
            tr = {c: tw.get(c, 0.0) for c in cols}
            tr[cash_col] = tr.get(cash_col, 0.0) + cash_w
            tranches[ti] = tr
            # 2) other tranches: stop-loss sweep at signal s
            if use_sl:
                up = self._uptrend(pxm[risky]).loc[s]
                for j in range(4):
                    if j == ti:
                        continue
                    for c in risky:
                        if tranches[j][c] > 0 and not bool(up[c]):
                            # proceeds -> cash (D4)
                            tranches[j][cash_col] += tranches[j][c]
                            tranches[j][c] = 0.0
            # 3) aggregate (cash leg now explicit)
            tot = pd.Series(0.0, index=cols)
            for j in range(4):
                for c in cols:
                    tot[c] += tranches[j][c]
            W.loc[m] = tot.values

        # Forward-fill monthly targets to daily (decision-date convention).
        B = W.reindex(prices.index, method="ffill").fillna(0.0)
        # Trim pre-signal period.
        first = W.abs().sum(axis=1).gt(1e-12)
        if first.any():
            f0 = first.idxmax()
            B = B.loc[B.index >= f0]
            X = X.loc[X.index >= f0]

        port = (B.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return PragmaticAAResults(B=B, X=X, equity=equity)


def _compute_stats_fallback(eq):
    """CAGR/Sharpe/MaxDD from an equity curve (used only if utils_plotting is unavailable)."""
    eq = eq.dropna()
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    return {
        "CAGR": s["CAGR"],
        "Sharpe": s["Sharpe"],
        "MaxDD": s["MaxDD"],
        "Start": str(s["Start"]),
        "End": str(s["End"]),
    }


def _maxdd_episodes(eq, n=3):
    """Return the n worst peak-to-recovery episodes (drawdown, peak, trough)."""
    episodes = []
    run_peak, run_peak_dt = eq.iloc[0], eq.index[0]
    run_trough, run_trough_dt, run_dd = eq.iloc[0], eq.index[0], 0.0
    for dt, v in eq.items():
        if v > run_peak:
            if run_dd < -0.05:
                episodes.append((run_dd, run_peak_dt.date(), run_trough_dt.date()))
            run_peak, run_peak_dt = v, dt
            run_trough, run_trough_dt, run_dd = v, dt, 0.0
        elif v < run_trough:
            run_trough, run_trough_dt = v, dt
            run_dd = float(v / run_peak - 1.0)
    if run_dd < -0.05:
        episodes.append((run_dd, run_peak_dt.date(), run_trough_dt.date()))
    return sorted(episodes)[:n]


def main():
    import warnings

    warnings.filterwarnings("ignore")
    # §8.8: report any FMP fills this process recorded. These modes read
    # pinned caches; a fill only happens if a cache builder had to go to FMP.
    try:
        from data_loader import LAST_FMP_FILLED

        print("FMP filled:", dict(LAST_FMP_FILLED) or "none", flush=True)
    except Exception as exc:
        print(f"FMP filled: unavailable ({exc})", flush=True)
    try:
        from utils_plotting import compute_stats
    except Exception:
        compute_stats = _compute_stats_fallback

    for mode in VOJTKOPAA_MODE_REGISTRY:
        print(f"\n--- {mode}: {VOJTKOPAA_MODE_REGISTRY[mode]['label']} ---", flush=True)
        algo = VojtkoPAA.from_registry(mode)
        res = algo.run(None)
        port = res.port_rets_.dropna()
        eq = (1.0 + port).cumprod()
        eq.index = pd.to_datetime(eq.index)

        s = compute_stats(eq)
        px_all = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        px_all = px_all[px_all.index.dayofweek < 5].dropna(how="all")
        spy = px_all["SPY"].loc[eq.index[0] : eq.index[-1]]
        spy_eq = (1.0 + spy.pct_change(fill_method=None).fillna(0.0)).cumprod()
        spy_eq = spy_eq / spy_eq.iloc[0]
        spy_s = compute_stats(spy_eq)

        last_sig = res.B[res.B.sum(axis=1) > 1e-12].index.max()
        hold = res.B.loc[last_sig]
        hold = hold[hold > 1e-9].to_dict()
        diag = getattr(algo, "_diag", {})
        tranche_hold = getattr(algo, "_last_tranche_holdings", [])

        first_sig = res.B[res.B.sum(axis=1) > 1e-12].index.min()
        print(
            f"  window        {eq.index[0].date()} -> {eq.index[-1].date()} (first trading month-end {first_sig.date()})"
        )
        print(f"  full window   CAGR {s['CAGR']:7.2%}  Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}")
        print(f"  SPY same win. CAGR {spy_s['CAGR']:7.2%}  Sharpe {spy_s['Sharpe']:5.2f}  MaxDD {spy_s['MaxDD']:7.2%}")
        print("  authors claim Dec 1927-Aug 2023: 10.73%/yr, Sharpe 0.93 [NOT comparable: ETF window starts 2009]")
        print(
            f"  diagnostics   tranche trades {diag.get('tranche_trades')}, stop-loss events {diag.get('stop_events')}, "
            f"gate signal months {diag.get('gate_months')} ({diag.get('risk_gate_months')} risk / "
            f"{(diag.get('gate_months') or 0) - (diag.get('risk_gate_months') or 0)} defensive)"
        )
        for i, th in enumerate(tranche_hold, start=1):
            desc = ", ".join(f"{k} {v:.1%}" for k, v in th.items()) if th else "cash"
            print(f"  tranche {i} at last month-end: {desc}")
        print(
            f"  total weights at last month-end ({last_sig.date()}): "
            + ", ".join(f"{k} {v:.1%}" for k, v in hold.items())
        )
        print("  worst drawdown episodes: " + "; ".join(f"{d:.2%} ({p} -> {t})" for d, p, t in _maxdd_episodes(eq)))


if __name__ == "__main__":
    main()
