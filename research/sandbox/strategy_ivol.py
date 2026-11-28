#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
IDIOSYNCRATIC VOLATILITY (Ang, Hodrick, Xing & Zhang 2006) — buy low-IVOL
stocks; high idiosyncratic volatility predicts low future returns.

SOURCE:
  - Paper: Andrew Ang, Robert J. Hodrick, Yuhang Xing & Xiaoyan Zhang
    (2006), "The Cross-Section of Volatility and Expected Returns",
    Journal of Finance, Vol. 61, No. 1, pp. 259-299.
  - Replication status: labeled reconstruction with a documented factor
    simplification (market model instead of FF3 — assumption A1).
  - What was implemented: each month-end, regress every S&P 500 stock's
    daily returns on the market (SPY) over the trailing 252 trading days;
    IVOL = std of residuals; rank ascending; long the bottom quintile
    (low IVOL), short the top quintile (high IVOL) in LS mode;
    equal-weighted within legs; monthly rebalance, next-month execution.
      * ivol_low: long-only lowest-IVOL quintile (investable).
      * ivol_ls: long low / short high IVOL quintiles (paper's spread).
  - Deviations: (1) market-model residuals, not FF3 residuals (A1 — the
    paper uses Fama-French 3-factor; the ranking is highly correlated but
    not identical); (2) 252-day estimation window (the paper rebalances
    monthly on 1-month daily windows for the 1/0/1 strategy and also
    reports 12m/12m; 252d is our documented choice A2); (3) S&P 500
    large-cap universe, not CRSP all-stocks.
  - Validation: paper (1963-2000, CRSP): value-weighted high-minus-low
    IVOL spread ≈ -1.06%/month — high IVOL stocks dramatically
    underperform. Our window (1996-02-29 -> 2026-09-30, S&P 500, runner
    path, after the Nov 2026 #40 relabel fix): ivol_low (long-only)
    12.60%/1.01/-35.65% — solid, consistent with the low-volatility
    anomaly. ivol_ls (long-short) -17.70%/-0.76/-99.74% — this DOES NOT
    reject the paper; it is INVALIDATED by survivorship bias: the dataset
    holds current constituents only, so bankrupt high-IVOL stocks are
    missing while surviving lottery-winners (TSLA/NVDA-type names) remain,
    mechanically crushing the short leg. The LS result on this dataset is
    uninterpretable as a test of Ang et al.

ALGORITHM INTUITION:
  Stocks with high idiosyncratic volatility — big stock-specific jumps
  unrelated to the market — subsequently earn abysmally low returns. The
  leading explanation is lottery preference: investors overpay for
  positively-skewed "lottery ticket" stocks, depressing their expected
  returns. Buying boring low-IVOL stocks harvests the discount others
  leave by chasing excitement.

WHEN IT WORKS:
  In normal markets where the lottery premium is priced — low-IVOL
  compounds steadily while high-IVOL names bleed. The short high-IVOL leg
  pays off most when speculative froth collapses (2000-2002, 2022).

WHEN IT DOESN'T:
  In violent speculative melt-ups (1999, 2020-2021 meme/SPAC mania) high-
  IVOL stocks can rip upward and the short leg suffers mark-to-market
  pain; the paper's effect is also weaker among large caps (our universe)
  than in the CRSP small-cap dominated sample.

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: res.B relabeled from held-during-month to decision-month so the runner's B.shift(1) applies each rebalance to the correct month (previously every rebalance was credited one month late). Internal _port/_equity unchanged.
  - Nov 2026 relabel-arithmetic fix (#40): the decision-month relabel was
    `Bm.index - MonthEnd(1)`, which assumes calendar month-end labels.
    After the Oct 2026 last-trading-day conversion it lands on non-trading
    calendar month-ends in ~30% of months (113/381), so the X reindex
    missed those rows and recorded them flat -- runner ivol_low fell to
    7.84% (Oct 16 rerun: 7.71%) while the standalone _equity still printed
    12.69%, which is why the Oct 15 "same-data unchanged" check missed it.
    Fixed to a positional shift (decision month = previous row's label);
    runner ivol_low 7.84% -> 12.60%, ivol_ls -13.59% -> -17.70%, both back
    within 0.5pp of the Oct 15 baseline.
  - Nov 2026 sandbox path fix (#40): caches resolve via ensure_cache()
    (was HERE/data/..., broken by the quarantine move to research/sandbox/).
  - The "IVOL puzzle": high idiosyncratic risk -> LOW returns contradicts
    every risk-return model; it is not explained by size, value,
    momentum, or liquidity.
  - FF3 residuals (not total vol): the effect is about firm-specific
    risk, not market exposure.
  - Robust internationally and across subperiods in the paper.

DRAWDOWN ANATOMY:
  - Mechanism: the long low-IVOL book is defensive/low-beta by
    construction; in sharp rallies it lags badly (opportunity drawdown
    vs the market, e.g., 1999, 2009 snapback, 2020 rebound). (Inferred.)
  - Short-leg squeeze: high-IVOL shorts can gap up violently on takeover
    rumors or short squeezes — idiosyncratic risk cuts both ways in the
    short term. (Inferred.)
  - Lesson: IVOL is a slow-compounding anomaly; judge it on multi-year
    Sharpe, not 12-month windows.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv row for strategy_ivol.py.
  - Run: python3 strategy_ivol.py (prints per-mode stats; plots to
    data/plots/).
  - Data: data/sp500_prices.parquet (daily closes); SPY from repo cache.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections above; stale docs are worse than no docs. Upgrading residuals to
  FF3 (needs daily FF factors) is the known improvement — it requires
  re-validation against the paper's -1.06%/month spread.
"""

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult, relabel_to_trading_days
from data.ensure_cache import ensure_cache
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "sp500_prices.parquet"],
    "csv": [],
}

# NB: no HERE-based paths (Nov 2026, #40): the quarantine move to
# research/sandbox/ broke HERE/data/... lookups, so caches resolve via
# ensure_cache(), which works identically at root and in the sandbox.

EST_WINDOW = 252  # A2: trading days for IVOL estimation
QUINTILE = 0.20

_TICKERS = {
    "universe": "S&P 500 daily closes (data/sp500_prices.parquet, 1995+)",
    "market": "SPY (market-model benchmark)",
    "cash": "none: fully-invested long-short / long-only (no defensive leg)",
}

MODE_REGISTRY = {
    "ivol_low": {"mode": "ivol_low", "tickers": dict(_TICKERS)},
    "ivol_ls": {"mode": "ivol_ls", "tickers": dict(_TICKERS)},
}
MODE_PARAMS = list(MODE_REGISTRY)


def get_spy_returns(idx):
    for cand in ["sp500_ohlcv.parquet"]:
        p = ensure_cache(cand)
        if os.path.exists(p):
            try:
                df = pd.read_parquet(p)
                if isinstance(df.columns, pd.MultiIndex) and ("Close", "SPY") in df.columns:
                    s = df[("Close", "SPY")]
                elif "SPY" in df.columns:
                    s = df["SPY"]
                else:
                    continue
                r = s.sort_index().pct_change(fill_method=None)
                r = r.reindex(idx).fillna(0.0)
                if r.abs().sum() > 0:
                    return r
            except Exception as _e:
                logging.getLogger(__name__).warning("strategy_ivol.py:131 swallowed %s: %s", type(_e).__name__, _e)
                continue
    return None


from taa_common.metrics import monthly_stats


class IdiosyncraticVolatility(Algo):
    """Ang, Hodrick, Xing & Zhang (2006): long low-IVOL, short high-IVOL.

    Modes:
      - "ivol_low": long-only lowest-IVOL quintile.
      - "ivol_ls": long low / short high IVOL quintiles.
    """

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, mode="ivol_low", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._data = None

    @classmethod
    def from_registry(cls, mode="ivol_low", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown IVOL mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    def _build_data(self, px):
        me = month_end(px[px.notna().any(axis=1)], "last")
        daily_rets = px.pct_change(fill_method=None)
        spy_r = get_spy_returns(px.index)
        if spy_r is None:
            spy_r = daily_rets.mean(axis=1)
        return (me, daily_rets, spy_r)

    def _get_data(self, prices_daily=None):
        if prices_daily is not None:
            return self._build_data(prices_daily.sort_index())
        if self._data is None:
            px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
            self._data = self._build_data(px)
        return self._data

    def _monthly_weights(self, prices_daily=None):
        me, daily_rets, spy_r = self._get_data(prices_daily)
        idx = me.index
        cols = list(me.columns)
        # month-end IVOL: std of market-model residuals, trailing 252 days
        ivol = {}
        for m in range(len(idx)):
            end = idx[m]
            start = end - pd.Timedelta(days=int(EST_WINDOW * 1.6))
            w = daily_rets.loc[start:end]
            s = spy_r.loc[start:end]
            if len(w) < EST_WINDOW * 0.7:
                continue
            valid = w.count() >= EST_WINDOW
            # market-model regression per stock: vectorized via lstsq
            X = np.column_stack([np.ones(len(s)), s.values])
            Y = w.values
            good = ~np.isnan(Y).any(axis=0)
            iv = pd.Series(np.nan, index=w.columns)
            if good.sum() > 0:
                Xg = X[~np.isnan(s.values)]
                Yg = Y[~np.isnan(s.values)][:, good]
                beta, *_ = np.linalg.lstsq(Xg, Yg, rcond=None)
                resid = Yg - Xg @ beta
                iv.iloc[np.flatnonzero(good)] = resid.std(axis=0)
            iv[~valid] = np.nan
            ivol[end] = iv
        ivol = pd.DataFrame(ivol).T

        Bm = pd.DataFrame(0.0, index=idx, columns=cols)
        for m in range(1, len(idx)):
            fdate = idx[m - 1]
            if fdate not in ivol.index:
                continue
            v = ivol.loc[fdate].dropna()
            if len(v) < 20:
                continue
            order = np.argsort(v.values)
            nq = max(1, int(len(v) * QUINTILE))
            low = [v.index[i] for i in order[:nq]]
            high = [v.index[i] for i in order[-nq:]]
            if self.mode == "ivol_ls":
                wl, wh = 1.0 / len(low), -1.0 / len(high)
                Bm.iloc[m, [cols.index(x) for x in low]] = wl
                Bm.iloc[m, [cols.index(x) for x in high]] = wh
            else:
                w = 1.0 / len(low)
                Bm.iloc[m, [cols.index(x) for x in low]] = w
        first = next((m for m in range(len(idx)) if Bm.iloc[m].abs().sum() > 1e-12), None)
        if first is None:
            return Bm.iloc[0:0]
        return Bm.iloc[first:]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        me, _, _ = self._get_data(prices_daily)
        Bm = self._monthly_weights(prices_daily)
        r = me.pct_change(fill_method=None).loc[Bm.index].fillna(0.0)
        gross = (Bm * r).sum(axis=1)
        equity = initial_wealth * (1.0 + gross).cumprod()
        # Repo Convention A: B[t] = weights decided at t. Bm above is
        # "held during month m" (= decided at end of m-1); relabel each row
        # to its decision month so the runner's B.shift(1) applies it to the
        # correct month. Without this, every rebalance was credited one
        # month late. The internal _port/_equity above are unchanged.
        # Fixed Oct 2026; relabel arithmetic fixed Nov 2026 (#40): the
        # decision month of row m is the PREVIOUS row's month-end label,
        # a positional shift. The old `Bm.index - MonthEnd(1)` assumed
        # calendar month-end labels; after the Oct 2026 last-trading-day
        # conversion it lands on non-trading calendar month-ends in
        # ~30% of months (113/381), so X.reindex() missed those rows and
        # recorded them flat (1.0) -- ivol_low fell 12.45% -> 7.71% in
        # the Oct 16 rerun while the standalone _equity (unaffected)
        # still printed 12.69%. Track W: the shift now uses the shared
        # algo.relabel_to_trading_days helper (shift_months=1), verified
        # identical to the hand-rolled spelling on the live panel.
        B_out = Bm.copy()
        B_out.index = relabel_to_trading_days(Bm.index, Bm.index, shift_months=1)
        r_full = me.pct_change(fill_method=None)
        X = (1.0 + r_full).fillna(1.0).reindex(B_out.index).fillna(1.0)
        res = AlgoResult(X, B_out, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port = gross
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        return self.run_monthly_direct(initial_wealth=initial_wealth, prices_daily=prices_daily)


def main():
    from utils_plotting import plot_standard_dashboard

    print("Idiosyncratic Volatility — Ang et al. (2006), S&P 500")
    me, _, _ = IdiosyncraticVolatility.from_registry("ivol_low")._get_data()
    bench = (me.pct_change(fill_method=None).mean(axis=1).fillna(0.0) + 1.0).cumprod()
    for mode in MODE_PARAMS:
        algo = IdiosyncraticVolatility.from_registry(mode)
        res = algo.run_monthly_direct()
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:10s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Sharpe={stats['Sharpe']:5.2f} "
            f"MaxDD={stats['MaxDD']:7.2%}"
        )
        try:
            plot_standard_dashboard(
                equity, bench.loc[equity.index], res._port.loc[equity.index], res.B, f"IVOL ({mode})"
            )
        except Exception as e:
            print(f"  plot skipped: {e}")


if __name__ == "__main__":
    main()
