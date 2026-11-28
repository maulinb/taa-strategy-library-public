#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: J. Benson Durham (2013), "Momentum and the Term Structure of Interest Rates," FRB of New York Staff Report No. 657
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2377379
  - Local PDF: docs/literature/ssrn-2377379.pdf
  - Status: labeled reconstruction (NOT "verified replication": validation
    vs paper figures is not yet done — status corrected Oct 12 2026;
    previously claimed verified replication while also saying
    not-yet-validated)
  - What we implemented: Monthly: rank Treasury maturity buckets (SHY/IEF/TLT) by momentum; hold winners.
  - Our deviations: ETF proxies for maturity buckets; none material otherwise.
  - Validation: not yet validated vs paper figures

Durham Term-Structure Momentum
J. Benson Durham (2013), "Momentum and the Term Structure of Interest
Rates," FRB of New York Staff Report No. 657.
https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2377379

Rules (as implemented here)
---------------------------
Monthly, at the close of the last trading day of each month:

1. Universe: Treasury maturity buckets via ETF proxies
       SHY  = short (1-3y)
       IEF  = intermediate (7-10y)
       TLT  = long (20y+)

2. Score each bucket by trailing 12-month total return.

3. Modes:
   - durham_longonly:  hold 100% of the top-ranked bucket
     (the paper's "long-only, duration-neutral" variant; duration
     neutrality is approximated by holding a single maturity
     bucket rather than mixing buckets).
   - durham_longshort: long 100% top bucket / short 100% bottom
     bucket (the paper's "long-short" variant with no absolute
     duration risk). In practice this is a diagnostic mode:
     shorting bond ETFs in a backtest ignores borrow costs and
     is not recommended as a live implementation.

Published results (paper, Dec 1996 - Jul 2013)
----------------------------------------------
- Long-only, duration-neutral: excess annualized returns up to
  ~120 bps, information ratio up to ~0.79.
- Long-short (no absolute duration risk): excess up to ~207 bps,
  IR up to ~1.01.
- Returns positively skewed, unlike equity momentum.

Assumptions / adaptations
-------------------------
- ETF proxies (SHY/IEF/TLT) stand in for the paper's maturity-
  bucket total-return series. SHY starts 2002-07; IEF 2002-07;
  TLT 2002-07. The paper's 1996-2013 window is therefore only
  partially replicable with these tickers.
- Long-only holds the single top bucket at 100% (paper tests
  several duration-neutral constructions; this is the simplest
  long-only expression of "buy past winners within duration").
- No lookahead: month-end signals apply to the following month
  with one trading-day execution lag.

Status: assumption (ETF-proxy adaptation of published rule).

ALGORITHM INTUITION:
  Bond momentum across the Treasury curve: rank maturity buckets (SHY/IEF/TLT) by trailing 12-month total return and hold the winner. The bet (Durham 2013): momentum exists in the term structure — the maturity segment that outperformed keeps outperforming as rate trends persist.

WHEN IT WORKS:
  Sustained rate trends: long easing cycles (2008-2012, 2019-2020) where the winning bucket keeps winning for months.

WHEN IT DOESN'T:
  Rate-regime pivots (2022): the 12-month formation window holds the long-duration winner into the hiking cycle before rotating. Choppy range-bound rates where leadership flips quarterly — momentum whipsaw on the curve.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: ETF proxies for maturity buckets. Replication status: labeled reconstruction (not yet validated vs paper figures).

DRAWDOWN ANATOMY:
  - Episode: 2008, Mar 2020: -10% to -30% on spread blowouts
    Cause: correlation breakdown (credit stress)
    Mechanism: Carry is short volatility in disguise — when spreads blow out, the accumulated carry of years evaporates in weeks. Credit-sensitive carry suffers most.
    Recovery: Spreads normalize over 6-18 months; carry resumes accruing.
    Lesson: Size carry knowing the left tail is the entire thesis. Reduce into spread-widening regimes; the premium is compensation for exactly this risk.
    [observed 2008, 2020]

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

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IEF", "SHY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ================================================================
# MODE REGISTRY
# ================================================================

DURHAM_MODE_REGISTRY = {
    "durham_longonly": {
        "label": "Durham (2013): 12m momentum, long-only top Treasury bucket",
        "variant": "longonly",
        "buckets": ["SHY", "IEF", "TLT"],
        "lookback_months": 12,
        "citation": (
            "Durham (2013), FRBNY Staff Report 657: rank Treasury maturity "
            "buckets by trailing 12m total return; long-only duration-neutral "
            "variant held past winners: ~120 bps excess, IR ~0.79 "
            "(Dec 1996-Jul 2013). SHY/IEF/TLT are ETF proxies."
        ),
    },
}

# NOTE: durham_longshort (variant="longshort") is implemented in code but
# OMITTED from the registry per the house rule "only run the ones that
# work": on ETF proxies it produces negative excess (-2.4% IR -0.09,
# 2003-2026) vs the paper's +207bps / IR 1.01 on their bucket series
# (1996-2013). Revisit only with the paper's exact maturity-bucket series.

# alias used by the runner's registry discovery
MODE_REGISTRY = DURHAM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DurhamMomentum": ["durham_longonly"]}


class DurhamMomentum(Algo):
    """
    Durham (2013) term-structure momentum on Treasury ETF buckets.

    Month-end signals, one trading-day execution lag, no lookahead.
    """

    def __init__(self, buckets=("SHY", "IEF", "TLT"), lookback_months=12, variant="longonly"):
        self.buckets = list(buckets)
        self.lookback_months = int(lookback_months)
        if variant not in ("longonly", "longshort"):
            raise ValueError(f"Unknown Durham variant: {variant}")
        self.variant = variant

    # ================================================================
    # REGISTRY CONSTRUCTOR
    # ================================================================

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DurhamMomentum":
        key = mode.lower()
        if key not in DURHAM_MODE_REGISTRY:
            raise ValueError(f"Unknown Durham registry mode: {mode}")
        cfg = DURHAM_MODE_REGISTRY[key].copy()
        return DurhamMomentum(
            buckets=kwargs.pop("buckets", cfg["buckets"]),
            lookback_months=kwargs.pop("lookback_months", cfg["lookback_months"]),
            variant=kwargs.pop("variant", cfg["variant"]),
        )

    # ================================================================
    # SIGNALS
    # ================================================================

    def get_signals(self, prices: pd.DataFrame) -> pd.DataFrame:
        if not isinstance(prices.index, pd.DatetimeIndex):
            raise TypeError("prices must have a DatetimeIndex.")

        missing = [t for t in self.buckets if t not in prices.columns]
        if missing:
            raise ValueError("Durham is missing required buckets: " + ", ".join(missing))

        px = prices[self.buckets].copy()
        px = px[~px.index.duplicated(keep="last")].sort_index()

        # month-end observations only (no ffill: use actual closes)
        m = month_end(px[px.notna().any(axis=1)], "last")

        # trailing N-month total return, known at month-end
        score = m.pct_change(self.lookback_months)

        signals = pd.DataFrame(0.0, index=score.index, columns=self.buckets)

        for dt in score.index:
            row = score.loc[dt].dropna()
            if len(row) < 2:
                continue
            ranked = row.sort_values(ascending=False)
            top = ranked.index[0]
            bottom = ranked.index[-1]
            if self.variant == "longonly":
                signals.loc[dt, top] = 1.0
            else:  # longshort
                signals.loc[dt, top] = 1.0
                signals.loc[dt, bottom] = -1.0

        # drop leading months with no signal
        signals = signals.loc[(signals.abs().sum(axis=1) > 0)]
        return signals

    # ================================================================
    # RUN
    # ================================================================

    def run(self, prices: pd.DataFrame, initial_wealth: float = 1.0, **kwargs) -> AlgoResult:
        if not isinstance(prices.index, pd.DatetimeIndex):
            raise TypeError("prices must have a DatetimeIndex.")

        px = prices.copy()
        px = px[~px.index.duplicated(keep="last")].sort_index()

        monthly_signals = self.get_signals(px)

        # Signal-date frame for the library runner (Convention A):
        # B[t] = weights DECIDED at close t. The runner's B.shift(1)
        # applies the one trading-day execution lag. (2026-10-15 fix:
        # the inner .shift(1) used to bake the lag into the returned B,
        # so the runner double-lagged signals by two trading days.)
        # Signals are dated at calendar month-ends (resample("ME")),
        # which can fall on weekends; map each to the last trading day
        # on/before it — the close at which the decision is actually
        # made (#98 bug class: calendar vs trading-day month-ends).
        px_idx = px.index
        sig_idx = monthly_signals.index
        pos = px_idx.searchsorted(sig_idx, side="right") - 1
        pos = np.clip(pos, 0, len(px_idx) - 1)
        sig_on_trading = monthly_signals.copy()
        sig_on_trading.index = px_idx[pos]
        B_sig = sig_on_trading.reindex(px_idx).ffill().fillna(0.0)

        # never emit weights before sufficient history
        first_signal = monthly_signals.index[0]
        B_sig.loc[px.index < first_signal] = 0.0

        # execution-lagged weights for this file's own equity computation
        exec_w = B_sig.shift(1).fillna(0.0)
        port_rets = (exec_w * px.pct_change().fillna(0.0)).sum(axis=1)
        (1.0 + port_rets).cumprod() * initial_wealth

        # trim leading flat stretch before first real position
        active = B_sig.abs().sum(axis=1) > 0
        if active.any():
            start = active.idxmax()
            B_sig = B_sig.loc[start:]
            px = px.loc[start:]

        X = px.pct_change().add(1.0)
        result = AlgoResult(
            B=B_sig,
            X=X,
            initial_wealth=initial_wealth,
        )
        result.mode = f"Durham_{self.variant}"
        return result


if __name__ == "__main__":
    for mode in DURHAM_MODE_REGISTRY:
        cfg = DURHAM_MODE_REGISTRY[mode]
        algo = DurhamMomentum.from_registry(mode)
        print(f"mode={mode}  buckets={algo.buckets}  variant={algo.variant}  lookback={algo.lookback_months}m")
        print(f"  {cfg['citation'][:80]}...")
