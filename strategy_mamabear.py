#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Brian Livingston (2018), "Mama Bear Portfolio"
  - URL: https://bestfolio.app/strategies/mama-bear
  - Status: verified replication
  - What we implemented: Rank 9 ETFs by 5-month total return; hold top-3 equal; no cash filter (VGLT/SHV are the defense).
  - Our deviations: None on the rule (fully specified); stand-in chains (VONE←IWB etc.) per the card.
  - Validation: Ours 8.71%/0.6104/-24.17% (2006-07-31→2026-10-08); Sep2026 ours -2.00% vs Scoreboard -3.10%; YTD2026 ours 20.79% vs Scoreboard 19.10% — close

Created on Fri Oct  9 2026

@author: maulin

MAMA BEAR PORTFOLIO — BestFolio TAA Scoreboard September 2026 batch
---------------------------------------------------------------------
Brian Livingston (2018). Each month, rank 9 ETFs by 5-month total return,
hold the top 3 at 33.33% each. Monthly rebalance. No cash filter — the
defensive ETFs (VGLT, SHV) are the defense.

Rules (from the BestFolio strategy card, verified Oct 9 2026 — FULLY
SPECIFIED, no assumptions on the rule itself):
  Universe (9 slots): VONE (US large), VIOO (US small), VEA (developed),
    VWO (emerging), VNQ (REITs), PDBC (commodities), IAU (gold),
    VGLT (long Treasuries), SHV (T-bills).
  At each month-end, rank all 9 by 5-month total return; hold the top 3
  equal-weight (1/3 each) for the next month.

Stand-in chains (the card's own documented chain, all real ETF/MF data):
  VONE <- IWB (pre Sep 2010); VIOO <- IJR (pre Sep 2010);
  VEA <- EFA (pre Jul 2007); VWO <- EEM (pre Mar 2005);
  VNQ <- VGSIX (pre Sep 2004); PDBC <- DBC (pre Nov 2014);
  VGLT <- TLT (pre Nov 2009); SHV <- VFISX (pre Jan 2008);
  IAU from Jan 2005 (no card-listed predecessor).

CITATIONS:
  - Brian Livingston (2018): Mama Bear Portfolio (original publication;
    results after 2018 are out-of-sample for the original research).
  - BestFolio strategy card: https://bestfolio.app/strategies/mama-bear
  - Batch post: https://bestfolio.app/blog/taa-scoreboard-2026-09

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 8.71%/0.6104/-24.17% (2006-07-31→2026-10-08); Sep2026 ours -2.00% vs Scoreboard -3.10%; YTD2026 ours 20.79% vs Scoreboard 19.10% — close

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None on the rule (fully specified); stand-in chains (VONE←IWB etc.) per the card. Replication status: verified.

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
      data/bestfolio_october_replication.csv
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
    "yahoo": [
        "DBC",
        "EEM",
        "EFA",
        "IAU",
        "IJR",
        "IWB",
        "PDBC",
        "SHV",
        "TLT",
        "VEA",
        "VFISX",
        "VGLT",
        "VGSIX",
        "VIOO",
        "VNQ",
        "VONE",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MAMA BEAR MODE REGISTRY
# ============================================================
MAMABEAR_MODE_REGISTRY = {
    "mamabear_standard": {
        "label": "Mama Bear Portfolio (standard)",
        # slot -> [preferred ticker, ...fallbacks in priority order]
        "chains": {
            "VONE": ["VONE", "IWB"],
            "VIOO": ["VIOO", "IJR"],
            "VEA": ["VEA", "EFA"],
            "VWO": ["VWO", "EEM"],
            "VNQ": ["VNQ", "VGSIX"],
            "PDBC": ["PDBC", "DBC"],
            "IAU": ["IAU"],
            "VGLT": ["VGLT", "TLT"],
            "SHV": ["SHV", "VFISX"],
        },
        "top_n": 3,
        "lookback_months": 5,
        "citation": (
            "Brian Livingston (2018); top 3 of 9 by 5-month total return, equal weight; card-documented stand-in chains"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MamaBearPortfolio": ["mamabear_standard"]}


# ============================================================
# MAMA BEAR PORTFOLIO
# ============================================================
class MamaBearPortfolio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MamaBearPortfolio":
        key = mode.lower()

        if key not in MAMABEAR_MODE_REGISTRY:
            raise ValueError(f"Unknown Mama Bear registry mode: {mode}")

        cfg = MAMABEAR_MODE_REGISTRY[key].copy()

        return MamaBearPortfolio(
            chains=kwargs.pop("chains", cfg["chains"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        chains,
        top_n=3,
        lookback_months=5,
        mode="mamabear_standard",
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 2, **kwargs)

        self.chains = dict(chains)
        self.slots = list(self.chains.keys())
        self.top_n = int(top_n)
        self.lookback_months = int(lookback_months)
        self.mode = mode

        self.investable = list(self.slots)
        self._start_date = None

    # --------------------------------------------------------
    # CHAINED SLOT SERIES (card's own stand-in chain)
    # --------------------------------------------------------
    def _build_slots(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """One price series per slot: preferred ticker where available,
        else the card-documented stand-in (all real ETF/MF data)."""
        out = {}
        for slot, tickers in self.chains.items():
            s = None
            for t in tickers:
                if t in prices_daily.columns:
                    ts = prices_daily[t]
                    s = ts if s is None else s.where(s.notna(), ts)
            if s is None:
                raise ValueError(f"No data for slot {slot}: {tickers}")
            out[slot] = s
        return pd.DataFrame(out)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        slots = self._build_slots(prices_daily)
        prices_m = (
            slots[slots.notna().any(axis=1)].groupby(slots[slots.notna().any(axis=1)].index.to_period("M")).tail(1)
        )

        need = self.lookback_months + 1
        valid_dates = []
        for slot in self.slots:
            s = prices_m[slot].dropna()
            if len(s) < need:
                raise ValueError(f"{slot} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        slots = self._build_slots(prices_daily)
        prices_m = (
            slots[slots.notna().any(axis=1)].groupby(slots[slots.notna().any(axis=1)].index.to_period("M")).tail(1)
        )

        score = prices_m.pct_change(self.lookback_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        slice_w = 1.0 / self.top_n

        for date in prices_m.index:
            srow = score.loc[date].dropna()

            row = pd.Series(0.0, index=self.investable)
            if len(srow) < self.top_n:
                # Pre-start: not enough valid slots yet — equal-weight the
                # valid ones. These rows predate compute_valid_start_date
                # and are never used by run_daily_direct.
                if len(srow) == 0:
                    row[:] = 1.0 / len(self.investable)
                else:
                    row[srow.index] = 1.0 / len(srow)
            else:
                top = srow.sort_values(ascending=False).index[: self.top_n].tolist()
                for asset in top:
                    row[asset] += slice_w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Mama Bear weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        slots = self._build_slots(prices_daily)
        px = slots[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = (
            monthly_weights
            # Repo Convention A: B[t] = weights decided at close t; the
            # runner applies the single execution shift B.shift(1), so no
            # shift here (the old internal shift delayed each monthly
            # signal by a day). Fixed Oct 2026.
            .reindex(combined_index)
            .ffill()
            .reindex(px.index)
        )

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Mama Bear weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # NOTE: do not strip by all-tickers-valid here — slots are chained
        # (preferred ticker <- card stand-in), so compute_valid_start_date
        # on the chained slots determines the effective start.
        return self.run_daily_direct(S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["mamabear_standard"]:
        cfg = MAMABEAR_MODE_REGISTRY[mode]
        tickers = sorted({t for chain in cfg["chains"].values() for t in chain})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2004-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = MamaBearPortfolio.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
