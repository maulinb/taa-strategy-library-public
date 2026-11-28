#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Moskowitz & Grinblatt (1999), "Do Industries Explain Momentum?",
    Journal of Finance 54(4), 1249-1290.
  - URL: https://EconPapers.repec.org/RePEc:bla:jfinan:v:54:y:1999:i:4:p:1249-1290
  - Replication status: verified replication (rules re-implemented on a
    substituted universe)
  - What was implemented: rank industries on past 6-month returns; long top-3 /
    short bottom-3; 6-month holding period; overlapping monthly portfolios
    (1/6 of the book re-formed each month). Long-only top-3 variant as a
    non-paper mode.
  - Deviations: paper used 20 value-weighted 2-digit SIC industries; we use the
    French 48-industry value-weighted panel (the 20-SIC series is not publicly
    downloadable; French 48 is the closest standardized long-history
    substitute). Top-3/bottom-3 counts kept as in the paper even though the
    industry count is larger. 2 bps transaction costs applied (paper-era costs
    would have been higher).
  - Validation: Ours (1927-01->2026-08, French 48 VW): mg99_longshort 5.40% /
    0.37 / -89.82%, mean spread 0.638%/mo; on the paper's exact window
    (1963-07->1995-07): 0.691%/mo vs claimed ~0.43%/mo (same effect, stronger
    on the wider 48-industry panel). mg99_longonly (non-paper): 15.24% /
    0.73 / -81.35%.

ALGORITHM INTUITION:
  Industry returns persist: winning industries keep winning for a few months
  because slow information diffusion and correlated cash-flow news hit firms in
  the same industry together. Ranking on 6-month returns and spreading the bet
  across 6 overlapping cohorts (each held 6 months) keeps the portfolio always
  positioned on the momentum spread while damping month-to-month turnover.
  Moskowitz & Grinblatt showed much of individual-stock momentum is really
  industry momentum.

WHEN IT WORKS:
  Trending, dispersed markets where leadership rotates across industries at a
  medium horizon (e.g., 2003-2007 commodity/energy leadership, 2020-2021
  tech/durables rotation). Sector dispersion must be present — the long/short
  spread earns its premium from the gap between winners and losers.

WHEN IT DOESN'T:
  Correlated crashes where every industry falls together (2008, Mar 2020) —
  the spread compresses to a bet on relative order among losers. Momentum
  crashes (sharp reversals, e.g., 2009 rebound) hurt the short leg. Long-only
  mode inherits full market beta.

PAPER-UNIQUE ITEMS:
  - Formation: 6-month trailing cumulative return, ranked cross-sectionally.
  - Selection: top-3 long / bottom-3 short (paper, 20 industries); kept at 3/3
    on the 48-industry substitute (labeled substitution).
  - Holding: 6 months with overlapping cohorts — each month 1/6 of the book
    is re-formed; effective weight = average of the last 6 monthly cohorts.
  - No skip-month (the paper's baseline formation has no 1-month skip; the
    skip-1 variant is a robustness check, not the headline rule).
  - Data: French 48 VW monthly % returns, 1926-07 -> 2026-08
    (data/french_48_industry_vw.parquet); sentinel -99.99 treated as missing.
  - Paper headline (Jul 1963 - Jul 1995, 20 SIC industries): ~0.43%/month
    long/short spread.
  - Replication status: verified replication on substituted universe.

DRAWDOWN ANATOMY:
  (Measured on our run, French 48 VW panel, 1927-01 -> 2026-08.)
  - Episode: Jun 1932 - Mar 1939: -89.8% (peak-to-trough)
    Cause: grinding bear / momentum whipsaw during the Great Depression.
    Mechanism: industry dispersion repeatedly reversed; winners kept getting
    re-sorted by deflationary shocks, so the long leg bled while the short
    leg's laggards (e.g., distressed cyclicals) periodically rebounded on
    bear-market rallies. A 2x-gross L/S momentum book compounds these
    reversals hard.
    Recovery: multi-year; spread portfolio did not recoup until the 1940s.
    Lesson: industry momentum's premium comes with deep multi-year drawdowns
    in regime-grinding markets; size the gross exposure accordingly.
    [observed]
  - Episode: Apr 2009: -35.0% in a single month
    Cause: momentum crash (V-recovery) after the GFC.
    Mechanism: the short leg (2008's laggards, incl. financials) rebounded
    violently as markets bottomed in March 2009, while the long leg
    (defensives) lagged — the classic Daniel-Moskowitz momentum crash.
    Lesson: unwind or hedge L/S momentum into the early-recovery phase of a
    crash; the short leg's tail risk is the strategy's dominant risk.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_A.csv (our result vs the
    source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD)
  - Strategy-specific: plots/strategy_sector_mg99_<mode>.png dashboards

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and ~/workspace/sector_build/map_rows_A.csv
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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_48_industry_vw.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_PATH = os.path.join(HERE, "data", "french_48_industry_vw.parquet")

FORM_MONTHS = 6  # formation window (paper: 6 months)
HOLD_MONTHS = 6  # holding period (paper: 6 months, overlapping)
N_LONG = 3  # paper: top-3
N_SHORT = 3  # paper: bottom-3
MIN_VALID_INDUSTRIES = 12  # need at least this many ranked industries
COST_BPS = 0.0002  # 2 bps on traded value

CITATIONS = {
    "MG99": (
        "Moskowitz & Grinblatt (1999), 'Do Industries Explain Momentum?', "
        "Journal of Finance 54(4). Industry momentum L/S."
    ),
}

ASSUMPTIONS = [
    "A1: 20-SIC universe replaced by French 48 VW panel (documented in SOURCE).",
    "A2: top-3/bottom-3 counts kept as in the paper despite 48 industries.",
    "A3: 6-month holding with overlapping cohorts (1/6 re-formed each month).",
    "A4: 2 bps costs on traded value; next-month execution (no lookahead).",
    "A5: mg99_longonly is a non-paper long-only variant (top-3 only).",
]

# Per-algorithm ticker roles. The "universe" for these modes is the French 48
# industry panel (not a ticker list); roles are documented here as required.
_TICKERS = {
    "universe": "French-48 VW industry panel (data/french_48_industry_vw.parquet)",
    "cash": "none: L/S mode is dollar-neutral; long-only mode is fully invested",
}

MODE_REGISTRY = {
    "mg99_longshort": {"mode": "mg99_longshort", "tickers": dict(_TICKERS)},
    "mg99_longonly": {"mode": "mg99_longonly", "tickers": dict(_TICKERS)},
}

MODE_PARAMS = list(MODE_REGISTRY)


def load_french48_vw():
    """Monthly French 48 industry returns as decimals; -99.99 -> NaN."""
    rets_pct = pd.read_parquet(PANEL_PATH)
    rets = rets_pct.replace(-99.99, np.nan) / 100.0
    return rets.sort_index()


def monthly_stats(equity):
    """CAGR/Sharpe/MaxDD for a monthly-indexed equity curve (Sharpe sqrt(12))."""
    eq = equity.dropna()
    if len(eq) < 2:
        return {
            "Start": None,
            "End": None,
            "CAGR": np.nan,
            "Vol": np.nan,
            "Sharpe": np.nan,
            "MaxDD": np.nan,
            "equity": None,
            "final_weights": None,
        }
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    mrets = eq.pct_change().dropna()
    vol = mrets.std() * np.sqrt(12)
    sharpe = (mrets.mean() * 12 / vol) if vol > 0 else 0.0
    maxdd = (eq / eq.cummax() - 1).min()
    return {
        "Start": eq.index[0].date(),
        "End": eq.index[-1].date(),
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "MaxDD": maxdd,
        "equity": eq.copy(),
        "final_weights": None,
    }


class IndustryMomentumMG99(Algo):
    """Moskowitz & Grinblatt (1999) industry momentum on French 48 panel.

    Modes:
      - "mg99_longshort": paper rule — long top-3 / short bottom-3, 6-month
        holding, overlapping monthly cohorts.
      - "mg99_longonly": top-3 long-only variant (non-paper).
    """

    PRICE_TYPE = "absolute"

    def __init__(self, mode="mg99_longshort", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.universe_label = tickers["universe"]
        self.mode = mode
        self._panel = None

    @classmethod
    def from_registry(cls, mode="mg99_longshort", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown MG99 mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    def _panel_data(self, prices_daily=None):
        if self._panel is None:
            if prices_daily is not None:
                self._panel = prices_daily
            else:
                self._panel = load_french48_vw()
        return self._panel

    # ---- core: monthly formation weights (next-month execution) ----
    def _cohorts(self, rets):
        """Formation-month -> weight Series (paper cohorts, earns f+1..f+6)."""
        cols = list(rets.columns)
        cohorts = {}
        arr = rets.values
        n = len(rets)
        for f in range(FORM_MONTHS - 1, n):
            window = arr[f - FORM_MONTHS + 1 : f + 1, :]
            valid = ~np.isnan(window).any(axis=0)
            if valid.sum() < MIN_VALID_INDUSTRIES:
                continue
            cum6 = np.prod(1.0 + window[:, valid], axis=0) - 1.0
            order = np.argsort(-cum6)  # descending
            picks = [cols[np.flatnonzero(valid)[i]] for i in order]
            w = pd.Series(0.0, index=cols)
            for s in picks[:N_LONG]:
                w[s] = 1.0 / N_LONG
            if self.mode == "mg99_longshort":
                for s in picks[-N_SHORT:]:
                    w[s] = -1.0 / N_SHORT
            cohorts[rets.index[f]] = w
        return cohorts

    def _monthly_weights(self, rets):
        """Decision-month weights: B[m] = portfolio formed for month m+1.

        Mean of cohorts with 0 <= m-fd <= 5 (cohort formed at fd earns
        fd+1..fd+6, so at decision month-end m the live book for m+1 is
        fd in [m-5, m]). Library convention: B[t] = decision at close t;
        the runner/execution applies the t+1 lag (previously B[m] was the
        hold-during-m portfolio, which the runner's shift then held a
        month stale — fixed Oct 2026).

        Ramp-in: months with fewer than 6 available cohorts average over the
        available ones (documented; no zero-filling through the warmup).
        """
        cols = list(rets.columns)
        cohorts = self._cohorts(rets)
        idx = rets.index
        Bm = pd.DataFrame(0.0, index=idx, columns=cols)
        form_dates = list(cohorts.keys())
        form_pos = {d: i for i, d in enumerate(idx)}
        for m in range(FORM_MONTHS - 1, len(idx)):
            active = [cohorts[fd] for fd in form_dates if 0 <= (m - form_pos[fd]) <= HOLD_MONTHS - 1]
            if not active:
                continue
            Bm.iloc[m] = sum(active) / len(active)
        # No weights before the first realizable month (no zero-fill warmup).
        first = next((m for m in range(FORM_MONTHS - 1, len(idx)) if (Bm.iloc[m].abs().sum() > 1e-12)), None)
        if first is None:
            return Bm.iloc[0:0]
        return Bm.iloc[first:]

    def required_tickers(self):
        # Self-contained French-48 panel strategy: ignores the runner's
        # price frame. Return a benign ticker so the runner's non-empty
        # panel gate passes (the frame itself is unused).
        return ["SPY"]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        rets = self._panel_data(prices_daily=prices_daily)
        Bm = self._monthly_weights(rets)
        r = rets.loc[Bm.index]
        # Bm[t] = decision at close t (portfolio for t+1); earns from t+1.
        gross = (Bm.shift(1) * r.fillna(0.0)).sum(axis=1)
        traded = Bm.diff().abs().sum(axis=1).fillna(Bm.abs().sum(axis=1))
        net = gross - COST_BPS * traded
        equity = initial_wealth * (1.0 + net).cumprod()
        X = (1.0 + r).fillna(1.0)
        res = AlgoResult(X, Bm, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Own data (French panel); the passed daily price frame is not used.
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


def _market_proxy(rets):
    """French market proxy: cross-sectional mean of 48 VW industries."""
    return rets.mean(axis=1)


def main():
    from utils_plotting import plot_standard_dashboard

    print("Moskowitz & Grinblatt (1999) industry momentum — French 48 VW panel")
    rets = load_french48_vw()
    mkt = _market_proxy(rets)
    bench = (1.0 + mkt).cumprod()
    results = {}
    for mode in MODE_PARAMS:
        algo = IndustryMomentumMG99.from_registry(mode)
        res = algo.run_monthly_direct()
        equity = res._equity
        stats = monthly_stats(equity)
        mrets = res._port_net
        mean_mo = mrets.mean()
        print(
            f"{mode:16s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Sharpe={stats['Sharpe']:5.2f} "
            f"MaxDD={stats['MaxDD']:7.2%} mean/mo={mean_mo:6.3%}"
        )
        results[mode] = (equity, stats, res)
        port_rets = mrets.copy()
        weights = res.B
        out = os.path.join(HERE, "plots", f"strategy_sector_mg99_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench.loc[equity.index],
                port_rets=pd.Series(port_rets).reindex(equity.index),
                weights=weights,
                title=f"MG99 {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"  plot skipped: {e}")
    print("Paper headline (1963-1995, 20 SIC, L/S): ~0.43%/month spread.")
    sys.exit(0)


if __name__ == "__main__":
    main()
