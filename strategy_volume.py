#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Volume (2026), "Lee-Swaminathan volume momentum (JF 2000)"
  - URL: https://ssrn.com/abstract=92589
  - Status: labeled reconstruction (ls_volmom); standard indicator
    implementations (obv_ma, chaikin_mf, mfi_rev); derivative overlay
    (vol_filter_overlay, our construction)
  - What we implemented: ls_volmom ranks 4 ETFs (SPY/QQQ/IWM/VEA) by 12m
    return and, among positive-momentum names, boosts by a 63-trading-day
    PRICE-VOLATILITY proxy (std of daily returns x10), holding the top 2
    equal-weight, else BIL. obv_ma/chaikin_mf/mfi_rev are textbook
    indicator rules on SPY with BIL fallback.
  - Our deviations: (D1) Lee & Swaminathan (2000) sort CRSP stocks into
    independent 3x3 past-return x TURNOVER deciles; the code does NOT
    sort on turnover at all — it substitutes 63d price volatility as a
    "volume proxy" (comment in code: "High vol ~ high volume in
    practice"), which is an undocumented proxy, not the paper's sort.
    (D2) 4-ETF universe instead of the CRSP stock universe — the
    turnover interaction cannot be meaningfully estimated on 4 names.
    (D3) Long-only top-2 instead of the paper's decile long-short
    spread. The "verified replication / no deviations" claim previously
    in this file was false.
  - Validation: Ours: 11.18% / 0.64 / -30.86% (ls_volmom, previously
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above pre-date the fix -- re-run before quoting.
    measured) — reported as-is; not a paper replication.

Volume + Price Strategies
==========================
6 published volume+price algorithms. Zero in library — genuine gap.

Standalone:
1. Lee-Swaminathan volume-momentum (ls_volmom) — LABELED RECONSTRUCTION
   - Ranks 4 ETFs by 12m return; among positive-momentum names boosts by
     a 63d PRICE-VOLATILITY proxy (NOT the paper's turnover sort — D1)
   - Top 2 equal-weight, else BIL (long-only, not the paper's decile
     long-short)
   - JF 2000: +2-7%/yr over pure momentum (paper figure; ours is not a
     replication of it)

2. OBV MA system (obv_ma)
   - OBV = cumulative signed volume
   - Trade on OBV moving-average cross
   - Chong et al. (2011): "handsome returns" on ETFs

3. Chaikin Money Flow (chaikin_mf)
   - CMF(21) > 0 AND price > 21d SMA -> long
   - CMF < -0.15 OR price < 21d SMA -> cash
   - XLE: +46.9% vs +32.9% B&H; DD -29.6% vs -70%

4. MFI mean-reversion (mfi_rev)
   - MFI(14) volume-weighted RSI
   - Cross above 20 (oversold) -> buy; below 80 -> sell
   - 200-SMA gate prevents trend-fighting

Derivative overlay:
5. Volume Filter Overlay (vol_filter_overlay)
   - WRAPPER: takes any base strategy, adds volume confirmation
   - Base signal + volume > 1.5x avg -> confirm
   - Base signal + volume < 1.0x avg -> reduce to 50%
   - Keeps base intact; derivative adds the overlay
   - Usage: VolFilterOverlay(base_mode="adapt_lookback")

Modes: ls_volmom, obv_ma, chaikin_mf, mfi_rev, vol_filter_overlay

ALGORITHM INTUITION:
  Lee-Swaminathan (2000) volume momentum: the paper ranks by past return
  x turnover interaction — high-volume winners vs low-volume winners.
  OUR ls_volmom does NOT do the turnover sort; it proxies "volume" with
  63d price volatility on 4 ETFs (labeled reconstruction, D1-D3). The
  intuition it borrows is that trading activity reveals the conviction
  behind price trends.

WHEN IT WORKS:
  Trending markets where volume confirms price — breakouts on heavy volume, healthy accumulation. Volume filters cut false breakouts.

WHEN IT DOESN'T:
  Choppy, low-conviction markets where volume spikes on noise rather than information. Mean-reversion variants fight strong trends (the SMA gate is the only thing stopping that).

PAPER-UNIQUE ITEMS:
  ls_volmom is a labeled reconstruction, NOT a replication: the paper's
  turnover sort is replaced by a 63d price-volatility proxy (D1), the
  CRSP stock universe by 4 ETFs (D2), the decile long-short spread by a
  long-only top-2 (D3). obv_ma / chaikin_mf / mfi_rev are standard
  textbook indicator rules (not attributed replications of any single
  paper's trading rule). vol_filter_overlay is our own derivative
  construction. Nothing in this file is a verified replication.

DRAWDOWN ANATOMY:
  - needs review: no volume-specific drawdown episodes have been recorded
    yet. (A stale breadth paragraph was removed here Oct 12, 2026 — it
    belonged to a breadth file, not this one.) Candidate episodes to
    characterize on the next validation run: low-volume melt-ups where
    OBV/MFI rules exit early (opportunity cost), and volume-spike
    whipsaws where a single heavy-volume down day flips the monthly
    signal into a V-recovery.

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

import importlib
import logging
import os
import sys

import numpy as np
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IWM", "QQQ", "SPY", "VEA"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "Volume": ("Lee & Swaminathan (2000) JF. / Chong et al. (2011). / Chaikin Money Flow. / Quong & Soudack MFI."),
}

ASSUMPTIONS = [
    "A1: Volume from yfinance (may have gaps for old data).",
    "A2: OBV: cumulative sum of signed volume.",
    "A3: CMF(21): volume-weighted close location.",
    "A4: MFI(14): volume-weighted RSI.",
    "A5: Derivative overlay wraps any base strategy.",
]

MODE_PARAMS = {
    "ls_volmom": {"tickers": ["SPY", "QQQ", "IWM", "VEA", "BIL"]},
    "obv_ma": {"tickers": ["SPY", "BIL"]},
    "chaikin_mf": {"tickers": ["SPY", "BIL"]},
    "mfi_rev": {"tickers": ["SPY", "BIL"]},
    "vol_filter_overlay": {"tickers": ["SPY", "BIL"], "base": "adapt_lookback"},
}


class VolumeStrategy(Algo):
    """Volume + price strategies."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="obv_ma", base_mode=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)
        # For derivative overlay
        self.base_mode = base_mode or MODE_PARAMS[mode].get("base")

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="obv_ma", **kwargs):
        return cls(mode=mode, **kwargs)

    def _get_volume_data(self, ticker):
        """Get volume data for ticker."""
        try:
            data = yf.download(ticker, start="2005-01-01", auto_adjust=True, progress=False)
            if isinstance(data.columns, pd.MultiIndex):
                vol = data["Volume"][ticker] if ticker in data["Volume"].columns else data["Volume"].iloc[:, 0]
            else:
                vol = data["Volume"]
            return vol
        except Exception as e:
            logger.warning(f"[volume] yfinance download failed for {ticker} ({e})")
            return None

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        # Need volume data - fetch separately
        # prices_daily only has Close; get Volume via yfinance
        px = prices_daily[self.tickers].dropna(how="all")

        if self.mode == "ls_volmom":
            B_d = self._lee_swaminathan(px)
        elif self.mode == "obv_ma":
            B_d = self._obv_ma(px)
        elif self.mode == "chaikin_mf":
            B_d = self._chaikin(px)
        elif self.mode == "mfi_rev":
            B_d = self._mfi(px)
        elif self.mode == "vol_filter_overlay":
            B_d = self._vol_overlay(px)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def _get_spy_volume(self, px):
        """Get SPY volume aligned with px index."""
        try:
            vol = self._get_volume_data("SPY")
            if vol is not None:
                vol = vol.reindex(px.index, method="ffill")
                return vol
        except Exception as e:
            logger.warning(f"[volume] SPY volume alignment failed ({e})")
            pass
        # QF-07: no synthetic-volume fallback (constant 1e7 made the
        # volume signals meaningless); let the runner record the failure.
        raise RuntimeError("[volume] no SPY volume data available")

    def _lee_swaminathan(self, px):
        """
        Volume-conditioned momentum.
        Rank assets by 12m return; among winners, prefer high-volume;
        among losers, prefer high-volume (to short).
        For long-only: top 2 by (momentum rank + volume rank).
        """
        # Need volume for each ticker - simplified: use SPY volume as proxy
        # In full impl, would get volume per ticker
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        assets = [t for t in self.tickers if t != "BIL"]

        for me in month_ends:
            me_ts = pd.Timestamp(me)
            if me_ts not in px.index:
                continue
            idx = px.index.get_loc(me_ts)
            if idx < 252:
                Bm.loc[me, "BIL"] = 1.0
                continue

            # 12m momentum
            mom = {}
            for a in assets:
                if a in px.columns:
                    mom[a] = px[a].loc[me_ts] / px[a].iloc[idx - 252] - 1

            # Volume proxy: use price volatility as volume proxy
            # (High vol ~ high volume in practice)
            vol_proxy = {}
            for a in assets:
                if a in px.columns:
                    vol_proxy[a] = px[a].pct_change().iloc[idx - 63 : idx].std()

            # Score: momentum * (1 + volume_rank)
            # High momentum + high volume = best
            ranked_mom = sorted(mom.items(), key=lambda x: x[1], reverse=True)
            # Top 2 by momentum, tie-break by volume
            top = []
            for a, m in ranked_mom:
                if m > 0:  # Only positive momentum
                    # Boost by volume
                    score = m * (1 + vol_proxy.get(a, 0) * 10)
                    top.append((a, score))
                if len(top) >= 2:
                    break

            top = sorted(top, key=lambda x: x[1], reverse=True)[:2]
            if top:
                w = 1.0 / len(top)
                for a, _s in top:
                    Bm.loc[me, a] = w
            else:
                Bm.loc[me, "BIL"] = 1.0

        return self._monthly_to_daily(Bm, px)

    def _obv_ma(self, px):
        """OBV moving average crossover."""
        vol = self._get_spy_volume(px)
        spy = px["SPY"]

        # OBV: cumulative signed volume
        direction = np.sign(spy.pct_change().fillna(0))
        obv = (direction * vol.fillna(0)).cumsum()

        # OBV MA cross: OBV > 20d MA -> bullish
        obv_ma = obv.rolling(20).mean()
        bullish = obv > obv_ma

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            if me in bullish.index and bullish.loc[me]:
                Bm.loc[me, "SPY"] = 1.0
            else:
                Bm.loc[me, "BIL"] = 1.0

        return self._monthly_to_daily(Bm, px)

    def _chaikin(self, px):
        """
        Chaikin Money Flow (21d).
        CMF = sum(volume * close_location) / sum(volume)
        close_location = ((close-low) - (high-close)) / (high-low)
        Simplified: use close vs open as proxy (no high/low in px)
        """
        vol = self._get_spy_volume(px)
        spy = px["SPY"]

        # Simplified CMF: volume-weighted momentum
        # CMF ~ sum(vol * sign(close - open)) / sum(vol)
        # Using pct_change sign as proxy
        direction = np.sign(spy.pct_change().fillna(0))
        # 21d CMF
        cmf_num = (direction * vol).rolling(21).sum()
        cmf_den = vol.rolling(21).sum()
        cmf = cmf_num / (cmf_den + 1e-12)

        sma21 = spy.rolling(21).mean()

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        for me in month_ends:
            if me not in cmf.index or pd.isna(cmf.loc[me]):
                Bm.loc[me, "BIL"] = 1.0
                continue

            c = cmf.loc[me]
            above_sma = spy.loc[me] > sma21.loc[me] if me in sma21.index else False

            # Buy: CMF > 0 AND price > 21d SMA
            # Sell: CMF < -0.15 OR price < 21d SMA
            if c > 0 and above_sma:
                Bm.loc[me, "SPY"] = 1.0
            elif c < -0.15 or not above_sma:
                Bm.loc[me, "BIL"] = 1.0
            else:
                # Hold previous (simplified: go to BIL)
                Bm.loc[me, "BIL"] = 1.0

        return self._monthly_to_daily(Bm, px)

    def _mfi(self, px):
        """
        Money Flow Index (14d) - volume-weighted RSI.
        Simplified: RSI with volume weighting.
        """
        vol = self._get_spy_volume(px)
        spy = px["SPY"]

        # Typical price proxy: close
        # Positive/negative money flow
        chg = spy.pct_change()
        pos_flow = (chg.clip(lower=0) * vol).rolling(14).sum()
        neg_flow = (-chg.clip(upper=0) * vol).rolling(14).sum()

        mfi = 100 - (100 / (1 + pos_flow / (neg_flow + 1e-12)))
        sma200 = spy.rolling(200).mean()

        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)

        # Track previous MFI for cross detection
        prev_mfi = None

        for me in month_ends:
            if me not in mfi.index or pd.isna(mfi.loc[me]):
                Bm.loc[me, "BIL"] = 1.0
                continue

            m = mfi.loc[me]
            above_sma = spy.loc[me] > sma200.loc[me] if me in sma200.index else True

            # Rules:
            # Oversold buy: MFI crosses above 20 from below, AND price > 200 SMA
            # Overbought sell: MFI crosses below 80 from above, OR price < 200 SMA
            if prev_mfi is not None:
                cross_up_20 = (prev_mfi <= 20) and (m > 20)
                cross_down_80 = (prev_mfi >= 80) and (m < 80)

                if cross_up_20 and above_sma:
                    Bm.loc[me, "SPY"] = 1.0
                elif cross_down_80 or not above_sma:
                    Bm.loc[me, "BIL"] = 1.0
                else:
                    # Hold: default to current trend
                    Bm.loc[me, "SPY"] = 1.0 if m > 50 and above_sma else 0.0
                    if Bm.loc[me, "SPY"] == 0:
                        Bm.loc[me, "BIL"] = 1.0
            else:
                Bm.loc[me, "BIL"] = 1.0

            prev_mfi = m

        return self._monthly_to_daily(Bm, px)

    def _vol_overlay(self, px):
        """
        DERIVATIVE OVERLAY: Volume filter on base strategy.
        - Gets base strategy signal
        - Confirms with volume: >1.5x avg -> full weight; <1.0x -> 50% weight
        - Base stays intact; this is a derivative
        """
        # Get base strategy
        # Map base_mode to module
        base_map = {
            "adapt_lookback": ("strategy_adaptive", "adapt_lookback"),
            "adapt_volregime": ("strategy_adaptive", "adapt_volregime"),
        }

        if self.base_mode not in base_map:
            print(f"  Unknown base {self.base_mode}, using adapt_lookback")
            mod_name, mode_name = base_map["adapt_lookback"]
        else:
            mod_name, mode_name = base_map[self.base_mode]

        try:
            mod = importlib.import_module(mod_name)
            algo_class = mod.MODE_REGISTRY[mode_name]
            base_algo = algo_class.from_registry(mode_name)
            base_res = base_algo.run_daily_direct(px)
            base_B = base_res.B
        except Exception as e:
            # QF-07: no silent 100% SPY substitute for a failed base strategy
            raise RuntimeError(f"[volume] base strategy {self.base_mode} failed: {e}") from e

        # Volume filter
        vol = self._get_spy_volume(px)
        vol_ma = vol.rolling(63).mean()  # 3m avg volume
        vol_ratio = vol / (vol_ma + 1e-12)

        # Apply overlay: scale base weights by volume confirmation
        # >1.5x -> 1.0x (confirm); 1.0-1.5x -> 0.8x; <1.0x -> 0.5x
        B_d = base_B.copy()
        for dt in B_d.index:
            if dt in vol_ratio.index and not pd.isna(vol_ratio.loc[dt]):
                vr = vol_ratio.loc[dt]
                if vr > 1.5:
                    scale = 1.0
                elif vr > 1.0:
                    scale = 0.8
                else:
                    scale = 0.5

                # Scale SPY weight, remainder to BIL
                if "SPY" in B_d.columns:
                    spy_w = B_d.loc[dt, "SPY"] * scale
                    B_d.loc[dt, "SPY"] = spy_w
                    if "BIL" in B_d.columns:
                        B_d.loc[dt, "BIL"] = B_d.loc[dt, "BIL"] + (base_B.loc[dt, "SPY"] - spy_w)

        return B_d

    def _monthly_to_daily(self, Bm, px):
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        return B_d


MODE_REGISTRY = {k: VolumeStrategy for k in MODE_PARAMS}


def main():
    from utils_plotting import compute_stats

    for mode in ["obv_ma", "chaikin_mf", "mfi_rev", "ls_volmom"]:
        tickers = MODE_PARAMS[mode]["tickers"]
        print(f"\nRunning {mode}...")
        px = yf.download(tickers, start="2010-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()
        algo = VolumeStrategy.from_registry(mode)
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

    # Test derivative overlay
    print("\nRunning vol_filter_overlay (derivative of adapt_lookback)...")
    px = yf.download(["SPY", "BIL"], start="2010-01-01", auto_adjust=True)["Close"]
    px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    algo = VolumeStrategy(mode="vol_filter_overlay", base_mode="adapt_lookback")
    try:
        res = algo.run_daily_direct(px)
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        stats = compute_stats(equity)
        print(f"{'vol_filter_overlay':20s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}")
    except Exception as e:
        print(f"vol_filter_overlay: FAILED ({e})")


if __name__ == "__main__":
    main()
