"""
Mattei Momentum Rebalancing
===========================

SOURCE:
  - Paper: Michael D. Mattei (2018), "Enhanced Portfolio Performance Using a
    Momentum Approach to Annual Rebalancing," International Journal of
    Financial Studies, 6, 15.
  - URL: https://doi.org/10.3390/ijfs6010015
  - Status: LABELED RECONSTRUCTION (not a verified replication — we use ETF
    proxies for the paper's index definitions; the paper uses index total
    returns 1992-2016).
  - What we implemented: Annual rebalancing across 8 asset classes. At each
    year-end, rank the 8 classes by prior-calendar-year total return and
    invest equal-weight in:
      * mattei_top4: top 4 (ranks 1-4) — the original 100% Momentum
      * mattei_top6: top 6 (ranks 1-6) — the paper's diversification improvement
      * mattei_middle6: middle 6 (ranks 2-7)
      * mattei_bottom6: bottom 6 (ranks 3-8) — contrarian tilt
    Rebalance once per year at year-end; hold through the next calendar year.
  - Our deviations: Paper uses index levels (Bloomberg Barclays US Agg,
    JPMorgan Global Govt Bond, MSCI EAFE, Russell 1000 Growth/Value,
    FTSE NAREIT All REITs, Russell 2500, DJ-UBS Commodity). We map to liquid
    ETFs: AGG, BNDX (global bonds), VEA (EAFE), IWF (R1000G), IWD (R1000V),
    VNQ (REITs), IJR/IWM (small/mid), DBC (commodities). Signals use
    calendar-year total returns; execution at next trading day's open.
  - Validation: Paper Table 1 (1992-2011, no costs): 100% Momentum (top 4)
    mean ROI 9.36%, std 11.90%, Sharpe 0.06 (vs B&H 8.60%/13.38%/0.00).
    Paper Table 2: Top 6 and Middle 6 beat all approaches 1992-2011 on ending
    value with better Sharpe than 100% Momentum. Our ETF-proxy replication
    will differ in level; direction (momentum > contrarian, top6 >= top4
    risk-adjusted) is the testable claim.

ALGORITHM INTUITION:
  Annual momentum across asset classes: winners keep winning for a year.
  Instead of the classic contrarian rebalance (sell winners, buy losers), go
  WITH the winners — but hold 6 of 8 classes instead of 4 so the portfolio
  stays diversified and doesn't concentrate in a single hot sector.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: trending multi-asset regimes where leadership persists year to
    year (e.g., 1990s US equity dominance, 2000s commodity supercycle).
  - Doesn't: sharp leadership reversals at year-end boundaries (e.g.,
    2008→2009: loads up on 2008's defensive winners, misses the 2009
    rebound); whipsaw years where last year's winners become this year's
    losers. Annual frequency means up to 12 months of holding a wrong call.

PAPER-UNIQUE ITEMS:
  - The paper's contribution vs Mattei & Mattei (2016): moving from top-4 to
    top-6 selection improves ending value AND Sharpe — diversification
    without diluting the momentum premium.
  - Middle-6 (ranks 2-7) also beats top-4: excluding both extremes helps.
  - Paper explicitly models transaction costs and taxes and still finds the
    momentum approaches win — rare for an annual-rebalance paper.

DRAWDOWN ANATOMY:
  - Observed (paper window): 2008 — momentum loads 2007 winners (equities),
    then rides them down; the annual lock-in prevents mid-year exit.
  - Inferred: any year following a leadership reversal (2000→2001 tech,
    2008→2009 rebound) will show the strategy holding last year's winners
    into a drawdown. Recovery comes from the next annual rotation.
  - Lesson: annual momentum is a slow-moving truck — great on highways,
    terrible at U-turns.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv rows for mattei_top4,
    mattei_top6, mattei_middle6, mattei_bottom6.
  - Full library run: data/final_summary_report.csv (filter Mode in
    (mattei_top4, mattei_top6, mattei_middle6, mattei_bottom6)).
  - Paper Tables 1-2 for source numbers.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections above; stale docs are worse than no docs; mark "needs review" over
  wrong. If the ETF mapping changes, update SOURCE deviations and re-validate
  direction vs the paper's Tables 1-2.
"""

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "BNDX", "DBC", "IJR", "IWD", "IWF", "VEA", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Paper's 8 asset classes -> liquid ETF proxies (role -> ticker)
MATTEI_UNIVERSE = {
    "commodities": "DBC",  # DJ-UBS Commodity Index
    "usbonds": "AGG",  # Barclays US Aggregate
    "globalbonds": "BNDX",  # JPMorgan Global Govt Bond (unhedged)
    "intl_stocks": "VEA",  # MSCI EAFE
    "lc_growth": "IWF",  # Russell 1000 Growth
    "lc_value": "IWD",  # Russell 1000 Value
    "reits": "VNQ",  # FTSE NAREIT All REITs
    "sm_mid": "IJR",  # Russell 2500 -> IJR (small-cap core)
}


class MatteiMomentumAlgo(Algo):
    """Annual momentum rebalancing across 8 asset classes (Mattei 2018)."""

    def __init__(self, mode="mattei_top6"):
        self.mode = mode
        tickers = dict(MATTEI_UNIVERSE)
        tickers["cash"] = "BIL"
        super().__init__(tickers=tickers)
        self.investable = list(MATTEI_UNIVERSE.values())

    @classmethod
    def from_registry(cls, mode="mattei_top6", **kwargs):
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown Mattei mode: {mode}")
        cfg = MODE_REGISTRY[key]
        params = dict(cfg.get("params", {}))
        params.update(kwargs)
        return cls(**params)

    @staticmethod
    def _month_end_closes(px):
        # Last TRADING day of each month (AGENT_PROCEDURES 2.2), not calendar month-end.
        px = px[px.notna().any(axis=1)]
        return px.groupby(px.index.to_period("M")).tail(1)

    def _compute_monthly_weights(self, prices_daily):
        prices_m = self._month_end_closes(prices_daily[self.investable])
        # Calendar-year total returns
        rets = prices_m.pct_change()
        yearly = rets.groupby(rets.index.year).apply(lambda g: (1 + g).prod() - 1)
        # Rank each year-end; selection applies to the FOLLOWING year
        ranks = yearly.rank(axis=1, ascending=False, method="first")

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)
        col_of = {t: t for t in self.investable}

        years = sorted(yearly.index)
        for _i, yr in enumerate(years[:-1]):
            r = ranks.loc[yr]
            if self.mode == "mattei_top4":
                picks = r[r <= 4].index.tolist()
            elif self.mode == "mattei_top6":
                picks = r[r <= 6].index.tolist()
            elif self.mode == "mattei_middle6":
                picks = r[(r >= 2) & (r <= 7)].index.tolist()
            elif self.mode == "mattei_bottom6":
                picks = r[r >= 3].index.tolist()
            else:
                picks = r[r <= 6].index.tolist()
            nxt = yr + 1
            mask = prices_m.index.year == nxt
            if not mask.any():
                continue
            w = 1.0 / len(picks)
            for t in picks:
                B.loc[mask, col_of[t]] = w
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        # Fix 2026-10-15 (study AttributeError 'step'): the class only had
        # _compute_monthly_weights, so base Algo.run fell through to step().
        # Decision-date weights; the runner applies the 1-day shift (Convention A).
        monthly_weights = self._compute_monthly_weights(prices_daily).astype(float)
        first_sig = monthly_weights.index[monthly_weights.fillna(0.0).abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals -- insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = getattr(self, "mode", None)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {
    "mattei_top4": {
        "algo": MatteiMomentumAlgo,
        "params": {"mode": "mattei_top4"},
        "tickers": dict(MATTEI_UNIVERSE, cash="BIL"),
        "description": "Mattei (2018) 100% Momentum: equal-weight top 4 of 8 asset classes by prior-year return, annual rebalance.",
    },
    "mattei_top6": {
        "algo": MatteiMomentumAlgo,
        "params": {"mode": "mattei_top6"},
        "tickers": dict(MATTEI_UNIVERSE, cash="BIL"),
        "description": "Mattei (2018) Top 6: equal-weight top 6 of 8 asset classes by prior-year return, annual rebalance.",
    },
    "mattei_middle6": {
        "algo": MatteiMomentumAlgo,
        "params": {"mode": "mattei_middle6"},
        "tickers": dict(MATTEI_UNIVERSE, cash="BIL"),
        "description": "Mattei (2018) Middle 6: equal-weight ranks 2-7 of 8 asset classes by prior-year return, annual rebalance.",
    },
    "mattei_bottom6": {
        "algo": MatteiMomentumAlgo,
        "params": {"mode": "mattei_bottom6"},
        "tickers": dict(MATTEI_UNIVERSE, cash="BIL"),
        "description": "Mattei (2018) Bottom 6: equal-weight ranks 3-8 of 8 asset classes by prior-year return, annual rebalance (contrarian tilt).",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MatteiMomentumAlgo": ["mattei_top4", "mattei_top6", "mattei_middle6", "mattei_bottom6"]}
