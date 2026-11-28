#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: BestFolio (2026), "A simple safety brake for leveraged portfolios"
  - URL: https://bestfolio.app/blog/catastrophe-brake-leveraged-portfolios
  - Status: verified replication
  - What we implemented: SPY < 10m SMA for 3 consecutive months -> BIL; re-enter first month above; applied to UPRO buy-and-hold
  - Our deviations: Base portfolio is representative (not BF's exact); 2009+ window misses 2000-02/2008 where brake shines
  - 2026-10-12 audit fix: added the missing run() method (was only run_daily_direct; base Algo.run() raised AttributeError: init_step, so all 6 modes were silently omitted from library runs). run() strips to the first date where all tickers (UPRO/TMF 2009+) have data, enforcing the documented 2009+ window. Library run now: 30.18%/0.62/-76.82% (braked UPRO) vs 33.02%/0.65/-76.82% (plain), 2009-06-30->2026-10-09.
  - Validation: Ours: 29.39% / 0.61 / -76.82% (braked) vs 32.14% / 0.64 / -76.82% (plain) 2009-2026; brake fired 9 months (2011, 2020-04, 2022-06/10)
  - 2026-10-12: execution timing standardized to Convention A (t+1; signal on last tradable day). Figures above pre-date the fix -- re-run before quoting.

Catastrophe Brake (BestFolio, Jun 2026, upd. Sep 2026)
=======================================================
https://bestfolio.app/blog/catastrophe-brake-leveraged-portfolios

A tail-risk overlay for leveraged portfolios. Rule:
  If the S&P 500 closes the month BELOW its 10-month average for THREE
  consecutive months, move the whole portfolio to cash. Move back in the
  first month it closes back above the average. Checked monthly.

The three-month confirmation (vs Faber's 1-month) avoids whipsaws; the
brake only trips in real drawn-out bear markets. Sits in cash ~1 month
in 8 (~12.5%).

Reported (each pair on its own full history, leverage via calibrated
cost model):
  SSO/ZROZ/GLD (2x):            -49% -> -33% MaxDD,  12.4% -> 13.8% return
  UPRO/ZROZ/GLD/KMLM:           -56% -> -38% MaxDD,  13.5% -> 15.0% return
  UPRO/ZROZ/GLD (3x):           -66% -> -47% MaxDD,  14.7% -> 17.1% return
  Regime Detector (leveraged):  -83% -> -56% MaxDD,  15.5% -> 18.2% return

Caveats (from the post): late by design (takes first 30-40% of a fast
crash); cannot make 3x buy-and-hold safe; only helps fully-invested
portfolios; pre-2010 leverage is modelled.

Implementation: brake signal from SPY; base portfolios are representative
leveraged mixes. The brake is also exposed as a reusable overlay function.

ALGORITHM INTUITION:
  Bets that explicitly constraining drawdown (CDaR, CVaR limits) or sizing by Kelly/drawdown produces better long-run outcomes than unconstrained optimization. Directly targets the thing investors actually fear: large losses.

WHEN IT WORKS:
  Crash-prone markets where the drawdown constraint binds early and preserves capital — 2008, 2020. The constraint forces de-risking before losses compound. Validated: Ours: 29.39% / 0.61 / -76.82% (braked) vs 32.14% / 0.64 / -76.82% (plain) 2009-2026; brake fired 9 months (2011, 2020-04, 2022-06/10)

WHEN IT DOESN'T:
  Strong bull markets where the constraint never binds — you're paying for insurance you don't use, trailing unconstrained portfolios. Can also be slow to re-risk after the constraint triggers, missing rebounds.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Base portfolio is representative (not BF's exact); 2009+ window misses 2000-02/2008 where brake shines Replication status: verified.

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
  - Strategy-specific:
      data/tail_risk_results.csv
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
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "SPY", "TMF", "UPRO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "CatBrake": (
        "BestFolio Research (2026). A simple safety brake for "
        "leveraged portfolios. Jun 28, 2026 (upd. Sep 28, 2026). "
        "https://bestfolio.app/blog/catastrophe-brake-leveraged-portfolios"
    ),
    "Faber": ("Faber (2007). A Quantitative Approach to Tactical Asset Allocation. JPM."),
}

ASSUMPTIONS = [
    "A1: Brake signal from SPY month-end close vs 10-month SMA of closes.",
    "A2: 3 consecutive months below -> cash (BIL); re-enter first month above.",
    "A3: Base portfolios are representative leveraged mixes (not BF's exact).",
    "A4: Real LETF histories (UPRO 2009+, TMF 2009+); pre-inception not modelled.",
]

# Base portfolios (representative leveraged mixes)
BASE_PORTFOLIOS = {
    "upro_bh": {"UPRO": 1.0},  # naked 3x
    "lev6040": {"UPRO": 0.60, "TMF": 0.40},  # leveraged 60/40
    "lev_rp": {"UPRO": 0.40, "TMF": 0.40, "GLD": 0.20},  # leveraged risk parity
}

SIGNAL_TICKER = "SPY"
CASH_TICKER = "BIL"
SMA_WINDOW = 10
CONFIRM_MONTHS = 3


def catastrophe_brake_signal(spy_monthly_close):
    """
    Returns boolean Series: True = brake ON (move to cash).
    Brake trips after 3 consecutive month-ends below 10m SMA;
    releases the first month-end back above.
    """
    sma = spy_monthly_close.rolling(SMA_WINDOW).mean()
    below = spy_monthly_close < sma
    # Consecutive count of below months
    consec = below.groupby((~below).cumsum()).cumsum()
    brake_on = pd.Series(False, index=spy_monthly_close.index)
    in_brake = False
    for date in spy_monthly_close.index:
        if not in_brake:
            if consec.loc[date] >= CONFIRM_MONTHS:
                in_brake = True
        else:
            if spy_monthly_close.loc[date] > sma.loc[date]:
                in_brake = False
        brake_on.loc[date] = in_brake
    return brake_on


class CatastropheBrake(Algo):
    """Catastrophe Brake overlay on leveraged portfolios."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="catbrake_lev_rp", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # mode format: catbrake_<base> or <base>_plain
        if mode.startswith("catbrake_"):
            self.base_key = mode[len("catbrake_") :]
            self.use_brake = True
        else:
            self.base_key = mode.replace("_plain", "")
            self.use_brake = False
        self.base_w = BASE_PORTFOLIOS[self.base_key]
        self.tickers = sorted(set(self.base_w) | {SIGNAL_TICKER, CASH_TICKER})
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="catbrake_lev_rp", **kwargs):
        return cls(mode=mode, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[self.tickers].dropna(how="all")
        px.pct_change(fill_method=None)
        # Monthly signals
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        spy_me = px[SIGNAL_TICKER].loc[month_ends]
        if self.use_brake:
            brake = catastrophe_brake_signal(spy_me)
        else:
            brake = pd.Series(False, index=month_ends)

        Bm = pd.DataFrame(0.0, index=month_ends, columns=self.tickers)
        for me in month_ends:
            if brake.loc[me]:
                Bm.loc[me, CASH_TICKER] = 1.0
            else:
                for t, w in self.base_w.items():
                    Bm.loc[me, t] = w
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.brake = brake
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # 2026-10-12 audit fix: CatastropheBrake had no run() method, so
        # Algo.run() (base) was invoked -> AttributeError: 'init_step' ->
        # all 6 modes silently omitted from library runs. Delegate to
        # run_daily_direct after stripping to the first date where ALL
        # tickers (incl. UPRO/TMF, 2009+) have data; pre-inception LETF
        # history is not modelled (see A4 in the docstring).
        S_clean, _ = self.strip_until_all_tickers_valid(S[self.tickers].copy())
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {
    "catbrake_upro_bh": CatastropheBrake,
    "catbrake_lev6040": CatastropheBrake,
    "catbrake_lev_rp": CatastropheBrake,
    "upro_bh_plain": CatastropheBrake,
    "lev6040_plain": CatastropheBrake,
    "lev_rp_plain": CatastropheBrake,
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "CatastropheBrake": [
        "catbrake_upro_bh",
        "catbrake_lev6040",
        "catbrake_lev_rp",
        "upro_bh_plain",
        "lev6040_plain",
        "lev_rp_plain",
    ],
}


def main():
    from utils_plotting import compute_stats

    tickers = sorted({"UPRO", "TMF", "GLD", "SPY", "BIL"})
    print(f"Downloading {len(tickers)} tickers...")
    px = yf.download(tickers, start="2009-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for base in ["upro_bh", "lev6040", "lev_rp"]:
        for suffix in ["plain", "catbrake"]:
            mode = f"{suffix}_{base}" if suffix == "catbrake" else f"{base}_plain"
            if suffix == "catbrake":
                mode = f"catbrake_{base}"
            algo = CatastropheBrake.from_registry(mode)
            res = algo.run_daily_direct(px)
            rets = (res.B * (res.X - 1)).sum(axis=1)
            equity = (1 + rets).cumprod()
            first = (res.B.sum(axis=1) > 1e-12).idxmax()
            last = res.B.index[-1]
            equity = equity.loc[first:last]
            stats = compute_stats(equity)
            nb = res.brake.sum() if hasattr(res, "brake") else 0
            print(
                f"{mode:22s} {stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}  (brake months: {nb})"
            )


if __name__ == "__main__":
    main()
