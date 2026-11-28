"""Daily-frequency Temporal Routing Adaptor (TRA) for US stock selection.

1. SOURCE
   Paper: Lin, Zhou, Liu & Bian, "Learning Multiple Stock Trading Patterns
   with Temporal Routing Adaptor and Optimal Transport", KDD 2021
   (arXiv:2106.12950); reference implementation in Qlib
   (examples/benchmarks/TRA, MIT). Replication status: faithful
   re-implementation of the architecture/training loop on our own stack,
   this time at the paper's native DAILY frequency (the companion file
   strategy_qlib_tra.py runs the same architecture on monthly data).
   What was implemented: LSTM-with-attention encoder (their ALSTM),
   TRA router (LSTM over per-state historical prediction errors +
   latent state -> Gumbel-softmax), K independent linear predictors,
   Sinkhorn optimal-transport assignment with auxiliary router loss
   (lamb=2.0, rho=0.99, tau=1.0, eps=0.01 -- all as in their config),
   per-sample loss memory refreshed each epoch, best-checkpoint on
   validation RankIC with early stopping.
   Deviations from Qlib's setup (all labeled): (a) 12 daily
   price/volume features instead of 158 Alpha360 features -- ours are
   causal and PIT-clean but far fewer; (b) smaller net (hidden 64/1
   layer vs 256/2), fewer epochs (<=15, patience 3) and training
   samples spaced every 5th trading day (autocorrelation + CPU
   feasibility) for walk-forward on CPU; (c) expanding walk-forward
   BIENNIAL refits (2019/21/23/25) instead of their single
   2007-2016/2016-2018/2018-2020 split -- still harder and more honest
   than the paper; trimmed from annual for CPU feasibility on the
   shared VM; (d) no frozen-then-finetune
   two-stage init; K states trained directly; (e) label = 5-day forward
   return standardized per training window (theirs: raw 5-day
   returns; ranking unaffected); (f) S&P 500 (PIT) instead of CSI300.
   Validation: does daily RankIC lift vs the monthly file's 0.0059,
   and does tra_d_k4 beat the K=1 control and daily momentum net of
   costs (see WHERE TO FIND RESULTS).

2. ALGORITHM INTUITION
   Same routing idea as the monthly file: markets exhibit recurring
   "trading patterns" (momentum runs, reversals, chop); K specialists
   each learn one pattern and a router dispatches each stock to the
   specialist whose recent prediction errors on that stock are
   smallest. The daily hypothesis under test: at monthly frequency
   these patterns wash out (RankIC ~ 0 twice confirmed), while daily
   60-day sequences may preserve enough temporal structure for the
   router to exploit -- this is where the paper's own edge lived.
   VERDICT (Oct 2026): hypothesis CONFIRMED on signal, MIXED on
   economics. Daily validation RankIC 0.03-0.07 vs monthly 0.006 --
   the patterns are really there. Routing clearly beats the plain
   LSTM (16.47% vs 11.83% CAGR, 0.67 vs 0.51 Sharpe, lower turnover).
   But vs daily momentum (14.40%/0.66/-39%): TRA wins raw return
   (+2pp) yet loses decisively on drawdown (-63% vs -39%) and turnover
   (35x vs 13x/yr); Sharpe is a wash (0.67 vs 0.66 at 2bps, loses at
   5bps). Documented experiment, not a promotion -- momentum remains
   the better vehicle for the daily signal unless the drawdown is
   fixed.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works when the daily cross-section contains multiple persistent
   temporal patterns identifiable from error history (paper: Chinese
   A-shares 2018-2020, IC 0.053->0.059 over ALSTM). Doesn't work when
   daily US large-cap patterns are arbitraged away intraday-to-daily
   (router chases noise), when turnover at daily rebalance eats the
   edge (see cost sensitivity 2bps vs 5bps), or when a single factor
   dominates -- specialists then collapse to one predictor and TRA ==
   plain LSTM at higher compute cost. [verdict in WHERE TO FIND RESULTS]

4. PAPER-UNIQUE ITEMS
   Qlib TRA config: seq_len 60 days, label = 5-day forward return,
   num_states=10 (3 in init stage), router hidden 16, tau=1.0,
   src_info="LR_TPE", Sinkhorn eps=0.01/3 iters, lamb=2.0 aux loss
   decaying rho^step (rho=0.99), per-sample loss memory, train-soft /
   inference-hard routing, daily rebalance. Our spec: seq_len 60,
   5-day forward label, K in {1 (ablated LSTM control), 4}, same
   router/loss hyperparams, annual expanding refits, daily rebalance
   top-20 equal weight, next-open execution (Maulin's rule), 2bps and
   5bps one-way cost runs. Execution-accounting fixes (Oct 2026,
   #184-186): B is decision-day aligned per Convention A (B[p]=w_new,
   runner holds it over (p,p+1]); gamma turnover costs are folded into
   X on execution days so the runner's B.shift(1)*(X-1) includes them;
   train samples stop LABEL_HORIZON days before each refit-year
   boundary so 5-day labels cannot peek into the test period.

5. DRAWDOWN ANATOMY
   Observed 2019-01-02 -> 2026-10-09 (daily walk-forward, next-open):
   - Both TRA modes carry a ~-63% to -67% MaxDD envelope vs -39% for
     daily momentum and -40% for the EW benchmark. The TRA top-20
     portfolios are far more concentrated/volatile than momentum's;
     routing finds return but not defense -- same lesson as the monthly
     file, amplified at daily rebalance.
   - Cost sensitivity: 2bps -> 5bps one-way costs tra_d_k4 1.2pp CAGR
     (16.47% -> 15.27%); mom_d only 0.44pp (14.40% -> 13.96%). At 5bps
     momentum retakes the Sharpe lead (0.64 vs 0.63).
   - Turnover: tra_d_k4 34.7x/yr, tra_d_k1 46.1x/yr, mom_d 12.9x/yr.
     (An earlier stochastic-inference bug inflated K=4 turnover to
     94x/yr; deterministic routing fixed it -- see TRARouterDet.)
   Lesson: daily routing wins on raw return but the risk profile is
   unusable as a standalone -- drawdown 1.6x momentum's. [observed]

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv (monthly TRA row; daily
     row intentionally not added to avoid clashing with the concurrent
     ticker-refactor edits -- see final report)
   - This file's main(): python3 strategy_qlib_tra_daily.py --run
     --modes tra_d_k1,tra_d_k4,mom_d,bh_ew [--gammas 0.0002,0.0005]
     writes data/tra_daily_validation_YYYYMMDD.csv
   - Validation 2026-10-11 (2019-01-02 -> 2026-10-09, PIT S&P 500,
     top-20 EW, next-open; data/tra_daily_validation_20261011.csv):
       mom_d    2bps: 14.40%/0.66/-39.0%/12.9x/RankIC 0.0189
       mom_d    5bps: 13.96%/0.64/-39.0%/12.9x/RankIC 0.0189
       tra_d_k1 2bps: 11.83%/0.51/-67.1%/46.1x/RankIC 0.0101
       tra_d_k1 5bps: 10.29%/0.46/-67.2%/46.1x/RankIC 0.0101
       tra_d_k4 2bps: 16.47%/0.67/-62.6%/34.7x/RankIC 0.0134
       tra_d_k4 5bps: 15.27%/0.63/-62.7%/34.7x/RankIC 0.0134
       bh_ew    2bps: 7.90%/0.55/-40.0%/0.6x
       SPY buy-hold same window: 10.13% CAGR
     Validation-set daily RankIC (model selection): K=1:
     0.0668/0.0675/0.0376 (2019/21/23 refits); K=4:
     0.0528/0.0530/0.0256/0.0103 (2019/21/23/25).
   - Feature list: DAILY_FEATURES below (12 causal price/volume
     features; definitions in build_daily_features)

7. MAINTENANCE NOTE FOR AI AGENTS
   If you modify this strategy's logic, thresholds, universe, rebalance
   rules, or data sources, you MUST update the documentation sections
   above to match. Specifically:
   - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
   - New validation run -> update WHERE TO FIND RESULTS with new file paths
   - New drawdown episode observed -> append to DRAWDOWN ANATOMY
   - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
   Do NOT modify strategy_qlib_tra.py or strategy_mlrank.py; this file
   is standalone (it only imports the torch modules from
   strategy_qlib_tra). A ticker-refactor pass is concurrently adding
   literal "tickers" role maps to strategy registries -- this file
   already carries one per mode; keep it literal and role->string.
"""

import argparse
import math
import os
import time

import numpy as np
import pandas as pd
import torch
from scipy.stats import spearmanr

from algo import Algo
from data.investable_universe import members_on
from result import AlgoResult

# Reuse the faithful TRA torch modules (encoder, router, Sinkhorn,
# sequence dataset with memory). This file does not modify
# strategy_qlib_tra.py -- import only.
from strategy_qlib_tra import _TICKERS, TRADataset, TRAEncoder, TRARouter, sinkhorn

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "spy_daily.parquet"],
    "csv": [],
}


class TRARouterDet(TRARouter):
    """TRARouter with DETERMINISTIC eval-time routing.

    Bug fixed vs the imported verbatim port: Qlib's forward applies
    argmax over Gumbel-PERTURBED probs even at inference
    (F.gumbel_softmax samples fresh noise on every call), making
    scores non-reproducible run-to-run (measured max abs diff 0.46 on
    identical inputs). Training path is unchanged (stochastic routing
    is required for gradients); inference now takes argmax over the
    raw router logits. Checkpoints remain compatible (same params).
    """

    def forward(self, hidden, hist_loss):
        if self.training:
            return super().forward(hidden, hist_loss)
        preds = self.predictors(hidden)  # (B, K)
        if self.num_states == 1:
            return preds.squeeze(-1), preds, None
        router_out, _ = self.router(hist_loss)  # (B, L, h)
        latent = hidden if "LR" in self.src_info else torch.randn_like(hidden)
        tpe = (
            router_out[:, -1]
            if _TICKERS["tpe"] in self.src_info
            else torch.randn(router_out[:, -1].shape, device=hidden.device)
        )
        out = self.fc(torch.cat([tpe, latent], dim=-1))
        idx = out.argmax(dim=-1)  # deterministic
        final_pred = preds[range(len(preds)), idx]
        prob = torch.zeros_like(out).scatter_(-1, idx.unsqueeze(-1), 1.0)
        return final_pred, preds, prob


HERE = os.path.dirname(os.path.abspath(__file__))
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
torch.set_num_threads(1)  # be a good citizen on the shared 2-core VM

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
SEQ_LEN = 60  # trading days of feature history per sample (paper)
LABEL_HORIZON = 5  # 5-day forward return label (paper)
TOP_K = 20  # long-only top-20 equal weight
HIST_DAYS = 252  # eligibility: >=252 trading days of history
TRAIN_START = "2016-04-01"  # first train label day (>=252d after 2015-01-02)
TEST_START = "2019-01-02"  # first scored day (3y train window)
REFIT_YEARS = [2019, 2021, 2023, 2025]  # biennial expanding refits (labeled
# deviation from annual: CPU feasibility under load;
# still strictly harder than the paper's single split)
VAL_DAYS = 63  # last 63 trading days of train window = validation
SAMPLE_EVERY = 5  # training samples spaced every 5th day (labeled
# deviation: cuts autocorrelation + CPU cost; scoring
# and backtest remain fully daily)
MAX_TRAIN_SAMPLES = 45_000
MIN_PRICE = 1.0

MODES = {
    "tra_d_k1": {
        "label": "Daily TRA ablated: single predictor (plain LSTM control)",
        "num_states": 1,
        "tickers": {"universe": "S&P 500 (PIT)", "benchmark": "SPY"},
    },
    "tra_d_k4": {
        "label": "Daily TRA with 4 temporal-pattern specialists",
        "num_states": 4,
        "tickers": {"universe": "S&P 500 (PIT)", "benchmark": "SPY"},
    },
    "mom_d": {
        "label": "Daily momentum control: 252-21d return, top-20, daily rebalance",
        "num_states": 0,
        "tickers": {"universe": "S&P 500 (PIT)", "benchmark": "SPY"},
    },
    "bh_ew": {
        "label": "Equal-weight eligible-universe benchmark, daily rebalanced",
        "num_states": 0,
        "tickers": {"universe": "S&P 500 (PIT)", "benchmark": "SPY"},
    },
}

DAILY_FEATURES = [
    "ret_1d",  # 1-day close return
    "ret_5d",  # 5-day close return
    "ret_21d",  # 21-day close return
    "ret_63d",  # 63-day close return
    "ret_252d_skip21",  # 252d return skipping most recent 21d (12-1 daily equiv)
    "vol_21d",  # 21d realized vol, annualized
    "vol_63d",  # 63d realized vol, annualized
    "turnover_rel",  # 21d mean volume / 63d mean volume
    "hl_range",  # 21d mean((high-low)/close)
    "rsi_14",  # 14d RSI / 100
    "dist_52w",  # close / 252d rolling max
    "gap_5d",  # 5d mean(open/prev_close - 1), known at close
]


# ---------------------------------------------------------------------------
# Data: daily OHLCV panel + PIT membership (month-end held constant)
# ---------------------------------------------------------------------------
def load_ohlcv():
    path = os.path.join(HERE, "data", "sp500_ohlcv.parquet")
    if not os.path.exists(path):
        raise RuntimeError(f"Missing {path}")
    df = pd.read_parquet(path)
    # copies so df's shared blocks can be freed on return
    out = (df["Open"].copy(), df["High"].copy(), df["Low"].copy(), df["Close"].copy(), df["Volume"].copy())
    del df
    return out


def build_daily_features(opens, highs, lows, closes, volumes):
    """All features causal at day t (use data through day t's close)."""
    c = closes
    f = {}
    f["ret_1d"] = c.pct_change(1)
    f["ret_5d"] = c.pct_change(5)
    f["ret_21d"] = c.pct_change(21)
    f["ret_63d"] = c.pct_change(63)
    f["ret_252d_skip21"] = c.shift(21).pct_change(231, fill_method=None)
    r1 = c.pct_change(1)
    f["vol_21d"] = r1.rolling(21).std() * math.sqrt(252)
    f["vol_63d"] = r1.rolling(63).std() * math.sqrt(252)
    f["turnover_rel"] = volumes.rolling(21).mean() / volumes.rolling(63).mean().replace(0, np.nan)
    f["hl_range"] = ((highs - lows) / closes.replace(0, np.nan)).rolling(21).mean()
    delta = c.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    f["rsi_14"] = (100.0 - 100.0 / (1.0 + rs)) / 100.0
    f["dist_52w"] = c / c.rolling(252).max()
    f["gap_5d"] = (opens / c.shift(1).replace(0, np.nan) - 1.0).rolling(5).mean()
    f["fwd_ret_5d"] = c.shift(-LABEL_HORIZON) / c.replace(0, np.nan) - 1.0
    return f


def month_end_members_cache(dates):
    """members_on(prev calendar month-end) held constant through the month.

    Clean no-lookahead PIT: for any trading day in month M, the eligible
    set is the index membership as of the last calendar day of M-1.
    """
    cache = {}
    out = {}
    for d in dates:
        key = (d.year, d.month)
        if key not in cache:
            prev_me = pd.Timestamp(d.year, d.month, 1) - pd.Timedelta(days=1)
            cache[key] = set(members_on("sp500", prev_me.date().isoformat()))
        out[d] = cache[key]
    return out


def build_eligibility(closes, volumes, dates):
    """bool DataFrame: >=HIST_DAYS history, price>1, volume>0 throughout."""
    win_c = closes.rolling(HIST_DAYS, min_periods=HIST_DAYS)
    volumes.rolling(HIST_DAYS, min_periods=HIST_DAYS)
    ok_hist = win_c.count() >= HIST_DAYS
    ok_pos = closes.rolling(HIST_DAYS, min_periods=HIST_DAYS).min() > 0
    ok_vol = volumes.rolling(HIST_DAYS, min_periods=HIST_DAYS).min() > 0
    ok_px = closes > MIN_PRICE
    return ok_hist & ok_pos & ok_vol & ok_px


def zscore_panels(feat):
    """Cross-sectional z-score per day over stocks with valid data (PIT:
    each day scored independently). Returns float32 dict of DataFrames."""
    out = {}
    for name in DAILY_FEATURES:
        p = feat[name]
        mu = p.mean(axis=1)
        sd = p.std(axis=1).replace(0, np.nan)
        z = (p.sub(mu, axis=0)).div(sd, axis=0)
        out[name] = z.clip(-3, 3).fillna(0.0).astype(np.float32)
    return out


# ---------------------------------------------------------------------------
# Sequences + daily training (adapts strategy_qlib_tra's loop to daily
# RankIC early stopping: mean of per-day cross-sectional Spearman)
# ---------------------------------------------------------------------------
def build_sequences(zfeat, labels, sample_days, dates, elig, memb, tickers, rng):
    """Assemble (60, 12) sequence samples for (day, ticker) pairs.

    zfeat: dict of z-scored DataFrames (days x tickers, float32)
    labels: DataFrame of 5d forward returns
    sample_days: list of day positions (absolute) to sample
    dates: DatetimeIndex (for PIT membership lookup)
    Returns (seqs, labels, day_ids, tickers_used) with seqs float32.
    """
    n_feat = len(DAILY_FEATURES)
    blocks = {f: zfeat[f].to_numpy() for f in DAILY_FEATURES}
    lab = labels.to_numpy()
    elig_m = elig.to_numpy()
    # two passes: collect valid (day, ticker) pairs first so the output
    # array is preallocated (avoids a 2x transient spike on big refits)
    pairs = []
    for d in sample_days:
        if d < SEQ_LEN - 1:
            continue
        mset = memb[dates[d]]
        row_lab = lab[d]
        row_ok = elig_m[d]
        for ti, t in enumerate(tickers):
            if not row_ok[ti] or t not in mset:
                continue
            if not np.isfinite(row_lab[ti]):
                continue
            pairs.append((d, ti, t))
    n = len(pairs)
    seqs = np.empty((n, SEQ_LEN, n_feat), dtype=np.float32)
    ys = np.empty(n, dtype=np.float32)
    dids = np.empty(n, dtype=np.int64)
    tks = []
    j = 0
    for d, ti, t in pairs:
        block = np.stack([blocks[f][d - SEQ_LEN + 1 : d + 1, ti] for f in DAILY_FEATURES], axis=-1)
        if not np.isfinite(block).all():
            continue
        seqs[j] = block
        ys[j] = lab[d, ti]
        dids[j] = d
        tks.append(t)
        j += 1
    if j < n:
        seqs, ys, dids = seqs[:j], ys[:j], dids[:j]
    return seqs, ys, dids, tks


def train_tra_daily(
    Xtr,
    ytr,
    dtr,
    ttr,
    Xva,
    yva,
    dva,
    n_days,
    tickers,
    num_states=4,
    lr=1e-3,
    max_epochs=15,
    patience=3,
    batch_size=2048,
    steps_per_epoch=30,
    lamb=2.0,
    rho=0.99,
    seed=42,
    verbose=False,
):
    """Walk-forward fit of the TRA stack on daily sequences.

    Early stopping on mean daily validation RankIC (per-day
    cross-sectional Spearman of predicted vs realized 5d forward
    return) -- the correct daily analogue of the paper's IC.
    Returns (encoder, router, dataset_with_memory, best_valid_ic).
    """
    torch.manual_seed(seed)
    np.random.seed(seed)
    n_feat = Xtr.shape[2]
    t0 = time.time()

    encoder = TRAEncoder(input_size=n_feat).to(DEVICE)
    router = TRARouterDet(encoder.output_size, num_states=num_states).to(DEVICE)
    opt = torch.optim.Adam(list(encoder.parameters()) + list(router.parameters()), lr=lr)

    keys_tr = [(int(d), t) for d, t in zip(dtr, ttr, strict=False)]
    ds = TRADataset(Xtr, ytr, keys_tr, num_states, Xtr.shape[1], list(range(n_days)), tickers)
    n = len(Xtr)
    gstep = 0

    def forward_all(X, H):
        Xt = torch.from_numpy(X).to(DEVICE)
        Ht = torch.from_numpy(H).to(DEVICE)
        hidden = encoder(Xt)
        return router(hidden, Ht)

    # init loss memory with one forward pass (Qlib: test_epoch(train))
    if num_states > 1:
        encoder.eval()
        router.eval()
        with torch.no_grad():
            for s in range(0, n, batch_size):
                e = min(s + batch_size, n)
                H = ds.hist_batch(np.arange(s, e))
                pred, all_preds, _ = forward_all(Xtr[s:e], H)
                lab = torch.from_numpy(ytr[s:e]).to(DEVICE)
                L = (all_preds - lab[:, None]).pow(2).cpu().numpy()
                L = L - L.min(axis=1, keepdims=True)
                ds.assign(np.arange(s, e), L)

    def daily_rankic(X, y, day_ids):
        encoder.eval()
        router.eval()
        ics = []
        with torch.no_grad():
            for d in np.unique(day_ids):
                m = day_ids == d
                if m.sum() < 10:
                    continue
                H = np.zeros((m.sum(), SEQ_LEN, num_states), dtype=np.float32)
                p, _, _ = forward_all(X[m], H)
                r = spearmanr(p.cpu().numpy(), y[m]).statistic
                if np.isfinite(r):
                    ics.append(r)
        return float(np.mean(ics)) if ics else -np.inf

    best_ic, best_state, bad = -np.inf, None, 0
    for epoch in range(max_epochs):
        encoder.train()
        router.train()
        order = np.random.permutation(n)
        steps = min(steps_per_epoch, max(1, n // batch_size))
        for st in range(steps):
            idx = order[st * batch_size : (st + 1) * batch_size]
            if len(idx) == 0:
                break
            gstep += 1
            H = ds.hist_batch(idx)
            pred, all_preds, prob = forward_all(Xtr[idx], H)
            lab = torch.from_numpy(ytr[idx]).to(DEVICE)
            loss = (pred - lab).pow(2).mean()
            L = (all_preds.detach() - lab[:, None]).pow(2)
            L = L - L.min(dim=-1, keepdim=True).values
            ds.assign(idx, L.cpu().numpy())
            if prob is not None:
                P = sinkhorn(-L, epsilon=0.01)
                lam = lamb * (rho**gstep)
                reg = prob.log().mul(P).sum(dim=-1).mean()
                loss = loss - lam * reg
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(list(encoder.parameters()) + list(router.parameters()), 1.0)
            opt.step()
        ic = daily_rankic(Xva, yva, dva)
        if verbose:
            print(f"  epoch {epoch}: valid daily RankIC={ic:.4f} ({time.time() - t0:.0f}s)", flush=True)
        if ic > best_ic + 1e-4:
            best_ic = ic
            best_state = (
                {k: v.cpu().clone() for k, v in encoder.state_dict().items()},
                {k: v.cpu().clone() for k, v in router.state_dict().items()},
            )
            bad = 0
        else:
            bad += 1
            if bad >= patience:
                break
    if best_state is not None:
        encoder.load_state_dict(best_state[0])
        router.load_state_dict(best_state[1])
    encoder.eval()
    router.eval()
    return encoder, router, ds, best_ic


# ---------------------------------------------------------------------------
# Strategy: daily TRA walk-forward
# ---------------------------------------------------------------------------
_DATA_CACHE = {}
_MODEL_CACHE = {}  # (mode, refit_year) -> fitted; shared across gamma runs
_NP_CACHE = {}  # id(P) -> (zfeat_np dict, elig_np, ti dict)
MODEL_DIR = os.path.join(HERE, "data", "tra_daily_models")


def _ckpt_path(mode, refit_year):
    os.makedirs(MODEL_DIR, exist_ok=True)
    return os.path.join(MODEL_DIR, f"{mode}_{refit_year}.pt")


def _save_ckpt(mode, refit_year, encoder, router, tkr_mean, stats, bic):
    torch.save(
        {
            "enc": encoder.state_dict(),
            "rou": router.state_dict(),
            "tkr_mean": {t: v.astype(np.float32) for t, v in tkr_mean.items()},
            "stats": stats,
            "bic": bic,
        },
        _ckpt_path(mode, refit_year),
    )


def _load_ckpt(mode, refit_year, n_feat, num_states):
    p = _ckpt_path(mode, refit_year)
    if not os.path.exists(p):
        return None
    ck = torch.load(p, map_location="cpu", weights_only=False)
    encoder = TRAEncoder(input_size=n_feat).to(DEVICE)
    router = TRARouterDet(encoder.output_size, num_states=num_states).to(DEVICE)
    encoder.load_state_dict(ck["enc"])
    router.load_state_dict(ck["rou"])
    encoder.eval()
    router.eval()
    print(f"[tra-d] loaded checkpoint {mode}/{refit_year} (valid RankIC={ck.get('bic', float('nan')):.4f})", flush=True)
    return encoder, router, ck["tkr_mean"], ck["stats"]


def _np_views(P):
    """Cached numpy views of z-scored features / eligibility / ticker idx."""
    key = id(P)
    if key not in _NP_CACHE:
        (_, _, _, _, zfeat, elig, memb, tickers) = P
        _NP_CACHE[key] = (
            {f: zfeat[f].to_numpy() for f in DAILY_FEATURES},
            elig.to_numpy(),
            {t: i for i, t in enumerate(tickers)},
        )
    return _NP_CACHE[key]


def get_panels():
    if "panels" not in _DATA_CACHE:
        opens, highs, lows, closes, volumes = load_ohlcv()
        dates = closes.index
        feat = build_daily_features(opens, highs, lows, closes, volumes)
        # float32 halves the feature-panel memory (ranking unaffected)
        feat = {k: v.astype(np.float32) for k, v in feat.items()}
        zfeat = zscore_panels(feat)
        # keep only post-zscore survivors: labels + momentum control
        feat = {"fwd_ret_5d": feat["fwd_ret_5d"], "ret_252d_skip21": feat["ret_252d_skip21"]}
        elig = build_eligibility(closes, volumes, dates)
        memb = month_end_members_cache(dates)
        tickers = list(closes.columns)
        # drop highs/lows/volumes after features are built (only
        # opens/closes are needed for trade accounting)
        del highs, lows, volumes
        _DATA_CACHE["panels"] = (opens, closes, dates, feat, zfeat, elig, memb, tickers)
    return _DATA_CACHE["panels"]


class QLibTRADaily(Algo):
    """Daily TRA: 60-day sequences, 5-day forward label, daily rebalance."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="tra_d_k4", gamma=0.0002, top_k=TOP_K, config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODES:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODES)}")
        self.mode = mode
        self.config = config if config is not None else {}
        self.num_states = MODES[mode]["num_states"]
        self.gamma = float(gamma)
        self.top_k = int(top_k)

    @classmethod
    def from_registry(cls, mode="tra_d_k4", **kwargs):
        if mode not in MODES:
            raise ValueError(f"Unknown mode {mode}; choose from {list(MODES)}")
        cfg = MODES[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    # -- walk-forward refit -------------------------------------------------
    def _maybe_refit(self, year, P):
        """Fit on TRAIN_START..Dec31(refit_year-1); biennial expanding
        refits. Scoring in year Y uses the latest refit_year <= Y."""
        refit_year = max([r for r in REFIT_YEARS if r <= year], default=REFIT_YEARS[0])
        key = (self.mode, refit_year)
        if key in _MODEL_CACHE:
            return _MODEL_CACHE[key]
        (opens, closes, dates, feat, zfeat, elig, memb, tickers) = P
        # disk checkpoint first (survives VM restarts)
        ck = _load_ckpt(self.mode, refit_year, len(DAILY_FEATURES), self.num_states)
        if ck is not None:
            _MODEL_CACHE[key] = ck
            return ck
        n_days = len(dates)
        pos = {d: i for i, d in enumerate(dates)}
        end = pos[dates[dates.year == refit_year][0]]  # first day of refit
        # sample every 5th day in the train window; validation = last
        # VAL_DAYS trading days (~VAL_DAYS/SAMPLE_EVERY sample days)
        # #186: labels are 5-day forward returns (c.shift(-5)), so a sample
        # day within LABEL_HORIZON of the refit-year boundary would carry
        # a label computed from test-period closes. Truncate the window.
        all_train = [p for p in range(pos[pd.Timestamp(TRAIN_START)], end - LABEL_HORIZON) if (p % SAMPLE_EVERY) == 0]
        n_val = max(5, VAL_DAYS // SAMPLE_EVERY)
        if len(all_train) < n_val + 60:
            _MODEL_CACHE[key] = None
            return None
        val_days = all_train[-n_val:]
        tr_days = all_train[:-n_val]
        Xtr, ytr, dtr, ttr = build_sequences(zfeat, feat["fwd_ret_5d"], tr_days, dates, elig, memb, tickers, None)
        Xva, yva, dva, _ = build_sequences(zfeat, feat["fwd_ret_5d"], val_days, dates, elig, memb, tickers, None)
        # cap training size (memory)
        if len(Xtr) > MAX_TRAIN_SAMPLES:
            ix = np.random.RandomState(7).choice(len(Xtr), MAX_TRAIN_SAMPLES, replace=False)
            Xtr, ytr = Xtr[ix], ytr[ix]
            dtr = np.array(dtr)[ix]
            ttr = [ttr[i] for i in ix]
        if len(Xtr) < 5000 or len(Xva) < 200:
            _MODEL_CACHE[key] = None
            return None
        mu, sd = float(ytr.mean()), float(ytr.std())
        sd = sd if sd > 1e-9 else 1.0
        print(
            f"[tra-d] refit {self.mode} for {refit_year}: {len(Xtr)} train / "
            f"{len(Xva)} valid samples, K={self.num_states}",
            flush=True,
        )
        t0 = time.time()
        encoder, router, ds, bic = train_tra_daily(
            Xtr,
            (ytr - mu) / sd,
            dtr,
            ttr,
            Xva,
            (yva - mu) / sd,
            dva,
            n_days,
            tickers,
            num_states=self.num_states,
            verbose=False,
        )
        print(f"[tra-d]   done in {time.time() - t0:.0f}s, best valid daily RankIC={bic:.4f}", flush=True)
        tkr_mean = {}
        for t in tickers:
            q = ds.ticker_pos[t]
            h = ds.has[:, q]
            if h.sum() > 0:
                tkr_mean[t] = ds.mem[h, q].mean(axis=0)
        fitted = (encoder, router, tkr_mean, (mu, sd))
        _MODEL_CACHE[key] = fitted
        _save_ckpt(self.mode, refit_year, encoder, router, tkr_mean, (mu, sd), bic)
        # free the big arrays promptly
        del Xtr, ytr, Xva, yva
        return fitted

    # -- daily scoring -------------------------------------------------------
    def _score_day(self, p, P, fitted):
        """Scores for day p (close). Returns (scores Series, elig list)."""
        (opens, closes, dates, feat, zfeat, elig, memb, tickers) = P
        d = dates[p]
        members = memb[d]
        blocks, elig_np, ti = _np_views(P)
        elig_t = [tickers[i] for i in np.flatnonzero(elig_np[p]) if tickers[i] in members]
        if self.mode == "mom_d":
            s = feat["ret_252d_skip21"].iloc[p].reindex(elig_t).dropna()
            return s, list(s.index)
        if self.mode == "bh_ew":
            return None, elig_t
        if fitted is None or len(elig_t) < 50 or p < SEQ_LEN - 1:
            return None, []
        encoder, router, tkr_mean, (mu, sd) = fitted
        seqs, toks = [], []
        for t in elig_t:
            j = ti[t]
            b = np.stack([blocks[f][p - SEQ_LEN + 1 : p + 1, j] for f in DAILY_FEATURES], axis=-1)
            if not np.isfinite(b).all():
                continue
            seqs.append(b.astype(np.float32))
            toks.append(t)
        if not seqs:
            return None, []
        X = np.stack(seqs)
        K = self.num_states
        H = np.zeros((len(toks), SEQ_LEN, K), dtype=np.float32)
        for i, t in enumerate(toks):
            v = tkr_mean.get(t)
            if v is not None:
                H[i] = np.tile(v, (SEQ_LEN, 1))
        with torch.no_grad():
            hidden = encoder(torch.from_numpy(X).to(DEVICE))
            pred, _, _ = router(hidden, torch.from_numpy(H).to(DEVICE))
        scores = pd.Series(pred.cpu().numpy() * sd + mu, index=toks)
        return scores, toks

    # -- daily backtest ------------------------------------------------------
    def _run_daily(self, initial_wealth=1.0):
        """Daily rebalance, next-open execution (Maulin's rule).

        At day t close: score from data <= t, select top-K. Next trading
        day: old portfolio earns overnight (O/C_t), trade to new weights
        at the open paying gamma on turnover, earn intraday (C/O).
        """
        P = get_panels()
        (opens, closes, dates, feat, zfeat, elig, memb, tickers) = P
        n_days = len(dates)
        pos = {d: i for i, d in enumerate(dates)}
        t0 = pos[pd.Timestamp(TEST_START)]

        elig_np = elig.to_numpy()
        tickers_u = sorted(
            set().union(
                *[
                    {tickers[i] for i in np.flatnonzero(elig_np[p]) if tickers[i] in memb[dates[p]]}
                    for p in range(t0, n_days)
                ]
            )
        )
        tpos = {t: k for k, t in enumerate(tickers_u)}
        n_u = len(tickers_u)
        col_ix = closes.columns.get_indexer(tickers_u)

        rets = np.zeros(n_days)
        turnover = np.zeros(n_days)
        # #185: strategy-only turnover per execution day, used to fold
        # gamma costs into X (turnover[] takes max with the benchmark leg)
        to_strat = np.zeros(n_days)
        B = np.zeros((n_days, n_u))
        rankic = {}
        rets_bm = np.zeros(n_days)
        B_bm = np.zeros((n_days, n_u))

        w = np.zeros(n_u)
        w_bm = np.zeros(n_u)
        prev_trade = None
        fwd = feat["fwd_ret_5d"]

        for p in range(t0, n_days - 1):
            d = dates[p]
            if (p - t0) % 252 == 0:
                print(
                    f"[{self.mode}@{self.gamma * 1e4:.0f}bps] day {p - t0}/{n_days - 1 - t0} ({d.date()})", flush=True
                )
            year = d.year
            fitted = self._maybe_refit(year, P) if self.num_states > 0 else None
            scores, elig_t = self._score_day(p, P, fitted)
            if self.mode == "bh_ew":
                if not elig_t:
                    continue
                w_new = np.zeros(n_u)
                w_new[[tpos[t] for t in elig_t]] = 1.0 / len(elig_t)
            else:
                if scores is None or len(scores) == 0:
                    continue
                k = min(self.top_k, len(scores))
                picks = scores.nlargest(k).index.tolist()
                w_new = np.zeros(n_u)
                w_new[[tpos[x] for x in picks]] = 1.0 / k
            # benchmark: equal-weight eligible
            w_bm_new = np.zeros(n_u)
            w_bm_new[[tpos[t] for t in elig_t]] = 1.0 / len(elig_t)

            o = opens.iloc[p + 1].to_numpy()[col_ix]
            c_t = closes.iloc[p].to_numpy()[col_ix]
            c_d = closes.iloc[p + 1].to_numpy()[col_ix]
            with np.errstate(divide="ignore", invalid="ignore"):
                o_rel = np.where(c_t > 0, o / c_t, 1.0)
                c_rel = np.where(o > 0, c_d / o, 1.0)
            o_rel = np.nan_to_num(o_rel, nan=1.0, posinf=1.0, neginf=1.0)
            c_rel = np.nan_to_num(c_rel, nan=1.0, posinf=1.0, neginf=1.0)

            for w_cur, w_nxt, rarr, Barr in ((w, w_new, rets, B), (w_bm, w_bm_new, rets_bm, B_bm)):
                had = w_cur.sum() > 0
                ov = float(w_cur @ o_rel) if had else 1.0
                w_drift = w_cur * o_rel / ov if (had and ov > 0) else w_cur
                to = float(np.abs(w_nxt).sum()) if not had else float(np.abs(w_nxt - w_drift).sum()) / 2.0
                intra = float(w_nxt @ c_rel)
                rarr[p + 1] = ov * (1.0 - self.gamma * to) * intra - 1.0
                if Barr is B:
                    turnover[p + 1] = max(turnover[p + 1], to)
                    to_strat[p + 1] = to

            if scores is not None and len(scores):
                fwd_p = fwd.iloc[p].reindex(scores.index)
                ok = fwd_p.notna()
                if ok.sum() >= 10:
                    rho = spearmanr(scores[ok], fwd_p[ok]).statistic
                    rankic[d] = float(rho) if np.isfinite(rho) else np.nan

            # #184: B is decision-day aligned (Convention A). The decision made
            # at close p executes at open p+1; the runner applies
            # B.shift(1), so B[p]=w_new earns day p+1's return. Recording
            # B[p+1] added ~1-2 extra trading days of delay.
            B[p] = w_new
            B_bm[p] = w_bm_new
            w, w_bm = w_new, w_bm_new
            prev_trade = p + 1

        if prev_trade is None:
            raise RuntimeError("Strategy never traded")
        first = int(np.nonzero((B != 0).any(axis=1))[0][0])
        equity = pd.Series(np.cumprod(1.0 + rets) * initial_wealth, index=dates)
        equity_bm = pd.Series(np.cumprod(1.0 + rets_bm) * initial_wealth, index=dates)
        B_d = pd.DataFrame(B, index=dates, columns=tickers_u)
        X_d = closes[tickers_u].pct_change().add(1.0).fillna(1.0)
        # #185: the runner ignores equity_net and recomputes cost-free
        # returns from B/X. Fold gamma turnover costs into X on execution
        # days so B.shift(1)*(X-1) picks them up automatically. Costs land
        # on row p+1 (execution day), matching the honest rets[p+1].
        if self.gamma:
            X_d = X_d.mul(1.0 - self.gamma * to_strat, axis=0)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = equity
        res.benchmark_equity = equity_bm
        res.daily_turnover = pd.Series(turnover, index=dates)
        res.rankic = pd.Series(rankic).sort_index()
        res.tickers_used = tickers_u
        res.first_trade_date = dates[first]
        res.gamma = self.gamma
        self._last_result = res
        return res

    def run(self, S=None, n_jobs=1, log_progress=True, opens=None):
        # Universe/features come from the S&P 500 OHLCV panel (PIT via
        # month-end membership held constant); S unused beyond signature.
        return self._run_daily()


MODE_REGISTRY = {k: QLibTRADaily for k in MODES}


# ---------------------------------------------------------------------------
# Validation driver
# ---------------------------------------------------------------------------
def compute_stats(equity, turnover):
    eq = equity.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    dd = float((eq / eq.cummax() - 1).min())
    dr = eq.pct_change().dropna()
    sharpe = float(dr.mean() / dr.std() * math.sqrt(252)) if dr.std() > 0 else float("nan")
    toy = float(turnover[turnover > 0].sum() / yrs)
    return cagr, sharpe, dd, toy, yrs


def spy_bh():
    """SPY buy-and-hold reference over the test window."""
    p = os.path.join(HERE, "data", "spy_daily.parquet")
    if not os.path.exists(p):
        return None
    df = pd.read_parquet(p)
    c = df["Close"] if "Close" in df.columns else df.iloc[:, 0]
    c = c[c.index >= pd.Timestamp(TEST_START)].dropna()
    return c / c.iloc[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true", help="full daily walk-forward validation")
    ap.add_argument("--modes", default="tra_d_k1,tra_d_k4,mom_d,bh_ew")
    ap.add_argument("--gammas", default="0.0002,0.0005", help="one-way costs to evaluate")
    args = ap.parse_args()

    if not args.run:
        # smoke: construct every mode (proves import + registry wiring)
        for m in MODES:
            try:
                QLibTRADaily.from_registry(m)
            except Exception as e:
                print(f"SKIP: {m} ({type(e).__name__}: {e})")
            else:
                print(f"constructed OK: {m} -> QLibTRADaily")
        return

    spy = spy_bh()
    rows = []
    for gamma in [float(g) for g in args.gammas.split(",")]:
        for mode in args.modes.split(","):
            mode = mode.strip()
            print(f"--- {mode} @ {gamma * 1e4:.1f}bps ---", flush=True)
            t0 = time.time()
            algo = QLibTRADaily.from_registry(mode, gamma=gamma)
            res = algo.run(None)
            cagr, sharpe, dd, toy, yrs = compute_stats(res.equity_net, res.daily_turnover)
            ric = res.rankic.dropna()
            row = {
                "mode": mode,
                "gamma_bps": gamma * 1e4,
                "CAGR": cagr,
                "Sharpe": sharpe,
                "MaxDD": dd,
                "TO/yr": toy,
                "RankIC": float(ric.mean()) if len(ric) else np.nan,
                "n_days": len(ric),
                "secs": time.time() - t0,
            }
            if spy is not None and mode == "bh_ew":
                sp = spy.reindex(res.equity_net.index, method="ffill")
                yrs_s = (sp.index[-1] - sp.index[0]).days / 365.25
                row["SPY_CAGR"] = float(sp.iloc[-1] ** (1 / yrs_s) - 1)
            rows.append(row)
            print(
                f"  {mode}: CAGR={cagr:.2%} Sharpe={sharpe:.2f} "
                f"MaxDD={dd:.2%} TO/yr={toy:.1f}x "
                f"RankIC={row['RankIC']:.4f}",
                flush=True,
            )
    df = pd.DataFrame(rows)
    out = os.path.join(HERE, "data", "tra_daily_validation_%s.csv" % time.strftime("%Y%m%d"))
    df.to_csv(out, index=False)
    print(df.to_string(index=False))
    print("wrote", out, flush=True)


if __name__ == "__main__":
    main()
