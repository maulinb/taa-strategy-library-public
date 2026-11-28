#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Quantpedia article #6080, "Active Dual Momentum GTAA"
    (author attributed as Beluska, 2026, per secondary research notes).
  - URL: https://quantpedia.com (article id 6080; rules reproduced from
  - Saved: docs/literature/web/dmdualroc-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
    secondary research notes: https://github.com/johngavin/historical/issues/414)
  - Status: labeled reconstruction (rules implemented from the published
    summary; full article text not independently verified)
  - What we implemented: 9-ETF universe (SHY, IEF, UUP, GLD, USO, SPY,
    EFA, QQQ, EEM); two sub-strategies — 10-week RoC top-3 and 25-week
    RoC top-3, each equal-weighted 1/3 per pick, combined 50/50;
    absolute-momentum filter (only positive-RoC names held, residual to
    cash); weekly rebalance on Wednesday's close.
  - Our deviations: cash leg = BIL (1-3m T-bills; article says "implicit
    cash leg", no ticker named). 10 weeks = 50 trading days, 25 weeks =
    125 trading days on daily data.
  - Validation: Ours 10.54%/0.94/-14.47% (2008-02-20→2026-10-11; Sharpe
    raw, no rf subtraction) vs published ~9.1% CAGR / Sharpe 0.91 /
    Calmar 0.89 (Feb 2008→Mar 2026, gross of costs). Sharpe matches to
    0.03; CAGR gap +1.4pp is window (ours runs 7 extra months into the
    2026 bull run) plus our BIL cash leg. Calmar 0.73 vs 0.89 (ours
    deeper MaxDD, -14.47% vs implied ~-10.2%).
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

Created on Oct 11 2026

@author: maulin

ALGORITHM INTUITION:
  Two momentum horizons cover two investor timescales: the 10-week leg
  catches fast regime changes and fresh trends; the 25-week leg holds the
  slow, persistent trends. Blending 50/50 keeps the portfolio from whipsawing
  on the fast leg while still reacting before the slow leg alone would. The
  absolute-momentum filter (positive RoC only) turns the whole thing into a
  risk-managed GTAA: in broad selloffs both legs shrink toward cash.

WHEN IT WORKS:
  Persistent multi-month trends across the 9-ETF opportunity set — e.g.,
  2008-2009 (fled to bonds/cash as equities' RoC went negative), long equity
  bull legs (2012-2019, 2023-2025) where the slow leg stays in SPY/QQQ.
  Fast leg adds value in V-shaped episodes where 25-week momentum is still
  buried but 10-week momentum has already turned.

WHEN IT DOESN'T:
  Choppy range-bound markets where the 10-week leg whipsaws between
  risk-on and cash (2022: both legs chopped as stocks AND bonds fell —
  the absolute filter helped but turnover was high). Single-asset shocks
  (e.g., oil 2020) are picked up by the fast leg late and exited early.

PAPER-UNIQUE ITEMS:
  - Dual formation windows (10-week AND 25-week) run as separate
    sub-strategies, blended 50/50 — not a single blended signal. This is
    what distinguishes it from Faber-style GTAA (single 10-month SMA gate)
    and Antonacci dual momentum (single 12-month lookback).
  - Absolute-momentum filter applied at the sub-strategy level: picks with
    non-positive RoC get zero weight (implicit cash), so the strategy can
    sit partially or fully in cash even when the ranking says otherwise.
  - Weekly Wednesday rebalancing (not monthly).
  Replication status: labeled reconstruction from published rules summary.

DRAWDOWN ANATOMY:
  - Episode: 2020-03 COVID crash (observed in validation run):
    Cause: flash crash
    Mechanism: 10-week RoC on equities turned negative within ~2 weeks;
    both sleeves cut equity exposure and the absolute filter pushed the
    residual to cash; the 25-week leg lagged but the filter still zeroed
    its negative-RoC picks.
    Recovery: re-entered within 2-3 months as 10-week RoC recovered.
    Lesson: the absolute filter is the real drawdown engine here; the
    ranking only decides which risk asset, not whether to be in risk.
    [observed]
  - Episode: 2022 joint stock/bond drawdown (inferred from structure):
    Cause: rate shock (both sleeves' bond picks also had negative RoC)
    Mechanism: with equities AND bonds negative-RoC, both sleeves shrink
    toward cash; the strategy cannot manufacture return from a universe
    where everything falls, but it can hide in the cash leg.
    Recovery: regime-dependent.
    Lesson: cash-heavy episodes are the strategy doing its job, not a
    failure — expect long cash stretches in rate-shock years.
    [inferred from strategy type]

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
    "yahoo": ["BIL", "EEM", "EFA", "GLD", "IEF", "QQQ", "SHY", "SPY", "USO", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["data/taa_prices.csv"],
}

# ============================================================
# ACTIVE DUAL MOMENTUM GTAA — MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
# Logic reads tickers from self.config["tickers"], never literals.
DMDR_MODE_REGISTRY = {
    "dmdualroc": {
        "label": "Active Dual Momentum GTAA (10w + 25w RoC, weekly)",
        "tickers": {
            "bond_short": "SHY",  # universe member
            "bond_mid": "IEF",  # universe member
            "dollar": "UUP",  # universe member
            "gold": "GLD",  # universe member
            "oil": "USO",  # universe member
            "us_equity": "SPY",  # universe member
            "intl_equity": "EFA",  # universe member
            "nasdaq": "QQQ",  # universe member
            "em_equity": "EEM",  # universe member
            "cash": "BIL",  # implicit cash leg (our choice; source
            # names no ticker for the cash leg)
        },
        "roc_fast_days": 50,  # 10-week formation window
        "roc_slow_days": 125,  # 25-week formation window
        "top_n": 3,  # top-3 picks per sub-strategy
        "citation": (
            "Quantpedia #6080, Beluska (2026), Active Dual Momentum "
            "GTAA; 10w/25w RoC top-3 each, 50/50 blend, positive-RoC "
            "filter, weekly Wednesday rebalance"
        ),
    },
}


# ============================================================
# ACTIVE DUAL MOMENTUM GTAA
# ============================================================
class DualMomentumRoC(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DualMomentumRoC":
        key = mode.lower()
        if key not in DMDR_MODE_REGISTRY:
            raise ValueError(f"Unknown DualMomentumRoC registry mode: {mode}")
        cfg = DMDR_MODE_REGISTRY[key].copy()
        return DualMomentumRoC(
            roc_fast_days=kwargs.pop("roc_fast_days", cfg["roc_fast_days"]),
            roc_slow_days=kwargs.pop("roc_slow_days", cfg["roc_slow_days"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, roc_fast_days=50, roc_slow_days=125, top_n=3, mode="dmdualroc", config=None, **kwargs):
        super().__init__(**kwargs)
        self.roc_fast_days = int(roc_fast_days)
        self.roc_slow_days = int(roc_slow_days)
        self.top_n = int(top_n)
        self.mode = mode
        self.config = config if config is not None else {}
        t = self.config["tickers"]
        self.universe = [
            t["bond_short"],
            t["bond_mid"],
            t["dollar"],
            t["gold"],
            t["oil"],
            t["us_equity"],
            t["intl_equity"],
            t["nasdaq"],
            t["em_equity"],
        ]
        self.cash = t["cash"]
        self.investable = list(self.universe) + [self.cash]
        self.start_date = pd.Timestamp("2008-02-20")  # first Wed rebalance

    # --------------------------------------------------------
    # One sub-strategy sleeve: top-N by RoC, positive-RoC only
    # --------------------------------------------------------
    def _sleeve_weights(self, roc_row: pd.Series) -> pd.Series:
        w = pd.Series(0.0, index=self.universe)
        ranked = roc_row[self.universe].sort_values(ascending=False)
        picks = [a for a in ranked.index[: self.top_n] if ranked[a] > 0]
        if picks:
            w[picks] = 1.0 / len(picks) * (len(picks) / self.top_n)
            # note: unfilled slots (picks < top_n) stay implicit cash
        return w

    # --------------------------------------------------------
    # WEEKLY SIGNAL WEIGHTS (Wednesday closes)
    # --------------------------------------------------------
    def _compute_weekly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        roc_fast = px.pct_change(self.roc_fast_days)
        roc_slow = px.pct_change(self.roc_slow_days)

        # Wednesday signal dates on/after strategy start
        weds = px.index[(px.index.weekday == 2) & (px.index >= self.start_date)]
        if len(weds) == 0:
            raise ValueError("No Wednesday signal dates in range.")

        cols = self.investable
        B_w = pd.DataFrame(0.0, index=weds, columns=cols)

        for date in weds:
            rf = roc_fast.loc[date]
            rs = roc_slow.loc[date]
            if rf[self.universe].isna().any() or rs[self.universe].isna().any():
                B_w.loc[date, self.cash] = 1.0  # warmup -> cash
                continue
            w_fast = self._sleeve_weights(rf)
            w_slow = self._sleeve_weights(rs)
            blend = 0.5 * w_fast + 0.5 * w_slow
            cash_w = max(0.0, 1.0 - blend.sum())
            B_w.loc[date, self.universe] = blend.values
            B_w.loc[date, self.cash] = cash_w

        # sanity: rows sum to 1
        sums = B_w.sum(axis=1)
        if not np.allclose(sums.values, 1.0, atol=1e-10):
            bad = B_w.index[~np.isclose(sums.values, 1.0, atol=1e-10)][0]
            raise RuntimeError(f"Weekly weights do not sum to 1.0 at {bad}")
        return B_w

    # --------------------------------------------------------
    # DAILY EXECUTION (Wednesday-close signal -> held from next day)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        weekly = self._compute_weekly_weights(prices_daily)

        start = weekly.index[0]
        px = prices_daily[self.investable].loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # Convention A: B_d[t] = weights decided at Wednesday close t;
        # the runner's B.shift(1) holds it from Thursday. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner — Friday instead of Thursday.)
        B_d = weekly.reindex(px.index).ffill().reindex(px.index).fillna(0.0)
        B_d = B_d.reindex(columns=self.investable).fillna(0.0)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_sub = S[self.investable].copy()
        S_clean, _ = self.strip_until_all_tickers_valid(S_sub)
        return self.run_daily_direct(S_clean)


# ============================================================
# DATA
# ============================================================
def load_prices_with_fallback(tickers, csv_path="data/taa_prices.csv"):
    prices = pd.read_csv(csv_path, index_col=0, parse_dates=True)
    missing = [t for t in tickers if t not in prices.columns]
    if missing:
        print(f"Downloading missing tickers from Yahoo: {missing}")
        dl = yf.download(missing, start="1980-01-01", auto_adjust=True)["Close"]
        if isinstance(dl.columns, pd.MultiIndex):
            dl.columns = dl.columns.get_level_values(-1)
        for t in missing:
            prices[t] = dl[t]
        prices = prices.sort_index()
    return prices.ffill()


# ============================================================
# MAIN
# ============================================================
def main():
    for mode in DMDR_MODE_REGISTRY:
        cfg = DMDR_MODE_REGISTRY[mode]
        tickers = sorted(set(list(cfg["tickers"].values())))
        prices = load_prices_with_fallback(tickers)

        algo = DualMomentumRoC.from_registry(mode)
        res = algo.run(prices)

        # Runner convention: B_d[t] = weights decided at close t, so the
        # one-day execution lag applies via shift(1). (Fixed 2026-10-13;
        # the pre-fix main() relied on run_daily_direct's inner shift.)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()

        years = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = eq.iloc[-1] ** (1 / years) - 1
        vol = rets.std() * np.sqrt(252)
        sharpe = cagr / vol if vol > 0 else np.nan
        maxdd = (eq / eq.cummax() - 1).min()
        calmar = cagr / abs(maxdd) if maxdd < 0 else np.nan

        print(f"\n===== {cfg['label']} =====")
        print(f"Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"CAGR:   {cagr:6.2%}")
        print(f"Vol:    {vol:6.2%}")
        print(f"Sharpe: {sharpe:6.2f} (raw, no rf)")
        print(f"MaxDD:  {maxdd:6.2%}")
        print(f"Calmar: {calmar:6.2f}")
        print("Published (Quantpedia #6080): CAGR ~9.1% / Sharpe 0.91 / Calmar 0.89, Feb 2008 -> Mar 2026")


if __name__ == "__main__":
    main()
