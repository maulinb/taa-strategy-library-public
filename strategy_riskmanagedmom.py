#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Created on Fri Oct  9 2026

@author: maulin

RISK-MANAGED MOMENTUM — Barroso & Santa-Clara (2015) / Nucera (2017) /
  Daniel & Moskowitz (2016)
--------------------------------------------------------------------
Volatility-scaled time-series momentum on SPY. The core insight (Barroso
& Santa-Clara, "Momentum Has Its Moments"): momentum risk is highly
variable and predictable; scaling exposure by trailing realized volatility
(targeting constant volatility) virtually eliminates crashes and nearly
doubles the Sharpe ratio.

Nucera's refinement ("Risk-Managed Momentum: the Effect of Leverage
Constraints"): for leverage-constrained investors, scale by past realized
POSITIVE semi-variance rather than total variance — higher Sharpe and
appraisal ratios when the leverage constraint binds.

Daniel & Moskowitz ("Momentum Crashes," JFE 2016): momentum crashes are
partly forecastable — they occur in PANIC STATES, i.e. bear markets
(trailing 24-month market return negative) when market volatility is
high. In panic states the expected WML return is negative. The panic
mode below exits the momentum position to cash during panic states.

Implementation (ETF/long-only adaptation of the papers' WML framework):
  - Momentum signal: sign of trailing 12-month SPY excess return over
    BIL (time-series momentum; long if positive, cash if negative).
  - Volatility: trailing 6-month (126 trading day) realized variance
    of daily SPY excess returns.
  - Barroso mode: scale = 12% / annualized realized volatility.
  - Nucera mode: scale = 12% / annualized POSITIVE semi-volatility
    (sqrt of mean squared positive daily excess returns).
  - Panic mode: 12m momentum signal, but force 100% cash whenever the
    Daniel-Moskowitz panic state holds at the signal date: trailing
    24-month SPY total return < 0 AND trailing 126d realized vol above
    its trailing 5-year median. (Long-only: the paper's short leg is
    not taken; the crash is dodged by exiting.)
  - Position = clip(scale × signal, 0, 1) — long-only, no leverage
    (the papers' "No Lev" regime); rebalanced monthly at close.

CITATIONS:
  - Barroso & Santa-Clara, "Momentum Has Its Moments" (2015):
    https://ssrn.com/abstract=2041429
    (WML Sharpe 0.53 → 0.97; maxDD −96.69% → −45.20%; 1927–2011;
    6m daily window; 12% vol target)
  - Nucera, "Risk-Managed Momentum: the Effect of Leverage Constraints"
    (2017): https://ssrn.com/abstract=3008530
    (WMLvar+ Sharpe 1.08 vs WML 0.52; 1927–2016; positive semi-variance
    scaling for leverage-constrained investors)
  - Daniel & Moskowitz, "Momentum Crashes," JFE 122 (2016) 221–247
    (WML crashes are forecastable: bear-market indicator IB (24m market
    return < 0) interacted with market variance; momentum returns are
    particularly poor in bear markets with high volatility)

NOTES:
  - Month-end signals apply to the following month (no lookahead).
  - No weights are emitted before 12 months + 126 trading days of
    history exist (panic mode: 24 months + 5 years + 126 trading days).
  - The papers' WML is cross-sectional (winners-minus-losers across
    stocks), long/short with leverage. This is a long-only,
    single-asset (SPY) time-series adaptation — the vol-scaling
    mechanism is faithful; the momentum leg is simplified.
  - FRED/BIL data is revised (latest vintage).

ASSUMPTIONS (flagged):
  - A1: momentum = sign of 12m SPY total-return excess over BIL
    (compounded, not arithmetic average).
  - A2: realized variance = mean of squared daily excess returns over
    126 trading days; annualized × sqrt(252).
  - A3: positive semi-variance = mean of squared positive daily excess
    returns over 126 trading days (zeros for negative days).
  - A4: 12% annualized vol target (Barroso footnote).
  - A5: long-only, no leverage (cap scale at 1.0) — the papers' "No
    Lev" regime; the "Full Lev" upside is not captured.
SOURCE:
  - Paper/site: Barroso & Santa-Clara (2015, RFS), "Momentum has its
      moments"; Nucera (2017) positive semi-variance variant;
      Daniel & Moskowitz (2016, JFE), "Momentum Crashes"
      (docs/literature/daniel-moskowitz-2016-momentum-crashes-published.pdf)
    - Status: labeled reconstruction (mechanism; long-only single-asset
      adaptation of the papers' cross-sectional WML; not validated vs
      paper figures)
    - What we implemented: SPY 12m excess-over-BIL momentum, scaled by
      trailing 126d realized volatility (or positive semi-volatility —
      code takes sqrt(252 * variance), i.e. scales by VOLATILITY not
      variance), 12% vol target, long-only capped at 1.0; monthly.
      Panic mode (Daniel-Moskowitz): force cash when the paper's panic
      state holds — trailing 24m SPY total return < 0 AND trailing 126d
      realized vol above its trailing 5y median.
    - Our deviations: long-only SPY time-series adaptation (papers are
      cross-sectional long/short WML with leverage); "No Lev" regime only.
      Panic mode skips the paper's short leg — the crash is dodged by
      exiting to cash rather than shorting losers.
    - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Volatility-managed momentum: momentum crashes are preceded by
    high volatility, so scaling exposure by 1/realized-volatility de-levers
    into the danger zone. Bets the vol signal arrives in time.
  Panic mode (Daniel-Moskowitz): momentum crashes are forecastable —
    they cluster in panic states (bear market + high vol). When the panic
    state is on, the expected momentum return is negative, so the rule
    simply exits to cash. Bets that crash states are identifiable
    ex ante from price history alone.

WHEN IT WORKS:
  Momentum-crash episodes (2009, Mar 2020) — scaling cuts exposure
    before the snapback; the panic gate sits out the worst crash months
    entirely.

WHEN IT DOESN'T:
  Low-vol grinding bull markets where the 12% target caps upside;
    the long-only cap misses the paper's "Full Lev" upside.
    The panic gate can exit during a bear market that recovers quickly
    (V-shaped rebound), missing the snapback rally.

PAPER-UNIQUE ITEMS:
  - 12m momentum = sign of compounded 12m SPY excess over BIL.
    - Scaler: mean of squared daily excess returns over 126 trading days
      (variance) or squared positive returns only (semi-variance);
      annualized x sqrt(252).
    - 12% vol target (Barroso footnote); scale clipped to [0, 1].
  - Panic state (Daniel-Moskowitz 2016, Table 5): IB = 1 if trailing
    24-month cumulative market (SPY) total return < 0; panic = IB AND
    trailing 126d realized vol > trailing 5y median of trailing 126d
    vols (all trailing, no lookahead).

DRAWDOWN ANATOMY:
  - Panic mode (smoke, 2012-12-27→2026-10-14): MaxDD −21.14%; the drawdown
    came from the 12m momentum signal (2022 bear market), NOT from a panic
    episode — the panic gate fired zero months in 2013-2026. All 39
    historical panic months fall in 2001-2003 (dot-com bust) and 2008-2010
    (GFC), matching the paper's crash episodes.
  - Flash crashes (2020-03, 2022): the panic gate does NOT fire by
    construction (24m trailing return stays positive) — inferred, not
    observed; the 12m momentum leg handles these via its own signal.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: canonical runner 2026-10-14
    (data/final_summary_report.panic.csv): panic 10.68% CAGR / 0.72 Sharpe /
    −33.72% MaxDD (2012-11-13→2026-10-14); barroso 6.42%/0.64/−22.95%,
    semivar 7.42%/0.66/−24.21% (2008-06-19→2026-10-14)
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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# RISK-MANAGED MOMENTUM MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers for
# RiskManagedMomentum. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
_TICKERS = {
    "equity": "SPY",  # momentum asset (12m excess vs cash)
    "cash": "BIL",  # cash / vol-scale remainder
}

RMM_MODE_REGISTRY = {
    "riskmanagedmom_barroso": {
        "tickers": _TICKERS,
        "label": "Risk-Managed Momentum (Barroso & Santa-Clara)",
        "scaler": "variance",
        "citation": (
            "Barroso & Santa-Clara (2015): SPY 12m momentum scaled by "
            "trailing 6m realized variance, 12% vol target, long-only"
        ),
    },
    "riskmanagedmom_semivar": {
        "tickers": _TICKERS,
        "label": "Risk-Managed Momentum (Nucera positive semi-variance)",
        "scaler": "positive_semivariance",
        "citation": (
            "Nucera (2017): SPY 12m momentum scaled by trailing 6m positive semi-variance, 12% vol target, long-only"
        ),
    },
    "riskmanagedmom_panic": {
        "tickers": _TICKERS,
        "label": "Risk-Managed Momentum (Daniel-Moskowitz panic gate)",
        "scaler": "panic_gate",
        "citation": (
            "Daniel & Moskowitz (2016): SPY 12m momentum, forced to cash "
            "in panic states — trailing 24m SPY total return < 0 AND "
            "trailing 126d realized vol above its trailing 5y median"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RiskManagedMomentum": ["riskmanagedmom_barroso", "riskmanagedmom_semivar", "riskmanagedmom_panic"]}

TARGET_VOL = 0.12  # 12% annualized volatility target
VOL_WINDOW = 126  # 6 months of trading days
PANIC_VOL_MEDIAN_WINDOW = 5 * 252  # 5 years of trading days


# ============================================================
# RISK-MANAGED MOMENTUM
# ============================================================
class RiskManagedMomentum(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RiskManagedMomentum":
        key = mode.lower()

        if key not in RMM_MODE_REGISTRY:
            raise ValueError(f"Unknown RiskManagedMomentum registry mode: {mode}")

        cfg = RMM_MODE_REGISTRY[key].copy()

        return RiskManagedMomentum(
            scaler=kwargs.pop("scaler", cfg["scaler"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, scaler="variance", mode="riskmanagedmom_barroso", config=None, **kwargs):
        super().__init__(min_history_months=13, **kwargs)

        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.scaler = scaler
        self.mode = mode

        self.all_assets = [tickers["equity"], tickers["cash"]]
        self.investable = [tickers["equity"], tickers["cash"]]
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.all_assets if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        spy = prices_daily[self.config["tickers"]["equity"]].dropna()
        # need 12m for momentum + 126d for vol (vol window within 12m)
        need = 252 + 21
        if self.mode == "riskmanagedmom_panic":
            # need 24m monthly return + 5y of 126d vols + the vol window
            need = PANIC_VOL_MEDIAN_WINDOW + VOL_WINDOW + 21
        if len(spy) < need:
            raise ValueError(f"SPY has only {len(spy)} daily obs; {need} required.")
        return spy.index[need - 1]

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        tickers = self.config["tickers"]
        equity, cash = tickers["equity"], tickers["cash"]
        spy_d = prices_daily[equity].dropna()
        bil_d = prices_daily[cash].dropna()

        # daily excess returns
        spy_ret = spy_d.pct_change(fill_method=None)
        bil_ret = bil_d.reindex(spy_d.index).ffill().pct_change(fill_method=None)
        excess = (spy_ret - bil_ret).dropna()

        # monthly excess for momentum signal
        exc_m = excess.groupby(excess.index.to_period("M")).apply(lambda x: (1 + x).prod() - 1)
        mom12 = exc_m.rolling(12).apply(lambda x: (1 + x).prod() - 1, raw=True)

        # trailing 6m realized vol / semi-vol (daily)
        sq = excess**2
        var_6m_tot = sq.rolling(VOL_WINDOW).mean()
        vol_6m_tot = np.sqrt(252 * var_6m_tot)  # total realized vol (panic gate)
        if self.scaler == "variance":
            var_6m = var_6m_tot
        elif self.scaler == "positive_semivariance":
            sq_pos = sq.where(excess > 0, 0.0)
            var_6m = sq_pos.rolling(VOL_WINDOW).mean()
        else:  # panic_gate: vol scale unused, but keep defined
            var_6m = var_6m_tot
        vol_6m = np.sqrt(252 * var_6m)

        prices_m = spy_d.dropna(how="all").groupby(spy_d.dropna(how="all").index.to_period("M")).tail(1)

        # Daniel-Moskowitz panic state (precomputed for the panic mode):
        # IB = 1 if trailing 24m SPY total return < 0; panic = IB AND
        # trailing 126d realized vol > trailing 5y median of 126d vols.
        panic_state = None
        if self.scaler == "panic_gate":
            spy_m_last = month_end(spy_d, "last")
            spy_m_ret = spy_m_last.pct_change(fill_method=None)
            ret24m = (1 + spy_m_ret).rolling(24).apply(np.prod, raw=True) - 1
            # align monthly IB indicator to daily grid (forward-filled)
            ib_daily = ret24m.reindex(vol_6m_tot.index, method="ffill") < 0
            vol_median_5y = vol_6m_tot.rolling(PANIC_VOL_MEDIAN_WINDOW).median()
            panic_state = ib_daily & (vol_6m_tot > vol_median_5y)

        B = pd.DataFrame(np.nan, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            ts = pd.Timestamp(date)

            # momentum signal: 12m excess > 0
            m12 = mom12.loc[:ts]
            if m12.empty or pd.isna(m12.iloc[-1]):
                continue
            signal = 1.0 if m12.iloc[-1] > 0 else 0.0
            if signal == 0:
                row = pd.Series(0.0, index=self.investable)
                row[cash] = 1.0
                B.loc[date] = row
                continue

            # Daniel-Moskowitz panic gate: cash in panic states
            if self.scaler == "panic_gate":
                ps = panic_state.loc[:ts]
                if ps.empty or pd.isna(ps.iloc[-1]):
                    continue
                w_spy = 0.0 if bool(ps.iloc[-1]) else 1.0
                row = pd.Series(0.0, index=self.investable)
                row[equity] = w_spy
                row[cash] = 1.0 - w_spy
                B.loc[date] = row
                continue

            # vol scale
            v = vol_6m.loc[:ts]
            if v.empty or pd.isna(v.iloc[-1]) or v.iloc[-1] < 1e-8:
                continue
            scale = TARGET_VOL / v.iloc[-1]
            w_spy = float(np.clip(scale, 0.0, 1.0))

            row = pd.Series(0.0, index=self.investable)
            row[equity] = w_spy
            row[cash] = 1.0 - w_spy
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-6)
        if bad.any():
            raise RuntimeError(f"Monthly RMM weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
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

        B_d = monthly_weights.reindex(combined_index).ffill().shift(1).reindex(px.index)

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-6)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily RMM weights do not sum to 1.0. First bad date: {bad_dates[0]}")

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

    universe = list(RMM_MODE_REGISTRY["riskmanagedmom_barroso"]["tickers"].values())
    print("Downloading SPY/BIL...")
    prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()

    for mode in ("riskmanagedmom_barroso", "riskmanagedmom_semivar", "riskmanagedmom_panic"):
        print(f"\n>>> Running: {mode}")
        algo = RiskManagedMomentum.from_registry(mode)
        res = algo.run(prices)

        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%} | Vol: {stats['Vol']:.2%}"
        )
        w = res.B.loc[first_active:]
        print(f"Avg SPY weight: {w['SPY'].mean():.1%}; months scaled<100%: {(w['SPY'] < 0.999).mean():.1%}")


if __name__ == "__main__":
    main()
