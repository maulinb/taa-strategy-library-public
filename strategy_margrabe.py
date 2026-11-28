#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Ardia, Boudt, Hartmann & Nguyen (2022), "Margrabe Best-of-Two
    Dynamic Allocation," International Review of Financial Analysis,
    vol. 81.
  - URL: https://ideas.repec.org/a/eee/finana/v81y2022ics105752191830190x.html
  - Status: labeled reconstruction (the paper's exact calibration
    choices for vol/correlation windows are not fully specified; ours
    are documented below as OUR SPEC).
  - What we implemented: a two-asset dynamic allocation that replicates
    the Margrabe (1978) European option to exchange one asset for the
    other at year-end. Each year-end the pair resets to 50/50; intra-year,
    at each month-end, the weight on the risky asset is set to N(d1) --
    the Margrabe exchange-option delta -- where d1 uses the relative
    performance since the yearly anchor, 60-day rolling volatilities and
    correlation, and time remaining to year-end. No options are traded;
    the formula is a closed-form replication rule.
  - Our deviations: vol/correlation estimation windows (60 trading days)
    and the tau floor (0.02) are OUR SPEC. The paper evaluates
    bond-equity, real-estate-equity, and world-vs-EM pairs; our modes
    cover SPY/TLT, SPY/AGG, and VNQ/SPY.
  - Validation: not yet validated vs the paper's published figures.
  - _ext modes (Nov 25, 2026; low-drawdown audit §3): margrabe_spy_tlt_ext,
    margrabe_spy_agg_ext — same rules; TLT leg chain-linked from VUSTX
    and AGG leg from VBMFX, both at the ETFs' first valid date 2002-07-30
    (TLT) / 2003-09-29 (AGG) (SPLICE, same index: VUSTX tracks the 20y+
    Treasury index behind TLT; VBMFX tracks the Bloomberg US Aggregate
    behind AGG). Measured overlap costs (audit §3.2): VUSTX vs TLT
    +0.06pp/yr, VBMFX vs AGG −0.01pp/yr. The VNQ panel artifact (never
    held by either mode) is dropped by the _ext panel scoping. Earliest
    start 1994-03-25 (first Dec 1993 anchor + 82 trading days). Trial
    (Nov 25, 2026): overlap window reproduces the original to the digit
    for both modes; full windows 1994-03-25→2026-11-23 (CAGR/Sharpe/
    MaxDD-d/MaxDD-m): margrabe_spy_tlt_ext 10.27%/0.90/−27.74%/−26.78%;
    margrabe_spy_agg_ext 9.87%/0.93/−21.38%/−19.46%.

ALGORITHM INTUITION:
  The bet: you can have most of the upside of the risky asset and most
  of the downside protection of the safe asset -- the classic "best of
  two" payoff -- without paying an option premium, by dynamically
  replicating the exchange option. When the risky asset pulls ahead,
  the replicating delta N(d1) rises and the portfolio leans into the
  winner; when it lags, delta falls and the portfolio shelters in the
  safe asset. Time decay does the rest: as year-end approaches, the
  position converges to whichever asset actually won the year, then
  resets to 50/50 for a fresh start. It is trend-following with an
  option-theoretic position sizer: the tilt is proportional to how far
  ahead the winner is, scaled by how noisy the race is (high vol or
  high correlation -> smaller tilt).

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works: years with a clear winner -- sustained equity bull markets
    (rides SPY via rising delta) or flight-to-safety years (shelters in
    TLT/AGG as delta collapses). The 2022 pair is the textbook case:
    bonds and stocks both fell, but the dynamic underweight of the
    bigger loser cushions the fall vs static 50/50.
  - Doesn't: choppy years where leadership flips monthly -- delta
    whipsaws and the strategy pays turnover without capturing a trend;
    years where both assets grind sideways (delta hovers near 0.5 and
    the strategy is just an expensive 50/50).

PAPER-UNIQUE ITEMS:
  - Option-replication weighting (Margrabe delta) vs the library's usual
    momentum ranks, moving-average gates, or vol-targeting. No other
    library strategy uses an exchange-option formula for weights.
  - Yearly 50/50 anchor with continuous intra-year drift: the reset
    cadence is annual, the adjustment cadence monthly -- most library
    strategies rebalance and re-anchor on the same schedule.
  - The tilt is a smooth function of relative performance, vol, and
    correlation -- not a binary regime switch. tau (time to year-end)
    explicitly enters the formula: identical relative performance
    produces a bigger tilt in January than in November.
  - OUR SPEC: 60-trading-day rolling vol/correlation; tau floored at
    0.02 (~5 trading days); N(d1) via erf (no scipy dependency).

DRAWDOWN ANATOMY (all observed from our backtest, local taa_prices):
  1. 2022 joint selloff (spy_tlt -27.7%, peak 2021-12-29 -> trough
     2022-10-14, recovered 2024-07-03): both legs fell; the delta was
     slow to collapse because elevated vol dampens d1 (high sigma ->
     smaller tilt), so the strategy held ~75% SPY into the trough.
     Mechanism: the formula needs realized relative performance to move
     delta; in a grinding joint decline it under-rotates. Lesson: the
     exchange option protects against DIVERGENT legs, not correlated
     drawdowns.
  2. GFC 2008 (spy_agg -20.7%, peak 2007-10-09 -> trough 2008-10-10,
     recovered 2009-08-03): textbook success -- as SPY collapsed vs
     AGG, delta fell to ~12% risky at the trough and the strategy
     sheltered in bonds, then re-risked into 2009. This is the payoff
     the paper describes.
  3. 2022 (spy_agg -21.2%, recovered 2024-02-07): same joint-selloff
     mechanism as (1), milder because AGG's shorter duration fell less
     than TLT. At the trough the strategy was 12% SPY -- correctly
     positioned, just in an asset pair with nowhere to hide.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (margrabe rows).
  - Full library run: data/final_summary_report.csv (Margrabe modes).
  - Validation (smoke, local taa_prices):
    margrabe_spy_tlt 9.94% / 0.98 / -27.73% vs static 50/50
      8.23% / 0.92 / -28.50% (dynamic wins on all three);
    margrabe_spy_agg 9.10% / 0.98 / -21.20% vs static 50/50
      7.33% / 0.84 / -28.68% (clear win);
    margrabe_vnq_spy 9.12% / 0.45 / -65.43% vs static 50/50
      9.62% / 0.49 / -62.09% (no edge -- high correlation between
      REITs and equities collapses the exchange-option value, exactly
      as the formula predicts: sigma^2 -> 0 as rho -> 1).
  - Run `python strategy_margrabe.py` for per-mode stats.

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  If a section would become wrong, mark it "needs review" rather than
  leaving stale claims.
"""

import math

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from taa_common.ext_splice import scope_like_runner, splice_and_scope

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "SPY", "TLT", "VBMFX", "VNQ", "VUSTX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# MARGRABE MODE REGISTRY
# ============================================================
MARGRABE_MODE_REGISTRY = {
    "margrabe_spy_tlt": {
        "label": "Margrabe Best-of-Two: SPY (risky) vs TLT (safe)",
        "tickers": {"risky": "SPY", "safe": "TLT"},
        "citation": (
            "Ardia et al. (2022), IRFA vol. 81: bond-equity pair; yearly "
            "50/50 anchor, intra-year Margrabe-delta tilt N(d1)."
        ),
    },
    "margrabe_spy_agg": {
        "label": "Margrabe Best-of-Two: SPY (risky) vs AGG (safe)",
        "tickers": {"risky": "SPY", "safe": "AGG"},
        "citation": ("Ardia et al. (2022), IRFA vol. 81: bond-equity pair with aggregate bonds as the safe leg."),
    },
    "margrabe_vnq_spy": {
        "label": "Margrabe Best-of-Two: VNQ (risky) vs SPY (safe)",
        "tickers": {"risky": "VNQ", "safe": "SPY"},
        "citation": ("Ardia et al. (2022), IRFA vol. 81: real-estate-equity pair."),
    },
}
MODE_REGISTRY = {k: MARGRABE_MODE_REGISTRY[k] for k in MARGRABE_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "MargrabeBestOfTwo": [
        "margrabe_spy_tlt",
        "margrabe_spy_agg",
        "margrabe_vnq_spy",
        "margrabe_spy_tlt_ext",
        "margrabe_spy_agg_ext",
    ]
}


# --- Low-drawdown extensions (Nov 25, 2026; audit §3) ---
# margrabe_spy_tlt_ext / margrabe_spy_agg_ext: same rules; the safe leg is
# chain-linked from VUSTX/VBMFX (SPLICE, same index). Overlap window
# reproduces the original to the digit. Earliest honest start 1994-03-25.
_MARGRABE_EXT_BASES = {
    "margrabe_spy_tlt_ext": ("margrabe_spy_tlt", {"TLT": "VUSTX"}),
    "margrabe_spy_agg_ext": ("margrabe_spy_agg", {"AGG": "VBMFX"}),
}
for _ext, (_base, _splice) in _MARGRABE_EXT_BASES.items():
    _cfg = dict(MARGRABE_MODE_REGISTRY[_base])
    _cfg["label"] = _cfg.get("label", _base) + f" [extended: {list(_splice)[0]}<-{list(_splice.values())[0]} splice]"
    _cfg["_ext_splice"] = dict(_splice)
    MARGRABE_MODE_REGISTRY[_ext] = _cfg
    MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _splice, _cfg, _MARGRABE_EXT_BASES


VOL_WINDOW_D = 60  # rolling window for vol/correlation (OUR SPEC)
TAU_FLOOR = 0.02  # ~5 trading days; avoids div-by-zero at year-end
ANN = 252.0


def _ncdf(x):
    """Standard normal CDF via erf (no scipy dependency)."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ============================================================
# MARGRABE BEST-OF-TWO
# ============================================================
class MargrabeBestOfTwo(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MargrabeBestOfTwo":
        key = mode.lower()
        if key not in MARGRABE_MODE_REGISTRY:
            raise ValueError(f"Unknown Margrabe registry mode: {mode}")
        cfg = MARGRABE_MODE_REGISTRY[key].copy()
        return MargrabeBestOfTwo(
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            mode=key,
            _ext_splice=cfg.get("_ext_splice"),
            **kwargs,
        )

    def __init__(self, tickers=None, mode="margrabe_spy_tlt", **kwargs):
        # _ext chain-link map (None for originals): {"real": "proxy"}.
        self._ext_splice_map = kwargs.pop("_ext_splice", None)
        super().__init__(min_history_months=6, **kwargs)
        t = dict(tickers) if tickers is not None else dict(MARGRABE_MODE_REGISTRY[mode]["tickers"])
        self.tickers = t
        self.risky, self.safe = t["risky"], t["safe"]
        self.mode = mode
        self.investable = [self.risky, self.safe]

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the safe leg
        from VUSTX/VBMFX, then restrict to the pair and trim to the common
        valid period — this also drops the VNQ panel artifact (never held).
        Originals keep the runner's exact panel: rows trimmed on the pair,
        all columns kept (no column scope), so run()'s blanket strip still
        binds them to the module trim (VNQ 2004-09-29) exactly as before."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self.investable)
        return scope_like_runner(panel, set(self.tickers.values()), column_scope=False)

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        px = prices_daily[self.investable].dropna()
        if px.empty:
            raise ValueError("No overlapping price history")
        # need a December anchor + 60 trading days of vol history
        first_dec = None
        for d in px.index:
            if d.month == 12:
                first_dec = d
                break
        if first_dec is None:
            raise ValueError("No December anchor in history")
        anchor_idx = px.index.get_loc(first_dec)
        start_pos = anchor_idx + VOL_WINDOW_D + 22  # ~1 month of signals
        if start_pos >= len(px):
            raise ValueError("Insufficient history for Margrabe signals")
        # snap forward to a month-end
        start = px.index[start_pos]
        return start

    # --------------------------------------------------------
    # MARGRABE DELTA WEIGHTS (monthly, decision-date)
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable].sort_index()
        rets = px.pct_change()
        prices_m = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for date in prices_m.index:
            # yearly anchor: most recent December month-end <= date
            yr = date.year if date.month == 12 else date.year
            anchor_candidates = prices_m.index[
                (prices_m.index.year == yr) & (prices_m.index.month == 12) & (prices_m.index <= date)
            ]
            if len(anchor_candidates) == 0:
                anchor_candidates = prices_m.index[(prices_m.index.year == yr - 1) & (prices_m.index.month == 12)]
            if len(anchor_candidates) == 0:
                B.loc[date, :] = 0.5
                continue
            anchor = anchor_candidates[-1]

            # relative performance since anchor
            s1_t, s1_0 = px[self.risky].loc[date], px[self.risky].loc[anchor]
            s2_t, s2_0 = px[self.safe].loc[date], px[self.safe].loc[anchor]
            if min(s1_t, s1_0, s2_t, s2_0) <= 0 or any(pd.isna([s1_t, s1_0, s2_t, s2_0])):
                B.loc[date, :] = 0.5
                continue
            R = (s1_t / s1_0) / (s2_t / s2_0)

            # 60d rolling vol / correlation ending at date (no lookahead)
            hist = rets.loc[:date].iloc[-VOL_WINDOW_D:]
            if len(hist) < 30:
                B.loc[date, :] = 0.5
                continue
            v1 = hist[self.risky].std() * math.sqrt(ANN)
            v2 = hist[self.safe].std() * math.sqrt(ANN)
            rho = hist[self.risky].corr(hist[self.safe])
            if pd.isna(rho):
                rho = 0.0
            var = v1**2 + v2**2 - 2 * rho * v1 * v2
            sig = math.sqrt(max(var, 1e-10))

            # tau: trading days remaining in the calendar year
            year_end = pd.Timestamp(date.year, 12, 31)
            remaining = (px.index > date) & (px.index <= year_end)
            tau = max(remaining.sum() / ANN, TAU_FLOOR)

            denom = sig * math.sqrt(tau)
            if denom < 1e-10 or R <= 0:
                w1 = 0.5
            else:
                d1 = (math.log(R) + 0.5 * var * tau) / denom
                # clamp d1 for numerical safety
                d1 = max(min(d1, 6.0), -6.0)
                w1 = _ncdf(d1)
            B.loc[date, self.risky] = w1
            B.loc[date, self.safe] = 1.0 - w1

        return B

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: decision-date weights)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError(
                    f"Daily Margrabe weights do not sum to 1.0. First bad date: {daily_sums.loc[active].index[bad][0]}"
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

    for mode in MARGRABE_MODE_REGISTRY:
        algo = MargrabeBestOfTwo.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        import yfinance as yf

        need = list(MARGRABE_MODE_REGISTRY[mode]["tickers"].values())
        prices = yf.download(need, start="2002-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.ffill()

        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        # Convention A: runner applies B.shift(1); mirror it here
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
