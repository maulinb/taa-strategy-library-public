#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
O'SHAUGHNESSY SCREENS — "What Works on Wall Street" (4th ed., 2012).
====================================================================
James P. O'Shaughnessy backtested dozens of mechanical stock screens on
Compustat 1927-2009 and published three flagship composites, all with
explicit, implementable rules:

  Cornerstone Value: from "Market Leaders" (above-average market cap, shares
    outstanding, cash flow, and 1.5x-average sales), buy the 50 stocks with
    the highest dividend yield (4th ed: shareholder yield = dividends +
    buybacks). Rebalanced yearly.
  Cornerstone Growth: EPS higher than the prior year, P/S < 1.5, then the 50
    stocks with the best 1-year price appreciation. Rebalanced yearly.
    (O'Shaughnessy's punchline: even the growth screen needs a value anchor —
    low P/S was the single best value predictor in his tests.)
  Tiny Titans: market cap $25-250M, P/S < 1, top 25 by 52-week relative
    strength. Rebalanced yearly (quarterly rebalancing enhances per
    Stockopedia's writeup; AAII tracks monthly).

Modes (annual rebalance, next-open execution, 2bps half-turnover cost):
  os_cornerstone_value   — Market-Leaders filter -> top 50 by TTM div yield
  os_cornerstone_growth  — EPS YoY up + P/S<1.5 -> top 50 by 12m momentum
  os_tiny_titans         — S&P SmallCap 600, P/S<1 -> top 25 by 12m momentum

SURVIVORSHIP/PIT NOTES:
  Membership is point-in-time (data/investable_universe.py). The price panels
  cover 786 S&P 500 names (2015+) and 886 S&P 600 names (2019+); delisted
  ever-members missing from FMP history cannot be traded, so CAGRs are UPPER
  BOUNDS (measured impact on the sibling stock-picker family, Oct 2026:
  momentum-only 24.26% on current constituents -> 13.74% on ever-members).

SOURCE:
  - Book: James P. O'Shaughnessy, "What Works on Wall Street", 4th ed.
    (McGraw-Hill, 2012). 3rd-ed figures via Stockopedia/AAII writeups.
  - Status: labeled reconstruction. The rules below are the book's; the
    universe substitutions (PIT S&P 500 for "All Stocks"/"Large Stocks", PIT
    S&P 600 for micro-caps), median-for-mean filters, TTM-quarterly
    fundamentals, and 12-1 momentum for 52-week relative strength are OUR
    SPEC, documented under PAPER-UNIQUE ITEMS.
  - What we implemented: the three screens' full filter chains on PIT data;
    annual (December) rebalance per the book; top-50/50/25 equal-weight;
    next-open execution; 2bps half-turnover cost.
  - Deviations from O'Shaughnessy (2012):
      * Universe: book uses All Stocks / Large Stocks (Compustat). Ours: PIT
        S&P 500 (Cornerstone) and PIT S&P 600 (Tiny Titans) — large-cap-only
        and small-cap-only adaptations.
      * "Above average" Market-Leaders cutoffs -> above cross-sectional
        MEDIAN (robust to mega-cap skew); sales > 1.5x median.
      * Cash flow per share: book uses (income + depreciation)/shares;
        quarterly D&A is unavailable, so we use operating-cash-flow per
        share (CFO already adds back D&A) — documented proxy.
      * Shareholder yield (4th ed Cornerstone Value) -> plain TTM dividend
        yield (buyback yield computable but the book's headline 1952-2003
        figures were on dividend yield; see validation note).
      * Tiny Titans $25-250M market-cap band DROPPED: S&P 600 members are
        ~$1B+; the band would admit almost nothing. Kept: P/S<1, top-25
        12m momentum, $500k/day liquidity floor (book's universe spec).
      * 52-week relative strength vs S&P 500 -> 12-1 raw price momentum
        (no index-relative step; documented).
      * No utility exclusion (no PIT industry map available).
  - Validation targets (published): Tiny Titans ~17.7%/yr 1927-2009 (4th ed;
    ~19% real 1951-2004 per Stockopedia); Cornerstone Value 15.78%/yr
    1952-2003 (Sharpe 0.65), 17.09% buyback-adjusted (Sharpe 0.73), per the
    book via Stockopedia. Our window (2018+/2020+) and universes differ
    enormously — expect direction, not levels, to rhyme.

ALGORITHM INTUITION:
  The bet is that cheapness (P/S, dividend yield) predicts returns better
  than cheapness-on-earnings, because sales and dividends are harder to
  manipulate than EPS — and that stapling a momentum leg (12m winners) onto
  the value screen avoids value traps. Cornerstone Value is "Dogs of the
  Dow, diversified 5x"; Tiny Titans is deep-value micro-cap + momentum.

WHEN IT WORKS:
  Value-led recoveries and broadening bull markets (the screens load up on
  out-of-favor cyclicals, exactly what leads early-cycle). Tiny Titans in
  small-cap momentum regimes.

WHEN IT DOESN'T:
  Mega-cap growth monocultures (2017-2021, 2023-2024): the screens
  structurally underweight the winners. Dividend-yield screens suffer when
  yields are a distress signal (2008 financials, 2020 energy). Tiny Titans'
  published 39% volatility is not a backtest artifact — micro/small value+
  momentum concentrates crash risk.

PAPER-UNIQUE ITEMS:
  - PIT discipline: month-end T uses only fundamentals with acceptedDate <=
    T (data/fundamentals_ttm_pit.parquet, built by
    data/build_fundamentals_ttm_pit.py); membership via members_on(); the
    $500k/day liquidity floor uses trailing-20d dollar volume strictly
    before T.
  - Market cap at T = PIT quarterly shares x close(T). P/S = mktcap /
    TTM revenue. Momentum = close(T-1m)/close(T-12m) - 1 (12-1).
  - EPS YoY (Cornerstone Growth): TTM net income at T vs TTM net income
    12 months earlier (book: "EPS higher than the previous year").
  - Rebalance: December month-ends only (book: yearly). First signal with
    picks Dec-2016 (value; growth's EPS-up filter first binds Dec-2017) /
    Dec-2020 (sp600; panel starts 2019).
  - Execution: signal at December close -> trade next open, 2bps
    half-turnover. Between rebalances positions ride (no monthly churn).

DRAWDOWN ANATOMY:
  (Observed, total-return panel Nov 2026, equity_net; episode
  attribution inferred — needs review via holdings-level
  decomposition.)
  - Cornerstone Value: worst -40.47%, peak 2020-01-17, trough
    2020-03-23, recovered 2021-01-06 (Mar-2020 energy/dividend cuts
    on a yield-loaded book). Second -15.60%, peak 2024-11-29, trough
    2025-04-08, recovered 2025-08-22 (2025 tariff drawdown).
  - Cornerstone Growth: worst -45.13%, peak 2020-02-12, trough
    2020-03-23, recovered 2020-11-24. Second -21.99%, peak
    2022-04-20, trough 2022-09-26, recovered 2023-12-14 (2022
    growth drawdown). Growth draws down deeper than Value in both
    crashes — momentum-on-value has no defensive tilt.
  - Tiny Titans: worst -24.00%, peak 2025-02-18, trough 2025-04-08,
    recovered 2025-07-23 (2025 tariff drawdown, not Mar-2020).
    Second -22.49%, peak 2021-11-16, trough 2022-09-26, recovered
    2023-07-28. Small-cap momentum whipsaws hardest in rate-shock
    regimes.
  - Observed vs inferred: MaxDD depths observed; episode attribution
    inferred — needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_oshaughnessy.py")
  - Strategy-specific: data/oshaughnessy_validation_20261012.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new proxy or dropped
    filter gets a bullet here.
  - PAPER-UNIQUE ITEMS: keep the PIT/audit details in sync with the code.
  - DRAWDOWN ANATOMY: mark observed vs inferred; never present an
    inferred episode as observed.
  - WHERE TO FIND RESULTS: keep file names correct.
  Stale docs are worse than no docs — mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

# Explicit data sources: only yahoo/fmp names reach the price loader.
# O'Shaughnessy self-loads its PIT OHLCV/fundamental/dividend panels;
# SPY is the non-empty panel the runner supplies per required_tickers().
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv_tr.parquet", "sp600_ohlcv_tr.parquet", "fundamentals_ttm_pit.parquet"],
    "csv": ["divyield_ttm.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SP500_OHLCV = os.path.join(DATA, "sp500_ohlcv_tr.parquet")
SP600_OHLCV = os.path.join(DATA, "sp600_ohlcv_tr.parquet")
try:
    FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    FUND_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")
try:
    DIVY_CACHE = ensure_cache("divyield_ttm.csv")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    DIVY_CACHE = os.path.join(DATA, "divyield_ttm.csv")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)

MODE_PARAMS = {
    "os_cornerstone_value": {
        "label": "O'Shaughnessy Cornerstone Value: Market Leaders -> top 50 div yield",
        "universe": "sp500",
        "screen": "value",
        "top_n": 50,
        "tickers": {"cash": None},
    },
    "os_cornerstone_growth": {
        "label": "O'Shaughnessy Cornerstone Growth: EPS up + P/S<1.5 -> top 50 momentum",
        "universe": "sp500",
        "screen": "growth",
        "top_n": 50,
        "tickers": {"cash": None},
    },
    "os_tiny_titans": {
        "label": "O'Shaughnessy Tiny Titans (S&P 600 adaptation): P/S<1 -> top 25 momentum",
        "universe": "sp600",
        "screen": "titans",
        "top_n": 25,
        "tickers": {"cash": None},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv(universe):
    # Total-return OHLCV (data/build_ohlcv_tr.py): raw FMP OHLCV x Yahoo
    # total-return-close factor, so dividends are INCLUDED in returns.
    # The raw panels excluded dividends and understated these value
    # screens by ~3-4pp/yr (Nov 2026 fix).
    path = ensure_cache("sp500_ohlcv_tr.parquet") if universe == "sp500" else ensure_cache("sp600_ohlcv_tr.parquet")
    px = pd.read_parquet(path).sort_index()
    return (
        px["Close"].astype(float),
        px["Open"].astype(float),
        px["High"].astype(float),
        px["Low"].astype(float),
        px["Volume"].astype(float),
    )


def load_fund_panel():
    """Field -> DataFrame(month-end x ticker) from the shared PIT cache."""
    panel = pd.read_parquet(FUND_CACHE)
    return {f: panel[f] for f in panel.columns.levels[0]}


def load_divyield():
    dy = pd.read_csv(DIVY_CACHE, index_col=0, parse_dates=True)
    dy.index = pd.to_datetime(dy.index)
    return dy


# ============================================================
# STRATEGY
# ============================================================
class OShaughnessy(Algo):
    """O'Shaughnessy mechanical screens. Annual (December) rebalance."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "OShaughnessy":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown oshaughnessy mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return OShaughnessy(mode=key, **cfg, **kwargs)

    def __init__(self, mode="os_cornerstone_value", universe="sp500", screen="value", top_n=50, gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.universe = universe
        self.screen = screen
        self.top_n = top_n
        self.gamma = gamma
        self._coverage = {}

    # --------------------------------------------------------
    def _annual_weights(self, closes, volumes, fund, divy):
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        tickers = list(closes.columns)
        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")
        mom = closes_m.shift(1) / closes_m.shift(12) - 1.0  # 12-1
        rev = fund["rev_ttm"].reindex(months)
        ni = fund["ni_ttm"].reindex(months)
        cfo = fund["cfo_ttm"].reindex(months)
        shares = fund["shares"].reindex(months)
        dy_m = divy.reindex(months)

        def _row(panel, T, members):
            """Month-end row reindexed to members (missing -> NaN, no KeyError)."""
            return panel.loc[T].reindex(members)

        # December rebalance dates with enough history
        rebals = [
            T
            for T in months
            if T.month == 12 and T >= months[12] and (self.universe != "sp600" or T >= pd.Timestamp("2020-12-31"))
        ]
        B = pd.DataFrame(0.0, index=rebals, columns=tickers)

        for T in rebals:
            tstr = T.date().isoformat()
            members = [t for t in members_on(self.universe, tstr) if t in closes.columns]
            if not members:
                continue
            mktcap = _row(shares, T, members) * _row(closes_m, T, members)
            ps = mktcap / _row(rev, T, members)
            mrow = mom.loc[T, members].dropna()
            cand = mrow.index.intersection(ps.dropna().index)
            self._coverage[T] = (len(members), len(cand))
            if len(cand) == 0:
                continue

            picks = []
            if self.screen == "value":
                # Market Leaders: above-median mktcap, shares, CFO/share,
                # sales > 1.5x median; then top-50 by dividend yield.
                cfo_ps = _row(cfo, T, members) / _row(shares, T, members)
                rev_r = _row(rev, T, members)
                sh_r = _row(shares, T, members)
                leaders = [
                    t
                    for t in cand
                    if (
                        mktcap[t] > mktcap.median()
                        and sh_r[t] > sh_r.median()
                        and cfo_ps[t] > cfo_ps.median()
                        and rev_r[t] > 1.5 * rev_r.median()
                    )
                ]
                dy = _row(dy_m, T, leaders).dropna() if leaders else pd.Series(dtype=float)
                # yield must be positive (a 0-yield "top 50" is a data hole)
                dy = dy[dy > 0]
                picks = dy.sort_values(ascending=False).head(self.top_n).index.tolist()
            elif self.screen == "growth":
                # EPS (TTM NI) up YoY and P/S < 1.5 -> top 50 by 12m momentum.
                T12 = T - pd.DateOffset(months=12)
                ni_now = _row(ni, T, cand)
                ni_prev = _row(ni, T12, cand) if T12 in ni.index else pd.Series(np.nan, index=cand)
                qual = [
                    t
                    for t in cand
                    if pd.notna(ni_now[t]) and pd.notna(ni_prev[t]) and ni_now[t] > ni_prev[t] and ps[t] < 1.5
                ]
                picks = mrow.loc[qual].sort_values(ascending=False).head(self.top_n).index.tolist()
            else:  # titans — P/S < 1, $500k/day liquidity -> top 25 momentum
                dv20 = _row(month_end(volumes.rolling(20).mean(), "last"), T, cand) * _row(closes_m, T, cand)
                qual = [t for t in cand if ps[t] < 1.0 and ps[t] > 0 and dv20[t] > 500_000]
                picks = mrow.loc[qual].sort_values(ascending=False).head(self.top_n).index.tolist()

            if picks:
                B.loc[T, picks] = 1.0 / len(picks)
        return B

    # --------------------------------------------------------
    def _run_open(self, closes, opens, B_m, initial_wealth=1.0):
        """Annual decisions, honest next-open execution.

        Signal at December month-end T; old portfolio earns close_T ->
        open_{T+1}; trade at open_{T+1} paying gamma * half-turnover; new
        portfolio earns open -> close daily until the next rebalance.
        Sparse B_m (rebalance months only): positions ride between dates.
        """
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
        trade_map = {}
        for T, w in B_m.iterrows():
            if w.sum() > 0:
                pos = idx.searchsorted(T, side="right")
                if pos < len(idx):
                    trade_map[idx[pos]] = w.values.astype(float)

        P = closes.values
        O = opens.values
        n_days = len(idx)
        b_hat = np.zeros(n)
        wealth = np.full(n_days, initial_wealth)
        turnover = np.zeros(n_days)
        W = initial_wealth
        for d in range(1, n_days):
            o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
            c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
            W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())  # overnight
            day = idx[d]
            if day in trade_map:
                bo = b_hat * o_rel
                s = bo.sum()
                b_open = bo / s if s > 0 else np.zeros(n)
                w = trade_map[day].copy()
                w[~(np.isfinite(O[d]) & np.isfinite(P[d]))] = 0.0
                s = w.sum()
                w = w / s if s > 0 else np.zeros(n)
                to = np.abs(w - b_open).sum() / 2.0
                turnover[d] = to
                W *= 1.0 - self.gamma * to
                b_hat = w
            W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())  # intraday
            bc = b_hat * c_rel
            s = bc.sum()
            b_hat = bc / s if s > 0 else np.zeros(n)
            wealth[d] = W

        wsum = {d: trade_map[d].sum() for d in trade_map}
        traded = np.array([(idx[d] in wsum and wsum[idx[d]] > 0) for d in range(n_days)])
        first = int(np.argmax(traded)) if traded.any() else 0
        eq = pd.Series(wealth, index=idx).iloc[first:]
        to_s = pd.Series(turnover, index=idx).iloc[first:]

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(idx, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq / eq.iloc[0] * initial_wealth
        res.daily_turnover = to_s
        return res

    # --------------------------------------------------------
    def required_tickers(self):
        # run() self-loads its OHLCV universe; give the runner a non-empty panel.
        return ["SPY"]

    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens, _, _, volumes = load_ohlcv(self.universe)
        fund = load_fund_panel()
        divy = load_divyield()
        B_m = self._annual_weights(closes, volumes, fund, divy)
        res = self._run_open(closes, opens, B_m)
        self._last_result = res
        return res


MODE_REGISTRY = {k: OShaughnessy for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"OShaughnessy": ["os_cornerstone_value", "os_cornerstone_growth", "os_tiny_titans"]}

# Per-algorithm ticker roles — the single place to update tickers
# for oshaughnessy. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "cash": None,  # fully-invested screens; empty signal -> cash (0 weight)
}


# ============================================================
# VALIDATION
# ============================================================
from taa_common.metrics import _metrics


def main():
    print("=" * 72)
    print("O'SHAUGHNESSY SCREENS — validation (labeled reconstruction)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = OShaughnessy.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years else 0.0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x  rebalances {len(algo._coverage)}",
            flush=True,
        )
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "cagr": round(cagr, 4),
                "sharpe": round(sharpe, 3),
                "maxdd": round(maxdd, 4),
                "years": round(years, 2),
                "annual_turnover": round(to, 2),
                "rebalances": len(algo._coverage),
            }
        )
    out = os.path.join(DATA, "oshaughnessy_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
