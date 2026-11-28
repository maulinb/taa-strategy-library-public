#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Relief-Gated QQQ-DIA Rotation (RGRR).

SOURCE:
  - Paper: Zheli Xiong (2026), "Relief-Gated Relative Rotation for
    QQQ-DIA Allocation: Globally Screened Relative States, Fixed Position
    Mapping, Incremental Interaction Admission, and Walk-Forward
    Validation", arXiv:2607.06117v1 [q-fin.PM], 7 Jul 2026.
    URL: https://arxiv.org/abs/2607.06117 (open access; full text read
    via the arXiv HTML version).
  - Replication status: VERIFIED signal stack. The paper publishes the
    complete admitted signal list (Table 10: 1 main effect + 9 second-order
    interactions with HAC t-stats and orientations; Table 12: 2 retained
    third-order interactions), the fixed position mapping
    (M=0.50, tau=0.75, eta=0.05), the score construction
    (S = lm*S^main + l2*S^ix2 + l3*S^ix3, expanding-standardized group
    scores, lambda grid {0.25,0.50,0.75,1.00}), and the walk-forward
    protocol (756-trading-day training, 63-day test blocks, re-select
    ONLY the lambdas per block with a turnover penalty above 300%
    annualized; 10 bps one-way cost with TO_t = 2|w_t - w_{t-1}|; Sharpe
    on raw daily returns). All of these are implemented here as stated.
  - Deviations / assumptions (all documented, all causal):
    (a) The VIX-percentile lookback is not stated in the paper
        ("expanding-standardized VIX percentile"); we use a 756-day
        rolling percentile, the same choice as the author's companion
        cash-overlay paper (arXiv:2606.09025v2), whose code pattern this
        file follows.
    (b) The selection objective's turnover-penalty coefficient is not
        specified ("training performance ... includes a turnover penalty
        above 300% annualized turnover"); we use
        score = train_Sharpe - 1.0 * max(0, train_turnover - 3.0),
        evaluated net of the 10bp cost on the training window.
    (c) Data: yfinance adjusted closes (QQQ/DIA/SPY/HYG/SHY, ^VIX, ^TNX)
        instead of the paper's local Moomoo data. HYG starts 2007-04-11
        here, so the first valid walk-forward OOS block is ~2011
        (paper: 2008 start on data from 2006-06-22).
    (d) Expanding z-scores use a position-based 252-observation warmup
        (valid from the 252nd observation; mean/std over available
        values). This reproduces the paper's timeline, where nested
        standardizations do not compound warmups. The first walk-forward
        training window additionally starts 252 trading days after the
        first valid group score, so the expanding score standardization
        has the paper's own 252-day warmup of valid observations.
    (e) The library runner backtests GROSS of the paper's 10bp one-way
        cost (repo convention, same as strategy_cashoverlay.py); the
        validation CSV also reports NET-of-cost figures computed with
        the paper's TO convention for direct comparison.
    (f) Daily strategy (the paper is intrinsically daily: 21/63/126-day
        horizons, 756-day training, 63-day test blocks). Follows the
        strategy_cashoverlay.py precedent: run() delegates to
        run_daily_direct(); B is Convention-A (weights decided at close
        t; the runner applies the one-day execution lag). The paper's
        eq. 19 one-day lag (w_t = 0.95 w_{t-1} + 0.05 w~_{t-1}) is
        reproduced exactly as B[t] = 0.95*B[t-1] + 0.05*w~_t.
  - Validation: run `python3 strategy_reliefgate.py`; per-mode CSV at
    data/reliefgate_validation_*.csv (gitignored, regenerable). Compares
    our walk-forward path against the paper's 2018 OOS window
    (18.33% CAGR / 0.94 Sharpe / -29.41% MaxDD, net of costs).

ALGORITHM INTUITION:
  QQQ (growth/tech) leads DIA (Dow/value) in tech-led expansions, but
  after a large QQQ-DIA relative advance there are windows where QQQ
  stalls and DIA catches up. A naive "fade QQQ after it leads" rule
  failed the paper's research process. What survived is conditional:
  relative-reversal states matter only when confirmed by macro relief -
  falling long rates (the sole admitted main effect), easing volatility,
  improving credit appetite, or broad-market drawdown. Nine second-order
  and two third-order interactions encode these gates (e.g.
  rel_reversal * rate_relief, rel_reversal * high_vix,
  rel_mom126 * rel_reversal * rate_relief). The oriented score is mapped
  through 0.5 + 0.5*tanh(Z(S)/0.75) into a continuous QQQ weight in
  [0,1] (residual to DIA), then smoothed (eta=0.05/day). Walk-forward
  re-selection moves only the three group lambdas on trailing 756-day
  evidence; the economic vocabulary never changes inside the OOS loop.

WHEN IT WORKS:
  Style-rotation and rate-shock regimes where QQQ's leadership breaks.
  Our walk-forward confirms the paper's qualitative pattern: from
  2018-06-28, reliefgate (net of 10bp costs) earns 16.68% CAGR /
  0.84 Sharpe / -30.6% MaxDD vs 100% QQQ 19.93% / 0.83 / -35.1% and
  50/50 16.11% / 0.80 / -32.2% - higher Sharpe and lower drawdown than
  QQQ, beating 50/50 on all three. Turnover 331% annualized and avg
  QQQ weight 46% also land near the paper's 354-506% / ~49%.
  [observed; paper's 2022 window is its strongest showcase]

WHEN IT DOESN'T:
  Strong QQQ-led bull markets: the rule trails 100% QQQ on CAGR
  (our 2018+ window: -3.3pp; full walk-forward 15.62% vs 19.00% for
  QQQ) because it refuses full QQQ exposure through the strongest
  rebounds - the paper's own negative result against overstating the
  timing claim. High turnover (331% in our run) makes the 10bp cost
  assumption load-bearing; real-world slippage/taxes would erode the
  thin Sharpe edge (our 0.84 vs QQQ 0.83 is much thinner than the
  paper's 0.94 vs 0.89). [observed]

PAPER-UNIQUE ITEMS:
  - Globally screened, then FROZEN signal universe: HAC-screened main /
    interaction effects (|t|>=2.0, 0.95 correlation de-dup) are admitted
    once; the rolling OOS loop re-selects only the three group lambdas
    from {0.25,0.50,0.75,1.00} - never the signals or the mapping.
  - Incremental third-order admission: a third-order term must improve
    rolling OOS Sharpe vs the main+ix2 base AND be positive in >=2 of 3
    screen windows AND survive economic-family de-dup (max 5 terms);
    only 2 of 26 screened terms survived.
  - Fixed parametric weight map (Brandt-Santa-Clara-Valkanov spirit):
    0.5 + 0.5*tanh(Z(S)/0.75), one-day-lagged and eta=0.05-smoothed;
    M/tau/eta are strategy attributes, not re-estimated per block.
  - Turnover-penalized selector: training objective penalizes annualized
    turnover above 300%.
  - Cost convention: 10bps one-way on TO_t = 2|w_t - w_{t-1}| (the factor
    of two = selling one sleeve to buy the other); Sharpe on raw (not
    excess) daily returns.

DRAWDOWN ANATOMY (observed):
  Walk-forward 2011-05-16 -> 2026-10-13, net of the paper's 10bp one-way
  cost (MaxDD -30.59% vs -35.12% for 100% QQQ, -32.23% for 50/50):
  1. COVID crash: peak 2020-02-19 -> trough 2020-03-23 (-30.6%) ->
     recovered 2020-07-14. Avg QQQ weight 52% through the episode: the
     rule sat near-neutral into the vertical crash (both sleeves fell;
     the rate/vix relief gates need confirmation that a one-month
     freefall does not give), then rode the rebound at ~50% QQQ.
     Mechanism: relief-gating is a regime filter, not a crash brake.
  2. 2022 rate shock: peak 2022-01-03 -> trough 2022-09-30 (-23.9%) ->
     recovered 2023-07-13. Avg QQQ weight 36%: rate_relief stayed
     negative (yields rising) so the score kept QQQ underweight - the
     paper's showcase window working as designed.
  3. 2018-Q4: peak 2018-10-03 -> trough 2018-12-24 (-20.0%) ->
     recovered 2019-04-01. Avg QQQ weight 62%: the relief score favored
     QQQ into the selloff (early rate relief + shallow relative
     drawdown read as rebound setup), a whipsaw - overweight growth
     into the December leg down.
  Lesson: the gates cut QQQ exposure in grinding rate-driven rotations
  (2022) but not in vertical panics (2020), and can mistime the first
  leg of a drawdown when relief signals trigger early (2018).
  [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "reliefgate";
    parent batches this file - do not edit here)
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/reliefgate_validation_*.csv (written by
    __main__; gitignored, regenerate with `python3 strategy_reliefgate.py`)
  - Inputs cache: data/reliefgate_inputs.csv (via
    data/pull_reliefgate.py, registered in data/ensure_cache.py)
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

import os

import numpy as np
import pandas as pd
from scipy.signal import lfilter, lfilter_zi

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DIA", "HYG", "QQQ", "SHY", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["reliefgate_inputs.csv", "reliefgate_validation_20261013.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# ---- Paper parameters (fixed strategy attributes; NOT re-selected) ----
WARMUP = 252  # expanding z-score warmup (trading days)
VIX_PCTL_WIN = 756  # VIX percentile lookback (assumption; see SOURCE (a))
M_TILT = 0.50  # max tilt: QQQ weight in [0, 1]
TAU = 0.75  # tanh score scale
ETA = 0.05  # smoothing speed (per day)
# ---- Walk-forward protocol ----
TRAIN_DAYS = 756  # rolling training window
TEST_DAYS = 63  # test block
LAMBDA_GRID = (0.25, 0.50, 0.75, 1.00)
TURNOVER_CAP = 3.00  # annualized turnover above which the selector penalizes
TURNOVER_PENALTY = 1.0  # Sharpe points per 100% excess turnover (assumption (b))
COST = 0.0010  # 10 bps one-way

# ---- Admitted signal stack (paper Tables 10 & 12; orientation = sign of
# ---- the global HAC regression coefficient) ----
MAIN = [("rate_relief", +1)]
IX2 = [  # (state_a, state_b, orientation)
    ("vix_relief", "credit_stress", -1),
    ("rel_mom126", "credit_relief", -1),
    ("rate_relief", "low_vix", -1),
    ("rate_relief", "credit_relief", -1),
    ("rel_reversal", "high_vix", -1),
    ("rate_relief", "spy_drawdown", +1),
    ("rel_reversal", "rate_relief", +1),
    ("credit_relief", "credit_stress", -1),
    ("rel_reversal", "credit_relief", +1),
]
IX3 = [  # (state_a, state_b, state_c, orientation)
    ("rel_mom126", "rel_reversal", "rate_relief", +1),
    ("rel_reversal", "rate_relief", "spy_drawdown", +1),
]

TICKERS = {
    "qqq": "QQQ",
    "dia": "DIA",
    "market": "SPY",  # market proxy (drawdown signal)
    "vol": "VIX",  # volatility level / relief signals
    "yield": "TNX",  # 10y yield (rate-relief signal)
    "credit": "HYG",  # credit leg of the credit-relief signal
    "cash": "SHY",  # cash leg of the credit-relief signal
}


def ez(x: pd.Series, warmup: int = WARMUP) -> pd.Series:
    """Expanding z-score, causal at each date.

    Position-based warmup (assumption (d)): valid from the 252nd
    observation onward; mean/std computed over available (non-NaN)
    values so nested standardizations do not compound warmups, matching
    the paper's timeline (train starts ~528 trading days after data
    start). No inner lag: B[t] decided at close t uses data through t;
    the paper's one-day execution lag is reproduced by the B recursion.
    """
    x = pd.Series(x)
    mu = x.expanding(min_periods=1).mean()
    sd = x.expanding(min_periods=1).std()
    z = (x - mu) / sd
    z.iloc[:warmup] = np.nan
    return z


def _vix_pctl(vix: pd.Series, window: int = VIX_PCTL_WIN) -> pd.Series:
    s = vix.dropna()
    r = s.rolling(window, min_periods=window).apply(lambda w: pd.Series(w).rank(pct=True).iloc[-1], raw=False)
    return r.reindex(vix.index)


def _load_inputs() -> pd.DataFrame:
    from data.ensure_cache import ensure_cache

    path = ensure_cache("reliefgate_inputs.csv")
    px = pd.read_csv(path, index_col=0, parse_dates=True).astype(float)
    return px.sort_index()


RELIEFGATE_MODE_REGISTRY = {
    "reliefgate": {
        "tickers": TICKERS,
        "label": "Relief-Gated Relative Rotation (full 1+9+2 signal stack)",
        "citation": (
            "Xiong (2026), arXiv:2607.06117. Walk-forward "
            "lambda re-selection on the frozen signal universe; "
            "fixed mapping M=0.50/tau=0.75/eta=0.05."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ReliefGate": ["reliefgate"]}


class ReliefGate(Algo):
    """Relief-gated continuous QQQ vs DIA rotation (Xiong 2026, RGRR)."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ReliefGate":
        key = mode.lower()
        if key not in RELIEFGATE_MODE_REGISTRY:
            raise ValueError(f"Unknown ReliefGate mode: {key}")
        cfg = RELIEFGATE_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return ReliefGate(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="reliefgate", **kwargs):
        # HYG (2007) + 252d warmup + 756d training before first OOS.
        super().__init__(min_history_months=48, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.qqq = self.tickers["qqq"]
        self.dia = self.tickers["dia"]
        self.market = self.tickers["market"]
        self.vol = self.tickers["vol"]
        self.tnx = self.tickers["yield"]
        self.credit = self.tickers["credit"]
        self.cash = self.tickers["cash"]
        self.investable = [self.qqq, self.dia]

    # ---------------- signals ----------------
    def _raw_states(self, px: pd.DataFrame) -> dict:
        qqq, dia, spy = px[self.qqq], px[self.dia], px[self.market]
        vix, tnx = px[self.vol], px[self.tnx]
        hyg, shy = px[self.credit], px[self.cash]
        ratio = qqq / dia
        return {
            "rel_mom126": ez(ratio.pct_change(126)),
            "rel_reversal": ez(1.0 - ratio / ratio.cummax()),
            "rate_relief": ez(-tnx.diff(21)),
            "spy_drawdown": ez(1.0 - spy / spy.cummax()),
            "high_vix": ez(_vix_pctl(vix)),
            "vix_relief": ez(-vix.diff(21)),
            "credit_relief": ez(hyg.pct_change(21) - shy.pct_change(21)),
        }

    def _group_scores(self, px: pd.DataFrame):
        st = self._raw_states(px)
        st["low_vix"] = -st["high_vix"]
        st["credit_stress"] = -st["credit_relief"]

        def ix2(a, b, o):
            return o * ez(st[a] * st[b])

        def ix3(a, b, c, o):
            return o * ez(st[a] * st[b] * st[c])

        main = pd.concat([o * st[name] for name, o in MAIN], axis=1)
        # skipna=False: a group score is valid only when EVERY admitted
        # signal in the group is valid (paper: mean over the admitted set).
        s_main = ez(main.mean(axis=1, skipna=False))
        s_ix2 = ez(pd.concat([ix2(a, b, o) for a, b, o in IX2], axis=1).mean(axis=1, skipna=False))
        s_ix3 = ez(pd.concat([ix3(a, b, c, o) for a, b, c, o in IX3], axis=1).mean(axis=1, skipna=False))
        return s_main, s_ix2, s_ix3

    def _walk_forward_weights(self, px: pd.DataFrame) -> pd.DataFrame:
        """Walk-forward lambda selection + continuous Convention-A weight
        path. B[t] = weight decided at close t (runner shifts for
        execution); B[t] = 0.95*B[t-1] + 0.05*w~_t reproduces the paper's
        eq. 19 one-day lag exactly."""
        s_main, s_ix2, s_ix3 = self._group_scores(px)
        ok = s_main.notna() & s_ix2.notna() & s_ix3.notna()
        if not ok.any():
            raise RuntimeError("ReliefGate: no valid group scores.")
        ok.index[ok][0]

        rQ = px[self.qqq].pct_change()
        rD = px[self.dia].pct_change()

        # Precompute the expanding-Z score and raw target weight for every
        # lambda combo over the full history (causal: expanding through t).
        combos = [(lm, l2, l3) for lm in LAMBDA_GRID for l2 in LAMBDA_GRID for l3 in LAMBDA_GRID]
        z_full, wt_full = {}, {}
        for combo in combos:
            lm, l2, l3 = combo
            S = lm * s_main + l2 * s_ix2 + l3 * s_ix3
            Z = ez(S)
            z_full[combo] = Z
            wt_full[combo] = 0.5 + M_TILT * np.tanh(Z / TAU)

        b_f, a_f = [ETA], [1.0, -(1.0 - ETA)]
        zi0 = lfilter_zi(b_f, a_f) * 0.5  # training backtests start neutral

        idx = px.index
        # First test block needs a full training window of valid Z, and the
        # expanding score standardization gets the paper's own 252-day
        # warmup of *valid* observations before the first training window.
        z_ok = z_full[combos[0]].notna()
        z_first = z_ok.index[z_ok][0]
        start_pos = idx.get_loc(z_first) + WARMUP + TRAIN_DAYS
        n = len(idx)
        Bq = pd.Series(np.nan, index=idx, dtype=float)
        last_b = 0.5
        n_blocks = 0

        rq = rQ.values
        rd = rD.values

        for bstart in range(start_pos, n, TEST_DAYS):
            bend = min(bstart + TEST_DAYS, n)
            train = slice(bstart - TRAIN_DAYS, bstart)
            # ---- select lambdas on the training window ----
            best, best_score = combos[0], -np.inf
            for combo in combos:
                Ztr = z_full[combo].values[train]
                if not np.all(np.isfinite(Ztr)):
                    continue
                wtilde = 0.5 + M_TILT * np.tanh(Ztr / TAU)
                Btr, _ = lfilter(b_f, a_f, wtilde, zi=zi0)
                Bprev = np.concatenate([[0.5], Btr[:-1]])
                rex = Bprev[1:] * rq[train][1:] + (1 - Bprev[1:]) * rd[train][1:]
                to = 2.0 * np.abs(np.diff(Bprev))
                rnet = rex[1:] - COST * to[1:]
                if rnet.std() == 0 or not np.all(np.isfinite(rnet)):
                    continue
                sharpe = rnet.mean() / rnet.std() * np.sqrt(252)
                turn = to[1:].mean() * 252
                score = sharpe - TURNOVER_PENALTY * max(0.0, turn - TURNOVER_CAP)
                if score > best_score:
                    best, best_score = combo, score
            # ---- extend the continuous weight path over the test block --
            seg = slice(max(bstart - 126, 0), bend)
            wseg = wt_full[best].values[seg]
            if not np.all(np.isfinite(wseg)):
                # Should not happen (train-valid Z implies seg-valid Z),
                # but never emit NaN weights: hold last weight.
                Bq.iloc[bstart:bend] = last_b
                continue
            zi = lfilter_zi(b_f, a_f) * last_b
            Bseg, _ = lfilter(b_f, a_f, wseg, zi=zi)
            nb = bend - bstart
            Bq.iloc[bstart:bend] = Bseg[-nb:]
            last_b = float(Bseg[-1])
            n_blocks += 1

        self._n_blocks = n_blocks
        B = pd.DataFrame({self.qqq: Bq, self.dia: 1.0 - Bq}, index=idx)
        B = B.dropna()
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else _load_inputs()
        B = self._walk_forward_weights(px)
        if len(B) == 0:
            raise RuntimeError("ReliefGate: no valid weights (check data).")
        X_d = px[self.investable].pct_change(fill_method=None).add(1.0)
        X_d = X_d.fillna(1.0)
        # Convention A: B[t] = weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag.
        B_d = B
        X_d = X_d.loc[B_d.index]
        res = AlgoResult(X_d, B_d[self.investable], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    algo = ReliefGate.from_registry("reliefgate")
    res = algo.run(None)
    B = res.B
    X = res.X
    Bq = B[algo.qqq]

    # Runner convention: B[t] decided at close t -> executed at t+1.
    rex = (B.shift(1) * (X - 1)).sum(axis=1).dropna()
    TO = 2.0 * (Bq.shift(1) - Bq.shift(2)).abs()
    rnet = (rex - COST * TO).dropna()
    eq_gross = (1 + rex).cumprod()
    eq_net = (1 + rnet).cumprod()

    # Baselines on the same window.
    rq = X[algo.qqq] - 1.0
    rd = X[algo.dia] - 1.0
    eq_qqq = (1 + rq.loc[rex.index]).cumprod()
    eq_5050 = (1 + 0.5 * (rq + rd).loc[rex.index]).cumprod()

    print(f"walk-forward blocks: {algo._n_blocks}")
    print(f"window: {rex.index[0].date()} -> {rex.index[-1].date()}")
    turn_ann = TO.dropna().mean() * 252
    print(f"annualized turnover: {turn_ann:.1%}, avg QQQ: {Bq.mean():.1%}")
    rows = []
    for name, eq in [
        ("reliefgate_gross", eq_gross),
        ("reliefgate_net10bp", eq_net),
        ("100pct_QQQ", eq_qqq),
        ("50_50", eq_5050),
    ]:
        st = compute_stats(eq)
        rows.append(
            {
                "mode": name,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "CAGR": round(float(st["CAGR"]), 4),
                "Sharpe": round(float(st["Sharpe"]), 3),
                "MaxDD": round(float(st["MaxDD"]), 4),
            }
        )
        print(f"{name:18s} CAGR {st['CAGR']:.2%} Sharpe {st['Sharpe']:.2f} MaxDD {st['MaxDD']:.2%}", flush=True)
    # Paper's headline window for direct comparison.
    print("--- from 2018-06-28 (paper headline window) ---")
    for name, eq in [
        ("reliefgate_net10bp", eq_net),
        ("reliefgate_gross", eq_gross),
        ("100pct_QQQ", eq_qqq),
        ("50_50", eq_5050),
    ]:
        sub = eq.loc[eq.index >= "2018-06-28"]
        if len(sub) > 252:
            st = compute_stats(sub)
            print(f"{name:18s} CAGR {st['CAGR']:.2%} Sharpe {st['Sharpe']:.2f} MaxDD {st['MaxDD']:.2%}", flush=True)
            rows.append(
                {
                    "mode": name + "_from2018",
                    "start": str(sub.index[0].date()),
                    "end": str(sub.index[-1].date()),
                    "CAGR": round(float(st["CAGR"]), 4),
                    "Sharpe": round(float(st["Sharpe"]), 3),
                    "MaxDD": round(float(st["MaxDD"]), 4),
                }
            )
    out = pd.DataFrame(rows)
    path = os.path.join(DATA, "reliefgate_validation_20261013.csv")
    out.to_csv(path, index=False)
    print("wrote", path)


if __name__ == "__main__":
    main()
