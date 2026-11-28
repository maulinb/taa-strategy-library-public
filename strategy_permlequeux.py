#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Nicolas Lequeux (2026), "Permanent Portfolio (Lequeux) (BestFolio card)"
  - URL: https://bestfolio.app/strategies/permanent-portfolio-lequeux
  - Status: labeled reconstruction
  - What we implemented: 20% VT + 20% TLT + 20% GLD fixed; 40% sleeve rotates SPY/VEU/BIL on 12m rate of change (Antonacci-style).
  - Our deviations: Cash trigger assumed: sleeve → BIL when best 12m equity return fails to beat BIL's own 12m return (Antonacci convention), not a hard 0% hurdle.
  - Validation: Ours 8.58%/0.8143/-19.59% (2009-06-30→2026-10-08) vs card: 40% sleeve: Antonacci-style, winner must beat BIL 12m return

Created on Fri Oct  9 05:35:00 2026

@author: maulin

PERMANENT PORTFOLIO (LEQUEUX) — Nicolas Lequeux, via BestFolio (Sep 2026)
--------------------------------------------------------------------------
20% global equities (VT), 20% long-term Treasuries (TLT) and 20% gold (GLD)
held permanently, plus a 40% sleeve rotated monthly between US equities
(SPY), international equities (VEU) and cash (BIL) on 12-month rate of
change, in the spirit of Antonacci's Global Equity Momentum. Total equity
exposure ranges from 20% to 60%.

Sleeve rule (Antonacci-style dual momentum): at each month-end compute the
trailing 12-month total return of SPY and VEU. Hold the higher of the two
in the 40% sleeve — unless its 12-month return does not beat BIL's, in
which case the sleeve sits in BIL.

CITATIONS:
  - Nicolas Lequeux, "Permanent Portfolio (Lequeux)", via BestFolio
    (published Sep 2, 2026).
  - Gary Antonacci, "Global Equities Momentum" (2012): dual-momentum
    absolute filter (excess return vs T-bills).

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).
  - ASSUMPTION: the card does not spell out the cash trigger; the
    Antonacci convention is used — the sleeve goes to BIL when the best
    12-month equity return fails to beat BIL's own 12-month return (rather
    than a hard 0% hurdle).
  - ASSUMPTION: before 12 months of sleeve history exist, the 40% sleeve
    is parked in BIL (warmup only).
  - Real ETF data only (no synthetics): VT starts Jun 2008, so the window
    begins there.

ALGORITHM INTUITION:
  60% permanent core (20% each global equities VT, long Treasuries TLT, gold GLD) plus a 40% tactical sleeve rotating monthly among US equities (SPY), international equities (VEU), or T-bills (BIL) on 12-month momentum, Antonacci-style.

WHEN IT WORKS:
  Clear regional leadership (US vs international taking turns) — the sleeve rides the winner while the permanent core cushions.

WHEN IT DOESN'T:
  Leadership flips faster than monthly — the sleeve churns between SPY/VEU/BIL; correlated crashes where the permanent core's bonds and gold don't offset equities (2022).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Cash trigger assumed: sleeve → BIL when best 12m equity return fails to beat BIL's own 12m return (Antonacci convention), not a hard 0% hurdle. Replication status: assumed. Key parameters from source: 20%, 20%, 20%, 40%.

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "SPY", "TLT", "VEU", "VT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# PERMANENT PORTFOLIO (LEQUEUX) MODE REGISTRY
# ============================================================
PERMLEQUEUX_MODE_REGISTRY = {
    "lequeux_standard": {
        "tickers": {
            "perm_equity": "VT",
            "perm_bond": "TLT",
            "perm_gold": "GLD",
            "sleeve_cash": "BIL",
        },
        "label": "Permanent Portfolio (Lequeux)",
        "permanent": {"perm_equity": 0.20, "perm_bond": 0.20, "perm_gold": 0.20},
        "sleeve_assets": ["SPY", "VEU"],
        "sleeve_weight": 0.40,
        "lookback_months": 12,
        "citation": (
            "Nicolas Lequeux via BestFolio (Sep 2026): 60% permanent "
            "(VT/TLT/GLD) + 40% monthly rotation among SPY/VEU/BIL on "
            "12-month rate of change, Antonacci-style"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PermanentPortfolioLequeux": ["lequeux_standard"]}


# ============================================================
# PERMANENT PORTFOLIO (LEQUEUX)
# ============================================================
class PermanentPortfolioLequeux(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PermanentPortfolioLequeux":
        key = mode.lower()

        if key not in PERMLEQUEUX_MODE_REGISTRY:
            raise ValueError(f"Unknown Lequeux registry mode: {mode}")

        cfg = PERMLEQUEUX_MODE_REGISTRY[key].copy()

        return PermanentPortfolioLequeux(
            permanent=kwargs.pop("permanent", cfg["permanent"]),
            sleeve_assets=kwargs.pop("sleeve_assets", cfg["sleeve_assets"]),
            sleeve_weight=kwargs.pop("sleeve_weight", cfg["sleeve_weight"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        permanent,
        sleeve_assets,
        sleeve_weight=0.40,
        lookback_months=12,
        mode="lequeux_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.sleeve_cash = tickers["sleeve_cash"]
        # "permanent" is role -> weight; resolve roles to tickers here.
        self.permanent = {tickers[role]: w for role, w in dict(permanent).items()}
        self.sleeve_assets = list(sleeve_assets)
        self.sleeve_weight = float(sleeve_weight)
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.investable = sorted(set(self.permanent) | set(self.sleeve_assets) | {self.sleeve_cash})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        need = self.lookback_months + 1
        valid_dates = []
        for asset in self.investable:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)

        # 12-month total returns (index-preserving)
        roc12 = prices_m[self.sleeve_assets + [self.sleeve_cash]].pct_change(self.lookback_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            for asset, w in self.permanent.items():
                row[asset] = w

            srow = roc12.loc[date].dropna()
            if srow.empty or not set(self.sleeve_assets).issubset(srow.index):
                # Warmup: park the sleeve in cash (pre-start only)
                row[self.sleeve_cash] = self.sleeve_weight
            else:
                best = srow[self.sleeve_assets].sort_values(ascending=False).index[0]
                # Antonacci absolute filter: must beat cash to stay invested
                if srow[best] > srow[self.sleeve_cash]:
                    row[best] = self.sleeve_weight
                else:
                    row[self.sleeve_cash] = self.sleeve_weight

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Lequeux weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = (
            monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        )  # Convention A: B_d[t] holds decision-date weights; the runner applies the single execution lag (2026-10-15, #173)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Lequeux weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["lequeux_standard"]:
        cfg = PERMLEQUEUX_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()) | set(cfg["sleeve_assets"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2007-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = PermanentPortfolioLequeux.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
