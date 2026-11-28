#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BARBELL TREND (Etienne, Ohana, Benhamou, Guez, Setrouk & Jacquot, Ai For Alpha).

SOURCE:
  - Paper: Alban Etienne, Jean-Jacques Ohana, Eric Benhamou, Beatrice
    Guez, Ethan Setrouk & Thomas Jacquot, "Revisiting the Structure of
    Trend Premia: When Diversification Hides Redundancy", Ai For Alpha,
    Oct 2025. arXiv:2510.23150. URL: https://arxiv.org/abs/2510.23150
  - Status: LABELED RECONSTRUCTION. The paper reallocates across
    20/60/125/250/500-day horizons with a Bayesian optimization
    framework (asset-level horizon weights + Bayesian graphical model
    across assets with sparsity/turnover control). That machinery is not
    public in implementable detail; we implement the paper's headline
    structural finding with a transparent rule-based analogue.
  - What we implemented: trend sleeves at the paper's horizons on a
    12-ETF multi-asset universe. Each sleeve h: signal s(i,h) =
    sign(P_t / P_{t-h} - 1) per asset (time-series momentum, long/short),
    positions vol-scaled so each asset carries equal risk within the
    sleeve, and each sleeve scaled to an equal ex-ante risk budget
    (portfolio target vol / number of sleeves). Monthly month-end
    signals, applied next trading day (Convention A). Modes:
      barbelltrend   — 4 sleeves [20, 60, 250, 500] (paper: drop 125d)
      barbelltrend_5 — 5 sleeves [20, 60, 125, 250, 500] (ablation)
  - Deviations from Etienne et al.:
      * Bayesian horizon reallocation -> fixed equal-risk sleeves.
      * Bayesian graphical cross-asset allocation -> equal risk per
        asset within each sleeve (no covariance model).
      * Signal: sign of past-h-day return; the paper's exact per-horizon
        signal transform is not disclosed.
      * Monthly rebalance for all sleeves (repo convention); the paper's
        framework is higher-frequency, so the 20d sleeve is coarser here
        than in the paper.
      * Universe: 12 liquid ETFs (SPY/EFA/EEM/AGG/TLT/IEF/GLD/DBC/VNQ/
        LQD/HYG/TIP); the paper replicates a CTA benchmark over futures.
  - Validation vs paper: the paper reports (2005-2025, crisis-adjusted)
    Sharpe 0.65 all-horizons vs 0.63 ex-125d, and that dropping 125d
    raises Sharpe and improves return/MaxDD. Our analogue test on the
    12-ETF universe (2007-2026) does NOT reproduce the Sharpe half:
    4-sleeve 8.03%/0.78/-19.6% vs 5-sleeve 8.89%/0.84/-20.1% — the
    125d sleeve ADDS Sharpe here (contrary result, reported as found).
    The drawdown-efficiency half is directionally consistent (4-sleeve
    MaxDD -19.6% vs -20.1%; the 2018-whipsaw episode is where the 125d
    sleeve hurt). Different universe, monthly rebalance, no Bayesian
    machinery — treat as a failed directional replication, kept beside
    the paper's claim.

ALGORITHM INTUITION:
  Trend premia are bimodal: fast sleeves (20/60d) provide crisis-alpha
  convexity by flipping quickly in sharp selloffs; slow sleeves
  (250/500d) harvest persistent macro trends (rate cycles, commodity
  supercycles). The medium-term band (125d, partly 60d) is largely a
  linear combination of its neighbors — it adds turnover, not
  information. The barbell keeps the two ends that actually diversify.

WHEN IT WORKS:
  - Extended macro trends: 2022 rate shock (long bonds/commodities),
    2020-21 reflation, sustained equity bull markets for the 500d leg.
  - Sharp risk-off episodes: the 20/60d sleeves flip short quickly and
    generate crisis alpha (Mar-2020, 2008-style).

WHEN IT DOESN'T:
  - Choppy, trendless markets (2015-16, 2018 whipsaw): sleeves fight
    each other, turnover burns, both barbells bleed.
  - Violent V-reversals: fast sleeves flip at the worst moment
    (Apr-2020 snapback); the 500d leg is too slow to offset.

PAPER-UNIQUE ITEMS:
  - Horizon set {20,60,125,250,500} and the drop-125d finding are the
    paper's; our equal-risk sleeve construction is the reconstruction.
  - Target portfolio vol 10% annual, split equally across sleeves
    (equal risk per sleeve per the task spec).
  - Long/short, no leverage cap beyond the vol target; cash earns zero.
  - Costs: none modeled (turnover reported; the paper controls turnover
    in its optimizer, we report it raw).

DRAWDOWN ANATOMY:
  (Observed on the 2007-2026 validation window; episode attribution
  inferred — needs review via sleeve-level decomposition.)
  - 4-sleeve MaxDD -19.6%: peak Jun-2022, trough Nov-2023 — a grinding
    trendless chop (2022 bear-market rallies whipsawing fast sleeves,
    2023 narrow mega-cap rally with no sustained macro trend for the
    slow sleeves). Slow bleed, not a crash.
  - 5-sleeve MaxDD -20.1%: peak Jan-2018, trough Jan-2019 — the 2018
    whipsaw year (Feb vol shock, Q4 selloff + Jan-2019 snapback); the
    extra 125d sleeve added medium-term churn here, consistent with the
    paper's redundancy claim for this episode only.
  - Mar-2020: fast sleeves flipped short into the crash (crisis alpha),
    muting the drawdown vs a long-only benchmark — the convexity the
    paper attributes to the short end of the barbell.
  - Observed vs inferred: MaxDD dates/depths observed; sleeve-level
    contribution inferred.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search
    "strategy_barbelltrend.py")
  - Strategy-specific: data/barbelltrend_validation_20261013.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new sleeve or signal
    change gets a bullet here.
  - PAPER-UNIQUE ITEMS: keep the risk-budgeting spec in sync with code.
  - DRAWDOWN ANATOMY: mark observed vs inferred; never present an
    inferred episode as observed.
  - WHERE TO FIND RESULTS: keep file names correct.
  Stale docs are worse than no docs — mark "needs review" over wrong.
"""

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "AGG",
        "DBC",
        "EEM",
        "EFA",
        "GLD",
        "HYG",
        "IEF",
        "LQD",
        "SPY",
        "TIP",
        "TLT",
        "VNQ",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["barbelltrend_validation_20261013.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PRICES_CSV = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles — the single place to update tickers
# for barbelltrend. Algo logic reads tickers from here; never hardcode
# ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "universe": ["SPY", "EFA", "EEM", "AGG", "TLT", "IEF", "GLD", "DBC", "VNQ", "LQD", "HYG", "TIP"],
}

TARGET_VOL = 0.10  # annual portfolio vol target
VOL_WIN = 60  # trading days, trailing vol estimate

MODE_PARAMS = {
    "barbelltrend": {
        "label": "Barbell trend (Etienne et al.): sleeves 20/60/250/500, equal risk per sleeve",
        "sleeves": [20, 60, 250, 500],
        "tickers": _TICKERS,
    },
    "barbelltrend_5": {
        "label": "Barbell trend ablation: sleeves 20/60/125/250/500",
        "sleeves": [20, 60, 125, 250, 500],
        "tickers": _TICKERS,
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_prices(tickers):
    px = pd.read_csv(PRICES_CSV, index_col=0, parse_dates=True).sort_index()
    return px[[t for t in tickers if t in px.columns]].astype(float)


# ============================================================
# STRATEGY
# ============================================================
class BarbellTrend(Algo):
    """Multi-horizon trend sleeves, equal risk per sleeve, long/short."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BarbellTrend":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown barbelltrend mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return BarbellTrend(**cfg, **kwargs)

    def __init__(self, sleeves=(20, 60, 250, 500), label="", tickers=None, **kwargs):
        super().__init__()
        self.sleeves = list(sleeves)
        self.label = label
        self.tickers = dict(tickers or _TICKERS)

    # --------------------------------------------------------
    def _monthly_weights(self, px):
        """Month-end signals -> target weights (long/short, vol-scaled)."""
        uni = self.tickers["universe"]
        px = px[uni].dropna(how="any")
        rets = px.pct_change()
        month_ends_cal = month_end(px[px.notna().any(axis=1)], "last").index
        # map each calendar month-end to the last trading day <= it
        locs = px.index.get_indexer(month_ends_cal, method="ffill")
        seen = set()
        H = len(self.sleeves)
        N = len(uni)
        budget = TARGET_VOL / H  # equal risk per sleeve

        B = pd.DataFrame(0.0, index=month_ends_cal, columns=uni)
        for T, loc in zip(month_ends_cal, locs, strict=False):
            if loc < 0 or loc in seen:
                continue
            seen.add(loc)
            if loc < max(self.sleeves) + VOL_WIN:
                continue  # warmup: need longest sleeve + vol window
            sig_row = np.zeros(N)
            for h in self.sleeves:
                p_now = px.iloc[loc].values
                p_then = px.iloc[loc - h].values
                s = np.sign(p_now / p_then - 1.0)
                s[~np.isfinite(s)] = 0.0
                vol = rets.iloc[loc - VOL_WIN + 1 : loc + 1].std().values * np.sqrt(252)
                vol[~np.isfinite(vol) | (vol <= 0)] = np.nan
                pos = s * budget / (N * vol)  # equal risk per asset
                pos[~np.isfinite(pos)] = 0.0
                sig_row += pos
            B.loc[T] = sig_row
        B = B.loc[(B != 0).any(axis=1)]
        # Vol-target leverage (PIT): scale each month-end's raw weights so
        # the trailing 60d ex-ante portfolio vol equals TARGET_VOL. The
        # scalar is identical across sleeves, so equal risk per sleeve is
        # preserved; it only sets the overall leverage.
        tgt_daily = TARGET_VOL / np.sqrt(252)
        sig_locs = px.index.get_indexer(B.index, method="ffill")
        for k, T in enumerate(B.index):
            loc = sig_locs[k]
            hist = rets.iloc[loc - VOL_WIN + 1 : loc + 1]
            w = B.loc[T].values
            port_r = (hist * w).sum(axis=1).dropna()
            sig_d = port_r.std()
            L = tgt_daily / sig_d if np.isfinite(sig_d) and sig_d > 0 else 1.0
            B.loc[T] = w * float(np.clip(L, 0.25, 5.0))
        return B, px

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        px_all = load_prices(self.tickers["universe"])
        B_m, px = self._monthly_weights(px_all)

        # Convention A: B_m[t] = weights decided at month-end close t,
        # unshifted; the one-day execution lag is applied below for honest
        # standalone stats (the shared runner applies its own B.shift(1)).
        B_d = B_m.reindex(px.index, method="ffill").fillna(0.0)
        X_d = px.pct_change().add(1.0).fillna(1.0)
        res = AlgoResult(X_d, B_d, initial_wealth=1.0)
        res.mode = str(self.sleeves)
        # long/short: cash earns zero, no short rebate (documented)
        res.equity_net = (1 + (B_d.shift(1) * (X_d - 1)).sum(axis=1)).cumprod()
        res.daily_turnover = B_d.diff().abs().sum(axis=1) / 2.0
        self._last_result = res
        return res


MODE_REGISTRY = {k: BarbellTrend for k in MODE_PARAMS}


# ============================================================
# VALIDATION
# ============================================================
def _metrics(equity):
    rets = equity.pct_change().dropna()
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1 / years) - 1 if years > 0 else 0.0
    sharpe = rets.mean() / rets.std() * np.sqrt(252) if rets.std() > 0 else 0.0
    maxdd = (equity / equity.cummax() - 1).min()
    vol = rets.std() * np.sqrt(252)
    return cagr, sharpe, maxdd, vol, years


def main():
    print("=" * 72)
    print("BARBELL TREND — validation (labeled reconstruction)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = BarbellTrend.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, vol, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years else 0.0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"vol {vol:.1%}  ann. turnover {to:.1f}x",
            flush=True,
        )
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "cagr": round(cagr, 4),
                "sharpe": round(sharpe, 3),
                "maxdd": round(maxdd, 4),
                "vol": round(vol, 4),
                "years": round(years, 2),
                "annual_turnover": round(to, 1),
                "sleeves": str(MODE_PARAMS[mode]["sleeves"]),
            }
        )
    out = os.path.join(DATA, "barbelltrend_validation_20261013.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
