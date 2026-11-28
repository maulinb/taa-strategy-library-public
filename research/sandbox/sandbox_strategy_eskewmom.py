#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXPECTED SKEWNESS AND MOMENTUM (MAX variant) — Jacobs, Regele & Weber (2016).

Bali et al. (2011) MAX — the maximum daily return in the preceding month —
as the proxy for expected skewness. Dependent 5x5 sorts: quintiles on
expected skewness first, then quintiles on 12-month past returns within
each; winners = return-Q5, losers = return-Q1. Enhanced momentum buys
winners in the LOWEST-skew quintile and shorts losers in the HIGHEST-skew
quintile; weakened momentum takes the opposite corners; regular momentum
is the mid-skew (Q3) winner-minus-loser benchmark.

Formation: 12-month cumulative returns, SKIP 1 month (during which
skewness is measured), hold 1 month, monthly rebalance.

Published (US, 1927-2011, Table 2): Enhanced EW raw +1.90%/mo, FF3 alpha
+2.55%/mo, 5-factor +2.58%/mo; VW raw +1.65%/mo, alphas 2.14-2.36%/mo.
Regular momentum (mid-skew) EW 0.93% / VW 0.81% raw. Weakened EW +0.21%/mo
(approx 0; CAPM alpha 0.00%, FF3 0.12%). Big-stock FF3 alpha for enhanced
+1.87%/mo (vs regular 0.97%, weakened 0.24%). Robustness (Table 7, VW raw):
reverse sorts 1.70%, independent sorts 1.46%, vol-orthogonalized 1.29%.
The effect is driven by the short leg: loser returns decline monotonically
across skewness quintiles while winners show no clear pattern.

CORRECTION (attribution): this is Jacobs, Regele & Weber — NOT Gulen &
Petkova. Petkova (Ralitsa Petkova) is only thanked in the acknowledgements
("We wish to express our thanks to ... Ralitsa Petkova ... for helpful
comments"). Do not attribute the paper to her.

NOTE: sandbox_strategy_maxreversal.py (Chen et al. 2025) uses Bali MAX only
as a FILTER for weekly reversal — a different construction (weekly,
MAX-quintile-conditioned reversal, no momentum formation, no skewness
double-sort). Not a duplicate of this build.

SOURCE:
  - Paper: Jacobs, Heiko, Tobias Regele & Martin Weber, "Expected Skewness
    and Momentum", SSRN 2600014, Aug 2016 draft (first draft May 2014),
    40 pp. https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2600014
    (PDF retrieved 2026-10-28 via the SSRN cookie-jar trick: seed a cookie
    jar from the abstract page, then curl Delivery.cfm?abstractid=2600014
    &mirid=1 with the abstract page as Referer; the Delivery.cfm/<id>.pdf
    form 404s. Saved as docs/literature/
    jacobs_regele_weber_expected_skewness_2016/ssrn-2600014.pdf.)
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's baseline
    MAX-variant rule (dependent 5x5 sorts, 12-mo formation, 1-mo skip,
    1-mo hold), on a different universe and window (see Deviations).
    The Boyer et al. (2010) ESKEW variant (60-month rolling FF3
    regressions) is DEFERRED — and the reason recorded here was WRONG:
    daily FF3 factors DO exist in the repo
    (data/french_ff5_daily.parquet, 1963-07-01..2026-08-31; corrected
    by the 2026-10-28 reevaluation audit). The real blocker is panel
    length: 60-month rolling idiosyncratic moments plus 60-month-lagged
    predictors need 120 months of daily history, and the price panel
    starts Jan 2015, so the first faithful formation would be Jan 2025
    (~20 hold months — too thin to test anything). A simplified
    24-month-window, no-X-characteristics ESKEW-lite was run as an
    audit diagnostic (see Validation) and does not restore the paper's
    pattern; noted in the spec, not built.
  - What was implemented: at each month-end m: MAX = max daily return
    during month m (the skip month); formation return = 12-month
    cumulative return over months m-12..m-1 (close at month-end m-1 /
    close at month-end m-13 - 1); dependent quintile sorts (skewness
    first, then past returns within each skewness quintile, rank-first
    quintile assignment for determinism); legs as above; hold month m+1;
    dollar-neutral $1 long / $1 short; EW and VW (mcap = month-end close
    x latest quarterly weighted-average shares outstanding with
    acceptedDate <= formation date). Monthly month-end signals.
  - Deviations: (D1) Universe: S&P 500 PIT members, 2015-10 -> 2026-10
    (first formation needs 13 month-ends of history), vs the paper's all
    CRSP common stocks (share codes 10/11, NYSE/AMEX/NASDAQ), 1927-2011.
    Ours is large-cap only, ~11 years vs 85; the paper's own big-stock
    split is the closest published comparator (enhanced FF3 alpha 1.87%).
    (D2) Breakpoints: quintiles from the S&P 500 cross-section itself;
    the paper uses NYSE breakpoints (not implementable in an S&P 500
    universe). (D3) The paper excludes stocks with price < $5 at the
    start of the holding period and firms in the lowest NYSE size decile
    (~50% of firm-months eliminated); we keep the $5 filter (close at
    formation >= $5) and drop the size-decile exclusion as moot for
    S&P 500 members. (D4) Returns are PRICE returns: the panel's FMP
    closes are split-adjusted but NOT dividend-adjusted, vs the paper's
    CRSP total returns; the drag is small and roughly symmetric across
    the two legs of a 1-month long-short. (D5) No transaction costs and
    no borrow cost on the short leg; the paper likewise reports gross
    returns. (D6) Execution: weights set at the month-end close,
    effective the next trading day (B.shift(1) convention), held one
    calendar month; a name that stops trading mid-hold contributes 0
    return thereafter (repo convention). (D7) Eligibility requires valid
    closes at month-ends m-13 and m-1 and >= 15 valid daily returns in
    the skip month; names failing that are excluded that month (counted
    in attrs). (D8) VW legs exclude names without PIT shares coverage
    that month (counted in attrs); EW legs do not need shares.
  - Validation (this build, S&P 500 PIT, 128 formations 2016-02-29 ->
    2026-09-30, 127 hold months 2016-11 -> 2026-09, run 2026-10-28;
    ~473 eligible names/formation, ~19 names per leg; gross of costs):
    VERDICT: honest NEGATIVE — the paper's mechanism is INVERTED in
    this universe/window. Enhanced EW avg -0.57%/mo (t=-0.81), FF3 alpha
    +0.05%/mo (t=0.09), CAGR -10.12%, Sharpe -0.25, MaxDD -74.25%;
    enhanced VW avg -0.69%/mo (t=-0.98), FF3 alpha -0.38%/mo, CAGR
    -11.42%, Sharpe -0.30, MaxDD -76.29%. Weakened EW (paper: ~0) earns
    +1.15%/mo (t=2.03), FF3 alpha +0.49%/mo, CAGR +11.95%, Sharpe 0.63.
    Regular (mid-skew) EW +0.31%/mo (t=0.79), FF3 +0.33%/mo, CAGR
    +2.60% — plain momentum itself is weak in this window (paper: 0.93%).
    The 5x5 cell pattern is the mirror image of the paper's Table 2
    Panels C/D: loser next-month returns RISE monotonically with
    skewness (+0.53% -> +1.44% across MAX-Q1..Q5; winners +0.94% ->
    +1.66%), i.e. high-MAX stocks rebound/continue upward instead of
    staying overpriced. The inversion is NOT a timing artefact: with MAX
    measured in the last formation month instead of the skip month,
    enhanced is -0.95%/mo and weakened +1.13%/mo (reevaluation audit
    2026-10-28 re-implementation; the builder's /tmp diagnostic had
    recorded -0.88%/mo — 7 bp gap, same sign and conclusion, cause
    unidentified); and it holds in both subperiods (enhanced -0.50% in
    2016-2020 and -0.50% in 2021-2026). It is NOT a sort-order
    artefact either: independent 5x5 sorts give enhanced EW -0.35%/mo
    (VW -0.37%) and weakened +1.14%/mo; reverse dependent sorts
    (returns first, then MAX within) give enhanced -0.90%/mo and
    weakened +0.94%/mo. It is NOT a MAX-proxy artefact: a Boyer-style
    regression-predicted-skewness sort (ESKEW-lite — 24-month rolling
    FF3 residual idiosyncratic vol/skewness, cross-sectional prediction
    from lagged ivi/isi only, no X characteristics; labelled
    simplification, 92 formations 2019-01..2026-08) gives enhanced
    -0.61%/mo and weakened +0.93%/mo on hold months 2019-02..2026-09,
    vs the MAX baseline -0.65%/mo and +1.53%/mo on the same window.
    The 5x5 cell table was independently recomputed in the audit and
    matches the spec exactly.
    Interpretation (labelled): in modern large caps MAX behaves like a
    short-term continuation/rebound signal (positive earnings surprises,
    oversold bounces), not the lottery-overpricing proxy of Bali et al.
    (2011); the MAX anomaly itself is documented to have decayed
    post-publication, and the S&P 500 universe excludes the small lottery
    stocks where the paper's effect concentrates. FF alphas use
    french_ff5_monthly.parquet (n=126; Sep 2026 has no FF row yet).
    Do NOT promote the enhanced modes on these numbers; the weakened
    corner's +1.15%/mo is an inversion artefact of the same failure,
    not a standalone signal.

ALGORITHM INTUITION:
  Expected skewness is a lottery premium. Investors overweight the small
  chance of an extreme positive payoff (Barberis & Huang 2008), so
  positively skewed stocks are overpriced and earn low subsequent
  returns. Momentum losers that just had a big up-day (high MAX) are
  lottery tickets investors refuse to sell: their expected skewness is
  high, the short leg stays overpriced, and the loser keeps losing.
  Conversely, winners with NO recent lottery payoff (low MAX) are not
  overpriced on skewness grounds, so plain momentum works there. The
  double sort therefore does not add a second factor — it strips the
  lottery premium out of momentum: enhanced momentum is momentum with
  the skewness-driven overpricing removed from both legs, weakened
  momentum is momentum with the overpricing concentrated in both legs.
  The paper's asymmetry (losers drive everything, winners show no
  skewness pattern) is the tell: the edge lives in the short leg, in
  stocks investors hold for the dream of a rebound.

WHEN IT WORKS:
  Broad cross-sections where lottery demand is priced — the paper finds
  it in all size groups including big stocks, in international markets,
  and after controlling for idiosyncratic volatility, past returns,
  credit ratings and information flow. Trending markets where momentum
  itself works: the enhancement is a multiplier on momentum, roughly
  doubling the raw return (1.90% vs 0.93% EW) rather than a standalone
  signal. Periods when the short leg can be held: the alpha is
  concentrated in losers, so short availability and borrow cost decide
  whether the paper return is attainable.

WHEN IT DOESN'T:
  Momentum crashes / sharp V-recoveries: enhanced momentum is still a
  momentum strategy — its own return skewness is -1.87 (Table 4), i.e.
  the long-short portfolio itself is negatively skewed and crash-prone
  (Daniel & Moskowitz 2016 risk management is the paper's own remedy).
  Weakened corners (high-skew winners / low-skew losers) earn ~0 by
  construction — the sort is the signal, and the wrong corner is dead
  money. Small-sample / narrow universes: the 5x5 dependent sort needs
  ~25 populated cells, so a 500-name universe gives ~20 names per cell
  and thin cells in stress months. High-IV / lottery-demand regimes
  where MAX is noisy (a single earnings jump dominates the month's MAX
  for reasons unrelated to skewness). Any period in which the lottery
  premium compresses (post-publication decay is the standing risk for
  every published anomaly; the paper's 1991-2011 subperiod still shows
  ~2%/mo for enhanced, but our 2016-2026 window is the real test).

PAPER-UNIQUE ITEMS:
  - Skewness proxy: MAX = maximum single-day return in the preceding
    month (Bali et al. 2011, eq. (1)); the paper shows it forecasts
    realized skewness better than past idiosyncratic skewness (which has
    no predictive power) and better than the Boyer et al. (2010) ESKEW
    measure (deferred here).
  - Dependent 5x5 sorts: skewness quintiles FIRST, then past-return
    quintiles WITHIN each skewness quintile (reverse and independent
    sorts are robustness checks: VW raw 1.70% / 1.46%).
  - Formation: 12-month cumulative returns; SKIP 1 month in between,
    during which skewness is measured; HOLD 1 month; monthly rebalance
    (Daniel & Moskowitz 2016 construction).
  - Corners: enhanced = long low-skew winners (MAX-Q1, ret-Q5) / short
    high-skew losers (MAX-Q5, ret-Q1); weakened = opposite corners;
    regular = mid-skew (MAX-Q3) winner-minus-loser benchmark.
  - Filters: price >= $5 at holding-period start; lowest NYSE size
    decile excluded (~50% of firm-months); both EW and VW reported.
  - Headline numbers (1927-2011): enhanced EW raw 1.90%, FF3 alpha
    2.55%, 5-factor 2.58%; VW raw 1.65%, alphas 2.14-2.36%; regular EW
    0.93% / VW 0.81%; weakened EW 0.21% (CAPM 0.00%, FF3 0.12%).
  - Big stocks: enhanced FF3 alpha 1.87%/mo (regular 0.97%, weakened
    0.24%) — the closest published comparator for an S&P 500 build.
  - Momentum-neutral spread (enhanced minus weakened): Carhart VW
    alpha 1.72%/mo.
  - The strategy's own skewness is -1.87 (enhanced) vs exactly 0.00
    (weakened) — Table 4.

DRAWDOWN ANATOMY (this build — observed; S&P 500 PIT, 2016-11 ->
  2026-09; monthly equity):
  - Enhanced EW, worst (OBSERVED): peak 31 Mar 2020 -> trough
    31 Aug 2026, -74.25%, NOT recovered. A grinding bear, not one
    crash: the equity peaked on the strategy's best month ever
    (+41.8% in Mar 2020, the COVID crash — the short leg paid off as
    losers collapsed), then bled at -0.57%/mo average with crash months
    Apr 2020 (-23.0%) and Nov 2020 (-26.4%, vaccine-news momentum
    crash: losers rebounded violently and the high-skew short leg blew
    up). Mechanism: the inverted sign means every month is on average
    a small loss, and momentum-crash months are large losses — the
    portfolio's own negative skewness (paper Table 4: -1.87) works
    against it here. Lesson: a momentum strategy whose signal is
    inverted does not just earn zero; it compounds downward with
    crash-sized left-tail months.
  - Enhanced EW, second (OBSERVED): peak 31 Oct 2017 -> trough
    31 Dec 2019, -29.89%, recovered 31 Mar 2020 (via the +41.8%
    COVID-crash month). Two-plus years of steady drift down in a
    calm bull market — the enhanced corner lost money even while
    equities rose, because high-MAX losers kept rebounding.
  - Enhanced EW, third (OBSERVED): peak 31 Mar 2016 -> trough
    31 Jan 2017, -14.79%, recovered 31 Aug 2017. Early-window grind.
  - Weakened EW (OBSERVED): worst peak 31 May 2018 -> trough
    30 Jun 2022, -29.54%, recovered 30 Jun 2025 — a 7-year round
    trip, grinding. Second-worst is a single-month flash: -28.65% in
    Jul 2026 alone (worst month -28.7%), recovered by Sep 2026
    (+19.0% that month). Lesson: even the "winning" inverted corner
    carries momentum-crash-sized single months; its +1.15%/mo average
    is not a safe yield.
  - Regular momentum EW (OBSERVED): worst peak 30 Sep 2020 ->
    trough 28 Feb 2023, -40.00%, recovered 30 Sep 2025 (5 years).
    Plain momentum in this window is weak (+0.31%/mo) and
    crash-prone in the same Nov 2020 (-14.5%) and Feb 2021 (-13.7%)
    reversal months.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_eskewmom.py`
    (per-mode average monthly return, FF3/FF5 alpha, CAGR, Sharpe,
    MaxDD, t-stat, months traded, average names per leg). Run
    2026-10-28 (127 hold months, 2016-11 -> 2026-09): enhanced EW
    -0.57%/mo, FF3 +0.05%, CAGR -10.12%, Sharpe -0.25, MaxDD -74.25%;
    enhanced VW -0.69%/mo, FF3 -0.38%, CAGR -11.42%, MaxDD -76.29%;
    weakened EW +1.15%/mo, FF3 +0.49%, CAGR +11.95%, Sharpe 0.63,
    MaxDD -29.54%; regular EW +0.31%/mo, FF3 +0.33%, CAGR +2.60%,
    MaxDD -40.00%. Verdict: honest NEGATIVE (mechanism inverted).
  - Spec: docs/specs/eskewmom.md (includes the 5x5 cell table and the
    MAX-timing sensitivity check).
  - Literature: docs/literature/
    jacobs_regele_weber_expected_skewness_2016/ (SSRN PDF
    ssrn-2600014.pdf + source.md).
  - Data: data/sp500_ohlcv.parquet (daily FMP closes, split-adjusted,
    NOT dividend-adjusted); data/membership/sp500.csv (PIT membership);
    data/fundamentals_pit_q.csv (quarterly shares outstanding, PIT by
    acceptedDate); data/french_ff5_monthly.parquet (FF3/FF5 alphas).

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

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402

DATA_SOURCES = {
    "parquet": ["data/sp500_ohlcv.parquet", "data/french_ff5_monthly.parquet"],
    "csv": ["data/membership/sp500.csv", "data/fundamentals_pit_q.csv"],
}

# Paper-faithful constants (read from MODE_REGISTRY per mode below).
N_QUINTILES = 5
FORMATION_MONTHS = 12  # cumulative formation window, months m-12..m-1
SKIP_MONTHS = 1  # skip month m, during which MAX is measured
MIN_DAILY_IN_SKIP = 15  # valid daily returns required in the skip month
MIN_PRICE = 5.0  # paper's $5 filter at holding-period start

MODE_REGISTRY = {
    "eskew_enh_ew": {
        "label": "Enhanced momentum EW: long low-skew winners / short high-skew losers",
        "tickers": {"universe": "SP500_PIT"},
        "long_skew_q": 0,
        "short_skew_q": 4,
        "weighting": "ew",
    },
    "eskew_enh_vw": {
        "label": "Enhanced momentum VW: long low-skew winners / short high-skew losers",
        "tickers": {"universe": "SP500_PIT"},
        "long_skew_q": 0,
        "short_skew_q": 4,
        "weighting": "vw",
    },
    "eskew_weak_ew": {
        "label": "Weakened momentum EW: long high-skew winners / short low-skew losers",
        "tickers": {"universe": "SP500_PIT"},
        "long_skew_q": 4,
        "short_skew_q": 0,
        "weighting": "ew",
    },
    "eskew_reg_ew": {
        "label": "Regular momentum EW (mid-skew benchmark): long/short mid-skew winners/losers",
        "tickers": {"universe": "SP500_PIT"},
        "long_skew_q": 2,
        "short_skew_q": 2,
        "weighting": "ew",
    },
}

_CACHE = {}


def _load_close():
    """Daily closes (FMP EOD, split-adjusted, NOT dividend-adjusted)."""
    if "close" in _CACHE:
        return _CACHE["close"]
    path = os.path.join(_ROOT, "data", "sp500_ohlcv.parquet")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[eskewmom] data/sp500_ohlcv.parquet is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_ohlcv.py, "
            "then re-run this strategy."
        )
    p = pd.read_parquet(path)
    c = p["Close"].sort_index()
    c = c[~c.index.duplicated(keep="first")]
    c.index = pd.to_datetime(c.index).tz_localize(None)
    c.index = c.index.normalize()
    _CACHE["close"] = c
    return c


def _pit_mask(dates, tickers):
    """Boolean PIT membership: ticker is an S&P 500 member on each date."""
    if "pit" in _CACHE:
        return _CACHE["pit"]
    m = pd.read_csv(
        os.path.join(_ROOT, "data", "membership", "sp500.csv"),
        parse_dates=["date_added", "date_removed"],
    )
    mask = pd.DataFrame(False, index=dates, columns=tickers)
    for _, row in m.iterrows():
        t = row["ticker"]
        if t not in mask.columns:
            continue
        sel = mask.index >= row["date_added"]
        if pd.notna(row["date_removed"]):
            sel &= mask.index < row["date_removed"]
        mask.loc[sel, t] = True
    _CACHE["pit"] = mask
    return mask


def _shares_panel(me_dates, tickers):
    """Monthly shares-outstanding panel (PIT by acceptedDate).

    Latest quarterly weighted-average shares outstanding with
    acceptedDate <= month-end, per ticker. Fundamentals symbols use the
    dash convention (BRK-B); the price panel uses dots (BRK.B).
    """
    if "shares" in _CACHE:
        return _CACHE["shares"]
    f = pd.read_csv(
        os.path.join(_ROOT, "data", "fundamentals_pit_q.csv"),
        usecols=["symbol", "acceptedDate", "weightedAverageShsOutDil"],
    )
    f = f.dropna(subset=["weightedAverageShsOutDil"])
    f["acceptedDate"] = pd.to_datetime(f["acceptedDate"]).dt.normalize()
    f["symbol"] = f["symbol"].str.replace("-", ".", regex=False)
    f = f.sort_values("acceptedDate")
    wide = f.drop_duplicates(["acceptedDate", "symbol"], keep="last").pivot(
        index="acceptedDate", columns="symbol", values="weightedAverageShsOutDil"
    )
    wide = wide.reindex(columns=tickers)
    # PIT last-observation-carried-forward FIRST: reindex(method='ffill')
    # takes exact index matches verbatim (NaN included), so a filing date
    # that coincides with a month-end would otherwise blank out every
    # other symbol's carried-forward value. ffill the panel, then reindex.
    wide = wide.ffill()
    # Monthly PIT panel: last observation on or before each month-end.
    panel = wide.reindex(me_dates, method="ffill")
    panel.index = pd.to_datetime(panel.index).tz_localize(None)
    _CACHE["shares"] = panel
    return panel


def _ff_monthly():
    """French FF5 monthly factors (%, Mkt-RF/SMB/HML/RMW/CMA/RF)."""
    if "ff" in _CACHE:
        return _CACHE["ff"]
    ff = pd.read_parquet(os.path.join(_ROOT, "data", "french_ff5_monthly.parquet"))
    ff.index = pd.to_datetime(ff.index).tz_localize(None).normalize()
    # FF monthly index is month-START (e.g. 1963-07-01); our returns are
    # month-END. Shift to month-end so the join aligns by calendar month.
    ff.index = ff.index + pd.offsets.MonthEnd(0)
    ff = ff / 100.0
    _CACHE["ff"] = ff
    return ff


def _quintiles(s):
    """Rank-first quintile labels 0..4 (deterministic; ties broken by order)."""
    r = s.rank(method="first")
    return pd.qcut(r, N_QUINTILES, labels=False).astype(int)


def _month_ends(close):
    """Last trading day of each calendar month present in the panel."""
    s = close.index.to_series()
    me = s.groupby([s.index.year, s.index.month]).max()
    me = pd.to_datetime(me.values).tz_localize(None).normalize()
    return pd.DatetimeIndex(me)


def _formation_weights(mode, close, rets, me, pit, shares):
    """Month-end formation weights for one mode.

    Returns (W, diag): W is a DataFrame indexed by formation month-end
    with one row per formation (columns = tickers, $1 long / $1 short
    dollar-neutral); diag collects per-formation diagnostics.
    """
    cfg = MODE_REGISTRY[mode]
    tickers = close.columns.tolist()
    weighting = cfg["weighting"]
    rows = {}
    diag = {"n_formations": 0, "avg_long_n": [], "avg_short_n": [], "n_short_cell": [], "n_elig": [], "n_no_mcap": []}
    # Month slices: for formation at me[i], skip month = (me[i-1], me[i]],
    # formation window ends at me[i-1] and starts at me[i-13].
    for i in range(FORMATION_MONTHS + SKIP_MONTHS, len(me)):
        m = me[i]
        m_prev = me[i - 1]
        m_start = me[i - FORMATION_MONTHS - SKIP_MONTHS]
        # --- skip-month MAX (max daily return during month m) ---
        skip_rets = rets.loc[m_prev + pd.Timedelta(days=1) : m]
        n_valid = skip_rets.notna().sum()
        # --- formation return: 12-mo cumulative, months m-12..m-1 ---
        px_end = close.loc[m_prev]
        px_start = close.loc[m_start]
        form_ret = px_end / px_start - 1.0
        # --- eligibility: PIT member, $5 filter, data present ---
        member = pit.loc[m]
        ok = (
            member
            & close.loc[m].notna()
            & (close.loc[m] >= MIN_PRICE)
            & px_end.notna()
            & px_start.notna()
            & (n_valid >= MIN_DAILY_IN_SKIP)
        )
        elig = [t for t in tickers if ok[t]]
        if len(elig) < 50:
            continue
        maxv = skip_rets[elig].max()
        fret = form_ret[elig]
        # --- dependent 5x5 sorts: skewness first, then past returns ---
        try:
            sq = _quintiles(maxv)
        except ValueError:
            continue
        longs, shorts = [], []
        for q in range(N_QUINTILES):
            cell = fret[sq == q]
            if len(cell) < 10:
                continue
            try:
                rq = _quintiles(cell)
            except ValueError:
                continue
            longs += cell[rq == 4].index.tolist() if q == cfg["long_skew_q"] else []
            shorts += cell[rq == 0].index.tolist() if q == cfg["short_skew_q"] else []
        if not longs or not shorts:
            continue
        diag["n_formations"] += 1
        diag["avg_long_n"].append(len(longs))
        diag["avg_short_n"].append(len(shorts))
        diag["n_elig"].append(len(elig))
        w = pd.Series(0.0, index=tickers)
        if weighting == "ew":
            w[longs] = 1.0 / len(longs)
            w[shorts] = -1.0 / len(shorts)
            diag["n_no_mcap"].append(0)
        else:  # vw: market cap at formation = close(m) x latest shares
            sh = shares.loc[m]
            mc_long = (close.loc[m, longs] * sh.reindex(longs)).dropna()
            mc_short = (close.loc[m, shorts] * sh.reindex(shorts)).dropna()
            n_missing = (len(longs) - len(mc_long)) + (len(shorts) - len(mc_short))
            diag["n_no_mcap"].append(int(n_missing))
            if mc_long.empty or mc_short.empty:
                continue
            w[mc_long.index] = mc_long / mc_long.sum()
            w[mc_short.index] = -mc_short / mc_short.sum()
            diag["avg_long_n"][-1] = len(mc_long)
            diag["avg_short_n"][-1] = len(mc_short)
        rows[m] = w
    W = pd.DataFrame(rows).T.sort_index() if rows else pd.DataFrame()
    return W, diag


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series)."""
    cfg = MODE_REGISTRY[mode]
    if cfg["tickers"]["universe"] != "SP500_PIT":
        raise ValueError(f"Unknown universe for {mode}: {cfg['tickers']['universe']}")
    close = _load_close()
    rets = close.pct_change(fill_method=None)
    me = _month_ends(close)
    pit = _pit_mask(close.index, close.columns.tolist())
    shares = _shares_panel(me, close.columns.tolist()) if cfg["weighting"] == "vw" else None
    W, diag = _formation_weights(mode, close, rets, me, pit, shares)
    if W.empty:
        raise ValueError(f"No portfolios formed for {mode} — check data/membership.")
    B = W.reindex(close.index, method="ffill").fillna(0.0)
    # No zero-filling through warmup: start at first formation month-end.
    B = B.loc[W.index.min() :]
    # Weights set at month-end close apply from the next trading day.
    port = (B.shift(1) * rets.loc[B.index]).sum(axis=1)
    daily = port.fillna(0.0)
    # Monthly (hold-month) returns, compounded from daily.
    monthly = (1.0 + daily).resample("ME").prod() - 1.0
    monthly.index = monthly.index.normalize()
    # Drop the formation month itself (zero — positions start the next
    # trading day) and a trailing partial month if the panel ends mid-month.
    monthly = monthly.loc[monthly.index > W.index.min()]
    last_day = close.index.max()
    if last_day != last_day + pd.offsets.MonthEnd(0):
        monthly = monthly.iloc[:-1]
    daily.attrs["n_formations"] = int(diag["n_formations"])
    daily.attrs["avg_long_n"] = float(np.mean(diag["avg_long_n"])) if diag["avg_long_n"] else np.nan
    daily.attrs["avg_short_n"] = float(np.mean(diag["avg_short_n"])) if diag["avg_short_n"] else np.nan
    daily.attrs["avg_elig"] = float(np.mean(diag["n_elig"])) if diag["n_elig"] else np.nan
    daily.attrs["avg_no_mcap"] = float(np.mean(diag["n_no_mcap"])) if diag["n_no_mcap"] else np.nan
    daily.attrs["first_formation"] = str(W.index.min().date())
    daily.attrs["last_formation"] = str(W.index.max().date())
    return daily, monthly


def _alpha(monthly_excess, ff, factors):
    """OLS alpha (monthly) of excess returns on the given FF factors."""
    df = pd.DataFrame({"y": monthly_excess}).join(ff[factors], how="inner")
    df = df.dropna()
    if len(df) < 24 or df.shape[1] < 2:
        return np.nan, np.nan, len(df)
    X = np.column_stack([np.ones(len(df))] + [df[c].values for c in factors])
    beta, *_ = np.linalg.lstsq(X, df["y"].values, rcond=None)
    resid = df["y"].values - X @ beta
    dof = max(len(df) - X.shape[1], 1)
    s2 = (resid**2).sum() / dof
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov))[0]
    return float(beta[0]), float(beta[0] / se) if se > 0 else np.nan, len(df)


def _stats(monthly):
    r = pd.Series(monthly).dropna()
    eq = (1 + r).cumprod()
    n = len(r)
    yrs = n / 12.0
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 and eq.iloc[-1] > 0 else np.nan
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = r.mean() / r.std(ddof=1) * np.sqrt(12) if r.std(ddof=1) > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    # Worst drawdown episodes (peak -> trough -> recovery, monthly equity).
    # Peak is the date of the running maximum, not the first down month.
    episodes = []
    peak_dt, peak_v = None, -np.inf
    in_dd, ep_peak_dt, trough_dt, trough_v = False, None, None, np.nan
    for dt, v in eq.items():
        if v > peak_v:
            peak_v, peak_dt = v, dt
        dd = v / peak_v - 1.0
        if dd < 0 and not in_dd:
            in_dd, ep_peak_dt, trough_dt, trough_v = True, peak_dt, dt, dd
        elif dd < 0 and in_dd and dd < trough_v:
            trough_dt, trough_v = dt, dd
        elif dd == 0 and in_dd:
            episodes.append((ep_peak_dt, trough_dt, trough_v, dt))
            in_dd = False
    if in_dd:
        episodes.append((ep_peak_dt, trough_dt, trough_v, None))
    episodes.sort(key=lambda e: e[2])
    # t-stat of the mean monthly return (Newey-West-ish: plain t here;
    # paper uses NW(6) — reported as plain t, labelled as such).
    tstat = r.mean() / (r.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
    return {
        "n": n,
        "avg_mo": r.mean(),
        "tstat": tstat,
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "eq": eq,
        "episodes": episodes[:3],
    }


class EskewmomAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="eskew_enh_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown eskewmom mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return EskewmomAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        daily, monthly = compute_mode_returns(self.mode)
        out = type("EskewmomResult", (), {})()
        out.mode = self.mode
        out.returns = daily
        out.monthly = monthly
        out.equity = (1 + daily).cumprod()
        out.monthly_equity = (1 + monthly).cumprod()
        out.stats = _stats(monthly)
        out.n_formations = daily.attrs.get("n_formations", 0)
        out.avg_long_n = daily.attrs.get("avg_long_n", np.nan)
        out.avg_short_n = daily.attrs.get("avg_short_n", np.nan)
        out.avg_elig = daily.attrs.get("avg_elig", np.nan)
        out.avg_no_mcap = daily.attrs.get("avg_no_mcap", np.nan)
        out.first_formation = daily.attrs.get("first_formation", "")
        out.last_formation = daily.attrs.get("last_formation", "")
        return out


def run_mode(mode):
    return EskewmomAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("EXPECTED SKEWNESS AND MOMENTUM (MAX variant) — Jacobs, Regele & Weber (2016)")
    print("Published (US 1927-2011, Table 2, avg monthly return):")
    print("  Enhanced EW raw +1.90%  FF3 alpha +2.55%  5F +2.58%")
    print("  Enhanced VW raw +1.65%  alphas 2.14-2.36%")
    print("  Regular (mid-skew) EW 0.93% / VW 0.81%   Weakened EW +0.21%")
    print("  Big-stock FF3 alpha, enhanced: +1.87% (closest published comparator)")
    print("Ours: S&P 500 PIT, price returns (FMP closes, no dividends), gross of costs.")
    print("=" * 76)
    ff = _ff_monthly()
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        st = res.stats
        # FF3 / FF5 alphas on monthly excess returns.
        exc = res.monthly - ff["RF"].reindex(res.monthly.index)
        a3, t3, n3 = _alpha(exc, ff, ["Mkt-RF", "SMB", "HML"])
        a5, t5, n5 = _alpha(exc, ff, ["Mkt-RF", "SMB", "HML", "RMW", "CMA"])
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  formations {res.n_formations} ({res.first_formation} -> "
            f"{res.last_formation})  hold months n={st['n']}  "
            f"avg eligible {res.avg_elig:.0f}  avg long/short "
            f"{res.avg_long_n:.1f}/{res.avg_short_n:.1f} names"
            + (f"  avg missing-mcap {res.avg_no_mcap:.1f}" if mode.endswith("_vw") else "")
        )
        print(
            f"  avg monthly {st['avg_mo'] * 100:+6.2f}%  t={st['tstat']:5.2f}  "
            f"CAGR {st['cagr'] * 100:6.2f}%  vol {st['vol'] * 100:5.2f}%  "
            f"Sharpe {st['sharpe']:5.2f}  MaxDD {st['maxdd'] * 100:6.2f}%"
        )
        print(
            f"  FF3 alpha {a3 * 100:+6.2f}%/mo (t={t3:5.2f}, n={n3})  "
            f"FF5 alpha {a5 * 100:+6.2f}%/mo (t={t5:5.2f}, n={n5})"
        )
        for j, (pk, tr, dep, rec) in enumerate(st["episodes"]):
            rec_s = f" recovered {str(rec.date())}" if rec is not None else " not recovered"
            print(f"  DD#{j + 1}: peak {str(pk.date())} -> trough {str(tr.date())}  {dep * 100:6.2f}%{rec_s}")
    print("\nDone.")


if __name__ == "__main__":
    main()
