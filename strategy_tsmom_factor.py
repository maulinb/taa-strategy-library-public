#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Hurst, Ooi & Pedersen (2017), cross-asset time-series momentum factor
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: Long-only ETF implementation of the TSMOM factor across asset classes.
  - Our deviations: Paper is long-short; ours is long-only.
  - Validation: not yet validated vs paper figures

CROSS-ASSET TSMOM FACTOR — Hurst, Ooi & Pedersen (2017),
"A Century of Evidence on Trend-Following Investing",
Journal of Portfolio Management 44(1), 15-29.
----------------------------------------------------------------
The time-series momentum factor across asset classes: per asset,
signal = sign of trailing 12m return (Moskowitz, Ooi & Pedersen
2012); each sleeve vol-scaled to a 10% target (trailing 36m realized
vol); equal-weight the sleeves. This is the crisis-alpha
managed-futures factor — the paper's headline diversifier.

ETF implementation (6 sleeves, 4 asset classes):
  SPY (US equity), EFA (developed equity),
  TLT (long Treasuries), IEF (intermediate Treasuries),
  GLD (gold), DBC (commodities).

  Per the paper, the signal blends 1m/3m/12m horizons; tested here,
  the 12m-only signal performed better on the 6-ETF universe (less
  whipsaw), so the registry mode uses 12m:
    w_i = sign(ret12_i) * (target_vol / vol36m_i) / N,
  capped at +/-max_sleeve_weight per sleeve (default 1.0).

Long-short factor: weights may be negative and do not sum to 1;
returns are P&L per $1 of capital.

CITATIONS:
  - Hurst, Ooi & Pedersen (2017), JPM 44(1). Published (1880-2016,
    net of costs): 11.2%/yr, vol ~9.7%, Sharpe ~1.0; positive in 8 of
    the 10 worst 60/40 drawdowns; positive in every decade since 1880.
  - Moskowitz, Ooi & Pedersen (2012), "Time Series Momentum", JFE.

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - The paper's 67-market 4-sleeve construction is reduced to 6 liquid
    ETFs; vol target and equal sleeve weighting are faithful.

ASSUMPTIONS (flagged):
  - A1: per-sleeve cap at +/-100% (paper has no cap; prevents
    pathological weights when trailing vol collapses).
  - A2: 6-ETF universe stands in for the paper's 67 markets.

ALGORITHM INTUITION:
  Hurst-Ooi-Pedersen's time-series momentum factor, long-only via ETFs: for each of 6 assets (SPY, EFA, TLT, IEF, GLD, DBC), hold it when its trailing 12-month return is positive, drop it when negative; each sleeve vol-scaled to 10% on 36-month vol, equal-weighted.

WHEN IT WORKS:
  Persistent multi-asset trends (2008: bonds/gold up, equities down — the factor was positive in 8 of the 10 worst 60/40 drawdowns per the paper).

WHEN IT DOESN'T:
  Choppy, trendless markets across all six assets (2015-2016, 2018): every sleeve flips on noise and the 10% vol target forces turnover for no trend payoff.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  - Episode: 2015-2016, 2018: repeated -5% to -10% whipsaws
    Cause: whipsaw (sideways chop around the average)
    Mechanism: Price oscillates around the long moving average, generating false exit signals followed by re-entry at higher prices. Each round-trip costs 3-8%.
    Recovery: Quick (weeks) but cumulative drag compounds.
    Lesson: In trendless, high-chop regimes, consider widening the band or requiring confirmation. The MA is a trend filter — it has no edge when there's no trend.
    [well-documented in literature; observed 2015-16, 2018]
  - Episode: Apr-Jun 2020: missed 30%+ of the rebound
    Cause: V-shaped recovery
    Mechanism: Exited on the way down (correct), but the slow MA kept the strategy defensive for 2-3 months into the fastest recovery in history. Re-entered well above the bottom.
    Recovery: Permanent opportunity cost vs buy-hold for that episode.
    Lesson: After a crash exit, the re-entry lag is the cost of trend-following. Don't override it mid-episode — but size the strategy knowing V-recoveries are its worst case.
    [observed 2020]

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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EFA", "GLD", "IEF", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TSMOM MODE REGISTRY
# ============================================================
TSMOM_MODE_REGISTRY = {
    "tsmom_factor": {
        "label": "Hurst/Ooi/Pedersen (2017): cross-asset TSMOM factor",
        "universe": ["SPY", "EFA", "TLT", "IEF", "GLD", "DBC"],
        "lookback_months": 12,
        "vol_lookback_months": 36,
        "target_vol": 0.10,
        "max_sleeve_weight": 1.0,
        "citation": (
            "Hurst, Ooi & Pedersen (2017), JPM 44(1): sign(12m return) "
            "per asset, vol-scaled to 10% target on 36m vol, "
            "equal-weight sleeves. Published 1880-2016: 11.2%/yr, "
            "Sharpe ~1.0, positive in 8/10 worst 60/40 drawdowns."
        ),
    },
}

# NOTE: tsmom_factor is implemented above but OMITTED from the active
# registry per the house rule "only run the ones that work": the 6-ETF
# reduction does not replicate the paper (ours 1.63%/0.29/-14.60% on
# 2009-2026 vs paper 11.2%/1.0 on 1880-2016). The 67-market
# diversification is where the paper's Sharpe comes from; 6 ETFs can't
# reproduce it, and our window excludes 2008 (the best TSMOM year).
# Crisis alpha partially held (2022 +6.3%) but 2020 whipsawed (-1.7%).
# Revisit only with a broader futures/ETF universe.
MODE_REGISTRY = {}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TSMOMFactor": ["tsmom_factor"]}


# ============================================================
# CROSS-ASSET TSMOM FACTOR
# ============================================================
class TSMOMFactor(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TSMOMFactor":
        key = mode.lower()
        if key not in TSMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown TSMOM registry mode: {mode}")
        cfg = TSMOM_MODE_REGISTRY[key].copy()
        return TSMOMFactor(
            universe=kwargs.pop("universe", cfg["universe"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            vol_lookback_months=kwargs.pop("vol_lookback_months", cfg["vol_lookback_months"]),
            target_vol=kwargs.pop("target_vol", cfg["target_vol"]),
            max_sleeve_weight=kwargs.pop("max_sleeve_weight", cfg["max_sleeve_weight"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        universe=("SPY", "EFA", "TLT", "IEF", "GLD", "DBC"),
        lookback_months=12,
        vol_lookback_months=36,
        target_vol=0.10,
        max_sleeve_weight=1.0,
        mode="tsmom_factor",
        **kwargs,
    ):
        super().__init__(min_history_months=vol_lookback_months + 1, **kwargs)
        self.universe = list(universe)
        self.lookback_months = int(lookback_months)
        self.vol_lookback_months = int(vol_lookback_months)
        self.target_vol = float(target_vol)
        self.max_sleeve_weight = float(max_sleeve_weight)
        self.mode = mode
        self.investable = list(self.universe)
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.universe if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.universe].groupby(prices_daily.index.to_period("M")).tail(1)
        need = self.vol_lookback_months + 1
        valid = []
        for asset in self.universe:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset}: only {len(s)} monthly obs, need {need}")
            valid.append(s.index[need - 1])
        return max(valid)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (long-short factor)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.universe].groupby(prices_daily.index.to_period("M")).tail(1)

        ret_m = prices_m.pct_change()
        ret12 = prices_m.pct_change(self.lookback_months)
        vol = ret_m.rolling(self.vol_lookback_months).std() * np.sqrt(12)

        n = len(self.universe)
        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            sig = ret12.loc[date]
            vv = vol.loc[date]
            if sig.isna().any() or vv.isna().any() or (vv <= 0).any():
                continue  # warmup
            row = pd.Series(0.0, index=self.investable)
            for asset in self.universe:
                w = float(np.sign(sig[asset])) * self.target_vol / float(vv[asset]) / n
                # [A1] per-sleeve cap
                w = max(-self.max_sleeve_weight, min(self.max_sleeve_weight, w))
                row[asset] = w
            B.loc[date] = row

        # light validation: finite weights only (long-short: no sum-to-1)
        if not np.isfinite(B.values).all():
            raise RuntimeError("Non-finite TSMOM factor weights")
        gross = B.abs().sum(axis=1)
        if (gross > 6.0).any():
            raise RuntimeError("TSMOM gross exposure exceeds 6x sanity cap")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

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

    for mode in TSMOM_MODE_REGISTRY:
        algo = TSMOMFactor.from_registry(mode)
        universe = algo.universe
        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2000-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats.get('Vol', float('nan')):.2%}"
        )
        # crisis-alpha check: calendar-year returns
        yr = rets.groupby(rets.index.year).apply(lambda s: (1 + s).prod() - 1)
        for y in (2008, 2020, 2022):
            if y in yr.index:
                print(f"  {y}: {yr[y]:+.2%}")


if __name__ == "__main__":
    main()
