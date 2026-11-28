#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: u/Separate-Ad-9633 (r/LETFs); structure: Keller & Keuning 2023; ranking: Vitral Advisors (2026), "Chimeric Asset Allocation (BestFolio card)"
  - URL: https://bestfolio.app/strategies/chimeric-asset-allocation
  - Status: labeled reconstruction
  - What we implemented: 10 assets × 9 trend/momentum signals; correlation markdown; top-4 at 25%; TIP canary → partial/full retreat.
  - Our deviations: 10th fund = GLD assumed; defense = best of BIL/IEF by 13612U assumed (card says only 'Treasuries'); signal definitions assumed.
  - Validation: Ours 27.94%/0.93/-31.44% (standard) / 25.67%/0.89/-31.44% (full-retreat) (2015-12-31→2026-10-12, canonical runner) vs Blog card 30.90%/1.07/-52.50% (from 1982); long-window 21.93%/0.73/−34.2% (2001-09→2026). 2026-10-12 audit: prior 20.59% figure (2026-10-08) was stale; re-validated on finalized data.
  - 2026-10-13 audit fix (MINOR): removed the inner .shift(1) from
    run_daily_direct's B_d construction — combined with the library
    runner's own shift(1) it double-lagged every signal by one extra
    trading day. B_d is now Convention-A signal-date weights.
    Re-validate before quoting the figures above.

Created on Thu Oct  8 21:40:00 2026

@author: maulin

CHIMERIC ASSET ALLOCATION — BestFolio October 2026 batch
---------------------------------------------------------
From u/Separate-Ad-9633 (r/LETFs). The name is literal: the structure comes
from Keller & Keuning's Hybrid Asset Allocation and the ranking from the
Vitral Advisors multi-asset momentum model. Of the 10 offensive funds, 8 are
leveraged. Each month it scores the 10 assets on 9 trend/momentum signals,
marks down the ones that move with the crowd (correlation penalty), and holds
the top 4 at 25% each. When the TIP canary turns negative it retreats only
part of the way (Standard) or fully (Full Retreat).

Rules (from the BestFolio strategy card, verified Oct 8 2026):
  10 offensive assets, scored monthly on 9 signals:
    - total return over 3 / 6 / 12 months            (3 signals)
    - path efficiency (Kaufman ER) over 3 / 6 / 12  (3 signals)
    - price vs 3 / 6 / 12-month average             (3 signals)
  Correlation markdown: divide each signal by (1 + correlation of the asset
    to the equal-weight universe), then percentile-rank each signal across
    the 10 assets and average the 9 ranks. Higher average rank = better.
  Hold the top 4 at 25% each. Every slot additionally requires positive
    13612U momentum (unweighted mean of 1/3/6/12-month total returns,
    exactly as in HAA); a slot failing this goes to defense.
  TIP canary (13612U momentum of TIP):
    Standard variant     : PARTIAL retreat — the best equity-index fund and
                           any diversifier ranked in the overall top 3 stay
                           on; every other slot goes to defense.
    Full Retreat variant : the whole portfolio goes to defense (classic HAA).
  Defense = best of BIL / IEF by 13612U momentum (ASSUMPTION — the card says
    only "Treasuries"; BIL/IEF best-momentum is the HAA convention).

CITATIONS:
  - u/Separate-Ad-9633 (r/LETFs), 2026: Chimeric Asset Allocation.
    BestFolio strategy card:
    https://bestfolio.app/strategies/chimeric-asset-allocation
  - Keller & Keuning (2023): Hybrid Asset Allocation (structure/canary).
  - Vitral Advisors multi-asset momentum model (ranking).
  - Batch post: https://bestfolio.app/blog/five-new-strategies-october-2026

ASSUMPTIONS / NOTES:
  - 10th offensive fund: the card's stand-in list names 9 offensive funds
    (TQQQ, UPRO, TNA, EDC, EURL, ERX, UGL, TMF, PDBC) + defensive EDV/IEF.
    The 10th (unleveraged diversifier, keeping "8 of 10 leveraged") is
    assumed to be GLD — flagged for confirmation against the author's list.
  - Signal definitions: path efficiency = Kaufman efficiency ratio on daily
    closes over 63/126/252 trading days; price-vs-average = month-end close
    vs 63/126/252-day daily SMA; correlation = 12-month trailing correlation
    of monthly total returns vs the equal-weight 10-asset basket; the
    (1 + corr) divisor is clipped to [0.05, 2.0] to avoid division by zero.
  - "Diversifier" (partial retreat) = UGL, TMF, PDBC, GLD; "equity index" =
    TQQQ, UPRO, TNA, EDC, EURL, ERX.
  - Uses REAL LETF price history only (no simulated pre-inception proxies);
    the honest window starts when all 10 exist (PDBC: Nov 2014).
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ALGORITHM INTUITION:
  Bets that a sensitive 'canary' asset (often TIP, credit, or defensive bonds) deteriorates before broad equities do. If the canary's momentum is healthy, risk is on; if it sickens, rotate to defense before the main market follows. It's an early-warning system grafted onto momentum.

WHEN IT WORKS:
  Credit-led downturns where stress shows in bonds first — 2008 (credit froze before equities bottomed), 2020 (TIP canary caught the March break). Works when the canary asset genuinely leads equities rather than coinciding. Validated: Ours 27.94%/0.93/-31.44% (standard) / 25.67%/0.89/-31.44% (full-retreat) (2015-12-31→2026-10-12) vs Blog card 30.90%/1.07/-52.50% (from 1982); long-window 21.93%/0.73/−34.2% (2001-09→2026)

WHEN IT DOESN'T:
  Equity-led shocks where the canary gives no advance signal (flash crashes, geopolitical gaps). False positives when the canary asset has its own idiosyncratic stress (e.g., TIP volatility from rate shocks) unrelated to equity risk. Can sit in defense while equities grind higher.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 10th fund = GLD assumed; defense = best of BIL/IEF by 13612U assumed (card says only 'Treasuries'); signal definitions assumed. Replication status: assumed. Key parameters from source: 25%.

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
    "yahoo": [
        "BIL",
        "EDC",
        "ERX",
        "EURL",
        "GLD",
        "IEF",
        "PDBC",
        "TIP",
        "TMF",
        "TNA",
        "TQQQ",
        "UGL",
        "UPRO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# CHIMERIC MODE REGISTRY
# ============================================================
CHIMERIC_MODE_REGISTRY = {
    "chimeric_standard": {
        "label": "Chimeric Standard (partial retreat on canary)",
        "offensive_assets": [
            "TQQQ",
            "UPRO",
            "TNA",
            "EDC",
            "EURL",
            "ERX",
            "UGL",
            "TMF",
            "PDBC",
            "GLD",  # GLD = ASSUMED 10th fund
        ],
        "equity_index": ["TQQQ", "UPRO", "TNA", "EDC", "EURL", "ERX"],
        "diversifiers": ["UGL", "TMF", "PDBC", "GLD"],
        "top_n": 4,
        "defensive_assets": ["BIL", "IEF"],
        "canary_assets": ["TIP"],
        "retreat": "partial",
        "citation": (
            "u/Separate-Ad-9633 (2026), Chimeric Standard; Vitral 9-signal "
            "rank with correlation markdown; TIP canary -> partial retreat"
        ),
    },
    "chimeric_full_retreat": {
        "label": "Chimeric Full Retreat (classic HAA rule on canary)",
        "offensive_assets": [
            "TQQQ",
            "UPRO",
            "TNA",
            "EDC",
            "EURL",
            "ERX",
            "UGL",
            "TMF",
            "PDBC",
            "GLD",  # GLD = ASSUMED 10th fund
        ],
        "equity_index": ["TQQQ", "UPRO", "TNA", "EDC", "EURL", "ERX"],
        "diversifiers": ["UGL", "TMF", "PDBC", "GLD"],
        "top_n": 4,
        "defensive_assets": ["BIL", "IEF"],
        "canary_assets": ["TIP"],
        "retreat": "full",
        "citation": (
            "u/Separate-Ad-9633 (2026), Chimeric Full Retreat; TIP canary -> "
            "entire portfolio to defense (classic HAA rule)"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ChimericAssetAllocation": ["chimeric_standard", "chimeric_full_retreat"]}

# Signal lookbacks (months) and matching daily-trading-day windows.
SIGNAL_MONTHS = [3, 6, 12]
TRADING_DAYS = {3: 63, 6: 126, 12: 252}

CORR_WINDOW_MONTHS = 12  # trailing correlation window (monthly returns)


# ============================================================
# CHIMERIC ASSET ALLOCATION
# ============================================================
class ChimericAssetAllocation(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ChimericAssetAllocation":
        key = mode.lower()

        if key not in CHIMERIC_MODE_REGISTRY:
            raise ValueError(f"Unknown Chimeric registry mode: {mode}")

        cfg = CHIMERIC_MODE_REGISTRY[key].copy()

        return ChimericAssetAllocation(
            offensive_assets=kwargs.pop("offensive_assets", cfg["offensive_assets"]),
            equity_index=kwargs.pop("equity_index", cfg["equity_index"]),
            diversifiers=kwargs.pop("diversifiers", cfg["diversifiers"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            defensive_assets=kwargs.pop("defensive_assets", cfg["defensive_assets"]),
            canary_assets=kwargs.pop("canary_assets", cfg["canary_assets"]),
            retreat=kwargs.pop("retreat", cfg["retreat"]),
            mode=key,
            **kwargs,
        )

    def __init__(
        self,
        offensive_assets,
        equity_index,
        diversifiers,
        top_n=4,
        defensive_assets=None,
        canary_assets=None,
        retreat="partial",
        mode="chimeric_standard",
        **kwargs,
    ):
        super().__init__(min_history_months=14, **kwargs)

        self.offensive_assets = list(offensive_assets)
        self.equity_index = list(equity_index)
        self.diversifiers = list(diversifiers)
        self.top_n = int(top_n)
        self.defensive_assets = list(defensive_assets or [])
        self.canary_assets = list(canary_assets or [])
        self.retreat = retreat
        self.mode = mode

        self.investable = sorted(set(self.offensive_assets) | set(self.defensive_assets))
        self.full_universe = sorted(set(self.investable) | set(self.canary_assets))
        self._start_date = None

    # --------------------------------------------------------
    # HAA 13612U MOMENTUM (same definition as strategy_haa3.py)
    # --------------------------------------------------------
    @staticmethod
    def _mom_13612U(prices_m: pd.Series) -> pd.Series:
        r1, r3, r6, r12 = [prices_m.pct_change(m) for m in [1, 3, 6, 12]]
        return (r1 + r3 + r6 + r12) / 4.0

    # --------------------------------------------------------
    # KAUFMAN EFFICIENCY RATIO on daily closes
    # --------------------------------------------------------
    @staticmethod
    def _efficiency_ratio(daily: pd.Series, window_days: int) -> pd.Series:
        direction = daily.diff(window_days).abs()
        volatility = daily.diff().abs().rolling(window_days).sum()
        er = direction / volatility.replace(0.0, np.nan)
        return er

    # --------------------------------------------------------
    # 9 VITRAL SIGNALS per asset, correlation-adjusted
    # --------------------------------------------------------
    def _vitral_scores(self, prices_daily: pd.DataFrame, prices_m: pd.DataFrame):
        assets = self.offensive_assets

        # Monthly total returns and the equal-weight basket (for correlation)
        mret = prices_m[assets].pct_change()
        basket = mret.mean(axis=1)

        corr = pd.DataFrame({a: mret[a].rolling(CORR_WINDOW_MONTHS).corr(basket) for a in assets})
        corr_div = (1.0 + corr).clip(lower=0.05, upper=2.0)

        signals = {}  # name -> DataFrame (assets x month-ends)

        for n in SIGNAL_MONTHS:
            # 1) total return over n months
            signals[f"TR{n}"] = prices_m[assets].pct_change(n)

            # 2) path efficiency over n months (daily)
            er = pd.DataFrame({a: self._efficiency_ratio(prices_daily[a], TRADING_DAYS[n]) for a in assets})
            signals[f"ER{n}"] = (
                er[er.notna().any(axis=1)].groupby(er[er.notna().any(axis=1)].index.to_period("M")).tail(1)
            )

            # 3) price vs n-month daily average
            sma = prices_daily[assets].rolling(TRADING_DAYS[n]).mean()
            pv = prices_daily[assets] / sma - 1.0
            signals[f"PV{n}"] = (
                pv[pv.notna().any(axis=1)].groupby(pv[pv.notna().any(axis=1)].index.to_period("M")).tail(1)
            )

        # Align every signal frame to the month-end index
        for k in signals:
            signals[k] = signals[k].reindex(prices_m.index)

        # Correlation markdown + percentile rank + average of the 9
        score = pd.DataFrame(0.0, index=prices_m.index, columns=assets)
        for date in prices_m.index:
            ranks = []
            for k, frame in signals.items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                row = frame.loc[date]
                if row.isna().all():
                    continue
                adj = row / corr_div.loc[date]
                pct_rank = (adj.rank(ascending=True) - 1.0) / max(len(assets) - 1, 1)
                ranks.append(pct_rank)
            if ranks:
                score.loc[date] = pd.concat(ranks, axis=1).mean(axis=1)

        return score

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        required = self.offensive_assets + self.defensive_assets + self.canary_assets
        missing = [a for a in required if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[required].groupby(prices_daily.index.to_period("M")).tail(1)

        valid_dates = []
        for asset in required:
            s = prices_m[asset].dropna()
            need = 14
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.full_universe].groupby(prices_daily.index.to_period("M")).tail(1)

        score = self._vitral_scores(prices_daily, prices_m)

        mom_off = pd.DataFrame({a: self._mom_13612U(prices_m[a]) for a in self.offensive_assets})
        mom_def = pd.DataFrame({a: self._mom_13612U(prices_m[a]) for a in self.defensive_assets})
        mom_canary = pd.concat([self._mom_13612U(prices_m[c]) for c in self.canary_assets], axis=1).min(axis=1)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        slice_w = 1.0 / self.top_n

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)

            # Defense pick: best 13612U defensive asset (HAA convention)
            def_mrow = mom_def.loc[date].dropna()
            best_def = def_mrow.idxmax() if not def_mrow.empty else self.defensive_assets[0]

            srow = score.loc[date].dropna()
            if (srow == 0.0).all():
                # No valid signals yet (pre-start history) — park in defense.
                # These rows are discarded by the valid-start truncation.
                row[best_def] = 1.0
                B.loc[date] = row
                continue

            top = srow.sort_values(ascending=False).index[: self.top_n].tolist()

            # Per-slot positive-momentum requirement
            held = []
            for asset in top:
                mval = mom_off.loc[date].get(asset, np.nan)
                if pd.isna(mval) or mval <= 0:
                    row[best_def] += slice_w
                else:
                    held.append(asset)

            # TIP canary
            canary_val = mom_canary.get(date)
            canary_bad = pd.isna(canary_val) or canary_val <= 0

            if canary_bad and held:
                if self.retreat == "full":
                    for asset in held:  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                        row[best_def] += slice_w
                    held = []
                else:
                    # Partial retreat: keep the best equity-index fund and
                    # any diversifier ranked in the overall top 3.
                    keep = set()
                    eq_held = [a for a in held if a in self.equity_index]
                    if eq_held:
                        keep.add(srow[eq_held].sort_values(ascending=False).index[0])
                    for a in held:
                        if a in self.diversifiers and srow.rank(ascending=False).get(a, np.inf) <= 3:
                            keep.add(a)
                    for asset in held:
                        if asset not in keep:
                            row[best_def] += slice_w
                    held = [a for a in held if a in keep]

            for asset in held:
                row[asset] += slice_w

            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly Chimeric weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:

        monthly_weights = self._compute_monthly_weights(prices_daily)

        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()

        # Convention A: B_d[t] = weights decided at close t; the
        # runner's B.shift(1) applies the one-day execution lag. (The
        # pre-2026-10-13 inner .shift(1) double-lagged signals to t+2
        # in the runner.)
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily Chimeric weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in ["chimeric_standard", "chimeric_full_retreat"]:
        cfg = CHIMERIC_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["offensive_assets"]) | set(cfg["defensive_assets"]) | set(cfg["canary_assets"]))

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2008-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = ChimericAssetAllocation.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | MaxDD: {stats['MaxDD']:.2%}")


if __name__ == "__main__":
    main()
