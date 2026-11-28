#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Excess Bond Premium Recession-Risk Timing -- LOCAL BUILD
=========================================================

LOCAL RESEARCH BUILD ONLY. Not pushed.

This file implements a trading translation of the excess
bond premium (EBP) recession-risk work of Gilchrist &
Zakrajsek (2012) as published monthly by the Federal Reserve
(Favara et al. 2016 FEDS Note and the accompanying ebp_csv.csv
release). Modes are variants of one algorithm/paper family;
other papers live in separate files (MP structural principle,
2026-10-10). The papers publish a recession-risk probability,
not a trading rule: every threshold and weighting below is
labelled TRANSLATION.

DATA (inspected 2026-10-10): the Fed file ebp_csv.csv has
columns date (month start), gz_spread, ebp, est_prob and,
in the cached pull, 645 monthly rows 1973-01-01 ->
2026-09-01 with est_prob in [0.014, 0.999]. Downloads are
cached as data_cache/ebp_csv.csv next to this file.

PUBLICATION LAG -- EXACT RULE (ASSUMPTION A2): the monthly
series is revised and released with delay, so the value
dated month m is treated as tradable only from the
month-end signal in month m+1. Concretely, a signal decided
at the close of month T uses est_prob of month T-1 (the
latest reference month whose lagged release precedes T's
close), and -- via the repo B.shift(1) convention -- that
signal is held during month T+1. Example: the signal at
2020-01-31 uses est_prob dated 2019-12-01 and is held
through February 2020. No signal ever uses its own month's
est_prob, and no vintage history is assumed: the current
revised series is simply lagged one month, a conservative
stand-in for true real-time vintages.

MODES (all monthly, SPY risky leg)
----------------------------------
  ebp_regime      TRANSLATION threshold: lagged est_prob
                  < 0.50 -> 100% SPY, otherwise 100% IEF.
                  0.50 is the natural majority-probability
                  cut; the Fed publishes no such rule.
  ebp_regime_bil  Same threshold rule with BIL as the
                  defensive leg instead of IEF (same chassis;
                  sample starts at BIL inception, so it is
                  shorter -- see TIMING).
  ebp_gradual     TRANSLATION weighting: SPY weight =
                  1 - lagged est_prob (IEF takes the rest),
                  so exposure falls smoothly as estimated
                  recession risk rises. Not a paper rule.

TIMING (repo convention): monthly signals are computed at
month-end close t and earn from t+1. run_daily_direct()
returns signal-date weights in B; the repo runner's
B.shift(1) turns them into holdings. Sample start: SPY
first traded 1993-01-29, so no earlier trading is possible;
each mode starts at the first month-end where SPY and its
defensive leg both trade (IEF: 2002-07-26 inception, so
effectively August 2002 signals; BIL: 2007-05-25). Following
the task instruction, the sample simply starts when all legs
trade and states that date, rather than holding 0% cash
before the defensive ETF existed.

SOURCE:
  - Paper/site: Gilchrist & Zakrajsek (2012), "Credit Spreads and
    Business Cycle Fluctuations"; Fed EBP series per Favara et al.
    (2016) FEDS Note and the ebp_csv.csv release.
  - Status: local research build (NOT pushed) — the papers publish a
    recession-risk probability, NOT a trading rule. Every threshold
    and weighting here is labeled TRANSLATION, not paper spec.
  - What we implemented: 3 modes on lagged est_prob — ebp_regime
    (prob<0.5 -> SPY else IEF), ebp_regime_bil (BIL defense),
    ebp_gradual (SPY weight = 1 - prob).
  - Deviations: 0.50 threshold and 1-prob weighting are our
    translation choices; the 1-month publication lag (A2) is a
    conservative stand-in for true real-time vintages (no vintage
    history assumed).
  - Validation: none on file [needs review].

ALGORITHM INTUITION:
  The excess bond premium (credit spread minus expected default loss)
  is a forward-looking gauge of financial-intermediary risk appetite.
  When it spikes, recession risk is high and equity exposure should
  fall; when it is tame, stay long equities.

WHEN IT WORKS:
  Credit-led downturns (2008, 2020): EBP spikes well before equities
  bottom, giving an early defensive signal.

WHEN IT DOESN'T:
  Non-credit shocks (e.g. 2022 rate shock) where spreads stay calm
  while equities fall; false positives where EBP spikes but no
  recession follows (whipsaw into defense).

PAPER-UNIQUE ITEMS:
  Uses the Fed's published est_prob series (not a reconstructed
  spread); the 1-month lag rule (signal at T uses T-1 value) is the
  file's key anti-lookahead device; revised (not vintage) series used
  — a conservative approximation, disclosed in A2.

DRAWDOWN ANATOMY:
  - No measured drawdown episodes recorded for this implementation yet
    [needs review].

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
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

import os
import sys

import numpy as np
import pandas as pd

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "IEF", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["ebp_csv.csv"],
}

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from algo import Algo  # noqa: E402
    from result import AlgoResult  # noqa: E402
except ImportError:  # repo root holds algo.py/result.py
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _root not in sys.path:
        sys.path.insert(0, _root)
    from algo import Algo  # noqa: E402
    from result import AlgoResult  # noqa: E402

CITATIONS = {
    "Gilchrist_Zakrajsek_2012": (
        "Gilchrist, S. & Zakrajsek, E., 'Credit Spreads and "
        "Business Cycle Fluctuations', American Economic "
        "Review 102(4), 2012, pp. 1692-1720 (SSRN 1833158). "
        "Source of the excess bond premium: the component of "
        "credit spreads not explained by issuer-level expected "
        "default, shown to forecast real activity. Rule taken "
        "here: the published EBP-based recession-risk state "
        "only (see Favara et al.); the AER paper itself "
        "contains no SPY/IEF trading rule. Changes: the "
        "probability is mapped to allocations by the "
        "TRANSLATION rules in MODES (ASSUMPTIONS A3-A4) and "
        "lagged per A2."
    ),
    "Favara_et_al_2016": (
        "Favara, G., Gilchrist, S., Lewis, K. F. & "
        "Zakrajsek, E., 'Recession Risk and the Excess Bond "
        "Premium', FEDS Notes, Board of Governors of the "
        "Federal Reserve System, 2016. Data: "
        "https://www.federalreserve.gov/econres/notes/"
        "feds-notes/ebp_csv.csv (columns date, gz_spread, "
        "ebp, est_prob; inspected 2026-10-10). Rule taken "
        "here: est_prob, the model-implied probability that "
        "real activity contracts over the following year, is "
        "used as the monthly recession-risk state. The Note "
        "publishes the probability, not a trading threshold; "
        "the 0.50 cut and the 1-est_prob weighting are "
        "translations labelled in MODES."
    ),
}

ASSUMPTIONS = [
    "A1 (ETF translation): risky leg SPY; defensive leg IEF "
    "(ebp_regime, ebp_gradual) or BIL (ebp_regime_bil). "
    "Weights sum to 1, no leverage. Input prices are "
    "total-return adjusted closes as supplied by the repo "
    "runner.",
    "A2 (publication lag, exact): est_prob dated month m "
    "becomes usable at the month-end signal of month m+1; "
    "a signal at month-end T therefore reads month T-1 "
    "and is held during T+1 (see header example). This "
    "one-month lag on the revised series is a conservative "
    "stand-in for the Fed's real-time release schedule; "
    "true vintage data are not available in the release.",
    "A3 (threshold translation): ebp_regime / "
    "ebp_regime_bil switch fully at lagged est_prob = "
    "0.50. The majority-probability cut is the most "
    "literal reading of a published probability, but it "
    "remains a translation: neither cited paper proposes "
    "trading at 50%.",
    "A4 (gradual translation): ebp_gradual sets SPY weight "
    "= 1 - lagged est_prob, IEF = lagged est_prob. This "
    "linear map is the file's own translation variant, "
    "included because a probability is naturally a weight; "
    "it is not in either paper.",
    "A5 (sample start): signals require SPY and the "
    "mode's defensive leg to both trade; the sample "
    "starts at the first qualifying month-end (declared "
    "in results), not at EBP's 1973 start and not with a "
    "0%-cash placeholder before the defensive ETF existed.",
    "A6 (missing data): a month-end whose lagged est_prob "
    "is missing produces no new signal; the previous "
    "signal is carried by the repo forward-fill of "
    "signal-date rows, as in the other monthly files.",
]

THRESHOLD = 0.50  # A3 (translation)
LAG_MONTHS = 1  # A2

# Per-algorithm ticker roles — the single place to update tickers for the
# EBP strategy. Each registry entry carries its own "tickers" dict
# (role -> ticker string). Algo logic reads tickers from
# self.config["tickers"], never from literals.

_HERE = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_CACHE = os.path.join(_HERE, "data_cache")
EBP_URL = "https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv"

EBP_MODE_REGISTRY = {
    "ebp_regime": {
        "label": "EBP regime (translation): lagged est_prob "
        "<0.50 -> SPY else IEF (Gilchrist-Zakrajsek; "
        "Favara et al. data; lag A2)",
        "tickers": {"risky": "SPY", "defensive": "IEF"},
    },
    "ebp_regime_bil": {
        "label": "EBP regime, BIL defensive (translation): lagged est_prob <0.50 -> SPY else BIL",
        "tickers": {"risky": "SPY", "defensive": "BIL"},
    },
    "ebp_gradual": {
        "label": "EBP gradual (translation): SPY = 1 - lagged est_prob, rest IEF",
        "tickers": {"risky": "SPY", "defensive": "IEF"},
    },
}

MODE_PARAMS = {k: {"tickers": list(v["tickers"].values())} for k, v in EBP_MODE_REGISTRY.items()}


def load_ebp(cache_dir=None, allow_download=True):
    """Fed EBP release as a DataFrame indexed by month start.

    Columns: gz_spread, ebp, est_prob. Cached at
    data_cache/ebp_csv.csv next to this file; downloaded
    with a browser User-Agent (the Fed endpoint rejects
    default agents) when no cache exists.
    """
    cache_dir = cache_dir or _DEFAULT_CACHE
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, "ebp_csv.csv")
    if not os.path.exists(path):
        if not allow_download:
            raise RuntimeError("EBP cache missing: " + path)
        import urllib.request

        req = urllib.request.Request(EBP_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        with open(path, "wb") as f:
            f.write(data)
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    return df.set_index("date").sort_index()


class EbpAlgo(Algo):
    """EBP recession-risk timing (translation rules A3-A4)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="ebp_regime", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in EBP_MODE_REGISTRY:
            raise ValueError(f"Unknown ebp mode: {mode}")
        self.mode = mode
        self.config = config if config is not None else {}
        self.tickers = list(MODE_PARAMS[mode]["tickers"])
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="ebp_regime", **kwargs):
        if mode not in EBP_MODE_REGISTRY:
            raise ValueError(f"Unknown ebp mode: {mode}. Available: {list(EBP_MODE_REGISTRY)}")
        cfg = EBP_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _monthly_weights(self, px: pd.DataFrame, ebp: pd.DataFrame):
        tickers = self.config["tickers"]
        _RISKY, _DEF = tickers["risky"], tickers["defensive"]
        cols = list(self.tickers)
        defensive = _DEF
        periods = px.index.to_period("M")
        month_end_dates = px.groupby(periods).tail(1).index
        prob_by_period = ebp["est_prob"].copy()
        prob_by_period.index = prob_by_period.index.to_period("M")

        B_m = pd.DataFrame(0.0, index=month_end_dates, columns=cols)
        diag = pd.DataFrame(index=month_end_dates, columns=["ref_period", "est_prob_lagged", "w_spy"], dtype=float)
        diag["ref_period"] = None

        for date in month_end_dates:
            ref = date.to_period("M") - LAG_MONTHS  # A2
            diag.loc[date, "ref_period"] = str(ref)
            p = prob_by_period.get(ref, np.nan)
            diag.loc[date, "est_prob_lagged"] = p
            if pd.isna(p):
                continue
            if self.mode == "ebp_gradual":
                w_spy = float(np.clip(1.0 - p, 0.0, 1.0))  # A4
            else:
                w_spy = 1.0 if p < THRESHOLD else 0.0  # A3
            diag.loc[date, "w_spy"] = w_spy
            B_m.loc[date, _RISKY] = w_spy
            B_m.loc[date, defensive] = 1.0 - w_spy
        return B_m, diag

    def run_daily_direct(self, prices_daily, ebp_frame=None, initial_wealth=1.0):
        px_all = prices_daily[self.tickers].sort_index()
        # A5: start when all legs of this mode trade.
        both = px_all.notna().all(axis=1)
        if not both.any():
            raise ValueError("No date where all mode legs trade")
        px = px_all.loc[both.idxmax() :].ffill()
        if ebp_frame is None:
            ebp_frame = load_ebp()
        B_m, diag = self._monthly_weights(px, ebp_frame)

        B_sig = B_m.reindex(px.index, method="ffill").fillna(0.0)
        active = B_m.sum(axis=1) > 1e-12
        if not active.any():
            raise ValueError("No valid monthly signals (EBP lag?)")
        first_sig = active.idxmax()
        B_sig = B_sig.loc[first_sig:]

        X = px.loc[B_sig.index, B_sig.columns].pct_change().add(1.0)
        X = X.fillna(1.0)

        res = AlgoResult(X, B_sig, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.monthly_weights = B_m
        res.monthly_diagnostics = diag
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Repo runner pattern: algo.run(Close frame) delegates to
        # run_daily_direct; the runner applies B.shift(1).
        return self.run_daily_direct(S)


MODE_REGISTRY = {k: EbpAlgo for k in EBP_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"EbpAlgo": ["ebp_regime", "ebp_regime_bil", "ebp_gradual"]}


def main():
    import yfinance as yf

    tickers = sorted({t for m in EBP_MODE_REGISTRY for t in EBP_MODE_REGISTRY[m]["tickers"].values()})
    px = yf.download(tickers, start="2002-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    ebp = load_ebp()
    for mode in EBP_MODE_REGISTRY:
        algo = EbpAlgo.from_registry(mode)
        res = algo.run_daily_direct(px.ffill(), ebp_frame=ebp)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + port).cumprod()
        yrs = len(port) / 252.0
        cagr = equity.iloc[-1] ** (1 / yrs) - 1
        print(f"{mode:14s} CAGR {cagr:6.2%}  {equity.index[0].date()}->{equity.index[-1].date()}")


if __name__ == "__main__":
    main()
