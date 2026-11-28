#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SMIRNOV & SMIRNOV LEVERAGED CLASSIC PORTFOLIO (40/20/40).

A STATIC allocation -- no signal: 40% TQQQ (3x Nasdaq-100) /
20% TMF (3x long Treasuries) / 40% TLT, rebalanced monthly.

SOURCE:
  - Paper: Mikhail Smirnov & Alexander Smirnov, "Robust Leveraged
    ETF Portfolios Extending Classic 40/60 Portfolios and
    Portfolio Insurance" (March 2020 presentation, SSRN).
  - Surfaced and re-validated by CXO Advisory, "Classic
    Stocks-Bonds Portfolios with Leveraged ETFs" (updated
    2026-10-06): CXO's test design is Feb 2010 (TQQQ inception) -
    Aug 2026, monthly adjusted prices, 0.5%-of-amount-traded
    monthly friction. Source capture saved at
    docs/literature/web/smirnov-levclassic-cxo/ (CXO's own current
    findings are paywalled).
  - Published validation targets (the AUTHORS' figures, as quoted
    in CXO's earlier FREE update of the same article, 2021-02-05;
    windows start mid-Aug 2005, so the pre-Feb-2010 segment is
    SIMULATED from the underlying indexes, not traded ETFs):
      since mid-Aug 2005: avg annual return 24.5% / vol 22.8% /
        MaxDD -52%
      since 2013:         32.0% / 21.8% / -33%
      since 2018:         39.2% / 27.5% / -33%
    ("Average annual return" in the source is the arithmetic mean
    of annual returns; we report both CAGR and arithmetic mean.)
  - A conservative sibling variant, 20% TQQQ / 80% TLT monthly,
    appears in the same work (mode smirnov_2080).
  - What we implemented: the two published allocations on REAL
    ETF prices only (data/taa_prices.csv), monthly rebalance,
    gross of costs in the headline (CXO's 0.5%-of-traded friction
    noted as a sensitivity, not applied -- monthly turnover of a
    static leveraged mix is small but the 2022-style drift months
    are not).
  - Our deviations:
      D1 (window): real ETFs start at TQQQ inception
         (2010-02-11); first rebalance 2010-02-26, returns from
         Mar 2010. The authors' 2005 start is simulated -- we do
         not simulate leveraged ETFs from underlying indexes.
      D2 (placement): this is a static allocation, not a strategy
         with a signal; it is filed in the sandbox as a strategy
         file for validation purposes. Its natural long-term home
         may be lazy_portfolios.py -- that placement is Maulin's
         call (flagged in the 2026-10-23 deep-hunt findings).

ALGORITHM INTUITION:
  The classic 40/60 (equities/bonds) is extended by leveraging
  BOTH legs 3x on the equity side and partially on the bond side:
  40% in a 3x equity fund approximates 120% equity exposure while
  freeing capital for a 60% bond sleeve (20% of it itself 3x).
  The bet is the 2010s regime itself: equities and long-duration
  bonds positively returning together, with monthly rebalancing
  harvesting the volatility of two leveraged legs that (in that
  regime) rarely crash simultaneously. It is a regime allocation
  wearing a static costume -- which the drawdown anatomy shows.

WHEN IT WORKS:
  Disinflationary growth regimes (2010-2021): stocks up, yields
  down or flat, both leveraged legs pay; monthly rebalancing
  sells whichever leg ran.

WHEN IT DOESN'T:
  Inflationary tightening (2022): stocks and long bonds fall
  TOGETHER and both legs are leveraged -- the portfolio's worst
  episode by construction. Also any sustained equity bear with
  rising yields, and high-vol sideways markets where 3x decay
  bleeds both legs.

PAPER-UNIQUE ITEMS:
  - The specific 40/20/40 weights and the monthly cadence are the
    authors'; nothing in the library holds this mix (grep: no
    TQQQ in lazy_portfolios.py; strategy_hfea_real.py is 55/45
    UPRO/TMF; strategy_triplet15x.py is a different family).
  - It is the library's only STATIC leveraged stock/bond mix
    validated against published figures (HFEA is community-lore,
    not a paper).

DRAWDOWN ANATOMY:
  (All OBSERVED in our 2026-10-23 real-ETF run.)
  - 40/20/40 worst: -62.66%, peak 2021-12-27 -> trough 2022-11-09
    -- the 2022 inflationary tightening: equities and long bonds
    fell together, both legs leveraged, monthly rebalancing kept
    buying both down. This episode is OUTSIDE the authors'
    sample (their windows end Mar 2020) and is exactly the
    failure the allocation's design invites. [observed]
  - On the authors' own sample the worst episode is the COVID
    crash: -30.18% (peak 2020-02-19 -> trough 2020-03-18),
    matching their published -33% MaxDD for the since-2013 and
    since-2018 windows. [observed]
  - 20/80 sibling worst: -45.25%, same 2021-12 -> 2022-11
    mechanism at lower leverage. The unlevered 60/40 control's
    worst is the GFC (-29.92%, 2007-12 -> 2009-03). [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_smirnovlev.py
  - Literature: docs/literature/web/smirnov-levclassic-cxo/
    (source.md + page text; SSRN presentation PDF not capturable
    anonymously -- logged 2026-10-23).
  - Spec: docs/specs/smirnovlev.md
  - Our numbers (run 2026-10-23; monthly rebalance, gross, real
    ETFs) -- authors' sample windows first:
      2013 -> Mar 2020:  arith 27.33% / vol 21.62% / MaxDD -30.18%
                         (authors: 32.0% / 21.8% / -33%)
      2018 -> Mar 2020:  arith 35.84% / vol 28.08% / MaxDD -30.18%
                         (authors: 39.2% / 27.5% / -33%)
      FULL real-ETF sample (Mar 2010 -> Oct 2026):
        smirnov_402040:  CAGR 22.31% / arith 27.07% / Sharpe 0.91
                         / vol 25.83% / MaxDD -62.66%
        smirnov_2080:    CAGR 12.84% / arith 14.35% / Sharpe 0.87
                         / vol 15.20% / MaxDD -45.25%
        smirnov_ctrl6040 (from Jul 2002): CAGR 8.95% / Sharpe
                         0.84 / vol 10.98% / MaxDD -29.92%
    VERDICT: VALIDATED-structural on the authors' sample -- vol
    and MaxDD reproduce almost exactly and returns land within
    ~3-5pp (residual: their pre-2010 segment is simulated and
    their arithmetic conventions differ slightly). BUT the
    published risk profile is sample-bound: extended through
    2022, the 40/20/40's MaxDD is -62.66%, roughly double the
    advertised -33%. The allocation is real; its marketing
    window ended the month before its regime did.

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

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from data.ensure_cache import ensure_cache  # noqa: E402

# ============================================================
# SMIRNOV MODE REGISTRY
# ============================================================
SMIRNOV_MODE_REGISTRY = {
    "smirnov_402040": {
        "label": "Smirnov leveraged classic: 40% TQQQ / 20% TMF / 40% TLT, monthly rebalance",
        "weights": {"TQQQ": 0.40, "TMF": 0.20, "TLT": 0.40},
        "tickers": {"TQQQ": "TQQQ", "TMF": "TMF", "TLT": "TLT"},
    },
    "smirnov_2080": {
        "label": "Smirnov conservative sibling: 20% TQQQ / 80% TLT, monthly rebalance",
        "weights": {"TQQQ": 0.20, "TLT": 0.80},
        "tickers": {"TQQQ": "TQQQ", "TLT": "TLT"},
    },
    "smirnov_ctrl6040": {
        "label": "Unlevered 60/40 control: 60% SPY / 40% TLT, monthly rebalance (context, not from the paper)",
        "weights": {"SPY": 0.60, "TLT": 0.40},
        "tickers": {"SPY": "SPY", "TLT": "TLT"},
    },
}
MODE_REGISTRY = SMIRNOV_MODE_REGISTRY


def _load_panel(tickers):
    path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    px = px[list(tickers)]
    px = px[px["TQQQ"].notna()] if "TQQQ" in px.columns else px[px.iloc[:, 0].notna()]
    return px


def run_mode(mode: str) -> pd.Series:
    cfg = SMIRNOV_MODE_REGISTRY[mode]
    wts = cfg["weights"]
    px = _load_panel(wts.keys())
    rets = px.pct_change(fill_method=None)
    # Weights reset at each month-end close; held through next month.
    target_vec = np.array([wts.get(c, 0.0) for c in px.columns])
    me = px.resample("ME").last().index
    me = [d for d in me if d in px.index]
    w = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    w.loc[me, :] = target_vec
    # Start at the first month-end where every asset has a price.
    first = None
    for d in me:
        if px.loc[d].notna().all():
            first = d
            break
    w = w.loc[first:].ffill()
    port = (w.shift(1) * rets.loc[first:]).sum(axis=1)
    return port.dropna()


def _stats(r: pd.Series) -> dict:
    eq = (1.0 + r).cumprod()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std() * np.sqrt(252))
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    annual = eq.resample("YE").last().pct_change()
    amean = float(annual.mean()) if len(annual) > 1 else float("nan")
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "vol": vol,
        "maxdd": maxdd,
        "amean": amean,
        "start": eq.index[0],
        "end": eq.index[-1],
    }


if __name__ == "__main__":
    for _mode in SMIRNOV_MODE_REGISTRY:
        _r = run_mode(_mode)
        _st = _stats(_r)
        print(
            f"{_mode}: {_st['start'].date()}->{_st['end'].date()} "
            f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%} "
            f"ArithMean={_st['amean']:.2%}"
        )
        for _since in ["2013-01-01", "2018-01-01"]:
            _sub = _r.loc[_since:]
            _ss = _stats(_sub)
            print(
                f"   since {_since[:4]}: CAGR={_ss['cagr']:.2%} "
                f"Vol={_ss['vol']:.2%} MaxDD={_ss['maxdd']:.2%} "
                f"ArithMean={_ss['amean']:.2%}"
            )
        _eq = (1.0 + _r).cumprod()
        _dd = _eq / _eq.cummax() - 1.0
        _tr = _dd.idxmin()
        _pk = _eq.loc[:_tr].idxmax()
        print(f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd.min():.2%})")
