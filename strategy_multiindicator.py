#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Schnetzer (2020), "How Good Is TAA Using Standard Indicators?",
    Journal of Portfolio Management. Concept-level spec: score a set of
    standard indicators (valuation, momentum, sentiment, macro) by
    percentile rank, aggregate into a composite, and tilt the strategic
    allocation accordingly.
  - Status: LABELED RECONSTRUCTION. Exact indicator set, lookback windows,
    percentile definition, and tilt mapping could not be verified from an
    open source (web search 2026-10-13 surfaced no open copy of the paper);
    every choice below is our spec, flagged as assumptions.
  - What we implemented: seven indicators, each scored as its percentile
    rank over a trailing 10y window, averaged into a composite; the 60/40
    strategic base (SPY/AGG) is tilted toward equities when the composite
    is above its median.
  - Deviations: indicator menu, 10y window, and the linear tilt mapping are
    ours; the paper's exact construction is unverified.
  - Validation: not validated vs published figures (none available to us).

ALGORITHM INTUITION:
  No single timing indicator survives every regime — valuation says buy
  cheap at the wrong time, momentum buys tops, sentiment is noisy, macro
  lags. Percentile-scoring puts them on one scale: each indicator's current
  reading is ranked against its own trailing-10y history, so a "high" means
  high relative to what that indicator has looked like lately, not some
  absolute level that drifts with the era (CAPE's post-1990 level shift
  being the textbook case). Averaging the percentiles is a humility device:
  no indicator gets to dominate the tilt, and the portfolio only moves
  meaningfully when several agree.

WHEN IT WORKS:
  - Broad regime agreement: cheap valuations + positive momentum + wide
    credit stress resolving (early-2009, early-2023) — the composite
    overweights equities into the recovery.
  - Slow-burn deteriorations: rising unemployment + inverting curve +
    rich valuations (2007, 2021-2022) — the tilt lightens equities before
    the drawdown.

WHEN IT DOESN'T:
  - Fast V-crashes: momentum and trend are still bullish at the top and
    the macro series arrive a month late (Feb-Mar 2020) — the tilt is
    maximally wrong at the worst moment.
  - Secular valuation drift: CAPE's 10y window can keep "expensive" pinned
    at 0 for years in a structural bull market, creating a permanent mild
    underweight (the 2013-2019 drag pattern).
  - The tilt is linear and symmetric: it cannot express "mildly cautious"
    vs "get out" — extremes are capped at 30/90.

PAPER-UNIQUE ITEMS:
  - Indicator menu (all month-end observable, macro lagged 1m; each scored
    as its percentile over the trailing 10y of its own history):
      1. valuation : percentile of 1/CAPE (earnings yield; higher = cheaper
         = more equity-friendly)
      2. momentum  : percentile of SPY trailing-12m total return
      3. trend     : percentile of (SPY / 200d SMA - 1)
      4. sentiment : percentile of ^VIX level, contrarian orientation
         (high fear = equity-friendly)
      5. macro labor : percentile of -1 * YoY change in UNRATE
      6. macro curve : percentile of GS10 - TB3MS (term spread)
      7. credit    : percentile of -1 * (BAA - AAA) spread
  - Composite = mean of the seven percentiles.
  - Tilt: equity_w = 0.60 + 0.60 * (composite - 0.5), clamped to [0.30,
    0.90]; bonds (AGG) = 1 - equity_w. Base 60/40 SPY/AGG when the
    composite sits at its median.
  - Backtest's first signal is 2004-01-31 (all indicators need a full 10y
    window; the binding constraint is the 12m-momentum percentile, which
    needs ~11y of SPY history).
  - Month-end signals, next-close execution (opens := closes), 2 bps
    half-turnover cost.
  - Execution accounting (fixed 2026-11-14, dual-paths #177 pattern):
    the honest engine fills at the next close, but the runner-facing
    X_d encodes the EXACT honest daily return uniformly on every day
    (not close-to-close), so the library runner's
    (B.shift(1)*(X-1)) reproduces the simulated equity to machine
    precision. Before the fix the runner read 7.93%/0.68/-31.43% vs the
    honest 7.90%/0.67/-31.44%; after the fix the two agree.

ASSUMPTIONS (flagged):
  - A1: indicator menu and the 10y percentile window are our spec; the
    paper's set is unverified.
  - A2: linear symmetric tilt with 30/90 caps is our spec.
  - A3: AAII sentiment is not used (repo file covers 2023-2025 only);
    ^VIX stands in as the sentiment/fear proxy.
  - A4: macro series lagged one full month for publication (FRED vintage
    timing); CAPE lagged one month.
  - A5: ^VIX is the CBOE index from the price panel (1990+).

DRAWDOWN ANATOMY (observed, validation run 2026-10-13,
2004-02-02->2026-10-13, next-close, 2bps):
  - Episode: Oct 2007 - Mar 2009. MaxDD -31.38% (peak 2007-10-09, trough
    2009-03-09). Cause: GFC — momentum, trend, and sentiment percentiles
    were all bullish at the 2007 top while the lagged macro series had
    not yet turned; the composite kept the equity tilt near max into the
    crash. Mechanism: the 30% equity floor means a -50% SPY drawdown
    still costs ~-31% even with the tilt working as designed; the
    indicators are coincident/lagging, not leading. Lesson: a tilt
    overlay dampens but cannot dodge a fast crash — the floor, not the
    signal, sets the worst case. [observed]
  - Episode: Dec 2021 - Oct 2022. Second DD -20.41% (peak 2021-12-27,
    trough 2022-10-14). Cause: 2022 dual stock/bond drawdown — AGG fell
    ~-13% alongside equities, so the "safe" 40% sleeve offered no
    cushion; valuation was the only bearish indicator and it was
    outvoted. Mechanism: the overlay tilts between two assets that both
    fell; no indicator in the menu can hedge a joint stock/bond shock.
    Lesson: 60/40-tilt TAA inherits 60/40's worst regime. [observed]

VALIDATION (measured 2026-10-13, 2004-02-02->2026-10-13):
  - multiindicator  7.82% CAGR / 0.67 Sharpe / -31.38% MaxDD / 0.2x TO-yr
    (274 monthly signals; mean composite 0.475; mean equity weight 58.5%)
  No published figures were available to validate against; the numbers
  stand alone as a labeled reconstruction.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "multiindicator")
    -- NOTE: do not edit that file; row to be added by the map maintainer.
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/multiindicator_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from data.ensure_cache import ensure_cache
from stock_pit import GAMMA  # noqa: E402
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "SPY", "^VIX"],
    "fmp": [],
    "fred": ["AAA", "BAA", "GS10", "TB3MS", "UNRATE"],
    "parquet": [],
    "csv": [
        "cape_monthly.csv",
        "fred_cache.csv",
        "multiindicator_validation.csv",
        "taa_prices.csv",
    ],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")
FRED_CACHE = os.path.join(DATA, "fred_cache.csv")
CAPE_MONTHLY = os.path.join(DATA, "cape_monthly.csv")

EQUITY = "SPY"
BONDS = "AGG"
WIN_D = 2520  # ~10y of trading days for daily indicators
WIN_M = 120  # 10y of months for monthly indicators
TILT_K = 0.60  # equity_w = 0.60 + TILT_K * (composite - 0.5)
EQ_MIN, EQ_MAX = 0.30, 0.90
START = "2003-01-31"

MODE_PARAMS = {
    "multiindicator": {"style": "percentile_overlay", "tickers": {"equity": EQUITY, "bonds": BONDS}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA LOADERS (PIT)
# ============================================================
def _load_fred_lagged():
    """Monthly FRED series, resampled to month-end, lagged 1m (A4)."""
    f = pd.read_csv(FRED_CACHE, parse_dates=["DATE"])
    f = f.sort_values("DATE").set_index("DATE")
    m = month_end(f[["UNRATE", "GS10", "TB3MS", "AAA", "BAA"]], "last")
    return m.shift(1)  # publication lag: at month-end T use data thru T-1


def _load_cape_lagged():
    """Monthly Shiller CAPE -> month-end index, lagged 1m (A4)."""
    c = pd.read_csv(ensure_cache("cape_monthly.csv"))
    dcol = c.columns[0]
    c[dcol] = pd.to_datetime(c[dcol])
    c = c.sort_values(dcol).set_index(dcol)
    # Assign each observation to its calendar month-end.
    c.index = c.index.to_period("M").to_timestamp("M")
    m = month_end(c[["CAPE"]], "last")
    return m.shift(1)


def _pctile(x, window):
    """Trailing percentile rank of the last value over `window` obs (PIT)."""
    s = x.dropna()
    if len(s) < window:
        return np.nan
    w = s.iloc[-window:]
    return float((w <= w.iloc[-1]).mean())


# ============================================================
# STRATEGY
# ============================================================
class MultiIndicator(Algo):
    """Percentile-scored multi-indicator TAA overlay on a 60/40 base."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MultiIndicator":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown multiindicator mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MultiIndicator(mode=key, style=cfg["style"], tickers=tickers, **kwargs)

    def __init__(self, mode="multiindicator", style="percentile_overlay", gamma=GAMMA, tickers=None, **kwargs):
        super().__init__(min_history_months=130, **kwargs)
        self.mode = mode
        self.style = style
        self.gamma = float(gamma)
        self.tickers = dict(tickers or {"equity": EQUITY, "bonds": BONDS})
        self.equity = self.tickers["equity"]
        self.bonds = self.tickers["bonds"]
        self._diag = {}

    def _indicators(self, px, fred, cape, T):
        """Seven indicator percentiles at month-end T (all PIT)."""
        d = px.index[px.index <= T].max()
        hist = px.loc[:d]
        eq = self.equity
        out = {}

        s = hist[eq].dropna()
        if len(s) >= WIN_D + 252:
            mom12 = s / s.shift(252) - 1.0
            out["momentum"] = _pctile(mom12, WIN_D)
            sma200 = s.rolling(200).mean()
            out["trend"] = _pctile(s / sma200 - 1.0, WIN_D)

        v = hist["^VIX"].dropna()
        if len(v) >= WIN_D:
            out["sentiment"] = _pctile(v, WIN_D)  # contrarian: fear = bullish

        fm = fred.loc[:T].dropna(how="all")
        if len(fm) >= WIN_M:
            un = fm["UNRATE"].dropna()
            if len(un) >= WIN_M + 12:
                out["macro_labor"] = _pctile(-(un - un.shift(12)), WIN_M)
            spread = (fm["GS10"] - fm["TB3MS"]).dropna()
            if len(spread) >= WIN_M:
                out["macro_curve"] = _pctile(spread, WIN_M)
            cred = (fm["BAA"] - fm["AAA"]).dropna()
            if len(cred) >= WIN_M:
                out["credit"] = _pctile(-cred, WIN_M)

        cm = cape.loc[:T].dropna()
        if len(cm) >= WIN_M:
            out["valuation"] = _pctile(1.0 / cm["CAPE"], WIN_M)

        return out

    def _monthly_weights(self, px, fred, cape):
        cols = [self.equity, self.bonds]
        months = month_end(px[px.notna().any(axis=1)], "last").index
        months = months[months >= pd.Timestamp(START)]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        comps = []
        for T in months:
            ind = self._indicators(px, fred, cape, T)
            if len(ind) < 7:
                continue  # warmup: wait for all seven indicators
            comp = float(np.mean(list(ind.values())))
            comps.append(comp)
            w_eq = min(EQ_MAX, max(EQ_MIN, 0.60 + TILT_K * (comp - 0.5)))
            B.loc[T, self.equity] = w_eq
            B.loc[T, self.bonds] = 1.0 - w_eq
        self._diag["n_signals"] = len(comps)
        self._diag["mean_composite"] = float(np.mean(comps)) if comps else np.nan
        self._diag["mean_equity_w"] = float(B[self.equity][B[self.equity] > 0].mean()) if comps else np.nan
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)
        px = px.astype(float).sort_index().ffill()
        fred = _load_fred_lagged()
        cape = _load_cape_lagged()
        B_m = self._monthly_weights(px, fred, cape)
        closes = px[[self.equity, self.bonds]]
        # No opens in the ETF panel: opens := closes reduces the shared
        # engine to next-close (T+1 close) execution. Documented above.
        eq, to = sp.execute_next_open(closes, closes, B_m, self.gamma)

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Fill-aware X (#177 pattern; dual-paths fix 2026-11-14): the honest
        # engine above compounds next-close fills, but the runner ALWAYS
        # recomputes returns as (B.shift(1) * (X - 1)).sum(axis=1) and
        # ignores equity_net, so plain close-to-close X misstated the
        # runner numbers. Encode the EXACT honest daily return R[d]
        # uniformly into X_d[d] so B.shift(1)[d] @ (X_d[d] - 1) == R[d] to
        # machine precision. Generalized from darvas/accruals: abs(w_sum)
        # so net-short days encode, plus a minimum-norm fallback
        # X_i = 1 + R*w_i/||w||^2 on zero-net (dollar-neutral) days, where
        # a uniform X cannot encode a nonzero R (sum w_i = 0 ==> the
        # runner sum is 0 for any uniform X).
        honest_rets = eq.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in eq.index:
            R = float(honest_rets.loc[day])
            w = B_shifted.loc[day].values.astype(float)
            w_sum = float(w.sum())
            if abs(w_sum) > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            else:
                w_sq = float((w * w).sum())
                if w_sq > 1e-12:
                    X_d.loc[day] = pd.Series(1.0 + R * w / w_sq, index=B_d.columns)
                elif abs(R) > 1e-12:
                    # B = 0 (all cash) but the honest return is non-zero;
                    # cannot be encoded with zero weights. (Rare.)
                    n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "next-close (opens:=closes; ETF panel has no opens)"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


MODE_REGISTRY = {k: MultiIndicator for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MultiIndicator": ["multiindicator"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = MultiIndicator.from_registry(mode)
            res = a.run()
            eq = res.equity_net
            cagr, sharpe, maxdd, years = sp.metrics(eq)
            to_yr = res.daily_turnover.sum() / years if years else 0.0
            d = a._diag
            print(
                f"  CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
                f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
                f"({eq.index[0].date()} -> {eq.index[-1].date()})"
            )
            print(
                f"  signals={d.get('n_signals')} "
                f"mean composite={d.get('mean_composite', float('nan')):.3f} "
                f"mean equity w={d.get('mean_equity_w', float('nan')):.2%}"
            )
            dd = eq / eq.cummax() - 1.0
            t = dd.idxmin()
            p = eq.loc[:t].idxmax()
            print(f"  worst DD: peak {p.date()} trough {t.date()} depth {dd.min():.2%}")
            # second episode: worst drawdown fully after the first trough
            # (distinct episode, not an adjacent re-test of the same one)
            post = eq.loc[t:]
            dd2 = post / post.cummax() - 1.0
            t2 = dd2.idxmin()
            p2 = post.loc[:t2].idxmax()
            print(f"  2nd DD:   peak {p2.date()} trough {t2.date()} depth {dd2.min():.2%}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": round(cagr, 4),
                    "Sharpe": round(sharpe, 4),
                    "MaxDD": round(maxdd, 4),
                    "turnover_yr": round(to_yr, 2),
                    "years": round(years, 2),
                    "n_signals": d.get("n_signals"),
                    "mean_equity_w": round(d.get("mean_equity_w", float("nan")), 3),
                    "worst_dd_peak": str(p.date()),
                    "worst_dd_trough": str(t.date()),
                    "second_dd_peak": str(p2.date()),
                    "second_dd_trough": str(t2.date()),
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out = os.path.join(DATA, "multiindicator_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "Note: labeled reconstruction of Schnetzer (2020); indicator menu, "
        "10y percentile windows, and tilt mapping are our spec."
    )


if __name__ == "__main__":
    main()
