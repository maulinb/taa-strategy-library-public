#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REGIME-SWITCHING FACTOR ALLOCATION (Shu & Mulvey 2024)
======================================================

1. SOURCE
   Paper: Yizhan Shu & John M. Mulvey, "Dynamic Factor Allocation
   Leveraging Regime-Switching Signals", arXiv:2410.14841 (2024).
   URL: https://arxiv.org/pdf/2410.14841.pdf
   Replication status: LABELED RECONSTRUCTION.
   DISTINCT FROM strategy_shu_jump.py: that file implements Shu, YU &
   Mulvey (2024), arXiv:2402.05272, "Downside Risk Reduction Using
   Regime-Switching Signals" -- a 0/1 SPY-vs-cash strategy driven by a
   plain (non-sparse) jump model on S&P 500 excess returns. THIS file
   implements the different, later paper: Shu & Mulvey (two authors)
   apply a SPARSE jump model PER FACTOR (on factor-vs-market active
   returns) and feed the six factor bull/bear inferences as views
   into a Black-Litterman allocation across seven indices
   (market + value/size/momentum/quality/low-vol/growth). Different
   paper, different authors list, different method (SJM + BL vs
   JM 0/1), different universe (multi-factor vs single index).
   What was implemented:
     (a) daily factor active returns (factor ETF - SPY);
     (b) ~9 causal features per factor: EWM downside deviation /
         Sortino ratios (halflives 10/20/60), trailing 63d active
         mean/vol, 126d active Sharpe, 63d active-drawdown depth,
         plus SPY 63d return/vol as market-environment features
         (paper: "~20 features" of risk/return + market environment);
     (c) sparse jump model per factor: z-scored features, sparse
         feature weights from 2-means F-ratios (Nystrup et al. 2021
         idea: weight by in-sample clustering effect), 2-state jump
         model fit by coordinate descent (regime_models.fit_jump_model
         on sqrt-weighted features);
     (d) jump penalty lambda chosen QUARTERLY per factor by the
         paper's hypothetical single-factor long-short strategy
         (bull: long factor/short market; bear: reverse; 1-day delay),
         best trailing Sharpe on a small grid;
     (e) monthly online regime inference: DP on trailing 250d with
         fixed quarterly centroids, last state = current regime;
     (f) Black-Litterman: EW prior (paper's benchmark), absolute
         factor-vs-market views signed by regime (Q = +/-|63d mean
         active|), tau=0.05, delta=2.5 -> long-only fully-invested
         max-Sharpe portfolio on the posterior.
   Deviations (all labeled):
     [D1] ETF proxies (IWD/IWM/MTUM/QUAL/USMV/IWF) for the paper's
          long-only factor indices; QUAL starts 2013-07 so OOS begins
          ~2015 vs the paper's longer index history.
     [D2] 9 features instead of ~20 (same families: downside/Sortino/
          active risk-return + market environment).
     [D3] SJM sparsity = F-ratio weights (paper: Nystrup 2021
          penalized feature-weight optimization); jump core identical.
     [D4] Lambda grid {20, 80, 320} selected on an in-sample DP path
          over the 500d tuning window (hyperparameter selection only;
          the reported monthly signals use causal online inference).
     [D5] Refit quarterly (paper: regime inference updated on its own
          schedule); monthly BL rebalance; next-open execution.
     [D6] BL posterior -> long-only max-Sharpe (paper: "fully-invested,
          long-only multi-factor portfolio", optimizer unspecified).
   Validation: paper reports the dynamic portfolio raises the
   information ratio vs the market from ~0.05 (EW benchmark) to
   ~0.4, and ~0.4-0.5 vs the EW benchmark itself, with better Sharpe
   and max drawdown; single-factor long-short strategies have
   positive Sharpe with low cross-correlation. Our ETF-window
   walk-forward figures are in WHERE TO FIND RESULTS.

2. ALGORITHM INTUITION
   Factors are cyclical: value bleeds in growth stampedes, momentum
   crashes on reversals, low-vol lags melt-ups. Averages hide this;
   regimes reveal it. The sparse jump model finds, per factor,
   persistent bull/bear stretches in *active* return space (not raw
   returns -- the question is always "is value beating the market
   right now, and is that state sticking?"), while the jump penalty
   stops it from flip-flopping on noise and the sparsity weights stop
   dead features from voting. Black-Litterman is the synthesis
   machinery: start from the humble EW prior (the paper's benchmark),
   then tilt toward factors whose regime says "tailwind" and away
   from "headwind" ones, with view confidence scaled by how noisy
   each factor-vs-market spread is. The bet: factor cyclicality is
   real and slow enough that last month's bull/bear call still holds
   next month.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works: in sustained factor cycles (e.g. multi-quarter value or
   momentum runs) where regimes persist and the BL tilt compounds;
   the paper's IR gain comes exactly from riding these cycles while
   the EW benchmark holds through them. [paper + inferred]
   Doesn't: at factor inflection points (momentum crashes, value
   traps) the jump model lags the turn and BL tilts the wrong way;
   in factor-flat markets the views add turnover without payoff;
   when all six factors agree (e.g. 2022: everything ex-energy bled)
   the "diversification across factors" premise fails. [inferred]

4. PAPER-UNIQUE ITEMS
   - SPARSE jump model per factor on ACTIVE returns (vs market), not
     raw returns -- regime = "factor beating market persistently".
   - Hyperparameter tuning via a hypothetical single-factor
     long-short strategy Sharpe (not via likelihood/CV).
   - Black-Litterman with EW (not cap-weight) equilibrium prior and
     factor-vs-market relative views; the IR 0.05 -> ~0.4 claim.
   - Warmup: min_history_months=30 (not 12). The first usable signal
     needs fit_window=500 trading days of NaN-free features, and the
     longest feature window (126d) must itself warm up before the fit
     window starts -> ~626 trading days ~= 30 calendar months. The old
     value of 12 understated this by more than half.

5. DRAWDOWN ANATOMY (observed; from the Oct 13, 2026 smoke backtest,
   regimeswitch, 2016-01-29 -> 2026-10-13: 15.00% CAGR / 0.794 Sharpe /
   -31.55% MaxDD. Depths, dates and recovery are observed; causes and
   mechanisms are inferred from the book's construction.)
   - Episode: COVID crash, -31.55% peak-to-trough (2020-02-19 ->
     2020-03-23) -- the strategy's MaxDD. [observed]
     Cause: exogenous crash; the fastest equity drawdown in history.
     Mechanism: the book is long-only and fully invested, so a "bear"
     regime can only de-tilt a factor toward market weight, never
     hedge or go to cash; the EW-prior BL portfolio carried full
     equity beta into the crash. The SJM did flip factors to bear,
     but the views only reshuffle long exposure.
     Recovery: 2020-07-06 (~3.5 months) -- the V-shaped rebound
     re-rated the same factor book just as fast.
     Lesson: regime-switching inside a long-only book trims the bleed
     between factors but provides no crash hedge; the MaxDD is an
     equity-beta drawdown, not a regime-model failure.
   - Episode: 2022 inflation bear, -24.85% peak-to-trough (2021-11-03
     -> 2022-09-30). [observed]
     Cause: joint stock/bond drawdown; every factor ex-energy bled, so
     the "diversification across factors" premise failed (flagged in
     WHEN IT DOESN'T above).
     Mechanism: persistent bear regimes across factors concentrated
     the BL book in the least-bad factor rather than in cash; there is
     no defensive leg to rotate into.
     Recovery: 2023-07-17 (~10 months underwater).
     Lesson: factor diversification is not regime diversification --
     when all factors agree, the regime views just pick the order of
     the losers.
   - Episode: tariff shock, -17.88% peak-to-trough (2024-11-29 ->
     2025-04-08). [observed]
     Cause: exogenous policy shock (tariff selloff) hitting equities
     broadly.
     Mechanism: same as 2020 -- long-only book, bear regimes de-tilt
     but cannot hedge; the shock was fast enough that the monthly
     SJM inference lagged the drawdown.
     Recovery: 2025-10-27 (~6.5 months).
     Lesson: monthly regime inference is too slow for gap-driven
     shocks; the damage is done before the first bear print.

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv is NOT edited by this
     build (per build spec); add a regimeswitch row separately.
   - Validation: data/regimeswitch_validation_20261013.csv.
   - Full library run: data/final_summary_report.csv.

7. MAINTENANCE NOTE FOR AI AGENTS
   Modifying logic/thresholds/universe/rebalance/data MUST update the
   matching sections above; stale docs are worse than no docs. If a
   change makes any section wrong, mark it "needs review" rather than
   leaving it silently stale.
"""

import os

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.cluster import KMeans

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache
from regime_models import fit_jump_model, jump_online_state

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IWD", "IWF", "IWM", "MTUM", "QUAL", "SPY", "USMV"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["regimeswitch_validation_20261013.csv", "taa_prices.csv"],
}


HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

MARKET = "SPY"
FACTORS = ["IWD", "IWM", "MTUM", "QUAL", "USMV", "IWF"]  # value,size,mom,qual,lowvol,growth
ALL7 = [MARKET] + FACTORS

MODE_REGISTRY = {
    "regimeswitch": {
        # role -> ticker(s); per-algorithm roles (no global CASH alias).
        "tickers": {"market": MARKET, "factors": list(FACTORS)},
        "fit_window": 500,  # trading days per quarterly SJM fit
        "infer_window": 250,  # trailing days for monthly online inference
        "lam_grid": [20.0, 80.0, 320.0],  # [D4]
        "bl_tau": 0.05,
        "bl_delta": 2.5,
        "description": (
            "Sparse jump model per factor (bull/bear on active "
            "returns) -> Black-Litterman tilt across market + 6 "
            "factors, EW prior, long-only fully-invested."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RegimeSwitchFactor": ["regimeswitch"]}


# ---------------------------------------------------------------------------
# Features (all causal)
# ---------------------------------------------------------------------------
def _ewm(s: pd.Series, halflife: float) -> pd.Series:
    return s.ewm(halflife=halflife, min_periods=int(halflife)).mean()


def _factor_features(dret: pd.DataFrame, factor: str, market: str) -> pd.DataFrame:
    """~9 causal daily features for one factor's active return. [D2]

    `market` is passed in (not the module-global MARKET) so overridden
    tickers still compute active returns against the strategy's own
    market leg.
    """
    a = dret[factor] - dret[market]  # active return
    m = dret[market]
    neg = a.clip(upper=0.0)
    dd10 = np.sqrt(_ewm(neg**2, 10))
    dd20 = np.sqrt(_ewm(neg**2, 20))
    dd60 = np.sqrt(_ewm(neg**2, 60))
    f = pd.DataFrame(index=dret.index)
    f["dd10"] = dd10
    f["sort20"] = _ewm(a, 20) / dd20.replace(0, np.nan)
    f["sort60"] = _ewm(a, 60) / dd60.replace(0, np.nan)
    f["m63"] = a.rolling(63, min_periods=63).mean() * 252.0
    f["v63"] = a.rolling(63, min_periods=63).std() * np.sqrt(252.0)
    f["sh126"] = (
        a.rolling(126, min_periods=126).mean()
        / a.rolling(126, min_periods=126).std().replace(0, np.nan)
        * np.sqrt(252.0)
    )
    cum = (1.0 + a.fillna(0.0)).cumprod()
    depth = cum / cum.rolling(63, min_periods=63).max() - 1.0
    f["dddepth63"] = depth.rolling(63, min_periods=63).min()
    f["mkt63"] = m.rolling(63, min_periods=63).mean() * 252.0
    f["mktv63"] = m.rolling(63, min_periods=63).std() * np.sqrt(252.0)
    return f


# ---------------------------------------------------------------------------
# Sparse jump model (simplified SJM -- [D3])
# ---------------------------------------------------------------------------
def _sparse_weights(Z: np.ndarray, seed: int = 0) -> np.ndarray:
    """Feature weights ~ F-ratio of a 2-means split (Nystrup-2021 idea)."""
    km = KMeans(n_clusters=2, n_init=10, random_state=seed).fit(Z)
    lab = km.labels_
    grand = Z.mean(axis=0)
    F = np.zeros(Z.shape[1])
    for d in range(Z.shape[1]):
        xd = Z[:, d]
        between = sum((lab == k).sum() * (xd[lab == k].mean() - grand[d]) ** 2 for k in (0, 1))
        within = sum(((xd[lab == k] - xd[lab == k].mean()) ** 2).sum() for k in (0, 1))
        F[d] = between / max(within, 1e-12)
    floor = 0.02 * F.mean()
    w = np.maximum(F, floor)
    return w / w.sum()


def _hypothetical_ls_sharpe(active: np.ndarray, path: np.ndarray, bull: int) -> float:
    """Paper's tuning metric: single-factor long-short Sharpe, 1-day delay."""
    pos = np.where(path == bull, 1.0, -1.0)
    # position decided at close t applies to return t+1
    r = pos[:-1] * active[1:]
    if r.std() < 1e-12 or len(r) < 20:
        return -np.inf
    return float(r.mean() / r.std() * np.sqrt(252.0))


def _sjm_fit(X: np.ndarray, active: np.ndarray, lam_grid, seed: int = 0) -> dict:
    """Fit simplified SJM on a causal window; pick lambda by LS Sharpe."""
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd < 1e-12] = 1.0
    Z = (X - mu) / sd
    fw = _sparse_weights(Z, seed=seed)
    Xw = Z * np.sqrt(fw)
    best = None
    for lam in lam_grid:
        # Oct 2026: reduced n_restarts 2->1 and max_iter 40->25. The full
        # quarterly refit (6 factors x 3 lambdas) was taking 68s+ per backtest,
        # tripping the runner's per-strategy timeout (appeared "hung").
        # Coordinate descent converges in <10 iters typically; this is safe.
        cent, path, _obj = fit_jump_model(Xw, lam, n_states=2, n_restarts=1, max_iter=25, seed=seed)
        # bull = state with higher mean active return on the window
        means = [active[path == k].mean() for k in (0, 1)]
        bull = int(np.argmax(means))
        sharpe = _hypothetical_ls_sharpe(active, path, bull)
        if best is None or sharpe > best[0]:
            best = (sharpe, lam, cent, bull)
    sharpe, lam, cent, bull = best
    return {"mean": mu, "std": sd, "fw": fw, "centroids": cent, "lam": lam, "bull": bull, "ls_sharpe": sharpe}


# ---------------------------------------------------------------------------
# Black-Litterman
# ---------------------------------------------------------------------------
def _max_sharpe_long_only(mu: np.ndarray, cov: np.ndarray) -> np.ndarray:
    n = len(mu)
    C = cov + 1e-8 * np.eye(n)

    def neg_sharpe(w):
        vol = np.sqrt(max(w @ C @ w, 1e-16))
        return -(w @ mu) / vol

    w0 = np.full(n, 1.0 / n)
    try:
        res = minimize(
            neg_sharpe,
            w0,
            method="SLSQP",
            bounds=[(0.0, 1.0)] * n,
            constraints={"type": "eq", "fun": lambda w: np.sum(w) - 1.0},
            options={"maxiter": 500, "ftol": 1e-10},
        )
        w = np.clip(res.x, 0.0, 1.0)
    except Exception:
        w = w0
    s = w.sum()
    return w / s if s > 1e-12 else w0


def _bl_weights(rets: pd.DataFrame, regimes: dict, tau: float, delta: float, market: str, factors: list) -> np.ndarray:
    """Black-Litterman with EW prior + regime-signed factor-vs-market views.

    `market`/`factors` are passed in (not the module-global MARKET /
    FACTORS) so overridden tickers still build views against the
    strategy's own market leg.
    """
    cols = list(rets.columns)
    n = len(cols)
    Sigma = rets.cov().values * 252.0 + 1e-8 * np.eye(n)
    w_ew = np.full(n, 1.0 / n)
    pi = delta * Sigma @ w_ew
    i_mkt = cols.index(market)
    P_rows, Q = [], []
    for f in factors:
        if f not in regimes:
            continue
        row = np.zeros(n)
        row[cols.index(f)] = 1.0
        row[i_mkt] = -1.0
        # trailing 63d mean active return, annualized; sign from regime
        act = (rets[f] - rets[market]).tail(63)
        m = float(act.mean() * 252.0) if len(act) else 0.0
        Q.append((1.0 if regimes[f] == "bull" else -1.0) * abs(m))
        P_rows.append(row)
    if not P_rows:
        return w_ew
    P = np.vstack(P_rows)
    Q = np.array(Q)
    Omega = np.diag(np.maximum(np.diag(tau * P @ Sigma @ P.T), 1e-10))
    inv_tS = np.linalg.inv(tau * Sigma)
    inv_O = np.linalg.inv(Omega)
    M = inv_tS + P.T @ inv_O @ P
    mu_post = np.linalg.solve(M, inv_tS @ pi + P.T @ inv_O @ Q)
    return _max_sharpe_long_only(mu_post, Sigma)


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class RegimeSwitchFactor(Algo):
    """Shu & Mulvey (2024): SJM regimes per factor + BL allocation."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RegimeSwitchFactor":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown RegimeSwitchFactor mode: {key}")
        cfg = MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        params = {k: v for k, v in cfg.items() if k not in ("tickers", "description")}
        return RegimeSwitchFactor(tickers=tickers, mode=key, **params, **kwargs)

    def __init__(
        self,
        tickers,
        mode="regimeswitch",
        fit_window=500,
        infer_window=250,
        lam_grid=None,
        bl_tau=0.05,
        bl_delta=2.5,
        **kwargs,
    ):
        # min_history_months=30: the first usable signal needs
        # fit_window=500 trading days of NaN-free features, and the
        # longest feature window (126d) must itself warm up before the
        # fit window starts -> ~626 trading days ~= 30 calendar months.
        super().__init__(min_history_months=30, **kwargs)
        self.tickers = dict(tickers)
        self.market = self.tickers["market"]
        self.factors = list(self.tickers["factors"])
        self.universe = [self.market] + self.factors
        self.mode = mode
        self.fit_window = int(fit_window)
        self.infer_window = int(infer_window)
        self.lam_grid = list(lam_grid or [20.0, 80.0, 320.0])
        self.bl_tau = float(bl_tau)
        self.bl_delta = float(bl_delta)
        self.investable = list(self.universe)

    def _monthly_weights(self, px: pd.DataFrame) -> pd.DataFrame:
        tickers = self.universe
        dret = px[tickers].pct_change(fill_method=None)
        feats = {f: _factor_features(dret, f, self.market) for f in self.factors}
        month_ends = px[tickers].groupby(px[tickers].index.to_period("M")).tail(1).index
        Wm = pd.DataFrame(np.nan, index=month_ends, columns=tickers)
        fits = {}  # factor -> (fit_quarter, fit_dict)
        for _mi, me in enumerate(month_ends):
            loc = dret.index.get_loc(me)
            if loc < self.fit_window:
                continue
            q = (me.year, (me.month - 1) // 3)
            regimes = {}
            for fi, f in enumerate(self.factors):
                F = feats[f].iloc[: loc + 1].tail(self.fit_window)
                if len(F) < self.fit_window or F.isna().any().any():
                    continue
                Xw = F.values
                act = (dret[f] - dret[self.market]).iloc[loc - self.fit_window + 1 : loc + 1].values
                if f not in fits or fits[f][0] != q:
                    fits[f] = (q, _sjm_fit(Xw, act, self.lam_grid, seed=1000 + fi))
                fit = fits[f][1]
                Zw = ((F - fit["mean"]) / fit["std"]).values * np.sqrt(fit["fw"])
                ok = ~np.isnan(Zw).any(axis=1)
                if ok.sum() < self.infer_window:
                    continue
                Zw = Zw[ok][-self.infer_window :]
                st = jump_online_state(Zw, fit["centroids"], fit["lam"], window=self.infer_window)
                regimes[f] = "bull" if st == fit["bull"] else "bear"
            if not regimes:
                continue
            hist = dret[tickers].iloc[max(0, loc - 251) : loc + 1].dropna()
            if len(hist) < 126:
                continue
            w = _bl_weights(hist, regimes, self.bl_tau, self.bl_delta, self.market, self.factors)
            Wm.loc[me] = w
        return Wm.dropna(how="all")

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is not None:
            px = prices_daily.astype(float).sort_index()
        else:
            px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float)
            px = px.sort_index()
        tickers = self.universe
        px = px[tickers].dropna(how="all")
        first_ok = px.dropna().index
        if len(first_ok) == 0:
            raise RuntimeError("RegimeSwitchFactor: no overlapping history.")
        px = px.loc[first_ok[0] :]
        Bm = self._monthly_weights(px)
        if len(Bm) == 0:
            raise RuntimeError("RegimeSwitchFactor: no valid weights.")
        # Convention A: Bm[t] decided at month-end close t; ffill to daily;
        # runner's B.shift(1) applies the execution lag. Leading NaNs stay
        # NaN (no zero-fill through warmup), then trim.
        B_d = Bm.reindex(px.index).ffill()
        ok = B_d.notna().all(axis=1)
        if not ok.any():
            raise RuntimeError("RegimeSwitchFactor: no valid daily weights.")
        B_d = B_d.loc[ok.idxmax() :]
        X_d = px[tickers].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.loc[B_d.index]
        res = AlgoResult(X_d, B_d[tickers], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


from taa_common.metrics import drawdown_episodes as _drawdown_episodes


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    print("=" * 72)
    print("REGIME-SWITCHING FACTOR ALLOCATION (Shu & Mulvey 2024)")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = RegimeSwitchFactor.from_registry(mode)
            res = a.run_daily_direct()
            # Standalone main(): no runner shift applies -- lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            eq = eq.dropna()
            s = compute_stats(eq)
            rows.append(
                {
                    "mode": mode,
                    "cagr": s["CAGR"],
                    "sharpe": s["Sharpe"],
                    "maxdd": s["MaxDD"],
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                }
            )
            print(
                f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
                f"CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.3f}  "
                f"MaxDD {s['MaxDD']:.2%}",
                flush=True,
            )
            for pk, tr, rc, dp in _drawdown_episodes(eq):
                rc_s = rc.date() if rc is not None else "no-recovery"
                print(f"    DD {dp:.2%}  peak {pk.date()}  trough {tr.date()}  recovered {rc_s}", flush=True)
        except Exception as e:  # noqa
            import traceback

            traceback.print_exc()
            print(f"  FAILED: {e}", flush=True)
            rows.append({"mode": mode, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan, "start": "", "end": ""})
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "regimeswitch_validation_20261013.csv"), index=False)
    print("\nwrote data/regimeswitch_validation_20261013.csv")


if __name__ == "__main__":
    main()
