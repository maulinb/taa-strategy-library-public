#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
S&P 500 ECONOMIC MOAT INDEX REPLICATION (S&P Dow Jones Indices, 2024).
=====================================================================
A quantitative "wide moat" screen: from the S&P 500 ex-REITs, score each
stock on sustained profitability and market dominance, hold the top 50
equal-weighted, reconstituted semi-annually.

SURVIVORSHIP BIAS WARNING (Oct 13, 2026):
  Membership is point-in-time (data/investable_universe.py), but the
  price panel (data/sp500_ohlcv.parquet) and the fundamentals panel
  (data/fundamentals_ttm_pit.parquet) only cover a subset of the 1177
  ever-members. The bias DIRECTION is genuinely ambiguous: excluded
  names mix takeovers/delistings (missed takeover premiums, which
  would LIFT the backtest) and bankruptcies (dodged losses, which
  would DRAG it). Do not treat the CAGRs below as either upper or
  lower bounds (same caveat as strategy_fcfaristocrats.py).

SOURCE:
  - S&P Dow Jones Indices, "S&P 500 Economic Moat Index Methodology"
    (2024; index ticker SP5ECMUT, inception 4/15/24). Public methodology
    summary via the Indexology blog (Rupert Watts, May 2024):
    https://va.indexologyblog.com/2024/05/15/identifying-economic-moats-using-a-quantitative-lens-the-sp-500-economic-moat-index/
    and the First Trust EMOT ETF factsheet (fund inception 6/26/24):
    https://www.ftportfolios.com/Common/ContentFileLoader.aspx?ContentGUID=b61b6f57-a31a-47f5-9990-bc84f50bc806
  - Replication status: LABELED RECONSTRUCTION. The four scoring inputs
    are public, but two are proprietary/underspecified:
      (1) Syntax RBRG market-share scores are proprietary -> replaced by
          a documented proxy (see PAPER-UNIQUE ITEMS).
      (2) S&P computes the 5-year margin/ROIC statistics on its own
          (likely annual) statement history; we compute them on our
          monthly point-in-time TTM panels instead.
  - What we implemented (mode `econmoat`):
      Universe = PIT S&P 500 members ex GICS real estate (Yahoo "Real
      Estate" sector from data/sp500_sectors.csv) at each anchor.
      Moat score = average of cross-sectional z-scores of
        (a) gross margin (TTM gross profit / TTM revenue),
        (b) 5-year margin stability = INVERTED z of trailing-60m std of
            monthly PIT gross margin (lower std -> higher score),
        (c) 5-year average ROIC = trailing-60m mean of
            TTM net income / (total debt + total stockholders equity),
        (d) market-share proxy = stock's market cap / total market cap of
            its sector (Syntax RBRG substitute, see below).
      For GICS financials (Yahoo "Financial Services"), gross margin and
      margin stability are NOT computed and the score averages only the
      ROIC and market-share z-scores (per the methodology).
      Top 50 by moat score, equal weight, semi-annual anchors
      (March/September month-ends), next-open execution.
  - Deviations from the published methodology:
      * RBRG market-share score -> market-cap share within sector. This
        is the largest structural deviation: RBRG measures revenue share
        within narrow Related Business Risk Groups; our proxy measures
        equity-value share within coarse sectors. Mega-caps score higher
        on our proxy than on true product-market share.
      * 5-year statistics use 60 monthly PIT TTM observations, not 5
        annual fiscal observations (direction of bias: our std is
        computed on overlapping TTM windows, so it understates true
        year-to-year margin volatility).
      * ROIC = NI_ttm / (debt + equity) with latest-quarter levels; the
        index uses "average total debt and equity". Close in level, not
        identical in timing.
      * Reference timing: the index reconstitutes semi-annually (March /
        September cycle); we anchor on March/September month-end closes
        with next-open execution. S&P's exact reference dates are the
        last business days of February/August (one month earlier) --
        our signals lag by ~one month by construction.
      * Sector map (data/sp500_sectors.csv) is a CURRENT snapshot applied
        backward (documented in build_sector_cache.py); the REIT
        exclusion and financials carve-out therefore use modern
        classifications for historical dates (Real Estate split out of
        Financials in 2016).
      * Costs: 2bps half-turnover (gamma=0.002); the index is gross of
        costs. Our price panel is unadjusted for dividends (price-only).
      * Same-issuer conditions and corporate-action handling per the
        index methodology are not modeled.
  - Published numbers we validate against: EMOT (the tracking ETF)
        NAV 13.21% annualized since fund inception 6/26/24 -> 12/31/25
        (factsheet; total-return, net of 0.60% fee). The index itself was
        incepted 4/15/24, so no long published history exists -- our
        2021->2026 backtest window has no published counterpart; we
        validate directionally on the live EMOT window (Jul 2024 -> Sep
        2026) and against the S&P 500 on the full window.

ALGORITHM INTUITION:
  Bets that durable competitive advantage shows up in the numbers:
  persistently high gross margins, low margin volatility, high returns
  on invested capital, and dominant scale -- and that buying the 50
  strongest such compounders equal-weighted beats the cap-weighted
  index. It is a quality factor with an equal-weight anti-mega-cap tilt.

WHEN IT WORKS:
  Quality-led markets where profitable compounders re-rate (2021,
  2024-2025); drawdowns where weak balance sheets are punished (the
  equal weight also dodges single-name concentration).

WHEN IT DOESN'T:
  Narrow mega-cap momentum leadership (the equal weight underweights
  exactly the winners; 2023 Mag-7 leadership is hostile), deep-value
  rotations where cheap low-quality names rally, and periods where our
  market-cap-share proxy overweights already-expensive mega-caps.

PAPER-UNIQUE ITEMS:
  - *** RBRG PROXY (documented substitution) ***: Syntax's Related
    Business Risk Group market-share scores are proprietary and cannot
    be replicated. We substitute mshare_i = mcap_i / sum(mcap over the
    stock's sector), with mcap = PIT diluted shares x month-end close.
    Tickers with no sector mapping are ineligible (logged, not silent).
  - PIT discipline: every input uses only statement rows with
    acceptedDate <= T (data/fundamentals_ttm_pit.parquet, built by
    data/build_fundamentals_ttm_pit.py); mcap uses PIT shares x close(T).
  - 60-month rolling statistics need 60 months of panels: the
    fundamentals panel starts 2016-01-31, so the first anchor with full
    history is March 2021. Anchors = March/September month-ends only.
  - Eligibility at an anchor: universe member with price + fundamental
    coverage and non-null (gm, margin-stability, roic5, mshare); for
    financials only (roic5, mshare) are required.
  - z-scores are cross-sectional at the anchor (sample std, ddof=1);
    the stability leg enters inverted. Ties broken by stable sort over
    ticker-sorted members.
  - Selection: top 50, 2% each, March/September rows only in B_m -- the
    engine drifts holdings daily between anchors, matching the index's
    buy-and-hold-between-reconstitutions behavior.
  - Turnover: two reselections per year; gamma=0.002 (2bps half-turnover).

DRAWDOWN ANATOMY (observed, from the Oct 13, 2026 backtest, 2021-04 -> 2026-10):
  - 2022 bear market: -25.29% (Jan 5, 2022 -> trough Oct 12, 2022 ->
    recovered Jul 28, 2023; ~10 months underwater). Mechanism: the
    rate-shock selloff hit high-margin mega-cap compounders (the book's
    core) alongside the broad market; the equal-weight 50-stock book
    carries no duration or defensive ballast, so it fell with equities.
  - Apr 2025 tariff shock: -15.69% (Feb 21, 2025 -> trough Apr 8, 2025 ->
    recovered Jul 1, 2025). V-shaped whipsaw; the semi-annual March
    anchor held through it and the book snapped back with the market.
  - Oct 2023 rate spike: -11.25% (Aug 2, 2023 -> trough Oct 27, 2023 ->
    recovered Dec 12, 2023). Rising long yields punished the quality/
    growth compounders before the year-end rally.
  All three episodes are equity-beta drawdowns, not moat-specific
  blowups: no single-name or sector event dominates. Observed depths
  and dates; mechanism attribution is inferred from the book's
  composition, not holdings-level decomposition.

VALIDATION (measured Oct 13, 2026; PIT, price-only, next-open execution):
  econmoat  12.55% CAGR / 0.84 Sharpe / -25.29% MaxDD / 0.4x turnover-yr
            (2021-04-01 -> 2026-10-09, 12 semi-annual anchors)
  Runner (Nov 11 run, after the Nov 14 #100 fill-aware-X fix): 12.26%
  CAGR / 0.79 Sharpe / -25.29% MaxDD — reproduces the honest next-open
  equity_net exactly (verified to machine precision). The 0.29pp CAGR gap
  vs the Oct 13 standalone figure above is data vintage (Oct 13 vs Nov 11
  panels), not an execution gap. Before the fix the runner reported
  12.38% / 0.79 / -24.98%.
  Live-EMOT-window (2024-07-01 -> 2026-10-09): 13.28% CAGR / 0.98 Sharpe /
            -15.69% MaxDD, vs EMOT's published 13.21% annualized NAV
            (6/26/24 -> 12/31/25, total-return, net of 0.60% fee). The
            implementation is price-only (no dividends, ~1.5pp/yr yield
            missing) yet still prints HOTTER than EMOT's total-return
            NAV -- i.e. on an apples-to-apples basis the backtest runs
            ~1.5pp/yr hotter than the real fund. Directional validation
            only, not a tight replication claim.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "econmoat")
  - Strategy-specific: data/econmoat_validation_20261013.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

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

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet"],
    "csv": ["econmoat_validation_20261013.csv", "sp500_sectors.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

TOP_N = 50
HIST_MONTHS = 60  # 5-year lookback for margin stability / ROIC avg
ANCHOR_MONTHS = (3, 9)  # semi-annual reconstitution cycle
GAMMA = 0.002  # 2bps half-turnover cost
REIT_SECTOR = "Real Estate"
FIN_SECTOR = "Financial Services"  # Yahoo name ~= GICS financials

MODE_PARAMS = {
    # Full S&P 500 Economic Moat replication (labeled reconstruction).
    "econmoat": {"tickers": {}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class EconMoat(Algo):
    """S&P 500 Economic Moat Index replication (labeled reconstruction)."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "EconMoat":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown econmoat mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return EconMoat(mode=key, **cfg, **kwargs)

    def __init__(self, mode="econmoat", gamma=GAMMA, top_n=TOP_N, tickers=None, **kwargs):
        super().__init__(min_history_months=HIST_MONTHS + 2, **kwargs)
        self.mode = mode
        self.gamma = float(gamma)
        self.top_n = int(top_n)
        self.tickers = tickers or {}
        self._picks = {}
        self._coverage = {}

    @staticmethod
    def _z(s: pd.Series) -> pd.Series:
        s = s.dropna()
        if len(s) < 3:
            return pd.Series(np.nan, index=s.index)
        sd = s.std(ddof=1)
        if not np.isfinite(sd) or sd <= 0:
            return pd.Series(np.nan, index=s.index)
        return (s - s.mean()) / sd

    def _monthly_weights(self, months, gm, mstab, roic5, mshare, sectors, closes_m):
        B = pd.DataFrame(0.0, index=closes_m.index, columns=list(closes_m.columns))
        # price month-end lookup per (year, month)
        px_by_ym = {(d.year, d.month): d for d in closes_m.index}
        first_anchor = months[0] + pd.DateOffset(months=HIST_MONTHS + 2)
        anchors = [T for T in months if T.month in ANCHOR_MONTHS and T >= first_anchor]
        for T in anchors:
            tstr = T.date().isoformat()
            Tp = px_by_ym.get((T.year, T.month))
            if Tp is None:
                continue
            members = sorted(sp.pit_members(members_on("sp500", tstr), closes_m, (gm, mstab, roic5, mshare)))
            # ex-REITs: drop current-snapshot Real Estate names (documented
            # approximation -- see SOURCE deviations).
            members = [t for t in members if sectors.get(t, "") != REIT_SECTOR]
            if not members:
                continue
            sec = pd.Series({t: sectors.get(t, "") for t in members})
            is_fin = sec == FIN_SECTOR

            g = gm.loc[T, members]
            v = mstab.loc[T, members]
            r = roic5.loc[T, members]
            m = mshare.loc[T, members]

            zg, zv = self._z(g), self._z(-v)  # stability enters inverted
            zr, zm = self._z(r), self._z(m)

            score = pd.Series(np.nan, index=members, dtype=float)
            both = pd.DataFrame({"g": zg, "v": zv, "r": zr, "m": zm})
            full = both.dropna()
            fin_only = both.loc[is_fin, ["r", "m"]].dropna()
            if len(full):
                score.loc[full.index] = full.mean(axis=1)
            # financials: ROIC + market-share legs only (per methodology)
            fin_new = fin_only.index.difference(full.index)
            if len(fin_new):
                score.loc[fin_new] = fin_only.loc[fin_new].mean(axis=1)

            score = score.dropna().sort_values(ascending=False, kind="mergesort")
            self._coverage[T] = (len(members), len(score), int(is_fin.sum()))
            picks = score.head(self.top_n).index.tolist()
            if not picks:
                continue
            self._picks[Tp] = picks
            B.loc[Tp, picks] = 1.0 / len(picks)
        # Drop all-zero rows: only March/September anchors trade.
        B = B.loc[(B != 0).any(axis=1)]
        return B

    def run(self, S=None, n_jobs=1, log_progress=True):
        fund_path = ensure_cache("fundamentals_ttm_pit.parquet")
        sec_path = ensure_cache("sp500_sectors.csv")
        df = pd.read_parquet(fund_path)
        sectors = pd.read_csv(sec_path).set_index("ticker")["sector"].fillna("").to_dict()

        rev = df["rev_ttm"]
        gp = df["gp_ttm"]
        ni = df["ni_ttm"]
        debt = df["debt"]
        equity = df["equity"]
        shares = df["shares"]

        months = df.index
        closes, opens = sp.load_ohlcv()
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")

        gm = gp / rev
        roic = ni / (debt + equity)
        mstab = gm.rolling(HIST_MONTHS, min_periods=HIST_MONTHS).std()
        roic5 = roic.rolling(HIST_MONTHS, min_periods=HIST_MONTHS).mean()

        mcap = sp.mcap_panel(shares, closes_m)
        ticker_sector = [sectors.get(t, "") for t in mcap.columns]
        sec_s = pd.Series(ticker_sector, index=mcap.columns)
        sec_tot = mcap.T.groupby(sec_s.values).sum().T  # months x sector
        # market-share proxy: mcap share within the stock's sector
        mshare = mcap.div(sec_tot[ticker_sector].values)
        mshare.loc[:, sec_s.eq("")] = np.nan  # no sector mapping -> ineligible

        B_m = self._monthly_weights(months, gm, mstab, roic5, mshare, sectors, closes_m)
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


MODE_REGISTRY = {k: EconMoat for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EconMoat": ["econmoat"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    rows = []
    for mode in MODE_PARAMS:
        a = EconMoat.from_registry(mode)
        res = a.run()
        eq = res.equity_net
        cagr, sharpe, maxdd, years = sp.metrics(eq)
        to_yr = res.daily_turnover.sum() / years
        cov = list(a._coverage.values())
        avg_names = float(np.mean([len(p) for p in a._picks.values()]))
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "avg_members": round(float(np.mean([c[0] for c in cov])), 1),
                "avg_eligible": round(float(np.mean([c[1] for c in cov])), 1),
                "avg_names": round(avg_names, 1),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:10s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"elig {np.mean([c[1] for c in cov]):6.0f}  "
            f"{eq.index[0].date()} -> {eq.index[-1].date()}"
        )
        # EMOT live window comparison (fund inception 6/26/24)
        eq2 = eq[eq.index >= "2024-07-01"]
        if len(eq2) > 20:
            c2, s2, d2, y2 = sp.metrics(eq2)
            print(f"  live-window (2024-07-01->): CAGR {c2:7.2%}  Sharpe {s2:5.2f}  MaxDD {d2:7.2%}  ({y2:.2f}y)")
    out = os.path.join(DATA, "econmoat_validation_20261013.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
