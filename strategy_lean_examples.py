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
    lean_grot_safety (same rotation, but when the best growth score
    is <= 0 it holds the safety ETF instead of cash, if the safety
    score is positive), lean_capm3 / lean_capm5 (top-3 / top-5 Dow 30
    by 21-day CAPM alpha, monthly rebalance, equal weight).
  - Deviations / reconstruction choices:
      * Next-OPEN execution per Maulin's rule; LEAN examples trade at
        market on the signal bar.
      * ETF menu: the original's MDY/IEV/EEM/ILF/EPP + EDV/SHY are not
        in our ETF panel. Mapped to SPY/EFA/VNQ/GLD/USO (growth) +
        TLT (safety) — the 5-growth + safety structure is preserved
        with ONE safety ETF instead of two; the cash leg is BIL total
        return (Adj Close from the same panel, carried as an explicit
        BIL column in B and X; fixed Nov 2026 — see KNOWN DISCREPANCY
        in Validation below). Before BIL's 2007-05-30 inception cash
        earns zero (no BIL series exists); no grot cash month falls
        before inception, so this never binds.
      * Universe: Dow 30 uses our PIT Dow members
        (members_on("dow30", signal_date) at each monthly signal) over
        the 53-name ever-member price panel — not a hardcoded list.
        (Corrected Nov 2026: an earlier version intersected a
        hardcoded list with membership at the single panel-start date,
        freezing a 26-stock universe for 2015-2026 and contradicting
        this bullet; CAPM results changed.)
      * CAPM regression uses 21 trading days of total returns vs SPY;
        risk-free rate omitted (short window, negligible impact).
      * Monthly rebalance on the last trading day of the month.
  - Validation: honest -- LEAN examples ship no published
    CAGR/Sharpe; our numbers are in WHERE TO FIND RESULTS.
    KNOWN DISCREPANCY (Nov 2026 cash-leg fix): every pre-fix figure
    was computed with a ZERO-YIELD cash leg -- BIL was absent from
    turtle_etf_ohlc.parquet, so the code fell back to cash_ret = 1.0,
    AND the runner computes returns from B/X (never reading the
    strategy's internal equity_net curve), so even a correct internal
    curve would not have reached the reported figures. The fix adds
    BIL to the panel builder (Adj Close total return -- raw Close is
    flat by construction, ~0%/yr) and carries cash as an explicit BIL
    column in B and X. Like-for-like on the Nov-10 panel: lean_grot
    8.58% -> 8.63%, lean_grot_safety 9.39% -> 9.44% (Sharpe 0.343 ->
    0.345 / 0.361 -> 0.363; MaxDD unchanged); CAPM modes unaffected
    (always fully invested). Attempt 33 recorded the pre-fix figures
    (8.71%/9.52% on the Nov-13 panel); corrected figures land on the
    next full-library run. Cash is rare here: 145 of 5180 days (2.8%)
    in 7 months (2008-11, 2018-03, 2020-11, 2022-07/09/10, 2023-03),
    earning 1.52%/yr annualized while in cash (flat-BIL counterfactual
    reproduces the pre-fix figures exactly).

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
    cash cutoff; the 5+2 ETF menu STRUCTURE from the LEAN example
    (tickers mapped to our panel — see Deviations).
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

# NOTE: there is deliberately NO hardcoded Dow-30 ticker list in this
# file. The CAPM modes take their universe from PIT membership
# (data.investable_universe.members_on("dow30", signal_date)) over the
# ever-member dow30_ohlcv panel. (A hardcoded list intersected at the
# panel-start date froze a 26-stock universe for 2015-2026 in an
# earlier version; removed Nov 2026.)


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
    "lean_grot": dict(algo="grot", topn=1, label="LEAN ETF global rotation (5 growth + 1 safety, mapped menu)"),
    "lean_grot_safety": dict(
        algo="grot_safety", topn=1, label="LEAN ETF global rotation, safety fallback (growth cold -> safety ETF)"
    ),
    "lean_capm3": dict(algo="capm", topn=3, label="LEAN CAPM-alpha top-3 Dow 30 (monthly, PIT members)"),
    "lean_capm5": dict(algo="capm", topn=5, label="LEAN CAPM-alpha top-5 Dow 30 (monthly, PIT members)"),
}

MODE_REGISTRY = {
    key: {
        "algo": "LeanExamples",
        "tickers": {"universe": "etf" if val["algo"].startswith("grot") else "dow30"},
        "params": {"mode": key},
        "description": val["label"],
    }
    for key, val in MODE_PARAMS.items()
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"LeanExamples": ["lean_grot", "lean_grot_safety", "lean_capm3", "lean_capm5"]}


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
        if self.algo_kind in ("grot", "grot_safety"):
            op, px, tickers = _load_etf_closes(ALL_ROT)
            # Align to common history: start at latest inception
            px = px.dropna()
            op = op.reindex(px.index).ffill()
            px_r, op_r = px, op
        else:
            op, px = _load_dow_ohlcv()
            # PIT Dow membership is applied per signal date inside the
            # loop (the docstring's contract). The price panel is the
            # 53-name ever-member panel; it is NOT truncated to a fixed
            # list or dropna'd (that would freeze the universe at the
            # panel-start membership and start the backtest at the
            # latest inception). Return accounting uses forward-filled
            # prices: a held name that stops trading freezes at its
            # last price until the next rebalance.
            tickers = [t for t in px.columns]
            px = px[tickers]
            op = op[tickers].reindex(px.index)
            px_r, op_r = px.ffill(), op.ffill()

        n = len(tickers)
        P = px.to_numpy()
        P[1:] / P[:-1]
        dates = px.index
        month_ends = self._month_ends(dates)

        # SPY (CAPM benchmark) loaded once, not per signal date.
        spy = None
        if self.algo_kind == "capm":
            try:
                _, spy_px, _ = _load_etf_closes(["SPY"])
                spy = spy_px["SPY"].reindex(dates).to_numpy()
            except Exception as _e:
                logging.getLogger(__name__).warning(
                    "strategy_lean_examples.py: SPY load failed: %s: %s", type(_e).__name__, _e
                )

        # weights decided at month-end close t, traded at open t+1
        # W_held[i] = weight held during day i (set by signal at i-1)
        W_held = np.zeros((len(dates), n))
        if self.algo_kind == "capm":
            # Warmup holding (until the first month-end signal):
            # equal weight over the PIT members at the panel start.
            m0 = members_on("dow30", dates[0].date().isoformat())
            cur_w = np.array([1.0 if t in m0 else 0.0 for t in tickers])
            cur_w = cur_w / cur_w.sum() if cur_w.sum() > 0 else np.ones(n) / n
        else:
            cur_w = np.ones(n) / n
        me_set = set(month_ends)

        for i in range(1, len(dates)):
            d = dates[i - 1]  # signal date = yesterday's close
            if d in me_set:
                if self.algo_kind in ("grot", "grot_safety"):
                    r1 = P[i - 1] / P[max(0, i - 1 - 21)] - 1
                    r3 = P[i - 1] / P[max(0, i - 1 - 63)] - 1
                    score = (100 * r1 + 75 * r3) / 175
                    w = np.zeros(n)
                    if self.algo_kind == "grot":
                        best = int(np.argmax(score))
                        if score[best] > 0:
                            w[best] = 1.0
                    else:
                        # grot_safety: hold the best growth ETF while
                        # its score is positive; when every growth score
                        # is <= 0, rotate to the best safety ETF (if its
                        # score is positive); otherwise cash.
                        g_idx = [j for j, t in enumerate(tickers) if t in GROWTH_ETFS]
                        s_idx = [j for j, t in enumerate(tickers) if t in SAFETY_ETFS]
                        best_g = max(g_idx, key=lambda j: score[j]) if g_idx else None
                        if best_g is not None and score[best_g] > 0:
                            w[best_g] = 1.0
                        elif s_idx:
                            best_s = max(s_idx, key=lambda j: score[j])
                            if score[best_s] > 0:
                                w[best_s] = 1.0
                    cur_w = w
                else:
                    wlen = 21
                    if i - 1 >= wlen and spy is not None:
                        # PIT Dow membership in force at the signal
                        # date d — not a fixed list (docstring contract).
                        members = members_on("dow30", d.date().isoformat())
                        cand = [j for j, t in enumerate(tickers) if t in members] if members else list(range(n))
                        i0 = i - 1
                        rs = P[i0 - wlen + 1 : i0 + 1] / P[i0 - wlen : i0] - 1
                        rm = spy[i0 - wlen + 1 : i0 + 1] / spy[i0 - wlen : i0] - 1
                        alphas = np.full(n, -np.inf)
                        for j in cand:
                            y = rs[:, j]
                            x = rm
                            if np.all(np.isfinite(y)) and np.all(np.isfinite(x)):
                                b = np.cov(x, y)[0, 1] / (np.var(x) + 1e-12)
                                a = y.mean() - b * x.mean()
                                alphas[j] = a
                        finite = [j for j in cand if np.isfinite(alphas[j])]
                        if finite:
                            top = sorted(finite, key=lambda j: alphas[j])[-self.topn :]
                            w = np.zeros(n)
                            w[top] = 1.0 / len(top)
                            cur_w = w
            W_held[i] = cur_w

        W = pd.DataFrame(W_held, index=dates, columns=tickers)
        # cash leg: unallocated weight earns the BIL TOTAL return.
        # BIL's price is flat by construction (its yield is paid out as
        # monthly distributions), so the raw Close return is ~0% -- the
        # cash leg must use Adj Close, which reinvests distributions.
        # BIL lives in turtle_etf_ohlc.parquet (pull_turtle_etf_ohlc.py
        # downloads it; added to the basket Nov 2026). Before BIL's
        # 2007-05-30 inception there is no BIL series and cash earns
        # zero (ffill leaves NaN -> pct_change fillna(0)); disclosed
        # limitation, see docstring. If BIL is missing entirely, fall
        # back to zero-yield cash with a LOUD warning -- the silent
        # version of this fallback hid the defect until Nov 2026.
        try:
            _df = pd.read_parquet(os.path.join(HERE, "data", "turtle_etf_ohlc.parquet"))
            bil = _df.xs("Adj Close", axis=1, level=1)["BIL"].reindex(dates).ffill()
            cash_ret = bil.pct_change().fillna(0).to_numpy() + 1
            # Price relatives for the BIL column of X (below): 1.0 before
            # BIL inception (no series) and on the first valid day.
            bil_rel = bil.pct_change().add(1).fillna(1.0)
        except Exception as _e:
            logging.getLogger(__name__).warning(
                "strategy_lean_examples.py: BIL cash leg unavailable (%s: %s); cash earns zero",
                type(_e).__name__,
                _e,
            )
            cash_ret = np.ones(len(dates))
            bil_rel = pd.Series(1.0, index=dates)

        port = np.ones(len(dates))
        for i in range(1, len(dates)):
            w = W_held[i]
            cash_w = max(0.0, 1.0 - w.sum())
            r_open = op_r.iloc[i].to_numpy() / np.maximum(px_r.iloc[i - 1].to_numpy(), 1e-12)
            r_close = px_r.iloc[i].to_numpy() / np.maximum(op_r.iloc[i].to_numpy(), 1e-12)
            # Names with no price yet (pre-listing rows of the capm
            # ever-member panel) contribute a flat relative; their
            # weight is zero then, but 0 * NaN would poison the curve.
            r_open = np.where(np.isfinite(r_open), r_open, 1.0)
            r_close = np.where(np.isfinite(r_close), r_close, 1.0)
            port[i] = port[i - 1] * (float(np.dot(w, r_open * r_close)) + cash_w * cash_ret[i])

        curve = pd.Series(port, index=dates)
        # Repo Convention A: B[t] = weights decided at close t. W_held above
        # is "held during day i" (= decided at close i-1); shift back one day
        # so the runner's B.shift(1) reproduces the engine's timing. The
        # internal equity_net curve (next-open execution) is unchanged.
        # Fixed Oct 2026.
        W_out = W.shift(-1).fillna(0.0)
        # Framework-native cash leg: the runner computes returns as
        # (B.shift(1) * (X - 1)).sum() and never reads the strategy's
        # internal equity_net curve, so an unallocated weight earns zero
        # in the REPORTED figures unless cash is an explicit B/X column
        # -- that is what made every pre-Nov-2026 figure zero-yield cash
        # even though equity_net modeled BIL. The BIL column of B is the
        # cash weight (same Convention-A shift as the ETF columns); the
        # BIL column of X is the Adj Close total-return relative. Rows
        # then sum to 1.0, including fully-cash months. (The runner's
        # _append_missing_relatives only fills X columns that are
        # missing, so carrying BIL in X ourselves is what is used.)
        W_out["BIL"] = (1.0 - W.sum(axis=1)).shift(-1).fillna(0.0)
        X = px_r.pct_change().add(1).fillna(1)
        X["BIL"] = bil_rel.reindex(dates).fillna(1.0)
        res = AlgoResult(X, W_out, initial_wealth=1.0)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = curve
        res.tickers_used = list(tickers) + ["BIL"]
        return res


if __name__ == "__main__":
    for _smoke_mode in MODE_REGISTRY:
        _a = LeanExamples.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode}")
    print("smoke ok")
