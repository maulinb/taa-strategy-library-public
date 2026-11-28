#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
S&P QUALITY FCF ARISTOCRATS — FREE-CASH-FLOW QUALITY SCREEN.
=============================================================
Replicates the S&P 500 Quality FCF Aristocrats Index construction:
  (1) PIT S&P 500 members with 10 consecutive years of positive free
      cash flow (FCF = operating cash flow - capital expenditures) —
      longest-available adaptation: all known fiscal years positive
      with >= 5 known, since FMP PIT quarterly history is sparse
      before FY2012 (the strict 10-year screen binds from ~2022);
  (2) rank qualifiers by FCF Score (5-year average FCF margin and
      5-year average FCF ROIC);
  (3) take the top 100;
  (4) weight = market cap x FCF Score, with 5% single-name / 40%
      sector / 60% industry-group caps (iterative capping with
      pro-rata redistribution);
  (5) reconstitute semi-annually on the March/September reference
      month-ends (methodology: third Friday of April/October on
      March/September reference data).

Mode: fcfaristocrats (full rule, single mode).

SURVIVORSHIP BIAS WARNING (Oct 13, 2026):
  Membership is point-in-time (data/investable_universe.py), but the
  price panel (data/sp500_ohlcv.parquet) only covers a subset of the
  1177 ever-members. The bias DIRECTION is genuinely ambiguous: all
  70 excluded 2016 names were takeovers/delistings — missed takeover
  premiums (which would LIFT the backtest) vs dodged bankruptcies
  (which would DRAG it). Do not treat the CAGRs below as either upper
  or lower bounds (see strategy_shareholder_yield.py for the same
  caveat on this fundamentals family).

SOURCE:
  - S&P Dow Jones Indices, "S&P Quality FCF Aristocrats Indices"
    methodology (2024). Index released 2024-09-23 (per Pacer LCOW
    factsheet); SSGA UCITS factsheet (Jan 2025) gives index ticker
    SP5QFAUN, 100 constituents, inception 2024-12-06.
  - Public methodology summaries used (the full SPDJI methodology PDF
    sits behind spglobal.com, unreachable from this environment):
      * SSGA SPDR S&P 500 / Europe Quality Aristocrats fund supplements:
        10 consecutive years of positive FCF screen; top 100 by
        "Quality Score" (5-year average FCF margin and 5-year average
        FCF ROIC); missing values -> simple average of remaining
        values; weights = float-adjusted market cap x Quality Score;
        semi-annual rebalance.
      * Pacer S&P 500 Quality FCF Aristocrats ETF (LCOW) factsheet,
        data as of 12/31/25: index characteristics, sector breakdown,
        "market cap x total outstanding shares" definition.
      * Pacer SEC N-CSR filing for the S&P SmallCap 600 Quality FCF
        Aristocrats sibling (shared FCF framework): FCF = operating
        cash flow - capex; FCF Margin = FCF/revenue; FCF ROIC =
        FCF/(total debt + total equity); real-estate sector and
        selected financials industries excluded; 5% single-name cap,
        40% sector cap; semi-annual reconstitution as of the close on
        the third Friday of April/October on March/September reference
        data.
  - Status: LABELED RECONSTRUCTION. The screen, the two 5-year ratios,
    the top-100 selection, the mcap-x-score weighting and the caps are
    from the public methodology; the exact formula that combines the
    two 5-year averages into the FCF Score is not disclosed in any
    accessible source, so the rank-based score below is OUR SPEC.
  - Validation: the official index is too new (Dec 2024) for a long
    published track record. S&P's education paper on the Europe
    sibling cites ~+150 bps/year over its benchmark since 2006-04-30
    with lower volatility and shallower drawdowns. Numbers below are
    from our own reconstruction backtest (PIT, 2016 -> Oct 2026),
    NOT official index returns (measured 2026-10-13, monthly
    signals / next-open / 2 bps, semi-annual rebalance):
      fcfaristocrats  17.00% CAGR / 0.91 Sharpe / -33.32% MaxDD
      (full detail in data/fcfaristocrats_validation_20261013.csv).
    Runner (Nov 11 run, after the Nov 14 #100 fill-aware-X fix):
    16.58% CAGR / 0.86 Sharpe / -33.32% MaxDD — reproduces the honest
    next-open equity_net exactly (verified to machine precision). The
    Oct 13 standalone figure above predates the #199/#200 month-end
    timing fixes, which shifted trade dates. Before the fix the runner
    reported 16.67% / 0.87 / -33.48%.
    The reconstruction is NOT a verified replication of official
    index levels; treat it as a labeled-reconstruction backtest.

ALGORITHM INTUITION:
  Free cash flow is the cash a business actually keeps after maintaining
  its asset base — harder to fake than earnings. Ten straight years of
  positive FCF selects economic survivors with durable business models;
  ranking the survivors by FCF margin (pricing power / cost discipline)
  and FCF ROIC (capital efficiency) finds the efficient compounders.
  Weighting by market cap x quality score keeps the mega-cap quality
  compounders that dominate this screen (Apple/Microsoft/Alphabet class)
  while the caps keep any single name, sector or group from running the
  portfolio.

WHEN IT WORKS:
  Quality-factor regimes: late-cycle and drawdown periods when the
  market pays up for balance-sheet strength and self-funding growth;
  the 10-year FCF screen structurally avoids serial diluters and
  debt-fueled acquirers, which is where most large-cap blowups live.

WHEN IT DOESN'T:
  Narrow speculative melt-ups led by cash-burning growth (the screen
  cannot own pre-profit compounders); deep value rotations where
  distressed cyclicals rebound hardest; the cap structure still leaves
  ~40% in Technology, so a mega-cap tech derating is a portfolio-level
  event, not a diversifiable one.

PAPER-UNIQUE ITEMS (methodology spec vs our implementation):
  - Universe: PIT S&P 500 members (data/investable_universe.py).
  - 10-consecutive-positive-FCF screen on FISCAL-YEAR FCF built from
    PIT quarterly statements (acceptedDate <= T): FY FCF = sum of 4
    quarterly (operatingCashFlow - capitalExpenditure); strict rule —
    all 4 quarters must be non-null or the year is dropped.
    DEVIATION (documented): FMP PIT quarterly cash-flow history is
    structurally sparse before FY2012 (67-249 symbols with any
    cash-flow rows in 2005-2010 vs 1464+ from 2012), so the strict
    10-year screen cannot be evaluated before ~2022. Per the build
    spec ("use the longest available"), the screen is: every KNOWN
    fiscal year positive AND >= 5 known years (the >= 5 floor mirrors
    the SmallCap 600 FCF Aristocrats sibling's minimum threshold).
    This equals the methodology's strict screen whenever 10+ years
    are known. Pre-2022 qualifiers are weaker "aristocrats" (5-9 year
    runs) — the backtest's early years carry this caveat.
  - FCF margin5 = mean(FCF/revenue) and FCF ROIC5 = mean(FCF/(total
    debt + total equity)) over the 5 latest known fiscal years;
    missing years -> simple average of the remaining years (>= 3
    required), matching the methodology's missing-value rule.
  - FCF SCORE = LABELED RECONSTRUCTION: the methodology does not
    disclose how the two 5-year averages combine. We rank qualifiers
    on each metric cross-sectionally (highest rank = best) and use the
    average rank fraction ((rank_margin + rank_roic)/2/N) as the score
    for BOTH the top-100 selection and the mcap x score weighting.
  - Market cap = PIT diluted shares outstanding x close(T)
    (stock_pit 'lvl_shares' panel); the methodology uses
    FLOAT-adjusted market cap — float data is unavailable, so this
    is total market cap. Documented deviation.
  - Exclusions: the Real Estate sector is excluded (per
    methodology). The methodology ALSO excludes selected Financials
    industries (banks, insurance, etc.) — the repo has only
    sector-level (not industry-level) mapping, so those exclusions
    are NOT implemented. Documented deviation.
  - Caps: 5% single-name / 40% sector / 60% industry group (methodology
    uses GICS; the repo sector map below uses equivalent sector labels),
    applied finest-to-coarsest with iterative pro-rata redistribution of
    excess weight until no constraint binds. Industry-group mapping
    is unavailable, so the group constraint is evaluated with the
    sector as the group proxy — it can never bind given the 40%
    sector cap (noted; the exact group-cap language could not be
    verified against the SPDJI PDF, which was unreachable).
  - Sector mapping is a CURRENT snapshot
    (data/sp500_sectors.csv, Morningstar-style sector names), not
    point-in-time. Sector changes are rare; accepted limitation.
  - Reconstitution: March/September reference month-ends (the
    methodology reconstitutes as of the close on the third Friday of
    April/October on March/September reference data — simplified to
    the reference month-ends here). Weights are held constant between
    rebalances (the index lets them drift — not modeled).
  - Backtest starts 2016 (the 10-year FCF screen needs ~2006+
    fundamentals; the FCF panel runs 2016-01 -> 2026-09). The
    methodology's own backtest starts 2006.
  - Month-end signals, next-trading-day-open execution (Convention A),
    2 bps half-turnover cost.

DRAWDOWN ANATOMY:
  (Observed on the reconstruction backtest 2016-04-01 -> 2026-10-09,
  monthly signals / next-open / 2 bps. These are OUR backtest
  episodes, not official index episodes — the index launched Dec
  2024.)
  - COVID crash: peak 2020-02-19, trough 2020-03-23, -33.32% (the
    strategy MaxDD). The 10-year FCF screen did not dodge the
    liquidity shock; mega-cap tech concentration (the screen's
    structural overweight) fell with the market, then led the
    recovery.
  - 2018 Q4 selloff: peak 2018-10-03, trough 2018-12-24, -18.42%.
    Growth/quality derating on Fed tightening fears; recovered with
    the 2019 pivot.
  - Volmageddon: peak 2018-01-26, trough 2018-02-08, -10.42%. Brief
    vol-spike drawdown, fully recovered within weeks.
  Observed vs inferred: episode dates/depths observed from the
  equity curve; causal attribution inferred — needs review.

WHERE TO FIND RESULTS:
  - Strategy-specific: data/fcfaristocrats_validation_20261013.csv
  - FCF panel builder: data/build_fcfaristocrats_cache.py
    (registered in data/ensure_cache.py)
  - Plots: plots/ (dashboard PNGs named by strategy)
  - Paper map: data/paper_algorithm_map.csv has NO row for this
    strategy (map edits were out of scope for this build).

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

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stock_pit as sp  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

from trading_calendar import month_end

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
FCF_CACHE = ensure_cache("fcfaristocrats_pit.parquet")
SECTOR_CSV = os.path.join(DATA, "sp500_sectors.csv")

TOP_N = 100
CAP_SINGLE = 0.05  # max weight per constituent
CAP_SECTOR = 0.40  # max weight per sector
CAP_GROUP = 0.60  # max weight per industry group (never binds: see docstring)
REBAL_MONTHS = {3, 9}  # reference month-ends (Mar/Sep), per methodology
EXCLUDED_SECTORS = {"Real Estate"}

# Explicit data sources: only yahoo/fmp names reach the price loader.
# PIT_MANAGED_UNIVERSE: loads its own price panel; no yahoo price-panel columns consumed.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [
        "fcfaristocrats_pit.parquet",
        "sp500_ohlcv.parquet",
    ],
    "csv": [
        "fundamentals_pit_q.csv",
        "sp500_sectors.csv",
    ],
}


MODE_PARAMS = {
    "fcfaristocrats": {
        "label": "S&P Quality FCF Aristocrats: 10y positive-FCF screen, "
        "top-100 FCF score, mcap x score weights, "
        "5%/40%/60% caps, semi-annual",
        "tickers": {},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_fcf_panel():
    """Monthly PIT FCF panel: fcf_margin5, fcf_roic5, fcf_pos10,
    fcf_posrun (trailing positive-FCF-year run), fcf_knownyrs."""
    panel = pd.read_parquet(FCF_CACHE)
    return {f: panel[f] for f in panel.columns.levels[0]}


MIN_KNOWN_YEARS = 5  # screen floor; >= 5 mirrors the SmallCap 600
# sibling's minimum positive-FCF threshold


def load_sector_map():
    """ticker -> sector (current snapshot, NOT point-in-time)."""
    s = pd.read_csv(ensure_cache("sp500_sectors.csv"))
    return dict(zip(s["ticker"], s["sector"], strict=True))


def apply_caps(w, constraints, tol=1e-9, max_iter=500):
    """Iteratively cap weights with pro-rata redistribution.

    w: Series of raw weights. constraints: list of (bucket-label Series
    indexed like w, cap), finest-to-coarsest. Each pass scales every
    breaching bucket down to its cap, then redistributes the freed
    weight pro-rata to members that are not themselves at a cap.
    Repeats until no constraint binds. If the cap structure is
    infeasible (sum of caps < 1), returns weights summing to < 1
    rather than re-breaching caps.
    """
    w = (w / w.sum()).copy()
    for _ in range(max_iter):
        capped = False
        for labels, cap in constraints:
            bucket_sum = w.groupby(labels).transform("sum")
            over = bucket_sum > cap * (1.0 + tol)
            if over.any():
                capped = True
                w[over] = w[over] * (cap / bucket_sum[over])
        if not capped:
            break
        at_cap = pd.Series(False, index=w.index)
        for labels, cap in constraints:
            bucket_sum = w.groupby(labels).transform("sum")
            at_cap = at_cap | (bucket_sum >= cap * (1.0 - 1e-6))
        free = ~at_cap
        shortfall = 1.0 - w.sum()
        if shortfall > tol and free.any() and w[free].sum() > 0:
            w[free] = w[free] * (1.0 + shortfall / w[free].sum())
        elif shortfall > tol:
            break  # infeasible cap structure: keep weights as-is
    return w


# ============================================================
# STRATEGY
# ============================================================
class FCFAristocrats(Algo):
    """S&P Quality FCF Aristocrats reconstruction (semi-annual)."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FCFAristocrats":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown fcfaristocrats mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return FCFAristocrats(mode=key, **cfg, **kwargs)

    def __init__(self, mode="fcfaristocrats", label="", gamma=GAMMA, top_n=TOP_N, tickers=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.mode = mode
        self.label = label
        self.gamma = float(gamma)
        self.top_n = int(top_n)
        self.tickers = tickers or {}
        self._coverage = {}

    def _monthly_weights(self, months, panels, closes, closes_m, fcf, sector_map):
        tickers = list(closes_m.columns)
        # NaN = no signal this month; forward-filled below so the
        # semi-annual portfolio is HELD (not liquidated) between
        # rebalances. Leading NaNs -> 0 (pre-signal, trimmed by engine).
        B = pd.DataFrame(np.nan, index=months, columns=tickers)
        mcap = sp.mcap_panel(panels["lvl_shares"], closes_m)
        margin5 = fcf["fcf_margin5"]
        roic5 = fcf["fcf_roic5"]
        posrun = fcf["fcf_posrun"]
        knownyrs = fcf["fcf_knownyrs"]
        cache_start = margin5.index.min()

        for T in months:
            if T.month not in REBAL_MONTHS or T < cache_start:
                continue
            if T not in margin5.index:
                continue
            tstr = T.date().isoformat()
            members = sp.pit_members(members_on("sp500", tstr), closes_m, panels)
            if not members:
                continue
            m5 = margin5.loc[T, members].dropna()
            r5 = roic5.loc[T, members].dropna()
            pr = posrun.loc[T, members].fillna(0).astype(int)
            ky = knownyrs.loc[T, members].fillna(0).astype(int)
            # 10-year screen, longest-available adaptation: every known
            # fiscal year positive, with at least MIN_KNOWN_YEARS known.
            # Equals the methodology's strict 10-year screen whenever
            # 10+ years are known (binds from ~2022; see docstring).
            ok_screen = (pr == ky) & (ky >= MIN_KNOWN_YEARS)
            qual = m5.index.intersection(r5.index)
            qual = [t for t in qual if ok_screen.get(t, False)]
            # methodology exclusions: Real Estate sector (financials
            # sub-industry exclusions not implementable — see docstring)
            qual = [t for t in qual if sector_map.get(t, "Unknown") not in EXCLUDED_SECTORS]
            mc = mcap.loc[T, qual].dropna()
            mc = mc[mc > 0]
            qual = [t for t in qual if t in mc.index]
            self._coverage[T] = (len(members), len(qual))
            if not qual:
                continue
            # FCF Score (labeled reconstruction): average cross-sectional
            # rank fraction of the two 5-year metrics; higher = better.
            r_margin = m5.loc[qual].rank(ascending=True)
            r_roic = r5.loc[qual].rank(ascending=True)
            n = float(len(qual))
            score = ((r_margin + r_roic) / 2.0 / n).clip(lower=1e-6)
            order = pd.DataFrame({"score": score, "mcap": mc.loc[qual]}).sort_values(
                ["score", "mcap"], ascending=[False, False]
            )
            picks = order.head(self.top_n).index.tolist()
            raw = mc.loc[picks] * score.loc[picks]
            raw = raw / raw.sum()
            sectors = pd.Series({t: sector_map.get(t, "Unknown") for t in picks})
            # group constraint uses sector as proxy (never binds; docstring)
            constraints = [
                (pd.Series(picks, index=picks), CAP_SINGLE),
                (sectors, CAP_SECTOR),
                (sectors, CAP_GROUP),
            ]
            w = apply_caps(raw, constraints)
            B.loc[T] = 0.0
            B.loc[T, picks] = w
        # hold the semi-annual portfolio between rebalances
        B = B.ffill().fillna(0.0)
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = sp.load_ohlcv()
        months = sp.monthly_index()
        # #200: map calendar month-ends -> last trading day. B_m indexed by
        # calendar month-ends surfaces weekend-labeled months' weights the
        # following Monday via ffill, then the runner's shift(1) applies
        # them Tuesday (one day late). Same class as #196. Local fix only;
        # the shared stock_pit.monthly_index() helper is untouched.
        _td = closes.index
        months = pd.DatetimeIndex([_td[_td <= m].max() for m in months])
        panels = sp.build_panels(sp.full_panel_specs(), months=months)
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")
        fcf = load_fcf_panel()
        sector_map = load_sector_map()
        B_m = self._monthly_weights(months, panels, closes, closes_m, fcf, sector_map)
        eq, to = sp.execute_next_open(closes, opens, B_m, self.gamma)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Delay all-zero (trade-to-cash) month-end rows by one day: on a
        # trade-to-cash day the honest return is the overnight gap on the
        # OLD position plus exit costs, but B.shift(1)[trade day] would
        # be the NEW (all-zero) weights, leaving the fill-aware X below
        # nothing to attach that day's return to. Recording the old
        # weights on the month-end row itself (the zero takes effect on
        # the trade day, when the exit actually happens) closes that gap
        # without touching re-entry days, where the NEW weights are what
        # B.shift(1) must carry. (#100 Pattern-A refinement of #177.)
        for T in B_m.index:
            if float(B_m.loc[T].abs().sum()) == 0.0:
                pos = closes.index.searchsorted(T, side="left")
                if 0 < pos < len(closes.index):
                    B_d.iloc[pos] = B_d.iloc[pos - 1].values
        # Fill-aware X (fixed 2026-11-14 per #100 Pattern-A; same issue
        # class as #177 darvas / #178 defabsret / #165 nr7). The honest
        # engine compounds overnight (close->open) and intraday
        # (open->close) separately, and trades at the OPEN of the day
        # after month-end T (overnight gap belongs to the OLD position,
        # new position earns intraday only, minus 2bps costs). The runner
        # always computes (B.shift(1)*(X-1)) with X as close-to-close,
        # which (a) credits the new position with the overnight gap it
        # never earned, and (b) misses the overnight/intraday compounding
        # split. Instead, encode the EXACT honest daily return R[d]
        # uniformly into X_d[d] so that B.shift(1)[d] @ (X_d[d]-1) == R[d]
        # to machine precision.
        honest_rets = eq.pct_change().fillna(0.0).reindex(closes.index, fill_value=0.0)
        n_cash_mismatch = 0
        B_shifted = B_d.shift(1)
        for day in closes.index:
            if day not in X_d.index or day not in B_shifted.index:
                continue
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].values
            w_sum = b.sum()
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 (all cash) so the runner records 0, but the honest
                # return is non-zero. Cannot be encoded with zero
                # weights; the runner will miss it. (Rare; the zero-row
                # delay above closes trade-to-cash days, so this is only
                # the very first trade day, which the runner drops anyway.)
                n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index])
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


MODE_REGISTRY = {k: FCFAristocrats for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FCFAristocrats": ["fcfaristocrats"]}


# ============================================================
# VALIDATION
# ============================================================
def _drawdown_episodes(eq, top=3):
    """Worst drawdown episodes: (peak, trough, depth)."""
    roll_max = eq.cummax()
    dd = eq / roll_max - 1.0
    out = []
    work = dd.copy()
    for _ in range(top):
        trough = work.idxmin()
        if work.loc[trough] >= -0.01:
            break
        depth = float(work.loc[trough])
        peak = eq.loc[:trough].idxmax()
        out.append((peak.date().isoformat(), trough.date().isoformat(), round(depth, 4)))
        work.loc[peak:] = 0.0
    return out


def main():
    rows = []
    for mode in MODE_PARAMS:
        a = FCFAristocrats.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        cov = list(a._coverage.values())
        eps = _drawdown_episodes(eq)
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "avg_members": round(float(np.mean([c[0] for c in cov])), 1),
                "avg_qualifiers": round(float(np.mean([c[1] for c in cov])), 1),
                "worst_episodes": str(eps),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:15s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"[{eq.index[0].date()} -> {eq.index[-1].date()}]"
        )
        print("  worst episodes (peak, trough, depth):", eps)
    out = os.path.join(DATA, "fcfaristocrats_validation_20261013.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
