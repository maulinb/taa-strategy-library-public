#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Butler / Philbrick / Gordillo / Asbury (ReSolve, GestaltU) (2012), "Adaptive Asset Allocation: A Primer"
  - URL: https://www.portfoliodb.com/portfolios/adaptive-asset-allocation
  - Status: verified replication
  - What we implemented: Monthly: rank 10 asset classes (SPY, VGK, EWJ, EEM, VNQ, RWX, IEF, TLT, DBC, GLD) by 126d return; hold top 5, weighted by min-variance on (126d corr x 20d vol); no cash filter.
  - Our deviations: A1: European equities = VGK per card avg-allocation table (AllocateSmartly spec says EZU).
  - Validation: Ours 9.46% CAGR / 0.96 Sharpe / -21.2% MaxDD daily (-16.8% monthly) (2008-07-09 to 2026-10-08) vs PortfolioDB 10.96% / 0.65 / -15.6% (38y). 1Y(Aug-2026): ours +27.5% vs pub +30.9%.
  - 2026-10-12: execution timing standardized to Convention A (t+1; this file was missed by the earlier batches). Post-fix: 10.40%/1.07/-19.46% (2007-06-29→2026-10-12).

Created on Fri Oct  9 2026

@author: maulin

ADAPTIVE ASSET ALLOCATION — PortfolioDB batch
-------------------------------------------------
The ReSolve / GestaltU (Butler, Philbrick, Gordillo & Asbury, 2012)
"Adaptive Asset Allocation" primer strategy: each month, rank ten
global asset classes by trailing momentum and hold the top five —
but instead of equal-weighting them, size the five by minimum-variance
optimization so the portfolio accounts for how the selected assets
interact.

Rules (AllocateSmartly's spec, worked out with the paper's authors,
plus PortfolioDB Technical Notes — FULLY SPECIFIED):
  At the close on the last trading day of the month, compute the
  6-month (126-trading-day) total return of each of the 10 asset
  classes: SPY (US equities), VGK (European equities), EWJ (Japanese
  equities), EEM (emerging markets), VNQ (US REITs), RWX
  (international REITs), IEF (US 10-yr Treasuries), TLT (US 30-yr
  Treasuries), DBC (commodities), GLD (gold).
  Hold the five assets with the highest 6-month return for the next
  month, weighted by minimum-variance optimization: minimize w'Sw
  subject to sum(w)=1, w>=0, where S is the "weighted" covariance
  matrix = 126-day correlations combined with 20-day volatilities
  (S_ij = sigma_i(20d) * sigma_j(20d) * corr_ij(126d)).
  Monthly rebalancing. No cash filter — the top five are always held.

CITATIONS:
  - Adam Butler, Michael Philbrick, Rodrigo Gordillo & Jason Asbury
    (ReSolve / GestaltU), "Adaptive Asset Allocation: A Primer" (2012);
    rules per https://allocatesmartly.com/adam-butler-gestaltu-adaptive-asset-allocation/
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/adaptive-asset-allocation
    (card: 10.96% CAGR, Sharpe 0.65, max DD -15.59% over 38 years;
    trailing 1Y +30.9% through Aug 2026; YTD 12.43%)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead).
  - Minimum-variance optimization via scipy SLSQP (long-only,
    fully invested). If the optimizer fails to converge in a given
    month, that month falls back to equal weights of the selected
    five (logged in the Notes column, not silently).

ASSUMPTIONS (flagged):
  - A1: European equities = VGK (per the card's average-allocation
    table); AllocateSmartly's spec uses EZU. The two are near-identical
    European equity exposures.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 9.46% CAGR / 0.96 Sharpe / -21.2% MaxDD daily (-16.8% monthly) (2008-07-09 to 2026-10-08) vs PortfolioDB 10.96% / 0.65 / -15.6% (38y). 1Y(Aug-2026): ours +27.5% vs pub +30.9%.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: A1: European equities = VGK per card avg-allocation table (AllocateSmartly spec says EZU). Replication status: verified.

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
  - Strategy-specific:
      data/portfoliodb_replication.csv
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
from scipy.optimize import minimize

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EEM", "EWJ", "GLD", "IEF", "RWX", "SPY", "TLT", "VGK", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# ADAPTIVE AA MODE REGISTRY
# ============================================================
ADAPTIVEAA_MODE_REGISTRY = {
    "adaptiveaa_standard": {
        "label": "Adaptive Asset Allocation (ReSolve AAA)",
        "funds": [
            "SPY",
            "VGK",
            "EWJ",
            "EEM",
            "VNQ",
            "RWX",
            "IEF",
            "TLT",
            "DBC",
            "GLD",
        ],
        "top_n": 5,
        "mom_days": 126,
        "corr_days": 126,
        "vol_days": 20,
        "citation": (
            "Butler et al. (2012) via AllocateSmartly/PortfolioDB: top 5 "
            "by 126d return; min-variance on 126d corr x 20d vol; monthly"
        ),
    },
}


def _min_variance_weights(cov: pd.DataFrame) -> np.ndarray:
    """Long-only, fully-invested minimum-variance weights via SLSQP."""
    n = cov.shape[0]
    sigma = cov.values

    def obj(w):
        return float(w @ sigma @ w)

    cons = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}
    bounds = [(0.0, 1.0)] * n
    x0 = np.full(n, 1.0 / n)

    res = minimize(obj, x0, method="SLSQP", bounds=bounds, constraints=cons, options={"maxiter": 1000, "ftol": 1e-12})
    if not res.success:
        raise RuntimeError(f"Min-variance optimization failed: {res.message}")
    w = np.clip(res.x, 0.0, 1.0)
    return w / w.sum()


# ============================================================
# ADAPTIVE ASSET ALLOCATION
# ============================================================
class AdaptiveAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AdaptiveAssetAllocation":
        key = mode.lower()

        if key not in ADAPTIVEAA_MODE_REGISTRY:
            raise ValueError(f"Unknown AdaptiveAA registry mode: {mode}")

        cfg = ADAPTIVEAA_MODE_REGISTRY[key].copy()

        return AdaptiveAssetAllocation(
            funds=kwargs.pop("funds", cfg["funds"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            mom_days=kwargs.pop("mom_days", cfg["mom_days"]),
            corr_days=kwargs.pop("corr_days", cfg["corr_days"]),
            vol_days=kwargs.pop("vol_days", cfg["vol_days"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        top_n=5,
        mom_days=126,
        corr_days=126,
        vol_days=20,
        mode="adaptiveaa_standard",
        **kwargs,
    ):
        super().__init__(min_history_months=8, **kwargs)

        self.funds = list(funds)
        self.top_n = int(top_n)
        self.mom_days = int(mom_days)
        self.corr_days = int(corr_days)
        self.vol_days = int(vol_days)
        self.mode = mode

        self.investable = sorted(set(self.funds))
        self._start_date = None
        self.fallback_months = []

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        need = max(self.mom_days, self.corr_days, self.vol_days) + 5
        valid_dates = []
        for asset in self.funds:
            s = prices_daily[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} daily observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds]
        month_ends = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1).index

        rets_d = px.pct_change(fill_method=None)

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)
        self.fallback_months = []

        for date in month_ends:
            hist = px.loc[:date]
            if len(hist) < self.mom_days + 1:
                continue

            # 126-day momentum ranking
            mom = hist.iloc[-1] / hist.iloc[-self.mom_days - 1] - 1.0
            mom = mom.dropna()
            if len(mom) < self.top_n:
                continue
            selected = mom.sort_values(ascending=False).index[: self.top_n].tolist()

            # Weighted covariance: 126d correlation x 20d vol
            rets_sel = rets_d[selected].loc[:date]
            corr = rets_sel.tail(self.corr_days).corr()
            vols = rets_sel.tail(self.vol_days).std()
            cov = pd.DataFrame(
                np.outer(vols.values, vols.values) * corr.values,
                index=selected,
                columns=selected,
            )
            if cov.isna().any().any() or (vols <= 0).any():
                w = np.full(len(selected), 1.0 / len(selected))
                self.fallback_months.append(str(date.date()))
            else:
                try:
                    w = _min_variance_weights(cov)
                except RuntimeError:
                    w = np.full(len(selected), 1.0 / len(selected))
                    self.fallback_months.append(str(date.date()))

            row = pd.Series(0.0, index=self.investable)
            for a, wi in zip(selected, w, strict=False):
                row[a] = wi
            B.loc[date] = row

        # Drop leading months with no signal yet
        B = B.loc[(B.sum(axis=1) > 1e-12)]

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly AdaptiveAA weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # Convention A (standardized 2026-10-12): B_d[t] = weights decided at
        # close t; the runner's B.shift(1) applies the one-day execution lag.
        # (This file was missed by the Oct-12 timing-standardization batches
        # and still carried the old .ffill().shift(1) double-shift.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily AdaptiveAA weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["adaptiveaa_standard"]:
        cfg = ADAPTIVEAA_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2008-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = AdaptiveAssetAllocation.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )
        if algo.fallback_months:
            print(f"Optimizer fallbacks: {len(algo.fallback_months)} months")


if __name__ == "__main__":
    main()
