#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Jiang-Qi-Tang-Huang fundamental timing ("It Takes Two to Tango", 2018).

Implements the MA-timed fundamental long-short strategy from Fuwei Jiang
(姜富伟), Xinlin Qi, Guohao Tang and Nan Huang, "It Takes Two to Tango:
Fundamental Timing in Stock Market" (SSRN 3252887, first draft Jun 2016,
this draft Sep 2018). Authors: Central University of Finance and
Economics (Beijing), ICBC Global Market Dept. (Beijing), Hunan University,
Harvest Fund Management (Beijing).

SOURCE:
  - Paper: Jiang, Qi, Tang & Huang (2018), "It Takes Two to Tango:
    Fundamental Timing in Stock Market", SSRN 3252887.
  - URL: https://ssrn.com/abstract=3252887
  - Replication status: LABELED RECONSTRUCTION + ADAPTATION. The paper's
    rules are fully public and exact (eq. 5-8, section 2.2-2.3); we adapt
    the universe from all Chinese A-shares to PIT S&P 500 (the paper also
    tests the strategy on the U.S. market and finds it profitable there,
    so a U.S. implementation is paper-sanctioned) and use the library's
    PIT TTM fundamentals (2016+, so our window is 2017-2026 vs the
    paper's 2001-2017).
  - What was implemented (paper sections 2.2-2.3, eq. 5-8):
    - At each end of June (year t+1): rank stocks into deciles on lagged
      fundamentals (fiscal year ending in calendar year t; >=6-month lag,
      no lookahead). Fundamentals: BM = book/market, EP = earnings/price,
      GP = gross profit/total assets (Novy-Marx), ROA = net income/total
      assets. Long leg = Decile 10 (high), Short leg = Decile 1 (low).
      Value-weighted legs (paper's primary; Table 1), held July->June.
    - MA(L) timing per leg on the decile index LEVEL P_{s,t}: timing
      indicator = 1 if P_{s,t-1} > MA_{s,t-1,L} (uptrend), else 0 (eq. 6),
      L = 20 (paper's main spec; 10/50/100/200 robustness in paper).
    - Long_MA,t = R_L,t if uptrend else r_f,t (eq. 7); Short_MA,t = R_S,t
      if P_S below its MA (downtrend) else r_f,t (eq. 8); the strategy is
      DIF_t = Long_MA,t - Short_MA,t, a zero-cost timed spread.
  - Our deviations (documented): PIT S&P 500 (~500 large-cap names) vs
    all A-shares; fundamentals from the library's PIT TTM panel
    (equity/eps_ttm/ni_ttm/gp_ttm/ta/shares) with EP = ni_ttm/mcap;
    financials not excluded (no sector map; paper excludes them);
    negative-book names excluded per the paper; decile index chained
    across holding years (paper rebases each July; chaining avoids a
    20-day dead zone every July and the MA is identical after warmup);
    BIL for r_f; signals computed at close t applied to t+1 (paper eq. 6
    already embeds this one-day shift: P_{t-1} -> trade t).
  - Representation: the paper's object is the DIF spread of two timed
    sleeves, so X_d carries synthetic LONG_LEG/SHORT_LEG columns whose
    daily returns embed the MA timing (exactly eq. 7-8), with constant
    B_d = +1/-1/0. No extra execution shift is applied in main() because
    the t->t+1 timing is already inside the leg series per eq. 6.
  - Validation: paper (China A-shares, 2001:07-2017:12, value-weighted,
    MA(20)): timed spread ann. returns 34.33% (BM) / 41.07% (EP) /
    37.61% (GP) / 38.72% (ROA); Sharpe 1.26-1.35; improvements over
    buy-and-hold spreads +24.63% (BM) to +33.70% (EP), all sig. at 1%;
    FF5 alphas 34.66%-45.52%. U.S. market: "profitable... but annualized
    returns are less than those in the Chinese market."
    Ours (PIT S&P 500, 2017-07-03->2026-10-09, value-weighted deciles):
      mode       timed spread (CAGR/Sharpe/MaxDD)   untimed B&H spread
      tango_bm    0.45% /  0.02 / -42.70%            -8.84% / -0.39 / -66.71%
      tango_ep   -2.61% / -0.12 / -53.68%           -12.91% / -0.59 / -74.30%
      tango_gp    6.07% /  0.27 / -43.81%             2.57% /  0.12 / -53.64%
      tango_roa   6.80% /  0.32 / -45.79%             4.61% /  0.26 / -42.80%
    Honest verdict: the MECHANISM replicates -- MA(20) timing adds
    +2.2pp (ROA) to +10.3pp (EP) of CAGR and cuts MaxDD by 10-24pp on all
    four spreads, with Sharpe up on all four. The LEVELS do not transfer:
    S&P 500 large-cap value spreads were flat-to-negative 2017-2026
    (growth's decade), so even the timed BM/EP spreads sit near zero --
    the paper's own U.S. caveat ("profitable but less than China"),
    compounded by large-cap-only and a shorter window. Kept as a labeled
    adaptation with the untimed baseline shown.

ALGORITHM INTUITION:
  Fundamental sorting picks the right stocks (cheap/profitable vs
  expensive/junk) but holding them through every tape wastes the premium
  on reversals: the paper shows most of the timing gain comes from the
  SHORT leg -- the MA filter "successfully remov[es] stocks that are about
  to rebound", i.e. it covers junk shorts before violent bear-market
  rallies and re-shorts them after. Timing each leg on its OWN trend
  (rather than timing the market) keeps the spread dollar-neutral while
  dodging the legs' idiosyncratic drawdowns. It takes two to tango: the
  cross-sectional signal chooses direction, the time-series signal
  chooses when.

WHEN IT WORKS:
  Trending tapes with sustained junk selloffs: the short leg stays below
  its MA20 for months (2022), harvesting the full short premium while the
  long leg compounds. Sharp factor rotations where one leg breaks trend:
  the MA exits that leg into T-bills instead of riding the reversal.
WHEN IT DOESN'T:
  Whipsaw markets where both legs chop around their MA20: the 20-day
  filter trades too often and both sleeves sit in T-bills earning ~zero
  while the untimed spread drifts. Violent V-reversals: MA20 exits the
  long leg at the bottom and covers the short leg at the top, then
  re-enters late -- the classic trend-filter whipsaw, on both legs at
  once. Low-dispersion large-cap universes (S&P 500): decile spreads are
  thin to begin with, so timing a thin spread yields a thin DIF.

PAPER-UNIQUE ITEMS:
  - Timing the LEGS, not the market: each fundamental decile gets its own
    MA(20) on its own index level. The long leg is timed as a long
    (in when P>MA), the short leg as a short (short when P<MA) --
    asymmetric by construction.
  - Inactive sleeves earn the risk-free rate (eq. 7-8), so DIF collapses
    gracefully: both-trending -> full spread; one flat -> single-leg
    carry; neither -> 0.
  - Magnitude: 4-8x the buy-and-hold spread premium (e.g. ROA 8.47% ->
    38.72%, +460%), FF5 alphas 34-45% -- among the largest documented
    timing augmentations of a cross-sectional anomaly.
  - Diagnostic: gains concentrate in the SHORT leg (covering junk before
    rebounds), and in high-ivol/high-illiquidity names -- uncertainty and
    arbitrage frictions are the paper's explanation.

DRAWDOWN ANATOMY (all [observed], PIT S&P 500, 2017-07->2026-10):
  - All four modes: worst drawdown starts Mar 2020 (COVID crash):
    BM -42.7% (Mar-Nov 2020), EP -53.7% (Mar 2020-Dec 2025),
    GP -43.8% (Mar 2020-Feb 2022), ROA -45.8% (Mar 2020-Jun 2022).
    Cause: violent V-shaped crash + rebound. Mechanism: MA20 broke on
    both legs at the bottom -- sleeves fled to T-bills, then re-entered
    late long into the rebound while junk (short leg) ripped hardest;
    the spread moved against the re-established position. The paper's
    documented whipsaw failure mode, on both legs simultaneously.
  - Lesson (also the paper's): the filter protects against grinding
    junk selloffs (2022: short leg stayed short, harvesting) but pays
    for it in V-reversals. On this window the 2020 whipsaw dominates
    every mode's MaxDD.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: research/china_hunt_20261012.md (validation table
    vs paper Tables 1-3)
  - Plots: plots/ (dashboard PNGs named by strategy)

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

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from investable_universe import members_on  # noqa: E402

from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [
        "data/french_rf_daily.parquet",
        "data/fundamentals_ttm_pit.parquet",
        "french_rf_daily.parquet",
        "fundamentals_ttm_pit.parquet",
    ],
    "csv": [],
}


# ---------------------------------------------------------------------------
# Paper spec constants (Jiang-Qi-Tang-Huang 2018, SSRN 3252887)
# ---------------------------------------------------------------------------
MA_L = 20  # MA lag in days (paper's main spec, eq. 5)
FUND_MODES = {
    "tango_bm": "BM",  # book-to-market
    "tango_ep": "EP",  # earnings-to-price
    "tango_gp": "GP",  # gross profitability / total assets
    "tango_roa": "ROA",  # return on assets
}
LEG_COLS = ["LONG_LEG", "SHORT_LEG", "BIL"]


class TangoFundTiming(Algo):
    """Jiang-Qi-Tang-Huang (2018) MA-timed fundamental long-short spread."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="tango_bm", **kwargs):
        super().__init__(**kwargs)
        if mode not in FUND_MODES:
            raise ValueError(f"Unknown TangoFundTiming mode: {mode}")
        self.mode = mode
        self.fund = FUND_MODES[mode]
        self.tickers = list(LEG_COLS)
        self.investable = list(LEG_COLS)
        self.all_assets = list(LEG_COLS)

    @classmethod
    def from_registry(cls, mode="tango_bm", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown TangoFundTiming mode: {mode}")
        return cls(mode=mode, **kwargs)

    # ------------------------------------------------------------------
    # June formation: PIT deciles on lagged fundamentals (paper s. 2.2)
    # ------------------------------------------------------------------
    def _formation(self, closes, fund):
        """Return dict year -> (d10_members, d1_members, weights)."""
        junes = [d for d in sp.monthly_index() if d.month == 6 and d >= pd.Timestamp("2017-06-30")]
        out = {}
        for J in junes:
            tstr = J.date().isoformat()
            # last trading day of June at/before month-end
            jd = closes.index[closes.index <= J][-1]
            fund_tickers = set(fund["equity"].columns)
            for _m in ["ni_ttm", "gp_ttm", "ta", "shares"]:
                fund_tickers &= set(fund[_m].columns)
            members = [t for t in members_on("sp500", tstr) if t in closes.columns and t in fund_tickers]
            if len(members) < 100:
                continue
            frow = {}
            for metric in ["equity", "ni_ttm", "gp_ttm", "ta", "shares"]:
                if metric in fund:
                    frow[metric] = fund[metric].loc[J, members]
                else:
                    frow[metric] = pd.Series(np.nan, index=members)
            px = closes.loc[jd, members]
            shares = frow["shares"]
            mcap = px * shares
            ta = frow["ta"]
            with np.errstate(divide="ignore", invalid="ignore"):
                vals = {
                    "BM": frow["equity"] / mcap,
                    "EP": frow["ni_ttm"] / mcap,
                    "GP": frow["gp_ttm"] / ta,
                    "ROA": frow["ni_ttm"] / ta,
                }[self.fund]
            ok = (
                vals.notna()
                & mcap.notna()
                & (mcap > 0)
                & ta.notna()
                & (ta > 0)
                & frow["equity"].notna()
                & (frow["equity"] > 0)
            )  # paper: drop negative book
            cand = vals[ok].dropna()
            if len(cand) < 100:
                continue
            dec = pd.qcut(cand, 10, labels=False, duplicates="drop")
            d10 = dec[dec == 9].index.tolist()
            d1 = dec[dec == 0].index.tolist()
            if not d10 or not d1:
                continue
            w10 = mcap.loc[d10] / mcap.loc[d10].sum()  # value-weighted
            w1 = mcap.loc[d1] / mcap.loc[d1].sum()
            out[J.year] = (d10, d1, w10, w1, jd)
        return out

    # ------------------------------------------------------------------
    # Daily legs + MA(20) timing (paper s. 2.3, eq. 5-8)
    # ------------------------------------------------------------------
    def _legs(self, closes, fund, rf_d):
        form = self._formation(closes, fund)
        if not form:
            return None
        rets = closes.pct_change(fill_method=None)
        # holding years: July(year) -> June(year+1)
        start = min(jd for (_, _, _, _, jd) in form.values())
        days = closes.index[closes.index > start]
        rl = pd.Series(0.0, index=days)
        rs = pd.Series(0.0, index=days)
        for yr, (d10, d1, w10, w1, jd) in sorted(form.items()):
            h0 = jd + pd.Timedelta(days=1)
            h1 = pd.Timestamp(yr + 1, 6, 30)
            seg = days[(days >= h0) & (days <= h1)]
            if len(seg) == 0:
                continue
            r10 = (
                rets.loc[seg, d10]
                .mul(w10, axis=1)
                .sum(axis=1)
                .div(rets.loc[seg, d10].notna().mul(w10, axis=1).sum(axis=1).replace(0, np.nan))
            )
            r1 = (
                rets.loc[seg, d1]
                .mul(w1, axis=1)
                .sum(axis=1)
                .div(rets.loc[seg, d1].notna().mul(w1, axis=1).sum(axis=1).replace(0, np.nan))
            )
            rl.loc[seg] = r10.fillna(0.0).values
            rs.loc[seg] = r1.fillna(0.0).values
        lvl_l = (1.0 + rl).cumprod()
        lvl_s = (1.0 + rs).cumprod()
        ma_l = lvl_l.rolling(MA_L).mean()
        ma_s = lvl_s.rolling(MA_L).mean()
        # eq. 6: signal at close t-1 applied to day t
        sig_l = (lvl_l.shift(1) > ma_l.shift(1)).fillna(False)
        sig_s_down = (lvl_s.shift(1) < ma_s.shift(1)).fillna(False)
        rf = rf_d.reindex(days).fillna(0.0)
        # eq. 7-8: timed sleeve returns (inactive -> risk-free)
        L = pd.Series(np.where(sig_l, rl, rf), index=days)
        S = pd.Series(np.where(sig_s_down, rs, rf), index=days)
        self._raw = {"rl": rl, "rs": rs, "sig_l": sig_l, "sig_s_down": sig_s_down}
        return L, S, rf

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        if prices_daily is not None:
            closes = prices_daily.astype(float).sort_index()
        else:
            closes, _ = sp.load_ohlcv()
        fund = pd.read_parquet(ensure_cache("fundamentals_ttm_pit.parquet"))
        # fund columns are (metric, ticker); pivot to metric -> df
        metrics = sorted(set(c[0] for c in fund.columns))
        fp = {m: fund[m] for m in metrics}
        rf_d = pd.read_parquet(ensure_cache("french_rf_daily.parquet"))["RF"] / 100.0
        legs = self._legs(closes, fp, rf_d)
        if legs is None:
            raise RuntimeError("tango: no formation produced legs")
        L, S, rf = legs
        X_d = pd.DataFrame(index=L.index, columns=LEG_COLS, dtype=float)
        X_d["LONG_LEG"] = 1.0 + L
        X_d["SHORT_LEG"] = 1.0 + S
        X_d["BIL"] = 1.0 + rf
        # paper's DIF = Long_MA - Short_MA; timing already inside the leg
        # series (eq. 6: signal at t-1 applied to day t), so weights are
        # constant and no further execution shift is needed.
        first = L.first_valid_index()
        B_d = pd.DataFrame(0.0, index=L.index, columns=LEG_COLS)
        idx = B_d.index[B_d.index >= first]
        B_d.loc[idx, "LONG_LEG"] = 1.0
        B_d.loc[idx, "SHORT_LEG"] = -1.0
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # Self-loads the S&P 500 OHLCV panel: the runner's S is an ETF panel
        # with no S&P members, so every June formation had <100 names and
        # the strategy raised "no formation produced legs".
        return self.run_daily_direct(None)

    def required_tickers(self):
        return ["SPY"]


MODE_REGISTRY = {k: TangoFundTiming for k in FUND_MODES}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TangoFundTiming": ["tango_bm", "tango_ep", "tango_gp", "tango_roa"]}


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("JIANG-QI-TANG-HUANG (2018) FUNDAMENTAL TIMING -- 'IT TAKES TWO TO TANGO'")
    print("Paper (China A-shares 2001-2017, MA20, VW): timed spread 34-41%/yr,")
    print("  Sharpe 1.26-1.35; US: profitable but smaller. Ours: PIT S&P 500.")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        algo = TangoFundTiming.from_registry(mode)
        res = algo.run()
        # No shift: MA timing (signal t-1 -> day t) already inside leg series.
        port = (res.B * (res.X - 1)).sum(axis=1)
        port = port[res.B.abs().sum(axis=1) > 0]
        eq = (1 + port).cumprod()
        stats = compute_stats(eq)
        (res.X["LONG_LEG"] - 1 != 0).mean()
        print(f"\n--- {mode} ---")
        print(f"  traded {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  MaxDD {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
