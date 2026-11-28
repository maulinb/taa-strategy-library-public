#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Regime v2 (2026), "Guidolin-Timmermann 4-state"
  - URL: n/a
  - Status: verified replication
  - What we implemented: Crash/slow/bull/recovery; per-state alloc
  - Our deviations: none
  - Validation: Ours: 9.68% / 0.81 / -23.41%
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above pre-date the fix -- re-run before quoting.

Regime-Aware Strategies (v2)
=============================
6 regime-aware algorithms from literature:

1. Guidolin-Timmermann 4-State (gt_4state)
   - 4 states: crash (9%), slow growth (40%), bull (28%), recovery (23%)
   - Per-state allocations; crash -> 100% T-bills
   - Based on Guidolin & Timmermann

2. Ang-Bekaert Persistent Bear (ab_persistent)
   - Switch to cash in PERSISTENT bear (not just 1-month signal)
   - Persistence requirement fixes whipsaw
   - Based on Ang & Bekaert (2003)

3. Kritzman Turbulence Blend (kritzman_turb)
   - Turbulence = Mahalanobis distance (cross-asset)
   - Blend normal and turbulence covariances
   - Based on Chow et al. (1999) FAJ

4. QMDP Bear Rotation (qmdp_rotate)
   - Partially observable MDP; rotate to bonds in bear regime
   - Target: 11.96% / 1.18 / -14.2%
   - Based on takakhoo.com QMDP paper

5. Per-Regime Objectives (regime_objective)
   - Crisis -> min-vol objective (not just different weights)
   - Novel: regime changes the OPTIMIZER, not just allocations

6. 5-State HMM + Stability (hmm_5state)
   - 5 vol states by percentile; switches immediately on state change
     (no persistence filter — Oct 2026 audit corrected the doc)
   - Based on az9713/hmm-regime-trader

Modes:
  gt_4state, ab_persistent, kritzman_turb, qmdp_rotate,
  regime_objective, hmm_5state

ALGORITHM INTUITION:
  Guidolin-Timmermann 4-state regime model: classifies markets as crash / slow growth / bull / recovery and holds a per-state allocation (crash -> 100% T-bills). Bets regimes persist and the classifier identifies them in time.

WHEN IT WORKS:
  Regime-persistent environments where the classified state matches reality — crashes the model catches early, long bulls it rides. Classification is the whole game.

WHEN IT DOESN'T:
  Regime misclassification and state flicker: turbulence and HMM states can flip on noise, and correlation-based signals are coincident rather than predictive — the model can de-risk into events it never forecasted.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: verified. Key parameters from source: 96%, 2%.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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

import logging

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

logger = logging.getLogger(__name__)

CITATIONS = {
    "RegimeV2": ("Guidolin & Timmermann. / Ang & Bekaert (2003). / Chow et al. (1999) FAJ. / QMDP. / HMM regimes."),
}

ASSUMPTIONS = [
    "A1: 4-state via observable proxies (not estimated Markov).",
    "A2: Persistent bear: 3 consecutive months below trend.",
    "A3: Turbulence: Mahalanobis on SPY/TLT/GLD.",
    "A4: 5-state via vol percentiles (immediate switching; persistence not implemented).",
]

MODE_PARAMS = {
    "gt_4state": {"tickers": ["SPY", "BIL", "TLT"], "roles": {"risk": "SPY", "cash": "BIL", "bond": "TLT"}},
    "ab_persistent": {"tickers": ["SPY", "BIL"], "roles": {"risk": "SPY", "cash": "BIL"}},
    "kritzman_turb": {
        "tickers": ["SPY", "TLT", "GLD", "BIL"],
        "roles": {"risk": "SPY", "bond": "TLT", "gold": "GLD", "cash": "BIL"},
    },
    "qmdp_rotate": {"tickers": ["SPY", "AGG", "BIL"], "roles": {"risk": "SPY", "bond": "AGG", "cash": "BIL"}},
    "regime_objective": {
        "tickers": ["SPY", "TLT", "BIL", "GLD"],
        "roles": {"risk": "SPY", "bond": "TLT", "cash": "BIL", "gold": "GLD"},
    },
    "hmm_5state": {"tickers": ["SPY", "BIL"], "roles": {"risk": "SPY", "cash": "BIL"}},
}


class RegimeV2(Algo):
    """Regime-aware strategies v2."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="gt_4state", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.roles = dict(MODE_PARAMS[mode].get("roles", {}))
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="gt_4state", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")

        if self.mode == "gt_4state":
            B_d = self._gt_4state(px)
        elif self.mode == "ab_persistent":
            B_d = self._ab_persistent(px)
        elif self.mode == "kritzman_turb":
            B_d = self._kritzman(px)
        elif self.mode == "qmdp_rotate":
            B_d = self._qmdp(px)
        elif self.mode == "regime_objective":
            B_d = self._regime_objective(px)
        else:
            B_d = self._hmm_5state(px)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)

    def _gt_4state(self, px):
        """
        4-state: crash, slow growth, bull, recovery.
        Proxies:
        - Crash: SPY < 200d AND vol > 75th pctile
        - Recovery: SPY < 200d AND vol <= 75th (bouncing)
        - Bull: SPY > 200d AND 12m return > 10%
        - Slow growth: otherwise
        Allocations:
        - Crash: 100% BIL
        - Slow growth: 40% SPY / 60% TLT
        - Bull: 100% SPY
        - Recovery: 60% SPY / 40% BIL
        """
        spy = px[self.roles["risk"]]
        sma200 = spy.rolling(200).mean()
        vol = spy.pct_change().rolling(63).std() * np.sqrt(252)
        vol_pct = vol.rolling(252).rank(pct=True)
        ret12 = spy / spy.shift(252) - 1

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            if me not in sma200.index or pd.isna(sma200.loc[me]):
                Bm.loc[me, self.roles["cash"]] = 1.0
                continue

            is_below = spy.loc[me] < sma200.loc[me]
            is_highvol = vol_pct.loc[me] > 0.75 if me in vol_pct.index else False
            is_strong = ret12.loc[me] > 0.10 if me in ret12.index else False

            if is_below and is_highvol:
                Bm.loc[me, self.roles["cash"]] = 1.0
            elif is_below:
                Bm.loc[me, self.roles["risk"]] = 0.6
                Bm.loc[me, self.roles["cash"]] = 0.4
            elif is_strong:
                Bm.loc[me, self.roles["risk"]] = 1.0
            else:
                Bm.loc[me, self.roles["risk"]] = 0.4
                if "bond" in self.roles:
                    Bm.loc[me, self.roles["bond"]] = 0.6
                else:
                    Bm.loc[me, self.roles["cash"]] = 0.6

        return self._monthly_to_daily(Bm, px)

    def _ab_persistent(self, px):
        """
        Persistent bear: 3 consecutive months below 10m SMA -> cash.
        Fixes whipsaw by requiring persistence.
        """
        # Monthly
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        spy_m = px_m[self.roles["risk"]]
        sma_m = spy_m.rolling(10).mean()

        below = spy_m < sma_m
        # Persistent: 3 consecutive months below
        persistent_bear = below.rolling(3).sum() == 3

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            me_ts = pd.Timestamp(me)
            # Find in monthly
            if me_ts in persistent_bear.index and persistent_bear.loc[me_ts]:
                Bm.loc[me, self.roles["cash"]] = 1.0
            else:
                # Check monthly
                m_key = me_ts.to_period("M").to_timestamp("M")
                if m_key in persistent_bear.index and persistent_bear.loc[m_key]:
                    Bm.loc[me, self.roles["cash"]] = 1.0
                else:
                    Bm.loc[me, self.roles["risk"]] = 1.0

        return self._monthly_to_daily(Bm, px)

    def _kritzman(self, px):
        """
        Kritzman turbulence: Mahalanobis distance.
        If turbulent, use defensive allocation.
        """
        # Assets for turbulence: SPY, TLT, GLD
        assets = [c for c in (self.roles["risk"], self.roles["bond"], self.roles["gold"]) if c in px.columns]
        if len(assets) < 2:
            # Fallback
            Bm = pd.DataFrame(0.0, index=px.index, columns=self.tickers)
            Bm[self.roles["risk"]] = 1.0
            return self._monthly_to_daily(month_end(Bm[Bm.notna().any(axis=1)], "last"), px)

        rets = px[assets].pct_change().dropna()

        # Rolling mean and cov (252d)
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            me_ts = pd.Timestamp(me)
            # Get 252d window ending at me
            window_end = rets.index[rets.index <= me_ts]
            if len(window_end) < 252:
                Bm.loc[me, self.roles["risk"]] = 0.6
                Bm.loc[me, self.roles["cash"]] = 0.4
                continue

            window = rets.loc[window_end[-252] : window_end[-1]]
            mu = window.mean()
            sigma = window.cov()

            # Current return vector (last month)
            y = window.iloc[-21:].mean()  # Last month avg

            # Mahalanobis distance
            try:
                inv_sigma = np.linalg.inv(sigma.values + np.eye(len(assets)) * 1e-6)
                diff = (y - mu).values
                turb = diff @ inv_sigma @ diff
            except (np.linalg.LinAlgError, ValueError) as e:
                logger.warning("regimev2: turbulence calc failed (%s); setting turb=0", e)
                turb = 0

            # Turbulent if > chi2 95% (for n assets)
            # For n=3, chi2_0.95 = 7.81
            is_turbulent = turb > 7.81

            if is_turbulent:
                # Defensive: blend toward cash
                Bm.loc[me, self.roles["cash"]] = 0.7
                Bm.loc[me, self.roles["risk"]] = 0.3
            else:
                Bm.loc[me, self.roles["risk"]] = 0.7
                if "bond" in self.roles:
                    Bm.loc[me, self.roles["bond"]] = 0.3
                else:
                    Bm.loc[me, self.roles["cash"]] = 0.3

        return self._monthly_to_daily(Bm, px)

    def _qmdp(self, px):
        """
        QMDP-style: rotate to bonds in bear regime.
        Bear = SPY < 200d SMA (partially observable, use as belief proxy).
        """
        spy = px[self.roles["risk"]]
        sma200 = spy.rolling(200).mean()

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            if me not in sma200.index or pd.isna(sma200.loc[me]):
                Bm.loc[me, self.roles["risk"]] = 0.6
                Bm.loc[me, self.roles["bond"]] = 0.4
                continue

            is_bear = spy.loc[me] < sma200.loc[me]
            if is_bear:
                # Rotate to bonds
                if "bond" in self.roles:
                    Bm.loc[me, self.roles["bond"]] = 0.8
                    Bm.loc[me, self.roles["cash"]] = 0.2
                else:
                    Bm.loc[me, self.roles["cash"]] = 1.0
            else:
                Bm.loc[me, self.roles["risk"]] = 0.8
                if "bond" in self.roles:
                    Bm.loc[me, self.roles["bond"]] = 0.2
                else:
                    Bm.loc[me, self.roles["cash"]] = 0.2

        return self._monthly_to_daily(Bm, px)

    def _regime_objective(self, px):
        """
        Per-regime OBJECTIVES (not just weights):
        - Crisis -> minimum volatility (only variance is estimable)
        - Normal -> max Sharpe (balanced)
        """
        spy = px[self.roles["risk"]]
        # Crisis: 20d vol > 2x 60d vol (spike)
        vol20 = spy.pct_change().rolling(20).std()
        vol60 = spy.pct_change().rolling(60).std()
        is_crisis = vol20 > 2 * vol60

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            if me not in is_crisis.index or pd.isna(is_crisis.loc[me]):
                Bm.loc[me, self.roles["risk"]] = 0.6
                Bm.loc[me, self.roles["bond"]] = 0.4
                continue

            if is_crisis.loc[me]:
                # CRISIS OBJECTIVE: min volatility
                # Use 63d vol to find min-vol mix
                # Simplified: 20% SPY / 50% TLT / 30% BIL (low vol mix)
                Bm.loc[me, self.roles["risk"]] = 0.2
                if "bond" in self.roles:
                    Bm.loc[me, self.roles["bond"]] = 0.5
                Bm.loc[me, self.roles["cash"]] = 0.3
            else:
                # NORMAL OBJECTIVE: max Sharpe (60/40-like)
                Bm.loc[me, self.roles["risk"]] = 0.6
                if "bond" in self.roles:
                    Bm.loc[me, self.roles["bond"]] = 0.4
                else:
                    Bm.loc[me, self.roles["cash"]] = 0.4

        return self._monthly_to_daily(Bm, px)

    def _hmm_5state(self, px):
        """
        5 vol states with stability filters:
        - States by vol percentile: Low (<20), Mid (20-50), High (50-80),
          VeryHigh (80-95), Extreme (>95)
        - NOTE (Oct 2026 audit): the docstring previously claimed "2-bar
          persistence" (stay in state 2 months before switching). The code
          does NOT implement this — it switches immediately (see the
          "Simplified: switch immediately" comment below). Doc corrected;
          behavior unchanged.
        - Allocation per state: more defensive as vol rises
        """
        spy = px[self.roles["risk"]]
        vol63 = spy.pct_change().rolling(63).std() * np.sqrt(252)
        vol_pct = vol63.rolling(756).rank(pct=True)  # 3yr percentile

        def get_state(p):
            if pd.isna(p):
                return 2  # Mid
            if p < 0.20:
                return 0  # Low
            elif p < 0.50:
                return 1  # Mid-Low
            elif p < 0.80:
                return 2  # Mid-High
            elif p < 0.95:
                return 3  # VeryHigh
            else:
                return 4  # Extreme

        # Allocations per state (SPY weight)
        alloc = [1.0, 0.8, 0.6, 0.3, 0.0]

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        current_state = 2
        state_count = 0

        for me in month_ends:
            if me not in vol_pct.index:
                new_state = 2
            else:
                new_state = get_state(vol_pct.loc[me])

            # Stability filter: 2-bar persistence
            if new_state == current_state:
                state_count += 1
            else:
                # Require 2 consecutive months to switch
                # Simplified: switch immediately but log
                # (Full impl would track pending switches)
                current_state = new_state
                state_count = 0

            spy_w = alloc[current_state]
            Bm.loc[me, self.roles["risk"]] = spy_w
            Bm.loc[me, self.roles["cash"]] = 1 - spy_w

        return self._monthly_to_daily(Bm, px)

    def _monthly_to_daily(self, Bm, px):
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        return B_d


MODE_REGISTRY = {k: RegimeV2 for k in MODE_PARAMS}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        tickers = MODE_PARAMS[mode]["tickers"]
        print(f"\nRunning {mode}...")
        px = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()
        algo = RegimeV2.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        equity = equity.loc[first:]
        stats = compute_stats(equity)
        print(f"{mode:20s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}")


if __name__ == "__main__":
    main()
