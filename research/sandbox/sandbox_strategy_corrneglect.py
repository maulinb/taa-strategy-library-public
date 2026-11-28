#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CORRELATION NEGLECT IN ASSET PRICES — Guo & Wachter (2026), NBER WP 35753.

Monthly market timing on the quarterly earnings cycle. The first month of
each quarter ("newsy": Jan/Apr/Jul/Oct) contains fresh aggregate earnings
news; the second month ("repetitive": Feb/May/Aug/Nov) re-announces
earnings for the SAME fiscal quarter, so its aggregate news is predictably
repetitive. Investors neglect that correlation: they overreact in the
repetitive month (continuation from the newsy month) and the overreaction
is corrected in the next newsy month (reversal).

  - Continuation arm: newsy month return positively predicts the next
    repetitive month (paper Table 2: beta +0.271).
  - Reversal arm: repetitive month return negatively predicts the next
    newsy month (paper Table 2: beta -0.277; difference t = -4.29).
  - Third months of quarters (Mar/Jun/Sep/Dec) carry muted earnings news
    and are excluded (flat).

SOURCE:
  - Paper: Hongye Guo (HKU) & Jessica A. Wachter (Wharton/NBER),
    "Correlation Neglect in Asset Prices", NBER Working Paper 35753,
    September 2026. https://www.nber.org/papers/w35753
    (66 pages, sha256 817d4e0995a0af257d1a5ffb7f1941f59e9300586d518c27d08bad730fe050f2).
  - Replication status: LABELED ADAPTATION of the paper's Table 8
    time-series portfolio (not a replication of the CRSP result). The
    weight rule is implemented exactly as specified, but on a different
    market proxy and window (see deviations).
  - What was implemented: Table 8 note — for target month t, predictor
    s_{t-1} = mkt_{nr(t)} - mean_{t-1} for a repetitive t,
    s_{t-1} = -(mkt_{nr(t)} - mean_{t-1}) for a newsy t, 0 in third
    months, where nr(t) is the most recent newsy-or-repetitive month
    before t and mean_{t-1} is the expanding-window mean of past market
    returns. Position weight is proportional to s_{t-1}, scaled so the
    strategy has a historical (trailing expanding) volatility of 5% per
    month as of t-1, truncated at +3 / -3 market weight. Monthly
    rebalance; position held for month t.
  - Deviations: (D1) Market proxy is SPY (price returns, 1993-2026)
    vs paper's CRSP value-weighted market excess returns extended to
    1872 via Global Financial Database, evaluated from 1926. (D2) No
    risk-free rate is subtracted (price returns are used as the market
    return; the expanding mean absorbs the average drift). (D3) The
    5%-vol scaling uses the expanding standard deviation of the
    strategy's own past unscaled returns (paper: "historical volatility
    of 5% as of t-1"); the first 24 months are flat while the vol
    estimate forms. (D4) No transaction costs (paper is also gross).
  - CORRECTION TO THE TASK BRIEF: the brief quoted "0.668%/mo
    (8.02%/yr) at 5% vol" for this paper. That figure does NOT appear
    in NBER WP 35753 (verified by full-text search 2026-10-24): the
    paper reports the timing rule via Table 8 (weight rule, 5% vol
    target, +/-3 truncation) and the beta-neutral in-sample Sharpe of
    ~0.4, plus OOS R2s — but no 0.668%/mo mean return. Do NOT quote
    0.668%/mo as a paper headline; the verifiable targets are below.
  - Validation (paper, CRSP 1926+): reversal beta -0.277, continuation
    beta +0.271, difference t = -4.29, in-sample beta-neutral timing
    Sharpe ~0.4; OOS R2 (Table 4): reversal arm alone 2.75%,
    continuation alone 3.20%, both arms 5.95% (vs median 0.26% /
    max 1.09% across the 19 positive OOS R2s in Goyal et al. 2024).
    Controlling for Guo (2025): reversal -0.247 (t=-2.73),
    continuation +0.207 (t=2.15), difference -0.454 (t=-3.44).
  - DISTINCTION FROM THE SAME AUTHORS' OTHER PAPER: Guo & Wachter's
    forecast-agnostic paper (sandbox_strategy_fagnostic.py, HONEST
    NEGATIVE) is a DIFFERENT paper — a meta-analysis of 46
    forecast-agnostic timing rules built on Guo (2025) "parameter
    compression" (predictor = sum of the past FOUR newsy-month
    returns). This paper's predictor uses only the SINGLE most recent
    newsy/repetitive month and a different mechanism (correlation
    neglect: investors fail to discount the repetition of the same
    quarter's earnings). Table 3 of this paper shows both mechanisms
    operate side by side. Do not conflate the two builds.

ALGORITHM INTUITION:
  Earnings arrive in a quarterly cycle, and the market learns about a
  given quarter twice: early announcers in the newsy month, late
  announcers in the repetitive month. The second announcement is
  largely the same aggregate news, but investors treat it as fresh
  information and push prices too far in the same direction as the
  newsy month (continuation). When the NEXT quarter's fresh earnings
  arrive in the following newsy month, the overreaction is corrected
  (reversal). The bet is that this calendar-shaped overreaction /
  correction is stable because the earnings calendar itself is stable —
  it is a structural feature of how information arrives, not a fitted
  price pattern.

WHEN IT WORKS:
  The pattern is present in the paper in the first half, second half,
  and post-WWII subsamples, and in industry returns and survey data
  (analyst LTG revisions). It strengthens when the earnings announced
  in the two months are more similar (lowest "distance" decile:
  reversal coefficient -0.800, t=-4.37; highest-distance decile:
  -0.127, t=-0.48). It is a zero-net-equity timing strategy (long and
  short roughly balance over a full quarter), so it should work even
  when the market itself is flat.

WHEN IT DOESN'T:
  Third months of quarters carry no signal (flat by construction).
  The signal is a single monthly return, so a one-off macro shock in a
  newsy or repetitive month (e.g. an FOMC surprise, a crash) injects
  noise into the next month's position at up to 3x leverage. The
  paper's own timing evidence (Section 5.4) shows the pattern is
  absent in the first week of newsy months (pre-earnings-season) and
  weaker on macro-announcement days. Vol-targeting at 5%/month with
  +/-3 truncation is aggressive: monthly strategy volatility is high
  by design and drawdowns can be sharp when the reversal fails.

PAPER-UNIQUE ITEMS:
  - Newsy months: Jan/Apr/Jul/Oct (1st month of a quarter; ~45% of
    on-cycle earnings announcements). Repetitive months: Feb/May/Aug/
    Nov (2nd month; ~48% of announcements, same fiscal quarter).
    Third months: Mar/Jun/Sep/Dec (muted, excluded).
  - Predictor z_t = mkt_{nr(t)} - expanding mean, sign-flipped for
    newsy targets: s = +z for repetitive t, -z for newsy t, 0 for
    third months. nr(t) = most recent newsy-or-repetitive month
    before t (t-1 for repetitive targets, t-2 for newsy targets).
  - Weight w_t proportional to s_{t-1}, scaled to 5% monthly strategy
    volatility (expanding, as of t-1), truncated at [+3, -3].
  - OOS R2 definition (Goyal & Welch 2008): forecast = expanding-mean
    benchmark outside newsy/repetitive months; the predictor forecast
    is beta-hat * z + expanding mean with beta-hat from an expanding
    OLS of market returns on past predictor values.
  - Sample: CRSP market 1926+ (extended to 1872 via GFD for the
    predictor history); survey/IBES evidence 1982-2024.

DRAWDOWN ANATOMY (this build — observed on SPY Feb 1993-Oct 2026;
both_arms mode, N=405 months, CAGR 4.11% / Sharpe 0.310 / MaxDD -54.77%):
  - 1995-02 -> 1998-07, -54.77% (observed): a grinding three-year
    drawdown, not a single crash. Worst months: Jul 1997 -21.64%,
    Jan 1997 -18.54%, Aug 1997 -15.54% — levered (up to 3x) positions
    taken on large newsy/repetitive returns that then failed to
    reverse/continue. Mechanism: the vol-scaling rule sizes up after
    a run of small predictor values, so a single large predictor month
    that misfires costs a multiple of the market move.
  - Jan 2009, -17.46% in one month (observed): reversal arm short
    into the post-GFC rebound month — the repetitive-month signal
    (Dec 2008 crash month) predicted a down January, the market
    bounced instead.
  Lesson: judge this strategy on its Sharpe / OOS R2 and on the
  regression betas, not on raw CAGR — it is a zero-net-equity timing
  overlay, and its paper benchmark is the beta-neutral Sharpe ~0.4,
  not a buy-and-hold return. The 5%-vol / +/-3 leverage makes the
  drawdown profile far worse than the Sharpe suggests.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_corrneglect.py`
    (per-mode CAGR/Sharpe/MaxDD + in-sample arm betas + OOS R2).
  - Spec: docs/specs/corrneglect.md.
  - Literature: docs/literature/guo_wachter_corrneglect_2026/
    (NBER WP 35753 PDF + source.md).
  - Data: data/substack_ohlc.parquet (SPY daily adjusted closes
    1993-01-04–2026-10-23) via ensure_cache.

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

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

VOL_TARGET = 0.05  # paper: 5% monthly strategy volatility
W_CAP = 3.0  # paper: market weight truncated at +/-3
MIN_VOL_OBS = 24  # months of unscaled strategy history before scaling

MODE_REGISTRY = {
    "both_arms": {"label": "Paper Table 8: both arms, 5% vol, +/-3", "arms": "both", "scaled": True},
    "reversal_only": {"label": "Reversal arm only (newsy months), 5% vol", "arms": "reversal", "scaled": True},
    "continuation_only": {
        "label": "Continuation arm only (repetitive months), 5% vol",
        "arms": "continuation",
        "scaled": True,
    },
    "sign_both": {"label": "Both arms, sign-only +/-1 (no vol scaling)", "arms": "both", "scaled": False},
}

_CACHE = {}


def _load():
    if "spy_m" in _CACHE:
        return _CACHE["spy_m"]
    raw = pd.read_parquet(ensure_cache("substack_ohlc.parquet"))
    close = raw["Close_SPY"].dropna()
    me = close.resample("ME").last()
    me.index = me.index.normalize()
    rets = me.pct_change(fill_method=None).dropna()
    _CACHE["spy_m"] = rets
    return rets


def _month_kind(idx):
    """1 = newsy (Jan/Apr/Jul/Oct), 2 = repetitive (Feb/May/Aug/Nov),
    3 = third month of quarter."""
    m = idx.month
    if m in (1, 4, 7, 10):
        return 1
    if m in (2, 5, 8, 11):
        return 2
    return 3


def _predictor(rets):
    """Predictor s_t and nr(t) month index for each target month t.

    Returns DataFrame with columns: kind, nr_idx (index position of
    nr(t)), z (mkt_nr - expanding mean), s (signed predictor).
    """
    n = len(rets)
    kinds = np.array([_month_kind(d) for d in rets.index])
    mean_exp = rets.expanding(min_periods=1).mean().shift(1)
    rows = []
    for t in range(n):
        k = kinds[t]
        if k == 3:
            rows.append((k, -1, np.nan, 0.0))
            continue
        # most recent newsy-or-repetitive month before t
        nr = -1
        for j in range(t - 1, -1, -1):
            if kinds[j] in (1, 2):
                nr = j
                break
        if nr < 0 or pd.isna(mean_exp.iloc[t]):
            rows.append((k, nr, np.nan, 0.0))
            continue
        z = float(rets.iloc[nr] - mean_exp.iloc[t])
        s = z if k == 2 else -z
        rows.append((k, nr, z, s))
    out = pd.DataFrame(rows, index=rets.index, columns=["kind", "nr_idx", "z", "s"])
    return out


def compute_mode_returns(mode):
    """Monthly strategy returns for one MODE_REGISTRY mode.

    Weight for month t is set at the end of month t-1 from s_{t-1}
    (the predictor value for target t, known at t-1 since nr(t) < t);
    the position is held through month t. Vol scaling uses the
    expanding std of the strategy's own past UNscaled returns.
    """
    cfg = MODE_REGISTRY[mode]
    rets = _load()
    pred = _predictor(rets)
    n = len(rets)
    out, idx = [], []
    unscaled_hist = []  # past unscaled strategy returns (for vol scale)
    for t in range(n):
        k = int(pred["kind"].iloc[t])
        s = float(pred["s"].iloc[t])
        if cfg["arms"] == "reversal" and k != 1:
            s = 0.0
        if cfg["arms"] == "continuation" and k != 2:
            s = 0.0
        if cfg["scaled"]:
            if len(unscaled_hist) >= MIN_VOL_OBS:
                vol = float(np.std(unscaled_hist, ddof=1))
                scale = VOL_TARGET / vol if vol > 0 else 0.0
            else:
                scale = 0.0
            w = float(np.clip(scale * s, -W_CAP, W_CAP))
        else:
            w = float(np.clip(np.sign(s), -1, 1)) if s != 0 else 0.0
        r_mkt = float(rets.iloc[t])
        r_strat = w * r_mkt
        unscaled_hist.append(s * r_mkt)
        out.append(r_strat)
        idx.append(rets.index[t])
    return pd.Series(out, index=pd.DatetimeIndex(idx))


def _arm_betas(rets):
    """In-sample Table 2 regressions on our sample: mkt_t on mkt_nr(t),
    separately for newsy targets (reversal) and repetitive targets
    (continuation). Returns (beta_rev, beta_cont, n_rev, n_cont)."""
    pred = _predictor(rets)
    y_rev, x_rev, y_cont, x_cont = [], [], [], []
    for t in range(len(rets)):
        nr = int(pred["nr_idx"].iloc[t])
        if nr < 0:
            continue
        k = int(pred["kind"].iloc[t])
        if k == 1:
            y_rev.append(float(rets.iloc[t]))
            x_rev.append(float(rets.iloc[nr]))
        elif k == 2:
            y_cont.append(float(rets.iloc[t]))
            x_cont.append(float(rets.iloc[nr]))

    def _beta(x, y):
        x = np.asarray(x)
        y = np.asarray(y)
        if len(x) < 10:
            return np.nan
        xm = x - x.mean()
        return float((xm * (y - y.mean())).sum() / (xm**2).sum())

    return _beta(x_rev, y_rev), _beta(x_cont, y_cont), len(y_rev), len(y_cont)


def _oos_r2(rets):
    """Paper Table 4 OOS R2 (expanding OLS, Goyal-Welch benchmark):
    reversal-only, continuation-only, both arms. Forecast for target t
    uses beta-hat from expanding OLS of market returns on past
    predictor values (arm-specific) + expanding mean; benchmark is the
    expanding mean. Returns dict of R2s (evaluation from month 60)."""
    pred = _predictor(rets)
    n = len(rets)
    mean_exp = rets.expanding(min_periods=1).mean().shift(1)
    # predictor value z_t (unsigned, signed per arm below) + target
    res = {}
    for arms in ("reversal", "continuation", "both"):
        errs_f, errs_b = [], []
        for t in range(60, n):
            k = int(pred["kind"].iloc[t])
            use = (
                (arms == "both" and k in (1, 2))
                or (arms == "reversal" and k == 1)
                or (arms == "continuation" and k == 2)
            )
            if not use:
                continue
            # expanding OLS on past months of the same arm-set
            xs, ys = [], []
            for j in range(1, t):
                kj = int(pred["kind"].iloc[j])
                use_j = (
                    (arms == "both" and kj in (1, 2))
                    or (arms == "reversal" and kj == 1)
                    or (arms == "continuation" and kj == 2)
                )
                if not use_j or pd.isna(pred["s"].iloc[j]):
                    continue
                xs.append(float(pred["s"].iloc[j]))
                ys.append(float(rets.iloc[j]))
            if len(xs) < 24:
                continue
            x = np.asarray(xs)
            y = np.asarray(ys)
            xm = x - x.mean()
            beta = float((xm * (y - y.mean())).sum() / (xm**2).sum()) if (xm**2).sum() > 0 else 0.0
            fc = float(mean_exp.iloc[t]) + beta * float(pred["s"].iloc[t])
            errs_f.append((float(rets.iloc[t]) - fc) ** 2)
            errs_b.append((float(rets.iloc[t]) - float(mean_exp.iloc[t])) ** 2)
        res[arms] = 1 - np.sum(errs_f) / np.sum(errs_b) if errs_b else np.nan
    return res


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (12 / len(r)) - 1
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    return {"n": int(len(r)), "cagr": cagr, "sharpe": sharpe, "maxdd": maxdd}


class CorrneglectAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="both_arms", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown corrneglect mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return CorrneglectAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("CorrneglectResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return CorrneglectAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("CORRELATION NEGLECT — Guo & Wachter (2026), NBER WP 35753 [SPY adaptation]")
    print("Paper (CRSP 1926+): reversal beta -0.277, continuation +0.271, diff t=-4.29;")
    print("  in-sample beta-neutral Sharpe ~0.4; OOS R2 rev 2.75% / cont 3.20% / both 5.95%.")
    print("  NOTE: the brief's '0.668%/mo' does NOT appear in the paper — do not quote it.")
    print("=" * 76)
    rets = _load()
    b_rev, b_cont, n_rev, n_cont = _arm_betas(rets)
    print(f"\nOur sample: SPY monthly {rets.index[0].date()} -> {rets.index[-1].date()} (N={len(rets)})")
    print(f"  In-sample arm betas — reversal (newsy targets, n={n_rev}): {b_rev:+.3f} [paper -0.277]")
    print(f"  In-sample arm betas — continuation (repetitive, n={n_cont}): {b_cont:+.3f} [paper +0.271]")
    r2 = _oos_r2(rets)
    print(
        f"  OOS R2 — reversal {r2['reversal'] * 100:+.2f}% [paper 2.75%], "
        f"continuation {r2['continuation'] * 100:+.2f}% [paper 3.20%], "
        f"both {r2['both'] * 100:+.2f}% [paper 5.95%]"
    )
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:4d}  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
