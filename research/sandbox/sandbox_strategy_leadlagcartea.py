#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lead-Lag (Levy-area) portfolio — Cartea, Cucuringu & Jin (J. Empirical
Finance 89, Nov 2026, Article 101775).

Pairwise Levy-area (ordered level-2 signature) + cross-correlation ranks
~500 stocks from leaders to followers; the followers are traded long/short
on the leaders' previous-day return, financed with an offsetting SPY
position so the portfolio is zero-initial-value. Re-ranked and rebalanced
daily. DAILY cadence by design (the paper's whole point is that the edge
is a next-day slow-diffusion effect) — this is a deliberate deviation from
the repo's usual month-end-signal convention.

SOURCE:
  - Cartea, Alvaro, Mihai Cucuringu & Qi Jin, "Detecting lead-lag
    relationships in stock returns and portfolio strategies", Journal of
    Empirical Finance 89 (Nov 2026), Article 101775 (open access).
    SSRN 4599565 (2023 draft, last revised May 2026):
    https://ssrn.com/abstract=4599565
  - Full text verified verbatim from the authors' DPhil thesis (Qi Jin,
    University of Oxford, July 2025), Chapter 4, via the Oxford ORA
    repository — same Algorithm 1, Tables 4.1/4.5/4.7 and Section 4.4.1
    as the published paper. Read Oct 28, 2026.
  - Replication status: LABELED RECONSTRUCTION. The construction is
    fully specified in the paper (Algorithm 1 + Sections 4.2/4.3/4.4),
    and the implementation below was validated end-to-end on synthetic
    data with a KNOWN lead-lag structure (see _synthetic_check in the
    module notes): the ranking recovers 19/20 true leaders and 19/20
    true followers, the signal orientation earns strongly positive
    returns, and flipping the signal flips the sign exactly. But the
    faithful window (daily CRSP 1963-2022, top-quartile market cap of
    ALL listed US stocks) is DATA-BLOCKED, so our numbers come from a
    short S&P 500 window instead (see deviations).
  - What was implemented: Algorithm 1 ("global" portfolio) exactly as
    written — 60-day lookback, returns standardized to zero mean/unit
    variance over the window, pairwise Levy area as the test statistic,
    rank by the stock's mean pairwise score, top 20% leaders / bottom
    20% followers, signal = sign of the leaders' equal-weighted mean
    RAW return on the prior day, portfolio return = sign * (followers'
    mean raw return - SPY return) that day, re-ranked and rebalanced
    every day at the close auction. Plus the paper's own variants:
    30-day window, 40/40 split (App. A.6), the Avg Cross-Cor (C2)
    ranking, and the weekly-frequency version (Table 4.5).
  - Deviations:
    (D1) WINDOW: paper 1963-2022 (60 years, CRSP); ours 2016-01-01 to
    2026-10-09 (10.8 years, 2,709 sessions). The GFC, dot-com, 1970s-90s
    and the paper's whole 1963-2015 history are NOT in our window.
    Direct comparison of headline numbers is indicative only.
    (D2) UNIVERSE: paper uses, each day, the top 25th percentile by
    market cap of ALL NYSE/Amex/NASDAQ stocks (~593 names in the 2010s)
    with no missing returns in the prior 60 days. Ours uses PIT S&P 500
    members (~500 names) with no missing returns in the prior 60 days.
    No shares-outstanding data exists in the repo, so market-cap
    ranking is impossible here. Direction of bias: the S&P 500 is the
    most liquid, most covered slice of the market — exactly where slow
    information diffusion should be WEAKEST (the paper's own Section
    4.4.3 finds lower Sharpe on more-liquid subsets). Our numbers are
    therefore a lower bound on the paper's effect in a broad universe,
    not an apples-to-apples replication. One data-hygiene rule on top:
    names whose 60-day return window has ZERO variance (frozen FMP
    price, e.g. post-acquisition/delisting — 170 of 195 sessions in
    2026, max 2 names/day) are excluded from ranking, because their
    standardized returns are undefined; the paper's CRSP data has no
    such case.
    (D3) PRICES: paper uses CRSP total returns (dividends included).
    Ours uses FMP split-adjusted closes, price-only (no dividends), for
    stocks and for SPY (data/spy_daily.parquet). The dividend yield
    (~1.5%/yr, ~0.6 bp/day) enters the market leg directly; because the
    signal sign flips on ~56% of days the bias roughly cancels in the
    spread, and it is second-order next to the cost drag.
    (D4) LEVY-AREA DISCRETIZATION: the thesis defines the Levy area via
    iterated integrals (A.4); for the piecewise-linear return path this
    equals the trapezoidal form A_ij = 1/2 * sum_k (x^i_{k-1} x^j_k -
    x^j_{k-1} x^i_k) on standardized returns, which is what is
    implemented (one matmul per day). The arXiv summary of the same
    method prints a left-point discretization that differs by O(1)
    boundary terms against an O(w) sum; the ranking is unaffected.
    (D5) RANKING ORIENTATION: the thesis says "sort by the column mean
    of C" while its Theorem 1 pins A_{leader,follower} > 0, i.e. the
    leader's ROW mean is high. With a skew-symmetric matrix the two
    differ only by sign; the implementation ranks by the ROW mean
    (mean of A_{j,i} over i = how much j leads others), which is the
    orientation the theorem supports. Verified on synthetic data.
    (D6) AVG CROSS-COR (C2): the thesis's eq. (4.3) is garbled in the
    PDF text layer; the implemented reading is C2(A,B) =
    max_{l in 1..10} Corr(R_A,t, R_B,t+l) - max_{l in 1..10}
    Corr(R_A,t, R_B,t-l), i.e. best negative-lag minus best
    positive-lag cross-correlation, lag 0 EXCLUDED (including it would
    make C2 ~ 0 for most pairs because the contemporaneous market
    correlation dominates both maxima), lags capped at +/-10 days
    (paper: T = lookback window = 60; at lag 60 the overlap is zero
    and the sample correlation is pure noise, so the cap is the only
    statistically sound reading). Labelled approximate.
    (D7) WEEKLY MODE: the paper aggregates daily returns to weekly and
    runs Algorithm 1 "as before"; implemented as w = 60 WEEKS of
    Friday-to-Friday compounded returns, ranked and rebalanced weekly.
    The alternative reading (w = 12 weeks ~= 60 trading days) is NOT
    implemented; see the spec.
    (D8) COST MODEL: the paper charges daily cost = (per-dollar
    execution cost) x (daily turnover ratio, eq. 4.7, both legs), which
    reproduces its stated break-evens (profitable at <= 7 bp, Sharpe >
    1 at <= 4 bp). That accounting is ambiguous by a factor of 2
    against a strict gross-exposure reading (return is quoted per $1
    of long notional on a $1-long/$1-short, $2-gross portfolio); the
    conservative x2 variant is reported alongside the headline net
    for levy60 so the reader sees both.
    (D9) BENCHMARKS NOT BUILT: the paper's Market-Cap and Turnover
    benchmark portfolios need market cap / shares outstanding /
    turnover data that do not exist in the repo; the clustered
    (spectral/Hermitian, 12 blocks) and intermediate-lead-lag (Q1->Q2
    ->Q3->Q4, Sec. 4.4.4) variants are not built either. The file
    therefore tests the paper's core claim (the data-driven Levy
    portfolio), not its benchmarks.
  - Validation (PAPER, 1963-2022, Table 4.1 Panel A, gross of costs):
    Levy-area 24.87%/yr, 8.82 bp/day, daily vol 0.59%, Sharpe 2.38,
    MaxDD -24.67%. Avg Cross-Cor 27.97%/yr, Sharpe 2.21, MaxDD
    -28.64%. Max Cross-Cor 19.69%/yr, Sharpe 2.37, MaxDD -16.90%.
    Market-Cap benchmark 6.15%/yr, Sharpe 0.75, MaxDD -63.40%.
    Turnover benchmark 7.60%/yr, Sharpe 1.37. Clustered Levy-area
    (Panel B) 17.50%/yr, Sharpe 2.43, MaxDD -12.28%. Frequency ladder
    (Table 4.5, Levy): daily 24.87%/2.38, bidiurnal 11.02%/1.23,
    weekly 12.33%/1.22, biweekly 8.37%/0.95, triweekly 7.30%/0.87,
    monthly 7.81%/0.86. Turnover (Table 4.7, Levy): mean daily
    turnover 111.3%, composition change 23.6%, sign flips 50.4% of
    days. Costs (Sec. 4.4.1, Fig. 4.6): data-driven portfolios stay
    profitable at per-dollar execution cost <= 7 bp and keep Sharpe >
    1 at <= 4 bp; industry standard < 3 bp/dollar for large caps.
  - Validation (OURS, 2016-01-01 to 2026-10-09; run Oct 28, 2026):
    levy60 GROSS 1.94%/yr, Sharpe 0.24, MaxDD -28.64%, +0.96 bp/day,
    daily vol 0.63%; NET at 3 bp/dollar -6.69%/yr (Sharpe -0.65),
    net at 1 bp -1.02% (-0.05), break-even ~0.8 bp/dollar.
    Turnover 117.0% (paper 111.3%), sign flips 56.3% (paper 50.4%),
    composition change 16.5% (paper 23.6%). The MECHANICS replicate
    (turnover, flip rate, and daily vol 0.63% vs paper 0.59% all
    match); the SIGNAL does not: our mean return is 0.96 vs 8.82
    bp/day. Other modes (gross / net at 3 bp): levy30 3.86% / -5.27%
    (Sharpe 0.43, best mode), levy40 -0.17% / -8.50% (0.02),
    avgcorr60 0.99% / -7.08% (0.15), levy_weekly -4.41% / -6.05%
    (-0.42 — negative even BEFORE costs, as the paper's frequency
    ladder predicts for slower rebalancing). Verdict: HONEST
    NEGATIVE in the feasible window — see below.

ALGORITHM INTUITION:
  Information reaches some stocks before others: a stock that reacts
  fast to a common factor moves today, a slow one moves tomorrow.
  The Levy area of the two stocks' standardized-return paths is (up
  to boundary terms) the antisymmetrized lag-1 cross-moment,
  sum_t (r^j_t r^i_{t-1} - r^i_t r^j_{t-1}): if i's moves are
  followed by j's, the first term dominates and the area is positive.
  The paper's Theorem 1 proves the expected area is proportional to
  the leader's factor loading times the follower's LAGGED loading,
  and zero when the lag is not 1 — so the area detects linear AND
  nonlinear one-day lead-lag, where plain lagged correlation is
  swamped by the contemporaneous market move. Averaging a stock's
  pairwise areas against all others gives a leadership score; the
  bet is that leadership persists for one more day (short-term
  momentum of the lead-lag relationship itself). Trade the followers
  in the direction the leaders just moved, hedge with SPY, and the
  portfolio earns the followers-minus-market spread the leaders
  predicted. The bet is on slow information diffusion, not on any
  stock's own momentum.

WHEN IT WORKS:
  In the paper's 60-year CRSP sample the effect is large and
  persistent: 24.87%/yr gross at Sharpe 2.38, with the daily
  frequency beating every slower frequency (the slow-diffusion
  hypothesis). In OUR window the gross return is positive in 7 of
  11 years and best in stress years with sharp factor moves — 2020
  +20.1% gross (COVID crash + rebound: leaders' moves were large
  and followers lagged by a full day) and 2016 +12.9% / 2023 +13.1%.
  The mechanism is intact (turnover, flip rate and volatility all
  match the paper); it pays when the cross-section actually
  disagrees about the factor for a day.

WHEN IT DOESN'T:
  Our 2016-2026 S&P 500 window, flatly: gross +1.94%/yr at Sharpe
  0.24, and net of any realistic cost it loses money (break-even
  ~0.8 bp/dollar vs the ~3 bp industry standard; at 3 bp it is
  -6.69%/yr, Sharpe -0.65). Losing years gross: 2019 -7.7%, 2021
  -7.7%, 2025 -1.3%, 2026 -14.6% YTD (the worst year in the window,
  and the driver of the -28.64% MaxDD). The weekly variant is
  negative even gross (-4.41%/yr), and widening the follower set to
  40/40 kills the edge entirely (-0.17%/yr gross) — the signal, such
  as it is, lives only in the extreme leaders/followers. Three
  structural reasons, all in the paper's own terms:
  (1) UNIVERSE: the S&P 500 is the most liquid, most analyst-covered
  slice of the market — the paper's Section 4.4.3 shows the edge
  shrinks on more-liquid subsets, and 2016-2026 is the HFT era in
  which the paper itself documents information diffusing within the
  day (its daily-vs-weekly edge emerged as trading got faster).
  (2) TURNOVER: the signal flips sign on 56% of days, so the whole
  book turns over ~117% of value per day; at 3 bp/dollar that is a
  ~8.8 pp/yr drag against a 1.9% gross return. The gross edge would
  have to be ~9x larger to survive costs, as it was in 1963-2022.
  (3) WINDOW: our 11 years exclude every regime in which the paper's
  edge was largest. This is a failure of the effect in the feasible
  modern large-cap window, not of the implementation — the synthetic
  check and the matching turnover/vol diagnostics rule out a sign or
  construction error.

PAPER-UNIQUE ITEMS:
  - Pairwise score: Levy area of STANDARDIZED returns (zero mean,
    unit variance over the lookback window) — not of prices, not of
    raw returns. Discrete form (trapezoidal): A_ij = 1/2 * sum_k
    (x^i_{k-1} x^j_k - x^j_{k-1} x^i_k).
  - Ranking: mean pairwise score per stock ("column average" in the
    paper; row mean in our orientation — same ranking up to sign);
    top 20% leaders, bottom 20% followers; alternatives 40/40
    (App. A.6) and SpringRank/Serial/SyncRank (App. A.4, all worse
    than column average except SpringRank ~= same).
  - Lookback w = 60 trading days ("previous 30 to 60 days" in Sec.
    4.2.4; 60 is the headline value); stocks need complete returns
    over the window; universe re-selected daily (top-quartile market
    cap in the paper, PIT S&P 500 here).
  - Signal: sign of the leaders' equal-weighted mean RAW return on
    day t-1 (>= 0 buys the followers); portfolio return on day t =
    sign * (followers' mean raw return - SPY return). Zero initial
    value: $1 long / $1 short (SPY), $2 gross.
  - Execution at the close auction (no bid-offer spread there, Sec.
    4.4.1); re-ranked and rebalanced DAILY — the paper's frequency
    ladder (Table 4.5) is the evidence for slow diffusion.
  - Turnover (eq. 4.7): TVR_t = sum_i |d_i^t - d_i^{t-1}| /
    sum_i |d_i^{t-1}| over dollar values held, both legs; a sign flip
    gives TVR = 2 by construction. Cost per day = per-dollar cost x
    TVR. Paper break-evens: profitable <= 7 bp, Sharpe > 1 at <= 4 bp.
  - Clustered variant (12 blocks, spectral/Hermitian) and the
    intermediate Q1->Q2->Q3->Q4 chain (Sec. 4.4.4) exist in the paper
    but are NOT built here (see D9).
  - No stop loss, no volatility targeting, no transaction-cost model
    beyond the per-dollar turnover charge; Sharpe is mean/vol x
    sqrt(252) with RF = 0 (paper's basis).

DRAWDOWN ANATOMY (OURS — levy60, 2016-01-01 to 2026-10-09, gross;
paper's full-sample MaxDD -24.67% in parentheses):
  - Worst: peak 2025-04-22 -> trough 2026-10-08, -28.64%, NOT
    recovered by 2026-10-09. Mechanism: NOT a crash — a slow bleed.
    The book peaked just after the 2025 tariff-shock rebound, then
    bled all through 2026 (YTD -14.6% gross, the worst year in the
    window) while the signal earned ~nothing and the book kept
    flipping sign on ~56% of days. Costs compound the bleed: at
    3 bp/dollar the same stretch reaches -55.55% MaxDD. Lesson:
    this strategy's drawdowns are grinding, not spiky — judge it on
    cost-adjusted CAGR, not on MaxDD alone.
  - Second: peak 2021-06-03 -> trough 2022-03-18, -15.37%,
    recovered 2023-06-02. A slow bleed through the 2021-22 period
    (2021 -7.7% gross): small daily factor moves gave the ranking
    little to work with, the book churned, and the 2020 gains were
    given back over 21 months.
  - Third: peak 2019-02-01 -> trough 2020-03-24, -14.93%, recovered
    2020-05-27. 2019's -7.7% bleed left the book underwater going
    into COVID; the March 2020 flush broke it, but the fast
    V-recovery (the paper's best regime: large factor moves, slow
    diffusion) repaired it within two months, and 2020 still ended
    +20.1% gross.
  - Common thread (observed): the drawdowns are shallow in gross
    terms (vol only 0.63%/day) but LONG, because the edge is ~1
    bp/day against ~117% daily turnover — any flat stretch is a
    losing stretch once costs are charged. Net of costs the worst
    drawdown is -55.55% (3 bp/dollar). The paper's -24.67% MaxDD
    over 60 years is the same shape at a larger scale.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3
    research/sandbox/sandbox_strategy_leadlagcartea.py` (per-mode
    gross/net-of-cost tables at 0/1/2/3/5/7/10 bp per dollar traded,
    turnover / sign-flip / composition-change diagnostics, yearly
    gross returns 2016-2026, drawdown episodes, paper comparison).
  - OURS vs PAPER (gross; ours 2016-2026, paper 1963-2022):
    levy60 1.94%/0.24/-28.64% (0.96 bp/day, vol 0.63%) vs paper
    24.87%/2.38/-24.67% (8.82 bp/day, vol 0.59%). levy30 3.86%/0.43/
    -25.14% (1.71 bp/day) — best mode, still net -5.27% at 3 bp.
    levy40 -0.17%/0.02/-24.40% (0.08 bp/day). avgcorr60 0.99%/0.15/
    -24.34% (0.57 bp/day; turnover 110.3%, flips 51.4%, comp change
    24.0% — closest to the paper's turnover diagnostics). levy_weekly
    -4.41%/-0.42/-45.38% (-7.77 bp/week). Net at 3 bp/dollar:
    levy60 -6.69%, levy30 -5.27%, levy40 -8.50%, avgcorr60 -7.08%,
    levy_weekly -6.05%. Turnover 117.0% vs paper 111.3%; sign flips
    56.3% vs 50.4%; composition change 16.5% vs 23.6%. Verdict:
    HONEST NEGATIVE — mechanics replicate, signal does not survive
    in the modern S&P 500 window.
  - Spec: docs/specs/leadlagcartea.md.
  - Literature: no PDF saved (sandbox only; on promotion, save the
    JEF open-access article + the ORA thesis chapter to
    docs/literature/ per the paper-saving rule).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (FMP OHLCV,
    2015-01-02 -> 2026-10-09) + data/membership/sp500.csv (PIT) +
    data/spy_daily.parquet (SPY ETF close, split-adjusted, price-only).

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

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

DATA_DIR = os.path.join(_ROOT, "data")

# Headline window: full years 2016-2025 + 2026 YTD (panel ends 2026-10-09).
# First ranking needs a full 60-day window, so trading starts ~2015-04;
# 2015 is warmup only and excluded from headline stats.
START = "2016-01-01"
END = "2026-10-09"
COSTS = [0.0, 0.0001, 0.0002, 0.0003, 0.0005, 0.0007, 0.0010]
PERIODS = 252  # daily sessions per year (52 for the weekly mode)

MODE_REGISTRY = {
    "levy60": {
        "label": "Levy-area, 60d window, top/bottom 20%, daily",
        "score": "levy",
        "window": 60,
        "frac": 0.20,
        "freq": "daily",
    },
    "levy30": {
        "label": "Levy-area, 30d window, top/bottom 20%, daily",
        "score": "levy",
        "window": 30,
        "frac": 0.20,
        "freq": "daily",
    },
    "levy40": {
        "label": "Levy-area, 60d window, top/bottom 40%, daily",
        "score": "levy",
        "window": 60,
        "frac": 0.40,
        "freq": "daily",
    },
    "avgcorr60": {
        "label": "Avg Cross-Cor (C2), 60d window, 20/20, daily",
        "score": "c2",
        "window": 60,
        "frac": 0.20,
        "freq": "daily",
    },
    "levy_weekly": {
        "label": "Levy-area, 60-week window, 20/20, weekly",
        "score": "levy",
        "window": 60,
        "frac": 0.20,
        "freq": "weekly",
    },
}

_CACHE = {}


def _load():
    """Panel closes, PIT membership, SPY closes. Cached."""
    if "data" in _CACHE:
        return _CACHE["data"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    close = raw["Close"].sort_index()
    close = close[~close.index.duplicated(keep="first")]
    close = close[close.index.dayofweek < 5]
    close.index = pd.to_datetime(close.index).tz_localize(None).as_unit("ns")

    mem = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")
    mem = mem[mem["ticker"].isin(close.columns)]

    spy = pd.read_parquet(os.path.join(DATA_DIR, "spy_daily.parquet"))["close"]
    spy.index = pd.to_datetime(spy.index).tz_localize(None).as_unit("ns")
    spy = spy.reindex(close.index)

    # PIT membership boolean matrix (days x tickers).
    tickers = list(close.columns)
    tidx = {t: i for i, t in enumerate(tickers)}
    memb = np.zeros((len(close), len(tickers)), dtype=bool)
    for _, row in mem.iterrows():
        j = tidx[row["ticker"]]
        a = close.index.searchsorted(row["date_added"], side="left")
        b = len(close) if pd.isna(row["date_removed"]) else close.index.searchsorted(row["date_removed"], side="left")
        memb[a:b, j] = True

    out = {
        "close": close,
        "rets": close.pct_change(fill_method=None),
        "spy": spy,
        "spy_rets": spy.pct_change(fill_method=None),
        "memb": memb,
    }
    _CACHE["data"] = out
    return out


def _zscore_window(W):
    """Standardize each column over the window; zero-variance -> NaN."""
    mu = W.mean(axis=0)
    sd = W.std(axis=0, ddof=1)
    sd = np.where(sd > 0, sd, np.nan)
    return (W - mu) / sd


def _levy_leadership(Z):
    """Row mean of the pairwise Levy-area matrix on standardized returns.

    A_ij = 1/2 * sum_k (x^i_{k-1} x^j_k - x^j_{k-1} x^i_k) (trapezoidal /
    piecewise-linear Levy area). One matmul: M = Z[:-1]^T Z[1:],
    A = (M - M^T)/2. Leadership of j = mean_i A_{j,i} > 0 when j leads.
    """
    M = Z[:-1].T @ Z[1:]
    A = 0.5 * (M - M.T)
    return A.mean(axis=1)


def _c2_leadership(Z, maxlag=10):
    """Row mean of the Avg Cross-Cor (C2) matrix (see SOURCE D6).

    C2(A,B) = max_{l=1..10} Corr(R_A,t, R_B,t+l)
              - max_{l=1..10} Corr(R_A,t, R_B,t-l), lag 0 excluded.
    Positive when A leads B. Computed from standardized returns with
    overlap-count denominators; P_l[A,B] = Corr(R_A,t, R_B,t-l).
    """
    w = Z.shape[0]
    posmax = None  # max over l of Corr(R_A,t, R_B,t-l)
    negmax = None  # max over l of Corr(R_A,t, R_B,t+l) = P_l^T
    for l in range(1, maxlag + 1):
        P = (Z[l:].T @ Z[:-l]) / (w - l)
        if posmax is None:
            posmax, negmax = P.copy(), P.T.copy()
        else:
            np.maximum(posmax, P, out=posmax)
            np.maximum(negmax, P.T, out=negmax)
    C2 = negmax - posmax
    return C2.mean(axis=1)


_SCORE_FN = {"levy": _levy_leadership, "c2": _c2_leadership}


def _simulate_daily(mode):
    """Algorithm 1, daily cadence. Returns dict of aligned daily series.

    Timeline per return day t (index k): at the close of t-1, rank from
    the w sessions ending t-1 and take the leaders' mean raw return on
    t-1 as the signal; positions are set at that close and earn day t.
    Turnover tvr[k] is the turnover incurred at the close of t-1 setting
    up day t's positions, so net[t] = gross[t] - cost * tvr[t].
    """
    cfg = MODE_REGISTRY[mode]
    w, frac = cfg["window"], cfg["frac"]
    score_fn = _SCORE_FN[cfg["score"]]
    d = _load()
    rets, spy_r, memb = d["rets"], d["spy_rets"], d["memb"]
    idx = rets.index
    R = rets.to_numpy(dtype=float)
    S = spy_r.to_numpy(dtype=float)
    ks = [i for i, dt in enumerate(idx) if START <= str(dt.date()) <= END and i >= w]
    n_days = len(ks)
    gross = np.full(n_days, np.nan)
    tvr = np.full(n_days, np.nan)
    flips = np.zeros(n_days, dtype=bool)
    compchg = np.full(n_days, np.nan)
    elig_n = np.full(n_days, np.nan)
    prev_w = None
    prev_s = 0.0
    for pos, k in enumerate(ks):
        W = R[k - w : k]
        # PIT members on the signal day (close k-1) with complete window.
        ok = memb[k - 1] & ~np.isnan(W).any(axis=0)
        Zw = _zscore_window(W[:, ok])
        good_z = ~np.isnan(Zw).any(axis=0)
        if good_z.sum() < 50:
            continue
        Z = Zw[:, good_z]
        cols = np.where(ok)[0][good_z]
        L = score_fn(Z)
        order = np.argsort(-L)
        n = len(L)
        m = max(1, int(round(frac * n)))
        leaders, followers = order[:m], order[-m:]
        elig_n[pos] = n
        sig = W[-1, cols[leaders]].mean()
        s = 1.0 if sig >= 0 else -1.0
        fcols = cols[followers]
        fr = R[k, fcols]
        valid = ~np.isnan(fr)
        if valid.sum() == 0 or np.isnan(S[k]):
            continue
        gross[pos] = s * (fr[valid].mean() - S[k])
        # Target weights for day k: followers s/n each, SPY -s.
        wts = {int(j): s / int(valid.sum()) for j in fcols[valid]}
        wts["SPY"] = -s
        if prev_w is not None:
            # Drift yesterday's weights by the returns they earned (day k-1).
            drift = {}
            for j, wj in prev_w.items():
                rj = S[k - 1] if j == "SPY" else R[k - 1, j]
                drift[j] = wj * (1 + rj) if not np.isnan(rj) else wj
            keys = set(drift) | set(wts)
            num = sum(abs(wts.get(j, 0.0) - drift.get(j, 0.0)) for j in keys)
            den = sum(abs(v) for v in drift.values())
            tvr[pos] = num / den if den > 0 else np.nan
            flips[pos] = s != prev_s
            prev_f = {j for j in prev_w if j != "SPY"}
            cur_f = {j for j in wts if j != "SPY"}
            compchg[pos] = 1 - len(prev_f & cur_f) / max(len(prev_f | cur_f), 1)
        prev_w, prev_s = wts, s
    dates = idx[ks]
    return {
        "dates": dates,
        "gross": pd.Series(gross, index=dates),
        "tvr": pd.Series(tvr, index=dates),
        "flips": pd.Series(flips, index=dates),
        "compchg": pd.Series(compchg, index=dates),
        "elig_n": pd.Series(elig_n, index=dates),
        "periods": PERIODS,
    }


def _simulate_weekly(mode):
    """Algorithm 1 at weekly frequency (paper Table 4.5 construction).

    Friday-to-Friday compounded returns; 60-week lookback; rank and
    rebalance at each Friday close; signal = leaders' prior-week mean
    return; the following week's return is sign * (followers - SPY).
    """
    cfg = MODE_REGISTRY[mode]
    w, frac = cfg["window"], cfg["frac"]
    score_fn = _SCORE_FN[cfg["score"]]
    d = _load()
    close, spy = d["close"], d["spy"]
    wk_close = close.resample("W-FRI").last()
    wk_spy = spy.resample("W-FRI").last()
    wk_rets = wk_close.pct_change(fill_method=None)
    wk_spy_r = wk_spy.pct_change(fill_method=None)
    # PIT membership at each week-end (nearest panel day <= Friday).
    panel_idx = close.index
    memb = d["memb"]
    R = wk_rets.to_numpy(dtype=float)
    S = wk_spy_r.to_numpy(dtype=float)
    idx = wk_rets.index
    ks = [i for i, dt in enumerate(idx) if START <= str(dt.date()) <= END and i >= w]
    n_weeks = len(ks)
    gross = np.full(n_weeks, np.nan)
    tvr = np.full(n_weeks, np.nan)
    flips = np.zeros(n_weeks, dtype=bool)
    compchg = np.full(n_weeks, np.nan)
    elig_n = np.full(n_weeks, np.nan)
    prev_w = None
    prev_s = 0.0
    for pos, k in enumerate(ks):
        # membership row: last panel session on/before this Friday
        prow = panel_idx.searchsorted(idx[k - 1], side="right") - 1
        W = R[k - w : k]
        ok = memb[prow] & ~np.isnan(W).any(axis=0)
        Zw = _zscore_window(W[:, ok])
        good_z = ~np.isnan(Zw).any(axis=0)
        if good_z.sum() < 50:
            continue
        Z = Zw[:, good_z]
        cols = np.where(ok)[0][good_z]
        L = score_fn(Z)
        order = np.argsort(-L)
        n = len(L)
        m = max(1, int(round(frac * n)))
        leaders, followers = order[:m], order[-m:]
        elig_n[pos] = n
        sig = W[-1, cols[leaders]].mean()
        s = 1.0 if sig >= 0 else -1.0
        fcols = cols[followers]
        fr = R[k, fcols]
        valid = ~np.isnan(fr)
        if valid.sum() == 0 or np.isnan(S[k]):
            continue
        gross[pos] = s * (fr[valid].mean() - S[k])
        wts = {int(j): s / int(valid.sum()) for j in fcols[valid]}
        wts["SPY"] = -s
        if prev_w is not None:
            drift = {}
            for j, wj in prev_w.items():
                rj = S[k - 1] if j == "SPY" else R[k - 1, j]
                drift[j] = wj * (1 + rj) if not np.isnan(rj) else wj
            keys = set(drift) | set(wts)
            num = sum(abs(wts.get(j, 0.0) - drift.get(j, 0.0)) for j in keys)
            den = sum(abs(v) for v in drift.values())
            tvr[pos] = num / den if den > 0 else np.nan
            flips[pos] = s != prev_s
            prev_f = {j for j in prev_w if j != "SPY"}
            cur_f = {j for j in wts if j != "SPY"}
            compchg[pos] = 1 - len(prev_f & cur_f) / max(len(prev_f | cur_f), 1)
        prev_w, prev_s = wts, s
    dates = idx[ks]
    return {
        "dates": dates,
        "gross": pd.Series(gross, index=dates),
        "tvr": pd.Series(tvr, index=dates),
        "flips": pd.Series(flips, index=dates),
        "compchg": pd.Series(compchg, index=dates),
        "elig_n": pd.Series(elig_n, index=dates),
        "periods": 52,
    }


def _simulate(mode):
    cfg = MODE_REGISTRY[mode]
    if cfg["freq"] == "weekly":
        return _simulate_weekly(mode)
    return _simulate_daily(mode)


def _apply_cost(sim, cost):
    """Net returns: gross - cost * turnover (paper Sec. 4.4.1 model)."""
    g = sim["gross"]
    t = sim["tvr"]
    net = g - cost * t.fillna(0.0)
    return net.where(g.notna())


def _stats(rets, periods):
    """CAGR / Sharpe (RF=0, paper's basis) / MaxDD / mean bp per period."""
    r = pd.Series(rets).dropna()
    eq = (1 + r).cumprod()
    n = len(r)
    cagr = float((1 + r).prod() ** (periods / n) - 1) if n else np.nan
    vol = float(r.std(ddof=1))
    sharpe = float(r.mean() / vol * np.sqrt(periods)) if vol > 0 else np.nan
    maxdd = float((eq / eq.cummax() - 1).min()) if n else np.nan
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "mean_bp": float(r.mean() * 1e4),
        "vol_pct": vol * 100,
        "n": n,
        "equity": eq,
    }


def _drawdown_episodes(equity, top=3):
    """Top drawdown episodes: (peak date, trough date, depth, recovery date)."""
    eq = pd.Series(equity).dropna()
    dd = eq / eq.cummax() - 1
    work = dd.copy()
    out = []
    for _ in range(top):
        if work.empty or work.min() >= 0:
            break
        trough_date = work.idxmin()
        peak_val = eq.loc[:trough_date].max()
        peak_date = eq.loc[:trough_date].idxmax()
        depth = float(work.loc[trough_date])
        after = eq.loc[trough_date:]
        rec = after[after >= peak_val]
        rec_date = rec.index[0] if len(rec) else None
        out.append((peak_date, trough_date, depth, rec_date))
        # mask out this episode's span and repeat; an unrecovered
        # episode masks through the end of the series
        lo = peak_date
        hi = rec_date if rec_date is not None else eq.index[-1]
        work = work.drop(work.loc[lo:hi].index, errors="ignore")
    return out


def _yearly(rets):
    """Compounded return per calendar year."""
    r = pd.Series(rets).dropna()
    return {int(y): float((1 + v).prod() - 1) for y, v in r.groupby(r.index.year)}


class LeadlagcarteaAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="levy60", cost=0.0003, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown leadlagcartea mode: {mode}")
        self.mode = mode
        self.cost = cost

    @staticmethod
    def from_registry(mode, cost=0.0003, **kwargs):
        return LeadlagcarteaAlgo(mode=mode, cost=cost, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        sim = _simulate(self.mode)
        net = _apply_cost(sim, self.cost)
        out = type("LeadlagResult", (), {})()
        out.mode = self.mode
        out.cost = self.cost
        out.returns = net
        out.gross_returns = sim["gross"]
        out.equity = (1 + net.dropna()).cumprod()
        out.turnover = sim["tvr"]
        out.stats = _stats(net, sim["periods"])
        out.gross_stats = _stats(sim["gross"], sim["periods"])
        out.yearly = _yearly(net)
        return out


def run_mode(mode, cost=0.0003):
    return LeadlagcarteaAlgo.from_registry(mode, cost=cost).run()


def _synthetic_check():
    """End-to-end orientation check on data with KNOWN lead-lag structure.

    Leaders load on the factor today; followers load on it today AND
    yesterday. A correct implementation must rank the true leaders on
    top, the true followers at the bottom, and earn positive returns
    with the paper's signal (flipping the signal must flip the sign).
    Prints the check; returns True if all assertions hold.
    """
    rng = np.random.default_rng(7)
    n_days, n_lead, n_foll, n_mid = 600, 20, 20, 60
    N = n_lead + n_foll + n_mid
    f = rng.standard_normal(n_days + 1)
    eps = rng.standard_normal((n_days + 1, N)) * 0.5
    R = np.empty((n_days + 1, N))
    R[:, :n_lead] = f[:, None] + eps[:, :n_lead]
    R[:, n_lead : n_lead + n_foll] = f[:, None] + eps[:, n_lead : n_lead + n_foll]
    R[1:, n_lead : n_lead + n_foll] += f[:-1, None]
    R[:, n_lead + n_foll :] = (
        0.7 * f[:, None] + 0.3 * np.concatenate([[0], f[:-1]])[:, None] + eps[:, n_lead + n_foll :]
    )
    w = 60
    rets, hits_l, hits_f = [], [], []
    for k in range(w, n_days):
        W = R[k - w : k]
        Z = (W - W.mean(0)) / W.std(0, ddof=1)
        L = _levy_leadership(Z)
        order = np.argsort(-L)
        leaders, followers = order[:n_lead], order[-n_lead:]
        hits_l.append(len(set(leaders.tolist()) & set(range(n_lead))))
        hits_f.append(len(set(followers.tolist()) & set(range(n_lead, n_lead + n_foll))))
        sig = W[-1, leaders].mean()
        s = 1.0 if sig >= 0 else -1.0
        rets.append(s * (R[k, followers].mean() - R[k, :].mean()))
    r = pd.Series(rets)
    ok = np.mean(hits_l) >= 15 and np.mean(hits_f) >= 15 and r.mean() > 0
    print(
        f"  synthetic check: true leaders picked "
        f"{np.mean(hits_l):.1f}/{n_lead}, true followers "
        f"{np.mean(hits_f):.1f}/{n_lead}, mean return "
        f"{r.mean() * 1e4:+.1f} bp/day -> {'PASS' if ok else 'FAIL'}"
    )
    return bool(ok)


def main():
    print("=" * 78)
    print("LEAD-LAG (LEVY-AREA) — Cartea, Cucuringu & Jin (JEF 89, 2026)")
    print("PIT S&P 500 members, SPY hedge, zero-initial-value, daily close")
    print(f"Headline window {START} -> {END} (paper: CRSP 1963-2022).")
    print("=" * 78)
    print("\n[0] Synthetic orientation check (known lead-lag structure):")
    assert _synthetic_check(), "synthetic orientation check FAILED"

    d = _load()
    close, memb = d["close"], d["memb"]
    print("\nUniverse (PIT members with complete 60d returns, per Jan 1):")
    for y in range(2016, 2027):
        anchor = pd.Timestamp(f"{y}-01-01").as_unit("ns")
        row = close.index.searchsorted(anchor, side="right") - 1
        n_mem = int(memb[row].sum())
        win = d["rets"].iloc[row - 59 : row + 1]
        n_full = int((memb[row] & ~np.isnan(win.to_numpy()).any(axis=0)).sum())
        print(
            f"  {y}: {n_mem} PIT members, {n_full} with complete 60d "
            f"returns (paper 2010s avg: 593 in top-25% mkt-cap set)"
        )

    print(
        "\nPAPER (Table 4.1, gross, 1963-2022): Levy 24.87%/yr, 8.82 "
        "bp/day, vol 0.59%, Sharpe 2.38, MaxDD -24.67%; AvgCor 27.97%/"
        "2.21; MaxCor 19.69%/2.37; MktCap bench 6.15%/0.75."
    )
    print(
        "PAPER costs (Sec. 4.4.1): profitable at <=7 bp/dollar, Sharpe "
        "> 1 at <= 4 bp; turnover 111.3%/day, flips 50.4% of days."
    )

    results = {}
    for mode in MODE_REGISTRY:
        sim = _simulate(mode)
        results[mode] = sim
        g = sim["gross"]
        gs = _stats(g, sim["periods"])
        tv = sim["tvr"]
        per = "day" if sim["periods"] == PERIODS else "week"
        assert gs["equity"].notna().all() and (gs["equity"] > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  GROSS: CAGR {gs['cagr'] * 100:6.2f}%  Sharpe {gs['sharpe']:5.2f}  "
            f"MaxDD {gs['maxdd'] * 100:6.2f}%  mean {gs['mean_bp']:+6.2f} bp/{per}  "
            f"vol {gs['vol_pct']:.2f}%  n={gs['n']}"
        )
        print(
            f"  TURNOVER: mean {tv.mean() * 100:5.1f}%/{per}  flips "
            f"{sim['flips'].mean() * 100:4.1f}% of {per}s  composition change "
            f"{sim['compchg'].mean() * 100:4.1f}%  eligible "
            f"{sim['elig_n'].mean():.0f} stocks/day"
        )
        print("  NET (paper cost model: cost x turnover):")
        for cost in COSTS:
            net = _apply_cost(sim, cost)
            st = _stats(net, sim["periods"])
            print(
                f"    @ {cost * 1e4:5.0f} bp/dollar: CAGR {st['cagr'] * 100:+7.2f}%  "
                f"Sharpe {st['sharpe']:+5.2f}  MaxDD {st['maxdd'] * 100:6.2f}%"
            )
        # Conservative x2 cost reading (see SOURCE D8) at the 3 bp standard.
        net2 = g - 2 * 0.0003 * tv.fillna(0.0)
        st2 = _stats(net2.where(g.notna()), sim["periods"])
        print(
            f"  NET @ 3bp under CONSERVATIVE x2 cost reading: CAGR "
            f"{st2['cagr'] * 100:+.2f}%  Sharpe {st2['sharpe']:+.2f}"
        )
        print("  yearly gross: " + " ".join(f"{y}:{v * 100:+.1f}%" for y, v in _yearly(g).items()))
        eps = _drawdown_episodes(gs["equity"], top=3)
        print("  worst drawdowns (gross):")
        for pk, tr, dep, rec in eps:
            rec_s = rec.date() if rec is not None else "not recovered"
            print(f"    peak {pk.date()} -> trough {tr.date()} {dep * 100:.2f}%  recovered {rec_s}")

    print("\n" + "=" * 78)
    print("Done. Verdict: HONEST NEGATIVE in the feasible window — see")
    print("docstring (mechanics replicate; the gross edge is ~1 bp/day")
    print("vs the paper's 8.8 and dies at any realistic execution cost).")


if __name__ == "__main__":
    main()
