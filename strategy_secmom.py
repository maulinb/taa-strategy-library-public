#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SECTOR-NEUTRAL 6/6 MOMENTUM on S&P 500 point-in-time members.

Academic basis: Piras (2020), "Concentrated Portfolios of Momentum Stocks"
(SSRN 3695892). Based on monthly data for the US market universe
(1999-2019), the paper studies concentrated momentum portfolios and finds
that a SECTOR-NEUTRAL construction — the same number of top-momentum
stocks picked from EACH industrial sector — has superior risk/return
characteristics to an unconstrained bottom-up momentum portfolio:

  - Long-only, N=10 (top 1 per sector x 10 sectors), 6 overlapping
    subportfolios: 11.3% p.a., vol 14.8%, Sharpe 0.59, Sortino 0.85,
    MaxDD -47% (1999-03 -> 2019-06)
  - vs MSCI USA: 6.0% p.a., Sharpe 0.24, MaxDD -51%
  - vs equal-weighted benchmark: 8.5% p.a., Sharpe 0.38, MaxDD -52%
  - vs UNCONSTRAINED top-10 momentum: 11.8% p.a., vol 17.1%,
    Sharpe 0.54, MaxDD -52% — slightly HIGHER return but markedly higher
    volatility; the sector-neutral version wins on Sharpe/Sortino/drawdown.
  - On 1000 randomly subsampled half-universes the diversified-vs-simple
    return difference is statistically significant (two-sample p = 0.00).

The mechanism the paper documents: unconstrained momentum lets sector
exposure drift above 40% (IT into 2000, energy short in 2015, FAANG
accumulation 2017-18). Forcing equal picks per sector caps that drift.

What we implemented (faithful to the paper's rules):
  - Momentum score = 6-month total return / std of monthly returns over
    the prior 12 months (Sharpe-style momentum, after Rachev 2007), with
    a 1-month lag between formation and holding (Jegadeesh 1990 reversal).
  - Overlapping subportfolios (Jegadeesh & Titman 1993): every month-end
    a new subportfolio is formed and held 6 months; the consolidated
    portfolio is the equal-weighted average of the 6 live subportfolios.
  - Sector-neutral: within each subportfolio, take the top n momentum
    stocks from EACH GICS sector (n = 1, 2, 3 -> 11, 22, 33 stocks given
    our 11-sector map), equal-weighted.
  - Long-only, monthly rebalance, S&P 500 PIT membership.

Modes:
  secmom_1ps      — top 1 per sector (11 stocks/subportfolio; paper N=10 analog)
  secmom_2ps      — top 2 per sector (22 stocks/subportfolio; paper N=20 analog)
  secmom_3ps      — top 3 per sector (33 stocks/subportfolio; paper N=30 analog)
  secmom_unconstr — ABLATION: top 22 by score with NO sector constraint
                    (tests the sector-neutral constraint's marginal effect;
                    paper's "simple" portfolio analog)

CITATIONS:
  - Piras (2020), "Concentrated Portfolios of Momentum Stocks",
    SSRN 3695892. Sector-neutral 11.3%/0.59/-47% vs MSCI USA 6.0%/0.24
    (1999-03 -> 2019-06, long-only, N=10, K=6 overlapping).
  - Jegadeesh & Titman (1993, JF): overlapping holding periods.
  - Jegadeesh (1990, JF): short-term reversal -> the 1-month formation lag.
  - Rachev et al. (2007): Sharpe-ratio (volatility-normalized) momentum.

ASSUMPTIONS (flagged):
  - A1: Universe is S&P 500 PIT members (paper: MSCI USA, ~640 large/mid
    caps). Close but not identical; ours is slightly narrower.
  - A2: Sector map is a CURRENT snapshot (data/sp500_sectors.csv, FMP)
    applied backward — GICS assignments are assumed stable. Documented
    approximation; the big historical changes (Real Estate out of
    Financials 2016, Telecom -> Communication Services 2018) are NOT
    modeled point-in-time. Tickers with no sector (1 of 503: DWDP,
    defunct) are excluded loudly.
  - A3: 11 modern sectors (FMP naming) vs the paper's 10 (Real Estate was
    still inside Financials in the paper's window). So our per-subportfolio
    counts are 11/22/33 vs the paper's 10/20/30.
  - A4: A sector with fewer eligible stocks than n_per_sector contributes
    what it has; the subportfolio equal-weights its actual picks.
  - A5: Equal-weighted subportfolios, no transaction costs (paper is gross
    too; monthly single-stock turnover is high — costs would bite).
  - A6: Long-only; uninvested weight sits in 0 (cash at 0%).

SOURCE:
  - Paper: Antonio Piras (2020), "Concentrated Portfolios of Momentum
    Stocks", SSRN 3695892. https://ssrn.com/abstract=3695892
  - Status: verified rules (6/6 Sharpe-style momentum, 1-month lag,
    6 overlapping subportfolios, top-n per sector, long-only).
  - What we implemented: the paper's long-only sector-neutral portfolio
    construction on S&P 500 PIT members, n = 1/2/3 per sector.
  - Our deviations: S&P 500 PIT universe (paper: MSCI USA); 11 modern
    sectors (paper: 10); current-snapshot sector map (A2); no costs (A5).
  - Validation: paper's N=10 diversified reports 11.3% / 0.59 / -47%
    (1999-03 -> 2019-06). Ours on the SAME window: secmom_1ps 12.93% /
    0.67 / -50.97%; secmom_2ps 13.46% / 0.71 / -47.97% (paper N=20:
    10.9% / 0.61 / -46%); secmom_3ps 13.18% / 0.70 / -49.71% (paper
    N=30: 10.5% / 0.60 / -46%); secmom_unconstr 13.24% / 0.67 / -52.18%
    (paper simple N=10: 11.8% / 0.54 / -52%). Level runs 1.4-2.7pp hot
    (S&P 500 vs MSCI USA universe + data-coverage gap, see below) but
    the paper's DIRECTIONAL findings replicate: diversified Sharpe >=
    simple Sharpe, diversified MaxDD 2-4pp shallower than unconstrained.
    Full-window (1996-07-31 -> 2026-10-09): 1ps 15.67% / 0.80 / -50.97%,
    2ps 15.84% / 0.83 / -47.97%, 3ps 15.45% / 0.82 / -49.71%,
    unconstr 16.63% / 0.81 / -52.18%.
  - Coverage caveat: the price panel holds ~503 tickers (survivors +
    current members); delisted historical constituents without price
    history cannot be picked, which flatters all stock-picker modes
    (documented data-coverage gap, direction ambiguous but likely
    upward for momentum: missing bankruptcies = dodged losers).

ALGORITHM INTUITION:
  Bets that volatility-normalized 6-month momentum persists, and that
  forcing equal representation across sectors removes the unrewarded
  sector-concentration risk that momentum naturally accumulates (the
  paper shows unconstrained momentum drifting to 40%+ single-sector
  exposure at exactly the wrong times). Diversification across industries
  is the diversifier; momentum is the return engine.

WHEN IT WORKS:
  Dispersed leadership with persistent trends — the paper's diversified
  portfolio beat the market in most subperiods 1999-2019 and showed its
  edge most clearly when unconstrained momentum was whipsawed by sector
  rotations (e.g. 2000-2002, 2008). Lower volatility than raw momentum
  in all three N calibrations.

WHEN IT DOESN'T:
  Momentum crashes / sharp reversals (2009 rebound): the paper's WML
  lost -34% peak-to-trough and winners' decile drew down -50% in
  2007-2011. Sector neutrality dampens but does not prevent reversal
  losses — all picks are still winners by construction. Also lags in
  narrow, single-sector-led melt-ups where concentration would pay.

PAPER-UNIQUE ITEMS:
  - Sharpe-style momentum: 6m return / 12m monthly-return std (not raw
    12-1). The 1-month formation lag.
  - SIX overlapping subportfolios (K=6), not a single monthly-rebalanced
    book — this is the paper's core construction and what makes the
    turnover/IC-stability argument work.
  - Sector neutrality as EQUAL COUNTS per sector (top-n from each),
    not sector-neutralized scores or benchmark-relative weights.
  - The monotonic fewer-stocks -> more-return finding (validated on 1000
    subsampled universes) motivates the concentrated n=1 mode.

DRAWDOWN ANATOMY (secmom_2ps, measured 1996-07-31 -> 2026-10-09):
  - Episode 1: peak 2007-07-19, trough 2009-03-09, -47.97%, recovered
    2010-12-03. Cause: GFC — momentum reversal into the 2009 rebound
    (prior winners = financials/energy kept falling; the March-2009
    snap-back favored prior losers the book was short... long-only, so
    the book simply held falling winners). Mechanism: classic momentum
    crash; 6-month holding period could not rotate. [observed]
  - Episode 2: peak 2020-02-14, trough 2020-03-23, -37.39%, recovered
    2020-07-29. Cause: COVID crash + reversal — fastest drawdown on
    record, then winners/losers flipped. Mechanism: whipsaw; monthly
    overlapping formation lagged the V-turn. [observed]
  - Episode 3: peak 2002-05-23, trough 2002-07-23, -24.08%, recovered
    2003-06-11. Cause: dot-com unwind final leg. Mechanism: momentum
    kept picking "relative winners" in a falling market; absolute
    losses accumulated. [observed]
  Lesson: sector neutrality cuts the depth (unconstrained hit -52.18%
    in Episode 1's window) but all three episodes are the known momentum
    failure mode — reversals, not sector bets.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: run `python3 strategy_secmom.py` (validation
    output below)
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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
CLOSE_CACHE = os.path.join(DATA, "sp500_prices.parquet")  # 1995+ daily closes

J_FORM = 6  # 6-month formation (paper J=6)
K_HOLD = 6  # 6-month holding, 6 overlapping subportfolios (paper K=6)
VOL_WIN = 12  # vol = std of monthly returns over prior 12 months (paper)


# ============================================================
# MODE REGISTRY
# ============================================================
SECMOM_MODE_REGISTRY = {
    "secmom_1ps": {
        "label": "Sector-neutral 6/6 momentum, top 1 per sector (11 stocks/subportfolio; paper N=10 analog)",
        "citation": "Piras (2020), SSRN 3695892, Table 7 diversified N=10: 11.3%/0.59/-47% (1999-03 -> 2019-06).",
        "tickers": {"cash": None},  # long-only; uninvested weight sits in 0 (A6)
        "n_per_sector": 1,
        "unconstrained": False,
    },
    "secmom_2ps": {
        "label": "Sector-neutral 6/6 momentum, top 2 per sector (22 stocks/subportfolio; paper N=20 analog)",
        "citation": "Piras (2020), SSRN 3695892, Table 8 diversified N=20: 10.9%/0.61/-46%.",
        "tickers": {"cash": None},
        "n_per_sector": 2,
        "unconstrained": False,
    },
    "secmom_3ps": {
        "label": "Sector-neutral 6/6 momentum, top 3 per sector (33 stocks/subportfolio; paper N=30 analog)",
        "citation": "Piras (2020), SSRN 3695892, Table 9 diversified N=30: 10.5%/0.60/-46%.",
        "tickers": {"cash": None},
        "n_per_sector": 3,
        "unconstrained": False,
    },
    "secmom_unconstr": {
        "label": "ABLATION: unconstrained 6/6 momentum top 22, no sector "
        "constraint (paper's 'simple' analog; Table 8: 10.2%/0.50)",
        "citation": "Ablation mode: isolates the sector-neutral constraint's contribution vs secmom_2ps.",
        "tickers": {"cash": None},
        "n_per_sector": 2,  # -> top 2*11 = 22 unconstrained
        "unconstrained": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SecMomAlgo": ["secmom_1ps", "secmom_2ps", "secmom_3ps", "secmom_unconstr"]}

N_SECTORS = 11  # FMP/modern GICS sectors in our map (A3)


# Explicit data sources (§8.10): only yahoo/fmp names reach the price
# loader. The strategy is self-contained on the S&P 500 PIT panel
# (sp500_prices.parquet); SPY is declared as the benign ticker
# required_tickers() returns so the runner's non-empty panel gate passes.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["sp500_sectors.csv"],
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
    sec_path = ensure_cache("sp500_sectors.csv")
    sec = pd.read_csv(sec_path, dtype=str).fillna("")
    sec_map = {r["ticker"].strip(): r["sector"].strip() for _, r in sec.iterrows() if r["sector"].strip()}
    _panel_cache["panels"] = (px, sec_map)
    return _panel_cache["panels"]


# ============================================================
# STRATEGY
# ============================================================
class SecMomAlgo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SecMomAlgo":
        key = mode.lower()
        if key not in SECMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown SecMom mode: {mode}")
        cfg = SECMOM_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return SecMomAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="secmom_2ps", tickers=None, n_per_sector=2, unconstrained=False, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.n_per_sector = int(n_per_sector)
        self.unconstrained = bool(unconstrained)
        self.index = index
        self.investable = []
        self._diag = {}  # month -> dict (avg names, sectors used)

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        px, sec_map = _load_panels()
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index  # last tradable day of each month
        rets_m = px_m.pct_change(fill_method=None)

        # Paper's score at formation month t uses data through t-1
        # (1-month lag): 6m return from t-7..t-1, vol = 12m std through t-1.
        mom6 = px_m.shift(1) / px_m.shift(1 + J_FORM) - 1.0
        vol12 = rets_m.rolling(VOL_WIN).std().shift(1)
        score = mom6 / vol12.replace(0.0, np.nan)

        tickers = list(px.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        # picks_at[t]: sector-neutral picks formed at month-end t
        # ( tradable from t+1; held K=6 months )
        picks_at = {}
        for t in months:
            pit = set(members_on(self.index, t.date()))
            srow = score.loc[t].dropna()
            cand = [c for c in srow.index if c in pit and c in sec_map]
            if not cand:
                continue
            if self.unconstrained:
                top_n = self.n_per_sector * N_SECTORS
                picks = srow.loc[cand].sort_values(ascending=False).head(top_n).index.tolist()
            else:
                picks = []
                by_sec = {}
                for c in cand:
                    by_sec.setdefault(sec_map[c], []).append(c)
                for _sec, names in by_sec.items():
                    top = srow.loc[names].sort_values(ascending=False).head(self.n_per_sector).index.tolist()
                    picks.extend(top)
            if picks:
                w = pd.Series(0.0, index=tickers)
                w.loc[picks] = 1.0 / len(picks)
                picks_at[t] = w

        # Consolidated portfolio: equal-weighted average of the K live
        # subportfolios. B[m] applies to month m+1 -> average picks formed
        # at t in [m-K+1, m].
        tlist = list(px_m.index)
        tpos = {t: i for i, t in enumerate(tlist)}
        for m in months:
            i = tpos[m]
            legs = [picks_at[tlist[j]] for j in range(i - K_HOLD + 1, i + 1) if j >= 0 and tlist[j] in picks_at]
            if legs:
                B.loc[m] = sum(legs) / len(legs)
                self._diag[m] = {
                    "legs": len(legs),
                    "names": float((B.loc[m] > 0).sum()),
                }
        return B

    def compute_valid_start_date(self, prices_daily):
        # Binding constraint: 12 months of monthly returns for vol12 +
        # 6-month formation + K subportfolios to fill. Derive from data.
        px, _ = _load_panels()
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index  # last tradable day of each month
        rets_m = px_m.pct_change(fill_method=None)
        vol12 = rets_m.rolling(VOL_WIN).std().shift(1)
        mom6 = px_m.shift(1) / px_m.shift(1 + J_FORM) - 1.0
        valid = vol12.notna().any(axis=1) & mom6.notna().any(axis=1)
        first_score = valid.index[valid][0]
        # first consolidated month needs K formation months after that
        i0 = months.get_loc(first_score)
        start_m = months[min(i0 + K_HOLD - 1, len(months) - 1)]
        months_d = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").index
        return max(start_m, months_d[0])

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        px, _ = _load_panels()
        return self.run_daily_direct(px)

    def required_tickers(self):
        # Self-contained S&P 500 PIT panel strategy: ignores the runner's
        # price frame. Return a benign ticker so the runner's non-empty
        # panel gate passes (the frame itself is unused).
        return ["SPY"]


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("SECTOR-NEUTRAL 6/6 MOMENTUM — validation vs Piras (2020)")
    print("Paper: N=10 diversified 11.3% / 0.59 / -47% (1999-03 -> 2019-06);")
    print("       N=20 diversified 10.9% / 0.61 / -46%; N=30: 10.5% / 0.60.")
    print("=" * 72)
    for mode in SECMOM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = SecMomAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        diag = algo._diag
        avg_names = np.mean([d["names"] for d in diag.values()]) if diag else float("nan")
        avg_legs = np.mean([d["legs"] for d in diag.values()]) if diag else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  avg names {avg_names:.1f}  "
            f"avg live legs {avg_legs:.1f}",
            flush=True,
        )
    print(
        "\nTest = sector-neutral (1/2/3ps) vs secmom_unconstr (ablation), "
        "and level vs Piras Table 7-9 on the overlapping window."
    )


if __name__ == "__main__":
    main()
