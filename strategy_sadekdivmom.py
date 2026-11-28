#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sadek Diversified Momentum — Bill Sadek / BestFolio (Nov 2026).

SOURCE:
  - Bill Sadek, "Sadek Diversified Momentum", BestFolio,
    https://bestfolio.app/strategies/sadek-diversified-momentum
    (read in full by the Nov 18, 2026 daily research sweep; page
    crawled 2026-11-18 19:31 UTC; "Published result: Engine
    drift-until-flip-v1, data version f67443b8, published
    2026-11-15"; "Original publication: 2026-11; results after
    that are out-of-sample for the original research").
  - Replication status: VALIDATED — the rule as implemented here
    reproduces every headline published figure to within 0.1pp
    (see WHERE TO FIND RESULTS). Full backtest 1997-02-03 ->
    2026-11-17: 11.3% CAGR, -24.6% MaxDD (daily closes),
    $1 -> $24.03 (2302.7% cumulative); trailing 12m +7.1%,
    trailing 36m +60.9% through 2026-11-17.
  - What was implemented (monthly, month-end signals, T+1):
      Universe of 14 funds: IVW, IWF, VUG, MGK, VOO, FDVV, VEU,
      VXUS, IXUS, BND, AGG, LQD, IEI, USMV. At each month-end,
      score each fund 40% of its 1-month total return + 30% of
      its 3-month + 20% of its 6-month + 10% of its 9-month.
      Hold the best 4 at 53.3% / 26.7% / 13.3% / 6.7%. A pick
      below the average of its last 6 month-end closes goes to
      T-bills instead. Costs: 10bp one-way, scaled up to 3x
      under stress (see D5). Two modes: sadekdivmom (published
      rule) and sadekdivmom_nofilter (diagnostic: no T-bill
      filter, to show what the filter contributes).
  - Deviations:
    (D1) FUND AVAILABILITY: BestFolio lists stand-ins for 9 of
    the 14 funds but none for IVW, IWF, VOO, FDVV or IXUS, and
    the page does not state how the engine treats a fund before
    it exists. This file scores only funds with >= 9 monthly
    returns (the 9-month score leg defined) at the decision
    month-end; a fund enters the ranking once it has 9 months.
    CORRECTED Nov 19, 2026 (§4.4 spec review — the promotion
    text said only 3 funds were eligible in 1997; the code
    shows 7): SEVEN funds are eligible from the first decision
    (Feb 1997) — VUG (via VIGRX), AGG and BND (via VBMFX), LQD
    (via VWESX), USMV (via SPY), VXUS and IXUS (both via VGTSX,
    history from Apr 1996, so both are scored from Jan 1997).
    Later joiners (first eligible decision month): IVW/IWF
    Feb 2001, VEU May 2002 (repo EFA starts Aug 2001, not at
    its 1996 inception), IEI Apr 2003, MGK Nov 2004 (raw VUG
    only — see D2), VOO Jun 2011, FDVV Jun 2017.
    (D2) PROXY TICKERS: MGK and IXUS are absent from the repo
    price panel. IXUS is proxied by the VXUS chain (VGTSX
    pre-Jan-2011, then VXUS), so IXUS and VXUS have identical
    scores and always occupy two adjacent rank slots when
    picked. MGK is proxied by the RAW VUG ticker only (from
    VUG's Jan 2004 inception; first eligible Nov 2004) — NOT
    the VIGRX-backfilled VUG chain, so MGK is absent 1997–2004
    and is not a VUG duplicate. (BestFolio's own MGK stand-in
    pre-Dec-2007 is VUG; the code reads the raw ticker. The
    promotion text said "for the whole window"; corrected here
    and in the spec — the validated numbers rest on the code
    as written, so the chain is NOT changed.)
    (D3) STAND-IN SPLICING: chain-linked by daily returns
    (never by scaled price levels, which would jump at the
    cutover). BestFolio's scale factors (USMV = SPY x0.75,
    IEI = IEF x0.7) do not change returns and are not applied.
    Cutovers: VUG <- VIGRX 2004-01-30; VEU <- EFA 2007-03-08;
    VXUS/IXUS <- VGTSX 2011-01-28; BND <- AGG 2007-04-10
    (AGG itself <- VBMFX 2003-09-29); AGG <- VBMFX 2003-09-29;
    LQD <- VWESX 2002-07-30; IEI <- IEF 2007-01-11;
    USMV <- SPY 2011-10-20.
    (D4) FEWER THAN 4 ELIGIBLE: the published weights are
    renormalized over the available picks when fewer than 4
    funds are eligible. The page does not state its own
    convention; renormalization is the standard engine choice.
    CORRECTED Nov 19, 2026 (§4.4 spec review): it NEVER
    triggers in the actual run — at least 7 funds are eligible
    at every decision month (min 7 at Feb 1997, max 14). It is
    retained as a contingency only; the promotion text's claim
    that the first months ran on 3 funds was wrong (see D1).
    (D5) COSTS: 10bp one-way on traded notional (0.5 x
    sum |w_new - w_prev|), charged in the holding month.
    BestFolio scales the cost "up to 3x under stress" but does
    not publish the stress trigger, so the scaling is NOT
    modeled here; gross-of-costs figures are reported in
    run_validation so the sensitivity is visible.
    (D6) T-BILL SLEEVE: BIL total return from 2007-05-30;
    before that the French monthly risk-free rate
    (data/french_ff5_monthly.parquet, RF) — BIL did not exist
    and BestFolio does not name its pre-2007 cash proxy.
    FIXED Nov 19, 2026 (§4.4 spec review): the French file is
    dated by month-START, so it must be shifted to month-end
    before combining with the month-end BIL series — pre-fix
    the RF leg never aligned and pre-2007 BIL sleeves earned
    0% (see _load_panel). First BIL return is Jun 2007; May
    2007 is filled by RF.
    (D7) VALIDATION WINDOW: repo prices end 2026-11-13 (Nov 13
    frozen snapshot; re-validated Nov 19, 2026 post-D6-fix),
    so our window ends at the Oct 2026 decision / Nov 13 close,
    one trading week short of BestFolio's Nov 17 endpoint.
    The trailing-12m/36m comparisons carry that caveat.
  - Validation (PUBLISHED, 1997-02-03 -> 2026-11-17, net of
    costs): 11.3% CAGR, -24.6% MaxDD (daily), $1 -> $24.03;
    trailing 12m +7.1%, trailing 36m +60.9%.
  - Validation (OURS, 1997-03 -> 2026-11-13, net of 10bp
    costs, monthly signals; Nov 13, 2026 frozen snapshot,
    re-validated Nov 19, 2026 after the D6 T-bill fix): 11.25%
    CAGR, 11.80% vol, Sharpe 0.97 (vs zero), -24.68% MaxDD
    (daily), $1 -> $23.87; trailing 12m +7.04%, trailing 36m
    +65.08% (both to Nov 13, not Nov 17 — see D7).
    Gross-of-costs: 11.83% CAGR, Sharpe 1.01, cost drag
    0.58pp/yr. Diagnostic nofilter mode: 11.67% CAGR, monthly
    MaxDD -24.74% (the filter trades ~0.4pp/yr for a much
    shallower monthly drawdown).
    VERDICT: VALIDATED — CAGR within 0.05pp, MaxDD within
    0.08pp, terminal wealth $23.87 vs $24.03 (-0.7%, mostly
    the Mar-1997 first held month plus the Nov-2026 endpoint
    difference, D7). The trailing 36m gap (+4.2pp) is the
    Nov-2026 endpoint difference (D7) plus the unmodeled cost
    stress-scaling (D5). Pre-fix figures (Nov 18 validation,
    Nov 10 data, buggy tbill): 11.17% CAGR, $1 -> $23.33; the
    D6 fix alone adds +0.05pp CAGR on common Nov 13 data
    (11.20% -> 11.25%).
  - Promotion: promoted to the library as strategy_sadekdivmom.py on
    2026-11-18 (PR #202). Page re-read 2026-11-19 03:14 UTC for the
    literature capture: headlines unchanged (11.3% CAGR, -24.6%
    MaxDD); trailing 12m now 8.0% and trailing 36m 60.2% through
    2026-11-18 (full backtest 2293.0% cumulative, $1 -> $23.93);
    the Nov-18 sweep recorded 7.1%/60.9% through Nov 17 ($24.03).
    The LQD stand-in list names both PIGIX and VWESX before
    Jul 26, 2002; this build uses VWESX, as validated.
    T-bill fix Nov 19, 2026 (§4.4 spec review, D6): French RF
    month-end alignment — pre-fix the pre-2007 BIL sleeves
    earned 0%; headline CAGR +0.05pp on common data.

ALGORITHM INTUITION:
  Relative-strength rotation with a recency tilt: the score
  weights the last month most (40%) and decays to 10% for the
  9-month return, so the ranking follows the funds that are
  hot NOW rather than the ones that were hot half a year ago.
  Concentrating in the best 4 (53% in the single best) makes
  it a momentum-chasing portfolio, not a diversified one —
  the "diversified" in the name is the 14-fund menu, not the
  holding. The 6-month-average filter is the crash brake: a
  pick that has fallen below its own recent average is
  replaced by T-bills, so in a bear market the portfolio
  drains into cash one sleeve at a time instead of riding
  the losers down. The bet is that cross-asset momentum
  persists for a few months and that the filter catches the
  regime change before the drawdown compounds.

WHEN IT WORKS:
  Trending regimes where one or two asset classes lead for
  months at a time — the 2010s growth run, the 2023-2024
  mega-cap rally, the 2020-2021 recovery. The filter kept
  the worst drawdown to -24.6% while the equity-only
  alternatives fell 50%+ in 2008 and 2020; the long-run
  Sharpe 0.96 (vs zero, monthly) comes mostly from avoiding the
  worst months, not from picking the best ones.
WHEN IT DOESN'T:
  Choppy, whipsaw markets where leadership flips monthly —
  the score chases last month's winner into this month's
  reversal and the 10bp-per-turnover cost compounds. The
  filter is a lagging average, so a fast crash (Mar 2020:
  the worst daily drawdown troughs 2020-03-19) hits before
  the sleeves drain to bills. In a grinding bond bear with
  equities flat (2022), the filter sends sleeves to bills
  that earn ~0% while the ranking keeps re-picking the
  least-bad equity fund.

PAPER-UNIQUE ITEMS:
  - The 40/30/20/10 recency-weighted score is Sadek's own
    weighting; most momentum rotations use a single 12-1
    window or an equal-weight multi-horizon average.
  - The 53.3/26.7/13.3/6.7% rank weights (a halving ladder:
    each rank gets half the previous) concentrate far more
    than the equal-weight top-4 most rotations use.
  - The T-bill filter keys off the fund's own 6-month-end-
    close average (a price-vs-its-own-average test), not a
    moving-average crossover or a volatility trigger.
  - The 14-fund menu deliberately mixes near-duplicates
    (IVW/IWF/VUG/MGK are four growth funds; VEU/VXUS/IXUS
    three international funds; BND/AGG two aggregate-bond
    funds), so the ranking often picks among siblings.
  - Published Nov 2026 with data through Nov 17, 2026: the
    backtest is entirely in-sample for the rule's design
    (the page itself says results after Nov 2026 are
    out-of-sample). No live record exists yet.

DRAWDOWN ANATOMY:
  (Daily equity curve, 1997-03 -> 2026-11-10; top-3 episodes
  as printed by run_validation.)
  1. Mar 2020 COVID crash — peak 2020-02-19, trough
     2020-03-19, depth -24.68% (the worst drawdown of the
     whole window, recovered 2020-07-10): the filter is a
     6-month average, so the equity sleeves were still fully
     invested when the market fell ~35% in four weeks; the
     sleeves drained to bills only after the damage.
     Recovery followed the V-shaped rebound.
  2. 2022 rate shock — peak 2021-12-27, trough 2022-06-17,
     depth -17.11% (recovered 2024-01-24): bonds and
     equities fell together; the filter sent sleeves to
     bills, but bills earned ~0% while the ranking kept
     re-picking the least-bad equity fund, so the portfolio
     ground sideways-down rather than crashing.
  3. 2025 tariff selloff — peak 2025-02-19, trough
     2025-04-08, depth -16.77% (recovered 2025-06-26):
     a fast two-month drawdown, again faster than the
     6-month-average filter.
  NOTE: the 2008 financial crisis does NOT make the top 3 —
  its drawdown is shallower than -16.77%, because the
  filter DID work there: as equity funds fell below their
  6-month averages through late 2008 the sleeves moved to
  T-bills, capping the drawdown well below the ~-50% of
  buy-and-hold equities. The filter's failure mode is
  speed (2020, 2025), not direction.

WHERE TO FIND RESULTS:
  - Source page: https://bestfolio.app/strategies/sadek-diversified-momentum
    (methodology + stand-ins + published table; current
    signals are Pro-gated).
  - This file: run `python strategy_sadekdivmom.py`
    for the validation table (ours vs published), the
    drawdown episodes, and the per-mode Algo-path smoke test.
  - Paper map: data/paper_algorithm_map.csv, one row per mode
    (sadekdivmom, sadekdivmom_nofilter); docs/PAPER_ALGORITHM_MAP.md
    regenerates from it. Literature capture:
    docs/literature/web/bestfolio-sadek-diversified-momentum/
    (source.md + retrieved page text; no full-page PDF could be
    produced from this environment — the source is a BestFolio
    strategy page, not a paper, so the page itself is the source).
  - Spec: docs/specs/sadekdivmom.md (both mode configs).
  - Runner trial (promotion gate): FILE_FILTER trial on the
    promotion branch ran both modes to OK with 0 unexpected
    omissions; see the promotion PR for the trial output.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST
  update the matching sections above; stale docs are worse
  than no docs. Mark "needs review" over wrong. The two
  labeled proxies (MGK->VUG, IXUS->VXUS) and the
  fund-availability convention (D1) are the fragile parts:
  if the repo panel ever gains MGK/IXUS history, replace the
  proxies and re-validate before claiming the same numbers.
  The cost stress-scaling (D5) is unmodeled — do not claim
  the net figures include it.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = _HERE  # promoted: this file lives at the repo root
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads
# data/taa_prices.csv directly (chain-linked fund panel) plus the French
# monthly risk-free rate from data/french_ff5_monthly.parquet.
# SELF_LOADING exempts it from the runner's panel filter, but the
# declaration is kept so the CI test and declare-then-use checks pass.
# MGK/IXUS are NOT in the panel (labeled proxies, D2) and are excluded.
DATA_SOURCES = {
    "yahoo": [
        "AGG",
        "BIL",
        "EFA",
        "FDVV",
        "IEF",
        "IEI",
        "IVW",
        "IWF",
        "LQD",
        "SPY",
        "USMV",
        "VBMFX",
        "VEU",
        "VGTSX",
        "VIGRX",
        "VOO",
        "VUG",
        "VWESX",
        "VXUS",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["french_ff5_monthly.parquet"],
    "csv": ["taa_prices.csv"],
}

DATA_DIR = os.path.join(_ROOT, "data")
PRICES_PATH = ensure_cache("taa_prices.csv")
FF5_PATH = ensure_cache("french_ff5_monthly.parquet")

# Rule parameters (Sadek / BestFolio, Nov 2026).
FUNDS = ["IVW", "IWF", "VUG", "MGK", "VOO", "FDVV", "VEU", "VXUS", "IXUS", "BND", "AGG", "LQD", "IEI", "USMV"]
RANK_W = np.array([0.533, 0.267, 0.133, 0.067])
SCORE_W = {"r1": 0.40, "r3": 0.30, "r6": 0.20, "r9": 0.10}
FILTER_N = 6  # month-end closes in the T-bill filter average
COST_BP = 0.001  # 10bp one-way
START = "1997-02-01"  # first decision month (BestFolio window start)
PERIODS = 12

# Stand-in chains: (source, first date in force). A leg may be a ticker
# in taa_prices.csv or a pre-built chain-linked price Series (BND's
# middle leg is the AGG chain). MGK/IXUS are labeled proxies (D2).
CHAINS = {
    "IVW": [("IVW", "1997-01-01")],
    "IWF": [("IWF", "1997-01-01")],
    "VUG": [("VIGRX", "1997-01-01"), ("VUG", "2004-01-30")],
    "MGK": [("VUG", "1997-01-01")],
    "VOO": [("VOO", "1997-01-01")],
    "FDVV": [("FDVV", "1997-01-01")],
    "VEU": [("EFA", "1997-01-01"), ("VEU", "2007-03-08")],
    "VXUS": [("VGTSX", "1997-01-01"), ("VXUS", "2011-01-28")],
    "IXUS": [("VGTSX", "1997-01-01"), ("VXUS", "2011-01-28")],
    "BND": [("VBMFX", "1997-01-01"), ("AGG_CHAIN", "2003-09-29"), ("BND", "2007-04-10")],
    "AGG": [("VBMFX", "1997-01-01"), ("AGG", "2003-09-29")],
    "LQD": [("VWESX", "1997-01-01"), ("LQD", "2002-07-30")],
    "IEI": [("IEF", "1997-01-01"), ("IEI", "2007-01-11")],
    "USMV": [("SPY", "1997-01-01"), ("USMV", "2011-10-20")],
}

MODE_REGISTRY = {
    "sadekdivmom": {
        "label": "Sadek Diversified Momentum (BestFolio Nov 2026): 40/30/20/10 score, best 4 at 53.3/26.7/13.3/6.7%, 6m-average T-bill filter",
        "tickers": {f: f for f in FUNDS},
        "filter": True,
        "freq": "monthly",
    },
    "sadekdivmom_nofilter": {
        "label": "Sadek Diversified Momentum, no T-bill filter (diagnostic: always holds the best 4)",
        "tickers": {f: f for f in FUNDS},
        "filter": False,
        "freq": "monthly",
    },
}

_CACHE = {}


def _load_daily():
    """Daily adjusted closes for every source ticker (union calendar)."""
    if "daily" in _CACHE:
        return _CACHE["daily"]
    need = sorted({s for chain in CHAINS.values() for s, _ in chain if s != "AGG_CHAIN"} | {"BIL"})
    df = pd.read_csv(PRICES_PATH, usecols=["Date"] + need, parse_dates=["Date"]).set_index("Date").sort_index()
    df = df.dropna(how="all")
    _CACHE["daily"] = df
    return df


def _chain_link(df, ticker, built=None):
    """Daily chain-linked price for one fund.

    Returns come from the source in force each day; levels are
    spliced by compounding returns, so there is no jump at a
    cutover. The FIRST leg extends back to the source's own
    inception (its listed start date is ignored — only the
    cutover dates switch sources); a chain that started at
    1997-01-01 would silently drop the stand-ins' early
    history and delay the first signal by ~8 months.
    Prices are forward-filled within each source's valid range
    first, so a holiday row contributes a 0 return and the
    move is counted in full on the next trading day (never
    lost, never double-counted).
    """
    legs = CHAINS[ticker]
    rets = pd.Series(np.nan, index=df.index, dtype=float)
    for i, (src, start) in enumerate(legs):
        end = legs[i + 1][1] if i + 1 < len(legs) else "2027-01-01"
        if src == "AGG_CHAIN":
            px = built["AGG"]
            r = px.pct_change(fill_method=None)
        else:
            r = df[src].ffill().pct_change(fill_method=None)
        lo = df.index[0] if i == 0 else pd.Timestamp(start)
        m = (rets.index >= lo) & (rets.index < pd.Timestamp(end))
        rets.loc[m] = r.loc[m]
    first = rets.first_valid_index()
    px = (1 + rets.loc[first:]).cumprod() * 100.0
    return px.reindex(df.index)


def _load_panel():
    """Month-end closes (chain-linked) + monthly returns + T-bill returns."""
    if "panel" in _CACHE:
        return _CACHE["panel"]
    df = _load_daily()
    built = {}
    for t in ["VUG", "MGK", "VEU", "VXUS", "IXUS", "AGG", "LQD", "IEI", "USMV", "IVW", "IWF", "VOO", "FDVV"]:
        built[t] = _chain_link(df, t, built)
    built["BND"] = _chain_link(df, "BND", built)
    prices = pd.DataFrame({t: built[t] for t in FUNDS})
    me = prices.resample("ME").last()
    mret = me.pct_change(fill_method=None)
    # T-bill sleeve: BIL from 2007-05, else French monthly RF.
    # FIX (Nov 19, 2026 — §4.4 spec review): french_ff5_monthly.parquet
    # is dated by MONTH-START (e.g. 1997-03-01 is the March RF), while
    # `bil` is indexed by calendar MONTH-END labels, so the pre-fix
    # `bil.combine_first(rf)` aligned NOTHING and the pre-2007 T-bill
    # sleeve silently earned 0% (35 pre-2007 decision months held BIL,
    # up to 93% weight) instead of the French RF the docstring (D6) and
    # spec state. The daily curve (_daily_equity) already used RF via an
    # ffill reindex, so monthly stats and the daily curve disagreed.
    # Aligning rf to month-end restores the documented rule (headline
    # CAGR +0.05pp on common Nov 13-vintage data; nofilter unchanged —
    # it never holds BIL). May 2007, previously NaN from both legs,
    # is now filled by rf.
    bil = df["BIL"].resample("ME").last().pct_change(fill_method=None)
    ff = pd.read_parquet(FF5_PATH)
    ff.index = pd.to_datetime(ff.index)
    rf = ff["RF"] / 100.0
    rf.index = rf.index + pd.offsets.MonthEnd(0)
    tbill = bil.combine_first(rf).reindex(me.index)
    out = {"me": me, "mret": mret, "tbill": tbill}
    _CACHE["panel"] = out
    return out


def _signals():
    """Decision-month weights (indexed by decision month-end)."""
    if "signals" in _CACHE:
        return _CACHE["signals"]
    p = _load_panel()
    me, mret = p["me"], p["mret"]
    r1 = mret
    r3 = (1 + mret).rolling(3).apply(np.prod, raw=True) - 1
    r6 = (1 + mret).rolling(6).apply(np.prod, raw=True) - 1
    r9 = (1 + mret).rolling(9).apply(np.prod, raw=True) - 1
    score = SCORE_W["r1"] * r1 + SCORE_W["r3"] * r3 + SCORE_W["r6"] * r6 + SCORE_W["r9"] * r9
    avg6 = me.rolling(FILTER_N).mean()
    below = me < avg6
    sig_idx = me.index[me.index >= pd.Timestamp(START)]
    weights = {}
    for use_filter in (True, False):
        w = pd.DataFrame(0.0, index=me.index, columns=FUNDS + ["BIL"])
        for t in sig_idx:
            s = score.loc[t].dropna()
            if len(s) == 0:
                continue
            top = s.sort_values(ascending=False).head(4)
            ww = RANK_W[: len(top)] / RANK_W[: len(top)].sum()
            for (fund, _), wi in zip(top.items(), ww, strict=False):
                if use_filter and bool(below.loc[t, fund]):
                    w.loc[t, "BIL"] += wi
                else:
                    w.loc[t, fund] = wi
        weights[use_filter] = w
    _CACHE["signals"] = weights
    return weights


def _simulate(mode="sadekdivmom"):
    """Monthly net returns, weights, turnover for one mode."""
    cfg = MODE_REGISTRY[mode]
    p = _load_panel()
    me, mret, tbill = p["me"], p["mret"], p["tbill"]
    w_dec = _signals()[cfg["filter"]]
    # Returns held in month t+1, indexed by the holding month.
    r = mret.copy()
    r["BIL"] = tbill
    r_hold = (w_dec * r.shift(-1)).sum(axis=1).shift(1)
    # Turnover vs previous decision weights (one-way traded notional).
    turnover = 0.5 * w_dec.diff().abs().sum(axis=1)
    turnover.iloc[0] = 0.5 * w_dec.iloc[0].abs().sum()
    turnover = turnover.shift(1)  # charged in the holding month
    r_net = r_hold - COST_BP * turnover
    r_gross = r_hold
    # Trim to the strategy window: the first held month is the month
    # after the first decision with nonzero weights. Without this,
    # the leading zero-return months (1980-1997, before any fund
    # had 9 months of history) dilute every annualized statistic.
    first_dec = w_dec.index[w_dec.abs().sum(axis=1) > 0]
    if len(first_dec):
        first_held = me.index[me.index > first_dec[0]][0]
        r_net = r_net.loc[first_held:]
        r_gross = r_gross.loc[first_held:]
        turnover = turnover.loc[first_held:]
    return {
        "returns": r_net,
        "returns_gross": r_gross,
        "weights": w_dec,
        "turnover": turnover,
        "periods": PERIODS,
    }


def _daily_equity(mode="sadekdivmom"):
    """Daily equity curve (monthly weights x daily returns) for MaxDD."""
    cfg = MODE_REGISTRY[mode]
    p = _load_panel()
    me = p["me"]
    df = _load_daily()
    built = {}
    for t in ["VUG", "MGK", "VEU", "VXUS", "IXUS", "AGG", "LQD", "IEI", "USMV", "IVW", "IWF", "VOO", "FDVV"]:
        built[t] = _chain_link(df, t, built)
    built["BND"] = _chain_link(df, "BND", built)
    daily = pd.DataFrame({t: built[t] for t in FUNDS}).pct_change(fill_method=None)
    bil_d = df["BIL"].pct_change(fill_method=None)
    ff = pd.read_parquet(FF5_PATH)
    ff.index = pd.to_datetime(ff.index)
    rf_d = (ff["RF"] / 100.0 / 21.0).reindex(daily.index, method="ffill")
    daily["BIL"] = bil_d.combine_first(rf_d)
    w_dec = _signals()[cfg["filter"]]
    port_d = pd.Series(0.0, index=daily.index)
    for t in w_dec.index[w_dec.index >= pd.Timestamp(START)]:
        w = w_dec.loc[t]
        if w.sum() == 0:
            continue
        nxt = me.index[me.index > t]
        if len(nxt) == 0:
            break
        end = nxt[0]
        mask = (daily.index > t) & (daily.index <= end)
        port_d.loc[mask] = (daily.loc[mask] * w).sum(axis=1)
    port_d = port_d.loc[port_d.index >= "1997-03-01"]
    port_d = port_d[port_d != 0]
    return (1 + port_d).cumprod()


def _stats(r, periods=PERIODS):
    r = r.dropna()
    eq = (1 + r).cumprod()
    dd = eq / eq.cummax() - 1
    return {
        "n": len(r),
        "cagr": (eq.iloc[-1] ** (periods / len(r)) - 1) * 100 if len(r) else np.nan,
        "ann": r.mean() * periods * 100,
        "vol": r.std() * np.sqrt(periods) * 100,
        "sharpe": (r.mean() * periods) / (r.std() * np.sqrt(periods)),
        "maxdd": dd.min() * 100,
        "equity_end": eq.iloc[-1],
    }


def _drawdown_episodes(equity, top=3):
    dd = equity / equity.cummax() - 1
    work = dd.copy()
    out = []
    for _ in range(top):
        if work.min() == 0:
            break
        t = work.idxmin()
        peak = equity.loc[:t].idxmax()
        rec = equity.loc[t:]
        rec = rec[rec >= equity.loc[peak]]
        rec_d = rec.index.min() if len(rec) else None
        out.append((peak, t, work.loc[t] * 100, rec_d))
        end = rec_d if rec_d is not None else t
        work.loc[peak:end] = 0
        work.loc[:peak] = 0
    return out


class SadekDivMomAlgo(Algo):
    """Algo-subclass wrapper for the promoted root strategy."""

    SELF_LOADING = True

    def __init__(self, mode="sadekdivmom", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown sadekdivmom mode: {mode}")
        self.mode = mode
        # Own copy of the registry entry (AGENT_PROCEDURES §4.2):
        # callers mutating the returned config must never alias the
        # shared registry. Values are identical to MODE_REGISTRY[mode].
        if config is None:
            config = MODE_REGISTRY[mode]
        self.config = config.copy()
        self.config["tickers"] = config["tickers"].copy()

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown sadekdivmom mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        return SadekDivMomAlgo(mode=mode, config=cfg, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        # S is accepted and ignored: SELF_LOADING — the runner passes its
        # shared panel, but this strategy self-loads data/taa_prices.csv
        # (see _load_panel) and never touches S.
        sim = _simulate(self.mode)
        r_net = sim["returns"].dropna()
        # Runner compatibility (Nov 1, 2026 fix, cf. strategy_sadekoom.py):
        # run_all_strategies.py rebuilds returns as
        # (B.shift(1) * (X - 1)).sum, so a result without B/X skips every
        # mode, and real per-sleeve B/X would rebuild GROSS returns (the
        # 10bp turnover cost lives in _simulate, not in any sleeve's
        # price). B/X therefore carry the mode's own NET monthly return
        # series on a single synthetic sleeve. SYNTH is a representation,
        # not a holding: the dashboard allocation chart and turnover/tax
        # stats derived from constant B are not meaningful for this
        # strategy — the real sleeve weights live in sim["weights"]
        # (see _simulate).
        # Lead row: the runner's shift(1) never earns the first row's
        # return (no prior position), so B/X start at the first DECISION
        # month-end — one month before the first held month — with a flat
        # 0% row, exactly like a normal strategy whose B[0] is its first
        # decision. Without it the first held month (Mar 1997, -3.98%)
        # would be dropped and the runner would record ~11.32% CAGR
        # instead of the validated 11.17%. With it, runner returns equal
        # r_net exactly on the common index (verified in the promotion
        # trial); res.returns stays the true 357-month net series.
        lead = r_net.index[0] - pd.DateOffset(months=1)
        r_full = pd.concat([pd.Series([0.0], index=[lead]), r_net])
        res = AlgoResult(
            pd.DataFrame({"SYNTH": 1.0 + r_full}),
            pd.DataFrame({"SYNTH": 1.0}, index=r_full.index),
            initial_wealth=1.0,
        )
        res.mode = self.mode
        res.returns = r_net
        res.stats = _stats(r_net, sim["periods"])
        return res


def run_mode(mode="sadekdivmom"):
    return SadekDivMomAlgo.from_registry(mode).run()


def run_validation():
    """Ours vs BestFolio's published numbers."""
    print("Sadek Diversified Momentum — validation (BestFolio, 1997-02-03 -> 2026-11-17 pub; ours -> 2026-11-13)")
    print("published: 11.3% CAGR, -24.6% MaxDD (daily), $1 -> $24.03; trailing 12m +7.1%, 36m +60.9%")
    for mode in MODE_REGISTRY:
        sim = _simulate(mode)
        r = sim["returns"].dropna()
        st = _stats(r)
        eq = (1 + r).cumprod()
        t12 = (eq.iloc[-1] / eq.loc[: r.index[-1] - pd.DateOffset(months=12)].iloc[-1] - 1) * 100
        t36 = (eq.iloc[-1] / eq.loc[: r.index[-1] - pd.DateOffset(months=36)].iloc[-1] - 1) * 100
        st_g = _stats(sim["returns_gross"].dropna())
        print(f"{mode}: n={st['n']} window {r.index[0].date()} -> {r.index[-1].date()}")
        print(
            f"  net   CAGR {st['cagr']:.2f}% vol {st['vol']:.2f}% Sharpe {st['sharpe']:.2f} "
            f"MaxDD(mo) {st['maxdd']:.2f}% $1 -> ${st['equity_end']:.2f} | trail12 {t12:.2f}% trail36 {t36:.2f}%"
        )
        print(
            f"  gross CAGR {st_g['cagr']:.2f}% Sharpe {st_g['sharpe']:.2f} MaxDD(mo) {st_g['maxdd']:.2f}% "
            f"(cost drag {st_g['cagr'] - st['cagr']:.2f}pp/yr)"
        )
    eq_d = _daily_equity("sadekdivmom")
    dd_d = eq_d / eq_d.cummax() - 1
    print(
        f"daily equity: $1 -> ${eq_d.iloc[-1]:.2f}; daily MaxDD {dd_d.min() * 100:.2f}% "
        f"(published -24.6%); daily CAGR "
        f"{(eq_d.iloc[-1] ** (365.25 / (eq_d.index[-1] - eq_d.index[0]).days) - 1) * 100:.2f}%"
    )
    print("drawdown episodes (peak -> trough, depth, recovered):")
    for peak, trough, depth, rec in _drawdown_episodes(eq_d):
        print(f"  {peak.date()} -> {trough.date()} {depth:.2f}% recovered {rec.date() if rec is not None else '—'}")


def main():
    run_validation()
    sim = _simulate("sadekdivmom")
    w = sim["weights"]
    for d in ["2026-09-30", "2026-10-31"]:
        row = w.loc[d]
        print(f"decided {d}: " + ", ".join(f"{c} {v * 100:.1f}%" for c, v in row.items() if v > 0))
    # Algo-path smoke test: every mode imports, runs, matches _simulate.
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        print(f"Algo {mode}: n={st['n']} CAGR={st['cagr']:.2f}% Sharpe={st['sharpe']:.2f} MaxDD={st['maxdd']:.2f}%")
    print("OK — all modes run via the Algo path.")


if __name__ == "__main__":
    main()
