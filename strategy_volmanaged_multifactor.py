#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Victor DeMiguel, Alberto Martin-Utrera & Raman Uppal (2024),
    "A Multifactor Perspective on Volatility-Managed Portfolios", The
    Journal of Finance, Vol. 79 No. 5 (October 2024).
  - URL: https://lbsresearch.london.edu/id/eprint/3716/ (working PDF
    verified Oct 2026)
  - Status: LABELED RECONSTRUCTION. The paper's conditional multifactor
    portfolio (factor weights conditioned on the market-volatility state)
    is reconstructed as: equal-weight value/momentum/quality ETF sleeve
    (IVE/MTUM/QUAL) scaled by the inverse of its *conditional* volatility,
    where conditional vol is predicted each month-end from a trailing
    36-month regression of realized sleeve variance on lagged realized
    market variance. The paper's exact factor set (academic long/short
    factors), conditioning specification, and net-of-cost tests are not
    replicated. Do not attribute specific numbers to the paper.
  - What we implemented: multifactor sleeve = 1/3 VTV (value) + 1/3 MTUM
    (momentum) + 1/3 QUAL (quality). [Oct 2026: IVE -> VTV substitution.
    The original spec used IVE (iShares S&P 500 Value), but IVE is not in
    the repo's price panel (data/taa_prices.csv). VTV (Vanguard Value ETF,
    CRSP US Large Cap Value) is the closest available proxy — same
    large-cap value style, correlation >0.99 with IVE. History limited by
    MTUM/QUAL inception (2013) in either case.] Conditional vol: regress trailing-36m
    monthly realized sleeve variance on lagged 1m realized SPY variance;
    predict next month's sleeve variance; scale = 10% / sqrt(pred_var),
    clipped to [0.2, 1.5]; remainder in BIL. Modes: volmanaged (scaled)
    vs multifactor_plain (unscaled 1/3 each, always fully invested).
  - Our deviations: ETF proxies (long-only, US large-cap) instead of the
    paper's academic factors; 10% vol target and 1.5x leverage cap are our
    practitioner choices (paper's managed portfolios are unconstrained);
    BIL cash leg; monthly signals; history limited by MTUM/QUAL inception
    (2013) vs the paper's 1963+ sample.
  - Validation: paper's headline — the conditional multifactor portfolio
    beats its unconditional counterpart OOS and net of costs, answering
    the Cederburg et al. (2020) OOS critique and Barroso & Detzel (2021)
    transaction-cost critique of Moreira-Muir vol management; factor risk
    prices decrease with market volatility. Measured (this build, yfinance
    daily, Convention A t+1, true last-trading-day monthly signals, Oct
    2026 smoke test, 2016-07-29 -> 2026-10-13):
    volmanaged 9.41% / 0.90 / -22.56%; multifactor_plain 14.12% / 0.80 /
    -34.98%. [Oct 2026 update: after IVE->VTV substitution, repo price
    panel 2016-07-31 -> 2026-10-14: volmanaged 11.01% / 0.74 / -26.90%;
    plain 14.37% / 0.71 / -34.84%. Same pattern holds.] The conditional management beats the unmanaged baseline on
    Sharpe (0.90 vs 0.80) with dramatically lower drawdown (COVID crash:
    -22.56% vs -34.98%; 2022: -5.75%/-10.67% DD vs -14.89%/-24.06%) —
    the paper's mechanism works directionally here. The cost is CAGR
    (9.41% vs 14.12%): the 10% vol target keeps average scale ~0.5 and
    the BIL drag forfeits bull-market compounding. Treat as a labeled
    reconstruction: tail behavior and the risk-adjusted edge match the
    paper's claim; absolute-return comparisons depend on our vol-target
    choice, not the paper's.

strategy_volmanaged_multifactor.py

Conditional Vol-Managed Multifactor — monthly EOM signals, daily
buy-and-hold between rebalances. Weights recorded at the signal date; the
runner applies them t+1 (Convention A — no pre-shift inside).

FILE-NAME NOTE: the task spec asked for `strategy_volmanaged.py`, but that
filename is already taken in this repo by the Moreira & Muir (2017)
"Volatility-Managed Portfolios" implementation. This build uses
`strategy_volmanaged_multifactor.py` to avoid overwriting it.

ALGORITHM INTUITION:
  Moreira-Muir vol management (scale by 1/realized variance) fails
  out-of-sample because unconditional scaling chases noise and trades too
  much. DeMiguel-Martin-Utrera-Uppal's fix is to make the management
  *conditional*: factor risk prices fall when market volatility is high, so
  the right exposure depends on the market-volatility state, not just the
  sleeve's own trailing variance. We estimate that conditional variance
  each month (how much sleeve variance does the current market-vol state
  predict?) and size the multifactor sleeve to a 10% vol target. In calm
  markets the sleeve runs at full (or levered) weight; in turbulent markets
  it scales down into BIL — but only when the conditioning model says the
  turbulence actually predicts sleeve variance, not on every vol spike.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: volatility episodes where market stress genuinely transmits to
    factor variance (2020 crash, 2022 bear): the conditional model predicts
    high sleeve vol, scales down before the worst, and re-levers as
    predicted vol normalizes. Also works in long calm stretches where the
    sleeve compounds at/above 1x.
  - Doesn't: episodes where factor variance decouples from market variance
    (regression beta ~ 0, prediction ~ unconditional mean — the management
    adds nothing); slow regime shifts the 36m regression is too slow to
    learn; and whipsaw vol regimes where monthly scaling trades in and out
    at the wrong times.

PAPER-UNIQUE ITEMS:
  - The conditioning regression (sleeve variance on lagged market variance)
    is our reconstruction of the paper's conditional-volatility mechanism.
    The paper's actual econometrics (conditional factor risk prices
    declining in market vol; conditional vs unconditional spanning tests)
    are not re-implemented — we implement the implementable portfolio rule
    the paper's conclusion motivates.
  - Cederburg et al. (2020) and Barroso & Detzel (2021) critiques are the
    reason this file exists: unconditional M&M scaling (see the repo's
    strategy_volmanaged.py) does not survive OOS/cost tests; the conditional
    version is the paper's proposed answer. Our build is monthly (lower
    turnover than daily M&M) but does not model transaction costs.

DRAWDOWN ANATOMY:
  - Episode: Feb-Mar 2020: volmanaged -22.56% peak-to-trough
    (2020-02-19 -> 2020-03-23) vs plain -34.98% — the full-period MaxDD
    for both modes. Conditional vol spiked as market variance exploded;
    the model scaled the sleeve to the 0.2 floor (~79% in BIL at the March
    month-end) through the crash and re-levered only as predicted vol
    decayed — dodging part of the crash but also part of the fastest
    rebound.
    Cause: V-shaped crash/rebound (whipsaw)
    Mechanism: vol prediction is backward-looking; the scale-down lags the
    crash by days and the scale-up lags the bottom by weeks.
    Lesson: conditional vol management truncates both tails — smaller
    drawdowns at the cost of rebound participation.
    [observed in validation (volmanaged, Oct 2026 smoke test)]
  - Episode: 2022: volmanaged -5.75% (-10.67% maxDD) vs plain -14.89%
    (-24.06% maxDD) for 2022-01-01 -> 2022-12-31. Persistent elevated
    market vol kept predicted sleeve vol high and exposure ~0.4 through a
    grinding bond/equity bear.
    Cause: grinding bear
    Mechanism: scaling helps only to the extent sleeve variance tracks
    market variance; a slow bleed with moderate vol keeps exposure near
    1x and the sleeve participates.
    Lesson: vol management is crash insurance, not bear-market insurance.
    [observed in validation (volmanaged, Oct 2026 smoke test)]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT updated by this build —
    per task instruction; add a row when the map is next edited)
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: run `python3 strategy_volmanaged_multifactor.py`
    (downloads via yfinance, prints per-mode CAGR/Sharpe/MaxDD)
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

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "MTUM", "QUAL", "SPY", "VTV"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

try:
    from utils_plotting import plot_standard_dashboard
except ImportError:  # pragma: no cover
    plot_standard_dashboard = None


# =============================================================================
# Mode registry
# =============================================================================

# Conditional vol-management parameters (documented practitioner choices).
VOL_TARGET = 0.10  # annualized vol target for the managed sleeve
SCALE_MIN, SCALE_MAX = 0.2, 1.5  # leverage clip (paper is unconstrained)
COND_WINDOW_MONTHS = 36  # trailing months for the conditioning regression

VOLMANAGED_MF_MODE_REGISTRY = {
    "volmanaged": {
        # Oct 2026: "value" was IVE in the original spec; IVE is not in
        # data/taa_prices.csv, so we use VTV (Vanguard Value, corr >0.99).
        "tickers": {"value": "VTV", "momentum": "MTUM", "quality": "QUAL", "market": "SPY", "cash": "BIL"},
        "label": "Conditional Vol-Managed Multifactor (DeMiguel et al. 2024)",
        "managed": True,
        "vol_target": VOL_TARGET,
    },
    "multifactor_plain": {
        "tickers": {"value": "VTV", "momentum": "MTUM", "quality": "QUAL", "market": "SPY", "cash": "BIL"},
        "label": "Multifactor (value/mom/quality) unmanaged baseline",
        "managed": False,
        "vol_target": VOL_TARGET,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ConditionalVolManaged": ["volmanaged", "multifactor_plain"]}

FACTOR_ETFS = ["VTV", "MTUM", "QUAL"]
UNIVERSE = ["VTV", "MTUM", "QUAL", "SPY", "BIL"]


class ConditionalVolManaged(Algo):
    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode: str, **kwargs):
        if mode not in VOLMANAGED_MF_MODE_REGISTRY:
            raise ValueError(f"Unknown ConditionalVolManaged mode: {mode}")
        cfg = VOLMANAGED_MF_MODE_REGISTRY[mode].copy()
        return cls(config=cfg, **cfg, **kwargs)

    def __init__(self, config=None, **kwargs):
        # 36m conditioning regression needs 37 months of data.
        # Plain mode uses the same warmup so both modes cover the same window.
        super().__init__(min_history_months=37)
        self.config = config if config is not None else {}
        tickers = self.config.get("tickers", {})
        self.factors = [tickers.get("value", "VTV"), tickers.get("momentum", "MTUM"), tickers.get("quality", "QUAL")]
        self.mkt = tickers.get("market", "SPY")
        self.cash = tickers.get("cash", "BIL")
        self.universe = self.factors + [self.mkt, self.cash]
        self.managed = bool(kwargs.get("managed", True))
        self.vol_target = float(kwargs.get("vol_target", VOL_TARGET))
        self.label = kwargs.get("label", "ConditionalVolManaged")

    def init_weights(self):
        """Required by Algo base class (unused — run() is overridden)."""
        return None

    @staticmethod
    def _monthly_realized_var(daily_rets: pd.Series) -> pd.Series:
        """Annualized realized variance per calendar month from daily returns."""
        return daily_rets.groupby(pd.Grouper(freq="ME")).apply(lambda g: g.var(ddof=1) * 252)

    def _conditional_scale(self, sleeve_var: pd.Series, mkt_var: pd.Series) -> float:
        """Predict next-month sleeve variance conditional on market variance.

        OLS of sleeve realized variance on lagged (1m) market realized
        variance over the trailing COND_WINDOW_MONTHS; prediction uses the
        latest market variance. Returns the vol-targeting scale factor.
        """
        w = COND_WINDOW_MONTHS
        y = sleeve_var.iloc[-w:]
        # x: market variance lagged one month relative to each y month
        x = mkt_var.shift(1).reindex(y.index)
        df = pd.DataFrame({"y": y, "x": x}).dropna()
        if len(df) < w // 2:
            return 1.0
        X = np.column_stack([np.ones(len(df)), df["x"].values])
        beta, resid, _, _ = np.linalg.lstsq(X, df["y"].values, rcond=None)
        alpha, slope = beta[0], max(beta[1], 0.0)  # floor: vol can't be anti-market here
        x_now = mkt_var.iloc[-1]
        pred_var = alpha + slope * x_now
        pred_var = max(pred_var, 1e-6)
        scale = self.vol_target / np.sqrt(pred_var)
        return float(np.clip(scale, SCALE_MIN, SCALE_MAX))

    def run(self, S: pd.DataFrame) -> AlgoResult:
        S = S.reindex(columns=self.universe).sort_index().ffill()
        valid_start = S.dropna(how="any").index.min()
        if pd.isna(valid_start):
            raise ValueError("No overlapping history for all required tickers")
        S = S.loc[valid_start:]

        # True last trading day of each calendar month (every month gets a
        # signal — NOT the calendar-month-end ∩ trading-day intersection,
        # which silently skips ~30% of months when month-end falls on a
        # weekend/holiday).
        monthly_dates = pd.DatetimeIndex(month_end(S.index.to_series(), "max").values)
        daily_rets = S.pct_change()

        # Equal-weight multifactor sleeve daily returns (for realized var).
        sleeve_daily = daily_rets[self.factors].mean(axis=1)
        # groupby("ME") bins are calendar months 1:1 with monthly_dates.
        sleeve_var_m = self._monthly_realized_var(sleeve_daily)
        mkt_var_m = self._monthly_realized_var(daily_rets[self.mkt])
        assert len(sleeve_var_m) == len(monthly_dates), "month-bin mismatch"
        sleeve_var_m.index = monthly_dates
        mkt_var_m.index = monthly_dates

        B_monthly = pd.DataFrame(0.0, index=monthly_dates, columns=self.universe)
        for t in monthly_dates:
            sv = sleeve_var_m.loc[:t]
            mv = mkt_var_m.loc[:t]
            if len(sv) < COND_WINDOW_MONTHS + 1:
                continue
            if self.managed:
                scale = self._conditional_scale(sv, mv)
            else:
                scale = 1.0
            # Pandas 3 (Nov 18, 2026): `B_monthly.loc[t]` returns a copy under
            # Copy-on-Write, so writing into the extracted row silently lost
            # the weights (B_monthly stayed all zeros, both modes read 0.0%).
            # Assign directly into the frame with .loc instead.
            B_monthly.loc[t, self.factors] = scale / len(self.factors)
            B_monthly.loc[t, self.cash] = max(0.0, 1.0 - scale)  # remainder in BIL; scale>1 = leverage

        # Daily: buy-and-hold between month-end rebalances (forward-fill).
        X_daily = S.pct_change().add(1.0).fillna(1.0)
        B_daily = B_monthly.reindex(S.index).ffill().fillna(0.0)
        return AlgoResult(X_daily, B_daily)


# =============================================================================
# Smoke test / validation
# =============================================================================

from taa_common.metrics import compute_perf_summary


def main():
    import yfinance as yf

    print(f"Downloading data for {len(UNIVERSE)} tickers...")
    prices = yf.download(sorted(UNIVERSE), start="2000-01-01", auto_adjust=True, progress=False)["Close"].ffill()
    benchmark = prices["SPY"]

    for mode in VOLMANAGED_MF_MODE_REGISTRY:
        print(f"\n{'=' * 60}")
        print(f"Running {mode}: {VOLMANAGED_MF_MODE_REGISTRY[mode]['label']}")
        print(f"{'=' * 60}")
        strat = ConditionalVolManaged.from_registry(mode)
        res = strat.run(prices)
        daily_rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        # Trim the pre-signal uninvested tail so the window starts at the
        # first active allocation (flat zero-weight days would dilute CAGR).
        active = res.B.abs().sum(axis=1)
        first_active = active[active > 1e-9].index.min()
        if pd.notna(first_active):
            daily_rets = daily_rets.loc[first_active:]
        equity = (1 + daily_rets).cumprod()
        cagr, max_dd, vol, sharpe = compute_perf_summary(equity, daily_rets)
        print(f"Period:       {equity.index[0].date()} -> {equity.index[-1].date()}")
        print(f"CAGR:         {cagr:8.2%}")
        print(f"Max Drawdown: {max_dd:8.2%}")
        print(f"Sharpe:       {sharpe:8.2f}")
        if plot_standard_dashboard is not None:
            bench = benchmark.reindex(equity.index).ffill()
            bench = bench / bench.iloc[0]
            plot_standard_dashboard(equity, bench, daily_rets, res.B, strat.label)


if __name__ == "__main__":
    main()
