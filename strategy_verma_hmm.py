#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HMM REGIME ROTATION (Verma, Putri & Lesupi 2026)
================================================

1. SOURCE
   Paper: Ajay Kumar Verma, Nunik Srikandi Putri & Neo Paul Lesupi,
   "Regime-Based Portfolio Allocation Using Hidden Markov Models and
   Reinforcement Learning", arXiv:2605.27848 [q-fin.PM] (May 2026).
   URL: https://arxiv.org/abs/2605.27848
   Replication status: faithful re-implementation of the RULE-BASED rotation
   strategies (Top-1 and 60/40). The hmm_rl mode uses the paper's published
   learned policy pi* verbatim from their Table 5 (labeled reconstruction:
   the policy was learned on the authors' 70% training sample by tabular
   policy iteration; we apply it to our own HMM state estimates).
   What was implemented: 3-state Gaussian HMM on daily log returns of
   SPY/TLT/GLD (BIC-selected: 3-state BIC 17385 < 2-state 18010, their
   Table 1), EM estimation, Hamilton (forward) filter for causal regime
   inference. Rotation rules (their Section 5, Table 4): Top-1 = 100% in the
   asset with the highest state-conditional mean; 60/40 = 60% top / 40%
   second-best. State economics (their Table 3): state 0 low-vol (SPY mean
   +0.0013/day, 50.8% of time) -> SPY; state 1 transitional (GLD best,
   43.0%) -> GLD; state 2 crisis (SPY -0.0047/day, TLT +0.0017 flight to
   safety, 6.2%) -> TLT. RL pi* (their Table 5): states 0,1 -> 100% SPY;
   state 2 -> 100% GLD. One-day execution lag (action at t earns t+1).
   Deviations (all labeled):
     [D1] Walk-forward: HMM refit annually on an expanding window (min 3y),
          warm-started from the previous fit (first fit: 5 cold restarts).
          The paper's Table 6 fits the HMM once on the FULL sample; the
          hmm_top1_insample mode replicates that (Viterbi path, non-causal —
          for source validation only).
     [D2] State labels are re-derived at each refit by sorting states on
          fitted SPY conditional mean (highest = bull/low-vol, lowest =
          crisis); the asset mapping is then derived from the fitted
          state-conditional means (reproduces their Table 4 when the fit
          matches). The paper labels states once.
     [D3] Forward filter resets to the stationary distribution on refit.
     [D4] Zero transaction costs (paper's baseline: costs set to zero).
   Validation: paper Table 6 full sample (2004-2025, daily, 1-day lag):
     Top-1: 8.1% ann / 15.4% vol / 0.52 Sharpe / -28.3% MDD
     60/40: 7.1% / 12.1% / 0.58 / -29.3%
     B&H SPY: 8.7% / 19.1% / 0.46 / -59.6%; EW monthly: 7.7%/9.7%/0.80/-24.0%
   Paper Table 7 test window (30% OOS, ~2018-2025):
     RL pi*: 14.3% / 17.3% / 0.83 / -23.5%; Top-1: 12.6%/16.0%/0.79/-21.8%;
     60/40: 10.5%/12.8%/0.82/-29.3%; EW: 9.1%/11.0%/0.83/-24.0%;
     B&H SPY: 13.2%/20.5%/0.65/-35.7%.
   Measured (2026-10-11, from data/verma_val_*.parquet):
     hmm_top1 WALKFORWARD (causal, annual expanding refits, 2007-10-19->
       2026-10-09): 6.79% / 13.70% / 0.50 / -41.86% (25 refits). Well below
       paper Table 7 Top-1 (12.6%/0.79/-21.8%): our EM finds a different
       state decomposition (two weak states + bull vs paper's
       51/43/6 calm/transitional/crisis), and the walkforward window
       includes the GFC training period where regime labels are unstable.
     hmm_top1_insample (full-sample Viterbi, non-causal, 2004-11-18->
       2026-10-09): 13.13% / 13.96% / 0.94 / -35.59%. ABOVE paper Table 6
       (8.1%/0.52/-28.3%) — but our fit puts 91.4% of days in SPY vs the
       paper's regime mix, so this is a different (luckier) local optimum,
       not a replication of Table 6. Honest verdict: EM local-optimum
       sensitivity dominates; the paper's exact states were not recovered.
   See WHERE TO FIND RESULTS for data files.

   _ext_gcf MODES (Nov 25, 2026, low-drawdown extension program):
   hmm_rl_ext_gcf / hmm_6040_ext_gcf. Same rules and the same causal
   walk-forward refits; the gold leg is a CHAIN-LINKED series — GC=F
   (COMEX gold futures) returns before GLD's first valid date (seam
   2004-11-18), GLD returns after it; post-seam levels equal GLD
   exactly. The mode holds a futures contract, not bullion, before
   the seam — roll/contract difference disclosed; the _gcf tier label
   marks it. GC=F first valid 2000-08-30 (verified in-panel). CAUTION
   (measured, see WHERE TO FIND RESULTS): the walk-forward refits are
   expanding-window with positional EM seeds, so the longer history
   changes the fitted states — the overlap window does NOT reproduce
   the original to the digit the way a fixed-rule mode does; the
   overlap gap is a property of the refit design, not of the splice.

2. ALGORITHM INTUITION
   Markets don't have one return distribution; they switch between a calm
   compounding regime (SPY drifts up quietly ~51% of days), a choppy
   transitional regime (~43%), and a crisis regime (~6%) where equities fall
   ~0.5%/day and long bonds rally (flight to safety). A 3-state Gaussian HMM
   on the joint daily returns of stocks/bonds/gold learns these regimes from
   the data (means, volatilities AND the transition matrix — crises are
   sticky). The rotation then holds whatever asset the current regime pays
   best: SPY in calm, GLD in transition, TLT in crisis. The RL policy the
   authors learned says almost the same thing but cruder: SPY unless crisis,
   then GLD. The edge is entirely defensive — sidestepping the 6% of days
   when equities bleed.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works when stress arrives as a persistent volatility regime (GFC, COVID,
   2022): the filter detects the shift within days and the portfolio is in
   TLT/GLD while SPY falls. Doesn't work when (a) the HMM mislabels a regime
   (state estimates are noisy at boundaries — the paper notes Top-1 is
   "unstable" around rapid volatility changes); (b) bonds and stocks fall
   together (2022-style: TLT was NOT a haven — the paper's crisis state
   assumes flight-to-safety); (c) the crisis state is brief — the 1-day lag
   plus detection delay eats the benefit. The 60/40 variant exists precisely
   because Top-1 whipsaws at regime boundaries.

4. PAPER-UNIQUE ITEMS
   3-state Gaussian HMM (BIC 17385 vs 18010 for 2-state); daily LOG returns
   of SPY/TLT/GLD from Yahoo 2004-2025; EM estimation; Hamilton forward
   filter for inference, RTS smoother for analysis; Viterbi path for the
   regime chart. State-conditional daily means (Table 3): S0 SPY +0.001295
   (TLT -0.000119, GLD +0.000458); S1 GLD +0.000335 (TLT +0.000228, SPY
   +0.000014); S2 TLT +0.001673 (GLD +0.000476, SPY -0.004749). Allocation
   map (Table 4): S0: 100% SPY / 60% SPY+40% GLD; S1: 100% GLD / 60% GLD+40%
   TLT; S2: 100% TLT / 60% TLT+40% GLD. RL pi* (Table 5): S0->(0,0,1),
   S1->(0,0,1), S2->(0,1,0) in (TLT,GLD,SPY). 70/30 chronological train/test
   split; 1-day execution lag; zero costs.

5. DRAWDOWN ANATOMY
   Paper (full sample): Top-1 MaxDD -28.3%, 60/40 -29.3% vs SPY -59.6% —
   the crisis-state rotation roughly halves the equity drawdown. The paper
   notes Top-1's concentrated exposure "reacts poorly to rapid changes in
   volatility regimes" (their limitation 1: Gaussian emissions miss fat
   tails, so extreme shocks are underrepresented). 2022 is the known
   hostile episode for the assumed mapping: stock-bond correlation went
   positive and TLT fell with SPY, breaking the flight-to-safety leg the
   crisis allocation relies on. Observed on our walk-forward window: see
   WHERE TO FIND RESULTS.

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv (search strategy_verma_hmm)
   - Validation: data/verma_hmm_validation_20261011.csv
   - This file's main(): python3 strategy_verma_hmm.py [--years N]
     (default full history; --years 5 for a fast smoke backtest)
   - _ext_gcf (Nov 25, 2026, low-drawdown extension; standalone,
     runner-equivalent panel, canonical compute_stats — runner-trial
     verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran,
     0 omitted): hmm_rl_ext_gcf 2005-06-15 -> 2026-11-23, 14.40% CAGR /
     0.835 Sharpe / -25.08% MaxDD (daily) / -22.61% (monthly);
     hmm_6040_ext_gcf 2005-06-15 -> 2026-11-23, 9.22% / 0.742 /
     -23.22% / -20.83%. Overlap vs originals (2007-10-05 ->
     2026-11-23): hmm_rl dCAGR +1.41pp, dMaxDD 0.00pp, max|dret|
     1.6e-01, 289 diff days; hmm_6040 dCAGR +1.20pp, dMaxDD -4.05pp,
     max|dret| 9.6e-02, 1314 diff days — FAIL vs the 0.3pp tier bar,
     with verified cause: the walk-forward refits are expanding-window
     with positional EM seeds, so the longer history changes the fitted
     states — the first differing day is at the overlap start
     (2007-10-08 / 2007-10-22) and the rl diffs concentrate in
     2007-2009 (253 of 289), the GFC training period where regime
     labels are unstable. The splice itself is exact (post-seam GOLD
     == GLD); the gap is a property of the refit design, not of the
     splice. CORRECTION to the audit's predicted starts 2003-08-27
     (both modes): measured 2005-06-15 — TLT (first valid 2002-07-30)
     + the 750-day minimum training window binds, not gold.

7. MAINTENANCE NOTE FOR AI AGENTS
   If you modify this strategy's logic, thresholds, universe, rebalance
   rules, or data sources, you MUST update the documentation sections
   above to match. Specifically:
   - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
   - New validation run -> update WHERE TO FIND RESULTS with new file paths
   - New drawdown episode observed -> append to DRAWDOWN ANATOMY
   - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
   Do NOT modify regime_models.py's HMM objective; it is shared with
   strategy_shu_jump.py.
"""

import numpy as np
import pandas as pd

from algo import Algo
from regime_models import (
    _log_gaussian,
    _stationary,
    fit_gaussian_hmm,
    viterbi,
)
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["GC=F", "GLD", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    # #41/#43 (Nov 2026): removed bogus gen-script placeholders (".parquet",
    # "./data/taa_prices.csv"). This module reads no parquet; it uses the
    # runner panel S (built from taa_prices.csv) for GLD/SPY/TLT.
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Gold seam: GLD's first valid date (verified in-panel 2004-11-18).
# GC=F first valid 2000-08-30 (verified in-panel).


def _splice_gold_prices(prices: pd.DataFrame) -> pd.Series:
    """Chain-linked gold price series (lowdd-_ext_gcf, Nov 25 2026).

    GC=F (COMEX gold futures) returns before GLD's first valid date,
    GLD returns after — the returns-space chain-link of the smartstack
    _splice_returns precedent, expressed in levels: pre-seam levels are
    GC=F closes scaled so GC=F at the seam equals GLD's seam close;
    post-seam levels ARE GLD closes exactly. Daily returns of the
    spliced series are therefore GC=F returns before the seam and GLD
    returns after it, with no jump at the seam. NaN wherever neither
    leg has a price (never silently filled).
    """
    gld = prices["GLD"].astype(float)
    gcf = prices["GC=F"].astype(float)
    seam = gld.dropna().index[0]
    # Panel convention: forward-fill a leg across its own non-trading
    # days (GC=F has no quote on 8 equity trading days pre-seam, e.g.
    # the day after Thanksgiving; the runner's panel is ffill'd the
    # same way). Never backfills before inception.
    gcf = gcf.ffill()
    gcf_at_seam = gcf.loc[:seam].dropna()
    if len(gcf_at_seam) == 0:
        raise ValueError("[verma_hmm] GC=F has no valid price at/before the GLD seam")
    scale = float(gld.loc[seam] / gcf_at_seam.iloc[-1])
    gold = gcf * scale
    gold.loc[seam:] = gld.loc[seam:]
    return gold


# ============================================================
# MODE REGISTRY — per-algorithm ticker roles
# ============================================================
# Roles map to the paper's three ETFs. Algo logic reads tickers from
# self.config["tickers"], never literals.
MODE_REGISTRY = {
    "hmm_top1": {
        "tickers": {"equity": "SPY", "bond": "TLT", "gold": "GLD"},
        "rule": "top1",
        "fit": "walkforward",
    },
    "hmm_6040": {
        "tickers": {"equity": "SPY", "bond": "TLT", "gold": "GLD"},
        "rule": "6040",
        "fit": "walkforward",
    },
    "hmm_rl": {
        "tickers": {"equity": "SPY", "bond": "TLT", "gold": "GLD"},
        "rule": "rl",
        "fit": "walkforward",
    },
    "hmm_top1_insample": {
        "tickers": {"equity": "SPY", "bond": "TLT", "gold": "GLD"},
        "rule": "top1",
        "fit": "insample",
    },
    # _ext_gcf (lowdd extension, Nov 25 2026): same rules and causal
    # walk-forward refits; the gold leg is the chain-linked GC=F -> GLD
    # series (seam 2004-11-18) built by _splice_gold_prices() in run().
    # The mode holds a futures contract, not bullion, before the seam.
    # hmm_top1_insample is NOT extended: its full-sample fit is the
    # design (audit: needs-his-call), so no _ext_gcf twin exists.
    "hmm_rl_ext_gcf": {
        "tickers": {"equity": "SPY", "bond": "TLT", "gold": "GOLD"},
        "rule": "rl",
        "fit": "walkforward",
    },
    "hmm_6040_ext_gcf": {
        "tickers": {"equity": "SPY", "bond": "TLT", "gold": "GOLD"},
        "rule": "6040",
        "fit": "walkforward",
    },
}

N_STATES = 3
REFIT_EVERY = 252  # trading days (~annual; warm-started, so cheap)
MIN_TRAIN_DAYS = 750  # 3 years minimum for the expanding window


def _label_states(means, spy_idx=0):
    """Order states bull -> transitional -> crisis by SPY conditional mean.

    Returns rank array: rank[k] = 0 (bull), 1, 2 (crisis) for raw state k.
    [D2]
    """
    order = np.argsort(-means[:, spy_idx])  # descending SPY mean
    rank = np.empty(len(order), dtype=int)
    rank[order] = np.arange(len(order))
    return rank


def _allocations_from_means(means, tickers, rule):
    """Per-state allocations derived from fitted state-conditional means.

    Returns dict raw_state -> {ticker: weight}. Reproduces the paper's
    Table 4 when the fit matches (top asset by conditional mean, etc.).
    [D2]
    """
    names = ["equity", "bond", "gold"]
    tk = [tickers[n] for n in names]
    alloc = {}
    for k in range(means.shape[0]):
        order = np.argsort(-means[k])  # best -> worst
        if rule == "top1":
            w = {t: 0.0 for t in tk}
            w[tk[order[0]]] = 1.0
        elif rule == "6040":
            w = {t: 0.0 for t in tk}
            w[tk[order[0]]] = 0.6
            w[tk[order[1]]] = 0.4
        elif rule == "rl":
            # Paper Table 5 pi*: (TLT, GLD, SPY) -> S0:(0,0,1), S1:(0,0,1),
            # S2:(0,1,0). Here rank 0=bull,1=transitional,2=crisis.
            raise AssertionError("rl handled separately")
        else:
            raise ValueError(f"Unknown rule: {rule}")
        alloc[k] = w
    return alloc


# Paper Table 5 pi* by regime RANK (0=bull, 1=transitional, 2=crisis):
# bull/transitional -> 100% equity; crisis -> 100% gold.
RL_POLICY_RANK = {
    0: {"equity": 1.0, "bond": 0.0, "gold": 0.0},
    1: {"equity": 1.0, "bond": 0.0, "gold": 0.0},
    2: {"equity": 0.0, "bond": 0.0, "gold": 1.0},
}


class VermaHMMRotation(Algo):
    """3-state HMM regime rotation across SPY/TLT/GLD (Verma et al. 2026)."""

    PRICE_TYPE = "absolute"

    # --------------------------------------------------------
    @classmethod
    def from_registry(cls, mode="hmm_top1", **kwargs):
        """Instantiate from MODE_REGISTRY (used by run_all_strategies.py)."""
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown VermaHMMRotation mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(mode=mode, config=cfg, **cfg)

    # --------------------------------------------------------
    def __init__(self, mode="hmm_top1", tickers=None, config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = dict(config) if config else {}
        self.tickers = dict(tickers) if tickers else dict(self.config.get("tickers", {}))
        if not self.tickers:
            raise ValueError("tickers dict (role -> ticker) is required.")
        self.mode = mode
        self.rule = self.config.get("rule", "top1")
        self.fit_mode = self.config.get("fit", "walkforward")
        self.investable = [self.tickers["equity"], self.tickers["bond"], self.tickers["gold"]]
        self.n_refits_ = 0

    # --------------------------------------------------------
    def _weights_insample(self, lr):
        """Paper Table 6 replication: single full-sample fit, Viterbi path."""
        X = lr.values
        fit = fit_gaussian_hmm(X, N_STATES, n_restarts=3, max_iter=120, seed=7)
        path = viterbi(X, fit["pi"], fit["A"], fit["means"], fit["covs"])
        _label_states(fit["means"], spy_idx=0)
        alloc = _allocations_from_means(fit["means"], self.tickers, self.rule)
        B = pd.DataFrame(0.0, index=lr.index, columns=self.investable)
        col = {t: B.columns.get_loc(t) for t in self.investable}
        for t, _date in enumerate(lr.index):
            k = path[t]
            w = alloc[k]
            for ticker in self.investable:
                B.iloc[t, col[ticker]] = w[ticker]
        return B

    def _weights_walkforward(self, lr, log_progress=True):
        """Causal walk-forward: quarterly expanding-window refits, Hamilton
        filter for daily regime inference. [D1][D3]"""
        X = lr.values
        dates = lr.index
        T = len(dates)
        B = pd.DataFrame(0.0, index=dates, columns=self.investable)

        params = None  # dict(pi, A, means, covs)
        alloc = None  # raw_state -> {ticker: w}
        rank = None
        alpha = None  # filtered probs
        n_refits = 0
        for i in range(T):
            if i >= MIN_TRAIN_DAYS and (i - MIN_TRAIN_DAYS) % REFIT_EVERY == 0:
                init = (
                    {"pi": params["pi"], "A": params["A"], "means": params["means"], "covs": params["covs"]}
                    if params is not None
                    else None
                )
                # Cold first fit: 3 restarts x 100 iters (EM is slow to
                # converge from scratch); warm refits converge in ~10 iters.
                fit = fit_gaussian_hmm(
                    X[:i],
                    N_STATES,
                    n_restarts=(3 if init is None else 1),
                    max_iter=(100 if init is None else 60),
                    seed=i,
                    init=init,
                )
                params = {k: fit[k] for k in ("pi", "A", "means", "covs")}
                rank = _label_states(fit["means"], spy_idx=0)
                if self.rule == "rl":
                    alloc = None  # use RL_POLICY_RANK below
                else:
                    alloc = _allocations_from_means(fit["means"], self.tickers, self.rule)
                alpha = _stationary(params["A"])  # reset filter [D3]
                n_refits += 1
                if log_progress:
                    print(
                        f"  [HMM] refit {n_refits} at {dates[i].date()}: "
                        f"SPY means by state="
                        f"{np.round(fit['means'][:, 0], 5).tolist()}"
                    )
            if params is None:
                continue  # still in minimum-history warmup
            # one causal filter step with today's log returns
            logE = _log_gaussian(X[i : i + 1], params["means"], params["covs"])[0]
            logA = np.log(np.maximum(params["A"], 1e-300))
            la = np.log(np.maximum(alpha, 1e-300))
            new = np.empty(N_STATES)
            for k in range(N_STATES):
                m = -np.inf
                for j in range(N_STATES):
                    v = la[j] + logA[j, k]
                    m = v if v > m else m
                s = 0.0
                for j in range(N_STATES):
                    s += np.exp(la[j] + logA[j, k] - m)
                new[k] = logE[k] + m + np.log(s)
            new -= new.max()
            alpha = np.exp(new)
            alpha /= alpha.sum()
            k = int(np.argmax(alpha))
            r = rank[k]
            if self.rule == "rl":
                w = {self.tickers[role]: wt for role, wt in RL_POLICY_RANK[r].items()}
            else:
                w = alloc[k]
            for ticker in self.investable:
                B.iloc[i, B.columns.get_loc(ticker)] = w[ticker]
        self.n_refits_ = n_refits
        return B

    # --------------------------------------------------------
    # Unified run()
    # --------------------------------------------------------
    def run(self, S, n_jobs=1, log_progress=True):
        if self.tickers.get("gold") == "GOLD" and "GOLD" not in S.columns:
            # _ext_gcf: build the chain-linked gold leg from the panel's
            # GLD + GC=F columns (the runner hands the full module panel
            # here — the tickers-dict row scoping keeps every column).
            S = S.copy()
            S["GOLD"] = _splice_gold_prices(S)
        px = S[self.investable].dropna()
        # paper uses daily LOG returns for the HMM inputs
        lr = np.log(px / px.shift(1)).dropna()
        if self.fit_mode == "insample":
            B = self._weights_insample(lr)
        else:
            B = self._weights_walkforward(lr, log_progress=log_progress)
        # 1-day execution lag is inherent: B[t] (from data <= t) earns r[t+1]
        # via the framework's B.shift(1) in compute_daily_returns.
        X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        X = X.reindex(B.index)
        res = AlgoResult(X[self.investable], B[self.investable])
        self._last_result = res
        return res


# ============================================================
# Standalone smoke test / validation
# ============================================================
def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, default=0, help="limit to last N years (0 = full history)")
    ap.add_argument("--modes", type=str, default="hmm_top1", help="comma-separated modes")
    ap.add_argument("--save", type=str, default="", help="save B/X to data/<name>.parquet for validation")
    args = ap.parse_args()

    from data_loader import load_prices_with_fallback

    modes = [m.strip() for m in args.modes.split(",")]
    tickers = sorted({t for m in modes for t in MODE_REGISTRY[m]["tickers"].values()})
    prices = load_prices_with_fallback(tickers, csv_path="./data/taa_prices.csv", force_local=True)
    if args.years:
        prices = prices.last(f"{args.years}YE")

    for mode in modes:
        print(f"\n===== mode: {mode} =====")
        algo = VermaHMMRotation.from_registry(mode)
        res = algo.run(prices, log_progress=True)
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()).cumprod()
        rets = eq.pct_change().dropna()
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = eq.iloc[-1] ** (1 / yrs) - 1
        vol = rets.std() * np.sqrt(252)
        mdd = (eq / eq.cummax() - 1).min()
        print(
            f"{mode}: CAGR {cagr:6.2%}  Vol {vol:6.2%}  "
            f"Sharpe {cagr / vol:5.2f}  MaxDD {mdd:6.2%}  "
            f"(refits: {algo.n_refits_})"
        )
        if args.save:
            out = f"./data/{args.save}_{mode}.parquet"
            pd.concat({"B": res.B, "X": res.X}, axis=1).to_parquet(out)
            print(f"saved {out}")


if __name__ == "__main__":
    main()
