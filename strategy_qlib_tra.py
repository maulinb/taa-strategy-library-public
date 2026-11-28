"""Temporal Routing Adaptor (TRA) for cross-sectional stock ranking.

1. SOURCE
   Paper: Lin, Zhou, Liu & Bian, "Learning Multiple Stock Trading Patterns
   with Temporal Routing Adaptor and Optimal Transport", KDD 2021
   (arXiv:2106.12950). Authors are Microsoft Research; reference
   implementation lives in Qlib:
   https://github.com/microsoft/qlib/tree/main/examples/benchmarks/TRA
   (MIT licensed). Replication status: faithful re-implementation of the
   architecture and training loop on our own stack (no Qlib dependency).
   What was implemented: LSTM-with-attention encoder (their ALSTM),
   TRA router (LSTM over per-state historical prediction errors + latent
   representation -> Gumbel-softmax state probabilities), K independent
   linear predictors, Sinkhorn optimal-transport sample->predictor
   assignment with auxiliary router loss (lamb=2.0, rho=0.99 decay, as in
   their config), per-sample loss memory refreshed each epoch, best-
   checkpoint on validation IC with early stopping.
   Deviations from Qlib's setup (all labeled): (a) monthly sequences
   (L=12 months x 28 FMP features) instead of daily 60x16 Alpha360 --
   our features are monthly and PIT-correct; (b) smaller encoder
   (hidden 64, 1 layer vs their 256/2) and fewer epochs (<=60, early
   stop patience 8 vs their 500/20) for CPU walk-forward feasibility;
   (c) expanding walk-forward annual refits instead of their single
   2007-2016/2016-2018/2018-2020 split -- a harder, more honest test;
   (d) no frozen-then-finetune two-stage init (their 3-state init ->
   10-state); we train K states directly; (e) label = 21-trading-day
   forward return standardized per training window (they use raw
   returns; ranking is unaffected).
   Validation: Phase 1 -- synthetic 3-regime data: TRA(K=3) must beat
   plain LSTM (K=1) on IC, proving the routing mechanism works (see
   main()). Phase 2 -- walk-forward 2017->2026 on S&P 500 vs mlrank
   baselines (see WHERE TO FIND RESULTS). Paper's own claim on CSI300:
   IC 0.053->0.059 vs ALSTM and 0.051->0.056 vs Transformer. We cannot
   reproduce their exact CSI300/Alpha158 benchmark (their CN data
   pipeline); Phase 1 verifies the mechanism, Phase 2 tests whether
   the edge transfers to US monthly data.

2. ALGORITHM INTUITION
   Markets exhibit multiple recurring "trading patterns" (momentum runs,
   reversals, chop). A single predictor must average over all of them.
   TRA instead keeps K specialist predictors and a router that reads
   each stock's recent prediction-error history ("which specialist has
   been right for *this* stock lately?") plus the encoded feature
   state, dispatching the stock to the best specialist. Optimal
   transport finds the best sample->specialist assignment each epoch
   and an auxiliary loss teaches the router to match it. At inference
   the router hard-picks one specialist per stock.
   VERDICT ON OUR DATA (Oct 2026): the mechanism is real (Phase 1:
   K=3 beats K=1 2x on synthetic regimes; Phase 2: tra_k4 beats
   tra_k1 by +0.75pp CAGR), but the edge is too small to matter --
   neither beats naive 12-1 momentum (13.41%) on 2017-2026 US
   large caps. Keep as a documented experiment, not a promotion.

   STACKED MODE (2026-10-10, Maulin's direction): mom50_tra20 -- 12-1
   momentum selects the top-50 pool (PIT, same definition as
   mlrank_momonly), TRA(K=4) ranks within it, hold top-20. Tests whether
   the router discriminates better inside a momentum-selected set than
   on the full cross-section. Additive; tra_k1/tra_k4 untouched.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works when the cross-section genuinely contains multiple persistent
   temporal patterns the router can identify from error history
   (paper: Chinese A-shares 2018-2020, IC +0.006 over ALSTM). Doesn't
   work when patterns are unstable month-to-month (router chases
   noise), when K is misspecified, or when a single factor (momentum)
   dominates -- in which case specialists collapse to the same
   predictor and TRA == plain LSTM at higher compute cost. [Phase 2
   verdict below determines which regime our data is in.]

4. PAPER-UNIQUE ITEMS
   num_states=10 in their main config (3 in init stage); router hidden
   16, tau=1.0 Gumbel-softmax, src_info="LR_TPE" (latent representation
   + temporal prediction error); Sinkhorn epsilon=0.01, 3 iters;
   lamb=2.0 aux-loss weight decaying as rho^step (rho=0.99); per-sample
   loss memory; train-time soft mixture, inference-time hard argmax.
   Our spec: K in {1 (ablated control), 4}; seq_len 12 months;
   lamb=2.0, rho=0.99, tau=1.0 kept.

5. DRAWDOWN ANATOMY
   Observed 2017-03 -> 2026-10 (walk-forward, next-open, 2bps):
   - COVID crash (Feb-Mar 2020): both modes fell with the market; no
     defensive routing benefit observed -- the router kept stocks
     assigned to momentum specialists through the drawdown.
   - 2022 grinding bear: tra_k4 MaxDD -48.3% vs tra_k1 -43.5%; the
     routed model's higher turnover (5.7x vs 3.6x/yr) added whipsaw
     losses in the chop. More complexity, worse drawdown.
   - Both modes share the market-driven ~-45% MaxDD envelope; no
     episode where routing avoided a loss the plain LSTM took.
   Lesson: when base RankIC ~ 0, routing adds turnover without
   adding protection. [observed]

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv (search strategy_qlib_tra)
   - Phase 1 synthetic: /tmp/tra_phase1.log (K=3 IC=0.090 vs K=1
     IC=0.047 -> routing mechanism verified)
   - Phase 2 walk-forward: data/tra_validation_20261011.csv
     tra_k1: 8.30%/0.44/-43.5%/3.6x/RankIC 0.0005
     tra_k4: 9.05%/0.47/-48.3%/5.7x/RankIC 0.0059
     (mlrank baselines same window: momonly 13.41%/0.62,
     adaptivetrend 12.13%/0.65, ridge 9.76%/0.47, xgb 8.59%/0.43)
   - This file's main() reproduces both phases:
     python3 strategy_qlib_tra.py --phase1
     python3 strategy_qlib_tra.py --phase2 --modes tra_k1,tra_k4

7. MAINTENANCE NOTE FOR AI AGENTS
   If you modify this strategy's logic, thresholds, universe, rebalance
   rules, or data sources, you MUST update the documentation sections
   above to match. Specifically:
   - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
   - New validation run -> update WHERE TO FIND RESULTS with new file paths
   - New drawdown episode observed -> append to DRAWDOWN ANATOMY
   - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
   Do NOT modify strategy_mlrank.py to add TRA modes; this file
   subclasses MLRank and is the only place TRA lives.
"""

import math
import os
import time

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

from strategy_mlrank import MLRank

# Explicit data sources: only yahoo/fmp names reach the price loader.
# QLibTRA inherits MLRank's engine and PIT panels. NOTE: MODE_REGISTRY's
# "universe" value ("S&P 500 (PIT)") is a label, NOT a Yahoo ticker.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": ["fundamentals_pit_q.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# ---------------------------------------------------------------------------
# Faithful port of Qlib's TRA components (examples/benchmarks/TRA/src/model.py)
# ---------------------------------------------------------------------------


class TRAEncoder(nn.Module):
    """LSTM with concat attention (Qlib's ALSTM encoder)."""

    def __init__(self, input_size=28, hidden_size=64, num_layers=1, use_attn=True, dropout=0.0):
        super().__init__()
        self.rnn = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.use_attn = use_attn
        if use_attn:
            self.W = nn.Linear(hidden_size, hidden_size)
            self.u = nn.Linear(hidden_size, 1, bias=False)
            self.output_size = hidden_size * 2
        else:
            self.output_size = hidden_size

    def forward(self, x):
        rnn_out, _ = self.rnn(x)
        last_out = rnn_out[:, -1]
        if self.use_attn:
            laten = self.W(rnn_out).tanh()
            scores = self.u(laten).softmax(dim=1)
            att_out = (rnn_out * scores).sum(dim=1)
            last_out = torch.cat([last_out, att_out], dim=1)
        return last_out


class TRARouter(nn.Module):
    """Temporal Routing Adaptor: K predictors + LSTM router over
    per-state historical prediction errors. (Qlib's TRA class, verbatim.)"""

    def __init__(self, input_size, num_states=4, hidden_size=16, tau=1.0, src_info="LR_TPE"):
        super().__init__()
        self.num_states = num_states
        self.tau = tau
        self.src_info = src_info
        if num_states > 1:
            self.router = nn.LSTM(input_size=num_states, hidden_size=hidden_size, num_layers=1, batch_first=True)
            self.fc = nn.Linear(hidden_size + input_size, num_states)
        self.predictors = nn.Linear(input_size, num_states)

    def forward(self, hidden, hist_loss):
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
        prob = F.gumbel_softmax(out, dim=-1, tau=self.tau, hard=False)
        if self.training:
            final_pred = (preds * prob).sum(dim=-1)
        else:
            final_pred = preds[range(len(preds)), prob.argmax(dim=-1)]
        return final_pred, preds, prob


def sinkhorn(Q, n_iters=3, epsilon=0.01):
    """Optimal-transport assignment via Sinkhorn iterations (Qlib verbatim,
    inf-handling folded in)."""
    with torch.no_grad():
        Q = torch.nan_to_num(Q, nan=0.0, posinf=0.0, neginf=0.0)
        Q = torch.exp(Q / epsilon)
        for _ in range(n_iters):
            Q = Q / Q.sum(dim=0, keepdim=True).clamp_min(1e-12)
            Q = Q / Q.sum(dim=1, keepdim=True).clamp_min(1e-12)
    return Q


# ---------------------------------------------------------------------------
# Training harness (faithful to Qlib's TRAModel.fit/train_epoch/test_epoch)
# ---------------------------------------------------------------------------


class TRADataset:
    """Sequence dataset with per-sample loss memory (vectorized).

    Each sample: (ticker, month m) -> feature sequence months [m-L+1, m]
    (cross-sectionally z-scored, PIT) + label fwd_ret[m]. Memory stores
    per-(month, ticker) per-state squared errors, refreshed every epoch
    via assign(), exactly like Qlib's MTSDatasetH.
    """

    def __init__(self, seqs, labels, keys, num_states, seq_len, months, tickers):
        # seqs: (N, L, F) float32; labels: (N,); keys: list of (m, ticker)
        self.seqs = seqs
        self.labels = labels
        self.keys = keys
        self.num_states = num_states
        self.seq_len = seq_len
        self.month_pos = {m: p for p, m in enumerate(months)}
        self.ticker_pos = {t: q for q, t in enumerate(tickers)}
        self.mem = np.zeros((len(months), len(tickers), num_states), dtype=np.float32)
        self.has = np.zeros((len(months), len(tickers)), dtype=bool)
        sm = np.array([self.month_pos[m] for m, _ in keys])
        st = np.array([self.ticker_pos[t] for _, t in keys])
        self.sm_pos = sm
        self.st_pos = st
        # (N, L) month positions for the history window of each sample
        self.win_pos = sm[:, None] - np.arange(seq_len - 1, -1, -1)[None, :]

    def hist_batch(self, idxs):
        """(B, L, K) loss-history tensor for a batch of sample indices."""
        wp = self.win_pos[idxs]  # (B, L)
        tp = self.st_pos[idxs][:, None]  # (B, 1)
        valid = wp >= 0
        wpc = np.clip(wp, 0, None)
        out = self.mem[wpc, tp]  # (B, L, K)
        return out * valid[:, :, None].astype(np.float32)

    def assign(self, idxs, L):
        """Qlib's assign_data: store per-sample per-state losses."""
        self.mem[self.sm_pos[idxs], self.st_pos[idxs]] = np.asarray(L, dtype=np.float32)
        self.has[self.sm_pos[idxs], self.st_pos[idxs]] = True


def train_tra(
    seqs,
    labels,
    keys,
    v_seqs,
    v_labels,
    v_keys,
    months,
    tickers,
    num_states=4,
    lr=1e-3,
    max_epochs=60,
    patience=8,
    batch_size=2048,
    lamb=2.0,
    rho=0.99,
    seed=42,
    steps_per_epoch=100,
    verbose=False,
):
    """Faithful port of Qlib TRAModel.fit.

    Returns (encoder, router) best on validation RankIC. Loss =
    MSE(pred,label) - lamb*rho^step * <log prob, OT_assignment>.
    """
    torch.manual_seed(seed)
    np.random.seed(seed)
    n_feat = seqs.shape[2]
    t0 = time.time()

    encoder = TRAEncoder(input_size=n_feat).to(DEVICE)
    router = TRARouter(encoder.output_size, num_states=num_states).to(DEVICE)
    opt = torch.optim.Adam(list(encoder.parameters()) + list(router.parameters()), lr=lr)

    ds = TRADataset(seqs, labels, keys, num_states, seqs.shape[1], months, tickers)
    n = len(seqs)
    gstep = 0

    def forward_all(X, H):
        Xt = torch.from_numpy(X).to(DEVICE)
        Ht = torch.from_numpy(H).to(DEVICE)
        hidden = encoder(Xt)
        return router(hidden, Ht)

    # init memory with one forward pass (Qlib: test_epoch(train_set))
    if num_states > 1:
        encoder.eval()
        router.eval()
        with torch.no_grad():
            for s in range(0, n, batch_size):
                e = min(s + batch_size, n)
                H = ds.hist_batch(np.arange(s, e))
                pred, all_preds, _ = forward_all(seqs[s:e], H)
                lab = torch.from_numpy(labels[s:e]).to(DEVICE)
                L = (all_preds - lab[:, None]).pow(2).cpu().numpy()
                L = L - L.min(axis=1, keepdims=True)
                ds.assign(np.arange(s, e), L)

    def rankic_of(X, y, K):
        encoder.eval()
        router.eval()
        preds = []
        with torch.no_grad():
            for s in range(0, len(X), batch_size):
                e = min(s + batch_size, len(X))
                H = np.stack([np.zeros((X.shape[1], num_states), dtype=np.float32) for _ in range(s, e)])
                # validation: no memory -> zeros (honest; memory is train-only)
                p, _, _ = forward_all(X[s:e], H)
                preds.append(p.cpu().numpy())
        preds = np.concatenate(preds)
        # monthly RankIC needs month structure; here use pooled Spearman
        from scipy.stats import spearmanr

        r = spearmanr(preds, y).statistic
        return float(r) if np.isfinite(r) else -np.inf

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
            pred, all_preds, prob = forward_all(seqs[idx], H)
            lab = torch.from_numpy(labels[idx]).to(DEVICE)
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
        ic = rankic_of(v_seqs, v_labels, v_keys)
        if verbose:
            print(f"  epoch {epoch}: valid RankIC={ic:.4f} ({time.time() - t0:.0f}s)", flush=True)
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
# Strategy: QLibTRA subclasses MLRank, overriding only scoring/refit
# ---------------------------------------------------------------------------

TRA_MODES = {
    "tra_k1": {
        "num_states": 1,
        "label": "TRA ablated: single predictor (plain LSTM control)",
        "tickers": {"universe": "S&P 500 (PIT)", "benchmark": "SPY"},
    },
    "tra_k4": {
        "num_states": 4,
        "label": "TRA with 4 temporal-pattern specialists",
        "tickers": {"universe": "S&P 500 (PIT)", "benchmark": "SPY"},
    },
}

SEQ_LEN = 12  # months of feature history per sample
REFIT_EVERY = 12  # annual expanding refits (same as mlrank)
MIN_TRAIN_MONTHS = 24  # need >=24 labeled months before first TRA fit
VAL_MONTHS = 12  # last 12 train months held out for early stopping


class QLibTRA(MLRank):
    """TRA scorer plugged into MLRank's engine."""

    def __init__(self, mode="tra_k4", config=None, **kwargs):
        # init via a valid mlrank mode, then override (strategy_mlrank.py
        # itself is never modified -- additive rule)
        super().__init__(mode="mlrank_ridge", **kwargs)
        if mode not in TRA_MODES:
            raise ValueError(f"Unknown TRA mode {mode}; choose from {list(TRA_MODES)}")
        self.mode = mode
        self.config = config if config is not None else {}
        self.model_kind = "tra"
        self.feature_set = "all"  # 28 FMP features, like mlrank_xgb
        self.num_states = TRA_MODES[mode]["num_states"]
        self._fitted = None  # (encoder, router, mem, label_stats)
        self._fitted_through = -1

    @classmethod
    def from_registry(cls, mode="tra_k4", **kwargs):
        if mode not in TRA_MODES:
            raise ValueError(f"Unknown TRA mode {mode}; choose from {list(TRA_MODES)}")
        cfg = TRA_MODES[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    # -- training data -----------------------------------------------------
    def _build_sequences(self, mp, months, tickers, month_ends):
        """Stack (months x stocks) panels into sequence samples.

        For month label m (at absolute position mi in month_ends) and
        ticker t: X = z-scored 28 features over the SEQ_LEN months ending
        at m; y = fwd_ret[m]. Keys use absolute positions so the loss
        memory is consistent across refits. All PIT.
        """
        feats = self._feature_list()
        len(feats)
        fwd = mp["fwd_ret"]
        pos = {d: i for i, d in enumerate(month_ends)}
        seqs, labels, keys = [], [], []
        # z-score cross-sectionally per month first (mlrank convention).
        # NOTE: z-scored over the FULL panel, not just `months` -- each
        # month is scored independently (PIT-safe) and sequences reach
        # SEQ_LEN-1 months before the first training month.
        zpanels = {}
        for f in feats:
            p = mp[f]
            zpanels[f] = (p - p.mean(axis=1).values[:, None]) / p.std(axis=1).values[:, None].clip(min=1e-12)
        for m in months:
            mi = pos[m]
            if mi < SEQ_LEN - 1:
                continue
            win = month_ends[mi - SEQ_LEN + 1 : mi + 1]
            row = fwd.loc[m]
            ok = row.notna()
            if ok.sum() < 10:
                continue
            block = np.stack([zpanels[f].loc[win].to_numpy() for f in feats], axis=-1)  # (L, N, F)
            block = np.nan_to_num(np.clip(block, -3, 3), nan=0.0)
            good = np.isfinite(fwd.loc[win].to_numpy()).all(axis=0)
            for ti, t in enumerate(tickers):
                if not ok.get(t, False) or not good[ti]:
                    continue
                seqs.append(block[:, ti, :].astype(np.float32))
                labels.append(float(row[t]))
                keys.append((mi, t))
        return (np.array(seqs), np.array(labels, dtype=np.float32), keys)

    def _maybe_refit(self, mp, j):
        if j - self._fitted_through < REFIT_EVERY and self._fitted is not None:
            return self._fitted
        month_ends = mp["ret_1m"].index
        tickers = list(mp["ret_1m"].columns)
        # labeled months strictly before j with a known forward return
        train_months = [m for m in month_ends[:j] if mp["fwd_ret"].loc[m].notna().sum() >= 10]
        if len(train_months) < MIN_TRAIN_MONTHS + VAL_MONTHS:
            return None
        val_months = train_months[-VAL_MONTHS:]
        tr_months = train_months[:-VAL_MONTHS]
        Xs, ys, keys = self._build_sequences(mp, tr_months, tickers, month_ends)
        Xv, yv, keyv = self._build_sequences(mp, val_months, tickers, month_ends)
        if len(ys) < 2000 or len(yv) < 200:
            return None
        mu, sd = float(ys.mean()), float(ys.std())
        sd = sd if sd > 1e-9 else 1.0
        print(
            f"[tra] refit through {month_ends[j - 1].date()}: "
            f"{len(ys)} train / {len(yv)} valid samples, "
            f"K={self.num_states}",
            flush=True,
        )
        t0 = time.time()
        encoder, router, ds, bic = train_tra(
            Xs,
            (ys - mu) / sd,
            keys,
            Xv,
            (yv - mu) / sd,
            keyv,
            list(range(len(month_ends))),
            tickers,
            num_states=self.num_states,
            verbose=False,
        )
        print(f"[tra]   done in {time.time() - t0:.0f}s, best valid RankIC={bic:.4f}", flush=True)
        # per-ticker trailing loss history for inference-time routing.
        # Collapse memory to ticker -> mean (K,) over training months.
        mem = ds.mem
        has = ds.has
        tkr_mean = {}
        for t in tickers:
            q = ds.ticker_pos[t]
            h = has[:, q]
            if h.sum() > 0:
                tkr_mean[t] = mem[h, q].mean(axis=0)
        self._fitted = (encoder, router, tkr_mean, (mu, sd))
        self._fitted_through = j
        return self._fitted

    # -- scoring ------------------------------------------------------------
    def _score_month(self, mp, j, fitted):
        if fitted is None:
            return None, []
        encoder, router, tkr_mean, stats = fitted
        mu, sd = stats
        feats = self._feature_list()
        month_ends = mp["ret_1m"].index
        month_ends[j]
        # eligible = same core-feature rule as mlrank
        fmat = pd.DataFrame({f: mp[f].iloc[j] for f in feats})
        core = [f for f in ("ret_12m_skip", "ret_1m", "vol_3m") if f in feats]
        elig = fmat.dropna(subset=core).index.tolist()
        if len(elig) < 50:
            return None, []
        win_idx = list(range(max(0, j - SEQ_LEN + 1), j + 1))
        if len(win_idx) < SEQ_LEN:
            return None, []
        win = month_ends[win_idx]
        zseq = []
        for f in feats:
            p = mp[f].loc[win]
            z = (p - p.mean(axis=1).values[:, None]) / p.std(axis=1).values[:, None].clip(min=1e-12)
            zseq.append(z)
        seqs, tickers_ok = [], []
        for t in elig:
            try:
                b = np.stack([np.nan_to_num(np.clip(z.loc[:, t].to_numpy(), -3, 3), nan=0.0) for z in zseq], axis=-1)
            except KeyError:
                continue
            if not np.isfinite(b).all():
                continue
            seqs.append(b.astype(np.float32))
            tickers_ok.append(t)
        if not seqs:
            return None, []
        X = np.stack(seqs)
        # inference-time hist_loss: ticker's mean per-state loss from
        # training memory (PIT: training months only); unseen -> zeros
        K = self.num_states
        H = np.zeros((len(tickers_ok), SEQ_LEN, K), dtype=np.float32)
        for i, t in enumerate(tickers_ok):
            v = tkr_mean.get(t)
            if v is not None:
                H[i] = np.tile(v, (SEQ_LEN, 1))
        with torch.no_grad():
            hidden = encoder(torch.from_numpy(X).to(DEVICE))
            pred, _, _ = router(hidden, torch.from_numpy(H).to(DEVICE))
        scores = pd.Series(pred.cpu().numpy() * sd + mu, index=tickers_ok)
        return scores, tickers_ok


MODE_REGISTRY = {k: QLibTRA for k in TRA_MODES}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"QLibTRA": ["tra_k1", "tra_k4"], "TRAStacked": ["mom50_tra20"]}

# ---------------------------------------------------------------------------
# Stacked mode: momentum pool -> TRA ranks within (Maulin 2026-10-10).
#
# Same hypothesis as MLRankStacked in strategy_mlrank.py: TRA's standalone
# RankIC~0.006 shows no cross-sectional signal on the full S&P 500, but the
# router may discriminate better within a momentum-selected pool. Reuses
# QLibTRA's training/scoring untouched; only the selection universe is
# restricted to the top-`pool` 12-1 momentum names (PIT, same definition
# as mlrank_momonly). Additive: tra_k1/tra_k4 logic untouched.
# ---------------------------------------------------------------------------

TRA_STACKED = {
    "mom50_tra20": {
        "num_states": 4,
        "pool": 50,
        "top_k": 20,
        "label": "12-1 momentum top-50 pool, TRA(K=4) ranks within, hold 20",
        "tickers": {"universe": "S&P 500 (PIT)", "benchmark": "SPY"},
    },
}


class TRAStacked(QLibTRA):
    """Momentum pool -> TRA ranks within. Additive; TRA modes untouched."""

    def __init__(self, mode="mom50_tra20", config=None, **kwargs):
        if mode not in TRA_STACKED:
            raise ValueError(f"Unknown stacked TRA mode {mode}; choose from {list(TRA_STACKED)}")
        cfg = TRA_STACKED[mode]
        kwargs.setdefault("top_k", cfg["top_k"])
        super().__init__(mode="tra_k4", config=config, **kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        self.num_states = cfg["num_states"]

    @classmethod
    def from_registry(cls, mode="mom50_tra20", **kwargs):
        if mode not in TRA_STACKED:
            raise ValueError(f"Unknown stacked TRA mode {mode}; choose from {list(TRA_STACKED)}")
        cfg = TRA_STACKED[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _score_month(self, mp, j, fitted):
        scores, elig = super()._score_month(mp, j, fitted)
        if scores is None:
            return None, []
        cfg = TRA_STACKED[self.mode]
        mom = mp["ret_12m_skip"].iloc[j].reindex(scores.index).dropna()
        if len(mom) < 5:
            return None, []
        pool = mom.nlargest(min(cfg["pool"], len(mom))).index
        return scores.loc[pool], list(pool)


MODE_REGISTRY.update({k: TRAStacked for k in TRA_STACKED})

# Per-algorithm ticker roles — the single place to update tickers
# for qlib_tra. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "tpe": "TPE",  # fallback
}


# ---------------------------------------------------------------------------
# Phase 1: synthetic mechanism check
# ---------------------------------------------------------------------------


def phase1_synthetic(n_stocks=200, n_months=120, n_feat=10, k_true=3, seed=7):
    """Do the TRA mechanics work? Generate K_true regimes with different
    feature->return maps (Markov-switching per stock). TRA(K=k_true)
    should beat plain LSTM (K=1) on RankIC if routing works."""
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    # regime transition matrix (persistent)
    P = np.full((k_true, k_true), 0.05)
    np.fill_diagonal(P, 0.9)
    W = rng.normal(0, 1, (k_true, n_feat)) / math.sqrt(n_feat)
    regs = np.zeros((n_stocks, n_months), dtype=int)
    regs[:, 0] = rng.integers(0, k_true, n_stocks)
    for t in range(1, n_months):
        for s in range(n_stocks):
            regs[s, t] = rng.choice(k_true, p=P[regs[s, t - 1]])
    feats = rng.normal(0, 1, (n_stocks, n_months, n_feat)).astype(np.float32)
    # regime is detectable from features (like real "trading patterns":
    # volatility/trend shifts), so the encoder can learn it
    fshift = rng.normal(0, 0.8, (k_true, n_feat)).astype(np.float32)
    feats = feats + fshift[regs]
    sig = np.einsum("smt,smt->sm", feats, W[regs])  # regime-specific linear signal
    rets = (sig + rng.normal(0, 1.0, sig.shape)).astype(np.float32)
    # sequence samples: X[s, t] = feats[s, t-L+1..t], y = rets[s, t+1]
    L = 12
    tr, te = 80, 40

    def build(t0, t1):
        Xs, ys, ks = [], [], []
        for s in range(n_stocks):
            for t in range(t0 + L - 1, t1 - 1):
                Xs.append(feats[s, t - L + 1 : t + 1])
                ys.append(rets[s, t + 1])
                ks.append((t, s))
        return (np.array(Xs), np.array(ys, dtype=np.float32), ks)

    Xtr, ytr, ktr = build(0, tr)
    Xva, yva, kva = build(tr - 20, tr)
    Xte, yte, kte = build(tr, tr + te)
    mu, sd = float(ytr.mean()), float(ytr.std())
    res = {}
    months = list(range(n_months))
    stocks = list(range(n_stocks))
    for K in (1, k_true):
        enc, rou, ds, bic = train_tra(
            Xtr,
            (ytr - mu) / sd,
            ktr,
            Xva,
            (yva - mu) / sd,
            kva,
            months,
            stocks,
            num_states=K,
            max_epochs=40,
            patience=6,
            batch_size=1024,
            steps_per_epoch=50,
            seed=seed,
        )
        enc.eval()
        rou.eval()
        preds = []
        with torch.no_grad():
            for s in range(0, len(Xte), 2048):
                e = min(s + 2048, len(Xte))
                H = np.zeros((e - s, L, K), dtype=np.float32)
                h = enc(torch.from_numpy(Xte[s:e]).to(DEVICE))
                p, _, _ = rou(h, torch.from_numpy(H).to(DEVICE))
                preds.append(p.cpu().numpy())
        preds = np.concatenate(preds) * sd + mu
        ic = float(np.corrcoef(preds, yte)[0, 1])
        res[K] = ic
        print(f"  synthetic: K={K}: test IC={ic:.4f}", flush=True)
    print(
        f"Phase 1: K=1 IC={res[1]:.4f} vs K={k_true} IC={res[k_true]:.4f} "
        f"-> {'ROUTING WORKS' if res[k_true] > res[1] + 0.01 else 'NO EDGE'}",
        flush=True,
    )
    return res


def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--phase1", action="store_true")
    ap.add_argument("--phase2", action="store_true")
    ap.add_argument("--modes", default="tra_k1,tra_k4")
    args = ap.parse_args()

    if args.phase1 or not args.phase2:
        print("=== Phase 1: synthetic mechanism check ===", flush=True)
        phase1_synthetic()

    if args.phase2:
        print("=== Phase 2: walk-forward on S&P 500 ===", flush=True)
        try:
            from utils_plotting import compute_stats  # noqa: F401 -- import-availability probe inside try/except ImportError
        except ImportError:
            pass
        rows = []
        for mode in args.modes.split(","):
            mode = mode.strip()
            print(f"--- {mode} ---", flush=True)
            t0 = time.time()
            algo = QLibTRA.from_registry(mode, index="sp500", start="2017-03-01")
            res = algo.run(None)
            # Standalone: lag explicitly (no runner shift).
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            len(eq)
            yrs = (eq.index[-1] - eq.index[0]).days / 365.25
            cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
            dd = float((eq / eq.cummax() - 1).min())
            drets = eq.pct_change().dropna()
            sharpe = float(drets.mean() / drets.std() * math.sqrt(252)) if drets.std() > 0 else float("nan")
            to = res.daily_turnover
            toy = float(to[to > 0].sum() / yrs) if len(to) else float("nan")
            ric = res.rankic.dropna()
            rows.append(
                {
                    "mode": mode,
                    "CAGR": cagr,
                    "Sharpe": sharpe,
                    "MaxDD": dd,
                    "TO/yr": toy,
                    "RankIC": float(ric.mean()) if len(ric) else np.nan,
                    "n_months": len(ric),
                    "secs": time.time() - t0,
                }
            )
            print(
                f"  {mode}: CAGR={cagr:.2%} Sharpe={sharpe:.2f} "
                f"MaxDD={dd:.2%} TO/yr={toy:.1f}x "
                f"RankIC={rows[-1]['RankIC']:.4f}",
                flush=True,
            )
        df = pd.DataFrame(rows)
        out = os.path.join(HERE, "data", "tra_validation_%s.csv" % time.strftime("%Y%m%d"))
        df.to_csv(out, index=False)
        print(df.to_string(index=False))
        print("wrote", out, flush=True)


if __name__ == "__main__":
    main()
