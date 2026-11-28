#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: PortfolioDB (strategy author not named) (2024+), "Volatility-Weighted Global Momentum Portfolio"
  - URL: https://www.portfoliodb.com/portfolios/volatility-weighted-global-momentum-portfolio
  - Status: labeled reconstruction
  - What we implemented: Top 3 of 8 (SPY/QQQ/EEM/EFA/GLD/TLT/IEF/XLE) by blended multi-lookback momentum, inverse-60d-vol weighted; fully invested; monthly.
  - Our deviations: Blended momentum exact formula unspecified — implemented as mean(3m,6m,12m) total returns (ASSUMPTION); intermediate-weighted variant also shipped. Vol lookback 60 trading days assumed. No cash filter per card.
  - Validation: Ours 12.80% CAGR / 0.91 Sharpe / -18.3% MaxDD (2005-11-30 to 2026-10-08) vs PortfolioDB 15.42% / 0.90 / -16.3% (34y). 1Y: ours +23.2% (to Sep-2026) vs pub +37.7% (endpoint-sensitive).
  - _ext_gcf MODES (Nov 25, 2026, low-drawdown extension program):
    volweightedmom_standard_ext_gcf / volweightedmom_intermediate_ext_gcf.
    Same rules; the gold leg is a CHAIN-LINKED series — GC=F (COMEX gold
    futures) returns before GLD's first valid date (seam 2004-11-18), GLD
    returns after it; post-seam levels equal GLD exactly, so the overlap
    window reproduces the original to the digit (measured overlap cost:
    see WHERE TO FIND RESULTS). The mode holds a futures contract, not
    bullion, before the seam — roll/contract difference disclosed; the
    _gcf tier label marks it. GC=F first valid 2000-08-30 (verified
    in-panel); new earliest start 2004-04-30 (EEM-bound + 13m momentum).
    Splice helper: _splice_gold_prices() (level-anchored chain-link,
    equivalent to the smartstack _splice_returns precedent).

Created on Fri Oct  9 2026

@author: maulin

VOLATILITY-WEIGHTED GLOBAL MOMENTUM PORTFOLIO — PortfolioDB batch
-------------------------------------------------------------------
Tactical monthly rotation over eight global asset classes
(SPY, QQQ, EEM, EFA, GLD, TLT, IEF, XLE). Each month the eight are
scored by a blended multi-lookback momentum measure and the top three
are selected, then weighted in inverse proportion to their recent
volatility (least volatile gets the largest allocation). Fully
invested at all times — no cash filter. Rebalanced monthly.

Rules (PortfolioDB card + GitHub description draft, verified Oct 9
2026 — PARTLY SPECIFIED, see assumptions):
  Universe: SPY, QQQ, EEM, EFA, GLD, TLT, IEF, XLE.
  At each month-end, score every asset by blended momentum over several
  lookback windows ("weighted toward the intermediate ones"), select
  the top 3, weight them by inverse recent volatility.

CITATIONS:
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/volatility-weighted-global-momentum-portfolio
    (card: 15.42% CAGR, Sharpe 0.90, max DD -16.26% over 34 years;
    trailing 1Y +37.7%; GFC CAGR +22.1%; dot-com CAGR +6.6%)
  - PortfolioDB description draft (nick-m-hub/portfoliodb):
    description-drafts/volatility-weighted-global-momentum-portfolio.md
  - Family: ReSolve "Adaptive Asset Allocation" (Butler, Philbrick,
    Gordillo & Varadi 2012) — this variant uses inverse-vol weighting
    instead of minimum-variance optimization.

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT
    month (no lookahead). PortfolioDB rebalances at month-end close;
    the one-day lag is the codebase convention.

ASSUMPTIONS (flagged — card does not specify exact blend):
  - A1: blended momentum = mean of 3/6/12-month total returns
    (spec "mom3612"); alternate tested: (1*r3 + 2*r6 + 1*r12)/4
    ("mom3612w", intermediate-weighted per the card's wording).
  - A2: recent volatility = 60-trading-day standard deviation of daily
    total returns, annualized not required (ratio only).
  - A3: no absolute-momentum / cash filter (card shows no cash; fully
    invested in top 3 every month).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 12.80% CAGR / 0.91 Sharpe / -18.3% MaxDD (2005-11-30 to 2026-10-08) vs PortfolioDB 15.42% / 0.90 / -16.3% (34y). 1Y: ours +23.2% (to Sep-2026) vs pub +37.7% (endpoint-sensitive).

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Blended momentum exact formula unspecified — implemented as mean(3m,6m,12m) total returns (ASSUMPTION); intermediate-weighted variant also shipped. Vol lookback 60 trading days assumed. No cash filter per card. Replication status: assumed.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: -15% to -25% despite diversification
    Cause: correlation breakdown (all assets fell together)
    Mechanism: Ranking cannot help when every candidate is negative — the cross-sectional edge disappears in correlated crashes. Relies entirely on the cash/bond filter, which triggers on absolute momentum with a lag.
    Recovery: Rotation resumes once dispersion returns; typically recovers with the market.
    Lesson: In correlated panics, this behaves like its cash filter, not like a diversified portfolio. Don't expect the ranking to protect you — check the absolute-momentum gate.
    [inferred from strategy type; observed Mar 2020 across rotation strategies]
  - Episode: 2022: -15% to -30% as bonds failed as diversifier
    Cause: regime change (rising rates broke stock/bond diversification)
    Mechanism: Bond sleeve — normally the defensive anchor — fell alongside equities. Rotation among losers. Strategies with commodity exposure fared better.
    Recovery: Dependent on regime normalization.
    Lesson: Turn OFF bond-heavy rotation when the rate regime is hostile to duration. The diversification assumption fails when the Fed is the shock.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - _ext_gcf (Nov 25, 2026, low-drawdown extension; standalone,
    runner-equivalent panel, canonical compute_stats — runner-trial
    verified (coordinator-run FILE_FILTER trial, Nov 25, 2026: 45 ran,
    0 omitted): volweightedmom_standard_ext_gcf 2004-04-30 -> 2026-11-23,
    12.86% CAGR / 0.926 Sharpe / -18.28% MaxDD (daily) / -13.36%
    (monthly); volweightedmom_intermediate_ext_gcf 2004-04-30 ->
    2026-11-23, 12.36% / 0.886 / -18.28% / -15.71%. Overlap vs
    originals (2005-11-30 -> 2026-11-23): standard dCAGR +0.04pp,
    intermediate +0.04pp, dMaxDD 0.00pp both, max|dret| 8.2e-03,
    1 diff day each — PASS (within the 0.3pp tier bar). The single
    differing day is 2005-12-01: the original's Oct-2005 12m scores
    are all-NaN (its panel starts Nov 2004), so it holds the
    equal-weight fallback that month while the _ext holds the real
    top-3 — a warmup artifact of the original's short history, not
    a splice defect. Starts match the audit's predicted 2004-04-30
    exactly (a too-wide standalone harness panel first reported
    2004-09-30 — artifact, not a mode defect; the runner hands only
    the mode's own tickers).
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
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["EEM", "EFA", "GC=F", "GLD", "IEF", "QQQ", "SPY", "TLT", "XLE"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Gold seam: GLD's first valid date (verified in-panel 2004-11-18).
# GC=F first valid 2000-08-30 (verified in-panel).
GOLD_SEAM = "2004-11-18"


def _splice_gold_prices(prices: pd.DataFrame) -> pd.Series:
    """Chain-linked gold price series (lowdd-_ext_gcf, Nov 25 2026).

    GC=F (COMEX gold futures) returns before GLD's first valid date,
    GLD returns after — the returns-space chain-link of the smartstack
    _splice_returns precedent, expressed in levels: pre-seam levels are
    GC=F closes scaled so GC=F at the seam equals GLD's seam close;
    post-seam levels ARE GLD closes exactly. Daily/monthly returns of
    the spliced series are therefore GC=F returns before the seam and
    GLD returns after it, with no jump at the seam. NaN wherever
    neither leg has a price (never silently filled).
    """
    gld = prices["GLD"].astype(float)
    gcf = prices["GC=F"].astype(float)
    seam = gld.dropna().index[0]
    # Panel convention: forward-fill a leg across its own non-trading
    # days (GC=F has no quote on 8 equity trading days pre-seam, e.g.
    # the day after Thanksgiving; the runner's panel is ffill'd the
    # same way). Never backfills before inception.
    gcf = gcf.ffill()
    gcf_at_seam = gcf.loc[:seam].dropna()
    if len(gcf_at_seam) == 0:
        raise ValueError("[volweightedmom] GC=F has no valid price at/before the GLD seam")
    scale = float(gld.loc[seam] / gcf_at_seam.iloc[-1])
    gold = gcf * scale
    gold.loc[seam:] = gld.loc[seam:]
    return gold


# ============================================================
# VOL-WEIGHTED MOMENTUM MODE REGISTRY
# ============================================================
VOLWEIGHTEDMOM_MODE_REGISTRY = {
    "volweightedmom_standard": {
        "label": "Volatility-Weighted Global Momentum (standard)",
        "funds": ["SPY", "QQQ", "EEM", "EFA", "GLD", "TLT", "IEF", "XLE"],
        "top_n": 3,
        "score_spec": "mom3612",
        "vol_window": 60,
        "citation": (
            "PortfolioDB card; top 3 of 8 by blended multi-lookback momentum, inverse-60d-vol weighted, monthly"
        ),
    },
    "volweightedmom_intermediate": {
        "label": "Vol-Weighted Momentum (intermediate-weighted blend)",
        "funds": ["SPY", "QQQ", "EEM", "EFA", "GLD", "TLT", "IEF", "XLE"],
        "top_n": 3,
        "score_spec": "mom3612w",
        "vol_window": 60,
        "citation": (
            "Same as standard; momentum = (r3 + 2*r6 + r12)/4 per the card's 'weighted toward the intermediate ones'"
        ),
    },
    # _ext_gcf (lowdd extension, Nov 25 2026): same rules; the gold leg
    # is the chain-linked GC=F -> GLD series (seam 2004-11-18) built by
    # _splice_gold_prices(); "GOLD" is the spliced column, created in
    # prepare_panel()/run() from the panel's GLD + GC=F columns. The
    # mode holds a futures contract, not bullion, before the seam.
    "volweightedmom_standard_ext_gcf": {
        "label": "Volatility-Weighted Global Momentum (standard) — GC=F->GLD chain-link [_ext_gcf]",
        "funds": ["SPY", "QQQ", "EEM", "EFA", "GOLD", "TLT", "IEF", "XLE"],
        "top_n": 3,
        "score_spec": "mom3612",
        "vol_window": 60,
        "citation": (
            "PortfolioDB card; top 3 of 8 by blended multi-lookback momentum, inverse-60d-vol weighted, monthly; "
            "gold leg chain-linked GC=F -> GLD at 2004-11-18 (futures contract pre-seam, not bullion)"
        ),
    },
    "volweightedmom_intermediate_ext_gcf": {
        "label": "Vol-Weighted Momentum (intermediate-weighted blend) — GC=F->GLD chain-link [_ext_gcf]",
        "funds": ["SPY", "QQQ", "EEM", "EFA", "GOLD", "TLT", "IEF", "XLE"],
        "top_n": 3,
        "score_spec": "mom3612w",
        "vol_window": 60,
        "citation": (
            "Same as standard; momentum = (r3 + 2*r6 + r12)/4 per the card's 'weighted toward the intermediate ones'; "
            "gold leg chain-linked GC=F -> GLD at 2004-11-18 (futures contract pre-seam, not bullion)"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "VolWeightedGlobalMomentum": [
        "volweightedmom_standard",
        "volweightedmom_standard_ext_gcf",
        "volweightedmom_intermediate",
        "volweightedmom_intermediate_ext_gcf",
    ]
}


# ============================================================
# VOLATILITY-WEIGHTED GLOBAL MOMENTUM
# ============================================================
class VolWeightedGlobalMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VolWeightedGlobalMomentum":
        key = mode.lower()

        if key not in VOLWEIGHTEDMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown VolWeightedMom registry mode: {mode}")

        cfg = VOLWEIGHTEDMOM_MODE_REGISTRY[key].copy()

        return VolWeightedGlobalMomentum(
            funds=kwargs.pop("funds", cfg["funds"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            score_spec=kwargs.pop("score_spec", cfg["score_spec"]),
            vol_window=kwargs.pop("vol_window", cfg["vol_window"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        top_n=3,
        score_spec="mom3612",
        vol_window=60,
        mode="volweightedmom_standard",
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)

        self.funds = list(funds)
        self.top_n = int(top_n)
        self.score_spec = score_spec
        self.vol_window = int(vol_window)
        self.mode = mode

        self.investable = sorted(set(self.funds))
        self._start_date = None

    # --------------------------------------------------------
    # PANEL CONTRACT (lowdd-_ext_gcf)
    # --------------------------------------------------------
    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract for the _ext_gcf modes.

        The runner's default trim would bind the mode to GLD's 2004
        inception (the module panel carries GLD), and run()'s blanket
        strip would re-bind it the same way — so for a GOLD mode the
        splice happens HERE: build the chain-linked GOLD column from
        the panel's GLD + GC=F, drop both legs, then trim rows on the
        remaining (spliced) universe. Original modes are untouched:
        they take the base Algo trim, which on this module's panel is
        identical to the runner's per-mode scoping (the extra GC=F
        column never binds earlier than GLD).
        """
        if "GOLD" not in self.funds:
            return super().prepare_panel(panel)
        p = panel.copy()
        p["GOLD"] = _splice_gold_prices(p)
        p = p.drop(columns=["GLD", "GC=F"], errors="ignore")
        return p.dropna(axis=0, how="any")

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        need = 13  # 12-month momentum
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)

        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        r12 = prices_m.pct_change(12)

        if self.score_spec == "mom3612w":
            # ASSUMPTION A1-alt: intermediate-weighted blend
            score = (r3 + 2.0 * r6 + r12) / 4.0
        else:
            # ASSUMPTION A1: equal-weighted 3/6/12 blend
            score = (r3 + r6 + r12) / 3.0

        # ASSUMPTION A2: 60-trading-day daily volatility, sampled at the
        # same month-ends as prices_m (last trading day of month)
        daily_rets = prices_daily[self.funds].pct_change()
        vol_d = daily_rets.rolling(self.vol_window, min_periods=self.vol_window // 2).std()
        vol_m = vol_d[vol_d.notna().any(axis=1)].groupby(vol_d[vol_d.notna().any(axis=1)].index.to_period("M")).tail(1)
        # Align vol month-ends to price month-ends (vol starts later due to
        # rolling warmup); ffill is safe for a 60d slow-moving vol measure.
        vol_m = vol_m.reindex(prices_m.index).ffill()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            srow = score.loc[date].dropna()
            vrow = vol_m.loc[date]
            top = srow.sort_values(ascending=False).index[: self.top_n].tolist()

            row = pd.Series(0.0, index=self.investable)
            if not top:
                row[:] = 1.0 / len(self.investable)
            else:
                vols = vrow[top].replace(0.0, np.nan).dropna()
                if vols.empty:
                    for a in top:
                        row[a] = 1.0 / len(top)
                else:
                    inv = 1.0 / vols
                    w = inv / inv.sum()
                    for a in w.index:
                        row[a] = w[a]

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly VolWeightedMom weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily VolWeightedMom weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        if "GOLD" in self.funds and "GOLD" not in S.columns:
            # Direct-call path (no prepare_panel): splice the gold leg
            # here, then drop both source legs so the blanket strip
            # below binds to the spliced GOLD series, not to GLD.
            S = S.copy()
            S["GOLD"] = _splice_gold_prices(S)
            S = S.drop(columns=["GLD", "GC=F"], errors="ignore")
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["volweightedmom_standard", "volweightedmom_intermediate"]:
        cfg = VOLWEIGHTEDMOM_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["funds"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2003-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = VolWeightedGlobalMomentum.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y: {(equity.iloc[-1] / equity.iloc[-252] - 1):.2%}"
        )


if __name__ == "__main__":
    main()
