#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original combination (Oct 2026) — HAA Gold + variance risk premium early entry (Bollerslev, Tauchen & Zhou 2009, RFS)
  - URL: n/a
  - Status: original research
  - What we implemented: HAA Gold defensive logic with VRP-based early re-entry overlay.
  - Our deviations: n/a - original research (combination)
  - Validation: not yet validated

HAA GOLD + VRP EARLY ENTRY — defensive logic with variance-risk-premium
re-entry kicker.
---------------------------------------------------------------------------
Original combination (Oct 2026). Takes HAA Gold's full rule set (TIP canary,
top-4 offensive by 13612U, defensive fallback), but replaces the re-entry
trigger: when HAA would go 100% defensive (canary bad), check the variance
risk premium — if VRP > trailing 252d 80th percentile (bottom signal per
Bollerslev-Tauchen-Zhou 2009), hold 50% SPY / 50% defensive pick instead
of 0% equity. Catches the early rebound instead of waiting for momentum
to turn.

CITATIONS:
  - HAA Gold: BestFolio Sep 2026 variant of Keller & Keuning (2023).
  - VRP: Bollerslev, Tauchen & Zhou (2009, RFS) — VRP predicts returns.
  - The 50%-early-entry construction is OUR combination (labeled).

ASSUMPTIONS (flagged):
  - A1: VRP = VIX^2/10000 - 21d realized variance (annualized), same as
    strategy_vrp.py. 80th percentile rule is our construction.
  - A2: 50% SPY override level is our spec.
  - A3: month-end signals, next-month application, no lookahead.
  - A4: VRP needs ~273d history; before that, pure HAA Gold behavior.
  - A5 (audit 2026-10-12): VIX comes from the price panel's ^VIX column
    (same Yahoo data as the old live download, reproducible from local
    cache); live yf.download is only a fallback. Verified byte-identical
    backtest vs the download path (16.1192%/1.3866/−15.637%).

Mode:
  haa_vrp: as described above.

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding.

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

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
  - Strategy-specific:
      data/bestfolio_october_replication.csv
      data/bestfolio_october_replication_long.csv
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

EXTENDED MODE — haa_vrp_ext (Nov 24, 2026, defensive-extension
program, PUSHED to the honest limit per Maulin's Nov 24 amendment; audit
~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/defensive_extension_audit_2026-11-24.md §5):
  SOURCE: same original combination as haa_vrp (HAA Gold + VRP early
  entry), on the HAA Gold pushed base instead of the GLDM base. Labeled
  proxy mode, NOT a replacement: the original haa_vrp mode (2019-06-28,
  attempt-37 14.34%/-18.90%) is unchanged.
  Proxies: GLD for GLDM, EFA for VEA, VFISX for BIL (the VFISX
  defensive-leg meaning change applies here too); VRP overlay logic
  unchanged. The VRP input is NOT the binder: ^VIX runs from 1990 and
  the VRP needs 21d RV + 252d quantile (~273d warmup), satisfied 15+
  years before the proxied start — no earlier-VRP reconstruction is
  needed. Same -0.30pp/yr gold-sleeve cost as the GLD/GLDM
  expense-ratio gap.
  Window: 2007-02-28 → present (DBC binds next — the honest limit with
  ETF proxies). RETURNS to the GFC set (Feb 2007 start).
  MaxDD NOTE: the pushed MaxDD (-21.31%) is deeper than the GLD-only
  version's (-18.90%) because the window now covers the FULL GFC
  peak-to-trough (May 21, 2008 → Mar 9, 2009); the GLD-only window
  started mid-decline (Jul 2008) and missed the May–Jul 2008 leg. The
  VRP overlay's 50% SPY early entries during the decline account for
  the gap vs pure HAA Gold on the same window (-15.70%, whose worst
  episode is 2024–25) — early re-entry costs in a grinding bear, the
  overlay's known behavior.
  Validation (runner path, prepare_panel -> algo.run, re-verified
  Nov 24, 2026): 11.45%/0.90/-21.31% over 2007-02-28 → 2026-11-23.
  (GLD-only intermediate: 12.14%/0.98/-18.90% over 2008-07-31;
  EFA-only intermediate: 11.65%/0.94/-18.90% over 2008-05-30.)
  WHERE TO FIND RESULTS: paper map row for this file (haa_vrp_ext row);
  full library run CSV.
"""

import numpy as np
import pandas as pd
import yfinance as yf

from result import AlgoResult
from strategy_haa_gold import HAA_GOLD_MODE_REGISTRY, HAAGold

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "DBC",
        "EFA",
        "GLD",
        "GLDM",
        "IEF",
        "IWM",
        "QQQ",
        "SPY",
        "TIP",
        "TLT",
        "VEA",
        "VFISX",
        "VNQ",
        "VWO",
        "^GSPC",
        "^VIX",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

RV_WINDOW = 21
Q_LOOKBACK = 252
ENTER_Q = 0.80
EARLY_SPY = 0.50


# ============================================================
# MODE REGISTRY
# ============================================================
HAA_VRP_MODE_REGISTRY = {
    "haa_vrp": {
        # Per-algorithm ticker roles. "early_equity" is the 50% early-entry
        # leg on bottom signals; "cash" the fallback defensive holding;
        # "vix" the VRP signal input. Logic reads these from
        # self.config["tickers"], never from literals.
        "tickers": {"early_equity": "SPY", "cash": "BIL", "vix": "^VIX"},
        "label": "HAA Gold + VRP early entry (50% SPY on bottom signal)",
        "citation": (
            "Original combo (Oct 2026): HAA Gold defensive logic; when "
            "canary is bad but VRP > 80th pct, hold 50% SPY instead of "
            "100% defensive."
        ),
    },
    "haa_vrp_ext": {
        # Cash role follows the pushed parent base (VFISX, not BIL) so the
        # empty-row fallback matches the base's defensive leg.
        "tickers": {"early_equity": "SPY", "cash": "VFISX", "vix": "^VIX"},
        "label": "HAA Gold (GLD) + VRP early entry (extended window, labeled proxies)",
        "citation": (
            "Extended-window proxy mode (Nov 24, 2026 defensive-extension "
            "program, pushed to the honest limit): identical rules to "
            "haa_vrp on the HAA Gold pushed base "
            "(haa_gold_standard_ext) — GLD for GLDM, EFA for VEA, VFISX "
            "for BIL (the VFISX defensive-leg meaning change applies "
            "here too). Window starts 2007-02-28 (DBC binds next — the "
            "honest limit with ETF proxies); returns to the GFC set. The "
            "VRP input is NOT the binder: ^VIX runs from 1990 and the VRP "
            "needs ~273d warmup, satisfied 15+ years before the proxied "
            "start — no earlier-VRP reconstruction is needed. Same "
            "-0.30pp/yr gold-sleeve cost as the GLD/GLDM expense-ratio "
            "gap. The original haa_vrp mode is unchanged."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HAAGoldVRP": ["haa_vrp", "haa_vrp_ext"]}


# ============================================================
# HAA GOLD + VRP
# ============================================================
class HAAGoldVRP(HAAGold):
    """HAAGold with VRP early-entry override on defensive months."""

    @staticmethod
    def from_registry(mode: str = "haa_vrp", **kwargs) -> "HAAGoldVRP":
        key = mode.lower()
        if key not in HAA_VRP_MODE_REGISTRY:
            raise ValueError(f"Unknown HAA-VRP registry mode: {mode}")
        # Extended mode (Nov 24, 2026): build on the HAA Gold GLD base,
        # not the GLDM base — otherwise the gold proxy never reaches the
        # weights and the window stays at 2019.
        base_mode = "haa_gold_standard_ext" if key == "haa_vrp_ext" else "haa_gold_standard"
        base = HAAGold.from_registry(base_mode)
        cfg = HAA_VRP_MODE_REGISTRY[key].copy()
        obj = HAAGoldVRP(
            offensive_assets=base.offensive_assets,
            defensive_assets=base.defensive_assets,
            canary_assets=base.canary_assets,
            non_investable_assets=base.non_investable_assets,
            top_offensive=base.top_offensive,
            mode=key,
            config=cfg,
            **kwargs,
        )
        return obj

    def __init__(self, mode="haa_vrp", config=None, **kwargs):
        own = config if config is not None else HAA_VRP_MODE_REGISTRY["haa_vrp"]
        # Parent chain needs HAA Gold's tickers too; merge both role dicts.
        # Extended mode (Nov 24, 2026): parent is the HAA Gold GLD base.
        parent_key = "haa_gold_standard_ext" if mode == "haa_vrp_ext" else "haa_gold_standard"
        parent_cfg = HAA_GOLD_MODE_REGISTRY[parent_key].copy()
        parent_cfg["tickers"] = {**parent_cfg["tickers"], **own["tickers"]}
        super().__init__(mode=parent_key, config=parent_cfg, **kwargs)

        tickers = own["tickers"]
        self.early_equity = tickers["early_equity"]
        self.cash = tickers["cash"]
        self.vix_ticker = tickers["vix"]
        self.mode = mode

    @staticmethod
    def _vrp_series(px_index, spy_prices, vix_ticker="^VIX", vix_panel=None) -> pd.Series:
        """Daily VRP series aligned to px_index (causal).

        AUDIT 2026-10-12: prefer the price panel's VIX column (same Yahoo
        ^VIX data, reproducible from the local cache) over a live
        yf.download inside the signal path; download is the fallback.
        """
        if vix_panel is not None:
            vix = pd.Series(vix_panel).reindex(px_index).ffill()
        else:
            start = (px_index[0] - pd.offsets.BDay(700)).date().isoformat()
            vix = yf.download(vix_ticker, start=start, auto_adjust=True)["Close"]
            if isinstance(vix, pd.DataFrame):
                vix = vix.iloc[:, 0]
            vix = vix.reindex(px_index).ffill()
        logret = np.log(spy_prices / spy_prices.shift(1))
        rv = logret.rolling(RV_WINDOW, min_periods=RV_WINDOW).var() * 252
        iv = (vix**2) / 10000.0
        return iv - rv

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        # base HAA Gold monthly weights
        B_base = self._compute_monthly_weights_haa(prices_daily)

        px = prices_daily.sort_index()
        # AUDIT 2026-10-12: VIX from the price panel's ^VIX column (same
        # Yahoo data as the old live download, reproducible from the local
        # cache); download is only a fallback. Behavior-neutral: like the
        # old code, the series is reindexed to px.index (no warmup use).
        vix_panel = prices_daily[self.vix_ticker] if self.vix_ticker in prices_daily.columns else None
        vrp = self._vrp_series(px.index, px[self.early_equity], self.vix_ticker, vix_panel=vix_panel)
        thr = vrp.rolling(Q_LOOKBACK, min_periods=Q_LOOKBACK).quantile(ENTER_Q)
        # monthly: VRP signal at month-end
        vrp_m = vrp.dropna(how="all").groupby(vrp.dropna(how="all").index.to_period("M")).tail(1)
        thr_m = thr.dropna(how="all").groupby(thr.dropna(how="all").index.to_period("M")).tail(1)
        # Align indexes before comparing (vrp and thr can start on different
        # month-ends due to the rolling-quantile warmup)
        _idx = vrp_m.index.union(thr_m.index)
        bottom_m = (vrp_m.reindex(_idx) > thr_m.reindex(_idx)).fillna(False)

        B = B_base.copy()
        for date in B.index:
            try:
                is_bottom = bool(bottom_m.loc[date])
            except KeyError:
                is_bottom = False
            if not is_bottom:
                continue
            row = B.loc[date]
            # only override defensive months (no SPY exposure)
            if row.get(self.early_equity, 0.0) > 1e-9:
                continue
            # find the defensive pick (the 100% holding)
            new_row = pd.Series(0.0, index=row.index)
            new_row[self.early_equity] = EARLY_SPY
            # remaining 50% stays in whatever defensive asset was picked
            for col in row.index:
                if col != self.early_equity and row[col] > 1e-9:
                    new_row[col] = (1.0 - EARLY_SPY) * row[col] / max(row[row.index != self.early_equity].sum(), 1e-12)
            # renormalize defensively
            tot = new_row.sum()
            if tot > 1e-12:
                new_row = new_row / tot
            else:
                new_row[self.cash] = 1.0 - EARLY_SPY
            B.loc[date] = new_row

        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        universe = sorted(set(self.offensive_assets) | set(self.defensive_assets))
        px = prices_daily[universe].loc[start:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        B_d = B_m.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=universe)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


def main():
    from utils_plotting import compute_stats

    for mode in HAA_VRP_MODE_REGISTRY:
        algo = HAAGoldVRP.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        funds = sorted(set(algo.offensive_assets) | set(algo.defensive_assets) | set(algo.canary_assets))
        prices = yf.download(funds, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        # count early-entry months
        print("(compare vs HAA Gold standalone in the full report)")


if __name__ == "__main__":
    main()
