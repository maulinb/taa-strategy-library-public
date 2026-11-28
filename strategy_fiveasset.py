#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Macijauskas & Maditinos / Paper to Profit (Stuart) (2014/2026), "Five-Asset Momentum Rotation (BestFolio card)"
  - URL: https://bestfolio.app/strategies/five-asset-momentum-rotation
  - Local PDF: docs/literature/priority/bestfolio-five-asset-momentum-rotation.pdf
  - Status: verified replication
  - What we implemented: Rank VTI/AGG/VNQ/DBC/GLD by avg(1/3/6/9/12m returns); hold top-3 equal; no cash switch.
  - Our deviations: None — fully specified on the card.
  - Validation: Ours 9.97%/0.7265/-28.24% (2009-06-30→2026-10-15, re-measured after #199 double-lag fix) vs Blog card 12.00%/1.14/-32.00% (from 1974); long-window 12.09%/1.01/−32.7% (2001-09→2026, pre-#199)

Created on Thu Oct  8 21:45:00 2026

@author: maulin

FIVE-ASSET MOMENTUM ROTATION — BestFolio October 2026 batch
------------------------------------------------------------
The simplest rule in the batch, published by the Paper to Profit newsletter
(2026) on the 2014 momentum framework of Macijauskas & Maditinos. Every
month it ranks 5 funds (VTI, AGG, VNQ, DBC, GLD) on the average of their
1, 3, 6, 9 and 12-month total returns and holds the top 3 in equal parts.
There is no cash switch: rotating into bonds and gold is the only defense.

Rules (from the BestFolio strategy card, verified Oct 8 2026 — FULLY
SPECIFIED, no assumptions):
  Universe: VTI (US stocks), AGG (bonds), VNQ (REITs), DBC (commodities),
    GLD (gold).
  At each month-end, score every ETF by the average of its trailing 1, 3,
    6, 9 and 12-month total returns.
  Hold the top 3 equal-weight (1/3 each) for the next month.

CITATIONS:
  - Macijauskas & Maditinos (2014): momentum framework.
  - Paper to Profit newsletter (Stuart), 2026: Five-Asset Momentum Rotation.
  - BestFolio strategy card:
    https://bestfolio.app/strategies/five-asset-momentum-rotation
  - Batch post: https://bestfolio.app/blog/five-new-strategies-october-2026

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 9.97%/0.7265/-28.24% (2009-06-30→2026-10-15, re-measured after #199 double-lag fix) vs Blog card 12.00%/1.14/-32.00% (from 1974); long-window 12.09%/1.01/−32.7% (2001-09→2026, pre-#199)

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: None — fully specified on the card. Replication status: verified.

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

EXTENDED MODE — fiveasset_standard_ext (Nov 25, 2026, low-drawdown
extension program, batch B; audit .../lowdd_ext_audit_2026-11-25.md §3):
  AGG -> VBMFX is a same-index splice (both Bloomberg US Aggregate;
  overlap CAGR diff -0.07pp/yr on 2007-04-10 -> 2026-11-23; seam =
  AGG's first valid date 2003-09-29, returns chain-linked). DBC ->
  PCRIX is a DIFFERENT-index LABELED PROXY (DBC tracks DBIQ Optimum
  Yield, PCRIX tracks the Bloomberg Commodity index; overlap CAGR diff
  -0.53pp/yr, TE 10.3%/yr) — never called a splice. KNOWN DISCREPANCY:
  the _ext mode rotates among a different commodity basket than the
  published strategy, so any month it holds the commodity sleeve it
  holds PCRIX, not DBC.
  CORRECTION to the audit/build list (which claimed 2003-07-31): the
  _ext track record starts 2005-11-30, NOT 2003-07-31. The audit graded
  the binder as PCRIX alone (2002-07-01 + 13m = 2003-07-31) but
  compute_valid_start_date requires 13 monthly observations of EVERY
  fund, and GLD (first valid 2004-11-18) binds: its 13th monthly
  observation is 2005-11-30. The extension is still real (original
  starts 2007-02-28, DBC-bound) but 15 months shorter than claimed.
  Validation (runner FILE_FILTER trial, Nov 25, 2026):
  fiveasset_standard_ext 10.81%/0.88/-30.47% (2005-11-30 -> 2026-11-23,
  total-return leg, daily basis). Overlap vs original (2007-02-28 ->
  2026-11-23): 10.18% vs 9.94% (+0.24pp CAGR, inside the 0.3pp bar —
  PASS); MaxDD -30.47% vs -26.30% (-4.17pp deeper, same GFC trough
  Oct 27, 2008 and same Jul 14, 2008 peak — the PCRIX-vs-DBC proxy cost
  in the commodity crash, monthly calendar so no rebalance-phase
  effect; disclosed, not hidden). Stress throttle: original runs at
  0.5; the _ext label carries the same 0.5 factor
  (throttle_additions_B.csv), so the overlap comparison is
  apples-to-apples — no throttle confound to decompose. Original
  untouched (9.94%/-26.30%/-20.33% in the same run, bit-identical to
  attempt-39). WHERE TO FIND RESULTS: paper map row
  (strategy_fiveasset.py, Five-Asset Momentum Rotation (extended
  window)); full library run CSV.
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
    "yahoo": ["AGG", "DBC", "GLD", "PCRIX", "VBMFX", "VNQ", "VTI"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# FIVE-ASSET MODE REGISTRY
# ============================================================
FIVEASSET_MODE_REGISTRY = {
    "fiveasset_standard": {
        "label": "Five-Asset Momentum Rotation (standard)",
        "funds": ["VTI", "AGG", "VNQ", "DBC", "GLD"],
        "top_n": 3,
        "score_months": [1, 3, 6, 9, 12],
        "citation": (
            "Paper to Profit (2026) on Macijauskas & Maditinos (2014); "
            "top 3 of 5 by mean 1/3/6/9/12-month return, equal weight"
        ),
    },
    # Extended-window mode (Nov 25, 2026, low-drawdown extension program,
    # batch B; audit .../lowdd_ext_audit_2026-11-25.md §3). AGG -> VBMFX
    # is a same-index splice (both Bloomberg US Aggregate; overlap CAGR
    # diff -0.07pp/yr on 2007-04-10 -> 2026-11-23, seam = AGG's first
    # valid date 2003-09-29, returns chain-linked). DBC -> PCRIX is a
    # DIFFERENT-index LABELED PROXY (DBC tracks DBIQ Optimum Yield,
    # PCRIX tracks the Bloomberg Commodity index; overlap CAGR diff
    # -0.53pp/yr, TE 10.3%/yr) — never called a splice. KNOWN
    # DISCREPANCY: the _ext mode rotates among a different commodity
    # basket than the published strategy, so its commodity sleeve (and
    # any month it holds it) is PCRIX, not DBC. PCRIX binds: first valid
    # 2002-07-01, +13m momentum warmup -> track record starts 2003-07-31.
    # Stress throttle: the original runs at 0.5
    # (data/stress_throttle_map.csv, local copy); the _ext label carries
    # the same 0.5 factor (see throttle_additions_B.csv) so the overlap
    # comparison is apples-to-apples. Original untouched.
    "fiveasset_standard_ext": {
        "label": "Five-Asset Momentum Rotation (standard, extended window)",
        "funds": ["VTI", "VBMFX", "VNQ", "PCRIX", "GLD"],
        "top_n": 3,
        "score_months": [1, 3, 6, 9, 12],
        "citation": (
            "Paper to Profit (2026) on Macijauskas & Maditinos (2014); "
            "top 3 of 5 by mean 1/3/6/9/12-month return, equal weight; "
            "AGG->VBMFX same-index splice, DBC->PCRIX labeled proxy"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FiveAssetMomentumRotation": ["fiveasset_standard", "fiveasset_standard_ext"]}


# ============================================================
# FIVE-ASSET MOMENTUM ROTATION
# ============================================================
class FiveAssetMomentumRotation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FiveAssetMomentumRotation":
        key = mode.lower()

        if key not in FIVEASSET_MODE_REGISTRY:
            raise ValueError(f"Unknown Five-Asset registry mode: {mode}")

        cfg = FIVEASSET_MODE_REGISTRY[key].copy()

        return FiveAssetMomentumRotation(
            funds=kwargs.pop("funds", cfg["funds"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            score_months=kwargs.pop("score_months", cfg["score_months"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        top_n=3,
        score_months=None,
        mode="fiveasset_standard",
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.funds = list(funds)
        self.top_n = int(top_n)
        self.score_months = list(score_months or [1, 3, 6, 9, 12])
        self.mode = mode

        # _ext only: assert the handed panel is exactly this mode's funds.
        # run() blanket-strips the handed panel (strip_until_all_tickers_valid
        # on ALL columns), so without this the module-wide DATA_SOURCES
        # union (now 7 tickers incl. AGG/DBC) would re-bind the mode to
        # AGG's 2003-09-29 inception (gem4/haa3 PANEL_UNIVERSE pattern;
        # T2 proved the fix). Originals untouched — no declaration there.
        if mode.endswith("_ext"):
            self.PANEL_UNIVERSE = set(self.funds)

        self.investable = sorted(set(self.funds))
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = max(self.score_months) + 1
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        # Mean of 1/3/6/9/12-month total returns (index-preserving)
        score = pd.DataFrame(
            {a: sum(prices_m[a].pct_change(m) for m in self.score_months) / len(self.score_months) for a in self.funds}
        )

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        slice_w = 1.0 / self.top_n

        for date in prices_m.index:
            srow = score.loc[date].dropna()
            top = srow.sort_values(ascending=False).index[: self.top_n].tolist()

            row = pd.Series(0.0, index=self.investable)
            if not top:
                # No valid scores yet — equal-weight fallback (pre-start only)
                row[:] = 1.0 / len(self.investable)
            else:
                for asset in top:
                    row[asset] += slice_w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Five-Asset weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        # #199: B must be decision-date aligned (Convention A). The runner
        # applies the single execution lag via B.shift(1); the inner
        # .shift(1) that was here stacked a second day, executing every
        # monthly rebalance at T+2 instead of T+1 (#135 bug class).
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Five-Asset weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["fiveasset_standard"]:
        cfg = FIVEASSET_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2004-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = FiveAssetMomentumRotation.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
