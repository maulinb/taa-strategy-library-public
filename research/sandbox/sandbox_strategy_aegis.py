#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AEGIS — stub. Not implemented.

The paper builds a 50-stock basket from the union of the S&P 500,
S&P 400, S&P 600, Nasdaq-100, and the Dow, picks each GICS sector's
return leader, and then fills the rest of the basket by minimax
absolute correlation. This repo has point-in-time membership for the
S&P 500, Nasdaq-100, Dow, and S&P 600. It does not have S&P 400
membership, and it does not have point-in-time GICS. Without sector
labels the anchor step cannot be done. An ETF version would be a
different strategy; the scan says so. This file records the rule and
refuses to run.

SOURCE:
  - Paper: Arya Chakraborty and Randhir Singh, "AEGIS: Adaptive Equity
    Generation and Immunisation System", arXiv:2604.09060 (2026).
    https://arxiv.org/abs/2604.09060 (HTML read 2026-11-08).
  - Replication status: NOT BUILT. Data gap, not a silent ETF rewrite.
  - What was implemented: nothing tradable. run() raises RuntimeError.
  - Published summary figures in the HTML (about 2006-2025): CAGR
    15.41%, annualized vol 16.44%, Sharpe 0.72. The same pages show
    a 2008 net return of -20.94% and a max drawdown of -28.00% that
    year, and a 2013 net return of +51.24%. The paper's construction
    uses current-constituent scraping plus a manual dead-stock list.
    That is not a point-in-time test. Source code is on request and
    was not used.
  - Sortino weights: long-only, fully invested, 5% name cap
    (Algorithm 3 and the allocation-engine figure, w_i <= 0.05).
    The 24% sentence is the Nasdaq-100 index's own weight cap, not
    a second AEGIS constraint. The hurdle is a fixed 4% rate.
    The file is still not built: there is no point-in-time S&P 400
    membership and no point-in-time GICS.

ALGORITHM INTUITION:
  Each year, keep the strongest stock in every sector, rank those
  leaders by momentum over volatility, lock in the top three, and
  add names that are as uncorrelated as possible with what is already
  in the basket. Once a month, reweight the 50 names to chase a
  trailing Sortino ratio with a hard cap per name.

WHEN IT WORKS:
  The paper's own table shows large up years (2013 +51% net) and a
  2008 drawdown it describes as -28% versus a much worse market.
  Those are the authors' numbers on their universe.

WHEN IT DOESN'T:
  The same table has 2022 at -5.10% net and 2008 at -20.94% net.
  Minimizing the worst pairwise correlation does not cap a market
  crash. A short Sortino window and a hand-built dead-stock list are
  overfitting risks the scan already flags. None of this was re-run
  here.

PAPER-UNIQUE ITEMS:
  - Annual basket, monthly weights.
  - Sector-leader anchors, then greedy minimax absolute correlation
    out to 50 names.
  - Sortino objective, long-only, 5% per-name cap. The 24% figure
    is the Nasdaq-100 index rule, not this strategy's cap.
  - Not built. Missing: PIT S&P 400 and point-in-time GICS.

DRAWDOWN ANATOMY:
  Not observed. The paper's 2008 row shows max DD -28.00% and net
  return -20.94%. That is the paper's figure, not ours.
  [inferred from the paper]

WHERE TO FIND RESULTS:
  - No backtest was run.
  - Spec: docs/specs/strategy_aegis.md
  - Source capture: docs/literature/chakraborty_2026_aegis/source.md

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from algo import Algo  # noqa: E402

REFUSAL = (
    "AEGIS is not implemented. A faithful run needs point-in-time membership "
    "for the S&P 500, S&P 400, S&P 600, Nasdaq-100, and the Dow, plus "
    "point-in-time GICS so each sector's return leader can be chosen. "
    "This repo has PIT files for the S&P 500, Nasdaq-100, Dow, and S&P 600, "
    "and no S&P 400 file and no point-in-time GICS. An ETF substitution would "
    "not be the paper. Published summary figures (not re-estimated here): "
    "CAGR 15.41%, vol 16.44%, Sharpe 0.72. Nothing was backtested."
)

AEGIS_MODE_REGISTRY = {
    "refused": {
        "tickers": {"benchmark": "SPY"},
        "params": {},
        "description": "Stub. Refuses to run. See REFUSAL.",
    }
}

DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


class Aegis(Algo):
    """Stub. Refuses to run."""

    SELF_LOADING = True

    def __init__(self, mode: str = "refused"):
        super().__init__()
        if mode not in AEGIS_MODE_REGISTRY:
            raise ValueError(f"Unknown aegis mode: {mode}")
        self.mode = mode
        self.params = {}
        self.tickers = dict(AEGIS_MODE_REGISTRY[mode]["tickers"])

    @staticmethod
    def from_registry(mode, **kwargs):
        """Copy the registry entry. Callers must not be able to edit the shared dict."""
        if mode not in AEGIS_MODE_REGISTRY:
            raise ValueError(f"Unknown aegis mode: {mode}")
        cfg = AEGIS_MODE_REGISTRY[mode].copy()
        cfg["params"] = dict(cfg.get("params") or {})
        cfg["tickers"] = dict(cfg["tickers"])
        for key, value in kwargs.items():
            if key in cfg["params"]:
                cfg["params"][key] = value
        obj = Aegis(mode=mode)
        # __init__ also copies, then these replace it with the same copies.
        obj.params = cfg["params"]
        obj.tickers = cfg["tickers"]
        return obj

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        if prices_daily is None:
            raise RuntimeError(REFUSAL)
        raise RuntimeError(REFUSAL)

    def run(self, *args, **kwargs):
        raise RuntimeError(REFUSAL)


def main():
    import os
    import sys

    sys.path.insert(0, os.path.dirname(__file__))
    from litscan_common import fmp_report

    print("FMP filled:", fmp_report() or "none")
    raise RuntimeError(REFUSAL)


if __name__ == "__main__":
    main()
