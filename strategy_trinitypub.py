#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRINITY AS PUBLISHED (DYNAMIC-ONLY) — Meb Faber, "The Trinity Portfolio"
(2016 white paper), as catalogued by BestFolio ("Trinity As Published").
The dynamic momentum sleeve only: monthly, rank all 10 funds by the
average of their 1/3/6/12-month total returns, take the top 5; each
selected fund is held (20% sleeve) only if its close is above its
10-month SMA, otherwise that sleeve goes to T-bills (BIL). Faber's
value/momentum tilts on the stock funds are OMITTED — index funds
cannot copy them, and BestFolio credits them ~2pp/yr (labeled, D2).
10bp one-way cost (BestFolio convention).

DYNAMIC-ONLY PROMOTION (2026-10-27, Maulin's order): the sandbox
built TWO modes — 'trinity_pub' (50% static GMP + 50% dynamic,
measured 7.72% CAGR / 0.970 Sharpe / -14.22% MaxDD) and
'trinity_dynamic' (100% dynamic, 8.45% / 1.035 / -9.90%). Only
'trinity_dynamic' was promoted: it beats the 50/50 blend on all
three metrics, so the static half was dropped, not carried over.
The 50/50 blend was measured, not promoted — its numbers are
recorded here and in docs/specs/trinitypub.md for the record, and
no blend mode exists in this file.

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
    proportionally (D1). These weights defined the STATIC half of
    the 50/50 blend and are NOT used by the promoted dynamic-only
    mode; they are recorded here because they define the 10-fund
    universe. Fund mapping (BestFolio stand-in list confirms the
    first 8; DBC/GLD are the only sensible commodities/gold
    funds): SPY 17.65%, EFA 13.24%, EEM 4.41%, LQD 19.61%,
    TLT 13.73%, BWX 14.71%, TIP 1.96%, DBC 4.90%, GLD 4.90%,
    VNQ 4.90%.
  - Dynamic rules (BestFolio Trinity Lite page + strategy page,
    verified against the retrieved text): "top 5 by average
    1/3/6/12-month returns; each held only above its 10-month SMA,
    else cash (BIL)". The 50/50 static/dynamic split is the
    "As Published" construction (vs Trinity Lite, which is 100%
    dynamic) — the promoted mode follows the Trinity Lite
    construction, i.e. the dynamic half at full weight.
  - Published numbers (BestFolio strategy page, verified against
    the retrieved page): 8.9% CAGR / 0.77 Sharpe / -21.5% MaxDD
    from Oct 1987 (full backtest 8.86%, -21.52%, 1987-10-30 ->
    2026-10-26). Faber's full version with value/momentum tilts:
    13.7%/yr, 1973–2015. No trade counts published.
  - Replication status: LABELED RECONSTRUCTION of the published
    rules (not a replication of BestFolio's code — the code is not
    public). Do NOT claim the published 8.9% CAGR / 0.77 Sharpe /
    -21.5% MaxDD as a replication: our window is 2008–2026, which
    excludes the 1987 crash and the worst GFC leg, and Faber's
    value/momentum tilts are omitted. The build is a partial
    reconstruction, not a verified replication. The 1987-2008
    portion of the published backtest uses simulated/index
    histories for funds that did not exist yet (BWX 2007, TIP
    2003, VNQ 2004, EEM 2003). This build uses LIVE fund data
    only and validates against the published anchors on the
    overlapping window (~2008-10 onward).
  - What was implemented: monthly month-end closes (AdjClose, total
    return); dynamic half as specified, at full weight (20%
    sleeves); 10bp one-way cost on traded notional (sum of
    positive weight changes).
  - Deviations / labeled assumptions: (D1) GMP weights normalized
    from Faber's 102% podcast read (divide by 1.02) — recorded
    for the universe definition; the promoted mode holds no
    static sleeve. (D2) Faber's value/momentum tilts on the stock
    funds are omitted (index funds cannot copy them; BestFolio
    credits them ~2pp/yr) — the build therefore tests the
    implementable core, not Faber's full 13.7%/yr version. (D3)
    DBC stands in for the commodities fund and GLD for gold (the
    BestFolio stand-in list confirms the first 8 funds; DBC/GLD
    are the only sensible 9th/10th funds — the page text lists
    "commodities" and "gold" as asset classes). (D4) BIL before
    2007-05-30 earns 0 (labeled; the window starts ~2008-10, so
    this never binds).
  - Validation (this build, live funds only, 2008-10–2026-10, monthly,
    rf=0): dynamic-only mode: 217 months, CAGR 8.45% / Sharpe
    1.035 / MaxDD -9.90%, final 4.33x; months with a BIL sleeve
    29.5%. 50/50 blend (measured, NOT promoted): 7.72% / 0.970 /
    -14.22%, final 3.84x. Published (Oct 1987–2026): 8.9% CAGR /
    0.77 Sharpe / -21.5% MaxDD. The dynamic-only CAGR is 0.45pp
    below the anchor — but the build OMITS Faber's value/momentum
    tilts, which BestFolio credits ~2pp/yr, so the gap is SMALLER
    than the tilts alone would predict (the implementable core
    is, if anything, running ahead of the no-tilt expectation).
    Sharpe (1.035 vs 0.77) and MaxDD (-9.90% vs -21.5%) are both
    BETTER than published, in the expected direction: the window
    starts Oct 2008, excluding the 1987 crash and the worst GFC
    leg that supply the published drawdown. VERDICT: PARTIAL —
    directionally consistent with the published anchors given the
    window and the omitted tilts, but not a verification
    (different window, tilts omitted, no trade-count anchor).
  - DISTINCTION FROM strategy_trinity.py: that file is the 3-fund
    VTI/VEU/AGG 200-day-SMA "Three-Asset Trend" — a DIFFERENT
    strategy that happens to share the name (verified by reading
    its docstring 2026-10-27). No other library/sandbox file builds
    Faber's 10-fund Trinity dynamic sleeve (verified by grep
    2026-10-27).
  - RUNNER ENCODING: the library runner recomputes returns from
    B/X with no per-month cost term, so returning the real B/X
    would print GROSS numbers in the runner — hiding the 10bp
    cost the validation targets are net of. run() therefore
    returns a synthetic single-column B/X (B = 1.0 on
    "TRINITYPUB", X = 1 + net monthly return; etfrot / techrot /
    Schwarz-Darvas precedent): the runner reproduces the
    standalone net equity EXACTLY — B is the constant 1.0, so the
    runner's B.shift(1) is a no-op except on the first row, whose
    standalone return is 0 anyway (no executed position yet).
    The real per-name decision weights are in res.weights;
    runner tax stats for this mode are computed on the synthetic
    B and are not meaningful — disclosed in the spec.

ALGORITHM INTUITION:
  Own whatever is trending, and step aside into T-bills when it
  stops. Each month, rank ten diversified funds — US and foreign
  stocks, corporate and government bonds, TIPS, commodities, gold,
  REITs — by the average of their 1/3/6/12-month returns, take the
  five strongest, and hold each (20% sleeve) only while it sits
  above its own 10-month average; a leader that falls below its
  average is swapped for T-bills until it recovers. The bet is
  that momentum plus a trend filter, applied to a diversified
  10-asset universe, beats a static portfolio on risk-adjusted
  terms: concentration into what is working, with an automatic
  exit when the trend breaks. There is no static anchor in the
  promoted mode — the portfolio is fully dynamic, so it can sit
  entirely in T-bills when no fund clears its trend filter.

WHEN IT WORKS:
  Broad multi-asset trends where the dynamic sleeve rides the
  leaders (2009-2019: US equities + REITs; 2020-2021: equities +
  gold); crises where the 10-month SMA filter moves sleeves to
  cash before the worst of the decline (the dynamic-only mode's
  worst drawdown is -9.90% vs -14.22% for the 50/50 blend, which
  could not step its static half aside in 2022).

WHEN IT DOESN'T:
  Choppy range-bound markets where the top-5 ranking churns monthly
  (turnover cost + whipsaw); slow grinds where the 10-month SMA
  lags the turn (the sleeve holds the leaders into the first leg
  of a decline — see the 2015-2016 episode); and stretches where
  every fund sits below its 10-month average and the portfolio
  earns T-bill returns while markets recover.

PAPER-UNIQUE ITEMS:
  - 10 funds: SPY, EFA, EEM, LQD, TLT, BWX, TIP, DBC, GLD, VNQ.
  - Dynamic only (promoted mode): monthly, top 5 by avg 1/3/6/12m
    returns; each held (20% sleeve) only above its 10-month SMA,
    else BIL. No static sleeve.
  - 50/50 static/dynamic blend: MEASURED (7.72% / 0.970 /
    -14.22%), NOT promoted — no blend mode exists in this file.
  - Faber's value/momentum tilts OMITTED (labeled, D2).
  - Monthly, month-end closes (last TRADING day of the month,
    §2.2); 10bp one-way cost.
  - Published anchors: 8.9% CAGR / 0.77 Sharpe / -21.5% MaxDD
    from Oct 1987 (BestFolio); Faber full version 13.7%/yr
    1973–2015 with tilts.

DRAWDOWN ANATOMY (dynamic-only mode — observed on the live-funds
window 2008-10–2026-10; see main() output for figures):
  1. Worst -9.90%, peak 2015-01 -> trough 2016-01 -> recovered
     2017-07 (~2.5 years peak-to-recovery). The 2015-2016
     commodity/EM selloff: the sleeve rotated into the falling
     leaders and the SMA filter lagged the turn. OBSERVED.
  2. -7.87%, peak 2018-01 -> trough 2018-12 -> recovered 2019-08.
     The 2018 Q4 selloff: leaders fell together late in the year
     and the filter moved sleeves to cash only after the decline
     was underway. OBSERVED.
  3. -7.41%, peak 2021-12 -> trough 2023-02 -> recovered 2024-03.
     The 2022 stock-bond drawdown: with no static anchor the
     sleeve still held bond and equity leaders into the joint
     decline before the SMA filter stepped aside. OBSERVED.
  Lesson: the 10-month SMA filter is a slow brake — it limits
  the damage but does not prevent the first leg. The dynamic-only
  mode's worst drawdown (-9.90%) is shallower than the 50/50
  blend's (-14.22%, 2021-12 -> 2022-09, recovered 2024-07)
  precisely because it CAN step aside, by design.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row added by the
    promotion coordinator, 2026-10-27; key on the mode name
    'trinity_dynamic', NOT the row number).
  - Strategy-specific: run `python3 strategy_trinitypub.py`
    (dynamic-only CAGR/Sharpe/MaxDD + cash-sleeve fraction).
  - Runner validation (2026-10-27, FILE_FILTER with gem4 as
    control + solo --strategy confirmatory run, both exit 0,
    0 omitted): runner trinity_dynamic 8.49% CAGR / 1.036 Sharpe /
    -9.90% MaxDD vs standalone 8.45% / 1.035 / -9.90%; equity
    IDENTICAL (max rebased diff 0.0, final 4.3337x both); MaxDD
    identical; CAGR differs only by the §7.1 calendar-year
    annualization convention. See
    data/final_summary_report.strategy_trinitypub.csv.
  - Spec: docs/specs/trinitypub.md (dynamic-only).
  - Literature: docs/literature/web/bestfolio-trinity-as-published/
    (source.md + retrieved page text + Faber white-paper PDF
    reference; NO full-page PDF of the BestFolio page — the page
    is JS-rendered, see SOURCE).
  - Data: data/scoutd_oct2026_daily.parquet via ensure_cache
    (AdjClose, daily, 1993-01-29–2026-10-27), resampled to
    month-end closes.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE)) if os.path.basename(_HERE) == "sandbox" else _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads
# the scoutd daily panel (data/scoutd_oct2026_daily.parquet, builder
# data/pull_scoutd_oct2026.py). SELF_LOADING: the runner's panel is
# ignored by run().
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["scoutd_oct2026_daily.parquet"],
    "csv": [],
}

# Ticker roles are per-algorithm (§2.5). Dict order IS the engine
# order (fund list + cash).
FUNDS = ["SPY", "EFA", "EEM", "LQD", "TLT", "BWX", "TIP", "DBC", "GLD", "VNQ"]
CASH = "BIL"
LOOKBACKS = [1, 3, 6, 12]
SMA_LEN = 10
COST_ONE_WAY = 0.001  # 10bp, BestFolio convention

MODE_REGISTRY = {
    "trinity_dynamic": {
        "label": "100% dynamic half (top-5 / 10m SMA, 20% sleeves)",
        "tickers": {
            "us_equity": "SPY",
            "intl_developed": "EFA",
            "emerging": "EEM",
            "corp_bonds": "LQD",
            "long_bonds": "TLT",
            "intl_bonds": "BWX",
            "tips": "TIP",
            "commodities": "DBC",
            "gold": "GLD",
            "reits": "VNQ",
            "cash": "BIL",
        },
    },
}

_CACHE = {}


def _monthly():
    """Month-end AdjClose for the 10 funds + BIL.

    Labels are the last TRADING day of each month (§2.2):
    resample("ME").last() takes the last trading day's close but
    labels it with the calendar month-end, so relabel to the last
    trading day present in the daily index. Values (and therefore
    every return) are unchanged by the relabel.
    """
    if "m" in _CACHE:
        return _CACHE["m"]
    raw = pd.read_parquet(ensure_cache("scoutd_oct2026_daily.parquet"))
    m = pd.DataFrame({t: raw["AdjClose_" + t] for t in FUNDS + [CASH]})
    m = m.resample("ME").last()
    last_trading = raw.index.to_series().groupby(raw.index.to_period("M")).tail(1)
    m.index = pd.DatetimeIndex(last_trading.values)
    _CACHE["m"] = m
    return m


def _run_monthly():
    """Monthly dynamic-only strategy returns (indexed by the month HELD).

    Decision at month-end k (top-5 by avg 1/3/6/12m returns, each held
    at 20% only above its 10-month SMA, else BIL) is held during
    month k+1. Returns are net of the 10bp one-way cost on traded
    notional (sum of positive weight changes).
    """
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
    for k in range(n - 1):
        t = months.index[k]
        sc = score.loc[t].dropna()
        ranked = sc.sort_values(ascending=False).index.tolist()
        top5 = ranked[:5]
        dyn = np.zeros(len(cols))
        for f in top5:
            if m.loc[t, f] > sma10.loc[t, f]:
                dyn[idx[f]] = 0.2
            else:
                dyn[idx[CASH]] += 0.2
        w[k + 1] = dyn
    port = pd.Series(np.zeros(n), index=months.index)
    for k in range(1, n):
        gross = float((w[k] * mret.loc[months.index[k], cols].values).sum())
        turnover = float(np.clip(w[k] - w[k - 1], 0, None).sum())
        port.iloc[k] = gross - COST_ONE_WAY * turnover
    port.iloc[0] = 0.0
    cash_frac = float((w[:, -1] > 0).mean())
    # Decision-date-aligned weights: w[k+1] was decided at months[k].
    weights = pd.DataFrame(w[1:], index=months.index[:-1], columns=cols)
    return port, months, cash_frac, weights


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


class TrinityPubResults:
    """run() output: synthetic runner-facing B/X plus the real weights."""

    def __init__(self, B, X, equity, weights, port_ret, cash_frac):
        self.B = B
        self.X = X
        self.equity = equity
        self.weights = weights
        self.port_ret = port_ret
        self.cash_frac = cash_frac


class TrinityPubAlgo(Algo):
    """Trinity As Published, dynamic-only mode (Faber 2016 via BestFolio)."""

    SELF_LOADING = True

    def __init__(self, mode="trinity_dynamic", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown trinitypub mode: {mode}")
        self.mode = mode
        self.config = config

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown trinitypub mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()  # COPY the dict (§2.6)
        cfg["tickers"] = dict(cfg["tickers"])  # COPY nested dicts too
        kwargs.pop("mode", None)
        return TrinityPubAlgo(mode=mode, config=cfg, **kwargs)

    def run(self, price_df=None):
        """Run the dynamic-only engine; return runner-facing results.

        The runner's panel is ignored (SELF_LOADING): the engine
        self-loads the scoutd daily panel and works in months.
        B/X are the synthetic single-column encoding (see RUNNER
        ENCODING in the module docstring): B = 1.0 on "TRINITYPUB",
        X = 1 + net monthly return, so the runner reproduces the
        standalone net equity exactly. The real per-name
        decision-date-aligned weights are in res.weights.
        """
        port, months, cash_frac, weights = _run_monthly()
        equity = (1 + port).cumprod()
        # Synthetic runner encoding (etfrot precedent): constant B
        # makes the runner's B.shift(1) a no-op except on the first
        # row, whose standalone return is 0 (no position yet).
        X_r = (1.0 + port).to_frame("TRINITYPUB")
        B_r = pd.DataFrame(1.0, index=port.index, columns=["TRINITYPUB"])
        return TrinityPubResults(B=B_r, X=X_r, equity=equity, weights=weights, port_ret=port, cash_frac=cash_frac)


def run_mode(mode="trinity_dynamic"):
    return TrinityPubAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("TRINITY AS PUBLISHED (DYNAMIC-ONLY) — Meb Faber (2016), via BestFolio")
    print("100% dynamic top-5 / 10m SMA, 20% sleeves (tilts omitted).")
    print("Published: 8.9% CAGR / 0.77 Sharpe / -21.5% MaxDD from Oct 1987")
    print("(Faber full version with tilts: 13.7%/yr, 1973-2015).")
    print("This build: LIVE funds only, window starts ~2008-10.")
    print("50/50 blend measured 7.72%/0.970/-14.22% — NOT promoted.")
    print("=" * 76)
    res = run_mode("trinity_dynamic")
    st = _stats(res.port_ret)
    assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
    print(f"\n--- trinity_dynamic — {MODE_REGISTRY['trinity_dynamic']['label']} ---")
    print(
        f"  window {res.equity.index[0].date()}–{res.equity.index[-1].date()}  "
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
