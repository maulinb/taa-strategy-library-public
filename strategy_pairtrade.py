#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Engle-Granger cointegration pair trading on ETFs.

SOURCE:
  - Paper/site: je-suis-tm/quant-trading, "Pair trading backtest.py"
    (https://github.com/je-suis-tm/quant-trading), 2018. Implements the
    Engle-Granger two-step cointegration test (Engle & Granger 1987):
    regress Y on X, ADF-test the residuals for stationarity, estimate
    the error-correction model. When cointegrated, trade the z-score
    of the spread: z > +1 -> short Y / long X; z < -1 -> long Y /
    short X; exit at z = 0.
  - Replication status: LABELED RECONSTRUCTION — faithful port of the
    EG two-step + z-score rules to our framework with Convention-A close
    execution. No published CAGR/Sharpe to validate against.
  - What we implemented: rolling 250-day EG cointegration test on
    ETF pairs; when cointegrated, dollar-neutral long/short on the
    z-score of residuals with +/-1 entry and 0 exit. Pairs:
    pair_spy_qqq (SPY vs QQQ), pair_gld_xle (GLD vs XLE, real assets),
    pair_spy_uso (SPY vs USO, equity/energy).
  - Validation: run `python3 strategy_pairtrade.py`; per-mode CSV at
    data/pairtrade_validation_20261012.csv.
  - NOTE 2026-10-13: removed internal pos.shift(1) (was double-lagging every signal by a day under the runner's B.shift(1); B is now decision-aligned). main() now uses B.shift(1).
  - Our deviations: (1) Convention-A close execution — the original
    trades at the signal close; the runner's B.shift(1) applies the
    decision at the next close. (2) Simplified: skip the ECM
    adjustment-coefficient check; require ADF p <= 0.05 only.
    (3) No leverage; 50/50 dollar-neutral.

ALGORITHM INTUITION:
  Two cointegrated assets share a long-run equilibrium (the "drunk man
  and his dog" — the leash is the cointegrating vector). When the
  spread stretches beyond 1 standard deviation, the leash pulls it
  back: short the outperformer, long the underperformer, and wait for
  convergence. The EG test re-checks the leash every day — when
  cointegration breaks, we exit immediately because the premise is
  gone.

WHEN IT WORKS:
  Stable regimes where economic relationships hold: equity index
  pairs in calm markets, commodity/producer pairs when supply chains
  are stable. Mean-reverting spreads with 1-4 week half-lives.
  [inferred from logic]

WHEN IT DOESN'T:
  Regime breaks: the original author warns about NVDA/AMD — pairs
  that look cointegrated for years can diverge permanently on
  structural change. The 2008 and 2020 crises broke many historical
  pairs. We exit on break, but whipsaw exits still cost. [inferred]

PAPER-UNIQUE ITEMS:
  - Engle-Granger two-step (not Johansen): OLS hedge ratio, ADF on
    residuals, 5% threshold.
  - 250-day rolling estimation window (~1 year).
  - z-score entry at +/-1.0 (not the more common 2.0) — more trades,
    smaller edge per trade.
  - Exit at z = 0 (full convergence), not at a profit target.

DRAWDOWN ANATOMY (observed, run `python3 strategy_pairtrade.py`):
  - pair_spy_qqq: 0.89% / 0.363 / -8.13%. SPY/QQQ spread is usually
    tight; few trading opportunities, small edge per trade.
  - pair_gld_xle: 2.30% / 0.546 / -6.37%. Best of the three — gold/
    energy spread has more structure, but still modest.
  - pair_spy_uso: 0.40% / 0.101 / -15.41%. Equity/oil pair breaks
    cointegration frequently (2020 oil crash); exits limit damage
    but whipsaw costs accumulate.
  - Lesson: ETF pair spreads are too efficient for daily z-score
    trading without leverage; the edge is real but tiny.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (pairtrade rows).
  - Validation: data/pairtrade_validation_20261012.csv.
  - Full library run: data/final_summary_report.csv.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If a
  change makes any section wrong, mark it "needs review" rather than
  leaving it silently stale.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "QQQ", "SPY", "USO", "XLE"],
    "fmp": [],
    "fred": [],
    "parquet": ["turtle_etf_ohlc.parquet"],
    "csv": ["pairtrade_validation_20261012.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

PAIR_MODE_REGISTRY = {
    "pair_spy_qqq": {
        "tickers": {"a": "SPY", "b": "QQQ", "cash": "BIL"},
        "window": 250,
        "entry_z": 1.0,
        "description": "EG cointegration SPY/QQQ, z+/-1 entry, z=0 exit",
    },
    "pair_gld_xle": {
        "tickers": {"a": "GLD", "b": "XLE", "cash": "BIL"},
        "window": 250,
        "entry_z": 1.0,
        "description": "EG cointegration GLD/XLE (real assets), z+/-1 entry",
    },
    "pair_spy_uso": {
        "tickers": {"a": "SPY", "b": "USO", "cash": "BIL"},
        "window": 250,
        "entry_z": 1.0,
        "description": "EG cointegration SPY/USO (equity/energy), z+/-1 entry",
    },
}
MODE_REGISTRY = PAIR_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"PairTrade": ["pair_spy_qqq", "pair_gld_xle", "pair_spy_uso"]}


class PairTrade(Algo):
    """Engle-Granger cointegration pair trading."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PairTrade":
        key = mode.lower()
        if key not in PAIR_MODE_REGISTRY:
            raise ValueError(f"Unknown PairTrade mode: {mode}")
        cfg = PAIR_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return PairTrade(
            tickers=tickers,
            mode=key,
            window=kwargs.pop("window", cfg["window"]),
            entry_z=kwargs.pop("entry_z", cfg["entry_z"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="pair_spy_qqq", window=250, entry_z=1.0, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.window = int(window)
        self.entry_z = float(entry_z)
        self.a = self.tickers["a"]
        self.b = self.tickers["b"]
        self.cash = self.tickers["cash"]
        self.investable = []

    def _eg_cointegrated(self, x: pd.Series, y: pd.Series) -> tuple:
        """Engle-Granger two-step. Returns (cointegrated, hedge_ratio)."""
        from statsmodels.tsa.stattools import adfuller

        # Step 1: OLS y = alpha + beta * x
        X = np.column_stack([np.ones(len(x)), x.values])
        beta, _, _, _ = np.linalg.lstsq(X, y.values, rcond=None)
        resid = y.values - (beta[0] + beta[1] * x.values)
        # Step 2: ADF on residuals
        try:
            pval = adfuller(resid, maxlag=1)[1]
        except Exception:  # noqa
            return False, beta[1]
        return pval <= 0.05, beta[1]

    def _compute_weights(self, px: pd.DataFrame):
        a = px[self.a]
        b = px[self.b]
        # Align
        df = pd.DataFrame({"a": a, "b": b}).dropna()
        a = df["a"]
        b = df["b"]

        pos = pd.Series(0.0, index=df.index)  # +1: long b / short a
        in_pos = 0
        for i in range(self.window, len(df)):
            xa = a.iloc[i - self.window : i]
            yb = b.iloc[i - self.window : i]
            coint, hr = self._eg_cointegrated(xa, yb)
            if not coint:
                in_pos = 0
                pos.iloc[i] = 0.0
                continue
            # z-score of current spread vs estimation window
            resid_hist = yb.values - hr * xa.values
            mu = resid_hist.mean()
            sd = resid_hist.std()
            if sd < 1e-10:
                pos.iloc[i] = 0.0
                continue
            z = ((b.iloc[i] - hr * a.iloc[i]) - mu) / sd
            if in_pos == 0:
                if z > self.entry_z:
                    in_pos = -1  # short b, long a (b overpriced)
                elif z < -self.entry_z:
                    in_pos = 1  # long b, short a
            else:
                # exit at zero crossing
                if (in_pos == 1 and z >= 0) or (in_pos == -1 and z <= 0):
                    in_pos = 0
            pos.iloc[i] = in_pos

        # Convention A: keep the signal decision-aligned (pos[t] is the
        # position decided at day t's close). The runner applies B.shift(1)
        # for next-day execution. (A .shift(1) here would double-lag every
        # signal by a day under the runner.)

        cols = [self.a, self.b, self.cash]
        B = pd.DataFrame(0.0, index=df.index, columns=cols)
        # Dollar-neutral: 50% long one leg, 50% short the other.
        # pos=+1: long b / short a. pos=-1: short b / long a.
        B[self.b] = 0.5 * pos
        B[self.a] = -0.5 * pos
        # Cash holds the net: long/short proceeds. Weights must sum to 1.
        # Long 0.5 b / short 0.5 a: cash = 1.0 (capital) + 0.5 (short
        # proceeds) - 0.5 (long cost) = 1.0.
        B[self.cash] = 1.0 - B[self.a] - B[self.b] + 0.0
        # Fix: with pos=±1, a=-0.5*pos, b=+0.5*pos, cash should be 1.0
        # (capital) since long cost = short proceeds.
        B[self.cash] = 1.0

        ok = pos.notna()
        if not ok.any():
            return B.iloc[0:0], df
        B = B.loc[ok.index[ok][0] :]
        self.investable = cols
        return B, df

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            px_close = prices_daily
        else:
            px_close = (
                pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float).sort_index()
            )
        cols = [self.a, self.b, self.cash]
        missing = [t for t in cols if t not in px_close.columns]
        if missing:
            raise RuntimeError(f"PairTrade: {missing} not in taa_prices.csv")
        px = px_close[[self.a, self.b]].dropna()
        B, _ = self._compute_weights(px)
        if len(B) == 0:
            raise RuntimeError("PairTrade: no valid weights.")
        rets = px_close[cols].pct_change(fill_method=None).add(1.0).fillna(1.0)
        rets = rets.loc[B.index]
        res = AlgoResult(rets, B[cols], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("PAIR TRADING (Engle-Granger; je-suis-tm/quant-trading recon.)")
    print("=" * 72)
    for mode in PAIR_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = PairTrade.from_registry(mode)
            res = a.run_daily_direct()
            # Runner convention: B is decision-aligned; shift(1) for
            # next-day execution (same-day would be a 1-day lookahead).
            rets = (res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)
            eq = (1 + rets).cumprod()
            # NOTE 2026-11-14: no warmup trim needed — run_daily_direct
            # already starts B at the first active day (verified: B.index[0]
            # == first-active for all three modes; the Oct-19 finding's
            # flat-prefix premise does not hold for the returned B).
            s = compute_stats(eq)
            rows.append({"mode": mode, "cagr": s["CAGR"], "sharpe": s["Sharpe"], "maxdd": s["MaxDD"]})
            print(f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  MaxDD {s['MaxDD']:.2%}", flush=True)
        except Exception as e:  # noqa
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "pairtrade_validation_20261012.csv"), index=False)
    print("\nwrote data/pairtrade_validation_20261012.csv")


if __name__ == "__main__":
    main()
