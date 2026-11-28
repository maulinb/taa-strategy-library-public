#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BETTING AGAINST CORRELATION (Asness, Frazzini, Gormsen & Pedersen 2020) —
long low-correlation stocks, short high-correlation stocks.

SOURCE:
  - Paper: Cliff Asness, Andrea Frazzini, Niels Joachim Gormsen & Lasse
    Heje Pedersen (2020), "Betting Against Correlation: Testing Theories of
    the Low-Risk Effect", Journal of Financial Economics, Vol. 135, No. 3.
    SSRN: https://ssrn.com/abstract=2913508
  - Replication status: labeled reconstruction of the paper's core sort.
    The paper's full construction matches volatilities across the
    correlation-sorted legs and uses specific econometric details; we
    implement the correlation sort directly (assumption A1) and report the
    result honestly against the paper's claim.
  - What was implemented: each month-end, estimate every S&P 500 stock's
    252-day daily-return correlation vs SPY; rank ascending; long the bottom
    quintile (low correlation), short the top quintile (high correlation),
    equal-weighted within legs; monthly rebalance, next-month execution.
      * bac_ls: long-short (the paper's factor framing).
      * bac_long: long-only bottom-quintile (investable variant).
  - Deviations: (1) no explicit volatility-matching across legs (the
    paper matches leg volatilities to isolate the correlation component;
    we report the raw sort — labeled simplification A1); (2) S&P 500
    large-cap universe, not the paper's broader cross-section;
    (3) 252-day correlation window (paper uses daily data; exact window
    not extracted — documented assumption A2).
  - Validation: paper reports BAC "produces strong performance in the US
    and internationally", supporting leverage-constraint theories. Our
    window (1996-2026, S&P 500): bac_long (long-only low-correlation)
    19.15%/1.22/-50.13% — strong (survivorship caveat applies: current
    constituents backfilled). bac_ls (long-short) 1.92%/0.21/-44.43% —
    directionally positive but WEAK; does not validate the paper's
    "strong" claim. Likely causes: (1) no volatility-matching across legs
    (A1 simplification); (2) S&P 500 large caps have higher, more
    homogeneous correlations than the paper's broader cross-section,
    compressing the sort's dispersion; (3) post-2020 correlation spikes.
    Honest verdict: BAC long-short premium not confirmed on modern
    large-cap data with this simplified construction.

ALGORITHM INTUITION:
  Beta = correlation x volatility / market volatility. The low-risk (BAB)
  premium can come from either component. BAC isolates the correlation leg:
  leverage-constrained investors overweight high-beta stocks, and since
  correlation drives beta independently of volatility, low-correlation
  stocks end up underpriced relative to their risk. Buying stocks that
  zig when the market zags harvests this premium while maximizing
  diversification (low-correlation assets contribute least to variance).

WHEN IT WORKS:
  When leverage constraints bind and the low-risk premium is alive —
  historically, defensive/low-beta regimes and post-crisis recoveries where
  neglected low-correlation stocks re-rate.

WHEN IT DOESN'T:
  In strong momentum-driven bull markets where high-correlation high-beta
  stocks lead (the short leg hurts); in correlation spikes (2008, 2020)
  where all correlations converge toward 1 and the sort loses dispersion.

PAPER-UNIQUE ITEMS:
  - Decomposes BAB into BAC (correlation) + BAV (volatility); BAC is the
    novel contribution — the lottery/skewness story predicts BAC should be
    weak, but it is strong, favoring the leverage-constraint explanation.
  - BAC is related to margin debt (not sentiment), unlike idiosyncratic-
    risk factors — a testable macro prediction of the paper.
  - Volatility-matching across legs is the paper's identification trick;
    our simplification omits it (A1).

DRAWDOWN ANATOMY:
  - Mechanism: the short high-correlation leg is effectively short
    high-beta market exposure; in sharp V-shaped recoveries (2009, 2020)
    the short leg explodes upward while low-correlation longs lag —
    the classic low-risk-factor crash. (Inferred from construction.)
  - Correlation-regime risk: in 2008/2020 all pairwise correlations spiked;
    the rank spread compresses and the factor's diversification benefit
    evaporates exactly when most needed. (Inferred.)
  - Lesson: BAC is a slow-grind premium, not crash protection; size it as
    a diversifier, not a hedge.

WHERE TO FIND RESULTS:
  - Paper map: add row for "bac" in data/paper_algorithm_map.csv.
  - Run: python3 strategy_bac.py (prints per-mode stats; plots to
    data/plots/).
  - Data: data/sp500_prices.parquet (daily closes); SPY from the repo's
    price cache.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections above; stale docs are worse than no docs. The volatility-matching
  omission (A1) is the largest known gap vs the paper — implementing it
  requires re-validation. Do not present this as a full replication.
"""

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "sp500_prices.parquet", "spy_prices.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES_PATH = os.path.join(HERE, "data", "sp500_prices.parquet")

CORR_WINDOW = 252  # A2: trading days for correlation estimation
QUINTILE = 0.20

_TICKERS = {
    "universe": "S&P 500 daily closes (data/sp500_prices.parquet, 1995+)",
    "market": "SPY (correlation benchmark)",
    "cash": "none: fully-invested long-short / long-only (no defensive leg)",
}

MODE_REGISTRY = {
    "bac_ls": {"mode": "bac_ls", "tickers": dict(_TICKERS)},
    "bac_long": {"mode": "bac_long", "tickers": dict(_TICKERS)},
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"BettingAgainstCorrelation": ["bac_ls", "bac_long"]}
MODE_PARAMS = list(MODE_REGISTRY)


def load_data():
    px = pd.read_parquet(PRICES_PATH).sort_index()
    # SPY from OHLCV cache if available, else universe equal-weight mean
    spy = None
    os.path.join(HERE, "data", "sp500_ohlcv.parquet")
    return px, spy


def get_spy_returns(idx):
    """SPY daily returns aligned to idx; falls back to universe mean."""
    for cand in ["spy_prices.parquet", "sp500_ohlcv.parquet"]:
        p = os.path.join(HERE, "data", cand)
        if os.path.exists(p):
            try:
                df = pd.read_parquet(p)
                if "SPY" in df.columns:
                    s = df["SPY"]
                elif isinstance(df.columns, pd.MultiIndex) and ("Close", "SPY") in df.columns:
                    s = df[("Close", "SPY")]
                else:
                    continue
                r = s.sort_index().pct_change()
                r = r.reindex(idx).fillna(0.0)
                if r.abs().sum() > 0:
                    return r
            except Exception as _e:
                logging.getLogger(__name__).warning("strategy_bac.py:147 swallowed %s: %s", type(_e).__name__, _e)
                continue
    return None


from taa_common.metrics import monthly_stats


class BettingAgainstCorrelation(Algo):
    """Asness, Frazzini, Gormsen & Pedersen (2020): long low-correlation,
    short high-correlation stocks.

    Modes:
      - "bac_ls": long bottom quintile / short top quintile by 252d
        correlation vs SPY.
      - "bac_long": long-only bottom quintile.
    """

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, mode="bac_ls", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._data = None

    @classmethod
    def from_registry(cls, mode="bac_ls", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown BAC mode: {mode}")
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
            return self._build_data(prices_daily)
        if self._data is None:
            px, _ = load_data()
            self._data = self._build_data(px)
        return self._data

    def _monthly_weights(self, prices_daily=None):
        me, daily_rets, spy_r = self._get_data(prices_daily)
        idx = me.index
        cols = list(me.columns)
        # month-end correlation of each stock vs SPY over trailing 252 days
        # computed on daily data as of each month-end
        corr = {}
        for m in range(len(idx)):
            end = idx[m]
            start = end - pd.Timedelta(days=int(CORR_WINDOW * 1.6))
            w = daily_rets.loc[start:end]
            s = spy_r.loc[start:end]
            if len(w) < CORR_WINDOW * 0.7:
                continue
            # need >= 252 valid obs per stock
            valid = w.count() >= CORR_WINDOW
            c = w.corrwith(s)
            c[~valid] = np.nan
            corr[end] = c
        corr = pd.DataFrame(corr).T  # month-end x stock

        Bm = pd.DataFrame(0.0, index=idx, columns=cols)
        # Convention A (fixed 2026-10-12): Bm[m] = weights decided at
        # month-end m (formation uses correlation through m). The old code
        # wrote the formation at idx[m-1] into row m, so the library runner's
        # B.shift(1) applied the signal a month late (next-next-month);
        # main()'s (Bm * r) was correct. Now both agree: the runner's shift
        # (and run_monthly_direct's shift below) earns month m+1.
        for m in range(len(idx)):
            fdate = idx[m]  # formation at this month-end
            if fdate not in corr.index:
                continue
            c = corr.loc[fdate].dropna()
            if len(c) < 20:
                continue
            order = np.argsort(c.values)
            nq = max(1, int(len(c) * QUINTILE))
            low = [c.index[i] for i in order[:nq]]
            high = [c.index[i] for i in order[-nq:]]
            if self.mode == "bac_ls":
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
        # Bm[m] decided at month-end m -> earns month m+1 (one-month shift).
        gross = (Bm.shift(1) * r).sum(axis=1).fillna(0.0)
        equity = initial_wealth * (1.0 + gross).cumprod()
        res = AlgoResult((1.0 + r).fillna(1.0), Bm, initial_wealth=initial_wealth)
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

    print("Betting Against Correlation — Asness et al. (2020), S&P 500")
    me, _, _ = BettingAgainstCorrelation.from_registry("bac_ls")._get_data()
    bench = (me.pct_change(fill_method=None).mean(axis=1).fillna(0.0) + 1.0).cumprod()
    for mode in MODE_PARAMS:
        algo = BettingAgainstCorrelation.from_registry(mode)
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
                equity, bench.loc[equity.index], res._port.loc[equity.index], res.B, f"BAC ({mode})"
            )
        except Exception as e:
            print(f"  plot skipped: {e}")


if __name__ == "__main__":
    main()
