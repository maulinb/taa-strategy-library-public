#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Our spec (Oct 2026) (2026), "Cross-asset correlation regime TAA"
  - URL: n/a
  - Status: original research
  - What we implemented: Avg equity correlation >0.85 (systemic) -> defensive; <0.55 (calm) -> sector rotation; else trend. Recalibrated in-sample (0.7/0.4 too low).
  - Our deviations: Correlation is coincident not predictive (P(-10%|corr>0.7) = 8.8% vs 6.2% baseline). High dispersion = crisis chaos, NOT rotation opportunity (hypothesis was backwards).
  - Validation: Ours 7.82%/1.07/-16.99% (2008-10->2026-10) vs 60/40 10.05%/0.89/-21.02%; useful defensive diversifier, not a leading canary

CORRELATION REGIME — cross-asset correlation as a tactical signal
------------------------------------------------------------------
Distinguishes "everything falling at once" (systemic, correlations → 1,
diversification is dead) from calm trending markets (rotation works).

EMPIRICAL FINDINGS (Phase 1 analysis, 2000→2026, SPY/QQQ/EFA/EEM/VNQ):
- CORR (63d avg pairwise equity correlation): mean 0.71, median 0.73.
  The naive 0.7/0.4 thresholds are wrong — 0.7 is the median and 0.4
  essentially never occurs (1 day in 26 years).
- Calibrated: SYSTEMIC at CORR > 0.85 (top decile, ~10% of days);
  LOWCORR at CORR < 0.55 (bottom decile).
- CORR is mostly COINCIDENT, weakly predictive: after CORR > 0.7,
  P(SPY -10% in next 63d) = 8.8% vs 6.2% baseline (1.4x). It de-risks
  faster; it does not forecast like a canary. Labeled honestly.
- DISPERSION REVERSAL: high cross-sectional dispersion does NOT favor
  rotation — it marks crisis chaos (max dispersion: 2020-03-18).
  Forward 21d top-3 sector rotation: high-disp 0.41% vs low-disp 1.43%.
  Rotation works best in CALM (low dispersion) trending markets.
- XCORR (SPY-TLT 63d corr): mean -0.25. XCORR > 0.3 only 4.8% of days —
  this is the 2022 regime (stocks and bonds falling together).

REGIMES (monthly, causal):
- SYSTEMIC (CORR > 0.85): 100% BIL
- HIGH_DISPERSION (sector xs-std > 80th pct): 100% BIL
- TREND (CORR < 0.55 and dispersion < 50th pct): top-3 sectors by 6m
  momentum, equal weight (XLK/XLF/XLE/XLV/XLI/XLP/XLU/XLY/XLB)
- NORMAL: 60% SPY / 40% IEF
- XCORR > 0.3 override: 100% BIL regardless of CORR (2022 guard)

CITATIONS:
- Concept: Maulin's insight (Oct 2026) — systemic vs dispersion regimes.
- Correlation spike literature: Longin & Solnik (2001) on correlation
  breakdown in bear markets; Ang & Bekaert on regime-switching correlations.

ASSUMPTIONS (all OUR SPEC):
- A1: 63d window for CORR/XCORR; 63d for dispersion xs-std.
- A2: thresholds 0.85/0.55/80th/50th/0.3 calibrated on 2000-2026 data
  (in-sample calibration — treat as fitted, not universal).
- A3: sector rotation = top-3 by 6m total return, equal weight, monthly.
- A4: month-end signals apply to next month (no lookahead).

ALGORITHM INTUITION:
  Tactical allocation on cross-asset correlation regimes: systemic (avg equity correlation > 0.85) -> 100% BIL; calm + low dispersion -> top-3 sector rotation; normal -> 60/40; SPY-TLT correlation > 0.3 (2022-style) -> BIL override. Honest finding from the research: correlation is coincident, not predictive — it de-risks faster, it doesn't forecast.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies. Validated: Ours 7.82%/1.07/-16.99% (2008-10->2026-10) vs 60/40 10.05%/0.89/-21.02%; useful defensive diversifier, not a leading canary

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Correlation is coincident not predictive (P(-10%|corr>0.7) = 8.8% vs 6.2% baseline). High dispersion = crisis chaos, NOT rotation opportunity (hypothesis was backwards). Replication status: n/a.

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

from itertools import combinations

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
        "EEM",
        "EFA",
        "IEF",
        "QQQ",
        "SPY",
        "TLT",
        "VNQ",
        "XLB",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MODE REGISTRY
# ============================================================
CORRREGIME_MODE_REGISTRY = {
    "corr_regime": {
        "tickers": {
            "equity": "SPY",  # 60% default holding; xcorr signal leg
            "bond": "IEF",  # 40% default holding
            "bond_long": "TLT",  # xcorr signal leg (equity vs bond_long)
            "cash": "BIL",  # defensive parking (systemic/dispersion)
        },
        "label": "Correlation Regime (systemic/dispersion/trend)",
        "universe": [
            "SPY",
            "QQQ",
            "EFA",
            "EEM",
            "VNQ",
            "TLT",
            "IEF",
            "BIL",
            "XLK",
            "XLF",
            "XLE",
            "XLV",
            "XLI",
            "XLP",
            "XLU",
            "XLY",
            "XLB",
        ],
        "corr_window": 63,
        "sys_thresh": 0.85,  # A2: top decile
        "trend_thresh": 0.55,  # A2: bottom decile
        "disp_hi_q": 0.80,
        "disp_lo_q": 0.50,
        "xcorr_thresh": 0.30,  # 2022 guard
        "citation": (
            "Maulin (Oct 2026): systemic vs dispersion correlation regimes. "
            "Thresholds calibrated on 2000-2026 (in-sample). CORR is "
            "coincident, not a leading canary."
        ),
    },
}

MODE_REGISTRY = CORRREGIME_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CorrelationRegime": ["corr_regime"]}

EQUITY_SET = ["SPY", "QQQ", "EFA", "EEM", "VNQ"]
SECTORS = ["XLK", "XLF", "XLE", "XLV", "XLI", "XLP", "XLU", "XLY", "XLB"]


# ============================================================
# CORRELATION REGIME
# ============================================================
class CorrelationRegime(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CorrelationRegime":
        key = mode.lower()
        if key not in CORRREGIME_MODE_REGISTRY:
            raise ValueError(f"Unknown CorrelationRegime mode: {mode}")
        cfg = CORRREGIME_MODE_REGISTRY[key].copy()
        return CorrelationRegime(
            funds=cfg["universe"],
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        funds,
        corr_window=63,
        sys_thresh=0.85,
        trend_thresh=0.55,
        disp_hi_q=0.80,
        disp_lo_q=0.50,
        xcorr_thresh=0.30,
        mode="corr_regime",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=13, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.bond = tickers["bond"]
        self.bond_long = tickers["bond_long"]
        self.cash = tickers["cash"]
        self.funds = list(funds)
        self.corr_window = int(corr_window)
        self.sys_thresh = float(sys_thresh)
        self.trend_thresh = float(trend_thresh)
        self.disp_hi_q = float(disp_hi_q)
        self.disp_lo_q = float(disp_lo_q)
        self.xcorr_thresh = float(xcorr_thresh)
        self.mode = mode
        self.investable = sorted(set(self.funds))
        self._start_date = None
        self._regime_history = None

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        # need corr_window + 252d for dispersion quantiles + 13m history
        need_days = self.corr_window + 252 + 30
        s = prices_daily[self.equity].dropna()
        if len(s) < need_days:
            raise ValueError(f"need {need_days} days, have {len(s)}")
        return s.index[need_days - 1]

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.funds].ffill()
        rets = px.pct_change()
        w = self.corr_window
        pairs = list(combinations(EQUITY_SET, 2))

        # CORR: rolling avg pairwise equity correlation
        corr_ts = pd.Series(index=px.index, dtype=float)
        for i in range(w, len(px)):
            win = rets[EQUITY_SET].iloc[i - w : i]
            cs = [win[a].corr(win[b]) for a, b in pairs]
            corr_ts.iloc[i] = np.nanmean(cs)

        # XCORR: equity vs bond_long
        xcorr = rets[self.equity].rolling(w).corr(rets[self.bond_long])

        # Dispersion: xs-std of 63d sector returns + rolling quantiles
        r63 = rets[SECTORS].rolling(w).sum()
        disp = r63.std(axis=1)
        disp_hi = disp.rolling(252).quantile(self.disp_hi_q)
        disp_lo = disp.rolling(252).quantile(self.disp_lo_q)

        # 6m sector momentum for rotation
        mom6 = px[SECTORS].pct_change(126)

        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        regimes = []

        for date in prices_m.index:
            # use last daily bar of the month (causal)
            d = px.index[px.index <= date][-1] if (px.index <= date).any() else None
            row = pd.Series(0.0, index=self.investable)
            if d is None or pd.isna(corr_ts.loc[d]):
                row[self.cash] = 1.0
                regimes.append("WARMUP")
                B.loc[date] = row
                continue

            c = corr_ts.loc[d]
            xc = xcorr.loc[d]
            dp = disp.loc[d]
            regime = "NORMAL"

            # 2022 guard first: stocks+bonds falling together
            if not pd.isna(xc) and xc > self.xcorr_thresh:
                row[self.cash] = 1.0
                regime = "XCORR_OVERRIDE"
            elif c > self.sys_thresh:
                row[self.cash] = 1.0
                regime = "SYSTEMIC"
            elif not pd.isna(dp) and not pd.isna(disp_hi.loc[d]) and dp > disp_hi.loc[d]:
                row[self.cash] = 1.0
                regime = "HIGH_DISPERSION"
            elif c < self.trend_thresh and not pd.isna(dp) and not pd.isna(disp_lo.loc[d]) and dp < disp_lo.loc[d]:
                m = mom6.loc[d].dropna()
                if len(m) >= 3:
                    top3 = m.nlargest(3).index
                    for t in top3:
                        row[t] = 1.0 / 3
                    regime = "TREND_ROTATION"
                else:
                    row[self.equity] = 0.6
                    row[self.bond] = 0.4
            else:
                row[self.equity] = 0.6
                row[self.bond] = 0.4

            regimes.append(regime)
            B.loc[date] = row

        # validate sums
        sums = B.sum(axis=1)
        nz = sums > 1e-12
        bad = nz & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"weights bad at {B.index[bad][0]}")

        self._regime_history = pd.Series(regimes, index=prices_m.index)
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)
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

    for mode in CORRREGIME_MODE_REGISTRY:
        algo = CorrelationRegime.from_registry(mode)
        universe = algo.funds
        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()
        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first:]
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        print(
            f"Window: {eq.index[0].date()} -> {eq.index[-1].date()} | "
            f"CAGR: {s['CAGR']:.2%} | Sharpe: {s['Sharpe']:.2f} | "
            f"MaxDD: {s['MaxDD']:.2%}"
        )
        # regime timeline
        rh = algo._regime_history
        if rh is not None:
            print("Regime frequency:")
            print((rh.value_counts(normalize=True) * 100).round(1).to_dict())


if __name__ == "__main__":
    main()
