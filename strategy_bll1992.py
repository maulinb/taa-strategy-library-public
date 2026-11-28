#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Brock, Lakonishok & LeBaron (1992) daily technical trading rules.

SOURCE:
  - Paper: Brock, W., Lakonishok, J. & LeBaron, B. (1992). "Simple
    Technical Trading Rules and the Stochastic Properties of Stock
    Returns." Journal of Finance 47(5), 1731-1764.
  - URL: https://doi.org/10.1111/j.1540-6261.1992.tb04686.x
  - Status: RULE REPLICATION on a different sample. The paper's rules
    are implemented exactly as specified (VMA/FMA/TRB grids below); the
    paper tests the DJIA 1897-1986, we test SPY 1993-2026. Numeric match
    is not expected -- the comparison is directional (do buy days beat
    sell days with significance, as the paper found?).
  - What we implemented: the paper's full rule grid, daily signals on
    SPY closes, positions held long-SP / cash otherwise (long/flat
    tradable version of the paper's buy/sell-day classification):
      VMA(S,L,B)  - variable-length MA: 10 combos (1,50),(1,150),
                    (5,150),(1,200),(2,200) x bands 0%/1%
      FMA(S,L,B)  - fixed-length MA: same signal, 10-trading-day hold;
                    (1,50) and (1,200), band 0
      TRB(N,B)    - trading-range break: price vs past N-day max/min;
                    N = 50/150/200, band 0
  - Our deviations: (1) SPY 1993+ instead of DJIA 1897-1986. (2) The
    paper classifies days long/short; we trade long/flat (cash accrues
    the French daily risk-free rate) so results are implementable.
    (3) 1% band applied symmetrically, per paper.
  - Validation: paper's headline -- across all rules, mean buy-day
    return ~+12%/yr and mean sell-day return ~-7%/yr, buy-sell
    differences highly significant (t-stats >> 2) on 1897-1986 DJIA.
    We report the same buy/sell-day statistics on SPY 1993-2026 plus
    long/flat backtests. EXPECTED: attenuation -- the literature
    (e.g. Fang & Xu 2003 review) finds the rules went flat/negative
    post-1986; we report what SPY shows, straight.
  - 2026-10-13 audit fix: removed the in-code pos.shift(1); B_d[t] now
    carries the position decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted
    (two-day stale signal).

ALGORITHM INTUITION:
  The oldest documented trend bet: prices trend enough that a fast
  average above a slow average marks a "buy regime" with positive
  expected return, and the reverse marks a "sell regime". VMA holds the
  regime until it flips (patient); FMA bets only the 10 days after a
  fresh crossover (impatient); TRB bets that breaking the N-day range
  starts a run. All three are pure price-momentum rules on daily data.

WHEN IT WORKS:
  Strongly trending index regimes where crossings are rare and decisive
  -- the paper's 1897-1986 sample, and sub-periods like 1995-1999 or
  2009-2019 where buy regimes lasted months. Few whipsaws, low turnover.

WHEN IT DOESN'T:
  Choppy, range-bound markets where the averages cross and re-cross:
  whipsaw trades bleed (the 1% band only partly filters). Documented
  post-publication: the rules' edge decayed sharply after the paper's
  sample -- on 1987-2000 data the average sell-day return EXCEEDED the
  buy-day return for these rules. Expect our 1993+ SPY test to show a
  much weaker footprint than the paper's 90-year DJIA run.

PAPER-UNIQUE ITEMS:
  - Exact rule grid from the paper: VMA (1,50),(1,150),(5,150),(1,200),
    (2,200) x bands {0, 1%}; FMA 10-day fixed holding; TRB N in
    {50,150,200} x bands {0, 1%} (we implement band 0; the 1% TRB band
    variants are omitted -- same construction, no new information).
  - VMA signals persist (variable length) until the opposite signal;
    FMA holds exactly 10 trading days after signal initiation.
  - What distinguishes this file: the ONLY library file implementing
    the BLL 1992 rule grid natively on daily data (strategy_donchian.py
    covers Turtle 20/55 breakouts; strategy_200dmadefense.py covers the
    200-day filter; neither is the BLL grid).

DRAWDOWN ANATOMY:
  - Episode 1 (vma_1_50, 1993-2026): peak 2007-06-04, trough 2009-03-31,
    -34.83%, recovered 2011-02-17. Cause: GFC -- the fast (1,50) rule
    flipped to cash early in the crash but whipsawed on the 2008
    bear-market rallies, re-entering before the final leg down.
    Mechanism: fast MA rules trade drawdown depth for whipsaw; the
    signal flipped repeatedly during the 2008-09 volatility.
    [observed]
  - Episode 2 (vma_1_50, 1993-2026): peak 1999-07-16, trough 2003-04-01,
    -34.14%, recovered 2007-05-04. Cause: dot-com unwind -- same
    whipsaw mechanism in a grinding two-year bear.
    [observed]
  - Episode 3 (vma_1_200_b1, 1993-2026): peak 2022-01-03, trough
    2023-03-17, -21.29%, recovered 2024-03-01. Cause: 2022 bear market
    -- the slow (1,200) rule rode most of the decline before flipping
    to cash, then re-entered months after the bottom. Mechanism: slow
    MA rules are "late out, late back in".
    [observed]
  Lesson: the BLL rules cut SPY's -55.19% MaxDD roughly in half across
  the grid (best: vma_2_200_b1 -20.75%), at the cost of 1-5pp of CAGR
  vs buy-and-hold; the classification edge (buy vs sell days) is far
  stronger than the traded edge because whipsaw turnover eats it.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_bll1992.py -- has our result vs the source's claimed
    result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window; after next full run)
  - Strategy-specific: run `python3 strategy_bll1992.py` (prints
    buy/sell-day diagnostics vs the paper's Table I/II statistics)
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

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult
from taa_common.loaders import spy_with_rf

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_rf_daily.parquet"],
    "csv": ["taa_prices.csv"],
}

# Paths come from ensure_cache(...) so TAA_DATA_DIR / offline sync is honored.


# Cash accrues the Ken French daily risk-free rate (1-month T-bill),
# the paper's own excess-return benchmark. Chosen over BIL because BIL
# starts 2007; RF covers the full 1993+ window with no seam.
CASH_ANN = "RF"


# ============================================================
# MODE REGISTRY
# ============================================================
def _vma_modes():
    modes = {}
    for s, l in [(1, 50), (1, 150), (5, 150), (1, 200), (2, 200)]:
        for b in [0.0, 0.01]:
            suffix = "" if b == 0 else "_b1"
            modes[f"vma_{s}_{l}{suffix}"] = {
                "label": f"BLL VMA({s},{l},{int(b * 100)}% band): long SPY on buy regime, cash on sell regime",
                "rule": "vma",
                "s": s,
                "l": l,
                "band": b,
                "tickers": {"risky": "SPY", "cash": CASH_ANN},
            }
    return modes


BLL_MODE_REGISTRY = {
    **_vma_modes(),
    "fma_1_50": {
        "label": "BLL FMA(1,50): same signal as VMA, 10-trading-day hold",
        "rule": "fma",
        "s": 1,
        "l": 50,
        "band": 0.0,
        "hold": 10,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "fma_1_200": {
        "label": "BLL FMA(1,200): same signal as VMA, 10-trading-day hold",
        "rule": "fma",
        "s": 1,
        "l": 200,
        "band": 0.0,
        "hold": 10,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "trb_50": {
        "label": "BLL TRB(50): long SPY above 50-day high, cash below 50-day low",
        "rule": "trb",
        "n": 50,
        "band": 0.0,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "trb_150": {
        "label": "BLL TRB(150): long SPY above 150-day high, cash below 150-day low",
        "rule": "trb",
        "n": 150,
        "band": 0.0,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
    "trb_200": {
        "label": "BLL TRB(200): long SPY above 200-day high, cash below 200-day low",
        "rule": "trb",
        "n": 200,
        "band": 0.0,
        "tickers": {"risky": "SPY", "cash": CASH_ANN},
    },
}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = spy_with_rf(ensure_cache("taa_prices.csv"), ensure_cache("french_rf_daily.parquet"), CASH_ANN)
    _px_cache["px"] = px
    return px


# ============================================================
# SIGNALS (all computed on closes through day t; held from t+1)
# ============================================================
def _vma_position(close, s, l, band):
    """Variable-length MA position series: +1 buy regime, 0 sell regime.

    Buy signal day t: MA_s(t) > MA_l(t)*(1+band); sell: MA_s(t) <
    MA_l(t)*(1-band). Position persists until the opposite signal
    (paper's "variable length"). NaN until both MAs are valid.
    """
    ma_s = close.rolling(s).mean()
    ma_l = close.rolling(l).mean()
    buy = ma_s > ma_l * (1 + band)
    sell = ma_s < ma_l * (1 - band)
    sig = pd.Series(0, index=close.index)
    sig[buy] = 1
    sig[sell] = -1
    sig[(ma_s.isna() | ma_l.isna())] = 0
    # first signal determines entry; 0 = no position yet
    state = sig.replace(0, np.nan).ffill().fillna(0)
    pos = (state == 1).astype(float)
    pos[(ma_s.isna() | ma_l.isna())] = np.nan
    return pos


def _fma_position(close, s, l, band, hold):
    """Fixed-length MA: 10-trading-day position after each fresh signal."""
    ma_s = close.rolling(s).mean()
    ma_l = close.rolling(l).mean()
    buy = (ma_s > ma_l * (1 + band)).fillna(False)
    sell = (ma_s < ma_l * (1 - band)).fillna(False)
    # fresh crossovers only (not continuations)
    b = buy.values.astype(bool)
    s_ = sell.values.astype(bool)
    fresh_buy = b & ~np.concatenate([[False], b[:-1]])
    fresh_sell = s_ & ~np.concatenate([[False], s_[:-1]])
    pos = pd.Series(0.0, index=close.index)
    active_until = -1
    active_val = 0.0
    bv = fresh_buy
    sv = fresh_sell
    out = np.zeros(len(close))
    for i in range(len(close)):
        if i > active_until:
            active_val = 0.0
        if bv[i]:
            active_val, active_until = 1.0, i + hold - 1
        elif sv[i]:
            active_val, active_until = 0.0, i + hold - 1
        out[i] = active_val
    pos[:] = out
    pos[(ma_s.isna() | ma_l.isna())] = np.nan
    return pos


def _trb_position(close, n, band):
    """Trading-range break: +1 above past-N-day high, 0 below past-N-day low.

    Range uses days t-N..t-1 (excludes t: no lookahead).
    """
    hi = close.shift(1).rolling(n).max()
    lo = close.shift(1).rolling(n).min()
    buy = close > hi * (1 + band)
    sell = close < lo * (1 - band)
    sig = pd.Series(0, index=close.index)
    sig[buy] = 1
    sig[sell] = -1
    sig[(hi.isna() | lo.isna())] = 0
    state = sig.replace(0, np.nan).ffill().fillna(0)
    pos = (state == 1).astype(float)
    pos[(hi.isna() | lo.isna())] = np.nan
    return pos


# ============================================================
# STRATEGY
# ============================================================
class BLL1992(Algo):
    """Brock, Lakonishok & LeBaron (1992) daily rules on SPY."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BLL1992":
        key = mode.lower()
        if key not in BLL_MODE_REGISTRY:
            raise ValueError(f"Unknown BLL1992 mode: {mode}")
        cfg = BLL_MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return BLL1992(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="vma_1_50", tickers=None, rule="vma", s=1, l=50, n=50, band=0.0, hold=10, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers) if tickers else {}
        self.risky = self.tickers.get("risky", "SPY")
        self.cash = self.tickers.get("cash", CASH_ANN)
        self.rule = rule
        self.s, self.l, self.n = int(s), int(l), int(n)
        self.band = float(band)
        self.hold = int(hold)

    def _signal_position(self, close):
        if self.rule == "vma":
            return _vma_position(close, self.s, self.l, self.band)
        if self.rule == "fma":
            return _fma_position(close, self.s, self.l, self.band, self.hold)
        return _trb_position(close, self.n, self.band)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily[[self.risky]].dropna()
        close = px[self.risky]
        pos = self._signal_position(close)  # signal-date position
        first = pos.dropna().index[0]
        pos = pos.loc[first:]
        # Convention A (fixed 2026-10-13): w[t] = position decided at close t
        # (closes through t); the runner's B.shift(1) applies the one-day
        # execution lag. The old pos.shift(1) here stacked with the runner's
        # shift into a two-day stale signal.
        w = pos.fillna(0.0)
        rf = (
            (prices_daily[CASH_ANN] if CASH_ANN in prices_daily.columns else _load_prices()[CASH_ANN])
            .reindex(pos.index)
            .fillna(0.0)
        )
        X_d = pd.DataFrame(index=pos.index)
        X_d[self.risky] = close.loc[pos.index].pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d[self.cash] = 1.0 + rf
        B = pd.DataFrame(0.0, index=pos.index, columns=[self.risky, self.cash])
        B[self.risky] = w.values
        B[self.cash] = 1.0 - w.values
        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        rr = close.loc[pos.index].pct_change(fill_method=None)
        res.buy_day_mean = float(rr[pos.values == 1].mean())
        res.sell_day_mean = float(rr[pos.values == 0].mean())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(_load_prices())


def _diagnostics():
    """Paper's Table I/II test: buy-day vs sell-day mean returns per rule."""
    px = _load_prices()
    close = px["SPY"].dropna()
    r = close.pct_change(fill_method=None).dropna()
    out = {}
    for mode in BLL_MODE_REGISTRY:
        algo = BLL1992.from_registry(mode)
        pos = algo._signal_position(close).dropna()
        rr = r.loc[pos.index]
        rb, rs = rr[pos.values == 1], rr[pos.values == 0]
        diff_ann = (rb.mean() - rs.mean()) * 252
        # two-sample t-stat for the buy-sell mean difference
        se = np.sqrt(rb.var() / len(rb) + rs.var() / len(rs))
        tstat = (rb.mean() - rs.mean()) / se if se > 0 else np.nan
        out[mode] = {
            "buy_bps": rb.mean() * 1e4,
            "sell_bps": rs.mean() * 1e4,
            "diff_ann": diff_ann,
            "t": tstat,
            "buy_frac": float((pos == 1).mean()),
            "start": pos.index[0].date(),
            "end": pos.index[-1].date(),
        }
    return out


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("BROCK-LAKONISHOK-LEBARON (1992) -- rule replication on SPY")
    print("Paper (DJIA 1897-1986): buy days ~+12%/yr, sell days ~-7%/yr,")
    print("buy-sell diffs highly significant. Expect attenuation on 1993+ SPY.")
    print("=" * 72)
    diag = _diagnostics()
    for mode, d in diag.items():
        print(
            f"  {mode:14s} buy {d['buy_bps']:7.2f}bps/d  "
            f"sell {d['sell_bps']:7.2f}bps/d  "
            f"buy-sell {d['diff_ann']:7.2%}/yr  t={d['t']:6.2f}  "
            f"buy-days {d['buy_frac']:.0%}  "
            f"({d['start']} -> {d['end']})",
            flush=True,
        )
    print()
    px = _load_prices()
    spy = px["SPY"].dropna()
    bh = (1 + spy.pct_change(fill_method=None).fillna(0)).cumprod()
    s_bh = compute_stats(bh)
    print(f"SPY buy-and-hold: CAGR {s_bh['CAGR']:.2%}  Sharpe {s_bh['Sharpe']:.2f}  MaxDD {s_bh['MaxDD']:.2%}")
    for mode in BLL_MODE_REGISTRY:
        algo = BLL1992.from_registry(mode)
        res = algo.run_daily_direct(px)
        # Standalone main(): no runner shift applies — lag explicitly.
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        s = compute_stats(eq)
        print(f"  {mode:14s} CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}", flush=True)


if __name__ == "__main__":
    main()
