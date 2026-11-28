#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Liu, Zhang, Zhang & Zhao (2025), "Dynamic Momentum Strategies:
    Return Dispersion and Predictability", SSRN 5287301, posted 13 Jun
    2025, 71 pages.
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5287301
    (Sourced via the Academic-A lane dossier; abstract + summaries.
    Exact timing rule needs the full paper — our scaler is labeled.)
  - Status: LABELED RECONSTRUCTION.
  - What we implemented (from the paper's abstract/dossier):
    * Each month, compute the interquartile range (IQR) of
      cross-sectional stock returns.
    * Elevated IQR signals recession-to-recovery transitions, i.e.
      momentum crash/reversal risk -> dynamically scale down or exit
      the momentum portfolio.
    * OOS-validated, 52 international markets, "substantially
      outperforming established predictors".
  - Our deviations / labeled choices:
    (a) IQR computed on 21-day cross-sectional returns, sampled at
        month-ends, across the 786-ticker panel.
    (b) Scaler (labeled step rule): IQR percentile vs its trailing
        60-month history — <=80th pct: 1.0x; 80-90th: 0.5x (scale down);
        >90th: 0.0x (exit to cash). The paper's exact threshold vs
        continuous-scaling choice is not in the abstract.
    (c) Base momentum: 12-1 LS deciles, dollar-neutral, monthly —
        the canonical test bed (paper: "the momentum portfolio").
        As coded, the formation return is me[t-1] / me[t-12] - 1 on
        month-end closes (see the spec, S5).
    (d) Execution at month-end close (B.shift(1)); 0 bps.
    (e) PIT bad-print filter (labeled): stocks with any |daily return| >
        50% in the trailing 252d are excluded from the momentum sort.
  - Validation: no headline numbers in the abstract — structural:
    (1) high-IQR months must coincide with worse base-momentum returns
    (the paper's predictability claim); (2) the timed variant must cut
    momentum-crash drawdowns vs the control.
  - Measured, SANDBOX build (786-ticker panel, 2016-01 -> 2026-10-09,
    0 bps, calendar month-end labels):
      iqrmom_ls (control)      3.39% / 0.31 / -24.47%
      iqrmom_ls_timed (IQR)    5.67% / 0.58 / -21.59%
    Check (1) PASSES directionally: control-book monthly return in
    high-IQR months (top quintile) 0.30% vs 0.41% normal — high
    dispersion predicts worse momentum, as claimed. Check (2) PASSES:
    timed variant +2.3pp CAGR, Sharpe nearly doubles (0.31->0.58),
    MaxDD improves (-24.47%->-21.59%). The timed book averages 0.74%/mo
    in high-IQR months vs 0.50% normal — the scaler sidesteps the bad
    months rather than predicting positive ones.
  - Verdict: VALIDATED (structural) — the IQR timing overlay is a
    genuine risk-adjusted improvement on 12-1 momentum.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_iqrmom.py to this root file.
    Promotion changes are plumbing only — no rule, threshold, or
    universe changes:
    (1) data loads from data/sp500_ohlcv.parquet via ensure_cache
        (already registered in data/ensure_cache.py, builder
        data/pull_ohlcv.py — the identical file the sandbox read);
        SELF_LOADING + DATA_SOURCES declared; per-mode "tickers"
        dicts added (universe_panel role — the universe is the
        panel's columns, not a fixed ticker list);
    (2) month-end labels moved from calendar month-ends
        (resample("ME")) to the LAST TRADING DAY of each month via
        trading_calendar.month_end (AGENT_PROCEDURES S2.2). The
        month-end VALUES are unchanged (resample "last"); only the
        labels move, so a signal computed from Friday's close is
        stamped Friday, not the following Sunday — under the old
        labels ~30% of rebalances (weekend month-ends) took effect
        one trading day late. The month set is unchanged (the start
        filter is on the month period, >= 2016-01);
    (3) from_registry copies the registry dict (.copy());
    (4) the panel index is de-duplicated and normalized to
        datetime64[ns] at load.
    Measured impact of (2), ROOT build (2016-01-29 -> 2026-10-09,
    n=2691d, 0 bps):
      iqrmom_ls                3.51% / 0.32 / -24.14%
      iqrmom_ls_timed          5.80% / 0.59 / -21.32%
    i.e. +0.12pp / +0.13pp CAGR vs the sandbox — the one-day-earlier
    execution on weekend month-ends, nothing else. The structural
    verdict is unchanged: timed beats control on CAGR (+2.29pp),
    Sharpe (0.59 vs 0.32), and MaxDD (-21.32% vs -24.14%).

ALGORITHM INTUITION:
  Return dispersion is the market's disagreement gauge. In calm trends,
  stocks move together and the cross-sectional IQR is tight; at
  recession-to-recovery turns, dispersion explodes — some stocks price
  the recovery while others still price the recession. That disagreement
  regime is exactly when 12-1 momentum breaks: the formation window's
  "losers" are often the early-recovery names about to rip, and the
  "winners" are the defensive hideouts about to unwind. IQR is
  observable in real time (no macro data, no estimation), so it works as
  a crash-early-warning dial: wide IQR = the leadership map is being
  redrawn = cut momentum exposure. The bet: dispersion predicts
  momentum reversals better than volatility or past momentum returns.

WHEN IT WORKS:
  Recession-to-recovery transitions: 2009, 2020 — IQR spikes as the
  market disagrees violently, and the timed book exits before the
  momentum crash. Also 2022's grinding regime change. Observed on our
  panel: the scaler sat at 0x at the 2020-01-31, 2020-03-31,
  2020-04-30 and 2020-05-29 rebalances, and calendar-2020 returned
  +20.0% timed vs +2.1% control.

WHEN IT DOESN'T:
  High-dispersion regimes where momentum keeps working (stock-picker's
  markets with persistent leadership): the scaler sits at 0.5x/0x while
  the base book profits — dispersion without reversal is the overlay's
  cost. Calm low-IQR markets: the scaler is 1.0x and adds nothing.
  Also structural: the 60-month IQR-percentile history is first
  available at the 2020-01-31 rebalance, so before 2020 the timed
  mode IS the control (identical yearly returns 2017-2019) — the
  overlay has no history to rank against in the panel's first
  five years.

PAPER-UNIQUE ITEMS:
  - IQR of cross-sectional returns as the timing signal (not VIX, not
    realized vol, not past momentum) — no repo strategy uses
    dispersion-based momentum timing.
  - Validated across 52 international markets (the paper) — unusually
    broad OOS for a timing signal.
  - "Substantially outperforming established predictors" — a direct
    horse race vs the existing timing literature.
  - Labeled step scaler (ours, not the paper's exact rule): IQR
    percentile vs trailing 60 months — <=0.80: 1.0x; 0.80-0.90: 0.5x;
    >0.90: 0.0x. See SOURCE deviation (b).
  - Base book: equal-weighted top/bottom momentum deciles,
    +0.5 gross long / -0.5 gross short (dollar-neutral, gross 1.0
    before the scaler), monthly, 0 bps.

DRAWDOWN ANATOMY (root build, measured 2026-10-22; [observed] = from
our backtest, [reported] = from the source):
  - Episode: 2016-02-01 peak -> 2017-01-17 trough, -21.32% — the
    TIMED mode's worst, and it is inherited from the control: the
    episode predates the scaler's first available percentile
    (2020-01-31), so the timed book was the control throughout.
    Cause: grinding post-2015 momentum bleed (energy/commodity
    reversal into the Feb-2016 low, then choppy leadership).
    Recovery: 2019-08-08. Lesson: the overlay cannot help before
    its 60-month ranking history exists. [observed]
  - Episode: 2020-03-30 peak -> 2021-03-08 trough, -24.14% — the
    CONTROL's worst. Cause: the COVID crash and the Nov-2020
    vaccine-rotation momentum crash (control's worst single month
    in this episode, Nov 2020 -8.7%): the formation window's losers
    (cyclicals) ripped while its winners (stay-at-home defensives)
    unwound. The timed book, at 0x through Jan/Mar/Apr/May 2020,
    cut the same episode's damage and finished 2020 +20.0% vs the
    control's +2.1%. Recovery (control): 2022-11-02. Lesson: this
    is exactly the recession-to-recovery disagreement regime the
    paper's signal is built for. [observed]
  - Episode: Jan-2023 momentum reversal — both modes' worst single
    calendar month in the later sample (Jan 2023 -8.1% in each;
    timed full-year 2023 -9.1% vs control -7.2%): 2022's losers
    bounced hard and the scaler (0x at 2023-01-31, set at the
    month-end) arrived after the damage month, then cost return.
    Lesson: the scaler reacts at month-ends to dispersion already
    realized — a reversal completed inside one month is not dodged.
    [observed]

WHERE TO FIND RESULTS:
  - Code: strategy_iqrmom.py (root; promoted 2026-10-22). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_iqrmom.py.
  - Spec: docs/specs/strategy_iqrmom.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_iqrmom.py.
  - Source: SSRN 5287301 (abstract; full paper needed for the exact
    rule). Paper PDF on file: docs/literature/Liu_Paper_MomentumStrategies.pdf.
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (iqrmom_ls, iqrmom_ls_timed); rendered in
    docs/PAPER_ALGORITHM_MAP.md.
  - Validation: the __main__ block below; library runner numbers in
    data/final_summary_report.strategy_iqrmom.csv (gitignored,
    regenerated by scoped runs).
  - Data: data/sp500_ohlcv.parquet (786-ticker Close panel,
    2015-01-02 -> 2026-10-09 on current cache; builder
    data/pull_ohlcv.py, registered in data/ensure_cache.py).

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

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401
from trading_calendar import month_end  # noqa: E402

HERE = REPO_ROOT

# Explicit data sources (declare-then-use): the strategy self-loads the
# S&P 500 OHLCV panel (Close field, 786 tickers) from
# data/sp500_ohlcv.parquet via ensure_cache (registered in
# data/ensure_cache.py -> builder data/pull_ohlcv.py). SELF_LOADING
# (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": [],
}

MOM_SKIP = 21
MOM_WIN = 252
IQR_WIN = 21  # cross-sectional return window for IQR (labeled)
IQR_HIST = 60  # trailing months for IQR percentile (labeled)


def _load_panel():
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    closes = px["Close"].astype(float).sort_index()
    closes = closes[~closes.index.duplicated(keep="first")]
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns].
    closes.index = pd.to_datetime(closes.index).tz_localize(None).as_unit("ns")
    return closes


# ============================================================
# IQR MOMENTUM-TIMING MODE REGISTRY (2 modes)
# ============================================================
IQRMOM_MODE_REGISTRY = {
    "iqrmom_ls": {
        "label": "12-1 momentum LS deciles, no IQR timing (control)",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet"},
        "timed": False,
        "citation": ("Liu et al. (2025) 'Dynamic Momentum Strategies', SSRN 5287301, untimed control."),
    },
    "iqrmom_ls_timed": {
        "label": "12-1 momentum LS with IQR dispersion timing overlay",
        "tickers": {"universe_panel": "sp500_ohlcv.parquet"},
        "timed": True,
        "citation": ("Liu et al. (2025), IQR timing overlay (labeled step scaler)."),
    },
}

MODE_REGISTRY = IQRMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"IqrMom": ["iqrmom_ls", "iqrmom_ls_timed"]}


@dataclass
class IqrMomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class IqrMom(Algo):
    """Liu et al. (2025) IQR momentum timing: scale 12-1 momentum by
    cross-sectional return dispersion. Monthly rebalance."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via ensure_cache (data/sp500_ohlcv.parquet).
    SELF_LOADING = True

    def __init__(self, timed=True, mode="iqrmom_ls_timed", **kwargs):
        super().__init__(min_history_days=MOM_WIN + 30, **kwargs)
        self.timed = timed
        self.mode = mode
        self.config = IQRMOM_MODE_REGISTRY[mode].copy()

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IqrMom":
        key = mode.lower()
        if key not in IQRMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown IQR-momentum mode: {mode}")
        cfg = IQRMOM_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return IqrMom(timed=cfg["timed"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> IqrMomResults:
        closes = _load_panel()
        idx = closes.index

        # Last-trading-day month-ends (S2.2): month_end() returns the
        # resample("ME").last() VALUES labeled by the last trading day
        # present in each month, not the calendar month-end.
        me = month_end(closes, "last")
        mom = me.shift(1) / me.shift(12) - 1.0
        # PIT bad-print filter (labeled): exclude stocks with any |daily
        # return| > 50% in the trailing 252d (unadjusted splits/bad prints).
        rets = closes.pct_change()
        bad = (rets.abs() > 0.50).rolling(252, min_periods=252).max()
        bad_m = month_end(bad, "last").reindex(me.index)
        # Monthly cross-sectional IQR of 21-day returns.
        r21 = closes / closes.shift(IQR_WIN) - 1.0
        r21_m = month_end(r21, "last")
        iqr = r21_m.quantile(0.75, axis=1) - r21_m.quantile(0.25, axis=1)
        iqr_pct = iqr.rolling(IQR_HIST, min_periods=IQR_HIST).apply(lambda x: (x <= x.iloc[-1]).mean(), raw=False)

        # Same month set as the sandbox (its calendar labels were
        # >= 2016-01-31): filter on the month PERIOD so the Jan-2016
        # rebalance (last trading day 2016-01-29) is kept.
        rdates = me.index[me.index.to_period("M") >= pd.Period("2016-01", "M")]
        tickers = list(closes.columns)
        monthly_w = pd.DataFrame(0.0, index=rdates, columns=tickers)

        for T in rdates:
            m = mom.loc[T].dropna()
            ok = bad_m.loc[T].fillna(0) < 0.5
            m = m[ok.reindex(m.index).fillna(True)]
            if len(m) < 50:
                continue
            lo, hi = m.quantile(0.1), m.quantile(0.9)
            longs = m[m >= hi].index.tolist()
            shorts = m[m <= lo].index.tolist()
            if longs:
                monthly_w.loc[T, longs] = 0.5 / len(longs)
            if shorts:
                monthly_w.loc[T, shorts] = -0.5 / len(shorts)
            if self.timed and not np.isnan(iqr_pct.loc[T]):
                p = iqr_pct.loc[T]
                scale = 1.0 if p <= 0.80 else (0.5 if p <= 0.90 else 0.0)
                monthly_w.loc[T] *= scale

        # Decision-date-aligned B (Convention A: no inner shift on B;
        # the runner / the accounting below applies the single shift).
        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = rdates[0]
        B = B.loc[first:]
        Xg = closes.pct_change().add(1.0).fillna(1.0).loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        self._iqr = iqr
        self._iqr_pct = iqr_pct
        return IqrMomResults(B=B, X=Xg, equity=equity)


__all__ = ["IqrMom", "IQRMOM_MODE_REGISTRY", "IqrMomResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in IQRMOM_MODE_REGISTRY:
        _smoke_algo = IqrMom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})", flush=True)
    print("paper: high-IQR months should predict momentum underperformance.")
    print("sandbox (calendar labels): ls 3.39%/0.31/-24.47%, ls_timed 5.67%/0.58/-21.59%.")
