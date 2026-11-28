#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cross-asset multiscale time-series momentum (xassetmultiscale).

Daily time-series momentum across 15 ETFs (equities, rates, commodities,
FX, crypto): signal = mean of the signs of 3/6/12-month returns, sized by
inverse trailing 60-day EWMA volatility, equal risk budget across live
assets, per-asset cap 25%, gross cap 3x, portfolio vol target 12%
(leverage scale clipped at 2x). Monthly rebalance; signals computed at
close t earn the return of t+1; 5bp costs per unit of turnover. Three
further signal modes ship in the same source file: single 252-day TSMOM,
200-day moving-average trend, 100-day Donchian breakout.

SOURCE:
  - karthikcyadav98, "Cross-asset trend following — backtest"
    (GitHub repo, updated Oct 26, 2026; commit
    fdb491e36d3372d15314134530663e2db75b712b).
    https://github.com/karthikcyadav98/trend-following-paper
    (README.md + trend/strategy.py + trend/backtest.py + trend/data.py
    + run.py + output/returns.csv + output/weights.csv — complete,
    no reconstruction).
    Surfaced via the community lane (GitHub quant-finance repos),
    Oct 26, 2026.
  - SCOUT CORRECTION (verified against the source, Oct 26, 2026):
    the scout brief described a 12-asset universe (SPY, QQQ, EFA, EEM,
    TLT, IEF, GLD, SLV, DBC, USO, BTC-USD, ETH-USD). The source's
    trend/data.py UNIVERSE has FIVE sleeves and 15 tickers — the scout
    list omits the whole FX sleeve (UUP, FXE, FXY). run.py calls
    data.load_prices() with no tickers argument, i.e. all_tickers(),
    so the published numbers are on the 15-asset universe. This build
    uses the 15-asset universe. Everything else in the scout brief
    checks out against trend/strategy.py + trend/backtest.py (see
    D1-D8 below).
  - The published rule (from trend/strategy.py + trend/backtest.py):
    * Universe: 15 ETFs — equity SPY, QQQ, EFA, EEM; rates TLT, IEF;
      commodity GLD, SLV, DBC, USO; FX UUP, FXE, FXY; crypto BTC-USD,
      ETH-USD. Daily adjusted closes (yfinance auto_adjust), start
      2005-01-01. Assets enter as their history begins (BTC 2014,
      ETH 2017) rather than being backfilled.
    * Signal (default "multiscale"): mean of sign(63/126/252-day
      returns) — values in {-1, -2/3, -1/3, 0, +1/3, +2/3, +1} while
      horizons are still warming up (the mean skips NaN, D2) or when
      a horizon return is exactly zero (sign(0) = 0 — QQQ 2020-10-30);
      {-1, -1/3, +1/3, +1} when all three horizons are live and
      non-zero. Values observed on this data are in the set above;
      +/-1/2 is possible in principle when exactly two horizons are
      live — it never occurs in the actual signal history.
      "tsmom": sign of the
      252-day return (Moskowitz/Ooi/Pedersen). "ma": +1 when price
      above its 200-day moving average, -1 below (fast=1). "breakout":
      Donchian 100-day: +1 at new highs, -1 at new lows, hold the
      last state in between.
    * Sizing: position = signal x (20% / trailing 60-day EWMA vol),
      divided by the live-asset count (equal risk budget), clipped to
      +/-25% per asset, gross exposure capped at 3x — clip/cap happen
      BEFORE the portfolio vol-target rescale, with no re-clip/re-cap
      after (final held weights can reach +/-0.50 per asset, 6x
      gross; see spec for the exact order).
    * Portfolio vol target: book rescaled so trailing realised vol
      tracks 12% (scale from the previous day's weights against
      trailing returns, 60-day EWMA; scale clipped at 2x).
    * Execution: signals computed at close t earn the return of t+1
      (single shift(1) in run_backtest). Rebalance monthly (last
      trading day of the month); hold the book in between. Costs:
      5bp per unit of turnover, charged the day after the turnover.
    * Statistics (trend/backtest.py performance_stats): Sharpe =
      CAGR / vol (runner-style), vol annualised with sqrt(252).
  - Published numbers (README.md, 2005-05 -> 2026-07, 5bp, monthly
    rebalance, multiscale):
    * Trend 10.8% CAGR / 12.5% vol / 0.86 Sharpe / -18.9% MaxDD /
      0.57 Calmar / 59.6% monthly win rate.
    * SPY 11.2% / 19.0% / 0.59 / -55.2% / 0.20 / 67.1%.
    * 60/40 8.5% / 11.0% / 0.78 / -31.4% / 0.27 / 68.6%.
    * Robustness: Sharpe 0.47-0.89 across all 24 signal/rebalance/
      cost combinations; positive in all 8 three-year subperiods;
      beats 100% of 200 random sign-flipped books with identical
      sizing and costs (real 0.86 vs random mean -0.18).
    * The repo ships its own output/returns.csv + output/weights.csv
      (multiscale, monthly, 5bp). Recomputing stats from the shipped
      returns.csv gives 10.76% / 12.54% / 0.858 / -18.85% / 59.6% —
      the published table to rounding. That file is the validation
      target for our port (see WHERE TO FIND RESULTS).
  - Author's own caveats (README "Read this before believing any of
    it"): in-sample — universe, date range and parameters chosen with
    hindsight; longest drawdown 784 days; 2023 lost 8.6%, 2012 lost
    9.4%; 40% of months lose money; ETFs are a proxy for futures
    (cheaper, deeper, different financing); 2008 and 2022 carry the
    record — strip those two years and the edge over 60/40 largely
    disappears. Lower return than SPY: the case is the drawdown
    (-19% vs -55%), a diversifier, not a replacement for equity beta.
  - What we implemented: a faithful port of trend/strategy.py +
    trend/backtest.py (same signals, EWMA vol, sizing, vol target,
    rebalance mask, shift(1), cost timing — see D1-D8). No rule was
    changed.
      D1 (data): repo data/taa_prices.csv (daily adjusted closes),
         15 tickers, filtered to >= 2005-01-01 (the source run.py
         default start). Snapped to the exchange calendar exactly as
         the source's data.py does: rows where any non-crypto ticker
         has data (crypto trades weekends; the source drops weekend
         rows so sqrt(252) annualisation stays valid), then ffill —
         never before inception (NaN stays NaN, so BTC enters 2014,
         ETH 2017, exactly as the source describes). AAPL's 2020 4:1
         split confirms taa_prices.csv is split-adjusted (pre-split
         price ~$121, not ~$499), matching yfinance auto_adjust.
      D2 (multiscale averaging): the source stacks the three horizon
         signals and takes groupby(level=0).mean() — pandas mean
         SKIPS NaN, so before the 252-day window is full the signal
         is the mean of whichever horizons are available (63-day
         first, ~2005-04). Ported exactly; this is why the first live
         date is 2005-05-02, not ~2006-01.
      D3 (vol target scale): scale = 12% / trailing realised vol of
         the previous day's DAILY (pre-rebalance-mask) target weights,
         clipped ABOVE at 2x only (no lower clip); inf/NaN replaced,
         ffilled, fillna(1.0) — ported exactly. Before the 60-day
         EWMA warmup the scale is 1.0.
      D4 (cost timing): costs = turnover x 5bp, charged the day
         AFTER the turnover (costs.shift(1)) — ported exactly.
      D5 (rebalance mask): last trading day of each month (period
         change vs the next row); target weights ffilled between
         rebalance dates — ported exactly.
      D6 (execution): held weights shift(1); the book traded at t
         earns t+1 — ported exactly. Warmup trimmed at the first
         date with non-zero effective weights.
      D7 (Sharpe convention): the source's Sharpe is CAGR/vol
         (runner-style), NOT mean/vol of excess returns. We report
         that as the headline Sharpe, matching the published table.
      D8 (modes): all four source signals ship as modes —
         xasset_multiscale (published default), xasset_tsmom,
         xasset_ma, xasset_breakout. No mode was tuned by us.
  - PROMOTION (Oct 26, 2026 — root file, Maulin's approval):
    runner encoding follows the qpetfmom / techrot_10bp precedent.
    The library runner recomputes returns as (B.shift(1) * (X - 1)).sum
    and has no per-day cost term, so returning the real per-name B/X
    would print the GROSS numbers in the runner and hide the modelled
    5bp turnover cost that the published table is net of. run()
    therefore returns the exact NET daily return series encoded as a
    single synthetic column with B = 1.0 (X = 1 + net daily return);
    the runner reproduces the standalone NET returns from day 2 onward
    (the level differs by the first day's entry return, dropped by the
    runner's shift — immaterial, disclosed). The real per-name
    decision weights are returned in .weights. Consequence, disclosed:
    the runner's tax stats and dashboard weights for this strategy
    are not meaningful (constant synthetic B) — use .weights for
    turnover/holding-period analysis. Panel contract: SELF_LOADING —
    the strategy ignores the runner's panel and loads
    data/taa_prices.csv via ensure_cache (registered builder
    data/pull_taa_prices.py); prepare_panel is the default.
  - Our numbers: see WHERE TO FIND RESULTS (filled by the validation
    run below).

ALGORITHM INTUITION:
  Time-series momentum says: hold what has been rising, short (or
  avoid) what has been falling — in every asset class, not just
  equities. Averaging three horizons (3/6/12 months) instead of
  picking one lookback avoids betting the strategy on whichever
  horizon happened to backtest best. Inverse-volatility sizing is
  what makes a cross-asset book coherent: without it a crude-oil
  position swamps a Treasury position and the portfolio is really a
  one-asset bet in a diversified costume. Dividing by the live-asset
  count gives each live asset the same risk budget, so BTC entering
  in 2014 does not suddenly dominate the book. The portfolio vol
  target then rescales the whole book toward 12% realised vol, so
  the strategy takes more risk when markets are calm and less when
  they are wild. The edge is not picking better trends — it is
  holding a diversified, risk-balanced basket of trends and letting
  the losers (2008, 2022) be shorted or avoided while the winners
  compound.

WHEN IT WORKS:
  Sustained, multi-asset trends: the 2008 crisis (short equities,
  long Treasuries/gold) and the 2022 rate shock (short bonds and
  equities, long commodities/FX) are where the record is made — the
  author says strip those two years and the edge over 60/40 largely
  disappears. Broad risk-on/risk-off regimes where most sleeves
  trend the same way at once, so the equal-risk-budget basket is
  several independent bets, not one. Calm markets where the vol
  target scales the book up toward 12% and the trend carry compounds.

WHEN IT DOESN'T:
  Choppy, range-bound markets where 3/6/12-month signals whipsaw:
  2012 lost 9.4%, 2023 lost 8.6% — the strategy grinds lower while
  trends keep reversing before the signal can catch them. Trendless
  years with no dominant regime: the author warns 40% of months lose
  money and there is no monthly-profit version of this. Longest
  drawdown 784 days (over two years underwater) — anyone who
  abandons the rules during those stretches gets the losses without
  the recovery. Single-asset shocks that hit one sleeve (e.g. a
  crypto crash) are cushioned by the risk budget but not eliminated.

PAPER-UNIQUE ITEMS:
  - The multiscale signal (mean of sign(63/126/252-day returns))
    with values in {-1, -1/3, +1/3, +1} when all three horizons are
    live and non-zero (0 and +/-2/3 also occur during the warmup,
    when the mean skips NaN, and on exact-zero horizon returns —
    sign(0) = 0, e.g. QQQ 2020-10-30 — see SOURCE D2) is the
    source's default and
    its stated defence against lookback cherry-picking; the library's
    other TSMOM files (strategy_tsmom.py, strategy_moskowitz.py) use
    a single 12-month lookback.
  - The sizing stack is the paper's: 20% asset vol target / trailing
    60-day EWMA vol, divided by live-asset count (equal risk budget),
    +/-25% per-asset clip, 3x gross cap, THEN a 12% portfolio vol
    target with the scale clipped at 2x. No other library file chains
    an asset-level vol target, a gross cap, and a portfolio-level vol
    target in one engine.
  - The 15-asset universe INCLUDING the FX sleeve (UUP, FXE, FXY)
    and crypto (BTC-USD, ETH-USD) with weekend-calendar snapping is
    unique in the library; the FX sleeve is long/short dollar, euro
    and yen trend exposure no other TAA file holds.
  - Costs are 5bp per unit of turnover charged the day after the
    trade — the source's own (rough) slippage model, disclosed as
    such, not modelled slippage.

DRAWDOWN ANATOMY:
  (All OBSERVED in our 2005-05 -> 2026-07 run, xasset_multiscale;
  daily equity. The author's disclosed facts match: longest drawdown
  784 days, 2023 -8.6%, 2012 -9.4%.)
  - Worst episode: peak 2022-10-14 -> trough 2024-01-17, -18.85%
    (460 days peak-to-trough, recovered 2024-07-10). Mechanism: the
    strategy MADE +23.0% in 2022 riding the rate-shock trends, then
    gave it back through 2023 (-8.6%) as those trends reversed and
    chopped — the multiscale signal stayed long the 2022 winners
    (long commodities/FX, short bonds) into the 2023 reversal, and
    the monthly rebalance plus slow 12-month leg was too slow to
    flip. The drawdown is a give-back of trend profits, not a crash
    loss. Lesson: the strategy's worst pain comes AFTER the big
    winning year, when trends die — the exact regime the author
    warns about. [observed]
  - Second episode: peak 2011-09-02 -> trough 2012-10-24, -17.68%
    (418 days, recovered 2013-10-14). The 2011-12 grind: equities
    chopped through the euro crisis while gold and Treasuries
    whipsawed; 2012 lost -9.4%. The signal kept flipping sleeves as
    each 3-month leg reversed. [observed]
  - Third episode: peak 2018-01-26 -> trough 2019-05-13, -16.21%
    (472 days, recovered 2020-03-23). The 2018 vol spike and the
    2019 chop: the vol target scaled the book down as realised vol
    rose, but the trend signals themselves were noise — long
    equities into Q4 2018, short into the 2019 recovery. [observed]
  - 2008 and 2022 were NOT drawdown episodes: 2008 returned +20.1%
    and 2022 +23.0% — the strategy was short equities/long duration
    and commodities through both sustained selloffs, exactly the
    "trend earns its keep" regime. [observed]
  - COVID (Feb-Mar 2020) was a +15.2% year: the book was already
    positioned for the risk-off move before the worst month.
    [observed]
  - Ablation evidence (same window, 2005-05 -> 2026-07): the
    multiscale default (10.76% / 0.859 / -18.85%) beats single-horizon
    tsmom (9.55% / 0.738 / -23.51%, longest DD 1072d) on every
    metric; the 200-day MA mode is close on return (11.02% /
    0.849) but deeper (-22.21%, longest DD 1247d); the Donchian
    breakout mode is weakest (8.52% / 0.686 / -22.79%, longest DD
    1402d). Averaging horizons buys drawdown compression, as the
    author claims. [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3 strategy_xassetmultiscale.py
  - Literature: docs/literature/web/xassetmultiscale-trend-following/
  - Spec: docs/specs/xassetmultiscale.md
  - Paper map: xassetmultiscale row in data/paper_algorithm_map.csv
  - CI test: tests/test_xassetmultiscale.py
  - Source repo (cloned read-only Oct 26, 2026, commit fdb491e):
    /tmp/trend-following-paper/ (README + trend/ + run.py +
    output/returns.csv + output/weights.csv)
  - Our numbers (run 2026-10-26; repo data/taa_prices.csv, daily
    adjusted closes, 15 tickers, start 2005-01-01):
      xasset_multiscale (published default), 2005-05 -> 2026-07
      (5346 trading days — the same day count as the author's
      shipped output/returns.csv):
        10.76% CAGR / 12.54% vol / 0.859 Sharpe (CAGR/vol) /
        -18.85% MaxDD / 0.57 Calmar / longest DD 784 days /
        59.6% monthly win rate / worst month -9.45% / 3 losing
        years of 22
        vs published 10.8% / 12.5% / 0.86 / -18.9% / 0.57 /
        784 days / 59.6% — EXACT to rounding on every figure.
        Day-by-day vs the author's shipped output/returns.csv:
        correlation 0.999998, mean abs daily-return difference
        3.8e-07, max abs difference 1.2e-03 (a single day — a
        data-vintage difference, immaterial). The 57 extra days in
        our run are Aug-Oct 2026, beyond the author's window end.
        Yearly: 2008 +20.1%, 2012 -9.4%, 2013 +26.1%, 2014 +24.5%,
        2017 +33.7%, 2020 +15.2%, 2022 +23.0%, 2023 -8.6%.
        FULL repo window (2005-05 -> 2026-10-21): 10.66% / 12.51% /
        0.852 / -18.85%.
        Benchmarks on the same published window (our data):
        SPY 11.21% / 19.02% / 0.589 / -55.19% (published 11.2% /
        19.0% / 0.59 / -55.2%); 60/40 8.53% / 10.95% / 0.779 /
        -31.39% (published 8.5% / 11.0% / 0.78 / -31.4%).
      xasset_tsmom (252d), 2005-05 -> 2026-07: 9.55% / 12.94% /
        0.738 / -23.51% / longest DD 1072d (first live 2006-02-01).
      xasset_ma (200d), 2005-05 -> 2026-07: 11.02% / 12.98% /
        0.849 / -22.21% / longest DD 1247d (first live 2005-11-01).
      xasset_breakout (100d Donchian), 2005-05 -> 2026-07: 8.52% /
        12.42% / 0.686 / -22.79% / longest DD 1402d
        (first live 2005-06-01).
    VERDICT: GENUINELY WORKS (verified replication). The multiscale
    mode reproduces the published table exactly on every figure and
    matches the author's own shipped daily returns to 0.999998
    correlation. The author's caveats stand verbatim: in-sample,
    2008 + 2022 carry the record, longest drawdown 784 days, and
    the case is drawdown (-19% vs -55%) not return (10.8% vs
    SPY 11.2%).
  - Runner validation (2026-10-26, FILE_FILTER run with gem4;
    30 runs, 0 omitted, exit 0; full window to 2026-10-26,
    runner calendar-year CAGR / CAGR-vol Sharpe):
      multiscale 10.59% / 0.846 / -18.85%; tsmom 9.30% / 0.721 /
      -23.51%; ma 10.87% / 0.838 / -22.21%; breakout 8.44% / 0.680 /
      -22.79%. MaxDD identical to standalone on all 4 modes; CAGR
      within 0.11pp (first-day return dropped by the runner's shift
      + calendar-year vs 252-day annualisation + 5 extra days of
      data). The synthetic B/X encoding reproduces the standalone
      NET returns from day 2 onward at 1.1e-16 (asserted in the CI
      test). Runner tax stats are NaN/not meaningful (synthetic B
      + TAA_SKIP_TAX_STATS=1 on the validation run) — disclosed in
      SOURCE above.
  - Promoted 2026-10-26 (Maulin's approval): commit 8272583
    (strategy + CI test + spec); paper-map row + this runner
    section in the follow-up commit.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401
from taa_common.metrics import perf_stats  # noqa: E402

# 15-asset universe from repo data/taa_prices.csv via ensure_cache
# (registered in data/ensure_cache.py -> builder data/pull_taa_prices.py).
# SELF_LOADING (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm ticker roles (one role per asset; the engine is
# order-invariant, so the role order below is the canonical column order).
ROLE_ORDER = [
    "us_large",
    "us_growth",
    "intl_dev",
    "emerging",
    "long_treasury",
    "int_treasury",
    "gold",
    "silver",
    "commodities",
    "oil",
    "dollar",
    "euro",
    "yen",
    "bitcoin",
    "ethereum",
]
XASSET_TICKERS = {
    "us_large": "SPY",
    "us_growth": "QQQ",
    "intl_dev": "EFA",
    "emerging": "EEM",
    "long_treasury": "TLT",
    "int_treasury": "IEF",
    "gold": "GLD",
    "silver": "SLV",
    "commodities": "DBC",
    "oil": "USO",
    "dollar": "UUP",
    "euro": "FXE",
    "yen": "FXY",
    "bitcoin": "BTC-USD",
    "ethereum": "ETH-USD",
}

# ============================================================
# XASSETMULTISCALE MODE REGISTRY
# ============================================================
XASSET_MODE_REGISTRY = {
    "xasset_multiscale": {
        "label": "Multiscale TSMOM (mean of sign 63/126/252d), published default",
        "signal": "multiscale",
        "tickers": dict(XASSET_TICKERS),
    },
    "xasset_tsmom": {
        "label": "Single-horizon TSMOM (sign of 252-day return)",
        "signal": "tsmom",
        "tickers": dict(XASSET_TICKERS),
    },
    "xasset_ma": {
        "label": "200-day moving-average trend (price vs 200d MA)",
        "signal": "ma",
        "tickers": dict(XASSET_TICKERS),
    },
    "xasset_breakout": {
        "label": "100-day Donchian breakout (new highs/lows, hold between)",
        "signal": "breakout",
        "tickers": dict(XASSET_TICKERS),
    },
}
MODE_REGISTRY = XASSET_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"XassetMultiscale": ["xasset_multiscale", "xasset_tsmom", "xasset_ma", "xasset_breakout"]}

TICKERS = [
    "SPY",
    "QQQ",
    "EFA",
    "EEM",
    "TLT",
    "IEF",
    "GLD",
    "SLV",
    "DBC",
    "USO",
    "UUP",
    "FXE",
    "FXY",
    "BTC-USD",
    "ETH-USD",
]
CRYPTO = ["BTC-USD", "ETH-USD"]
NON_CRYPTO = [t for t in TICKERS if t not in CRYPTO]

# Source defaults (trend/backtest.py Config).
ASSET_VOL_TARGET = 0.20
PORTFOLIO_VOL_TARGET = 0.12
VOL_HALFLIFE = 60
MAX_LEVERAGE = 3.0
MAX_WEIGHT = 0.25
COST_BPS = 5.0
START = "2005-01-01"

_REPO = REPO_ROOT
_PRICES = os.path.join(_REPO, "data", "taa_prices.csv")


def _load_prices(tickers=None) -> pd.DataFrame:
    """Repo daily adjusted closes (D1), 15 tickers, >= 2005-01-01,
    snapped to the exchange calendar (rows where any non-crypto ticker
    has data) and ffilled — never before inception."""
    _path = ensure_cache("taa_prices.csv")
    if not os.path.exists(_path):
        raise FileNotFoundError("xassetmultiscale: repo price cache missing: %s" % _path)
    px = pd.read_csv(_path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    cols = list(tickers) if tickers is not None else list(TICKERS)
    px = px[cols].sort_index()
    px = px[px.index >= pd.Timestamp(START)]
    # Exchange calendar: drop weekend rows (crypto-only rows).
    calendar = px.index[px[NON_CRYPTO].notna().any(axis=1)]
    px = px.reindex(calendar)
    return px.ffill()


def _daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    return prices.pct_change(fill_method=None)


# ------------------------------------------------------------------
# Signals (faithful port of trend/strategy.py)
# ------------------------------------------------------------------


def _signal_tsmom(prices: pd.DataFrame, lookback: int = 252) -> pd.DataFrame:
    past = prices.pct_change(lookback, fill_method=None)
    return np.sign(past).where(past.notna())


def _signal_ma(prices: pd.DataFrame, fast: int = 1, slow: int = 200) -> pd.DataFrame:
    fast_ma = prices.rolling(fast, min_periods=fast).mean()
    slow_ma = prices.rolling(slow, min_periods=slow).mean()
    diff = fast_ma - slow_ma
    return np.sign(diff).where(diff.notna())


def _signal_breakout(prices: pd.DataFrame, lookback: int = 100) -> pd.DataFrame:
    high = prices.rolling(lookback, min_periods=lookback).max()
    low = prices.rolling(lookback, min_periods=lookback).min()
    raw = pd.DataFrame(np.nan, index=prices.index, columns=prices.columns)
    raw[prices >= high] = 1.0
    raw[prices <= low] = -1.0
    return raw.ffill().where(high.notna())


def _signal_multiscale(prices: pd.DataFrame, lookbacks=(63, 126, 252)) -> pd.DataFrame:
    # D2: mean skips NaN, so early dates average whichever horizons
    # are available (63-day first).
    signals = [_signal_tsmom(prices, lb) for lb in lookbacks]
    stacked = pd.concat(signals).groupby(level=0).mean()
    return stacked.reindex(prices.index)


_SIGNALS = {
    "tsmom": _signal_tsmom,
    "ma": _signal_ma,
    "breakout": _signal_breakout,
    "multiscale": _signal_multiscale,
}


# ------------------------------------------------------------------
# Sizing (faithful port of trend/strategy.py)
# ------------------------------------------------------------------


def _ex_ante_vol(returns: pd.DataFrame, halflife: int = 60) -> pd.DataFrame:
    vol = returns.ewm(halflife=halflife, min_periods=halflife).std()
    return vol * np.sqrt(252)


def _target_weights(
    signals: pd.DataFrame,
    vol: pd.DataFrame,
    asset_vol_target: float = ASSET_VOL_TARGET,
    max_leverage: float = MAX_LEVERAGE,
    max_weight: float = MAX_WEIGHT,
) -> pd.DataFrame:
    tradeable = signals.notna() & vol.notna() & (vol > 0)
    scaled = signals * (asset_vol_target / vol)
    scaled = scaled.where(tradeable, 0.0)
    n_active = tradeable.sum(axis=1).replace(0, np.nan)
    weights = scaled.div(n_active, axis=0)
    weights = weights.clip(-max_weight, max_weight)
    gross = weights.abs().sum(axis=1)
    scale = (max_leverage / gross).clip(upper=1.0).fillna(1.0)
    weights = weights.mul(scale, axis=0)
    return weights.fillna(0.0)


def _apply_portfolio_vol_target(
    weights: pd.DataFrame,
    returns: pd.DataFrame,
    portfolio_vol_target: float = PORTFOLIO_VOL_TARGET,
    halflife: int = VOL_HALFLIFE,
    max_scale: float = 2.0,
) -> pd.DataFrame:
    gross_pnl = (weights.shift(1) * returns).sum(axis=1)
    realised = gross_pnl.ewm(halflife=halflife, min_periods=halflife).std() * np.sqrt(252)
    scale = (portfolio_vol_target / realised).clip(upper=max_scale)
    scale = scale.replace([np.inf, -np.inf], np.nan).ffill().fillna(1.0)
    return weights.mul(scale, axis=0)


def _rebalance_mask(index: pd.DatetimeIndex, freq: str = "M") -> pd.Series:
    if freq.upper() == "D":
        return pd.Series(True, index=index)
    periods = index.to_period({"M": "M", "W": "W"}[freq.upper()])
    is_last = pd.Series(periods, index=index).ne(pd.Series(periods, index=index).shift(-1))
    return is_last


def _engine(
    prices: pd.DataFrame,
    signal: str = "multiscale",
    rebalance: str = "M",
    cost_bps: float = COST_BPS,
    asset_vol_target: float = ASSET_VOL_TARGET,
    portfolio_vol_target: float = PORTFOLIO_VOL_TARGET,
    vol_halflife: int = VOL_HALFLIFE,
    max_leverage: float = MAX_LEVERAGE,
    max_weight: float = MAX_WEIGHT,
):
    """Faithful port of trend/backtest.py run_backtest (D4-D6).

    Returns (net_returns, gross_returns, costs, turnover, held_weights,
    equity) — all daily, trimmed at the first live date.
    """
    returns = _daily_returns(prices)
    signal_fn = _SIGNALS[signal]
    signals = signal_fn(prices)
    vol = _ex_ante_vol(returns, halflife=vol_halflife)
    target = _target_weights(
        signals, vol, asset_vol_target=asset_vol_target, max_leverage=max_leverage, max_weight=max_weight
    )
    target = _apply_portfolio_vol_target(
        target, returns, portfolio_vol_target=portfolio_vol_target, halflife=vol_halflife
    )
    mask = _rebalance_mask(prices.index, rebalance)
    held = target.where(mask).ffill().fillna(0.0)
    effective = held.shift(1).fillna(0.0)
    gross = (effective * returns).sum(axis=1)
    turnover = held.diff().abs().sum(axis=1).fillna(0.0)
    costs = turnover * (cost_bps / 10_000.0)
    net = gross - costs.shift(1).fillna(0.0)
    live = effective.abs().sum(axis=1) > 0
    if live.any():
        first = live.idxmax()
        net, gross, costs, turnover = (net[first:], gross[first:], costs[first:], turnover[first:])
        held = held[first:]
    equity = (1 + net.fillna(0)).cumprod()
    return (net.fillna(0), gross.fillna(0), costs, turnover, held, equity)


class XassetResults:
    def __init__(self, returns, gross_returns, costs, turnover, weights, equity, B=None, X=None):
        self.port_ret = returns
        self.gross_returns = gross_returns
        self.costs = costs
        self.turnover = turnover
        # Real per-name decision weights (decision-date aligned, Convention A).
        self.weights = weights
        self.equity = equity
        # Runner-facing synthetic encoding (qpetfmom / techrot_10bp
        # precedent): B = 1.0 in a single column, X = 1 + NET daily
        # return, so the runner reproduces the standalone net returns
        # (see SOURCE promotion note). Defaults to the real weights /
        # price relatives when not supplied.
        self.B = B if B is not None else weights
        self.X = X


class XassetMultiscale(Algo):
    """Cross-asset multiscale time-series momentum (karthikcyadav98),
    faithful port of the source daily engine."""

    SELF_LOADING = True

    def __init__(self, signal: str = "multiscale", mode: str = None, tickers: dict = None, **kwargs):
        super().__init__(min_history_days=252, **kwargs)
        self.signal = signal
        self.mode = mode or "xasset_%s" % signal
        # Per-algorithm ticker roles from the registry (never literals).
        self.tickers = dict(tickers) if tickers is not None else dict(XASSET_TICKERS)
        self.config = {"tickers": dict(self.tickers), "signal": self.signal}
        self.ticker_list = [self.tickers[r] for r in ROLE_ORDER]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "XassetMultiscale":
        key = mode.lower()
        if key not in XASSET_MODE_REGISTRY:
            raise ValueError(f"Unknown xassetmultiscale mode: {mode}")
        cfg = XASSET_MODE_REGISTRY[key].copy()
        cfg["tickers"] = XASSET_MODE_REGISTRY[key]["tickers"].copy()
        kwargs.pop("mode", None)
        return XassetMultiscale(signal=cfg["signal"], mode=key, tickers=cfg["tickers"], **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> XassetResults:
        px = _load_prices(self.ticker_list)
        net, gross, costs, turnover, held, equity = _engine(px, signal=self.signal)
        # Runner-facing synthetic encoding (see SOURCE promotion note):
        # the runner recomputes (B.shift(1) * (X - 1)).sum(axis=1), so a
        # single B = 1.0 column with X = 1 + net return reproduces the
        # standalone NET series from day 2 onward.
        B_r = pd.DataFrame(1.0, index=net.index, columns=["XASSETMULTISCALE"])
        X_r = (1.0 + net).to_frame("XASSETMULTISCALE")
        return XassetResults(
            returns=net, gross_returns=gross, costs=costs, turnover=turnover, weights=held, equity=equity, B=B_r, X=X_r
        )


__all__ = ["XassetMultiscale", "XASSET_MODE_REGISTRY", "MODE_REGISTRY", "XassetResults"]

# ============================================================
# Validation / smoke test
# ============================================================


def _stats_daily(r: pd.Series) -> dict:
    """Source-style stats (trend/backtest.py performance_stats):
    Sharpe = CAGR / vol, vol annualised with sqrt(252)."""
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    n = len(r)
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    cagr = s["CAGR"]
    vol = s["Vol"]
    sharpe = s["Sharpe"]
    maxdd = s["MaxDD"]
    monthly = (1 + r).resample("ME").prod() - 1
    yearly = (1 + r).resample("YE").prod() - 1
    # Longest drawdown in calendar days.
    dd = eq / eq.cummax() - 1.0
    underwater = dd < -1e-12
    longest, cur = 0, None
    for d, u in underwater.items():
        if u and cur is None:
            cur = d
        elif not u and cur is not None:
            longest = max(longest, (d - cur).days)
            cur = None
    if cur is not None:
        longest = max(longest, (underwater.index[-1] - cur).days)
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "vol": vol,
        "maxdd": maxdd,
        "calmar": cagr / abs(maxdd) if maxdd < 0 else float("nan"),
        "longest_dd_days": longest,
        "win_mth": float((monthly > 0).mean()),
        "worst_mth": float(monthly.min()),
        "best_mth": float(monthly.max()),
        "neg_yrs": int((yearly <= 0).sum()),
        "n_yrs": int(len(yearly)),
        "n": n,
        "start": eq.index[0],
        "end": eq.index[-1],
        "monthly": monthly,
        "yearly": yearly,
    }


def _worst_episodes(equity: pd.Series, top: int = 3):
    """Peak->trough drawdown episodes (observed). Masks each episode
    from its peak through its recovery so later episodes are distinct."""
    dd = equity / equity.cummax() - 1.0
    out = []
    work = dd.copy()
    for _ in range(top):
        tr = work.idxmin()
        if work.min() >= -0.005:
            break
        pk = equity.loc[:tr].idxmax()
        rec = equity.loc[tr:]
        rec = rec[rec >= equity.loc[pk]]
        recd = rec.index[0] if len(rec) else equity.index[-1]
        out.append((pk, tr, float(work.min()), recd))
        work.loc[pk:recd] = 0.0
    return out


def _bench_series(px: pd.DataFrame, window):
    mr = px.pct_change(fill_method=None)
    spy = mr["SPY"].reindex(window).fillna(0)
    sixty = (0.6 * mr["SPY"] + 0.4 * mr["IEF"]).reindex(window).fillna(0)
    return {"SPY": spy, "60/40": sixty}


if __name__ == "__main__":
    _px = _load_prices()
    print(f"prices: {_px.shape[1]} assets, {_px.index[0].date()} -> {_px.index[-1].date()}", flush=True)
    _cov = _px.notna().sum().sort_values()
    print("  history (trading days): " + ", ".join(f"{t}={n}" for t, n in _cov.items()), flush=True)
    for _mode in ("xasset_multiscale", "xasset_tsmom", "xasset_ma", "xasset_breakout"):
        _algo = XassetMultiscale.from_registry(_mode)
        _res = _algo.run()
        _r = _res.port_ret
        print(f"{_mode}: {_r.index[0].date()} -> {_r.index[-1].date()} ({len(_r)}d)", flush=True)
        for _label, _lo, _hi in (
            ("PUBLISHED 2005-05->2026-07", "2005-05-01", "2026-07-31"),
            ("FULL (repo data)", None, None),
        ):
            _rr = _r.loc[_lo:_hi] if _lo else _r
            _st = _stats_daily(_rr)
            print(
                f"   {_label}: n={_st['n']}d CAGR={_st['cagr']:.2%} "
                f"Vol={_st['vol']:.2%} Sharpe(CAGR/vol)={_st['sharpe']:.3f} "
                f"MaxDD={_st['maxdd']:.2%} Calmar={_st['calmar']:.2f} "
                f"longestDD={_st['longest_dd_days']}d "
                f"winMth={_st['win_mth']:.1%} "
                f"worstMth={_st['worst_mth']:.2%} "
                f"negYrs={_st['neg_yrs']}/{_st['n_yrs']}",
                flush=True,
            )
            if _label.startswith("PUBLISHED"):
                print("      yearly: " + ", ".join(f"{y.year}:{v:.1%}" for y, v in _st['yearly'].items()), flush=True)
        for _pk, _tr, _dd, _rec in _worst_episodes(_res.equity):
            print(
                f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd:.2%}), recovered {_rec.date()}",
                flush=True,
            )
        _win = _r.index
        for _nm, _b in _bench_series(_px, _win).items():
            _bst = _stats_daily(_b.loc["2005-05-01":"2026-07-31"])
            print(
                f"   bench {_nm} 2005-05->2026-07: "
                f"CAGR={_bst['cagr']:.2%} Vol={_bst['vol']:.2%} "
                f"Sharpe={_bst['sharpe']:.3f} "
                f"MaxDD={_bst['maxdd']:.2%}",
                flush=True,
            )
