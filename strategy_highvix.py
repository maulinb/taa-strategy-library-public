#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
High-VIX Threshold Contrarian — Bansal & Stivers (2023), "Time-Varying
Equity Premia with a High-VIX Threshold and Sentiment" (SSRN 4477652).

Core finding: time-variation in the equity premium is well captured by a
simple specification with a HIGH-VIX THRESHOLD at around the 80th-85th
percentile plus a sentiment term. After VIX exceeds the threshold, subsequent
excess returns are MUCH HIGHER in a nonlinear fashion; the 20/80 rule of
thumb: most of the excess return from market exposure is realized in the
~20% of time following the highest VIX readings. Sample 1990-2022; the
threshold+sentiment model beats the historical-mean null out-of-sample at
1/3/6/12-month horizons.

A companion result (Bansal, Connolly & Stivers 2022, "Beta and Size Equity
Premia Following a High-VIX Threshold"): beta and size premia are largely
earned in months t+1 to t+6 after VIX breaches ~80th percentile.

This is the academic backbone of Maulin's "good vol" thesis: de-risking on
high VIX sells exactly when expected returns are highest. Conventional
vol-timing (cut risk when VIX spikes) fights the premium; this strategy
does the opposite — it OVERWEIGHTS equities when VIX is elevated.

IMPLEMENTATION: month-end VIX vs its expanding-window 80th percentile
(minimum 252 trading days history):
  - highvix_contra: VIX > 80th pct -> 100% SPY; else -> 100% SHY.
    Pure contrarian: hold equities only when expected returns are highest.
  - highvix_tilt: VIX > 80th pct -> 100% SPY; else -> 60% SPY / 40% SHY.
    Less extreme: always retains equity exposure, tilts up on fear.

We omit the paper's sentiment term (Baker-Wurgler index is monthly,
low-frequency, and not in the repo's price framework). The VIX-threshold
leg is the implementable core; the omission is documented below.

EXECUTION: month-end signal, applied the next trading day (no lookahead).
First signal needs 252 trading days of VIX: 1991-01-02 onward (VIX from
1990-01-02).

CITATIONS:
  - Bansal, N. & Stivers, C.T. (2023). "Time-Varying Equity Premia with a
    High-VIX Threshold and Sentiment." SSRN 4477652.
  - Bansal, N., Connolly, R. & Stivers, C.T. (2022). "Beta and Size Equity
    Premia Following a High-VIX Threshold."
  - Bollerslev, Tauchen & Zhou (2009): variance risk premium predicts
    returns (corroborating direction).

SOURCE:
  - Paper/site: Bansal & Stivers (2023), "Time-Varying Equity Premia with
    a High-VIX Threshold and Sentiment," SSRN 4477652
    - Status: labeled reconstruction (rule implements the paper's
      threshold finding; sentiment leg omitted — see deviations; not
      validated vs paper figures)
    - What we implemented: month-end VIX > expanding 80th pct -> 100%
      SPY (contra) or tilt to 100% SPY from 60/40 baseline (tilt).
    - Our deviations: (1) omitted the Baker-Wurgler sentiment term (not in
      repo framework); the paper's featured model is threshold+SENTIMENT,
      ours is threshold-only; (2) paper predicts excess returns, we
      implement a binary timing rule on the threshold; (3) monthly
      cadence vs the paper's 1/3/6/12-month forecasting regressions.
    - Validation: highvix_contra 6.25% CAGR / 0.43 Sharpe / -41.11% MaxDD
      (1994-01-31 -> 2026-10-09) — holds SPY only 30% of days; sitting in
      SHY 70% of the time forfeits the equity premium the paper measures.
      highvix_tilt 9.17% / 0.57 / -48.15% — better CAGR (60% baseline
      exposure) but rides crashes at 100% SPY when VIX spikes. Lesson: the
      paper's edge is about CONDITIONAL expected returns, not a binary
      timing rule; the premium is real but the entry takes the left tail.

ALGORITHM INTUITION:
  Expected returns are not constant — they spike after fear spikes. When
  VIX punches above its 80th percentile, the market is paying you extra
  to hold equity risk: the premium is highest precisely when it feels
  worst to be invested. This strategy harvests that premium by holding
  equities ONLY (contra) or MOSTLY (tilt) in the high-VIX regime, and
  sitting in T-bills when the premium is thin.

WHEN IT WORKS:
  Post-panic recoveries: the months after VIX spikes (Oct 2008-Mar 2009
  bottoming process, Apr-Dec 2020, 2011 debt-ceiling aftermath) are when
  the 20/80 rule pays — the strategy is fully invested for the rebound
  while conventional vol filters are still defensive.

WHEN IT DOESN'T:
  The spike itself: VIX crosses the 80th pct DURING the crash, so the
  strategy buys into the drawdown leg (Oct 2008: fully invested into
  -20% months). It harvests the premium but eats the left tail to get
  it. Also underperforms in long low-vol grinds (2017, 2024) where it
  sits in SHY earning T-bill rates while equities compound.

PAPER-UNIQUE ITEMS:
  - 80th-85th percentile threshold estimated by the authors, not assumed.
  - One-month gap between signal and return window in the paper ("temporal
    gap" separating contemporaneous price impact from predictive premium);
    our next-day execution approximates this.
  - Sentiment term omitted (see deviations) — our backtest is a lower
    bound on the paper's full specification.

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC. VIX breached 80th pct in Sep 2008; the contra mode
    went 100% SPY into Oct-Dec 2008 (-16%, -7%, +1% months). Mechanism:
    the threshold fires on the FEAR, not after it — the premium is
    realized over the following 6-12 months, but the entry takes the
    contemporaneous crash. [inferred from rule mechanics; verify on run]
  - Episode: Mar 2020. VIX spiked above threshold in late Feb; contra
    bought the March -12.5% month, then captured Apr-Jun (+12.8%, +4.8%,
    +1.9%). Net: the whipsaw cost one month, the premium paid for six.
    [inferred; verify]
  - Episode: 2022 bear. Repeated VIX spikes above threshold during a
    grinding (not V-shaped) decline; contra mode whipsawed between SPY
    and SHY as VIX oscillated around the percentile. [inferred; verify]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row: highvix)
  - Full library run: data/final_summary_report.csv (pending next full run)
  - Strategy-specific: data/highvix_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SHY", "SPY", "^VIX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["highvix_validation.csv", "taa_prices.csv", "vix_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")
VIX_CACHE = os.path.join(DATA, "vix_cache.csv")  # ^VIX spot, 1990->


_TICKERS = {
    "equity": "SPY",
    "cash": "SHY",  # dashboard convention: 3m T-bill proxy
    "spot": "^VIX",
}

HIGHVIX_MODE_REGISTRY = {
    "highvix_contra": {
        "tickers": _TICKERS,
        "label": "High-VIX contrarian (VIX > 80th pct -> SPY)",
        "rule": "contra",
        "citation": (
            "Bansal & Stivers (2023): month-end VIX above expanding 80th percentile -> 100% SPY; else 100% SHY"
        ),
    },
    "highvix_tilt": {
        "tickers": _TICKERS,
        "label": "High-VIX tilt (VIX > 80th pct -> 100% SPY, else 60/40)",
        "rule": "tilt",
        "citation": (
            "Bansal & Stivers (2023): month-end VIX above expanding 80th percentile -> 100% SPY; else 60% SPY / 40% SHY"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HighVIX": ["highvix_contra", "highvix_tilt", "highvix_contra_sahm", "highvix_tilt_sahm"]}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# cash (defensive) allocation is gated by the Sahm Rule recession indicator:
# the strategy only moves to cash when VIX is below its 80th percentile AND
# the Sahm Rule signals a recession; otherwise it holds the risk-on
# allocation (research/beargate_reentry/, Oct 2026: +0.7pp to +3.7pp CAGR
# across the 10 defensive algos, ~80% fewer false defensive months).
# Existing modes are untouched.
for _k in list(HIGHVIX_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(HIGHVIX_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    HIGHVIX_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg

WARMUP_DAYS = 252
PCT = 0.80


class HighVIX(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "HighVIX":
        key = mode.lower()
        if key not in HIGHVIX_MODE_REGISTRY:
            raise ValueError(f"Unknown HighVIX registry mode: {mode}")
        cfg = HIGHVIX_MODE_REGISTRY[key].copy()
        return HighVIX(mode=key, rule=cfg["rule"], config=cfg, **kwargs)

    def __init__(self, mode="highvix_contra", rule="contra", config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)
        self.mode = mode
        self.rule = rule
        self.config = config if config is not None else {}
        self.tickers = self.config.get("tickers", _TICKERS)

    def _compute_monthly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        eq = self.tickers["equity"]
        cash = self.tickers["cash"]
        vix = prices_daily[self.tickers["spot"]].astype(float)
        thresh = vix.expanding(min_periods=WARMUP_DAYS).quantile(PCT)

        def month_end(sr):
            m = sr.dropna().groupby(sr.dropna().index.to_period("M")).tail(1)
            return m[~m.index.duplicated(keep="last")]

        vix_m = month_end(vix)
        thresh_m = month_end(thresh).reindex(vix_m.index)

        cols = sorted({eq, cash})
        B = pd.DataFrame(0.0, index=vix_m.index, columns=cols)

        # Sahm gate (#78): the cash (defensive) allocation only applies when
        # the Sahm Rule signals a recession; otherwise hold the risk-on
        # allocation.
        sahm_gate = bool(self.config.get("sahm_gate", False))
        sahm_trig = None
        if sahm_gate:
            from data.sahm_gate import sahm_trigger_at

            sahm_trig = sahm_trigger_at(vix_m.index)

        for date in vix_m.index:
            vx, th = vix_m.loc[date], thresh_m.loc[date]
            if pd.isna(vx) or pd.isna(th):
                continue
            fear = vx > th
            if sahm_gate and not fear:
                # #78: gate the defensive (cash) leg on the Sahm Rule.
                fear = not bool(sahm_trig.get(date, False))
            if self.rule == "contra":
                row = {eq: 1.0, cash: 0.0} if fear else {eq: 0.0, cash: 1.0}
            elif self.rule == "tilt":
                row = {eq: 1.0, cash: 0.0} if fear else {eq: 0.6, cash: 0.4}
            else:
                raise ValueError(f"Unknown rule: {self.rule}")
            for t, w in row.items():
                B.loc[date, t] = w
        return B

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        monthly = self._compute_monthly_signals(prices_daily)
        first_sig = monthly.index[monthly.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        px = prices_daily[monthly.columns].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly.index.union(px.index).sort_values()
        B_d = monthly.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=monthly.columns)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    @staticmethod
    def _load_prices() -> pd.DataFrame:
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        vix = pd.read_csv(VIX_CACHE, index_col=0, parse_dates=True).sort_index().iloc[:, 0]
        if "SPY" not in px.columns or "SHY" not in px.columns:
            raise ValueError("taa_prices.csv missing SPY/SHY")
        out = px[["SPY", "SHY"]].join(pd.DataFrame({"^VIX": vix}), how="inner")
        return out.dropna(subset=["SPY", "^VIX"])

    def run(self, S, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices = HighVIX._load_prices()
    rows = []
    for mode in HIGHVIX_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = HighVIX.from_registry(mode)
            res = algo.run(prices)
            s = compute_stats(res.equity)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            n_eq = int((res.B["SPY"] > 0.99).sum()) if "SPY" in res.B else 0
            print(f"  full-equity months (SPY=100%): {n_eq} of {len(res.B)}")
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    out_path = os.path.join(DATA, "highvix_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
