#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Alpha Architect HIDE (High Inflation and Deflation ETF) — 3-sleeve
trend-filtered inflation/deflation portfolio (labeled reconstruction).

SOURCE:
  - Paper/site: Alpha Architect (Empirical Finance LLC), "Alpha Architect
    High Inflation and Deflation ETF (HIDE)" — fund launched Nov 15/17, 2022,
    expense ratio 0.29%.
  - URL: https://www.mutualfunds.com/etfs/hide-alpha-architect-high-inflation-and-deflation-etf/
    (prospectus-methodology summary; fund page: https://alphaarchitect.com/hide/)
  - Status: LABELED RECONSTRUCTION — the fund's exact trend signals, lookback
    lengths, and formations are NOT disclosed. The prospectus states only that
    the model "generally relies on past prices and past return data", that
    "a moving average signal and a time-series momentum signal" are
    representative (not exclusive) examples, that "a variety of lookbacks and
    formations" may be used and are "subject to change", and that the model
    is "updated at least monthly".
  - What we implemented: target weights 50% intermediate-term US Treasuries /
    25% real estate (REITs) / 25% commodities when all sleeves have a "buy"
    signal. Per-sleeve monthly trend filter: a sleeve whose month-end close
    is below its own 10-month simple moving average (Faber-style) is treated
    as a negative trend and its weight is moved to T-bills. Up to 100% cash
    if all sleeves are negative. ETF proxies: IEF (intermediate Treasuries),
    VNQ (REITs), DBC (commodities), BIL (T-bills). Signal computed on the
    last trading day of each month; applied next trading day (no lookahead).
  - Our deviations: (1) 10-month MA assumed — fund does not disclose its
    lookback or signal formation; (2) proxy ETFs stand in for the fund's
    underlying holdings; (3) fund's prospectus permits reallocating a
    negative-trend sleeve into the OTHER target asset classes, while our
    rule always parks it in T-bills (per build spec); (4) no expense ratio
    deducted.
  - Validation: fund inception Nov 2022 only (~3.9y) — too short for a real
    statistical comparison, and our proxy backtest runs 2008->2026 on
    total-return series. Fund's published price return (Barchart, Sep 2026
    crawl): 3Y +4.96%, 2Y +6.15% price-only (ex-distributions). Our
    reconstruction: 4.05% CAGR / 0.66 Sharpe / -18.45% MaxDD
    (2007-05-31 -> 2026-10-13). Over the fund's own window
    (2022-11-17 -> 2026-10-13): ours 3.34% CAGR vs actual HIDE total return
    3.80% CAGR — close, but the fund's exact signals are undisclosed, so
    this is NOT claimed as a tracking replication; it tests the published
    50/25/25 + per-sleeve trend-filter idea on long history.

ALGORITHM INTUITION:
  Bets that the portfolio's three inflation/deflation sleeves should each
  earn their seat every month: treasuries cushion deflation scares, REITs and
  commodities respond to inflation, but each can suffer long drawdowns of its
  own (bonds in 2022, REITs in 2008, commodities in 2014-2019). The per-sleeve
  trend filter cuts any sleeve in a sustained downtrend and parks it in
  T-bills, so the strategy only holds a sleeve while its own momentum agrees.

WHEN IT WORKS:
  Regimes where at least one sleeve trends positively while the others are
  cut cleanly: disinflationary panics (treasuries sleeve stays on, equity-ish
  sleeves move to cash — 2008-style), commodity supercycles (commodities
  sleeve rides while bonds sit out). The per-sleeve independence avoids the
  all-or-nothing whipsaw of a single portfolio-level switch.
  [observed: treasuries sleeve carried 2008; strategy recovered by Aug 2010]

WHEN IT DOESN'T:
  2022-style joint drawdowns: when bonds AND REITs AND commodities all break
  their trends together, the strategy sits 100% in T-bills earning ~0-5%
  while missing the eventual joint rebound (V-recovery whipsaw per sleeve).
  Choppy trendless markets generate repeated sleeve in/out churn at monthly
  frequency. Rising-rate regimes punish the 50% treasuries anchor even when
  its own trend filter is slow to exit.
  [observed: -9.46% drawdown Jun 2022 -> May 2024, ~3.5y to recover]

PAPER-UNIQUE ITEMS:
  - Three fixed target sleeves (50/25/25) with INDEPENDENT per-sleeve trend
    gates — unlike most TAA which switch the whole portfolio on one signal.
  - The sleeve-level gate is the fund's distinguishing construction vs a
    plain 50/25/25 static blend.
  - Replication status: labeled reconstruction. Key assumed parameters:
    10-month SMA trend filter (undisclosed by fund), IEF/VNQ/DBC/BIL proxies,
    negative sleeve -> T-bills (fund allows reallocation to other sleeves).
  - Documented deviations from source: see SOURCE above.

DRAWDOWN ANATOMY:
  - Episode: GFC — peak 2008-05-21 -> trough 2008-10-27 (-18.45%),
    recovered 2010-08-02 (~2.2y)
    Cause: financial crisis — REITs (VNQ) and commodities (DBC) collapsed
    while the 10-month MA filter exited with a multi-month lag; the
    treasuries sleeve stayed invested and cushioned but could not offset
    the 50% combined sleeve weight bleeding into the crash.
    Mechanism: monthly 10m-MA gates are slow by design — sleeves ride the
    first 2-4 months of a crash before flipping to T-bills.
    Recovery: ~2.2 years; re-entered sleeves on the 2009-2010 rebound.
    Lesson: per-sleeve trend filters limit but do not prevent crisis
    drawdowns — the exit lag costs roughly the first third of a fast crash.
    [observed]
  - Episode: 2022 rate shock — peak 2022-06-09 -> trough 2024-05-01
    (-9.46%), recovered 2026-01-26 (~3.5y)
    Cause: bonds, REITs, and commodities all broke their 10m trends
    together in the fastest rate-hike cycle in 40 years.
    Mechanism: all three sleeves gated to T-bills — the strategy correctly
    avoided the worst of the joint drawdown but then sat in ~4-5% T-bills
    while all three sleeves rebounded together in 2024-2025, a
    per-sleeve V-recovery whipsaw.
    Recovery: ~3.5 years, the longest underwater stretch in the backtest.
    Lesson: when every sleeve's trend breaks at once, 100% T-bills is the
    right defense but re-entry needs the trends to re-establish — expect
    multi-year underwater periods in regime-change episodes.
    [observed]
  - Episode: 2013 taper tantrum — peak 2013-05-21 -> trough 2014-02-05
    (-6.69%), recovered 2014-11-26 (~1.5y)
    Cause: bond/REIT selloff on taper fears; commodities sleeve flat.
    Mechanism: treasuries and REIT sleeves gated out with lag; recovery as
    rates stabilized and sleeves re-entered.
    Recovery: ~1.5 years.
    Lesson: rate-driven (non-recession) shocks produce shallower but still
    slow-to-heal drawdowns because the trend filter exits AND re-enters
    with lag on both legs.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "aahide")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/aahide_validation.csv (written by __main__)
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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles (HIDE target sleeves + T-bill parking).
_TICKERS = {
    "treasuries": "IEF",  # 50% intermediate-term US Treasury bonds
    "reits": "VNQ",  # 25% real estate securities (REITs)
    "commodities": "DBC",  # 25% commodities
    "cash": "BIL",  # T-bill cash equivalents for negative-trend sleeves
}

# HIDE target sleeve weights (when all sleeves have a "buy" signal).
SLEEVE_WEIGHTS = {"treasuries": 0.50, "reits": 0.25, "commodities": 0.25}

MA_MONTHS = 10  # trend filter lookback (months) — ASSUMED, undisclosed by fund


# ============================================================
# ALPHA ARCHITECT HIDE MODE REGISTRY
# ============================================================
AAHIDE_MODE_REGISTRY = {
    "aahide": {
        "tickers": _TICKERS,
        "label": "Alpha Architect HIDE: 50/25/25 treasuries/REITs/commodities, per-sleeve 10m trend filter to T-bills",
        "sleeves": dict(SLEEVE_WEIGHTS),
        "ma_months": MA_MONTHS,
        "citation": (
            "Alpha Architect HIDE ETF (2022): 50% intermediate-term US "
            "Treasury bonds / 25% real estate / 25% commodities when all "
            "target asset classes have a 'buy' signal; each sleeve analyzed "
            "for positive/negative price trends on past prices and return "
            "data (moving-average and time-series momentum signals are "
            "representative examples; exact lookbacks undisclosed — 10m MA "
            "assumed); negative-trend sleeves reallocated to cash/T-bills "
            "(fund allows other sleeves too; we park in T-bills per spec). "
            "Model updated at least monthly."
        ),
    },
}

MODE_REGISTRY = AAHIDE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AAHide": ["aahide"]}

# Explicit yahoo-only sources: keep HIDE (fund ticker mentioned in docs/__main__)
# out of runner discovery so a live download cannot truncate the panel to 2022.
DATA_SOURCES = {
    "yahoo": ("IEF", "VNQ", "DBC", "BIL", "SPY"),
}


class AAHide(Algo):
    """Alpha Architect HIDE reconstruction: per-sleeve 10m-MA trend filter."""

    PRICE_TYPE = "absolute"
    # Loads own taa_prices history for the 10m sleeve MA. Runner common-start
    # truncates to BIL inception and forces ~10 months of 100% cash (FX-AAHIDE-01).
    SELF_LOADING = True

    @staticmethod
    def from_registry(mode: str = "aahide", **kwargs) -> "AAHide":
        key = mode.lower()
        if key not in AAHIDE_MODE_REGISTRY:
            raise ValueError(f"Unknown AAHide mode: {mode}")
        cfg = AAHIDE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return AAHide(
            tickers=tickers,
            mode=key,
            sleeves=kwargs.pop("sleeves", cfg["sleeves"]),
            ma_months=kwargs.pop("ma_months", cfg["ma_months"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="aahide", sleeves=None, ma_months=10, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.sleeves = dict(sleeves) if sleeves else dict(SLEEVE_WEIGHTS)
        self.ma_months = ma_months
        self.sleeve_tickers = [self.tickers[r] for r in self.sleeves]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        needed = set(self.sleeve_tickers) | {self.cash}
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        px = px[list(needed)]
        # taa_prices.csv contains calendar (weekend/holiday) rows that are
        # all-NaN for our tickers: drop them so month-end signal dates are
        # trading days. (Other panel columns may carry weekend values, so
        # the drop must happen AFTER subsetting to our tickers.)
        px = px[px.notna().any(axis=1)]
        return px

    def _compute_monthly_weights(self, px_daily):
        months = px_daily.groupby(px_daily.index.to_period("M")).tail(1).index  # last trading day
        mclose = px_daily.loc[months]

        sleeve_px = mclose[self.sleeve_tickers]
        ma = sleeve_px.rolling(self.ma_months).mean()  # 10m SMA of month-ends
        # Signal uses only data known at the month-end close (no lookahead):
        # ma at month m uses closes m-9..m, all <= decision date.
        in_trend = sleeve_px >= ma  # True = "buy" signal for the sleeve

        cols = sorted(set(self.sleeve_tickers) | {self.cash})
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        roles = list(self.sleeves.keys())
        for rdate in months:
            row_trend = in_trend.loc[rdate]
            row_px = sleeve_px.loc[rdate]
            cash_px = px_daily[self.cash].loc[rdate]
            if row_trend.isna().any() or row_px.isna().any() or not np.isfinite(cash_px):
                continue  # insufficient history — emit no weights (no zero-fill)
            for role in roles:
                t = self.tickers[role]
                if bool(row_trend[t]):
                    B.loc[rdate, t] = self.sleeves[role]
                else:
                    B.loc[rdate, self.cash] += self.sleeves[role]

        # Trim pre-history: no weights before first valid signal
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"AAHide weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        # The 10m sleeve MA needs each sleeve's own history, including the
        # months before the common start (FX-AAHIDE-01). Use the supplied
        # panel when it has every sleeve and the cash leg; otherwise read
        # the local price file, which is the full history.
        needed = set(self.sleeve_tickers) | {self.cash}
        if prices_daily is not None and needed.issubset(prices_daily.columns):
            px = prices_daily.loc[:, list(needed)].astype(float).sort_index()
            px = px[px.notna().any(axis=1)]
        else:
            px = self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in AAHIDE_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = AAHide.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})

    # Context: actual HIDE fund (price+distributions) since inception.
    try:
        import yfinance as yf

        h = yf.download("HIDE", start="2022-11-15", auto_adjust=True, progress=False)["Close"]["HIDE"].dropna()
        if len(h) > 1:
            yrs = (h.index[-1] - h.index[0]).days / 365.25
            hcagr = (h.iloc[-1] / h.iloc[0]) ** (1 / yrs) - 1
            print(f"\nActual HIDE (total return, {h.index[0].date()} -> {h.index[-1].date()}): CAGR {hcagr:.2%}")
            rows.append(
                {
                    "mode": "HIDE_actual_fund",
                    "CAGR": hcagr,
                    "Sharpe": None,
                    "MaxDD": None,
                    "start": str(h.index[0].date()),
                    "end": str(h.index[-1].date()),
                }
            )
    except Exception as e:
        print(f"\nHIDE fund fetch failed: {type(e).__name__}: {e}")

    out_path = os.path.join(DATA, "aahide_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
