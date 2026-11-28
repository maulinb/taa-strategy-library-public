#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Magnus Dahlquist & Henrik Hasseltoft, "Economic Momentum
    and Currency Returns", Journal of Financial Economics 136(1),
    152-167 (2020). DOI 10.1016/j.jfineco.2019.09.002. Working paper:
    Swedish House of Finance Research Paper No. 16-14 (SSRN 2579666;
    first draft Mar 2015, this draft Mar 2019, 70pp).
  - Full text: READ IN FULL from the freely-accessible working paper
    (assets.super.so mirror of the Mar 2019 draft; SSRN delivery and
    the ZORA mirror both returned bot-challenge/error pages to
    programmatic fetch on 2026-10-27, so no PDF is checked in --
    see docs/literature/dahlquist_hasseltoft_2020_economic_momentum/
    source.md). Every equation/parameter below was read from that
    full text (Sections 2-3, Tables 1/3/4/7, Appendix Table 1).
    Replication status: LABELED G10 RECONSTRUCTION (see deviations).
  - Paper spec (verbatim where quoted):
    * Data: five fundamentals from the OECD (industrial production,
      retail sales, unemployment, consumer prices, producer prices),
      monthly Jan 1976 -> Mar 2017 ("for a few countries and
      fundamental variables we use quarterly data (with repeated
      values)"); Datastream spot + 1m forward FX. "We use all
      available fundamental variables at a particular point in time
      when constructing the indices."
    * Indices (Sec. 2.2): "the economic-activity index is constructed
      through an equal-weighted average of growth rates in industrial
      production, retail sales, and the inverse of unemployment.
      Likewise, the inflation index is constructed as an
      equal-weighted average of growth rates in consumer and producer
      price indices." "Increases in the indices are interpreted as
      improved economic conditions."
    * Trend measure (Sec. 3.1, Eq. z): "z_{c,i,l,t} = ln(X_{c,i,t}) -
      ln(X_{c,i,t-l}), where X_{c,i,t} denotes for currency c the
      particular index i at time t for the lookback period l, which
      varies between one and 60 months." "All trend measures are
      computed at the end of each month when portfolio rebalancing
      occurs." Footnote 6: "results are based on using three-month-
      lagged information when forming portfolios" -- first weights
      formed May 1976 "based on the growth rate in the fundamental
      indices between January and February 1976", returns from
      Jun 1976.
    * Portfolio weights (Sec. 3.2, Eq. 1, Asness-Moskowitz-Pedersen /
      Koijen et al. rank weighting): "w_{c,i,l,t} = kappa_t
      (rank(z_{c,i,l,t}) - mean rank)", "kappa_t denotes a scaling
      factor ensuring that each substrategy invests one dollar on the
      long side and one dollar on the short side", dollar-neutral.
      "We construct a strategy for each index and for each lookback
      period. As there are two types of indices and 60 lookback
      periods, there are in total 120 different substrategies."
    * Aggregation (Sec. 3.2): "we weigh each substrategy by the
      inverse of its past volatility and scale the weights such that
      they sum to one. The past volatility is computed as the
      exponentially weighted moving average volatility of strategy
      returns based on daily spot returns, using a RiskMetrics lambda
      of 0.94." Footnote 7: "We use a 'burn-in' period for the
      volatility estimation of three years. During that initial
      period, the substrategies are equally weighted."
    * Returns: excess return R_{c,t+1} = (S_{c,t+1} - F_{c,t}) / F_{c,t}
      (forward-based). Rebalance monthly, end of month.
    * Benchmarks (Sec. 3.3): carry (rank on forward premia, Eq. 3),
      momentum (12m past returns), value (negative 60m log change in
      real exchange rates), all rank-weighted dollar-neutral.
    * Published numbers (developed 21-country universe, 1976-2017):
      combo Sharpe 0.70 (activity combo 0.39, inflation combo 0.66;
      short-term 1-12m 0.43, long-term 37-60m 0.80; skew -0.65,
      excess kurtosis 2.92); carry 0.57, momentum 0.25, value 0.42.
      Combo alpha vs carry/mom/value 1.36%/yr = 58% of its mean
      return (~2.34%/yr). Carry alpha 2.83%/yr falls to 0.99% and
      insignificant once the combo is added (Table 7) -- the
      subsumption claim. 10bp spread: combo Sharpe 0.70 -> 0.64.
      Worst months Oct 2008 -4.46%, Sep 2008 -4.25%, Jul 1977 -3.42%;
      best Jan 2003 +3.06%, Jun 2003 +2.91%, Dec 2001 +2.91%.
    * G10 ROBUSTNESS (Sec. 4.7 -- OUR target): "The combo displays a
      lower Sharpe ratio when using the G10 data but a higher Sharpe
      ratio in emerging markets (0.55 and 0.76, respectively, versus
      0.70 for developed markets)" with skew -0.61 and excess
      kurtosis 2.48. G10 = Australia, Canada, Germany/Eurozone,
      Japan, New Zealand, Norway, Sweden, Switzerland, United
      Kingdom, United States (Appendix Table 1; US is the home
      currency). Paper G10 begins: AUD/NZD Dec 1996, JPY Jun 1978,
      rest Jan 1976.
  - Our deviations / choices (LABELED RECONSTRUCTION, all loud):
    D1 SUBSET: 9 traded G10 currencies (paper's G10 minus USD, the
       numeraire) instead of 21 developed. Levels are expected BELOW
       the paper's 0.70; the testable target is the paper's own G10
       combo Sharpe 0.55.
    D2 FORWARDS -> CIP PROXY: no free 1m-forward history exists.
       Excess return rx = dlog(spot) + (r_f - r_US)/12 with 3m
       interbank rates (repo convention, data/pull_fx_g10.py and
       sandbox_strategy_fxmvfactors.py D2). Carry signal = the same
       forward premium r_f - r_US.
    D3 SPOT: FRED DEX daily month-end (repo cache) + DEM spliced to
       EUR pre-1999 (FRED EXGEUS, monthly, inverted). Paper used
       Datastream BBI/WMR forwards.
    D4 MACRO SOURCE: OECD MEI via DBnomics, not FRED. FRED's MEI
       mirror is partial under stable IDs (no monthly IP for AUS/NZL/
       CHE, no usable retail-trade index IDs, PPI frozen at 2022-12,
       no EA19 CPI/unemployment) -- verified series-by-series
       2026-10-27; see data/pull_countrymom_macro.py. Same underlying
       dataset (OECD MEI), one stable key scheme, uniform vintage.
    D5 PPI SUB-AGGREGATE: the paper says "producer price indices"
       without naming the sub-aggregate in the main text. We use
       manufacturing PPI, domestic (MEI PIEAMP02) -- the headline MEI
       PPI and the series FRED surfaces as "Producer Prices Index:
       Manufacturing". (Total-industry PPI, PIEATI02, is the named
       alternative; not tested.)
    D6 QUARTERLY: AUS/NZL publish IP, retail, CPI, PPI quarterly
       only; NZL/CHE unemployment quarterly only. Repeated to monthly
       exactly as the paper does ("quarterly data (with repeated
       values)"). CHF IP starts only 2010-10 in MEI, DEU unemployment
       1991-01, CAD retail 1991-01, NOK unemployment 1989-01 -- the
       activity index averages over AVAILABLE variables each month,
       per the paper, so early index values rest on fewer legs.
    D7 EUR LEG: Germany through 1998-12, euro area from 1999-01 (as
       in the paper). S1: EA19 has no CPI in MEI, so EUR CPI =
       Eurostat HICP (FRED CP0000EZ19M086NEST). S4: EA19 has no
       unemployment in MEI, so the EUR activity index = IP + retail
       only from 1999 (German unemployment is used through 1998-12
       while the leg is Germany). S2: JPY 3m rate splices the IMF
       Japan 3m T-bill (1955-2017) to the MEI 3m interbank rate from
       2002-04. S3: CHF 3m rate starts 1999-07, so CHF ENTERS only then.
    D8 VOL AGGREGATION: the paper's inverse-vol weights use EWMA vol
       of DAILY substrategy returns (lambda 0.94). Daily returns do
       not exist for the DEM leg, so we use EWMA vol of MONTHLY
       substrategy returns (same lambda 0.94, same 36-month burn-in
       equal-weighted). This changes only the aggregation weights,
       not the signals or the rank portfolios.
    D9 COSTS: GROSS of transaction costs (paper: 10bp spread costs
       0.06 Sharpe on the combo). No bid/ask history exists.
    D10 WINDOW: first formations need 60m lookback + 3m lag, so the
       book starts when the binding series allow (see WHERE TO FIND
       RESULTS for the realised window). Macro ends 2023-12 (DBnomics
       MEI vintage); JPY CPI ends 2021-06, so JPY's inflation leg
       fades out after 2021-09 while its activity leg continues.
  - Validation: headline = combo Sharpe vs the paper's G10 0.55;
    carry control = combo alpha vs carry + carry alpha before/after
    adding the combo (the subsumption claim). See WHERE TO FIND
    RESULTS for measured numbers.

ALGORITHM INTUITION:
  Taylor-rule logic: a country whose activity and inflation have
  trended strong for months-to-years has typically faced (or will
  face) tighter monetary policy than a country whose economy has
  trended weak, so its short rate sits higher -- and that rate gap
  (carry) is itself predicted by the past macro trends. Sorting
  currencies on the TREND in fundamentals rather than on the rate
  itself buys the same premium earlier and with different weights:
  the paper finds combo weights differ in sign from carry weights
  38% of the time. Averaging 120 trend readings (2 indices x 60
  lookbacks, 1-60 months) diversifies away any single window's noise
  and any single variable's measurement error; the rank weighting
  (Asness et al.) makes the book robust to macro outliers and
  revisions, since only the cross-sectional ORDER matters. Long-term
  trends (37-60m) carry most of the signal -- business-cycle
  persistence, not month-to-month macro noise.

WHEN IT WORKS:
  Slow-moving business-cycle divergence across the G10 with stable
  monetary-policy reaction functions (the post-1990 Taylor-rule era
  the paper identifies): strong-trend countries keep hiking (or stay
  tight) while weak-trend countries stay loose, and the currency
  premium accrues month after month. Works best when the cross-section
  is dispersed (e.g. 1990s-2000s rate divergence, post-GFC
  asynchronous recoveries) and when long-term trends agree with
  short-term ones.

WHEN IT DOESN'T:
  Synchronised global shocks where every central bank moves together
  (2008-09: the combo's worst months are Oct/Sep 2008, -4.46%/-4.25%
  in the paper) -- the cross-sectional spread collapses and the
  dollar leg dominates. Fast reversals where past 3-5y trends point
  the wrong way (V-recoveries, abrupt easing cycles). Data regimes:
  the signal is only as good as the macro vintage -- quarterly
  series (AUD/NZD) update four times a year, so their 1-12m trends
  move in steps, and the 3-month publication lag means the freshest
  macro is always a quarter stale.

PAPER-UNIQUE ITEMS:
  - The signal is the TREND in fundamentals, not their LEVEL: log
    changes in activity/inflation indices over 1-60 months, with a
    3-month information lag -- not the Taylor-rule gap, not the
    output gap, not the rate differential itself.
  - Two indices only (activity = IP + retail + inverse unemployment;
    inflation = CPI + PPI), equal-weighted growth rates, no fitted
    weights anywhere in the signal.
  - 120 substrategies aggregated by inverse EWMA volatility
    (lambda 0.94, 3y burn-in), not by equal weight and not by a
    single lookback -- the combo IS the diversification across
    trend horizons.
  - Dollar-neutral rank weighting (Asness et al. Eq. 1): every
    currency is in the book every month, long/short by rank, $1/$1.
  - The subsumption claim is the paper's sharpest edge: economic
    momentum does not just beat carry, it EXPLAINS carry's alpha.

DRAWDOWN ANATOMY (observed, lag-3 headline run, 2026-10-27):
  1. Peak 1973-05 -> trough 1976-11, -24.55%, recovered 1990-05
     (17-year round trip). Grinding bear, not a crash: post-Bretton
     Woods FX regime with a thin early cross-section (few currencies
     live; CHF not yet in). The headline MaxDD is an early-sample
     artefact -- within the paper window (1976-2017) the worst
     drawdown is the GFC episode below. Lesson: do not quote -24.55%
     as a modern drawdown; the strategy's live-era risk is -13.76%.
  2. Peak 2008-07 -> trough 2009-01, -13.76%, NOT recovered by
     2024-04 (equity 1.993 vs ATH 2.153, still -7.4% below after
     15.75 years). Worst month Oct 2008 -6.92% (paper's worst month
     is also Oct 2008, -4.46%). GFC flight-to-safety / carry unwind:
     macro trends reversed faster than the 1-60m trend windows could
     follow, so the book was long the wrong currencies into the
     unwind. Lesson: post-GFC the strategy is essentially flat
     (+7.3% over 15.25y, ~0.46%/yr) -- its returns concentrate
     pre-2008 and the post-paper Sharpe is 0.19.
  3. Peak 1998-07 -> trough 1998-12, -10.41%, recovered 2002-03.
     Worst month Oct 1998 -7.39% (LTCM / Russia crisis). Crisis
     reversal: a flight-to-quality month against the momentum book.
     Lesson: the strategy's left tail is crisis-reversal risk, not
     slow decay -- skew -1.02 and excess kurtosis 4.91 on the paper
     window vs the paper's G10 -0.61 / 2.48.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_countrymom.py
    (this file). Spec: docs/specs/countrymom.md. Literature note:
    docs/literature/dahlquist_hasseltoft_2020_economic_momentum/
    source.md (paper PDF not downloadable -- see that note).
  - Data: data/countrymom_macro.csv + data/countrymom_fx.csv (repo
    caches, ensure_cache-registered, builder
    data/pull_countrymom_macro.py); FX spot/rates via repo caches
    data/fx_g10_spot_daily.csv + data/fx_g10_rates3m.csv.
  - Paper numbers: see SOURCE (G10 combo Sharpe 0.55, skew -0.61,
    kurtosis 2.48; 21-country combo 0.70; combo alpha vs carry/mom/
    value 1.36%/yr; carry alpha falls to 0.99% and insignificant).
  - Our run (2026-10-27, lag-3 headline, gross of costs, full window
    1971-02 -> 2024-04, n=638; carry runs to 2026-09, n=667):
      combo     CAGR  1.31% vol 4.25% Sharpe 0.33 MaxDD -24.55%
      activity  CAGR  0.92% vol 4.99% Sharpe 0.21 MaxDD -28.78%
      inflation CAGR  1.56% vol 6.44% Sharpe 0.27 MaxDD -27.74%
      short     CAGR  0.37% vol 4.07% Sharpe 0.11 MaxDD -24.97%
      medium    CAGR  1.29% vol 4.68% Sharpe 0.30 MaxDD -26.36%
      long      CAGR  1.82% vol 4.87% Sharpe 0.40 MaxDD -27.65%
      carry     CAGR  3.02% vol 7.70% Sharpe 0.43 MaxDD -30.27%
    Paper-window slice 1976-01 -> 2017-03 (n=495): combo CAGR 1.78%,
    vol 4.44%, Sharpe 0.42, MaxDD -13.76% (1980-01 -> 2017-03: 0.45).
    Subperiods: first half 1976-1996 Sharpe 0.43, second half
    1996-2017 0.41, post-paper 2017-2024 0.19 (n=84).
  - Carry control (Newey-West, Bartlett lags=6): combo ~ carry
    alpha 0.29%/yr (t=0.56), beta 0.34 (t=8.51), R2=0.391;
    carry ~ combo alpha 1.62%/yr (t=1.78), beta 1.15, R2=0.391.
    The subsumption claim does NOT replicate: the paper's combo
    alpha is 1.36%/yr and significant, and carry's alpha collapses
    to 0.99% and insignificant once the combo is added; here the
    pattern is reversed (combo alpha ~0, carry keeps 1.62%/yr).
  - Lag sensitivity (same code, LAG_M varied): paper-window Sharpe
    0.56 at lag 0 (CAGR 2.35%), 0.51 at lag 1, 0.42 at lag 3. The
    paper's G10 0.55 is reproduced almost exactly at lag 0 -- also
    short 0.42 vs paper 0.43 and activity 0.40 vs paper 0.39 -- so
    the paper's headline numbers behave like a ~0-1 month effective
    information lag, contrary to fn 6's "small impact" remark for
    the 3-month lag. At lag 0 the carry control also softens
    (combo alpha 0.76%/yr, t=1.47; carry alpha after combo 1.25%/yr,
    t=1.26, insignificant -- matching the paper's subsumption in
    the weak sense). The lag-3 headline above is the faithful
    implementation of the paper's stated rule; the lag-0 result is
    a documented sensitivity, not the headline.
  - Signal audit: Table-2-style predictive regression, combo weights
    standardised cross-sectionally with time FE: b = 0.09% per 1-SD
    weight vs the paper's 0.13% (n=5381 currency-months) -- the
    signal predicts at ~70% of the paper's strength. Weight-sign
    disagreement combo vs carry 32.3% (paper 38%); corr(combo,
    carry) 0.624 (paper 0.502). Median currencies in the book: 8.
    EW combo (no inverse-vol) Sharpe 0.34 -- aggregation is not the
    problem. Substrategy buckets: long > medium > short and
    inflation > activity, as in the paper, but at ~60% of its level
    (e.g. long 37-60m mean Sharpe 0.34, all 24/24 positive).
  - Verdict (2026-10-27): PARTIAL. Mechanism, direction and
    structure replicate; headline magnitude (~60-75% of the paper's
    G10 Sharpe) and the subsumption claim do not, under the paper's
    stated 3-month lag. Promotion NOT recommended on current
    numbers. Two implementation bugs found and fixed in-session:
    (a) EUR DEM splice unit error (DEM x1.95583, Oct 27); (b) index
    cumsum fillna(0) extending levels flat past their data end,
    which created a degenerate 2024-26 tail (currencies ranking on
    z=0.0) -- fixed by plain cumsum so dead currencies drop out.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_countrymom.py
    (this file).
  - Data: data/countrymom_macro.csv + data/countrymom_fx.csv (repo
    caches, ensure_cache-registered, builder
    data/pull_countrymom_macro.py); FX spot/rates via repo caches
    data/fx_g10_spot_daily.csv + data/fx_g10_rates3m.csv.
  - Paper numbers: see SOURCE (G10 combo Sharpe 0.55, skew -0.61,
    kurtosis 2.48; 21-country combo 0.70).
  - Our run: [placeholder -- filled from the first validation run,
    2026-10-27]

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

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (style parity with sandbox templates)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401

ensure_cache("fx_g10_spot_daily.csv")
ensure_cache("fx_g10_rates3m.csv")
ensure_cache("countrymom_macro.csv")
ensure_cache("countrymom_fx.csv")

DATA_DIR = os.path.join(REPO_ROOT, "data")

# ---------------------------------------------------------------------------
# Universe / paper parameters
# ---------------------------------------------------------------------------
CURR = ["AUD", "CAD", "EUR", "JPY", "NZD", "NOK", "SEK", "CHF", "GBP"]
LAG_M = 3  # paper fn 6: 3-month information lag
LOOKBACKS = list(range(1, 61))  # paper: 1-60 months
LAMBDA_VOL = 0.94  # paper: RiskMetrics lambda (D8: monthly here)
BURNIN_M = 36  # paper fn 7: 3-year burn-in, equal-weighted
MIN_VOL_OBS = 12  # our floor: vol needs 12 monthly obs (R4)

# Macro columns: the EUR leg splices DEU (<=1998-12) + EUR (>=1999-01).
MACRO_LEG = {"EUR": ("DEU", "EUR")}


def _mode(label, indices, lookbacks, kind="combo"):
    return {
        "label": label,
        "indices": indices,  # subset of ("act", "inf"); () for carry
        "lookbacks": lookbacks,  # subset of 1..60; () for carry
        "kind": kind,  # combo | carry
        "tickers": {"macro": "countrymom_macro", "fx": "countrymom_fx", "base": "USD"},
        "citation": (
            "Dahlquist & Hasseltoft (2020), JFE 136, 152-167: "
            + label
            + ". Labeled G10 reconstruction, CIP forward proxy, gross "
            "of costs."
        ),
    }


COUNTRYMOM_MODE_REGISTRY = {
    "combo": _mode(
        "Combo: all 120 substrategies (activity + inflation x 1-60m), inverse-vol weighted", ("act", "inf"), LOOKBACKS
    ),
    "activity": _mode("Activity combo: 60 substrategies (IP/retail/unemployment x 1-60m)", ("act",), LOOKBACKS),
    "inflation": _mode("Inflation combo: 60 substrategies (CPI/PPI x 1-60m)", ("inf",), LOOKBACKS),
    "short": _mode("Short-term combo: 24 substrategies (both indices x 1-12m)", ("act", "inf"), list(range(1, 13))),
    "medium": _mode("Medium-term combo: 48 substrategies (both indices x 13-36m)", ("act", "inf"), list(range(13, 37))),
    "long": _mode("Long-term combo: 48 substrategies (both indices x 37-60m)", ("act", "inf"), list(range(37, 61))),
    "carry": _mode(
        "Carry benchmark: rank on forward premium (3m rate differential), dollar-neutral", (), (), kind="carry"
    ),
}

MODE_REGISTRY = COUNTRYMOM_MODE_REGISTRY


# ============================================================
# Panels
# ============================================================
_PANELS = None


def _load_macro():
    """Monthly macro levels (PeriodIndex M), EUR leg spliced DEU->EUR."""
    m = pd.read_csv(os.path.join(DATA_DIR, "countrymom_macro.csv"), index_col=0, parse_dates=True)
    m.index = pd.to_datetime(m.index).to_period("M")
    m = m[~m.index.duplicated(keep="last")].sort_index()
    out = {}
    for ccy in CURR:
        if ccy == "EUR":
            frame = {}
            for var in ["IP", "RS", "UN", "CPI", "PPI"]:
                deu = m.get(f"DEU_{var}")
                eur = m.get(f"EUR_{var}")
                if deu is None and eur is None:
                    frame[var] = None
                    continue
                parts = []
                if deu is not None:
                    parts.append(deu[deu.index < pd.Period("1999-01", freq="M")])
                if eur is not None:
                    parts.append(eur[eur.index >= pd.Period("1999-01", freq="M")])
                frame[var] = pd.concat(parts).sort_index() if parts else None
            out[ccy] = frame
        else:
            out[ccy] = {
                var: (m[f"{ccy}_{var}"] if f"{ccy}_{var}" in m.columns else None)
                for var in ["IP", "RS", "UN", "CPI", "PPI"]
            }
    return out


def _get_panels():
    """Assemble macro index growth, trend signals, FX excess returns."""
    global _PANELS
    if _PANELS is not None:
        return _PANELS
    macro = _load_macro()
    fx = pd.read_csv(os.path.join(DATA_DIR, "countrymom_fx.csv"), index_col=0, parse_dates=True)
    fx.index = pd.to_datetime(fx.index).to_period("M")
    fx = fx[~fx.index.duplicated(keep="last")].sort_index()

    months = fx.index
    # Monthly log levels -> monthly growth -> index log-levels (paper
    # Sec. 2.2: indices cumulate the equal-weighted average growth
    # rate; averaging over available variables each month).
    sign = {"IP": 1.0, "RS": 1.0, "UN": -1.0, "CPI": 1.0, "PPI": 1.0}
    idx_log = {}  # (ccy, index) -> Series of cumulated log index level
    for ccy in CURR:
        d = macro[ccy]
        for idx_name, vars_ in (("act", ["IP", "RS", "UN"]), ("inf", ["CPI", "PPI"])):
            grows = []
            for var in vars_:
                s = d.get(var)
                if s is None:
                    continue
                g = np.log(s).diff() * sign[var]
                grows.append(g)
            if not grows:
                idx_log[(ccy, idx_name)] = None
                continue
            g = pd.concat(grows, axis=1).mean(axis=1)  # available vars
            # Plain cumsum (skipna): months where NO variable has a
            # growth observation stay NaN in the level, so the currency
            # drops out of the signal instead of looking like a flat
            # (zero-trend) index. (An earlier fillna(0) extended every
            # level flat past its data end -- a 2024-26 tail artefact
            # in which dead currencies ranked on z=0.0.)
            lvl = g.cumsum()
            # Months before the first observation carry no signal.
            first = pd.concat(grows, axis=1).first_valid_index()
            lvl = lvl.where(lvl.index >= first)
            idx_log[(ccy, idx_name)] = lvl

    # Trend signals z_{c,i,l,t} = L_{t-3} - L_{t-3-l} (paper Sec. 3.1
    # + fn 6 lag). Stored as {(index, l): DataFrame months x CURR}.
    zsig = {}
    for idx_name in ("act", "inf"):
        for l in LOOKBACKS:
            frame = {}
            for ccy in CURR:
                lvl = idx_log[(ccy, idx_name)]
                if lvl is None:
                    frame[ccy] = pd.Series(dtype=float)
                    continue
                frame[ccy] = lvl.shift(LAG_M) - lvl.shift(LAG_M + l)
            z = pd.DataFrame(frame).sort_index()
            zsig[(idx_name, l)] = z

    # Monthly FX excess returns: rx = dlog(spot) + fd_{m-1}/1200
    # (fd in annualised %; repo CIP convention).
    spot = pd.DataFrame({c: fx[f"SPOT_{c}"] for c in CURR})
    fd = pd.DataFrame({c: fx[f"RATE_{c}"] - fx["RATE_USA"] for c in CURR})
    rx = np.log(spot).diff() + fd.shift(1) / 1200.0
    # Availability: a currency can only be ranked at formation month
    # t if its holding-month return rx[t+1] exists (data-calendar
    # fact, exactly the paper's Appendix Table 1 begin/end logic --
    # e.g. CHF rates start 1999-07, so CHF first forms 1999-07).
    # Without this, pandas sum() turns all-NaN products into 0.0
    # returns for months before a currency's FX data exists.
    avail_next = rx.notna().shift(-1)
    fd = fd.where(avail_next)
    _PANELS = {"z": zsig, "rx": rx, "fd": fd, "spot": spot, "months": rx.index, "avail_next": avail_next}
    # Mask trend signals by next-month return availability.
    for key in _PANELS["z"]:
        _PANELS["z"][key] = _PANELS["z"][key].where(avail_next)
    return _PANELS


# ============================================================
# Substrategies (paper Eq. 1 rank weights, Eq. 2 returns)
# ============================================================
def _rank_weights(z):
    """Rank weights w_t = kappa_t (rank(z_t) - mean rank), $1/$1.

    z: DataFrame (months x CURR) of trend signals. Currencies with
    NaN signals get zero weight. Months with <2 signals get zero.
    """
    ranks = z.rank(axis=1, method="average")
    n = ranks.notna().sum(axis=1)
    mean_rank = (n + 1.0) / 2.0
    dev = ranks.sub(mean_rank, axis=0)
    pos = dev.clip(lower=0.0).sum(axis=1)
    kappa = pd.Series(np.where(pos > 0, 1.0 / pos.replace(0, np.nan), 0.0), index=z.index)
    w = dev.mul(kappa, axis=0).fillna(0.0)
    w[n < 2] = 0.0
    return w


def _substrategy_returns(panels):
    """Monthly returns for all 120 (index, lookback) substrategies.

    Returns dict (index, l) -> Series indexed by HOLDING month m:
    R[m] = sum_c w_{m-1} * rx[m].
    """
    rx = panels["rx"]
    out = {}
    for key, z in panels["z"].items():
        w = _rank_weights(z)
        # min_count=1: a month with no currency returning is NaN,
        # never a spurious 0.0 (pandas sum() of all-NaN is 0.0).
        r = (w.shift(1) * rx).sum(axis=1, min_count=1)
        r = r.where(w.shift(1).abs().sum(axis=1) > 0)
        out[key] = r
    return out


def _ewma_vol(s, lam=LAMBDA_VOL, min_obs=MIN_VOL_OBS):
    """RiskMetrics EWMA vol (monthly) of a return series."""
    return s.ewm(alpha=1.0 - lam, adjust=False, min_periods=min_obs).std(bias=False)


_SUB = None


def _build_substrategies(panels):
    """Build (once, cached) substrategy returns, rank weights, EWMA vols.

    Vols are precomputed over each substrategy's full monthly return
    history (RiskMetrics EWMA, lambda 0.94, min 12 obs) so the
    aggregation loop is a lookup, not a recomputation per month.
    """
    global _SUB
    if _SUB is not None:
        return _SUB
    sub_rets = _substrategy_returns(panels)
    sub_w = {k: _rank_weights(panels["z"][k]) for k in sub_rets}
    vol_df = pd.DataFrame({k: _ewma_vol(sub_rets[k]) for k in sub_rets})
    _SUB = (sub_rets, sub_w, vol_df)
    return _SUB


def _aggregate_all(sub_rets, sub_w, vol_df, keys, months):
    """Inverse-vol aggregation over a substrategy set (paper Sec. 3.2).

    Vectorised over months (numpy): for holding month m the weights
    a_s are set at end of m-1 -- equal weight over available
    substrategies during the first BURNIN_M months of the mode's
    history, inverse EWMA vol thereafter (a substrategy with no vol
    yet takes the cross-sectional median vol that month -- R4).
    Returns (portfolio monthly returns, currency weights by formation
    month). Currency weights: B[t] = sum_s A[t+1, s] * W[s, t, :].
    """
    keys = [k for k in keys if k in sub_rets]
    S = len(keys)
    T = len(months)
    R = pd.DataFrame({k: sub_rets[k] for k in keys}).reindex(months)
    Rn = R.to_numpy(dtype=float)  # T x S
    Vn = vol_df[keys].reindex(months).to_numpy(dtype=float)
    W = np.stack([sub_w[k].reindex(months).fillna(0.0).to_numpy() for k in keys])  # S x T x C
    has = ~np.isnan(Rn).all(axis=1)
    first = int(np.argmax(has)) if has.any() else None
    port = np.full(T, np.nan)
    A = np.zeros((T, S))
    for i in range(T):
        if first is None or i < first:
            continue
        row = Rn[i]
        avail = ~np.isnan(row)
        if not avail.any():
            continue
        age = i - first
        if age < BURNIN_M:
            a = np.where(avail, 1.0 / avail.sum(), 0.0)
        else:
            v = Vn[i - 1, avail].copy() if i > 0 else np.array([])
            med = np.nanmedian(v) if len(v) and not np.isnan(v).all() else np.nan
            if not np.isfinite(med) or med <= 0:
                a = np.where(avail, 1.0 / avail.sum(), 0.0)
            else:
                v = np.where(np.isnan(v) | (v <= 0), med, v)
                inv = 1.0 / v
                a = np.zeros(S)
                a[avail] = inv / inv.sum()
        A[i] = a
        port[i] = float(np.nansum(row * a))
    port_s = pd.Series(port, index=months)
    A_shift = np.vstack([A[1:], np.zeros((1, S))])
    Bmat = np.einsum("ts,stc->tc", A_shift, W)
    B = pd.DataFrame(Bmat, index=months, columns=CURR)
    return port_s, B


# ============================================================
# Algo
# ============================================================
@dataclass
class CountrymomResults:
    B: pd.DataFrame  # currency weights by formation month
    X: pd.DataFrame  # 1 + monthly excess returns (price relatives)
    equity: pd.Series  # cumulative wealth from $1
    monthly: pd.Series  # portfolio monthly returns
    n_ccy: pd.Series  # currencies in the book per holding month


class Countrymom(Algo):
    """Dahlquist & Hasseltoft (2020) country economic momentum, G10."""

    def __init__(self, mode="combo", **kwargs):
        super().__init__(min_history_months=63, **kwargs)
        if mode not in COUNTRYMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown Countrymom mode: {mode}")
        self.mode = mode
        self.cfg = COUNTRYMOM_MODE_REGISTRY[mode]

    @classmethod
    def from_registry(cls, mode, **kwargs):
        key = mode if mode in COUNTRYMOM_MODE_REGISTRY else mode.lower()
        if key not in COUNTRYMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown Countrymom mode: {mode}")
        return cls(mode=key, **kwargs)

    def run(self, price_df=None):
        panels = _get_panels()
        rx = panels["rx"]
        months = panels["months"]
        if self.cfg["kind"] == "carry":
            w = _rank_weights(panels["fd"])
            port = (w.shift(1) * rx).sum(axis=1, min_count=1)
            port = port.where(w.shift(1).abs().sum(axis=1) > 0)
            B = w
        else:
            sub_rets, sub_w, vol_df = _build_substrategies(panels)
            keys = [(i, l) for i in self.cfg["indices"] for l in self.cfg["lookbacks"]]
            port, B = _aggregate_all(sub_rets, sub_w, vol_df, keys, months)
        port = port.dropna()
        equity = (1.0 + port.fillna(0.0)).cumprod()
        X = (1.0 + rx).loc[equity.index]
        # Currencies in the book during holding month m = nonzero
        # weights formed at m-1 (B is formation-month indexed).
        applied = B.shift(1).reindex(equity.index)
        n_ccy = (applied.abs() > 0).sum(axis=1)
        return CountrymomResults(B=B, X=X, equity=equity, monthly=port, n_ccy=n_ccy)


__all__ = ["Countrymom", "COUNTRYMOM_MODE_REGISTRY", "CountrymomResults", "MODE_REGISTRY"]


# ============================================================
# Validation helpers
# ============================================================
def _stats(monthly):
    """CAGR / vol / Sharpe / MaxDD on a monthly return Series."""
    r = monthly.dropna()
    n = len(r)
    eq = (1.0 + r).cumprod()
    yrs = n / 12.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if n > 0 else float("nan")
    vol = float(r.std() * np.sqrt(12.0)) if n > 1 else float("nan")
    sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if n > 1 and r.std() > 0 else float("nan")
    maxdd = float((eq / eq.cummax() - 1.0).min()) if n > 0 else float("nan")
    return cagr, vol, sharpe, maxdd, r.index.min(), r.index.max(), n


def _ols_nw(y, X, lags=6):
    """OLS with Newey-West (Bartlett, `lags`) SEs. Returns
    (alpha, betas, alpha_t, beta_ts, r2). y, X: aligned Series/DataFrame.
    """
    import numpy as np

    df = pd.concat([y, X], axis=1).dropna()
    yv = df.iloc[:, 0].to_numpy(dtype=float)
    Xv = np.column_stack([np.ones(len(df)), df.iloc[:, 1:].to_numpy(dtype=float)])
    beta, *_ = np.linalg.lstsq(Xv, yv, rcond=None)
    resid = yv - Xv @ beta
    n, k = Xv.shape
    # Newey-West meat: lag-0 term plus Bartlett-weighted cross terms.
    meat = np.zeros((k, k))
    for lag in range(lags + 1):
        w = 1.0 - lag / (lags + 1.0)
        g = np.zeros((k, k))
        for t in range(lag, n):
            g += np.outer(Xv[t] * resid[t], Xv[t - lag] * resid[t - lag])
        meat += w * (g + g.T) if lag > 0 else g
    bread = np.linalg.inv(Xv.T @ Xv)
    cov = bread @ meat @ bread
    se = np.sqrt(np.maximum(np.diag(cov), 0))
    tstats = beta / np.where(se > 0, se, np.nan)
    ss_res = float((resid**2).sum())
    ss_tot = float(((yv - yv.mean()) ** 2).sum())
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    return beta, tstats, r2, n


def run_validation():
    """Headline validation: combo vs the paper's G10 Sharpe 0.55 and
    the carry-subsumption test (paper Tables 4/7). Prints + returns
    a dict of measured numbers."""
    res = {}
    for mode in COUNTRYMOM_MODE_REGISTRY:
        algo = Countrymom.from_registry(mode)
        out = algo.run()
        c, v, s, d, a, b, n = _stats(out.monthly)
        res[mode] = {
            "cagr": c,
            "vol": v,
            "sharpe": s,
            "maxdd": d,
            "start": str(a),
            "end": str(b),
            "n": n,
            "monthly": out.monthly,
        }
        print(f"{mode:9s}: CAGR={c:7.2%} vol={v:5.2%} Sharpe={s:5.2f} MaxDD={d:7.2%}  ({a} -> {b}, n={n})", flush=True)
    # Carry control: combo alpha vs carry; carry alpha before/after.
    combo = res["combo"]["monthly"]
    carry = res["carry"]["monthly"]
    beta, t, r2, n = _ols_nw(combo, carry.to_frame("carry"))
    alpha_ann = beta[0] * 12.0
    print(
        f"combo ~ carry: alpha={alpha_ann:.2%}/yr (t={t[0]:.2f}), "
        f"beta={beta[1]:.2f} (t={t[1]:.2f}), R2={r2:.3f}, n={n}",
        flush=True,
    )
    beta2, t2, r22, n2 = _ols_nw(carry, combo.to_frame("combo"))
    print(
        f"carry ~ combo: alpha={beta2[0] * 12.0:.2%}/yr (t={t2[0]:.2f}), "
        f"beta={beta2[1]:.2f} (t={t2[1]:.2f}), R2={r22:.3f}, n={n2}",
        flush=True,
    )
    # Paper-window slice (paper G10 runs 1976-2017; ours starts later).
    pw = combo[(combo.index >= pd.Period("1980-01", freq="M")) & (combo.index <= pd.Period("2017-03", freq="M"))]
    c, v, s, d, a, b, n = _stats(pw)
    print(f"combo 1980-01->2017-03 slice: CAGR={c:.2%} vol={v:.2%} Sharpe={s:.2f} MaxDD={d:.2%} (n={n})", flush=True)
    # Worst / best months of the combo.
    worst = combo.nsmallest(3)
    best = combo.nlargest(3)
    print("combo worst months:", {str(k): f"{v:.2%}" for k, v in worst.items()}, flush=True)
    print("combo best months:", {str(k): f"{v:.2%}" for k, v in best.items()}, flush=True)
    res["carry_alpha_combo"] = alpha_ann
    res["carry_alpha_after"] = beta2[0] * 12.0
    res["combo_pw_sharpe"] = s
    return res


def _diagnose_substrategies():
    """Per-substrategy Sharpe by lookback bucket + an equal-weighted
    combo (no inverse-vol) for comparison -- isolates signal vs
    aggregation. Paper Fig. 1: ALL substrategies positive Sharpe;
    long-term strongest."""
    panels = _get_panels()
    sub_rets, _, _ = _build_substrategies(panels)
    months = panels["months"]
    print("Substrategy Sharpe (annualised, full window) by bucket:", flush=True)
    for idx_name in ("act", "inf"):
        for lo, hi, tag in ((1, 12, "1-12m"), (13, 36, "13-36m"), (37, 60, "37-60m")):
            ss = []
            for l in range(lo, hi + 1):
                r = sub_rets[(idx_name, l)].dropna()
                if len(r) > 60 and r.std() > 0:
                    ss.append(r.mean() / r.std() * np.sqrt(12.0))
            ss = np.array(ss)
            print(
                f"  {idx_name} {tag}: mean Sharpe {ss.mean():.2f}, "
                f"min {ss.min():.2f}, max {ss.max():.2f}, "
                f"positive {int((ss > 0).sum())}/{len(ss)}",
                flush=True,
            )
    # Equal-weighted combo (all 120 substrategies, no vol weighting).
    keys = [(i, l) for i in ("act", "inf") for l in LOOKBACKS]
    R = pd.DataFrame({k: sub_rets[k] for k in keys})
    ew = R.mean(axis=1, skipna=True)
    ew = ew.where(R.notna().sum(axis=1) >= 1)
    c, v, s, d, a, b, n = _stats(ew.dropna())
    print(
        f"EW combo (no inv-vol): CAGR={c:.2%} vol={v:.2%} Sharpe={s:.2f} MaxDD={d:.2%} ({a} -> {b}, n={n})", flush=True
    )
    # Average cross-section size over time (currencies in the book).
    # (Restrict to the active window: the z index starts 1914, when
    # CAD/NZD CPI begin, so an unfiltered median is 0.)
    nccy = R.notna().sum(axis=1)
    nccy = nccy[nccy.index >= pd.Period("1971-02", freq="M")]
    print(
        f"substrategies live per month: median {int(nccy.median())}, min {int(nccy.min())}, max {int(nccy.max())}",
        flush=True,
    )
    return ew


# ============================================================
if __name__ == "__main__":
    print(
        "Dahlquist & Hasseltoft (2020): G10 economic momentum. "
        "Paper target: G10 combo Sharpe 0.55 (1976-2017); "
        "21-country combo 0.70. Ours: labeled G10 reconstruction, "
        "CIP forward proxy, gross of costs."
    )
    run_validation()
    _diagnose_substrategies()
