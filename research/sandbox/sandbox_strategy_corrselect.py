#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CORRELATION-AWARE HQM SELECTION — original research (Maulin's ideas, 2026).

SOURCE:
  - Original research, NOT a paper replication. These two experiments
    were proposed by Maulin (Oct 24, 2026) as extensions of the library's
    HQM strategy (luram94/momentum_trader, Qullamaggie-inspired;
    strategy_hqm.py at root, promoted Oct 24, 2026). No paper is
    claimed, no published numbers are replicated, and no result below
    is attributable to any paper. The baseline being attacked is
    hqm_base: 11.01% CAGR / 0.51 Sharpe / -58.83% MaxDD on the PIT
    S&P 500 panel, 2000+ window (see WHERE TO FIND RESULTS).
  - Replication status: original research. The signal, universe, and
    execution are copied exactly from strategy_hqm.py so that only the
    SELECTION rule differs; any gap vs hqm_base is therefore a
    selection effect, not a signal, universe, or cost difference.
  - What was implemented: (1) correlation-penalized greedy selection
    (corrpen): build the top-8 greedily, penalizing each candidate by
    its average trailing correlation to names already selected.
    (2) correlation-cluster ranking (corrclust): greedily group the
    eligible universe into correlation clusters and take the best-HQM
    name per cluster, up to 8 names.
  - Deviations from hqm_base: selection rule only. Universe (PIT
    S&P 500 membership), four-horizon percentile score (21/63/126/252
    trading days), 25th-percentile gate on every horizon, top-8
    equal weight, monthly calendar-month-end signals, 0.1% one-way
    slippage, and the daily post-decision weight engine are all
    identical to strategy_hqm.py. The regime overlay (hqm_regime) is
    NOT included: the question here is selection, not exposure.

ALGORITHM INTUITION:
  hqm_base's weakness is concentration: its top 8 by momentum score
  tend to come from one factor cohort, so they fall together
  (-58.83% MaxDD, deeper than SPY's). Both experiments attack that
  weakness with the same intuition — a name's marginal value to the
  portfolio is not its standalone momentum rank, but its momentum
  rank MINUS how much it duplicates what is already held:
  - corrpen prices duplication continuously: each candidate's score
    is reduced by lambda x its average correlation to the names
    already picked, so a highly correlated second name must be much
    stronger on momentum to displace a diversifying name.
  - corrclust prices duplication discretely: names that move together
    are forced to compete for a single slot, so the portfolio is
    spread across return-behaviour groups rather than across labels
    (sectors, which cross-load in crises — e.g. 2022, when energy,
    commodities, and value stocks clustered together regardless of
    GICS label).
  The bet in both cases: giving up some standalone momentum rank
  buys a drawdown cut that more than compensates in risk-adjusted
  terms. If it does not, the honest verdict is that diversification
  costs return here, and the baseline stands.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works when momentum leadership is concentrated (one cohort leads
  and the top-8 list is really one bet repeated eight times): the
  penalty/cluster then forces genuine spread, and the drawdown cut
  should show up exactly in the episodes where hqm_base falls
  hardest (leadership inversions, 2022-style growth unwinds).
  Doesn't work when leadership is broad and the top-8 names are
  already diverse: the penalty then displaces strong names for
  weaker, less-correlated ones for no benefit, and CAGR falls with
  no drawdown compensation. Also doesn't work in systemic crises
  where trailing correlations spike toward 1 for everything: the
  penalty becomes nearly uniform (corrpen) or collapses the universe
  into one or two clusters (corrclust, remainder held in cash),
  so neither rule can diversify away a market-wide fall — it can
  only avoid concentrating it further.

PAPER-UNIQUE ITEMS:
  - There is no paper, so there are no paper-unique items. Every
    parameter below is OUR spec, chosen before seeing results except
    where the tuning caveat in WHERE TO FIND RESULTS says otherwise:
  - HQM score: percentile (0-100) on 21/63/126/252-day returns,
    mean percentile, gate at >=25th percentile on EVERY horizon
    (identical to strategy_hqm.py).
  - Trailing correlation: 252 trading days of daily returns ENDING
    AT the signal date (window [loc-251, loc] in panel coordinates),
    Pearson correlation. Columns with fewer than 126 valid daily
    returns in the window are dropped from the correlation step
    (they can still be picked by corrpen_l0, which uses no
    correlation). Missing pairwise correlations are treated as 0
    (no penalty, no cluster membership) — a stated convention, not
    a data fill.
  - corrpen penalty: adjusted score = HQM percentile score
    (0-100 points) - lambda x mean correlation to selected names.
    Lambda units are therefore PERCENTILE POINTS PER UNIT
    CORRELATION: lambda=25 means a candidate correlated 0.80 with
    the selected set loses 20 score points; lambda=100 means the
    same candidate loses 80 points. Grid: 0 (baseline replication),
    25, 50, 100. Lambda=0 must reproduce hqm_base picks exactly.
  - corrclust grouping: greedy, in descending HQM-score order.
    A candidate joins the existing cluster with the HIGHEST average
    correlation to its members if that average is >= the threshold
    (0.50 for corrclust_c50, 0.30 for corrclust_c70 — the mode
    suffix is the DISTANCE threshold 1 - threshold, i.e. c50 groups
    at corr >= 0.50, c70 groups at corr >= 0.30); otherwise it
    starts a new cluster. Picks are the best-scoring name of each
    cluster, clusters ordered by their best score, up to 8 names.
    If fewer than 8 clusters exist, the remainder is held in CASH
    (no fallback fill from already-represented clusters — filling
    would defeat the point). Each pick occupies one of 8 equal
    slots at 1/8 weight, so a 5-cluster month holds 5/8 invested
    and 3/8 cash; picks are NOT grossed up to 1/n. This is a stated
    design choice, and it makes corrclust systematically less than
    fully invested in high-correlation regimes.
  - Costs: 0.1% one-way slippage on traded notional at each signal,
    exactly as in strategy_hqm.py. No other costs.
  - NO-LOOK-AHEAD (explicit, because this is the flaw that killed
    the earlier thinkv2 "factor diversity" attempt, which used
    in-sample fits and a look-ahead month): every input to a signal
    — prices for the HQM returns, membership at the signal date,
    and the 252-day correlation window — uses data with timestamps
    <= the signal date only. Correlations are trailing, never
    full-sample, never same-month, never forward-filled across the
    signal date. Cluster assignments and greedy picks are computed
    at the signal date from that same trailing window.

DRAWDOWN ANATOMY:
  (Filled in from the run in WHERE TO FIND RESULTS; do not quote
  hqm_base's episodes as if they were measured here. The mechanism
  to check is whether the worst episodes for corrpen/corrclust are
  shallower than hqm_base's -58.83%, and if so, in which episodes
  and at what CAGR cost.)
  - Baseline for comparison: hqm_base -58.83% MaxDD, concentrated
    8-stock momentum failing when leadership inverts (2022-style
    growth unwind; picks concentrate in the same factor cohort, so
    all 8 fall together). hqm_regime cuts it to -48.02% but at a
    large CAGR cost (7.13% vs 11.01%) because the exposure ladder
    lags: it de-risks AFTER the QQQ SMAs flip.
  - corrpen/corrclust episodes: corrpen_l25's worst episode is
    still the GFC (peak 2007-10-18, trough 2009-03-09, -58.98%) —
    the penalty did not touch the baseline's worst fall. corrclust_c70
    is the exception: its worst episode is COVID (peak 2018-09-12,
    trough 2020-03-23, -41.99%), because its GFC-window drawdown is
    only -38.18% vs hqm_base's -58.83% in the same window, while
    its COVID-window drawdown (-41.99%) is essentially the
    baseline's (-44.46%). The cluster rule's drawdown cut is
    therefore GFC-specific, not a general crash shield — and it
    comes with a systematic cash drag (mean 7.04 picks of 8 on
    2000+ signals, vs 8.0 for the baseline), i.e. ~12% average
    cash in high-correlation regimes.

WHERE TO FIND RESULTS:
  - Baseline (strategy_hqm.py, PIT S&P 500, 2000+ window, 0.1%
    slippage): hqm_base 11.01% CAGR / 0.51 Sharpe / -58.83% MaxDD;
    hqm_regime 7.13% / 0.44 / -48.02%; SPY buy-hold (docstring
    figure, provenance flagged unverified at promotion) 6.87% /
    0.45 / -53.54%.
  - This file's results (same window, same stats convention:
    CAGR by calendar years, Sharpe = mean/std x sqrt(252), MaxDD
    from the equity curve; window = equity sliced to >= 2000-01-01
    and renormalized, the same slice rule the promotion used to
    reproduce hqm_base's 2000+ figures exactly; run 2026-10-24,
    385 signals; turnover = mean one-way traded notional per
    signal; holdcorr = mean pairwise trailing-252d correlation of
    holdings, averaged over signals):
    corrpen_l0   (baseline replication): 2000+ 11.01% / 0.51 /
      -58.83%; turnover 0.522; holdcorr 0.311. Picks identical to
      hqm_base by construction; the 2000+ figures reproduce
      hqm_base EXACTLY, which validates the engine copy.
    corrpen_l25: 2000+ 12.11% / 0.56 / -58.98%; turnover 0.513;
      holdcorr 0.253. CAGR +1.10pp and Sharpe +0.05 vs baseline,
      but NO drawdown cut — the worst episode is unchanged.
    corrpen_l50: 2000+ 10.65% / 0.52 / -59.91%; turnover 0.508;
      holdcorr 0.219. Worse on CAGR and drawdown than baseline.
    corrpen_l100: 2000+ 10.29% / 0.52 / -57.48%; turnover 0.498;
      holdcorr 0.176. A 1.35pp drawdown cut for a 0.72pp CAGR cost.
    corrclust_c50: 2000+ 9.32% / 0.48 / -52.59%; turnover 0.521;
      holdcorr 0.244. A 6.24pp drawdown cut for a 1.69pp CAGR cost.
    corrclust_c70: 2000+ 10.48% / 0.59 / -41.99%; turnover 0.469;
      holdcorr 0.157; mean 7.04 picks of 8 on 2000+ signals. A
      16.84pp drawdown cut for a 0.53pp CAGR cost, Sharpe up
      0.51 -> 0.59 — the only mode that cuts drawdown materially
      without giving up much return.
  - Verdict: corrpen as a family does NOT solve the problem it
    was built for — holding correlation falls monotonically with
    lambda (0.311 -> 0.253 -> 0.219 -> 0.176) yet drawdown does
    not (it is flat or worse until lambda=100, and then only
    slightly better). Lower average correlation among holdings is
    not, by itself, drawdown protection: the GFC fall was systemic
    enough that even decorrelated momentum names fell together.
    corrclust_c70 DOES cut drawdown, and the mechanism is visible:
    in the GFC window it draws down -38.18% vs -58.83% for the
    baseline, at the cost of ~12% average cash (7.04/8 picks) and
    0.53pp of CAGR. That is a genuine, mechanism-backed improvement
    in risk-adjusted terms (Sharpe 0.59 vs 0.51), but it is NOT an
    out-of-sample result: the threshold (corr >= 0.30) was one of
    only two a-priori values run on this same window, and the
    COVID drawdown is uncut (-41.99% vs -44.46%), so the rule
    should be read as "GFC drawdown cut, not crash-proofing."
    corrpen_l25's CAGR/Sharpe edge (+1.10pp / +0.05) with no
    drawdown cut is the most likely tuning artefact in the set
    and should not be promoted on its own.
  - Tuning caveat (read before quoting any mode): lambda and the
    cluster thresholds were chosen as a small a-priori grid, but
    they were still SELECTED on the same 2000+ window they are
    evaluated on. No mode below is out-of-sample validated. The
    untuned comparison is corrpen_l0 (lambda=0, which must equal
    hqm_base) and, for corrclust, the fact that neither threshold
    was optimized by search — only two a-priori values were run.
    A mode that wins only at one tuned lambda/threshold and loses
    at its neighbours is a tuning artefact, not a finding.
  - Spec: docs/specs/corrselect.md.
  - Literature: none (original research; no paper to file).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If in
  doubt, mark a section "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv", "membership/sp500.csv"],
}

DATA_DIR = os.path.join(REPO_ROOT, "data")

HORIZONS = {"r1m": 21, "r3m": 63, "r6m": 126, "r1y": 252}
MIN_PCT = 25.0
TOP_N = 8
SLIPPAGE = 0.001
CORR_WINDOW = 252
CORR_MIN_OBS = 126


# ============================================================
# MODE REGISTRY
# ============================================================
CORRSELECT_MODE_REGISTRY = {
    "corrpen_l0": {
        "label": "HQM top-8, lambda=0 (baseline replication of hqm_base)",
        "kind": "corrpen",
        "lam": 0.0,
        "tickers": {},
    },
    "corrpen_l25": {
        "label": "Correlation-penalized greedy, lambda=25 pct-points/unit corr",
        "kind": "corrpen",
        "lam": 25.0,
        "tickers": {},
    },
    "corrpen_l50": {
        "label": "Correlation-penalized greedy, lambda=50 pct-points/unit corr",
        "kind": "corrpen",
        "lam": 50.0,
        "tickers": {},
    },
    "corrpen_l100": {
        "label": "Correlation-penalized greedy, lambda=100 pct-points/unit corr",
        "kind": "corrpen",
        "lam": 100.0,
        "tickers": {},
    },
    "corrclust_c50": {
        "label": "Correlation clusters, join threshold corr>=0.50, best per cluster",
        "kind": "corrclust",
        "threshold": 0.50,
        "tickers": {},
    },
    "corrclust_c70": {
        "label": "Correlation clusters, join threshold corr>=0.30, best per cluster",
        "kind": "corrclust",
        "threshold": 0.30,
        "tickers": {},
    },
}
MODE_REGISTRY = CORRSELECT_MODE_REGISTRY


def _load_pit_panel():
    taa_path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(taa_path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    mem = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")
    return px, mem


def _signal_dates(px: pd.DataFrame) -> pd.DatetimeIndex:
    idx = pd.Series(1, index=px.index)
    sig = idx.resample("ME").last().index
    sig = sig[sig.isin(px.index)]
    vcount = px.notna().sum(axis=1)
    vmax = vcount.rolling(252, min_periods=1).max()
    keep = (vcount.reindex(sig) >= 0.5 * vmax.reindex(sig)).to_numpy()
    sig = sig[keep]
    return pd.DatetimeIndex(sorted(sig))


def _candidates_at(px, mem, t):
    m = mem[(mem["date_added"] <= t) & ((mem["date_removed"].isna()) | (mem["date_removed"] > t))]
    members = [x for x in m["ticker"].unique() if x in px.columns]
    return members


def _hqm_scores(px, signal_date, candidates):
    """HQM percentile scores, identical to strategy_hqm.py.

    Returns a Series of mean-percentile scores, descending, restricted
    to stocks passing the >=25th-percentile gate on every horizon.
    """
    loc = px.index.get_loc(signal_date)
    if loc < HORIZONS["r1y"] + 1:
        return pd.Series(dtype=float)

    def _price_at(back: int) -> pd.Series:
        w = px.iloc[max(0, loc - back - 5) : loc - back + 1][candidates]
        return w.ffill().iloc[-1]

    p_now = _price_at(0)
    rets = {}
    for k, lag in HORIZONS.items():
        p_then = _price_at(lag)
        r = p_now / p_then - 1.0
        r = r[np.isfinite(r)]
        rets[k] = r
    ret_df = pd.DataFrame(rets).dropna()
    if ret_df.empty:
        return pd.Series(dtype=float)
    pct = ret_df.rank(pct=True) * 100.0
    qual = pct[pct.min(axis=1) >= MIN_PCT]
    if qual.empty:
        return pd.Series(dtype=float)
    return qual.mean(axis=1).sort_values(ascending=False)


def _trailing_corr(rets, px_index, signal_date, names):
    """Trailing 252-day daily-return Pearson correlation, lagged.

    Window is [loc-251, loc] in panel coordinates, i.e. daily returns
    with timestamps <= the signal date only. Columns with fewer than
    126 valid returns in the window are dropped. Missing pairwise
    values are filled with 0.0 (stated convention).
    """
    loc = px_index.get_loc(signal_date)
    if loc < CORR_WINDOW:
        return pd.DataFrame(index=names, columns=names, dtype=float)
    window = rets.iloc[loc - CORR_WINDOW + 1 : loc + 1][names]
    valid = window.notna().sum()
    keep = valid[valid >= CORR_MIN_OBS].index.tolist()
    if len(keep) < 2:
        return pd.DataFrame(index=names, columns=names, dtype=float)
    corr = window[keep].corr()
    return corr.fillna(0.0)


def _corrpen_picks(scores, corr, lam, top_n=TOP_N):
    """Greedy: first pick = highest score; each next pick maximises
    score - lam x mean correlation to the names already selected."""
    if scores.empty:
        return []
    if lam == 0.0:
        return scores.head(top_n).index.tolist()
    remaining = scores.index.tolist()
    selected = [remaining.pop(0)]
    while remaining and len(selected) < top_n:
        best, best_adj = None, -np.inf
        for cand in remaining:
            if cand in corr.columns and selected:
                cs = [corr.at[cand, s] for s in selected if cand in corr.index and s in corr.columns]
                mean_corr = float(np.mean(cs)) if cs else 0.0
            else:
                mean_corr = 0.0
            adj = float(scores[cand]) - lam * mean_corr
            if adj > best_adj:
                best, best_adj = cand, adj
        selected.append(best)
        remaining.remove(best)
    return selected


def _corrclust_picks(scores, corr, threshold, top_n=TOP_N):
    """Greedy correlation-threshold grouping, in score order.

    A candidate joins the existing cluster with the highest average
    correlation to its members if that average >= threshold, else it
    starts a new cluster. Picks = best-scoring name of each cluster,
    clusters ordered by best score, up to top_n. Fewer clusters than
    top_n -> remainder held in cash (no fill).
    """
    if scores.empty:
        return []
    clusters = []  # list of lists, in order of first (best) member
    for cand in scores.index:
        best_ci, best_corr = None, -np.inf
        for ci, members in enumerate(clusters):
            cs = [corr.at[cand, m] for m in members if cand in corr.index and m in corr.columns]
            mean_corr = float(np.mean(cs)) if cs else 0.0
            if mean_corr > best_corr:
                best_ci, best_corr = ci, mean_corr
        if best_ci is not None and best_corr >= threshold:
            clusters[best_ci].append(cand)
        else:
            clusters.append([cand])
    return [c[0] for c in clusters[:top_n]]


class CorrSelectResults:
    def __init__(self, B, X, equity, picks, diagnostics):
        self.B = B
        self.X = X
        self.equity = equity
        self.picks = picks
        self.diagnostics = diagnostics


class CorrSelect(Algo):
    """Correlation-aware HQM selection (original research)."""

    PIT_MANAGED_UNIVERSE = True

    def __init__(
        self, kind: str = "corrpen", lam: float = 0.0, threshold: float = 0.50, mode: str = "corrpen_l0", **kwargs
    ):
        super().__init__(min_history_days=HORIZONS["r1y"] + 5, **kwargs)
        self.kind = kind
        self.lam = lam
        self.threshold = threshold
        self.mode = mode
        self.config = CORRSELECT_MODE_REGISTRY[mode].copy()
        self.config["tickers"] = dict(self.config["tickers"])
        self.tickers = dict(self.config["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CorrSelect":
        key = mode.lower()
        if key not in CORRSELECT_MODE_REGISTRY:
            raise ValueError(f"Unknown CorrSelect mode: {mode}")
        cfg = CORRSELECT_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])
        kwargs.pop("mode", None)
        return CorrSelect(
            kind=cfg["kind"], lam=cfg.get("lam", 0.0), threshold=cfg.get("threshold", 0.50), mode=key, **kwargs
        )

    def run(self, price_df: pd.DataFrame = None) -> CorrSelectResults:
        px, mem = _load_pit_panel()
        cols = px.columns
        rets = px.pct_change(fill_method=None)
        sig_dates = _signal_dates(px)
        sig_dates = sig_dates[sig_dates >= px.index[HORIZONS["r1y"] + 5]]
        first_sig = sig_dates[0]
        daily_idx = px.index[px.index >= first_sig]
        sig_set = set(sig_dates)

        work_cols = list(cols) + ["CASH"]
        rets_full = rets.copy()
        rets_full["CASH"] = 0.0

        cur = pd.Series(0.0, index=work_cols)
        B_rows, picks, costs, hold_corrs = [], {}, {}, []
        for t in daily_idx:
            r_t = rets_full.loc[t].fillna(0.0)
            rp = float((cur * r_t).sum())
            denom = 1.0 + rp
            cur = cur * (1.0 + r_t) / denom if denom > 1e-12 else pd.Series(0.0, index=work_cols)
            if t in sig_set:
                cands = _candidates_at(px, mem, t)
                scores = _hqm_scores(px, t, cands)
                if self.kind == "corrpen" and self.lam == 0.0:
                    # Picks ignore correlation (baseline replication),
                    # but the matrix is still computed so the baseline
                    # holding-correlation diagnostic is comparable.
                    sel = scores.head(TOP_N).index.tolist()
                    corr = _trailing_corr(rets, px.index, t, scores.index.tolist())
                else:
                    corr = _trailing_corr(rets, px.index, t, scores.index.tolist())
                    if self.kind == "corrpen":
                        sel = _corrpen_picks(scores, corr, self.lam)
                    else:
                        sel = _corrclust_picks(scores, corr, self.threshold)
                picks[str(t.date())] = sel
                if corr is not None and len(sel) >= 2:
                    vals = [
                        corr.at[a, b]
                        for i, a in enumerate(sel)
                        for b in sel[i + 1 :]
                        if a in corr.index and b in corr.columns
                    ]
                    if vals:
                        hold_corrs.append(float(np.mean(vals)))
                # Slot sizing: each pick occupies one of 8 equal
                # slots at 1/8 weight. corrpen always fills all 8
                # (weight 1/8 each, cash 0); corrclust with <8 clusters
                # holds the unfilled slots in cash (weight 1/8 each,
                # cash 1 - n/8). Picks are NOT grossed up to 1/n when
                # n < 8 — grossing up would re-concentrate exactly the
                # risk the cluster rule is meant to spread.
                new_w = pd.Series(0.0, index=work_cols)
                n = len(sel)
                if n:
                    new_w[sel] = 1.0 / TOP_N
                new_w["CASH"] = 1.0 - (n / TOP_N if n else 0.0)
                turnover = float((new_w - cur).abs().sum()) / 2.0
                costs[str(t.date())] = turnover
                cur = new_w
            B_rows.append(cur.copy())

        B = pd.DataFrame(B_rows, index=daily_idx, columns=work_cols)
        port_ret = (B.shift(1) * rets_full.loc[daily_idx]).sum(axis=1).fillna(0.0)
        cost_s = pd.Series(costs).reindex(pd.Index([str(d.date()) for d in daily_idx]), fill_value=0.0)
        cost_s.index = daily_idx
        port_ret = port_ret - SLIPPAGE * cost_s
        equity = (1.0 + port_ret).cumprod()
        X = 1.0 + rets.fillna(0.0)
        diagnostics = {
            "mean_oneway_turnover": float(np.mean(list(costs.values()))) if costs else 0.0,
            "mean_holding_pairwise_corr": float(np.mean(hold_corrs)) if hold_corrs else float("nan"),
            "n_signals": len(picks),
            "mean_n_picks": float(np.mean([len(v) for v in picks.values()])) if picks else 0.0,
        }
        return CorrSelectResults(B=B, X=X, equity=equity, picks=picks, diagnostics=diagnostics)


__all__ = ["CorrSelect", "CORRSELECT_MODE_REGISTRY", "MODE_REGISTRY", "CorrSelectResults"]


def _stats(eq: pd.Series, freq: int = 252):
    eq = eq.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    vol = r.std()
    sharpe = float(r.mean() / vol * np.sqrt(freq)) if vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


if __name__ == "__main__":
    for _mode in CORRSELECT_MODE_REGISTRY:
        _res = CorrSelect.from_registry(_mode).run()
        _eq = _res.equity
        _c, _sh, _dd = _stats(_eq)
        _eq2000 = _eq[_eq.index >= "2000-01-01"]
        _eq2000 = _eq2000 / _eq2000.iloc[0]
        _c2, _sh2, _dd2 = _stats(_eq2000)
        _d = _res.diagnostics
        print(
            f"{_mode}: full {_eq.index[0].date()}->{_eq.index[-1].date()} "
            f"CAGR={_c:.2%} Sharpe={_sh:.2f} MaxDD={_dd:.2%} | "
            f"2000+ CAGR={_c2:.2%} Sharpe={_sh2:.2f} MaxDD={_dd2:.2%} | "
            f"turnover={_d['mean_oneway_turnover']:.3f} "
            f"holdcorr={_d['mean_holding_pairwise_corr']:.3f} "
            f"n={_d['n_signals']}"
        )
