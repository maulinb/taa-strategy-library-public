#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
INDUSTRY MOMENTUM (Moskowitz & Grinblatt 1999) — long top industries by
trailing momentum via sector ETFs.

SOURCE:
  - Paper/site: Tobias J. Moskowitz & Mark Grinblatt (1999), "Do Industries
    Explain Momentum?", Journal of Finance, Vol. 54, No. 4, pp. 1249-1290.
  - URL: n/a (journal).
  - Replication status: labeled reconstruction with a documented industry
    proxy. The paper sorts 20 SIC industries by past 6-month returns and
    holds winner-minus-loser for 6 months (overlapping cohorts), 1973-1995.
  - What was implemented: rank industry groups by trailing formation-window
    return each month-end, long the top N industries equal-weighted (via
    GICS sector ETFs), monthly rebalance, 1-month holding, next-month
    execution. A long-short top3/bottom3 mode mirrors the paper's
    winner-minus-loser portfolio.
  - Deviations: (1) GICS 11 sectors via liquid sector ETFs as the industry
    proxy, not the paper's 20 SIC industries of individual stocks;
    (2) monthly rebalance with a 1-month hold, not the paper's 6-month
    overlapping hold; (3) 1999->2026 ETF history, not 1973-1995;
    (4) long-only top-N modes are investable variants the paper does not
    report (paper is long-short only).
  - Validation: the paper's core claim is that industry momentum is "strong
    and prevalent" and accounts for much of individual stock momentum (per
    the paper's abstract, industry momentum strategies are "highly
    profitable" even after controlling for size, B/M, individual stock
    momentum, and microstructure, 1973-1995). Measured 1999-07-31 ->
    2026-10-31 on the sector-ETF proxy: indmom_top3_6m 8.71% / 0.64 /
    -44.13% (long-only; mostly equity beta); indmom_ls_top3_6m
    (winner-minus-loser, the mode closest to the paper) -0.12% / 0.02 /
    -27.07%, mean +0.014%/mo — the long-short industry premium is DEAD on
    1999-2026 sector ETFs (a 10-year grind from the 2009 peak with no
    recovery), consistent with post-2000 momentum decay, not with the
    paper's 1973-1995 result. The long-only modes are kept as documented
    momentum-tilted equity sleeves; the LS mode is kept as a documented
    negative.

ALGORITHM INTUITION:
  Industries keep winning for months because business-cycle exposure and
  slow information diffusion hit same-industry firms together. Ranking
  industries (not stocks) concentrates the bet on the economic theme while
  diversifying away single-stock noise — which is why M&G find industry
  momentum explains most of individual stock momentum.

WHEN IT WORKS:
  Trending, leadership-stable markets where a few sectors lead for months
  (mid-cycle expansions, commodity/tech supercycles). The long-short mode is
  market-neutral by construction and profits when sector dispersion is high.

WHEN IT DOESN'T:
  Momentum crashes (2009: former laggards snap back — the paper's own
  Achilles' heel), correlated selloffs where all sectors fall together
  (long-only modes have market beta ~1 and ride drawdowns down: 2008, 2020,
  2022), and sharp sector rotations/whipsaws (2022 energy-vs-growth flip).

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: res.B relabeled from held-during-month to decision-month so the runner's B.shift(1) applies each rebalance to the correct month (previously every rebalance was credited one month late). Internal _port_net/_equity unchanged.
  - Formation: 6-month trailing industry return (top3_6m / top2_6m paper
    baseline); top3_12m is a robustness variant, not from the paper.
  - Selection: top 3 (paper studies broader winner/loser baskets; top-3 is
    our concentrated investable cut, flagged as our choice).
  - Universe proxy: 11 GICS sector ETFs — XLY XLP XLE XLF XLV XLI XLB XLK
    XLU XLC XLRE (data/sector_etf_prices_11.parquet, 1998-12-22->2026-10-09).
    XLC (2018) and XLRE (2015) enter the ranking only once their full
    formation window is valid — no backfill, no lookahead.
  - Long-short mode: long top 3 (+0.5 total) / short bottom 3 (-0.5 total),
    dollar-neutral per formation; paper short with no borrow costs.
  - No transaction costs modeled (turnover: full rotation is possible each
    month — costs would bite the concentrated top-N modes).

DRAWDOWN ANATOMY (measured 1999-07-31 -> 2026-10-31):
  - indmom_top3_6m: peak 2007-10-31, trough 2009-02-28, -44.13%, recovered
    2013-01-31. Cause: GFC — long-only momentum rode the crash down, then
    the 2009 momentum crash (laggards snapping back) delayed recovery to
    over 5 years. [observed]
  - indmom_top3_6m: peak 2019-12-31, trough 2020-03-31, -15.99%, recovered
    2020-06-30. Cause: COVID crash — the long-only book is ~1.0 gross long
    equity, so it takes the market's drawdown (fast V-recovery). [observed]
  - indmom_ls_top3_6m: peak 2009-02-28, trough 2019-06-30, -27.07%, NEVER
    recovered (still -27.03% at 2026-07-31). Cause: not a crash — a
    decade-long grind of a decayed anomaly (mean +0.014%/mo). [observed]
  Lesson: industry momentum's worst long-only episodes are the known
  momentum-crash regime; the long-short mode's failure is structural decay
  on this window, not a single event.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: plots/strategy_indmom_<mode>.png dashboards
    (written by __main__)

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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_PATH = os.path.join(HERE, "data", "sector_etf_prices_11.parquet")

# Per-algorithm ticker roles. The tradeable universe is the 11 GICS sector
# ETFs; logic never uses ticker literals (read from SECTOR_TICKERS).
SECTOR_TICKERS = ["XLY", "XLP", "XLE", "XLF", "XLV", "XLI", "XLB", "XLK", "XLU", "XLC", "XLRE"]
TICKER_ROLES = {
    "universe": ("11 GICS sector ETFs (data/sector_etf_prices_11.parquet): " + " ".join(SECTOR_TICKERS)),
    "cash": "none — fully-invested industry portfolios (no defensive leg in the paper's rule)",
}

INDMOM_MODE_REGISTRY = {
    "indmom_top3_6m": {
        "label": "M&G industry momentum: long top-3 sectors by 6m return, monthly",
        "citation": "Moskowitz & Grinblatt (1999, JoF); paper baseline window.",
        "tickers": dict(TICKER_ROLES),
        "top_n": 3,
        "formation": 6,
        "long_short": False,
    },
    "indmom_top2_6m": {
        "label": "Industry momentum: long top-2 sectors by 6m return, monthly",
        "citation": "Concentrated variant of the paper's rule.",
        "tickers": dict(TICKER_ROLES),
        "top_n": 2,
        "formation": 6,
        "long_short": False,
    },
    "indmom_top3_12m": {
        "label": "Industry momentum: long top-3 sectors by 12m return, monthly",
        "citation": "Robustness variant (12m formation, not in the paper).",
        "tickers": dict(TICKER_ROLES),
        "top_n": 3,
        "formation": 12,
        "long_short": False,
    },
    "indmom_ls_top3_6m": {
        "label": "Industry momentum long-short: long top-3 / short bottom-3 sectors by 6m return",
        "citation": "Moskowitz & Grinblatt (1999): winner-minus-loser industry portfolio.",
        "tickers": dict(TICKER_ROLES),
        "top_n": 3,
        "formation": 6,
        "long_short": True,
    },
}

MIN_VALID_INDUSTRIES = 6  # need at least this many valid industries to rank


def load_sector_panel():
    """Daily closes for the 11 sector ETFs, restricted to role tickers."""
    if not os.path.exists(PANEL_PATH):
        # Clean builds have no parquet panel; use the shared price cache.
        from data_loader import load_prices_with_fallback

        px = load_prices_with_fallback(list(SECTOR_TICKERS))
        px = px[px.index.dayofweek < 5]
    else:
        px = pd.read_parquet(PANEL_PATH)
    cols = [c for c in SECTOR_TICKERS if c in px.columns]
    return px[cols].sort_index()


class IndustryMomentumAlgo(Algo):
    """Moskowitz & Grinblatt (1999) industry momentum on sector ETFs.

    Formation at month-end f, earns month f+1 (next-month execution).
    Industry i is rankable at f only if all formation+1 month-end closes
    are valid (no zero-fill through warmup, no backfill for late ETFs).
    """

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IndustryMomentumAlgo":
        key = mode.lower()
        if key not in INDMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown industry-momentum mode: {mode}")
        cfg = INDMOM_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return IndustryMomentumAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="indmom_top3_6m", tickers=None, top_n=3, formation=6, long_short=False, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic reads from SECTOR_TICKERS.
        self.tickers = dict(tickers) if tickers else {}
        self.top_n = int(top_n)
        self.formation = int(formation)
        self.long_short = bool(long_short)

    # --------------------------------------------------------
    def _monthly_weights(self, px_daily):
        me = month_end(px_daily[px_daily.notna().any(axis=1)], "last")
        W = self.formation
        n = len(me)
        cols = list(me.columns)
        Bm = pd.DataFrame(0.0, index=me.index, columns=cols)
        for m in range(W + 1, n):
            f = m - 1  # formation month-end; earns month m
            window = me.iloc[f - W : f + 1]  # W+1 closes -> W-mo return
            valid = ~window.isna().any(axis=0)  # full window must be valid
            if valid.sum() < MIN_VALID_INDUSTRIES:
                continue
            ret = window.iloc[-1] / window.iloc[0] - 1.0
            ret = ret[valid].dropna()
            if len(ret) < MIN_VALID_INDUSTRIES:
                continue
            order = ret.sort_values(ascending=False).index.tolist()
            top = order[: self.top_n]
            if self.long_short:
                bot = order[-self.top_n :]
                Bm.loc[me.index[m], top] = 0.5 / len(top)
                Bm.loc[me.index[m], bot] = -0.5 / len(bot)
            else:
                Bm.loc[me.index[m], top] = 1.0 / len(top)
        # Trim the warmup: no zero-filling before the first valid formation.
        nz = Bm.abs().sum(axis=1)
        first = nz[nz > 1e-12].index.min()
        if first is None or pd.isna(first):
            return Bm.iloc[0:0]
        return Bm.loc[first:]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None) -> AlgoResult:
        px = prices_daily if prices_daily is not None else load_sector_panel()
        Bm = self._monthly_weights(px)
        me = month_end(px[px.notna().any(axis=1)], "last")
        r = me.pct_change(fill_method=None).loc[Bm.index]
        gross = (Bm * r.fillna(0.0)).sum(axis=1)
        equity = initial_wealth * (1.0 + gross).cumprod()
        # Repo Convention A: B[t] = weights decided at t. Bm above is
        # "held during month m" (= decided at end of m-1); relabel each row
        # to its decision month so the runner's B.shift(1) applies it to the
        # correct month. Without this, every rebalance was credited one
        # month late. The internal _port_net/_equity above are unchanged.
        # Fixed Oct 2026.
        B_out = Bm.copy()
        B_out.index = Bm.index - pd.offsets.MonthEnd(1)
        X = (1.0 + me.pct_change(fill_method=None)).fillna(1.0)
        X = X.reindex(B_out.index).fillna(1.0)
        res = AlgoResult(X, B_out, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = gross
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


def monthly_stats(equity):
    eq = equity.dropna()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    mrets = eq.pct_change().dropna()
    vol = mrets.std() * np.sqrt(12)
    sharpe = (mrets.mean() * 12 / vol) if vol > 0 else 0.0
    maxdd = (eq / eq.cummax() - 1).min()
    # worst drawdown episode dates
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    rec = eq.loc[trough:]
    recovered = rec[rec >= eq.loc[peak]].index.min()
    return {
        "Start": eq.index[0].date(),
        "End": eq.index[-1].date(),
        "CAGR": cagr,
        "Sharpe": sharpe,
        "MaxDD": maxdd,
        "peak": peak.date(),
        "trough": trough.date(),
        "recovered": (recovered.date() if pd.notna(recovered) else None),
    }


def main():
    print("=" * 72)
    print("MOSKOWITZ & GRINBLATT (1999) INDUSTRY MOMENTUM — sector-ETF proxy")
    print("=" * 72)
    for mode in INDMOM_MODE_REGISTRY:
        algo = IndustryMomentumAlgo.from_registry(mode)
        res = algo.run_monthly_direct()
        eq = res._equity
        st = monthly_stats(eq)
        nan_w = int(res.B.isna().sum().sum())
        gross = res.B.abs().sum(axis=1).mean()
        ls_mean_mo = res._port_net.mean()
        print(
            f"{mode:18s} {st['Start']} -> {st['End']}  "
            f"CAGR {st['CAGR']:6.2%}  Sharpe {st['Sharpe']:5.2f}  "
            f"MaxDD {st['MaxDD']:7.2%}  mean/mo {ls_mean_mo:+.3%}  "
            f"NaN-w {nan_w}  avg-gross {gross:.2f}",
            flush=True,
        )
        print(
            f"    worst DD: peak {st['peak']} -> trough {st['trough']} "
            f"({st['MaxDD']:.2%}), recovered {st['recovered']}",
            flush=True,
        )
        out = os.path.join(HERE, "plots", f"strategy_indmom_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            from utils_plotting import plot_standard_dashboard

            px = load_sector_panel()
            bench = (
                month_end(px[px.notna().any(axis=1)], "last")
                .pct_change(fill_method=None)
                .mean(axis=1)
                .add(1.0)
                .fillna(1.0)
                .cumprod()
            )
            bench = bench.loc[eq.index]
            plot_standard_dashboard(
                eq,
                bench,
                port_rets=pd.Series(res._port_net).reindex(eq.index),
                weights=res.B,
                title=f"Industry momentum {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"    plot skipped: {e}")
    print(
        "\nPaper: industry momentum 'strong and prevalent'; industry W-L 'highly profitable' 1973-1995 (M&G 1999, JoF)."
    )


if __name__ == "__main__":
    main()
