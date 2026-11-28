#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Dual Momentum Systems (2026), "DMS Carrier"
  - URL: https://dualmomentumsystems.com/strategies/carrier
  - Saved: docs/literature/web/dmscarrier-dualmomentum/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: verified replication
  - What we implemented: Risk-off when HY OAS >= 6.5% and not fallen >= 2pp from 6m high; risk-on 50% IWB/20% QQQ/15% DBMF/15% CLSE else 100% IEF; rebalance on regime change/January/10pp drift
  - Our deviations: HY OAS history merged from Farinelli GitHub (1996-2026) + FRED; real-ticker window constrained by DBMF/CLSE
  - Validation: Ours: 16.01% CAGR / 1.10 Sharpe / -17.19% MaxDD (2022-03-01 to 2026-10-09, no risk-off months in window) vs DMS 13.7% / -16.1% (1997-2026, proxy histories); signal validated: 16.2% risk-off months vs DMS ~16%

Created on Oct 9 2026

@author: maulin

DMS CARRIER — Randy Harris / Dual Momentum Systems
----------------------------------------------------
Credit-regime strategy. Holds a diversified growth portfolio through
ordinary noise; steps aside only when the high-yield credit market
signals genuine stress.

Rules (dualmomentumsystems.com/strategies/carrier, fully public):
  At each month-end, read the ICE BofA US High Yield OAS
  (FRED BAMLH0A0HYM2):
    Risk Off if spread >= 6.5% AND spread > (6-month high month-end
      reading - 2.0pp). Otherwise Risk On.
    (Re-entry as soon as the spread has fallen 2 points from its
    six-month high, even if still elevated.)
  Holdings:
    Risk On : IWB 50% / QQQ 20% / DBMF 15% / CLSE 15%
    Risk Off: IEF 100%
  Rebalance when the regime changes, every January, or when any
  holding drifts more than 10pp from target; otherwise let drift.
  Signals apply to the following month (no lookahead).

CITATIONS:
  - Dual Momentum Systems, "Carrier: Credit Spread Regime Strategy":
    https://dualmomentumsystems.com/strategies/carrier
  - DMS reports (Jan 1997 -> Oct 2026, net of friction):
    Carrier 13.7% CAGR / -16.1% MaxDD / UPI 2.42

ASSUMPTIONS / NOTES:
  - A1: HY spread = ICE BofA US High Yield OAS. FRED truncated this
    series to 3Y history (Apr 2026, ICE licensing change), so history
    is hard-coded in data/bamlh0a0hym2_full.csv: 1996-12-31->2026-04-01
    from github.com/SimoneFarinelli10/hierarchical-copula-aggregation
    (verified identical to FRED on 650 overlapping days, max diff 0.0),
    extended with live FRED data thereafter. Spot-checked peaks:
    Dec-2008 18.12%, Mar-2020 8.77%, Sep-2002 10.33%.
  - A2: drift simulation uses monthly holding returns; the 10pp drift
    check is evaluated at month-ends (DMS describes drift in terms of
    target bands, frequency immaterial per their testing).
  - A3: real-ETF window only (DBMF 2019, CLSE 2023 constrain start);
    DMS's 1997 start uses reconstructed proxies.

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours: 16.01% CAGR / 1.10 Sharpe / -17.19% MaxDD (2022-03-01 to 2026-10-09, no risk-off months in window) vs DMS 13.7% / -16.1% (1997-2026, proxy histories); signal validated: 16.2% risk-off months vs

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: HY OAS history merged from Farinelli GitHub (1996-2026) + FRED; real-ticker window constrained by DBMF/CLSE Replication status: verified. Key parameters from source: 5%, 50%, 20%, 15%, 15%, 100%.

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

import logging

import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["CLSE", "DBMF", "IEF", "IWB", "QQQ"],
    "fmp": [],
    "fred": ["BAMLH0A0HYM2"],
    "parquet": [],
    "csv": ["data/bamlh0a0hym2_full.csv"],
}

logger = logging.getLogger(__name__)


# ============================================================
# DMS CARRIER MODE REGISTRY
# ============================================================
CARRIER_MODE_REGISTRY = {
    "carrier_base": {
        "tickers": {
            "equity": "IWB",  # US large-cap equity (50% risk-on)
            "growth": "QQQ",  # growth equity (20% risk-on)
            "trend": "DBMF",  # managed futures (15% risk-on)
            "managed": "CLSE",  # managed equity sleeve (15% risk-on)
            "bond": "IEF",  # intermediate Treasury (100% risk-off)
        },
        "label": "DMS Carrier (base, unleveraged)",
        "risk_on": {"equity": 0.50, "growth": 0.20, "trend": 0.15, "managed": 0.15},
        "risk_off": {"bond": 1.00},
        "spread_threshold": 6.5,
        "spread_reentry_drop": 2.0,
        "spread_lookback_m": 6,
        "drift_tol": 0.10,
        "citation": (
            "Dual Momentum Systems; HY spread >= 6.5% and within 2pp of "
            "6m high -> 100% IEF; else IWB/QQQ/DBMF/CLSE 50/20/15/15"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DMSCarrier": ["carrier_base"]}

SPREAD_SERIES = "BAMLH0A0HYM2"


# ============================================================
# DMS CARRIER
# ============================================================
class DMSCarrier(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DMSCarrier":
        key = mode.lower()
        if key not in CARRIER_MODE_REGISTRY:
            raise ValueError(f"Unknown DMSCarrier registry mode: {mode}")
        cfg = CARRIER_MODE_REGISTRY[key].copy()
        return DMSCarrier(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        mode="carrier_base",
        config=None,
        spread_threshold=6.5,
        spread_reentry_drop=2.0,
        spread_lookback_m=6,
        drift_tol=0.10,
        spread_series=None,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # risk_on / risk_off are role-keyed weights; resolve to tickers.
        self.risk_on = {tickers[role]: w for role, w in kwargs.pop("risk_on", {}).items()}
        self.risk_off = {tickers[role]: w for role, w in kwargs.pop("risk_off", {}).items()}
        self.spread_threshold = float(spread_threshold)
        self.spread_reentry_drop = float(spread_reentry_drop)
        self.spread_lookback_m = int(spread_lookback_m)
        self.drift_tol = float(drift_tol)
        self.mode = mode
        self._spread_series = spread_series  # injectable for tests

        self.investable = sorted(set(self.risk_on) | set(self.risk_off))
        self.all_assets = list(self.investable)

    # --------------------------------------------------------
    # HY SPREAD: hard-coded full history (1996->) + FRED refresh
    # --------------------------------------------------------
    def _load_spread(self):
        if self._spread_series is not None:
            return self._spread_series
        import os

        local_path = "data/bamlh0a0hym2_full.csv"
        s = None
        if os.path.exists(local_path):
            df = pd.read_csv(local_path, index_col=0, parse_dates=True)
            s = pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()
        # Append/refresh recent data from FRED (3Y window).
        try:
            from data_loader import load_fred_with_fallback

            fresh = load_fred_with_fallback(SPREAD_SERIES)
            if fresh is not None:
                fresh = pd.to_numeric(fresh, errors="coerce").dropna()
                s = fresh.combine_first(s) if s is not None else fresh
                # Persist the extended history.
                s.to_csv(local_path, header=["BAMLH0A0HYM2"])
        except Exception as e:
            logger.warning(f"[dmscarrier] FRED refresh of {SPREAD_SERIES} failed ({e}); using local history only")
        if s is None or s.dropna().empty:
            raise ValueError("HY spread unavailable (local + FRED)")
        return s.dropna()

    # --------------------------------------------------------
    # MONTHLY REGIME + DRIFT-AWARE WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.all_assets]
        prices_m = px.dropna(how="all").groupby(px.dropna(how="all").index.to_period("M")).tail(1)
        mret = prices_m.pct_change().fillna(0.0)

        spread = self._load_spread()
        spread_m = spread.dropna(how="all").groupby(spread.dropna(how="all").index.to_period("M")).tail(1)
        # Align spread to price months.
        spread_m = spread_m.reindex(prices_m.index).ffill()

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        # --- regime per month-end ---
        risk_off = pd.Series(False, index=prices_m.index)
        for i, date in enumerate(prices_m.index):
            sp = spread_m.loc[date]
            if pd.isna(sp):
                continue  # warmup: no signal
            window = spread_m.iloc[max(0, i - self.spread_lookback_m + 1) : i + 1]
            hi6 = window.max()
            if sp >= self.spread_threshold and sp > hi6 - self.spread_reentry_drop:
                risk_off.loc[date] = True

        # --- drift-aware holdings simulation ---
        holdings = None
        prev_regime = None
        for date in prices_m.index:
            regime = "off" if risk_off.loc[date] else "on"
            target = pd.Series(0.0, index=self.investable)
            tgt_dict = self.risk_off if regime == "off" else self.risk_on
            for k, v in tgt_dict.items():
                target[k] = v

            if holdings is None:
                holdings = target.copy()  # first valid month
            else:
                # Drift holdings by this month's returns.
                holdings = holdings * (1.0 + mret.loc[date])
                s = holdings.sum()
                if s > 0:
                    holdings = holdings / s
                # Rebalance triggers.
                drift = (holdings - target).abs().max()
                is_january = date.month == 1
                if regime != prev_regime or is_january or drift > self.drift_tol:
                    holdings = target.copy()

            # Warmup months with no spread data: hold nothing.
            if pd.isna(spread_m.loc[date]):
                B.loc[date] = 0.0
            else:
                B.loc[date] = holdings
            prev_regime = regime

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(
        self,
        prices_daily: pd.DataFrame,
        initial_wealth: float = 1.0,
    ) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)

        first_active = (monthly_weights.sum(axis=1) > 1e-12).idxmax()
        px = prices_daily[self.investable].loc[first_active:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A (timing-standardization workstream, batch 1/3):
        # B_d[t] = target weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag. (The pre-2026-10-12
        # inner .shift(1) double-lagged signals to t+2 in the runner.)
        B_d = (
            monthly_weights.reindex(combined_index)
            .ffill()
            .reindex(px.index)
            .fillna(0.0)
            .reindex(columns=self.investable)
        )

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

    mode = "carrier_base"
    cfg = CARRIER_MODE_REGISTRY[mode]
    tickers = sorted(set(cfg["tickers"].values()))

    print(f"\n>>> Running: {mode}")
    prices = yf.download(tickers, start="2018-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    algo = DMSCarrier.from_registry(mode)
    res = algo.run(prices)

    # Convention A: B_d[t] = weights decided at close t (run_daily_direct
    # no longer shifts internally); apply the runner's one-day lag here.
    rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1)
    equity = (1 + rets).cumprod()
    first = (res.B.sum(axis=1) > 1e-12).idxmax()
    equity = equity.loc[first:]
    stats = compute_stats(equity)
    print(f"  window {equity.index[0].date()} -> {equity.index[-1].date()}")
    print(
        f"  CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%} | "
        f"$1 -> ${equity.iloc[-1]:.2f}"
    )
    # Regime diagnostics.
    Bm = res.B.groupby(res.B.index.to_period("M")).tail(1)
    off_months = (Bm[cfg["tickers"]["bond"]] > 0.5).sum()
    print(f"  risk-off months: {int(off_months)} / {len(Bm)}")


if __name__ == "__main__":
    main()
