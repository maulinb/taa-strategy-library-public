#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  BestFolio Research Team (2026), "I blended the king of TAA (HAA) with the
  king of return stacking (RSST)", https://bestfolio.app/blog/haa-rsst-ucits
  Status: PROMOTED live-ETF implementation; not a verified replication of
  the article's synthetic 1987 history.
  US mode: HAA-Simple signals (SPY 13612U and TIP 13612U) hold 100% RSST
  risk-on; otherwise choose the higher-momentum defensive asset only if its
  momentum is positive, falling back to BIL when neither defensive asset has
  positive momentum.
  UCITS mode: 50% Xtrackers S&P 500 2x (XS2D.L) + 50% DBMF.L risk-on;
  same HAA-Simple defensive selection and BIL fallback.
  Deviations: DBMF.L is the London USD listing of the iMGP DBi Managed Futures
  UCITS ETF (ISIN LU2951555585; LSE listing 2025-04-22). XS2D.L is the USD-traded
  London listing of the Xtrackers 2x S&P 500 UCITS ETF (ISIN LU0411078552), the
  same fund as the Xetra EUR listing DBPG.DE.
  BestFolio's updated reconstruction uses KMLM (2020) -> US DBMF (May 2019)
  -> monthly Barclay BTOP50 (1987; earlier history reconstructed); it uses
  DBMF UCITS from March 2025 for the UCITS build. This sandbox intentionally
  uses only the actual tradable ETF histories and does not recreate that
  synthetic proxy chain.
  BestFolio reports reconstructed 1987-2026 results of ~14% CAGR / -19%
  month-end MaxDD / 1.0 Sharpe for US RSST and ~13% / -18% / 1.1 for UCITS;
  these are source claims, not results from this code. Its "live since 2019"
  window is not fully live RSST/UCITS ETF history. No synthetic pre-inception
  history is fabricated.
  Source article reports 10 bps per side turnover cost; applied here as
  AlgoResult fee=0.001. Validation: synthetic tests only; no performance claim.

ALGORITHM INTUITION:
  Keep HAA-Simple's two-part monthly exit (TIP canary and SPY's own momentum),
  but replace the plain equity holding with a return-stacked sleeve. RSST
  combines roughly 100% S&P 500 and 100% managed futures in one ETF. The UCITS
  approximation uses half a daily 2x S&P 500 ETF and half a managed-futures
  UCITS ETF, targeting 100% equity plus 50% managed futures.

WHEN IT WORKS / WHEN IT DOESN'T:
  Expected to benefit when equities rise and managed futures diversify, and
  when the HAA exit avoids prolonged weak-equity regimes. It can still suffer
  rapid equity crashes before monthly signals turn, and managed futures can
  whipsaw in sideways markets. Leveraged daily-reset UCITS equity exposure
  has path-dependent compounding drag in volatile markets.

PAPER-UNIQUE ITEMS:
  Month-end 13612U = arithmetic mean of 1, 3, 6 and 12 month total returns.
  Risk-on requires both SPY and TIP momentum > 0. Risk-off selects whichever
  of IEF/BIL has the higher positive 13612U momentum; if neither is positive,
  BIL is selected. US risk-on weight is 100% RSST.
  UCITS risk-on weights are 50% XS2D.L and 50% DBMF.L. Monthly decisions are
  made at the last trading day and executed next trading day by the framework.
  Both UCITS legs use USD-traded London listings (XS2D.L and DBMF.L), avoiding
  an unmodeled EUR/USD mismatch. DBMF.L listing and live-only history are
  explicit implementation limits.

DRAWDOWN ANATOMY:
  No strategy-specific drawdown attribution has yet been measured. Source warns
  that HAA's canary is not a fast equity-crash detector (2008 canary turn came
  late); SPY momentum exited earlier in that episode. UCITS daily-reset
  leverage may amplify path-dependent losses. These are source/instrument
  caveats, not results from this implementation.

WHERE TO FIND RESULTS:
  Production implementation: strategy_haa_rsst.py
  Research provenance: research/sandbox/sandbox_strategy_haa_rsst.py
  Production tests: tests/test_haa_rsst.py
  Live comparison runner: research/sandbox/run_haa_rsst_backtest.py
  Live metrics output (generated locally): research/sandbox/haa_rsst_live_metrics.json
  Performance validation and paper-map entry are pending promotion review.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance rules,
  or data sources, update SOURCE, ALGORITHM INTUITION, PAPER-UNIQUE ITEMS,
  DRAWDOWN ANATOMY and validation references. Do not leave stale docs.
"""

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# No deep-history proxy chain is used: the US mode starts with actual RSST
# history; the UCITS mode starts when both UCITS sleeves have data.
DATA_SOURCES = {
    "yahoo": ["RSST", "SPY", "TIP", "IEF", "BIL", "XS2D.L", "DBMF.L"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

HAA_RSST_MODE_REGISTRY = {
    "haa_rsst_us": {
        "label": "HAA-Simple + RSST (US live ETF)",
        "holding_assets": ["RSST"],
        "risk_on_weights": {"RSST": 1.0},
        "citation": "BestFolio HAA + RSST US version; actual RSST price history only",
    },
    "haa_rsst_ucits": {
        "label": "HAA-Simple + UCITS return-stack approximation",
        "holding_assets": ["XS2D.L", "DBMF.L"],
        "risk_on_weights": {"XS2D.L": 0.5, "DBMF.L": 0.5},
        "citation": "BestFolio UCITS construction; DBMF.L is the London USD listing",
    },
}
MODE_REGISTRY = HAA_RSST_MODE_REGISTRY
MODES = {"HAAReturnStacking": list(HAA_RSST_MODE_REGISTRY)}


class HAAReturnStacking(Algo):
    """HAA-Simple exit logic applied to a return-stacked offensive sleeve."""

    PRICE_TYPE = "absolute"
    SIGNAL_ASSETS = ("SPY", "TIP")
    DEFENSIVE_ASSETS = ("IEF", "BIL")
    TURNOVER_FEE = 0.001  # 10 bps per side, as stated in BestFolio article

    @classmethod
    def from_registry(cls, mode: str, **kwargs):
        key = mode.lower()
        if key not in HAA_RSST_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA return-stacking mode: {mode}")
        cfg = HAA_RSST_MODE_REGISTRY[key].copy()
        return cls(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="haa_rsst_us", config=None, **kwargs):
        if config is None:
            if mode not in HAA_RSST_MODE_REGISTRY:
                raise ValueError(f"Unknown HAA return-stacking mode: {mode}")
            config = HAA_RSST_MODE_REGISTRY[mode].copy()
        super().__init__(min_history_months=12, **kwargs)
        self.mode = mode
        self.config = config
        self.holding_assets = list(config["holding_assets"])
        self.risk_on_weights = dict(config["risk_on_weights"])
        self.investable = sorted(set(self.holding_assets) | set(self.DEFENSIVE_ASSETS))
        self.PANEL_UNIVERSE = set(self.investable) | set(self.SIGNAL_ASSETS)

        if set(self.risk_on_weights) != set(self.holding_assets):
            raise ValueError("Risk-on weights must cover exactly the configured holding assets.")
        if not np.isclose(sum(self.risk_on_weights.values()), 1.0):
            raise ValueError("Risk-on weights must sum to 1.")

    @staticmethod
    def _mom_13612u(monthly_prices: pd.DataFrame) -> pd.DataFrame:
        """Arithmetic mean of 1/3/6/12-month total returns."""
        returns = [monthly_prices.pct_change(h, fill_method=None) for h in (1, 3, 6, 12)]
        return sum(returns) / 4.0

    @staticmethod
    def _month_ends(prices: pd.DataFrame) -> pd.DataFrame:
        """Use the last observed trading session in each month."""
        return prices.groupby(prices.index.to_period("M")).tail(1)

    def _required_panel(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        required = sorted(self.PANEL_UNIVERSE)
        missing = [ticker for ticker in required if ticker not in prices_daily.columns]
        if missing:
            raise ValueError(f"{self.mode}: missing required price columns: {missing}")
        panel = prices_daily.loc[:, required].copy().sort_index()
        panel.index = pd.to_datetime(panel.index)
        if panel.index.has_duplicates:
            raise ValueError("Price panel contains duplicate dates.")
        # Match run_all_strategies._prepare_panel_for_mode: the mode's own
        # declared holdings + signals define the common valid start. Forward
        # fill only past observations (never backfill), then trim leading rows
        # until every required series has a real observation.
        return panel.ffill().dropna(subset=required)

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        panel = self._required_panel(prices_daily)
        monthly = self._month_ends(panel)
        momentum = self._mom_13612u(monthly)

        # A decision is eligible only when SPY, TIP and both defensive assets
        # have a complete 13612U score. Holdings must also have actual prices.
        decision_assets = list(self.SIGNAL_ASSETS) + list(self.DEFENSIVE_ASSETS)
        valid = momentum[decision_assets].notna().all(axis=1)
        for ticker in self.holding_assets:
            valid &= monthly[ticker].notna()
        if not valid.any():
            raise ValueError(f"{self.mode}: insufficient common history for 13612U signals.")
        first_valid = valid[valid].index[0]

        columns = self.investable
        weights = pd.DataFrame(np.nan, index=monthly.index, columns=columns, dtype=float)
        valid_dates = monthly.index[monthly.index >= first_valid]
        # Warm-up rows stay NaN; every eligible decision row is a complete
        # target vector with explicit zeros for unheld assets.
        weights.loc[valid_dates, :] = 0.0
        for date in valid_dates:
            row = momentum.loc[date]
            risk_on = (row["SPY"] > 0.0) and (row["TIP"] > 0.0)
            if risk_on:
                for ticker, weight in self.risk_on_weights.items():
                    weights.loc[date, ticker] = weight
            else:
                # Match the repository's established HAA-Simple engine:
                # choose the highest-momentum defensive asset only when its
                # momentum is positive; otherwise fall back to BIL.
                defensive = row.loc[list(self.DEFENSIVE_ASSETS)].astype(float)
                best_defensive = defensive.idxmax()
                chosen = best_defensive if defensive[best_defensive] > 0.0 else "BIL"
                weights.loc[date, chosen] = 1.0

        active = weights.dropna(how="all")
        if not np.allclose(active.sum(axis=1).to_numpy(), 1.0, atol=1e-10):
            raise RuntimeError("HAA return-stacking weights do not sum to 1.")
        return weights

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0):
        panel = self._required_panel(prices_daily)
        monthly_weights = self._compute_monthly_weights(panel)
        first_signal = monthly_weights.dropna(how="all").index.min()
        px = panel.loc[panel.index >= first_signal, self.investable].copy()
        if px.empty:
            raise ValueError(f"{self.mode}: no daily prices after first valid signal.")
        # Convention A: B is indexed by decision date. The runner applies
        # the one and only T+1 execution shift; never shift B here.
        signal_dates = monthly_weights.index.union(px.index).sort_values()
        B = monthly_weights.reindex(signal_dates).ffill().reindex(px.index)
        if B.isna().any().any():
            raise RuntimeError("Unexpected NaN allocation after the first valid signal.")
        X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        result = AlgoResult(X, B, initial_wealth=initial_wealth)
        result.fee = self.TURNOVER_FEE
        return result


    def run(self, S, n_jobs=1, log_progress=True):
        """Run on the supplied price panel; _required_panel enforces live history."""
        return self.run_daily_direct(S)
