#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RANK AND SIGN MOMENTUM — Chen, Chou, Ko & Rhee (2021), J. Empirical Finance 60, 94-109.

Non-parametric momentum built on the RANK and SIGN of daily returns
instead of their levels. Each day, rank each stock's return
cross-sectionally (Wright 2000 standardized rank) and record its sign
(1 if positive, 0 otherwise); average the daily ranks (or signs) within
each month, then average over a p-month formation window. Decile-sort
stocks on the average rank (RM) or average sign (SM); long top decile /
short bottom decile; hold 1 month.

Because ranks and signs discard return magnitudes, the signal is robust
to extreme price movements: it subsumes traditional price momentum
(Jegadeesh-Titman), but not vice versa, and it suffers much weaker
momentum crashes and no long-term reversal.

SOURCE:
  - Paper: Tsung-Yu Chen, Pin-Huang Chou, Kuan-Cheng Ko & S. Ghon Rhee
    (2021), "Non-parametric momentum based on ranks and signs",
    Journal of Empirical Finance 60, 94-109,
    DOI 10.1016/j.jempfin.2020.11.004. Full text paywalled
    (Elsevier/ScienceDirect) — NO PDF obtained; rule and headlines
    verified from the RePEc abstract, the ScienceDirect abstract
    excerpt, and the FinTech Professor Stata-code summary, which
    restates the rank/sign definitions, the formation/holding
    structure, and the 1/6/12-month formation periods
    (https://fintechprofessor.com/stata-code-for-non-parametric-momentum-based-on-ranks-and-signs/).
  - Replication status: LABELED RECONSTRUCTION from the published
    definitions (not a replication of the CRSP result). Signal
    construction is exact per the summaries; universe/window differ.
  - What was implemented: standardized daily rank
    (2*y - N - 1)/N with y = ascending cross-sectional rank among
    N valid stocks that day (Wright 2000 form, range (-1, +1));
    sign = 1 if daily return > 0 else 0. Daily ranks/signs averaged
    within each calendar month, then averaged over the p-month
    formation window ending at the formation month-end (no skip
    month — the paper's formation includes the most recent month;
    labeled). Decile sort; long top / short bottom; 1-month hold;
    equal weight and value weight (PIT market cap). Formation
    p = 6 and 12 months (the paper's 1/6/12-month momentum
    variants; 1-month formation not built — it is dominated by
    short-term reversal by construction). A Jegadeesh-Titman 12-1
    control mode is included for the "subsumes" check.
  - Deviations: (D1) Universe is S&P 500 point-in-time members
    (paper: CRSP). (D2) Price returns, not total returns (the panel
    has no dividends). (D3) Window 2016-2026 (panel starts Jan 2015;
    first 12m-formation holding month is Feb 2016). (D4) VW weights
    use market cap = month-end close x latest PIT quarterly shares
    outstanding (fundamentals_pit_q.csv). (D5) No transaction costs.
    (D6) No outlier removal beyond the rank/sign transform itself
    (the paper applies data filters; the transform is outlier-robust
    by construction, which is the paper's own point).
  - Validation (paper, CRSP): RM +0.438%/mo and SM +0.429%/mo AFTER
    controlling for price momentum; JTM after controlling for rank
    (sign) momentum is insignificant at +0.107% (+0.088%)/mo.
    RM/SM generate significant profits for short-term holding
    periods, exhibit no long-term reversal, and experience much
    weaker momentum crashes than JTM.
  - DISTINCTION FROM MRRO: Pätäri et al.'s MRRO (sandbox_strategy_mrro.py)
    ranks a stock's OWN monthly returns over time (within-stock time
    series, 11 months, Spearman vs ordinal time). RM/SM rank each
    stock's return against OTHER stocks each day (cross-section),
    then average over the formation window. Different objects.

ALGORITHM INTUITION:
  Traditional momentum averages returns, so one huge up day can make
  a stock look like a winner even if it fell on most other days — and
  that huge day is usually the salient, overreacted one (salience
  theory: investors overweight the most different payoffs). Ranks and
  signs throw away magnitude and keep only consistency: a stock that
  beat most peers on most days is a steadier continuation bet than a
  stock that won once, big. The bet is that persistent, broad-based
  outperformance reflects gradual information diffusion, while
  magnitude-driven momentum reflects overreaction to salient moves
  that then reverses — which is why RM/SM subsume JTM and crash
  less.

WHEN IT WORKS:
  Short holding periods (1 month — the paper's headline horizon).
  The paper finds RM/SM robust across the full sample with no
  long-term reversal, and less vulnerable to salient past returns
  than JTM. Works best when the cross-section disperses persistently
  rather than in single-day jumps.

WHEN IT DOESN'T:
  The signal deliberately discards magnitude, so in months where the
  edge IS a large repricing (earnings jumps, breakouts), RM/SM
  underweight the real news. As a monthly-rebalanced long-short it
  still carries full decile turnover and the short leg (persistent
  losers) is exposed to short squeezes / momentum crashes, albeit
  weaker ones than JTM per the paper.

PAPER-UNIQUE ITEMS:
  - Standardized rank (Wright 2000): rank_id = (y(R_id) - (N_d+1)/2)
    / N_d, y = ascending rank among N_d stocks on day d. Our
    implementation uses the algebraically identical
    (2*y - N_d - 1)/N_d (range (-1, +1)).
  - Sign measure: 1 if daily return positive, 0 otherwise (not +/-1).
  - Formation: daily ranks/signs averaged per month, then averaged
    over the p-month formation period (p = 1, 6, 12 in the paper).
  - Portfolios: deciles on average rank / average sign; long-short
    held 1, 6, 12 months, 1, 2, 3 years (paper); this build holds
    1 month only (the headline horizon).
  - Headline control result: RM +0.438%/mo (SM +0.429%) after
    controlling for price momentum; JTM +0.107% (+0.088%) after
    controlling for RM (SM) — insignificant.

DRAWDOWN ANATOMY (this build — observed on S&P PIT 2015-2026;
RM/SM 6m N=136 months, 12m N=130; see main() output for figures):
  - Long-short decile spreads are market-neutral by construction, but
    the short leg holds persistent losers: in sharp reversals / short
    squeezes the spread can lose several percent in a month. Observed
    MaxDDs: rm6_ew -37.14%, rm6_vw -38.90%, rm12_vw -53.10%,
    sm6_ew -27.54%; the JT 12-1 control is worse (-48.04%) at a
    near-zero mean spread (+0.09%/mo) — the crash-robustness claim
    holds RELATIVELY (RM beats JT on both return and drawdown in
    this window), not absolutely.
  Lesson: judge RM/SM against the JT control in the same universe
  and window — the paper's claim is subsumption + crash-robustness,
  not a standalone CAGR. On this sample RM6 earns +0.70%/mo while
  JT12 earns +0.09%/mo: the ordering matches the paper even though
  neither reaches t=2.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_ranksignmom.py`
    (per-mode mean monthly spread / CAGR / Sharpe / MaxDD).
  - Spec: docs/specs/ranksignmom.md.
  - Literature: docs/literature/chen_chou_ko_rhee_ranksignmom_2021/
    (source.md; NO PDF — Elsevier paywall; rule verified from
    RePEc/ScienceDirect abstracts + Stata-code summary, see SOURCE).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (daily OHLCV
    2015-01-02–2026-10-09, 786 tickers) + PIT membership via
    data.investable_universe + PIT shares from
    data/fundamentals_pit_q.csv (VW modes only).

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
from data.investable_universe import members_on  # noqa: E402

MODE_REGISTRY = {
    "rm6_ew": {"label": "RM 6m formation, decile LS, EW", "signal": "rm", "p": 6, "weight": "ew"},
    "rm6_vw": {"label": "RM 6m formation, decile LS, VW", "signal": "rm", "p": 6, "weight": "vw"},
    "sm6_ew": {"label": "SM 6m formation, decile LS, EW", "signal": "sm", "p": 6, "weight": "ew"},
    "sm6_vw": {"label": "SM 6m formation, decile LS, VW", "signal": "sm", "p": 6, "weight": "vw"},
    "rm12_ew": {"label": "RM 12m formation, decile LS, EW", "signal": "rm", "p": 12, "weight": "ew"},
    "rm12_vw": {"label": "RM 12m formation, decile LS, VW", "signal": "rm", "p": 12, "weight": "vw"},
    "sm12_ew": {"label": "SM 12m formation, decile LS, EW", "signal": "sm", "p": 12, "weight": "ew"},
    "sm12_vw": {"label": "SM 12m formation, decile LS, VW", "signal": "sm", "p": 12, "weight": "vw"},
    "jt12_ew": {"label": "Jegadeesh-Titman 12-1 control, decile LS, EW", "signal": "jt", "p": 12, "weight": "ew"},
}

_CACHE = {}


def _load():
    if "panels" in _CACHE:
        return _CACHE["panels"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    cols = [str(c).replace(".", "-") for c in raw["Close"].columns]
    close = raw["Close"].copy()
    close.columns = cols
    me = close.resample("ME").last()
    me.index = me.index.normalize()
    _CACHE["panels"] = (close, me)
    return _CACHE["panels"]


def _mcap_at(me, date):
    if "shares" not in _CACHE:
        f = pd.read_csv(
            os.path.join(_ROOT, "data", "fundamentals_pit_q.csv"),
            usecols=["symbol", "acceptedDate", "weightedAverageShsOutDil"],
        )
        f = f.dropna(subset=["weightedAverageShsOutDil"])
        f["acceptedDate"] = pd.to_datetime(f["acceptedDate"])
        f = f.sort_values("acceptedDate")
        _CACHE["shares"] = f
    f = _CACHE["shares"]
    sub = f[f["acceptedDate"] <= pd.Timestamp(date)]
    last = sub.drop_duplicates("symbol", keep="last").set_index("symbol")["weightedAverageShsOutDil"].astype(float)
    px = me.loc[pd.Timestamp(date)]
    common = px.index.intersection(last.index)
    return px[common] * last[common]


def _signals(close, me):
    """Monthly-averaged standardized ranks / signs, formation averages,
    and JT 12-1 cumulative returns. Returns dict of DataFrames indexed
    by month-end: rm6, rm12, sm6, sm12, jt12."""
    rets_d = close.pct_change(fill_method=None)
    # cross-sectional ascending rank per day (average ties; NaN stays NaN)
    ranks = rets_d.rank(axis=1, method="average")
    n_d = rets_d.notna().sum(axis=1)
    std_rank = (2 * ranks - n_d.values[:, None] - 1) / n_d.values[:, None]
    std_rank = pd.DataFrame(std_rank, index=rets_d.index, columns=rets_d.columns)
    sign = (rets_d > 0).astype(float)
    sign = sign.where(rets_d.notna())
    # monthly averages of daily ranks/signs
    rm_m = std_rank.resample("ME").mean()
    rm_m.index = rm_m.index.normalize()
    sm_m = sign.resample("ME").mean()
    sm_m.index = sm_m.index.normalize()
    # formation averages over p months ending at formation month-end
    out = {}
    for p in (6, 12):
        out[f"rm{p}"] = rm_m.rolling(p).mean()
        out[f"sm{p}"] = sm_m.rolling(p).mean()
    # JT 12-1: cumulative return over months f-12..f-1
    rets_m = me.pct_change(fill_method=None)
    jt = me.shift(1) / me.shift(13) - 1
    jt.index = me.index
    out["jt12"] = jt
    return out, rets_m


def _decile_ls(sig_row, px_row, pit, mcap, weight):
    s = sig_row.dropna()
    s = s[[c for c in s.index if c in pit and not pd.isna(px_row[c]) and px_row[c] >= 5]]
    if len(s) < 20:
        return None
    ranked = s.sort_values(ascending=False)
    n_dec = max(1, len(ranked) // 10)
    longs = ranked.head(n_dec).index.tolist()
    shorts = ranked.tail(n_dec).index.tolist()
    w = pd.Series(0.0, index=s.index)
    if weight == "ew":
        w[longs] = 1.0 / len(longs)
        w[shorts] = -1.0 / len(shorts)
    else:
        mc = mcap.reindex(s.index).fillna(0.0)
        wl = mc[longs]
        ws = mc[shorts]
        if wl.sum() <= 0 or ws.sum() <= 0:
            return None
        w[longs] = wl / wl.sum()
        w[shorts] = -ws / ws.sum()
    return w


def compute_mode_returns(mode):
    """Monthly long-short decile-spread returns for one mode.
    Formation at month-end f; holding month f+1."""
    cfg = MODE_REGISTRY[mode]
    close, me = _load()
    sigs, rets_m = _signals(close, me)
    key = {"rm": f"rm{cfg['p']}", "sm": f"sm{cfg['p']}", "jt": "jt12"}[cfg["signal"]]
    sig = sigs[key]
    months = list(me.index)
    n = len(months)
    out, idx = [], []
    for f in range(1, n - 1):
        t = months[f]
        pit = set(members_on("sp500", t.date()))
        px = me.iloc[f]
        mcap = _mcap_at(me, t) if cfg["weight"] == "vw" else None
        w = _decile_ls(sig.iloc[f], px, pit, mcap, cfg["weight"])
        if w is None:
            continue
        r = rets_m.iloc[f + 1]
        valid = r.notna() & (w != 0)
        if not valid.any():
            continue
        out.append(float((w[valid] * r[valid]).sum()))
        idx.append(months[f + 1])
    return pd.Series(out, index=pd.DatetimeIndex(idx))


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "mean_mo": np.nan, "tstat": np.nan, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (12 / len(r)) - 1
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    tstat = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if r.std() > 0 else np.nan
    return {"n": int(len(r)), "mean_mo": r.mean(), "tstat": tstat, "cagr": cagr, "sharpe": sharpe, "maxdd": maxdd}


class RanksignmomAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="rm6_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown ranksignmom mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return RanksignmomAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("RanksignmomResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return RanksignmomAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("RANK/SIGN MOMENTUM — Chen, Chou, Ko & Rhee (2021), JEF 60 [S&P 500 PIT]")
    print("Paper (CRSP): RM +0.438%/mo, SM +0.429%/mo AFTER controlling price momentum;")
    print("  JTM after controlling for RM (SM): +0.107% (+0.088%)/mo, insignificant.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:4d}  mean spread {st['mean_mo'] * 100:+6.2f}%/mo "
            f"(t={st['tstat']:+.2f})  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
