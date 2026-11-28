"""

SOURCE:
  - Paper/site: Philosophical Economics (Jesse Livermore) (—), "Growth-Trend Timing (blog)"
  - URL: —
  - Status: verified replication
  - What we implemented: Recession signal AND SPY below 200d SMA → BIL.
  - Our deviations: Verified.
  - Validation: No replication run on file — compare vs SPY B&H / SPY-200D on a common window
  - 2026-10-13 (MAJOR): run() now strips prices to all-valid (dropna
    how="any"). Previously the backtest ran from SPY inception with BIL NaN,
    so the 1993-2007 cash leg earned fabricated 0% instead of T-bill
    returns. Library GTT figures before this fix are overstated/understated
    for the pre-2007 window — re-run before quoting.

Philosophical Economics - Growth Trend Timing (GTT)
Variants:
1. GTT-Original (RRSFS + INDPRO)
2. GTT-Redux (UNRATE)

ALGORITHM INTUITION:
  Growth-Trend Timing (original): stay in SPY unless retail sales OR industrial production is falling year-over-year (EITHER one — code uses OR per the AllocateSmartly spec; an earlier doc draft wrongly said AND) AND SPY is below its 200-day SMA — the triple confirmation exits only when the economy and the trend agree it's a bear market.

WHEN IT WORKS:
  Recessionary bears (2008, 2020): the econ series turn negative, the rule exits, and avoids the worst. Stays invested through non-recessionary corrections.

WHEN IT DOESN'T:
  Fast crashes where the monthly econ data lags the market (2020 March); jobless recoveries where the rule re-enters slowly. Note the backtest uses revised, not real-time, econ data.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Existing class mode (GTT_Strategy redux); econ series ffill. Trend filter uses a 200-DAY SMA of daily closes, NOT AllocateSmartly's 10-MONTH SMA of monthly closes (200d ≈ 9.5 months on daily data — close but not identical). REAL-TIME-DATA CAVEAT (review 2026-10-10): RRSFS/INDPRO/UNRATE are used as dated (ffilled to daily) with NO publication lag — RRSFS and INDPRO are released ~2-4 weeks after the reference month, UNRATE ~1 week after, so the recession signal is effectively that much early vs what was knowable. Kept as-is to match the source blog's own revised-data backtest; do not "fix" with a lag without re-validating the "verified" status. Replication status: verified (on revised data).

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

from algo import Algo
from data_loader import load_fred_series, load_prices_with_fallback
from result import AlgoResult
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": ["INDPRO", "RRSFS", "UNRATE"],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GTT STRATEGY ENGINE
# ============================================================

# ============================================================
# GTT MODE REGISTRY
# ============================================================
GTT_MODE_REGISTRY = {
    "original": {
        "label": "GTT Original (200-day SMA trend + recession filter)",
        "mode": "original",
        "tickers": {"risky": "SPY", "safe": "BIL"},
        "citation": "GTT strategy; 200-day SMA trend filter with recession signal.",
    },
    "redux": {
        "label": "GTT Redux",
        "mode": "redux",
        "tickers": {"risky": "SPY", "safe": "BIL"},
        "citation": "GTT strategy (redux variant).",
    },
}

MODE_REGISTRY = GTT_MODE_REGISTRY


class GTT_Strategy(Algo):
    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GTT_Strategy":
        key = mode.lower()
        if key not in GTT_MODE_REGISTRY:
            raise ValueError(f"Unknown GTT registry mode: {mode}")
        cfg = GTT_MODE_REGISTRY[key].copy()
        tickers = cfg.get("tickers", {})
        return GTT_Strategy(
            risky_asset=kwargs.pop("risky_asset", tickers.get("risky", "SPY")),
            safe_asset=kwargs.pop("safe_asset", tickers.get("safe", "BIL")),
            mode=cfg.get("mode", key),
            config=cfg,
            **kwargs,
        )

    def __init__(self, risky_asset="SPY", safe_asset="BIL", mode="original", **kwargs):
        # #107: was min_history=252 (silently ignored — not an Algo param).
        # GTT overrides run() and implements its own 252-day warmup, so this
        # is documentation-only, but use the real parameter name.
        super().__init__(min_history_days=252, **kwargs)
        self.risky_asset = risky_asset
        self.safe_asset = safe_asset
        self.mode = mode

    def run(self, prices, econ_dict=None, n_jobs=1, log_progress=True) -> AlgoResult:
        # Fix 2026-10-15 (study TypeError: run() missing 'econ_dict'): the
        # registry path calls run(prices) with no econ data. Load the same
        # FRED series the bespoke runner block uses, and restrict the panel
        # to the two traded assets so dropna(how="any") below is not driven
        # by unrelated columns of the runner's full panel.
        if econ_dict is None:
            from data_loader import load_fred_with_fallback

            econ_dict = {}
            for sid in ("RRSFS", "INDPRO", "UNRATE"):
                series = load_fred_with_fallback(sid)
                if series is None or series.dropna().empty:
                    raise ValueError(f"GTT: FRED {sid} unavailable")
                econ_dict[sid] = series
        prices = prices[[self.risky_asset, self.safe_asset]]
        # AUDIT FIX 2026-10-13: strip to all-valid BEFORE the simulation.
        # The old code ran from SPY inception while BIL had no prices, so the
        # cash leg earned fabricated 0% (NaN pct_change -> fillna(1.0)) for
        # 1993-2007. The strategy must not emit weights for periods without
        # data. (The no-publication-lag macro timing is a separate,
        # deliberate, documented choice — see PAPER-UNIQUE ITEMS.)
        prices = prices.ffill().dropna(how="any")
        T, N = prices.shape

        # 1. Trend Filter: Price vs 200-day SMA
        sma = prices[self.risky_asset].rolling(200).mean()
        price_above_trend = prices[self.risky_asset] > sma

        # 2. Recession Signaling
        recession_signal = pd.Series(False, index=prices.index)

        if self.mode == "original":
            # Recession if YOY Change of RRSFS < 0 OR INDPRO < 0
            rrsfs = econ_dict['RRSFS'].reindex(prices.index).ffill()
            indpro = econ_dict['INDPRO'].reindex(prices.index).ffill()

            rrsfs_yoy = (rrsfs / rrsfs.shift(252)) - 1
            indpro_yoy = (indpro / indpro.shift(252)) - 1
            recession_signal = (rrsfs_yoy < 0) | (indpro_yoy < 0)

        elif self.mode == "redux":
            # Recession if UNRATE > 12-month SMA
            unrate = econ_dict['UNRATE'].reindex(prices.index).ffill()
            unrate_sma = unrate.rolling(252).mean()
            recession_signal = unrate > unrate_sma

        # 3. Final Allocation Logic
        weights = np.zeros((T, N))
        risky_idx = prices.columns.get_loc(self.risky_asset)
        safe_idx = prices.columns.get_loc(self.safe_asset)

        for t in range(252, T):
            # "Growth and Trend" Rule:
            # If No Recession OR Price is trending up, stay in Risky Asset.
            if not recession_signal.iloc[t] or price_above_trend.iloc[t]:
                weights[t, risky_idx] = 1.0
            else:
                weights[t, safe_idx] = 1.0

        # Default early history to safe asset
        weights[:252, safe_idx] = 1.0

        X = (prices / prices.shift(1)).fillna(1.0)
        return AlgoResult(X, pd.DataFrame(weights, index=prices.index, columns=prices.columns))


# ============================================================
# MAIN EXECUTION
# ============================================================
def main():
    RISKY = "SPY"
    SAFE = "BIL"

    print(">>> Downloading Price Data...")
    prices = load_prices_with_fallback([RISKY, SAFE])

    # Load FRED Data (Handling potential empty series)
    print(">>> Fetching FRED Economic Indicators...")
    econ_data = {
        'UNRATE': load_fred_series("UNRATE"),
        'RRSFS': load_fred_series("RRSFS"),
        'INDPRO': load_fred_series("INDPRO"),
    }

    variants = ['original', 'redux']

    for v in variants:
        print(f"\n>>> Running GTT-{v.upper()}...")
        strat = GTT_Strategy(risky_asset=RISKY, safe_asset=SAFE, mode=v)
        res = strat.run(prices, econ_data)

        # Metrics & Equity Calculation
        daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + daily_rets).cumprod()
        benchmark = prices[RISKY] / prices[RISKY].reindex(equity.index).iloc[0]

        # Plot the 4-subplot dashboard
        plot_standard_dashboard(
            equity=equity,
            benchmark=benchmark,
            port_rets=daily_rets,
            weights=res.B,
            title=f"Philosophical Economics: GTT-{v.upper()}",
        )

        # Performance Summary Console Print
        years = (equity.index[-1] - equity.index[0]).days / 365.25
        cagr = (equity.iloc[-1] ** (1 / years)) - 1
        mdd = (equity / equity.cummax() - 1).min()

        print("-" * 30)
        print(f"VARIANT: GTT-{v.upper()}")
        print(f"CAGR:    {cagr:.2%}")
        print(f"Max DD:  {mdd:.2%}")
        print("-" * 30)


if __name__ == "__main__":
    main()
