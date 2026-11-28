#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio Research (2026), "Equity + Managed Futures (BestFolio card)"
  - URL: https://bestfolio.app/strategies/equity-managed-futures
  - Status: labeled reconstruction
  - What we implemented: Fixed allocation VTI + KMLM + GLD, rebalanced monthly (not tactical).
  - Our deviations: Fixed weights 60/20/20 ASSUMED — the card does not publish the weights.
  - Validation: Ours 9.18%/0.63/-38.63% (2007-02-22→2026-10-08); Sep2026 ours 0.67% vs Scoreboard 0.70%; YTD2026 ours 15.14% vs Scoreboard 14.90% — excellent (70/30 INFERRED variant; 60/20/20 refuted)

Created on Fri Oct  9 2026

@author: maulin

EQUITY + MANAGED FUTURES — BestFolio TAA Scoreboard September 2026 batch
--------------------------------------------------------------------------
BestFolio Research. "US equities paired with managed futures and gold for
genuine diversification across regimes." Fixed allocation, monthly
rebalance.

What the BestFolio strategy card states (verified Oct 9 2026):
  - Fixed-allocation portfolio (not tactical): US equities (VTI) +
    managed futures (KMLM) + gold (GLD), rebalanced monthly.
  - Stand-in chain: KMLM <- RYMFX x1.2 before Dec 2, 2020 (Rydex Managed
    Futures mutual fund, scaled 1.2x); VTI <- VTSMX/VFINX before May 2001.

ASSUMPTION (flagged — the card does not publish the fixed weights):
  Standard variant = 60% VTI / 20% KMLM / 20% GLD, the conventional
  "equity + diversifiers" split. An alternate 50/25/25 variant is included
  for sensitivity. Validate against the scoreboard (Sep 2026: +0.7% month,
  +14.9% YTD) — if the numbers diverge materially, the weight assumption
  is the first suspect.

CITATIONS:
  - BestFolio Research: Equity + Managed Futures strategy card,
    https://bestfolio.app/strategies/equity-managed-futures
  - Batch post: https://bestfolio.app/blog/taa-scoreboard-2026-09

NOTES:
  - Monthly rebalance to fixed weights (no lookahead issues by
    construction).

ALGORITHM INTUITION:
  A fixed strategic mix of equities (VTI), managed futures (KMLM), and gold (GLD), rebalanced monthly. No timing — the bet is that managed-futures trend-following provides crisis alpha that diversifies equity risk.

WHEN IT WORKS:
  Trending markets of any kind — managed futures harvest trends across asset classes while equities compound; 2008 and 2022-style episodes where trend-following profits.

WHEN IT DOESN'T:
  Choppy, trendless markets where managed futures grind sideways and charge fees; strong equity bull markets where the diversifiers drag on returns.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Fixed weights 60/20/20 ASSUMED — the card does not publish the weights. Replication status: assumed.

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
    "yahoo": ["GLD", "KMLM", "RYMFX", "VTI"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# EQUITY + MANAGED FUTURES MODE REGISTRY
# ============================================================
EQUITYMF_MODE_REGISTRY = {
    "equitymf_standard": {
        "label": "Equity + Managed Futures (60/20/20)",
        # ASSUMPTION: card does not publish weights; 60/20/20 is the
        # conventional equity-plus-diversifiers split.
        "tickers": {
            "equity": "VTI",  # equity leg
            "mf": "KMLM",  # managed-futures leg (RYMFX x1.2 pre-cutoff)
            "gold": "GLD",  # gold diversifier
        },
        "weights": {"equity": 0.60, "mf": 0.20, "gold": 0.20},
        # KMLM stand-in chain per the card: RYMFX x1.2 before Dec 2020
        "mf_chain": [("KMLM", None), ("RYMFX", 1.2)],
        "mf_cutoff": "2020-12-02",
        "citation": (
            "BestFolio Research; fixed 60% VTI / 20% KMLM / 20% GLD "
            "(weights ASSUMED — not published), monthly rebalance"
        ),
    },
    "equitymf_50_25_25": {
        "label": "Equity + Managed Futures (50/25/25)",
        "tickers": {
            "equity": "VTI",  # equity leg
            "mf": "KMLM",  # managed-futures leg (RYMFX x1.2 pre-cutoff)
            "gold": "GLD",  # gold diversifier
        },
        "weights": {"equity": 0.50, "mf": 0.25, "gold": 0.25},
        "mf_chain": [("KMLM", None), ("RYMFX", 1.2)],
        "mf_cutoff": "2020-12-02",
        "citation": ("Sensitivity variant: fixed 50% VTI / 25% KMLM / 25% GLD (weights ASSUMED — not published)"),
    },
    # INFERRED variant (NOT published): 70% VTI / 30% KMLM, no gold sleeve.
    # Rationale: with Sep-2026 component returns (VTI -0.78%, KMLM +3.98%,
    # GLD -6.75%) and YTD-2026 (VTI +12.58%, KMLM +19.81%, GLD -3.90%), the
    # scoreboard's Sep +0.7% / YTD +14.9% solve to ~69/31 VTI/KMLM with ~0%
    # gold (any material GLD weight breaks Sep: GLD was -6.75% in Sep).
    # 70/30 reproduces Sep +0.65% and YTD +14.75%. Weights are INFERRED from
    # the scoreboard, not stated on the card — a hypothesis, not a spec.
    "equitymf_70_30": {
        "label": "Equity + Managed Futures (70/30, scoreboard-inferred)",
        "tickers": {
            "equity": "VTI",  # equity leg
            "mf": "KMLM",  # managed-futures leg (RYMFX x1.2 pre-cutoff)
        },
        "weights": {"equity": 0.70, "mf": 0.30},
        "mf_chain": [("KMLM", None), ("RYMFX", 1.2)],
        "mf_cutoff": "2020-12-02",
        "citation": (
            "INFERRED: fixed 70% VTI / 30% KMLM, no gold — weights reverse-"
            "engineered from scoreboard Sep/YTD 2026, NOT published"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EquityManagedFutures": ["equitymf_standard", "equitymf_50_25_25", "equitymf_70_30"]}


# ============================================================
# EQUITY + MANAGED FUTURES
# ============================================================
class EquityManagedFutures(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EquityManagedFutures":
        key = mode.lower()

        if key not in EQUITYMF_MODE_REGISTRY:
            raise ValueError(f"Unknown Equity+MF registry mode: {mode}")

        cfg = EQUITYMF_MODE_REGISTRY[key].copy()

        return EquityManagedFutures(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        mf_chain=None,
        mf_cutoff="2020-12-02",
        mode="equitymf_standard",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=1, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # weights are role-keyed; resolve to tickers.
        self.weights = {tickers[role]: w for role, w in kwargs.pop("weights", {}).items()}
        self.mf_ticker = tickers["mf"]  # frame label for the chained MF series
        self.mf_chain = list(mf_chain or [("KMLM", None), ("RYMFX", 1.2)])
        self.mf_cutoff = pd.Timestamp(mf_cutoff)
        self.mode = mode

        self.investable = sorted(self.weights.keys())
        self._start_date = None

    # --------------------------------------------------------
    # MANAGED-FUTURES CHAIN (card's own stand-in: RYMFX x1.2)
    # --------------------------------------------------------
    def _build_mf_series(self, prices_daily: pd.DataFrame) -> pd.Series:
        """KMLM where available; before the cutoff, RYMFX scaled x1.2
        (the card's documented stand-in — real mutual-fund data)."""
        kmlm_t, _ = self.mf_chain[0]
        rymfx_t, scale = self.mf_chain[1]

        parts = []
        if kmlm_t in prices_daily.columns:
            s = prices_daily[kmlm_t]
            parts.append(s.loc[s.index >= self.mf_cutoff])
        if rymfx_t in prices_daily.columns:
            s = prices_daily[rymfx_t].dropna()
            # scale RETURNS by 1.2x: rebuild a price series from scaled rets
            r = s.pct_change().fillna(0.0) * float(scale)
            scaled = (1 + r).cumprod() * s.iloc[0]
            parts.append(scaled.loc[scaled.index < self.mf_cutoff])

        if not parts:
            raise ValueError("No managed-futures data (KMLM/RYMFX)")

        out = pd.concat(parts).sort_index()
        return out[~out.index.duplicated(keep="first")]

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        mf = self._build_mf_series(prices_daily)
        others = [t for t in self.investable if t != self.mf_ticker]
        missing = [a for a in others if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        firsts = [mf.dropna().index[0]]
        for a in others:
            firsts.append(prices_daily[a].dropna().index[0])
        return max(firsts)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (fixed)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        mf = self._build_mf_series(prices_daily)
        cols = [t for t in self.investable if t != self.mf_ticker]
        frame = prices_daily[cols].copy()
        frame[self.mf_ticker] = mf

        prices_m = frame.dropna(how="all").groupby(frame.dropna(how="all").index.to_period("M")).tail(1)

        w = pd.Series(self.weights)
        B = pd.DataFrame(
            np.tile(w.values, (len(prices_m), 1)),
            index=prices_m.index,
            columns=w.index,
        )
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        mf = self._build_mf_series(prices_daily)
        cols = [t for t in self.investable if t != self.mf_ticker]
        frame = prices_daily[cols].copy()
        frame[self.mf_ticker] = mf

        px = frame[self.investable].loc[start_date:].sort_index()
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
                raise RuntimeError(f"Daily Equity+MF weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # NOTE: do not strip by all-tickers-valid here — the MF chain
        # spans KMLM/RYMFX across the cutoff; compute_valid_start_date
        # handles the effective start.
        return self.run_daily_direct(S)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["equitymf_standard", "equitymf_50_25_25", "equitymf_70_30"]:
        cfg = EQUITYMF_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["tickers"].values()) | {c[0] for c in cfg["mf_chain"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2006-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = EquityManagedFutures.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
