#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Sepp, A. & Lucic, V. (2026), "The Science and Practice of
    Trend-Following Systems", arXiv:2607.19497 [q-fin.ST] (2026 update;
    original SSRN 3167787, 2018). https://arxiv.org/abs/2607.19497
  - Reference implementation: https://github.com/qvmingnan/trendfollowingsystems
    (GPL-3.0; companion code released July 2026). The formulas below were
    understood from the paper + reference code; this file is an independent
    implementation written for the library's engine — no code was copied.
  - Status: RULE REPLICATION (ETF-adapted) of the paper's three complete
    trend-following systems with the paper's exact parameters:
    * EUROPEAN: continuous weights from a variance-preserving EWMA filter
      (long_span=250, short_span=20) of volatility-normalized returns
      (vol_span=33), per-instrument vol target 0.30, signal cap 3.0,
      weight cap 5.0, portfolio-level vol targeting to 15% (63-day
      covariance span), 250-day warmup.
    * AMERICAN: binary positions from the crossover of two price EWMAs
      (250/20) with ATR entry buffer (5x) and ATR trailing stops (5x),
      turtle-style; position size fixed at inception
      (0.01 * price / TR, capped at 10x); TR = 33-day mean absolute price
      change; 250-day warmup; same 15% portfolio vol targeting.
    * TSMOM: normalized sum of signs of volatility-normalized period
      returns — non-overlapping 10-day blocks, sqrt(10)-normalized block
      means of return signs, sqrt(10)-normalized 10-block rolling mean,
      vol_span=33, per-instrument vol target 0.00435, 250-day warmup;
      same 15% portfolio vol targeting.
  - Our deviations:
    (a) Universe: 26 liquid multi-asset ETFs (equities/bonds/commodities/
        FX/REIT) vs the paper's 84 futures contracts (1960-2026). The
        paper's headline numbers are futures-based and NOT expected to
        replicate on ETFs.
    (b) 0 bps transaction costs (paper: volume-based costs) and no 2/20
        fees; log returns for signal construction, simple returns for P&L.
    (c) Portfolio-level 15% vol targeting applied to all three systems for
        comparability (paper applies it to the European system; the
        American/TSMOM comparison vs SG Trend is net of costs and fees).
    (d) EWMA initialized at the first valid observation (matches the
        reference's init_value convention); vol estimates lagged by one
        day (no lookahead).
  - Validation: paper's European LS(250,20): Sharpe 1.10 at 15.2% realized
    vol, net of volume-based costs, 84 futures 1960-2026; three systems
    ~80% correlated with SG Trend; net Sharpes 0.47/0.50/0.55 vs 0.47 SG
    Trend. Ours (26 liquid ETFs, 2008->2026, 0 costs, 15% port vol target):
    European 9.13%/0.65/-28.29% @ 15.2% vol; American 12.82%/0.87/-23.23%;
    TSMOM 10.87%/0.75/-27.43%. Inter-system return correlations
    0.80-0.94, matching the paper's "strongly correlated" claim — the
    key structural validation that the three implementations are the
    paper's systems. Lower Sharpes than the paper are expected: 26 ETFs
    are far more correlated than 84 futures and the window is shorter.

ALGORITHM INTUITION:
  Three faces of the same bet — that volatility-normalized returns have
  positive low-frequency autocorrelation ("trend persistence"). The
  European system is the continuous filter version: it goes long when the
  slow EWMA of normalized returns exceeds the fast EWMA, sized inversely
  to current vol. The American system is the turtle version: binary
  in/out on moving-average crossovers with ATR-based entries and
  ratcheting trailing stops. TSMOM is the Moskowitz-Ooi-Pedersen
  generalization: vote across 10 past 10-day blocks by the sign of each
  block's normalized return. The paper's closed form shows all three
  harvest the same spectral mass — hence their ~80% mutual correlation.

WHEN IT WORKS:
  Persistent multi-month trends with low-frequency autocorrelation —
  the 2008 crisis unwind, the 2020-2021 reflation, sustained FX/bond
  trends. Works when trends last longer than the 250-day filter's
  effective memory and vol stays well-behaved enough for the vol
  targeting to size positions sensibly.

WHEN IT DOESN'T:
  Sharp reversals and whipsaw regimes: the 250-day filter is slow to turn,
  and the American system's trailing stops lock in give-back. Range-bound
  markets bleed the European system via signal chop (the paper's AR-1
  "knife edge": at realistic costs, short-memory alpha sits below
  break-even at every span). Correlation shocks break the portfolio-level
  vol targeting (the 63-day covariance lags the regime change).

PAPER-UNIQUE ITEMS:
  - The variance-preserving EWMA filter: the long-short filter difference
    is scaled so the signal has unit variance under white noise, which is
    what makes the paper's closed-form Sharpe (in terms of the return
    autocorrelation function + drift) exact rather than fitted.
  - The closed-form Sharpe as a function of (rho, drift, kurtosis) with
    0.99 pooled correlation to realized Sharpes across 84 contracts — the
    paper's central theoretical contribution; not re-implemented here
    (this file implements the three trading systems, not the analytics).
  - TSMOM generalizes MOP to arbitrary period length L and lookback M;
    the paper's empirical config is L=10 days, M=10 periods.
  - Positive skewness of aggregated TF returns is structural (closed form
    under white noise, peaks near half the filter span) — a checkable
    property of our implementation.

DRAWDOWN ANATOMY:
  - Episode: trend reversals (e.g., March 2020, 2022 bond unwind). Slow
    filters hold the old trend into the reversal; the American system's
    trailing stops convert open profits into realized give-back. Expect
    the European system to draw down as the 250-day filter re-weights.
    [inferred from strategy type]
  - Episode: 2015-2016 / 2018 chop. Whipsaw without trend: signals flip
    faster than the filter memory, vol targeting deleverages into the
    chop. The paper's AR-1 analysis says costs decide the sign here.
    [inferred from strategy type]
  - Lesson: trend-following is long crisis alpha and short whipsaw; the
    15% vol target does not cap drawdowns, it only scales them.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Strategy file: strategy_sepplucic.py (promoted from
    research/sandbox/sandbox_strategy_sepplucic.py 2026-10-15).
  - Source numbers: arXiv:2607.19497 (European LS(250,20) Sharpe 1.10 @
    15.2% vol, 84 futures, 1960-2026, net of volume costs).
  - Paper map row: sepplucic in data/paper_algorithm_map.csv.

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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AGG",
        "BND",
        "DBC",
        "DIA",
        "EEM",
        "EFA",
        "EMB",
        "FXE",
        "FXY",
        "GLD",
        "GSG",
        "HYG",
        "IEF",
        "IWM",
        "LQD",
        "QQQ",
        "SHY",
        "SLV",
        "SPY",
        "TIP",
        "TLT",
        "USO",
        "UUP",
        "VEA",
        "VNQ",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
# When promoted to repo root, HERE is the repo root itself.
REPO_ROOT = HERE

# Paper's multi-asset ETF adaptation universe (26 liquid ETFs).
UNIVERSE = [
    "SPY",
    "QQQ",
    "IWM",
    "DIA",
    "EFA",
    "EEM",
    "VEA",
    "VWO",  # equities
    "TLT",
    "IEF",
    "SHY",
    "LQD",
    "HYG",
    "TIP",
    "AGG",
    "BND",
    "EMB",  # bonds
    "GLD",
    "SLV",
    "USO",
    "DBC",
    "GSG",  # commodities
    "VNQ",  # REIT
    "UUP",
    "FXE",
    "FXY",  # FX
]
ANNUALIZATION = 260.0


def _load_prices(cols=None) -> pd.DataFrame:
    if cols is None:
        cols = list(UNIVERSE)
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"),
        usecols=["Date"] + list(cols),
        parse_dates=["Date"],
    ).sort_values("Date")
    px = df.set_index("Date")[list(cols)]
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    return px.replace(0, np.nan)


def _ewm(s: pd.DataFrame, span: float) -> pd.DataFrame:
    """EWMA (adjust=False), initialized at first valid obs (paper convention)."""
    return s.ewm(span=span, adjust=False, min_periods=1).mean()


def _ewm_vol_daily(rets: pd.DataFrame, span: int) -> pd.DataFrame:
    """Lagged EWMA daily volatility (no lookahead)."""
    var = (rets**2).ewm(span=span, adjust=False, min_periods=span // 2).mean()
    return np.sqrt(var.shift(1))


def _portfolio_leverage(port_rets: pd.Series, span: int, target_vol: float) -> pd.Series:
    """Scale factor to target annualized portfolio vol (lagged 63d EWMA var)."""
    var = (port_rets**2).ewm(span=span, adjust=False, min_periods=span // 2).mean().shift(1)
    lev = target_vol / np.sqrt(ANNUALIZATION * var.replace(0, np.nan))
    return lev.fillna(0.0)


def _european_weights(
    prices: pd.DataFrame, long_span=250, short_span=20, vol_span=33, vol_target=0.30, signal_cap=3.0, weight_cap=5.0
) -> pd.DataFrame:
    """European system, exactly per Sepp & Lucic's documented implementation.

    1. Log returns l_t (first row NaN).
    2. z_t = l_t / sigma_{t-1}, sigma = lagged EWMA vol (span 33).
    3. Signal: variance-preserving long-short filter
       S_t = (aL_t - aS_t)/Q, aL/aS = zero-initialized geometric sums with
       decay nu = 1 - 2/(span+1) (LONG leg minus SHORT leg), Q^2 =
       1/(1-nuL^2) + 1/(1-nuS^2) - 2/(1-nuL*nuS)  [unit variance under iid].
       NOTE: these are RAW geometric sums (steady-state gain 1/(1-nu)),
       not mean-normalized EWMs — the slow leg dominates in a steady trend,
       which is what makes slow-minus-fast trend-following.
    4. w_t = S_t * vol_target / (sqrt(260) * sigma_t), sigma UNLAGGED.
    """
    r = np.log(prices / prices.shift(1))
    vold_lag = _ewm_vol_daily(r, vol_span)  # lagged (for z)
    vold = np.sqrt((r**2).ewm(span=vol_span, adjust=False, min_periods=vol_span // 2).mean())  # unlagged (for w)
    z = r / vold_lag.replace(0, np.nan)

    nuL = 1.0 - 2.0 / (long_span + 1.0)
    nuS = 1.0 - 2.0 / (short_span + 1.0)
    Q = np.sqrt(1.0 / (1 - nuL**2) + 1.0 / (1 - nuS**2) - 2.0 / (1 - nuL * nuS))

    zv = z.values
    aL = np.zeros_like(zv)
    aS = np.zeros_like(zv)
    # zero-initialized geometric sums; NaN z carries the decayed state (no update)
    for t in range(1, len(zv)):
        zt = np.where(np.isfinite(zv[t]), zv[t], 0.0)
        aL[t] = zt + nuL * aL[t - 1]
        aS[t] = zt + nuS * aS[t - 1]
    S = pd.DataFrame((aL - aS) / Q, index=z.index, columns=z.columns)
    S = S.where(z.notna(), 0.0)  # no signal before data starts
    signal = S.clip(-signal_cap, signal_cap)
    w = (vol_target / (vold * np.sqrt(ANNUALIZATION)).replace(0, np.nan)).mul(signal)
    return w.clip(-weight_cap, weight_cap).fillna(0.0)


def _american_weights(
    prices: pd.DataFrame,
    long_span=250,
    short_span=20,
    vol_span=33,
    risk_mult=0.01,
    weight_cap=10.0,
    stop_mult=5.0,
    signal_mult=5.0,
) -> pd.DataFrame:
    long_e = _ewm(prices, long_span)
    short_e = _ewm(prices, short_span)
    tr = prices.diff().abs().rolling(vol_span, min_periods=vol_span // 2).mean()
    return pd.DataFrame(
        {
            c: _american_col(prices[c], long_e[c], short_e[c], tr[c], risk_mult, weight_cap, stop_mult, signal_mult)
            for c in prices.columns
        },
        index=prices.index,
    ).fillna(0.0)


def _american_col(p, le, se, trv, risk_mult, weight_cap, stop_mult, signal_mult):
    p, le, se, trv = p.values, le.values, se.values, trv.values
    w = np.zeros(len(p))
    pos, stop = 0.0, 0.0
    for t in range(1, len(p)):
        if not (np.isfinite(p[t]) and np.isfinite(le[t]) and np.isfinite(se[t])):
            w[t] = pos
            continue
        tr_lag = trv[t - 1]
        if not (np.isfinite(tr_lag) and tr_lag > 0):
            w[t] = pos
            continue
        up = se[t] > le[t] + signal_mult * tr_lag
        dn = se[t] < le[t] - signal_mult * tr_lag
        if pos == 0.0:
            if up:
                pos = min(risk_mult * p[t] / tr_lag, weight_cap)
                stop = p[t] - stop_mult * tr_lag
            elif dn:
                pos = -min(risk_mult * p[t] / tr_lag, weight_cap)
                stop = p[t] + stop_mult * tr_lag
        elif pos > 0.0:
            if p[t] < stop and not up:
                pos, stop = 0.0, 0.0
            else:
                stop = max(p[t] - stop_mult * tr_lag, stop)
        else:
            if p[t] > stop and not dn:
                pos, stop = 0.0, 0.0
            else:
                stop = min(p[t] + stop_mult * tr_lag, stop)
        w[t] = pos
    return w


def _tsmom_weights(prices: pd.DataFrame, block=10, nblocks=10, vol_span=33, vol_target=0.00435) -> pd.DataFrame:
    r = np.log(prices / prices.shift(1))
    vold = _ewm_vol_daily(r, vol_span)
    x = r / vold.replace(0, np.nan)
    sgn = np.sign(x)
    # Causal trailing blocks: block signal sampled every `block` days, each
    # from the trailing `block`-day mean of signs (no lookahead: the block
    # ending day t uses only days t-block+1..t). The paper's reference
    # resamples at integer index with a trailing window; a centered/forward
    # block would leak future returns into the signal.
    is_boundary = np.arange(len(sgn)) % block == block - 1
    blk_sig = np.sqrt(block) * sgn.rolling(block, min_periods=block).mean()
    at_b = blk_sig[is_boundary]
    sig_b = at_b.rolling(nblocks, min_periods=nblocks).mean() * np.sqrt(nblocks)
    sig = sig_b.reindex(sgn.index).ffill()
    w = (vol_target / vold).mul(sig)
    return w.fillna(0.0)


# ============================================================
# SEPP-LUCIC MODE REGISTRY
# ============================================================
SEPP_MODE_REGISTRY = {
    "sepplucic_european": {
        "label": "European EWMA-filter trend system LS(250,20), 15% port vol",
        "system": "european",
        "tickers": {"universe": list(UNIVERSE)},
        "citation": (
            "Sepp & Lucic (2026) arXiv:2607.19497: European system, "
            "long_span=250, short_span=20, vol_span=33, vol_target=0.30, "
            "signal_cap=3.0, weight_cap=5.0, portfolio vol 15% (63d span). "
            "Paper: Sharpe 1.10 @ 15.2% vol, 84 futures 1960-2026, net."
        ),
    },
    "sepplucic_american": {
        "label": "American dual-EWMA crossover + ATR stops, 15% port vol",
        "system": "american",
        "tickers": {"universe": list(UNIVERSE)},
        "citation": (
            "Sepp & Lucic (2026) arXiv:2607.19497: American system, "
            "EWMA 250/20 crossover, 5x ATR entry buffer, 5x ATR trailing "
            "stop, risk 0.01*price/TR, portfolio vol 15% (63d span). "
            "Paper: net Sharpe 0.50 vs 0.47 SG Trend."
        ),
    },
    "sepplucic_tsmom": {
        "label": "TSMOM sign-sum (10d x 10 blocks), 15% port vol",
        "system": "tsmom",
        "tickers": {"universe": list(UNIVERSE)},
        "citation": (
            "Sepp & Lucic (2026) arXiv:2607.19497: TSMOM, 10-day blocks x "
            "10, vol_span=33, vol_target=0.00435, portfolio vol 15%. "
            "Paper: net Sharpe 0.55 vs 0.47 SG Trend."
        ),
    },
}

MODE_REGISTRY = SEPP_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SeppLucic": ["sepplucic_european", "sepplucic_american", "sepplucic_tsmom"]}
WARMUP = 250


@dataclass
class SeppLucicResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class SeppLucic(Algo):
    """Sepp & Lucic (2026) trend-following systems, ETF-adapted."""

    def __init__(self, system="european", mode="sepplucic_european", tickers=None, **kwargs):
        super().__init__(min_history_days=WARMUP + 5, **kwargs)
        self.system = system
        self.mode = mode
        t = dict(tickers) if tickers is not None else dict(SEPP_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.universe = list(t["universe"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SeppLucic":
        key = mode.lower()
        if key not in SEPP_MODE_REGISTRY:
            raise ValueError(f"Unknown Sepp-Lucic mode: {mode}")
        cfg = SEPP_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return SeppLucic(system=cfg["system"], tickers=kwargs.pop("tickers", cfg["tickers"]), mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> SeppLucicResults:
        prices = _load_prices(self.universe)
        cols = [t for t in self.universe if t in prices.columns]
        prices = prices[cols].ffill()
        # No zero-filling through warmup: first valid date needs full history.
        first_valid = prices.notna().all(axis=1)
        start = first_valid.idxmax() if first_valid.any() else prices.index[0]

        if self.system == "european":
            W = _european_weights(prices)
        elif self.system == "american":
            W = _american_weights(prices)
        else:
            W = _tsmom_weights(prices)

        # Portfolio-level vol targeting to 15% (lagged; paper's European config).
        rets = prices.pct_change()
        gross = (W.shift(1) * rets).sum(axis=1)
        lev = _portfolio_leverage(gross, 63, 0.15)
        W = W.mul(lev, axis=0)

        W = W.loc[start:].fillna(0.0)
        warm_start = W.index[WARMUP] if len(W) > WARMUP else W.index[-1]
        W = W.loc[warm_start:]  # never emit pre-warmup weights

        Xg = prices.pct_change().add(1.0).fillna(1.0).loc[W.index]
        port = (W.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return SeppLucicResults(B=W, X=Xg, equity=equity)


__all__ = ["SeppLucic", "SEPP_MODE_REGISTRY", "SeppLucicResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        vol = float(r.std() * np.sqrt(252.0))
        maxdd = float((eq / eq.cummax() - 1.0).min())
        skew = float(r.skew())
        return cagr, sharpe, vol, maxdd, skew

    for _smoke_mode in SEPP_MODE_REGISTRY:
        _smoke_algo = SeppLucic.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _v, _d, _k = _stats(_res.equity)
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} vol={_v:.1%} "
            f"MaxDD={_d:.2%} skew={_k:.2f} (n={len(_res.equity)})"
        )
    print("paper European LS(250,20): Sharpe 1.10 @ 15.2% vol (84 futures, 1960-2026, net)")
