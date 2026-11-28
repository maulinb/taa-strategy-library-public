#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Wouter J. Keller (2022), "Relative and Absolute Momentum in Times of Rising/Low Yields"
  - URL: SSRN 4166845
  - Status: verified replication
  - What we implemented: SMA(12) for offensive/defensive ranking and defensive absolute momentum (BIL hurdle); 13612W for canary absolute momentum only; all-4-canary offensive gate; defensive Top3 with bad picks replaced by BIL.
  - Our deviations: Verified against paper 2026-10-15. Prior version incorrectly used 13612W for ranking and filtered (rather than replaced) bad defensive picks — fixed.
  - Validation: Ours 8.56%/0.7454/-26.53% (BAA baa_g12, 2008-06-02→2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file. NOTE: validation figures predate the 2026-10-15 SMA(12) fix and need re-running.
  - 2026-10-12: execution timing standardized to Convention A (t+1; this file was missed by the earlier batches). Post-fix: baa_g12 9.42%/0.81/-26.53%, baa_g4 14.74%/1.06/-26.80% (2003/2006→2026-10-12).
  - _ext modes (Nov 25, 2026; low-drawdown audit §3): baa_g12_ext, baa_g12_t_ext,
    baa_g12_sahm_ext, baa_g12_t_sahm_ext — same rules; VGK leg chain-linked
    from VGTSX and EWJ leg from PRJPX, both at the ETFs' first valid date
    2005-03-10 (VGK) / 1996-03-18 (EWJ). PROXY, different index: VGTSX is a
    total-international fund (EM + small-cap added vs VGK's developed-Europe
    index), PRJPX is an active Japan fund vs EWJ's MSCI Japan index —
    never called a splice. Measured overlap costs (panel, total-return
    legs): VGTSX vs VGK −0.21pp/yr (2005-03-10→2026-11-23), PRJPX vs EWJ
    +0.93pp/yr (1996-03-18→2026-11-23) — the EWJ leg is the costlier proxy
    (active Japan fund vs MSCI Japan index). Earliest start 2005-11-30
    (GLD 2004-11-18 binds at +12m). Trial (Nov 25, 2026): overlap window
    reproduces the original to the digit for all four modes; full windows
    2005-11-30→2026-11-23 (CAGR/Sharpe/MaxDD-d/MaxDD-m): baa_g12_sahm_ext
    10.42%/0.89/−22.79%/−21.49%; baa_g12_t_sahm_ext 10.18%/0.87/−22.79%/
    −21.49%; baa_g12_ext 8.72%/0.89/−17.36%/−13.19%; baa_g12_t_ext 8.52%/
    0.87/−17.36%/−13.19%.

Bold Asset Allocation (BAA) - Unified Architecture

Features:
- Supports standard BAA G12 / G4 modes
- Supports 200-day trend-filtered variants (_t)
- Uses BAA 13612W momentum:
      12 * R1 + 4 * R3 + 2 * R6 + 1 * R12
- Uses the last actual trading day of each month
- Uses only information available through each month-end
- Applies month-end signals starting on the NEXT trading day
- No look-ahead bias in monthly signal timing
- Explicitly includes VFISX momentum in defensive selection
- 200-day SMA is calculated from daily S&P 500 data
- Trend-filter decision is also made using month-end information
- Uses shared Algo / AlgoResult architecture

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding.

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Verified. (universe8.get_strategy_tickers('BAA') helper bug is in the helper, not the strategy.) Replication status: verified.

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020: HAA-style canary systems limited loss to approximately -5% to -12%
    Cause: flash crash (canary worked)
    Mechanism: TIP/credit canary deteriorated before equities bottomed, triggering defensive rotation. The canary's sensitivity to stress was the protection mechanism working as designed.
    Recovery: Re-entered within 1-3 months as canary recovered.
    Lesson: Keep ON through credit-led stress — this is the regime the canary was built for.
    [observed in validation]
  - Episode: False-positive episodes: canary-triggered defense during equity rallies
    Cause: false signal
    Mechanism: Canary asset (TIP, credit) experiences idiosyncratic stress unrelated to equity risk — e.g., rate-shock volatility in TIP — triggering defensive rotation while equities grind higher. Opportunity cost, not loss.
    Recovery: N/A — underperformance vs rally, not drawdown.
    Lesson: Question the signal when the canary's stress is clearly rates-driven rather than credit/liquidity-driven. Consider the canary's own regime.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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
from taa_common.ext_splice import scope_like_runner, splice_and_scope
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "EWJ",
        "GLD",
        "NAESX",
        "PCRIX",
        "PRJPX",
        "QQQ",
        "VBMFX",
        "VEIEX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGK",
        "VGSIX",
        "VGTSX",
        "VIPSX",
        "VUSTX",
        "VWEHX",
        "VWESX",
        "^GSPC",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# BAA MODE REGISTRY
# ============================================================

# Per-algorithm ticker roles — the single place to update tickers for BAA.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals. Role names are BAA-specific.
_TICKERS = {
    # 200-day trend-filter reference (defensive gate) — a canary role.
    "canary_trend": "^GSPC",
    # Preferred cash-like fund when defensive.
    "cash_like_preferred": "VFISX",
}

BAA_MODE_REGISTRY = {
    "baa_g12": {
        "tickers": _TICKERS,
        "label": "BAA Paper G12 (Balanced)",
        "offensive_assets": [
            "VFINX",
            "QQQ",
            "NAESX",
            "VGK",
            "EWJ",
            "VEIEX",
            "VGSIX",
            "PCRIX",
            "GLD",
            "VUSTX",
            "VWEHX",
            "VWESX",
        ],
        "defensive_assets": [
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VBMFX",
        ],
        "canary_assets": [
            "VFINX",
            "VEIEX",
            "VGTSX",
            "VBMFX",
        ],
        "top_offensive": 6,
        "top_defensive": 3,
        "use_trend_filter": False,
    },
    "baa_g12_t": {
        "tickers": _TICKERS,
        "label": "BAA G12 + 200D Trend Filter",
        "offensive_assets": [
            "VFINX",
            "QQQ",
            "NAESX",
            "VGK",
            "EWJ",
            "VEIEX",
            "VGSIX",
            "PCRIX",
            "GLD",
            "VUSTX",
            "VWEHX",
            "VWESX",
        ],
        "defensive_assets": [
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VBMFX",
        ],
        "canary_assets": [
            "VFINX",
            "VEIEX",
            "VGTSX",
            "VBMFX",
        ],
        "top_offensive": 6,
        "top_defensive": 3,
        "use_trend_filter": True,
    },
    "baa_g4": {
        "tickers": _TICKERS,
        "label": "BAA Paper G4 (Aggressive)",
        "offensive_assets": [
            "QQQ",
            "VEIEX",
            "VGTSX",
            "VBMFX",
        ],
        "defensive_assets": [
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VBMFX",
        ],
        "canary_assets": [
            "VFINX",
            "VEIEX",
            "VGTSX",
            "VBMFX",
        ],
        "top_offensive": 1,
        "top_defensive": 3,
        "use_trend_filter": False,
    },
    "baa_g4_t": {
        "tickers": _TICKERS,
        "label": "BAA G4 + 200D Trend Filter",
        "offensive_assets": [
            "QQQ",
            "VEIEX",
            "VGTSX",
            "VBMFX",
        ],
        "defensive_assets": [
            "VIPSX",
            "PCRIX",
            "VFISX",
            "VFITX",
            "VUSTX",
            "VWESX",
            "VBMFX",
        ],
        "canary_assets": [
            "VFINX",
            "VEIEX",
            "VGTSX",
            "VBMFX",
        ],
        "top_offensive": 1,
        "top_defensive": 3,
        "use_trend_filter": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "BoldAssetAllocation": [
        "baa_g12",
        "baa_g12_t",
        "baa_g4",
        "baa_g4_t",
        "baa_g12_sahm",
        "baa_g12_t_sahm",
        "baa_g4_sahm",
        "baa_g4_t_sahm",
        "baa_g12_ext",
        "baa_g12_t_ext",
        "baa_g12_sahm_ext",
        "baa_g12_t_sahm_ext",
    ],
}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# defensive regime is gated by the Sahm Rule recession indicator: the
# strategy goes defensive only when its own defensive trigger fires AND the
# Sahm Rule signals a recession (research/beargate_reentry/, Oct 2026:
# +0.7pp to +3.7pp CAGR across the 10 defensive algos, ~80% fewer false
# defensive months). Existing modes are untouched.
for _k in list(BAA_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(BAA_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    BAA_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg


# --- Low-drawdown extensions (Nov 25, 2026; audit §3) ---
# baa_g12_ext / baa_g12_t_ext / baa_g12_sahm_ext / baa_g12_t_sahm_ext: same
# rules; the VGK/EWJ legs are chain-linked from VGTSX/PRJPX (PROXY,
# different index — never called a splice). The _sahm _ext entries copy the
# Sahm-gated configs whole (no auto-twinning of _ext modes). Overlap window
# reproduces the original to the digit. Earliest honest start 2005-11-30.
_BAA_EXT_BASES = {
    "baa_g12_ext": "baa_g12",
    "baa_g12_t_ext": "baa_g12_t",
    "baa_g12_sahm_ext": "baa_g12_sahm",
    "baa_g12_t_sahm_ext": "baa_g12_t_sahm",
}
for _ext, _base in _BAA_EXT_BASES.items():
    _cfg = dict(BAA_MODE_REGISTRY[_base])
    _cfg["label"] = _cfg.get("label", _base) + " [extended: VGK<-VGTSX, EWJ<-PRJPX proxy]"
    _cfg["_ext_splice"] = {"VGK": "VGTSX", "EWJ": "PRJPX"}
    BAA_MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _cfg, _BAA_EXT_BASES


# ============================================================
# BAA STRATEGY CLASS
# ============================================================


class BoldAssetAllocation(Algo):
    @staticmethod
    def from_registry(mode: str, **kwargs):

        key = mode.lower()

        if key not in BAA_MODE_REGISTRY:
            raise ValueError(f"Unknown BAA registry mode: {mode}")

        cfg = BAA_MODE_REGISTRY[key].copy()

        return BoldAssetAllocation(
            offensive_assets=cfg["offensive_assets"],
            defensive_assets=cfg["defensive_assets"],
            canary_assets=cfg["canary_assets"],
            top_offensive=cfg["top_offensive"],
            top_defensive=cfg["top_defensive"],
            use_trend_filter=cfg["use_trend_filter"],
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        offensive_assets,
        defensive_assets,
        canary_assets,
        top_offensive=6,
        top_defensive=3,
        use_trend_filter=False,
        mode="baa",
        config=None,
        **kwargs,
    ):

        super().__init__(min_history_months=12, **kwargs)

        self.config = config if config is not None else {}
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        self._ext_splice_map = self.config.get("_ext_splice")
        self.offensive_assets = list(offensive_assets)
        self.defensive_assets = list(defensive_assets)
        self.canary_assets = list(canary_assets)

        self.top_offensive = int(top_offensive)
        self.top_defensive = int(top_defensive)

        self.use_trend_filter = bool(use_trend_filter)

        self.mode = mode

        # Per-mode panel so g12's VGK (2005) cannot truncate g4's
        # earlier common history (same opt-in as gem4/haa3).
        tick = self.config.get("tickers", {})
        self.PANEL_UNIVERSE = {
            t
            for t in (
                self.offensive_assets
                + self.defensive_assets
                + self.canary_assets
                + [tick.get("cash_like_preferred"), tick.get("canary_trend")]
            )
            if t
        }
        # _ext modes: the proxy legs must survive run_algo's PANEL_UNIVERSE
        # column filter, so they join the instance universe (the spliced
        # columns are dropped again by prepare_panel after the splice).
        # The pre-extension universe is the _ext keep-list: a proxy the mode
        # itself holds (VGTSX, a canary asset) stays a column after the
        # splice, while a pure proxy (PRJPX) is dropped.
        self._ext_keep = set(self.PANEL_UNIVERSE)
        if self._ext_splice_map:
            self.PANEL_UNIVERSE |= set(self._ext_splice_map.values())

        self._start_date = None
        self._last_result = None

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the VGK/EWJ
        legs from VGTSX/PRJPX, then restrict to PANEL_UNIVERSE and trim to
        the common valid period (run() blanket-strips, so the panel must be
        column-scoped or the module trim re-binds the mode). Originals keep
        the runner's exact panel: PANEL_UNIVERSE columns, common valid
        period (column scope)."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self._ext_keep)
        return scope_like_runner(panel, self.PANEL_UNIVERSE, column_scope=True)

    # ========================================================
    # 13612W MOMENTUM (canary absolute momentum ONLY)
    # ========================================================

    @staticmethod
    def _get_momentum_13612w(prices_m):

        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        r12 = prices_m.pct_change(12)

        return 12.0 * r1 + 4.0 * r3 + 2.0 * r6 + 1.0 * r12

    # ========================================================
    # SMA(12) MOMENTUM (offensive/defensive relative + defensive
    # absolute momentum)
    #
    # Paper (Keller 2022, SSRN 4166845, sec. 6 step 1): relative
    # momentum at t equals pt / SMA(12) - 1, where SMA(12) is the
    # average of the last 13 month-end prices pt..pt-12 including
    # the present. Used for offensive ranking, defensive ranking,
    # AND defensive absolute momentum (the BIL hurdle).
    # ========================================================

    @staticmethod
    def _get_momentum_sma12(prices_m):

        sma13 = prices_m.rolling(window=13, min_periods=13).mean()

        return prices_m / sma13 - 1.0

    # ========================================================
    # MONTHLY WEIGHTS
    # ========================================================

    def _compute_monthly_weights(self, prices_daily):
        """
        Calculate BAA signals at the last actual trading day
        of each month.

        IMPORTANT:

        The signal on month-end uses that month's final
        closing price.

        The resulting signal is NOT applied to the month-end
        return. Per Convention A, B_d[t] carries the weights decided at
        close t; the runner's B.shift(1) (and compute_daily_returns)
        shifts it to the next trading day before applying it to returns.
        """

        # ----------------------------------------------------
        # Required universe
        # ----------------------------------------------------

        universe = sorted(
            set(
                self.offensive_assets
                + self.defensive_assets
                + self.canary_assets
                + [self.config["tickers"]["cash_like_preferred"], self.config["tickers"]["canary_trend"]]
            )
        )

        missing = [asset for asset in universe if asset not in prices_daily.columns]

        if missing:
            raise ValueError("Missing required BAA assets: " + ", ".join(missing))

        # ----------------------------------------------------
        # Clean daily prices
        #
        # Forward fill existing historical series so that
        # the last available observation in a month can be
        # used when an asset has a missing value on the final
        # market day.
        # ----------------------------------------------------

        prices = prices_daily[universe].sort_index().ffill()

        # ----------------------------------------------------
        # Last actual trading day of each calendar month
        # ----------------------------------------------------

        prices_m = prices.groupby(prices.index.to_period("M")).tail(1)

        # Sahm gate (#78): defensive only when the strategy's defensive
        # trigger fires AND the Sahm Rule signals a recession.
        sahm_gate = bool(self.config.get("sahm_gate", False))
        sahm_trig = None
        if sahm_gate:
            from data.sahm_gate import sahm_trigger_at

            sahm_trig = sahm_trigger_at(prices_m.index)

        # ----------------------------------------------------
        # BAA momentum: 13612W for canary (absolute) ONLY;
        # SMA(12) for offensive/defensive ranking and the
        # defensive absolute-momentum hurdle (per Keller 2022).
        # ----------------------------------------------------

        mom = self._get_momentum_13612w(prices_m)

        mom_sma12 = self._get_momentum_sma12(prices_m)

        # ----------------------------------------------------
        # Optional 200-day S&P trend filter
        #
        # The SMA is calculated from DAILY prices.
        # We then take its value on the actual month-end
        # trading day.
        # ----------------------------------------------------

        sma_200 = None

        if self.use_trend_filter:
            daily_sma = prices[self.config["tickers"]["canary_trend"]].rolling(window=200).mean()

            sma_200 = daily_sma.reindex(prices_m.index)

        # ----------------------------------------------------
        # Monthly portfolio weights
        #
        # ^GSPC is included temporarily so that the trend
        # calculation can use it, but it is NOT an investable
        # BAA portfolio asset.
        # ----------------------------------------------------

        B_m = pd.DataFrame(
            0.0,
            index=prices_m.index,
            columns=prices_m.columns,
        )

        # ----------------------------------------------------
        # 12-month warm-up
        #
        # pct_change(12) requires 12 prior monthly observations.
        # ----------------------------------------------------

        start_idx = 12

        if len(prices_m.index) <= start_idx:
            raise ValueError("Insufficient monthly history for BAA 13612W momentum.")

        # ----------------------------------------------------
        # Calculate each month's signal
        # ----------------------------------------------------

        for date in prices_m.index[start_idx:]:
            # =================================================
            # CANARY MOMENTUM
            # =================================================

            canary_mom = mom.loc[date, self.canary_assets]

            # If any required canary momentum is unavailable,
            # do not create an invalid signal.
            if canary_mom.isna().any():
                continue

            canary_positive = (canary_mom > 0).all()

            # =================================================
            # 200-DAY TREND FILTER
            # =================================================

            trend_passed = True

            if self.use_trend_filter:
                current_price = prices_m.loc[date, self.config["tickers"]["canary_trend"]]

                current_sma = sma_200.loc[date]

                # If the 200-day SMA isn't available yet,
                # don't reject the signal merely because the
                # filter is unavailable.
                if pd.notna(current_sma):
                    trend_passed = current_price >= current_sma

            # =================================================
            # OFFENSIVE REGIME
            # =================================================

            is_defensive = not (trend_passed and canary_positive)
            if sahm_gate and is_defensive:
                # #78: gate the defensive regime on the Sahm Rule — a
                # failed canary/trend alone keeps the strategy risk-on
                # unless the Sahm Rule confirms a recession.
                is_defensive = bool(sahm_trig.get(date, False))

            if not is_defensive:
                # Paper: offensive Top6 ranked by SMA(12)
                # relative momentum (not 13612W).
                off_mom = mom_sma12.loc[date, self.offensive_assets].dropna()

                if off_mom.empty:
                    continue

                selected = off_mom.nlargest(self.top_offensive).index

                B_m.loc[date, selected] = 1.0 / len(selected)

            # =================================================
            # DEFENSIVE REGIME
            # =================================================

            else:
                # Paper (Keller 2022, sec. 6 step 3): select the Top3
                # defensive assets by SMA(12) relative momentum, then
                # REPLACE (not filter out) any pick whose SMA(12)
                # absolute momentum is below BIL's with BIL itself.
                # Each of the 3 slots keeps a 1/3 weight, so BIL can
                # end up with 1/3, 2/3, or 3/3.
                def_mom = mom_sma12.loc[date, self.defensive_assets].dropna()

                bil_asset = self.config["tickers"]["cash_like_preferred"]

                bil_mom = mom_sma12.loc[date, bil_asset]

                # BIL momentum is explicitly used as the
                # defensive absolute-momentum hurdle (per paper).
                if pd.isna(bil_mom):
                    continue

                if def_mom.empty:
                    continue

                top3 = def_mom.nlargest(self.top_defensive)

                # Replace bad picks with BIL; count duplicates so
                # BIL's weight reflects the number of replaced slots.
                from collections import Counter

                slots = [asset if def_mom[asset] >= bil_mom else bil_asset for asset in top3.index]

                slot_counts = Counter(slots)

                for asset, count in slot_counts.items():
                    B_m.loc[date, asset] = count / len(slots)

        # ----------------------------------------------------
        # First month where a 12-month momentum signal exists
        # ----------------------------------------------------

        self._start_date = prices_m.index[start_idx]

        # ----------------------------------------------------
        # Monthly weight sanity check
        # ----------------------------------------------------

        investable_assets = [c for c in B_m.columns if c != self.config["tickers"]["canary_trend"]]

        monthly_sums = B_m[investable_assets].sum(axis=1)

        active = monthly_sums > 1e-12

        if active.any():
            bad = ~np.isclose(
                monthly_sums.loc[active].values,
                1.0,
                atol=1e-10,
            )

            if bad.any():
                bad_dates = monthly_sums.loc[active].index[bad]

                raise RuntimeError(f"BAA monthly weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        return prices_m, B_m

    # ========================================================
    # DAILY EXECUTION
    # ========================================================

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        """
        Convert month-end BAA signals into daily holdings.

        Timing:

            Month-end close
                    ↓
            Calculate momentum
                    ↓
            Determine BAA allocation
                    ↓
            NEXT trading day
                    ↓
            Allocation is used for that day's return

        This prevents the month-end closing price used in the
        signal from also being used to generate the return
        associated with that signal.
        """

        prices_m, B_m = self._compute_monthly_weights(prices_daily)

        start_date = self._start_date

        # ----------------------------------------------------
        # Actual investable assets only
        # ----------------------------------------------------

        assets = [c for c in B_m.columns if c != self.config["tickers"]["canary_trend"]]

        # ----------------------------------------------------
        # Daily prices
        # ----------------------------------------------------

        px = prices_daily[assets].loc[start_date:].sort_index().ffill()

        # ----------------------------------------------------
        # Daily gross returns
        #
        # X_d[t] represents the price movement into trading
        # day t.
        # ----------------------------------------------------

        X_d = px.pct_change().add(1.0).fillna(1.0)

        # ----------------------------------------------------
        # IMPORTANT:
        #
        # Build a complete daily timeline BEFORE shifting.
        #
        # This matches the timing architecture used by HAA.
        # ----------------------------------------------------

        B_clean = B_m[assets]

        combined_index = B_clean.index.union(px.index).sort_values()

        # Convention A (standardized 2026-10-12): B_d[t] = weights decided at
        # close t; the runner's B.shift(1) (and compute_daily_returns) applies
        # the one-day execution lag. (This file was missed by the Oct-12
        # timing-standardization batches and still carried the old
        # .ffill().shift(1) double-shift.)
        B_d = B_clean.reindex(combined_index).ffill().reindex(px.index).fillna(0.0)

        # ----------------------------------------------------
        # Daily weight sanity check
        #
        # First day can legitimately be zero because there is
        # no prior month-end signal.
        #
        # Every active day must sum to exactly 1.
        # ----------------------------------------------------

        daily_sums = B_d.sum(axis=1)

        active = daily_sums > 1e-12

        if active.any():
            bad = ~np.isclose(
                daily_sums.loc[active].values,
                1.0,
                atol=1e-10,
            )

            if bad.any():
                bad_dates = daily_sums.loc[active].index[bad]

                raise RuntimeError(f"BAA daily weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        # ----------------------------------------------------
        # Result
        # ----------------------------------------------------

        res = AlgoResult(
            X_d,
            B_d,
            initial_wealth=initial_wealth,
        )

        return res

    # ========================================================
    # UNIFIED RUN
    # ========================================================

    def run(self, S, n_jobs=1, log_progress=True):

        S_clean, _ = self.strip_until_all_tickers_valid(S)

        res = self.run_daily_direct(S_clean)

        self._last_result = res

        return res


# ============================================================
# MAIN
# ============================================================


def main():

    print("\nRunning BAA demo across all modes (Standard & Trend-Filtered)...")

    for mode in BAA_MODE_REGISTRY.keys():
        cfg = BAA_MODE_REGISTRY[mode]
        label = cfg["label"]

        print(f"\n>>> Running: {label} ({mode})")

        baa = BoldAssetAllocation.from_registry(mode)

        # ----------------------------------------------------
        # Deterministic ticker ordering
        # ----------------------------------------------------

        tickers = sorted(
            set(
                baa.offensive_assets
                + baa.defensive_assets
                + baa.canary_assets
                + [BAA_MODE_REGISTRY[mode]["tickers"]["canary_trend"]]
            )
        )

        print("Downloading data...")

        prices = yf.download(tickers, start="1990-01-01", auto_adjust=True)["Close"].ffill()

        print("Running strategy...")

        res = baa.run(prices)

        # ----------------------------------------------------
        # Unified daily results
        # ----------------------------------------------------

        rets = baa.compute_daily_returns()
        eq = baa.compute_equity()

        # ----------------------------------------------------
        # Benchmark
        # ----------------------------------------------------

        benchmark = prices[BAA_MODE_REGISTRY[mode]["tickers"]["canary_trend"]]

        # ----------------------------------------------------
        # Dashboard
        # ----------------------------------------------------

        plot_standard_dashboard(eq, benchmark, rets, res.B, label)

        # ----------------------------------------------------
        # Summary
        # ----------------------------------------------------

        baa.summarize(label)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
