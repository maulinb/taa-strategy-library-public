#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gold/silver ratio timing — PRACTITIONER SYNTHESIS (no academic source).

PRACTITIONER IDEA: the gold/silver price ratio is a classic stress gauge.
Silver is part industrial metal, part precious metal, with roughly 1.5-2x
the beta of gold: in risk-on rallies silver outperforms (industrial
demand + beta), in risk-off episodes gold holds up while silver sells off
hard, so the ratio SPIKES in stress (it blew out in 2008, 2020, 2025).
Folk rule: a high ratio means fear — own gold (or hide in cash); a low
ratio means risk appetite — own silver for the beta.

WHAT WE IMPLEMENT (month-end signals, applied next trading day):
  ratio_timing:    ratio > trailing-252d median -> 100% GLD, else 100% SLV
  ratio_defensive: ratio > trailing-252d 90th percentile -> 100% BIL,
                   else 60% GLD / 40% SLV
  momentum:        12m total-return momentum GLD vs SLV -> 100% in the
                   stronger (no ratio signal; a plain relative-momentum
                   baseline)

Ratio proxy: GLD/SLV ETF closes (not spot). The two ETFs track spot
closely; their expense ratios (0.40%/0.50%) barely move the ratio.

HONEST LIMITATIONS (this is a folk rule, treat it like one):
  1. NO academic validation stands behind this file — it is labeled
     PRACTITIONER SYNTHESIS throughout. The "stress gauge" story is
     desk lore, not a published effect with a t-stat.
  2. The ratio is TRENDY, not mean-reverting, over long stretches. A
     trailing-window percentile adapts: in a multi-year high-ratio
     regime the window fills with high prints and the 90th-percentile
     trigger stops firing — the defensive leg goes quiet exactly when
     stress becomes the new normal. Documented, not fixed.
  3. Silver's higher beta cuts both ways: in a crash SLV falls further
     and faster than GLD (2008: silver roughly halved), so the "low
     ratio = risk-on = buy silver" leg can buy straight into a
     liquidity event that keeps pushing the ratio up.
  4. Monthly cadence + a slow 252d window means the signal reacts late
     to fast spikes (Mar 2020: the ratio blew out intra-month; the
     month-end read catches it a month late, after much of the move).
  5. GLD (Nov 2004) / SLV (Apr 2006) / BIL (May 2007) bound the backtest:
     ratio modes start ~mid-2007. No pre-inception synthetic data —
     rows before the first valid signal carry zero weight.

MODES: ratio_timing, ratio_defensive, momentum (see WHAT WE IMPLEMENT).

EXECUTION: month-end signal on the last valid trading day, weights apply
from the next trading day (no lookahead: the trailing percentile/median
and the 12m return use only closes through the signal date). No weights
before the first valid month-end.

CITATIONS: none — practitioner synthesis. The ratio-as-stress-gauge is
widespread desk commentary (e.g. gold/silver ratio blowouts in 2008,
2020); no paper is replicated here.

SOURCE:
  - Paper/site: none (PRACTITIONER SYNTHESIS)
    - Status: practitioner synthesis — do NOT present as academic.
    - What we implemented: monthly GLD/SLV ratio vs trailing-252d
      median / 90th percentile; defensive-to-BIL on extreme prints;
      12m relative-momentum baseline.
    - Validation: see WHERE TO FIND RESULTS / __main__ output. No
      published figures to validate against.
ALGORITHM INTUITION:
  Gold is the fear trade, silver is gold with a cyclical kicker. When
  the market is scared, money crowds into gold and abandons silver, so
  the ratio stretching to extremes flags stress; when risk appetite
  returns, silver's industrial demand and higher beta let it outrun
  gold. Rotating between the two on the ratio is a bet that fear and
  greed alternate on a months-long cycle.

WHEN IT WORKS:
  Sharp risk-on/risk-off alternations where the ratio swings widely —
  e.g. 2008-2009 (ratio spike then collapse as risk returned),
  2020 (Mar spike, then silver's snapback). The defensive mode earns
  its keep when an extreme print coincides with an actual drawdown in
  both metals.

WHEN IT DOESN'T:
  Trending ratio regimes: a multi-year grind higher (silver structurally
  weakening vs gold, as in the mid-2010s and 2024-2025) leaves
  ratio_timing parked in GLD while silver's occasional violent rallies
  are missed; the trailing window then re-centers and the "extreme"
  signal desensitizes. Also whipsaws in choppy sideways metals markets
  (2013-2019) where the median-split flips on noise.

PAPER-UNIQUE ITEMS:
  N/A — no source paper. Practitioner-synthesis parameters: 252d
  trailing window, median split, 90th-percentile extreme, 60/40
  GLD/SLV neutral mix, 12m momentum lookback. All are judgment calls,
  chosen for roundness, not optimized.

DRAWDOWN ANATOMY (observed 2007-04-30 -> 2026-10-09):
  - Episode: 2011-2015 silver collapse. ratio_timing MaxDD -64.96%
    (peak 2011-04-28, trough 2015-12-02): the median-split kept buying
    silver into a structural -70% decline — the ratio "low = risk-on"
    read fails when the decline is secular, not cyclical. momentum
    MaxDD -62.51% for the same reason (12m momentum hugged the
    less-bad metal too late, then flipped too late).
  - Episode: 2011-2022 slow bleed. ratio_defensive MaxDD -73.72%
    (peak 2011-08-22, trough 2022-10-19): an 11-year drawdown. The
    90th-percentile BIL trigger fired into spikes that preceded metals
    rallies (whipsaw), while the 60/40 neutral mix rode silver's
    secular decline. Extreme-ratio prints are not reliably timed at
    month-end — limitation 4 in action.
  - Counter-episode: 2008. momentum returned +5.52% in calendar 2008
    (12m momentum held GLD through the crash); ratio_timing -16.40%,
    ratio_defensive -14.68%. The one regime the folk rule handles.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row pending — add on next
    map update; label PRACTITIONER SYNTHESIS)
  - Full library run: data/final_summary_report.csv (pending next full run)
  - Strategy-specific: data/goldsilver_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "SLV", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["goldsilver_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles — the single place to update tickers for the
# gold/silver family. Each registry entry references this via "tickers".
_TICKERS = {
    "gold": "GLD",  # fear leg
    "silver": "SLV",  # risk-on / high-beta leg
    "cash": "BIL",  # extreme-stress hideout (ratio_defensive only)
}

# ============================================================
# GOLD/SILVER MODE REGISTRY
# ============================================================
GOLDSILVER_MODE_REGISTRY = {
    "goldsilver_ratio_timing": {
        "tickers": _TICKERS,
        "label": "Gold/silver ratio timing (median split)",
        "rule": "ratio_timing",
        "citation": (
            "Practitioner synthesis: month-end GLD/SLV ratio vs trailing-252d median; high -> GLD, low -> SLV"
        ),
    },
    "goldsilver_ratio_defensive": {
        "tickers": _TICKERS,
        "label": "Gold/silver ratio defensive (>90th pct -> BIL)",
        "rule": "ratio_defensive",
        "citation": ("Practitioner synthesis: ratio > trailing-252d 90th pct -> 100% BIL, else 60/40 GLD/SLV"),
    },
    "goldsilver_momentum": {
        "tickers": _TICKERS,
        "label": "Gold/silver 12m relative momentum",
        "rule": "momentum",
        "citation": ("Practitioner synthesis: 12m total-return momentum GLD vs SLV at month-end; 100% in the stronger"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GoldSilver": ["goldsilver_ratio_timing", "goldsilver_ratio_defensive", "goldsilver_momentum"]}

RATIO_WINDOW = 252  # trading days for trailing median/percentile
MOM_WINDOW = 252  # trading days for 12m momentum
EXTREME_Q = 0.90  # ratio_defensive trigger: >90th trailing percentile
NEUTRAL_GLD = 0.60  # ratio_defensive non-extreme mix: 60% GLD
NEUTRAL_SLV = 0.40  # ... 40% SLV


class GoldSilver(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GoldSilver":
        key = mode.lower()
        if key not in GOLDSILVER_MODE_REGISTRY:
            raise ValueError(f"Unknown GoldSilver registry mode: {mode}")
        cfg = GOLDSILVER_MODE_REGISTRY[key].copy()
        return GoldSilver(mode=key, rule=cfg["rule"], config=cfg, **kwargs)

    def __init__(self, mode="goldsilver_ratio_timing", rule="ratio_timing", config=None, **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        self.mode = mode
        self.rule = rule
        self.config = config if config is not None else {}
        self.tickers = self.config.get("tickers", _TICKERS)
        self.gold = self.tickers["gold"]
        self.silver = self.tickers["silver"]
        self.cash = self.tickers["cash"]
        self.universe = [self.gold, self.silver, self.cash]

    # ----------------------------------------------------------
    # Signal construction
    # ----------------------------------------------------------
    def _compute_monthly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        """Month-end signals -> target weights. Signal date is the LAST
        valid trading day of the month; weights apply from the NEXT
        trading day. All inputs use closes through the signal date only
        (no lookahead)."""
        # Work on valid-trading-day series: the price panel carries NaN
        # weekend/holiday rows, which would poison rolling windows and
        # fixed-lag pct_change (a 252-row lag lands on the same weekday,
        # i.e. ~36 weeks, not ~12 months).
        gv = prices_daily[self.gold].dropna()
        sv = prices_daily[self.silver].dropna()
        ratio = (gv / sv).dropna()  # valid only where both trade

        # Trailing statistics through each day (known at that day's close).
        med = ratio.rolling(RATIO_WINDOW, min_periods=RATIO_WINDOW).median()
        q90 = ratio.rolling(RATIO_WINDOW, min_periods=RATIO_WINDOW).quantile(EXTREME_Q)
        mom_g = gv.pct_change(MOM_WINDOW)
        mom_s = sv.pct_change(MOM_WINDOW)

        # Last VALID trading day of each month, on the intersection of both
        # metals' trading calendars (a signal needs both closes). Skip NaN
        # holiday rows so a month is never silently dropped.
        m_dates = ratio.dropna(how="all").groupby(ratio.dropna(how="all").index.to_period("M")).tail(1).index
        m_dates = m_dates[~m_dates.duplicated(keep="last")]

        B = pd.DataFrame(0.0, index=m_dates, columns=self.universe)
        for date in m_dates:
            if self.rule == "ratio_timing":
                if pd.isna(med.loc[date]) or pd.isna(ratio.loc[date]):
                    continue
                pick = self.gold if ratio.loc[date] > med.loc[date] else self.silver
                B.loc[date, pick] = 1.0
            elif self.rule == "ratio_defensive":
                if pd.isna(q90.loc[date]) or pd.isna(ratio.loc[date]) or pd.isna(prices_daily[self.cash].loc[date]):
                    continue  # need BIL tradable too
                if ratio.loc[date] > q90.loc[date]:
                    B.loc[date, self.cash] = 1.0
                else:
                    B.loc[date, self.gold] = NEUTRAL_GLD
                    B.loc[date, self.silver] = NEUTRAL_SLV
            elif self.rule == "momentum":
                if pd.isna(mom_g.loc[date]) or pd.isna(mom_s.loc[date]):
                    continue
                pick = self.gold if mom_g.loc[date] >= mom_s.loc[date] else self.silver
                B.loc[date, pick] = 1.0
            else:
                raise ValueError(f"Unknown rule: {self.rule}")
        # rows before the first valid signal stay 0 -> excluded
        return B

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        monthly = self._compute_monthly_signals(prices_daily)
        first_sig = monthly.index[monthly.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        px = prices_daily[self.universe].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly.index.union(px.index).sort_values()
        B_d = monthly.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.universe)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    @staticmethod
    def _load_data():
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        return px

    def run(self, S, n_jobs=1, log_progress=True):
        prices = S if S is not None else self._load_data()
        return self.run_daily_direct(prices)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices = GoldSilver._load_data()
    # current ratio context
    ratio = prices["GLD"] / prices["SLV"]
    cur = ratio.dropna()
    pct_now = (cur.iloc[-RATIO_WINDOW:] <= cur.iloc[-1]).mean()
    print(
        f"GLD/SLV ETF-share ratio now: {cur.iloc[-1]:.1f} "
        f"({cur.index[-1].date()}), trailing-252d percentile: {pct_now:.0%} "
        f"(~1/10 of the quoted spot ratio)"
    )

    rows = []
    for mode in GOLDSILVER_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = GoldSilver.from_registry(mode)
            res = algo.run(None)
            s = compute_stats(res.equity)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            Bm = res.B[res.B.abs().sum(axis=1) > 1e-12]
            changed = (Bm.diff().abs().sum(axis=1) > 1e-9).sum()
            print(f"  months held: {len(Bm)}, allocation changes: {int(changed)}")
            eq = res.equity
            try:
                r2008 = eq.loc["2008-12-31"] / eq.loc["2007-12-31"] - 1
                print(f"  2008 return: {r2008:.2%}")
            except Exception:
                r2008 = None
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                    "ret_2008": r2008,
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    spy = prices["SPY"].loc["2007-04-30":]
    s = compute_stats(spy.pct_change().add(1).fillna(1).cumprod())
    print(
        f"\nSPY B&H reference: CAGR {s['CAGR']:.2%} Sharpe {s['Sharpe']:.2f} "
        f"MaxDD {s['MaxDD']:.2%} ({s['Start']} -> {s['End']})"
    )
    out_path = os.path.join(DATA, "goldsilver_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
