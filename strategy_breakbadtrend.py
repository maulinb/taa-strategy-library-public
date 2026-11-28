#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BREAKING BAD TRENDS — Goulding, Harvey & Mazzoleni (2023), Financial
Analysts Journal 80(1), 84-98. DOI: 10.1080/0015198X.2023.2270084.
Open-access PDF: https://people.duke.edu/~charvey/Research/Published_Papers/P167_Breaking_bad_trends.pdf

Rules (verified spec, summarized in own words):
  1. Universe: 43 futures (11 equity indices, 8 bonds, 24 commodities).
     Our ETF proxies, equal-weighted within each of the paper's 3 asset
     classes, equal weight across classes: equities {SPY, EFA}, bonds
     {TLT, IEF}, commodities {GLD, DBC}.
  2. Signals on monthly EXCESS returns. At month-end t:
       slow_t = mean of excess returns of months t-11..t   (kSLOW = 12)
       fast_t = mean of excess returns of months t-1..t    (kFAST = 2)
     State s_t: Bull      if slow >= 0 and fast >= 0
                Correction if slow >= 0 and fast <  0   <- turning point
                Bear       if slow <  0 and fast <  0
                Rebound    if slow <  0 and fast >= 0   <- turning point
     A turning point = sign(slow) != sign(fast). State is observable at
     the beginning of month t+1 and the position is held through it.
  3. Static 12m trend (mode trend_plain): position +1 if slow >= 0 else -1.
  4. Dynamic trend (mode breakbadtrend): blend slow/fast by state —
       Bull:      +1
       Bear:      -1
       Correction: (1 - aCo) * r_SLOW + aCo * r_FAST   -> dir 1 - 2*aCo
       Rebound:    (1 - aRe) * r_SLOW + aRe * r_FAST   -> dir 2*aRe - 1
     where r_SLOW / r_FAST are the signed strategy returns.
  5. Mixing params (paper Appendix C, Eqs 8-10), per asset, ex ante:
       aCo = 1/2 * (1 - AVG[r|Co] / (C * AVG[r^2|Co]))
       aRe = 1/2 * (1 + AVG[r|Re] / (C * AVG[r^2|Re]))
       C   = (FREQ[Bu]/FREQ[Bu|Be]) * AVG[r|Bu]/AVG[r^2|Bu|Be]
           - (FREQ[Be]/FREQ[Bu|Be]) * AVG[r|Be]/AVG[r^2|Bu|Be]
     AVG[r|s] = mean asset excess return in past months whose state was s
     (state observed the prior month-end). Estimated inception-to-date,
     refreshed every 30 months; clipped to [0,1]; requires >= 12 months
     of history in EACH phase (Co and Re) per asset, else the asset is
     excluded that month. If C <= 0, fall back to 0.5 (no-information).
  6. Signals computed at month-end apply to the following month
     (no lookahead; Convention A).

Modes:
  breakbadtrend — dynamic state-blended trend (the paper's repair).
  trend_plain   — static 12m time-series momentum (baseline).

Created Oct 13 2026.

TIMING: run_daily_direct() returns signal-date weights: B_d.loc[t] is the
target decided at close t. Apply B.shift(1) before daily returns (the
runner does); AlgoResult equity read standalone is not timing-safe.

SOURCE:
  - Paper: Christian L. Goulding, Campbell R. Harvey & Michele G.
    Mazzoleni, "Breaking Bad Trends", Financial Analysts Journal
    80(1), 84-98 (2023). DOI: 10.1080/0015198X.2023.2270084.
    Open-access PDF (read Oct 13 2026, incl. Appendix C mixing equations
    and Table E.1 statistics).
  - Status: VERIFIED SPEC — kSLOW=12/kFAST=2, four-state definition,
    dynamic blend rule, and mixing-parameter equations taken from the
    paper. Marked "verified spec / labeled reconstruction" only for:
    (a) ETF proxies for the 43 futures (A1), (b) our evaluation window
    (A2), (c) the 30-month refresh cadence kept but our warmup is
    shorter (A3).
  - What we implemented: exact four-state machinery and Appendix C
    mixing estimation on 6 ETF proxies across the paper's 3 asset
    classes, equal weight within class / equal across classes.
  - Deviations: ETF proxies (A1); evaluation starts when data/mixing
    allow (A2); French RF daily for the excess-return basis (same
    family as the paper's T-bill excess).
  - Validation: paper's multi-asset results (43 futures, 1990-2022,
    unscaled): Dynamic Sharpe 0.80 / avg excess 4.7% / worst DD -13.2%
    vs Static-12m Sharpe 0.64 / avg excess 4.2% / worst DD -18.8%;
    post-GFC expansion 2009-2019 (10%-vol scaled): dynamic +3.4% vs
    static +0.3% avg annual return. Our ETF-proxy replication is
    directional-only (different universe, shorter window) — compare
    the DYNAMIC-vs-STATIC GAP, not levels.

ALGORITHM INTUITION:
  A 12m trend signal is a stale photograph after a trend breaks: it
  keeps prescribing the OLD direction. A 2m signal is fresher but
  noisier. When slow and fast agree (bull/bear), the trend is intact —
  follow the slow signal. When they disagree (correction/rebound), the
  market is at a turning point — blend the two, with the blend ratio
  learned from how this asset actually behaved after past turning
  points. Shrinks to 50/50 when history is uninformative.

WHEN IT WORKS:
  Turning-point-heavy regimes (post-GFC 2009-2019 in the paper): the
  dynamic blend harvests returns after corrections/rebounds that static
  12m trend gives back. Any market where fast/slow disagreement
  predicts the next month's direction per-asset.

WHEN IT DOESN'T:
  Clean sustained trends with rare turning points: mixing estimates add
  noise and the dynamic blend underperforms pure slow trend (both legs
  occasionally offset, turnover is higher: paper reports 399% vs 229%
  annualized turnover for dynamic vs static).

PAPER-UNIQUE ITEMS:
  - Four observable market states from slow/fast signal agreement —
    not a vol filter, not an MA-distance rule: disagreement IS the
    turning-point detector.
  - State-dependent mixing weights estimated ex ante per asset with
    shrinkage to the 0.5 no-information position; refreshed every
    30 months on inception-to-date data.
  - kFAST = 2 months (not 1): "approximates the information in the
    short lookback windows of 1 and 3 months" (paper §5).
  - Equal weight within asset class, equal across classes — NOT
    inverse-vol weighting.

DRAWDOWN ANATOMY (paper, 43 futures, 1990-2022, unscaled):
  - Static 12m: worst drawdown -18.8%; dynamic: -13.2%. The dynamic
    blend's turning-point harvesting specifically cushions the
    whipsaw drawdowns that hit static trend (e.g. 2015-2019 trend
    deterioration, SG Trend Index -20%+ over Apr 2015-Jan 2019).
  - COVID 2020: dynamic -4.9% vs static 12m -8.5% for the year.
  - This implementation (ETF proxies): no measured episodes yet
    [needs review — run the full library backtest].

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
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
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EFA", "GLD", "IEF", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": [],
}

RF_PATH = ensure_cache("french_rf_daily.parquet")


# ============================================================
# BREAKING-BAD-TRENDS MODE REGISTRY
# ============================================================
BREAKBADTREND_MODE_REGISTRY = {
    "breakbadtrend": {
        "label": "Breaking Bad Trends (dynamic 12m/2m state blend)",
        "tickers": {
            "equities": ["SPY", "EFA"],
            "bonds": ["TLT", "IEF"],
            "commodities": ["GLD", "DBC"],
        },
        "k_slow": 12,  # paper: SLOW lookback months
        "k_fast": 2,  # paper: FAST lookback months
        "mix_refresh_months": 30,  # paper: refresh mixing estimates
        "mix_min_phase_months": 12,  # paper: min history per phase
        "dynamic": True,
    },
    "trend_plain": {
        "label": "Static 12m time-series momentum (baseline)",
        "tickers": {
            "equities": ["SPY", "EFA"],
            "bonds": ["TLT", "IEF"],
            "commodities": ["GLD", "DBC"],
        },
        "k_slow": 12,
        "k_fast": 2,
        "mix_refresh_months": 30,
        "mix_min_phase_months": 12,
        "dynamic": False,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BreakBadTrend": ["breakbadtrend", "trend_plain"]}

# ASSUMPTIONS (ours — everything else is the paper's spec):
#  A1: 6 ETF proxies for the paper's 43 futures, grouped into the paper's
#      3 asset classes (equities/bonds/commodities), equal weight within
#      class and equal across classes — exactly the paper's weighting.
#  A2: Evaluation window = whenever ETF data + mixing estimates allow
#      (vs paper's 1990-2022 futures). Compare dynamic-vs-static gap only.
#  A3: Excess returns via French daily RF (compounded to monthly), the
#      same T-bill-excess family as the paper.
#  A4: Zero signal -> treated as nonnegative (bull/rebound side), per the
#      paper's >= 0 convention.


# ============================================================
# BREAKING BAD TRENDS
# ============================================================
class BreakBadTrend(Algo):
    """Goulding-Harvey-Mazzoleni (2023) four-state dynamic trend following:
    blend slow (12m) and fast (2m) TS momentum by observed market state,
    with ex-ante mixing weights learned after turning points."""

    PRICE_TYPE = "absolute"

    STATES = ("bull", "correction", "bear", "rebound")

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BreakBadTrend":
        key = mode.lower()
        if key not in BREAKBADTREND_MODE_REGISTRY:
            raise ValueError(f"Unknown BreakBadTrend registry mode: {mode}")
        cfg = BREAKBADTREND_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = cfg.pop("tickers")
        return BreakBadTrend(
            classes=kwargs.pop("classes", tickers),
            k_slow=kwargs.pop("k_slow", cfg["k_slow"]),
            k_fast=kwargs.pop("k_fast", cfg["k_fast"]),
            mix_refresh_months=kwargs.pop("mix_refresh_months", cfg["mix_refresh_months"]),
            mix_min_phase_months=kwargs.pop("mix_min_phase_months", cfg["mix_min_phase_months"]),
            dynamic=kwargs.pop("dynamic", cfg["dynamic"]),
            mode=key,
            name=label,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        classes,
        k_slow=12,
        k_fast=2,
        mix_refresh_months=30,
        mix_min_phase_months=12,
        dynamic=True,
        mode="breakbadtrend",
        name="BreakBadTrend",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=k_slow + 1, **kwargs)
        self.config = config if config is not None else {}
        self.classes = {c: list(t) for c, t in classes.items()}
        self.assets = sorted({t for ts in self.classes.values() for t in ts})
        self.k_slow = int(k_slow)
        self.k_fast = int(k_fast)
        self.mix_refresh_months = int(mix_refresh_months)
        self.mix_min_phase_months = int(mix_min_phase_months)
        self.dynamic = bool(dynamic)
        self.mode = mode
        self.name = name
        self._start_date = None
        self._mixing = None  # diagnostic: last mixing estimates

    def required_tickers(self):
        return list(self.assets)

    # --------------------------------------------------------
    # Monthly excess returns (French RF compounded to month-end)
    # --------------------------------------------------------
    def _monthly_excess(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = prices_daily[self.assets]
        prices_m = (
            px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).sort_index()
        )
        rets_m = prices_m.pct_change(fill_method=None)

        rf_d = pd.read_parquet(RF_PATH)["RF"] / 100.0  # daily decimal
        rf_d = rf_d[(rf_d.index >= px.index[0]) & (rf_d.index <= px.index[-1])]
        rf_m = (1.0 + rf_d).groupby(rf_d.index.to_period("M")).prod() - 1.0
        # Align on Period[M], NOT to_timestamp("M"): rets_m.index is
        # trading-day month-ends — timestamp alignment silently left
        # 100/346 months (28.9%) with RF=0. (The groupby already yields
        # a PeriodIndex, so no conversion is needed.)
        rf_m = rf_m.reindex(rets_m.index.to_period("M")).fillna(0.0)
        rf_m.index = rets_m.index

        return rets_m.sub(rf_m, axis=0)

    # --------------------------------------------------------
    # Signals + states at each month-end t (use months <= t only)
    # --------------------------------------------------------
    def _signals_states(self, exc_m: pd.DataFrame):
        slow = exc_m.rolling(self.k_slow).mean()
        fast = exc_m.rolling(self.k_fast).mean()

        slow_s = np.sign(slow).replace(0.0, 1.0)  # A4
        fast_s = np.sign(fast).replace(0.0, 1.0)

        states = pd.DataFrame(index=exc_m.index, columns=self.assets, dtype=object)
        bull = (slow_s >= 0) & (fast_s >= 0)
        corr = (slow_s >= 0) & (fast_s < 0)
        bear = (slow_s < 0) & (fast_s < 0)
        reb = (slow_s < 0) & (fast_s >= 0)
        states[bull] = "bull"
        states[corr] = "correction"
        states[bear] = "bear"
        states[reb] = "rebound"
        return slow_s, fast_s, states

    # --------------------------------------------------------
    # Appendix C mixing estimation, ex ante through month t
    # --------------------------------------------------------
    def _mixing_params(self, exc_m: pd.DataFrame, states: pd.DataFrame, t: pd.Timestamp):
        """Estimate (aCo, aRe) per asset using months m <= t, where the
        state of month m is states.loc[m - 1 month] (observed prior)."""
        idx = exc_m.index
        tpos = idx.get_loc(t)
        if tpos < 1:
            return {}
        # state prevailing during month m = signal at end of month m-1
        state_during = states.shift(1).iloc[1 : tpos + 1]
        rets = exc_m.iloc[1 : tpos + 1]

        out = {}
        for a in self.assets:
            r = rets[a].dropna()
            s = state_during[a].reindex(r.index)
            ok = s.notna()
            r, s = r[ok], s[ok]
            n_co = int((s == "correction").sum())
            n_re = int((s == "rebound").sum())
            if n_co < self.mix_min_phase_months or n_re < self.mix_min_phase_months:
                continue  # paper: exclude asset this month

            def avg(sub_r):
                return sub_r.mean()

            def avg2(sub_r):
                return (sub_r**2).mean()

            r_bu, r_be = r[s == "bull"], r[s == "bear"]
            n_bube = len(r_bu) + len(r_be)
            if n_bube == 0:
                continue
            r_bube = pd.concat([r_bu, r_be])
            r2_bube = avg2(r_bube)
            if not np.isfinite(r2_bube) or r2_bube <= 0:
                out[a] = (0.5, 0.5)
                continue
            c = (len(r_bu) / n_bube) * (avg(r_bu) / r2_bube) - (len(r_be) / n_bube) * (avg(r_be) / r2_bube)
            if not np.isfinite(c) or c <= 1e-12:
                out[a] = (0.5, 0.5)  # no-information fallback
                continue
            r_co, r_re = r[s == "correction"], r[s == "rebound"]
            a_co = 0.5 * (1.0 - avg(r_co) / (c * avg2(r_co)))
            a_re = 0.5 * (1.0 + avg(r_re) / (c * avg2(r_re)))
            a_co = float(np.clip(a_co, 0.0, 1.0)) if np.isfinite(a_co) else 0.5
            a_re = float(np.clip(a_re, 0.0, 1.0)) if np.isfinite(a_re) else 0.5
            out[a] = (a_co, a_re)
        return out

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (signal at month-end t -> position for month t+1)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        exc_m = self._monthly_excess(prices_daily)
        slow_s, fast_s, states = self._signals_states(exc_m)
        idx = exc_m.index

        W = pd.DataFrame(0.0, index=idx, columns=self.assets)
        n_class = len(self.classes)
        mix_cache = {}
        last_est_pos = None

        for tpos, t in enumerate(idx):
            srow = states.loc[t].dropna()
            if len(srow) == 0:
                continue
            # refresh mixing estimates every mix_refresh_months (paper)
            if self.dynamic and (last_est_pos is None or (tpos - last_est_pos) >= self.mix_refresh_months):
                mix_cache = self._mixing_params(exc_m, states, t)
                last_est_pos = tpos
                self._mixing = dict(mix_cache)

            row = pd.Series(0.0, index=self.assets)
            for _cls, tickers in self.classes.items():
                avail = [a for a in tickers if a in srow.index]
                if self.dynamic:
                    avail = [a for a in avail if a in mix_cache]
                if not avail:
                    continue
                w_cls = 1.0 / n_class / len(avail)
                for a in avail:
                    st = srow[a]
                    if not self.dynamic:
                        d = 1.0 if slow_s.loc[t, a] >= 0 else -1.0
                    elif st == "bull":
                        d = 1.0
                    elif st == "bear":
                        d = -1.0
                    elif st == "correction":
                        d = 1.0 - 2.0 * mix_cache[a][0]
                    else:  # rebound
                        d = 2.0 * mix_cache[a][1] - 1.0
                    row[a] = w_cls * d
            W.loc[t] = row
        return W

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        exc_m = self._monthly_excess(prices_daily)
        slow_s, fast_s, states = self._signals_states(exc_m)
        idx = exc_m.index
        if not self.dynamic:
            valid = states.notna().all(axis=1)
        else:
            valid = pd.Series(False, index=idx)
            for _tpos, t in enumerate(idx):
                mix = self._mixing_params(exc_m, states, t)
                # need at least one included asset per class
                ok = all(any(a in mix for a in tickers) for tickers in self.classes.values())
                if ok:
                    valid.loc[t] = True
                    break  # first valid month; refresh cadence handled in weights
            # extend: valid from first valid month onward where computable
            first = valid.idxmax()
            valid = idx >= first
            valid = pd.Series(valid, index=idx)
        if not valid.any():
            raise ValueError("Insufficient history for BreakBadTrend signals.")
        return valid.idxmax()

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        # Runner convention: rets = B.shift(1) * (X - 1); B[d] = weights
        # DECIDED at close d; ffill carries each month-end signal forward.
        px = prices_daily[self.assets].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.assets)

        # gross-leverage guard (long/short allowed)
        gross = B_d.abs().sum(axis=1)
        if (gross > 1.0 + 1e-9).any():
            bad = gross[gross > 1.0 + 1e-9].index[0]
            raise RuntimeError(f"BreakBadTrend gross leverage {gross.loc[bad]:.3f} > 1 at {bad}.")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


__all__ = ["BreakBadTrend", "BREAKBADTREND_MODE_REGISTRY"]


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["breakbadtrend", "trend_plain"]:
        cfg = BREAKBADTREND_MODE_REGISTRY[mode]
        tickers = sorted({t for ts in cfg["tickers"].values() for t in ts})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="1998-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        prices = prices[prices.index.dayofweek < 5]  # weekday filter

        algo = BreakBadTrend.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {stats['Start']} -> {stats['End']} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        print(f"First allocation: {algo._start_date.date()}")
        if algo._mixing:
            print("Last mixing estimates (aCo, aRe):")
            for a, (co, re) in sorted(algo._mixing.items()):
                print(f"  {a}: aCo={co:.3f} aRe={re:.3f}")


if __name__ == "__main__":
    main()
