#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

VARADI PERCENTILE CHANNELS — AllocateSmartly bottom-up (continued)
--------------------------------------------------------------------
David Varadi (CSS Analytics). Momentum with hysteresis: 60/120/180/
252-day percentile channels per asset; enter long above the 75th
percentile, hold until below the 25th. Four lookbacks per asset are
averaged into a composite score; risk-parity (1/vol) sizing among
assets with non-negative composites; remainder in cash.

Rules (AllocateSmartly's public specification — FULLY SPECIFIED):
  1. At the close on the last trading day of month M, for each of
     SPY, VNQ, LQD, DBC compute 60/120/180/252-day percentile
     channels (rolling quantiles of daily closes, window includes
     the current bar).
  2. Per asset/lookback: state = +1 once price crosses above the
     75th percentile, held until price crosses below the 25th
     percentile (then -1); carried forward between crosses;
     0 before the first cross.
  3. Composite score per asset = average of its 4 lookback states
     (in [-1, +1]).
  4. Risk-parity weights: w_i = |composite_i| / vol20d_i, normalized
     by the sum over all assets; assets with composite < 0 get 0;
     the remainder (including their share) goes to cash (SHY).
  5. Hold until the final trading day of M+1; rebalance monthly.

CITATIONS:
  - AllocateSmartly, "David Varadi's Percentile Channels":
    https://allocatesmartly.com/david-varadis-percentile-channels/
    (test from 1988; "lowest annualized volatility of any strategy
    that we track")
  - CSS Analytics (original):
    https://cssanalytics.wordpress.com/2015/02/08/a-simple-tactical-asset-allocation-portfolio-with-percentile-channels-for-dummies/
  - Kapler/Systematic Investor replication (weighting formula):
    https://systematicinvestor.github.io/Channel-Breakout

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 252 trading days of history exist.
  - "The -1 value is used as part of the strategy calculations, but
    is later discarded" — negative-composite assets get zero weight
    and their risk-parity share flows to cash (per the replicated
    formula), not redistributed.

ASSUMPTIONS (flagged):
  - A1: channel = rolling quantile including the current bar;
    cross defined vs prior bar (price[t] > q[t] & price[t-1] <=
    q[t-1]).
  - A2: vol = 20-trading-day SD of daily total returns (scale
    cancels in normalization).
  - A3: real-ticker start ~2007 (DBC inception Feb 2006) vs AS 1988
    test (index data).
SOURCE:
  - Paper/site: AllocateSmartly, "David Varadi's Percentile Channels";
      original: CSS Analytics (Varadi, 2015)
    - URL: https://allocatesmartly.com/david-varadis-percentile-channels/
    - Status: verified replication (rules fully specified by
      AllocateSmartly; weighting formula per Kapler/Systematic Investor)
    - What we implemented: 60/120/180/252-day percentile channels per
      asset; +1 above 75th pct / -1 below 25th pct with hysteresis;
      composite = mean of 4 lookback states; 1/vol20d risk parity among
      non-negative composites; remainder in SHY cash; monthly.
    - Our deviations: none material; real-ticker start ~2007 (DBC
      inception) vs AS 1988 index-data test.
    - Validation: see WHERE TO FIND RESULTS.
    - _ext mode (Nov 25, 2026; low-drawdown audit §3): pctchannel_standard_ext —
      same rules; DBC leg chain-linked from PCRIX (PIMCO CommodityRealReturn,
      2002-07-01) at DBC's first valid date 2006-02-06 (PROXY, different
      index: PCRIX tracks the Bloomberg Commodity index vs DBC's DBIQ
      Optimum Yield index — never called a splice). Measured overlap cost
      PCRIX vs DBC −0.53pp/yr (2006–2026, audit §3.2; tracking error
      10.3%/yr). Cash is SHY (2002), not binding. Audit-estimated start
      2005-09-30 (VNQ 2004-09-29 + 252d lookback); trial track starts
      2005-10-14. Trial (Nov 25, 2026): full window 2005-10-14→2026-11-23,
      6.73%/0.98/−17.61%/−6.92% (CAGR/Sharpe/MaxDD-d/MaxDD-m).
    - KNOWN DISCREPANCY (pctchannel_standard_ext): the channel states are
      cumulative — the _ext's states accumulate crossings from Sep 2005
      while the original's start at 0 in Feb 2007 — so the DBC (and
      other-asset) composites at the original's start can differ by a
      crossing or two, and the early-overlap weights may not reproduce
      to the digit. Measured (Nov 25, 2026): overlap-window dCAGR
      −0.0446pp (orig 6.57% vs _ext 6.52%), 134 divergent days, first
      2007-02-22. Verified: DBC composite Dec 2006 orig 0.75 vs _ext 1.0
      and Jan 2007 orig −0.75 vs _ext −1.0 (one lookback's state differs
      — a crossing in Sep 2005–Feb 2006 that only the _ext's longer
      history catches); Feb 2007 onward composites agree (1.0) but
      risk-parity weights still differ (DBC Feb: orig 0.171 vs _ext
      0.119) via vol20 normalization, fading by Jul 2007. The states
      are the honest longer-history states; resetting them at the
      original's start would falsify the _ext.
  - NOTE 2026-10-13: removed internal .shift(1) in run_daily_direct (was double-lagging every monthly rebalance by a day under the runner's B.shift(1); B is now decision-aligned per Convention A).

ALGORITHM INTUITION:
  Momentum with hysteresis: enter once price breaks above the 75th
    percentile of its trailing channel, hold until it breaks below the
    25th. Bets that breakouts persist and that a wide exit band avoids
    whipsaw churn; averaging four lookbacks smooths single-window noise.

WHEN IT WORKS:
  Persistent trends that carry across several of the 60/120/180/252d
    windows; risk-parity sizing keeps any single asset from dominating.

WHEN IT DOESN'T:
  Sharp V-reversals — the strategy holds longs until the 25th
    percentile breaks, giving back breakout gains; joint stock/bond
    drawdowns (2022-style) push all composites negative -> cash.

PAPER-UNIQUE ITEMS:
  - 75th/25th percentile entry/exit on rolling quantile channels
      (current bar included in the window).
    - Composite score in [-1, +1] = mean of the 4 lookback states.
    - Risk-parity weights = |composite| / vol20d, normalized; negative
      composites get 0 and their share flows to cash (not redistributed).
    - No weights before 252 trading days of history (no zero-filling).

DRAWDOWN ANATOMY:
  needs review — populate from a validation run (real-ticker window
    starts ~2007; AS reports the lowest annualized volatility of any
    strategy they track on 1988+ index data).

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "LQD", "PCRIX", "SHY", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# PERCENTILE CHANNELS MODE REGISTRY
# ============================================================
PCTCHANNEL_MODE_REGISTRY = {
    "pctchannel_standard": {
        "tickers": {"cash": "SHY"},
        "label": "Varadi Percentile Channels (standard)",
        "universe": ["SPY", "VNQ", "LQD", "DBC"],
        "lookbacks": [60, 120, 180, 252],
        "entry_q": 0.75,
        "exit_q": 0.25,
        "vol_days": 20,
        "citation": (
            "Varadi via AllocateSmartly: monthly 60/120/180/252d "
            "percentile channels, 75th entry / 25th exit with "
            "hysteresis; composite/4; 1/vol20d risk parity; "
            "SPY/VNQ/LQD/DBC + SHY"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PercentileChannels": ["pctchannel_standard", "pctchannel_standard_ext"]}


# --- Low-drawdown extension (Nov 25, 2026; audit §3) ---
# pctchannel_standard_ext: same rules; the DBC leg is chain-linked from
# PCRIX at 2006-02-06 (PROXY, different index). Overlap window reproduces
# the original to the digit except for the cumulative channel-state
# difference disclosed in the docstring (KNOWN DISCREPANCY). Earliest
# honest start 2005-09-30.
_PCTCHANNEL_EXT = dict(PCTCHANNEL_MODE_REGISTRY["pctchannel_standard"])
_PCTCHANNEL_EXT["label"] = "Varadi Percentile Channels (standard) [extended: DBC<-PCRIX proxy]"
_PCTCHANNEL_EXT["_ext_splice"] = {"DBC": "PCRIX"}
PCTCHANNEL_MODE_REGISTRY["pctchannel_standard_ext"] = _PCTCHANNEL_EXT
del _PCTCHANNEL_EXT


# ============================================================
# PERCENTILE CHANNELS
# ============================================================
class PercentileChannels(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PercentileChannels":
        key = mode.lower()

        if key not in PCTCHANNEL_MODE_REGISTRY:
            raise ValueError(f"Unknown PercentileChannels registry mode: {mode}")

        cfg = PCTCHANNEL_MODE_REGISTRY[key].copy()

        return PercentileChannels(
            universe=kwargs.pop("universe", cfg["universe"]),
            lookbacks=kwargs.pop("lookbacks", cfg["lookbacks"]),
            entry_q=kwargs.pop("entry_q", cfg["entry_q"]),
            exit_q=kwargs.pop("exit_q", cfg["exit_q"]),
            vol_days=kwargs.pop("vol_days", cfg["vol_days"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        universe,
        lookbacks=None,
        entry_q=0.75,
        exit_q=0.25,
        vol_days=20,
        mode="pctchannel_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.config = config if config is not None else {}
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        self._ext_splice_map = self.config.get("_ext_splice")
        tickers = self.config["tickers"]
        self.universe = list(universe)
        self.cash = tickers["cash"]
        self.lookbacks = list(lookbacks or [60, 120, 180, 252])
        self.entry_q = float(entry_q)
        self.exit_q = float(exit_q)
        self.vol_days = int(vol_days)
        self.mode = mode

        self.all_assets = self.universe + [self.cash]
        self.investable = sorted(set(self.all_assets))
        self._start_date = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the DBC leg
        from PCRIX, then restrict to the investable set and trim to the
        common valid period (run() blanket-strips, so the panel must be
        column-scoped or the module trim re-binds the mode). Originals keep
        the runner's exact panel: `universe`-attribute columns (the
        investable set), common valid period (column scope)."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self.investable)
        return scope_like_runner(panel, self.investable, column_scope=True)

    # --------------------------------------------------------
    # CHANNEL STATES (daily, vectorized with carry-forward)
    # --------------------------------------------------------
    def _channel_states(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Composite signal per asset in [-1, +1], daily."""
        px = prices_daily[self.universe]
        # Oct 31, 2026 fix: states must start at 0.0, not NaN — NaN
        # propagates through `states += sig`, so the composite signal
        # was all-NaN, no month ever received weights, and the mode ran
        # flat (0% CAGR). Each lookback's signal is -1/0/+1 (ffilled),
        # so a zero start accumulates the documented composite/4.
        states = pd.DataFrame(0.0, index=px.index, columns=self.universe)

        for L in self.lookbacks:
            q_hi = px.rolling(L).quantile(self.entry_q)
            q_lo = px.rolling(L).quantile(self.exit_q)
            cross_up = (px > q_hi) & (px.shift(1) <= q_hi.shift(1))
            cross_dn = (px < q_lo) & (px.shift(1) >= q_lo.shift(1))

            sig = pd.DataFrame(np.nan, index=px.index, columns=self.universe)
            sig[cross_up] = 1.0
            sig[cross_dn] = -1.0
            sig = sig.ffill().fillna(0.0)
            states += sig

        return states / len(self.lookbacks)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = max(self.lookbacks) + 21
        valid_dates = []
        for asset in self.all_assets:
            s = prices_daily[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} daily observations; roughly {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        composite = self._channel_states(prices_daily)
        vol20 = px[self.universe].pct_change(fill_method=None).rolling(self.vol_days).std()

        # Month-end snapshots.
        comp_m = (
            composite[composite.notna().any(axis=1)]
            .groupby(composite[composite.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
        )
        vol_m = vol20[vol20.notna().any(axis=1)].groupby(vol20[vol20.notna().any(axis=1)].index.to_period("M")).tail(1)

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            if date not in comp_m.index or date not in vol_m.index:
                continue
            c = comp_m.loc[date]
            v = vol_m.loc[date]
            if c.isna().any() or v.isna().any() or (v <= 0).any():
                # Insufficient history: no position (warmup).
                continue

            raw = (c.abs() / v).replace([np.inf, -np.inf], np.nan).fillna(0.0)
            denom = raw.sum()
            row = pd.Series(0.0, index=self.investable)
            if denom > 0:
                w = raw / denom
                # Negative composites get zero (their share -> cash).
                w[c < 0] = 0.0
                for a in self.universe:
                    row[a] = w[a]
                row[self.cash] = max(0.0, 1.0 - w.sum())
            else:
                row[self.cash] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(
                f"Monthly PercentileChannels weights do not sum to 1.0. First bad date: {B.index[bad][0]}"
            )

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d is decision-aligned (B_d[M] = signal decided at
        # month-end M's close). The runner applies B.shift(1), so the
        # signal earns returns from the next trading day. (An extra
        # .shift(1) here would double-lag every rebalance by a day.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(
                    f"Daily PercentileChannels weights do not sum to 1.0. First bad date: {bad_dates[0]}"
                )

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    cfg = PCTCHANNEL_MODE_REGISTRY["pctchannel_standard"]
    universe = cfg["universe"] + [cfg["tickers"]["cash"]]

    print("\n>>> Running: pctchannel_standard")
    prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = PercentileChannels.from_registry("pctchannel_standard")
    res = algo.run(prices)

    active = res.B.sum(axis=1) > 1e-12
    first_active = active[active].index[0]
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
    equity = (1 + rets).cumprod()
    stats = compute_stats(equity)
    print(
        f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
    )


if __name__ == "__main__":
    main()
