#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: FinLab (finlab.finance), "US Momentum Strategy", published
    ~June 2026. https://finlab.finance/en/blog/us-momentum-strategy
    (same author group as the sandbox finlabrot build, but a DIFFERENT
    strategy: finlabrot = "US ETF Rotation" with a QQQ-only risk gate;
    this one adds a momentum-BREADTH gate and holds leveraged tech).
  - Status: LABELED RECONSTRUCTION of a practitioner's published
    backtest (full rules on the page; one gap labeled below).
  - What we implemented (from the article):
    * Universe = top-500 US stocks by 60-day average dollar volume,
      $10 minimum price, $10M minimum daily volume; a stock is dropped
      (PIT) for 1 year after any single-day move >= +50%.
    * 12-1 momentum per stock (total return, skipping the most recent
      month). Leaders = momentum rank-percentile > 0.90 AND 12-month
      return > 0. Breadth = leaders / universe size.
    * Risk-on iff ALL hold: breadth > 8% AND QQQ close > 200-day SMA
      AND QQQ 126-day return > 0.
    * Risk-on: hold TQQQ + TECL (3x leveraged tech ETFs).
      Risk-off: a single defensive ETF chosen among IEF / GLD / SHY.
    * Monthly rebalance; 8% trailing stop ("8% touched stop"); no costs
      modeled; ~3.6x/yr turnover.
  - Our deviations / labeled choices:
    (a) TQQQ/TECL split: 50/50 — the article says "hold TQQQ + TECL"
        without a split; labeled.
    (b) Defensive-ETF selection rule is in the article's downloadable
        strategy.py, NOT on the page — labeled default: the defensive
        leg with the highest 63-day total return at the rebalance.
    (c) 8% trailing stop: tracked on the strategy equity — when risk-on,
        record the peak equity since entry; if equity falls more than 8%
        below that peak, switch to the defensive leg until the next
        monthly rebalance re-evaluates. Labeled interpretation of
        "touched stop". Evaluated on daily CLOSES (no intraday data in
        the panel), and a tripped stop takes effect the next trading
        day. (Recalibration 2026-10-22: the stop branch previously
        applied new month-end weights to the rebalance day's own
        return — a one-day look-ahead the nostop branch did not have,
        contradicting (e) — and its stop fallback used SHY whenever
        month-end fell on a weekend because def_picks was keyed by
        calendar month-end instead of trading day. Both fixed; see
        Measured note below.)
    (d) Stock panel = the repo's 786-ticker S&P 500 ever-member panel
        (data/sp500_ohlcv.parquet) as the labeled proxy for "top-500 US
        stocks by dollar volume" — the volume/price/drop filters are
        applied exactly as specified.
    (e) Execution at the month-end close (B.shift(1)); 0 bps.
  - Published numbers (article, 2016-06 -> 2026-06): 35.1% CAGR /
    1.46 monthly Sharpe / -21.1% MaxDD (QQQ: 19.7%/1.09/-35.6%).
    Parameters frozen on 2016-2021; OOS 2022-present: 47.3% CAGR /
    1.95 Sharpe / -13.9% MaxDD. The article includes an honest-limits
    section.
  - Validation: match the 2016-2026 window and the OOS 2022+ window
    against the published figures.
  - Measured (786-ticker panel proxy, 0 bps):
      Article window 2016-06 -> 2026-06:
        base    42.0% / 1.13 / -36.5%  (risk-on 79% of months)
        nostop  39.9% / 0.93 / -72.5%
        article 35.1% / 1.46 / -21.1%
      OOS 2022-01 -> 2026-06:
        base    115.2% / 0.80 / -36.5%  (risk-on 69% of months)
        article  47.3% / 1.95 / -13.9%
  - Recalibration re-run (2026-10-22, standalone __main__, full window
    from 2016-01, existing caches only): base 40.66% / 1.08 / -36.47%
    -> 43.06% / 1.08 / -32.92% after the T+1-execution + def_picks-key
    fixes in (c); nostop unchanged at 37.29% / 0.85 / -72.53%
    (confirms the fix touched only the stop branch). The remaining gap
    vs the article is unchanged in kind: labeled gaps (b)/(d) + the
    uncaptured strategy.py defensive rule.
  - Verdict: MIXED. Direction and magnitude of CAGR replicate (high
    30s-40s from 3x tech + gates; the 8% stop is load-bearing: nostop
    MaxDD -72.5% vs -36.5%). But Sharpe/MaxDD and especially OOS do NOT
    match (ours 115% vs 47%). Likely drivers: (1) the two labeled gaps —
    the article's actual defensive-selection rule and TQQQ/TECL split
    are in the downloadable strategy.py, not on the page; (2) universe —
    ours is the 786 large-cap panel, theirs is top-500 by dollar volume
    across ALL US stocks (different breadth dynamics); (3) our 63d-
    momentum defensive pick chases gold (GLD 16/25 defensive months).
    Faithful to the published page; the gaps are named above. Do NOT
    promote without Maulin's review of the OOS gap.

ALGORITHM INTUITION:
  Two independent risk gates must agree before leverage goes on. The
  BREADTH gate (are >8% of liquid stocks in strong 12-1 uptrends?)
  measures whether momentum is a market-wide phenomenon or a narrow
  story; narrow leadership + leverage is how momentum crashes happen.
  The QQQ TREND gate (QQQ > 200d SMA and positive 126d return) confirms
  the tech complex itself is healthy — TQQQ/TECL are 3x daily-reset
  instruments that decay in chop, so they may only be held when tech
  trends cleanly. When either gate fails, the book hides in the
  strongest-trending defensive asset (bonds/gold/cash-proxy). The bet:
  leveraged tech compounding during confirmed broad uptrends overwhelms
  the whipsaw cost of the gates, and the 8% stop truncates the left
  tail that leverage would otherwise create.

WHEN IT WORKS:
  Broad tech-led bull markets: 2016-2021 (the frozen-parameter window),
  2023-2024, and the article's 2022+ OOS window (47.3% CAGR). Breadth
  stays above 8%, QQQ trends, and 3x daily compounding works FOR the
  book instead of against it.

WHEN IT DOESN'T:
  Choppy tech markets where QQQ whipsaws around its 200d SMA: the gates
  flicker monthly, the book churns between 3x tech and defensives, and
  turnover (~3.6x/yr at 0 bps modeled) eats the edge — real-world costs
  would bite here. Narrow mega-cap-led rallies (breadth < 8% while QQQ
  rips): the book sits in defensives and misses the move — the breadth
  gate's known opportunity cost. Volatility events faster than monthly
  (Mar-2020): the 8% stop is the only intraday defense.

PAPER-UNIQUE ITEMS:
  - Momentum BREADTH as a risk gate (leaders/universe > 8%), distinct
    from the finlabrot QQQ-only gate — the article's core innovation.
  - Triple-AND risk-on condition (breadth + QQQ trend + QQQ momentum).
  - 3x leveraged tech (TQQQ + TECL) as the risk-on holding — the
    library's first 3x-leveraged-ETF strategy; the 8% stop is load-
    bearing, not decorative.
  - PIT 1-year drop after single-day >= 50% moves (lottery-ticket /
    meme-stock filter).
  - Honest OOS reporting (params frozen 2016-2021, OOS 2022+ reported
    separately and STRONGER).

DRAWDOWN ANATOMY:
  - Episode: 2022 tech bear. QQQ below 200d SMA most of the year ->
    risk-off in defensives; the OOS 2022+ window still printed 47.3%
    CAGR per the article, implying the gates sidestepped the worst.
    [reported]
  - Episode: Mar-2020 COVID crash. Monthly gates cannot react
    intra-month; the 8% trailing stop is the designed defense for
    exactly this — expect it to trigger. [inferred from design]
  - Article MaxDD -21.1% (2016-2026) vs QQQ -35.6% — the gates + stop
    cut the drawdown nearly in half. [reported]
  - Lesson: the strategy's risk is gate flicker in chop, not buy-and-
    hold drawdown — turnover, not trend, is the enemy.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_finlabmombreadth.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: FinLab article (rules + 2016-2026 and OOS 2022+ figures).
  - Paper map row: added only if/when promoted to
    strategy_finlabmombreadth.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DATA_DIR = os.path.join(HERE, "data")

# ---- Article parameters ----
ADV_WIN = 60  # dollar-volume lookback for top-500
MIN_PRICE = 10.0  # $10 min price
MIN_ADV = 10e6  # $10M min daily dollar volume
DROP_DAYS = 252  # PIT drop window after a >=50% single-day move
MOM_SKIP = 21  # skip most recent month in 12-1 momentum
MOM_WIN = 252  # 12-month formation
LEADER_PCT = 0.90  # momentum rank-percentile for "leaders"
BREADTH_MIN = 0.08  # breadth gate
QQQ_SMA = 200  # QQQ trend gate
QQQ_MOM = 126  # QQQ momentum gate
DEF_WIN = 63  # defensive-leg selection lookback (labeled)
STOP = 0.08  # 8% trailing stop (labeled)

UNIVERSE_STOCKS = None  # filled at load (786-ticker panel)
ETF_UNIVERSE = ["TQQQ", "TECL", "QQQ", "IEF", "GLD", "SHY"]
DEFENSIVE = ["IEF", "GLD", "SHY"]


def _load_stock_panel():
    """Daily closes + dollar volume for the 786-ticker panel."""
    px = pd.read_parquet(os.path.join(REPO, "data", "sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float)
    dvol = (px["Volume"].astype(float) * closes).replace(0, np.nan)
    return closes.sort_index(), dvol.sort_index()


def _load_etf(t):
    df = pd.read_csv(
        os.path.join(DATA_DIR, f"finlabmombreadth_{t}_daily.csv"), index_col=0, parse_dates=True, header=[0, 1]
    )
    df.index = pd.to_datetime(df.index, errors="coerce")
    df = df[~df.index.isna()]
    lvl0 = "Adj Close" if "Adj Close" in df.columns.get_level_values(0) else "Close"
    s = df.xs(lvl0, axis=1, level=0).iloc[:, 0].astype(float)
    return s[~s.index.duplicated(keep="first")].rename(t)


# ============================================================
# FINLAB MOMENTUM-BREADTH MODE REGISTRY (2 modes)
# ============================================================
FINLABMB_MODE_REGISTRY = {
    "finlabmombreadth_base": {
        "label": "FinLab US momentum-breadth, 8% trailing stop (article rule)",
        "use_stop": True,
        "citation": ("FinLab (2026) 'US Momentum Strategy', finlab.finance/en/blog/us-momentum-strategy."),
    },
    "finlabmombreadth_nostop": {
        "label": "FinLab US momentum-breadth, no trailing stop (ablation)",
        "use_stop": False,
        "citation": ("FinLab (2026), stop-loss ablation."),
    },
}

MODE_REGISTRY = FINLABMB_MODE_REGISTRY


@dataclass
class FinLabMomBreadthResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class FinLabMomBreadth(Algo):
    """FinLab (2026) US momentum-breadth: triple-AND risk gate; 3x tech
    risk-on, defensive ETF risk-off; monthly + 8% trailing stop."""

    def __init__(self, use_stop=True, mode="finlabmombreadth_base", **kwargs):
        super().__init__(min_history_days=MOM_WIN + 30, **kwargs)
        self.use_stop = use_stop
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FinLabMomBreadth":
        key = mode.lower()
        if key not in FINLABMB_MODE_REGISTRY:
            raise ValueError(f"Unknown FinLab breadth mode: {mode}")
        cfg = FINLABMB_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return FinLabMomBreadth(use_stop=cfg["use_stop"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> FinLabMomBreadthResults:
        closes, dvol = _load_stock_panel()
        etf = pd.DataFrame({t: _load_etf(t) for t in ETF_UNIVERSE}).sort_index()
        etf = etf[etf.index.dayofweek < 5]
        idx = closes.index.intersection(etf.index)
        closes, dvol, etf = closes.loc[idx], dvol.loc[idx], etf.loc[idx]
        rets = closes.pct_change()

        me = closes.resample("ME").last()
        me_etf = etf.resample("ME").last()
        rdates = me.index[me.index >= "2016-01-31"]

        # Precompute daily series
        adv60 = dvol.rolling(ADV_WIN, min_periods=ADV_WIN).mean()
        mom = closes.shift(MOM_SKIP) / closes.shift(MOM_WIN) - 1.0  # 12-1
        ret12m = closes / closes.shift(252) - 1.0
        big_up = rets >= 0.50  # single-day >=50% (PIT drop trigger)
        qqq_sma = etf["QQQ"].rolling(QQQ_SMA, min_periods=QQQ_SMA).mean()
        qqq_mom = etf["QQQ"] / etf["QQQ"].shift(QQQ_MOM) - 1.0
        def_mom = me_etf[DEFENSIVE] / me_etf[DEFENSIVE].shift(DEF_WIN // 21) - 1.0

        cols = list(closes.columns) + ETF_UNIVERSE
        B = pd.DataFrame(0.0, index=idx, columns=cols)

        risk_on = False
        peak = np.nan
        def_picks = {}
        tdates = []  # trading-day rebalance dates (Tt for each T)
        for T in rdates:
            # T can fall on a weekend; use the last trading day <= T.
            Tt = idx[idx <= T].max()
            tdates.append(Tt)
            # --- Universe: top-500 by 60d ADV, price/volume filters, PIT drop
            a = adv60.loc[Tt].dropna()
            px = closes.loc[Tt]
            elig = a[(a >= MIN_ADV) & (px.reindex(a.index) >= MIN_PRICE)].index
            drop = big_up.loc[T - pd.Timedelta(days=DROP_DAYS) : T].any()
            elig = elig[~drop.reindex(elig).fillna(False)]
            elig = a.loc[elig].nlargest(500).index.tolist()
            if len(elig) < 50:
                risk_on = False
            else:
                m = mom.loc[Tt, elig].dropna()
                r12 = ret12m.loc[Tt, elig].dropna()
                common = m.index.intersection(r12.index)
                if len(common) >= 50:
                    pct = m.loc[common].rank(pct=True)
                    leaders = pct[(pct > LEADER_PCT) & (r12.loc[common] > 0)].index
                    breadth = len(leaders) / len(common)
                    qqq_ok = etf["QQQ"].loc[Tt] > qqq_sma.loc[Tt] and qqq_mom.loc[Tt] > 0
                    risk_on = (breadth > BREADTH_MIN) and bool(qqq_ok)
                else:
                    risk_on = False
            # --- Defensive pick (labeled): highest 63d momentum
            dm = def_mom.loc[T].dropna()
            def_pick = dm.idxmax() if len(dm) else "SHY"
            def_picks[Tt] = def_pick  # keyed by trading day (stop lookup)
            # --- Set monthly weights
            if risk_on:
                B.loc[Tt, "TQQQ"] = 0.5
                B.loc[Tt, "TECL"] = 0.5
            else:
                B.loc[Tt, def_pick] = 1.0

        # Expand to daily; apply the 8% trailing stop day-by-day.
        tdates = pd.DatetimeIndex(tdates)
        Bm = B.loc[tdates]
        Bd = Bm.reindex(idx, method="ffill").fillna(0.0)
        Xg = pd.concat([closes, etf], axis=1).pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[idx]
        if self.use_stop:
            # Walk forward: track peak since risk-on entry; stop -> defensive.
            # Execution is T+1, exactly as in the nostop branch and as
            # docstring (e) states (B.shift(1)): weights decided at a
            # month-end close earn returns from the NEXT trading day,
            # and a stop tripped at a close likewise takes effect the
            # next day. (Recalibration fix, 2026-10-22: this branch
            # previously applied new month-end weights to the rebalance
            # day's own return -- a one-day look-ahead the nostop branch
            # did not have.)
            port = pd.Series(0.0, index=idx)
            w = Bd.iloc[0].copy()
            in_risk = w[["TQQQ", "TECL"]].sum() > 0
            peak_eq = 1.0
            eq = 1.0
            stop_pick = "SHY"
            pending = None  # (weights, is_risk, def_pick) for next day
            for i, t in enumerate(idx):
                if pending is not None:
                    w, in_risk, stop_pick = pending
                    peak_eq = eq
                    pending = None
                r = float((w * (Xg.loc[t] - 1.0)).sum())
                eq *= 1.0 + r
                port.iloc[i] = r
                if in_risk:
                    peak_eq = max(peak_eq, eq)
                    if eq < peak_eq * (1.0 - STOP):
                        # stop touched -> defensive until next rebalance
                        w = pd.Series(0.0, index=Bd.columns)
                        w[stop_pick] = 1.0
                        in_risk = False
                if t in Bm.index and Bm.loc[t].abs().sum() > 0:
                    nw = Bm.loc[t].copy()
                    pending = (nw, bool(nw[["TQQQ", "TECL"]].sum() > 0), def_picks.get(t, "SHY"))
            equity = (1.0 + port).cumprod()
        else:
            port = (Bd.shift(1) * (Xg - 1.0)).sum(axis=1)
            equity = (1.0 + port.fillna(0.0)).cumprod()
        first = rdates[0]
        return FinLabMomBreadthResults(
            B=Bd.loc[Bd.index >= first], X=Xg.loc[Xg.index >= first], equity=equity.loc[equity.index >= first]
        )


__all__ = ["FinLabMomBreadth", "FINLABMB_MODE_REGISTRY", "FinLabMomBreadthResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in FINLABMB_MODE_REGISTRY:
        _smoke_algo = FinLabMomBreadth.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})", flush=True)
    print("article 2016-06->2026-06: 35.1% / 1.46 / -21.1%; OOS 2022+: 47.3% / 1.95 / -13.9%")
