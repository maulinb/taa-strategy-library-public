#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
REGIME-AWARE FACTOR PORTFOLIO (Quanter Lab / Girgin).

A PIT S&P 500 stock portfolio, rebalanced quarterly, holding the
top 30 names by a composite of momentum, quality, and value
percentile ranks -- where the factor WEIGHTS rotate with a
market-regime classifier: momentum-led in calm markets,
quality/value-led in stress.

SOURCE:
  - Serhat Girgin (Quanter Lab), "Hidden Markov Model Against
    the VIX on a Regime-Aware Factor Portfolio" (2026), surfaced
    via Quantocracy 2026-10-18. Source capture:
    docs/literature/web/hmmvix-quanterlab/
    (source.md + page copy; no PDF version exists).
    Sibling build from the same author/source: sandbox
    quanterlab_rocmom (root-ward candidate, separate rule).
  - The published rule (from the article's text):
    * Universe: Point-in-Time S&P 500 constituents.
    * Rebalance quarterly, first trading day of Jan/Apr/Jul/Oct.
    * Per stock: cross-sectional percentile scores for value =
      earnings/price, quality = gross profit / total assets,
      momentum = 12-1 month return.
    * Regime factor weights (Momentum/Quality/Value):
        calm:    54 / 23 / 23
        choppy:  20 / 47 / 33
        stressed: 7 / 53 / 40
    * Top 30 stocks by weighted composite, equal weight, always
      fully invested. 0.1% transaction cost per trade.
    * Regimes, two arms reported separately:
      - VIX rules: latest VIX < 16 calm, >= 25 stressed, else
        choppy.
      - HMM: 3-state Gaussian HMM on S&P 500 daily returns with
        three features (1-day, 5-day, 20-day returns) over a
        trailing 1,500-calendar-day window, refit each quarter
        on data up to that day (no full-sample fitting -- the
        author is explicit); regimes = calm (best return / least
        swing state), stressed (worst state), choppy = the third;
        the current regime is the most recent day's state.
  - Published results (2006-2025, net of the 0.1% cost):
      HMM portfolio:     CAGR 11.1% / Sharpe 0.57 / MaxDD ~-50%
      VIX-rule portfolio: 10.4% / 0.55 / MaxDD ~-54%
      RSP (equal-weight S&P 500 ETF): 9.9% / 0.54 / MaxDD ~-60%
      (all three bottoming 9 Mar 2009).
    Arms disagreed on the regime in 39 of 80 quarters; the
    author's own verdict is that the HMM's lead over the VIX
    rules is within luck -- the two arms are reported as
    SEPARATE MODES, never averaged.
  - What we implemented: the published rule on repo data, with
    labeled adaptations:
      D1 (validation window): 2015+ (first rebalance Jan 2015),
         not the paper's 2006-2025. Momentum needs prices from
         2013; the HMM trailing window reaches back to ~2010.
      D2 (fundamentals frequency -- DATA-DRIVEN, evidence in
         WHERE TO FIND RESULTS): the published design uses
         quarterly fundamentals, but the repo quarterly file
         (data/fundamentals_pit_quarterly.csv) cannot support
         it: 330 symbols, only ~73 with income rows in 2015
         (273 by 2016), most symbols' coverage starting ~2016,
         and some index members absent entirely (AAPL has zero
         rows). The eligibility funnel at Apr 2016 leaves ONE
         usable name. We therefore take value/quality inputs
         from the PIT ANNUAL file (909 symbols, FY1983+):
         latest fiscal year with period-end + 90 days <= signal
         day (annual availability lag; 10-K reality). Factors
         refresh when a new fiscal year lands; rebalances,
         ranks, regime machinery, and the quarterly cadence are
         otherwise the paper's. This staleness works AGAINST
         the strategy (fresher factors can only help rotation),
         so the adaptation is conservative for validation.
      D3 (factor construction): value = fiscal-year net income
         / market cap (FY shares x price at signal day);
         quality = fiscal-year gross profit / fiscal-year total
         assets. (The paper's quarterly versions are TTM
         equivalents of the same ratios.)
      D4 (HMM engine): repo regime_models.fit_gaussian_hmm
         (n_restarts=3) + forward_filter for the causal
         last-day state; state labels assigned per refit from
         state moments (calm = max mean-1d-return per unit vol,
         stressed = min mean-1d-return, choppy = remainder).
         The article does not name its HMM library or seeds;
         label noise across refits is inherent to the design.
      D5 (benchmark): RSP is not in the repo price panel; the
         control mode qreg_ewctrl is a daily-rebalanced
         equal-weight portfolio of PIT S&P 500 members from the
         panel (RSP's tracked index, pre-fee) -- a proxy, and
         labeled as such.
      D6 (universe breadth): the annual fundamentals file
         covers 909 symbols; eligibility is membership INTERSECT
         fundamentals coverage INTERSECT price availability
         (roughly 400+ names per rebalance in the window).

ALGORITHM INTUITION:
  Factor timing usually fails because the timing signal is
  noise; this design sidesteps the question by making the regime
  variable SLOW (quarterly, from a 1,500-day window or a coarse
  VIX grid) and the response GRADED (54/23/23 -> 7/53/40 is a
  tilt, not a switch). The claim worth testing is modest:
  momentum deserves the wheel in calm markets, quality/value in
  stressed ones, and a mechanical classifier captures enough of
  that rotation to beat the equal-weight index it selects from.
  Note the always-fully-invested design: the regime system never
  de-risks the portfolio, it only re-aims it -- MaxDD is
  equity-like in every published window.

WHEN IT WORKS:
  Persistent regimes with trending factors (long calm bulls,
  long stressed bears) -- the quarterly classifier has time to
  be right. The published 2006-2025 sample is rich in both.

WHEN IT DOESN'T:
  Fast regime flips (2020: calm -> stressed -> calm inside two
  quarters) leave the portfolio aimed at the last regime; a
  choppy market that stays choppy pays the classifier's lag with
  no rotation payoff. And in a crash, rotating into quality/value
  at -7% momentum weight still loses equity money -- the paper's
  own MaxDDs (-50%/-54%) prove the point.

PAPER-UNIQUE ITEMS:
  - The exact weight triples (54/23/23, 20/47/33, 7/53/40) and
    the 1,500-day quarterly-refit HMM discipline (explicitly
    causal -- the author refits per quarter on trailing data,
    which most published HMM timing work does not) are the
    paper's fingerprints.
  - The honest self-verdict (HMM lead "within luck", 39/80
    quarters of disagreement) is part of the source; our doc
    preserves it rather than promoting one arm.

DRAWDOWN ANATOMY:
  (All OBSERVED in our 2026-10-23 run, Jan 2015 -> Oct 2026.)
  - Worst episode for BOTH arms: the COVID crash, peak
    2020-02-19 -> trough 2020-03-23, -36.97% (the equal-weight
    control drew -36.24% over the same weeks). Exactly the
    paper's structural point: regime rotation re-aims the
    portfolio, it never de-risks it -- a quarterly classifier
    cannot move inside a five-week crash. [observed]
  - The paper's sample worst (Mar 2009, ~-50%/-54%) is outside
    our 2015+ window; nothing in our window tests the stressed-
    regime rotation through a long bear, which is where the
    design claims its keep. That untested region is the main
    reason the verdict below is PARTIAL rather than stronger.
    [observed -- absence]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_quanterregime.py
    (HMM arm refits quarterly; full run ~7 minutes.)
  - Literature: docs/literature/web/hmmvix-quanterlab/
  - Spec: docs/specs/quanterregime.md
  - Our numbers (run 2026-10-23; net of 0.1%/trade, annual-
    fundamentals adaptation D2, Jan 2015 -> Oct 2026) vs paper
    (quarterly fundamentals, 2006-2025):
      qreg_hmm:    CAGR 12.06% / Sharpe 0.67 / vol 20.24% /
                   MaxDD -36.97%   (paper: 11.1% / 0.57 / ~-50%)
      qreg_vix:    CAGR 13.58% / 0.72 / 20.87% / -36.97%
                   (paper: 10.4% / 0.55 / ~-54%)
      qreg_ewctrl: CAGR 11.01% / 0.72 / 16.35% / -36.24%
                   (paper RSP: 9.9% / 0.54 / ~-60%)
    VERDICT: PARTIAL. The construction's published claim --
    both regime arms beat the equal-weight index they select
    from -- replicates on return (HMM +1.05pp, VIX +2.57pp over
    the control; paper +1.2pp / +0.5pp) but NOT on Sharpe
    (ours 0.67/0.72 vs control 0.72; the arms earn their extra
    return at proportionally extra vol, 20%+ vs 16.35%). The
    arm ORDERING flips (paper HMM > VIX; ours VIX > HMM on
    CAGR and Sharpe alike) -- squarely inside the author's own
    "the HMM lead is within luck" caveat, and our read is the
    same about the reverse. Levels are not comparable (window,
    D2 fundamentals staleness, D5 control proxy). What survives:
    regime-tilted factor rotation is a real, modest return
    tilt, not a risk system.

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
import regime_models as _rm  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

# ============================================================
# QUANTER REGIME MODE REGISTRY
# ============================================================
REGIME_WEIGHTS = {  # Momentum / Quality / Value, per the paper
    "calm": (0.54, 0.23, 0.23),
    "choppy": (0.20, 0.47, 0.33),
    "stressed": (0.07, 0.53, 0.40),
}
N_SELECT = 30
COST_PER_TRADE = 0.001
LAG_DAYS = 90  # D2 annual-fundamentals availability lag
HMM_WINDOW_DAYS = 1500  # calendar days, per the paper

QUANTERREGIME_MODE_REGISTRY = {
    "qreg_hmm": {
        "label": "Regime-aware factor portfolio, HMM regime arm",
        "arm": "hmm",
    },
    "qreg_vix": {
        "label": "Regime-aware factor portfolio, VIX-rules regime arm",
        "arm": "vix",
    },
    "qreg_ewctrl": {
        "label": "Equal-weight PIT S&P 500 control (RSP proxy, D5)",
        "arm": "control",
    },
}
MODE_REGISTRY = QUANTERREGIME_MODE_REGISTRY


def _load_all():
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    px = px[px["SPY"].notna()]
    vix = px["^VIX"].copy()
    spy = px["SPY"].copy()
    mem = pd.read_csv(ensure_cache("membership/sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).astype("datetime64[ns]")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"]).astype("datetime64[ns]")
    cols = sorted(mem["ticker"].unique())
    member = pd.DataFrame(False, index=px.index, columns=cols)
    for _, row in mem.iterrows():
        end = row["date_removed"]
        if pd.isna(end):
            end = px.index[-1]
        seg = px.index[(px.index >= row["date_added"]) & (px.index <= end)]
        if len(seg):
            member.loc[seg, row["ticker"]] = True
    px = px[[c for c in cols if c in px.columns]]
    # D2: ANNUAL fundamentals (the quarterly file cannot support
    # the design -- see docstring). Income + balance merged on
    # (symbol, fiscalYear); date = fiscal period-end.
    a = pd.read_csv(ensure_cache("fundamentals_pit_annual.csv"))
    a["date"] = pd.to_datetime(a["date"]).astype("datetime64[ns]")
    inc = a[a["stmt"] == "income-statement"][
        ["symbol", "fiscalYear", "date", "netIncome", "grossProfit", "weightedAverageShsOut"]
    ].sort_values("date")
    inc = inc.drop_duplicates(["symbol", "fiscalYear"], keep="last")
    bal = a[a["stmt"] == "balance-sheet-statement"][["symbol", "fiscalYear", "totalAssets"]]
    bal = bal.drop_duplicates(["symbol", "fiscalYear"], keep="last")
    mg = inc.merge(bal, on=["symbol", "fiscalYear"], how="left")
    fund = {}
    for sym, g in mg.groupby("symbol"):
        g = g.sort_values("date")
        fund[sym] = {
            "dates": g["date"].values,
            "ni": g["netIncome"].values.astype(float),
            "gp": g["grossProfit"].values.astype(float),
            "sh": g["weightedAverageShsOut"].values.astype(float),
            "ta": g["totalAssets"].values.astype(float),
        }
    return px, vix, member, fund, spy


def _annual_factors(f: dict, asof: pd.Timestamp):
    """Latest FY (ni, gp, shares, TA) usable at `asof` (D2/D3)."""
    ok = f["dates"] + np.timedelta64(LAG_DAYS, "D") <= np.datetime64(asof)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return None
    i = idx[-1]
    ni, gp, sh, ta = f["ni"][i], f["gp"][i], f["sh"][i], f["ta"][i]
    if not (np.isfinite(ni) and np.isfinite(gp) and np.isfinite(sh) and sh > 0 and np.isfinite(ta) and ta > 0):
        return None
    return ni, gp, sh, ta


def _hmm_regime(spy: pd.Series, sig_day: pd.Timestamp) -> str:
    lo = sig_day - pd.Timedelta(days=HMM_WINDOW_DAYS)
    s = spy.loc[lo:sig_day]
    feats = pd.DataFrame({"r1": s.pct_change(), "r5": s.pct_change(5), "r20": s.pct_change(20)}).dropna()
    X = feats.values
    fit = _rm.fit_gaussian_hmm(X, 3, n_restarts=3, seed=0)
    alpha = _rm.forward_filter(X, fit["pi"], fit["A"], fit["means"], fit["covs"])
    cur = int(np.argmax(alpha[-1]))
    m1 = fit["means"][:, 0]
    sd1 = np.sqrt(np.maximum(fit["covs"][:, 0, 0], 1e-12))
    calm = int(np.argmax(m1 / sd1))
    stressed = int(np.argmin(m1))
    labels = {calm: "calm", stressed: "stressed"}
    for k in range(3):
        labels.setdefault(k, "choppy")
    return labels[cur]


def _rebalance_days(px: pd.DataFrame) -> list:
    days = []
    for y in range(2015, 2027):
        for m in (1, 4, 7, 10):
            seg = px.index[(px.index.year == y) & (px.index.month == m)]
            if len(seg):
                days.append(seg[0])
    return days


def _select(px, member, fund, rday, regime):
    pos = px.index.get_loc(rday)
    if pos < 253:
        return pd.Series(dtype=float)
    sig = px.index[pos - 1]
    members = member.columns[member.loc[rday]].tolist()
    wm, wq, wv = REGIME_WEIGHTS[regime]
    rows = {}
    for sym in members:
        if sym not in fund or sym not in px.columns:
            continue
        t = _annual_factors(fund[sym], sig)
        if t is None:
            continue
        ni, gp, sh, ta = t
        p_sig = px.at[sig, sym]
        p_252 = px.iloc[pos - 1 - 252][sym]
        p_21 = px.iloc[pos - 1 - 21][sym]
        if not (np.isfinite(p_sig) and np.isfinite(p_252) and np.isfinite(p_21) and p_252 > 0 and p_21 > 0):
            continue
        mom = p_21 / p_252 - 1.0
        mcap = sh * p_sig
        if mcap <= 0:
            continue
        rows[sym] = {"value": ni / mcap, "quality": gp / ta, "momentum": mom}
    if len(rows) < N_SELECT:
        return pd.Series(dtype=float)
    tab = pd.DataFrame(rows).T
    for c in ("value", "quality", "momentum"):
        tab["r_" + c] = tab[c].rank(pct=True) * 100.0
    tab["composite"] = wm * tab["r_momentum"] + wq * tab["r_quality"] + wv * tab["r_value"]
    top = tab.sort_values("composite", ascending=False).head(N_SELECT)
    return pd.Series(1.0 / N_SELECT, index=top.index)


def run_mode(mode: str) -> pd.Series:
    cfg = QUANTERREGIME_MODE_REGISTRY[mode]
    px, vix, member, fund, spy = _load_all()
    rets = px.pct_change(fill_method=None)
    if cfg["arm"] == "control":
        w = member.astype(float)
        w = w.div(w.sum(axis=1), axis=0)
        port = (w.shift(1) * rets).sum(axis=1)
        return port.loc["2015-01-01":].dropna()
    w = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    costs = {}
    prev = pd.Series(dtype=float)
    first = None
    for rday in _rebalance_days(px):
        pos = px.index.get_loc(rday)
        sig = px.index[pos - 1]
        if cfg["arm"] == "vix":
            v = vix.at[sig]
            regime = "calm" if v < 16 else ("stressed" if v >= 25 else "choppy")
        else:
            regime = _hmm_regime(spy, sig)
        sel = _select(px, member, fund, rday, regime)
        if sel.empty:
            continue
        w.loc[rday, :] = 0.0
        w.loc[rday, sel.index] = sel.values
        union = prev.index.union(sel.index)
        dw = sel.reindex(union).fillna(0.0) - prev.reindex(union).fillna(0.0)
        costs[rday] = COST_PER_TRADE * float(dw.abs().sum())
        prev = sel
        if first is None:
            first = rday
    if first is None:
        raise RuntimeError("quanterregime: no rebalance produced weights")
    w = w.loc[first:].ffill().fillna(0.0)
    w = w.where(member.loc[w.index, w.columns], 0.0)
    port = (w.shift(1) * rets.loc[w.index]).sum(axis=1)
    for rday, c in costs.items():
        after = port.index[port.index > rday]
        if len(after):
            port.loc[after[0]] -= c
    return port.dropna()


def _stats(r: pd.Series) -> dict:
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std() * np.sqrt(252))
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {"cagr": cagr, "sharpe": sharpe, "vol": vol, "maxdd": maxdd, "start": eq.index[0], "end": eq.index[-1]}


if __name__ == "__main__":
    _order = ["qreg_vix", "qreg_ewctrl", "qreg_hmm"]
    for _mode in _order:
        _r = run_mode(_mode)
        _st = _stats(_r)
        print(
            f"{_mode}: {_st['start'].date()}->{_st['end'].date()} "
            f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%}",
            flush=True,
        )
        _eq = (1.0 + _r).cumprod()
        _dd = _eq / _eq.cummax() - 1.0
        _tr = _dd.idxmin()
        _pk = _eq.loc[:_tr].idxmax()
        print(f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd.min():.2%})", flush=True)
