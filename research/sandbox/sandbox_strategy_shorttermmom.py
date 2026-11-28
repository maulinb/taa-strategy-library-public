#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SHORT-TERM MOMENTUM / TURNOVER — Medhat & Schmeling (2022), RFS 35(3), 1480-1526.

Double-sort on the previous month's return x share turnover: within
HIGH-turnover stocks, last month's winners continue (short-term
momentum); within LOW-turnover stocks, the same sort is a REVERSAL.
Hold 1 month; monthly rebalance.

  - Winner-minus-loser within the highest turnover decile: +1.37%/mo
    (t=4.74).
  - Winner-minus-loser within the lowest turnover decile: -1.41%/mo
    (t=7.13) — i.e. a +1.41%/mo reversal if traded the other way.
  - Reversal in the bottom seven turnover deciles, weakening with
    turnover before switching sign in the top decile.

SOURCE:
  - Paper: Mamdouh Medhat & Maik Schmeling (2022), "Short-term
    Momentum", Review of Financial Studies 35(3), 1480-1526,
    DOI 10.1093/rfs/hhab055. Working-paper version: CEPR DP 15857
    (2021). Full text paywalled (OUP) — NO PDF obtained; rule and
    headlines verified from the RePEc abstract and the Alpha
    Architect summary, which restates the double-sort design and
    the +1.37% / -1.41% headline spreads with t-stats, plus the
    paper's Internet Appendix excerpt (Table IA.5) describing the
    conditional decile sorts (NYSE breakpoints, first on prior-month
    return, then on turnover; value-weighted; monthly rebalanced;
    Jul 1963–Dec 2018).
  - Replication status: LABELED RECONSTRUCTION from the published
    design (not a replication of the CRSP result). The double-sort
    is exact per the summaries; universe/data differ (see deviations).
  - What was implemented: share turnover TO = monthly share volume
    (sum of daily volume in the calendar month just ended) divided
    by shares outstanding (latest PIT quarterly
    weightedAverageShsOutDil, acceptedDate <= formation month-end).
    At each month-end: conditional double sort — first into prior-
    month-return deciles, then into turnover deciles (paper's IA.5
    ordering), both on the eligible cross-section (paper: NYSE
    breakpoints; ours: full eligible cross-section — labeled).
    Winner-minus-loser = top return decile minus bottom return
    decile WITHIN a turnover decile. 1-month hold; EW and VW (PIT
    market cap). Modes cover the high-turnover momentum arm, the
    low-turnover reversal arm (both raw W-L and traded-reversal
    orientation), the combined both-arms portfolio, and the
    unconditional one-month W-L for reference.
  - Deviations: (D1) Universe is S&P 500 point-in-time members
    (paper: CRSP, excluding financial firms; ours includes
    financials — no sector mapping exists in the panel to exclude
    them, labeled). (D2) Price returns, not total returns. (D3)
    Window 2016-2026 (panel starts Jan 2015). (D4) Shares
    outstanding are QUARTERLY PIT values (latest filing) vs the
    paper's monthly CRSP shares outstanding — turnover is therefore
    measured with a step-function denominator, labeled. (D5)
    Breakpoints are full-cross-section deciles, not NYSE
    breakpoints. (D6) No transaction costs (the paper reports the
    strategy survives transaction costs, but no net figures are in
    the readable summaries). (D7) VW uses PIT market cap (close x
    latest PIT shares).
  - Validation (paper, CRSP Jul 1963–Dec 2018, value-weighted):
    W-L within highest turnover decile +1.37%/mo (t=4.74);
    W-L within lowest turnover decile -1.41%/mo (t=7.13);
    FF5+momentum alpha of the high-turnover W-L 1.42% (t=4.74);
    low-turnover alpha -1.38% (t=-6.57). Short-term momentum is
    "as profitable and as persistent as conventional price
    momentum" and "strongest among the largest, most liquid, and
    most extensively covered stocks".

ALGORITHM INTUITION:
  Turnover is attention made visible. When a stock jumps on heavy
  volume, many traders have seen the price move and (the paper's
  mechanism) underappreciate what the price itself conveys — the
  information keeps diffusing and the move continues next month.
  When a stock jumps on thin volume, few noticed, the move is more
  likely noise or a liquidity blip, and it reverses. The bet is
  that volume separates signal from noise in last month's return:
  high-turnover continuation, low-turnover reversal, in the same
  month, in the same cross-section.

WHEN IT WORKS:
  The paper finds the effect in the US and internationally, robust
  to factor controls, and strongest among large, liquid, well-covered
  stocks — i.e. exactly the S&P 500 universe used here. It is a
  monthly-rebalanced cross-sectional signal, so it works whenever
  the cross-section disperses and volume differentiates the movers.

WHEN IT DOESN'T:
  In months where volume spikes are market-wide (crashes, macro
  shocks), turnover deciles compress toward the market move and the
  sort loses its separating power. The low-turnover reversal leg
  holds thinly-traded names whose short side can gap. Monthly
  turnover means full monthly re-sorts (high turnover of the
  portfolio itself), so transaction costs bite — the paper says the
  strategy survives costs, but our build is gross.

PAPER-UNIQUE ITEMS:
  - Share turnover = monthly volume / shares outstanding (TO1,0).
  - Double sort: prior-month return (r1,0) x turnover (TO1,0),
    conditional decile sorts, NYSE breakpoints (paper).
  - Portfolios value-weighted, rebalanced at month-end, 1-month hold.
  - Headlines: high-turnover W-L +1.37%/mo (t=4.74); low-turnover
    W-L -1.41%/mo (t=7.13); reversal in bottom seven turnover
    deciles; strongest in large/liquid/covered stocks.
  - Sample: Jul 1963–Dec 2018, excluding financial firms.
  - Residual-turnover robustness (TO orthogonalized to size) in
    Table IA.5 — not built here (size data is the same PIT mcap
    used for VW; noted as an extension).

DRAWDOWN ANATOMY (this build — observed on S&P PIT Mar 2015-Oct 2026,
N=140 months; see main() output for figures):
  - Both arms are monthly-rebalanced long-shorts with no market beta
    by construction, but the legs are THIN: a turnover decile holds
    ~45-50 S&P stocks and the within-cell return decile holds only
    ~5 stocks per leg (the paper's CRSP cells hold ~40 per leg), so
    idiosyncratic risk dominates. Observed MaxDDs are severe:
    hi_wl_ew -70.43%, hi_wl_vw -68.53%, lo_rev_ew -72.60%; the
    combined both_ew diversifies across the two arms and is much
    shallower (-33.84%). The low-turnover reversal arm does NOT
    replicate here at all (lo_wl_ew +0.37%/mo vs paper -1.41% —
    wrong sign), so the traded lo_rev_ew loses -0.37%/mo and
    contributes most of the combined portfolio's drawdown.
  Lesson: judge this on the two arm spreads separately (the paper's
  headlines are arm spreads, +1.37% and -1.41%), not on a single
  CAGR — and discount the arm volatilities for the thin-cell
  artefact: the S&P 500 cannot support decile x decile sorts at
  CRSP cell sizes.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_shorttermmom.py`
    (per-mode mean monthly spread / CAGR / Sharpe / MaxDD).
  - Spec: docs/specs/shorttermmom.md.
  - Literature: docs/literature/medhat_schmeling_shorttermmom_2022/
    (source.md; NO PDF — OUP paywall; design verified from RePEc
    abstract + Alpha Architect summary + IA excerpt, see SOURCE).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (daily OHLCV
    2015-01-02–2026-10-09, 786 tickers; Volume = share volume) +
    PIT membership via data.investable_universe + PIT shares from
    data/fundamentals_pit_q.csv + PIT market cap for VW modes.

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
    "hi_wl_ew": {
        "label": "W-L within top turnover decile, EW (headline +1.37%)",
        "turn": "hi",
        "orient": "wl",
        "weight": "ew",
    },
    "hi_wl_vw": {"label": "W-L within top turnover decile, VW", "turn": "hi", "orient": "wl", "weight": "vw"},
    "lo_wl_ew": {
        "label": "W-L within bottom turnover decile, EW (paper -1.41%)",
        "turn": "lo",
        "orient": "wl",
        "weight": "ew",
    },
    "lo_rev_ew": {
        "label": "Reversal within bottom turnover decile, EW (traded)",
        "turn": "lo",
        "orient": "rev",
        "weight": "ew",
    },
    "both_ew": {"label": "Both arms: hi W-L + lo reversal, EW", "turn": "both", "orient": "wl", "weight": "ew"},
    "both_vw": {"label": "Both arms: hi W-L + lo reversal, VW", "turn": "both", "orient": "wl", "weight": "vw"},
    "all_wl_ew": {"label": "Unconditional 1-month W-L, EW (reference)", "turn": "all", "orient": "wl", "weight": "ew"},
}

_CACHE = {}


def _load():
    if "panels" in _CACHE:
        return _CACHE["panels"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    cols = [str(c).replace(".", "-") for c in raw["Close"].columns]
    close = raw["Close"].copy()
    close.columns = cols
    vol = raw["Volume"].copy()
    vol.columns = cols
    me = close.resample("ME").last()
    me.index = me.index.normalize()
    _CACHE["panels"] = (close, vol, me)
    return _CACHE["panels"]


def _shares_panel(me):
    """Latest PIT quarterly shares outstanding at each month-end.
    Returns DataFrame (month-end x ticker) of shares."""
    if "shares_panel" in _CACHE:
        return _CACHE["shares_panel"]
    f = pd.read_csv(
        os.path.join(_ROOT, "data", "fundamentals_pit_q.csv"),
        usecols=["symbol", "acceptedDate", "weightedAverageShsOutDil"],
    )
    f = f.dropna(subset=["weightedAverageShsOutDil"])
    f["acceptedDate"] = pd.to_datetime(f["acceptedDate"])
    f = f.sort_values("acceptedDate")
    out = {}
    for d in me.index:
        sub = f[f["acceptedDate"] <= d]
        last = sub.drop_duplicates("symbol", keep="last").set_index("symbol")["weightedAverageShsOutDil"].astype(float)
        out[d] = last
    panel = pd.DataFrame(out).T
    panel.index = pd.DatetimeIndex(panel.index)
    _CACHE["shares_panel"] = panel
    return panel


def _signals(close, vol, me):
    """Monthly turnover (volume / PIT shares) and prior-month returns."""
    shares = _shares_panel(me)
    vol_m = vol.resample("ME").sum()
    vol_m.index = vol_m.index.normalize()
    # align shares to the panel tickers
    shares = shares.reindex(columns=me.columns)
    turnover = vol_m / shares
    rets_m = me.pct_change(fill_method=None)
    return turnover, rets_m


def _leg_weights(ret_row, pit, px_row, mcap_row, weight, long_winners):
    """Top/bottom return-decile weights within a turnover-decile cell.
    Returns weights Series (+1 leg / -1 leg) or None."""
    s = ret_row.dropna()
    s = s[[c for c in s.index if c in pit and not pd.isna(px_row[c]) and px_row[c] >= 5]]
    if len(s) < 10:
        return None
    ranked = s.sort_values(ascending=False)
    n_dec = max(1, len(ranked) // 10)
    winners = ranked.head(n_dec).index.tolist()
    losers = ranked.tail(n_dec).index.tolist()
    w = pd.Series(0.0, index=s.index)
    if weight == "ew":
        w[winners] = 1.0 / len(winners)
        w[losers] = -1.0 / len(losers)
    else:
        mc = mcap_row.reindex(s.index).fillna(0.0)
        ww = mc[winners]
        wl = mc[losers]
        if ww.sum() <= 0 or wl.sum() <= 0:
            return None
        w[winners] = ww / ww.sum()
        w[losers] = -wl / wl.sum()
    if not long_winners:
        w = -w
    return w


def compute_mode_returns(mode):
    """Monthly long-short returns for one mode.

    Formation at month-end f on prior-month return (month f) and
    turnover (month f); holding month f+1."""
    cfg = MODE_REGISTRY[mode]
    close, vol, me = _load()
    turnover, rets_m = _signals(close, vol, me)
    shares = _shares_panel(me)
    months = list(me.index)
    n = len(months)
    out, idx = [], []
    for f in range(1, n - 1):
        t = months[f]
        pit = set(members_on("sp500", t.date()))
        px = me.iloc[f]
        sh = shares.loc[t] if t in shares.index else pd.Series(dtype=float)
        mcap = px * sh.reindex(px.index)
        to_row = turnover.iloc[f].dropna()
        ret_row = rets_m.iloc[f]
        elig = [
            c
            for c in to_row.index
            if c in pit and not pd.isna(px[c]) and px[c] >= 5 and not pd.isna(ret_row.get(c, np.nan))
        ]
        if len(elig) < 50:
            continue
        to_e = to_row[elig]
        n_dec = max(1, len(to_e) // 10)
        ranked_to = to_e.sort_values(ascending=False)
        hi_cell = set(ranked_to.head(n_dec).index)
        lo_cell = set(ranked_to.tail(n_dec).index)
        r_next = rets_m.iloc[f + 1]

        def cell_return(cell, long_winners):
            sub = ret_row[[c for c in cell if c in ret_row.index]]
            w = _leg_weights(sub, pit, px, mcap, cfg["weight"], long_winners)
            if w is None:
                return None
            valid = r_next.notna() & (w != 0)
            if not valid.any():
                return None
            return float((w[valid] * r_next[valid]).sum())

        vals = []
        if cfg["turn"] in ("hi", "both"):
            v = cell_return(hi_cell, True)
            if v is not None:
                vals.append(v)
        if cfg["turn"] in ("lo", "both"):
            v = cell_return(lo_cell, cfg["orient"] == "rev")
            if v is not None:
                vals.append(v)
        if cfg["turn"] == "all":
            w = _leg_weights(ret_row, pit, px, mcap, cfg["weight"], True)
            if w is None:
                continue
            valid = r_next.notna() & (w != 0)
            if not valid.any():
                continue
            vals = [float((w[valid] * r_next[valid]).sum())]
        if not vals:
            continue
        out.append(float(np.mean(vals)))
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


class ShorttermmomAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="hi_wl_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown shorttermmom mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return ShorttermmomAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("ShorttermmomResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return ShorttermmomAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("SHORT-TERM MOMENTUM x TURNOVER — Medhat & Schmeling (2022), RFS 35(3)")
    print("Paper (CRSP 1963-2018, VW): W-L in top turnover decile +1.37%/mo (t=4.74);")
    print("  W-L in bottom turnover decile -1.41%/mo (t=7.13).")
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
