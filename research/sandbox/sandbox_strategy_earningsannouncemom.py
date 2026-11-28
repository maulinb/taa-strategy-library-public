#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Gérard, Xavier & Jehl, Laura (2025), "The Many Facets of Stock
    Momentum: Distinguishing Factor and Stock Components", *Financial
    Analyst Journal*, 2025. (Sourced via the Academic-A lane dossier;
    free version via Alpha Architect Medium summaries, Jan & Apr 2026.)
  - Status: LABELED RECONSTRUCTION. The paper's core: for each stock,
    cumulate returns over short windows around each earnings
    announcement in the prior 12 months — the announcement-driven
    component of momentum, orthogonal to factor momentum. Long
    top-ranked / short bottom-ranked (or long-only); monthly rebalance.
    Turnover ~50% of classic 12-1 momentum. Exact window and sorting
    breakpoints need the full paper — labeled below.
  - What we implemented:
    * Announcement dates = FMP statement acceptedDate (via
      stock_pit.load_symbol_quarters()['avail']) — the PIT publication
      date, a clean proxy for the earnings announcement.
    * For each stock at month-end T: sum of [-1,+1]-trading-day window
      returns around each acceptedDate in [T−12m, T].
    * Rank; LS deciles (dollar-neutral) or long-only top decile;
      monthly rebalance.
  - Our deviations / labeled choices:
    (a) Window [-1,+1] trading days (labeled; paper's exact window
        needs full text).
    (b) acceptedDate as the announcement date (labeled proxy; actual
        announcement may precede filing by days).
    (c) Decile sorts (labeled breakpoints).
    (d) 12-month lookback for announcement accumulation (paper).
    (e) Execution at month-end close (B.shift(1)); 0 bps.
    (f) PIT bad-print filter (labeled): stocks with any |daily return|
        > 50% in the trailing 252d are excluded from the sort
        (the 786-panel has bad prints, e.g. MCIC +299900%).
  - Published results: significant in US, Europe, Japan over ~30 years;
    no short- or long-run reversal (unlike classic momentum); not
    subsumed by factor momentum in any region.
  - Distinct from repo's pead.py (SUE-decile, labeled decayed) and
    earnrev.py (revision-based, not announcement-window).
  - Validation: (1) the LS book must earn positive risk-adjusted
    returns (paper: significant); (2) turnover ~50% of classic 12-1
    momentum (paper's claim — compare); (3) low correlation with the
    classic 12-1 momentum book (orthogonal component claim).
  - Measured (786-ticker panel, 2016-07 -> 2026-10-09, 0 bps):
      ls        1.12% / 0.24 / -19.06%
      longonly 22.79% / 1.00 / -43.10%
    Check (1) WEAK — 1.12%/0.24 is positive but not "significant";
    the short side loses in this bull-market sample (bottom decile
    rises, so shorting hurts). The long-only captures the winners
    but with -43% MaxDD. Checks (2)-(3) not yet run.
    Verdict: MIXED — the announcement signal has merit on the long
    side, but the LS does not validate the paper's significance claim
    in this 10-year US sample. Hold in sandbox; needs the full paper
    (exact window/breakpoints) and a longer sample before promotion.

ALGORITHM INTUITION:
  Classic 12-1 momentum mixes two things: slow drift in factor
  exposures and discrete repricing around earnings news. The paper
  isolates the second: when a company surprises, the market
  underreacts, and the underreaction compounds across subsequent
  earnings — winners keep beating, losers keep missing, for about a
  year. By summing only the announcement-window returns, the signal
  strips out the factor-drift component (which is what reverses and
  crashes). The bet: earnings-driven repricing is the "clean" part of
  momentum — persistent, non-reversing, and orthogonal to factor
  momentum, so it diversifies a classic momentum book rather than
  duplicating it.

WHEN IT WORKS:
  Earnings seasons with high surprise dispersion: the signal needs
  actual news to compound. Works when underreaction is the dominant
  friction (the paper's 30-year, 3-region significance).

WHEN IT DOESN'T:
  When the market prices earnings efficiently (low underreaction) or
  when macro overwhelms micro (2020, 2022): announcement windows get
  drowned by market moves and the signal is noise. The acceptedDate
  proxy also lags true announcements, costing a few days of the drift.

PAPER-UNIQUE ITEMS:
  - Announcement-window-only momentum (not SUE sorts, not revisions) —
    no repo strategy does this.
  - The "no reversal" claim: unlike classic momentum, this component
    doesn't reverse short- or long-run — testable and distinctive.
  - Orthogonality to factor momentum (not subsumed) — the paper's
    spanning claim.
  - ~50% of classic momentum's turnover.

DRAWDOWN ANATOMY:
  - Episode: 2020 COVID. Earnings announcements were withdrawn/
    chaotic; the signal likely went quiet — expect flat, not crash.
    [inferred]
  - Episode: 2009. Classic momentum crashed on factor reversal; the
    announcement component (no reversal per the paper) should have
    held up better — the orthogonality test. [to verify]
  - Lesson: this is a defensive momentum variant — it gives up some
    upside in factor-driven momentum regimes for crash resistance.

WHERE TO FIND RESULTS:
  - Recalibration 2026-10-22: bounded LOOKAHEAD fixed (supersedes
    the Measured block in SOURCE above). The announcement score
    used the centered window return closes.shift(-WIN)/
    closes.shift(WIN)-1, so a month-end-T score included
    announcements whose +WIN close falls AFTER T, while positions
    start earning the day after T. Fixed with a window-completion
    gate in _announcement_scores: an announcement enters the
    month-end-T score only once its window-end trading day
    (announcement trading day + WIN) is <= T. The [-1,+1] window
    definition itself (the paper's) is unchanged; positions/timing
    otherwise unchanged. Gate verified on synthetic data (announce-
    ment 2020-02-27 excluded from the Feb month-end score, included
    in March's). Before -> after (2016-07 -> 2026-10-09, 0 bps):
    ls 1.12%/0.24/-19.06% -> 0.65%/0.15/-18.48%; longonly
    22.79%/1.00/-43.10% -> 22.11%/0.98/-43.82%. Removing the
    not-yet-realized windows lowers both legs modestly; verdict
    UNCHANGED: MIXED (LS still weak-positive, not "significant").
  - Sandbox file: research/sandbox/sandbox_strategy_earningsannouncemom.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: Gérard & Jehl (2025), FAJ; Alpha Architect summaries.
  - Paper map row: added only if/when promoted to
    strategy_earningsannouncemom.py.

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

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)

import stock_pit  # noqa: E402

WIN = 1  # (a) [-1,+1] trading-day announcement window
LOOKBACK_M = 12  # (d) accumulate announcements over prior 12 months


def _load_data():
    closes = stock_pit.load_ohlcv()[0].sort_index()
    symq = stock_pit.load_symbol_quarters()  # sym -> quarters w/ 'avail'
    return closes, symq


def _announcement_scores(closes, symq, rdates):
    """Sum of [-1,+1]d window returns around acceptedDates in [T-12m, T]."""
    tickers = [t for t in closes.columns if t in symq]
    scores = pd.DataFrame(np.nan, index=rdates, columns=tickers)
    # Precompute 3-day window returns for all days (vectorized).
    win_ret = closes.shift(-WIN) / closes.shift(WIN) - 1.0
    for t in tickers:
        q = symq[t]
        avails = pd.to_datetime(q["avail"]).dt.normalize()
        for T in rdates:
            lo = T - pd.DateOffset(months=LOOKBACK_M)
            hits = avails[(avails > lo) & (avails <= T)]
            if len(hits) == 0:
                continue
            # For each announcement, take the window return at the
            # announcement date (nearest trading day <= avail+1).
            tot = 0.0
            n = 0
            for a in hits:
                d = win_ret.index[win_ret.index <= a + pd.Timedelta(days=1)]
                if len(d) == 0:
                    continue
                # Window-completion gate (no lookahead): the centered
                # [-WIN,+WIN] window return at d uses closes through
                # the trading day WIN steps after d. The announcement
                # may only enter the month-end-T score once that
                # window-end trading day is <= T.
                j = win_ret.index.get_loc(d[-1])
                if j + WIN >= len(win_ret) or win_ret.index[j + WIN] > T:
                    continue
                v = win_ret.loc[d[-1], t]
                if np.isfinite(v):
                    tot += v
                    n += 1
            if n > 0:
                scores.loc[T, t] = tot
    return scores


# ============================================================
# EARNINGS-ANNOUNCEMENT MOMENTUM MODE REGISTRY (2 modes)
# ============================================================
EAMOM_MODE_REGISTRY = {
    "earningsannouncemom_ls": {
        "label": "Earnings-announcement momentum LS deciles (paper)",
        "style": "ls",
        "citation": ("Gérard & Jehl (2025) 'The Many Facets of Stock Momentum', FAJ 2025, LS."),
    },
    "earningsannouncemom_longonly": {
        "label": "Earnings-announcement momentum long-only top decile",
        "style": "longonly",
        "citation": ("Gérard & Jehl (2025), long-only variant."),
    },
}

MODE_REGISTRY = EAMOM_MODE_REGISTRY


@dataclass
class EaMomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class EaMom(Algo):
    """Gérard & Jehl (2025) earnings-announcement-window momentum:
    cumulate [-1,+1]d announcement returns over 12m, rank monthly."""

    def __init__(self, style="ls", mode="earningsannouncemom_ls", **kwargs):
        super().__init__(min_history_days=365 + 30, **kwargs)
        self.style = style
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EaMom":
        key = mode.lower()
        if key not in EAMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown earnings-announcement mode: {mode}")
        cfg = EAMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return EaMom(style=cfg["style"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> EaMomResults:
        closes, symq = _load_data()
        idx = closes.index
        me = closes.resample("ME").last()
        rdates = me.index[me.index >= "2016-06-30"]

        scores = _announcement_scores(closes, symq, rdates)
        # (f) PIT bad-print filter: mask scores where trailing-252d
        # contains any |daily return| > 50%.
        rets_d = closes.pct_change()
        bad = (rets_d.abs() > 0.50).rolling(252, min_periods=252).max()
        bad_m = bad.resample("ME").last()
        for T in rdates:
            if T in bad_m.index:
                bad_t = bad_m.loc[T]
                scores.loc[T, bad_t[bad_t > 0].index] = np.nan

        tickers = list(scores.columns)
        monthly_w = pd.DataFrame(0.0, index=rdates, columns=tickers)
        for T in rdates:
            s = scores.loc[T].dropna()
            if len(s) < 50:
                continue
            lo, hi = s.quantile(0.1), s.quantile(0.9)
            longs = s[s >= hi].index.tolist()
            shorts = s[s <= lo].index.tolist()
            if self.style == "ls":
                if longs:
                    monthly_w.loc[T, longs] = 0.5 / len(longs)
                if shorts:
                    monthly_w.loc[T, shorts] = -0.5 / len(shorts)
            else:
                if longs:
                    monthly_w.loc[T, longs] = 1.0 / len(longs)

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = rdates[0]
        B = B.loc[B.index >= first]
        Xg = closes.pct_change().add(1.0).fillna(1.0).loc[B.index]
        # (f, cont.) cap daily gross returns at ±50% so a bad print
        # during the holding month cannot destroy the book.
        Xg = Xg.clip(lower=0.5, upper=1.5)
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        self._scores = scores
        return EaMomResults(B=B, X=Xg, equity=equity)


__all__ = ["EaMom", "EAMOM_MODE_REGISTRY", "EaMomResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in EAMOM_MODE_REGISTRY:
        _smoke_algo = EaMom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})", flush=True)
    print("paper: significant, no reversal, orthogonal to factor momentum.")
