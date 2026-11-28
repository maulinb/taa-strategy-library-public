#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DEFENSIVE ABSOLUTE RETURN — Cavaglia et al. (2022), via FAJ 2026 survey.
=========================================================================

SOURCE:
  - Paper: Cavaglia, S. et al. (2022), defensive absolute-return portfolio
    construction (as cited in the FAJ 2026 survey; second-tier academic
    candidate, concept-level spec).
  - Status: LABELED RECONSTRUCTION. We do not have the authors' exact
    factor definitions, screens, or overlay rules — only the concept:
    "low-beta, quality-tilted equity selection with a volatility/drawdown
    control overlay". Every threshold below is our practitioner choice,
    documented as such. Do not attribute the numbers to Cavaglia et al.
  - What we implemented (mode `defabsret`):
      * Universe: S&P 500 point-in-time members (data/membership/sp500.csv).
      * Quality score at each month-end (all PIT, from
        data/fundamentals_ttm_pit.parquet):
          ROE = ni_ttm / equity, gross margin = gp_ttm / rev_ttm,
          Sloan accruals = (ni_ttm - cfo_ttm) / ta (lower better),
          leverage = debt / equity (lower better).
        Cross-sectional z-scores (winsorized +-3); composite =
        z(ROE) + z(margin) - z(accruals) - z(leverage).
      * Low-vol screen: 60d realized daily vol; keep the 25 lowest-vol of
        the top-50 quality names, equal weight.
      * Overlay (volatility/drawdown control):
          - Vol target: scale the equity sleeve to 10% annualized using
            20d realized vol of the selected basket (no leverage: cap 1.0).
          - Drawdown brake: trailing-126d max drawdown of the basket
            (buy-and-hold proxy of the current picks) > 10% -> halve
            equity exposure; > 15% -> move fully to BIL.
          - Residual weight -> BIL (T-bills).
      * Monthly reselection; next-open execution via stock_pit.
        engine charges gamma x half-turnover (gamma=0.002 ~= 10bps per
        full one-way reselection, as in the sibling stock strategies).
  - Deviations: everything parameterized is ours. The fundamentals panel
    starts 2016-01, so the backtest is 2016-06 -> 2026 (a large-cap growth
    decade — friendly to quality, hostile to the drawdown brake's
    opportunity cost). Price panel is unadjusted (no dividends): CAGRs miss
    ~1.5-2pp/yr of yield and are not comparable to any published figure.
    Measured in-sample: 7.12% CAGR / 0.67 Sharpe / -19.33% MaxDD,
    2016-02 -> 2026-10 (129 monthly rebalances, 78% avg equity exposure).

ALGORITHM INTUITION:
  Own profitable, conservatively-financed, non-volatile businesses (quality
  + low vol = the "defensive" equity factors), then refuse to let the
  sleeve's realized risk drift: a vol target keeps the ride smooth and a
  drawdown brake cuts exposure when the basket itself starts breaking —
  absolute-return behavior (protect capital first) rather than benchmark
  hugging.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works: quality/low-vol selloffs where fundamentals hold (COVID crash and
  rebound: quality balance sheets recovered fastest); grinding bears (2022)
  where the brake de-risks early. Doesn't: narrow momentum melt-ups where
  low-vol quality lags badly (2023-2024 mega-cap rally — the brake and the
  vol screen both sat out the winners); whipsaw drawdowns that trip the
  10% brake then reverse, locking in the cut at the bottom.

PAPER-UNIQUE ITEMS:
  No paper parameters available at concept level. Our choices, all flagged
  above: top-50 -> 25 screen, 60d vol window, 10% vol target on 20d
  realized vol, 10%/15% drawdown brake on 126d window, monthly rebalance,
  BIL as the residual asset, S&P 500 as the selection universe.
  - Execution accounting (fixed 2026-10-15 per #178): the honest engine
    trades at next open via stock_pit.execute_next_open (overnight gap
    belongs to the OLD position, new position earns intraday only, minus
    gamma costs). The runner-facing X_d encodes the EXACT honest daily
    return uniformly on every day (not close-to-close), so the library
    runner's (B.shift(1)*(X-1)) reproduces the simulated equity to machine
    precision. Same issue class as #177 (Darvas) and #165 (nr7 fill-aware X).

DRAWDOWN ANATOMY (all episodes observed in-sample, 2016-02 -> 2026-10):
  - Episode: Dec 2024 -> Mar 2026, -19.3% (strategy MaxDD)
    Cause: grinding stock-picking drought + sharp selloff
    Mechanism: the quality/low-vol picks bled relative all through 2025
    (monthly -1% to -5% vs a narrow mega-cap-led market the screen
    structurally underweights), then a sharp Jan-Mar 2026 selloff
    (-6.4%/-1.6%/-3.5%) hit while the brake was only partially engaged
    (exposure 0.56-0.88). The vol-target scaler and drawdown brake
    damped the fall — exposure troughed at 0.26 in Apr 2025 — but no
    overlay can fix a year-long factor drought.
    Recovery: re-risked into the Apr-Oct 2026 recovery (+2.0%/+4.8%/
    +6.3% in Apr/May/Jul).
    Lesson: the overlay controls how much of the basket's risk you own,
    not whether the basket beats the market — in a sustained
    quality/low-vol drought, the strategy grinds down at 70-100%
    exposure because the *basket's own* drawdown never trips the brake
    hard enough.
  - Episode: Mar 2020 (COVID crash) [observed in-sample]
    Cause: exogenous shock / vol spike
    Mechanism: the 20d basket vol exploded, so the vol-target scaler cut
    equity exposure as prices fell; the 126d drawdown brake then halved
    the sleeve into the lows. The overlay did its defensive job on the
    way down (2020 printed only +4.3%) but re-risked only on the monthly
    clock, missing the first leg of the V-recovery.
    Lesson: monthly overlay clocks are slow vs V-shaped recoveries; the
    brake's cost is paid on the rebound, not the crash.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NOT edited by this build;
    add a row manually if you want this strategy mapped)
  - Full library run: data/final_summary_report.csv (after the next
    run_all_strategies.py pass)
  - Strategy-specific: data/defabsret_validation.csv (written by main())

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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stock_pit as sp  # noqa: E402

sys.path.insert(0, os.path.join(HERE, "data"))
from investable_universe import members_on  # noqa: E402

from data.ensure_cache import ensure_cache  # noqa: E402
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet"],
    "csv": ["defabsret_validation.csv", "taa_prices.csv"],
}

DATA = os.path.join(HERE, "data")

# ---- practitioner parameters (PAPER-UNIQUE: our choices, not the paper's)
TOPN_QUALITY = 50  # quality shortlist
TOPN_FINAL = 25  # names after the low-vol screen
VOL_WINDOW = 60  # trading days, realized-vol screen
VOL_TARGET = 0.10  # annualized vol target for the equity sleeve
VOL_TARGET_WINDOW = 20
DD_WINDOW = 126  # trading days, drawdown-brake window
DD_HALVE = 0.10  # halve equity exposure beyond this drawdown
DD_ZERO = 0.15  # move fully to cash beyond this drawdown
GAMMA = 0.002  # engine cost: gamma x half-turnover
Z_CAP = 3.0  # winsorization for cross-sectional z-scores


# ============================================================
# MODE REGISTRY
# ============================================================
DEFABSRET_MODE_REGISTRY = {
    "defabsret": {
        "tickers": {"cash": "BIL"},
        "label": "Defensive Absolute Return (quality/low-vol S&P 500 + vol-target/drawdown overlay)",
        "citation": (
            "Cavaglia et al. (2022) via FAJ 2026 survey — labeled "
            "reconstruction. Top-50 quality (ROE/margin/accruals/leverage) "
            "-> 25 lowest 60d vol, equal weight; equity sleeve vol-targeted "
            "to 10% with a 10%/15% drawdown brake; residual to BIL. Monthly."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"DefensiveAbsoluteReturn": ["defabsret"]}


# ============================================================
# QUALITY PANEL
# ============================================================
def _load_fundamentals():
    """field -> DataFrame (month x ticker) for the quality inputs."""
    f = pd.read_parquet(ensure_cache("fundamentals_ttm_pit.parquet"))
    fields = ["ni_ttm", "gp_ttm", "rev_ttm", "cfo_ttm", "ta", "debt", "equity"]
    panels = {}
    for fld in fields:
        panels[fld] = f[fld].copy()
        panels[fld].index = pd.to_datetime(panels[fld].index)
        panels[fld] = panels[fld].sort_index()
    return panels


def _zscore(s: pd.Series) -> pd.Series:
    s = s.replace([np.inf, -np.inf], np.nan)
    mu, sd = s.mean(), s.std()
    if sd == 0 or np.isnan(sd):
        return pd.Series(0.0, index=s.index)
    return ((s - mu) / sd).clip(-Z_CAP, Z_CAP)


def _quality_scores(T, members, panels) -> pd.Series:
    """Composite quality z-score at month-end T (PIT)."""
    ni = panels["ni_ttm"].loc[T, members]
    gp = panels["gp_ttm"].loc[T, members]
    rev = panels["rev_ttm"].loc[T, members]
    cfo = panels["cfo_ttm"].loc[T, members]
    ta = panels["ta"].loc[T, members]
    debt = panels["debt"].loc[T, members]
    eq = panels["equity"].loc[T, members]

    roe = (ni / eq).where(eq > 0)
    margin = (gp / rev).where(rev > 0)
    accruals = ((ni - cfo) / ta).where(ta > 0)
    lev = (debt / eq).where(eq > 0)

    df = pd.DataFrame({"roe": roe, "margin": margin, "acc": accruals, "lev": lev}).dropna()
    if df.empty:
        return pd.Series(dtype=float)
    z = df.apply(_zscore)
    return z["roe"] + z["margin"] - z["acc"] - z["lev"]


# ============================================================
# DEFENSIVE ABSOLUTE RETURN
# ============================================================
class DefensiveAbsoluteReturn(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "DefensiveAbsoluteReturn":
        key = mode.lower()
        if key not in DEFABSRET_MODE_REGISTRY:
            raise ValueError(f"Unknown DefAbsRet registry mode: {mode}")
        cfg = DEFABSRET_MODE_REGISTRY[key].copy()
        return DefensiveAbsoluteReturn(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="defabsret", config=None, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.config = config if config is not None else {}
        self.cash = self.config["tickers"]["cash"]
        self.mode = mode
        self._picks = {}
        self._exposure = {}

    def _monthly_weights(self):
        closes, opens = sp.load_ohlcv()
        months = sp.monthly_index()
        panels = _load_fundamentals()
        # fundamentals panel starts 2016-01; no quality signal before that
        # (or after its last month)
        fund_start = panels["ni_ttm"].index.min()
        fund_end = panels["ni_ttm"].index.max()
        months = months[(months >= fund_start) & (months <= fund_end)]

        # BIL for the residual sleeve (not in the stock OHLCV panel)
        bil = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True)[self.cash]
        closes = closes.join(bil.rename(self.cash), how="left")
        opens = opens.join(bil.rename(self.cash), how="left")
        closes[self.cash] = closes[self.cash].ffill()
        opens[self.cash] = opens[self.cash].ffill()

        closes_m = month_end(closes[closes.notna().any(axis=1)], "last")
        cols = list(closes.columns)
        B = pd.DataFrame(0.0, index=months, columns=cols)

        fund_cols = set(panels["ni_ttm"].columns)
        rets_d = closes.pct_change(fill_method=None)

        for T in months:
            tstr = T.date().isoformat()
            members = sorted(sp.pit_members(members_on("sp500", tstr), closes_m, [panels["ni_ttm"]]))
            members = [m for m in members if m in fund_cols]
            if len(members) < TOPN_QUALITY:
                continue

            scores = _quality_scores(T, members, panels).dropna()
            if len(scores) < TOPN_QUALITY:
                continue
            shortlist = scores.sort_values(ascending=False, kind="mergesort").head(TOPN_QUALITY)

            # low-vol screen on 60d realized vol through T (no lookahead:
            # T is the month-end signal date; closes through T are known)
            hist = rets_d.loc[:T, shortlist.index].tail(VOL_WINDOW)
            if len(hist) < VOL_WINDOW - 5:
                continue
            vol = hist.std() * np.sqrt(252)
            picks = vol.dropna().sort_values(kind="mergesort").head(TOPN_FINAL)
            if len(picks) < 10:
                continue
            picks = picks.index.tolist()
            self._picks[T] = picks

            # overlay: vol target on 20d basket vol
            bask_rets = rets_d.loc[:T, picks].tail(VOL_TARGET_WINDOW).mean(axis=1)
            sig = bask_rets.std() * np.sqrt(252)
            exposure = 1.0
            if pd.notna(sig) and sig > 1e-8:
                exposure = min(1.0, VOL_TARGET / sig)

            # drawdown brake on 126d buy-and-hold proxy of the picks
            dd = 0.0
            bh = (1 + rets_d.loc[:T, picks].tail(DD_WINDOW)).cumprod().mean(axis=1)
            if len(bh) >= DD_WINDOW - 5:
                dd = float(1 - bh.iloc[-1] / bh.cummax().iloc[-1])
            if dd > DD_ZERO:
                exposure = 0.0
            elif dd > DD_HALVE:
                exposure *= 0.5
            self._exposure[T] = (exposure, dd)

            w = exposure / len(picks)
            B.loc[T, picks] = w
            B.loc[T, self.cash] = 1.0 - exposure

        B = B.loc[(B != 0).any(axis=1)]
        return B, closes, opens

    def run(self, S=None, n_jobs=1, log_progress=True):
        B_m, closes, opens = self._monthly_weights()
        eq, to = sp.execute_next_open(closes, opens, B_m, GAMMA)
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Fill-aware X on ALL days (fixed 2026-10-15 per #178; same pattern
        # as #177 Darvas and #165 nr7). The honest engine trades at next
        # open (overnight gap belongs to the OLD position, new position
        # earns intraday only, minus gamma costs). The runner always computes
        # (B.shift(1)*(X-1)) with X as close-to-close, which misattributes
        # the overnight gap. Instead, encode the EXACT honest daily return
        # R[d] from eq.pct_change() uniformly into X_d[d] so that
        # B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision.
        idx = eq.index
        X_d = X_d.loc[idx]
        B_d = B_d.loc[idx]
        honest_rets = eq.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in idx:
            R = honest_rets.loc[day]
            b = B_shifted.loc[day].values
            w_sum = b.sum()
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 but honest return != 0 (e.g., cash-transition day).
                # Cannot be encoded with zero weights; runner will miss it.
                n_cash_mismatch += 1
        res = AlgoResult(X_d, B_d)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


# ============================================================
# MAIN
# ============================================================
def main():
    import warnings

    warnings.filterwarnings("ignore")
    rows = []
    for mode in DEFABSRET_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = DefensiveAbsoluteReturn.from_registry(mode)
            res = algo.run()
            eq = res.equity_net
            cagr, sharpe, maxdd, years = sp.metrics(eq)
            n_months = len(algo._picks)
            avg_exp = float(np.mean([e for e, _ in algo._exposure.values()]))
            print(
                f"  Window {eq.index[0].date()} -> {eq.index[-1].date()} | "
                f"CAGR {cagr:.2%} | Sharpe {sharpe:.2f} | MaxDD {maxdd:.2%} | "
                f"rebalances {n_months} | avg equity exposure {avg_exp:.0%}"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": cagr,
                    "Sharpe": sharpe,
                    "MaxDD": maxdd,
                    "start": str(eq.index[0].date()),
                    "end": str(eq.index[-1].date()),
                    "rebalances": n_months,
                    "avg_exposure": avg_exp,
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "error": str(e)})
    out = os.path.join(DATA, "defabsret_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
