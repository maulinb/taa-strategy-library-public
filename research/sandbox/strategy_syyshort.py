#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
STAMBAUGH-YU-YUAN (2015) MISPRICING x IVOL SHORT — LABELED RECONSTRUCTION.
==========================================================================
Short the intersection of the most-overpriced quintile and the highest
idiosyncratic-volatility quintile of S&P 500 point-in-time members,
rebalanced monthly.

*** BORROW-COST FLAG (read first): all short-leg returns below are GROSS of
stock-borrow costs, and short proceeds are assumed to earn 0% (repo cash
convention). Beneish, Lee & Nichols and the broader short-selling literature
find that implementable NET short returns are often a small fraction of
gross backtested short returns — in many samples below one-third — because
the most-overpriced, highest-IVOL names are exactly the hardest and most
expensive to borrow. Treat every short-mode CAGR here as an upper bound.

Modes:
  syy_short — unconditional monthly short book (the paper's short leg)
  syy_gated — short book ONLY when SPY < 200d MA at month-end, else 100% BIL
              (Maulin's opportunistic thesis: run the expensive short book
              only when the market trend is already broken)
  syy_ls    — long-short reference: long cheapest x low-IVOL / short most-
              overpriced x high-IVOL, 50/50 dollar-neutral

CITATIONS:
  - Stambaugh, Yu & Yuan (2015, Journal of Finance), "Arbitrage Asymmetry
    and the Idiosyncratic Volatility Puzzle".
    URL: https://tevgeniou.github.io/EquityRiskFactors/bibliography/IdiosyncraticVolatilityFactor.pdf
  - Ang, Hodrick, Xing & Zhang (2006, JF): IVOL as std of daily FF-3
    residuals over the prior month (our IVOL follows this construction,
    with SPY as the single benchmark instead of FF-3).
  - Beneish, Lee & Nichols (short-selling implementability): net short
    returns are a fraction of gross — the borrow-cost flag above.

ASSUMPTIONS (flagged):
  - A1: 0% borrow cost, 0% interest on short proceeds (repo convention).
    Gross-only; see flag above. This is the single biggest caveat.
  - A2: Fundamentals joined with a 1-MONTH PIT LAG: a signal formed at
    month-end M (calendar month P) uses fundamentals dated month-end P-1
    from data/fundamentals_ttm_pit.parquet (itself PIT-constructed). 1-year
    changes (net issues, asset growth) need P-13, so the first valid signal
    is the first month-end with 14 months of fund history (2017-02).
  - A3: Equal-weight within the short/long cells. The paper value-weights;
    we equal-weight (our construction — large-cap PIT universe makes the
    difference small, but it IS a deviation).
  - A4: IVOL = std of daily residuals from a regression of the stock's
    daily returns on SPY's daily returns over the 21 trading days ending at
    formation month-end. Paper uses FF-3 residuals; SPY-only is our
    simplification (documented deviation).
  - A5: Momentum = close(t-1)/close(t-13) - 1 (12-1). Ranked so that LOW
    momentum = HIGH overpricing rank (losers are the overpriced shorts).
  - A6: Independent 5x5 sort on mispricing x IVOL each month (as the paper);
    short cell = top mispricing quintile x top IVOL quintile; long cell
    (syy_ls) = bottom x bottom. Months with <100 candidates or <5 distinct
    quintile bins are skipped (weight 0 / prior month carried — in practice
    the ffill carries the previous month's book one extra month; documented).
  - A7: Next-day execution via the repo-standard monthly-weights ffill
    convention (signal at month-end close M, position held from M onward).
  - A8: syy_ls is 50% long / 50% short dollar-neutral (net-zero weights),
    a reference spread — not the paper's value-weighted long-short.
  - A9: syy_gated parks in BIL (not 0%) when the gate is off; gate = SPY
    close < 200-day SMA of daily closes at month-end.

SOURCE:
  - Paper: Stambaugh, Yu & Yuan (2015), "Arbitrage Asymmetry and the
    Idiosyncratic Volatility Puzzle," Journal of Finance, Vol. LXX No. 5.
  - URL: https://tevgeniou.github.io/EquityRiskFactors/bibliography/
    IdiosyncraticVolatilityFactor.pdf
  - Status: LABELED RECONSTRUCTION (not a replication). We approximate the
    paper's construction from its published description; we did not have
    the authors' code or CRSP/Compustat vintage data.
  - What we implemented: mispricing composite = average of rank-percentile
    scores across 9 feasible anomalies (higher = more overpriced); IVOL =
    std of prior-month daily SPY-regression residuals; independent 5x5
    sort; short the most-overpriced x highest-IVOL cell, equal-weight,
    monthly rebalance.
  - Our deviations from the paper:
    (d1) 9 of the paper's 11 anomalies. Paper's #1 (Campbell-Hilscher-
         Szilagyi financial distress) -> simplified proxy: debt/ta and
         -ni_ttm/ta (we lack the market-based distance-to-default inputs).
         Paper's #2 Ohlson O-score -> simplified linear proxy:
         -ni/ta + debt/ta - cash/ta - ca/cl (no fitted logit coefficients).
         Paper's #4 (Daniel-Titman composite equity issues) -> dropped,
         covered by #3 net stock issues (per build spec).
         Paper's #11 (Titman-Wei-Xie / Xing investment-to-assets) ->
         dropped (no capex series in our fundamentals panel).
    (d2) Universe: S&P 500 point-in-time members (paper: all NYSE/Amex/
         NASDAQ, price > $5, >=5 of 11 anomalies computable).
    (d3) Sample: 2017-02 -> 2026-10 (paper: Aug 1965 -> Jan 2011).
    (d4) IVOL vs SPY single-factor residuals (paper: FF-3 residuals).
    (d5) Equal-weight cells (paper: value-weight).
    (d6) Fundamentals with an extra 1-month PIT lag (A2); paper uses
         standard Compustat reporting lags.
  - Validation: the paper's headline cross-sectional result is that among
    the most-overpriced stocks, benchmark-adjusted returns fall
    monotonically in IVOL, and the most-overpriced x highest-IVOL cell is
    the worst performer (their Table II). Our validation target was
    therefore DIRECTIONAL: the short cell should underperform (positive
    short-book P&L). RESULT ON 2017-02-28 -> 2026-10-09, S&P 500 PIT,
    re-measured Nov 2026 (runner path): syy_short -23.36% CAGR / -0.77
    Sharpe / -92.88% MaxDD; syy_ls -2.84% / -0.24 / -39.05%; syy_gated
    -6.90% / -0.34 / -59.53%. The directional
    test FAILS on this window — the unconditional short book bled through
    a historic large-cap bull market. This does not falsify SYY (their
    1965-2011 CRSP result is cross-sectional and regime-conditioned: the
    overpriced-IVOL effect is strongest when overpricing is being
    corrected / after high sentiment), but it shows the raw short leg is
    not harvestable unconditionally on recent large-cap data, gross of
    borrow costs. The gated mode is the cleaner test of the opportunistic
    thesis — see WHEN IT DOESN'T for its (negative) verdict.
    (Nov 2026 #40: the Oct 2026 month-end conversion is proven
    result-neutral for this file — pre/post code are bit-identical on
    the same data on all 3 modes — and the TAA_CSV sandbox path was
    fixed (HERE/data/taa_prices.csv -> ensure_cache). The drift vs the
    Oct 15 baseline (syy_short -25.92%, syy_gated -7.40%, syy_ls
    -5.03%) is data vintage: the Oct 15 23:41 panel pull gives
    -21.32% / -6.85% / -1.28%, i.e. the three surviving panel vintages
    span syy_short -21.32% to -25.92%. No logic change; re-baseline on
    a frozen snapshot to close the gate.)

ALGORITHM INTUITION:
  Two frictions compound. (1) Arbitrage risk: high idiosyncratic volatility
  makes a mispricing expensive for an arbitrageur to lean against, so the
  mispricing survives. (2) Arbitrage asymmetry: buying an underpriced stock
  is easy; shorting an overpriced one is hard (borrow constraints, cost,
  institutional mandates). Where both frictions bite — overpriced AND high
  IVOL — overpricing is deepest and most persistent, so that corner of the
  cross-section drifts down as reality catches up. The short book harvests
  that drift. The gated mode adds a timing overlay: the drift is a slow
  bleed, but borrow costs and short squeezes hurt most in rising markets,
  so only run the book when the broad trend (SPY vs 200d MA) is already
  broken. [Observed 2017-2026: this gate anti-works — it fires after the
  breakdown and holds the book through the snap-back; see WHEN IT DOESN'T.]

WHEN IT WORKS:
  Prolonged topping/rolling-over regimes where glamour, high-IVOL,
  deteriorating-fundamental names de-rate for months: 2022 (growth
  selloff), late-2018, 2015-16 energy/credit stress. The gated mode is
  designed for exactly these windows — short book active while the market
  trends down.

WHEN IT DOESN'T:
  Violent V-shaped rebounds and short squeezes: the book is short the
  highest-beta junk, which rips hardest on relief rallies (Mar-Apr 2020,
  Q4 2008 bounces, 2023 mega-cap melt-up). Momentum-crash logic in reverse:
  monthly rebalancing cannot exit before the squeeze. Also fails slowly in
  steady bull markets (2017, 2019, 2021, 2024) — the unconditional short
  book bleeds against the market drift, which is why syy_gated exists.
  GATE VERDICT [observed 2017-2026, re-measured Nov 2026]: the 200d-MA
  gate as specified ANTI-works. It is backward-looking, so it fires at
  the END of selloffs (2018-12, 2020-03, 2022-06/09, 2025-04 month-ends)
  and the short book is then held through the snap-back: worst held
  months were Apr-2020 (-22.27%), Oct-2022 (-14.45%), Jan-2023
  (-13.43%), Nov-2023 (-13.30%), Jun-2019 (-11.68%). Over the 20 months
  the book was actually held it compounded at -40.92% annualized vs
  +2.21% for BIL over the same months.
  The gate buys the short at the oversold bottom — the exact regime where
  high-IVOL junk squeezes hardest. A usable gate would need to fire BEFORE
  the breakdown (e.g. sentiment/credit leading indicators), not after.

PAPER-UNIQUE ITEMS:
  - Mispricing composite: average of rank percentiles across 9 anomalies
    (paper: 11). Each anomaly ranked so the highest rank = the value the
    literature associates with the lowest abnormal return (SYY Section II).
  - The 9: (1) distress proxy = mean rank of debt/ta and -ni_ttm/ta;
    (2) simplified Ohlson = -ni/ta + debt/ta - cash/ta - ca/cl;
    (3) net stock issues = 1y % change in shares; (4) total accruals =
    (ni_ttm - cfo_ttm)/ta; (5) net operating assets = (ta-cash)/ta -
    equity/ta; (6) 12-1 momentum (inverted: low momentum = overpriced);
    (7) gross profitability = -gp_ttm/ta; (8) asset growth = 1y % change
    in ta; (9) ROA = -ni_ttm/ta.
  - IVOL: 21-trading-day SPY-residual std (A4).
  - Independent 5x5 mispricing x IVOL sort; trade the extreme cells.
  - Nov 2026 #40 verdict: month-end conversion result-neutral
    (bit-identical pre/post on the same data, all 3 modes); TAA_CSV
    sandbox path fixed (ensure_cache); drift vs the Oct 15 baseline is
    data vintage (see SOURCE). No logic change in this fix.
  - Dropped vs paper: composite equity issues (subsumed by net issues),
    investment-to-assets (no capex data).

DRAWDOWN ANATOMY (syy_short, measured 2017-02-28 -> 2026-10-09,
re-measured Nov 2026) [observed]:
  - Episode 1: peak 2017-05-03, trough 2026-08-13, -92.88%, NOT
    recovered. Cause: one continuous bleed through the 2017-2026 bull
    market — the book's equity never regained its May-2017 peak (the
    COVID crash payoff in Mar 2020 brought it back to just below that
    peak, then the melt-up resumed). On the older data vintage the
    Mar-2020 payoff did reach the 2017 peak, which split this into two
    episodes; on current data it is a single drawdown.
    Mechanism: unconditional short into a historic melt-up; monthly
    rebalancing keeps reloading overpriced/high-IVOL names that keep
    ripping on every dip-buy. The bleed is the strategy working as
    designed in the wrong regime. [observed]
  Lesson: the SYY short corner is a regime instrument, not an all-weather
  return stream. On 2017-2026 large-cap data it only made money in the
  single fastest crash on record, and gave it all back (and more) in the
  rebound. Gross of borrow costs throughout — net would be worse (A1).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "syyshort" — has our
    result vs the paper's directional claim, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: validation printed by `python strategy_syyshort.py`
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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet", "sp500_prices.parquet"],
    "csv": ["taa_prices.csv"],
}

# All caches resolve via data.ensure_cache (repo data dir), never via a
# path relative to this file: this file lives in research/sandbox/,
# which has no data/ directory, so HERE/data/... paths fail there.
# (Nov 2026 #40: TAA_CSV was HERE/data/taa_prices.csv and every
# sandbox run died in _load_panels; sp500/fundamentals already used
# ensure_cache.)

IVOL_WINDOW = 21  # trading days of daily residuals for IVOL (A4)
MA200_WINDOW = 200  # SPY 200d MA gate (A9)
MIN_CANDIDATES = 100  # minimum names for a valid 5x5 sort month (A6)

# The 9 underlying anomaly input frames (distress uses two; momentum is
# price-based and handled separately). Higher value = more overpriced,
# except momentum which is inverted at rank time (A5).
_ANOM_KEYS = ["distress_a", "distress_b", "ohlson", "issues", "accruals", "noa", "gprof", "agrow", "roa"]


# ============================================================
# MODE REGISTRY
# ============================================================
SYY_MODE_REGISTRY = {
    "syy_short": {
        "label": (
            "SYY mispricing x IVOL short book (unconditional): short "
            "most-overpriced x highest-IVOL cell, equal-weight, monthly"
        ),
        "citation": ("Stambaugh, Yu & Yuan (2015, JF) — LABELED RECONSTRUCTION; gross of borrow costs (see flag)."),
        "tickers": {"cash": None},  # fully invested short book; no cash leg
    },
    "syy_gated": {
        "label": ("SYY short book ONLY when SPY < 200d MA at month-end, else 100% BIL (opportunistic gate)"),
        "citation": "SYY (2015) short leg + 200d-MA gate (our addition).",
        "tickers": {"cash": "BIL"},  # ticker ROLES live in config (A9)
    },
    "syy_ls": {
        "label": (
            "SYY long-short reference: long cheapest x low-IVOL / "
            "short most-overpriced x high-IVOL, 50/50 dollar-neutral"
        ),
        "citation": "SYY (2015) extreme-cell spread — reference mode.",
        "tickers": {"cash": None},
    },
}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    fund = pd.read_parquet(ensure_cache("fundamentals_ttm_pit.parquet")).sort_index()
    fund.columns = pd.MultiIndex.from_tuples(
        [(f, str(t).replace(".", "-")) for f, t in fund.columns],
        names=fund.columns.names,
    )
    fld = {}
    for f in fund.columns.get_level_values(0).unique():
        fr = fund.xs(f, axis=1, level=0).astype(float)
        fr.index = fr.index.to_period("M")
        fld[f] = fr
    taa = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).astype(float)
    spy = taa["SPY"].copy()
    bil = taa["BIL"].copy()
    spy_ret = spy.reindex(px.index).ffill().pct_change(fill_method=None)
    _panel_cache["panels"] = (px, fld, spy, bil, spy_ret)
    return _panel_cache["panels"]


def _build_anomaly_frames(fld):
    """Cross-sectional anomaly input frames, (period x ticker).

    Higher value = more overpriced for every key except that momentum is
    inverted later at rank time (A5). Inf from 0/0 divisions -> NaN.
    """
    ta = fld["ta"]
    ni = fld["ni_ttm"]
    gp = fld["gp_ttm"]
    cfo = fld["cfo_ttm"]
    debt = fld["debt"]
    eq = fld["equity"]
    cash = fld["cash"]
    ca = fld["ca"]
    cl = fld["cl"]
    shares = fld["shares"]
    ni_ta = ni / ta
    frames = {
        # 1. distress proxy (CHS -> debt/ta and -ni/ta)
        "distress_a": debt / ta,
        "distress_b": -ni_ta,
        # 2. simplified Ohlson O-score
        "ohlson": -ni_ta + debt / ta - cash / ta - ca / cl,
        # 3. net stock issues (1y % change in shares)
        "issues": shares / shares.shift(12) - 1.0,
        # 4. total accruals
        "accruals": (ni - cfo) / ta,
        # 5. net operating assets
        "noa": (ta - cash) / ta - eq / ta,
        # 7. gross profitability (negated: low profitability = overpriced)
        "gprof": -gp / ta,
        # 8. asset growth (1y % change in ta)
        "agrow": ta / ta.shift(12) - 1.0,
        # 9. ROA (negated)
        "roa": -ni_ta,
    }
    return {k: v.replace([np.inf, -np.inf], np.nan) for k, v in frames.items()}


def _compute_ivol(px, spy_ret, months):
    """IVOL = std of daily SPY-regression residuals, 21 trading days ending
    at each formation month-end (A4). Vectorized per month over tickers."""
    ivol = pd.DataFrame(np.nan, index=months, columns=px.columns)
    r = px.pct_change(fill_method=None)
    for M in months:
        i = px.index.get_loc(M)
        if i < IVOL_WINDOW:
            continue
        Rw = r.iloc[i - IVOL_WINDOW + 1 : i + 1]
        mw = spy_ret.iloc[i - IVOL_WINDOW + 1 : i + 1]
        if not bool(mw.notna().all()):
            continue
        ok = Rw.notna().all(axis=0)
        if not bool(ok.any()):
            continue
        Rn = Rw.loc[:, ok].values  # (21, K)
        mn = mw.values  # (21,)
        Rc = Rn - Rn.mean(axis=0)
        mc = mn - mn.mean()
        denom = float((mc**2).sum())
        if denom <= 0:
            continue
        beta = (Rc * mc[:, None]).sum(axis=0) / denom
        resid = Rc - mc[:, None] * beta[None, :]
        ivol.loc[M, ok] = resid.std(axis=0, ddof=1)
    return ivol


# ============================================================
# STRATEGY
# ============================================================
class SYYShortAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SYYShortAlgo":
        key = mode.lower()
        if key not in SYY_MODE_REGISTRY:
            raise ValueError(f"Unknown SYY mode: {mode}")
        cfg = SYY_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return SYYShortAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="syy_short", tickers=None, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.index = index
        self.investable = []
        self._n_short = {}  # month -> # names in short cell (diagnostic)
        self._n_long = {}  # month -> # names in long cell (diagnostic)
        self._gate_on = {}  # month -> gate active? (diagnostic, gated mode)
        self._skipped = []  # months skipped for <MIN_CANDIDATES (diagnostic)

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        px, fld, spy, bil, spy_ret = _load_panels()
        anom = _build_anomaly_frames(fld)
        fund_periods = set(fld["ta"].index)

        # last-tradable-day month labels (values unchanged; signal dates
        # must be trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index

        # 12-1 momentum on month-end closes (A5)
        mom = px_m.shift(1) / px_m.shift(13) - 1.0

        # IVOL panel (A4)
        ivol = _compute_ivol(px, spy_ret, months)

        # 200d-MA gate series sampled at month-ends (A9). taa_prices.csv is
        # calendar-day (weekends/holidays = NaN), so drop to trading days
        # before the rolling mean — otherwise a single NaN weekend poisons
        # the whole 200-day window.
        spy_td = spy.dropna()
        ma200 = spy_td.rolling(MA200_WINDOW, min_periods=MA200_WINDOW).mean()
        gate = (spy_td < ma200).reindex(_td).ffill().fillna(False)

        tickers = list(px.columns) + ["BIL"]
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        for M in months:
            per = M.to_period("M")
            fper = per - 1  # 1-month PIT lag on fundamentals (A2)
            if fper not in fund_periods or (per - 13) not in fund_periods:
                continue
            pit = set(members_on(self.index, M.date()))
            cand = [t for t in pit if t in px.columns]
            if not cand:
                continue
            df = pd.DataFrame({k: anom[k].loc[fper].reindex(cand) for k in _ANOM_KEYS})
            df["mom"] = mom.loc[M].reindex(cand)
            df["ivol"] = ivol.loc[M].reindex(cand)
            df = df.dropna()
            if len(df) < MIN_CANDIDATES:
                self._skipped.append(M)
                continue
            # rank percentiles: higher = more overpriced (A5: momentum inverted)
            ranks = pd.DataFrame(index=df.index)
            ranks["distress"] = 0.5 * (df["distress_a"].rank(pct=True) + df["distress_b"].rank(pct=True))
            for k in ["ohlson", "issues", "accruals", "noa", "gprof", "agrow", "roa"]:
                ranks[k] = df[k].rank(pct=True)
            ranks["momentum"] = (-df["mom"]).rank(pct=True)
            comp = ranks.mean(axis=1)  # mispricing composite (paper: avg of percentiles)
            mp_q = pd.qcut(comp, 5, labels=False, duplicates="drop")
            iv_q = pd.qcut(df["ivol"], 5, labels=False, duplicates="drop")
            if mp_q.nunique() < 5 or iv_q.nunique() < 5:
                self._skipped.append(M)
                continue
            short_cell = comp[(mp_q == mp_q.max()) & (iv_q == iv_q.max())].index.tolist()
            long_cell = comp[(mp_q == mp_q.min()) & (iv_q == iv_q.min())].index.tolist()
            self._n_short[M] = len(short_cell)
            self._n_long[M] = len(long_cell)

            if self.mode == "syy_short":
                if short_cell:
                    B.loc[M, short_cell] = -1.0 / len(short_cell)
            elif self.mode == "syy_gated":
                active = bool(gate.loc[M])
                self._gate_on[M] = active
                if active:
                    if short_cell:
                        B.loc[M, short_cell] = -1.0 / len(short_cell)
                else:
                    B.loc[M, "BIL"] = 1.0
            elif self.mode == "syy_ls":
                if long_cell:
                    B.loc[M, long_cell] = 0.5 / len(long_cell)
                if short_cell:
                    B.loc[M, short_cell] = -0.5 / len(short_cell)
            else:
                raise ValueError(f"Unknown SYY mode: {self.mode}")
        return B

    def compute_valid_start_date(self, prices_daily):
        # Binding constraint: fundamentals with 1-month lag + 12-month
        # changes need fund periods P-1 and P-13 (A2).
        _, fld, _, _, _ = _load_panels()
        fund_periods = set(fld["ta"].index)
        px, _, _, _, _ = _load_panels()
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        for M in _td:
            per = M.to_period("M")
            if (per - 1) in fund_periods and (per - 13) in fund_periods:
                return M
        return prices_daily.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        # NOTE: short weights (negative) are intentional here. AlgoResult
        # computes r = 1 + sum((X-1)*B), which is exactly the short-book
        # P&L. Gross of borrow costs (A1) — see module docstring flag.
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally; merge BIL
        # (needed for the gated mode's cash leg) onto the price panel.
        px, _, _, bil, _ = _load_panels()
        px = px.copy()
        px["BIL"] = bil.reindex(px.index).ffill()
        return self.run_daily_direct(px)


def _drawdown_episodes(eq, n=3):
    """Top-n drawdown episodes: (peak, trough, recovery_or_None, depth)."""
    dd = eq / eq.cummax() - 1.0
    tmp = dd.copy()
    out = []
    for _ in range(n):
        if tmp.min() >= -0.005:
            break
        trough = tmp.idxmin()
        peak = eq.loc[:trough].idxmax()
        post = eq.loc[trough:]
        rec = post[post >= eq.loc[peak]]
        rec_date = rec.index[0] if len(rec) else None
        out.append((peak.date(), trough.date(), rec_date.date() if rec_date is not None else None, float(tmp.min())))
        mask_end = rec_date if rec_date is not None else eq.index[-1]
        tmp.loc[peak:mask_end] = 0.0
    return out


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("SYY MISPRICING x IVOL SHORT — validation (LABELED RECONSTRUCTION)")
    print("=" * 72)
    print("*** ALL SHORT RETURNS ARE GROSS OF BORROW COSTS. Net implementable")
    print("*** short returns are typically a fraction of gross (Beneish et al.).")
    results = {}
    algos = {}
    for mode in SYY_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = SYYShortAlgo.from_registry(mode)
        res = algo.run(None)
        # Standalone: lag explicitly (no runner shift).
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        stats = compute_stats(eq)
        results[mode] = stats
        algos[mode] = algo
        n_short = np.mean(list(algo._n_short.values())) if algo._n_short else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  avg short names: {n_short:.0f}  "
            f"skipped months: {len(algo._skipped)}",
            flush=True,
        )

    # syy_gated vs buy-and-hold T-bills during its ACTIVE periods
    print("\n--- syy_gated: active-period comparison vs T-bills ---")
    algo = algos["syy_gated"]
    eq = results["syy_gated"]["equity"]
    eq_m = month_end(eq[eq.notna().any(axis=1)], "last")
    ret_m = eq_m.pct_change().dropna()
    _, _, _, bil, _ = _load_panels()
    bil_m = month_end(bil.reindex(eq_m.index).ffill(), "last").pct_change().dropna()
    gate_months = pd.Series(algo._gate_on)
    n_months = len(ret_m)
    n_active = int(gate_months.sum()) if len(gate_months) else 0
    print(f"  gate active in {n_active}/{n_months} month-ends ({n_active / n_months:.0%} of the window)")
    # Correct attribution: the gate signal at month-end M decides the
    # position HELD during calendar month M+1, so shift by one month-end.
    g_shifted = gate_months.copy()
    g_shifted.index = g_shifted.index + pd.offsets.MonthEnd(1)
    active_idx = ret_m.index.intersection(g_shifted[g_shifted].index)
    if len(active_idx):
        ga = ret_m.loc[active_idx]
        ba = bil_m.reindex(active_idx).dropna()
        g_cagr_act = (1 + ga).prod() ** (12 / len(ga)) - 1
        b_cagr_act = (1 + ba).prod() ** (12 / len(ba)) - 1
        print(f"  months the short book was actually HELD: {len(active_idx)}")
        print(
            f"  mean monthly return while HELD: gated {ga.mean():.2%} "
            f"(min {ga.min():.2%}, max {ga.max():.2%}) vs BIL {ba.mean():.2%}"
        )
        print(f"  ann. return compounded over held months only: gated {g_cagr_act:.2%} vs BIL {b_cagr_act:.2%}")
    bil_stats = compute_stats(bil.reindex(eq.index).ffill().dropna())
    print(
        f"  BIL buy-and-hold over full window: CAGR {bil_stats['CAGR']:.2%}  "
        f"Sharpe {bil_stats['Sharpe']:.2f}  MaxDD {bil_stats['MaxDD']:.2%}"
    )

    print("\n--- drawdown anatomy (syy_short, [observed]) ---")
    for i, (pk, tr, rc, depth) in enumerate(_drawdown_episodes(results["syy_short"]["equity"]), 1):
        print(f"  Episode {i}: peak {pk}, trough {tr}, depth {depth:.2%}, recovered {rc if rc else 'NOT recovered'}")

    print("\nPaper's directional claim (SYY 2015, Table II, 1965-2011 CRSP): the")
    print("most-overpriced x highest-IVOL cell is the worst performer, with")
    print("returns falling monotonically in IVOL among overpriced stocks.")
    print("Our test: syy_short book P&L > 0 (short leg loses money for longs).")


if __name__ == "__main__":
    main()
