#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Ray Dalio / Bridgewater Associates (2014), "Risk-parity retail implementation (via Robbins Money: Master the Game; Faber Global Asset Allocation)"
  - URL: https://www.portfoliodb.com/portfolios/ray-dalios-all-weather-portfolio
  - Status: verified replication
  - What we implemented: Static: TLT 40%, SPY 30%, IEF 15%, GLD 7.5%, DBC 7.5%; rebalanced monthly. No signals.
  - Our deviations: Rebalance frequency: card text says annual ("only annual rebalancing"); implemented MONTHLY per project brief - flagged.
  - Validation: Ours 6.65% CAGR / 0.81 Sharpe / -23.4% MaxDD (2006-02-06 to 2026-10-08) vs PortfolioDB 9.02% / 0.55 / -21.2% (57y). 1Y(Aug-2026): ours +11.4% vs pub +13.4%. 2025 cal +13.6% vs ~+13%; 10Y 5.86% vs 5.56%.
  - 2026-10-12: execution timing standardized to Convention A (t+1; this file was missed by the earlier batches). Post-fix: 6.68%/0.81/-23.37% (2006-02-28→2026-10-12) — unchanged, as expected for a static portfolio.

Created on Fri Oct  9 2026

@author: maulin

RAY DALIO ALL-WEATHER PORTFOLIO — PortfolioDB batch
-------------------------------------------------
The retail (unlevered) version of Bridgewater's All Weather strategy:
a static risk-parity-inspired allocation designed to perform
acceptably across all four economic environments (rising/falling
growth x rising/falling inflation). No timing signals — fixed target
weights, rebalanced monthly.

Target allocation (PortfolioDB detail page — VERIFIED, not assumed):
    TLT (Long-Term Treasury Bond)      40%
    SPY (US Large-Cap Blend)          30%
    IEF (Intermediate-Term Treasury)   15%
    GLD (Gold)                         7.5%
    DBC (Broad Commodities)            7.5%

CITATIONS:
  - Ray Dalio / Bridgewater Associates, All Weather framework
    (popularized in Tony Robbins' "Money: Master the Game", 2014,
    and Faber's "Global Asset Allocation", 2015)
  - PortfolioDB strategy card:
    https://www.portfoliodb.com/portfolios/ray-dalios-all-weather-portfolio
    (card: 9.02% CAGR, Sharpe 0.55, max DD -21.16% over 57 years;
    trailing 1Y +13.4% through Aug 2026; YTD 6.08%)

NOTES:
  - Static weights rebalanced to target at each month-end; positions
    applied to the NEXT month (no lookahead).
  - Rebalance frequency: the card's Technical Notes describe the
    portfolio as "low-maintenance" with "only annual rebalancing";
    this implementation rebalances MONTHLY per the project brief.
    For a static portfolio the difference is small; flagged here.

ALGORITHM INTUITION:
  Bets that explicit crash protection (options, trend-based de-risking, safe-haven rotation) is worth its carry cost. This is insurance, not alpha — it loses money in normal times by construction and pays off in crashes.

WHEN IT WORKS:
  Sharp, fast drawdowns — 2008, 2020 March — where the hedge triggers quickly and offsets equity losses. The payoff is convex: small steady cost, large episodic benefit. Validated: Ours 6.65% CAGR / 0.81 Sharpe / -23.4% MaxDD (2006-02-06 to 2026-10-08) vs PortfolioDB 9.02% / 0.55 / -21.2% (57y). 1Y(Aug-2026): ours +11.4% vs pub +13.4%. 2025 cal +13.6% vs ~+13%; 10Y 5.86% vs 5.56

WHEN IT DOESN'T:
  Grinding bull markets and slow bleeds — the insurance premium compounds into a large drag (often 1-3pp/year). Also fails in slow-motion bears (2022) where there's no single crash event to hedge. Most tail hedges have negative expected return by design.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Rebalance frequency: card text says annual ("only annual rebalancing"); implemented MONTHLY per project brief - flagged. Replication status: verified. Key parameters from source: 40%, 30%, 15%, 7.5%, 7.5%.

DRAWDOWN ANATOMY:
  - Episode: 2013-2021 bull market: steady -1% to -3%/year drag
    Cause: slow bleed (insurance premium)
    Mechanism: By design: the hedge costs money every month it doesn't pay off. Put spreads decay, trend de-risking triggers on noise, safe-haven rotation lags rallies.
    Recovery: N/A — this is the expected cost, not a failure.
    Lesson: This is insurance, not alpha. Budget the drag explicitly (expect negative expected return). Turn OFF only if you no longer want crash protection — but don't expect it to make money.
    [by construction; observed across tail-hedge implementations]
  - Episode: 2022: hedge failed to pay (slow grind, no crash event)
    Cause: grinding bear
    Mechanism: No single capitulation for the hedge to trigger on — the market bled 25% over 10 months without a panic spike. Volatility-based triggers never fired decisively.
    Recovery: N/A.
    Lesson: Tail hedges protect against crashes, not bleeds. In slow-motion bears, the hedge is dead weight.
    [observed 2022]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/portfoliodb_replication.csv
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

EXTENDED MODE — allweather_ext_gcf (Nov 25, 2026, low-drawdown
extension program, batch B; audit .../lowdd_ext_audit_2026-11-25.md §3):
  SPY -> VFINX is a same-index splice (both S&P 500, +0.00pp/yr
  overlap CAGR), TLT -> VUSTX same-index (+0.06pp/yr), IEF -> VFITX
  same-index (ER gap -0.30pp/yr); seams = each ETF's first valid date,
  returns chain-linked. DBC -> PCRIX is a DIFFERENT-index LABELED PROXY
  (DBC tracks DBIQ Optimum Yield, PCRIX tracks the Bloomberg Commodity
  index; overlap CAGR diff -0.53pp/yr, TE 10.3%/yr) — never called a
  splice. Gold is the GC=F chain-linked splice (_splice_gold_gcf_to_gld):
  GC=F returns before GLD's first valid date 2004-11-18, GLD's own
  prices after (spliced series bit-identical to GLD from the seam on,
  verified max|diff| 0.0; pre-seam returns match GC=F to 3.3e-16).
  KNOWN DISCREPANCY: the _ext mode holds a different commodity basket
  (PCRIX, not DBC) at 7.5%. PCRIX binds: first valid 2002-07-01 ->
  track record starts 2002-07-31 (month-end). Original untouched.
  Implementation note: the splice runs in prepare_panel (before the
  runner's per-mode trim) AND in run() when the raw GC=F column is
  still present — the first attempt spliced only in run() and started
  2004-11-30, because the runner's trim on the raw GLD column had
  already bound the panel to GLD's inception before run() saw it.
  PANEL_UNIVERSE = the 5 legs + GC=F (splice input only).
  Validation (runner FILE_FILTER trial, Nov 25, 2026):
  allweather_ext_gcf 7.04%/0.94/-22.61% (2002-07-31 -> 2026-11-23,
  total-return leg, daily basis). Overlap vs original (2006-02-28 ->
  2026-11-23): 6.47% vs 6.56% (-0.09pp CAGR, inside the 0.3pp bar —
  PASS); MaxDD -22.61% vs -23.37% (+0.76pp shallower, same Oct 20,
  2022 trough — measured leg cost, monthly calendar so no
  rebalance-phase effect). Original 6.56%/-23.37%/-21.10% in the same
  run. WHERE TO FIND RESULTS: paper map row (strategy_allweather.py,
  Ray Dalio All-Weather Portfolio (retail, extended window)); full
  library run CSV.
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
    "yahoo": ["DBC", "GC=F", "GLD", "IEF", "PCRIX", "SPY", "TLT", "VFINX", "VFITX", "VUSTX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


def _splice_gold_gcf_to_gld(panel: pd.DataFrame) -> pd.DataFrame:
    """Chain-link GC=F gold-futures returns into the GLD column (returns space).

    Seam = GLD's first valid date, 2004-11-18 (audit §3.1 rule 2 +
    strategy_smartstack.py ``_splice_returns`` precedent). From the seam
    onward the column IS GLD's own prices (bit-identical to the original
    on the overlap); before the seam it is GLD's seam close walked
    backward with GC=F daily returns, so there is no jump at the seam.
    GC=F first valid 2000-08-30 (in-panel); the spliced column is NaN
    before that. Occasional missing GC=F prints are forward-filled
    (last settlement carried) before chaining. The ``GC=F`` column is
    dropped — the mode holds the spliced GLD leg, not the future itself.
    """
    if "GC=F" not in panel.columns or "GLD" not in panel.columns:
        raise ValueError("GC=F->GLD splice needs both 'GC=F' and 'GLD' columns in the panel")
    panel = panel.copy()
    gld = panel["GLD"]
    gcf = panel["GC=F"].ffill()
    seam = gld.first_valid_index()
    if seam is None:
        raise ValueError("GLD has no valid prices in the panel")
    gcf0 = gcf.first_valid_index()
    if gcf0 is None:
        raise ValueError("GC=F has no valid prices in the panel")
    i_seam = panel.index.get_loc(seam)
    i_gcf0 = panel.index.get_loc(gcf0)
    out = gld.copy()
    # Backward chain: out[i] = GLD[seam] * factor[i] / factor[seam], where
    # factor is the cumprod of (1 + GC=F daily return); NaN returns
    # (first print only, after the ffill) count as 0.
    factor = (1.0 + gcf.pct_change(fill_method=None).fillna(0.0)).cumprod()
    out.iloc[i_gcf0:i_seam] = gld.iloc[i_seam] * factor.iloc[i_gcf0:i_seam] / factor.iloc[i_seam]
    out.iloc[:i_gcf0] = np.nan
    panel["GLD"] = out
    return panel.drop(columns=["GC=F"])


# ============================================================
# ALL-WEATHER MODE REGISTRY
# ============================================================
ALLWEATHER_MODE_REGISTRY = {
    "allweather": {
        "tickers": {
            "bond_long": "TLT",
            "equity": "SPY",
            "bond_inter": "IEF",
            "gold": "GLD",
            "commodity": "DBC",
        },
        "label": "Ray Dalio All-Weather (static risk parity)",
        "weights": {
            "bond_long": 0.40,
            "equity": 0.30,
            "bond_inter": 0.15,
            "gold": 0.075,
            "commodity": 0.075,
        },
        "citation": (
            "PortfolioDB card target allocation: TLT 40 / SPY 30 / "
            "IEF 15 / GLD 7.5 / DBC 7.5; static, monthly rebalance"
        ),
    },
    # Extended-window mode (Nov 25, 2026, low-drawdown extension program,
    # batch B; audit .../lowdd_ext_audit_2026-11-25.md §3). SPY -> VFINX
    # is a same-index splice (both S&P 500, +0.00pp/yr overlap CAGR),
    # TLT -> VUSTX same-index (+0.06pp/yr), IEF -> VFITX same-index
    # (ER gap -0.30pp/yr); seams = each ETF's first valid date, returns
    # chain-linked. DBC -> PCRIX is a DIFFERENT-index LABELED PROXY
    # (DBC tracks DBIQ Optimum Yield, PCRIX tracks the Bloomberg
    # Commodity index; overlap CAGR diff -0.53pp/yr, TE 10.3%/yr) —
    # never called a splice. Gold is the GC=F chain-linked splice
    # (_splice_gold_gcf_to_gld): GC=F returns before GLD's first valid
    # date 2004-11-18, GLD's own prices after — the mode is named
    # _ext_gcf and reproduces the original to the digit on the overlap
    # except for the PCRIX commodity leg. KNOWN DISCREPANCY: the _ext
    # mode holds a different commodity basket (PCRIX, not DBC) at 7.5%.
    # PCRIX binds: first valid 2002-07-01 -> track record starts
    # 2002-07-31 (month-end). Original untouched.
    "allweather_ext_gcf": {
        "tickers": {
            "bond_long": "VUSTX",
            "equity": "VFINX",
            "bond_inter": "VFITX",
            "gold": "GLD",
            "commodity": "PCRIX",
        },
        "label": "Ray Dalio All-Weather (static risk parity, extended window)",
        "weights": {
            "bond_long": 0.40,
            "equity": 0.30,
            "bond_inter": 0.15,
            "gold": 0.075,
            "commodity": 0.075,
        },
        "citation": (
            "PortfolioDB card target allocation: TLT 40 / SPY 30 / "
            "IEF 15 / GLD 7.5 / DBC 7.5; static, monthly rebalance; "
            "SPY->VFINX, TLT->VUSTX, IEF->VFITX same-index splices, "
            "DBC->PCRIX labeled proxy, gold GC=F chain-linked to GLD"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AllWeatherPortfolio": ["allweather", "allweather_ext_gcf"]}


# ============================================================
# ALL-WEATHER PORTFOLIO
# ============================================================
class AllWeatherPortfolio(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AllWeatherPortfolio":
        key = mode.lower()

        if key not in ALLWEATHER_MODE_REGISTRY:
            raise ValueError(f"Unknown AllWeather registry mode: {mode}")

        cfg = ALLWEATHER_MODE_REGISTRY[key].copy()

        return AllWeatherPortfolio(
            weights=kwargs.pop("weights", cfg["weights"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, weights, mode="allweather", config=None, **kwargs):
        super().__init__(min_history_months=2, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # Registry weights are keyed by role; resolve to ticker-keyed targets.
        self.weights = {tickers[role]: w for role, w in dict(weights).items()}
        if abs(sum(self.weights.values()) - 1.0) > 1e-9:
            raise ValueError("All-Weather target weights must sum to 1.0")
        self.mode = mode

        self.investable = sorted(self.weights.keys())
        self._start_date = None

        # _ext_gcf only: assert the handed panel is exactly this mode's
        # legs plus the GC=F splice input. run() blanket-strips the handed
        # panel (strip_until_all_tickers_valid on ALL columns), so without
        # this the module-wide DATA_SOURCES union (now 10 tickers) would
        # re-bind the mode (gem4/haa3 PANEL_UNIVERSE pattern; T2 proved
        # the fix). GC=F is kept as an input column only — run() splices
        # it into GLD and drops it before any strip. Originals untouched.
        if mode.endswith("_ext_gcf"):
            self.PANEL_UNIVERSE = set(self.investable) | {"GC=F"}

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        s = prices_daily[self.investable].dropna(how="any")
        if s.empty:
            raise ValueError("No overlapping history for All-Weather assets")
        return s.index.min()

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (static targets)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        target = pd.Series(self.weights).reindex(self.investable)
        B = pd.DataFrame(
            np.tile(target.values, (len(month_ends), 1)),
            index=month_ends,
            columns=self.investable,
        )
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

        # Convention A (standardized 2026-10-12): B_d[t] = weights decided at
        # close t; the runner's B.shift(1) applies the one-day execution lag.
        # (This file was missed by the Oct-12 timing-standardization batches
        # and still carried the old .ffill().shift(1) double-shift.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily AllWeather weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # _ext_gcf: splice GC=F into GLD BEFORE the blanket strip (a strip
        # on raw GLD would bind the start to GLD's 2004-11-18 inception).
        # Only when the raw GC=F column is still present — on the runner
        # path prepare_panel already spliced and GC=F is gone.
        if self.mode.endswith("_ext_gcf") and "GC=F" in S.columns:
            S = _splice_gold_gcf_to_gld(S)
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        # _ext_gcf: splice BEFORE the runner's per-mode trim. The runner
        # trims rows on PANEL_UNIVERSE columns (which must include raw
        # GLD's column for the trim to see the splice input) — without
        # this override the trim would bind the start to GLD's 2004-11-18
        # inception before run() ever sees the panel (first attempt:
        # 2004-11-30 instead of 2002-07-31). After the splice the panel
        # is subset to exactly the 5 legs and the default trim binds on
        # PCRIX (2002-07-01). Originals take the default path unchanged.
        if self.mode.endswith("_ext_gcf"):
            panel = _splice_gold_gcf_to_gld(panel)
            panel = panel[self.investable]
        return super().prepare_panel(panel)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["allweather"]:
        cfg = ALLWEATHER_MODE_REGISTRY[mode]
        tickers = sorted(cfg["tickers"].values())

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2002-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = AllWeatherPortfolio.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        eom = equity.loc[:'2026-08-31']
        y1 = eom.iloc[-1] / eom.iloc[-252] - 1 if len(eom) > 252 else float('nan')
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | 1Y(Aug-26): {y1:.2%}"
        )


if __name__ == "__main__":
    main()
