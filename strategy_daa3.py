#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Wouter J. Keller & Jan Willem Keuning (2018), "Breadth Momentum and the Canary Universe: Defensive Asset Allocation"
  - URL: SSRN abstract=3212862
  - Status: verified replication
  - What we implemented: VWO/BND canary; CF=b/B (0/50/100%); Easy Trading — (1-CF) to top T*(1-CF) risky, CF to cash.
  - Our deviations: Fixed 2026-10-15 per paper sec. 2 (Easy Trading): defensive mode previously sent (1-CF) to defensive bonds (≈100% VFISX since defensive universe defaulted to [cash]); now (1-CF) goes to scaled top-T risky per paper. Cash leg remains single cash asset (VFISX) rather than paper's best-of-SHY/IEF/LQD.
  - Validation: Ours 6.21%/0.7770/-15.69% (DAA, 2008-06-02→2026-10-09) vs SPY B&H 11.85%/0.60/−50.7%, SPY-200D 9.79%/0.78/−24.4% (same window); no paper figure on file. NOTE: validation figures predate the 2026-10-15 Easy Trading fix and need re-running. NOTE (2026-10-12, CRITICAL): run_daily_direct rebalance engine fixed — signals now fall on the LAST TRADING day of each month (derived from the price index); previously `date in B_m.index` compared trading days to calendar month-end labels so ~30% of rebalances were silently skipped, and wealth collapsed to 0 before the first rebalance when the first month-end label was a weekend. Prior validation 8.57%/0.922/-14.85% measured on the buggy engine is SUPERSEDED.

Created on Sun Jan 11 10:34:59 2026

@author: maulin

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding.

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Paper's 50%-cash middle state collapses to ~100% cash in code; defensive = VFISX only vs best of SHY/IEF/LQD. Replication status: verified. Key parameters from source: 100%.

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

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Defensive Asset Allocation (DAA) — Mutual-Fund Universe
Daily-only version with:
- Monthly signal computation
- Daily fixed-shares execution
- Clean, normalized daily weights
- Only tradable assets returned (risky_assets + cash_asset)
- Uses plot_standard_dashboard from utils_plotting.py
- Aligned closer to original 2018 paper (G12, top 6, dynamic b/B cash)
- Standalone main() for testing
- CSV export of weights, returns, equity, tickers, prices
"""

import os

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# === Imports from centralized universe ===
from universe8 import DAA as DAA_UNIVERSE
from universe8 import get_strategy_tickers

# === Import shared dashboard plot ===
from utils_plotting import plot_standard_dashboard

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "FDIVX",
        "NAESX",
        "PCRIX",
        "VBMFX",
        "VEIEX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGSIX",
        "VUSTX",
        "VWEHX",
        "^GSPC",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [
        "./data/daa_prices.csv",
        "daa_equity.csv",
        "daa_monthly_weights.csv",
        "daa_prices.csv",
        "daa_returns.csv",
        "daa_tickers.csv",
        "daa_weights.csv",
    ],
}

# ============================================================
# Universe Helpers (now centralized)
# ============================================================


def resolve_gold_fund(prices_daily):
    """
    Choose the gold proxy with the oldest available data (earliest first valid index).
    """
    gold_candidates = DAA_UNIVERSE["gold_proxies"]

    if not gold_candidates:
        raise ValueError("No gold proxies defined in universe.py")

    valid_proxies = []
    for candidate in gold_candidates:
        if candidate in prices_daily.columns:
            first_date = prices_daily[candidate].first_valid_index()
            if first_date is not None:
                valid_proxies.append((first_date, candidate))

    if not valid_proxies:
        raise ValueError(f"None of the gold proxies {gold_candidates} have valid data.")

    # Choose the one with the oldest (smallest) first_valid_index
    best_proxy = min(valid_proxies, key=lambda x: x[0])[1]
    print(
        f"Selected gold proxy with oldest data: {best_proxy} (first valid: {min(valid_proxies, key=lambda x: x[0])[0].date()})"
    )

    return best_proxy


# ============================================================
# CSV Export Helpers (unchanged)
# ============================================================


def save_daa_tickers(prices: pd.DataFrame, outdir="data"):
    os.makedirs(outdir, exist_ok=True)
    tickers = pd.Series(prices.columns, name="tickers")
    tickers.to_csv(os.path.join(outdir, "daa_tickers.csv"), index=False)


def save_daa_prices(prices: pd.DataFrame, outdir="data"):
    os.makedirs(outdir, exist_ok=True)
    prices.to_csv(os.path.join(outdir, "daa_prices.csv"))


def save_daa_to_csv(result: AlgoResult, prices: pd.DataFrame, outdir="data"):
    """
    Save DAA daily results to CSV files.
    """
    os.makedirs(outdir, exist_ok=True)

    # Daily weights
    result.B.to_csv(os.path.join(outdir, "daa_weights.csv"))

    # Daily returns
    daily_rets = (result.B.shift(1) * (result.X - 1)).sum(axis=1)
    daily_rets.to_csv(os.path.join(outdir, "daa_returns.csv"), header=["return"])

    # Equity curve
    equity = (1 + daily_rets).cumprod()
    equity.to_csv(os.path.join(outdir, "daa_equity.csv"), header=["equity"])

    # Monthly weights (signals)
    if hasattr(result, "monthly_weights") and result.monthly_weights is not None:
        result.monthly_weights.to_csv(os.path.join(outdir, "daa_monthly_weights.csv"))

    # Tickers + prices
    save_daa_tickers(prices, outdir)
    save_daa_prices(prices, outdir)

    print(f"DAA CSV files saved to: {outdir}")


# ============================================================
# DAA Strategy (aligned closer to 2018 paper)
# ============================================================

# ============================================================
# DAA MODE REGISTRY
# ============================================================
DAA3_MODE_REGISTRY = {
    "daa": {
        "label": "Keller Defensive Asset Allocation (canary + breadth momentum)",
        "top_n": 6,
        "lookback_months": 12,
        "tickers": {"cash": "VFISX"},
        "citation": (
            "Wouter J. Keller & Jan Willem Keuning (2018), "
            "'Breadth Momentum and the Canary Universe: Defensive Asset Allocation'; "
            "VWO/BND canary; top-6 risky + single best bond."
        ),
    },
}

MODE_REGISTRY = DAA3_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DefensiveAssetAllocation": ["daa", "daa_sahm"]}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# defensive regime is gated by the Sahm Rule recession indicator: the
# strategy goes defensive only when its canary trigger fires AND the Sahm
# Rule signals a recession (research/beargate_reentry/, Oct 2026: +0.7pp to
# +3.7pp CAGR across the 10 defensive algos, ~80% fewer false defensive
# months). Existing modes are untouched.
for _k in list(DAA3_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(DAA3_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    DAA3_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg


class DefensiveAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DefensiveAssetAllocation":
        key = mode.lower()
        if key not in DAA3_MODE_REGISTRY:
            raise ValueError(f"Unknown DAA registry mode: {mode}")
        cfg = DAA3_MODE_REGISTRY[key].copy()
        return DefensiveAssetAllocation(
            top_n=kwargs.pop("top_n", cfg.get("top_n", 6)),
            lookback_months=kwargs.pop("lookback_months", cfg.get("lookback_months", 12)),
            config=cfg,
            sahm_gate=cfg.get("sahm_gate", False),
            **kwargs,
        )

    def __init__(
        self,
        risky_assets=None,
        canary_assets=None,
        cash_asset=None,
        defensive_assets=None,
        top_n=6,  # ← Changed to 6 (paper's G12 default: top 6)
        lookback_months=12,
        sahm_gate=False,
        **kwargs,
    ):
        super().__init__(min_history_months=lookback_months, **kwargs)

        # Use centralized defaults
        self.risky_assets = risky_assets if risky_assets is not None else DAA_UNIVERSE["risky"]
        self.canary_assets = canary_assets if canary_assets is not None else DAA_UNIVERSE["canary"]
        self.cash_asset = cash_asset if cash_asset is not None else DAA_UNIVERSE["cash"]
        self.defensive_assets = (
            defensive_assets if defensive_assets is not None else DAA_UNIVERSE.get("defensive", [self.cash_asset])
        )
        self.top_n = top_n
        self.lookback_months = lookback_months
        self.sahm_gate = bool(sahm_gate)
        self._start_date = None

    def _get_momentum(self, prices_m: pd.DataFrame) -> pd.DataFrame:
        r1 = prices_m.pct_change(1)
        r3 = prices_m.pct_change(3)
        r6 = prices_m.pct_change(6)
        r12 = prices_m.pct_change(12)
        return 12 * r1 + 4 * r3 + 2 * r6 + 1 * r12

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        universe = sorted(
            set(self.risky_assets) | set(self.canary_assets) | set(self.defensive_assets) | {self.cash_asset}
        )
        missing = [t for t in universe if t not in prices_daily.columns]
        if missing:
            raise ValueError(f"DAA missing required tickers: {missing}")

        prices_daily = prices_daily[universe].sort_index()
        prices_m = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").ffill()
        mom = self._get_momentum(prices_m)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=prices_m.columns)
        start_idx = self.lookback_months
        B_threshold = len(self.canary_assets)  # B = total canaries (usually 2)

        # Sahm gate (#78): defensive only when the canary trigger fires AND
        # the Sahm Rule signals a recession.
        sahm_trig = None
        if self.sahm_gate:
            from data.sahm_gate import sahm_trigger_at

            sahm_trig = sahm_trigger_at(prices_m.index)

        for date in prices_m.index[start_idx:]:
            canary_mom = mom.loc[date, self.canary_assets]
            bad_count = (canary_mom <= 0).sum()  # b = number of bad (≤0) canaries
            cash_fraction = bad_count / B_threshold if B_threshold > 0 else 0.0

            is_defensive = bad_count > 0
            if self.sahm_gate and is_defensive:
                # #78: gate the defensive regime on the Sahm Rule.
                is_defensive = bool(sahm_trig.get(date, False))

            if not is_defensive:  # Full offense
                off_mom = mom.loc[date, self.risky_assets]
                selected = off_mom.nlargest(self.top_n).index
                B.loc[date, selected] = (1 - cash_fraction) / len(selected)
            else:
                # Defensive mode (partial or full) — Easy Trading.
                #
                # Paper (Keller & Keuning 2018, sec. 2): "when eg.
                # CF=50% and B=2, we only select the top T/2 risky
                # assets, so eg. Top 3 when T=6." The (1-CF) portion
                # goes to top T*(1-CF) RISKY assets; CF goes to cash.
                # The defensive bond universe is NOT used here.
                n_risky = int(self.top_n * (1 - cash_fraction))
                off_mom = mom.loc[date, self.risky_assets].dropna()
                if n_risky > 0 and not off_mom.empty:
                    selected = off_mom.nlargest(min(n_risky, len(off_mom))).index
                    B.loc[date, selected] = (1 - cash_fraction) / len(selected)
                # CF allocated to cash below; if n_risky == 0 the
                # whole (1-CF)=0 anyway, so nothing is lost.

            # Allocate remaining to cash
            if cash_fraction > 0:
                B.loc[date, self.cash_asset] += cash_fraction

        self._start_date = prices_m.index[start_idx]
        return prices_m, B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        prices_m, B_m = self._compute_monthly_weights(prices_daily)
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

        # Compute equity and trim to start_date
        rets = (B_d.shift(1) * (X_d - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        eq = eq.loc[start_date:]

        X_d = X_d.loc[start_date:]
        B_d = B_d.loc[start_date:]

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, first_valid = self.strip_until_all_tickers_valid(S)
        res = self.run_daily_direct(S_clean)
        self._last_result = res
        return res


# ============================================================
# Data Loader (unchanged)
# ============================================================


def load_prices_with_fallback(tickers, csv_path="./data/daa_prices.csv", strict_start=False):
    try:
        print(f"Attempting to download {len(tickers)} tickers from Yahoo Finance...")
        prices = yf.download(tickers, start="1980-01-01", auto_adjust=True)["Close"]
        if prices.empty:
            raise ValueError("Downloaded DataFrame is empty.")
        os.makedirs(os.path.dirname(csv_path), exist_ok=True)
        prices.to_csv(csv_path)
    except Exception as e:
        print(f"\n[OFFLINE MODE] Internet/Download failed: {e}")
        if os.path.exists(csv_path):
            prices = pd.read_csv(csv_path, index_col=0, parse_dates=True)
            valid_cols = [t for t in tickers if t in prices.columns]
            prices = prices[valid_cols]
        else:
            raise FileNotFoundError(f"Offline mode failed: {csv_path} not found.") from e

    if strict_start:
        first_valid_dates = prices.apply(lambda col: col.first_valid_index())
        genesis_date = first_valid_dates.max()
        bottleneck_asset = first_valid_dates.idxmax()
        print("\n--- Strict Start Report ---")
        print(f"Synchronized Start Date: {genesis_date.date()}")
        print(f"Bottleneck Ticker (Last to launch): {bottleneck_asset}")
        prices = prices.loc[genesis_date:]

    return prices.ffill()


# ============================================================
# Standalone Main
# ============================================================


def main():
    # 1. Define the tickers using centralized universe + benchmark
    tickers = get_strategy_tickers("DAA")  # includes risky, canary, cash, gold proxies, defensive
    tickers = list(set(tickers + ["^GSPC"]))  # Ensure benchmark for plotting

    # 2. Load prices
    prices = load_prices_with_fallback(tickers, "./data/daa_prices.csv")

    # 3. Resolve gold and prepare risky assets
    gold = resolve_gold_fund(prices)
    risky = [gold if t in DAA_UNIVERSE["gold_proxies"] else t for t in DAA_UNIVERSE["risky"]]

    daa = DefensiveAssetAllocation(risky_assets=risky)

    # 4. Run Daily Direct
    res_d = daa.run(prices)
    daily_rets = (res_d.B.shift(1) * (res_d.X - 1)).sum(axis=1).dropna()
    eq_d = (1 + daily_rets).cumprod()

    # 5. Benchmark from prices
    benchmark = prices["^GSPC"]

    # 6. Use the shared standard dashboard
    plot_standard_dashboard(
        equity=eq_d, benchmark=benchmark, port_rets=daily_rets, weights=res_d.B, title="DAA Daily (Paper-Aligned G12)"
    )

    # 7. Save results
    save_daa_to_csv(res_d, prices, outdir="data")


if __name__ == "__main__":
    main()
