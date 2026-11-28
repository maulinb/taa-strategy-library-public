#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLUSTERED EFFICIENT FRONTIER MARKOV REGIMES (CEF-Markov)
========================================================

1. SOURCE
   Paper: Nolan Alexander, William Scherer & Jamey Thompson, "Asset
   allocation using a Markov process of clustered efficient frontier
   coefficients states", arXiv:2604.03946 (Apr 2026).
   URL: https://arxiv.org/pdf/2604.03946
   Replication status: LABELED RECONSTRUCTION. The paper's reference
   code is not public (arXiv page lists no code; web search 2026-10-13
   found no author GitHub repo), so this is built from the paper text
   and its predecessor (Alexander & Scherer, J. Finance and Data
   Science 2023, doi:10.1016/j.jfds.2023.100110).
   What was implemented: the full pipeline as described --
     (a) each month, estimate the trailing efficient frontier and
         decompose it to Merton (1972) coefficients
         A = e'V^-1 e, B = r'V^-1 e, C = r'V^-1 r, recast in the
         Alexander & Scherer (2023) interpretable form
         r_MVP = B/A, sigma_MVP = 1/sqrt(A), u = sqrt((AC-B^2)/A);
     (b) hierarchically cluster (Ward linkage) the monthly coefficient
         vectors using all history up to the current month -> K=4
         observable market states;
     (c) build the Markov transition matrix from historical state
         transition proportions;
     (d) per state, compute the long-only tangency portfolio from only
         the months labeled with that state;
     (e) allocate the transition-probability-weighted expectation of
         the state tangency portfolios from the current state:
         w = sum_j P[current, j] * w_tangency(j).
   Deviations (all labeled):
     [D1] Universe: SPY/IWD/IWF/EFA/IEF/GLD ETFs (2004-11->) instead of
          the paper's three institutional asset sets (style-box, cap,
          developed-market universes). Same spanning-market intent.
     [D2] Coefficient lookback 36m monthly returns; paper does not state
          its estimation window.
     [D3] K=4 fixed clusters (paper tests 3-5); Ward linkage on
          expanding z-scored coefficients (paper does not state linkage
          or scaling; z-scoring prevents sigma_MVP dominating).
     [D4] Tangency = long-only max-Sharpe (rf=0); paper says "tangency
          portfolio" without stating constraints.
     [D5] Monthly rebalance, next-trading-day-open execution (Convention
          A); paper is monthly with unspecified execution.
   Validation: paper reports the model "significantly outperforms
   benchmark portfolios" on three asset sets (no single CAGR/Sharpe
   table for an ETF universe to match against). Ours is walk-forward
   OOS; see WHERE TO FIND RESULTS for measured figures.

2. ALGORITHM INTUITION
   Return means and covariances are noisy; the efficient frontier is a
   3-number summary of the whole risk/return trade-off surface. Two
   months can have similar average returns but very different
   frontiers (e.g. correlations spike in a crisis, flattening the
   frontier: low u). Clustering the frontier's shape over time finds
   regimes defined by how assets *interact*, not by raw return/vol
   levels -- and unlike HMM states, these states are observable and
   interpretable (read r_MVP/sigma_MVP/u per cluster). The Markov
   transition matrix then answers "given today's frontier shape, what
   mix of tomorrow's frontier shapes should I insure against?" and the
   allocation is the probability-weighted blend of each regime's own
   tangency portfolio. The bet: frontier-shape regimes persist long
   enough that last month's cluster tells you something about next
   month's optimal risky mix.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works: when market structure moves through a small set of recurring
   frontier shapes (risk-on / risk-off / correlation-spike /
   bond-bull), so the transition matrix has real signal; the tangency
   blend then pre-positions for the likely next regime instead of
   chasing last month's winners. [inferred from logic]
   Doesn't: in unprecedented frontier shapes (new cluster each month
   -> transition counts are noise); when a state has few labeled
   months the per-state tangency is estimated on tiny samples and the
   blend inherits that estimation error; sharp V-regime flips where
   the transition matrix says "stay" but the market says "jump".
   [inferred]

4. PAPER-UNIQUE ITEMS
   - Regime definition from efficient-frontier coefficients (Merton
     A/B/C -> r_MVP, sigma_MVP, u), NOT from returns/vol -- the
     paper's novelty claim.
   - Observable states via hierarchical clustering (interpretable;
     paper contrasts with hidden HMM states).
   - Allocation = E[state tangency | current state] under the empirical
     Markov transition matrix (weights aggregate, not regime-pick).
   - Optimizer/clustering-failure contract (issue #26, QF-04): a failed
     month leaves its Wm row NaN so the forward-fill carries the prior
     month's weights — never a silent equal-weight month. Failures are
     counted (res.opt_failures / res.opt_failure_dates); the run raises if
     the first month fails or >25% of months fail (OPT_FAIL_MAX_RATE).
     The ok_all=False equal weights are a data condition (a state with too
     few labeled months), not a failure, and are not counted.

5. DRAWDOWN ANATOMY (observed; run `python3 strategy_cefmarkov.py`;
   cefmarkov 2012-11-30->2026-10-13: 8.29% / 0.754 / -22.70%)
   - Worst: -22.70%, peak 2021-09-03 -> trough 2022-09-26 ->
     recovered 2024-07-03 (observed). The 2022 joint stock/bond
     selloff: no frontier-shape state offered a diversifying tangency
     mix, so the transition-weighted blend stayed in bond-heavy
     tangency portfolios through the rate shock. Mechanism: the blend
     inherits the tangency portfolio's concentration, and the Markov
     expectation smooths rather than dodges when every state's
     tangency is long duration.
   - Second: -20.77%, peak 2018-10-01 -> trough 2018-12-24 ->
     recovered 2019-08-16 (observed). 2018-Q4 equity drawdown; the
     state tangencies were equity-tilted going in and the transition
     matrix assigned low probability to the bear state until late.
   - Third: -13.05%, peak 2026-01-28 -> trough 2026-03-26, not yet
     recovered as of 2026-10-13 (observed).
   Lesson (inferred): regime-averaging protects against whipsaw
   better than regime-picking, but cannot manufacture a hedge state
   the frontier never offered; drawdowns concentrate where all
   states' tangencies agree.

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv is NOT edited by this
     build (per build spec); add a cefmarkov row separately if wanted.
   - Validation: data/cefmarkov_validation_20261013.csv (written by
     main()).
   - Full library run: data/final_summary_report.csv.

7. MAINTENANCE NOTE FOR AI AGENTS
   Modifying logic/thresholds/universe/rebalance/data MUST update the
   matching sections above; stale docs are worse than no docs. If a
   change makes any section wrong, mark it "needs review" rather than
   leaving it silently stale.
"""

import logging
import os

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.optimize import minimize

from algo import Algo, AlgoResult
from data.ensure_cache import ensure_cache

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EFA", "GLD", "IEF", "IWD", "IWF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["cefmarkov_validation_20261013.csv", "taa_prices.csv"],
}

logger = logging.getLogger(__name__)

# QF-04: optimizer/clustering-failure contract. A failed month leaves its
# Wm row NaN so the forward-fill in run_daily_direct carries the prior
# month's weights — never a silent equal-weight month. Failures are
# counted; the run raises if the first attempted month fails (no prior
# weights exist) or if more than this share of attempted months fail.
# (The ok_all=False equal weights in _monthly_weights are a data
# condition — a state with too few labeled months — not a failure.)
OPT_FAIL_MAX_RATE = 0.25

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

MODE_REGISTRY = {
    "cefmarkov": {
        # role -> ticker(s); per-algorithm roles (no global CASH alias).
        "tickers": {"universe": ["SPY", "IWD", "IWF", "EFA", "IEF", "GLD"]},
        "coef_lookback": 36,  # [D2] months of trailing returns per coefficient
        "min_coef_hist": 60,  # coefficient months before first signal
        "n_states": 4,  # [D3] hierarchical clusters
        "min_state_months": 12,  # state sample floor for tangency estimate
        "description": (
            "Hierarchical clustering of monthly efficient-frontier "
            "coefficients -> Markov transition matrix -> "
            "transition-weighted blend of per-state tangency "
            "portfolios."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CEFMarkov": ["cefmarkov"]}


# ---------------------------------------------------------------------------
# Math helpers
# ---------------------------------------------------------------------------
def _merton_coefficients(mu: np.ndarray, cov: np.ndarray, ridge: float = 1e-6):
    """Merton (1972) A/B/C -> Alexander & Scherer (2023) interpretable form.

    Returns (r_mvp, sigma_mvp, u). All causal inputs; pure algebra.
    """
    n = len(mu)
    scale = np.trace(cov) / max(n, 1)
    C = cov + ridge * scale * np.eye(n)
    try:
        Vinv = np.linalg.inv(C)
    except np.linalg.LinAlgError:
        Vinv = np.linalg.pinv(C)
    e = np.ones(n)
    A = float(e @ Vinv @ e)
    B = float(mu @ Vinv @ e)
    Cc = float(mu @ Vinv @ mu)
    A = max(A, 1e-12)
    r_mvp = B / A
    sigma_mvp = 1.0 / np.sqrt(A)
    u = np.sqrt(max((A * Cc - B * B) / A, 1e-12))
    return r_mvp, sigma_mvp, u


def _tangency_long_only(mu: np.ndarray, cov: np.ndarray) -> np.ndarray:
    """Long-only max-Sharpe (rf=0) tangency portfolio. [D4]"""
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
    except Exception as e:
        logger.warning(f"[cefmarkov] tangency optimizer failed ({e}); no weights")
        return None
    if res.success and np.all(np.isfinite(res.x)):
        w = np.clip(res.x, 0.0, 1.0)
        s = w.sum()
        if s > 1e-12:
            return w / s
    # Unsuccessful or degenerate: no weights. The caller counts the
    # failure and carries the prior month's weights (QF-04) — never a
    # silent equal-weight month.
    logger.warning("[cefmarkov] tangency optimizer unsuccessful; no weights")
    return None


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class CEFMarkov(Algo):
    """Clustered Efficient Frontier Markov-regime allocator."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CEFMarkov":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown CEFMarkov mode: {key}")
        cfg = MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CEFMarkov(
            tickers=tickers, mode=key, **{k: v for k, v in cfg.items() if k not in ("tickers", "description")}, **kwargs
        )

    def __init__(
        self, tickers, mode="cefmarkov", coef_lookback=36, min_coef_hist=60, n_states=4, min_state_months=12, **kwargs
    ):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.universe = list(self.tickers["universe"])
        self.mode = mode
        self.coef_lookback = int(coef_lookback)
        self.min_coef_hist = int(min_coef_hist)
        self.n_states = int(n_states)
        self.min_state_months = int(min_state_months)
        self.investable = list(self.universe)

    # -- core walk-forward ---------------------------------------------
    def _monthly_weights(self, px: pd.DataFrame) -> pd.DataFrame:
        tickers = self.universe
        # Month-end closes on actual trading days (not calendar labels), so
        # signal dates line up with px.index for Convention A.
        month_ends = px[tickers].groupby(px[tickers].index.to_period("M")).tail(1).index
        px_m = px[tickers].loc[month_ends]
        rets_m = px_m.pct_change()
        LB = self.coef_lookback
        K = self.n_states

        coef_rows = []  # (date, r_mvp, sigma_mvp, u)
        for i in range(len(px_m)):
            hist = rets_m.iloc[max(0, i - LB + 1) : i + 1]
            if len(hist) < LB or hist.isna().any().any():
                continue
            mu = hist.mean().values
            cov = hist.cov().values
            coef_rows.append((px_m.index[i],) + _merton_coefficients(mu, cov))
        coef_df = pd.DataFrame(coef_rows, columns=["date", "r_mvp", "sigma_mvp", "u"]).set_index("date")
        if len(coef_df) < self.min_coef_hist:
            return pd.DataFrame(columns=tickers)

        Wm = pd.DataFrame(np.nan, index=coef_df.index, columns=tickers)
        coef_vals = coef_df.values
        # QF-04: optimizer/clustering failures are counted and explicit
        # (see OPT_FAIL_MAX_RATE). A failed month leaves its Wm row NaN
        # so the forward-fill in run_daily_direct carries the prior
        # month's weights — never a silent equal-weight month. (The
        # ok_all=False equal weights below are a data condition — a state
        # with too few labeled months — not a failure, and stay.)
        attempts = 0
        failures = []
        have_prior = False
        for m in range(self.min_coef_hist, len(coef_df)):
            # (b) hierarchical clustering of coefficients up to month m
            block = coef_vals[: m + 1]
            mu_b = block.mean(axis=0)
            sd_b = block.std(axis=0)
            sd_b[sd_b < 1e-12] = 1.0
            Z = (block - mu_b) / sd_b
            attempts += 1
            try:
                Zm = linkage(Z, method="ward")
                labels = fcluster(Zm, K, criterion="maxclust") - 1
            except Exception as e:
                failures.append(coef_df.index[m])
                if not have_prior:
                    raise RuntimeError(
                        f"[cefmarkov] clustering failed on the first attempted month "
                        f"({coef_df.index[m].date()}) ({e}); no prior weights to carry (QF-04)"
                    ) from e
                logger.warning(
                    f"[cefmarkov] clustering failed at {coef_df.index[m]} ({e}); carrying prior weights (counted)"
                )
                continue  # row stays NaN -> forward-filled with prior weights
            # (c) Markov transition matrix from historical proportions
            counts = np.zeros((K, K))
            for t in range(len(labels) - 1):
                counts[labels[t], labels[t + 1]] += 1
            rowsum = counts.sum(axis=1, keepdims=True)
            P = np.where(rowsum > 0, counts / np.maximum(rowsum, 1e-12), np.full((K, K), 1.0 / K))
            cur = int(labels[-1])
            # (d) per-state tangency from state-labeled months only
            state_w = []
            ok_all = True
            tang_failed = False
            for j in range(K):
                idx = np.where(labels == j)[0]
                if len(idx) < self.min_state_months:
                    ok_all = False
                    break
                # map coefficient rows back to return months: coef row t
                # uses returns ending at coef_df.index[t]; tangency uses
                # the same return months labeled by state j.
                rj = rets_m.loc[coef_df.index[idx]]
                if rj.isna().any().any() or len(rj) < self.min_state_months:
                    ok_all = False
                    break
                w_j = _tangency_long_only(rj.mean().values, rj.cov().values)
                if w_j is None:
                    tang_failed = True
                    break
                state_w.append(w_j)
            if tang_failed:
                failures.append(coef_df.index[m])
                if not have_prior:
                    raise RuntimeError(
                        f"[cefmarkov] tangency optimizer failed on the first attempted month "
                        f"({coef_df.index[m].date()}); no prior weights to carry (QF-04)"
                    )
                logger.warning(
                    f"[cefmarkov] tangency optimizer failed at {coef_df.index[m]}; carrying prior weights (counted)"
                )
                continue  # row stays NaN -> forward-filled with prior weights
            if not ok_all:
                Wm.iloc[m] = 1.0 / len(tickers)
                have_prior = True
                continue
            # (e) transition-weighted expectation of state tangencies
            w = np.zeros(len(tickers))
            for j in range(K):
                w += P[cur, j] * state_w[j]
            s = w.sum()
            Wm.iloc[m] = w / s if s > 1e-12 else 1.0 / len(tickers)
            have_prior = True
        self._opt_failures = failures
        self._opt_attempts = attempts
        if failures:
            logger.warning(
                f"[cefmarkov] optimizer/clustering failed on {len(failures)}/{attempts} months "
                f"({[d.date() for d in failures]}); failed months carry prior weights"
            )
            if len(failures) / max(attempts, 1) > OPT_FAIL_MAX_RATE:
                raise RuntimeError(
                    f"[cefmarkov] optimizer/clustering failed on {len(failures)}/{attempts} months "
                    f"(>{OPT_FAIL_MAX_RATE:.0%}); failing loudly per QF-04"
                )
        return Wm.dropna(how="all")

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = (
            prices_daily
            if prices_daily is not None
            else pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float)
        )
        px = px.sort_index()
        tickers = self.universe
        px = px[tickers].dropna(how="all")
        # warmup rule: no weights before every ticker has data
        first_ok = px.dropna().index
        if len(first_ok) == 0:
            raise RuntimeError("CEFMarkov: no overlapping price history.")
        px = px.loc[first_ok[0] :]
        Bm = self._monthly_weights(px)
        if len(Bm) == 0:
            raise RuntimeError("CEFMarkov: no valid monthly weights.")
        # Convention A: Bm[t] = signal decided at month-end close t.
        # Daily ffill; the runner's B.shift(1) applies execution lag.
        # No zero-fill through warmup: leading NaNs stay NaN, then trim.
        B_d = Bm.reindex(px.index.union(Bm.index)).sort_index().ffill()
        B_d = B_d.reindex(px.index)
        ok = B_d.notna().all(axis=1)
        if not ok.any():
            raise RuntimeError("CEFMarkov: no valid daily weights.")
        B_d = B_d.loc[ok.idxmax() :]
        X_d = px[tickers].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = X_d.loc[B_d.index]
        res = AlgoResult(X_d, B_d[tickers], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.opt_failures = len(getattr(self, "_opt_failures", []))
        res.opt_failure_dates = [d.date() for d in getattr(self, "_opt_failures", [])]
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
    print("CLUSTERED EFFICIENT FRONTIER MARKOV REGIMES (Alexander et al. 2026)")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            a = CEFMarkov.from_registry(mode)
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
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "cefmarkov_validation_20261013.csv"), index=False)
    print("\nwrote data/cefmarkov_validation_20261013.csv")


if __name__ == "__main__":
    main()
