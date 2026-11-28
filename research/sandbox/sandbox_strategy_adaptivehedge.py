#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ADAPTIVE HEDGE — Renevier, "Adaptive Hedge" (BestFolio, original
publication 2026-09-15). Momentum-ranked hedge sleeve: hold the two
best-momentum diversifiers, each only while its own trend is up.

At each month-end, score the six hedge funds TLT, PDBC, GLDM, UUP,
FXF, SH by the mean of their 1/3/6/9/12-month total returns; hold
the top 2 at 50% each. Each held fund must pass its own trend test
(at least 3 of the 5 lookback returns positive) or its slot goes to
T-bills (BIL). An incumbent hedge keeps its place while it still
ranks in the top 3 and passes the trend test, displacing the
lower-ranked member of the top 2. 10bp one-way cost (BestFolio
convention).

SOURCE:
  - Strategy page: BestFolio, "Adaptive Hedge",
    https://bestfolio.app/strategies/adaptive-hedge (captured
    2026-10-27; literature copy at
    docs/literature/web/bestfolio-adaptive-hedge/ — source.md +
    retrieved page text; the page's Signals tab and weights tables
    are JS-rendered and were NOT retrievable in this session; no
    full-page PDF could be produced from this environment).
  - Listed in: BestFolio, "8 New Strategies for November, Plus 5
    From October", https://bestfolio.app/blog/seven-new-strategies-november-2026
    (2026-10-26): "a momentum strategy that always holds the two
    best-performing hedge funds, switching positions when a new
    hedge fund shows stronger momentum and the current hedge fund
    fails a trend test."
  - Rules as published (verified verbatim against the retrieved page):
      Universe: TLT, PDBC, GLDM, UUP, FXF, SH.
      Score: "mean of the 1/3/6/9/12-month returns" (page text).
      Hold: "top 2" at 50% each.
      Trend test: a held fund keeps its slot only while "at least
      3 of the 5 lookback returns are positive" (page text); a
      failing slot goes to T-bills.
      Incumbency: "an incumbent hedge keeps its place while it
      still ranks in the top 3" (page text).
  - Published numbers (strategy page, verified against the retrieved
    page): full history since 1973: 9.3%/yr, -32.0% MaxDD; since SH
    launch (Jun 21, 2006): 6.1%/yr, -32.0% MaxDD; blog: since 1983
    ~6.4%/yr. No Sharpe or trade counts published.
  - Replication status: LABELED RECONSTRUCTION of the published
    rules (not a replication of BestFolio's code — the code is not
    public). The 1973/1983 windows are unreproducible: they require
    simulated pre-inception histories for all six funds (the page
    simulates SH before 2006 and the others before their launches).
    This build uses LIVE fund data only (see D1) and validates
    against the "since SH launch" anchor on the overlapping window.
  - What was implemented: monthly month-end closes (AdjClose, total
    return); score = mean of 1/3/6/9/12-month returns; top 2 at 50%
    each; trend test >= 3 of 5 lookbacks positive; incumbent retained
    if rank <= 3 AND trend test passes, displacing the lower-ranked
    top-2 member; failing slots -> BIL; 10bp one-way cost on traded
    notional (sum of positive weight changes).
  - Deviations / labeled assumptions: (D1) LIVE FUNDS ONLY. Stand-ins
    used for pre-inception history: DBC for PDBC before 2014-11-07
    (same DBIQ Optimum Yield index family — the fund PDBC tracks is
    the ETF share class of the same index DBC tracks); GLD for GLDM
    before 2018-06-26 (same gold bullion, different expense ratio).
    SH is used from its inception (2006-06-21) with NO simulated
    inverse-SPY stand-in — the window therefore starts when all six
    funds have 12 months of history, i.e. ~2008-03 (UUP inception
    2007-03-01 is binding). BIL before 2007-05-30 earns 0 (labeled;
    the window starts after BIL exists, so this never binds).
    (D2) The incumbency displacement rule is implemented as: an
    incumbent ranked <= 3 that passes the trend test displaces the
    lower-ranked top-2 member that is not itself an incumbent. If
    both top-2 members are incumbents there is nothing to displace.
    (D3) The trend test and the ranking use the SAME five lookback
    returns (1/3/6/9/12m), per the page text.
  - Validation (this build, live funds only, 2008-03–2026-10, monthly,
    rf=0): Headline (with incumbency): 224 months, CAGR 4.37% /
    Sharpe 0.424 / MaxDD -28.35%, final 2.22x; months with a BIL
    sleeve 12.5%. No-incumbency: 4.32% / 0.426 / -28.90%, final
    2.20x. Published (since SH launch, Jun 2006): 6.1%/yr, -32.0%
    MaxDD. MaxDD is in the right ballpark (-28.35% vs -32.0%) and
    the worst episode is the same kind of event (the 2022-2024 bond
    bear market — see DRAWDOWN ANATOMY), but CAGR is 1.7pp below the
    anchor on a window that starts 21 months later (Mar 2008 vs Jun
    2006) and therefore misses the pre-GFC hedge run-up, and the
    published series uses simulated pre-inception histories the
    live-funds build cannot reproduce. Incumbency barely matters
    (+0.05pp CAGR, -0.55pp MaxDD) — the rule rarely binds, because
    the top 2 and the top 3 usually coincide. VERDICT: PARTIAL —
    the mechanics and the drawdown scale validate, the CAGR anchor
    does not, and the window gap means this cannot be called a
    verification. Do NOT promote on these numbers alone.
  - DISTINCTION FROM strategy_ocrp.py: OCRP is Varadi/Kapler's
    correlation-regime portfolio (a different construction — it
    rotates among uncorrelated assets by correlation regime, not by
    momentum rank with a trend test). No other library/sandbox file
    ranks exactly TLT/PDBC/GLDM/UUP/FXF/SH by mean 1/3/6/9/12-month
    returns with a 3-of-5 trend test and top-3 incumbency (verified
    by grep 2026-10-27).

ALGORITHM INTUITION:
  Diversifiers take turns working: long Treasuries hedge deflation,
  gold hedges debasement, the dollar hedges a global risk-off, the
  franc hedges European stress, commodities hedge inflation, and
  inverse equities hedge a straight crash. No single hedge works in
  every regime, so the strategy holds the two whose momentum is
  strongest right now — momentum as a regime detector — and demands
  each held hedge prove its own trend (3 of 5 lookbacks positive)
  before it is allowed to carry the portfolio. Incumbency stops the
  system churning between two nearly-tied hedges every month.

WHEN IT WORKS:
  Clean regime rotations where one or two hedges trend for months
  (2008: TLT + SH; 2020: GLDM + TLT; 2022: UUP + PDBC). The trend
  test keeps the portfolio in the working hedge while it works.

WHEN IT DOESN'T:
  Choppy regime changes where momentum leadership flips monthly
  (whipsaw: the top 2 change just as the prior leaders reverse);
  periods where NO hedge trends (all six fail the trend test and the
  portfolio sits in T-bills earning ~0 while equities rally); and
  fast crashes where the 12-month lookback is too slow to rotate
  into SH before the damage is done.

PAPER-UNIQUE ITEMS:
  - Universe: TLT, PDBC, GLDM, UUP, FXF, SH (+ BIL as cash).
  - Score: mean of 1/3/6/9/12-month total returns.
  - Hold top 2 at 50% each; trend test >= 3 of 5 lookbacks positive.
  - Incumbency: rank <= 3 + trend pass keeps the slot.
  - Monthly, month-end closes; 10bp one-way cost.
  - Published anchors: since SH launch (Jun 2006) 6.1%/yr, -32.0%
    MaxDD; full history since 1973 9.3%/yr, -32.0% (simulated
    pre-inception histories — not reproducible from live funds).

DRAWDOWN ANATOMY (this build — observed on the live-funds window
2008-03–2026-10; see main() output for figures):
  - Worst -28.35%, peak 2022-05 -> trough 2024-02 -> recovered
    2025-11 (~3.5 years peak-to-recovery). The 2022-2024 bond bear
    market: with rates rising, TLT (the most frequent hedge holding)
    fell for two years while gold and the dollar alternated without
    trending hard enough to replace it, and the trend test pushed
    slots into BIL earning ~0-5% while the portfolio bled. The
    strategy's hedge sleeve was itself the drawdown — momentum
    among hedges cannot escape a regime where ALL hedges fall
    together. OBSERVED. (The published -32.0% MaxDD is plausibly
    this same episode measured on the longer simulated window.)
  - The no-incumbency mode's worst is the same episode at -28.90%,
    peak 2022-05 -> trough 2024-02 -> recovered 2025-09. OBSERVED.
  Lesson: a hedge-momentum system protects against equity crashes,
  not against a joint hedge drawdown. Its worst case is a
  rate-rising regime, exactly when TLT — the default hedge — is
  the worst asset to hold.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/
    sandbox_strategy_adaptivehedge.py` (per-mode CAGR/Sharpe/MaxDD
    + months held / turnover + BIL-cash fraction).
  - Spec: docs/specs/adaptivehedge.md.
  - Literature: docs/literature/web/bestfolio-adaptive-hedge/
    (source.md + retrieved page text; NO full-page PDF — page is
    JS-rendered, see SOURCE).
  - Data: data/scoutd_oct2026_daily.parquet via ensure_cache
    (AdjClose, daily, 1993-01-29–2026-10-27), resampled to
    month-end closes.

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

FUNDS = ["TLT", "PDBC", "GLDM", "UUP", "FXF", "SH"]
CASH = "BIL"
LOOKBACKS = [1, 3, 6, 9, 12]
COST_ONE_WAY = 0.001  # 10bp, BestFolio convention

MODE_REGISTRY = {
    "adaptivehedge": {
        "label": "Top 2 by mean 1/3/6/9/12m returns, 3-of-5 trend test, top-3 incumbency",
        "tickers": FUNDS + [CASH],
        "incumbency": True,
    },
    "adaptivehedge_noincumb": {
        "label": "Same rule WITHOUT incumbency (pure top-2 rotation)",
        "tickers": FUNDS + [CASH],
        "incumbency": False,
    },
}

_CACHE = {}


def _monthly_closes():
    """Month-end AdjClose for the six funds + BIL, with stand-ins.

    DBC stands in for PDBC pre-2014-11-07; GLD for GLDM pre-2018-06-26.
    SH from inception (no simulated inverse-SPY stand-in).
    """
    if "m" in _CACHE:
        return _CACHE["m"]
    raw = pd.read_parquet(ensure_cache("scoutd_oct2026_daily.parquet"))
    adj = {t: raw["AdjClose_" + t] for t in ["TLT", "PDBC", "DBC", "GLDM", "GLD", "UUP", "FXF", "SH", "BIL"]}
    pdbc = adj["PDBC"].combine_first(adj["DBC"])
    gldm = adj["GLDM"].combine_first(adj["GLD"])
    px = pd.DataFrame(
        {
            "TLT": adj["TLT"],
            "PDBC": pdbc,
            "GLDM": gldm,
            "UUP": adj["UUP"],
            "FXF": adj["FXF"],
            "SH": adj["SH"],
            "BIL": adj["BIL"],
        }
    )
    m = px.resample("ME").last()
    _CACHE["m"] = m
    return m


def _run_monthly(incumbency):
    """Monthly strategy returns (indexed by the month HELD)."""
    m = _monthly_closes()
    # lookback returns ending at each month-end
    rets = {lb: m.pct_change(lb) for lb in LOOKBACKS}
    score = pd.DataFrame({f: np.mean([rets[lb][f] for lb in LOOKBACKS], axis=0) for f in FUNDS}, index=m.index)
    trend = pd.DataFrame({f: sum((rets[lb][f] > 0).astype(int) for lb in LOOKBACKS) for f in FUNDS}, index=m.index)
    # first month where all six have a full 12m history
    first = score.dropna().index[0]
    months = m.loc[first:]
    n = len(months)
    w = np.zeros((n, len(FUNDS) + 1))  # last col = BIL
    idx = {f: i for i, f in enumerate(FUNDS + [CASH])}
    incumbents = []
    for k in range(n - 1):
        t = months.index[k]
        sc = score.loc[t].dropna()
        tr = trend.loc[t]
        ranked = sc.sort_values(ascending=False).index.tolist()
        top2 = ranked[:2]
        held = list(top2)
        if incumbency:
            for inc in incumbents:
                if inc in held:
                    continue
                if inc in ranked and ranked.index(inc) <= 2 and tr[inc] >= 3:
                    # displace the lower-ranked top-2 member that is
                    # not itself an incumbent
                    disp = [h for h in held if h not in incumbents]
                    if disp:
                        worst = max(disp, key=lambda h: ranked.index(h))
                        held[held.index(worst)] = inc
        # trend test: failing slots go to BIL
        w_next = np.zeros(len(FUNDS) + 1)
        for h in held:
            if tr[h] >= 3:
                w_next[idx[h]] = 0.5
            else:
                w_next[idx[CASH]] += 0.5
        w[k + 1] = w_next
        incumbents = [h for h in held if tr[h] >= 3]
    # monthly returns of the held weights, less turnover cost
    mret = m.pct_change().fillna(0)
    port = pd.Series(np.zeros(n), index=months.index)
    for k in range(1, n):
        gross = float((w[k] * mret.loc[months.index[k]].values).sum())
        turnover = float(np.clip(w[k] - w[k - 1], 0, None).sum())
        port.iloc[k] = gross - COST_ONE_WAY * turnover
    port.iloc[0] = 0.0
    return port, w, months


def _stats(rets):
    r = pd.Series(rets).dropna()
    r = r[r != 0] if (r == 0).sum() > 1 else r
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    yrs = len(r) / 12
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    dd = eq / eq.cummax() - 1
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    rec = eq.loc[trough:]
    rec = rec[rec >= eq.loc[peak]]
    rec_date = rec.index[0] if len(rec) else pd.NaT
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "final_equity": float(eq.iloc[-1]),
        "dd_peak": peak,
        "dd_trough": trough,
        "dd_recover": rec_date,
    }


class AdaptiveHedgeAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="adaptivehedge", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown adaptivehedge mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return AdaptiveHedgeAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets, w, months = _run_monthly(MODE_REGISTRY[self.mode]["incumbency"])
        out = type("AdaptiveHedgeResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.weights = w
        out.months = months
        return out


def run_mode(mode):
    return AdaptiveHedgeAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("ADAPTIVE HEDGE — Renevier (BestFolio, 2026-09-15)")
    print("Top-2 momentum hedges, 3-of-5 trend test, top-3 incumbency.")
    print("Published: since SH launch (Jun 2006) 6.1%/yr, -32.0% MaxDD;")
    print("full history since 1973 9.3%/yr, -32.0% (simulated pre-inception).")
    print("This build: LIVE funds only, window starts ~2008-03 (12m history).")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        w = res.weights
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        cash_frac = float((w[:, -1] > 0).mean())
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  window {res.months.index[0].date()}–{res.months.index[-1].date()}  "
            f"N={st['n']:3d}m  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
            f"final {st['final_equity']:.2f}x"
        )
        print(
            f"    worst DD peak {st['dd_peak'].strftime('%Y-%m')} trough "
            f"{st['dd_trough'].strftime('%Y-%m')} recover {st['dd_recover']}"
        )
        print(f"    months with a BIL (cash) sleeve: {cash_frac * 100:4.1f}%")
    print("\nDone.")


if __name__ == "__main__":
    main()
