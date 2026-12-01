#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Zakamulin Industry Rotation via Market-State Similarity (2026).

Implements Valeriy Zakamulin's "Industry Rotation Using Market-State
Similarity" (May 2026), as described in CXO Advisory's summary
("Picking Industries According to Market State", 2026-06-29; full paper
and CXO's findings section are paywalled — construction below follows the
published construction steps):

  1. Standardize the market excess return using a 120-month rolling window
     of past returns (z-score).
  2. Identify the 20% of market states most similar to the current state
     (smallest |z_s - z_t|) over a 480-month rolling window of past
     returns, excluding the latest 36 months.
  3. Compute subsequent average industry returns for these similar market
     states (industry return in month s+1 for each similar state s).
  4. Each month, buy (sell) industry portfolios with positive (negative)
     expected returns.

SOURCE:
  - Paper: Valeriy Zakamulin (2026), "Industry Rotation Using Market-State
      Similarity" (May 2026).
  - Summary: CXO Advisory, "Picking Industries According to Market State"
      (2026-06-29) — construction steps above are from the public summary;
      the paper's headline results are paywalled and were NOT available.
  - Data: Kenneth French data library (monthly), July 1926–December 2025
      in the paper.
  - Replication status: labeled reconstruction (construction from public
    summary; full paper behind SSRN/paywall).
  - What was implemented:
    - Market = French Mkt-RF (value-weighted US market excess return);
      z_t = (r_t - mean_120m) / std_120m.
    - At month-end M: candidate states s in [M-480, M-36]; similar states =
      96 (20%) with smallest |z_s - z_M|.
    - Expected industry return = mean industry return over months s+1 for
      the similar states (all <= M-35, so no lookahead).
    - Long-only mode: equal-weight industries with expected return > 0;
      100% T-bill (FF RF) if none qualify. The T-bill leg is carried
      as an explicit RF column in B/X (weight 1 - row sum, relatives
      1 + RF) since Nov 19, 2026 — see CASH-LEG AUDIT note below.
    - Long-short mode (paper's backtest): long the positive-expected
      industries, short the negative-expected ones, each side equal-weight
      at 100% gross (zero-net portfolio, no cash leg).
    - Signals at month-end M apply to month M+1.
    - EXECUTION NOTE (Nov 17, 2026): weights are recorded at the
      decision month M (B[M]), so the runner's Convention-A shift earns
      them in month M+1 as documented. Before the fix they were
      recorded at M+1 and the runner earned them in M+2 — one month
      late (runner long-only MaxDD printed -52.95% vs the file's
      -50.72%); the file's own accounting paired the holding-indexed
      weights with same-month returns and was always correct, so the
      validated figures below are unchanged by the recording fix.
    - CASH-LEG AUDIT (Nov 19, 2026): the file's own accounting always
      earned FF RF on the residual cash sleeve — both the industry
      panel and the FF series are month-start dated, so rf.reindex(
      W.index) matched every month (verified: 0 NaN months over the
      278-month window; the 72 zero months are genuine ZLB-era
      RF = 0.00%). But the runner-facing B/X carried no RF column, so
      the runner's (B.shift(1) * (X - 1)).sum() dropped the residual
      cash leg entirely (0% in the runner) — the same defect
      zakamulin_opt carried before Nov 17. Fixed by carrying an
      explicit RF column in B/X for the long-only mode (weight 1 - row
      sum, relatives 1 + RF) and aligning RF by calendar month
      (period) instead of by label, so a future panel-date change
      cannot silently zero the leg (Sadek D6 pattern). Long-short is
      zero-net and has no cash leg. Figure impact ~0.00pp on current
      data: the strategy is almost always fully invested (mean cash
      weight 0.4%, 1 month 100% cash in 278; realized yield on cash
      $0.84%/yr) — a construction fix, not a figure change.
      Validated figures below are unchanged by the fix; Sharpe figures
      are now the canonical CAGR/Vol definition (proposal #34, Nov 14,
      2026): 0.71 / 0.21, vs 0.76 / 0.30 under the pre-#34 mean/std
      definition (CAGR/MaxDD are definition-stable and unchanged).
    - No weights before the full lookback exists (480+36 months of z-score
      history; no zero-filling).
  - Our deviations: 48 French industries (paper backtests 30, with
    robustness across 10/12/17/38/48 classifications — ours is one of the
    paper's robustness universes); FF monthly RF as the market risk-free
    leg; zero transaction costs by default; optional cost_bps sensitivity; OOS starts 2003-07 because the
    repo's FF monthly series begins 1963-07 (paper used 1926+ CRSP data).
  - Validation: ours (48 French industries, 2003-08-01->2026-08-01,
    2 bps cost sensitivity (legacy reported figures): long-only 11.46% / 0.71 / -50.72%; long-short
    3.76% / 0.21 / -54.73% (Sharpe = canonical CAGR/Vol, proposal
    #34; pre-#34 mean/std Sharpe was 0.76 / 0.30). The paper's headline
    numbers are not publicly
    available (CXO Advisory's findings section is paywalled), so there is no
    published figure to validate against — reported plainly.

ALGORITHM INTUITION:
  Market states rhyme: months when the market behaved like today (similar
  standardized excess return) tend to be followed by similar industry
  leadership. Instead of momentum (what did well recently), the rule asks
  "when the market looked like this, which industries did well NEXT?" —
  a nearest-neighbors forecast of industry returns conditioned on the
  market state, then a simple long/short (or long-only) harvest.

WHEN IT WORKS:
  When industry leadership is regime-dependent and market states recur
  (e.g. early-cycle recoveries favoring cyclicals, late-cycle favoring
  defensives/energy) — the similar-states average picks up the conditional
  pattern that unconditional momentum misses.
WHEN IT DOESN'T:
  When the current market state is unprecedented (no good historical
  analogs — the "similar" states aren't really similar); the 36-month
  exclusion also means the rule is slow to adapt to brand-new regimes.
  Long-short pays both legs' turnover monthly. Observed: the long-short
  mode's short leg is a structural headwind in secular bull markets
  (-54.7% episode Feb 2018-Jun 2026) — negative-expected industries still
  rise with the market tide.

PAPER-UNIQUE ITEMS:
  - Market-state similarity (not momentum): standardized market excess
    return via 120m rolling window as the state variable.
  - 20% nearest states over a 480-month window, latest 36 months excluded.
  - Expected industry return = average SUBSEQUENT (s+1) industry return
    over similar states — a forward-looking conditional mean, not a
    trailing return.
  - Buy positive-expected / sell negative-expected industries each month.

DRAWDOWN ANATOMY (all [observed], 2003-08->2026-08):
  - Long-only: Nov 2007 - Dec 2010: -50.7% (trough Feb 2009). Cause: GFC
    grinding bear. Mechanism: the similar-states average kept loading
    cyclicals into every bear-market rally; with no absolute-momentum gate
    the portfolio stays fully invested through the decline.
  - Long-only: Jan 2020 - Aug 2020: -24.4% (trough Mar 2020). Cause: COVID
    flash crash. Mechanism: monthly cadence cannot react intra-month.
  - Long-only: Jan 2022 - Jul 2023: -20.6% (trough Sep 2022). Cause: 2022
    bear — unprecedented market state (inflation shock) with poor historical
    analogs.
  - Long-short: Feb 2018 - Jun 2026: -54.7% (trough Jan 2023). Cause: the
    short leg bleeds through a secular bull market — shorting
    negative-expected industries while the market grinds up is a persistent
    structural headwind, not just a regime error.
  - Long-short: Jul 2004 - Mar 2011: -42.1% (trough May 2006). Cause: same
    structural short-leg drag across the mid-2000s bull market.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: plots/strategy_zakamulin_indrot_<mode>.png dashboards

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

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_48_industry_vw.parquet", "french_ff5_monthly.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL_PATH = os.path.join(HERE, "data", "french_48_industry_vw.parquet")
FF5_PATH = os.path.join(HERE, "data", "french_ff5_monthly.parquet")

Z_MONTHS = 120  # rolling window for market-state standardization
SIM_WINDOW = 480  # rolling window for similarity search
EXCLUDE_RECENT = 36  # exclude latest 36 months from similarity candidates
SIM_FRAC = 0.20  # most-similar 20% of states
DEFAULT_COST_BPS = 0.0  # No transaction costs by default; pass cost_bps for sensitivity.

ZAKAMULIN_INDROT_MODE_REGISTRY = {
    "zakamulin_indrot_longonly": {
        "label": "Zakamulin market-state industry rotation (long-only)",
        "long_short": False,
        "tickers": {
            "universe": "French-48 VW industry panel (data/french_48_industry_vw.parquet)",
            "cash": "T-bill (FF RF series)",
        },
    },
    "zakamulin_indrot_longshort": {
        "label": "Zakamulin market-state industry rotation (long/short)",
        "long_short": True,
        "tickers": {
            "universe": "French-48 VW industry panel (data/french_48_industry_vw.parquet)",
            "cash": "none (zero-net portfolio)",
        },
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ZakamulinIndustryRotation": ["zakamulin_indrot_longonly", "zakamulin_indrot_longshort"]}

MODE_PARAMS = list(ZAKAMULIN_INDROT_MODE_REGISTRY)


def load_industry_vw():
    rets_pct = pd.read_parquet(PANEL_PATH)
    return (rets_pct.replace(-99.99, np.nan) / 100.0).sort_index()


def load_market():
    ff = pd.read_parquet(FF5_PATH)
    mktrf = (ff["Mkt-RF"] / 100.0).sort_index()
    rf = (ff["RF"] / 100.0).sort_index()
    return mktrf, rf


from taa_common.metrics import monthly_stats_v2 as monthly_stats


class ZakamulinIndustryRotation(Algo):
    """Zakamulin (2026): industry rotation on market-state similarity."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="zakamulin_indrot_longonly", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.long_short = bool(self.config.get("long_short", False))
        self.cost_bps = float(self.config.get("cost_bps", DEFAULT_COST_BPS))
        if not np.isfinite(self.cost_bps) or self.cost_bps < 0:
            raise ValueError("cost_bps must be finite and non-negative")
        self._ind = None
        self._mktrf = None
        self._rf = None

    @classmethod
    def from_registry(cls, mode="zakamulin_indrot_longonly", **kwargs):
        key = mode.lower()
        if key not in ZAKAMULIN_INDROT_MODE_REGISTRY:
            raise ValueError(f"Unknown Zakamulin indrot mode: {mode}")
        cfg = ZAKAMULIN_INDROT_MODE_REGISTRY[key].copy()
        cfg.update(kwargs)
        return cls(mode=key, config=cfg, **cfg)

    def required_tickers(self):
        # run() self-loads the French-48 panel; give the runner a non-empty panel.
        return ["SPY"]

    def _load(self, prices_daily=None):
        if self._ind is None:
            # The runner passes a SPY placeholder panel (required_tickers);
            # that is not the French-48 industry panel, so ignore it.
            if prices_daily is not None and not set(prices_daily.columns) <= {"SPY"}:
                self._ind = prices_daily
            else:
                self._ind = load_industry_vw()
            self._mktrf, self._rf = load_market()
        return self._ind, self._mktrf, self._rf

    def _monthly_weights(self, ind, mktrf):
        cols = list(ind.columns)
        idx = ind.index.intersection(mktrf.index).sort_values()
        ind = ind.loc[idx]
        mktrf = mktrf.loc[idx]
        # market state: z-score of Mkt-RF over trailing 120 months
        mu = mktrf.rolling(Z_MONTHS).mean()
        sd = mktrf.rolling(Z_MONTHS).std(ddof=1)
        z = (mktrf - mu) / sd
        n = len(idx)
        n_sim = int(SIM_WINDOW * SIM_FRAC)
        W = pd.DataFrame(0.0, index=idx, columns=cols)
        zarr = z.values
        iarr = ind.values
        for m in range(n):
            if not np.isfinite(zarr[m]):
                continue
            lo = m - SIM_WINDOW
            hi = m - EXCLUDE_RECENT
            if lo < 0:
                continue  # insufficient similarity history: no weights
            cand = np.arange(lo, hi + 1)
            cz = zarr[cand]
            ok = np.isfinite(cz)
            if ok.sum() < n_sim:
                continue
            cand = cand[ok]
            dist = np.abs(zarr[cand] - zarr[m])
            # 20% most similar states
            k = max(1, int(len(cand) * SIM_FRAC))
            sim = cand[np.argsort(dist, kind="stable")[:k]]
            # subsequent (s+1) industry returns — all <= m-35, known at m
            nxt = sim + 1
            nxt = nxt[nxt <= m - 1]
            if len(nxt) == 0:
                continue
            exp_ret = np.nanmean(iarr[nxt][:, :], axis=0)
            # Weights are recorded at the DECISION month m (not the
            # holding month m+1): under the runner's Convention A,
            # B[m] earns month m+1 — "signals at month-end M apply to
            # month M+1" as documented. Before Nov 17, 2026 they were
            # recorded at m+1 and the runner earned them in m+2, one
            # month late; the file's own accounting was correct because
            # it paired the holding-indexed W with same-month returns
            # (it now derives held weights as W.shift(1) instead — the
            # validated equity is unchanged).
            if self.long_short:
                longs = [c for c, e in zip(cols, exp_ret, strict=False) if e > 0]
                shorts = [c for c, e in zip(cols, exp_ret, strict=False) if e < 0]
                if m + 1 >= n:
                    continue
                if longs:
                    W.iloc[m, [cols.index(c) for c in longs]] = 1.0 / len(longs)
                if shorts:
                    W.iloc[m, [cols.index(c) for c in shorts]] = -1.0 / len(shorts)
            else:
                longs = [c for c, e in zip(cols, exp_ret, strict=False) if e > 0]
                if m + 1 >= n:
                    continue
                if longs:
                    W.iloc[m, [cols.index(c) for c in longs]] = 1.0 / len(longs)
                # else: 100% cash (zero equity weights)
        held = W.abs().sum(axis=1) > 1e-12
        if not held.any():
            return W.iloc[0:0]
        return W.loc[held.idxmax() :]

    def run_monthly_direct(self, initial_wealth=1.0, prices_daily=None):
        ind, mktrf, rf = self._load(prices_daily=prices_daily)
        W = self._monthly_weights(ind, mktrf)
        r = ind.loc[W.index]
        # W is decision-indexed (Nov 17, 2026): held weights during
        # month t are the decision weights of month t-1.
        H = W.shift(1).fillna(0.0)
        gross = (H * r.fillna(0.0)).sum(axis=1)
        # RF is month-start dated (French library). W.index is the
        # industry panel's month-start index today, so a plain
        # rf.reindex(W.index) happens to match — but align by calendar
        # month (period), not by label, so a future panel-date change
        # cannot silently zero the cash leg (Sadek D6 / zakamulin_opt
        # Nov 19, 2026 pattern: rf.reindex(month-end index) matched 0
        # of 563 months). Verified identical on current data: 0 NaN
        # months over the 278-month window, same values.
        rf_p = rf.copy()
        rf_p.index = rf_p.index.to_period("M")
        rf_m = rf_p.reindex(W.index.to_period("M"))
        rf_m.index = W.index
        rf_m = rf_m.fillna(0.0)
        if self.long_short:
            # zero-net portfolio: no cash leg
            net = gross
            traded = H.diff().abs().sum(axis=1).fillna(H.abs().sum(axis=1))
        else:
            w_cash = 1.0 - H.sum(axis=1)
            net = gross + w_cash * rf_m
            traded = H.diff().abs().sum(axis=1).fillna(H.abs().sum(axis=1))
        net = net - (self.cost_bps / 10000.0) * traded
        # The first row is the first decision month (nothing held yet);
        # the validated equity starts at the first holding month,
        # exactly as before the recording fix.
        net = net.iloc[1:]
        equity = initial_wealth * (1.0 + net.fillna(0.0)).cumprod()
        X = (1.0 + r).fillna(1.0)
        B_out = W
        if not self.long_short:
            # Runner-facing T-bill leg (Nov 19, 2026 cash-leg audit):
            # the file's own accounting always earned FF RF on the
            # residual (1 - sum W), but B/X carried no RF column, so
            # the runner's (B.shift(1) * (X - 1)).sum() dropped the
            # cash leg entirely (0% in the runner — the same defect
            # zakamulin_opt carried before Nov 17). Carry it
            # explicitly, mirroring zakamulin_opt: weight 1 - row sum,
            # relatives 1 + RF. Long-short is zero-net: no cash leg,
            # no column. Figure impact is ~0.00pp on current data
            # (mean cash weight 0.4%, 1 month 100% cash in 278), so
            # this is a construction fix, not a figure change.
            B_out = W.copy()
            B_out["RF"] = 1.0 - W.sum(axis=1)
            X["RF"] = 1.0 + rf_m
        res = AlgoResult(X, B_out, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_monthly_direct()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        """Reject daily panels: this strategy's signal and returns are monthly.

        The Algo.run() adapter already calls run_monthly_direct() with the
        French monthly panels. Passing a daily price panel here would silently
        treat daily observations as months and invalidate the 120/480/36-month
        paper windows.
        """
        if prices_daily is not None:
            raise ValueError(
                "Zakamulin industry rotation requires monthly French panels; "
                "run_daily_direct does not accept daily prices."
            )
        return self.run_monthly_direct(initial_wealth=initial_wealth)


__all__ = ["ZakamulinIndustryRotation", "ZAKAMULIN_INDROT_MODE_REGISTRY"]


def main():
    from utils_plotting import plot_standard_dashboard

    print("Zakamulin (2026) industry rotation via market-state similarity")
    algo0 = ZakamulinIndustryRotation.from_registry("zakamulin_indrot_longonly")
    ind, mktrf, rf = algo0._load()
    bench = (1.0 + ind.mean(axis=1)).cumprod()
    for mode in MODE_PARAMS:
        algo = ZakamulinIndustryRotation.from_registry(mode)
        try:
            res = algo.run_monthly_direct()
        except Exception as e:
            print(f"{mode:30s} FAILED: {e}")
            continue
        equity = res._equity
        stats = monthly_stats(equity)
        print(
            f"{mode:30s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Vol={stats['Vol']:5.2%} "
            f"Sharpe={stats['Sharpe']:5.2f} MaxDD={stats['MaxDD']:7.2%}"
        )
        out = os.path.join(HERE, "plots", f"strategy_zakamulin_indrot_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity,
                bench.loc[equity.index],
                port_rets=pd.Series(res._port_net).reindex(equity.index),
                weights=res.B,
                title=f"Zakamulin indrot {mode}",
            )
            import matplotlib.pyplot as plt

            plt.savefig(out, dpi=110, bbox_inches="tight")
            plt.close()
        except Exception as e:
            print(f"  plot skipped: {e}")
    print("Paper headline: not publicly available (CXO findings paywalled).")
    sys.exit(0)


if __name__ == "__main__":
    main()
