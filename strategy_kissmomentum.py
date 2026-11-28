#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Community research (Reddit) (2024), "KISS Momentum (BestFolio card)"
  - URL: https://bestfolio.app/strategies/kiss-momentum
  - Status: labeled reconstruction
  - What we implemented: System 1: 8 assets, avg(2/4/6/8/10m), abs filter, top-4 inverse-vol; System 2: best YTD at 100%, BIL in Dec/Jan; 50/50 blend.
  - Our deviations: 8-asset universe partly assumed (card confirms 5 of 8); abs filter = score>0, 63d vol, <4-pass fallback, Dec/Jan = holding-month BIL all assumed.
  - Validation: Ours 11.00%/0.86/-29.14% (kiss_combined, 2008-03-31→2026-10-12, POST-FIX re-validated Oct 12 2026 — local taa_prices.csv, pre-shifted-B/no-extra-shift convention as in main()) vs card: 10.58% CAGR / -22.16% DD from 1986 (stand-ins); 8-asset universe assumed (card confirms 5 of 8). CAGR close; deeper MaxDD is window-driven (ours starts into the GFC).
  - Bug fix (Oct 10, 2026): the 63d vol frame was indexed by calendar month-end labels while signals use trading-day month-ends, so inverse-vol weighting silently fell back to equal weight in ~1/3 of months (weekend month-ends). Fixed: vol aligned to trading-day month-ends. Re-validate.

Created on Fri Oct  9 2026

@author: maulin

KISS MOMENTUM — BestFolio new-research batch
--------------------------------------------
Community-research dual-system momentum blend (Reddit origin). Two systems
blended 50/50, rebalanced monthly:

  System 1 — multi-lookback momentum risk-parity: score 8 assets by the
    average of their 2/4/6/8/10-month total returns, keep only those with
    positive absolute momentum, take the top 4 by score and weight them by
    inverse volatility.
  System 2 — concentrated YTD momentum picker: hold the single asset with
    the highest year-to-date return at 100%; parks in cash (BIL) during
    December and January (seasonal reset).

Rules (from the BestFolio strategy card, verified Oct 9 2026):
  "System 1: score 8 assets by avg 2/4/6/8/10 month returns, filter by
   absolute momentum, top 4 by inverse-vol; System 2: pick single best by
   YTD return (seasonal cash reset Dec/Jan); Blend both systems 50/50."

CITATIONS:
  - Community research (Reddit), via BestFolio (2024; post-2024 OOS).
  - Inspired by Resolve Adaptive Asset Allocation and the Artemis Dragon
    Portfolio (per BestFolio).
  - BestFolio strategy card: https://bestfolio.app/strategies/kiss-momentum
  - Batch post: https://bestfolio.app/blog/six-new-strategies-august-2026

NOTES:
  - Monthly signals on month-end closes; positions applied to the NEXT month
    (no lookahead).

ASSUMPTIONS (flagged — card does not specify):
  - A1: the 8-asset universe. The card's stand-in list confirms SPY, EFA,
    TLT, IEF, XLE (a 6th entry duplicates EFA, likely EEM's stand-in
    mislabeled). The remaining slots are filled with the standard
    diversifiers EEM, GLD, DBC -> [SPY, EFA, EEM, XLE, TLT, IEF, GLD, DBC].
  - A2: "filter by absolute momentum" = keep assets whose multi-lookback
    average score is positive (> 0).
  - A3: inverse-volatility uses trailing 63-trading-day daily volatility.
  - A4: if fewer than 4 assets pass the filter, hold what passes (inverse-
    vol weighted); if none pass, System 1 holds 100% BIL.
  - A5: System 2's Dec/Jan cash park means the *holding* months December
    and January are 100% BIL (signals formed end-Nov / end-Dec).
  - A6: YTD return measured from the last trading day of the prior year.

ALGORITHM INTUITION:
  Bets that multi-lookback momentum identifies persistent leadership and that
  blending two different momentum systems diversifies timing risk. System 1 is
  a diversified momentum risk-parity: score 8 assets by the average of their
  2/4/6/8/10-month returns, keep only positive-absolute-momentum names, hold
  the top 4 by inverse 63-day volatility. System 2 is concentrated: hold the
  single best year-to-date asset at 100%, with a seasonal cash reset in
  December/January. The 50/50 blend pairs a smooth diversifier with a
  high-conviction picker.

WHEN IT WORKS:
  Sustained cross-sectional dispersion — when a few assets trend strongly for
  months (tech 2019-2021, energy 2022), System 1 rides them with vol-scaled
  sizing while System 2 concentrates on the leader. The absolute-momentum
  filter keeps both systems out of broad drawdowns. Validated: Ours
  ?/0.58/? (2008-03-31→2026-10-08) vs card: Card: 10.58% CAGR / -22.16% DD
  from 1986 (stand-ins); 8-asset universe assumed (card confirms 5 of 8)

WHEN IT DOESN'T:
  Leadership rotations that whipsaw both systems — System 2's single-asset
  concentration is fragile when the YTD leader reverses (momentum crashes),
  and System 1's top-4 can churn in directionless markets. The forced
  Dec/Jan cash park is a drag in strong year-end rallies (and the YTD reset
  can dump a still-working winner each January).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: 8-asset universe partly assumed (card confirms 5 of 8); abs filter = score>0, 63d vol, <4-pass fallback, Dec/Jan = holding-month BIL all assumed. Replication status: assumed. Key parameters from source: 100%.

DRAWDOWN ANATOMY:
  - Episode: Momentum crashes (e.g. 2009 reversal, Mar 2020): System 2's
    concentrated YTD winner can drop 20-40% in weeks
    Cause: momentum crash (sharp leadership reversal)
    Mechanism: System 2 holds a single asset at 100% — when the YTD leader
    becomes the laggard (financials in 2009, energy in 2020), there is no
    diversification to cushion it. System 1's absolute-momentum filter exits
    faster, but the 50% System 2 sleeve dominates the drawdown.
    Recovery: With the new leadership once the YTD ranking resets.
    Lesson: The blend's drawdown is set by its most concentrated sleeve.
    [inferred from strategy construction]
  - Episode: 2022: both systems struggled as few assets had positive momentum
    Cause: correlated bear (bonds and equities down together)
    Mechanism: System 1's absolute-momentum filter pushed it toward BIL while
    System 2 cycled through false YTD leaders; the blend churned with little
    upside capture.
    Recovery: When dispersion returned in 2023.
    Lesson: Momentum blends need dispersion; in a correlated bear they default
    to cash-plus-churn.
    [inferred from strategy type; needs review]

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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "DBC", "EEM", "EFA", "GLD", "IEF", "SPY", "TLT", "XLE"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# KISS MODE REGISTRY
# ============================================================
KISS_MODE_REGISTRY = {
    "kiss_combined": {
        "label": "KISS Momentum Combined 50/50",
        # Per-algorithm ticker roles. The 8-asset universe is a role-less
        # rotation list and stays out of the tickers dict.
        "tickers": {"cash_asset": "BIL"},
        # ASSUMPTION A1: 8-asset universe (card confirms SPY/EFA/TLT/IEF/XLE)
        "assets": ["SPY", "EFA", "EEM", "XLE", "TLT", "IEF", "GLD", "DBC"],
        "score_months": [2, 4, 6, 8, 10],
        "top_n": 4,
        "vol_window": 63,
        "blend": 0.50,
        "citation": (
            "Community research via BestFolio (2024); System 1: top 4 of 8 "
            "by mean 2/4/6/8/10m return, positive absolute momentum, "
            "inverse-vol weighted; System 2: YTD winner, cash in Dec/Jan; "
            "50/50 blend"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"KissMomentum": ["kiss_combined"]}


# ============================================================
# KISS MOMENTUM
# ============================================================
class KissMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "KissMomentum":
        key = mode.lower()

        if key not in KISS_MODE_REGISTRY:
            raise ValueError(f"Unknown KISS registry mode: {mode}")

        cfg = KISS_MODE_REGISTRY[key].copy()

        return KissMomentum(
            assets=kwargs.pop("assets", cfg["assets"]),
            score_months=kwargs.pop("score_months", cfg["score_months"]),
            top_n=kwargs.pop("top_n", cfg["top_n"]),
            vol_window=kwargs.pop("vol_window", cfg["vol_window"]),
            blend=kwargs.pop("blend", cfg["blend"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        assets,
        score_months=None,
        top_n=4,
        vol_window=63,
        blend=0.50,
        mode="kiss_combined",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=11, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.cash_asset = tickers["cash_asset"]

        self.assets = list(assets)
        self.score_months = list(score_months or [2, 4, 6, 8, 10])
        self.top_n = int(top_n)
        self.vol_window = int(vol_window)
        self.blend = float(blend)
        self.mode = mode

        self.investable = sorted(set(self.assets) | {self.cash_asset})
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        prices_m = prices_daily[self.assets].groupby(prices_daily.index.to_period("M")).tail(1)

        need = max(self.score_months) + 1
        valid_dates = []
        for asset in self.assets:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])

        return max(valid_dates)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.assets].groupby(prices_daily.index.to_period("M")).tail(1)
        month_ends = prices_m.index

        # System 1 score: mean of 2/4/6/8/10-month total returns
        score = pd.DataFrame(
            {a: sum(prices_m[a].pct_change(m) for m in self.score_months) / len(self.score_months) for a in self.assets}
        )

        # Trailing 63-day daily volatility for inverse-vol weighting, indexed
        # by trading-day month-ends (same labels as prices_m). Fixed Oct 2026:
        # was .resample("ME").last(), whose calendar month-end labels never
        # matched trading-day month-ends on weekends, silently degrading to
        # equal weight ~1/3 of months.
        vol = (
            prices_daily[self.assets]
            .pct_change()
            .rolling(self.vol_window, min_periods=self.vol_window // 2)
            .std()
            .groupby(prices_daily.index.to_period("M"))
            .tail(1)
        )

        # System 2: YTD return from prior year-end close
        dec_prices = prices_m[prices_m.index.month == 12]
        ytd_base = dec_prices.reindex(prices_m.index).shift(1).ffill()
        ytd_ret = prices_m / ytd_base - 1.0

        B = pd.DataFrame(0.0, index=month_ends, columns=self.investable)

        for date in month_ends:
            srow = score.loc[date].dropna()
            vrow = vol.loc[date].dropna() if date in vol.index else pd.Series(dtype=float)

            # ---- System 1: abs-momentum filter, top 4, inverse-vol ----
            passing = srow[srow > 0].sort_values(ascending=False)
            top = passing.index[: self.top_n].tolist()
            w1 = pd.Series(0.0, index=self.investable)
            if top:
                inv = pd.Series({a: 1.0 / vrow[a] if a in vrow.index and vrow[a] > 0 else 0.0 for a in top})
                if inv.sum() > 0:
                    w1[inv.index] = inv / inv.sum()
                else:
                    w1[top] = 1.0 / len(top)
            else:
                w1[self.cash_asset] = 1.0

            # ---- System 2: YTD winner; cash in Dec/Jan holding months ----
            w2 = pd.Series(0.0, index=self.investable)
            hold_month = (date + pd.offsets.MonthEnd(1)).month
            if hold_month in (12, 1):
                w2[self.cash_asset] = 1.0
            else:
                yrow = ytd_ret.loc[date].dropna()
                if not yrow.empty:
                    w2[yrow.idxmax()] = 1.0
                else:
                    w2[self.cash_asset] = 1.0

            B.loc[date] = self.blend * w1 + (1.0 - self.blend) * w2

        B = B.loc[B.sum(axis=1) > 1e-12]

        weight_sums = B.sum(axis=1)
        bad = ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly KISS weights do not sum to 1.0. First bad date: {B.index[bad][0]}")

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

        B_d = (
            monthly_weights
            # Repo Convention A: B[t] = weights decided at close t; the
            # runner applies the single execution shift B.shift(1), so no
            # shift here (the old internal shift delayed each monthly
            # signal by a day). Fixed Oct 2026.
            .reindex(combined_index)
            .ffill()
            .reindex(px.index)
        )

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily KISS weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    for mode in ["kiss_combined"]:
        cfg = KISS_MODE_REGISTRY[mode]
        tickers = sorted(set(cfg["assets"]) | {cfg["tickers"]["cash_asset"]})

        print(f"\n>>> Running: {mode}")
        prices = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        algo = KissMomentum.from_registry(mode)
        res = algo.run(prices)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | window {equity.index[0].date()} "
            f"-> {equity.index[-1].date()}"
        )


if __name__ == "__main__":
    main()
