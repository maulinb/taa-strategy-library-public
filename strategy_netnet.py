#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED MODES (Oct 31, 2026): netnet, netnet_half moved to research/sandbox/sandbox_strategy_netnet.py — see QUARANTINE.md. Kept modes of this file stay in the root library.

GRAHAM NET-NETS — Benjamin Graham, "The Intelligent Investor" (1949),
Ch. 15; validated by Oppenheimer (1986).
=========================================================================
Graham's deepest-value screen: buy a diversified basket of stocks trading
below 2/3 of net current asset value —

  NCAV = Current Assets - Total Liabilities
  (total liabilities = total assets - stockholders' equity)

— i.e., the market values the operating business at less than nothing
after marking current assets to liquidation. Graham's margin of safety
in its purest form: "buy the working capital, get the business free."

  Oppenheimer, H.R. (1986), "Ben Graham's Net Current Asset Values: A
  Performance Update", Financial Analysts Journal: a net-net portfolio
  returned 29.4%/yr 1970-1983 vs 11.5% for the NYSE-AMEX — one of the
  strongest published anomalies ever, on a tiny, illiquid opportunity set.

Modes (annual December formation, next-open, 2bps half-turnover):
  netnet       — PIT S&P 500, price < 2/3 NCAV/share, EW (cap 50 cheapest)
  netnet_half  — PIT S&P 500, price < 1/2 NCAV/share (deeper-value variant)
  netnet_sc    — PIT S&P SmallCap 600, price < 2/3 NCAV/share (Graham
                 fished in small caps; this is the faithful universe)

SURVIVORSHIP/PIT NOTES:
  Membership is point-in-time (data/investable_universe.py). The S&P 500
  panel covers 786 names (2015+); the S&P 600 panel 886 names (2019+).
  Delisted ever-members missing from FMP history cannot be traded: CAGRs
  are UPPER BOUNDS. Net-nets are RARE in large caps — expect thin or
  empty qualifier sets on the S&P 500 (an honest finding, documented).

SOURCE:
  - Book: Benjamin Graham, "The Intelligent Investor", Harper (1949),
    Ch. 15 ("Stock Selection for the Defensive Investor": net-nets).
  - Validation: Oppenheimer, H.R. (1986), FAJ — 29.4%/yr 1970-1983.
  - Status: labeled reconstruction (NOT "verified replication").
  - What we implemented: the 2/3-NCAC rule on PIT quarterly balance
    sheets; annual December formation; diversified EW basket.
  - Deviations from Graham/Oppenheimer:
      * Quarterly PIT NCAV (latest quarter with acceptedDate <= T) vs
        annual reports.
      * Cap 50 names ranked by cheapest P/NCAV (Graham: "diversified
        group", ~30+ names; Oppenheimer held all qualifiers).
      * netnet_half (1/2 threshold) is OUR variant, not Graham's.
      * Universe PIT S&P 500 / S&P 600 vs Graham's all-cap (mostly tiny)
        hunting ground — the sc mode is the closer match.
      * Empty-qualifier formations trade to cash at the next open in
        the validated engine, as documented in PAPER-UNIQUE ITEMS
        (fixed Nov 17, 2026: _run_open previously skipped all-zero
        formation rows, so equity_net held the stale basket through
        empty years while the runner B/X path went to cash; netnet_sc
        validation moved from -21.24% CAGR / -89.69% MaxDD to
        5.37% / -44.27% on the same window).
  - Validation target (published): Oppenheimer 29.4%/yr 1970-1983.
    Our window/universe differ completely; net-nets were historically
    concentrated in bear-market bottoms (1974, 2008, 2020).

ALGORITHM INTUITION:
  The bet: liquidation value is a hard floor the market occasionally
  ignores in panics. Buying working capital at 66 cents on the dollar
  with the business thrown in free is a bet on mean reversion to at
  least NCAV — the downside is cushioned by the balance sheet itself.

WHEN IT WORKS:
  Panic bottoms (Mar-2020, Dec-2018, 2022 energy/materials washouts):
  net-nets appear in clusters and rebound violently. The strategy is
  episodic by nature — years with zero qualifiers are normal.

WHEN IT DOESN'T:
  Long bull markets: the qualifier set dries up (nothing trades below
  NCAV) and the portfolio sits in cash earning nothing. Value traps:
  some net-nets are burning working capital — the screen has no quality
  filter (Graham's answer was diversification, not selection).

PAPER-UNIQUE ITEMS:
  - PIT discipline: NCAV at December T uses the latest quarterly balance
    sheet with acceptedDate <= T (data/fundamentals_ttm_pit.parquet);
    price < 2/3 (or 1/2) x NCAVPS evaluated at T's close; membership via
    members_on().
  - NCAVPS = (currentAssets - (totalAssets - equity)) / diluted shares;
    requires NCAVPS > 0, shares > 0, all inputs finite.
  - All qualifiers EW; if more than 50, keep the 50 cheapest by P/NCAV.
  - The annual cohort rides all year (next-open execution at formation);
    empty qualifier set -> cash (0% return).

DRAWDOWN ANATOMY:
  (From Oct 12, 2026 validation; episode decomposition not yet run.)
  - Mar-2020: net-nets cluster exactly when the market is in free fall —
    the portfolio is maximally invested into the crash (anti-timing by
    construction). Expect the MaxDD here, followed by a violent rebound.
  - Single-name blowups: a net-net that keeps burning cash goes to zero
    (the screen buys distress); diversification is the only defense.
  - Observed vs inferred: depths observed; episode attribution inferred —
    needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_netnet.py")
  - Strategy-specific: data/netnet_validation_20261012.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new proxy or dropped
    rule gets a bullet here.
  - PAPER-UNIQUE ITEMS: keep the PIT/audit details in sync with the code.
  - DRAWDOWN ANATOMY: mark observed vs inferred; never present an
    inferred episode as observed.
  - WHERE TO FIND RESULTS: keep file names correct.
  Stale docs are worse than no docs — mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

# Explicit data sources: only yahoo/fmp names reach the price loader.
# NetNet self-loads its PIT OHLCV/fundamental panels; nothing comes from
# the common price panel.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "sp600_ohlcv.parquet", "fundamentals_ttm_pit.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SP500_OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")
SP600_OHLCV = os.path.join(DATA, "sp600_ohlcv.parquet")
try:
    FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    FUND_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)
MAX_NAMES = 50  # diversification cap (Graham: diversified group)

MODE_PARAMS = {
    "netnet_sc": {
        "label": "Graham net-nets: P < 2/3 NCAV, S&P SmallCap 600",
        "universe": "sp600",
        "thresh": 2.0 / 3.0,
        "tickers": {"cash": None},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv(universe):
    path = SP500_OHLCV if universe == "sp500" else SP600_OHLCV
    px = pd.read_parquet(path).sort_index()
    return px["Close"].astype(float), px["Open"].astype(float)


def load_fund_panel():
    panel = pd.read_parquet(FUND_CACHE)
    return {f: panel[f] for f in panel.columns.levels[0]}


# ============================================================
# STRATEGY
# ============================================================
class NetNet(Algo):
    """Graham net-nets. Annual December formation, next-open."""

    PIT_MANAGED_UNIVERSE = True  # #25 follow-up: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "NetNet":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown netnet mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return NetNet(mode=key, **cfg, **kwargs)

    def __init__(self, mode='netnet_sc', universe="sp500", thresh=2.0 / 3.0, gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.universe = universe
        self.thresh = thresh
        self.gamma = gamma
        self._coverage = {}

    # --------------------------------------------------------
    def _annual_weights(self, closes, fund):
        months = closes[closes.notna().any(axis=1)].resample("ME").last().index
        tickers = list(closes.columns)
        closes_m = closes[closes.notna().any(axis=1)].resample("ME").last()
        ca = fund["ca"].reindex(months)
        ta = fund["ta"].reindex(months)
        eq = fund["equity"].reindex(months)
        shares = fund["shares"].reindex(months)
        fcols = set(ca.columns)

        rebals = [
            T
            for T in months
            if T.month == 12 and T >= months[12] and (self.universe != "sp600" or T >= pd.Timestamp("2020-12-31"))
        ]
        B = pd.DataFrame(0.0, index=rebals, columns=tickers)
        for T in rebals:
            tstr = T.date().isoformat()
            members = [t for t in members_on(self.universe, tstr) if t in closes.columns and t in fcols]
            if not members:
                continue
            ncav = ca.loc[T].reindex(members) - (ta.loc[T].reindex(members) - eq.loc[T].reindex(members))
            sh = shares.loc[T].reindex(members)
            px = closes_m.loc[T].reindex(members)
            ncavps = (ncav / sh).dropna()
            ok = ncavps[np.isfinite(ncavps) & (ncavps > 0) & (sh > 0) & np.isfinite(px) & (px > 0)]
            qual = ok[px.loc[ok.index] < self.thresh * ok]
            self._coverage[T] = (len(members), len(qual))
            if len(qual):
                # cheapest by P/NCAV first, cap at MAX_NAMES
                p_ncav = (px.loc[qual.index] / qual).sort_values()
                picks = p_ncav.head(MAX_NAMES).index.tolist()
                B.loc[T, picks] = 1.0 / len(picks)
        return B

    # --------------------------------------------------------
    def _run_open(self, closes, opens, B_m, initial_wealth=1.0):
        """Annual decisions, honest next-open execution (long-only)."""
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
        trade_map = {}
        for T, w in B_m.iterrows():
            # Every formation date trades — including all-zero rows: an
            # empty qualifier set trades to cash at the next open, as
            # documented ("empty qualifier set -> cash"). Before Nov 17,
            # 2026, zero rows were skipped here (w.sum() > 0 guard), so
            # equity_net held the stale basket through empty years while
            # the runner B/X path went to cash — the two paths disagreed
            # by construction (verified: equity_net final 0.2528 vs
            # runner-path 1.3201 on the Oct 2026 vintage).
            pos = idx.searchsorted(T, side="right")
            if pos < len(idx):
                trade_map[idx[pos]] = w.values.astype(float)

        P = closes.values
        O = opens.values
        n_days = len(idx)
        b_hat = np.zeros(n)
        wealth = np.full(n_days, initial_wealth)
        turnover = np.zeros(n_days)
        W = initial_wealth
        for d in range(1, n_days):
            o_rel = np.where(np.isfinite(O[d] / P[d - 1]), O[d] / P[d - 1], 1.0)
            c_rel = np.where(np.isfinite(P[d] / O[d]), P[d] / O[d], 1.0)
            W *= float(b_hat @ o_rel) + (1.0 - b_hat.sum())  # overnight
            day = idx[d]
            if day in trade_map:
                bo = b_hat * o_rel
                s = bo.sum()
                b_open = bo / s if s > 0 else np.zeros(n)
                w = trade_map[day].copy()
                w[~(np.isfinite(O[d]) & np.isfinite(P[d]))] = 0.0
                s = w.sum()
                w = w / s if s > 0 else np.zeros(n)
                to = np.abs(w - b_open).sum() / 2.0
                turnover[d] = to
                W *= 1.0 - self.gamma * to
                b_hat = w
            W *= float(b_hat @ c_rel) + (1.0 - b_hat.sum())  # intraday
            bc = b_hat * c_rel
            s = bc.sum()
            b_hat = bc / s if s > 0 else np.zeros(n)
            wealth[d] = W

        wsum = {d: trade_map[d].sum() for d in trade_map}
        traded = np.array([(idx[d] in wsum and wsum[idx[d]] > 0) for d in range(n_days)])
        first = int(np.argmax(traded)) if traded.any() else 0
        eq = pd.Series(wealth, index=idx).iloc[first:]
        to_s = pd.Series(turnover, index=idx).iloc[first:]

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(idx, method="ffill").fillna(0.0)
        res = AlgoResult(X_d.loc[eq.index], B_d.loc[eq.index], initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq / eq.iloc[0] * initial_wealth
        res.daily_turnover = to_s
        return res

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = load_ohlcv(self.universe)
        fund = load_fund_panel()
        B_m = self._annual_weights(closes, fund)
        res = self._run_open(closes, opens, B_m)
        self._last_result = res
        return res


MODE_REGISTRY = {k: NetNet for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"NetNet": ["netnet_sc"]}

# Per-algorithm ticker roles — the single place to update tickers
# for netnet. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "cash": None,  # episodic sleeve; no qualifiers -> cash
}


# ============================================================
# VALIDATION
# ============================================================
from taa_common.metrics import _metrics


def main():
    print("=" * 72)
    print("GRAHAM NET-NETS — validation vs Oppenheimer 29.4%/yr (1970-83)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = NetNet.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years else 0.0
        cov = np.mean([c[1] for c in algo._coverage.values()]) if algo._coverage else 0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x  avg qualifiers {cov:.1f}",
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
                "years": round(years, 2),
                "annual_turnover": round(to, 2),
                "avg_qualifiers": round(float(cov), 1),
            }
        )
    out = os.path.join(DATA, "netnet_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
