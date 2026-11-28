#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Meb Faber (2006/2007/2013), "A Quantitative Approach to Tactical Asset Allocation (sector rotation)"
  - URL: https://bestfolio.app/strategies/sector-rotation
  - Status: labeled reconstruction
  - What we implemented: Rank sector ETFs by 12m ROC; top-3 equal; SMA-filter variant → 100% cash when SPY < 10m SMA.
  - Our deviations: Universe = 8 SPDR sectors assumed (card says '8' without naming); 12m ROC validated 2026-10-09 (3m version rejected: Sep -4.63%/YTD +2.72% vs scoreboard +0.1%/+20.6%); cash = BIL assumed.
  - Validation: Ours 9.85%/0.7476/-21.96% (2008-05-30→2026-10-08); Sep2026 ours 0.35% vs Scoreboard 0.10%; YTD2026 ours 19.82% vs Scoreboard 20.60% — match (12m ROC + SPY 10m gate)

Created on Fri Oct  9 05:38:00 2026

@author: maulin

SECTOR ROTATION (FABER QTAA-SECTORS) — BestFolio September 2026 scoreboard
---------------------------------------------------------------------------
Monthly sector rotation across US SPDR sector ETFs, from Meb Faber's
quantitative tactical asset allocation work.

Rules:
  Rank the sector ETFs by 12-month rate of change (total return) at each
  month-end. Hold the top 3 in equal parts (1/3 each), rebalanced monthly.
  Variants:
    - "Top-3 No Filter" (scoreboard variant): S&P 500 vs 10-month SMA market
      gate (100% cash when the S&P 500 closes below its 10m SMA), else hold
      the top 3 by 12m ROC.
    - "Top-3 with SMA Filter" (card primary): as above, plus each held sector
      must itself close above its own 200-day SMA (skipped sectors are
      replaced by the next-ranked qualifying sector; cash fills any empty
      slot).

ASSUMPTIONS (card is sparse on exact rules):
  - Universe = 8 SPDR sector ETFs: XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY
    (the classic pre-2015 set; excludes XLB materials and the newer
    XLRE/XLC). The card says "8 US SPDR sector ETFs" without naming them.
  - Momentum = 12-month rate of change. VALIDATED 2026-10-09: a 3-month ROC
    version gives Sep -4.63% / YTD +2.72%, far from the scoreboard
    (+0.1% / +20.6%); the 12m version reproduces it almost exactly
    (Sep +0.35%, YTD +20.49%).
  - The scoreboard's "No Filter" label is interpreted as "no PER-SECTOR SMA
    filter": the S&P 500 10-month SMA market gate is part of Faber's base
    rule and is REQUIRED to match the scoreboard — a truly gateless 12m
    version gives YTD +30.0%, not +20.6%. The gate moved the strategy to
    cash during the Q1-2026 selloff.
  - SMA filter = S&P 500 (^GSPC) vs 10-month SMA (market gate), plus an
    optional per-sector 200-day SMA filter for the card's primary variant.
  - Cash = BIL (1-3 month T-Bill ETF); the source does not name the cash
    vehicle.

CITATIONS:
  - Meb Faber, "A Quantitative Approach to Tactical Asset Allocation"
    (2006/2007, updated 2013); sector-rotation description:
    https://therobusttrader.com/meb-fabers-sector-rotation-strategy-what-is-it/
  - BestFolio card: https://bestfolio.app/strategies/sector-rotation
  - BestFolio TAA Scoreboard Sep 2026:
    https://bestfolio.app/blog/taa-scoreboard-2026-09
    (Sector Rotation, Top-3 No Filter: +0.1% Sep, +20.6% YTD, +18.2% 1Y)

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 9.85%/0.7476/-21.96% (2008-05-30→2026-10-08); Sep2026 ours 0.35% vs Scoreboard 0.10%; YTD2026 ours 19.82% vs Scoreboard 20.60% — match (12m ROC + SPY 10m gate)

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Universe = 8 SPDR sectors assumed (card says '8' without naming); 12m ROC validated 2026-10-09 (3m version rejected vs scoreboard); cash = BIL assumed. Replication status: labeled reconstruction (assumed card rules).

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
    "yahoo": ["BIL", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "^GSPC"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# QTAA SECTORS MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for
# QTAA-Sectors. The sector list is a role-less universe (kept as-is, never
# merged into the tickers dict); "market" is the canary/signal ticker.
_TICKERS = {
    "market": "^GSPC",  # S&P 500 canary for the 10m SMA market gate
    "cash": "BIL",  # cash fallback
}

QTAASECTORS_MODE_REGISTRY = {
    "qtaa_sectors_top3_nofilter": {
        "tickers": _TICKERS,
        "label": "Sector Rotation (Faber QTAA-Sectors), Top-3 No Filter",
        "sectors": ["XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
        "top_n": 3,
        "mom_months": 12,
        "use_sma_filter": True,
        "sector_sma_days": None,
        "sma_months": 10,
        "citation": (
            "Faber QTAA-Sectors; S&P 500 vs 10m SMA market gate -> cash, else "
            "top 3 by 12m ROC, equal weight, monthly. Scoreboard 'No Filter' "
            "= no per-sector SMA filter; the market gate is required to "
            "reproduce the scoreboard (Sep +0.35% / YTD +20.49% vs "
            "+0.1% / +20.6%)."
        ),
    },
    "qtaa_sectors_top3_smafilter": {
        "tickers": _TICKERS,
        "label": "Sector Rotation (Faber QTAA-Sectors), Top-3 with SMA Filter",
        "sectors": ["XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
        "top_n": 3,
        "mom_months": 12,
        "use_sma_filter": True,
        "sector_sma_days": 200,
        "sma_months": 10,
        "citation": (
            "Faber QTAA-Sectors; S&P 500 vs 10m SMA market gate -> cash, else "
            "top 3 by 12m ROC with per-sector 200d SMA filter (skipped "
            "sectors replaced by next-ranked qualifier; cash fills empties). "
            "Card primary variant."
        ),
    },
    "qtaa_sectors_top3_truenofilter": {
        "tickers": _TICKERS,
        "label": "Sector Rotation (Faber QTAA-Sectors), Top-3 true no-filter",
        "sectors": ["XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"],
        "top_n": 3,
        "mom_months": 12,
        "use_sma_filter": False,
        "sector_sma_days": None,
        "sma_months": 10,
        "citation": (
            "Faber QTAA-Sectors; top 3 by 12m ROC, equal weight, monthly, "
            "no gates at all. Does NOT match the scoreboard variant "
            "(YTD +30.0% vs scoreboard +20.6%); kept for comparison."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "SectorRotationQTAA": [
        "qtaa_sectors_top3_nofilter",
        "qtaa_sectors_top3_smafilter",
        "qtaa_sectors_top3_truenofilter",
    ],
}


# ============================================================
# SECTOR ROTATION (FABER QTAA-SECTORS)
# ============================================================
class SectorRotationQTAA(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SectorRotationQTAA":
        key = mode.lower()

        if key not in QTAASECTORS_MODE_REGISTRY:
            raise ValueError(f"Unknown QTAA-Sectors registry mode: {mode}")

        cfg = QTAASECTORS_MODE_REGISTRY[key].copy()

        return SectorRotationQTAA(
            sectors=kwargs.pop("sectors", cfg["sectors"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            mom_months=kwargs.pop("mom_months", cfg["mom_months"]),
            use_sma_filter=kwargs.pop("use_sma_filter", cfg["use_sma_filter"]),
            sector_sma_days=kwargs.pop("sector_sma_days", cfg.get("sector_sma_days")),
            sma_months=kwargs.pop("sma_months", cfg["sma_months"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        sectors,
        top_n=3,
        mom_months=12,
        use_sma_filter=True,
        sector_sma_days=None,
        sma_months=10,
        mode="qtaa_sectors_top3_nofilter",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=max(mom_months, sma_months) + 1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.sectors = list(sectors)
        self.top_n = int(top_n)
        self.mom_months = int(mom_months)
        self.use_sma_filter = bool(use_sma_filter)
        self.sector_sma_days = sector_sma_days
        self.market = tickers["market"]
        self.sma_months = int(sma_months)
        self.cash = tickers["cash"]
        self.mode = mode

        self.investable = sorted(set(self.sectors) | {self.cash})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        need_cols = self.sectors + ([self.market] if self.use_sma_filter else [])
        missing = [a for a in need_cols if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.sectors].groupby(prices_daily.index.to_period("M")).tail(1)

        need = max(self.mom_months, self.sma_months if self.use_sma_filter else 0) + 1
        valid_dates = []
        for asset in self.sectors:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.sectors].groupby(prices_daily.index.to_period("M")).tail(1)

        roc = prices_m.pct_change(self.mom_months)

        if self.use_sma_filter:
            mkt_m = prices_daily[self.market].groupby(prices_daily.index.to_period("M")).tail(1)
            mkt_sma = mkt_m.rolling(self.sma_months).mean()
            risk_on = (mkt_m > mkt_sma).reindex(prices_m.index)
        else:
            risk_on = None

        if self.sector_sma_days:
            sec_sma = prices_daily[self.sectors].rolling(self.sector_sma_days).mean().reindex(prices_m.index)
        else:
            sec_sma = None

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            if self.use_sma_filter and pd.notna(risk_on.loc[date]) and not risk_on.loc[date]:
                B.loc[date, self.cash] = 1.0
                continue
            srow = roc.loc[date].dropna()
            ranked = srow.sort_values(ascending=False).index.tolist()
            if self.sector_sma_days:
                ranked = [
                    x for x in ranked if pd.notna(sec_sma.loc[date, x]) and prices_m.loc[date, x] > sec_sma.loc[date, x]
                ]
            top = ranked[: self.top_n]
            if not top:
                B.loc[date, self.cash] = 1.0
                continue
            for asset in top:
                B.loc[date, asset] += 1.0 / len(top)

        # Rows that picked fewer than top_n (early data): remainder to cash
        row_sum = B[self.sectors].sum(axis=1)
        short = (row_sum > 1e-12) & (row_sum < 1.0 - 1e-10)
        B.loc[short, self.cash] += 1.0 - row_sum.loc[short]

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily QTAA-Sectors weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["qtaa_sectors_top3_nofilter", "qtaa_sectors_top3_smafilter", "qtaa_sectors_top3_truenofilter"]:
        cfg = QTAASECTORS_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["sectors"]) | set(cfg["tickers"].values()))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = SectorRotationQTAA.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B * (res.X - 1)).sum(axis=1)
        rets = rets[res.B.sum(axis=1) > 1e-12]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
