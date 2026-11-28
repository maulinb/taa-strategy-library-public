#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: MDPI (Journal of Risk Finance) — median duration rotation, Treasury companion paper
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: Rotate Treasury duration buckets by median-duration signal per MDPI.
  - Our deviations: none material
  - Validation: Ours 2.16%/0.44 (per Oct 10 notes) — weak

Median Duration Rotation (MDPI JRFM -- Treasury companion)
============================================================
"Duration Rotation in U.S. Treasury Fixed-Income ETFs: Evidence for a
'Median' Strategy," J. Risk Financial Manag. (MDPI).

Paper rules:
  - Each month rank Treasury ETFs (SHV/SHY/IEF/TLT/TLH...) by trailing
    return and hold the MEDIAN bucket -- not the winner. Winner-chasing
    underperforms in Treasuries (consistent with "Treasury bond momentum
    is much weaker than in high-yield").
  - Monthly rebalance.

Reported: primary result p = 0.031 -- WEAK evidence; does not survive
  Bonferroni across all tested configs (paper is honest about this).
  Execution costs 0.5-3.0 bps half-spread, "nearly inconsequential."
  Companion equity-sector paper (already in library as
  strategy_mediansector.py) found median rotation beat winner-chasing.

Our implementation:
  - Universe: SHV, SHY, IEF, TLT (4 duration buckets).
  - Rank by trailing 12m total return each month-end; hold the middle
    two (ranks 2-3 of 4) at 50/50 for the next month (no lookahead).
  - With 4 buckets there is no single median; holding ranks 2-3 is the
    labeled adaptation.

Modes:
  medianduration - median-2 of SHV/SHY/IEF/TLT by 12m return.

ASSUMPTIONS (flagged):
  - A1: 4-bucket universe (SHV/SHY/IEF/TLT); paper tests more configs.
  - A2: 12m lookback (paper's primary); median = ranks 2-3 equal-weight.
  - A3: SHV inception 2007 constrains the window start.

ALGORITHM INTUITION:
  Bets that bond returns are forecastable from carry (term/credit spreads), trend (bond momentum), or equity-gated regimes (flight-to-safety). Duration is the lever: long duration when conditions favor bonds, short when they don't.

WHEN IT WORKS:
  Clear rate regimes — falling-rate environments (2008, 2019-2020) where long duration pays massively. Equity-hedge variants capture the flight-to-safety bid during equity stress.

WHEN IT DOESN'T:
  Rising-rate shocks (2022) — the worst bond bear market in history broke most bond-timing models that assumed bonds hedge equities. Bond momentum specifically has been in drawdown since the early 2000s per Hoffstein's own caveat.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction.

DRAWDOWN ANATOMY:
  - Episode: 2022: -15% to -30% (worst bond bear market in history)
    Cause: regime change
    Mechanism: Models trained on 40 years of falling rates had no precedent for rapid hiking. Duration — normally the return engine — became the loss engine. Bond momentum's post-2000 drawdown (per Hoffstein) deepened.
    Recovery: Multi-year; dependent on rate cycle.
    Lesson: Bond-timing models carry 40 years of falling-rate bias. Stress-test against rising-rate regimes explicitly; the 2022 episode broke assumptions baked into most calibrations.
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

import pandas as pd

from algo import Algo
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SHV", "SHY", "TIP", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "MedianDuration": (
        "'Duration Rotation in U.S. Treasury Fixed-Income "
        "ETFs: Evidence for a Median Strategy,' JRFM (MDPI). "
        "p=0.031, weak evidence -- does not survive "
        "Bonferroni."
    ),
}

ASSUMPTIONS = [
    "A1: Universe SHV/SHY/IEF/TLT (4 duration buckets).",
    "A2: 12m trailing-return rank; hold ranks 2-3 (of 4) at 50/50.",
    "A3: Monthly month-end signals, applied next month (no lookahead).",
]

MEDIANDUR_MODE_REGISTRY = {
    "medianduration": {
        "label": "Median duration rotation (ranks 2-3 of SHV/SHY/IEF/TLT)",
        "tickers": {
            "short": "SHV",  # 0-1y duration bucket
            "short_mid": "SHY",  # 1-3y duration bucket
            "mid": "IEF",  # 7-10y duration bucket
            "long": "TLT",  # 20y+ duration bucket
        },
        "lookback_months": 12,
        "citation": (
            "MDPI JRFM duration rotation: hold the median Treasury bucket by trailing return, not the winner."
        ),
    },
}


class MedianDuration(Algo):
    """Median-bucket Treasury rotation (MDPI, labeled adaptation)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "medianduration", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # Duration buckets, short -> long (the median-rotation roles).
        self.buckets = [tickers["short"], tickers["short_mid"], tickers["mid"], tickers["long"]]
        # BIL/TIP are vestigial frame padding (never held); preserved so
        # the output weight frame keeps its exact columns.
        self.all_cols = self.buckets + ["BIL", "TIP"]
        self.lookback = MEDIANDUR_MODE_REGISTRY[mode].get("lookback_months", 12)

    @classmethod
    def from_registry(cls, mode: str = "medianduration", **kwargs):
        # Explicit MEDIANDUR_MODE_REGISTRY reference for runner association.
        _ = MEDIANDUR_MODE_REGISTRY
        if mode not in MEDIANDUR_MODE_REGISTRY:
            raise ValueError(f"Unknown median-duration mode: {mode}")
        cfg = MEDIANDUR_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _monthly_weights(self, px_m: pd.DataFrame) -> pd.DataFrame:
        bk = [c for c in self.buckets if c in px_m.columns]
        cols = [c for c in self.all_cols if c in px_m.columns]
        w = pd.DataFrame(0.0, index=px_m.index, columns=cols)
        if len(bk) < 4:
            return w
        ret12 = px_m[bk] / px_m[bk].shift(self.lookback) - 1.0
        for dt in px_m.index:
            s = ret12.loc[dt].dropna()
            if len(s) < 4:
                continue
            ranked = s.sort_values(ascending=False).index.tolist()
            mid2 = ranked[1:3]  # ranks 2-3 of 4: the "median"
            for t in mid2:
                if t in cols:
                    w.loc[dt, t] = 0.5
        # never emit weights before all buckets have data
        first_valid = max(px_m[c].first_valid_index() for c in bk)
        w.loc[px_m.index < first_valid] = 0.0
        return w

    def weights(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        cols = [c for c in self.all_cols if c in X.columns]
        px_m = month_end(X[cols], "last")
        w_m = self._monthly_weights(px_m)
        # Month-end signal at dt is decided at dt's close; the runner applies
        # the single execution shift B.shift(1), so no shift here (the old
        # internal shift(1) delayed each monthly signal by a day).
        # Fixed Oct 2026.
        b = w_m.reindex(X.index, method="ffill").fillna(0.0)
        return b[cols]


MODE_REGISTRY = {k: MedianDuration for k in MEDIANDUR_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MedianDuration": ["medianduration"]}


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    tickers = list(MEDIANDUR_MODE_REGISTRY["medianduration"]["tickers"].values())
    prices = load_prices_with_fallback(tickers)
    px = prices[[c for c in tickers if c in prices.columns]].dropna(how="all")
    for mode in MEDIANDUR_MODE_REGISTRY:
        algo = MedianDuration.from_registry(mode)
        res = algo.run(px)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        eq = eq.loc[first:]
        s = compute_stats(eq)
        print(
            f"{mode:16s} {first.date()} -> {eq.index[-1].date()}  "
            f"CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} "
            f"MaxDD={s['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
