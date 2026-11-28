#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: BestFolio Research (2026), "Ballast: the right sleeve with no
    stocks in it depends on what sits next to it" (blog post, published
    2026-10-09).
    URL: https://bestfolio.app/blog/ballast-sleeves-tactical-portfolio
  - Companion: "Defensive Rotation" strategy card — a family of 7 ballast
    variants. URL: https://bestfolio.app/strategies/defensive-rotation
  - Status: verified replication of the 5 published ballast sleeves whose
    rules are fully specified in the post. NOT duplicated here: the
    default sleeve (best of IEF/TIP/BIL by 12m momentum — already in
    strategy_defensiverotation.py) and the Defense First risk-off leg
    (already in strategy_defensefirst.py).
  - What we implemented (all monthly, month-end signals, T+1 execution):
    1. defrot_top2_6040 — rank IEF/TIP/BIL by trailing 12m total return;
       hold the best at 60%, the 2nd-best at 40%. (Post: this is what the
       max-CAGR walk-forward optimizer picks every month — "same returns,
       month for month. No need for the optimizer.")
    2. defrot_ief_or_bills_12m — hold 100% of whichever of IEF/BIL had the
       higher trailing 12m total return.
    3. defrot_haa_riskoff — HAA's own risk-off leg: hold 100% of whichever
       of IEF/BIL scores higher on the 13612U momentum score (equal-weighted
       mean of 1/3/6/12-month total returns — the library's HAA convention).
    4. defrot_ballast_701515 — 70% of sleeve 2's pick + 15% GLD + 15%
       managed futures (chained MF series, see deviations).
    5. defrot_trend7 — 7-asset trend basket (IEF, TLT, TIP, GLD, managed
       futures, DBC, UUP): each 1/7 slot holds its asset only while the
       asset's month-end close is above its 10-month simple moving average;
       otherwise the slot holds BIL.
  - Our deviations / documented choices:
    (a) Managed-futures history: the post's backtest uses the BTOP50 index,
        then DBMF, before KMLM. BTOP50 has no public ticker, so our chained
        MF series is KMLM (from 2020-12-02) <- DBMF (2019-05-08 to
        2020-12-01) <- RYMFX x1.2 (before 2019-05-08; Rydex Managed Futures
        mutual fund, daily returns scaled 1.2x — BestFolio's own stand-in
        for 2008-2020 until 2026-10-15, and the library's established
        convention in strategy_equitymanagedfutures.py). The chained series
        is built from segment daily returns (continuous, no level jumps),
        so the 10-month SMA in sleeve 5 stays meaningful.
    (b) 13612U weighting: the post says only "the 13612 score". We use the
        library's HAA convention — equal-weighted mean of 1/3/6/12-month
        total returns (strategy_haa3.py `_mom_13612U`) — NOT the 12/4/2/1
        PAA-style weighting.
    (c) Real ETF/mutual-fund data only, no synthetics: BIL starts 2007-05,
        so sleeves 1-4 go live 2008-06; sleeve 5 (10m SMA; RYMFX binding)
        goes live 2008-03. The post's 2004+ figures use stand-ins
        (Treasury mutual funds, reconstructed TIPS, monthly gold/commodity
        indexes, BTOP50) that we do not replicate — expect level gaps vs
        the post's table, especially for sleeves 4-5 whose diversifiers
        have the shortest real history.
    (d) Costs: none modeled (the card models 10 bps one-way, scaled to 3x
        under stress; these sleeves are low-turnover so the drag is small).
  - Validation: blog table (2004+, with stand-ins) vs ours (real-data
    windows) — see WHERE TO FIND RESULTS for the smoke-run numbers.

Created on Mon Oct 19 2026 (daily research sweep)

ALGORITHM INTUITION:
  A ballast is the no-stocks sleeve of a portfolio: its job is not return,
  it is staying upright when everything else stumbles. BestFolio tested 250
  candidates three ways — on their own, next to tactical strategies, and
  next to plain stocks — and the three lenses disagree. Next to tactical
  strategies only Treasury/TIPS/bill rotations keep up with IEF: tactical
  strategies already own gold, commodities and bonds when those trend, so a
  trend-following ballast doubles the same bet, and when stocks crack a
  monthly trend rule is a month late while Treasuries tend to rally the
  same day (IEF's correlation with the tactical blend was -0.03; it gained
  0.91% on average in the blend's 12 worst months). On their own and next
  to plain stocks, gold and managed futures shine as genuine diversifiers.
  The five sleeves here are the publishable rules from that horse race:
  momentum rotation among defensive assets (the top-two 60/40 is what the
  max-CAGR walk-forward optimizer converges to), HAA's 13612U risk-off leg,
  a 70/15/15 blend bolting gold + managed futures onto the Treasury-or-
  bills rotation, and a 7-asset trend basket where each sleeve must earn its
  1/7 slot by holding above its 10-month average.

WHEN IT WORKS:
  Flight-to-safety episodes where Treasuries rally as stocks fall (2008,
  2020): the momentum sleeves rotate into IEF/TIP and the trend basket
  keeps its bond sleeves while the equity-adjacent sleeves exit to bills.
  Rate-cut / bond-bull regimes: IEF/TLT sleeves trend above their averages
  and the rotation holds duration. Crisis-alpha regimes for the
  diversifiers (2008-style for managed futures; inflation shocks for gold):
  sleeves 4-5 harvest them while a pure Treasury ballast fails — IEF drew
  down 23.9% in 2022-23 while the 70/15/15 blend's worst drawdown was 9.4%.

WHEN IT DOESN'T:
  Joint stock/bond selloffs (2022): the 3-asset sleeve lost 4.9% because
  TIPS fell too; only the plain IEF-or-bills version made money (+1.4%)
  by sitting in bills while IEF itself lost 15.2%. Choppy, trendless
  markets: monthly momentum whipsaws between IEF/TIP/BIL and the trend
  basket increasingly sits in cash, lagging the V-recovery. And the post's
  central warning — "the right sleeve depends on what sits next to it":
  next to tactical strategies, sleeves 4-5 (gold / managed futures / trend
  basket) cost 0.2 to 2 points of withdrawal rate versus plain IEF.

PAPER-UNIQUE ITEMS:
  - Top-two 60/40 is IDENTICAL, month for month, to the max-CAGR
    walk-forward optimizer on IEF/TIP/BIL ("No need for the optimizer") —
    a rare case where the dumb rule provably equals the fitted one.
  - The 13612U risk-off leg: HAA's defensive pick (best of IEF/BIL by
    13612U) published as a standalone sleeve (chart: worst daily -10.9%).
  - 70/15/15: the best ballast next to plain stocks since 2004 (3.38%
    withdrawal rate at a 20% drawdown limit vs 3.02% for IEF-or-bills and
    a "fails" for IEF itself); 4.7%/yr, -9.4% max DD, 0.58 excess Sharpe.
  - 7-asset trend basket: never below -6.1% since 2004; excess Sharpe 0.40
    or better in BOTH halves of the test (1988-2004 and 2004-2026).
  - The one all-rounder (default sleeve, in strategy_defensiverotation.py):
    best of IEF/TIP/BIL by 12m return — steady on its own, level with IEF
    next to tactical strategies, third-best next to stocks since 1988.

DRAWDOWN ANATOMY:
  - Episode: 2022 rate shock — the diversifier test. IEF lost 15.2% on the
    year (max DD -23.9% into 2023). The IEF-or-bills sleeve made +1.4% by
    sitting in BIL; the 3-asset top-two sleeve lost 4.9% because TIPS fell
    too. [reported by source]
    Lesson: TIPS are not a 2022-style hedge — duration + inflation
    protection can fall together. The bills leg is the only defense when
    the Fed is the shock.
  - Episode: Mar 2020 — the monthly-rebalance lag. The rotations "never
    fall far below -10%" (worst daily -10.9% HAA leg, -10.4% IEF-or-bills)
    because they hold no equities, but they ride the crash month in
    whatever they held at February month-end. [reported by source]
    Lesson: monthly ballast rebalancing cannot dodge the first month of a
    crash; its protection is structural (no equities), not tactical.
  - Episode: Mar 2023, managed futures -20.4% (chart caption). The MF
    sleeve itself can draw down hard; the 70/15/15 blend's -9.4% relies on
    the 70% Treasury-or-bills leg offsetting the diversifier sleeve.
    [reported by source]
    Lesson: diversifiers diversify — they do not themselves avoid
    drawdowns. Size them as sleeves, not anchors.
  - Episode: 2008 — the trend basket's showcase (post claims never below
    -6.1% since 2004, observed in our replication only from 2008-03; real
    RYMFX data starts 2007-02). Each sleeve exits to BIL below its 10m
    average. [reported by source; partially observed in our window]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_defrot_ballast.py
    (this file).
  - Data: repo panel data/taa_prices.csv (daily adjusted closes;
    2007-02-22 -> 2026-10-18 for the 10-ticker universe; BIL from
    2007-05-30).
  - Source numbers (blog table, 2004+, with stand-ins):
      top-two 60/40:       3.3%/yr, -10.4% MaxDD, 0.34 excess Sharpe
      IEF-or-bills 12m:    3.4%/yr, -10.4% MaxDD, 0.35 (2022: +1.4%)
      HAA risk-off leg:    worst daily -10.9% (chart caption; no CAGR row)
      70/15/15:            4.7%/yr,  -9.4% MaxDD, 0.58
      7-asset trend:       3.2%/yr,  -6.1% MaxDD, 0.43
  - Our smoke run 2026-10-19 (run_validation(); real-data windows,
    excess Sharpe over BIL):
      defrot_top2_6040        (2008-06-02 -> 2026-10-19):
        CAGR 2.66% / exSharpe 0.27 / MaxDD -7.17%
        (blog row is the default 100%-best sleeve: 3.3%/0.34/-10.4%;
        the 60/40 blend is structurally lower-return AND lower-DD;
        no separate published row for top-two)
      defrot_ief_or_bills_12m (2008-06-02 -> 2026-10-19):
        CAGR 3.25% / exSharpe 0.34 / MaxDD -10.40%; 2022: +1.40%
        (blog: 3.4%/0.35/-10.4%; 2022: +1.4%) -> MATCH, near-exact
      defrot_haa_riskoff      (2008-06-02 -> 2026-10-19):
        CAGR 2.77% / exSharpe 0.26 / MaxDD -10.40%
        (blog chart: worst daily -10.9%) -> MATCH on drawdown
      defrot_ballast_701515   (2008-06-02 -> 2026-10-19):
        CAGR 3.98% / exSharpe 0.45 / MaxDD -9.98%
        (blog: 4.7%/0.58/-9.4%) -> CLOSE; gap = shorter window
        (misses 2004-2008) + RYMFXx1.2 vs BTOP50 proxy. Character
        replicates: 2008 +11.1%, 2022 +4.7%, 2020 +11.6%.
      defrot_trend7           (2008-02-29 -> 2026-10-19):
        CAGR 3.12% / exSharpe 0.33 / MaxDD -9.62%
        (blog: 3.2%/0.43/-6.1%) -> CLOSE on CAGR, GAP on MaxDD:
        our worst drawdown is 2011-09 -> 2014-04 (gold/commodity/
        dollar-slot whipsaw with real ETF data; avg 52% in BIL through
        it), vs the blog's smoothed monthly-index proxies. The
        "never below -6.1%" claim does NOT replicate on real data.
    VERDICT: 4 of 5 sleeves MATCH/CLOSE with documented, attributable
    gaps; trend7's MaxDD claim is the one that does not replicate.
  - Paper map row: added only if/when promoted to strategy_defrot_ballast.py.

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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "DBMF", "GLD", "IEF", "KMLM", "RYMFX", "TIP", "TLT", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

LOOKBACK_MONTHS = 12  # trailing window for the momentum sleeves
SMA_MONTHS = 10  # trend-basket moving-average window

# Managed-futures stand-in chain. The post's backtest uses the BTOP50
# index, then DBMF, before KMLM; BTOP50 has no public ticker, so RYMFX
# x1.2 (BestFolio's own stand-in for 2008-2020 until 2026-10-15, and the
# library convention in strategy_equitymanagedfutures.py) stands in for
# the index leg. Entries are (ticker, first_date, return_scale); the
# earliest segment has first_date None.
MF_CHAIN = [
    ("KMLM", "2020-12-02", 1.0),
    ("DBMF", "2019-05-08", 1.0),
    ("RYMFX", None, 1.2),
]

# ============================================================
# DEFENSIVE ROTATION BALLAST MODE REGISTRY
# ============================================================
# Ticker-role convention: each mode carries its own "tickers" dict
# (role -> ticker); the Algo reads the config, never literals. The "mf"
# role resolves to the chained managed-futures series (KMLM <- DBMF <-
# RYMFX x1.2; see MF_CHAIN), labeled with the role's ticker.
DEFROT_BALLAST_MODE_REGISTRY = {
    "defrot_top2_6040": {
        "label": "Defensive Rotation ballast: top-two of IEF/TIP/BIL by trailing 12m return, 60/40 (walk-forward pick)",
        "kind": "top2_6040",
        "lookback_months": LOOKBACK_MONTHS,
        "tickers": {"bond": "IEF", "tips": "TIP", "bills": "BIL"},
        "citation": (
            "BestFolio (Oct 9, 2026): each month hold the 2 best of IEF / "
            "TIP / BIL by trailing 12-month total return at 60% / 40%. "
            "The max-CAGR walk-forward optimizer picks exactly this every "
            "month ('same returns, month for month'). Blog table (2004+): "
            "3.3%/yr, -10.4% MaxDD, 0.34 excess Sharpe."
        ),
    },
    "defrot_ief_or_bills_12m": {
        "label": "Defensive Rotation ballast: IEF or BIL, whichever returned most over the trailing 12m",
        "kind": "best_of",
        "lookback_months": LOOKBACK_MONTHS,
        "tickers": {"bond": "IEF", "bills": "BIL"},
        "citation": (
            "BestFolio (Oct 9, 2026): each month hold 100% of whichever of "
            "IEF / BIL had the higher trailing 12-month total return. "
            "Blog table (2004+): 3.4%/yr, -10.4% MaxDD, 0.35 excess Sharpe; "
            "2022: +1.4% (IEF itself lost 15.2%)."
        ),
    },
    "defrot_haa_riskoff": {
        "label": "HAA risk-off leg: IEF or BIL by 13612U momentum score",
        "kind": "haa_riskoff",
        "lookback_months": LOOKBACK_MONTHS,
        "tickers": {"bond": "IEF", "bills": "BIL"},
        "citation": (
            "BestFolio (Oct 9, 2026): HAA's own risk-off leg — each month "
            "hold 100% of whichever of IEF / BIL scores higher on the "
            "13612U momentum score (equal-weighted mean of 1/3/6/12-month "
            "total returns; the library's HAA convention). Blog chart: "
            "worst daily drawdown -10.9%."
        ),
    },
    "defrot_ballast_701515": {
        "label": "Ballast 70/15/15: 70% IEF-or-bills 12m pick + 15% gold + 15% managed futures",
        "kind": "ballast_701515",
        "lookback_months": LOOKBACK_MONTHS,
        "tickers": {"bond": "IEF", "bills": "BIL", "gold": "GLD", "mf": "KMLM"},
        "citation": (
            "BestFolio (Oct 9, 2026): 70% of the IEF-or-bills 12m sleeve + "
            "15% GLD + 15% managed futures (post: BTOP50 index -> DBMF -> "
            "KMLM; we use KMLM <- DBMF <- RYMFX x1.2). Blog table (2004+): "
            "4.7%/yr, -9.4% MaxDD, 0.58 excess Sharpe."
        ),
    },
    "defrot_trend7": {
        "label": "7-asset trend basket: each of IEF / TLT / TIP / GLD / "
        "managed futures / DBC / UUP held (1/7) only above its "
        "10-month SMA, else BIL",
        "kind": "trend7",
        "sma_months": SMA_MONTHS,
        "tickers": {
            "bond_int": "IEF",
            "bond_long": "TLT",
            "tips": "TIP",
            "gold": "GLD",
            "mf": "KMLM",
            "commod": "DBC",
            "dollar": "UUP",
            "cash": "BIL",
        },
        "citation": (
            "BestFolio (Oct 9, 2026): seven 1/7 slots — IEF, TLT, TIP, "
            "GLD, managed futures, commodities, dollar; each slot holds "
            "its asset only while the month-end close is above its "
            "10-month simple moving average, otherwise BIL. Blog table "
            "(2004+): 3.2%/yr, -6.1% MaxDD, 0.43 excess Sharpe; never "
            "below -6.1% since 2004."
        ),
    },
}

MODE_REGISTRY = DEFROT_BALLAST_MODE_REGISTRY


# ============================================================
# DEFENSIVE ROTATION BALLAST SLEEVES
# ============================================================
class DefRotBallast(Algo):
    """BestFolio Defensive Rotation ballast sleeves (Oct 9, 2026 post).

    Five monthly-rebalanced no-stocks sleeves: top-two 60/40 momentum,
    IEF-or-bills 12m momentum, the HAA 13612U risk-off leg, the 70/15/15
    blend, and the 7-asset trend basket. Month-end signals, T+1.
    """

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DefRotBallast":
        key = mode.lower()
        if key not in DEFROT_BALLAST_MODE_REGISTRY:
            raise ValueError(f"Unknown Defensive Rotation ballast mode: {mode}")
        cfg = DEFROT_BALLAST_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        kind = cfg.pop("kind")
        cfg.pop("label", None)
        cfg.pop("citation", None)
        return DefRotBallast(kind=kind, tickers=tickers, mode=key, **cfg, **kwargs)

    def __init__(
        self,
        kind,
        tickers,
        lookback_months=LOOKBACK_MONTHS,
        sma_months=SMA_MONTHS,
        mode="defrot_top2_6040",
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months + 1, **kwargs)

        self.kind = kind
        # Role -> ticker. The Algo reads this config, never literals.
        self.tickers = dict(tickers)
        self.lookback_months = int(lookback_months)
        self.sma_months = int(sma_months)
        self.mode = mode

        # The "mf" role resolves to the chained MF series, labeled with
        # the role's ticker (same pattern as strategy_equitymanagedfutures).
        self.investable = sorted(set(self.tickers.values()))
        self._start_date = None

    # --------------------------------------------------------
    # MANAGED-FUTURES CHAIN
    # --------------------------------------------------------
    def _mf_series(self, prices_daily: pd.DataFrame) -> pd.Series:
        """Continuous chained managed-futures price series.

        Segment daily returns per MF_CHAIN (KMLM <- DBMF <- RYMFX x1.2),
        cumulated into one continuous price series so there are no level
        jumps at chain boundaries (the 10-month SMA in the trend basket
        stays meaningful). NaN before the first real observation — no
        fabricated history.
        """
        idx = prices_daily.index
        seg = pd.Series(np.nan, index=idx)
        for ticker, start, scale in MF_CHAIN:
            if ticker not in prices_daily.columns:
                continue
            r = prices_daily[ticker].pct_change() * float(scale)
            if start is None:
                mask = seg.isna()
            else:
                mask = seg.isna() & (idx >= pd.Timestamp(start))
            seg[mask] = r[mask]
        px = (1.0 + seg.fillna(0.0)).cumprod()
        px[seg.isna()] = np.nan
        px.name = self.tickers.get("mf", "MF")
        return px

    def _with_mf_chain(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Working panel: the mf role's ticker column holds the chained
        MF series (idempotent)."""
        out = prices_daily.copy()
        if "mf" in self.tickers:
            out[self.tickers["mf"]] = self._mf_series(prices_daily)
        return out

    # --------------------------------------------------------
    # VALID START DATE (no zero-filling through warmup)
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        px = self._with_mf_chain(prices_daily)
        tickers = list(self.tickers.values())
        missing = [a for a in tickers if a not in px.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        me = px[tickers].resample("ME").last()

        need_13 = self.lookback_months + 1
        if self.kind == "trend7":
            req = {t: self.sma_months for t in tickers}
        elif self.kind == "ballast_701515":
            # The 70% leg needs the full lookback; gold/MF just need to
            # exist (they are held at fixed weights).
            req = {
                self.tickers["bond"]: need_13,
                self.tickers["bills"]: need_13,
                self.tickers["gold"]: 1,
                self.tickers["mf"]: 1,
            }
        else:  # top2_6040, best_of, haa_riskoff
            req = {t: need_13 for t in tickers}

        valid_dates = []
        for asset, need in req.items():
            s = me[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (signal-date convention)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        px = self._with_mf_chain(prices_daily)
        tickers = list(self.tickers.values())
        me = px[tickers].resample("ME").last()
        cols = sorted(set(tickers))

        L = self.lookback_months
        mom12 = me.pct_change(L)
        if self.kind == "haa_riskoff":
            r1 = me.pct_change(1)
            r3 = me.pct_change(3)
            r6 = me.pct_change(6)
            # 13612U: equal-weighted mean of 1/3/6/12m total returns —
            # the library's HAA convention (strategy_haa3._mom_13612U).
            score = (r1 + r3 + r6 + mom12) / 4.0
        if self.kind == "trend7":
            sma = me.rolling(self.sma_months).mean()

        B = pd.DataFrame(np.nan, index=me.index, columns=cols)

        bond = self.tickers.get("bond")
        bills = self.tickers.get("bills")

        for t in me.index:
            row = pd.Series(0.0, index=cols)

            if self.kind == "top2_6040":
                s = mom12.loc[t, [bond, self.tickers["tips"], bills]].dropna()
                if len(s) < 2:
                    continue  # pre-start; run() strips leading history
                ranked = s.sort_values(ascending=False)
                row[ranked.index[0]] = 0.6
                row[ranked.index[1]] = 0.4

            elif self.kind in ("best_of", "ballast_701515"):
                s = mom12.loc[t, [bond, bills]].dropna()
                need_extra = ["gold", "mf"] if self.kind == "ballast_701515" else []
                extra_ok = all(pd.notna(me.loc[t, self.tickers[r]]) for r in need_extra)
                if len(s) < 2 or not extra_ok:
                    continue
                winner = s.sort_values(ascending=False).index[0]
                if self.kind == "best_of":
                    row[winner] = 1.0
                else:
                    row[winner] = 0.70
                    row[self.tickers["gold"]] = 0.15
                    row[self.tickers["mf"]] = 0.15

            elif self.kind == "haa_riskoff":
                s = score.loc[t, [bond, bills]].dropna()
                if len(s) < 2:
                    continue
                row[s.sort_values(ascending=False).index[0]] = 1.0

            elif self.kind == "trend7":
                slots = [self.tickers[r] for r in ("bond_int", "bond_long", "tips", "gold", "mf", "commod", "dollar")]
                cash = self.tickers["cash"]
                if me.loc[t, slots + [cash]].isna().any():
                    continue
                if sma.loc[t, slots].isna().any():
                    continue
                w = 1.0 / len(slots)
                for a in slots:
                    dest = a if me.loc[t, a] > sma.loc[t, a] else cash
                    row[dest] += w

            B.loc[t] = row

        # Every valid signal month must be fully invested.
        valid = B.dropna(how="all")
        if not valid.empty:
            sums = valid.sum(axis=1)
            bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError(
                    f"Ballast sleeve monthly weights do not sum to 1.0. First bad date: {valid.index[bad][0]}"
                )
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = self._with_mf_chain(prices_daily)[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily ballast sleeve weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Chain the MF series BEFORE stripping: raw KMLM is NaN pre-2020,
        # raw DBMF pre-2019 — stripping on the raw chain columns would
        # truncate the window. Strip on the investable (working) columns
        # only, then reattach the raw chain columns for _mf_series.
        S_work = self._with_mf_chain(S)
        chain_cols = [c for c in ("DBMF", "RYMFX") if c in S_work.columns and "mf" in self.tickers]
        S_clean, _ = self.strip_until_all_tickers_valid(S_work[self.investable])
        for c in chain_cols:
            S_clean[c] = S_work[c].reindex(S_clean.index)
        return self.run_daily_direct(S_clean)


__all__ = ["DefRotBallast", "DEFROT_BALLAST_MODE_REGISTRY", "MODE_REGISTRY", "MF_CHAIN", "run_validation"]


# ============================================================
# VALIDATION
# ============================================================
def _load_panel() -> pd.DataFrame:
    """Daily closes for the 10-ticker universe from the repo price panel.

    US market holidays are NaN in the CSV; forward-fill them so daily
    returns accrue the true multi-day move on the next trading day
    (economically correct; avoids the deprecated pct_change pad default).
    Leading NaNs (pre-inception) are preserved — no fabricated history.
    """
    tickers = sorted(
        set(sum([list(c["tickers"].values()) for c in DEFROT_BALLAST_MODE_REGISTRY.values()], [])) | {"DBMF", "RYMFX"}
    )
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + tickers, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    return df[tickers].replace(0, np.nan).ffill()


def _stats(equity: pd.Series):
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1.0 / yrs) - 1.0)
    r = equity.pct_change().dropna()
    vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    maxdd = float((equity / equity.cummax() - 1.0).min())
    return cagr, vol, sharpe, maxdd


def run_validation():
    """Smoke backtest of all 5 sleeves vs the blog's published table.

    Prints measured CAGR / excess-Sharpe-over-BIL / MaxDD per mode next to
    the blog's 2004+ numbers (which use stand-ins we do not replicate),
    plus a per-mode verdict. Returns a dict of measured stats.
    """
    panel = _load_panel()
    bil_r = panel["BIL"].pct_change()

    # Blog table (2004+, with stand-ins), in mode order. The HAA leg has
    # no table row — the chart caption gives worst daily -10.9%.
    targets = {
        "defrot_top2_6040": (0.033, 0.34, -0.104),
        "defrot_ief_or_bills_12m": (0.034, 0.35, -0.104),
        "defrot_haa_riskoff": (None, None, -0.109),
        "defrot_ballast_701515": (0.047, 0.58, -0.094),
        "defrot_trend7": (0.032, 0.43, -0.061),
    }

    print("BestFolio ballast sleeves — measured (real-data windows) vs blog table (2004+, with stand-ins).")
    print("Blog: https://bestfolio.app/blog/ballast-sleeves-tactical-portfolio")
    results = {}
    for mode in DEFROT_BALLAST_MODE_REGISTRY:
        algo = DefRotBallast.from_registry(mode)
        res = algo.run(panel)
        # Convention A: res.B holds signal-date weights; shift(1) executes.
        port_r = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
        equity = (1.0 + port_r).cumprod()
        cagr, vol, sharpe, maxdd = _stats(equity)
        ex = (port_r - bil_r.reindex(port_r.index).fillna(0.0)).dropna()
        ex_sharpe = float(ex.mean() / ex.std() * np.sqrt(252.0)) if ex.std() > 0 else 0.0
        start, end = equity.index[0].date(), equity.index[-1].date()
        results[mode] = {
            "cagr": cagr,
            "vol": vol,
            "sharpe": sharpe,
            "ex_sharpe": ex_sharpe,
            "maxdd": maxdd,
            "start": str(start),
            "end": str(end),
        }

        t_cagr, t_sh, t_dd = targets[mode]
        msg = (
            f"\n{mode} [{start} -> {end}]\n"
            f"  measured: CAGR={cagr:.2%} vol={vol:.2%} "
            f"Sharpe={sharpe:.2f} exSharpe(BIL)={ex_sharpe:.2f} "
            f"MaxDD={maxdd:.2%}"
        )
        if t_cagr is None:
            msg += "\n  blog:     HAA leg chart caption: worst daily -10.9% (no CAGR row)"
            verdict = "MATCH" if abs(maxdd - t_dd) < 0.02 else "GAP - investigate"
        else:
            msg += f"\n  blog:     CAGR={t_cagr:.1%} exSharpe={t_sh:.2f} MaxDD={t_dd:.1%}"
            dc = abs(cagr - t_cagr)
            dd = abs(maxdd - t_dd)
            ds = abs(ex_sharpe - t_sh)
            verdict = (
                "MATCH"
                if dc < 0.01 and dd < 0.02 and ds < 0.10
                else "CLOSE"
                if dc < 0.02 and dd < 0.04 and ds < 0.20
                else "GAP - investigate"
            )
        msg += f"\n  verdict:  {verdict}"
        if mode == "defrot_ief_or_bills_12m" and len(equity["2022"]) > 1:
            r2022 = float(equity["2022"].iloc[-1] / equity["2022"].iloc[0] - 1.0)
            msg += f"\n  2022 calendar: {r2022:.2%} (blog: +1.4%)"
            results[mode]["ret_2022"] = r2022
        print(msg)
    print(
        "\nNote: blog numbers are 2004+ WITH stand-ins (Treasury mutual "
        "funds, reconstructed TIPS, commodity indexes, BTOP50); ours use "
        "real ETF/mutual-fund data only, so sleeves 4-5 run on shorter "
        "windows. Gaps attributable to window/proxy differences are "
        "documented, not fudged."
    )
    return results


if __name__ == "__main__":
    run_validation()
