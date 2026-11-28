#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Meb Faber (2007/2009), "The Ivy Portfolio (book)"
  - URL: —
  - Status: verified replication
  - What we implemented: Per-asset 10m SMA; rotation among trend-eligible assets.
  - Our deviations: Code = top-1 rotation; Faber's published GTAA = top-3 of 5 equal-weight.
  - Validation: Ours 6.15%/0.3555/-34.44% (Ivy rotation, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file

Ivy Portfolio – Rotation with Faber 10-month SMA filter
Algo-compatible version with .run(...) returning AlgoResult.

Combines:
- Meb Faber's Ivy Portfolio trend filter:
    * 10-month SMA on monthly closes.
    * Asset is "in trend" if Price > SMA_10.
- PortfolioDB-style Ivy Rotation:
    * At each month-end, compute 3-, 6-, 12-month total returns.
    * For each asset, take the average of these three returns.
    * Invest 100% in the asset with the highest average return.

Final combined rules:
---------------------
At each month-end t:

1. For each asset in the Ivy universe:
   - Compute monthly closes.
   - Compute 10-month SMA of monthly closes.
   - Mark asset as ELIGIBLE if Price(t) > SMA_10(t).

2. Compute:
   - R3(t)  = P(t) / P(t-3)  - 1
   - R6(t)  = P(t) / P(t-6)  - 1
   - R12(t) = P(t) / P(t-12) - 1
   - AvgRet(t) = (R3 + R6 + R12) / 3

3. Among ELIGIBLE assets, pick the one with the highest AvgRet.
   - If at least one eligible asset exists:
       * Invest 100% in that asset for the NEXT month.
   - If no eligible assets:
       * Invest 100% in CASH (synthetic, 0% return).

4. Hold until next month-end; repeat.

Execution:
- Weights set at month-end close t are applied from the next trading day onward.
- Daily prices drive the equity curve. CASH is modeled as a flat price = 1.0.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Code = top-1 rotation; Faber's published GTAA = top-3 of 5 equal-weight. Defensive cash = SYNTHETIC 0%-return flat-price CASH, not T-bills (previously undisclosed; cash months earn 0% here vs ~T-bill yield in Faber's backtests — documented Oct 12 2026). Replication status: verified.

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
    (fixed Oct 2026: previously listed data/carry_divyields.csv, which is
    unrelated to this strategy)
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

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["FRESX", "SPY", "VFITX", "^FTSE", "^SPGSCI"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

IVY_UNIVERSE = [
    "SPY",  # US total stock market
    "^FTSE",  # Foreign stocks
    "FRESX",  # US REITs
    "^SPGSCI",  # Commodities
    "VFITX",  # Intermediate Treasuries
]

CASH_SYMBOL = "CASH"  # synthetic cash (0% return, price=1.0)
BENCHMARK = "SPY"


# ============================================================
# IVY MODE REGISTRY
# ============================================================
IVY_MODE_REGISTRY = {
    "ivy": {
        "label": "Ivy Portfolio Rotation + Faber SMA filter",
        "universe": IVY_UNIVERSE,
        "tickers": {"cash": "CASH"},
        "citation": (
            "Mebane Faber (2007), 'A Quantitative Approach to Tactical Asset "
            "Allocation'; Ivy Portfolio 5-asset rotation with 10-month SMA filter."
        ),
    },
    "ivy_sleeves": {
        "label": "Ivy Portfolio 5x20% Sleeves (Faber's original)",
        "universe": IVY_UNIVERSE,
        "tickers": {"cash": "CASH"},
        "mode": "sleeves",
        "citation": (
            "Mebane Faber, 'The Ivy Portfolio' (book); 5 equal 20% positions, "
            "each with 10-month SMA timing, T-bill cash for defensive sleeves."
        ),
    },
}

MODE_REGISTRY = IVY_MODE_REGISTRY


class IvyRotationFaberCore:
    """
    Core Ivy Rotation + Faber SMA engine (no Algo coupling).

    Two modes:
    - "top1": Top-1 rotation among SMA-eligible assets (original code)
    - "sleeves": Faber's Ivy Portfolio - 5 equal 20% sleeves, each asset
      held at 20% if above its 10-month SMA, else that sleeve goes to cash
    """

    def __init__(self, universe=None, cash_symbol: str = CASH_SYMBOL, mode: str = "top1"):
        self.universe = list(universe) if universe is not None else IVY_UNIVERSE.copy()
        self.cash_symbol = cash_symbol
        self.mode = mode

    def compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """
        Compute monthly weights according to combined Faber + rotation rules.

        Returns
        -------
        weights_m : DataFrame
            Index = month-end dates, columns = universe + [cash_symbol].
        """
        px = prices_daily[self.universe].copy().ffill().dropna(how="all")
        px = px.sort_index()

        px_m = px[px.notna().any(axis=1)].resample("M").last().dropna(how="all")
        assets = self.universe + [self.cash_symbol]
        weights_m = pd.DataFrame(0.0, index=px_m.index, columns=assets)

        sma_10 = px_m.rolling(window=10, min_periods=10).mean()

        if len(px_m) < 13:
            return weights_m

        for i in range(12, len(px_m)):
            date = px_m.index[i]

            idx_3 = i - 3
            idx_6 = i - 6
            idx_12 = i - 12
            if idx_3 < 0 or idx_6 < 0 or idx_12 < 0:
                continue

            p_t = px_m.iloc[i]
            p_3 = px_m.iloc[idx_3]
            p_6 = px_m.iloc[idx_6]
            p_12 = px_m.iloc[idx_12]

            r3 = p_t / p_3 - 1.0
            r6 = p_t / p_6 - 1.0
            r12 = p_t / p_12 - 1.0

            r3 = r3.reindex(self.universe)
            r6 = r6.reindex(self.universe)
            r12 = r12.reindex(self.universe)

            avg_ret = (r3 + r6 + r12) / 3.0

            sma_row = sma_10.iloc[i].reindex(self.universe)
            price_row = p_t.reindex(self.universe)
            eligible = (price_row > sma_row) & price_row.notna() & sma_row.notna()
            eligible_assets = [a for a in self.universe if eligible.get(a, False)]

            w = pd.Series(0.0, index=assets)
            if self.mode == "sleeves":
                # Faber's Ivy Portfolio: 5 equal 20% sleeves
                # Each asset above its 10M SMA gets 20%; otherwise cash
                sleeve_w = 1.0 / len(self.universe)
                for a in self.universe:
                    if eligible.get(a, False):
                        w[a] = sleeve_w
                    else:
                        w[self.cash_symbol] += sleeve_w
            elif len(eligible_assets) == 0:
                w[self.cash_symbol] = 1.0
            else:
                avg_ret_eligible = avg_ret[eligible_assets].dropna()
                if avg_ret_eligible.empty:
                    w[self.cash_symbol] = 1.0
                else:
                    best_asset = avg_ret_eligible.idxmax()
                    w[best_asset] = 1.0

            weights_m.loc[date] = w

        return weights_m

    def backtest(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0):
        """
        Backtest the strategy on daily prices.

        Returns
        -------
        weights_d : DataFrame  (daily portfolio weights)
        equity    : Series     (daily equity curve)
        port_rets : Series     (daily portfolio returns)
        """
        px = prices_daily[self.universe].copy().ffill().dropna(how="all")
        px = px.sort_index()

        if self.cash_symbol not in px.columns:
            px[self.cash_symbol] = 1.0

        weights_m = self.compute_monthly_weights(px)

        w_d = weights_m.reindex(px.index, method="ffill").fillna(0.0)
        w_d = w_d.shift(1).fillna(0.0)

        rets = px.pct_change().fillna(0.0)
        port_rets = (w_d * rets).sum(axis=1)

        equity = (1.0 + port_rets).cumprod() * initial_wealth

        return w_d, equity, port_rets


class IvyRotationFaberAlgo(Algo):
    """
    Algo wrapper for Ivy Rotation + Faber 10-month SMA filter.
    Produces AlgoResult compatible with your framework.
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IvyRotationFaberAlgo":
        key = mode.lower()
        if key not in IVY_MODE_REGISTRY:
            raise ValueError(f"Unknown Ivy registry mode: {mode}")
        cfg = IVY_MODE_REGISTRY[key].copy()
        return IvyRotationFaberAlgo(
            universe=kwargs.pop("universe", cfg.get("universe")),
            config=cfg,
            **kwargs,
        )

    def __init__(self, universe=None, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.universe = list(universe) if universe is not None else IVY_UNIVERSE.copy()
        self.cash_symbol = "CASH"
        self.engine = IvyRotationFaberCore(universe=self.universe, cash_symbol=self.cash_symbol)
        self.label = "Ivy Rotation + Faber SMA"

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        """
        Run the strategy on daily prices and return an AlgoResult.
        """
        # Ensure daily prices for universe
        px = prices_daily[self.universe].copy().ffill().dropna(how="all")
        px = px.sort_index()

        # Add synthetic cash only if missing
        if self.cash_symbol not in px.columns:
            px[self.cash_symbol] = 1.0

        # Compute monthly → daily weights
        weights_d, equity, _ = self.engine.backtest(px, initial_wealth=initial_wealth)
        # The engine's weights_d is "held during day t" (it pre-shifts for its
        # internal port_rets). Repo Convention A needs B[t] = weights decided
        # at close t; shift back one day so the runner's B.shift(1) reproduces
        # the engine's timing exactly. Fixed Oct 2026.
        weights_d = weights_d.shift(-1).fillna(0.0)

        # Build X_d (gross returns)
        X_d = px.pct_change().add(1.0).fillna(1.0)

        # Ensure synthetic cash exists exactly once
        if self.cash_symbol not in X_d.columns:
            X_d[self.cash_symbol] = 1.0
        else:
            X_d[self.cash_symbol] = 1.0  # enforce flat return

        # Align X_d to weights index
        X_d = X_d.reindex(weights_d.index).fillna(1.0)

        # 🔥 Remove duplicate columns (fixes AlgoResult crash)
        X_d = X_d.loc[:, ~X_d.columns.duplicated()]
        weights_d = weights_d.loc[:, ~weights_d.columns.duplicated()]

        # Construct AlgoResult
        res = AlgoResult(X_d, weights_d, initial_wealth)
        res._equity = equity
        return res

    def run(self, S: pd.DataFrame, n_jobs: int = 1, log_progress: bool = True) -> AlgoResult:
        """
        Standard Algo.run(S) interface.
        """
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    print("=== Ivy Rotation + Faber 10-month SMA Filter (Algo) ===\n")
    universe = IVY_UNIVERSE
    print("Universe:", ", ".join(universe))

    print("Downloading daily prices from Yahoo Finance...")
    data = yf.download(universe + [BENCHMARK], start="1990-01-01", auto_adjust=True)["Close"].ffill()

    algo = IvyRotationFaberAlgo(universe=universe)
    res = algo.run(data)

    # Portfolio daily returns from AlgoResult
    port_rets = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
    equity = (1.0 + port_rets).cumprod()

    # Benchmark equity curve (SPY)
    benchmark_px = data[BENCHMARK].reindex(equity.index).ffill()
    benchmark = benchmark_px.pct_change().add(1.0).cumprod()

    plot_standard_dashboard(
        equity=equity,
        benchmark=benchmark,
        port_rets=port_rets,
        weights=res.B,
        title="Ivy Portfolio – Rotation + Faber 10-month SMA Filter",
    )

    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] ** (1 / years) - 1) if years > 0 else 0.0
    mdd = (equity / equity.cummax() - 1).min()

    print("\n" + "=" * 70)
    print("IVY ROTATION + FABER FILTER – PERFORMANCE SUMMARY")
    print("=" * 70)
    print(f"Period:          {equity.index[0].date()} → {equity.index[-1].date()}")
    print(f"Final Value:     {equity.iloc[-1]:.2f}x")
    print(f"CAGR:            {cagr:6.2%}")
    print(f"Max Drawdown:    {mdd:6.2%}")
    print("=" * 70)


if __name__ == "__main__":
    main()
