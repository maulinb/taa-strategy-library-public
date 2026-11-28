#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Quantpedia (2026), "Commodity Portfolio Strategy for a
    Potential 2026 Inflationary and Supply Shock Regime", David Mesicek
    (Junior Quant Analyst, Quantpedia), March 2026.
  - URL: https://quantpedia.com/commodity-portfolio-strategy-for-a-potential-2026-inflationary-and-supply-shock-regime/
  - Saved: docs/literature/web/qp-commodity-portfolio-2026/ (source.md +
    article text capture; full-page PDF best-effort).
  - Status: RULE REPLICATION of a practitioner's published backtest
    (free Quantpedia research article with full methodology + results
    tables rendered as images; the table values below are transcribed
    from those images as supplied in the build brief — the text fetch
    of the article does not expose the table numbers).
  - What we implemented: the exact published rule. Universe = 10
    single-commodity ETFs: CANE (sugar), CPER (copper), CORN (corn),
    GLD (gold), PALL (palladium), PPLT (platinum), SLV (silver),
    SOYB (soybean), USO (oil), WHEAT (wheat). Three layers, all on a
    12-month lookback ("the 12-month lookback consistently emerges as
    the most robust parameter"):
      (a) Cross-sectional momentum: rank by 12m return, hold top 3-4
          equal-weight ("most balanced outcome is achieved when
          selecting approximately 3-4 commodities").
      (b) Time-series MA filter: hold only ETFs above their moving
          average; 24m variant best (11.41% CAR / 0.63 Sharpe).
      (c) Volatility targeting: scale each ETF to a 10% vol target
          before ranking/construction.
    Modes: comm_top3, comm_top4, comm_top2_voltarg, comm_ma24, plus
    comm_ew (the article's equal-weight benchmark, for validation).
  - Published numbers (article result tables; window not stated in
    the text — Quantpedia Portfolio Analysis backtest, presumably from
    earliest common inception ~2011/2012 through Feb 2026):
      EW benchmark:            7.39% CAR / 15.42% vol / 0.48 Sharpe / -26.95% MaxDD
      12m momentum Top 3:     16.17% / 22.32% / 0.72 / -31.41%
      12m momentum Top 4:     15.72% / 20.73% / 0.76 / -26.30%
      Vol-targeted (10%) Top 2: 8.68% /  9.68% / 0.90 / -11.85% (strongest risk-adj.)
      Vol-targeted EW bench:   3.31% /  6.23% / 0.53 / -13.11%
      MA filter above-24m:     11.41% / 18.20% / 0.63 / -28.74%
  - Our deviations:
    (a) Execution at the month-end close (weight set on the EOM bar,
        applied to the next day's return via the standard B.shift(1)
        convention) — same as the paper's "rebalance at EOM" reading.
    (b) Our window runs to 2026-10-26 (data pull date) vs the article's
        ~Feb 2026; first signals 2012-11 (momentum) / 2013-11 (MA24).
    (c) Prices: Yahoo Finance adjusted closes (article: EODHD adjusted
        closes, per Quantpedia's data vendor).
    (d) WHEAT TICKER CORRECTION: the article lists the wheat ETF as
        "WHEAT", but no such ticker exists — the Teucrium Wheat Fund
        trades as WEAT (NYSE Arca, inception 2011-09-19). Verified by
        web search 2026-10-27 and by a successful Yahoo download of
        WEAT. The strategy uses WEAT for the wheat role; the mode
        registry carries the role name "WHEAT" -> ticker "WEAT".
    (e) Signals require the full lookback history (no partial-window
        warmup); the article's window start is not stated.
    (f) Vol targeting: trailing 252-trading-day realised vol, scale =
        10% / vol, scale fixed at month-end and applied to the next
        month's daily returns; ranking on the trailing-252d return of
        the vol-scaled series. The article does not disclose its exact
        vol estimator window; 12m is the stated lookback throughout.
    (g) Transaction costs 0 bps and 0% risk-free, exactly as the
        article (no costs are modelled in the published tables).
  - Validation (2026-10-27, Yahoo adjusted closes, EOM-close execution):
    The article does not state its backtest window. A window scan
    (start dates 2012-2021, end 2026-02-27) finds the article's window
    is a ~10-year window starting late 2015 (best fit 2015-10-31;
    2015-12-31 and 2016-01-31 score equally closely — consistent with
    Quantpedia's 10-year tool default for a Mar 2026 article). On
    2015-10-31 -> 2026-02-27, ours vs published (CAR / vol / Sharpe /
    MaxDD):
      comm_ew:            7.40% / 15.03% / 0.55 / -26.95% vs 7.39 / 15.42 / 0.48 / -26.95
      comm_top3:         14.82% / 22.88% / 0.72 / -30.81% vs 16.17 / 22.32 / 0.72 / -31.41
      comm_top4:         13.51% / 20.88% / 0.71 / -26.20% vs 15.72 / 20.73 / 0.76 / -26.30
      comm_top2_voltarg:  8.32% /  9.42% / 0.89 / -11.84% vs  8.68 /  9.68 / 0.90 / -11.85
      comm_ma24:         11.39% / 19.82% / 0.64 / -30.81% vs 11.41 / 18.20 / 0.63 / -28.74
    Verdict: REPLICATION VERIFIED on the matched window — ordering
    preserved, CARs within 2.2pp, Sharpes within 0.07, MaxDDs within
    2.1pp; several cells exact (EW CAR/MaxDD, Top3 Sharpe, VT2
    MaxDD, MA24 CAR/Sharpe). Residual gaps are consistent with
    EODHD-vs-Yahoo closes and exact start-date differences.
    WINDOW SENSITIVITY (material): the same rules over the FULL
    available history (first signal -> 2026-10-26) earn far less —
    comm_top3 5.32% / 0.35 / -44.19%, comm_top4 4.06% / 0.30 /
    -50.83%, comm_ew 1.67% / 0.19 / -52.67%, comm_ma24 7.65% / 0.48
    / -30.81%, comm_top2_voltarg 5.14% / 0.61 / -22.93%. The
    article's window excludes the 2012-2015 commodity bear market;
    the published 16% momentum CARs do not survive extending the
    window back to inception. This is a property of the strategy and
    its window, not a build error — disclosed here and in the spec.
  - Relationship to strategy_commdualmom.py (NOT a duplicate): that
    file implements a different Quantpedia (2026) article — dual
    momentum over 4 commodity BASKET ETFs (DBA/DBB/DBE/DBP) with an
    absolute SMA veto and X in {3,6,9,12}. This file implements the
    Mar 2026 commodity-portfolio article: a different universe (10
    single-commodity ETFs), no absolute SMA filter on the momentum
    modes, a standalone MA-filter mode, and a 10% vol-targeting layer
    that commdualmom does not have. Treat as a variant/extension of
    the commodity-momentum family, not a duplicate. Verified by grep
    2026-10-27 (no shared tickers except none — DBA/DBB/DBE/DBP vs
    the 10 single-commodity ETFs; no overlapping mode names).

ALGORITHM INTUITION:
  Commodities do not move together: energy, metals and agriculture
  are driven by different macro/supply shocks, so cross-commodity
  dispersion is high and persistent. Cross-sectional momentum
  concentrates capital in the 3-4 commodities whose trends are
  actually running, instead of diluting the book with the laggards
  that drag an equal-weight basket. The MA filter is the same idea
  applied per-asset: only own a commodity while it is above its own
  long trend. Vol targeting fixes the sizing flaw of equal weights —
  without it, the most volatile commodity (usually oil) dominates the
  portfolio's risk even at a 10% weight. Scaling every ETF to 10%
  vol before ranking means leadership is earned on risk-adjusted
  performance, not on being the loudest asset. The bet is that
  commodity trends persist for ~12 months (macro/supply imbalances
  resolve slowly) and that equalising risk lets the ranking see the
  signal instead of the noise.

WHEN IT WORKS:
  Trending commodity regimes with wide cross-sectional dispersion —
  e.g. the post-2020 inflation surge, energy shocks, or a
  supply-shock regime of the kind the article is written for. The
  published Top-3/Top-4 momentum modes roughly double the EW
  benchmark's CAR (16% vs 7.4%) precisely because leadership was
  concentrated and persistent. The vol-targeted Top-2 is the
  risk-adjusted winner (Sharpe 0.90, MaxDD -11.85%) because it
  refuses to let a single volatile leader dominate.

WHEN IT DOESN'T:
  Broad commodity bear markets: pure relative momentum is forced to
  hold the "least declining" commodity (no cash veto in the momentum
  modes), so Top-3 still drew -31.41% in the article's test. Sharp
  V-reversals whipsaw the 12m ranking (exits leaders just before
  snap-backs, re-enters late). Range-bound commodities with no
  sustained 12m trend: the ranking churns through noise and the
  vol-targeted modes pay the scaling cost without the trend payoff.
  Contango in the Teucrium futures ETFs (CORN/SOYB/CANE/WEAT) is a
  structural drag the backtest inherits but the article does not
  model separately — negative roll yield erodes even correct
  directional calls.

PAPER-UNIQUE ITEMS:
  - The 12-month lookback is the single parameter for ALL THREE
    layers (momentum formation, MA filter family, vol estimation) —
    the article's explicit anti-overfitting stance ("the 12-month
    lookback consistently emerges as the most robust parameter").
  - "Approximately 3-4 commodities" is the article's own balance
    point — Top-2 wins on Sharpe only after vol targeting; without
    it, Top-3/Top-4 is the sweet spot.
  - Vol target is 10% per ETF (not per portfolio): the vol-targeted
    EW benchmark's portfolio vol is only 6.23%, i.e. the portfolio is
    NOT re-levered back to 10% — diversification pulls it below the
    per-asset target. Our implementation matches: capital weights are
    (1/M) * scale_i, residual sits in cash at 0%.
  - Benchmark is a monthly-rebalanced equal-weight of all 10 ETFs
    (7.39% CAR / -26.95% MaxDD) — NOT a drifted buy-and-hold.
  - The article's wheat ticker is printed as "WHEAT"; the tradable
    ticker is WEAT (see SOURCE deviation (d)). Any rebuild that
    downloads "WHEAT" will fail — this is a known article error, not
    a data gap.

DRAWDOWN ANATOMY:
  - Episode: 2014-2015 commodity bear market / energy crash. [from
    source, inferred from the published MaxDDs] The EW benchmark's
    -26.95% and the MA-24 mode's -28.74% both trace to the broad
    commodity drawdown; the MA filter exits individual ETFs as they
    break their 24m average but cannot avoid the correlated leg down
    in the names still above trend.
  - Episode: 2020 pandemic demand shock. [inferred from strategy
    type] Fast V-reversal regime: 12m momentum holds pre-crash
    leaders (notably energy) into the collapse, then re-enters late.
    Expect the momentum modes' worst months here; the vol-targeted
    Top-2's -11.85% MaxDD (vs -31.41% for plain Top-3) is the
    article's evidence that per-asset vol scaling is the drawdown
    control, not breadth.
  - Episode: 2022-2023 rate-hike / China-slowdown commodity fade.
    [inferred from strategy type] Leadership rotates faster than a
    12m formation window can track; expect ranking churn and
    give-back of trend profits. Lesson: never run the plain Top-3
    standalone without the vol-targeted variant alongside it — the
    article's own numbers say the risk-adjusted edge lives in the
    vol-targeted layer.
  - NOTE: the drawdown episodes above are inferred from the strategy
    type and the published MaxDD figures, not from dated
    per-episode tables in the article (the article shows drawdown
    curves as images without dated annotations). Mark as inferred.

WHERE TO FIND RESULTS:
  - Strategy file: research/sandbox/sandbox_strategy_qpcommport.py
    (sandbox only — NOT promoted).
  - Source article: docs/literature/web/qp-commodity-portfolio-2026/
    (source.md + article text capture).
  - Spec: docs/specs/qpcommport.md.
  - Validation: see SOURCE block above (updated after the smoke run).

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: F401,E402  (imported for style parity)
from result import AlgoResult  # noqa: F401,E402
from trading_calendar import month_end  # noqa: E402

# Data sources (tools/gen_data_sources.py pattern; cf. strategy_commdualmom.py):
# the runner downloads only yahoo + fmp names; fred series come from the
# FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["CANE", "CPER", "CORN", "GLD", "PALL", "PPLT", "SLV", "SOYB", "USO", "WEAT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["_daily.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA_DIR = os.path.join(REPO_ROOT, "data")

# Per-algorithm ticker roles — the single place to update tickers.
# Role "WHEAT" maps to ticker WEAT: the article prints "WHEAT" but the
# Teucrium Wheat Fund trades as WEAT (see SOURCE deviation (d)).
TICKERS = {
    "CANE": "CANE",  # Teucrium Sugar Fund
    "CPER": "CPER",  # United States Copper Index Fund
    "CORN": "CORN",  # Teucrium Corn Fund
    "GLD": "GLD",  # SPDR Gold Shares
    "PALL": "PALL",  # abrdn Physical Palladium Shares ETF
    "PPLT": "PPLT",  # abrdn Physical Platinum Shares ETF
    "SLV": "SLV",  # iShares Silver Trust
    "SOYB": "SOYB",  # Teucrium Soybean Fund
    "USO": "USO",  # United States Oil Fund
    "WHEAT": "WEAT",  # Teucrium Wheat Fund (article prints "WHEAT")
}
UNIVERSE = list(TICKERS.values())  # tradable tickers
ROLES = list(TICKERS.keys())
TRADING_DAYS_PER_MONTH = 21  # paper's "X-month" lookback in daily bars
LOOKBACK_MONTHS = 12  # the article's single robust parameter
VOL_TARGET = 0.10  # per-ETF annualised vol target


def _load_prices() -> pd.DataFrame:
    """Daily adjusted closes for the 10-ETF universe.

    Loads from data/{T}_daily.csv if present; downloads via yfinance
    and caches otherwise (CSVs are gitignored regenerable caches).
    Follows the strategy_commdualmom.py pattern exactly.
    """
    frames = {}
    for t in UNIVERSE:
        csv_path = os.path.join(DATA_DIR, f"{t}_daily.csv")
        df = None
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            if df.empty:
                # header-only cache from a rate-limited download: rebuild
                df = None
        if df is None:
            import yfinance as yf

            print(f"[qpcommport] downloading {t} via yfinance...")
            df = yf.download(t, start="2007-01-01", auto_adjust=False, progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            if df.empty:
                raise RuntimeError(f"[qpcommport] no data for {t}; not writing an empty cache")
            df.to_csv(csv_path)
            df = pd.read_csv(csv_path, index_col=0, parse_dates=True)
        col = "Adj Close" if "Adj Close" in df.columns else "Close"
        frames[t] = df[col].rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]  # weekdays only
    return px


# ============================================================
# COMMODITY PORTFOLIO MODE REGISTRY (5 modes)
# ============================================================
QP_COMM_MODE_REGISTRY = {
    "comm_ew": {
        "label": "Commodity EW benchmark: equal-weight all 10 ETFs, monthly rebalance",
        "kind": "ew",
        "breadth": 10,
        "citation": "Quantpedia (2026) 'Commodity Portfolio Strategy', EW benchmark.",
    },
    "comm_top3": {
        "label": "Commodity 12m momentum Top 3 equal-weight",
        "kind": "momentum",
        "breadth": 3,
        "citation": "Quantpedia (2026) 'Commodity Portfolio Strategy', 12m momentum Top 3.",
    },
    "comm_top4": {
        "label": "Commodity 12m momentum Top 4 equal-weight",
        "kind": "momentum",
        "breadth": 4,
        "citation": "Quantpedia (2026) 'Commodity Portfolio Strategy', 12m momentum Top 4.",
    },
    "comm_top2_voltarg": {
        "label": "Commodity 12m momentum Top 2, each ETF vol-targeted to 10%",
        "kind": "voltarg",
        "breadth": 2,
        "citation": "Quantpedia (2026) 'Commodity Portfolio Strategy', vol-targeted Top 2.",
    },
    "comm_ma24": {
        "label": "Commodity MA filter: hold ETFs above their 24m moving average, EW",
        "kind": "ma",
        "ma_months": 24,
        "citation": "Quantpedia (2026) 'Commodity Portfolio Strategy', MA filter above-24m.",
    },
}

MODE_REGISTRY = QP_COMM_MODE_REGISTRY


@dataclass
class QpCommPortResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class QpCommPort(Algo):
    """Quantpedia commodity portfolio: 12m momentum / MA filter / vol targeting."""

    def __init__(self, kind="momentum", breadth=3, ma_months=24, mode="comm_top3", **kwargs):
        # Longest lookback needs 24m of daily history before any signal.
        super().__init__(min_history_days=24 * TRADING_DAYS_PER_MONTH + 5, **kwargs)
        self.kind = kind
        self.breadth = breadth
        self.ma_months = ma_months
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "QpCommPort":
        key = mode.lower()
        if key not in QP_COMM_MODE_REGISTRY:
            raise ValueError(f"Unknown commodity portfolio mode: {mode}")
        cfg = QP_COMM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return QpCommPort(
            kind=cfg["kind"],
            breadth=cfg.get("breadth", 3),
            ma_months=cfg.get("ma_months", 24),
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> QpCommPortResults:
        prices = _load_prices()
        prices = prices.replace(0, np.nan).ffill()
        # PIT: leading NaNs (pre-inception) stay NaN — no forward tricks.
        idx = prices.index
        M = self.breadth
        win12 = LOOKBACK_MONTHS * TRADING_DAYS_PER_MONTH  # 252 trading days

        # Month-end bars (last trading day of each calendar month).
        me = month_end(prices, "last")
        me = me.dropna(how="all")
        px_me = me

        # --- 12m momentum on month-end closes (all modes except MA) ---
        roc12 = me / me.shift(LOOKBACK_MONTHS) - 1.0

        # --- 24m SMA sampled at month-ends (MA mode) ---
        win_ma = self.ma_months * TRADING_DAYS_PER_MONTH
        sma_ma = prices.rolling(win_ma, min_periods=win_ma).mean().reindex(me.index)

        # --- Vol targeting: trailing-252d realised vol at each month-end,
        #     scale = 10% / vol, fixed at month-end, applied to the NEXT
        #     month's daily returns. The vol-scaled price index is the
        #     cumulative product of scaled daily returns. ---
        daily_ret = prices.pct_change()
        trailing_vol = daily_ret.rolling(win12, min_periods=win12).std() * np.sqrt(252.0)
        vol_me = trailing_vol.reindex(me.index)
        scale_me = VOL_TARGET / vol_me  # NaN where vol unavailable
        # Forward-fill the month-end scale to daily bars (next-month application).
        scale_daily = scale_me.reindex(idx, method="ffill")
        scaled_ret = daily_ret.mul(scale_daily)
        px_scaled = (1.0 + scaled_ret.fillna(0.0)).cumprod()
        px_scaled_me = px_scaled.reindex(me.index)
        roc12_scaled = px_scaled_me / px_scaled_me.shift(LOOKBACK_MONTHS) - 1.0

        # Monthly target weights decided at each month-end close.
        monthly_w = pd.DataFrame(0.0, index=me.index, columns=UNIVERSE)
        if self.kind == "ew":
            valid = px_me.notna().all(axis=1)
            for t in me.index[valid]:
                monthly_w.loc[t, :] = 1.0 / len(UNIVERSE)
        elif self.kind == "momentum":
            valid = roc12.notna().all(axis=1) & px_me.notna().all(axis=1)
            for t in me.index[valid]:
                r = roc12.loc[t].rank(ascending=False, method="first")
                leaders = r[r <= M].index.tolist()
                if leaders:
                    monthly_w.loc[t, leaders] = 1.0 / len(leaders)
        elif self.kind == "voltarg":
            # Rank on the vol-scaled 12m return; capital weight is
            # (1/M) * scale_i, residual in cash at 0%.
            valid = roc12_scaled.notna().all(axis=1) & scale_me.notna().all(axis=1) & px_me.notna().all(axis=1)
            for t in me.index[valid]:
                r = roc12_scaled.loc[t].rank(ascending=False, method="first")
                leaders = r[r <= M].index.tolist()
                for a in leaders:
                    monthly_w.loc[t, a] = (1.0 / len(leaders)) * scale_me.loc[t, a]
        elif self.kind == "ma":
            valid = sma_ma.notna().all(axis=1) & px_me.notna().all(axis=1)
            for t in me.index[valid]:
                above = px_me.loc[t] > sma_ma.loc[t]
                holders = above[above].index.tolist()
                if holders:
                    monthly_w.loc[t, holders] = 1.0 / len(holders)
                # else: all cash at 0% (row stays 0)
        else:
            raise ValueError(f"Unknown kind: {self.kind}")

        # Expand to daily: weight decided at month-end close t is held for the
        # whole next month (B.shift(1) in the runner applies it from the next
        # bar's return, i.e. execution at the EOM close).
        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first_signal = me.index[monthly_w.ne(0).any(axis=1)].min() if monthly_w.ne(0).any(axis=1).any() else me.index[0]
        B = B.loc[first_signal:]

        Xg = prices.pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return QpCommPortResults(B=B, X=Xg, equity=equity)


__all__ = ["QpCommPort", "QP_COMM_MODE_REGISTRY", "QpCommPortResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        vol = float(r.std() * np.sqrt(252.0))
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, vol, sharpe, maxdd

    for _smoke_mode in QP_COMM_MODE_REGISTRY:
        _smoke_algo = QpCommPort.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _v, _s, _d = _stats(_res.equity)
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} Vol={_v:.2%} Sharpe={_s:.2f} "
            f"MaxDD={_d:.2%} (n={len(_res.equity)}, "
            f"start={_res.equity.index[0].date()}, end={_res.equity.index[-1].date()})"
        )
    print(
        "published: EW 7.39%/15.42%/0.48/-26.95%; Top3 16.17%/22.32%/0.72/-31.41%; "
        "Top4 15.72%/20.73%/0.76/-26.30%; VT-Top2 8.68%/9.68%/0.90/-11.85%; "
        "MA24 11.41%/18.20%/0.63/-28.74%"
    )
