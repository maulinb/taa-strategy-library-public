#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Choi & Kim (2024), tutor-student reinforcement learning for portfolio selection (KBS 294)
  - URL: https://doi.org/10.1016/j.knosys.2024.111739
  - Local PDF: docs/literature/choi-kim-2024-tutor-student.pdf (manually downloaded by Maulin 2026-10-11)
  - Status: labeled reconstruction
  - What we implemented: Walk-forward annual refits: tutor (BAA/DAA) → behavior-cloned student / RL student.
  - Our deviations: Paper uses 40y index data; ours starts 2005/2002 (VGK/PCRIX inception).
  - Validation (standalone, Oct 15 2026, re-measured after #98 fix;
    data/tutor_student_prices.parquet 1990->2026-10-09):
    FAIR OOS comparison (tutor and student on SAME window):
    - BAA tutor: 9.42% / 0.813 Sharpe (2006+; differs from Oct-10 docstring
      due to intervening strategy_baa4 updates, NOT the #98 fix)
    - BAA BC student OOS 2011+: 8.44% / 0.787 Sharpe (UNCHANGED by #98 fix;
      confirms the fix is a no-op for BAA modes)
    - BAA RL student OOS 2011+: 6.88% / 0.730 Sharpe (UNCHANGED by #98 fix)
    - DAA tutor: 7.90% / 0.988 Sharpe (2003+; was 8.88% / 1.050 pre-fix)
    - DAA BC student OOS 2008+: 5.35% / 0.666 Sharpe (was 6.47% / 0.789;
      -33% vs tutor)
    - DAA RL student OOS 2008+: 5.25% / 0.712 Sharpe (was 6.11% / 0.801;
      -28% vs tutor)
    CONCLUSION: Students do NOT outperform tutors. The paper's "outperforming
    the tutor" direction does NOT replicate. The earlier "+29% Sharpe" claim
    was an apples-to-oranges error (student OOS 2011+ vs tutor full 2006+).
    RL polish hurts (BC > RL on both tutors). DAA students fail decisively.
    FIXED 2026-10-15 (#98): DAA modes now rebalance on the last trading day
    of each calendar month (was: calendar month-ends, silently skipping ~30%
    of rebalances on weekends/holidays). All DAA numbers above reflect the
    fix; the negative result is unchanged.

Expert-infused deep reinforcement learning for dynamic portfolio selection.

Implements Choi & Kim (2024), "Outperforming the tutor: Expert-infused deep
reinforcement learning for dynamic portfolio selection", Knowledge-Based
Systems 294, 111739 (CC BY-NC).

Pipeline (paper Sec. 3):
  1. TUTORS: rule-based BAA. We reuse strategy_baa4.BoldAssetAllocation
     (mode baa_g12) -- NOT rewritten. The paper's tutors are all BAA
     extensions (Ext 1 / Ext 2); DAA is cited in the paper's intro as
     background but never implemented as a tutor. The daa_* modes below
     are OUR extension (same pipeline, DAA tutor) -- not the paper's.

CITATIONS
     to mimic the tutor's monthly portfolio weights (MSE loss on the weight
     vector, ||a - a_hat||^2).
  3. RL FINE-TUNING (Sec. 3.3.3/3.3.4): the student is refined to maximize
     R = 0.5 * Sharpe(ALL) + 0.5 * Sharpe(RECENT-THIRD)  (w3 = w4 = 0, Sharpe
     only), with early layers frozen and a low learning rate.

CITATIONS
- Choi & Kim (2024), Knowl.-Based Syst. 294, 111739.
  https://doi.org/10.1016/j.knosys.2024.111739
- Keller, "Bold Asset Allocation" / "Defensive Asset Allocation"
  (tutor rule bases; see strategy_baa4.py / strategy_daa3.py).
- Hull, A. "Hull Moving Average" (features).

ASSUMPTIONS / DEVIATIONS (flagged):
- A1: Walk-forward instead of the paper's single 70/15/15 split. The paper
  trains once on 1984-2011 and tests 2017-2023. House rules forbid fit-then-
  replay, so we retrain the student every 12 months on an expanding window
  (train on months < T, predict T..T+11). Strictly no lookahead, but a
  stronger discipline than the paper.
- A2: Window gap. The paper uses ~40y of index data back to 1984. Our ETF/
  mutual-fund data starts 2005-03 (BAA, VGK inception) / 2002-07 (DAA, PCRIX
  inception). Documented in results; the "40-year crisis coverage" claim
  cannot be replicated on this window.
- A3: RL simplification. The paper's DDPG-SAC hybrid (twin critics, target
  nets, guided noise injection) is unstable/meaningless on ~200 monthly
  samples. We use direct policy-gradient on the Sharpe objective (the paper's
  own reward, Eq. 12) with the BC net as initialization, first layer frozen,
  low LR -- the same freezing/LR discipline, and mathematically the limit of
  their "action adjustment module" (Sec. 3.3.5: linear layers, no activations,
  optimized by gradient descent on the Sharpe-based reward).
- A4: Data augmentation x4 (Gaussian noise sigma=0.02) instead of the
  paper's x30 (compute budget).
- A5: Single random seed (torch.manual_seed(0)); the paper averages top-3 of
  4 seeded runs.
- A6: No transaction costs (same as the paper's reported metrics).
- A7: Feature set follows paper Sec. 3.2 exactly (17 per asset): 1/3/6/12m
  relative returns, 13612W weighted sum, relative-to-SMA/EMA/HullMA for
  1/3/6/12m. No volume features (paper excludes them too).
- A8: Tutors are the local BAA-G12 / DAA implementations, not the paper's
  "Extended BAA" variants (canary extensions + Halloween strategy), which are
  not in this codebase. The tutor->student transfer idea is unchanged.
- A9: DAA modes are OUR extension, not the paper's. The paper cites DAA in
  its intro but implements tutors only as BAA extensions (Ext 1/Ext 2).

ALGORITHM INTUITION:
  Choi & Kim's tutor-student pipeline for portfolio selection: rule-based tutors (BAA, plus our DAA extension) generate target weights; a student network behavior-clones the tutor, then gets RL-polished on a Sharpe objective; walk-forward annual refits. The paper claims students outperform tutors — on fair same-window tests, ours do NOT (27-41% lower Sharpe), a documented negative result.

WHEN IT WORKS:
  When the training regime resembles the test regime and the tutor's edge is stable — rarely observed in our tests; students track tutors in calm markets but add nothing.

WHEN IT DOESN'T:
  Regime shifts (the policy is a smoothed function of its training data); the RL polish hurts vs plain behavior cloning on both tutors.

PAPER-UNIQUE ITEMS:
  - A10 (FIXED 2026-10-15, #98): DAA modes previously used calendar
    month-ends (resample "ME") for the rebalance index, but the daily engine
    only rebalanced on trading days (`if date in B_m.index`). 29.9% of
    calendar month-ends were non-trading days, so ~30% of DAA rebalances were
    silently skipped. The daily engine now maps each calendar month-end to
    the last trading day of that month (same pattern as strategy_daa3's
    2026-10-12 fix). Affected daa_tutor (via strategy_daa3's own engine,
    already fixed 2026-10-12) and daa_student_* (via _daily_engine) equally,
    so tutor-vs-student comparisons remained fair throughout. BAA modes use
    trading-day month-ends and were never affected.
  - Replication status: does NOT replicate. On a fair OOS window, all four
    students underperform their tutors (BAA BC -27%, BAA RL -32%, DAA BC -41%,
    DAA RL -40% Sharpe). The paper's "outperforming the tutor" claim is not
    supported by this implementation.

DRAWDOWN ANATOMY:
  N/A — infrastructure/analysis tooling, not an investable strategy.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/tutor_student_validation.csv (standalone 6-mode validation, Oct 10 2026)
      data/tutor_student_prices.parquet (price panel used)
      data/faa2_paper_replication.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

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

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import yfinance as yf

from algo import Algo, relabel_to_trading_days
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "EWJ",
        "FDIVX",
        "GLD",
        "NAESX",
        "PCRIX",
        "QQQ",
        "VBMFX",
        "VEIEX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGK",
        "VGSIX",
        "VGTSX",
        "VIPSX",
        "VUSTX",
        "VWEHX",
        "VWESX",
        "^GSPC",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# Tutor universes (kept identical to the tutor implementations)
# ============================================================
# BAA baa_g12: 12 offensive + 7 defensive + 4 canary -> 17 unique
BAA_UNIVERSE = [
    "VFINX",
    "QQQ",
    "NAESX",
    "VGK",
    "EWJ",
    "VEIEX",
    "VGSIX",
    "PCRIX",
    "GLD",
    "VUSTX",
    "VWEHX",
    "VWESX",  # offensive (12)
    "VIPSX",
    "VFISX",
    "VFITX",
    "VBMFX",  # defensive-only adds
    "VGTSX",  # canary-only add
]
# DAA: 10 risky + 2 canary + cash (defensive falls back to cash) -> 11 unique
DAA_UNIVERSE = [
    "VFINX",
    "NAESX",
    "FDIVX",
    "VEIEX",
    "VGSIX",
    "VUSTX",
    "VWEHX",
    "VBMFX",
    "PCRIX",
    "VFITX",
    "VFISX",
]

TUTOR_CFG = {
    # "universe": student feature/weight space; "tutor_extra": extra columns
    # the tutor's _compute_monthly_weights requires (^GSPC for BAA's
    # internal availability check; never held, never a student feature).
    # "me": month-end convention -- MUST match the tutor's, else the
    # feature/target month intersection silently drops ~30% of months
    # (BAA: trading-day via groupby(Period).tail(1); DAA: calendar "ME").
    "baa": {"universe": BAA_UNIVERSE, "tutor_extra": ["^GSPC"], "me": "trading"},
    "daa": {"universe": DAA_UNIVERSE, "tutor_extra": [], "me": "calendar"},
}

MODE_REGISTRY = {
    "baa_tutor": {"tutor": "baa", "student": None},
    "daa_tutor": {"tutor": "daa", "student": None},
    "baa_student_bc": {"tutor": "baa", "student": "bc"},
    "daa_student_bc": {"tutor": "daa", "student": "bc"},
    "baa_student_rl": {"tutor": "baa", "student": "rl"},
    "daa_student_rl": {"tutor": "daa", "student": "rl"},
}

# Walk-forward / training hyperparams
MIN_TRAIN_MONTHS = 60  # min (X, y) pairs before first prediction
REFIT_MONTHS = 12  # retrain every 12m on expanding window
BC_EPOCHS = 300
BC_LR = 1e-3
RL_STEPS = 150
RL_LR = 1e-4
AUGMENT_X = 4  # Gaussian-noise augmentation factor (paper: 30)
AUGMENT_SIGMA = 0.02
SEED = 0


# ============================================================
# Feature engineering (paper Sec. 3.2) -- all causal
# ============================================================
def _wma(s: pd.Series, n: int) -> pd.Series:
    n = max(1, int(n))
    w = np.arange(1, n + 1, dtype=float)
    return s.rolling(n).apply(lambda v: float((v * w[-len(v) :]).sum() / w[-len(v) :].sum()), raw=True)


def hull_ma(s: pd.Series, n: int) -> pd.Series:
    """Hull Moving Average, causal (uses only data <= t)."""
    n = max(1, int(n))
    inner = 2.0 * _wma(s, max(1, n // 2)) - _wma(s, n)
    return _wma(inner, max(1, int(round(n**0.5))))


def compute_features(prices_m: pd.DataFrame) -> pd.DataFrame:
    """
    Per-asset momentum features (17 each), causal at each month-end.
    Columns: MultiIndex (ticker, feature).
    """
    feats = {}
    for t in prices_m.columns:
        p = prices_m[t]
        f = {}
        rets = {}
        for n in (1, 3, 6, 12):
            rets[n] = p.pct_change(n)
            f[f"r{n}"] = rets[n]
        f["w13612"] = 12.0 * rets[1] + 4.0 * rets[3] + 2.0 * rets[6] + 1.0 * rets[12]
        for n in (1, 3, 6, 12):
            sma = p.rolling(n).mean()
            ema = p.ewm(span=n, adjust=False).mean()
            hma = hull_ma(p, n)
            f[f"sma{n}"] = p / sma - 1.0
            f[f"ema{n}"] = p / ema - 1.0
            f[f"hma{n}"] = p / hma - 1.0
        feats[t] = pd.DataFrame(f)
    out = pd.concat(feats, axis=1)
    out.columns.names = ["ticker", "feature"]
    return out


def flatten_features(feats: pd.DataFrame, universe) -> pd.DataFrame:
    """Flatten (ticker x feature) -> 2D frame aligned to universe order."""
    cols = []
    for t in universe:
        sub = feats[t]
        sub.columns = [f"{t}__{c}" for c in sub.columns]
        cols.append(sub)
    return pd.concat(cols, axis=1)


# ============================================================
# Student network (torch MLP)
# ============================================================
class StudentNet(nn.Module):
    def __init__(self, n_in: int, n_assets: int, h1: int = 64, h2: int = 32, dropout: float = 0.2):
        super().__init__()
        self.fc1 = nn.Linear(n_in, h1)
        self.fc2 = nn.Linear(h1, h2)
        self.fc3 = nn.Linear(h2, n_assets)
        self.drop = nn.Dropout(dropout)

    def forward(self, x):
        x = self.drop(torch.relu(self.fc1(x)))
        x = self.drop(torch.relu(self.fc2(x)))
        return torch.softmax(self.fc3(x), dim=-1)

    def predict_proba(self, x):
        self.eval()
        with torch.no_grad():
            return self.forward(x)


def _set_seed(seed=SEED):
    # Determinism (#35): seed both RNGs AND pin torch to a single thread.
    # Torch CPU training is bit-identical at a fixed thread count, but the
    # trained weights differ between thread counts (verified on fixed
    # arrays: train_bc digest 1e4eaf87 @1 thread vs b9cf0bcd @4 threads;
    # rl_finetune shares this seed path). The runner already runs at
    # OMP_NUM_THREADS=1, so this is a no-op for runner numbers; it makes
    # standalone runs match the runner instead of depending on the
    # machine's core count / launch env. No restore: the prediction
    # forward pass must run at the same thread count as training.
    torch.manual_seed(seed)
    np.random.seed(seed)
    torch.set_num_threads(1)


def train_bc(
    X_tr: np.ndarray, Y_tr: np.ndarray, n_assets: int, epochs: int = BC_EPOCHS, lr: float = BC_LR
) -> StudentNet:
    """Behavioral cloning: MSE between student weights and tutor weights."""
    _set_seed()
    mu, sd = X_tr.mean(0), X_tr.std(0) + 1e-8
    Xs = (X_tr - mu) / sd
    # Gaussian-noise augmentation (paper Sec. 3.2; we use x4 not x30, A4)
    Xa = [Xs]
    for _ in range(AUGMENT_X - 1):
        Xa.append(Xs + np.random.normal(0, AUGMENT_SIGMA, Xs.shape))
    Xa = np.vstack(Xa)
    Ya = np.tile(Y_tr, (AUGMENT_X, 1))

    net = StudentNet(X_tr.shape[1], n_assets)
    opt = torch.optim.Adam(net.parameters(), lr=lr, weight_decay=1e-4)
    Xt = torch.tensor(Xa, dtype=torch.float32)
    Yt = torch.tensor(Ya, dtype=torch.float32)
    net.train()
    for _ in range(epochs):
        opt.zero_grad()
        loss = nn.functional.mse_loss(net(Xt), Yt)
        loss.backward()
        opt.step()
    net._feat_mu = mu
    net._feat_sd = sd
    return net


def rl_finetune(
    net: StudentNet, X_tr: np.ndarray, Rnext_tr: np.ndarray, steps: int = RL_STEPS, lr: float = RL_LR
) -> StudentNet:
    """
    Sharpe-objective policy polish (paper Eq. 12, w1=w2=0.5, Sharpe only).
    Freezes the first layer (paper: 30-50% early layers frozen; ours freezes
    fc1 -- the actual fraction is reported by the caller), low LR.
    R = 0.5 * Sharpe(all train months) + 0.5 * Sharpe(recent third).
    """
    _set_seed()
    mu, sd = net._feat_mu, net._feat_sd
    Xs = torch.tensor((X_tr - mu) / sd, dtype=torch.float32)
    Rn = torch.tensor(Rnext_tr, dtype=torch.float32)  # (T, n_assets) next-mo returns

    # Freeze early layer(s) -- paper Sec. 4 / Fig. 7 discussion
    for p in net.fc1.parameters():
        p.requires_grad = False
    n_frozen = sum(p.numel() for p in net.fc1.parameters())
    n_total = sum(p.numel() for p in net.parameters())
    net._frozen_frac = n_frozen / n_total

    opt = torch.optim.Adam([p for p in net.parameters() if p.requires_grad], lr=lr)
    net.train()  # dropout active would add noise; disable for stable Sharpe
    net.drop.p = 0.0
    T = Xs.shape[0]
    cut = max(3, T - T // 3)

    for _ in range(steps):
        opt.zero_grad()
        W = net(Xs)  # (T, n_assets), rows sum to 1
        rp = (W * Rn).sum(dim=1)  # portfolio monthly returns
        mu_all, sd_all = rp.mean(), rp.std(unbiased=False)
        rct = rp[cut:]
        mu_r, sd_r = rct.mean(), rct.std(unbiased=False)
        sharpe_all = mu_all / (sd_all + 1e-8) * np.sqrt(12)
        sharpe_rct = mu_r / (sd_r + 1e-8) * np.sqrt(12)
        reward = 0.5 * sharpe_all + 0.5 * sharpe_rct
        (-reward).backward()
        torch.nn.utils.clip_grad_norm_([p for p in net.parameters() if p.requires_grad], 1.0)
        opt.step()
    net._rl_reward = float(reward.detach())
    return net


# ============================================================
# Tutor access (reuse existing implementations, do not rewrite)
# ============================================================
def _get_tutor(tutor_key: str):
    if tutor_key == "baa":
        from strategy_baa4 import BoldAssetAllocation

        return BoldAssetAllocation.from_registry("baa_g12")
    elif tutor_key == "daa":
        from strategy_daa3 import DefensiveAssetAllocation

        return DefensiveAssetAllocation()
    raise ValueError(f"unknown tutor {tutor_key}")


def tutor_monthly_weights(tutor, prices_daily: pd.DataFrame, universe) -> pd.DataFrame:
    """Monthly tutor weight matrix over `universe` (causal, month-end)."""
    _, B_m = tutor._compute_monthly_weights(prices_daily)
    return B_m.reindex(columns=universe).fillna(0.0)


# ============================================================
# Walk-forward student engine
# ============================================================
def walk_forward_student(prices_daily: pd.DataFrame, tutor_key: str, do_rl: bool, log=print):
    """
    Returns (B_student_monthly, info dict).
    Strictly no lookahead: model predicting months [T, T+12) trains only on
    months < T (features) and next-month returns through month T-1
    (#192: the return of month T is the first prediction-month return and
    is unknowable at decision time, so it cannot be a training label).
    """
    universe = TUTOR_CFG[tutor_key]["universe"]
    extra = TUTOR_CFG[tutor_key]["tutor_extra"]
    px = prices_daily[universe].sort_index()
    if TUTOR_CFG[tutor_key]["me"] == "trading":
        # Last trading day of each calendar month -- matches BAA's convention
        # (strategy_baa4 uses groupby(Period).tail(1)); via the shared
        # algo.relabel_to_trading_days helper (Track W), verified identical.
        _valid = px[px.notna().any(axis=1)]
        me = relabel_to_trading_days(_valid.resample("ME").last().dropna(how="all").index, _valid.index)
        prices_m = px.loc[me]
    else:
        # Calendar month-ends -- matches DAA's convention
        # (strategy_daa3 uses resample("ME").last()).
        prices_m = px[px.notna().any(axis=1)].resample("ME").last()

    tutor = _get_tutor(tutor_key)
    B_tutor = tutor_monthly_weights(tutor, prices_daily[[*universe, *extra]], universe)

    feats = compute_features(prices_m)
    Xf = flatten_features(feats, universe)
    Rnext = prices_m.pct_change(1).shift(-1)  # Rnext[t] = returns of month t+1

    # Valid pair months: features finite, tutor weights present, Rnext finite
    valid = Xf.dropna().index.intersection(B_tutor.index)
    valid = valid[valid.isin(Rnext.dropna(how="all").index)]
    valid = valid.sort_values()
    log(f"  [{tutor_key}] valid pair-months: {len(valid)} ({valid[0].date()} -> {valid[-1].date()})")

    n_assets = len(universe)
    B_stu = pd.DataFrame(np.nan, index=prices_m.index, columns=universe)

    X_all = Xf.loc[valid].values
    Y_all = B_tutor.loc[valid, universe].values
    Rn_all = Rnext.loc[valid, universe].values

    info = {"refits": 0, "frozen_frac": None, "rl_rewards": []}
    t = MIN_TRAIN_MONTHS
    n = len(valid)
    while t < n:
        T_idx = t
        valid[T_idx]
        # train window: months [0, T). Rewards truncated to [:T_idx-1]: Rn[k] is
        # the return of the month AFTER valid[k], so Rn[T_idx-1] would be the
        # return of month T itself -- the first prediction month, unknowable
        # at decision time (#192). Labels therefore stop at month T-1.
        X_tr, Y_tr, Rn_tr = X_all[:T_idx], Y_all[:T_idx], Rn_all[: T_idx - 1]
        net = train_bc(X_tr, Y_tr, n_assets)
        if do_rl:
            # guard: skip RL if return panel degenerate
            if np.isfinite(Rn_tr).all() and (np.abs(Rn_tr).sum() > 0):
                # X must align with Rn_tr row-for-row: both stop at month
                # T-1 (#192). rl_finetune multiplies net(X) * Rn elementwise,
                # so passing the full X_tr would shape-mismatch.
                net = rl_finetune(net, X_tr[: len(Rn_tr)], Rn_tr)
                info["frozen_frac"] = net._frozen_frac
                info["rl_rewards"].append(net._rl_reward)
        # predict months [T, T+REFIT_MONTHS)
        pend = valid[T_idx : T_idx + REFIT_MONTHS]
        mu, sd = net._feat_mu, net._feat_sd
        net.eval()
        with torch.no_grad():
            Wp = net(torch.tensor((Xf.loc[pend].values - mu) / sd, dtype=torch.float32)).numpy()
        B_stu.loc[pend, universe] = Wp
        info["refits"] += 1
        t += REFIT_MONTHS

    B_stu = B_stu.dropna(how="all")
    # renormalize defensively (softmax already sums to 1)
    B_stu = B_stu.div(B_stu.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    info["pred_start"] = B_stu.index[0]
    info["pred_end"] = B_stu.index[-1]
    return B_stu, B_tutor, info


# ============================================================
# Algo class
# ============================================================
class TutorStudent(Algo):
    """
    Tutor-student dynamic portfolio selection (Choi & Kim 2024).

    Modes:
      baa_tutor / daa_tutor       - rule-based tutors (thin wrappers)
      baa_student_bc / daa_student_bc - behavioral-cloning students
      baa_student_rl / daa_student_rl - BC + Sharpe-objective RL polish
    """

    PRICE_TYPE = "absolute"

    def __init__(self, mode="baa_student_bc", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown tutor-student mode: {mode}")
        self.mode = mode
        self.cfg = MODE_REGISTRY[mode].copy()  # copy: never alias the module registry (#194)
        self._last_result = None
        self._info = {}
        # Per-mode panel: BAA lists VGK (2005) which must not truncate DAA modes
        # via runner common-start (FX-TUTOR-01; same pattern as gem4/paa2/haa3).
        tk = TUTOR_CFG[self.cfg["tutor"]]
        self.PANEL_UNIVERSE = set(tk["universe"]) | set(tk["tutor_extra"])

    @classmethod
    def from_registry(cls, mode="baa_student_bc", **kwargs):
        # Explicit MODE_REGISTRY reference: the runner greps from_registry
        # source for a registry name (see run_all_strategies.registry_for_class).
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown tutor-student mode: {mode}. Available: {list(MODE_REGISTRY.keys())}")
        return cls(mode=mode, **kwargs)

    def required_tickers(self):
        cfg = MODE_REGISTRY[self.mode]
        tk = TUTOR_CFG[cfg["tutor"]]
        return list(tk["universe"]) + list(tk["tutor_extra"])

    # ---- daily fixed-shares engine (same pattern as strategy_daa3) ----
    @staticmethod
    def _daily_engine(prices_daily: pd.DataFrame, B_m: pd.DataFrame, start_date, initial_wealth=1.0) -> AlgoResult:
        assets = list(B_m.columns)
        px = prices_daily[assets].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        # --- Last-tradable-day rebalance schedule (fix for #98 / bug A10) ---
        # B_m may carry calendar month-end labels (resample("ME")), but the
        # market is closed on ~30% of calendar month-ends. The old
        # `if date in B_m.index` check compared trading days against calendar
        # labels, so those rebalances were silently skipped and stale weights
        # held an extra month. Rebalance on the LAST TRADING day of each
        # calendar month instead, derived from the price index itself.
        # Same pattern as strategy_daa3's 2026-10-12 fix. No-op for BAA modes
        # (their B_m already uses trading-day month-ends). Track W: the
        # last-trading-day set now comes from the shared
        # algo.relabel_to_trading_days helper, verified identical.
        px_all = prices_daily[assets].sort_index()
        valid_px = px_all[px_all.notna().any(axis=1)]
        last_td = relabel_to_trading_days(valid_px.resample("ME").last().dropna(how="all").index, valid_px.index)
        td_of_month = {(d.year, d.month): d for d in last_td}
        start_ts = pd.Timestamp(start_date)
        rebal = {}
        for me in B_m.index:
            td = td_of_month.get((me.year, me.month))
            if td is not None and td >= start_ts:
                # Later B_m rows for the same month win (shouldn't happen,
                # but keeps the mapping deterministic).
                rebal[td] = B_m.loc[me].reindex(assets).fillna(0.0)

        B_d = pd.DataFrame(np.nan, index=px.index, columns=assets)
        shares = pd.Series(0.0, index=assets)
        current_value = initial_wealth
        invested = False
        for date in px.index:
            if date in rebal:
                w_target = rebal[date]
                dollar_alloc = w_target * current_value
                shares = (dollar_alloc / px.loc[date].replace(0.0, np.nan)).fillna(0.0)
                invested = True
            # FIX: don't let current_value collapse to 0 before the first
            # rebalance. Pre-investment wealth stays at initial_wealth.
            if invested:
                current_value = (shares * px.loc[date]).sum()
            B_d.loc[date] = (shares * px.loc[date]) / current_value if current_value > 0 else 0.0
        rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1).dropna()
        (1 + rets).cumprod().loc[start_date:]
        res = AlgoResult(X_d.loc[start_date:], B_d.loc[start_date:], initial_wealth=initial_wealth)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        tutor_key = self.cfg["tutor"]
        tk = TUTOR_CFG[tutor_key]
        universe = tk["universe"]
        need = list(universe) + list(tk["tutor_extra"])
        S_clean, _ = self.strip_until_all_tickers_valid(S[need])

        if self.cfg["student"] is None:
            # Thin tutor wrapper: reuse existing implementation untouched
            tutor = _get_tutor(tutor_key)
            res = tutor.run(S_clean)
            self._last_result = res
            return res

        do_rl = self.cfg["student"] == "rl"
        log = print if log_progress else (lambda *a, **k: None)
        log(f"[tutor-student] mode={self.mode} tutor={tutor_key} rl={do_rl}")
        B_stu, B_tutor, info = walk_forward_student(S_clean, tutor_key, do_rl, log=log)
        self._info = info
        log(f"  predictions {info['pred_start'].date()} -> {info['pred_end'].date()} ({info['refits']} refits)")
        res = self._daily_engine(S_clean, B_stu, info["pred_start"])
        self._last_result = res
        return res


# ============================================================
# Standalone test
# ============================================================
from taa_common.metrics import metrics_d961f46 as _metrics


def main():
    import time

    t0 = time.time()
    for mode in ["baa_tutor", "baa_student_bc", "baa_student_rl", "daa_tutor", "daa_student_bc", "daa_student_rl"]:
        cfg = MODE_REGISTRY[mode]
        uni = TUTOR_CFG[cfg["tutor"]]["universe"]
        print(f"\n=== {mode} ===")
        px = yf.download(uni, start="1990-01-01", auto_adjust=True, progress=False)["Close"].ffill()
        algo = TutorStudent.from_registry(mode)
        res = algo.run(px)
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()).cumprod()
        cagr, sharpe, mdd = _metrics(eq)
        print(
            f"{mode}: {eq.index[0].date()}->{eq.index[-1].date()} CAGR {cagr:.2%} Sharpe {sharpe:.2f} MaxDD {mdd:.2%}"
        )
        if algo._info:
            print(f"  refits={algo._info['refits']} frozen_frac={algo._info.get('frozen_frac')}")
    print(f"\nTotal {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
