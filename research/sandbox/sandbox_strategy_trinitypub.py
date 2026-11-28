#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRINITY AS PUBLISHED — Meb Faber, "The Trinity Portfolio" (2016 white
paper), as catalogued by BestFolio ("Trinity As Published"). Half
static global-market portfolio, half dynamic momentum sleeve.

STATIC half (50% of the portfolio): Faber's global market portfolio
(GMP) weights as read aloud by Faber on his podcast (Episode #15,
2016-08-19): US stocks 18%, foreign stocks 18% (13.5% developed +
4.5% EM), corporate bonds 20%, 30-year bonds 14%, foreign bonds 15%,
TIPS 2%, commodities 5%, gold 5%, REITs 5% — which sums to 102%
("I'm rounding there"), so the weights are NORMALIZED proportionally
(labeled, D1). The static half is reset to target weights each
December. DYNAMIC half (50%): monthly, rank all 10 funds by the
average of their 1/3/6/12-month total returns, take the top 5; each
selected fund is held only if its close is above its 10-month SMA,
otherwise that 10% sleeve goes to T-bills (BIL). Faber's
value/momentum tilts on the stock funds are OMITTED — index funds
cannot copy them, and BestFolio credits them ~2pp/yr (labeled, D2).
10bp one-way cost (BestFolio convention).

SOURCE:
  - Strategy page: BestFolio, "Trinity As Published",
    https://bestfolio.app/strategies/trinity-as-published (captured
    2026-10-27; literature copy at
    docs/literature/web/bestfolio-trinity-as-published/ — source.md
    + retrieved page text; the page's weights table did not render
    in the text fetch and the Signals tab is JS-rendered — both
    NOT retrievable in this session; no full-page PDF could be
    produced from this environment).
  - White paper: Faber, "The Trinity Portfolio" (2016),
    https://mebfaber.com/wp-content/uploads/2017/10/Trinity_WP_122816_A.pdf
    (fetched 2026-10-27; the weights table is in figures/images,
    not extractable text — hence the podcast weights below).
  - Weights (podcast Episode #15, mebfaber.com, 2016-08-19, read
    aloud by Faber — verified against the episode page): US stocks
    18%, foreign stocks 18% (13.5% developed + 4.5% EM), corporate
    bonds 20%, 30-year bonds 14%, foreign bonds 15%, TIPS 2%,
    commodities 5%, gold 5%, REITs 5%. Sum 102% — normalized
    proportionally (D1). Fund mapping (BestFolio stand-in list
    confirms the first 8; DBC/GLD are the only sensible commodities/
    gold funds): SPY 17.65%, EFA 13.24%, EEM 4.41%, LQD 19.61%,
    TLT 13.73%, BWX 14.71%, TIP 1.96%, DBC 4.90%, GLD 4.90%,
    VNQ 4.90%.
  - Dynamic rules (BestFolio Trinity Lite page + strategy page,
    verified against the retrieved text): "top 5 by average
    1/3/6/12-month returns; each held only above its 10-month SMA,
    else cash (BIL)". The 50/50 static/dynamic split is the
    "As Published" construction (vs Trinity Lite, which is 100%
    dynamic).
  - Published numbers (BestFolio strategy page, verified against
    the retrieved page): 8.9% CAGR / 0.77 Sharpe / -21.5% MaxDD
    from Oct 1987 (full backtest 8.86%, -21.52%, 1987-10-30 ->
    2026-10-26). Faber's full version with value/momentum tilts:
    13.7%/yr, 1973–2015. No trade counts published.
  - Replication status: LABELED RECONSTRUCTION of the published
    rules (not a replication of BestFolio's code — the code is not
    public). The 1987-2008 portion of the published backtest uses
    simulated/index histories for funds that did not exist yet
    (BWX 2007, TIP 2003, VNQ 2004, EEM 2003). This build uses LIVE
    fund data only and validates against the published anchors on
    the overlapping window (~2008-10 onward).
  - What was implemented: monthly month-end closes (AdjClose, total
    return); static half with December resets and intra-year drift;
    dynamic half as specified; 10bp one-way cost on traded notional
    (sum of positive weight changes).
  - Deviations / labeled assumptions: (D1) GMP weights normalized
    from Faber's 102% podcast read (divide by 1.02). (D2) Faber's
    value/momentum tilts on the stock funds are omitted (index funds
    cannot copy them; BestFolio credits them ~2pp/yr) — the build
    therefore tests the implementable core, not Faber's full
    13.7%/yr version. (D3) DBC stands in for the commodities fund
    and GLD for gold (the BestFolio stand-in list confirms the
    first 8 funds; DBC/GLD are the only sensible 9th/10th funds —
    the page text lists "commodities" and "gold" as asset classes).
    (D4) The static half's December reset is implemented as a
    reweight to target at each December month-end. (D5) BIL before
    2007-05-30 earns 0 (labeled; the window starts ~2008-10, so
    this never binds).
  - Validation (this build, live funds only, 2008-10–2026-10, monthly,
    rf=0): 50/50 mode: 217 months, CAGR 7.72% / Sharpe 0.970 /
    MaxDD -14.22%, final 3.84x; months with a BIL sleeve 29.5%.
    Dynamic-only mode: 8.45% / 1.035 / -9.90%, final 4.33x.
    Published (Oct 1987–2026): 8.9% CAGR / 0.77 Sharpe / -21.5%
    MaxDD. CAGR is 1.2pp below the anchor — but the build OMITS
    Faber's value/momentum tilts, which BestFolio credits ~2pp/yr,
    so the gap is SMALLER than the tilts alone would predict (the
    implementable core is, if anything, running ahead of the
    no-tilt expectation). Sharpe (0.970 vs 0.77) and MaxDD
    (-14.22% vs -21.5%) are both BETTER than published, in the
    expected direction: the window starts Oct 2008, excluding the
    1987 crash and the worst GFC leg that supply the published
    drawdown. The dynamic-only mode beats the 50/50 on all three
    metrics — the static half drags on the modern window. VERDICT:
    PARTIAL — directionally consistent with the published anchors
    given the window and the omitted tilts, but not a verification
    (different window, tilts omitted, no trade-count anchor).
  - DISTINCTION FROM strategy_trinity.py: that file is the 3-fund
    VTI/VEU/AGG 200-day-SMA "Three-Asset Trend" — a DIFFERENT
    strategy that happens to share the name (verified by reading
    its docstring 2026-10-27). No other library/sandbox file builds
    Faber's 10-fund 50/50 Trinity (verified by grep 2026-10-27).

ALGORITHM INTUITION:
  Half the portfolio is the world as it is — the global market
  portfolio, rebalanced once a year — and half is the world as it
  is trending: the five funds with the strongest 1-12 month
  momentum, each allowed in only while it sits above its own
  10-month average. The static half guarantees the portfolio always
  owns the market; the dynamic half concentrates into whatever is
  working and steps aside into T-bills when nothing is. The bet is
  that momentum plus a trend filter, applied to a diversified
  10-asset universe, beats the static portfolio on risk-adjusted
  terms without giving up the market's long-run return.

WHEN IT WORKS:
  Broad multi-asset trends where the dynamic half rides the leaders
  (2009-2019: US equities + REITs; 2020-2021: equities + gold);
  crises where the 10-month SMA filter moves dynamic sleeves to
  cash before the worst of the decline.

WHEN IT DOESN'T:
  Choppy range-bound markets where the top-5 ranking churns monthly
  (turnover cost + whipsaw); slow grinds where the 10-month SMA
  lags the turn (the dynamic half holds the leaders into the first
  leg of a decline); and long stretches where the static half's
  bond-heavy weights drag (2022: the static half's 50%+ in bonds
  fell with equities).

PAPER-UNIQUE ITEMS:
  - 10 funds: SPY, EFA, EEM, LQD, TLT, BWX, TIP, DBC, GLD, VNQ.
  - Static half (50%): normalized GMP weights (SPY 17.65%, EFA
    13.24%, EEM 4.41%, LQD 19.61%, TLT 13.73%, BWX 14.71%, TIP
    1.96%, DBC 4.90%, GLD 4.90%, VNQ 4.90%), reset each December.
  - Dynamic half (50%): monthly, top 5 by avg 1/3/6/12m returns;
    each held only above its 10-month SMA, else BIL (10% sleeves).
  - Faber's value/momentum tilts OMITTED (labeled, D2).
  - Monthly, month-end closes; 10bp one-way cost.
  - Published anchors: 8.9% CAGR / 0.77 Sharpe / -21.5% MaxDD
    from Oct 1987 (BestFolio); Faber full version 13.7%/yr
    1973–2015 with tilts.

DRAWDOWN ANATOMY (this build — observed on the live-funds window
2008-10–2026-10; see main() output for figures):
  - Worst (50/50) -14.22%, peak 2021-12 -> trough 2022-09 ->
    recovered 2024-07 (~2.6 years peak-to-recovery). The 2022
    stock-bond drawdown: the static half's 50%+ bond weight fell
    with equities, and the dynamic half's 10-month SMA filter was
    slow to move sleeves to cash, so the portfolio rode both legs
    down together. OBSERVED.
  - Worst (dynamic-only) -9.90%, peak 2015-01 -> trough 2016-01 ->
    recovered 2017-07 (~2.5 years). The 2015-2016 commodity/EM
    selloff: the dynamic half rotated into the falling leaders and
    the SMA filter lagged the turn. OBSERVED.
  Lesson: the 10-month SMA filter is a slow brake — it limits the
  damage but does not prevent the first leg. The static half is
  the 2022 problem: it cannot step aside, by design.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/
    sandbox_strategy_trinitypub.py` (per-mode CAGR/Sharpe/MaxDD +
    dynamic-half cash fraction).
  - Spec: docs/specs/trinitypub.md.
  - Literature: docs/literature/web/bestfolio-trinity-as-published/
    (source.md + retrieved page text + Faber white-paper PDF
    reference; NO full-page PDF of the BestFolio page — the page
    is JS-rendered, see SOURCE).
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

FUNDS = ["SPY", "EFA", "EEM", "LQD", "TLT", "BWX", "TIP", "DBC", "GLD", "VNQ"]
CASH = "BIL"
# Normalized GMP weights (Faber's podcast read, / 1.02 — see D1)
GMP = {
    "SPY": 18 / 102,
    "EFA": 13.5 / 102,
    "EEM": 4.5 / 102,
    "LQD": 20 / 102,
    "TLT": 14 / 102,
    "BWX": 15 / 102,
    "TIP": 2 / 102,
    "DBC": 5 / 102,
    "GLD": 5 / 102,
    "VNQ": 5 / 102,
}
LOOKBACKS = [1, 3, 6, 12]
SMA_LEN = 10
COST_ONE_WAY = 0.001  # 10bp, BestFolio convention

MODE_REGISTRY = {
    "trinity_pub": {
        "label": "50% static GMP (Dec reset) + 50% dynamic top-5 / 10m SMA",
        "tickers": FUNDS + [CASH],
        "static_w": 0.5,
    },
    "trinity_dynamic": {
        "label": "100% dynamic half (top-5 / 10m SMA, 20% sleeves)",
        "tickers": FUNDS + [CASH],
        "static_w": 0.0,
    },
}

_CACHE = {}


def _monthly():
    """Month-end AdjClose for the 10 funds + BIL."""
    if "m" in _CACHE:
        return _CACHE["m"]
    raw = pd.read_parquet(ensure_cache("scoutd_oct2026_daily.parquet"))
    m = pd.DataFrame({t: raw["AdjClose_" + t] for t in FUNDS + [CASH]})
    m = m.resample("ME").last()
    _CACHE["m"] = m
    return m


def _run_monthly(static_w):
    """Monthly strategy returns (indexed by the month HELD)."""
    m = _monthly()
    mret = m.pct_change().fillna(0)
    score = pd.DataFrame(
        {f: np.mean([(m / m.shift(lb))[f] - 1 for lb in LOOKBACKS], axis=0) for f in FUNDS}, index=m.index
    )
    sma10 = m[FUNDS].rolling(SMA_LEN).mean()
    first = score.dropna().index[0]
    months = m.loc[first:]
    n = len(months)
    cols = FUNDS + [CASH]
    idx = {f: i for i, f in enumerate(cols)}
    w = np.zeros((n, len(cols)))
    static_cur = np.array([GMP[f] for f in FUNDS])
    for k in range(n - 1):
        t = months.index[k]
        sc = score.loc[t].dropna()
        ranked = sc.sort_values(ascending=False).index.tolist()
        top5 = ranked[:5]
        dyn = np.zeros(len(cols))
        sleeve = (1.0 - static_w) / 5 if static_w < 1.0 else 0.2
        for f in top5:
            if m.loc[t, f] > sma10.loc[t, f]:
                dyn[idx[f]] = sleeve
            else:
                dyn[idx[CASH]] += sleeve
        # static half: drift within the year, reset each December
        if static_w > 0:
            w_static = np.zeros(len(cols))
            w_static[: len(FUNDS)] = static_cur * static_w
        else:
            w_static = np.zeros(len(cols))
        w[k + 1] = w_static + dyn
        # evolve the static sleeve by this month's returns, then
        # reset to target if the NEXT month-end is a December close
        if static_w > 0:
            r = mret.loc[months.index[k + 1], FUNDS].values
            tot = float((static_cur * (1 + r)).sum())
            static_cur = static_cur * (1 + r) / tot if tot > 0 else static_cur
            if months.index[k + 1].month == 12:
                static_cur = np.array([GMP[f] for f in FUNDS])
    port = pd.Series(np.zeros(n), index=months.index)
    for k in range(1, n):
        gross = float((w[k] * mret.loc[months.index[k], cols].values).sum())
        turnover = float(np.clip(w[k] - w[k - 1], 0, None).sum())
        port.iloc[k] = gross - COST_ONE_WAY * turnover
    port.iloc[0] = 0.0
    cash_frac = float((w[:, -1] > 0).mean())
    return port, months, cash_frac


def _stats(rets):
    r = pd.Series(rets).dropna()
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


class TrinityPubAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="trinity_pub", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown trinitypub mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return TrinityPubAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets, months, cash_frac = _run_monthly(MODE_REGISTRY[self.mode]["static_w"])
        out = type("TrinityPubResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.months = months
        out.cash_frac = cash_frac
        return out


def run_mode(mode):
    return TrinityPubAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("TRINITY AS PUBLISHED — Meb Faber (2016 white paper), via BestFolio")
    print("50% static GMP + 50% dynamic top-5 / 10m SMA (tilts omitted).")
    print("Published: 8.9% CAGR / 0.77 Sharpe / -21.5% MaxDD from Oct 1987")
    print("(Faber full version with tilts: 13.7%/yr, 1973-2015).")
    print("This build: LIVE funds only, window starts ~2008-10.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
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
        print(f"    months with a BIL (cash) sleeve: {res.cash_frac * 100:4.1f}%")
    print("\nDone.")


if __name__ == "__main__":
    main()
