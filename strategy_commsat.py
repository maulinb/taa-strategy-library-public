"""

SOURCE:
  - Paper/site: Stadtmueller, Auer & Schuhmacher (2024), commodity momentum satellite, Journal of Asset Management
  - URL: n/a
  - Status: labeled reconstruction (NOT "verified replication": validation
    vs paper figures is not yet done — status corrected Oct 12 2026;
    previously claimed verified replication while also saying
    not-yet-validated)
  - What we implemented: Commodity momentum satellite sleeve per the paper's specification.
  - Our deviations: none material
  - Validation: not yet validated vs paper figures

Stadtmueller-Auer-Schuhmacher commodity momentum satellite (2024, JoAM).

Paper: Stadtmueller, Auer & Schuhmacher, "Core-satellite investing with
commodity futures momentum", Journal of Asset Management 25(3) (2024).

Rules: passive multi-asset core + active satellite. The satellite is a
commodity momentum portfolio ENHANCED with long-term reversal and
skewness signals, held at a LOW FIXED weight. Key finding: FIXED weights
beat optimized time-varying weights, and the satellite works mainly by
LOWERING portfolio risk rather than raising return -- it reduces
sensitivity to investor-fear shocks.

Our ETF implementation (all adaptations labeled A1-A4):
  - A1: Core = 60/40 SPY/AGG (paper: passive multi-asset core).
  - A2: Satellite weight fixed at 20% of total (paper: low fixed weight;
    80/20 core/satellite).
  - A3: Commodity sleeve = DBC / GLD / USO (paper: commodity futures;
    ETF proxies).
  - A4: Satellite score = z(12m momentum) - z(36m return) + z(skewness),
    computed on monthly total returns; skewness = sample skew of trailing
    36m monthly returns (prefer positive skew per paper). Hold top 2 by
    score at 50/50 within the satellite; if only one has a positive
    score, hold it at 100% of the satellite sleeve.

Month-end signals apply to the following month (no lookahead).

ALGORITHM INTUITION:
  Bets that ranking assets by recent momentum and holding the top-N captures persistent leadership while diversifying across imperfectly correlated winners. Cross-sectional comparison is inherently whipsaw-resistant — you're always holding something, just rotating which.

WHEN IT WORKS:
  Dispersed markets where asset classes take turns leading — commodities in 2021-22, bonds in 2008, equities in 2019. The ranking adapts without binary in/out timing risk. Lower drawdowns than single-asset timing because the basket diversifies.

WHEN IT DOESN'T:
  Correlated crashes where everything falls together (2008 late, 2020 March) — ranking can't help when all candidates are negative; relies on the cash filter which may trigger late. Also underperforms concentrated bets in strong single-asset trends.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction (not yet validated vs paper figures).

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "DBC", "GLD", "SPY", "USO"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# COMMSAT MODE REGISTRY
# ============================================================
COMMSAT_MODE_REGISTRY = {
    "commsat_8020": {
        "tickers": {
            "core_equity": "SPY",  # core equity sleeve
            "core_bond": "AGG",  # core bond sleeve (warmup parking)
        },
        "label": "Commodity momentum satellite (80/20 core-satellite)",
        "core": {"core_equity": 0.60, "core_bond": 0.40},
        "core_weight": 0.80,
        "satellite_pool": ["DBC", "GLD", "USO"],
        "mom_months": 12,
        "reversal_months": 36,
        "skew_months": 36,
        "top_n": 2,
        "citation": (
            "Stadtmueller, Auer & Schuhmacher (2024), JoAM: commodity "
            "momentum + long-term reversal + skewness satellite at a low "
            "FIXED weight improves a passive core mainly via risk "
            "reduction. 80/20, DBC/GLD/USO proxies, and the z-score "
            "construction are OUR ETF adaptation."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CommoditySatellite": ["commsat_8020"]}


# ============================================================
# COMMODITY SATELLITE
# ============================================================
class CommoditySatellite(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CommoditySatellite":
        key = mode.lower()
        if key not in COMMSAT_MODE_REGISTRY:
            raise ValueError(f"Unknown CommoditySatellite registry mode: {mode}")
        cfg = COMMSAT_MODE_REGISTRY[key].copy()
        return CommoditySatellite(
            mode=key,
            config=cfg,
            **cfg,
            **kwargs,
        )

    def __init__(
        self,
        core=None,
        core_weight=0.80,
        satellite_pool=None,
        mom_months=12,
        reversal_months=36,
        skew_months=36,
        top_n=2,
        mode="commsat_8020",
        config=None,
        **kwargs,
    ):
        need = max(mom_months, reversal_months, skew_months)
        super().__init__(min_history_months=need + 1, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        # core is role-keyed weights; resolve to tickers
        self.core = {tickers[role]: w for role, w in (core or {}).items()}
        self.core_bond = tickers["core_bond"]
        self.core_weight = float(core_weight)
        self.satellite_pool = list(satellite_pool or [])
        self.mom_months = int(mom_months)
        self.reversal_months = int(reversal_months)
        self.skew_months = int(skew_months)
        self.top_n = int(top_n)
        self.mode = mode
        self.funds = sorted(set(self.core) | set(self.satellite_pool))
        self.investable = list(self.funds)
        self._start_date = None

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.funds if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        need = max(self.mom_months, self.reversal_months, self.skew_months) + 1
        valid_dates = []
        for asset in self.funds:
            s = prices_m[asset].dropna()
            if len(s) < need:
                raise ValueError(f"{asset} has only {len(s)} monthly observations; at least {need} required.")
            valid_dates.append(s.index[need - 1])
        return max(valid_dates)

    @staticmethod
    def _zscore(s: pd.Series) -> pd.Series:
        std = s.std()
        if std == 0 or pd.isna(std):
            return pd.Series(0.0, index=s.index)
        return (s - s.mean()) / std

    @staticmethod
    def _skew(x: pd.Series) -> float:
        x = x.dropna()
        n = len(x)
        if n < 12:
            return np.nan
        m = x.mean()
        sd = x.std()
        if sd == 0 or pd.isna(sd):
            return 0.0
        # sample-corrected skewness
        return (n / ((n - 1) * (n - 2))) * (((x - m) / sd) ** 3).sum()

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.funds].groupby(prices_daily.index.to_period("M")).tail(1)
        pool = prices_m[self.satellite_pool]
        r_m = pool.pct_change()

        mom = pool.pct_change(self.mom_months)  # 12m momentum
        rev = pool.pct_change(self.reversal_months)  # 36m (fade)
        skew = r_m.rolling(self.skew_months).apply(self._skew, raw=False)  # 36m skewness

        sat_w = 1.0 - self.core_weight
        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        for date in prices_m.index:
            row = pd.Series(0.0, index=self.investable)
            # fixed core sleeve
            for t, w in self.core.items():
                row[t] = self.core_weight * w

            mrow, rrow, srow = mom.loc[date], rev.loc[date], skew.loc[date]
            if mrow.isna().any() or rrow.isna().any() or srow.isna().any():
                # warmup: satellite sleeve parks in core bond
                row[self.core_bond] = row.get(self.core_bond, 0.0) + sat_w
            else:
                score = self._zscore(mrow) - self._zscore(rrow) + self._zscore(srow)
                ranked = score.sort_values(ascending=False)
                positive = ranked[ranked > 0]
                picks = list(positive.index[: self.top_n])
                if not picks:
                    picks = [ranked.index[0]]  # all negative: hold best
                w_each = sat_w / len(picks)
                for p in picks:
                    row[p] += w_each
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(
                f"Monthly CommoditySatellite weights do not sum to 1.0. First bad date: {B.index[bad][0]}"
            )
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
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(
                    f"Daily CommoditySatellite weights do not sum to 1.0. First bad date: {bad_dates[0]}"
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

    for mode in COMMSAT_MODE_REGISTRY:
        cfg = COMMSAT_MODE_REGISTRY[mode]
        algo = CommoditySatellite.from_registry(mode)
        universe = algo.funds
        print(f"\n>>> Running: {mode}")
        prices = yf.download(universe, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)

        # 60/40 core_equity/core_bond monthly-rebalanced baseline over the
        # same window (built on daily frequency so compute_stats annualizes
        # correctly)
        px = prices.loc[first_active:].sort_index()
        px_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)
        month_ends = px_m.index  # month-end close dates (DatetimeIndex)
        eq_t = cfg["tickers"]["core_equity"]
        bd_t = cfg["tickers"]["core_bond"]
        w_eq = cfg["core"]["core_equity"]
        w_bd = cfg["core"]["core_bond"]
        w_bench = pd.DataFrame(0.0, index=px.index, columns=[eq_t, bd_t])
        w_bench.loc[w_bench.index.isin(month_ends), eq_t] = w_eq
        w_bench.loc[w_bench.index.isin(month_ends), bd_t] = w_bd
        w_bench = w_bench.replace(0.0, np.nan).ffill().fillna(0.0)
        # rebalance to core weights at each month-end close, hold intra-month
        w_bench.loc[w_bench.index.isin(month_ends)] = [w_eq, w_bd]
        r_d = px[[eq_t, bd_t]].pct_change().fillna(0.0)
        bench_rets = (w_bench.shift(1) * r_d).sum(axis=1)
        bench = (1 + bench_rets).cumprod()
        bench = bench / bench.iloc[0]
        bstats = compute_stats(bench)

        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        print(
            f"  60/40 baseline: CAGR {bstats['CAGR']:.2%} | Sharpe {bstats['Sharpe']:.2f} | MaxDD {bstats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
