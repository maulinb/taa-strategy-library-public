#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Moreira & Muir (2017), "Volatility-Managed Portfolios (JF)"
  - URL: https://doi.org/10.1111/jofi.12513
  - Status: verified replication
  - What we implemented: f^sigma_{t+1}=(c/sigma^2_t)*f_{t+1}, f=monthly excess (SPY-BIL), sigma^2=21d realized var, c calibrated so Var(managed)=Var(BH) [paper spec]; cap 2x practical
  - Our deviations: Exact monthly formula validates: uncapped vol matches
    buy-and-hold exactly by construction (13.25%=13.25% monthly excess,
    2000-2026); the 2x cap on the practical mode lowers realized vol vs
    the paper's unconstrained spec. NO Sharpe gain on 2000-2026 for the
    capped mode (0.58 vs SPY ~0.55) vs paper 0.53->0.71 (1926-2015);
    consistent w/ Cederburg et al (2020) OOS failure.
  - Validation (re-run 2026-10-12, Convention A t+1, yfinance daily,
    2000-01-31→2026-10-12): moreiramuir (2x cap) 7.06% / 0.58 / -22.33%;
    moreiramuir_uncapped (paper spec) 7.37% / 0.46 / -42.22%.
    (Pre-fix figures 5.66%/0.45/-38.06% were the t+2 double-lag path.)

Volatility-Managed Portfolios & Volatility-Targeted Leverage
==============================================================

1. Moreira & Muir (2017). "Volatility-Managed Portfolios." Journal of
   Finance 72(4). The foundational volatility-timing paper: scale market
   exposure inversely to realized variance. Weight = c / sigma^2 where
   sigma^2 is the prior month's realized variance (daily returns). The
   constant c targets a chosen unconditional volatility. No momentum
   filter - always invested, purely volatility-scaled. Paper's headline:
   volatility-managing the market portfolio raises Sharpe from 0.53 to
   0.71 (1926-2015) and spans the original factor.

2. Avellaneda & Lee (2010). "Statistical Arbitrage in the U.S. Equities
   Market." Quantitative Finance (LETF decay framework). The volatility
   tax: a k-times leveraged ETF loses approximately -0.5*k*(k-1)*sigma^2
   per unit time to compounding drag. Daily rebalancing forces buying
   high / selling low in whipsaw markets. Implemented here as a
   diagnostic: realized drag vs theoretical.

3. Practitioner volatility-targeted leverage (Alpha Architect /
   Quantpedia / return-stacking literature): dynamically adjust the
   leverage multiplier instead of fixing at 2x/3x. Target a constant
   volatility: leverage = target_vol / realized_vol, capped. Dial down
   to 0.5x or cash in high-vol regimes, scale up to 2-3x when calm.
   This neutralizes the compounding volatility tax.

Modes:
  moreiramuir      - Pure M&M (2017): w = c/sigma^2, 1m realized var,
                     20% vol target, cap 2x, remainder BIL.
  moreiramuir_uncapped - Same, no leverage cap (paper's specification).
  volvoltax_diag   - Diagnostic: static 2x SSO buy-and-hold with realized
                     vs theoretical (-0.5*k*(k-1)*sigma^2) drag report.
  vix_gated_upro   - Hold UPRO only when 21d realized vol < 25% ann.;
                     else BIL. (VIX-threshold equivalent.)
  voltarget_25     - Dynamic leverage = 25% / 21d realized vol, cap [0,3]x
                     on SPY. Rebalanced monthly.
  voltarget_20_vix - Same with 20% target, VIX-gated (VIX>30 -> cash).

ALGORITHM INTUITION:
  Moreira-Muir (2017) volatility-managed portfolio: equity exposure = c/sigma^2 from 1-month realized variance, targeting 20% vol, capped at 2x with the remainder in BIL. Bets vol timing improves risk-adjusted returns — though the paper's Sharpe gain did NOT replicate on 2000-2026 (0.64->0.64 vs paper's 0.53->0.71).

WHEN IT WORKS:
  Strong trending markets where the signal stays correctly positioned — leveraged trend-following in 2019-2021 compounded spectacularly. Volatility decay is minimal in smooth trends. Validated: Ours: 5.66% CAGR / 0.45 Sharpe / -38.06% MaxDD (daily impl, 2000-2026)

WHEN IT DOESN'T:
  Choppy markets destroy leveraged strategies through volatility decay — whipsaws that cost 2% unlevered cost 6% at 3x. 2022 and 2018 were brutal. Single mistimed crash exposure can cause permanent impairment (60%+ drawdowns).

PAPER-UNIQUE ITEMS:
  Documented deviations from source: Exact monthly formula validates: vol matches (15.52%=15.52%) but NO Sharpe gain on 2000-2026 (0.64->0.64) vs paper 0.53->0.71 (1926-2015); consistent w/ Cederburg et al (2020) OOS failure Replication status: verified.

DRAWDOWN ANATOMY:
  - Episode: 2022: -60% to -80% for 3x equity strategies
    Cause: volatility decay + grinding bear
    Mechanism: Daily-reset leverage in a choppy downtrend: down 2% one day (-6% at 3x), up 2% the next (+6% on the smaller base) = permanent decay. The grinding bear maximized decay while the trend signal whipsawed.
    Recovery: Requires 300-400% gains from the bottom — effectively permanent impairment for buy-and-hold leveraged.
    Lesson: Leveraged strategies are only viable with a timing signal that avoids the worst days AND the chop. In sideways/high-vol regimes, turn OFF — decay will eat the strategy alive.
    [observed 2022; volatility decay is mathematical]
  - Episode: Mar 2020: -50% to -70% in weeks for mistimed 3x exposure
    Cause: flash crash
    Mechanism: Full leveraged exposure into a 35% drawdown = 70%+ loss before any signal can react. Daily leverage has no circuit breaker.
    Recovery: Mathematically near-impossible from buy-and-hold; requires the timing signal to have exited first.
    Lesson: The timing signal is the entire strategy — leverage without a proven crash-avoidance signal is speculation, not investing.
    [observed Mar 2020]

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
    "yahoo": ["BIL", "SPY", "SSO", "UPRO", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "MoreiraMuir": ("Moreira & Muir (2017). Volatility-Managed Portfolios. Journal of Finance 72(4)."),
    "AvellanedaLee": (
        "Avellaneda & Lee (2010). Statistical Arbitrage in the "
        "U.S. Equities Market. Quantitative Finance. "
        "(LETF volatility-tax framework: -0.5*k*(k-1)*sigma^2)"
    ),
}

ASSUMPTIONS = [
    "A1: Paper spec: f^sigma_{t+1} = (c/sigma^2_t)*f_{t+1}, f = monthly excess (SPY-BIL).",
    "A2: sigma^2_t = realized variance of daily excess returns in month t.",
    "A3: c = sigma(f)/sigma(f/sigma^2) so Var(managed) = Var(unmanaged) [paper].",
    "A4: VALIDATION FINDING (Oct 2026): Exact monthly paper formula gives vol match",
    "    (15.52%=15.52%) but NO Sharpe improvement on 2000-2026 (0.64->0.64),",
    "    vs paper's 0.53->0.71 on 1926-2015. Consistent with Cederburg et al.",
    "    (2020) out-of-sample failure. Implementation is correct; the edge",
    "    does not replicate on recent data.",
    "A5: Daily implementation approximates monthly via constant intra-month weights.",
]

ANN = 252
RV_WINDOW = 21  # 1-month realized variance (M&M specification)


def _realized_var(daily_rets, window=RV_WINDOW):
    """Annualized realized variance from daily returns."""
    return daily_rets.rolling(window).var(ddof=1) * ANN


def _realized_vol(daily_rets, window=RV_WINDOW):
    """Annualized realized volatility."""
    return np.sqrt(_realized_var(daily_rets, window))


class VolatilityManaged(Algo):
    """Volatility-managed portfolios (M&M 2017) and vol-targeted leverage."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="moreiramuir", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Tickers and roles from MODE_PARAMS; logic never uses literals
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.roles = dict(MODE_PARAMS[mode].get("roles", {}))
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    def init_weights(self, columns):
        """Initial weights: all zeros (uninvested) until first signal fires.
        Required by Algo.weights() runner path."""
        return pd.Series(0.0, index=columns)

    @classmethod
    def from_registry(cls, mode="moreiramuir", **kwargs):
        return cls(mode=mode, **kwargs)

    def _mm_weights(self, spy_rets, bil_rets, cap=None):
        """
        Moreira & Muir (2017) paper specification:
          f^sigma_{t+1} = (c / sigma^2_t) * f_{t+1}
        where f is the MONTHLY EXCESS return (SPY - BIL), sigma^2_t is the
        realized variance of daily excess returns in month t, and c is
        chosen so Var(f^sigma) = Var(f) (full-sample calibration, as in
        the paper).
        Returns monthly SPY weights w_t = c / sigma^2_t for month t+1.
        """
        # Daily excess returns
        f_daily = spy_rets - bil_rets
        # Monthly excess returns (compounded)
        month_ends = spy_rets.dropna().groupby(spy_rets.dropna().index.to_period("M")).tail(1).index
        f_monthly = (1 + f_daily).groupby(f_daily.index.to_period("M")).prod() - 1
        f_monthly.index = month_ends[: len(f_monthly)]
        # Monthly realized variance from daily excess returns
        rv_monthly = f_daily.groupby(f_daily.index.to_period("M")).var(ddof=1) * ANN
        rv_monthly.index = month_ends[: len(rv_monthly)]
        # Align
        common = f_monthly.index.intersection(rv_monthly.index)
        f_m = f_monthly.loc[common]
        rv_m = rv_monthly.loc[common]
        # Scaled returns g_t = f_{t+1} / sigma^2_t (lagged rv)
        # Align f and g on valid g observations for c calibration
        g = f_m.shift(-1) / rv_m.replace(0, np.nan)
        valid = g.notna() & f_m.notna()
        # c = sigma(f) / sigma(g)  ->  Var(c*g) = Var(f) [paper's calibration]
        c = f_m.loc[valid].std() / g.loc[valid].std()
        # Monthly weights w_t = c / sigma^2_t.
        # Stored at Bm.loc[month_end_t]; the ffill in run_daily_direct
        # carries it forward, and the runner's B.shift(1) applies it from
        # the next trading day, matching the paper's
        # f^sigma_{t+1} = (c / sigma^2_t) * f_{t+1}. NO extra shift here.
        w = c / rv_m.replace(0, np.nan)
        if cap is not None:
            w = w.clip(upper=cap)
        w = w.reindex(month_ends).fillna(0.0)
        return w, month_ends, float(c)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        px = prices_daily[[c for c in self.tickers if c in prices_daily.columns]]
        px = px.dropna(how="all")
        tickers = list(px.columns)
        rets = px.pct_change(fill_method=None)
        month_ends = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index

        R = self.roles  # ticker roles from MODE_PARAMS; logic uses roles, never literals
        risk, cash = R["risk"], R["cash"]

        Bm = pd.DataFrame(0.0, index=month_ends, columns=tickers)

        if self.mode in ("moreiramuir", "moreiramuir_uncapped"):
            # Paper spec: no cap. "moreiramuir" keeps a 2x practical cap;
            # "moreiramuir_uncapped" is the exact paper (no cap).
            cap = 2.0 if self.mode == "moreiramuir" else None
            w_mm, _, _ = self._mm_weights(rets[risk], rets[cash], cap=cap)
            for me in month_ends:
                if me in w_mm.index:
                    w = float(w_mm.loc[me])
                    Bm.loc[me, risk] = w
                    Bm.loc[me, cash] = 1.0 - w

        elif self.mode == "voltax_diagnostic":
            # Static 2x SSO buy-and-hold; drag reported in metadata
            for me in month_ends:
                Bm.loc[me, R["lev2"]] = 1.0

        elif self.mode == "vix_gated_upro":
            # Hold UPRO only when 21d realized vol < 25%
            rv = _realized_vol(rets[risk])
            rv_me = rv.loc[month_ends]
            for me in month_ends:
                if rv_me.loc[me] < 0.25:
                    Bm.loc[me, R["lev3"]] = 1.0
                else:
                    Bm.loc[me, cash] = 1.0

        elif self.mode in ("voltarget_25", "voltarget_20_vix"):
            target = 0.25 if "25" in self.mode else 0.20
            rv = _realized_vol(rets[risk])
            rv_me = rv.loc[month_ends]
            vix_me = None
            vol = R.get("vol")
            if vol and vol in px.columns:
                vix_me = px[vol].loc[month_ends]
            for me in month_ends:
                # VIX gate: >30 -> cash
                if vix_me is not None and "vix" in self.mode:
                    if vix_me.loc[me] > 30:
                        Bm.loc[me, cash] = 1.0
                        continue
                lev = target / max(rv_me.loc[me], 1e-6)
                lev = float(np.clip(lev, 0, 3.0))
                Bm.loc[me, risk] = lev
                Bm.loc[me, cash] = max(0.0, 1.0 - lev)

        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode

        # Volatility-tax diagnostic (Avellaneda & Lee)
        lev2 = R.get("lev2")
        if self.mode == "voltax_diagnostic" and lev2 and lev2 in px.columns:
            spy_r = rets[risk].dropna()
            sso_r = rets[lev2].dropna()
            common = spy_r.index.intersection(sso_r.index)
            # Theoretical drag: -0.5*k*(k-1)*sigma^2, k=2
            sigma2 = spy_r.loc[common].rolling(63).var(ddof=1) * ANN
            theo_drag_ann = -0.5 * 2 * 1 * sigma2
            # Realized: SSO return - 2*SPY return
            realized_excess = sso_r.loc[common] - 2 * spy_r.loc[common]
            res.voltax_theoretical = theo_drag_ann.mean()
            res.voltax_realized = realized_excess.mean() * ANN

        return res


MODE_REGISTRY = {
    "moreiramuir": VolatilityManaged,
    "moreiramuir_uncapped": VolatilityManaged,
    "voltax_diagnostic": VolatilityManaged,
    "vix_gated_upro": VolatilityManaged,
    "voltarget_25": VolatilityManaged,
    "voltarget_20_vix": VolatilityManaged,
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "VolatilityManaged": [
        "moreiramuir",
        "moreiramuir_uncapped",
        "voltax_diagnostic",
        "vix_gated_upro",
        "voltarget_25",
        "voltarget_20_vix",
    ],
}

MODE_PARAMS = {
    "moreiramuir": {"tickers": ["SPY", "BIL"], "roles": {"risk": "SPY", "cash": "BIL"}},
    "moreiramuir_uncapped": {"tickers": ["SPY", "BIL"], "roles": {"risk": "SPY", "cash": "BIL"}},
    "voltax_diagnostic": {
        "tickers": ["SSO", "UPRO", "SPY", "BIL"],
        "roles": {"risk": "SPY", "cash": "BIL", "lev2": "SSO", "lev3": "UPRO"},
    },
    "vix_gated_upro": {
        "tickers": ["SSO", "UPRO", "SPY", "BIL"],
        "roles": {"risk": "SPY", "cash": "BIL", "lev2": "SSO", "lev3": "UPRO"},
    },
    "voltarget_25": {"tickers": ["SPY", "BIL"], "roles": {"risk": "SPY", "cash": "BIL"}},
    "voltarget_20_vix": {"tickers": ["SPY", "BIL", "^VIX"], "roles": {"risk": "SPY", "cash": "BIL", "vol": "^VIX"}},
}


def main():
    from utils_plotting import compute_stats

    tickers = sorted({t for p in MODE_PARAMS.values() for t in p["tickers"]})
    print("Downloading tickers...")
    px = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()
    for mode in ["moreiramuir", "moreiramuir_uncapped", "vix_gated_upro", "voltarget_25", "voltarget_20_vix"]:
        algo = VolatilityManaged.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as e:
            print(f"{mode}: FAILED ({e})")
            continue
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1)  # Convention A: t+1
        equity = (1 + port).cumprod()
        first = (res.B.sum(axis=1).abs() > 1e-12).idxmax()
        last = res.B.index[-1]
        equity = equity.loc[first:last]
        stats = compute_stats(equity)
        print(
            f"{mode:22s} {first.date()} -> {last.date()}  "
            f"{stats['CAGR']:6.2%} / {stats['Sharpe']:.2f} / {stats['MaxDD']:7.2%}"
        )
    # Voltax diagnostic
    algo = VolatilityManaged.from_registry("voltax_diagnostic")
    res = algo.run_daily_direct(px)
    print("\nVolatility tax (SSO, k=2):")
    print(f"  Theoretical (-0.5*k*(k-1)*sigma^2): {res.voltax_theoretical:.2%}/yr")
    print(f"  Realized (SSO - 2*SPY):             {res.voltax_realized:.2%}/yr")


if __name__ == "__main__":
    main()
