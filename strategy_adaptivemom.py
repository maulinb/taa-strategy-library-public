#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Original research — cross-sectional adaptive momentum experiment
    (Oct 10, 2026). Related: strategy_adapmom.py (time-series vol-adaptive 4m/8m/12m
    on binary SPY/BIL, original research Oct 10, 2026); Jegadeesh & Titman (1993)
    cross-sectional momentum; Kaufman efficiency ratio (1995).
  - URL: n/a (original research)
  - Status: original research
  - What we implemented: 10-ETF cross-sectional momentum, monthly rebalance,
    hold top-3 by a momentum measure whose lookback ADAPTS per regime/asset,
    with an absolute-momentum gate to BIL. Four modes: VIX-regime lookback,
    per-asset trend-strength (efficiency-ratio) lookback, 3m/6m/12m ensemble
    rank blend, and a fixed 12-1 control with identical mechanics.
  - Our deviations: n/a - original research.
  - Validation: 2007-06 -> 2026-10 (BIL inception), monthly, 2bps:
    trendstrength 8.78%/0.557/-25.44% (TO 4.8x), fixed12 8.70%/0.540/-26.39%
    (TO 2.7x), volregime 8.57%/0.523/-27.54% (TO 3.7x),
    ensemble 8.36%/0.506/-26.79% (TO 3.2x); SPY same-window
  - 2026-10-13 audit fix: removed the in-code .ffill().shift(1); B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted
    (one extra stale day at each month start). Quoted figures pre-date the
    fix; re-validate on the next full run.
    10.75%/0.546/-55.19%. Verdict: adaptation ~wash vs fixed 12-1 at
    higher turnover; all modes trail SPY on CAGR, beat it on MaxDD.

ALGORITHM INTUITION:
  Fixed 12-1 momentum assumes one lookback fits all markets. The bet here is
  that the *right* lookback depends on conditions: after a vol spike, old
  12-month trends are stale and a 3-month window reacts faster; in calm
  trending markets, the 12-month window rides the trend without whipsaw.
  Two adaptation schemes are tested against a fixed-12 control and against
  the "don't choose" ensemble (blend all three windows). Cross-sectional
  ranking (pick the best 3 of 10 ETFs) is used instead of binary SPY/BIL so
  the test is about lookback selection, not market timing.

WHEN IT WORKS:
  Regime-switching helps most at volatility turning points: the 2020 crash/
  rebound and 2022 bear market are the showcase episodes, where a 12m window
  stays short too long (2020 rebound) or a 3m window whipsaws (2022 chop).
  The ensemble should dominate in mixed regimes where no single window is
  consistently right.

WHEN IT DOESN'T:
  In steady trends (2013-2019, 2023-2024) adaptation adds turnover without
  edge — fixed 12m wins by doing less. If the regime signal (VIX thresholds)
  is mistimed, the switcher can hold the wrong window at exactly the wrong
  moment. More parameters = more overfitting surface; the honest prior is
  that the ensemble beats the switchers.

PAPER-UNIQUE ITEMS:
  - Universe: SPY, QQQ, IWM, EFA, EEM, TLT, IEF, GLD, DBC, VNQ (10 ETFs);
    BIL as the absolute-momentum fallback leg.
  - Lookbacks: 3m / 6m / 12m, all with a 1-month skip (12-1 convention):
    momK at month-end d = P_{d-1} / P_{d-K-1} - 1.
  - VIX regime cutoffs (OUR SPEC, trailing month-end VIX close):
    VIX < 15 -> 12m window; 15 <= VIX <= 25 -> 6m; VIX > 25 -> 3m.
  - Trend strength: Kaufman efficiency ratio over trailing 252 trading days,
    ER = |P_t - P_{t-252}| / sum(|daily changes|); ER > 0.30 -> trending ->
    rank by 12m momentum, else choppy -> rank by 3m momentum. Cutoff 0.30 is
    OUR SPEC (Kaufman suggests ~0.3 as a trend/chop boundary).
  - Ensemble: per-asset average of cross-sectional ranks across mom3/mom6/
    mom12 (rank 1 = best); hold top-3 by average rank.
  - Absolute gate: an asset is only eligible if its *ranking* momentum > 0;
    if fewer than 1 eligible asset, hold 100% BIL that month.
  - Monthly rebalance, top-3 equal weight, 2bps one-way cost in validation.

DRAWDOWN ANATOMY (observed, 2007-06 -> 2026-10 validation):
  Full-sample MaxDD sits at -25% to -28% across modes (vs -55% SPY) — the
  cross-sectional rotation plus the BIL gate avoids buy-hold's worst, but
  no mode avoids momentum's own crash episodes:
  - 2022 grinding bear: the worst relative episode. fixed12 lost only
    -7.4% (12m window stayed defensively positioned); the adapters
    whipsawed badly — volregime -16.4%, ensemble -15.6%, trendstrength
    -12.6%. Shortening the window into chop meant rotating into
    false rallies. Mechanism: fast windows chase; chop punishes chasing.
  - 2020 V-crash/rebound: the adapters' showcase. ensemble +23.1%,
    trendstrength +18.8%, volregime +16.6% vs fixed12 +12.9%. The 3m
    window caught the rebound rotation while 12m lagged in defensives.
  - 2008-09: volregime +23.5% and trendstrength +19.8% (short windows
    dodged the 2008 winners-then-losers trap); fixed12 only +2.8%.
  Lesson: adaptation helps in V-shaped reversals, hurts in grinding chop;
  full-sample it nets to roughly a wash at higher turnover.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (adaptivemom rows).
  - Validation table: printed by `python strategy_adaptivemom.py`
    (also cached to data/adaptivemom_validation_<date>.csv).
  - Plots: plots/ via utils_plotting (standard dashboard).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections above; stale docs are worse than no docs. The VIX cutoffs (15/25)
  and the ER cutoff (0.30) are free parameters — any change must be labeled
  in PAPER-UNIQUE ITEMS and re-validated against the fixed-12 control before
  committing. Never emit weights before the momentum windows exist (no
  pre-history backfill); never ffill momentum across assets with missing
  history. Mark "needs review" over wrong.
"""

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "IEF",
        "IWM",
        "QQQ",
        "SPY",
        "TLT",
        "VNQ",
        "^VIX",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["adaptivemom_validation_20261010.csv", "vix_cache.csv"],
}

logger = logging.getLogger(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))
VIX_CACHE = os.path.join(HERE, "data", "vix_cache.csv")

# Per-algorithm ticker roles — the single place to update tickers for AdaptiveCrossMomentum.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals. Role names are AdaptiveCrossMomentum-specific.
_TICKERS = {
    "cash": "BIL",  # fallback when no momentum picks qualify
    "vix": "^VIX",  # vol-regime signal
}

# ----------------------------------------------------------------------------
# CONFIG
# ----------------------------------------------------------------------------
UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC", "VNQ"]
INVESTABLE = UNIVERSE + [_TICKERS["cash"]]
TOP_N = 3
COST_BPS = 0.0002  # 2bps one-way, applied in validation

# VIX regime cutoffs -> lookback months (OUR SPEC)
VIX_CALM = 15.0  # VIX < 15  -> 12m window
VIX_STRESS = 25.0  # VIX > 25  -> 3m window; between -> 6m

# Efficiency-ratio trend/chop cutoff (OUR SPEC; Kaufman ~0.3 boundary)
ER_TREND = 0.30

MODE_PARAMS = {
    "adaptmom_volregime": {
        "tickers": _TICKERS,
        "desc": "VIX-regime lookback: VIX<15 -> 12m, 15-25 -> 6m, >25 -> 3m",
    },
    "adaptmom_trendstrength": {
        "tickers": _TICKERS,
        "desc": "Per-asset efficiency ratio: ER>0.30 -> rank by 12m, else 3m",
    },
    "adaptmom_ensemble": {
        "tickers": _TICKERS,
        "desc": "Equal blend: average cross-sectional rank of mom3/mom6/mom12",
    },
    "adaptmom_fixed12": {
        "tickers": _TICKERS,
        "desc": "Control: fixed 12-1 momentum, identical mechanics",
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # placeholder, replaced below


# ============================================================
# VIX LOADER (frame-first, yfinance fallback with light cache)
# ============================================================
def _get_vix(prices_daily: pd.DataFrame, vix_ticker: str) -> pd.Series:
    if vix_ticker in prices_daily.columns:
        return prices_daily[vix_ticker].astype(float)
    start = (prices_daily.index.min() - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    vix = None
    if os.path.exists(VIX_CACHE):
        try:
            vix = pd.read_csv(VIX_CACHE, index_col=0, parse_dates=True).iloc[:, 0]
            vix.index = pd.to_datetime(vix.index)
        except Exception:
            vix = None
    if vix is None or vix.empty:
        import yfinance as yf

        dl = yf.download(vix_ticker, start=start, auto_adjust=True, progress=False)
        if isinstance(dl.columns, pd.MultiIndex):
            lvl0 = dl.columns.get_level_values(0)
            if (lvl0 == "Close").any():
                vix = dl.xs("Close", axis=1, level=0)
            else:
                vix = dl["Close"]
            if isinstance(vix, pd.DataFrame):
                vix = vix.iloc[:, 0]
        else:
            vix = dl["Close"]
        vix = vix.astype(float)
        try:
            vix.to_csv(VIX_CACHE, header=True)
        except Exception as e:
            logger.warning(f"[adaptivemom] could not write VIX cache {VIX_CACHE} ({e}); continuing without cache")
    return vix.reindex(prices_daily.index).ffill().astype(float)


# ============================================================
# STRATEGY
# ============================================================
class AdaptiveCrossMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AdaptiveCrossMomentum":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown adaptivemom mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return AdaptiveCrossMomentum(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="adaptmom_fixed12", config=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.universe = list(UNIVERSE)
        self.investable = list(INVESTABLE)

    # --------------------------------------------------------
    # VALID START DATE — first month-end with >= TOP_N assets
    # having valid 12m (longest-window) momentum + BIL valid.
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.universe].groupby(prices_daily.index.to_period("M")).tail(1)
        mom12 = prices_m.shift(1) / prices_m.shift(13) - 1.0
        n_valid = mom12.notna().sum(axis=1)
        bil_ok = prices_daily[self.config["tickers"]["cash"]].groupby(prices_daily.index.to_period("M")).tail(1).notna()
        bil_ok = bil_ok.reindex(prices_m.index).fillna(False)
        ok = (n_valid >= TOP_N) & bil_ok
        if not ok.any():
            raise ValueError("No month-end with >=3 valid 12m momenta + BIL.")
        return ok[ok].index[0]

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily
        prices_m = px[self.universe].groupby(px.index.to_period("M")).tail(1)
        idx = prices_m.index

        # --- momentum legs, 1-month skip (12-1 convention), trailing only ---
        mom3 = prices_m.shift(1) / prices_m.shift(4) - 1.0
        mom6 = prices_m.shift(1) / prices_m.shift(7) - 1.0
        mom12 = prices_m.shift(1) / prices_m.shift(13) - 1.0

        # --- VIX regime (month-end close, trailing) ---
        vix_m = _get_vix(px, self.config["tickers"]["vix"]).groupby(px.index.to_period("M")).tail(1)
        vix_m = vix_m.reindex(idx).ffill()

        # --- per-asset efficiency ratio over trailing 252 trading days ---
        px_u = px[self.universe].astype(float)
        chg = px_u.diff().abs()
        num = (px_u - px_u.shift(252)).abs()
        den = chg.rolling(252, min_periods=252).sum()
        er_d = num / den.replace(0.0, np.nan)
        er_m = (
            er_d[er_d.notna().any(axis=1)]
            .groupby(er_d[er_d.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .reindex(idx)
        )

        mode = self.mode
        B = pd.DataFrame(0.0, index=idx, columns=self.investable)
        lookback_used = pd.Series(np.nan, index=idx)  # diagnostics: months of window

        for d in idx:
            # Skip dates where we cannot rank: need >= TOP_N valid mom12
            # (longest window) so all modes share one valid start.
            if mom12.loc[d].notna().sum() < TOP_N:
                continue

            if mode == "adaptmom_volregime":
                v = vix_m.loc[d]
                if pd.isna(v):
                    K = 6
                elif v < VIX_CALM:
                    K = 12
                elif v > VIX_STRESS:
                    K = 3
                else:
                    K = 6
                sig = {3: mom3, 6: mom6, 12: mom12}[K].loc[d]
                lookback_used.loc[d] = K

            elif mode == "adaptmom_trendstrength":
                # Per-asset window: trending (ER>0.30) -> 12m, choppy -> 3m.
                er = er_m.loc[d]
                sig = pd.Series(np.nan, index=self.universe, dtype=float)
                for a in self.universe:
                    e = er[a] if a in er.index else np.nan
                    m12, m3 = mom12.loc[d, a], mom3.loc[d, a]
                    if pd.isna(e):
                        # Not enough daily history: fall back to 12m if valid.
                        sig[a] = m12
                    elif e > ER_TREND:
                        sig[a] = m12
                    else:
                        sig[a] = m3
                lookback_used.loc[d] = -1  # mixed; see per-asset ER

            elif mode == "adaptmom_ensemble":
                # Average cross-sectional rank across the three windows
                # (rank 1 = best). Assets missing a window are unrankable.
                ranks = []
                for m in (mom3, mom6, mom12):
                    r = m.loc[d].rank(ascending=False, na_option="keep")
                    ranks.append(r)
                rank_df = pd.concat(ranks, axis=1)
                ok = rank_df.notna().all(axis=1)
                sig = pd.Series(np.nan, index=self.universe, dtype=float)
                sig[ok] = -rank_df.loc[ok].mean(axis=1)  # higher = better
                # Absolute gate on mean momentum across windows.
                gate = pd.concat([mom3.loc[d], mom6.loc[d], mom12.loc[d]], axis=1).mean(axis=1)
                sig = sig.where(gate > 0, np.nan)
                lookback_used.loc[d] = 0  # ensemble marker

            elif mode == "adaptmom_fixed12":
                sig = mom12.loc[d]
                lookback_used.loc[d] = 12

            else:
                raise ValueError(f"Unknown adaptivemom mode: {mode}")

            # --- absolute momentum gate on the ranking measure ---
            if mode != "adaptmom_ensemble":
                # sig is a momentum; gate keeps only positive-momentum assets.
                # (NaN sig stays NaN = unrankable.)
                sig = sig.where((sig > 0) | sig.isna(), np.nan)

            eligible = sig.dropna()
            if len(eligible) == 0:
                B.loc[d, self.config["tickers"]["cash"]] = 1.0
                continue
            picks = eligible.nlargest(min(TOP_N, len(eligible))).index.tolist()
            w = 1.0 / len(picks)
            for a in picks:
                B.loc[d, a] = w

        # --- never emit weights before the valid start (no pre-history) ---
        start = self.compute_valid_start_date(prices_daily)
        B.loc[B.index < start] = 0.0

        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"AdaptiveCrossMomentum weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        self._lookback_used = lookback_used
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
        sums = B_d.sum(axis=1)
        active = sums > 1e-12
        if active.any():
            bad = ~np.isclose(sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("Daily AdaptiveCrossMomentum weights do not sum to 1.0.")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: AdaptiveCrossMomentum for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "AdaptiveCrossMomentum": ["adaptmom_volregime", "adaptmom_trendstrength", "adaptmom_ensemble", "adaptmom_fixed12"],
}


# ============================================================
# MAIN — validation: 4 modes vs SPY buy-hold, 2bps costs
# ============================================================
def _net_stats(B_m, prices_daily, investable, label, cash):
    """Monthly-weight -> daily net equity with 2bps one-way costs.

    Standalone validation helper (no runner involved): B_m[t] = weights
    decided at close t, so apply the one-day execution lag here via
    B_d.shift(1) — B_d[t] decided at close t earns X_d[t+1]-1.
    """
    from utils_plotting import compute_stats

    px = prices_daily[investable]
    X_d = px.pct_change().add(1.0).fillna(1.0)
    combined = B_m.index.union(px.index).sort_values()
    # B_m[t] = weights decided at close t. No runner shift applies in this
    # standalone helper, so lag execution explicitly: B_d.shift(1).
    B_d = B_m.reindex(combined).ffill().reindex(px.index)
    B_d = B_d.fillna(0.0)
    active = B_d.sum(axis=1) > 1e-12
    first = active[active].index[0]
    B_d = B_d.loc[first:]
    X_d = X_d.loc[first:]
    gross = (B_d.shift(1) * (X_d - 1)).sum(axis=1, min_count=1)
    turnover = B_d.diff().abs().sum(axis=1) / 2.0
    net = gross - turnover * COST_BPS
    rets = net.dropna()
    eq = (1 + rets).cumprod()
    s = compute_stats(eq)
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    to_yr = turnover.loc[rets.index].sum() / yrs
    bil_share = (B_d[cash]).mean()
    return s, to_yr, bil_share, eq


def main():
    import warnings

    warnings.filterwarnings("ignore")
    import yfinance as yf

    _t0 = MODE_PARAMS["adaptmom_fixed12"]["tickers"]
    tickers = INVESTABLE + [_t0["vix"]]
    print("Downloading", tickers, "...")
    dl = yf.download(tickers, start="2000-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(dl.columns, pd.MultiIndex):
        dl.columns = dl.columns.get_level_values(-1)
    prices = dl.ffill()
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    rows = []
    for mode in MODE_PARAMS:
        algo = AdaptiveCrossMomentum.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        try:
            B_m = algo._compute_monthly_weights(prices)
            s, to_yr, bil_share, eq = _net_stats(B_m, prices, INVESTABLE, mode, _t0["cash"])
            lb = getattr(algo, "_lookback_used", None)
            reg = ""
            if lb is not None and mode == "adaptmom_volregime":
                vc = lb.dropna().value_counts(normalize=True).sort_index()
                reg = "win mix: " + ", ".join(f"{int(k)}m={v:.0%}" for k, v in vc.items())
            print(
                f"  {s['CAGR']:.2%} / Sharpe {s['Sharpe']:.3f} / "
                f"MaxDD {s['MaxDD']:.2%} / TO {to_yr:.1f}x/yr / "
                f"BIL {bil_share:.1%}  {reg}"
            )
            rows.append(
                {
                    "mode": mode,
                    "start": str(eq.index[0].date()),
                    "CAGR": round(s["CAGR"] * 100, 2),
                    "Sharpe": round(s["Sharpe"], 3),
                    "MaxDD": round(s["MaxDD"] * 100, 2),
                    "TO_yr": round(to_yr, 1),
                    "BIL_share": round(bil_share * 100, 1),
                    "regime_mix": reg,
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            import traceback

            traceback.print_exc()

    # SPY buy-hold baseline on the same window
    B_bh = pd.DataFrame(0.0, index=prices.index, columns=INVESTABLE)
    B_bh["SPY"] = 1.0
    s, to_yr, _, eq = _net_stats(
        month_end(B_bh[B_bh.notna().any(axis=1)], "last"), prices, INVESTABLE, "spy_bh", _t0["cash"]
    )
    print(f"\n>>> spy_buyhold: {s['CAGR']:.2%} / Sharpe {s['Sharpe']:.3f} / MaxDD {s['MaxDD']:.2%}")
    rows.append(
        {
            "mode": "spy_buyhold",
            "start": str(eq.index[0].date()),
            "CAGR": round(s["CAGR"] * 100, 2),
            "Sharpe": round(s["Sharpe"], 3),
            "MaxDD": round(s["MaxDD"] * 100, 2),
            "TO_yr": round(to_yr, 1),
            "BIL_share": 0.0,
            "regime_mix": "",
        }
    )

    out = pd.DataFrame(rows)
    path = os.path.join(HERE, "data", "adaptivemom_validation_20261010.csv")
    out.to_csv(path, index=False)
    print(f"\nWrote {path}")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
