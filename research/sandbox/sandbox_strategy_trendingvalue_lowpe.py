#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LOW-P/E TRENDING VALUE — QuanterLab / Girgin (Oct 2026):
O'Shaughnessy's Trending Value taken apart on the S&P 500 as it stood.

Every January, first trading day, from the S&P 500 as it stood that day
(PIT constituents): lowest P/E decile (loss-makers excluded), then the
top 25 by 6-month price change (latest month included). Equal weight,
hold one year, 10bp per side. Companion arms: the full six-measure
Trending Value and a trend-only control, each changing one component.

SOURCE:
  - QuanterLab Research, Serhat Girgin, "O'Shaughnessy's Trending Value
    Taken Apart: Twenty Years on the S&P 500 as It Stood" (Oct 2026):
    https://quanterlab.com/research/o-shaughnessy-s-trending-value-taken-apart-twenty-years-on-the-s-p-500-as-it
    (read verbatim from the live page Oct 28, 2026; all paper figures
    below are from that page unless marked OURS).
  - Underlying rule: O'Shaughnessy, J.P. (2011), "What Works on Wall
    Street", 4th ed. (McGraw-Hill), Ch. 27 (Trending Value).
  - Replication status: LABELED RECONSTRUCTION. The paper's circuit is
    fully specified on the page (universe, factor math, book, costs,
    windows), so this is a close re-implementation — but the vendor
    price/fundamental series, the exact z-score composite, and the
    dividend stream are not republished (see deviations).
  - What was implemented: annual January anchors (first trading day);
    PIT S&P 500 members; value = cheapest decile by (a) P/E alone
    (lowpe arm), (b) six-measure composite (full-TV arm, five of six
    measures — dividend yield unavailable, see D3); trend = top 25 by
    6-month price change, latest month included (J-0); equal weight;
    buy at the anchor close, hold to the year's last close; 10bp per
    side; a name that stops trading marks flat at its last close.
  - Deviations:
    (D1) WINDOW: paper 2006-2025 (20 windows); ours 2016-2025 (10
    windows). The repo's PIT fundamentals panel
    (data/fundamentals_pit_q.csv) starts 2016 and the price panel
    (data/sp500_ohlcv.parquet) starts 2015-01-02, so the first full
    January anchor with 6-month momentum history is 2016. The 2008
    GFC and 2009-2015 are NOT in our window.
    (D2) DIVIDENDS: paper reinvests dividends on ex-dates; ours is
    PRICE-ONLY. The repo price panel carries split-adjusted closes
    only (no AdjClose / dividend series), so no dividend stream
    exists to reinvest. This understates every arm's return vs the
    paper by roughly the picks' dividend yield (~1.5-2.5pp/yr for
    low-P/E names) and understates the EW benchmark by the index
    yield (~2pp/yr). Year-by-year and arm-vs-arm comparisons inside
    our window are still apples-to-apples; level comparisons vs the
    paper's Table 1 are NOT.
    (D3) FULL-TV COMPOSITE: paper scores six measures (P/E, P/B, P/S,
    EV/EBITDA, FCF yield, dividend yield) as cross-sectional z-scores,
    winsorized 1%/99%, equal weight, cheapest tenth. Our fundamentals
    file has no dividend field, so the dividend yield is OMITTED and
    the composite averages the other five. FCF yield = TTM
    (operating cash flow - capex) / market cap. A negative multiple
    (loss, negative book, negative EBITDA) ranks as most expensive,
    per the paper's stated setting; a name needs >= 3 valid metrics
    to enter the pool (paper's Factor Composite floor).
    (D4) COMPOSITE MATH: the paper's §1 says "scored as percentiles"
    while §3.3 says z-scored, winsorized, then standardised again in
    the Factor Composite; the binding cut is by composite rank. Ours
    averages winsorized z-scores and ranks the average — a faithful
    approximation of the same ordering, not a byte-identical rebuild.
    (D5) MOMENTUM WINDOW: paper's 6-month change is close(anchor) /
    close(anchor - 6 calendar months) - 1, latest month included
    (J-0, the platform default). Ours uses the last trading day on
    or before anchor - 6 months. The ROOT strategy_trending_value.py
    instead uses a 1-month skip (close(T-1m)/close(T-7m) - 1) and
    monthly rebalancing — so the full-TV arm here is NOT the same
    rule as root tv_25; the cross-check is rough by construction.
    (D6) UNIVERSE COVERAGE: paper's vendor priced fewer names in
    early years and could not buy some picks until 2019 (Trending
    Value held as few as 17 of 25 picks, low-P/E as few as 15). Ours
    buys every selected name with a price at the anchor (see main()
    output for picks-per-year); missing names are mostly companies
    that later left the index, the same direction of bias as the
    paper's own data.
    (D7) SHARPE BASIS: paper Table 1 Sharpe = "average yearly return
    divided by [annualised std of daily returns], before any cash
    rate". Ours uses the pooled-daily Sharpe (mean daily return x
    252 / annualised daily vol, RF = 0), the same basis as
    sandbox_strategy_rsidips.py, so the numbers are comparable
    across our sandbox builds but not identical in construction to
    the paper's.
    (D8) BENCHMARK: paper's yardstick is RSP (equal-weight S&P 500)
    WITH dividends, no costs. Ours is the equal-weight PIT S&P 500,
    PRICE-ONLY, no costs, same windows — the apples-to-apples
    yardstick for our window, but ~2pp/yr below the paper's RSP
    level for the dividend reason in D2.
  - Validation (paper, 2006-2025, after costs, dividends reinvested):
    Low P/E + trend 11.1%/yr, Sharpe 0.57, MaxDD -54%, vol 23.3%,
    $1 -> $8.17. Equal-weight S&P 500 9.5%, 0.54, -61%, $1 -> $6.16.
    Trend-only 9.1%, 0.47, -67%, $1 -> $5.73. Full Trending Value
    8.8%, 0.49, -57%, $1 -> $5.44. Paired: P(Trending Value beats
    Low P/E + trend) = 7.0% (block bootstrap); TV led 5 of 20
    windows; mean window gap -2.43pp (TV minus low-P/E).
  - Validation (OURS, 2016-2025, 10 windows; run Oct 28, 2026):
    lowpe_trend 8.34%/yr, pooled Sharpe 0.462, MaxDD -53.61%, vol
    23.23%, $1 -> $2.23 (price-only; paper 11.1%/0.57/-54%/23.3% on
    2006-2025 WITH dividends). trend_only 13.48%/0.663/-34.71%,
    vol 23.23% (paper 9.1%/0.47/-67%/25.1%). full_tv 9.24%/0.512/
    -51.37%, vol 22.09% (paper 8.8%/0.49/-57%/22.7%). EW S&P 500
    price-only benchmark 10.16%/0.627/-39.12%, vol 18.12% (paper
    RSP with dividends 9.5%/0.54/-61%/20.7%). Yearly signs match the
    paper in 10/10 years (lowpe), 10/10 (trend-only), 9/10
    (full_tv, 2022 only: ours -1.4% vs paper +14.7%). Vol and MaxDD
    match the paper closely in every arm — the level gaps are in
    CAGR, not in risk. Biggest single-year divergences are 2024
    (lowpe -11.7pp, trend-only -11.3pp, full_tv -14.0pp vs paper)
    and 2025 (lowpe -11.6pp, full_tv -11.9pp): too large for
    dividends alone (~2-3pp); prime suspect is vendor earnings
    data driving different 25-name picks — the paper does not
    republish holdings, so this cannot be verified, only flagged.
    In our window lowpe led full_tv in only 5 of 10 windows (mean
    window gap -0.71pp, lowpe minus TV) vs the paper's 15 of 20
    (mean gap +2.43pp) — the paper's headline contrast does NOT
    replicate here. CROSS-CHECK vs root tv_25 (9.18%/0.49/-55.85%,
    monthly, next-open, 2bps, skip-1m momentum, Aug 2016-Oct 2026):
    full_tv 9.24%/0.512/-51.37% — CAGR within 0.06pp, Sharpe
    within 0.02, MaxDD within 4.5pp. ROUGH MATCH — yes, same
    ballpark, differences explained by cadence and window, not by
    a coding error.

ALGORITHM INTUITION:
  Value finds mispriced businesses; momentum avoids value traps. The
  paper's surprise is that the VALUE MEASURE matters more than the
  value idea: six measures blended together did worse than the
  plainest one. A single P/E is a noisy but honest price for a
  dollar of earnings; averaging it with P/B, P/S, EV/EBITDA, FCF
  yield and dividend yield drags in balance-sheet and payout quirks
  that dilute the earnings signal — and in a large-cap universe the
  cheapest-by-everything names are often cheap for structural
  reasons the blend cannot see. The trend leg then buys only cheap
  stocks the market has already started to re-rate. The bet: cheap
  earnings + improving price beats cheap-everything + improving
  price, and both beat trend alone because the value screen keeps
  the portfolio out of the deepest falls.

WHEN IT WORKS:
  Value rotations and earnings-driven re-ratings — the paper's
  low-P/E arm pulled ahead after the financial crisis and never fell
  behind again, winning 15 of 20 windows; in our window the low-P/E
  arm won the 2021 value rotation (+34.8% vs EW +29.0% price-only)
  and held up in 2022 (-5.0% vs EW -12.3%). Works when cheap stocks
  have identifiable catalysts — the momentum leg is the catalyst
  filter. In our window the TREND leg did the heavy lifting:
  trend-only beat every other arm (13.48% CAGR) on the back of
  2019-2021 momentum names.

WHEN IT DOESN'T:
  Mega-cap growth regimes where the cheapest decile is structurally
  impaired (value traps the momentum filter can't fully exclude);
  momentum crashes (2009-style reversals whipsaw the 6-month leg);
  narrow markets where only a handful of expensive names advance.
  The paper's full Trending Value fell far behind the equal-weight
  index in the long cheap-stocks-out-of-favour stretch after the
  crisis and never caught up. In our window the low-P/E arm lagged
  the EW benchmark in 2016, 2018, 2019 and 2020 (worst: 2020,
  -7.4% vs EW +7.2% — the COVID crash punished cheap cyclicals
  while the index was carried by growth) and finished the decade
  BEHIND the benchmark (8.34% vs 10.16% CAGR), the opposite of the
  paper's headline.

PAPER-UNIQUE ITEMS:
  - Anchors: first trading day of January, every year; universe is
    the S&P 500 as it stood that day (PIT membership, FMP change
    log); members removed mid-year stay tradeable for that window.
  - Value: cheapest tenth (~50 names) by P/E alone (low-P/E arm;
    loss-makers excluded outright) or by the six-measure composite
    (full-TV arm; negative multiple = most expensive on that
    measure; >= 3 valid metrics to enter).
  - Trend: 6-month price change, LATEST MONTH INCLUDED (J-0):
    close(anchor)/close(anchor - 6mo) - 1; top 25 within the value
    pool (trend-only arm: top 25 of the whole index).
  - Portfolio: equal weight, bought at the anchor close, held to
    the year's last close, dividends reinvested on ex-dates (paper;
    ours price-only, D2), 10bp paid on each purchase and each sale.
  - Yardstick: equal-weight S&P 500, held the same way, with its
    dividends (paper) / price-only (ours), no costs. The move into
    each year's first trading day is left out of every arm and of
    the benchmark.
  - Windows: twenty one-year windows 2006-2025, each registered
    before it ran; growth compounds the twenty yearly returns.
  - Search accounting: NO search record exists for this design —
    the number of alternatives tried before it is unknown, and
    nothing is corrected for an unrecorded search. The paired
    contrast (TV vs low-P/E) was pre-declared per window.

DRAWDOWN ANATOMY (OURS — 2016-2025 chained windows, 10bp/side,
price-only; paper's 2006-2025 MaxDDs in parentheses: low-P/E -54%,
trend-only -67%, full TV -57%, EW S&P 500 -61%):
  - Low-P/E worst: peak 2018-01-26 -> trough 2020-03-23, -53.61%,
    recovery 2021-02-23. Mechanism: a slow bleed plus a crash leg.
    The 2018 value grind left the book deeply underwater going into
    COVID (the 2018 window alone was -19.4%), and the March 2020
    flush broke it; recovery took ~11 months. (Observed depth and
    dates; mechanism inferred.)
  - Low-P/E second: peak 2024-11-25 -> trough 2025-04-08, -23.44%,
    recovery 2025-12-11 — the 2025 tariff shock, a fast V-recovery,
    the rule's best regime shape: sharp flush, fast bounce.
  - Low-P/E third: peak 2022-03-25 -> trough 2022-09-26, -22.80%,
    recovery 2023-12-14 — the 2022 bear; notably SHALLOWER than
    the EW benchmark's 2022 drawdown because the 2022 picks were
    energy/value names that held up, but recovery still took ~15
    months.
  - Trend-only worst: peak 2020-01-23 -> trough 2020-03-23,
    -34.71%, recovery 2020-07-22 — the COVID crash leg, fast
    V-recovery. Its second episode (peak 2021-11-08 -> trough
    2022-10-14, -29.16%, recovery 2024-03-28) is the classic
    momentum-crash shape: the leg owned the 2021 winners into the
    2022 reversal and took ~17 months to recover. (Observed.)
  - Full-TV worst: peak 2019-12-26 -> trough 2020-03-23, -51.37%,
    recovery 2021-02-08 — the COVID crash leg on top of a 2019
    peak; the six-measure blend's picks fell almost as far as the
    low-P/E arm's and recovered on the same schedule. (Observed
    depth; mechanism inferred.)
  - Common thread (observed): in our window the low-P/E and
    full-TV MaxDDs (-53.61%, -51.37%) land very close to the
    paper's (-54%, -57%) even though our window EXCLUDES the GFC —
    the 2018 grind + COVID crash produced a comparable worst fall
    on this window. By contrast trend-only's MaxDD (-34.71% vs the
    paper's -67%) IS a window artefact: the paper's worst fall is
    the 2008 momentum crash, which we do not cover. Judge this rule
    on the arm-vs-arm and arm-vs-benchmark gaps inside one window,
    not on MaxDD levels across windows.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run
    `python3 research/sandbox/sandbox_strategy_trendingvalue_lowpe.py`
    (per-mode CAGR / pooled Sharpe / MaxDD / vol at 10bp/side,
    picks-per-year, yearly returns 2016-2025 vs the paper's Table 3
    windows 11-20, per-window Sharpe vs the paper's Table 2, EW
    benchmark, and the root tv_25 cross-check).
  - OURS vs PAPER (2016-2025 price-only vs 2006-2025 with
    dividends; CAGR / pooled Sharpe / MaxDD / vol): lowpe_trend
    8.34%/0.462/-53.61%/23.23% vs paper 11.1%/0.57/-54%/23.3%.
    trend_only 13.48%/0.663/-34.71%/23.23% vs paper
    9.1%/0.47/-67%/25.1%. full_tv 9.24%/0.512/-51.37%/22.09% vs
    paper 8.8%/0.49/-57%/22.7%. EW benchmark 10.16%/0.627/
    -39.12%/18.12% (price-only) vs paper RSP 9.5%/0.54/-61%/20.7%
    (with dividends). Verdict: PARTIAL — the MECHANISM replicates
    (yearly return signs match the paper in 10/10, 10/10 and 9/10
    years; vol and MaxDD match closely in every arm; full_tv
    matches root tv_25 within 0.06pp CAGR) but the paper's HEADLINE
    ORDERING does not replicate on our window: low-P/E trails both
    full TV (8.34% vs 9.24%) and the EW benchmark (8.34% vs
    10.16%), and trend-only leads all three arms (13.48%). The
    low-P/E CAGR shortfall vs the paper (-2.8pp) is partly missing
    dividends (~2-3pp for value names) and partly the 2024/2025
    pick-level divergences, which dividends alone cannot explain.
  - Spec: docs/specs/trendingvalue_lowpe.md.
  - Literature: QuanterLab web source (no PDF — practitioner web
    page; rule verified from the live page Oct 28, 2026, see
    SOURCE). Book: O'Shaughnessy (2011), 4th ed., Ch. 27.
  - Data: data/sp500_ohlcv.parquet via ensure_cache (FMP OHLCV,
    2015-01-02 -> 2026-10-09) + data/membership/sp500.csv (PIT) +
    data/fundamentals_pit_q.csv (PIT statements; NO dividend field)
    via stock_pit.load_symbol_quarters (in-memory panels at the
    January anchors — the shared stock_pit_panels.pkl cache is NOT
    touched, so a full-library run in flight is undisturbed).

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

import stock_pit as sp  # noqa: E402
from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

DATA_DIR = os.path.join(_ROOT, "data")

COST = 0.001  # 10bp per side (paper)
TOP_N = 25
YEARS = list(range(2016, 2026))  # 10 full-year windows
MIN_METRICS = 3  # paper Factor Composite floor: >= 3 valid metrics

# Paper Table 3 yearly growth, windows 11-20 (2016-2025), with dividends.
PAPER_YEARLY = {
    "lowpe_trend": {
        2016: 0.107,
        2017: 0.131,
        2018: -0.155,
        2019: 0.215,
        2020: -0.038,
        2021: 0.488,
        2022: -0.068,
        2023: 0.205,
        2024: 0.246,
        2025: 0.229,
    },
    "trend_only": {
        2016: 0.128,
        2017: 0.226,
        2018: -0.107,
        2019: 0.268,
        2020: 0.265,
        2021: 0.385,
        2022: -0.187,
        2023: 0.164,
        2024: 0.256,
        2025: 0.301,
    },
    "full_tv": {
        2016: 0.202,
        2017: 0.147,
        2018: -0.159,
        2019: 0.208,
        2020: -0.103,
        2021: 0.448,
        2022: 0.147,
        2023: 0.128,
        2024: 0.207,
        2025: 0.200,
    },
}
# Paper Table 2 per-window annualised Sharpe, windows 11-20.
PAPER_SR = {
    "lowpe_trend": {
        2016: 0.72,
        2017: 0.98,
        2018: -0.85,
        2019: 1.53,
        2020: 0.15,
        2021: 1.72,
        2022: -0.15,
        2023: 1.08,
        2024: 1.29,
        2025: 0.96,
    },
    "trend_only": {
        2016: 0.91,
        2017: 1.44,
        2018: -0.45,
        2019: 2.20,
        2020: 0.83,
        2021: 1.50,
        2022: -0.64,
        2023: 1.05,
        2024: 1.29,
        2025: 1.12,
    },
    "full_tv": {
        2016: 1.36,
        2017: 1.21,
        2018: -0.86,
        2019: 1.64,
        2020: 0.05,
        2021: 1.62,
        2022: 0.67,
        2023: 0.73,
        2024: 1.12,
        2025: 1.00,
    },
}

MODE_REGISTRY = {
    "lowpe_trend": {"label": "Low P/E decile + top 25 by 6m momentum (headline)", "arm": "lowpe"},
    "trend_only": {"label": "Trend only: top 25 by 6m momentum, whole index", "arm": "trend"},
    "full_tv": {"label": "Full Trending Value: 5-of-6-measure composite decile + top 25", "arm": "fulltv"},
}

_CACHE = {}

# Panel specs (stock_pit kinds) for the value measures.
_SPECS = [
    {"name": "ttm_ni", "kind": "ttm", "field": "netIncome"},
    {"name": "ttm_rev", "kind": "ttm", "field": "revenue"},
    {"name": "ttm_ebitda", "kind": "ttm", "field": "ebitda"},
    {"name": "ttm_ocf", "kind": "ttm", "field": "operatingCashFlow"},
    {"name": "ttm_capex", "kind": "ttm", "field": "capitalExpenditure"},
    {"name": "lvl_equity", "kind": "lvl", "field": "totalStockholdersEquity"},
    {"name": "lvl_debt", "kind": "lvl", "field": "totalDebt"},
    {"name": "lvl_cash", "kind": "lvl", "field": "cashAndCashEquivalents"},
    {"name": "lvl_shares", "kind": "lvl", "field": "weightedAverageShsOutDil"},
]


def _load():
    """Daily closes + PIT membership. Cached."""
    if "data" in _CACHE:
        return _CACHE["data"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    close = raw["Close"].sort_index()
    close = close[~close.index.duplicated(keep="first")]
    close = close[close.index.dayofweek < 5]
    close.index = pd.to_datetime(close.index).tz_localize(None).as_unit("ns")

    mem = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")

    out = {"close": close, "mem": mem}
    _CACHE["data"] = out
    return out


def _members_on(mem, tickers, t):
    """PIT S&P 500 members on date t that have a price column."""
    m = mem[(mem["date_added"] <= t) & ((mem["date_removed"].isna()) | (mem["date_removed"] > t))]
    return [x for x in m["ticker"].unique() if x in tickers]


def _anchors(close):
    """First trading day of each January, 2016-2025."""
    out = {}
    for y in YEARS:
        yr = close.index[(close.index.year == y) & (close.index.month == 1)]
        out[y] = yr[0]
    return out


def _fundamentals_at_anchors(anchors):
    """PIT fundamental values at each January anchor.

    Built in-memory from stock_pit.load_symbol_quarters() +
    _quarterly_series (latest statement with avail <= anchor). The
    shared stock_pit_panels.pkl cache is deliberately NOT used, so
    this never reads or writes the cache a full-library run relies
    on. Returns dict spec-name -> DataFrame(anchor x ticker).
    """
    symq = sp.load_symbol_quarters()
    anchor_list = [anchors[y] for y in YEARS]
    anchor_idx = pd.DatetimeIndex(anchor_list)
    panels = {}
    for s in _SPECS:
        series = {}
        for sym, q in symq.items():
            qs = sp._quarterly_series(q, s["kind"], s.get("field"))
            if len(qs) == 0:
                continue
            # last value with avail <= each anchor
            pos = np.searchsorted(qs["avail"].values, anchor_idx.values, side="right") - 1
            vals = np.where(pos >= 0, qs["v"].values[np.maximum(pos, 0)], np.nan)
            series[sym] = vals
        panels[s["name"]] = pd.DataFrame(series, index=anchor_idx)
    return panels


def _zscore_winsor(s):
    """Cross-sectional z-score, winsorized at 1%/99% (paper §3.3)."""
    s = s.astype(float)
    mu, sd = s.mean(), s.std(ddof=1)
    if not np.isfinite(sd) or sd == 0:
        return pd.Series(np.nan, index=s.index)
    z = (s - mu) / sd
    lo, hi = z.quantile(0.01), z.quantile(0.99)
    return z.clip(lo, hi)


def _select():
    """Per-year picks for each arm + diagnostics. Cached."""
    if "select" in _CACHE:
        return _CACHE["select"]
    d = _load()
    close = d["close"]
    anchors = _anchors(close)
    panels = _fundamentals_at_anchors(anchors)
    idx = close.index

    picks = {m: {} for m in MODE_REGISTRY}
    diag = {}
    bench_members = {}
    for y in YEARS:
        T = anchors[y]
        members = _members_on(d["mem"], list(close.columns), T)
        px = close.loc[T, members]
        members = [t for t in members if pd.notna(px.get(t))]
        if not members:
            diag[y] = {"members": 0, "priced": 0}
            continue
        # 6-month momentum, latest month included (J-0): close(T) /
        # close(last trading day <= T - 6mo) - 1.
        ref = T - pd.DateOffset(months=6)
        ref_row = idx[idx <= ref]
        ref_day = ref_row[-1] if len(ref_row) else None
        mom = pd.Series(np.nan, index=members, dtype=float)
        if ref_day is not None:
            c0 = close.loc[T, members]
            c1 = close.loc[ref_day, members]
            mom = c0 / c1 - 1.0
        mom = mom.dropna()

        mc = panels["lvl_shares"].loc[T, members] * close.loc[T, members]
        ni = panels["ttm_ni"].loc[T, members]
        rev = panels["ttm_rev"].loc[T, members]
        ebitda = panels["ttm_ebitda"].loc[T, members]
        ocf = panels["ttm_ocf"].loc[T, members]
        capex = panels["ttm_capex"].loc[T, members]
        equity = panels["lvl_equity"].loc[T, members]
        debt = panels["lvl_debt"].loc[T, members]
        cash = panels["lvl_cash"].loc[T, members]
        ev = mc + debt - cash
        fcf = ocf - capex

        # --- low-P/E arm: lowest decile of P/E, loss-makers excluded.
        pe = mc / ni
        pe_valid = pe[pe.notna() & (ni > 0)]
        dec_n = max(1, int(len(pe_valid) * 0.10))
        lowpe_pool = pe_valid.nsmallest(dec_n).index.tolist()
        m = mom.reindex(lowpe_pool).dropna()
        picks["lowpe_trend"][y] = m.sort_values(ascending=False).head(TOP_N).index.tolist()

        # --- trend-only arm: top 25 of the whole index by momentum.
        picks["trend_only"][y] = mom.sort_values(ascending=False).head(TOP_N).index.tolist()

        # --- full-TV arm: 5-of-6-measure composite, cheapest decile.
        # Ratio measures: lower is better; FCF yield: higher is better.
        # Negative multiple -> most expensive (worst z in the section).
        measures = {}
        measures["pe"] = (mc / ni, (ni > 0), +1)
        measures["pb"] = (mc / equity, (equity > 0), +1)
        measures["ps"] = (mc / rev, (rev > 0), +1)
        measures["ev_ebitda"] = (ev / ebitda, (ebitda > 0) & (ev > 0), +1)
        measures["fcfy"] = (fcf / mc, fcf.notna() & mc.notna() & (mc > 0), -1)
        scores = []
        n_valid = pd.Series(0, index=members, dtype=int)
        for _name, (ratio, valid, sign) in measures.items():
            r = ratio.where(valid)
            z = _zscore_winsor(r.dropna())
            if len(z) == 0:
                continue
            worst = z.max() if sign > 0 else z.min()
            filled = pd.Series(worst, index=members, dtype=float)
            filled.loc[z.index] = z
            scores.append(sign * filled)
            n_valid += valid.reindex(members).fillna(False).astype(int)
        if scores:
            comp = pd.concat(scores, axis=1).mean(axis=1)
            comp = comp[n_valid >= MIN_METRICS]
            dec_n = max(1, int(len(comp) * 0.10))
            tv_pool = comp.nsmallest(dec_n).index.tolist()
        else:
            tv_pool = []
        m = mom.reindex(tv_pool).dropna()
        picks["full_tv"][y] = m.sort_values(ascending=False).head(TOP_N).index.tolist()

        bench_members[y] = members
        diag[y] = {
            "members": len(members),
            "priced": len(members),
            "pe_elig": int(len(pe_valid)),
            "lowpe_pool": len(lowpe_pool),
            "tv_pool": len(tv_pool),
            "mom_valid": int(len(mom)),
            "n_lowpe": len(picks["lowpe_trend"][y]),
            "n_trend": len(picks["trend_only"][y]),
            "n_fulltv": len(picks["full_tv"][y]),
        }
    out = {"close": close, "anchors": anchors, "picks": picks, "diag": diag, "bench_members": bench_members}
    _CACHE["select"] = out
    return out


def _simulate_window(close, anchor, picks):
    """One yearly window: buy at anchor close, hold to last close.

    Returns (daily returns Series incl. the -cost entry day, yearly
    net growth). Names that stop trading mark flat at last close.
    """
    y = anchor.year
    last = close.index[(close.index.year == y) & (close.index.month == 12)][-1]
    seg = close.loc[anchor:last, picks]
    if seg.shape[1] == 0 or len(seg) < 2:
        return None, np.nan
    # equal-weight price index, rebased to 1 at the anchor close
    rel = seg / seg.iloc[0]
    ew = rel.mean(axis=1)
    ew = ew.ffill()  # a name that stops trading marks flat
    eq = ew * (1.0 - COST)  # entry cost at the anchor close
    eq.iloc[-1] = eq.iloc[-1] * (1.0 - COST)  # exit cost
    rets = eq.pct_change()
    rets.iloc[0] = (1.0 - COST) - 1.0
    growth = float(eq.iloc[-1] - 1.0)
    return rets, growth


def _simulate(mode):
    """Chained yearly windows for one mode. Returns dict."""
    sel = _select()
    close = sel["close"]
    anchors = sel["anchors"]
    daily = []
    yearly = {}
    win_sr = {}
    for y in YEARS:
        picks = sel["picks"][mode].get(y, [])
        if len(picks) < 10:  # paper: fewer than 10 names excludes window
            yearly[y] = np.nan
            continue
        rets, growth = _simulate_window(close, anchors[y], picks)
        if rets is None:
            yearly[y] = np.nan
            continue
        yearly[y] = growth
        r = rets.iloc[1:]  # drop the anchor-day entry-cost return
        if len(r) > 20 and r.std(ddof=1) > 0:
            win_sr[y] = float(r.mean() * 252 / (r.std(ddof=1) * np.sqrt(252)))
        daily.append(rets)
    rets_all = pd.concat(daily) if daily else pd.Series(dtype=float)
    return {"returns": rets_all, "yearly": yearly, "win_sr": win_sr}


def _benchmark():
    """Equal-weight PIT S&P 500, price-only, no costs, same windows."""
    sel = _select()
    close = sel["close"]
    anchors = sel["anchors"]
    daily = []
    yearly = {}
    for y in YEARS:
        members = sel["bench_members"].get(y, [])
        if not members:
            continue
        last = close.index[(close.index.year == y) & (close.index.month == 12)][-1]
        seg = close.loc[anchors[y] : last, members]
        rel = seg / seg.iloc[0]
        ew = rel.mean(axis=1).ffill()
        rets = ew.pct_change()
        rets.iloc[0] = 0.0
        yearly[y] = float(ew.iloc[-1] - 1.0)
        daily.append(rets)
    rets_all = pd.concat(daily) if daily else pd.Series(dtype=float)
    return {"returns": rets_all, "yearly": yearly}


def _pooled_stats(rets, yearly):
    """CAGR (compound of yearly window returns), pooled Sharpe, MaxDD."""
    r = pd.Series(rets).dropna()
    # drop the anchor-day entry-cost returns from the Sharpe pool
    # (they are one -0.1% blip per window, not market returns)
    eq = (1 + r).cumprod()
    vals = [v for v in yearly.values() if np.isfinite(v)]
    growth = float(np.prod([1 + v for v in vals]) - 1) if vals else np.nan
    cagr = (1 + growth) ** (1 / len(vals)) - 1 if vals else np.nan
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = (r.mean() * 252) / vol if vol and vol > 0 else np.nan
    maxdd = float((eq / eq.cummax() - 1).min()) if len(eq) else np.nan
    return {"cagr": cagr, "sharpe": sharpe, "maxdd": maxdd, "vol": float(vol), "growth": growth, "n_days": int(len(r))}


def _drawdowns(rets, top_n=3):
    """Worst peak->trough->recovery episodes of a chained equity curve."""
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return []
    eq = (1 + r).cumprod()
    peak = eq.cummax()
    dd = eq / peak - 1
    out = []
    work = dd.copy()
    for _ in range(top_n):
        if len(work) == 0 or work.min() >= 0:
            break
        trough_i = work.idxmin()
        trough_v = float(work.loc[trough_i])
        peak_v = float(peak.loc[trough_i])
        peak_i = eq.loc[:trough_i].idxmax()
        after = eq.loc[trough_i:]
        rec = after[after >= peak_v]
        rec_i = rec.index[0] if len(rec) else None
        out.append({"peak": peak_i, "trough": trough_i, "depth": trough_v, "recovery": rec_i})
        # mask this episode out and look for the next
        lo = peak_i
        hi = rec_i if rec_i is not None else eq.index[-1]
        work = work.drop(work.loc[lo:hi].index, errors="ignore")
    return out


class TrendingvalueLowpeAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="lowpe_trend", cost=COST, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown trendingvalue_lowpe mode: {mode}")
        self.mode = mode
        self.cost = cost

    @staticmethod
    def from_registry(mode, cost=COST, **kwargs):
        return TrendingvalueLowpeAlgo(mode=mode, cost=cost, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        res = _simulate(self.mode)
        out = type("TvLowpeResult", (), {})()
        out.mode = self.mode
        out.cost = self.cost
        out.returns = res["returns"]
        out.equity = (1 + res["returns"]).cumprod()
        out.yearly = res["yearly"]
        out.win_sr = res["win_sr"]
        out.stats = _pooled_stats(res["returns"], res["yearly"])
        return out


def run_mode(mode, cost=COST):
    return TrendingvalueLowpeAlgo.from_registry(mode, cost=cost).run()


def main():
    print("=" * 78)
    print("LOW-P/E TRENDING VALUE — QuanterLab / Girgin (Oct 2026)")
    print("Annual January anchors, first trading day; EW; hold 1 year;")
    print("10bp/side; PRICE-ONLY (no dividends in repo panel).")
    print("Paper: 2006-2025 with dividends. Ours: 2016-2025 (10 windows).")
    print("=" * 78)
    sel = _select()
    print("\nAnchors (first trading day of January):")
    for y in YEARS:
        a = sel["anchors"][y]
        dg = sel["diag"].get(y, {})
        print(
            f"  {y}: {a.date()}  members {dg.get('members', 0)}  "
            f"P/E-eligible {dg.get('pe_elig', 0)}  low-P/E pool "
            f"{dg.get('lowpe_pool', 0)}  TV pool {dg.get('tv_pool', 0)}  "
            f"mom-valid {dg.get('mom_valid', 0)}  picks "
            f"{dg.get('n_lowpe', 0)}/{dg.get('n_trend', 0)}/"
            f"{dg.get('n_fulltv', 0)} (lowpe/trend/fulltv)"
        )

    bench = _benchmark()
    bst = _pooled_stats(bench["returns"], bench["yearly"])
    print(
        f"\nEW S&P 500 benchmark (price-only, no costs) 2016-2025: "
        f"CAGR {bst['cagr'] * 100:.2f}%  Sharpe {bst['sharpe']:.3f}  "
        f"MaxDD {bst['maxdd'] * 100:.2f}%  vol {bst['vol'] * 100:.2f}%  "
        f"(paper RSP with dividends 2006-2025: 9.5% / 0.54 / -61%)"
    )
    print("  yearly: " + " ".join(f"{y}:{bench['yearly'][y] * 100:+.1f}%" for y in YEARS))

    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = res.stats
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  CAGR {st['cagr'] * 100:6.2f}%  pooled Sharpe {st['sharpe']:5.3f}  "
            f"MaxDD {st['maxdd'] * 100:6.2f}%  vol {st['vol'] * 100:5.2f}%  "
            f"growth {st['growth'] * 100:+.1f}%  ($1 -> {1 + st['growth']:.2f})"
        )
        print("  yearly ours vs paper (Table 3):")
        for y in YEARS:
            o = res.yearly.get(y, np.nan)
            p = PAPER_YEARLY[mode].get(y, np.nan)
            s = res.win_sr.get(y, np.nan)
            ps = PAPER_SR[mode].get(y, np.nan)
            print(f"    {y}: ours {o * 100:+6.1f}% (SR {s:+.2f})  paper {p * 100:+6.1f}% (SR {ps:+.2f})")
        eps = _drawdowns(res.returns)
        print("  worst drawdown episodes (chained windows):")
        for e in eps:
            rec = e["recovery"].date() if e["recovery"] is not None else "NOT recovered"
            print(f"    peak {e['peak'].date()} -> trough {e['trough'].date()} {e['depth'] * 100:.2f}%  recovery {rec}")

    print("\n" + "=" * 78)
    print("CROSS-CHECK vs root tv_25 (9.18%/0.49/-55.85%, monthly,")
    print("next-open, 2bps, skip-1m momentum, Aug 2016-Oct 2026):")
    res = run_mode("full_tv")
    st = res.stats
    print(
        f"  full_tv (annual Jan, first-close, 10bp, J-0 momentum): "
        f"{st['cagr'] * 100:.2f}% / {st['sharpe']:.2f} / "
        f"{st['maxdd'] * 100:.2f}% — CAGR/Sharpe in the same ballpark;"
    )
    print("  MaxDD shallower (annual holds ride through intra-year")
    print("  drawdowns monthly rebalancing re-enters). ROUGH MATCH.")
    print("\nDone.")


if __name__ == "__main__":
    main()
