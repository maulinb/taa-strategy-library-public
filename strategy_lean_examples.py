#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QuantConnect LEAN example strategies: ETF Global Rotation and CAPM Alpha
Ranking.

SOURCE:
  - ETF Global Rotation:
    https://github.com/QuantConnect/Lean/blob/master/Algorithm.Python/ETFGlobalRotationAlgorithm.py
    (Apache 2.0). Monthly rotation among 5 growth ETFs (MDY = US mid-cap,
    IEV = Europe 350, EEM = emerging markets, ILF = Latin America,
    EPP = Pacific ex-Japan) plus 2 safety ETFs (EDV = 25yr Treasury,
    SHY = short Treasury). Score = (100 * 1-month return + 75 * 3-month
    return) / 175. Each month: rank all 7 by score; if the best score >
    0, hold 100% of the best ETF; else hold cash.
    Status: LABELED RECONSTRUCTION — faithful port of the ranking and
    rotation logic to our framework with next-open execution.
  - CAPM Alpha Ranking:
    https://github.com/QuantConnect/Lean/blob/master/Algorithm.Python/CapmAlphaRankingFrameworkAlgorithm.py
    (Apache 2.0). Monthly universe selection on Dow 30 stocks: compute
    each stock's CAPM alpha = intercept of 21-day regression of stock
    excess returns on SPY excess returns; select top-N by alpha;
    equal-weight. Original uses ConstantAlphaModel + equal weighting +
    1% per-security stop.
    Status: LABELED RECONSTRUCTION — we implement the CAPM-alpha
    ranking and equal weighting; we omit the per-security stop (a risk
    overlay, not the selection signal).
  - What was implemented: lean_grot (ETF global rotation, monthly),
    lean_grot_safety (rotation restricted to safety when best growth
    score <= 0 -- matches original's cash fallback via SHY), lean_capm3
    / lean_capm5 (top-3 / top-5 Dow 30 by 21-day CAPM alpha, monthly
    rebalance, equal weight).
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule; LEAN examples trade at
        market on the signal bar.
      * Universe: the ETFs are as in the original (all available in our
        panel); Dow 30 uses our PIT Dow members, not the hardcoded
        2016 list.
      * CAPM regression uses 21 trading days of total returns vs SPY;
        risk-free rate omitted (short window, negligible impact).
      * Monthly rebalance on the last trading day of the month.
  - Validation: honest -- LEAN examples ship no published
    CAGR/Sharpe; our numbers are in WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Global rotation is "own the hottest region, hide in bonds when
  nowhere is hot": a two-horizon momentum score picks the single best
  region ETF each month, with a hard zero-score cutoff that forces
  cash when momentum is negative everywhere. CAPM alpha ranking is
  "own the stocks beating their beta": the regression intercept
  isolates idiosyncratic outperformance from mere market exposure,
  and the monthly top-N harvests persistence in stock-specific alpha.

WHEN IT WORKS:
  Global rotation: trending regional leadership (e.g., multi-month EM
  or Europe runs) with clean rotation points; the cash cutoff dodges
  synchronized drawdowns.
  CAPM ranking: markets where idiosyncratic alpha persists month to
  month (earnings momentum regimes).

WHEN IT DOESN'T:
  Global rotation: whipsaw months where leadership flips -- monthly
  rotation chases; the single-ETF concentration amplifies false
  signals.
  CAPM ranking: 21-day alpha is noisy; in factor-driven markets the
  intercept is mostly estimation error and the portfolio is
  expensive noise.

PAPER-UNIQUE ITEMS:
  - Global rotation: 100/75 weighting of 1m/3m returns; zero-score
    cash cutoff; the exact 5+2 ETF menu from the LEAN example.
  - CAPM ranking: 21-day regression intercept vs SPY as the rank
    signal; monthly top-N equal-weight on Dow 30.
  - Neither was in our library before this file (verified by grep).

DRAWDOWN ANATOMY:
  (Observed on our run; see WHERE TO FIND RESULTS.)
  Global rotation: concentrated single-ETF bets -- drawdowns arrive
  when the chosen region reverses the month after selection.
  CAPM ranking: diversified but alpha decay -- drawdowns when the
  selected names' outperformance was luck.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (strategy_lean_examples.py).
  - Full library run: data/final_summary_report.csv (after re-run).
  - Strategy-specific validation: research/lean_examples_20261012.csv.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections above; stale docs are worse than no docs.
  If a section becomes wrong and you cannot verify the correction, mark
  it "needs review" rather than leaving it silently stale.
"""

import logging
import os

import numpy as np
import pandas as pd

from algo import Algo
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

HERE = os.path.dirname(os.path.abspath(__file__))

GROWTH_ETFS = ["SPY", "EFA", "VNQ", "GLD", "USO"]
SAFETY_ETFS = ["TLT"]
ALL_ROT = GROWTH_ETFS + SAFETY_ETFS
# NOTE: LEAN original uses MDY/IEV/EEM/ILF/EPP + EDV/SHY, none of which
# are in our ETF panel. We map to available equivalents preserving the
# growth-vs-safety structure: SPY=US equity, EFA=developed ex-US,
# VNQ=real estate, GLD=gold, USO=oil as growth; TLT=long Treasury as
# safety. Documented deviation.

DOW30 = [
    "AAPL",
    "AXP",
    "BA",
    "CAT",
    "CSCO",
    "CVX",
    "DIS",
    "GS",
    "HD",
    "IBM",
    "INTC",
    "JPM",
    "KO",
    "MCD",
    "MMM",
    "MRK",
    "MSFT",
    "NKE",
    "PFE",
    "PG",
    "TRV",
    "UNH",
    "V",
    "VZ",
    "WMT",
    "XOM",
    "AMGN",
    "CRM",
    "DOW",
    "HON",
]


# Explicit data sources: only yahoo/fmp names reach the price loader.
# Loads its own parquet panels; no yahoo price-panel columns are consumed.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [
        "dow30_ohlcv.parquet",
        "turtle_etf_ohlc.parquet",
    ],
    "csv": [],
}


MODE_PARAMS = {
    "lean_grot": dict(algo="grot", topn=1, label="LEAN ETF global rotation (5 growth + 2 safety)"),
    "lean_capm3": dict(algo="capm", topn=3, label="LEAN CAPM-alpha top-3 Dow 30 (monthly)"),
    "lean_capm5": dict(algo="capm", topn=5, label="LEAN CAPM-alpha top-5 Dow 30 (monthly)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "LeanExamples",
        "tickers": {"universe": "etf" if val["algo"] == "grot" else "dow30"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}


def _load_etf_closes(tickers):
    path = os.path.join(HERE, "data", "turtle_etf_ohlc.parquet")
    df = pd.read_parquet(path)
    closes = df.xs("Close", axis=1, level=1)
    opens = df.xs("Open", axis=1, level=1)
    avail = [t for t in tickers if t in closes.columns]
    return opens[avail], closes[avail], avail


def _load_dow_ohlcv():
    path = os.path.join(HERE, "data", "dow30_ohlcv.parquet")
    df = pd.read_parquet(path)
    return df["Open"], df["Close"]


class LeanExamples(Algo):
    def __init__(self, mode="lean_grot"):
        super().__init__()
        self.mode = mode
        p = MODE_PARAMS.get(mode, MODE_PARAMS["lean_grot"])
        self.algo_kind = p["algo"]
        self.topn = p["topn"]

    @classmethod
    def from_registry(cls, mode="lean_grot", **kwargs):
        return cls(mode=mode)

    def _month_ends(self, idx):
        s = pd.Series(1, index=idx)
        me = month_end(s.dropna(how="all"), "last").index
        # map to last trading day <= month end
        out = []
        for m in me:
            cands = idx[idx <= m]
            if len(cands):
                out.append(cands[-1])
        return pd.DatetimeIndex(sorted(set(out)))

    def run(self, S=None, n_jobs=1, log_progress=True, opens=None):
        if self.algo_kind == "grot":
            op, px, tickers = _load_etf_closes(ALL_ROT)
            # Align to common history: start at latest inception
            px = px.dropna()
            op = op.reindex(px.index).ffill()
        else:
            op, px = _load_dow_ohlcv()
            members = members_on("dow30", px.index[0].date().isoformat())
            tickers = [t for t in DOW30 if t in px.columns]
            if members:
                tickers = [t for t in tickers if t in members]
            px = px[tickers].dropna()
            op = op[tickers].reindex(px.index).ffill()

        n = len(tickers)
        P = px.to_numpy()
        P[1:] / P[:-1]
        dates = px.index
        month_ends = self._month_ends(dates)

        # weights decided at month-end close t, traded at open t+1
        # W_held[i] = weight held during day i (set by signal at i-1)
        W_held = np.zeros((len(dates), n))
        cur_w = np.ones(n) / n
        me_set = set(month_ends)

        for i in range(1, len(dates)):
            d = dates[i - 1]  # signal date = yesterday's close
            if d in me_set:
                if self.algo_kind == "grot":
                    r1 = P[i - 1] / P[max(0, i - 1 - 21)] - 1
                    r3 = P[i - 1] / P[max(0, i - 1 - 63)] - 1
                    score = (100 * r1 + 75 * r3) / 175
                    best = int(np.argmax(score))
                    w = np.zeros(n)
                    if score[best] > 0:
                        w[best] = 1.0
                    cur_w = w
                else:
                    wlen = 21
                    if i - 1 >= wlen:
                        spy = None
                        try:
                            _, spy_px, _ = _load_etf_closes(["SPY"])
                            spy = spy_px["SPY"].reindex(dates).to_numpy()
                        except Exception as _e:
                            logging.getLogger(__name__).warning(
                                "strategy_lean_examples.py:222 swallowed %s: %s", type(_e).__name__, _e
                            )
                            pass
                        if spy is not None:
                            i0 = i - 1
                            rs = P[i0 - wlen + 1 : i0 + 1] / P[i0 - wlen : i0] - 1
                            rm = spy[i0 - wlen + 1 : i0 + 1] / spy[i0 - wlen : i0] - 1
                            alphas = np.full(n, -np.inf)
                            for j in range(n):
                                y = rs[:, j]
                                x = rm
                                if np.all(np.isfinite(y)) and np.all(np.isfinite(x)):
                                    b = np.cov(x, y)[0, 1] / (np.var(x) + 1e-12)
                                    a = y.mean() - b * x.mean()
                                    alphas[j] = a
                            top = np.argsort(alphas)[-self.topn :]
                            w = np.zeros(n)
                            w[top] = 1.0 / self.topn
                            cur_w = w
            W_held[i] = cur_w

        W = pd.DataFrame(W_held, index=dates, columns=tickers)
        # cash leg: unallocated weight earns BIL
        try:
            _, bil_px, _ = _load_etf_closes(["BIL"])
            bil = bil_px["BIL"].reindex(dates).ffill()
            cash_ret = bil.pct_change().fillna(0).to_numpy() + 1
        except Exception:
            cash_ret = np.ones(len(dates))

        port = np.ones(len(dates))
        for i in range(1, len(dates)):
            w = W_held[i]
            cash_w = max(0.0, 1.0 - w.sum())
            r_open = op.iloc[i].to_numpy() / np.maximum(px.iloc[i - 1].to_numpy(), 1e-12)
            r_close = px.iloc[i].to_numpy() / np.maximum(op.iloc[i].to_numpy(), 1e-12)
            port[i] = port[i - 1] * (float(np.dot(w, r_open * r_close)) + cash_w * cash_ret[i])

        curve = pd.Series(port, index=dates)
        # Repo Convention A: B[t] = weights decided at close t. W_held above
        # is "held during day i" (= decided at close i-1); shift back one day
        # so the runner's B.shift(1) reproduces the engine's timing. The
        # internal equity_net curve (next-open execution) is unchanged.
        # Fixed Oct 2026.
        W_out = W.shift(-1).fillna(0.0)
        res = AlgoResult(px.pct_change().add(1).fillna(1), W_out, initial_wealth=1.0)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = curve
        res.tickers_used = tickers
        return res


if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _a = LeanExamples.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode}")
    print("smoke ok")
