#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Merrill Lynch Investment Clock (2004): 4-phase macro rotation.

The classic Investment Clock maps the business cycle onto four phases
defined by the direction of growth and inflation, each with a favored
asset class:

  Phase        Growth      Inflation    Asset
  Reflation    < trend     falling      TLT (long bonds)
  Recovery     > trend     falling      SPY (equities)
  Overheat     > trend     rising       DBC (commodities)
  Stagflation  < trend     rising       BIL (cash / T-bills)

100% in the phase asset, rebalanced monthly. Signals are computed at
each month-end from macro data available then (1-month publication lag
on the monthly series; 2-month lag on quarterly GDP, PIT-safe) and apply
to the following month — no lookahead, no zero-filled warmup.

Modes:
  investclock_monthly    growth proxy = FRED INDPRO vs its 12m moving
                         average; inflation = CPI YoY (FRED CPIAUCSL)
                         vs its 12m moving average.
  investclock_quarterly  growth = quarterly real GDP (FRED GDP) vs its
                         trailing 4-quarter average (slower but cleaner);
                         inflation signal same as monthly mode.

SOURCE:
  - Paper: Merrill Lynch, "The Investment Clock" (2004). Classic 4-phase
    macro rotation. Phase->asset mapping (reflation->bonds,
    recovery->equities, overheat->commodities, stagflation->cash) is
    from Merrill; every threshold, proxy choice, and timing convention
    below is OUR implementation, not Merrill's.
  - Replication status: labeled reconstruction — implementation is ours.
  - Data: FRED INDPRO (industrial production, monthly), FRED CPIAUCSL
    (CPI, monthly), FRED GDP (quarterly); asset prices via Yahoo
    (SPY/TLT/DBC/BIL).
  - What was implemented:
    - Monthly mode: growth rising iff INDPRO > trailing 12m MA of
      INDPRO; inflation rising iff CPI YoY > trailing 12m MA of CPI YoY.
    - Quarterly mode: growth rising iff quarterly real GDP > trailing
      4-quarter average (resampled to monthly, forward-filled); same
      inflation rule as monthly mode.
    - 1-month publication lag on INDPRO/CPI (month-M decision uses data
      through M-1); 3-month lag on GDP (FRED dates each quarter at its
      first month; the advance estimate lands ~end of the month after
      quarter-end, so shift(3) is the minimum PIT-safe lag).
    - Month-end signal at M -> 100% phase asset held through month M+1.
    - No weights before all inputs are finite (24-month warmup for the
      monthly mode: 12m for CPI YoY + 12m for its MA; quarterly mode
      additionally needs 5 quarters of GDP).
    - Weights are emitted only for months where the phase asset has
      valid prices (SPY 1993+, TLT 2002-07+, DBC 2006-02+, BIL 2007-05+;
      BIL is the binding ticker). 2 bps cost on traded value.
  - Our deviations: Merrill's original work gave no precise thresholds
    or proxy definitions in the material we could locate — the 12m-MA
    binarization, INDPRO-vs-GDP proxy choice, publication-lag handling,
    and monthly rebalance are all our construction.
  - Validation: NO canonical published backtest figures could be located
    for the Investment Clock (only the phase->asset mapping is
    documented), so there is nothing to validate against — reported
    plainly. Ours (1993-02-28->2026-10-31, 2 bps costs): monthly mode
    6.38% CAGR / 0.62 Sharpe / -31.31% MaxDD; quarterly mode 6.11% /
    0.54 / -58.00% MaxDD.
  - Revision caveat: FRED series are revised after first release; this
    implementation uses the latest-vintage series (not ALFRED
    real-time vintages), so early-period phase calls may use data that
    was revised after the fact.
  - FIX 2026-11-14 (#15, MONTHEND): monthly prices and the phase series moved from calendar
    month-ends to last trading days (`trading_calendar.month_end(..., "last")`,
    `relabel_month_end`); the `run_monthly_direct` B_out chain was rebuilt on consecutive
    trading-day labels. Runner trial, frozen Nov 10, 2026 snapshot: NO CHANGE — monthly
    8.26% / 0.57 / -44.73% and quarterly 8.40% / 0.53 / -57.94% identical before and after
    (the honest paths were already label-correct; only runner-path labels moved).

ALGORITHM INTUITION:
  The business cycle rotates through the clock: growth turns up while
  inflation is still falling (reflation: buy duration), then equities
  lead the recovery, then rising inflation into a hot economy favors
  commodities, then falling growth with rising inflation means hide in
  cash. The rule bets that being in the right asset for the phase beats
  holding any single asset through the whole cycle, and that a simple
  12m-trend binarization of growth and inflation identifies the phase
  without fitting.

WHEN IT WORKS:
  In textbook cycles where growth and inflation move on different
  schedules — e.g. the 2003-07 recovery (long equity phase) or the
  2021-22 inflation surge (commodity/cash phases). Clean, slow-moving
  macro trends let the 12m MA keep up.
WHEN IT DOESN'T:
  In whipsaw macro (e.g. 2020: growth collapsed then snapped back in
  months) the lagged 12m-MA signals arrive late and the monthly
  rotation churns. In secular disinflation with steady growth, the
  inflation signal can park the portfolio in one phase for years.
  Commodity (DBC) and long-bond (TLT) legs carry their own structural
  drags outside their phases.

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: res.B relabeled from held-during-month to decision-month so the runner's B.shift(1) applies each rotation to the correct month (previously every rotation was credited one month late). Internal _port_net/_equity unchanged.
  - Four phases from the sign of (growth - trend) x (inflation - trend),
    a 2x2 clock — not a score, not a rank.
  - Fixed phase->asset mapping: reflation->bonds, recovery->equities,
    overheat->commodities, stagflation->cash.
  - 100% concentration in the phase asset (Merrill's framing; our
    monthly rebalance cadence is our choice).
  - Two growth proxies offered: monthly INDPRO (fast) vs quarterly GDP
    (slow, cleaner) — our addition for robustness checking.

DRAWDOWN ANATOMY (all [observed], 1993-02-28->2026-10-31):
  - Monthly mode, Jun 2014 - Aug 2019: -31.3% (trough Jun 2017). Cause:
    2014-16 commodity collapse. Mechanism: the Overheat phase held 100%
    DBC through oil's crash and the grinding aftermath; the 12m-MA
    signals were too slow to exit.
  - Monthly mode, Jan 1999 - Jan 2008: -31.2% (trough Jul 2003). Cause:
    dot-com bust. Mechanism: growth stayed above its 12m trend into the
    bust, so the clock sat in Recovery->SPY through the equity drawdown.
  - Monthly mode, Dec 2008 - Apr 2011: -27.0% (trough Jun 2010). Cause:
    whipsaw around the GFC recovery. Mechanism: phase flips between
    SPY/DBC/TLT as growth and inflation signals crossed repeatedly.
  - Quarterly mode, Jun 2008 - Jan 2022: -58.0% (trough Jun 2010).
    Cause: GFC commodity crash. Mechanism: the slow GDP signal kept the
    clock in Overheat->DBC through DBC's ~-59% Jul-2008-to-Feb-2009
    collapse, flipped to Recovery->SPY in Dec 2008 (caught the equity
    tail), and reached Reflation->TLT only in Mar 2009. Lesson: the
    quarterly growth proxy is too slow for fast regime breaks — the
    "cleaner" signal is also the later one.
  - Quarterly mode, Jan 1999 - Feb 2008: -33.4% (trough Sep 2002).
    Cause: dot-com bust, same mechanism as monthly (Recovery->SPY).
  - Quarterly mode, May 2022 - Jul 2023: -17.0% (trough Sep 2022).
    Cause: 2022 bear. Mechanism: Recovery->SPY / Overheat->DBC split
    across the inflation-shock drawdown; the clock never reached
    Stagflation->cash (GDP stayed above its 4Q average).
  - Structural note: quarterly mode spends 95%+ of months in
    Recovery/Overheat (GDP > 4Q average ~always outside recessions), so
    it is effectively an SPY/DBC toggle with almost no cash/bond ballast
    — its drawdowns are equity/commodity drawdowns, undiluted.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    row records "no canonical published numbers" explicitly)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: plots/strategy_investclock_<mode>.png dashboards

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

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end, relabel_month_end

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "data"))
from data_loader import load_fred_with_fallback, load_prices_with_fallback  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "SPY", "TLT"],
    "fmp": [],
    "fred": ["CPIAUCSL", "GDP", "INDPRO"],
    "parquet": [],
    "csv": [],
}

COST_BPS = 0.0002  # 2 bps on traded value
TREND_MONTHS = 12  # 12m moving average binarization
PUB_LAG_M = 1  # publication lag, monthly macro series
PUB_LAG_Q = 3  # publication lag, quarterly GDP (advance estimate out
# ~end of the month after quarter-end; FRED dates the
# quarter at its first month, so shift(3) is the
# minimum PIT-safe lag)

# Phase -> role; roles -> tickers live in the MODE_REGISTRY.
PHASES = ("reflation", "recovery", "overheat", "stagflation")

INVESTCLOCK_MODE_REGISTRY = {
    "investclock_monthly": {
        "label": "Merrill Investment Clock — monthly (INDPRO growth proxy)",
        "growth": "indpro",
        "tickers": {
            "reflation": "TLT",  # growth < trend, inflation falling -> bonds
            "recovery": "SPY",  # growth > trend, inflation falling -> equities
            "overheat": "DBC",  # growth > trend, inflation rising -> commodities
            "stagflation": "BIL",  # growth < trend, inflation rising -> cash
        },
    },
    "investclock_quarterly": {
        "label": "Merrill Investment Clock — quarterly (GDP growth proxy)",
        "growth": "gdp",
        "tickers": {
            "reflation": "TLT",
            "recovery": "SPY",
            "overheat": "DBC",
            "stagflation": "BIL",
        },
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"InvestmentClock": ["investclock_monthly", "investclock_quarterly"]}

MODE_PARAMS = list(INVESTCLOCK_MODE_REGISTRY)


def _monthly_macro():
    """INDPRO + CPIAUCSL as month-start indexed series (PIT-safe lags applied by caller)."""
    indpro = load_fred_with_fallback("INDPRO", start_date="1919-01-01")
    cpi = load_fred_with_fallback("CPIAUCSL", start_date="1919-01-01")
    indpro = indpro.dropna().asfreq("MS")
    cpi = cpi.dropna().asfreq("MS")
    return indpro, cpi


def _quarterly_gdp_monthly():
    """Quarterly real GDP resampled to month-start (ffill), PIT-safe lag applied by caller."""
    gdp = load_fred_with_fallback("GDP", start_date="1947-01-01")
    gdp = gdp.dropna()
    gdp.index = pd.to_datetime(gdp.index)
    # quarter-start months, then forward-fill to monthly
    gdp_m = gdp.resample("MS").ffill()
    return gdp_m


def _phase_series(growth_mode):
    """Return (phase_asset_code Series indexed by decision month, phase Series).

    Signal at month-end M uses macro data through M-PUB_LAG only.
    """
    indpro, cpi = _monthly_macro()
    # inflation: CPI YoY vs its 12m MA, publication-lagged
    yoy = cpi.pct_change(12).shift(PUB_LAG_M)
    infl_rising = yoy > yoy.rolling(TREND_MONTHS).mean()

    if growth_mode == "indpro":
        g = indpro.shift(PUB_LAG_M)
        growth_rising = g > g.rolling(TREND_MONTHS).mean()
    elif growth_mode == "gdp":
        gdp_m = _quarterly_gdp_monthly().shift(PUB_LAG_Q)
        gdp_ma = gdp_m.rolling(TREND_MONTHS).mean()  # 12m avg of quarterly = 4-quarter avg
        growth_rising = gdp_m > gdp_ma
    else:
        raise ValueError(f"Unknown growth proxy: {growth_mode}")

    idx = growth_rising.index.intersection(infl_rising.index).sort_values()
    gr = growth_rising.reindex(idx)
    ir = infl_rising.reindex(idx)
    valid = gr.notna() & ir.notna()

    phase = pd.Series(pd.NA, index=idx, dtype="object")
    phase[valid & ~gr & ~ir] = "reflation"
    phase[valid & gr & ~ir] = "recovery"
    phase[valid & gr & ir] = "overheat"
    phase[valid & ~gr & ir] = "stagflation"
    # month-start (macro vintage month) -> month-end (decision month)
    phase.index = phase.index + pd.offsets.MonthEnd(0)
    return phase


def _monthly_prices(tickers, prices_daily=None):
    tickers = sorted(set(tickers))
    if prices_daily is not None:
        prices = prices_daily
    else:
        prices = load_prices_with_fallback(tickers)
    # loader merges with the full panel on download: keep only our tickers
    cols = [t for t in tickers if t in prices.columns]
    if len(cols) < len(tickers):
        raise ValueError(f"Missing price columns: {set(tickers) - set(cols)}")
    # Month-end labels are last TRADING days (§2.2; fixed 2026-11-14, #15).
    m = month_end(prices[cols], "last")
    return m


from taa_common.metrics import monthly_stats_v2 as monthly_stats


class InvestmentClock(Algo):
    """Merrill Lynch (2004) Investment Clock: 4-phase macro rotation."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="investclock_monthly", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.growth = self.config.get("growth", "indpro")
        self.tickers = dict(self.config.get("tickers", {}))
        self._phase = None  # phase Series (decision-month indexed), set on run

    @classmethod
    def from_registry(cls, mode="investclock_monthly", **kwargs):
        key = mode.lower()
        if key not in INVESTCLOCK_MODE_REGISTRY:
            raise ValueError(f"Unknown Investment Clock mode: {mode}")
        cfg = INVESTCLOCK_MODE_REGISTRY[key].copy()
        cfg.update(kwargs)
        return cls(mode=key, config=cfg, **cfg)

    def required_tickers(self):
        return sorted(set(self.tickers.values()))

    def _monthly_weights(self, prices):
        tickers = self.required_tickers()
        cols = tickers
        phase = _phase_series(self.growth)
        # Phase labels are calendar month-ends (from _phase_series); relabel
        # them to the same last-trading-day labels as prices (§2.2, #15),
        # so asset.get(m) finds the phase for every decision month. Months
        # outside the price range keep their calendar label (never looked up).
        phase = relabel_month_end(phase, prices.index)
        self._phase = phase
        # decision at month-end M -> held through month M+1
        hold_phase = phase.shift(1)
        # map phase -> ticker; drop months with no phase or no valid held price
        asset = hold_phase.map({p: self.tickers[p] for p in PHASES})
        W = pd.DataFrame(0.0, index=prices.index, columns=cols)
        valid_months = []
        prev = prices.shift(1)
        for m in prices.index:
            a = asset.get(m, np.nan)
            if pd.isna(a):
                continue  # no phase defined yet: no weights (no zero-fill)
            if not (np.isfinite(prices.loc[m, a]) and np.isfinite(prev.loc[m, a])):
                continue  # held asset has no price history yet: no weights
            W.loc[m, a] = 1.0
            valid_months.append(m)
        if not valid_months:
            return W.iloc[0:0], phase
        W = W.loc[valid_months]
        return W, phase

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        if prices_daily is None:
            prices = _monthly_prices(self.required_tickers(), None)
        else:
            prices = _monthly_prices(self.required_tickers(), prices_daily)
        W, phase = self._monthly_weights(prices)
        r = prices.pct_change(fill_method=None).reindex(W.index)
        gross = (W * r.fillna(0.0)).sum(axis=1)
        traded = W.diff().abs().sum(axis=1).fillna(W.abs().sum(axis=1))
        net = gross - COST_BPS * traded
        equity = initial_wealth * (1.0 + net.fillna(0.0)).cumprod()
        # Repo Convention A: B[t] = weights decided at t. W above is
        # "held during month m" (= decision at end of m-1); relabel each row
        # to its decision month so the runner's B.shift(1) applies it to the
        # correct month. Without this, every rotation was credited one month
        # late. The internal _port_net/_equity above are unchanged.
        # Fixed Oct 2026. Second fix: reindex W to a full consecutive
        # monthly range BEFORE relabeling — on gapped indexes (missing
        # months 1993-2005) the raw MonthEnd(1) subtraction silently
        # misaligns decision months and fabricates returns in gap months.
        # Third fix (2026-11-14, #15): the range is now the consecutive
        # last-trading-day labels from prices.index (not calendar ME), and
        # decision labels are one position back along that index. The old
        # `W_full.index - MonthEnd(1)` produced calendar month-ends, which
        # no longer exist in the (trading-day labelled) return index, so X
        # reindexed to all-NaN and the runner path went flat.
        full_idx = prices.index[(prices.index >= W.index.min()) & (prices.index <= W.index.max())]
        W_full = W.reindex(full_idx, method="ffill")
        B_out = W_full.copy()
        B_out.index = pd.DatetimeIndex([full_idx[0] - pd.offsets.MonthEnd(1)] + list(full_idx[:-1]))
        r_full = prices.pct_change(fill_method=None)
        X = (1.0 + r_full).fillna(1.0).reindex(B_out.index).fillna(1.0)
        res = AlgoResult(X, B_out, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        res._phase = phase.reindex(W.index)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        if prices_daily is None:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=None)
        else:
            return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


__all__ = ["InvestmentClock", "INVESTCLOCK_MODE_REGISTRY"]


def main():
    from utils_plotting import plot_standard_dashboard

    print("Merrill Lynch (2004) Investment Clock — 4-phase macro rotation")
    print("NOTE: no canonical published backtest figures located; phase mapping from Merrill, implementation is ours.")
    bench_m = _monthly_prices(["SPY"])["SPY"]
    bench = (1.0 + bench_m.pct_change().fillna(0.0)).cumprod()
    for mode in MODE_PARAMS:
        algo = InvestmentClock.from_registry(mode)
        try:
            res = algo.run_monthly_direct()
        except Exception as e:
            print(f"{mode:24s} FAILED: {e}")
            continue
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:24s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Vol={stats['Vol']:5.2%} "
            f"Sharpe={stats['Sharpe']:5.2f} MaxDD={stats['MaxDD']:7.2%}"
        )
        ph = res._phase.dropna()
        dist = ph.value_counts(normalize=True).reindex(PHASES).fillna(0.0)
        print(
            "  phase distribution (held months): "
            + ", ".join(f"{p}={dist[p]:.1%}" for p in PHASES)
            + f"  (n={len(ph)})"
        )
        out = os.path.join(HERE, "plots", f"strategy_investclock_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench.loc[equity.index],
                port_rets=pd.Series(res._port_net).reindex(equity.index),
                weights=res.B,
                title=f"Investment Clock {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
            print(f"  plot: {out}")
        except Exception as e:
            print(f"  plot skipped: {e}")
    print("Paper headline: none published/located — nothing to validate against.")
    sys.exit(0)


if __name__ == "__main__":
    main()
