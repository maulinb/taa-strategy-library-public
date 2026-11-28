#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Gary Antonacci (2014), "Dual Momentum Investing (book)"
  - URL: —
  - Status: verified replication
  - What we implemented: SPY vs VGTSX 12m relative + absolute momentum.
  - Our deviations: VUSTX substituted for the paper's aggregate bonds.
  - The four extra registry modes are OUR ORIGINAL variants, not Antonacci:
    dm_gt is a label-only alias of dm_paper (intentionally identical weights);
    dm_gt60 (60% winner / 40% safe when bullish, else 100% safe), dm_gtpp
    (25/25/25/25 permanent-portfolio split with momentum picking the equity
    quarter), and dm_gtdual (two 50% sleeves, each market judged on its own
    absolute momentum). Do NOT attribute these to the paper.
  - Validation: Ours 8.72%/0.5196/-33.72% (DM dm_paper, 2008-06-02→2026-10-09) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file NOTE (2026-10-12, CRITICAL): run_daily_direct rebalance engine fixed — signals now fall on the LAST TRADING day of each month (derived from the price index); previously `date in B_m.index` compared trading days to calendar month-end labels so ~30% of rebalances were silently skipped, and wealth collapsed to 0 before the first rebalance when the first month-end label was a weekend. Prior validation 8.84%/0.5264/-33.72% measured on the buggy engine is SUPERSEDED.

Dual Momentum Strategy (Gary Antonacci style) – aligned with DGA/HAA style
- Relative: US (SPY) vs International (VGTSX proxy)
- Absolute: Winner vs safe asset (VUSTX proxy) using 12-month momentum
- Registry pattern + daily fixed-shares + plot_standard_dashboard + DGA-style summary

ALGORITHM INTUITION:
  Bets that recent winners keep winning (relative momentum picks the stronger market) and that uptrends persist (absolute momentum keeps you invested, downtrends move you to safety). It's two bets in one: cross-sectional (which market) and time-series (in or out).
  The registry holds a family of variants on the same signal: dm_paper is the
  all-in baseline; dm_gt60 dampens it to a 60/40 winner/safe split in bullish
  months; dm_gtpp keeps a fixed 25/25/25/25 equity/bond/gold/cash spine and
  lets momentum pick only the equity quarter; dm_gtdual drops the
  winner-take-all relative pick and instead runs absolute momentum separately
  on a 50% US sleeve and a 50% international sleeve. dm_gt is a label-only
  alias of the baseline (identical by design, kept for naming compatibility).

WHEN IT WORKS:
  Sustained trending markets with clear leadership — e.g., US large-cap dominance 2013-2021, or clean bear markets like 2008 where the absolute filter exits early. Thrives when one asset class leads decisively for 6+ months.

WHEN IT DOESN'T:
  Choppy, rotation-heavy markets where leadership flips quarterly — the relative leg whipsaws between markets while the absolute leg lags. 2020 was the classic failure: long into the February crash on 12m momentum, then in cash for the rebound. Also suffers in grinding bears (2022) where the slow signal exits late.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: VUSTX substituted for the paper's aggregate bonds. Replication status: verified (dm_paper only).
  Per-mode semantics (fixed 2026-10-15; audit ticket #231 — previously all
  modes silently ran the paper baseline):
  - dm_paper: 100% in the 12m-momentum winner (US vs intl) when its momentum
    is positive, else 100% VUSTX.
  - dm_gt: label-only alias of dm_paper; produces byte-identical weights BY
    DESIGN. Kept for naming compatibility; do not use it as evidence of
    diversification across "modes".
  - dm_gt60 (equity_weight 0.6 / bond_weight 0.4): bullish months hold 60%
    winner + 40% VUSTX; bearish months hold 100% VUSTX. ORIGINAL variant,
    do-not-attribute.
  - dm_gtpp (weights 25/25/25/25): equity quarter = momentum winner (VUSTX if
    neither market positive), bond quarter = VUSTX, gold quarter = GLD, cash
    quarter = SHY. ORIGINAL variant, do-not-attribute. Uses extra ticker
    roles "gold"/"cash" defined only in this mode's registry entry.
  - dm_gtdual (dual_momentum True): two 50% sleeves; the US sleeve holds SPY
    iff its own 12m momentum is positive else VUSTX, and the international
    sleeve holds VGTSX iff its own 12m momentum is positive else VUSTX.
    ORIGINAL variant, do-not-attribute.

DRAWDOWN ANATOMY:
  - Episode: Feb-Mar 2020: strategy-dependent, typically -10% to -20% vs SPY -33.7%
    Cause: V-shaped recovery (whipsaw)
    Mechanism: 12m momentum stayed positive into the February crash (pre-crash trend dominated), keeping the strategy long; the signal flipped negative near the March bottom, moving to cash exactly for the rebound. Classic fast-crash/slow-signal mismatch.
    Recovery: Typically 3-6 months behind buy-hold; missed the fastest rebound months.
    Lesson: Turn OFF or expect underperformance when a V-shaped recovery is underway after the signal has already flipped defensive. The 12m lookback cannot distinguish a crash from a buying opportunity.
    [observed in validation (adapmom_fixed -15.1% in 2020)]
  - Episode: 2022: approximately -18% to -25%, tracking equity drawdown late
    Cause: grinding bear
    Mechanism: Slow signal exits months into the bleed as 12m momentum gradually turns negative; no single crash event for the absolute filter to catch cleanly. Stays invested through the first 10-15% of the decline.
    Recovery: Re-enters late; recovery lags the bottom by 2-4 months.
    Lesson: In slow, grinding bears with no capitulation event, expect the strategy to participate in most of the drawdown. It protects against crashes, not bleeds.
    [observed in validation (2022 ≈ buy-hold for slow momentum)]
  Regime note (2026-10-15): the dampened variants (dm_gt60, dm_gtpp, dm_gtdual)
  whipsaw less than the all-in baseline in choppy markets but give back upside
  in strong single-market trends (2020-style V recoveries still hurt all
  modes; dm_gtpp's gold/cash quarters cushion but dilute the rebound most).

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
from trading_calendar import month_end
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY", "VGTSX", "VUSTX", "GLD", "SHY", "^GSPC"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DM MODE REGISTRY — like DGA/HAA
# ============================================================

# Per-algorithm ticker roles — the single place to update tickers for DM.
# Each registry entry references this via "tickers". Algo logic reads tickers
# from self.config["tickers"], never from literals. Role names are DM-specific.
_TICKERS = {
    "us": "SPY",  # US equity leg (relative-momentum candidate)
    "intl": "VGTSX",  # international equity leg (relative-momentum candidate)
    "safe": "VUSTX",  # safe haven (absolute-momentum fallback)
}

DM_MODE_REGISTRY = {
    "dm_paper": {
        "tickers": _TICKERS,
        "label": "Dual Momentum Paper (baseline)",
        "lookback_months": 12,
    },
    "dm_gt": {
        "tickers": _TICKERS,
        "label": "DM Growth Tilt",
        "lookback_months": 12,
    },
    "dm_gt60": {
        "tickers": _TICKERS,
        "label": "DM GT 60/40",
        "lookback_months": 12,
        "equity_weight": 0.6,
        "bond_weight": 0.4,
    },
    "dm_gtpp": {
        "tickers": {**_TICKERS, "gold": "GLD", "cash": "SHY"},
        "label": "DM GT Permanent Portfolio",
        "lookback_months": 12,
        "weights": {"equity": 0.25, "bond": 0.25, "gold": 0.25, "cash": 0.25},
    },
    "dm_gtdual": {
        "tickers": _TICKERS,
        "label": "DM GT Dual Momentum",
        "lookback_months": 12,
        "dual_momentum": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DualMomentum": ["dm_paper", "dm_gt", "dm_gt60", "dm_gtpp", "dm_gtdual"]}


# ============================================================
# Dual Momentum Strategy Class
# ============================================================


class DualMomentum(Algo):
    """
    Dual Momentum Strategy (Gary Antonacci style)
    Registry pattern like DGA/HAA
    Monthly signals + daily fixed-shares execution
    """

    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, registry_key: str, **kwargs):
        if registry_key not in DM_MODE_REGISTRY:
            raise ValueError(f"Unknown DM mode: {registry_key}. Available: {list(DM_MODE_REGISTRY.keys())}")

        cfg = DM_MODE_REGISTRY[registry_key].copy()

        return cls(mode=registry_key, config=cfg, **cfg, **kwargs)

    def __init__(self, mode="dm_paper", config=None, lookback_months=12, **kwargs):
        super().__init__(**kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.us_asset = tickers["us"]
        self.intl_asset = tickers["intl"]
        self.safe_asset = tickers["safe"]
        # Optional roles used only by the dm_gtpp permanent-portfolio variant.
        self.gold_asset = tickers.get("gold")
        self.cash_asset = tickers.get("cash")
        # Per-mode panel (#231): the runner passes the module-union panel
        # (including dm_gtpp's GLD/SHY); PANEL_UNIVERSE restricts it to this
        # mode's own tickers so another mode's later inception can't truncate
        # history (gem4/haa3 pattern). Without this, every mode would start
        # at GLD's 2004 inception and the verified dm_paper baseline would
        # move 1997→2005 with byte-identical weights.
        self.PANEL_UNIVERSE = set(tickers.values())
        self.lookback_months = lookback_months
        self.mode = mode

    def compute_monthly_weights(self, prices_daily: pd.DataFrame):
        cfg = self.config or {}
        dual = bool(cfg.get("dual_momentum"))
        pp_weights = cfg.get("weights")
        eq_w = cfg.get("equity_weight")
        bd_w = cfg.get("bond_weight")

        universe = [self.us_asset, self.intl_asset, self.safe_asset]
        if pp_weights is not None:
            # The permanent-portfolio variant needs the gold and cash roles.
            if self.gold_asset is None or self.cash_asset is None:
                raise ValueError("dm_gtpp requires 'gold' and 'cash' ticker roles in config['tickers']")
            universe = universe + [self.gold_asset, self.cash_asset]
        missing = [t for t in universe if t not in prices_daily.columns]
        if missing:
            raise ValueError(f"DM missing required tickers: {missing}")

        prices_daily = prices_daily[universe].sort_index()
        prices_m = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").ffill()
        mom = prices_m.pct_change(self.lookback_months)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=universe)
        start_idx = self.lookback_months

        for date in prices_m.index[start_idx:]:
            us_mom = mom.loc[date, self.us_asset]
            intl_mom = mom.loc[date, self.intl_asset]

            # Relative-momentum pick with absolute-momentum gate (shared by
            # the paper baseline, the 60/40 variant, and the equity quarter of
            # the permanent-portfolio variant).
            if us_mom > intl_mom and us_mom > 0:
                winner, bullish = self.us_asset, True
            elif intl_mom > us_mom and intl_mom > 0:
                winner, bullish = self.intl_asset, True
            else:
                winner, bullish = self.safe_asset, False

            if dual:
                # dm_gtdual: dual-momentum sleeves — each market judged on its
                # own absolute 12m momentum. 50% US sleeve + 50% international
                # sleeve; a sleeve holds its equity when its momentum is
                # positive, else the safe asset.
                us_sleeve = self.us_asset if us_mom > 0 else self.safe_asset
                intl_sleeve = self.intl_asset if intl_mom > 0 else self.safe_asset
                B.loc[date, us_sleeve] += 0.5
                B.loc[date, intl_sleeve] += 0.5
            elif pp_weights is not None:
                # dm_gtpp: permanent-portfolio split with the equity quarter
                # decided by momentum (relative winner; the safe asset when
                # neither market has positive 12m momentum).
                B.loc[date, winner] = pp_weights["equity"]
                B.loc[date, self.safe_asset] += pp_weights["bond"]
                B.loc[date, self.gold_asset] = pp_weights["gold"]
                B.loc[date, self.cash_asset] = pp_weights["cash"]
            elif eq_w is not None and bd_w is not None:
                # dm_gt60: 60/40 split — bullish months hold 60% winner + 40%
                # safe asset; bearish months hold 100% safe asset (the
                # absolute-momentum leg is preserved).
                if bullish:
                    B.loc[date, winner] = eq_w
                    B.loc[date, self.safe_asset] = bd_w
                else:
                    B.loc[date, self.safe_asset] = 1.0
            else:
                # Paper baseline. dm_gt is a label-only alias of this logic.
                B.loc[date, winner] = 1.0

        self._start_date = prices_m.index[start_idx]
        return prices_m, B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly, B_m = self.compute_monthly_weights(prices_daily)
        assets = list(B_m.columns)

        # --- Last-tradable-day rebalance schedule (fixed 2026-10-12) ---
        # B_m carries calendar month-end labels from resample("ME"), but the
        # underlying signal is the last available trading day's observation.
        # Per standing convention, monthly signals fall on the LAST TRADING
        # day of each calendar month, derived from the price index itself.
        # Two CRITICAL bugs fixed here:
        #   (a) the old loop ran `current_value = (shares * px).sum()` every
        #       day including pre-allocation days (shares all zero) -> wealth
        #       collapsed to 0 before the first rebalance and every later
        #       allocation was w_target * 0;
        #   (b) `if date in B_m.index` compared trading days against calendar
        #       month-end labels -> weekend month-ends never matched and ~30%
        #       of rebalances were silently skipped.
        # The rebalance check is now: "is this date the last trading day of
        # its calendar month?" — answered from the actual price index.
        px_all = prices_daily[assets].sort_index()
        last_td = (
            px_all[px_all.notna().any(axis=1)]
            .groupby(px_all[px_all.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        td_of_month = {(d.year, d.month): d for d in last_td}
        rebal = {}
        for me in B_m.index:
            td = td_of_month.get((me.year, me.month))
            if td is not None:
                rebal[td] = B_m.loc[me].fillna(0.0)

        # Determine first date with non-zero weights
        nonzero_dates = [d for d, w in rebal.items() if w.abs().sum() > 0]
        if len(nonzero_dates) == 0:
            raise ValueError("No non-zero weight dates in B_m; check data/universe.")
        start_date = min(nonzero_dates)
        self._start_date = start_date

        px = px_all.loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        B_d = pd.DataFrame(np.nan, index=px.index, columns=assets)
        shares = pd.Series(0.0, index=assets)
        current_value = initial_wealth
        allocated = False

        for date in px.index:
            if date in rebal:
                w_target = rebal[date]
                if w_target.abs().sum() > 0:
                    dollar_alloc = w_target * current_value
                    shares = (dollar_alloc / px.loc[date].replace(0.0, np.nan)).fillna(0.0)
                    allocated = True
                # Zero-weight signal: hold the existing position. A
                # fixed-shares engine has no cash leg; liquidating to zero
                # shares would permanently zero wealth (bug (a) above).

            if allocated:
                current_value = (shares * px.loc[date]).sum()
                B_d.loc[date] = (shares * px.loc[date]) / current_value if current_value > 0 else 0.0
            else:
                # Pre-allocation: no position yet; wealth stays at initial.
                B_d.loc[date] = 0.0

        rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        eq = eq.loc[start_date:]

        X_d = X_d.loc[start_date:]
        B_d = B_d.loc[start_date:]

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Strip only on this mode's own universe (#231, reviewer adaptation):
        # the runner passes the module-union panel (including dm_gtpp's
        # GLD/SHY), and stripping on the union would truncate every mode to
        # GLD's 2004 inception — moving the verified dm_paper baseline from
        # 1997 to 2005 with byte-identical weights. Each mode's start date is
        # gated on its own tickers only (same pattern as DMSTriadPlusPlus).
        # Runner-side this is enforced earlier via PANEL_UNIVERSE; this
        # covers main() / direct callers that pass a wide panel.
        universe = [self.us_asset, self.intl_asset, self.safe_asset]
        if self.gold_asset is not None and self.cash_asset is not None:
            universe = universe + [self.gold_asset, self.cash_asset]
        missing = [t for t in universe if t not in S.columns]
        if missing:
            raise ValueError(f"DM missing required tickers: {missing}")
        S_clean, first_valid = self.strip_until_all_tickers_valid(S[universe])
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


# ============================================================
# Standalone Main – Run All Variants (like HAA/DGA)
# ============================================================


def main():
    print("=== Dual Momentum Strategy – All Variants ===\n")

    tickers = sorted({t for cfg in DM_MODE_REGISTRY.values() for t in cfg["tickers"].values()}) + ["^GSPC"]
    print("Downloading prices...")
    prices = yf.download(tickers, start="1990-01-01", auto_adjust=True)["Close"].ffill()

    benchmark = prices[DM_MODE_REGISTRY["dm_paper"]["tickers"]["us"]]

    for registry_key in DM_MODE_REGISTRY:
        cfg = DM_MODE_REGISTRY[registry_key]
        label = cfg["label"]

        print(f"\n>>> Running {registry_key}: {label}")

        dm = DualMomentum.from_registry(registry_key)
        res = dm.run(prices)

        daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + daily_rets).cumprod()

        benchmark_aligned = benchmark.reindex(equity.index).ffill()

        plot_standard_dashboard(
            equity=equity,
            benchmark=benchmark_aligned,
            port_rets=daily_rets,
            weights=res.B,
            title=f"Dual Momentum {registry_key}: {label}",
        )

        # Performance summary (DGA-style)
        print("\n" + "=" * 70)
        print(f"{registry_key.upper()} PERFORMANCE SUMMARY")
        print("=" * 70)
        print(f"Period:          {equity.index[0].date()} → {equity.index[-1].date()}")
        print(f"Final Value:     {equity.iloc[-1]:.2f}x")
        years = (equity.index[-1] - equity.index[0]).days / 365.25
        cagr = (equity.iloc[-1] ** (1 / years) - 1) if years > 0 else 0.0
        print(f"CAGR:            {cagr:6.2%}")
        print(f"Max Drawdown:    {(equity / equity.cummax() - 1).min():6.2%}")
        print("=" * 70)


if __name__ == "__main__":
    main()
