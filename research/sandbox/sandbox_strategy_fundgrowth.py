#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FUNDAMENTAL GROWTH (Arnott, Brightman, Harvey, Nguyen & Shakernia).

A fundamentally-weighted growth index: rank firms by their 5-year
growth in R&D, Sales, and Gross Profit (per share, scaled by
lagged sales), hold the top names weighted by the dollar size of
that growth, rebalance annually each March.

SOURCE:
  - Paper: Rob Arnott, Christopher Brightman, Campbell R. Harvey,
    Vitali Nguyen & Ardi Shakernia, "Fundamental Growth",
    Financial Analysts Journal 82(2), 2026 (PUBLISHED, open
    access). DOI 10.1080/0015198X.2026.2627219. PDF saved:
    docs/literature/arnott_brightman_harvey_nguyen_shakernia_
    fundamental_growth_2026.pdf (complete verified copy; first
    download was truncated and replaced 2026-10-23).
  - The published rule (paper Strategy Design section):
    * Universe: top 98% of US-listed equities by market cap.
    * Growth rate per metric m in {R&D, Sales, Gross Profits}:
      the 5-year change in the PER-SHARE metric scaled by lagged
      sales, Delta5(X_ps) / Sales_{t-5}. (The paper scales by
      lagged sales because sales is comparatively stable and
      rarely negative; per-share basis avoids rewarding pure
      issuance.)
    * Composite growth rate = average of the cross-sectional
      Z-scores of the three metric growth rates. Missing R&D is
      treated as ZERO growth BEFORE standardization (most firms
      report no R&D; the paper does not drop them).
    * FG1000: hold the top 1,000 firms by composite rate.
    * Weights = growth MAGNITUDE: for each metric, firm i's
      positive dollar 5-year change Delta5(X)^+_i normalized by
      the universe sum; the stock weight is the average of its
      three metric-weights. Floors at zero: shrinkers get no
      weight from that metric.
    * Rebalance annually each MARCH, on accounting data through
      the prior December (a real availability lag).
  - Published results (paper Table 3, Mar 1969 - Dec 2024):
      FG1000:     12.4% return / 16.5% vol / Sharpe 0.47 /
                  MaxDD -48.5% / CAPM alpha 1.6% (t=3.54) /
                  turnover 17%
      CW1000:     10.6% / 0.39 / -49.9%
      CW Growth:  10.7% / 0.35 / -63.7%
      Single-metric variants: R&D-only 12.8%/0.45, Sales-only
      12.2%/0.46, GP-only 12.1%/0.46 (full-period Sharpes).
  - What we implemented: the published construction on our PIT
    data, with these labeled adaptations:
      D1 (universe): PIT S&P 500 membership (data/membership/
         sp500.csv) intersected with data/fundamentals_pit_
         annual.csv (909 symbols) and the taa_prices panel --
         roughly 450 eligible names in recent decades vs the
         paper's top-98%-of-market universe. fg1000_adapt holds
         the top 200 by composite rate, fg500_adapt the top 100
         (approximately FG500 selectivity), preserving the
         paper's selection RATIOS on our smaller universe.
      D2 (scaling): growth rate computed in per-share space
         throughout -- Delta5(X_ps) / Sales_ps,t-5 -- which is
         the per-share-consistent reading of "scaled by lagged
         sales" (the paper's universe spans share counts where
         the distinction is second-order). Weights use dollar
         changes Delta5(X_ps) * shares_t as the paper specifies.
      D3 (availability): fundamentals file carries no filing
         date (FMP period-end only, house-known limitation);
         fiscal year FY is used at the March rebalance of FY+1,
         i.e. >= ~3 months after a December fiscal year-end,
         matching the paper's March-on-prior-December design.
      D4 (delistings): held names with a missing panel return
         contribute 0 that day (panel-sum convention, same as
         hqm); the repo panel is the standard adjusted panel.
      D5 (costs): gross. Paper turnover 17%/yr implies small
         cost drag at institutional rates; not modeled.

ALGORITHM INTUITION:
  Fundamental indexing (Arnott's RAFI lineage) weights by
  economic footprint instead of price. This variant asks a
  different question: not "how big is the firm" but "how fast is
  its FUNDAMENTAL footprint growing" -- and then weights by the
  SIZE of that growth, so a firm must be both fast-growing AND
  economically material to matter. It is a growth strategy that
  structurally refuses to pay up for growth: selection is on
  realized accounting growth, never on multiples, and the
  magnitude weighting tilts toward mega-cap compounders rather
  than speculative small growers. The mirror image of value's
  "cheap" is here "already proven, still compounding".

WHEN IT WORKS:
  Long expansions where reported fundamentals compound steadily
  and mega-cap growers keep delivering (much of 1985-2024 in the
  paper's sample). The March rebalance + 5-year window makes it
  slow and low-turnover (17%) -- it rides multi-year fundamental
  trends rather than trading them.

WHEN IT DOESN'T:
  Growth-stock manias where price runs far ahead of delivered
  fundamentals (it will underweight the mania -- the paper's CW
  Growth index lost -63.7% peak-to-trough in the dot-com
  bust; FG1000's -48.5% was shallower but still equity-like), and
  sharp rotations where last-5-years growers become this-year's
  casualties (energy/commodity cycles, rate-shock growth
  de-ratings). A 5-year backward window cannot see a growth
  story ending until years after it ends.

PAPER-UNIQUE ITEMS:
  - Scaling growth by LAGGED SALES (not by the metric's own base)
    and averaging Z-SCORES across three metrics are the paper's
    exact construction; the zero-before-standardization rule for
    missing R&D is explicit and unusual (most screens would drop
    or separately bucket non-reporters).
  - Weights from growth MAGNITUDE (dollar change, floored at 0,
    universe-normalized per metric, then averaged) -- neither
    equal weight nor cap weight nor score weight.
  - The library has RAFI-style size-weighted fundamental indexes
    and profitability/quality factors, but no growth-rate-
    selected, growth-magnitude-weighted build. This is the first.

DRAWDOWN ANATOMY:
  (All OBSERVED in our 2026-10-23 run, Mar 1996 -> Oct 2026.)
  - Worst episode for all three modes: the GFC, peak 2007-10-10
    -> trough 2009-03-09: fg1000_adapt -52.14%, fg500_adapt
    -54.73%, cap control -53.09%. A fundamentally-selected
    growth book is still an equity book in a liquidation; the
    paper's FG1000 MaxDD over 1969-2024 was -48.5%, same species.
    [observed]
  - The strategy did NOT dodge 2000-02 by construction either
    (5-year fundamental growers in March 2000 were precisely the
    dot-com compounders); its protection is relative (selection
    on DELIVERED growth), not absolute. [inferred from the
    construction + control comparison]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_fundgrowth.py
  - Literature: docs/literature/arnott_brightman_harvey_nguyen_
    shakernia_fundamental_growth_2026.pdf
  - Spec: docs/specs/fundgrowth.md
  - Our numbers (run 2026-10-23; PIT S&P 500 ∩ fundamentals,
    gross, Mar 1996 -> Oct 2026) vs paper (top-98% universe,
    Mar 1969 - Dec 2024):
      fg1000_adapt:  14.20% / Sharpe 0.80 / vol 18.73% /
                     MaxDD -52.14%
      fg500_adapt:   15.03% / 0.80 / 20.08% / -54.73%
      fg_capwt_ctrl: 12.68% / 0.71 / 19.61% / -53.09%
      paper FG1000:  12.4% / 0.47 / 16.5% / -48.5%
      paper CW1000:  10.6% / 0.39 / -49.9%
    VERDICT: PARTIAL (structural). The paper's central ordering
    replicates on our universe: fundamental-growth selection
    beats the same-universe cap-weighted control by +1.52pp
    CAGR and +0.09 Sharpe (paper: +1.8pp, +0.08) and the more
    selective variant earns more (fg500 > fg1000). Levels are
    NOT comparable: our window (1996-2026) is a stronger
    large-cap era than the paper's 1969-2024, our universe is
    the S&P 500 rather than the top 98% of the market, and our
    vol runs ~2pp higher for the same reason. The mechanism --
    selection on delivered fundamental growth, magnitude
    weighting -- survives contact with PIT data.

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
# FUNDGROWTH MODE REGISTRY
# ============================================================
FUNDGROWTH_MODE_REGISTRY = {
    "fg1000_adapt": {
        "label": "Fundamental Growth top-200 of eligible PIT "
        "universe (FG1000 selectivity, adapted), "
        "growth-magnitude weights, annual March rebalance",
        "n_select": 200,
        "weighting": "growth",
    },
    "fg500_adapt": {
        "label": "Fundamental Growth top-100 of eligible PIT "
        "universe (FG500 selectivity, adapted), "
        "growth-magnitude weights, annual March rebalance",
        "n_select": 100,
        "weighting": "growth",
    },
    "fg_capwt_ctrl": {
        "label": "Cap-weighted control over the same eligible universe (paper's CW1000 analog)",
        "n_select": None,
        "weighting": "cap",
    },
}
MODE_REGISTRY = FUNDGROWTH_MODE_REGISTRY

_HOLD = 5  # years of fundamental history in the growth window


def _fundamentals() -> pd.DataFrame:
    """Income-statement annual fundamentals, per-share metrics."""
    path = ensure_cache("fundamentals_pit_annual.csv")
    df = pd.read_csv(path)
    df = df[df["stmt"] == "income-statement"].copy()
    df = df.sort_values("date").drop_duplicates(["symbol", "fiscalYear"], keep="last")
    sh = df["weightedAverageShsOut"]
    df = df[sh.notna() & (sh > 0)]
    df["rev_ps"] = df["revenue"] / df["weightedAverageShsOut"]
    df["gp_ps"] = df["grossProfit"] / df["weightedAverageShsOut"]
    df["rd_ps"] = df["researchAndDevelopmentExpenses"] / df["weightedAverageShsOut"]
    return df.set_index(["symbol", "fiscalYear"])


def _load_membership(px_index: pd.DatetimeIndex) -> pd.DataFrame:
    mem = pd.read_csv(ensure_cache("membership/sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).astype("datetime64[ns]")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"]).astype("datetime64[ns]")
    cols = sorted(mem["ticker"].unique())
    panel = pd.DataFrame(False, index=px_index, columns=cols)
    for _, row in mem.iterrows():
        end = row["date_removed"]
        if pd.isna(end):
            end = px_index[-1]
        seg = px_index[(px_index >= row["date_added"]) & (px_index <= end)]
        if len(seg):
            panel.loc[seg, row["ticker"]] = True
    return panel


def _rebalance_weights(fund: pd.DataFrame, px: pd.DataFrame, member: pd.DataFrame, year: int, cfg: dict) -> pd.Series:
    """Weights for the March rebalance of `year` (FY = year-1 data)."""
    fy_end, fy_lag = year - 1, year - 1 - _HOLD
    mar = px.index[(px.index.year == year) & (px.index.month == 3)]
    if len(mar) == 0:
        return pd.Series(dtype=float)
    rday = mar[-1]
    members = member.columns[member.loc[rday]].tolist()

    rows = {}
    for sym in members:
        try:
            cur = fund.loc[(sym, fy_end)]
            lag = fund.loc[(sym, fy_lag)]
        except KeyError:
            continue
        if not (np.isfinite(cur["rev_ps"]) and np.isfinite(lag["rev_ps"]) and lag["rev_ps"] > 0):
            continue
        d = {}
        for m, col in (("rd", "rd_ps"), ("sales", "rev_ps"), ("gp", "gp_ps")):
            c, l = cur[col], lag[col]
            if m == "rd" and not np.isfinite(c):
                d[m] = 0.0  # paper: missing R&D = zero growth
            elif np.isfinite(c) and np.isfinite(l):
                d[m] = (c - l) / lag["rev_ps"]
            else:
                d[m] = np.nan
            d[m + "_dollar"] = (
                max((c - l), 0.0) * cur["weightedAverageShsOut"] if np.isfinite(c) and np.isfinite(l) else 0.0
            )
        if np.isfinite(d["sales"]) and np.isfinite(d["gp"]):
            d["cap"] = (
                cur["weightedAverageShsOut"] * px.at[rday, sym]
                if sym in px.columns and np.isfinite(px.at[rday, sym])
                else np.nan
            )
            rows[sym] = d
    if len(rows) < 50:
        return pd.Series(dtype=float)
    tab = pd.DataFrame(rows).T
    for m in ("rd", "sales", "gp"):
        mu, sd = tab[m].mean(), tab[m].std()
        tab["z_" + m] = (tab[m] - mu) / sd if sd > 0 else 0.0
    tab["composite"] = tab[["z_rd", "z_sales", "z_gp"]].mean(axis=1)
    tab = tab.sort_values("composite", ascending=False)
    if cfg["weighting"] == "cap":
        w = tab["cap"] / tab["cap"].sum()
        return w.dropna()
    sel = tab.head(cfg["n_select"])
    w = pd.Series(0.0, index=sel.index)
    for m in ("rd", "sales", "gp"):
        tot = sel[m + "_dollar"].sum()
        if tot > 0:
            w = w + sel[m + "_dollar"] / tot
    w = w / 3.0
    return w / w.sum() if w.sum() > 0 else w


def run_mode(mode: str) -> pd.Series:
    cfg = FUNDGROWTH_MODE_REGISTRY[mode]
    fund = _fundamentals()
    px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    px = px[px["SPY"].notna()]
    member = _load_membership(px.index)
    px = px[[c for c in px.columns if c in member.columns]]
    rets = px.pct_change(fill_method=None)

    years = range(1995, 2027)
    w = pd.DataFrame(np.nan, index=px.index, columns=px.columns)
    first = None
    for y in years:
        wy = _rebalance_weights(fund, px, member, y, cfg)
        if wy.empty:
            continue
        mar = px.index[(px.index.year == y) & (px.index.month == 3)]
        rday = mar[-1]
        w.loc[rday, :] = 0.0  # full reset: dropped names exit here
        w.loc[rday, wy.index] = wy.values
        if first is None:
            first = rday
    if first is None:
        raise RuntimeError("fundgrowth: no rebalance produced weights")
    w = w.loc[first:].ffill().fillna(0.0)
    # Zero out weights on days the name is not an index member.
    w = w.where(member.loc[w.index, w.columns], 0.0)
    port = (w.shift(1) * rets.loc[w.index]).sum(axis=1)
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
    for _mode in FUNDGROWTH_MODE_REGISTRY:
        _r = run_mode(_mode)
        _st = _stats(_r)
        print(
            f"{_mode}: {_st['start'].date()}->{_st['end'].date()} "
            f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%}"
        )
        _eq = (1.0 + _r).cumprod()
        _dd = _eq / _eq.cummax() - 1.0
        _tr = _dd.idxmin()
        _pk = _eq.loc[:_tr].idxmax()
        print(f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd.min():.2%})")
