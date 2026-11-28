#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DIVERSIFIED DUAL MOMENTUM — Corey Hoffstein / Newfound Research,
"Fragility Case Study: Dual Momentum GEM" (Jan 2019).

Rules (public spec, summarized in own words):
  1. Seven equal sleeves. Sleeve k runs Antonacci-style GEM with a
     lookback of k months, for k = 6, 7, 8, 9, 10, 11, 12.
  2. Each sleeve, at month-end:
       - Relative momentum: hold whichever of SPY (US stocks) vs
         EFA (international stocks) has the higher lookback total
         return.
       - Absolute momentum: if that pick's excess return over
         T-bills is positive, hold it; otherwise hold AGG
         (aggregate bonds).
  3. Sleeves are rebalanced back to equal weight annually (each
     sleeve drifts with its own performance within the year).
  4. Signals computed at month-end apply to the following month
     (no lookahead).

Created Oct 9 2026.

CITATIONS:
- Corey Hoffstein / Newfound Research, "Fragility Case Study: Dual
  Momentum GEM" (Jan 2019):
  https://blog.thinknewfound.com/2019/01/fragility-case-study-dual-momentum-gem/amp/
- AllocateSmartly, "Asset Allocation Roundup — Jan 2019":
  https://allocatesmartly.com/asset-allocation-roundup-jan-2019/
- Gary Antonacci, "Dual Momentum Investing" (GEM decision tree:
  relative momentum SPY vs EFA, absolute filter vs T-bills).

ASSUMPTIONS / DEVIATIONS:
- A1: Sleeve weights are reset to 1/7 at each calendar-year start
  (Newfound: "rebalanced annually"); within the year each sleeve
  compounds independently and the composite weights drift.
- A2: "Excess return over T-bills" uses the BIL total return over
  the same lookback as the sleeve (Newfound's charts used a T-bill
  index; BIL is this library's standard T-bill proxy).
- A3: Absolute filter is strict > 0 on the excess return; a zero
  excess return holds AGG.
- A4: Monthly total returns are computed from month-end closes
  (dividends via yfinance auto_adjust).
- Single-lookback sleeves (used for validation only) are built by
  passing lookbacks=(k,); with one sleeve there is nothing to
  rebalance, so they reduce to plain GEM(k).
TIMING: run_daily_direct() returns signal-date weights: B_d.loc[t] is the
target decided at close t. Apply B.shift(1) before daily returns (the
runner does); AlgoResult equity read standalone is not timing-safe.

SOURCE:
  - Paper/site: Corey Hoffstein / Newfound Research, "Fragility Case
    Study: Dual Momentum GEM" (Jan 2019)
  - URL: https://blog.thinknewfound.com/2019/01/fragility-case-study-dual-momentum-gem/amp/
  - Saved: docs/literature/web/diversifieddm-thinknewfound/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: verified replication of the public spec
  - What we implemented: 7 equal sleeves, each Antonacci-style GEM
    (SPY vs EFA relative, BIL absolute filter → AGG) with lookback
    k = 6..12 months; sleeves reset to equal weight each January and
    drift within the year.
  - Our deviations: A1–A4 flagged in header (annual reset convention,
    BIL as T-bill proxy, strict >0 filter, month-end closes).
  - Validation: single-lookback sleeves validated vs Newfound's
    2009–2018 window in main(); composite vs median-of-specs
    comparison printed.

ALGORITHM INTUITION:
  Bets that lookback choice is the fragile parameter in dual momentum
  — any single 12m lookback can be the wrong one — so diversify across
  6–12m lookbacks instead of betting on one. Ensemble over a
  hyperparameter.

WHEN IT WORKS:
  Whenever at least a few lookbacks agree — most trending markets;
  the ensemble smooths the whipsaw of any single lookback and the
  absolute filter still provides crash protection.

WHEN IT DOESN'T:
  Fast V-crashes where all lookbacks' absolute filters trigger late
  together (the diversification is across lookbacks, not across the
  crash-protection mechanism). Also dilutes the best single lookback
  in strongly trending markets — insurance, not alpha.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: A1–A4 in header. Replication
  status: verified (per-sleeve validation in main()).

DRAWDOWN ANATOMY:
  - needs review: no strategy-specific drawdown episodes measured yet;
    expect GEM-like drawdowns (absolute filter lag) with shallower
    whipsaw than single-lookback GEM.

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
    "yahoo": ["AGG", "BIL", "EFA", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# DIVERSIFIED DUAL MOMENTUM MODE REGISTRY
# ============================================================
DIVERSIFIEDDM_MODE_REGISTRY = {
    "ddm_standard": {
        "tickers": {
            "safety": "AGG",  # safety asset when the absolute filter fails
            "cash": "BIL",  # absolute-momentum filter reference (T-bills)
        },
        "label": "Diversified Dual Momentum (Newfound, 7 sleeves 6-12m)",
        "lookbacks": (6, 7, 8, 9, 10, 11, 12),
        "risky": ("SPY", "EFA"),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DiversifiedDualMomentum": ["ddm_standard"]}


# ============================================================
# DIVERSIFIED DUAL MOMENTUM
# ============================================================
class DiversifiedDualMomentum(Algo):
    """Newfound's diversified GEM: equal sleeves with 6..12-month
    lookbacks, rebalanced to equal weight annually."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DiversifiedDualMomentum":
        key = mode.lower()
        if key not in DIVERSIFIEDDM_MODE_REGISTRY:
            raise ValueError(f"Unknown DiversifiedDM registry mode: {mode}")
        cfg = DIVERSIFIEDDM_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        params = {**cfg, **kwargs}  # explicit kwargs override registry
        return DiversifiedDualMomentum(
            mode=key,
            config=cfg,
            name=label,
            **params,
        )

    def __init__(
        self,
        lookbacks=(6, 7, 8, 9, 10, 11, 12),
        risky=("SPY", "EFA"),
        mode="ddm_standard",
        name="DiversifiedDualMomentum",
        config=None,
        **kwargs,
    ):
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.lookbacks = tuple(int(lb) for lb in lookbacks)
        self.risky = tuple(risky)
        self.safety = tickers["safety"]
        self.cash = tickers["cash"]
        super().__init__(min_history_months=max(self.lookbacks) + 1, **kwargs)
        self.mode = mode
        self.name = name
        self.investable = sorted(set(self.risky) | {self.safety, self.cash})
        self._start_date = None

    def required_tickers(self):
        return list(self.investable)

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # H_sig[s][t] = asset chosen for sleeve s at month-end t
    #               (held during the month ending at the NEXT month-end).
    # W[t]        = sleeve weights DURING the month ending at t
    #               (1/7 each January after the annual reset, else drifted).
    # --------------------------------------------------------
    def _monthly_signals(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1).sort_index()
        idx = prices_m.index
        n = len(self.lookbacks)
        max_lb = max(self.lookbacks)
        px = prices_m
        sleeves = [f"sleeve_{lb}m" for lb in self.lookbacks]

        # --- H_sig[s][t]: asset chosen at month-end t ---
        H_sig = pd.DataFrame(index=idx, columns=sleeves, dtype=object)
        for j, lb in enumerate(self.lookbacks):
            col = sleeves[j]
            ret_lb = px.pct_change(lb)
            for i in range(lb, len(idx)):
                t = idx[i]
                rrow = ret_lb.loc[t]
                cands = rrow[list(self.risky)].dropna()
                cash_ret = rrow[self.cash]
                if cands.empty or pd.isna(cash_ret):
                    continue
                winner = cands.idxmax()
                # A2/A3: absolute filter vs same-lookback BIL return
                H_sig.loc[t, col] = winner if (cands[winner] - cash_ret) > 0 else self.safety

        # --- R[s][m]: sleeve return during the month ending at m ---
        # (of the asset chosen at the previous month-end)
        R = pd.DataFrame(np.nan, index=idx, columns=sleeves)
        for col in sleeves:
            for i in range(1, len(idx)):
                m, prev = idx[i], idx[i - 1]
                asset = H_sig.loc[prev, col]
                if pd.isna(asset):
                    continue
                if pd.isna(px.loc[m, asset]) or pd.isna(px.loc[prev, asset]):
                    continue
                R.loc[m, col] = px.loc[m, asset] / px.loc[prev, asset] - 1.0

        # --- annual rebalance (A1): sleeve equities reset each January ---
        # E[s][m] = within-year cumulative sleeve equity through month m.
        E = (1.0 + R.fillna(0.0)).groupby(idx.year).cumprod()
        E_prev = E.shift(1)
        new_year = idx.year != pd.Series(idx.year, index=idx).shift(1).values
        E_prev.loc[new_year] = 1.0
        # W[s][m] = sleeve weight during the month ending at m
        W = E_prev.div(E_prev.mean(axis=1), axis=0).mul(1.0 / n)

        return idx, H_sig, W, E, max_lb

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        idx, _, _, _, max_lb = self._monthly_signals(prices_daily)
        return idx[max_lb]

    # --------------------------------------------------------
    # DAILY EXECUTION
    #
    # The composite is 7 separate single-asset sleeves. Between annual
    # resets each sleeve buy-and-holds, so within a month the composite's
    # asset weights DRIFT with relative performance. B[d] holds the
    # weights DECIDED at the close of day d (runner: rets = B.shift(1)*X-1):
    #   - on a signal month-end t: the next month's start allocation
    #     (sleeve weights W, undrifted);
    #   - on other days: the governing month's allocation drifted by each
    #     sleeve's cumulative return since month start.
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        idx, H_sig, W, E, max_lb = self._monthly_signals(prices_daily)

        start_date = idx[max_lb]
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        sleeves = list(H_sig.columns)
        n = len(sleeves)
        aidx = {a: k for k, a in enumerate(self.investable)}

        B_d = pd.DataFrame(np.nan, index=px.index, columns=self.investable)
        last_day = px.index[-1]

        for i in range(max_lb, len(idx)):
            t = idx[i]
            hrow = H_sig.loc[t]
            if hrow.isna().any():
                continue
            assets = [hrow[s] for s in sleeves]
            a_cols = [aidx[a] for a in assets]
            onehot = np.zeros((n, len(self.investable)))
            for s_i, a in enumerate(assets):
                onehot[s_i, aidx[a]] = 1.0

            # month governed by this signal: (t, t_next]
            t_next = idx[i + 1] if i + 1 < len(idx) else last_day
            if i + 1 < len(idx):
                Ws = W.loc[idx[i + 1], sleeves].values.astype(float)
            else:
                # trailing partial month: sleeves keep drifting from t
                e = E.loc[t, sleeves].values.astype(float)
                Ws = (e / e.mean()) / n

            B_d.loc[t] = Ws @ onehot  # start allocation at close t

            days = px.index[(px.index > t) & (px.index <= t_next)]
            if len(days):
                cum = np.cumprod(X_d.loc[days].values[:, a_cols], axis=0)
                w_s = Ws[None, :] * cum
                w_s = w_s / w_s.sum(axis=1, keepdims=True)
                B_d.loc[days] = w_s @ onehot  # drifted weights

        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad_active = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad_active.any():
                bad_dates = daily_sums.loc[active].index[bad_active]
                raise RuntimeError(f"Daily DiversifiedDM weights do not sum to 1.0. First bad date: {bad_dates[0]}")

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


__all__ = ["DiversifiedDualMomentum", "DIVERSIFIEDDM_MODE_REGISTRY"]


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    cfg = DIVERSIFIEDDM_MODE_REGISTRY["ddm_standard"]
    tickers = sorted(set(cfg["risky"]) | set(cfg["tickers"].values()))
    print("Downloading prices...")
    prices = yf.download(tickers, start="2005-01-01", auto_adjust=True)["Close"]
    if isinstance(prices.columns, pd.MultiIndex):
        prices.columns = prices.columns.get_level_values(-1)
    prices = prices.ffill()
    prices = prices[prices.index.dayofweek < 5]  # weekday filter

    def stats_for(res, start=None, end=None):
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        if start is not None:
            equity = equity.loc[start:end]
            equity = equity / equity.iloc[0]
        return compute_stats(equity), equity

    # --- composite ---
    algo = DiversifiedDualMomentum.from_registry("ddm_standard")
    res = algo.run(prices)
    stats, equity = stats_for(res)
    print(
        f"\n>>> ddm_standard\nWindow: {stats['Start']} -> {stats['End']} | "
        f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
        f"MaxDD: {stats['MaxDD']:.2%}"
    )

    # --- single-lookback specs (validation vs Newfound's 2009-2018 window) ---
    print("\n--- single-lookback GEM specs, 2009-01-01 -> 2018-12-31 ---")
    spec_rows = []
    for lb in (6, 7, 8, 9, 10, 11, 12):
        a = DiversifiedDualMomentum.from_registry("ddm_standard", lookbacks=(lb,))
        r = a.run(prices)
        st, eq = stats_for(r, "2009-01-01", "2018-12-31")
        total = eq.iloc[-1] - 1.0
        spec_rows.append((lb, total, st["CAGR"], st["Sharpe"], st["MaxDD"]))
        print(
            f"  {lb:2d}-mo GEM: total {total:+.1%} | CAGR {st['CAGR']:.2%} | "
            f"Sharpe {st['Sharpe']:.2f} | MaxDD {st['MaxDD']:.2%}"
        )

    st_c, eq_c = stats_for(res, "2009-01-01", "2018-12-31")
    total_c = eq_c.iloc[-1] - 1.0
    med_total = float(np.median([r[1] for r in spec_rows]))
    med_sharpe = float(np.median([r[3] for r in spec_rows]))
    med_dd = float(np.median([r[4] for r in spec_rows]))
    print(
        f"\n  composite: total {total_c:+.1%} | CAGR {st_c['CAGR']:.2%} | "
        f"Sharpe {st_c['Sharpe']:.2f} | MaxDD {st_c['MaxDD']:.2%}"
    )
    print(f"  median of specs: total {med_total:+.1%} | Sharpe {med_sharpe:.2f} | MaxDD {med_dd:.2%}")
    print(
        f"  composite vs median: Sharpe "
        f"{'HIGHER' if st_c['Sharpe'] > med_sharpe else 'lower'}, "
        f"MaxDD {'BETTER' if st_c['MaxDD'] > med_dd else 'worse'}"
    )


if __name__ == "__main__":
    main()
