#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Grossman & Zhou (1993), "Optimal Investment Strategies for Controlling Drawdowns (MF)"
  - URL: https://doi.org/10.1111/j.1467-9965.1993.tb00038.x
  - Status: verified replication
  - What we implemented: Kelly x [1-(1-D)/(1-d_t)], d_t=drawdown from HWM, D=30% max; Kelly from 60d trailing mean/var; daily rebalance
  - Our deviations: Kelly estimated (not known); long-only
  - Validation: Ours (fixed /D formula, honest 2007-05-30→2026-10-12 window):
    gz_kelly_30 10.24%/0.60/-25.82% (limit 30% respected);
    gz_kelly_20 6.69%/0.49/-20.40% (limit 20% breached by 0.4pp — estimated
    Kelly + daily rebalancing can't guarantee the continuous-time paper bound);
    gz_kelly_50 12.98%/0.65/-33.26% (limit 50% respected).
    SUPERSEDES the old "(1993-2026)" figures (4.67%/0.40/-23.87% etc.): those
    were measured on a frame where BIL had no prices before 2007-05-30, so the
    cash leg earned fabricated 0% for 1993-2007 — see 2026-10-13 fix below.
    Pre-fix (conservative, missing /D): 3.94%/0.73/-10.17% (2000-2026).
  - 2026-10-13 (MAJOR): run_daily_direct used dropna(how="all"), emitting
    weights while BIL had no data (cash leg fabricated at 0%). Now
    dropna(how="any"): backtest starts at BIL inception. Re-run before
    quoting any pre-2026-10-13 gzkelly figures.

Grossman-Zhou Drawdown-Controlled Kelly (1993)
===============================================
Grossman & Zhou (1993). "Optimal Investment Strategies for Controlling
Drawdowns." Mathematical Finance 3(3).

Closed-form rule: maximize long-term growth subject to NEVER losing more
than fraction D of the running high-water mark (HWM).

If d_t is the current drawdown from the HWM (0 at HWM, positive when down),
scale the Kelly bet by (Grossman-Zhou closed form):
    m_t = [1 - (1 - D) / (1 - d_t)] / D

With D = 0.30 (30% max drawdown limit):
  - At HWM (d=0): invest 1.00 x Kelly fraction (full Kelly)
  - After 10% loss (d=0.10): 0.74 x Kelly
  - After 20% loss (d=0.20): 0.42 x Kelly
  - At 30% loss (d=0.30): 0 x Kelly (fully in cash)

This is a gradual stop-loss: the limit cannot be breached under continuous
rebalancing. The limit does not require knowing true return parameters.

Reported (100 years simulated daily, mean 0.08%, vol 1%):
  0.095%/day vs 0.075% for fractional Kelly at same realized drawdown;
  Sharpe 1.08 vs 1.24. The drawdown control costs some Sharpe but guarantees
  the limit.

Modes:
  gz_kelly_30  - D=30% max drawdown, Kelly fraction from 60d momentum
  gz_kelly_20  - D=20% max drawdown (tighter)
  gz_kelly_50  - D=50% max drawdown (looser)

ALGORITHM INTUITION:
  Bets that explicitly constraining drawdown (CDaR, CVaR limits) or sizing by Kelly/drawdown produces better long-run outcomes than unconstrained optimization. Directly targets the thing investors actually fear: large losses.

WHEN IT WORKS:
  Crash-prone markets where the drawdown constraint binds early and preserves capital — 2008, 2020. The constraint forces de-risking before losses compound. Validated: Ours: 3.94% CAGR / 0.73 Sharpe / -10.17% MaxDD (2000-2026); limit NEVER breached (actual 34% of limit)

WHEN IT DOESN'T:
  Strong bull markets where the constraint never binds — you're paying for insurance you don't use, trailing unconstrained portfolios. Can also be slow to re-risk after the constraint triggers, missing rebounds.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Kelly estimated (not known); long-only Replication status: verified. Key parameters from source: 30%.

DRAWDOWN ANATOMY:
  - Episode: Post-crash: slow re-risk misses rebound (e.g., Apr-Jun 2020)
    Cause: V-shaped recovery
    Mechanism: The drawdown constraint triggers de-risking correctly, but the re-risking rule is conservative by design — it waits for drawdown to repair before adding back. In V-recoveries, this means missing the fastest gains.
    Recovery: Gradual; the constraint relaxes as the portfolio recovers.
    Lesson: Drawdown control is asymmetric by design: fast out, slow back in. Accept the re-entry lag as the price of protection, or pair with a faster re-risk signal.
    [inferred from strategy type; observed 2020 across CDaR strategies]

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
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "GrossmanZhou": (
        "Grossman & Zhou (1993). Optimal Investment Strategies for Controlling Drawdowns. Mathematical Finance 3(3)."
    ),
}

ASSUMPTIONS = [
    "A1: Kelly fraction estimated from trailing 60d mean/var (capped at 2x).",
    "A2: D = max drawdown limit (30%/20%/50%); m_t scales Kelly by drawdown.",
    "A3: Applied to SPY with BIL as cash; daily rebalancing.",
    "A4: HWM tracked on the strategy equity curve (not SPY price).",
]

KELLY_WINDOW = 60

# Per-algorithm ticker roles — each MODE_PARAMS entry carries its own
# "tickers" dict. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
MODE_PARAMS = {
    "gz_kelly_30": {"tickers": {"stocks": "SPY", "cash": "BIL"}, "D": 0.30},
    "gz_kelly_20": {"tickers": {"stocks": "SPY", "cash": "BIL"}, "D": 0.20},
    "gz_kelly_50": {"tickers": {"stocks": "SPY", "cash": "BIL"}, "D": 0.50},
}


class GrossmanZhouKelly(Algo):
    """Grossman-Zhou drawdown-controlled Kelly (1993)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="gz_kelly_30", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.stocks = tickers["stocks"]
        self.cash = tickers["cash"]
        self.D = MODE_PARAMS[mode]["D"]
        self.tickers = [self.stocks, self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="gz_kelly_30", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown GrossmanZhouKelly mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        # AUDIT FIX 2026-10-13: dropna(how="any") not "all". The old "all"
        # let the backtest start at SPY inception while BIL had no prices;
        # the (1-w) cash leg then earned a fabricated 0% (NaN pct_change ->
        # fillna(1.0)) instead of T-bill returns. The strategy must not emit
        # weights for periods without data — the backtest starts when both
        # legs trade (BIL inception, 2007).
        px = prices_daily[self.tickers].dropna(how="any")
        rets = px.pct_change(fill_method=None)
        spy = rets[self.stocks]

        # Kelly fraction from trailing 60d (mean/var, capped)
        mean_60 = spy.rolling(KELLY_WINDOW).mean() * 252
        var_60 = spy.rolling(KELLY_WINDOW).var(ddof=1) * 252
        kelly = (mean_60 / var_60.replace(0, np.nan)).clip(upper=2.0).fillna(0.0)
        kelly = kelly.clip(lower=0.0)  # long-only

        # Simulate with drawdown control
        # We need to track HWM and drawdown day by day
        n = len(px)
        w_spy = np.zeros(n)
        equity = np.ones(n) * initial_wealth
        hwm = initial_wealth

        spy_r = spy.values
        bil_r = rets[self.cash].values
        kelly_v = kelly.values

        for i in range(1, n):
            if np.isnan(spy_r[i]) or np.isnan(bil_r[i]):
                equity[i] = equity[i - 1]
                w_spy[i] = w_spy[i - 1] if i > 1 else 0.0
                continue
            # Current drawdown from HWM
            d_t = 1.0 - equity[i - 1] / hwm if hwm > 0 else 0.0
            d_t = np.clip(d_t, 0, self.D)  # cap at D
            # Grossman-Zhou multiplier
            if d_t >= self.D - 1e-12:
                m_t = 0.0
            else:
                m_t = (1.0 - (1.0 - self.D) / (1.0 - d_t)) / self.D
                m_t = np.clip(m_t, 0, 1)
            # Scaled Kelly bet
            w = float(kelly_v[i - 1]) * m_t if not np.isnan(kelly_v[i - 1]) else 0.0
            w = np.clip(w, 0, 2.0)
            w_spy[i] = w
            # Portfolio return
            port_r = w * spy_r[i] + (1 - w) * bil_r[i]
            equity[i] = equity[i - 1] * (1 + port_r)
            hwm = max(hwm, equity[i])

        B_d = pd.DataFrame(0.0, index=px.index, columns=self.tickers)
        B_d[self.stocks] = w_spy
        B_d[self.cash] = 1.0 - w_spy
        # First KELLY_WINDOW days have no Kelly estimate; trim
        valid_from = px.index[KELLY_WINDOW]
        B_d.loc[:valid_from] = 0.0

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: GrossmanZhouKelly for k in MODE_PARAMS}


def main():
    from utils_plotting import compute_stats

    _t = MODE_PARAMS["gz_kelly_30"]["tickers"]
    tickers = [_t["stocks"], _t["cash"]]
    print("Downloading tickers...")
    px = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in MODE_PARAMS:
        algo = GrossmanZhouKelly.from_registry(mode)
        res = algo.run_daily_direct(px)
        port = (res.B * (res.X - 1)).sum(axis=1)
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1).abs() > 1e-12).idxmax()
        last = res.B.index[-1]
        equity = equity.loc[first:last]
        stats = compute_stats(equity)
        # Max drawdown from HWM
        (equity / equity.cummax() - 1).min()
        print(
            f"{mode:14s} {first.date()} -> {last.date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}  "
            f"(limit D={MODE_PARAMS[mode]['D']:.0%})"
        )


if __name__ == "__main__":
    main()
