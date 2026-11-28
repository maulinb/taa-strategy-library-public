#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Butler, Philbrick, Gordillo & Varadi (2012/2015), "Adaptive Asset Allocation: A Primer"
  - URL: SSRN 2328254
  - Status: verified replication
  - What we implemented: 6m momentum top-5 min-variance (Exhibit 5); always fully invested.
  - Our deviations: primer_ex5 verified (never defensive). extended mode (non-paper): multi-horizon risk-adj momentum + Ledoit-Wolf min-var + vol-regime blend + absolute-momentum gate/conviction-scaled safe-asset floor. FIXED 2026-10-09: mo
  - Validation: primer_ex5: Ours 9.34%/0.9038/-23.19% (2008-06-02→2026-10-09). extended (fixed): Ours 6.53%/0.7507/-19.56% (2008-04-30→2026-10-09); defensive 11/223 months (4.9%), incl 80% SHY Oct-2008; pre-fix extended was 100% SHY (1.49% CAGR). LedoitWolf patch (Maulin 2026- NOTE (2026-10-12, CRITICAL): run_daily_direct rebalance engine fixed — signals now fall on the LAST TRADING day of each month (derived from the price index); previously `date in B_m.index` compared trading days to calendar month-end labels so ~30% of rebalances were silently skipped, and wealth collapsed to 0 before the first rebalance when the first month-end label was a weekend (shares all zero). Prior validation figures measured on the buggy engine are SUPERSEDED.
  - EXTENDED MODE 2026-11-25 (low-drawdown audit §2, batch E2; NEW mode
    only, originals unchanged): primer_ex5_ext — HYG→VWEHX labeled
    proxy (same high-yield corporate asset class, different index:
    Bloomberg U.S. Corporate High Yield vs Markit iBoxx USD Liquid High
    Yield). Seam: VWEHX first valid 1980-01-02; _ext window starts
    2006-08-31 (DBC 2006-02-06 + 6m momentum). Measured overlap cost
    (total-return legs, 2007-04-11→2026-11-23): VWEHX trails HYG by
    −0.64pp/yr CAGR, monthly-return corr 0.906. Stress throttle: the
    original primer_ex5 is locked in at 0.5 (Oct-10 test IMPROVED); the
    _ext mode carries the same 0.5 factor (lowdd trial T3 rule; see
    throttle_additions_E2.csv). Runner-verified window/figures (paper
    map): primer_ex5_ext 2006-08-31→2026-11-23, 9.44%/0.99/MaxDD-d −19.42%
    (MaxDD-m −17.15%), daily leg (FILE_FILTER trial run 2, Nov 25, 2026,
    EXIT=0, 79 runs, 0 omitted). Overlap vs primer_ex5
    (2007-10-31→2026-11-23) +0.29pp CAGR — PASS (bar 0.30pp, just inside;
    opposite sign to the fund-level −0.64pp — min-variance reweighting
    interaction, not the leg return).

Created on Mon Jan 12 14:35:10 2026

@author: maulin

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: primer_ex5: Ours 9.34%/0.9038/-23.19% (2008-06-02→2026-10-09). extended (fixed): Ours 6.53%/0.7507/-19.56% (2008-04-30→2026-10-09); defensive 11/223 months (4.9%), incl 80% SHY Oct-2008; pre-fix extend

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: primer_ex5 verified (never defensive). extended mode (non-paper): multi-horizon risk-adj momentum + Ledoit-Wolf min-var + vol-regime blend + absolute-momentum gate/conviction-scaled safe-asset floor. FIXED 2026-10-09: momentum vol was rolling(252) on monthly prices (all-NaN -> 100% SHY forever); min_risky_weight floor was dead (blend normalized to 1.0 before check). Replication status: verified.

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

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Adaptive Asset Allocation (AAA)

Two modes:
- mode="extended"     : your richer AAA (multi-horizon risk-adjusted momentum,
                         Ledoit-Wolf min-var, regime blending, safe asset)
- mode="primer_ex5"   : paper-style Exhibit 5:
                         - 10 assets
                         - 6-month momentum
                         - Top 5 by 6m momentum
                         - Minimum-variance weights on top 5
                         - No regime blend, no safe-asset floor

Paper reference:
Butler, Philbrick, Gordillo (2015), "Adaptive Asset Allocation: A Primer"
https://ssrn.com/abstract=2328254

Fixes (2026-10-09):
- Extended-mode momentum vol used rolling(252) on MONTHLY prices (all-NaN);
  now uses trailing daily realized vol. Before this, extended mode sat in
  100% SHY for its entire history.
- min_risky_weight floor was dead (blend was normalized to 1.0 before the
  check); now an absolute-momentum gate + conviction scaling lets weak
  conviction shrink the risky book and sweep the remainder to the safe asset.
- Added MODE_REGISTRY / from_registry so the runner discovers both modes.

ASSUMPTIONS (extended mode, non-paper):
- Absolute-momentum gate: only positive risk-adjusted scores earn momentum
  weight (Antonacci-style); not in Butler et al.
- Conviction scaling: the min-var leg is scaled by the share of top momentum
  picks with positive scores. Without this the floor could never bind.
- primer_ex5 is the paper-faithful mode (no gate, no safe asset).
"""

import numpy as np
import pandas as pd
import yfinance as yf
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "DBC",
        "EFA",
        "GLD",
        "HYG",
        "IWM",
        "LQD",
        "SHY",
        "SPY",
        "TLT",
        "VFIAX",
        "VNQ",
        "VWEHX",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Default universe: 10 global assets (ETF proxies)
DEFAULT_UNIVERSE = [
    "VFIAX",  # US large-cap
    "IWM",  # US small-cap
    "EFA",  # Developed ex-US
    "VWO",  # Emerging markets
    "VNQ",  # REITs
    "DBC",  # Commodities
    "GLD",  # Gold
    "TLT",  # Long Treasuries
    "HYG",  # High-yield credit
    "LQD",  # Investment-grade credit
]

# Per-algorithm ticker roles — the single place to update tickers for AAA.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals. Role names are AAA-specific.
_TICKERS = {
    "safe_asset": "SHY",  # short-term Treasuries (extended-mode defensive leg)
}


MODE_REGISTRY = {
    "extended": {"tickers": _TICKERS, "mode": "extended"},
    "primer_ex5": {"tickers": _TICKERS, "mode": "primer_ex5"},
}

# --- Low-drawdown _ext mode (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Labeled proxy extension: HYG→VWEHX (Vanguard High-Yield
# Corporate Fund, in-panel from 1980; same high-yield corporate asset
# class, different index — VWEHX tracks the Bloomberg U.S. Corporate
# High Yield index vs HYG's Markit iBoxx USD Liquid High Yield index —
# so a labeled PROXY, not a same-index splice). Seam: VWEHX first valid
# 1980-01-02; the _ext window starts 2006-08-31 (next binder DBC
# 2006-02-06 + 6m momentum). Measured overlap cost (total-return legs,
# 2007-04-11→2026-11-23): VWEHX trails HYG by −0.64pp/yr CAGR,
# monthly-return corr 0.906 (daily corr 0.523 — mutual-fund NAV timing
# noise; monthly modes splice cleanly). Original modes untouched.
# No PANEL_UNIVERSE needed: self.universe already declares the mode's
# tickers (column scope via _mode_panel_universe). Throttle: the
# original primer_ex5 is locked in at 0.5 (Oct-10 test IMPROVED); the
# _ext mode carries the same 0.5 factor (lowdd trial T3 rule; see
# throttle_additions_E2.csv).
MODE_REGISTRY["primer_ex5_ext"] = {
    "tickers": _TICKERS,
    "mode": "primer_ex5",
    "universe": ["VWEHX" if t == "HYG" else t for t in DEFAULT_UNIVERSE],
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AdaptiveAssetAllocation": ["extended", "primer_ex5", "primer_ex5_ext"]}


class AdaptiveAssetAllocation(Algo):
    """
    Adaptive Asset Allocation – Butler et al. inspired.

    Modes:
    - "extended":
        * multi-horizon, risk-adjusted momentum
        * Ledoit-Wolf shrinkage
        * volatility regime blending (momentum vs min-var)
        * safe-asset floor
    - "primer_ex5":
        * 6-month momentum
        * top 5 by 6m momentum
        * min-variance weights on those 5
        * no regime blending, no safe-asset injection
    """

    PRICE_TYPE = "absolute"

    def __init__(
        self,
        universe=None,
        mode="extended",
        # ---- extended-mode params ----
        lookback_short=3,  # short momentum horizon (months)
        lookback_long=12,  # long momentum horizon (months)
        vol_lookback=63,  # volatility regime window (days)
        vol_threshold=0.15,  # annualized vol threshold for regime
        momentum_weight_high_vol=0.3,
        momentum_weight_low_vol=0.7,
        n_select_mom=5,
        max_weight_per_asset=0.35,
        min_risky_weight=0.3,
        config=None,
        **kwargs,
    ):
        super().__init__(**kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.universe = universe or DEFAULT_UNIVERSE
        self.safe_asset = tickers["safe_asset"]
        self.mode = mode

        # Extended-mode hyperparameters
        self.lookback_short = lookback_short
        self.lookback_long = lookback_long
        self.vol_lookback = vol_lookback
        self.vol_threshold = vol_threshold
        self.momentum_weight_high_vol = momentum_weight_high_vol
        self.momentum_weight_low_vol = momentum_weight_low_vol
        self.n_select_mom = n_select_mom
        self.max_weight_per_asset = max_weight_per_asset
        self.min_risky_weight = min_risky_weight

        self._last_result = None
        self._start_date = None

    @classmethod
    def from_registry(cls, mode="extended", **kwargs):
        """Instantiate from MODE_REGISTRY (used by run_all_strategies.py)."""
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown AAA mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    # --------------------------------------------------------
    # Shared min-variance helper
    # --------------------------------------------------------
    def _min_variance_weights(self, cov_matrix: pd.DataFrame):
        """
        Min-variance weights with no shorting and max-weight constraints.
        Uses Ledoit-Wolf shrinkage for extended mode, and plain cov for
        primer mode (we pass in whatever cov we want).
        """
        # If cov_matrix is already shrunk, we just use it.
        cov = cov_matrix.to_numpy()
        n = cov.shape[0]

        def objective(w):
            return w.T @ cov @ w

        constraints = [
            {'type': 'eq', 'fun': lambda w: np.sum(w) - 1},
            {'type': 'ineq', 'fun': lambda w: w},  # w >= 0
            {'type': 'ineq', 'fun': lambda w: self.max_weight_per_asset - w},
        ]
        bounds = [(0, self.max_weight_per_asset) for _ in range(n)]

        res = minimize(
            objective,
            x0=np.ones(n) / n,
            method='SLSQP',
            bounds=bounds,
            constraints=constraints,
        )

        if res.success:
            w = res.x
        else:
            vol = np.sqrt(np.diag(cov))
            w = 1 / vol
            w /= w.sum()

        return pd.Series(w, index=cov_matrix.index)

    # --------------------------------------------------------
    # Extended mode: multi-horizon risk-adjusted momentum
    # --------------------------------------------------------
    def _get_multi_horizon_momentum(self, prices_m: pd.DataFrame, daily_rets: pd.DataFrame) -> pd.Series:
        """Risk-adjusted momentum over short + long horizons (extended mode).

        Returns come from month-end prices; volatility is trailing realized
        vol from DAILY returns (252d window, min 63 obs), annualized.

        FIX (2026-10-09): the old code ran ``prices_m.pct_change().rolling(252)``
        on MONTHLY prices with only ~25 rows in the window, so vol was
        all-NaN, every score was NaN, and extended mode sat in 100% safe asset
        for its entire history. Daily returns are now passed in explicitly.
        """
        short_ret = prices_m.pct_change(self.lookback_short)
        long_ret = prices_m.pct_change(self.lookback_long)

        combined_ret = (short_ret + long_ret) / 2

        vol = daily_rets.rolling(252, min_periods=63).std().iloc[-1] * np.sqrt(252)

        return combined_ret.iloc[-1] / vol.replace(0, np.nan)

    # --------------------------------------------------------
    # Extended mode: compute monthly weights
    # --------------------------------------------------------
    def _compute_monthly_weights_extended(self, prices: pd.DataFrame):
        monthly = month_end(prices.dropna(how="all"), "last").ffill()
        daily_rets = prices.pct_change()

        B = pd.DataFrame(np.nan, index=monthly.index, columns=self.universe + [self.safe_asset])

        for date in monthly.index[self.lookback_long :]:
            window_end = date
            window_start = window_end - pd.DateOffset(months=self.lookback_long * 2)
            recent_prices = monthly.loc[window_start:window_end, self.universe]
            recent_daily = daily_rets.loc[window_start:window_end, self.universe]

            # Momentum component (multi-horizon, risk-adjusted)
            mom_scores = self._get_multi_horizon_momentum(recent_prices, recent_daily)
            mom_scores = mom_scores.dropna()
            if len(mom_scores) < 3:
                B.loc[date, self.safe_asset] = 1.0
                continue

            # Absolute-momentum gate: only positive risk-adjusted scores earn
            # momentum weight. Fixed 1/n_select_mom denominator, so gated-out
            # assets shrink the leg instead of concentrating it in survivors.
            top_assets = mom_scores.nlargest(self.n_select_mom).index
            mom_weights = pd.Series(0.0, index=self.universe)
            pos_assets = top_assets[mom_scores[top_assets] > 0]
            mom_weights[pos_assets] = 1.0 / self.n_select_mom

            # Min-variance component with Ledoit-Wolf shrinkage
            # FIX (2026-10-09, Maulin): fit on raw daily OBSERVATIONS, not on the
            # sample covariance matrix. LedoitWolf.fit(X) expects
            # (n_samples, n_features); fitting on the 10x10 cov matrix made it
            # shrink the covariance-of-a-covariance-matrix. Annualize after.
            # .dropna() because pct_change()'s first row is NaN and LedoitWolf
            # rejects NaN (the old .cov() path tolerated it).
            obs = recent_daily[self.universe].dropna().values
            cov_shrunk = LedoitWolf().fit(obs).covariance_ * 252
            cov_shrunk_df = pd.DataFrame(cov_shrunk, index=self.universe, columns=self.universe)
            mv_weights = self._min_variance_weights(cov_shrunk_df)

            # Volatility regime filter
            recent_vol = recent_daily.mean(axis=1).rolling(self.vol_lookback).std().iloc[-1] * np.sqrt(252)
            if recent_vol > self.vol_threshold:
                momentum_weight = self.momentum_weight_high_vol
            else:
                momentum_weight = self.momentum_weight_low_vol

            # Conviction scaling: share of top momentum picks with positive
            # scores. Scales the whole risky budget — when momentum finds
            # nothing positive, min-var doesn't keep a full risky book either.
            # (Without this, the convex blend could never sum below
            # 1 - momentum_weight, and the min_risky_weight floor below
            # could never bind.)
            conviction = len(pos_assets) / self.n_select_mom

            blend_weights = momentum_weight * mom_weights + (1 - momentum_weight) * mv_weights * conviction

            # Defensive shift: weak conviction -> sweep the remainder into the
            # safe asset so monthly weights still sum to 1 (the daily engine
            # assumes fully-invested weights; uninvested weight would leak).
            #
            # FIX (2026-10-09): the old code normalized blend_weights to sum
            # to 1.0 BEFORE this check, so risky_sum was always 1.0 and the
            # floor never fired. It also scaled the universe leg by
            # (1 - safe_alloc) / risky_sum == 1.0 (a no-op).
            risky_sum = float(blend_weights.sum())
            if risky_sum < self.min_risky_weight:
                B.loc[date, self.safe_asset] = 1.0 - risky_sum
                B.loc[date, self.universe] = blend_weights.values
            else:
                B.loc[date, self.universe] = (blend_weights / risky_sum).values

        return monthly, B

    # --------------------------------------------------------
    # Primer Exhibit 5 mode: 6-month momentum + min-var on top 5
    # --------------------------------------------------------
    def _compute_monthly_weights_primer_ex5(self, prices: pd.DataFrame):
        """
        Paper-style Exhibit 5 implementation:

        - Monthly prices (month-end).
        - 6-month momentum.
        - Top 5 by 6m momentum.
        - Minimum-variance weights on those 5 (sample cov).
        - No safe asset, no regime blending.
        """
        monthly = month_end(prices[self.universe], "last").ffill()
        daily_rets = prices[self.universe].pct_change()

        B = pd.DataFrame(np.nan, index=monthly.index, columns=self.universe)

        # We need at least 6 months of history for 6m momentum
        start_idx = 6

        for date in monthly.index[start_idx:]:
            # 6-month momentum window
            mom_start = date - pd.DateOffset(months=6)
            mom_window = monthly.loc[mom_start:date]

            if len(mom_window) < 7:
                continue

            # 6-month simple returns
            mom_6m = mom_window.pct_change(6).iloc[-1]
            mom_6m = mom_6m.dropna()

            if len(mom_6m) < self.n_select_mom:
                continue

            top_assets = mom_6m.nlargest(self.n_select_mom).index

            # Covariance on daily returns over same 6m window
            cov_start = mom_start
            cov_window = daily_rets.loc[cov_start:date, top_assets]
            if cov_window.dropna().empty:
                continue

            cov = cov_window.cov() * 252  # annualized

            # Min-variance weights on top 5
            mv_weights = self._min_variance_weights(cov)
            B.loc[date, top_assets] = mv_weights.values

        return monthly, B

    # --------------------------------------------------------
    # Dispatch monthly weights based on mode
    # --------------------------------------------------------
    def compute_monthly_weights(self, prices: pd.DataFrame):
        if self.mode == "primer_ex5":
            return self._compute_monthly_weights_primer_ex5(prices)
        elif self.mode == "extended":
            return self._compute_monthly_weights_extended(prices)
        else:
            raise ValueError(f"Unknown AAA mode: {self.mode}")

    # --------------------------------------------------------
    # Daily fixed-shares engine (shared)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly, B_m = self.compute_monthly_weights(prices_daily)

        # Determine assets to trade
        if self.mode == "primer_ex5":
            assets = self.universe
        else:
            assets = self.universe + [self.safe_asset]

        # --- Last-tradable-day rebalance schedule (fixed 2026-10-12) ---
        # B_m carries calendar month-end labels from resample("ME"), but the
        # underlying signal is the last available trading day's observation.
        # Per standing convention, monthly signals fall on the LAST TRADING
        # day of each calendar month, derived from the price index itself.
        # Two CRITICAL bugs fixed here:
        #   (a) the old loop ran `current_value = (shares * px).sum()` every
        #       day including pre-allocation days (shares all zero) -> wealth
        #       collapsed to 0 before the first rebalance and every later
        #       allocation was w_target * 0;
        #   (b) `if date in B_m.index` compared trading days against calendar
        #       month-end labels -> weekend month-ends never matched and ~30%
        #       of rebalances were silently skipped.
        # The rebalance check is now: "is this date the last trading day of
        # its calendar month?" — answered from the actual price index.
        px_all = prices_daily[assets].sort_index()
        last_td = px_all.dropna(how="all").groupby(px_all.dropna(how="all").index.to_period("M")).tail(1).index
        td_of_month = {(d.year, d.month): d for d in last_td}
        rebal = {}
        for me in B_m.index:
            td = td_of_month.get((me.year, me.month))
            if td is not None:
                rebal[td] = B_m.loc[me].reindex(assets).fillna(0.0)

        # Determine first date with non-zero weights
        nonzero_dates = [d for d, w in rebal.items() if w.abs().sum() > 0]
        if len(nonzero_dates) == 0:
            raise ValueError("No non-zero weight dates in B_m; check data/universe.")
        start_date = min(nonzero_dates)
        self._start_date = start_date

        px = px_all.loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        B_d = pd.DataFrame(np.nan, index=px.index, columns=assets)
        shares = pd.Series(0.0, index=assets)
        current_value = initial_wealth
        allocated = False

        for date in px.index:
            if date in rebal:
                w_target = rebal[date]
                if w_target.abs().sum() > 0:
                    dollar_alloc = w_target * current_value
                    shares = (dollar_alloc / px.loc[date].replace(0.0, np.nan)).fillna(0.0)
                    allocated = True
                # Zero-weight signal: hold the existing position. A
                # fixed-shares engine has no cash leg; liquidating to zero
                # shares would permanently zero wealth (bug (a) above).

            if allocated:
                current_value = (shares * px.loc[date]).sum()
                B_d.loc[date] = (shares * px.loc[date]) / current_value if current_value > 0 else 0.0
            else:
                # Pre-allocation: no position yet; wealth stays at initial.
                B_d.loc[date] = 0.0

        # Returns and equity
        rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        eq = eq.loc[start_date:]

        X_d = X_d.loc[start_date:]
        B_d = B_d.loc[start_date:]

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        return res

    # --------------------------------------------------------
    # Unified run()
    # --------------------------------------------------------
    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


# ============================================================
# Standalone Main (Example)
# ============================================================


def main():
    print("=== Adaptive Asset Allocation (AAA) – Primer Exhibit 5 Mode ===\n")

    # Download risky universe only
    prices_risky = yf.download(DEFAULT_UNIVERSE, start="1995-01-01", auto_adjust=True)["Close"].ffill()

    # Download SPY separately for benchmarking
    spy = yf.download("SPY", start="1995-01-01", auto_adjust=True)["Close"].ffill()

    # Paper-style mode:
    aaa = AdaptiveAssetAllocation.from_registry("primer_ex5")

    res = aaa.run(prices_risky)

    daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
    equity = (1 + daily_rets).cumprod()

    benchmark = spy.reindex(equity.index).ffill()

    plot_standard_dashboard(
        equity=equity,
        benchmark=benchmark,
        port_rets=daily_rets,
        weights=res.B,
        title="Adaptive Asset Allocation – Primer Exhibit 5 (6m Mom + MinVar Top 5)",
    )

    print("\n" + "=" * 70)
    print("Performance Summary (Primer Exhibit 5 mode)")
    print("=" * 70)
    print(f"Period:          {equity.index[0].date()} → {equity.index[-1].date()}")
    print(f"Final Value:     {equity.iloc[-1]:.2f}x")
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] ** (1 / years) - 1) if years > 0 else 0
    print(f"CAGR:            {cagr:6.2%}")
    print(f"Max Drawdown:    {(equity / equity.cummax() - 1).min():6.2%}")
    print("=" * 70)


if __name__ == "__main__":
    main()
