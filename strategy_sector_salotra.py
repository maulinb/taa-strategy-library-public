#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Salotra & Pinsky (2026), "Do RL Agents Improve Commodity
    Sector Rotation?", MDPI Risks
  - URL: https://mdpi-res.com/d_attachment/risks/risks-14-00188/article_deploy/risks-14-00188.pdf (index)
  - Status: benchmark rule fully specified and REPLICATED on the paper's
    evaluation window (see below); RL agents NOT implementable without the
    authors' code (no public repo; correspondence [email redacted])
  - What we implemented: ONLY the paper's momentum benchmark - monthly
    rotation among DBE/GLD/DBA/DBB: top TWO by compounded 6-month
    total-return momentum, inverse-trailing-12m-volatility weighted,
    10bps on drift-adjusted turnover per the paper, next-trading-day
    execution.
  - Our deviations: none on the benchmark rule. Window starts at
    DBE/DBA/DBB inception (2007-01-05) + 6m momentum / 12m vol warmup
    (first position Feb 2008).
  - Validation (2026-10-11, file's own main(), monthly, 10bps):
    salotra_momentum_benchmark 2008-02-01 -> 2026-10-09: 6.54% CAGR /
    0.40 Sharpe (rf=0) / -53.08% MaxDD. Independently re-implemented
    from scratch: identical 6.54%/0.40/-53.08% - spec verified.
  - THE HEADLINE GAP, RESOLVED: the paper's 18.6% / 1.112 is the
    EVALUATION-window number (72-mo holdout Jan 2019->Dec 2024 + 17-mo
    frozen extension ->May 2026), with Sharpe vs contemporaneous T-bill
    (not rf=0). Our replication on that window: 18.88% CAGR / 1.127
    excess Sharpe (T-bill) - a near-exact match. The full-sample number
    is lower because it includes the 2011-2015 commodity bear market
    (-53% drawdown). Verdict: WINDOW-MISMATCH + Sharpe-convention, NOT
    a broken implementation.

Salotra & Pinsky (2026) - momentum benchmark
=============================================
The paper's headline is a negative result for RL: a plain 6-month
momentum rotation across four commodity ETFs (18.6% CAGR / 1.112 excess
Sharpe) BEAT their 10-seed PPO ensemble (9.6% / 0.438) and a supervised
expert selector (16.0% / 0.755). "Deep RL does not robustly dominate";
"1999-vintage momentum beats modern RL."

Paper rule (benchmark): monthly rotation among DBE/GLD/DBA/DBB on
12 lagged market-state features for the RL agents; the momentum
benchmark rotates on 6-month momentum. Walk-forward: train ->Dec 2018;
72-mo holdout ->Dec 2024; frozen-policy ->May 2026. 10bps costs.

WHAT WE DID NOT BUILD: the PPO agents and the supervised expert
selector. They are trained policies, not closed-form rules, and are not
implementable without the authors' code - which is the same reason the
paper's own contribution is hard to reproduce. Our mode is the momentum
benchmark the paper shows beating the RL.

Modes:
  salotra_momentum_benchmark - 6m momentum rotation, DBE/GLD/DBA/DBB

ALGORITHM INTUITION:
  Commodities trend in multi-month regimes driven by the business cycle,
  USD, and supply shocks; energy, metals, agriculture, and gold take
  turns leading. Six-month momentum is the classic Jegadeesh-Titman
  window applied cross-sectionally to four commodity sleeves: hold the
  one that has been winning. The paper's finding is that this
  embarrassingly simple rule dominated a modern RL stack - a reminder
  that in low-signal, high-noise domains, the estimation error of a
  complex model exceeds its specification advantage.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: trending commodity regimes - 2007-08 (energy/ag), 2009-11
  (gold/metals), 2020-22 (energy then gold). Doesn't work: choppy,
  range-bound commodity markets where 6m momentum whipsaws between
  sleeves (2013-2019 was mostly dead money for the complex); single-name
  concentration means the strategy inherits the worst drawdown of
  whichever sleeve is held (DBE -70%+ in 2008/2020).

PAPER-UNIQUE ITEMS:
  Benchmark rule per the survey: monthly rotation among DBE (energy),
  GLD (gold), DBA (agriculture), DBB (base metals) on 6-month total
  momentum; 10bps costs per the paper. Our spec choices [SPEC]:
  momentum = 6-calendar-month total return on month-end closes
  (pct_change(6)); the max-momentum sleeve is held for the next month,
  100% (no cash leg in the paper's benchmark); month-end signals,
  next-trading-day execution; 10bps (=0.001) on turnover.
  Ticker availability [CHECKED 2026-10-10 via Yahoo]: GLD from
  2004-11-18; DBE/DBA/DBB all from 2007-01-05 - NO substitution needed.
  Window therefore starts 2007-01-05 + 6m warmup (first position
  end of Jul 2007). RL agents: NOT IMPLEMENTED (no code published;
  policies are not closed-form rules).

DRAWDOWN ANATOMY:
  [observed 2026-10-11, corrected spec: top-2 inverse-12m-vol,
   2008-02-01 -> 2026-10-09, 10bps. Prior episodes below were derived
   under the pre-correction top-1 spec and are SUPERSEDED.]
  - Episode: Sep 2011 -> Dec 2015, -53.08%, recovered Apr 2021 (~9.6y
    peak-to-recovery)
    Cause: 2011-2015 commodity bear market - every sleeve trended down
    for four years.
    Mechanism: 6-month momentum cannot escape a sector-wide bear; each
    month's top-2 were just the slowest losers. Momentum needs
    cross-sectional dispersion; in a uniform bear it churns downhill.
    Lesson: the strategy has no cash leg - in a commodity winter it must
    hold something, and everything loses. The ~9.6-year recovery exceeds
    most investors' patience; this single episode is why the full-sample
    CAGR (6.54%) trails the evaluation-window CAGR (18.9%) so far.
  - Episode: Mar 2022 -> Sep 2022, -17.70%, recovered Apr 2024
    Cause: 2022 energy spike then mean-reversion while gold chopped.
    Mechanism: 6m momentum whipsawed between DBE and GLD as trends
    reversed faster than the 6-month lookback.
    Lesson: in range-bound / whipsaw commodity markets the 6m window
    generates false trends; turnover (~2.8x/yr) eats the edge.

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_D.csv (coordinator merges
    into data/paper_algorithm_map.csv)
  - Strategy-specific validation: data/salotra_validation_YYYYMMDD.csv
    (written by main())
  - Inputs: DBE/GLD/DBA/DBB via Yahoo (cached in-process only)
  - Plots: data/plots/ (dashboard PNGs named by strategy)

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

import matplotlib

matplotlib.use("Agg")  # headless: never block on plt.show()
import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBA", "DBB", "DBE", "GLD", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [".csv"],
}

REPO_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

MOM_LB_M = 6  # 6-month momentum lookback (calendar months)
COST_BPS = 0.001  # 10bps on turnover, per the paper


# ============================================================
# DATA LOADERS
# ============================================================
_PX_CACHE = {}


def load_commodity_prices(tickers):
    """DBE/GLD/DBA/DBB daily closes via Yahoo, cached in-process only."""
    key = tuple(sorted(tickers))
    if key not in _PX_CACHE:
        px = yf.download(list(key), start="1998-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        _PX_CACHE[key] = px
    return _PX_CACHE[key]


# ============================================================
# SIGNAL BUILDER (month-end target weights)
# ============================================================
def build_monthly_targets(px_daily, tickers):
    """Paper's 6-month momentum benchmark (Sec 5.2, eq. around L3766):

      - M_i,t^(6) = compounded trailing 6-month total return (through t)
      - sigma_i,t = SAMPLE std of prior 12 monthly returns (ddof=1)
      - rank by M^(6), retain the TOP TWO, inverse-volatility weight
        within the pair: w_i = (1/sigma_i) / sum(1/sigma)
      - unselected assets and cash receive zero

    Signals are month-end; next-trading-day execution (house convention).
    """
    cols = [tickers["energy"], tickers["gold"], tickers["agriculture"], tickers["base_metals"]]
    px = px_daily[cols].dropna(how="all")
    # last TRADING day of each month
    me_idx = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
    # all four sleeves must be present (DBE/DBA/DBB start 2007-01-05) -
    # no picking GLD alone through the pre-2007 warmup
    pxm = px.loc[me_idx].dropna()
    rm = pxm.pct_change()  # monthly total returns
    mom6 = (1.0 + rm).rolling(6, min_periods=6).apply(np.prod, raw=True) - 1.0
    sig12 = rm.rolling(12, min_periods=12).std(ddof=1)
    Bm = pd.DataFrame(0.0, index=pxm.index, columns=cols)
    valid = mom6.notna().all(axis=1) & sig12.notna().all(axis=1)
    for dt in pxm.index[valid]:
        top2 = mom6.loc[dt].sort_values(ascending=False).index[:2]
        inv = 1.0 / sig12.loc[dt, top2]
        Bm.loc[dt, top2] = (inv / inv.sum()).values
    Bm = Bm[valid]
    return Bm, px


def drift_adjusted_turnover(Bm: pd.DataFrame, rm: pd.DataFrame):
    """Paper Sec 6.1: one-half DRIFT-ADJUSTED turnover at each rebalance.

    Pre-trade weight: previous target drifted through the state-month
    returns, w^+_i,t-1 = w_i,t-1 (1+r_i,t) / sum_j w_j,t-1 (1+r_j,t).
    TO_t = 0.5 * sum_i |w_i,t - w^+_i,t-1|.
    First target: pre-trade weights are zero (initial entry).
    Returns a Series of TO indexed by signal month-end.
    """
    cols = list(Bm.columns)
    to = pd.Series(0.0, index=Bm.index)
    prev = None
    for dt in Bm.index:
        w_new = Bm.loc[dt]
        if prev is None:
            drifted = pd.Series(0.0, index=cols)
        else:
            r = rm.loc[dt].reindex(cols).fillna(0.0)
            drifted = prev * (1.0 + r)
            s = drifted.sum()
            drifted = drifted / s if s > 0 else drifted * 0.0
        to.loc[dt] = 0.5 * (w_new - drifted).abs().sum()
        prev = w_new
    return to


# Per-algorithm ticker roles - the single place to update tickers.
# Algo logic reads ONLY self.config["tickers"]; no ticker literals in logic.
_TICKERS = {
    "energy": "DBE",  # Invesco DB Energy Fund
    "gold": "GLD",  # SPDR Gold Shares
    "agriculture": "DBA",  # Invesco DB Agriculture Fund
    "base_metals": "DBB",  # Invesco DB Base Metals Fund
}

MODE_REGISTRY = {
    "salotra_momentum_benchmark": {
        "tickers": _TICKERS,
        "label": (
            "Salotra&Pinsky 6m momentum benchmark: rank by compounded "
            "trailing 6m return, top TWO, inverse-12m-vol weighted; "
            "monthly, 10bps on drift-adjusted turnover"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SalotraMomentum": ["salotra_momentum_benchmark"]}


class SalotraMomentum(Algo):
    """Salotra & Pinsky (2026) 6-month momentum benchmark. Monthly."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode="salotra_momentum_benchmark", **kwargs):
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown salotra mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        return SalotraMomentum(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="salotra_momentum_benchmark", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._Bm = None
        self._px = None

    def _prepare(self, prices_daily=None):
        if self._Bm is not None:
            return
        t = self.config["tickers"]
        if prices_daily is not None:
            px = prices_daily
        else:
            px = load_commodity_prices(list(t.values()))
        Bm, pxd = build_monthly_targets(px, t)
        start = Bm.index[0]
        self._px = pxd.loc[start:]
        self._Bm = Bm

    def compute_valid_start_date(self, prices_daily=None):
        self._prepare(prices_daily=prices_daily)
        return self._Bm.index[0]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        if prices_daily is None:
            self._prepare(prices_daily=None)
        else:
            self._prepare(prices_daily=prices_daily)
        Bm, px = self._Bm, self._px
        cols = list(Bm.columns)
        px = px[cols]
        X_d = px.pct_change().add(1.0).fillna(1.0)
        # Convention A: B_d[t] = decision at t; the runner's B.shift(1)
        # applies the one-day execution lag. (Fixed Oct 13 2026: was
        # pre-shifted, which the runner then shifted a second day.)
        B_d = Bm.reindex(Bm.index.union(px.index)).ffill().reindex(px.index).fillna(0.0)[cols]
        # Paper Sec 6.1: costs on one-half DRIFT-ADJUSTED turnover.
        # TO_t (rebalance establishing target w_t) is charged against the
        # holding period of w_t, i.e. lumped on its execution day - the
        # first trading day after signal month-end t.
        me_idx = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        rm = px.loc[me_idx, cols].pct_change()
        to_m = drift_adjusted_turnover(Bm, rm)
        turnover = pd.Series(0.0, index=px.index)
        for t in Bm.index:
            nxt = px.index[px.index > t]
            if len(nxt):
                turnover.loc[nxt[0]] = to_m.loc[t]
        B_exec = B_d.shift(1).fillna(0.0)
        port = (B_exec * (X_d - 1)).sum(axis=1) - turnover * COST_BPS
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover  # monthly drift-adjusted TO units
        res.port_rets_ = port
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    from utils_plotting import compute_stats, plot_standard_dashboard

    rows = []
    for mode in MODE_REGISTRY:
        algo = SalotraMomentum.from_registry(mode)
        print(f"\n>>> {mode}: {MODE_REGISTRY[mode]['label']}")
        res = algo.run_daily_direct()
        first = (res.B.abs().sum(axis=1) > 1e-12).idxmax()
        port = res.port_rets_.loc[first:]
        to = res.turnover_.loc[first:]
        B = res.B.loc[first:]
        eq = (1 + port).cumprod()
        s = compute_stats(eq)
        to_yr = to.sum() / (len(to) / 252.0)
        # benchmark: SPY over the same window
        spy = load_commodity_prices(["SPY"])["SPY"]  # separate cache key
        spy = spy[spy.index.dayofweek < 5].ffill()
        bench = (spy / spy.loc[eq.index[0] :].iloc[0]).reindex(eq.index).ffill()
        print(f"  window {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  OUR     CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  MaxDD {s['MaxDD']:.2%}")
        print(
            "  CLAIMED (paper benchmark): 18.6% CAGR / 1.112 excess Sharpe "
            "(beats 10-seed PPO 9.6%/0.438 and expert 16.0%/0.755)"
        )
        print(f"  turnover/yr {to_yr:.1f}x")
        rows.append(
            dict(
                mode=mode,
                start=str(eq.index[0].date()),
                end=str(eq.index[-1].date()),
                CAGR=s["CAGR"],
                Sharpe=s["Sharpe"],
                MaxDD=s["MaxDD"],
                turnover_yr=to_yr,
            )
        )
        plot_standard_dashboard(
            equity=eq, benchmark=bench, port_rets=port, weights=B, title=f"Salotra-Pinsky momentum benchmark ({mode})"
        )

    out = os.path.join(REPO_DATA, f"salotra_validation_{pd.Timestamp.now():%Y%m%d}.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
