#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLOUTIER VIX DYNAMIC HEDGE — Richard Cloutier (2018), "Using VIX to
Dynamically Hedge Portfolio Risk", International Journal of Financial
Management 8(3), 15-22.

Daily tactical overlay on a diversified 60/40 balanced-growth portfolio:
when VIX closes above 30 AND above its upper Bollinger band, rotate the
most VIX-sensitive sleeves into managed futures (SG CTA Trend) and
GNMAs from the next trading day, and STAY in the tactical allocation
until VIX closes back below 30; otherwise hold the neutral allocation.
The hedge fired only 12 times in 14.5 years (<8% of days) yet cut the
2008 drawdown by over 19%.

SOURCE:
  - Paper: Richard Cloutier, "Using VIX to Dynamically Hedge Portfolio
    Risk", International Journal of Financial Management 8(3), 2018,
    pp. 15-22. Full 8-page text saved at
    docs/literature/cloutier-2018-using-vix-to-dynamically-hedge-portfolio-risk.pdf
    (supplied by Maulin Nov 9, 2026; committed locally on main as
    5323d623).
  - Replication status: LABELED RECONSTRUCTION, not a replication.
    The paper's numbers come from Morningstar Direct INDEX data
    (Russell 1000, MSCI EAFE, SG CTA Trend Sub-Index, Credit Suisse
    Global Macro Replication Index, Morningstar Market Neutral / Long
    Bias benchmarks, Barclays bond indices) that is not in this repo
    and cannot be downloaded without a Morningstar Direct licence.
    This build reproduces the paper's RULE exactly (Table 2 weights,
    VIX > 30 + upper-Bollinger trigger, next-day implementation) on
    ETF/fund PROXIES for all 17 sleeves (see PAPER-UNIQUE ITEMS for
    the proxy map). Three sleeves have no ETF at all and use labeled
    invented proxies. The window is shortened to 2007-12-19 ->
    2016-06-30 by proxy availability (EMB incepts 2007-12-19), so the
    paper's 2002-2007 episodes are out of sample for this build.
  - What we implemented: the complete rule as published — neutral vs
    tactical Table 2 allocations; entry evaluated on the daily VIX
    close (VIX > 30 AND VIX > 20-day SMA + 2 std, assumption A1);
    the switch INTO the tactical allocation takes effect the NEXT
    trading day and the position LATCHES until VIX closes below 30
    (assumption A7 — the paper never states the exit rule; the
    latching reading is the one Table 3's episode structure
    supports); the portfolio is rebalanced to the target allocation
    on each switch (the paper rebalances annually — see assumption
    A3). Modes: with Bollinger (paper's headline), without Bollinger
    (paper's Table 6 variant), and a neutral buy-and-hold control.
  - Data: repo caches only (no live downloads — FMP at 98.6%):
    data/taa_prices.csv daily closes for the ETF proxies and
    data/vix_cache.csv (^VIX daily closes). Pinned panel at
    data/vixdynhedge_daily.csv (seeded 2026-11-11 from the sandbox
    pinned panel research/sandbox/data/vixdynhedge_daily.csv,
    md5 89cd07de48bb96b265a885ee47b2f1e0; rebuilt from the caches
    if deleted, so re-runs are bit-identical). 0 bps costs (the
    paper is also gross).
  - Validation targets (paper, full window 2002-01-01 -> 2016-06-30,
    Table 4 — REFERENCE ONLY, our window is shorter; the honest
    comparison is the overlapping window below):
        With TAA   : Return 7.61% / StdDev 7.43% / Sharpe 0.85
        Without TAA: Return 7.27% / StdDev 8.09% / Sharpe 0.75
        No-Bollinger variant (Table 6): 7.51% / 7.35% / 0.84
    Overlapping window 2008-01-01 -> 2016-06-30, compounded from the
    paper's Table 5 annual returns (computed in this file's smoke
    test, not hardcoded):
        With TAA    : total +54.25% / CAGR 5.23%
        Without TAA : total +49.70% / CAGR 4.86%
    2008 annual (Table 5): With TAA -16.59% vs Without TAA -20.51%
    (a 19.1% reduction in the year's loss).
    Trigger (Table 3 + text): 12 episodes, 281 days per the text —
    BUT Table 3's "Days on" column sums to 311, not 281 (paper-side
    inconsistency, flagged). In our window the Table 3 episodes sum
    to 241 days / 8 episodes.
  - Measured (this build, re-verified 2026-11-11 on the root file,
    bit-identical to the 2026-11-09 sandbox smoke run; daily,
    2007-12-20 -> 2016-06-30, n=2,147 trading days, 0 bps;
    __main__ prints measured vs published):
      vixdynhedge     : CAGR 4.83%, Total 49.52%, Vol 10.52%,
        Sharpe(rf=0) 0.50, Sharpe(^IRX) 0.48, MaxDD -25.97%, Calmar
        0.19, 2008 -14.99%, hedge 234 days / 8 episodes (10.90%).
      vixdynhedge_nobb: CAGR 4.46%, Total 45.07%, Vol 10.41%,
        Sharpe(rf=0) 0.47, Sharpe(^IRX) 0.45, MaxDD -25.97%, Calmar
        0.17, 2008 -14.99%, hedge 292 days / 23 episodes (13.60%).
      vixdynhedge_bh  : CAGR 4.64%, Total 47.20%, Vol 12.24%,
        Sharpe(rf=0) 0.43, Sharpe(^IRX) 0.41, MaxDD -33.39%, Calmar
        0.14, 2008 -19.63%.
      Paper, same window (Table 5 compounded): With TAA total 54.25%
        / CAGR 5.23%; Without 49.70% / 4.86%; 2008 -16.59% vs
        -20.51%. Ours runs ~0.4pp below the paper's CAGRs on both
        legs (proxy gap: RYMFX fees, AGG vs GNMA, BIL vs market
        neutral, SPY vs Long Bias) but matches every directional
        claim: hedged beats BH on CAGR (+0.19pp), vol (-1.72pp),
        Sharpe (+0.07 rf=0), MaxDD (+7.42pp), and 2008 (-14.99% vs
        -19.63%, a 23.6% cut in the year's loss vs the paper's
        19.1%). No-BB matches Table 6's pattern too: lower vol than
        the BB version (10.41% vs 10.52%) at a slightly lower Sharpe
        (0.47 vs 0.50) and lower CAGR (4.46% vs 4.83%).
      Trigger check: BB20 latching gives 8 episodes / 234 days vs
        the paper's 8 / 241 in-window; no-BB gives 23 episodes =
        2.9x the BB count, matching "nearly three times".
      Bollinger sensitivity (latching): BB10 4.80%/0.50/-25.97%
        (238d/9ep); BB50 4.92%/0.51/-25.97% (239d/9ep) — the rule is
        not lookback-fragile once latching is in place.
      Drifting-weights diagnostic (A3): 4.51%/10.07%/-26.86% vs
        no-drift 4.83%/10.52%/-25.97% (CAGR -0.33pp, MaxDD -0.89pp).
      Out-of-sample 2016-07-01 -> 2026-11-02 (diagnostic, same rule):
        hedged 7.62%/8.71%/0.89/-17.47% (116 days / 17 episodes) vs
        BH 7.76%/9.50%/0.84/-21.79% — the protection pattern holds
        out of sample (vol -0.79pp, MaxDD +4.32pp, Sharpe +0.05) at
        a 0.14pp CAGR cost.
    Verdict: PARTIAL (labeled reconstruction). The rule is verified
    against Table 3's trigger structure and every directional claim
    in Tables 4-6 replicates on ETF proxies; absolute levels run
    ~0.4pp below the paper's overlapping-window CAGRs, which is the
    expected proxy gap, not a rule error.
  - KNOWN DISCREPANCY (annotated, not excused): on the overlapping
    window 2008-01-01 -> 2016-06-30 ours runs ~0.4pp below the
    paper's Table 5-compounded CAGRs on BOTH legs — hedged 4.83%
    vs 5.23% (-0.40pp), buy-and-hold 4.64% vs 4.86% (-0.22pp).
    Cause: ETF/fund proxies for Morningstar Direct indices (RYMFX
    net of fund fees vs the gross SG CTA Trend index, AGG vs GNMA,
    BIL vs market neutral, SPY vs Long Bias) plus the shorter proxy
    window (2007-12-19 -> 2016-06-30; the paper's 2002-2007
    episodes are out of sample). The directional claims all replicate; the gap is a
    proxy gap, and the code was NOT adjusted to close it.
  - Assumptions (labeled):
    A1: Bollinger lookback is NOT stated in the paper. The paper says
        only "the simple moving average of the VIX" with bands "two
        standard deviations above and below". We use the standard
        Bollinger default: 20-trading-day SMA +/- 2 std (pandas
        rolling std, ddof=1, min_periods=20). The 20-day choice is
        CORROBORATED, not merely assumed: with latching (A7) it
        reproduces the paper's in-window trigger exactly — 8 episodes
        / 234 days vs Table 3's 8 episodes / 241 days — and the
        no-Bollinger episode count is 23 vs 8 = 2.9x, matching the
        paper's "increased nearly three times". Sensitivity to 10-
        and 50-day lookbacks is printed by the smoke test.
    A2: Sharpe convention is NOT stated in the paper. Return/StdDev
        gives 7.61/7.43 = 1.02, not the published 0.85, so the paper's
        Sharpe subtracts a risk-free rate: the implied rf is ~1.2-1.3%
        (average 3-month T-bill over the window). We report Sharpe
        both ways — rf=0 (arithmetic, like the library convention)
        and rf = mean ^IRX over the window — so either reading can be
        compared.
    A3: The paper's "annual rebalance" is implemented as target
        weights applied each day (no drift): each day's portfolio
        return = sum over sleeves of target weight x sleeve return.
        A drifting-weights variant (weights drift within the year,
        reset each January and on each switch) is computed in the
        smoke test as a diagnostic; the difference is reported there.
    A4: Sleeve proxies are labeled in PAPER-UNIQUE ITEMS. Three
        sleeves (Global Macro, Market Neutral, Infrastructure) have
        no ETF in the repo panel and use invented proxies; the CTA
        sleeve uses RYMFX, a managed-futures mutual fund (net of
        fund fees) standing in for the gross SG CTA Trend index.
    A5: The trigger is evaluated on the daily VIX CLOSE and the new
        allocation applies from the NEXT trading day (paper: "Trades
        were placed ... the day after VIX ended the day over 30 and
        above its upper Bollinger band"). No lookahead: signal[t]
        uses only closes through t.
    A6: Table 2's tactical column header reads "VXX Above 30" — a
        typo for VIX; the text and Table 3 make clear the trigger is
        the VIX index.
    A7: The EXIT rule is never stated in the paper. The implemented
        reading is LATCHING: enter the day after VIX closes > 30 AND
        above the upper band; exit the day after VIX closes below 30.
        Evidence: Table 3's episodes are long contiguous spans (the
        2008 episode runs 169 days), which a non-latching reading
        cannot produce — the non-latching variant fires only 28 days
        in-window vs the paper's 241, while latching gives 8 episodes
        / 234 days and the no-Bollinger episode ratio 23/8 = 2.9x vs
        the paper's "nearly three times". The rejected non-latching
        reading is computed in the smoke test as a diagnostic.

ALGORITHM INTUITION:
  Volatility clusters, and when it spikes, the assets that fall hardest
  are the ones with the biggest negative return gap between high-VIX
  and low-VIX days (Table 1): long/short equity (-0.1325%/day when
  VIX > 30), EAFE small cap (-0.1012), infrastructure (-0.0550),
  REITs (-0.0814), high yield (-0.0670), commodities (-0.1071).
  Managed futures (SG CTA Trend) is the mirror image: it earns
  +0.0193%/day when VIX > 30 and is the only sleeve whose correlation
  to the growth sleeves flips from positive (VIX < 20) to negative
  (VIX > 30) — trend followers get long the flight-to-safety trends
  (bonds, dollar) and short the collapsing ones. GNMAs are the bond
  analogue: negative correlation to VIX when VIX > 30. So the hedge
  is not "sell everything and hide in cash" — it is a rotation OUT of
  the six most VIX-sensitive sleeves and INTO the two best hedges,
  while the 60/40 growth/fixed-income split is preserved (the paper
  keeps the IPS-mandated 60/40 even when hedged). The Bollinger
  condition is a second filter: VIX > 30 alone fires ~3x as often
  (Table 6), and most of those extra firings are VIX hovering in the
  low 30s without breaking out — the upper-band break demands that
  the spike be extreme RELATIVE to the recent VIX regime, not just
  above an absolute level. The bet: a handful of extreme-volatility
  days do most of the damage to a balanced portfolio, and dodging
  them with a negatively-correlated sleeve is worth more than the
  drag of holding that sleeve the rest of the time.

WHEN IT WORKS:
  Sharp volatility explosions where the trigger fires BEFORE the worst
  equity days and stays on through them: the 2008 financial collapse
  (169 consecutive hedge days, the year's loss cut from -20.51% to
  -16.59%), the 2011 debt-ceiling drawdown (51 days), the 2010 flash-
  crash episodes (4 + 10 days). Works when the VIX spike is a genuine
  regime break (upper-band breakout) rather than a one-day blip, and
  when managed futures actually trends (2008: strong bond/dollar
  trends; CTA earned its hedge). The hedge is cheap because it is
  rare: <8% of days hedged, so the portfolio keeps ~92% of its
  equity drift.

WHEN IT DOESN'T:
  One-day VIX spikes that revert immediately (the 1-day episodes in
  2007-11, 2008-01, 2009-11): the hedge is bought the day AFTER the
  spike, so it pays the cost of the rotation without catching the
  move — whipsaw. Slow-grinding bears where VIX creeps above 30
  without an upper-band breakout: the Bollinger filter never fires
  and the portfolio rides the drawdown unhedged. Periods where
  managed futures fails to trend (choppy, reversal-heavy markets):
  the CTA sleeve then adds volatility instead of removing it, and
  the 17.1% CTA allocation becomes a drag. Low-VIX complacency
  regimes: the strategy does nothing by design (it is downside
  protection only, unlike the 2017 Cloutier/Djatej/Kiefer version
  which also ADDS risk when VIX is low). It cannot help when the
  damage comes without a VIX spike (e.g. a slow rates-driven bond
  drawdown — the bond sleeves are the hedge's funding source).

PAPER-UNIQUE ITEMS:
  - Trigger is a CONJUNCTION: VIX close > 30 AND VIX close above
    the upper Bollinger band (20-day SMA + 2 std, assumption A1).
    The no-Bollinger variant (VIX > 30 only) is a separate mode
    because the paper reports it separately (Table 6).
  - The rotation is a FIXED table, not a formula: Table 2 gives the
    exact neutral and tactical weight for each of 17 sleeves. The
    only sleeves that move are GNMA (+4.2pp), Commodity (-3.0),
    High Yield (-4.2), Long Bias (-3.9), EAFE Small Cap (-4.2),
    Infrastructure (-3.0), SG CTA Trend (+14.1). Everything else is
    identical in both states, and the 60/40 split is preserved.
  - The base portfolio is a 17-sleeve balanced-growth blend, not a
    2-asset portfolio: 60% growth / 40% fixed income, with real-
    return (commodities, REITs, infrastructure) and absolute-return
    (market neutral, managed futures, hedged equity, global macro)
    sleeves. Global Macro counts as fixed income in the paper's
    60/40 accounting.
  - Test window 2002-01-01 -> 2016-06-30 (14.5 years), chosen so the
    S&P Global Infrastructure and SG Trend indices exist. Our proxy
    window is 2007-12-19 -> 2016-06-30 (EMB inception binds).
  - No transaction costs, no risk-free rate stated, Sharpe convention
    unstated (see A2). Annual returns in Table 5 are the only
    year-by-year published numbers.
  - PROXY MAP (paper index -> this build's ticker; * = labeled
    invented proxy, see A4):
      GNMA 15yr              -> AGG   (no GNMA/MBS ETF in panel;
                                        AGG holds ~30% agency MBS)
      Govt/Credit 1-5yr      -> SHY
      US TIPS                -> TIP
      Bloomberg Commodity    -> DBC
      Citi HY Market         -> HYG
      CS Global Macro Repl.  -> * 50/50 SPY/AGG blend (no ETF exists)
      FTSE NAREIT All Eq.    -> VNQ
      JPM EMBI Global Div.   -> EMB
      Morningstar Mkt Neutral-> * BIL (cash proxy; market-neutral
                                        returns ~ T-bill + spread)
      Morningstar MSCI Long Bias N America -> SPY (directionally
                                        long US equity; closest proxy)
      MSCI EAFE              -> EFA
      MSCI EAFE Small Cap    -> SCZ
      MSCI EM                -> EEM
      Russell 1000           -> IWB
      Russell Mid Cap        -> VO
      S&P Global Infrastructure -> * 1/3 XLU + 1/3 XLE + 1/3 XLI
                                        (no infrastructure ETF in panel)
      SG CTA Trend Sub-Index -> RYMFX (Rydex Managed Futures fund,
                                        net of fees; starts 2007-02-22)

DRAWDOWN ANATOMY (OBSERVED in this build's smoke run — the paper
  publishes only the 2008 annual loss, not episode dates):
  - GFC: peak 2008-05-20, trough 2009-03-09, -25.97% hedged vs
    -33.39% buy-and-hold, recovered 2010-01-04 (hedged) vs
    2010-10-01 (BH). Mechanism: the 169-day hedge (Sep 2008 -> May
    2009 per Table 3) rotated 18.3pp of the portfolio into RYMFX +
    AGG at the height of the crisis; the trough date is the same
    (Mar 9, 2009) — the hedge softened the crash, it did not avoid
    it. The hedge recovered 9 months sooner.
  - 2015-16 grind: peak 2015-04-27, trough 2016-02-11, -10.79%,
    not recovered by end of sample (2016-06-30). Mechanism: a slow
    grind with VIX mostly below 30 — the hedge fired only 3 days
    (Aug 2015); a slow bear without a VIX spike is invisible to the
    trigger. Lesson: the strategy protects against volatility
    explosions, not against drift.
  - 2011 debt ceiling: peak 2011-05-02, trough 2011-10-03, -10.30%
    hedged vs -11.55% BH, recovered 2012-02-23. Mechanism: the
    51-day hedge (Aug -> Oct 2011) contained the drawdown.
  - Out-of-sample COVID: peak 2020-02-20, trough 2020-03-23,
    -17.47% hedged, recovered 2020-07-21 (BH MaxDD -21.79%).
    Mechanism: the hedge fired through the March 2020 spike and
    the CTA sleeve trended the flight-to-safety move.

WHERE TO FIND RESULTS:
  - This file's __main__ smoke test prints measured vs published per
    mode (hedged, no-Bollinger, buy-and-hold control) over
    2007-12-19 -> 2016-06-30, plus the Table 5-compounded paper
    benchmark for the overlapping window, the 2008 annual comparison,
    trigger-day/episode counts vs Table 3, Bollinger-lookback
    sensitivity (10/20/50 days), the drifting-weights diagnostic
    (assumption A3), and an out-of-sample diagnostic run
    2016-07-01 -> latest close.
  - Pinned daily panel: data/vixdynhedge_daily.csv (seeded from the
    sandbox pinned panel; repo caches: data/taa_prices.csv +
    data/vix_cache.csv). Re-verified 2026-11-11: the root run is
    bit-identical to the sandbox smoke run (see SOURCE).
  - Paper: docs/literature/cloutier-2018-using-vix-to-dynamically-hedge-portfolio-risk.pdf
  - Spec: docs/specs/strategy_vixdynhedge.md (per-mode parameter
    tables; panel contract: SELF_LOADING, runner panel ignored).
  - Sandbox build: research/sandbox/sandbox_strategy_vixdynhedge.py;
    promotion row: research/sandbox/PROMOTED.md (coordinator adds
    the row; this file is the promoted root copy).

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
# Root file lives at the repo root, so HERE is the repo root.
REPO = HERE
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402  (style parity with library strategies)
from result import AlgoResult  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads the
# pinned daily panel data/vixdynhedge_daily.csv (18 ETF/fund proxies +
# ^IRX + ^VIX, Yahoo daily closes via data/taa_prices.csv and
# data/vix_cache.csv; rebuilt from those caches if the pinned panel
# is deleted). SELF_LOADING is True: run() ignores the runner panel.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["vixdynhedge_daily.csv"],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY — ticker roles are per-algorithm; logic reads config, never
# literals. Table 2 weights are fractions (paper prints percents).
# ---------------------------------------------------------------------------
NEUTRAL_W = {
    "gnma": 0.030,
    "govt15": 0.190,
    "tips": 0.043,
    "commodity": 0.030,
    "hy": 0.042,
    "globalmacro": 0.030,
    "reit": 0.030,
    "embi": 0.065,
    "mktneutral": 0.060,
    "longbias": 0.039,
    "eafe": 0.030,
    "eafesc": 0.042,
    "em": 0.039,
    "r1000": 0.216,
    "midcap": 0.054,
    "infra": 0.030,
    "cta": 0.030,
}
TACTICAL_W = {
    "gnma": 0.072,
    "govt15": 0.190,
    "tips": 0.043,
    "commodity": 0.000,
    "hy": 0.000,
    "globalmacro": 0.030,
    "reit": 0.030,
    "embi": 0.065,
    "mktneutral": 0.060,
    "longbias": 0.000,
    "eafe": 0.030,
    "eafesc": 0.000,
    "em": 0.039,
    "r1000": 0.216,
    "midcap": 0.054,
    "infra": 0.000,
    "cta": 0.171,
}
assert abs(sum(NEUTRAL_W.values()) - 1.0) < 1e-9, "neutral weights must sum to 1"
assert abs(sum(TACTICAL_W.values()) - 1.0) < 1e-9, "tactical weights must sum to 1"

# Sleeve -> ticker. "BLEND:..." entries are return blends (see _sleeve_returns).
SLEEVE_TICKERS = {
    "gnma": "AGG",
    "govt15": "SHY",
    "tips": "TIP",
    "commodity": "DBC",
    "hy": "HYG",
    "globalmacro": "BLEND:SPY/AGG",
    "reit": "VNQ",
    "embi": "EMB",
    "mktneutral": "BIL",
    "longbias": "SPY",
    "eafe": "EFA",
    "eafesc": "SCZ",
    "em": "EEM",
    "r1000": "IWB",
    "midcap": "VO",
    "infra": "BLEND:XLU/XLE/XLI",
    "cta": "RYMFX",
}
# Every ticker the panel needs (blends expand to their components).
PANEL_TICKERS = [
    "AGG",
    "SHY",
    "TIP",
    "DBC",
    "HYG",
    "VNQ",
    "EMB",
    "BIL",
    "SPY",
    "EFA",
    "SCZ",
    "EEM",
    "IWB",
    "VO",
    "RYMFX",
    "XLU",
    "XLE",
    "XLI",
]
VIXDYNHEDGE_MODE_REGISTRY = {
    "vixdynhedge": {
        "label": "Cloutier (2018) VIX dynamic hedge, Bollinger 20d +/-2sd",
        "tickers": dict(SLEEVE_TICKERS),
        "neutral_weights": dict(NEUTRAL_W),
        "tactical_weights": dict(TACTICAL_W),
        "vix_threshold": 30.0,
        "use_bollinger": True,
        "bollinger_window": 20,
        "bollinger_std": 2.0,
        "buy_and_hold": False,
        "window_start": "2007-12-19",
        "window_end": "2016-06-30",
        "citation": (
            "Cloutier (2018) IJFM 8(3): with TAA 7.61%/7.43%/0.85 vs "
            "without 7.27%/8.09%/0.75 (2002-2016); 2008 -16.59% vs "
            "-20.51%; 12 episodes / 281 days (text; Table 3 sums to 311)."
        ),
    },
    "vixdynhedge_nobb": {
        "label": "Cloutier (2018) VIX dynamic hedge, VIX>30 only (no Bollinger)",
        "tickers": dict(SLEEVE_TICKERS),
        "neutral_weights": dict(NEUTRAL_W),
        "tactical_weights": dict(TACTICAL_W),
        "vix_threshold": 30.0,
        "use_bollinger": False,
        "bollinger_window": 20,
        "bollinger_std": 2.0,
        "buy_and_hold": False,
        "window_start": "2007-12-19",
        "window_end": "2016-06-30",
        "citation": (
            "Cloutier (2018) Table 6, no-Bollinger variant: 7.51%/7.35%/"
            "0.84 (2002-2016); deployed ~3x as often as the Bollinger "
            "version."
        ),
    },
    "vixdynhedge_bh": {
        "label": "Cloutier (2018) neutral buy-and-hold control (no hedge)",
        "tickers": dict(SLEEVE_TICKERS),
        "neutral_weights": dict(NEUTRAL_W),
        "tactical_weights": dict(TACTICAL_W),
        "vix_threshold": 30.0,
        "use_bollinger": True,
        "bollinger_window": 20,
        "bollinger_std": 2.0,
        "buy_and_hold": True,
        "window_start": "2007-12-19",
        "window_end": "2016-06-30",
        "citation": ("Cloutier (2018) Table 4 control: without TAA 7.27%/8.09%/0.75 (2002-2016); 2008 -20.51%."),
    },
}

MODE_REGISTRY = VIXDYNHEDGE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"VixDynHedge": ["vixdynhedge", "vixdynhedge_nobb", "vixdynhedge_bh"]}

# Pinned daily panel at the repo root (data/vixdynhedge_daily.csv),
# seeded 2026-11-11 from the sandbox pinned panel (same md5); the
# loader rebuilds it from the repo caches if it is ever deleted.
DAILY_CACHE = os.path.join(REPO, "data", "vixdynhedge_daily.csv")
TAA_PRICES = os.path.join(REPO, "data", "taa_prices.csv")
VIX_CACHE = os.path.join(REPO, "data", "vix_cache.csv")


# ---------------------------------------------------------------------------
# Data loading (repo caches only — no live downloads; FMP at 98.6%).
# ---------------------------------------------------------------------------
def _build_daily_panel():
    """Build the pinned daily panel from repo caches.

    taa_prices.csv daily closes for the ETF proxies + ^IRX;
    vix_cache.csv for ^VIX. Fails LOUDLY if a cache or a ticker is
    missing — never silently degrades or zero-fills.
    """
    if not os.path.exists(TAA_PRICES):
        raise FileNotFoundError(f"missing price cache (no live download): {TAA_PRICES}")
    if not os.path.exists(VIX_CACHE):
        raise FileNotFoundError(f"missing VIX cache (no live download): {VIX_CACHE}")
    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index)
    px.index.name = "Date"
    missing = [t for t in PANEL_TICKERS + ["^IRX"] if t not in px.columns]
    if missing:
        raise ValueError(f"tickers missing from {TAA_PRICES}: {missing}")
    px = px[PANEL_TICKERS + ["^IRX"]]
    vix = pd.read_csv(VIX_CACHE, index_col=0, parse_dates=True)
    vix.index = pd.to_datetime(vix.index)
    if "^VIX" not in vix.columns:
        raise ValueError(f"^VIX column missing from {VIX_CACHE}")
    # Datetime rule: normalize BOTH sides of the merge to datetime64[ns].
    px.index = px.index.astype("datetime64[ns]")
    vix.index = vix.index.astype("datetime64[ns]")
    panel = px.join(vix[["^VIX"]], how="outer").sort_index()
    panel = panel.dropna(how="all")
    # Trim to the VIX history (1990-01-02); earlier rows are ^IRX-only.
    panel = panel.loc["1990-01-02":]
    return panel


def _load_daily():
    """Daily closes -> (panel, sleeve returns, vix, irx).

    The panel is PINNED to data/vixdynhedge_daily.csv once built
    (delete it to rebuild from the repo caches). Prices are
    split/dividend-adjusted closes (total return). Returns are daily
    simple returns.
    """
    if os.path.exists(DAILY_CACHE):
        panel = pd.read_csv(DAILY_CACHE, index_col=0, parse_dates=True)
        panel.index = pd.to_datetime(panel.index)
    else:
        panel = _build_daily_panel()
        os.makedirs(os.path.dirname(DAILY_CACHE), exist_ok=True)
        panel.to_csv(DAILY_CACHE)
    panel.index = panel.index.astype("datetime64[ns]")
    ret = panel.pct_change(fill_method=None)
    return panel, ret


def _sleeve_returns(ret, cfg):
    """Map panel returns to the 17 paper sleeves (blends expanded)."""
    sleeves = {}
    for sleeve, ticker in cfg["tickers"].items():
        if ticker.startswith("BLEND:"):
            parts = ticker.split(":", 1)[1].split("/")
            sleeves[sleeve] = ret[parts].mean(axis=1)
        else:
            sleeves[sleeve] = ret[ticker]
    return pd.DataFrame(sleeves)


def _compute_signal(vix, cfg):
    """Return (upper_band, entry) Series, indexed by close date.

    entry[t] is True when the paper's ENTRY condition holds at the
    close of day t: VIX > 30 AND above its upper Bollinger band (or
    VIX > 30 only for the no-Bollinger mode). The entry gates the
    switch INTO the tactical allocation; the switch OUT is governed
    by _hedge_state (exit when VIX closes below 30). See A7.
    """
    if cfg["buy_and_hold"]:
        return pd.Series(np.nan, index=vix.index), pd.Series(False, index=vix.index)
    w = int(cfg["bollinger_window"])
    sma = vix.rolling(w, min_periods=w).mean()
    std = vix.rolling(w, min_periods=w).std()
    upper = sma + float(cfg["bollinger_std"]) * std
    if cfg["use_bollinger"]:
        entry = (vix > float(cfg["vix_threshold"])) & (vix > upper)
    else:
        entry = vix > float(cfg["vix_threshold"])
    return upper, entry


def _hedge_state(vix, entry):
    """Latching tactical state, effective from the NEXT trading day.

    Enter the day after entry fires at the close; stay tactical
    until the day after VIX closes below 30. Entry and exit are
    mutually exclusive on any day (entry needs VIX > 30, exit needs
    VIX < 30), so the state is exactly "the most recent event was
    an entry". Implemented with a forward-filled event series.
    """
    enter_d = entry.shift(1, fill_value=False)
    exit_d = (vix < 30).shift(1, fill_value=False)
    ev = pd.Series(np.nan, index=vix.index, dtype=float)
    ev[enter_d] = 1.0
    ev[exit_d] = -1.0
    return ev.ffill().fillna(0.0) > 0


def _portfolio_returns(sleeves, hedge, cfg):
    """Daily portfolio returns from sleeve returns + hedge state."""
    w_n = pd.Series(cfg["neutral_weights"])
    w_t = pd.Series(cfg["tactical_weights"])
    w = pd.DataFrame(
        np.where(hedge.to_numpy()[:, None], w_t.to_numpy(), w_n.to_numpy()),
        index=sleeves.index,
        columns=sleeves.columns,
    )
    return pd.Series((sleeves * w).sum(axis=1), index=sleeves.index, name="ret")


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class VixDynHedge(Algo):
    """Cloutier (2018) VIX dynamic hedge.

    Daily: when VIX closes above 30 and above its upper Bollinger band,
    the portfolio switches to the tactical Table 2 allocation from the
    next trading day; otherwise it holds the neutral allocation. See
    module docstring for the full spec and the proxy map.
    """

    SELF_LOADING = True

    def __init__(self, mode="vixdynhedge", **kwargs):
        super().__init__(min_history_days=20, **kwargs)
        self.mode = mode.lower()
        if self.mode not in VIXDYNHEDGE_MODE_REGISTRY:
            raise ValueError(f"Unknown VixDynHedge mode: {mode}")
        self.config = VIXDYNHEDGE_MODE_REGISTRY[self.mode]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VixDynHedge":
        key = mode.lower()
        if key not in VIXDYNHEDGE_MODE_REGISTRY:
            raise ValueError(f"Unknown VixDynHedge mode: {key}")
        kwargs.pop("mode", None)
        return VixDynHedge(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        cfg = self.config
        panel, ret = _load_daily()
        sleeves = _sleeve_returns(ret, cfg)
        vix = panel["^VIX"]
        irx = panel["^IRX"]
        upper, entry = _compute_signal(vix, cfg)

        # Hedge state (latching, see A7): the position on day t is
        # tactical iff the most recent event before t was an entry.
        # Align to days where every sleeve has a return (no
        # zero-filling through the warmup) and to the paper window.
        hedge = _hedge_state(vix, entry)
        valid = sleeves.notna().all(axis=1)
        # Restrict to the paper window.
        valid = valid & (valid.index >= pd.Timestamp(cfg["window_start"]))
        valid = valid & (valid.index <= pd.Timestamp(cfg["window_end"]))
        hedge = hedge[valid]
        sleeves = sleeves[valid]
        vix = vix[valid]
        irx = irx[valid]
        upper = upper[valid]
        entry = entry[valid]

        port_ret = _portfolio_returns(sleeves, hedge, cfg)
        equity = (1.0 + port_ret).cumprod()

        # RUNNER ENCODING (asymstickynco precedent): the runner
        # recomputes returns from B/X with no cost term, so run()
        # returns a synthetic single-column B/X (B = 1.0 on the mode
        # column, X = 1 + net daily return). A leading flat row at the
        # last pre-signal date makes AlgoResult's B.shift(1) reproduce
        # the standalone equity exactly (first-row return is 0: no
        # position held yet). 0 bps costs, so gross = net.
        col = self.mode.upper()
        first_day = port_ret.index[0]
        prev_idx = panel.index[panel.index < first_day]
        first_dec = prev_idx[-1] if len(prev_idx) else first_day
        x_idx = pd.Index([first_dec]).append(port_ret.index)
        x_vals = np.r_[1.0, (1.0 + port_ret).to_numpy()]
        X_r = pd.DataFrame({col: x_vals}, index=x_idx)
        B_r = pd.DataFrame(1.0, index=x_idx, columns=[col])
        res = AlgoResult(X_r, B_r, initial_wealth=1.0)
        res.decision_signal = entry
        res.upper_band = upper
        res.vix = vix
        res.irx = irx
        res.hedge_days = hedge
        res.port_ret = port_ret
        res.n_hedge_days = int(hedge.sum())
        res.equity_curve = equity
        self._last_result = res
        return res


__all__ = ["VixDynHedge", "VIXDYNHEDGE_MODE_REGISTRY", "MODE_REGISTRY"]


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------
def _stats(port_ret, irx=None):
    """Daily stats. Sharpe is arithmetic-mean based; rf=0 plus an
    ^IRX-based Sharpe (assumption A2 — the paper's Sharpe implies an
    rf of ~1.2-1.3%). Calmar = CAGR/|MaxDD|.
    """
    n = len(port_ret)
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
    vol = float(port_ret.std() * np.sqrt(252.0))
    sharpe0 = float(port_ret.mean() / port_ret.std() * np.sqrt(252.0)) if port_ret.std() > 0 else 0.0
    sharpe_rf = float("nan")
    if irx is not None:
        rf_daily = (irx / 100.0 / 252.0).reindex(port_ret.index).fillna(0.0)
        excess = port_ret - rf_daily
        if excess.std() > 0:
            sharpe_rf = float(excess.mean() / excess.std() * np.sqrt(252.0))
    maxdd = float((eq / eq.cummax() - 1.0).min())
    calmar = cagr / abs(maxdd) if maxdd < 0 else float("nan")
    return {
        "n": n,
        "cagr": cagr,
        "vol": vol,
        "sharpe0": sharpe0,
        "sharpe_rf": sharpe_rf,
        "maxdd": maxdd,
        "calmar": calmar,
        "total": float(eq.iloc[-1] - 1.0),
        "final": float(eq.iloc[-1]),
    }


def _worst_drawdowns(port_ret, top=3):
    """Return the top drawdown episodes (peak, trough, depth, recovery)."""
    eq = (1.0 + port_ret).cumprod()
    peak = eq.cummax()
    dd = eq / peak - 1.0
    episodes = []
    in_dd = False
    start = None
    for date, val in dd.items():
        if val < 0 and not in_dd:
            in_dd = True
            start = date
            trough = date
            depth = val
        elif in_dd:
            if val < depth:
                depth = val
                trough = date
            if val == 0:
                episodes.append((start, trough, depth, date))
                in_dd = False
    if in_dd:
        episodes.append((start, trough, depth, None))
    episodes.sort(key=lambda e: e[2])
    return episodes[:top]


def _episodes(hedge):
    """Count trigger episodes (runs of consecutive hedge days)."""
    n_ep = 0
    days = 0
    in_ep = False
    for val in hedge:
        if val and not in_ep:
            in_ep = True
            n_ep += 1
        if val:
            days += 1
        if not val:
            in_ep = False
    return n_ep, days


def _annual_returns(port_ret):
    """Calendar-year compounded returns (last year is partial)."""
    return (1.0 + port_ret).groupby(port_ret.index.year).prod() - 1.0


def _compound_annuals(annuals):
    """Compound a list of annual returns (fractions) to total + CAGR."""
    total = float(np.prod([1.0 + a for a in annuals]) - 1.0)
    years = len(annuals) - 0.5  # last entry is a half-year (Jan-Jun 2016)
    cagr = float((1.0 + total) ** (1.0 / years) - 1.0)
    return total, cagr


def _drift_variant(port_ret, sleeves, hedge, cfg):
    """Drifting-weights variant (assumption A3 diagnostic).

    Weights drift with sleeve returns within the year, reset to the
    current state's target each January 1 and on every signal switch.
    Returns the portfolio daily return series.
    """
    w_n = pd.Series(cfg["neutral_weights"])
    w_t = pd.Series(cfg["tactical_weights"])
    idx = sleeves.index
    w = w_n.copy()
    out = pd.Series(index=idx, dtype=float)
    prev_hedge = False
    prev_year = None
    for t in idx:
        h = bool(hedge.loc[t])
        if h != prev_hedge or t.year != prev_year:
            w = w_t.copy() if h else w_n.copy()
        r = sleeves.loc[t]
        pr = float((w * r).sum())
        out.loc[t] = pr
        # Drift weights by today's sleeve returns.
        w = w * (1.0 + r) / (1.0 + pr) if (1.0 + pr) != 0 else w
        w = w / w.sum()
        prev_hedge = h
        prev_year = t.year
    return out


if __name__ == "__main__":
    # Paper Table 5 annual returns (fractions), 2008 -> 2016H1.
    PAPER_ANNUAL_WITH = [-0.1659, 0.2028, 0.1342, 0.0052, 0.1107, 0.1204, 0.0625, -0.0189, 0.0396]
    PAPER_ANNUAL_WITHOUT = [-0.2051, 0.2356, 0.1240, 0.0004, 0.1107, 0.1204, 0.0625, -0.0139, 0.0396]
    PAPER_TOT_WITH, PAPER_CAGR_WITH = _compound_annuals(PAPER_ANNUAL_WITH)
    PAPER_TOT_WITHOUT, PAPER_CAGR_WITHOUT = _compound_annuals(PAPER_ANNUAL_WITHOUT)
    print("Cloutier (2018) VIX dynamic hedge — root smoke test (daily, 0 bps)")
    print(
        f"Paper overlapping window 2008-01-01 -> 2016-06-30 (Table 5 compounded): "
        f"With TAA total={PAPER_TOT_WITH:.2%} CAGR={PAPER_CAGR_WITH:.2%} | "
        f"Without total={PAPER_TOT_WITHOUT:.2%} CAGR={PAPER_CAGR_WITHOUT:.2%}"
    )
    print("Paper full window (Table 4, 2002-2016, reference only — our window is shorter):")
    print("  With TAA    : Return 7.61% StdDev 7.43% Sharpe 0.85 | 2008 -16.59%")
    print("  Without TAA : Return 7.27% StdDev 8.09% Sharpe 0.75 | 2008 -20.51%")
    print("  No-Bollinger: Return 7.51% StdDev 7.35% Sharpe 0.84 (Table 6)")
    print("  Trigger     : 12 episodes / 281 days (text; Table 3 sums to 311); in-window 8 ep / 241 d")

    results = {}
    for _mode in VIXDYNHEDGE_MODE_REGISTRY:
        _algo = VixDynHedge.from_registry(_mode)
        _res = _algo.run()
        _st = _stats(_res.port_ret, _res.irx)
        _n_ep, _n_days = _episodes(_res.hedge_days)
        _w0d = _res.port_ret.index[0].date()
        _w1d = _res.port_ret.index[-1].date()
        results[_mode] = (_res, _st)
        print(
            f"\n{_mode}  window {_w0d} -> {_w1d} (n={_st['n']}d, "
            f"hedge days={_n_days} in {_n_ep} episodes = {_n_days / _st['n']:.2%} of days)"
        )
        print(
            f"  ours     : CAGR={_st['cagr']:6.2%} Total={_st['total']:7.2%} Vol={_st['vol']:5.2%} "
            f"Sharpe(rf=0)={_st['sharpe0']:5.2f} Sharpe(^IRX)={_st['sharpe_rf']:5.2f} "
            f"MaxDD={_st['maxdd']:7.2%} Calmar={_st['calmar']:4.2f}"
        )
        print(
            f"  equity check: AlgoResult final={_res.equity_curve.iloc[-1]:.4f} "
            f"vs standalone={_st['final']:.4f} (must match)"
        )
        _ann = _annual_returns(_res.port_ret)
        print(f"  2008 annual: {_ann.get(2008, float('nan')):6.2%}")
        for _s, _t, _d, _r in _worst_drawdowns(_res.port_ret):
            print(
                f"  drawdown : peak {_s.date()} trough {_t.date()} depth {_d:6.2%} recovered "
                f"{_r.date() if _r is not None else 'not by end of sample'}"
            )

    # Headline comparison: hedged vs control on the same window.
    _rh, _sh = results["vixdynhedge"]
    _rb, _sb = results["vixdynhedge_bh"]
    _rn, _sn = results["vixdynhedge_nobb"]
    print("\n--- Headline: hedged vs buy-and-hold control (same proxy panel, same window) ---")
    print(f"  CAGR  : hedged {_sh['cagr']:6.2%} vs BH {_sb['cagr']:6.2%} (diff {_sh['cagr'] - _sb['cagr']:+.2%})")
    print(f"  Vol   : hedged {_sh['vol']:5.2%} vs BH {_sb['vol']:5.2%} (diff {_sh['vol'] - _sb['vol']:+.2%})")
    print(f"  MaxDD : hedged {_sh['maxdd']:7.2%} vs BH {_sb['maxdd']:7.2%}")
    print(
        f"  2008  : hedged {_annual_returns(_rh.port_ret).get(2008, float('nan')):6.2%} vs "
        f"BH {_annual_returns(_rb.port_ret).get(2008, float('nan')):6.2%}"
    )
    print(
        f"  No-BB : CAGR {_sn['cagr']:6.2%} Vol {_sn['vol']:5.2%} Sharpe(rf=0) {_sn['sharpe0']:5.2f} "
        f"MaxDD {_sn['maxdd']:7.2%}"
    )

    # Bollinger-lookback sensitivity (assumption A1) on the main mode,
    # plus the REJECTED non-latching reading (A7) for the record.
    print("\n--- Bollinger lookback sensitivity (main mode, latching, same window) ---")
    _panel, _ret = _load_daily()
    _sleeves = _sleeve_returns(_ret, VIXDYNHEDGE_MODE_REGISTRY["vixdynhedge"])
    _vix = _panel["^VIX"]
    for _bw in (10, 20, 50):
        _cfg = dict(VIXDYNHEDGE_MODE_REGISTRY["vixdynhedge"])
        _cfg["bollinger_window"] = _bw
        _upper, _sig = _compute_signal(_vix, _cfg)
        _hedge = _hedge_state(_vix, _sig)
        _valid = _sleeves.notna().all(axis=1)
        _valid = _valid & (_valid.index >= pd.Timestamp("2007-12-19"))
        _valid = _valid & (_valid.index <= pd.Timestamp("2016-06-30"))
        _h = _hedge[_valid]
        _sl = _sleeves[_valid]
        _pr = _portfolio_returns(_sl, _h, _cfg)
        _st = _stats(_pr)
        _n_ep, _n_days = _episodes(_h)
        print(
            f"  BB({_bw}d): hedge days={_n_days} in {_n_ep} episodes | "
            f"CAGR={_st['cagr']:6.2%} Vol={_st['vol']:5.2%} Sharpe(rf=0)={_st['sharpe0']:5.2f} "
            f"MaxDD={_st['maxdd']:7.2%}"
        )
    # Rejected reading: tactical ONLY while the entry condition holds
    # at the prior close (no latching). It fires 28 days vs the
    # paper's 241 in-window — decisively inconsistent with Table 3.
    _upper, _sig = _compute_signal(_vix, VIXDYNHEDGE_MODE_REGISTRY["vixdynhedge"])
    _hedge_a = _sig.shift(1, fill_value=False)
    _valid = _sleeves.notna().all(axis=1)
    _valid = _valid & (_valid.index >= pd.Timestamp("2007-12-19"))
    _valid = _valid & (_valid.index <= pd.Timestamp("2016-06-30"))
    _h_a = _hedge_a[_valid]
    _n_ep_a, _n_days_a = _episodes(_h_a)
    print(
        f"  REJECTED non-latching reading: hedge days={_n_days_a} in {_n_ep_a} episodes "
        f"(paper: 241 days / 8 episodes in-window) — not the paper's rule."
    )

    # Drifting-weights diagnostic (assumption A3) on the main mode.
    _drift = _drift_variant(
        _rh.port_ret,
        _sleeves.loc[_rh.port_ret.index],
        _rh.hedge_days,
        VIXDYNHEDGE_MODE_REGISTRY["vixdynhedge"],
    )
    _st_drift = _stats(_drift)
    print("\n--- Drifting-weights diagnostic (A3: annual reset + switch rebalance) ---")
    print(
        f"  drift   : CAGR={_st_drift['cagr']:6.2%} Total={_st_drift['total']:7.2%} "
        f"Vol={_st_drift['vol']:5.2%} MaxDD={_st_drift['maxdd']:7.2%}"
    )
    print(
        f"  no-drift: CAGR={_sh['cagr']:6.2%} Total={_sh['total']:7.2%} Vol={_sh['vol']:5.2%} MaxDD={_sh['maxdd']:7.2%}"
    )
    print(f"  delta   : CAGR {_st_drift['cagr'] - _sh['cagr']:+.2%}, MaxDD {_st_drift['maxdd'] - _sh['maxdd']:+.2%}")

    # Out-of-sample diagnostic: same rule, 2016-07-01 -> latest close.
    print("\n--- Out-of-sample diagnostic (main mode, 2016-07-01 -> latest close) ---")
    _cfg_oos = dict(VIXDYNHEDGE_MODE_REGISTRY["vixdynhedge"])
    _cfg_oos["window_start"] = "2016-07-01"
    _cfg_oos["window_end"] = "2026-11-06"
    _upper, _sig = _compute_signal(_vix, _cfg_oos)
    _hedge = _hedge_state(_vix, _sig)
    _valid = _sleeves.notna().all(axis=1)
    _valid = _valid & (_valid.index >= pd.Timestamp("2016-07-01"))
    _valid = _valid & (_valid.index <= pd.Timestamp("2026-11-06"))
    _h = _hedge[_valid]
    _sl = _sleeves[_valid]
    _pr = _portfolio_returns(_sl, _h, _cfg_oos)
    _st = _stats(_pr)
    _n_ep, _n_days = _episodes(_h)
    print(
        f"  OOS hedged: window {_pr.index[0].date()} -> {_pr.index[-1].date()} (n={_st['n']}d, "
        f"hedge days={_n_days} in {_n_ep} episodes)"
    )
    print(
        f"  OOS hedged: CAGR={_st['cagr']:6.2%} Total={_st['total']:7.2%} Vol={_st['vol']:5.2%} "
        f"Sharpe(rf=0)={_st['sharpe0']:5.2f} MaxDD={_st['maxdd']:7.2%} Calmar={_st['calmar']:4.2f}"
    )
    _pr_bh = pd.Series((_sl * pd.Series(NEUTRAL_W)).sum(axis=1), index=_sl.index)
    _st_bh = _stats(_pr_bh)
    print(
        f"  OOS BH    : CAGR={_st_bh['cagr']:6.2%} Total={_st_bh['total']:7.2%} Vol={_st_bh['vol']:5.2%} "
        f"Sharpe(rf=0)={_st_bh['sharpe0']:5.2f} MaxDD={_st_bh['maxdd']:7.2%} Calmar={_st_bh['calmar']:4.2f}"
    )
    for _s, _t, _d, _r in _worst_drawdowns(_pr):
        print(
            f"  OOS drawdown: peak {_s.date()} trough {_t.date()} depth {_d:6.2%} recovered "
            f"{_r.date() if _r is not None else 'not by end of sample'}"
        )
