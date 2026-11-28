#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FACTOR TIMING WITH TRANSACTION COSTS — Lalwani & Gunturu (2026).

Annual tangency timing over 50 long-short smart-beta (anomaly) factors,
net of trading costs: each June, weights are reset from the preceding
120 months of factor returns (expected returns = rolling sample mean,
covariance = shrinkage estimator in the paper), then held for 12 months
with buy-and-hold drift. The timed portfolio is compared against the
equal-weighted factor portfolio, before and after an additional
timing-portfolio transaction cost.

SOURCE:
  - Paper: Lalwani & Gunturu (2026), "Factor timing with transaction
    costs", revised manuscript for Borsa Istanbul Review.
    SSRN abstract_id=7634558. Upload: ~/workspace/user/files/ssrn-7634558.pdf
    (23 pages, 509,393 bytes, verified complete 2026-10-24).
  - Replication status: PARTIAL — see the QIS gap below. The weight RULE
    (tangency objective, windows, constraints, holding) is fully disclosed
    and implemented; the paper's headline covariance estimator (QIS)
    could NOT be reproduced from the text, so the modes use the paper's
    own documented robustness variant (sample covariance, Table 6).
  - What was implemented: June formation from the preceding 120 monthly
    net-of-cost factor returns; tangency portfolio maximising estimated
    Sharpe with zero risk-free rate; constrained set W_LO = {w >= 0,
    sum w = 1}; unconstrained set W_U = {sum w = 0, sum |w| = 1}; plus the
    Unconstrained (Ex-DivYieldST) variant; weights fixed at June
    formation and held 12 months with buy-and-hold drift within the
    holding year. Factor returns are the Chen & Velikov (2023) anomaly
    returns, cost-mitigated (opt) variant, net of trading costs.
  - QIS GAP (named follow-up, NOT silently substituted): the paper's
    headline covariance is the QIS estimator of Ledoit & Wolf (2022),
    but the typeset shrinkage formula is garbled in text extraction and
    five candidate shrinkers (constant-correlation target, identity
    target, diagonal target, Ledoit-Wolf linear shrinkage, and a
    quadratic-inverse-shrinkage form) all UNDERSHOT the paper's QIS
    targets (best candidate: constrained Sharpe 0.786 vs paper 0.891;
    sample covariance gives 0.863-0.879). The modes therefore use sample
    covariance — the paper's Table 6 robustness variant — and the QIS
    targets are quoted alongside as the gap to close, not claimed.
  - Deviations: (D1) Sample covariance instead of QIS (above). (D2) The
    formation window ends in the formation month June (120 months ending
    June); the paper says "preceding T=120" which could also read as
    ending May — the May-ending sensitivity is printed by main() and
    differs only slightly (see WHERE TO FIND RESULTS). (D3) The final
    holding cohort (June 2020 formation) is truncated at Dec 2020, where
    the factor data end (6 of 12 holding months). (D4) Modes are gross
    of the ADDITIONAL timing-portfolio cost (paper Table 1 basis); the
    paper's Table 8 cost sensitivity (50 bps: constrained 0.835,
    unconstrained 1.776, ex-DivYieldST 0.894 full-sample) is quoted in
    the docstring, not built as separate modes. (D5) Factor returns are
    already net of trading costs at the factor level (Chen & Velikov
    cost mitigation); no further cost layer is applied.
  - Validation (2026-10-24, sample covariance, June-ending window,
    buy-and-hold drift, paper stats convention mean x 12 / vol x sqrt(12)):
    see WHERE TO FIND RESULTS. Paper Table 1 (QIS, before additional
    timing cost): constrained 3.289%/3.694%/0.891/-10.859%; unconstrained
    2.771%/1.452%/1.909/-3.515%; ex-DivYieldST 1.239%/1.170%/1.059/-2.314%;
    1/N 2.525%/3.819%/0.661/-8.770%. Paper Table 6 (sample covariance):
    constrained full Sharpe 0.841, post-2000 0.629.

ALGORITHM INTUITION:
  Anomaly premia are not constant: a factor that paid for the last ten
  years is expected to keep paying, and factors that zig while others
  zag diversify each other. The tangency portfolio formalises that bet:
  maximise expected return per unit of estimated risk, with the
  constraint set deciding how much conviction is allowed — long-only
  (a diversified factor fund) vs dollar-neutral long-short (a pure
  timing bet that can also short the factors expected to lose). The
  annual reset keeps turnover low enough that the timing gain is not
  eaten by the cost of trading it — the paper's central question.

WHEN IT WORKS:
  Persistent factor premia with stable correlations (the long 1974-2000
  stretch, where the unconstrained timing Sharpe exceeds 1.9 in the
  paper): the tangency weights load the factors whose premia survived
  the estimation window and hedge the correlated losers.

WHEN IT DOESN'T:
  Factor-premium decay and crowding (post-2000: every timing Sharpe
  roughly halves in the paper, and the constrained long-only timing
  portfolio's edge over 1/N narrows to ~0.17 Sharpe): ten-year means
  extrapolate a premium that is no longer there, and the optimiser
  concentrates into yesterday's winners. Estimation noise in a 50x50
  covariance from 120 observations is the standing risk — the paper's
  motivation for shrinkage in the first place.

PAPER-UNIQUE ITEMS:
  - Universe: EXACTLY 50 long-short smart-beta factors with complete
    monthly net returns Jun 1964-Dec 2020 in the Chen & Velikov (2023)
    cost-mitigated (opt) panel. (The base panel has 51; the extra signal
    is CoskewACX, incomplete over the window. The optvw variant does NOT
    match the paper's numbers; the opt variant does.)
  - Formation: each June from June 1974; T=120 preceding monthly net
    returns; expected returns = rolling sample mean; covariance = QIS
    (headline) / sample (this build, Table 6 variant).
  - Objective: tangency portfolio maximising estimated Sharpe with
    zero risk-free rate (implemented as min w'Vw s.t. w'mu = 1, then
    normalised to the constraint set — scale-free reformulation).
  - Constraint sets: W_LO = {w >= 0, sum w = 1}; W_U = {sum w = 0,
    sum |w| = 1}; Ex-DivYieldST = W_U on the 49 factors excluding
    DivYieldST (the paper's top-5 long weights in order: DelFINL, BMdec,
    EntMult, IdioVol3F, CBOperProf — matched in kind by this build).
  - Holding: weights fixed at June formation, held 12 months
    (July-June) with buy-and-hold drift; monthly portfolio return =
    sum(pos * r) / sum(pos) for long-only, / sum|pos| for long-short.
  - Timing-portfolio cost sensitivity (paper Table 8): 0/25/50/100/150
    bps two-way; at 50 bps, full-sample Sharpes 0.835 / 1.776 / 0.894.

DRAWDOWN ANATOMY (this build, sample covariance — observed):
  - Constrained MaxDD -10.6% (paper QIS -10.859%): the long-only timing
    portfolio's worst hole is a slow grind, not a crash — a diversified
    long-only factor fund rarely gaps. Mechanism: estimation-window
    losers that keep losing inside a long-only book. [observed]
  - Unconstrained MaxDD -3.3% (paper QIS -3.515%): the dollar-neutral
    timing book's drawdown is an order of magnitude smaller than the
    long-only book's, because factor-market beta is hedged by
    construction. Mechanism: residual factor-premium risk only.
    [observed]
  Lesson: the paper's "timing works" claim is really two claims — the
  long-short timing book is a low-drawdown premium harvester, while
  the long-only book is a diversified factor fund whose edge is
  mostly diversification, not timing.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_factortiming.py`
    (full + post-2000 stats per mode, May-window sensitivity, and the
    ex-DivYieldST top-weight check).
  - Spec: docs/specs/factortiming.md.
  - Literature: docs/literature/lalwani_gunturu_factortiming_2026/
    (paper PDF + source.md).
  - Data: research/sandbox/data/chenvelikov_opt.csv (Chen & Velikov
    2023 cost-mitigated anomaly panel, via the authors' Google Drive
    copy; regenerable — see DATA below; NOT committed).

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
import urllib.request
import zipfile

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from scipy.optimize import minimize  # noqa: E402

from algo import Algo  # noqa: E402

# ---------------------------------------------------------------- DATA
# Sandbox-local cache (NOT the root ensure_cache registry: sandbox-only,
# so no root file is touched). The factor panel is Chen & Velikov (2023),
# "Zeroing in on the Expected Returns of Anomalies", Table 2 Panel B
# (cost mitigation optimised in-sample), distributed as a Google Drive
# zip by the authors. If the CSV is missing it is downloaded + extracted
# once; on failure the strategy FAILS LOUDLY naming the manual step.
DATA_DIR = os.path.join(_HERE, "data")
_CSV = "chenvelikov_opt.csv"
_DRIVE_ID = "1Qex8yiOVkdR9ekG0m0-82j9n4iD6phxY"
_MANUAL_STEP = (
    "Manually download the Chen & Velikov anomaly zip "
    "(Google Drive file id 1Qex8yiOVkdR9ekG0m0-82j9n4iD6phxY) "
    "and place long-short-opt.csv as research/sandbox/data/chenvelikov_opt.csv"
)


def _ensure_panel_csv():
    path = os.path.join(DATA_DIR, _CSV)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    os.makedirs(DATA_DIR, exist_ok=True)
    print("[factortiming] cache miss: downloading Chen & Velikov zip ...", flush=True)
    try:
        tmp = os.path.join(DATA_DIR, "_chenvelikov.zip")
        urllib.request.urlretrieve(f"https://drive.google.com/uc?export=download&id={_DRIVE_ID}", tmp)
        with zipfile.ZipFile(tmp) as zf:
            zf.extract("long-short-opt.csv", DATA_DIR)
        os.replace(os.path.join(DATA_DIR, "long-short-opt.csv"), path)
        os.remove(tmp)
    except Exception as exc:  # noqa: BLE001 — fail loudly, name the fix
        raise RuntimeError(f"[factortiming] FAILED to fetch factor panel: {exc}. {_MANUAL_STEP}") from exc
    if os.path.getsize(path) == 0:
        raise RuntimeError(f"[factortiming] panel CSV is empty. {_MANUAL_STEP}")
    print("[factortiming] factor panel ready.", flush=True)
    return path


def _load_panel():
    """50 signals with complete monthly net returns Jun 1964-Dec 2020."""
    df = pd.read_csv(_ensure_panel_csv())
    piv = df.pivot(index="month", columns="signal", values="net_ret")
    piv.index = pd.to_datetime(piv.index.astype(str), format="%Y%m")
    sub = piv.loc["1964-06":"2020-12"]
    keep = sub.columns[sub.notna().all()]
    return sub[keep]


# ------------------------------------------------------------- MODES
MODE_REGISTRY = {
    "ft_constrained": {
        "label": "Factor timing, constrained long-only (W_LO)",
        "kind": "constrained",
        "citation": "Lalwani & Gunturu (2026), Table 1 (QIS): 3.289%/3.694%/0.891/-10.859%; Table 6 (sample cov): Sharpe 0.841.",
    },
    "ft_unconstrained": {
        "label": "Factor timing, unconstrained dollar-neutral (W_U)",
        "kind": "unconstrained",
        "citation": "Lalwani & Gunturu (2026), Table 1 (QIS): 2.771%/1.452%/1.909/-3.515%.",
    },
    "ft_exdiv": {
        "label": "Factor timing, unconstrained ex-DivYieldST (W_U, 49 factors)",
        "kind": "exdiv",
        "citation": "Lalwani & Gunturu (2026), Table 1 (QIS): 1.239%/1.170%/1.059/-2.314%.",
    },
    "ft_equalweight": {
        "label": "Equal-weighted 50 factors (1/N benchmark)",
        "kind": "ew",
        "citation": "Lalwani & Gunturu (2026), Table 1: 2.525%/3.819%/0.661/-8.770%.",
    },
}

_PANEL = None


def _panel():
    global _PANEL
    if _PANEL is None:
        _PANEL = _load_panel()
    return _PANEL


def _tangency_weights(mu, S, kind, cols):
    n = len(mu)
    if kind == "ew":
        return np.full(n, 1.0 / n)
    if kind == "constrained":
        res = minimize(
            lambda w: w @ S @ w,
            np.full(n, 1.0 / n),
            bounds=[(0, None)] * n,
            constraints=[{"type": "eq", "fun": lambda w: w @ mu - 1}],
            method="SLSQP",
            options={"maxiter": 500, "ftol": 1e-12},
        )
        w = res.x
        return w / w.sum()
    # Unconstrained dollar-neutral tangency: min w'Vw s.t. w'mu = 1, sum w = 0.
    keep = [i for i, c in enumerate(cols) if kind != "exdiv" or c != "DivYieldST"]
    mu_k, S_k = mu[keep], S[np.ix_(keep, keep)]
    Sinv = np.linalg.inv(S_k)
    A = np.vstack([mu_k, np.ones(len(keep))])
    b = np.array([1.0, 0.0])
    w_k = Sinv @ A.T @ np.linalg.solve(A @ Sinv @ A.T, b)
    w_k = w_k / np.abs(w_k).sum()
    w = np.zeros(n)
    w[keep] = w_k
    return w


def _drift_returns(Rm, w, longonly):
    """Buy-and-hold within the holding year: positions drift by (1+r);
    monthly return = sum(pos*r) / sum(pos) [long-only] or / sum|pos|
    [long-short, gross-exposure normalisation]."""
    pos = w.copy()
    rets = []
    for row in Rm:
        denom = np.sum(pos) if longonly else np.sum(np.abs(pos))
        rets.append(np.sum(pos * row) / denom if denom != 0 else 0.0)
        pos = pos * (1 + row)
    return rets


def compute_mode_returns(mode, window_end="june"):
    """Monthly timing-portfolio returns, Jul 1974-Dec 2020.

    window_end='june': formation window = 120 months ending in the June
    formation month (primary; see D2). 'may': 120 months ending May.
    """
    cfg = MODE_REGISTRY[mode]
    R = _panel()
    cols = list(R.columns)
    rets, idx = [], []
    for year in range(1974, 2021):
        form = pd.Timestamp(year=year, month=6, day=1)
        if window_end == "june":
            win = R.loc[form - pd.DateOffset(months=119) : form]
        else:
            win = R.loc[form - pd.DateOffset(months=120) : form - pd.DateOffset(months=1)]
        if len(win) < 120:
            continue
        mu = win.mean().values
        S = np.cov(win.values - mu, rowvar=False, ddof=1)
        w = _tangency_weights(mu, S, cfg["kind"], cols)
        held = pd.date_range(form + pd.DateOffset(months=1), form + pd.DateOffset(months=12), freq="MS")
        held = [d for d in held if d in R.index]
        Rm = R.loc[held].values
        rets.extend(_drift_returns(Rm, w, cfg["kind"] in ("constrained", "ew")))
        idx.extend(held)
    out = pd.Series(rets, index=pd.DatetimeIndex(idx), dtype=float)
    return out.sort_index()


def _paper_stats(rets):
    r = pd.Series(rets).dropna()
    mean_ann = r.mean() * 12
    vol_ann = r.std(ddof=1) * np.sqrt(12)
    sharpe = mean_ann / vol_ann if vol_ann > 0 else np.nan
    eq = (1 + r).cumprod()
    maxdd = (eq / eq.cummax() - 1).min()
    return {"n": int(len(r)), "mean_ann": mean_ann, "vol_ann": vol_ann, "sharpe": sharpe, "maxdd": maxdd, "equity": eq}


class FactorTimingAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it).

    The timing portfolio is a monthly factor allocation, not a daily
    price-panel portfolio, so run() returns monthly returns + equity
    directly rather than forcing them through AlgoResult's daily
    weight engine.
    """

    SELF_LOADING = True

    def __init__(self, mode="ft_constrained", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown factortiming mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return FactorTimingAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("FactorTimingResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return FactorTimingAlgo.from_registry(mode).run()


def main():
    R = _panel()
    print("=" * 76)
    print("FACTOR TIMING WITH TRANSACTION COSTS — Lalwani & Gunturu (2026)")
    print(f"Factor panel: {R.shape[1]} signals, {R.index[0].date()} -> {R.index[-1].date()}")
    print("Paper Table 1 (QIS, before addl. timing cost): con 3.289/3.694/0.891/-10.859;")
    print("  unc 2.771/1.452/1.909/-3.515; exdiv 1.239/1.170/1.059/-2.314; 1/N 2.525/3.819/0.661/-8.770")
    print("Paper Table 6 (sample cov): constrained Sharpe 0.841 full / 0.629 post-2000.")
    print("This build: SAMPLE covariance (QIS gap — see docstring). Paper stats convention.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _paper_stats(res.returns)
        post = res.returns[res.returns.index >= "2000-01-01"]
        st_post = _paper_stats(post)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  FULL     N={st['n']:4d}  mean {st['mean_ann'] * 100:6.3f}%  "
            f"vol {st['vol_ann'] * 100:5.3f}%  Sharpe {st['sharpe']:5.3f}  "
            f"MaxDD {st['maxdd'] * 100:7.3f}%"
        )
        print(
            f"  POST-2000 N={st_post['n']:4d}  mean {st_post['mean_ann'] * 100:6.3f}%  "
            f"vol {st_post['vol_ann'] * 100:5.3f}%  Sharpe {st_post['sharpe']:5.3f}  "
            f"MaxDD {st_post['maxdd'] * 100:7.3f}%"
        )
    # Sensitivity: May-ending formation window (paper's "preceding T=120" ambiguity).
    print("\n--- Sensitivity: May-ending 120m window (sample cov) ---")
    for mode in ("ft_constrained", "ft_unconstrained", "ft_exdiv"):
        st = _paper_stats(compute_mode_returns(mode, window_end="may"))
        print(
            f"  {mode:16s} Sharpe {st['sharpe']:5.3f}  mean {st['mean_ann'] * 100:6.3f}%  "
            f"MaxDD {st['maxdd'] * 100:7.3f}%"
        )
    # Ex-DivYieldST top-weight check (paper order: DelFINL, BMdec, EntMult, IdioVol3F, CBOperProf).
    cols = list(R.columns)
    wsum = np.zeros(len(cols))
    for year in range(1974, 2021):
        form = pd.Timestamp(year=year, month=6, day=1)
        win = R.loc[form - pd.DateOffset(months=119) : form]
        if len(win) < 120:
            continue
        mu = win.mean().values
        S = np.cov(win.values - mu, rowvar=False, ddof=1)
        wsum += _tangency_weights(mu, S, "exdiv", cols)
    avg = wsum / 47
    order = np.argsort(-avg)
    print("\n--- Ex-DivYieldST average signed weights, top 5 long ---")
    print("  ", [(cols[i], round(float(avg[i] * 100), 2)) for i in order[:5]])
    print("   Paper top 5 long: DelFINL 5.92, BMdec 3.78, EntMult 3.18, IdioVol3F 2.39, CBOperProf 2.29")


if __name__ == "__main__":
    main()
