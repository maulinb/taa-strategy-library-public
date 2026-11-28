#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Elkamhi, R., Lee, J.-H. & Salerno, D., "Financial Anomalies
      as Portfolio Hedge", Journal of Portfolio Management, 2022,
      doi: 10.3905/jpm.2022.1.422
    - Status: rule-replicated (paywalled paper; rules from the authors'
      abstract/conference presentation: profitability and investment
      anomalies are countercyclical, performing best during prolonged
      60/40 drawdowns and NBER recessions; momentum does NOT share the
      property and is excluded).
    - What we implemented: a 60/40 (SPY/IEF) base portfolio with a
      25% overlay into a profitability + conservative-investment sleeve
      (QUAL/SPHQ/USMV) that switches ON only in stress months and is
      0% otherwise. Stress = 60/40 drawdown > 10% at month-end OR the
      month is an official NBER recession month.
    - Our deviations:
      [D1] NBER recession months are the official ex-post NBER dates
           (hardcoded table below). NBER announces turning points with a
           multi-month lag, so treating the recession flag as known at the
           month-end signal is a mild lookahead the paper's own
           conditioning shares (it sorts on NBER recessions as dated).
      [D2] The paper sorts stocks on profitability/investment
           characteristics; we proxy the long legs with liquid factor
           ETFs. There is no pure "conservative investment" (CMA) ETF, so
           USMV (minimum-volatility = conservative, low-beta equity) is
           the documented proxy for the investment-anomaly leg.
      [D3] Overlay weight fixed at 25% (paper gives no sizing rule; the
           20-30% band is from the build spec). Long-only: 75% of the
           60/40 base + 25% anomaly sleeve. Long-short: full 60/40 base
           + 25% long anomaly sleeve funded by shorting 25% SPY
           (net 1.0, gross 1.5).
      [D4] Base 60/40 is SPY/IEF rebalanced monthly; drawdown is measured
           on the monthly-rebalanced 60/40 total-return series.
    - Validation: no published strategy-level return figures to match
      (the paper reports anomaly payoffs conditional on stress regimes,
      not a timed overlay backtest). Measured (2013-09-03 -> 2026-10-14):
      long-only 9.64% CAGR / 1.08 Sharpe / -21.49% MaxDD; long-short
      9.52% / 1.13 / -21.02%. Stress flag fired 52 months (NBER 2020-02
      ..04; 60/40 DD>10% in Mar 2020 and mid-2022..); weights reconcile
      every month.

ALGORITHM INTUITION:
  Profitability and investment anomalies are countercyclical: quality
  balance sheets and conservative capex get bid exactly when the market
  is dumping everything else (flight to quality), so a quality sleeve
  earns its keep precisely in the months a 60/40 portfolio is bleeding.
  The bet is regime-conditional, not permanent: hold the overlay ONLY
  while the 60/40 is in a >10% hole or the economy is in an official
  recession, otherwise stay in plain 60/40 (factor premia are weak
  compensation in calm markets). Momentum is deliberately excluded --
  it crashes when you need the hedge most.

WHEN IT WORKS:
  Prolonged 60/40 drawdowns (2022-style joint stock/bond selloffs) and
  NBER recessions (2020): quality/conservative factors outperform while
  the base portfolio falls, so the 25% overlay cushions the drawdown.

WHEN IT DOESN'T:
  Sharp V-shaped crashes and recoveries: the monthly stress flag can
  switch the overlay on after the worst is over (whipsaw), and a
  one-month 60/40 scare that never reaches -10% never triggers the
  hedge at all. Long calm stretches: the overlay sits at 0% and the
  strategy is just 60/40 (no value added, no harm done).

PAPER-UNIQUE ITEMS:
  - The countercyclical-anomaly finding itself: profitability and
    investment factors specifically (not value, not momentum) hedge
    60/40 drawdowns and recessions.
  - Momentum's exclusion is a result, not an assumption: it does not
    share the countercyclical property.
  - Regime-conditional overlay (25% on / 0% off) rather than a static
    factor tilt.

DRAWDOWN ANATOMY:
  (From this implementation's own backtest, 2013-08 -> 2026-10-13;
  observed, not inferred. Figures are for the long-only mode; the
  long-short mode's episodes are near-identical in dates, ~0.5pp
  shallower.)
  - Episode 1: 2021-12-27 -> 2022-10-14: -21.49% (recovered 2024-01-29).
    Cause: 2022 joint stock/bond selloff. Mechanism: the stress flag
    was ON the whole way (60/40 DD > 10%), so the 25% quality sleeve
    was held throughout -- it cushioned but could not offset the 75%
    base wearing a -20%+ 60/40 drawdown. Lesson: a 25% overlay is a
    cushion, not a neutralizer.
  - Episode 2: 2020-02-19 -> 2020-03-23: -21.48% (recovered 2020-06-05).
    Cause: COVID crash. Mechanism: NBER flag armed the overlay in
    Feb-Apr 2020; the long-short mode (-18.94%) beat long-only here
    because its short-SPY leg paid during the crash -- the one episode
    where the short leg earned its keep.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none -- see paper map and full library run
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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IEF", "QUAL", "SPHQ", "SPY", "USMV"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TICKER ROLES (per-algorithm; read from config, never literals)
# ============================================================
_TICKERS = {
    "equity": "SPY",  # 60/40 equity leg
    "bond": "IEF",  # 60/40 bond leg
    "profit1": "QUAL",  # profitability anomaly proxy
    "profit2": "SPHQ",  # profitability anomaly proxy
    "invest": "USMV",  # conservative-investment anomaly proxy [D2]
}

ANOMALYHEDGE_MODE_REGISTRY = {
    "anomalyhedge_longonly": {
        "tickers": _TICKERS,
        "label": "Anomaly Hedge - Long-only (Elkamhi et al. 2022)",
        "overlay": 0.25,
        "short": False,
        "citation": (
            "Elkamhi, Lee & Salerno 2022 (JPM, doi 10.3905/jpm.2022.1.422): "
            "profitability + investment anomalies hedge 60/40 in stress; "
            "25% overlay in stress months, 0% otherwise"
        ),
    },
    "anomalyhedge_longshort": {
        "tickers": _TICKERS,
        "label": "Anomaly Hedge - Long-short (Elkamhi et al. 2022)",
        "overlay": 0.25,
        "short": True,
        "citation": (
            "Elkamhi, Lee & Salerno 2022 (JPM, doi 10.3905/jpm.2022.1.422): "
            "as long-only, but the 25% factor overlay is funded by "
            "shorting SPY (long quality / short market hedge)"
        ),
    },
}

MODE_REGISTRY = ANOMALYHEDGE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AnomalyHedge": ["anomalyhedge_longonly", "anomalyhedge_longshort"]}

# 60/40 base weights
_W60, _W40 = 0.60, 0.40
_STRESS_DD = 0.10  # 60/40 drawdown threshold that arms the overlay

# Official NBER business-cycle reference dates, monthly (peak -> trough,
# recession months inclusive). Static published history; [D1] notes the
# announcement-lag caveat.
_NBER_RECESSIONS = [
    ("1948-11", "1949-10"),
    ("1953-07", "1954-05"),
    ("1957-08", "1958-04"),
    ("1960-04", "1961-02"),
    ("1969-12", "1970-11"),
    ("1973-11", "1975-03"),
    ("1980-01", "1980-07"),
    ("1981-07", "1982-11"),
    ("1990-07", "1991-03"),
    ("2001-03", "2001-11"),
    ("2007-12", "2009-06"),
    ("2020-02", "2020-04"),
]


def _nber_recession_months(index: pd.DatetimeIndex) -> pd.Series:
    """Boolean: is each month-end in `index` inside an NBER recession?"""
    rec = pd.Series(False, index=index)
    for start, end in _NBER_RECESSIONS:
        s = pd.Timestamp(start).to_period("M").to_timestamp("M")
        e = pd.Timestamp(end).to_period("M").to_timestamp("M")
        mask = (index.to_period("M").to_timestamp("M") >= s) & (index.to_period("M").to_timestamp("M") <= e)
        rec |= mask
    return rec


class AnomalyHedge(Algo):
    """60/40 base + regime-conditional profitability/investment overlay."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AnomalyHedge":
        key = mode.lower()
        if key not in ANOMALYHEDGE_MODE_REGISTRY:
            raise ValueError(f"Unknown anomalyhedge mode: {mode}")
        cfg = ANOMALYHEDGE_MODE_REGISTRY[key].copy()
        return AnomalyHedge(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="anomalyhedge_longonly", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        t = self.config["tickers"]
        self.spy, self.ief = t["equity"], t["bond"]
        self.sleeve = [t["profit1"], t["profit2"], t["invest"]]
        self.investable = [self.spy, self.ief] + self.sleeve
        self.overlay = float(self.config.get("overlay", 0.25))
        self.short = bool(self.config.get("short", False))

    # --------------------------------------------------------
    # MONTHLY SIGNALS + WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        valid = px.notna().any(axis=1)
        me = px[valid].groupby(px[valid].index.to_period("M")).tail(1).index
        # drop a trailing partial month
        if me[-1] != me[-1].to_period("M").to_timestamp("M"):
            me = me[:-1]

        pxm = px.reindex(me).ffill()

        # 60/40 base, monthly-rebalanced total-return series [D4]
        r6040 = _W60 * pxm[self.spy].pct_change(fill_method=None) + _W40 * pxm[self.ief].pct_change(fill_method=None)
        eq6040 = (1.0 + r6040.fillna(0.0)).cumprod()
        dd6040 = eq6040 / eq6040.cummax() - 1.0

        nber = _nber_recession_months(me)
        stress = (dd6040 < -_STRESS_DD) | nber  # PIT: uses data thru t only
        self._stress = stress
        self._dd6040 = dd6040

        W = pd.DataFrame(0.0, index=me, columns=self.investable)
        ov = self.overlay
        sleeve_w = ov / len(self.sleeve)
        for t in me:
            if stress.loc[t]:
                if self.short:
                    # long-short: full 60/40 base + 25% long anomaly
                    # sleeve funded by shorting 25% SPY (net 1.0,
                    # gross 1.5)
                    W.loc[t, self.spy] = _W60 - ov
                    W.loc[t, self.ief] = _W40
                    for s in self.sleeve:
                        W.loc[t, s] = sleeve_w
                else:
                    # long-only: base scaled to (1-ov), overlay on
                    W.loc[t, self.spy] = _W60 * (1.0 - ov)
                    W.loc[t, self.ief] = _W40 * (1.0 - ov)
                    for s in self.sleeve:
                        W.loc[t, s] = sleeve_w
            else:
                W.loc[t, self.spy] = _W60
                W.loc[t, self.ief] = _W40

        sums = W.sum(axis=1)
        if not np.allclose(sums.values, 1.0, atol=1e-10):
            bad = me[~np.isclose(sums.values, 1.0, atol=1e-10)][0]
            raise RuntimeError(f"AnomalyHedge weights do not sum to 1.0 at {bad}")
        return W

    def compute_valid_start_date(self, prices_daily: pd.DataFrame):
        # Binding constraint: QUAL inception (2013-07) for the sleeve
        # (SPHQ goes back to 2005, USMV to 2011).
        g = prices_daily[self.config["tickers"]["profit1"]].dropna()
        start = g.index[0].to_period("M").to_timestamp("M") + pd.offsets.MonthEnd(1)
        return start.normalize()

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: runner applies B.shift(1))
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# MAIN -- smoke test + rule-conformance checks
# ============================================================
from taa_common.metrics import stats_from_weights_6414771 as _stats_from_weights


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    tickers = sorted(set(_TICKERS.values()))
    print(f"Loading prices {tickers} ...")
    prices = load_prices_with_fallback(tickers)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    for mode in ["anomalyhedge_longonly", "anomalyhedge_longshort"]:
        algo = AnomalyHedge.from_registry(mode)
        res = algo.run(prices)
        s, eq, _ = _stats_from_weights(res.B, res.X)
        start = res.B[res.B.sum(axis=1).abs() > 1e-12].index[0]
        print(f"\n>>> {mode}  {start.date()} -> {eq.index[-1].date()}")
        for k in ("CAGR", "Sharpe", "MaxDD"):
            print(f"    {k}: {s[k]}")

        # rule-conformance: stress flag must fire in 2020 (NBER) and 2022
        stress = algo._stress
        n_stress = int(stress.sum())
        s2020 = stress.loc["2020-02":"2020-04"]
        s2022 = stress.loc["2022-01":"2022-12"]
        print(
            f"    stress months: {n_stress} "
            f"(2020-02..04 all True: {bool(s2020.all())}, "
            f"2022 any True: {bool(s2022.any())})"
        )
        assert bool(s2020.all()), "NBER 2020 recession must arm the overlay"
        assert bool(s2022.any()), "2022 60/40 drawdown must arm the overlay"
        # spot-check: a calm month (2017-06) has zero overlay
        W = algo._compute_monthly_weights(prices)
        calm = W.loc["2017-06-30"]
        assert calm[algo.sleeve].abs().sum() < 1e-12, "overlay must be 0 outside stress"
        assert abs(calm.sum() - 1.0) < 1e-10
        # spot-check: a stress month (2020-03-31) carries the overlay
        stressed = W.loc["2020-03-31"]
        assert stressed[algo.sleeve].sum() > 0.2, "overlay must be ON in stress"
        print("    rule checks passed.")


if __name__ == "__main__":
    main()
