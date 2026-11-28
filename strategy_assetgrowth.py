#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ASSET GROWTH ANOMALY — Cooper, Gulen & Schill (2008), "Asset Growth and
the Cross-Section of Stock Returns", Journal of Finance 63(4): 1609-1651.
=========================================================================
Firms that grow their balance sheets fast subsequently underperform.
Asset growth = (Total Assets_t - Total Assets_{t-1}) / Total Assets_{t-1}.

  Cooper-Gulen-Schill (1968-2003): the low-minus-high asset-growth decile
  spread is ~13%/yr equal-weighted (~ smaller value-weighted). The effect
  survives controls for size, book-to-market, and momentum — empire-
  building / overinvestment gets punished by the market.

  The authors' story: high asset growth = overinvestment and
  empire-building (Jensen's agency costs); low asset growth = discipline.

Modes (annual June formation, per the paper's timing):
  assetgrowth_ls    — long lowest-growth decile / short highest-growth
                      decile, 0.5/0.5 dollar-neutral; paper short, no
                      borrow/trade costs (pead-style AlgoResult engine)
  assetgrowth_long  — long-only lowest-growth quintile (investable
                      variant); annual portfolio riding, next-open, 2bps

SURVIVORSHIP/PIT NOTES:
  Membership is point-in-time (data/investable_universe.py); price panel
  covers 786 S&P 500 names from 2015. Delisted ever-members missing from
  FMP history cannot be traded: CAGRs are UPPER BOUNDS.

SOURCE:
  - Paper: Cooper, M.J., Gulen, H. & Schill, M.J. (2008), "Asset Growth
    and the Cross-Section of Stock Returns", JF 63(4).
  - Status: labeled reconstruction (NOT "verified replication").
  - What we implemented: annual asset-growth decile sort on PIT S&P 500;
    June formation; decile hedge + quintile long-only.
  - Deviations from Cooper-Gulen-Schill (2008):
      * Annual asset growth from quarterly PIT balance sheets
        (ta[T]/ta[T-12m] - 1) vs the paper's annual Compustat.
      * June formation on latest PIT quarter vs the paper's 6-months-
        after-fiscal-year-end timing (same spirit: stale, public data).
      * Universe PIT S&P 500 large-cap vs the paper's NYSE/AMEX/NASDAQ
        broad sample — expect a weaker spread (large caps invest more
        efficiently; anomaly decay post-publication).
      * Decile breakpoints on our cross-section (not NYSE breakpoints).
  - Validation target (published): ~13%/yr EW low-minus-high (1968-2003).
    Expect substantial decay on 2016+ large caps.
  - 2026-10-13 audit fix: removed the extra .shift(1) in _run_ls; B_d[t] now
    carries the signal decided at close t (Convention A) and the runner's
    B.shift(1) applies the one-day execution lag. Previously double-shifted.
  - FIX 2026-11-14 (#17, MONTHEND): formations moved from calendar month-ends
    (`resample("ME")`) to last trading days (`trading_calendar.month_end(..., "last")`);
    the PIT fundamentals panels are relabelled to the same trading-day labels via
    `relabel_month_end`, and the T-12m lookup is now positional. Runner trial, frozen
    Nov 10, 2026 snapshot: assetgrowth_ls 0.09% -> 0.06% / 0.02 -> 0.01 / -15.50% ->
    -15.77% MaxDD; assetgrowth_long 10.51% -> 10.47% / 0.53 / -39.44% unchanged
    (2017-06-30 -> 2026-10-09).

ALGORITHM INTUITION:
  The bet: balance-sheet expansion is a revealed-preference signal of
  managerial overconfidence — firms that double assets via M&A/capex
  binges subsequently disappoint (integration costs, diminishing
  returns), while shrinkers/steady-states get re-rated. Asset growth is
  the quantity counterpart to Sloan's accruals quality signal.

WHEN IT WORKS:
  Post-M&A digestion periods and capex-bust regimes: high-growth names
  write down and guide lower (2015-2016 energy capex bust is the
  textbook setup).

WHEN IT DOESN'T:
  Investment-led booms where growth capex is rewarded (2023-2024 AI
  capex: high-asset-growth hyperscalers ripped — the anomaly's short leg
  is the pain trade). Secular growth compounding gets mislabeled as
  empire-building.

PAPER-UNIQUE ITEMS:
  - PIT discipline: ta[T] and ta[T-12m] are the latest quarterly balance
    sheets with acceptedDate <= T (data/fundamentals_ttm_pit.parquet);
    membership via members_on().
  - Growth = ta[T]/ta[T-12m] - 1, requiring both quarters positive and
    finite.
  - June formation (paper timing); the annual cohort rides all year.
  - LS leg ffill'd through AlgoResult with no costs (paper short); the
    long-only leg uses honest next-open execution with 2bps costs.
  - Execution accounting (fixed 2026-11-14 per #177, Pattern-A #100):
    the long-only leg's honest engine trades at next open, crediting the
    overnight gap to the OLD position. The runner-facing X_d encodes the
    EXACT honest daily return uniformly on every day (not close-to-close),
    so the library runner's (B.shift(1)*(X-1)) reproduces the simulated
    equity to machine precision. The LS leg needs no encoding: _run_ls
    already returns Convention-A B/X whose runner recomputation IS the
    honest equity (verified: terminal ratio 1.000000, max daily diff
    1.7e-16).

DRAWDOWN ANATOMY:
  (From Oct 12, 2026 validation; episode decomposition not yet run.)
  - Expect the LS spread to suffer most in momentum-driven rallies where
    high-growth names lead (2020-2021, 2023-2024 AI capex) — slow bleed,
    not a spike.
  - Mar-2020: both legs fall; the hedge is not crash-neutral.
  - Observed vs inferred: depths observed; episode attribution inferred —
    needs review via holdings-level decomposition.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "strategy_assetgrowth.py")
  - Strategy-specific: data/assetgrowth_validation_20261012.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - SOURCE: keep the deviation list accurate; any new proxy or dropped
    filter gets a bullet here.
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
from trading_calendar import month_end, relabel_month_end

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"))
from ensure_cache import ensure_cache  # noqa: E402
from investable_universe import members_on  # noqa: E402

# Explicit data sources: only yahoo/fmp names reach the price loader.
# PIT-managed universe (sorted tickers are dynamic); the strategy
# self-loads its price and fundamentals panels.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["fundamentals_ttm_pit.parquet", "sp500_ohlcv.parquet"],
    "csv": ["assetgrowth_validation_20261012.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SP500_OHLCV = os.path.join(DATA, "sp500_ohlcv.parquet")
try:
    FUND_CACHE = ensure_cache("fundamentals_ttm_pit.parquet")
except Exception:
    # Import must never fail; runner ensures caches at startup.
    # Falls back to expected path; will fail loudly if actually used.
    FUND_CACHE = os.path.join(DATA, "fundamentals_ttm_pit.parquet")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)

MODE_PARAMS = {
    "assetgrowth_ls": {
        "label": "Asset growth: long low decile / short high decile",
        "sleeve": "ls",
        "tickers": {"cash": None},
    },
    "assetgrowth_long": {
        "label": "Asset growth: long-only low quintile",
        "sleeve": "long",
        "tickers": {"cash": None},
    },
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# DATA
# ============================================================
def load_ohlcv():
    px = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    return px["Close"].astype(float), px["Open"].astype(float)


def load_fund_panel():
    panel = pd.read_parquet(FUND_CACHE)
    return {f: panel[f] for f in panel.columns.levels[0]}


# ============================================================
# STRATEGY
# ============================================================
class AssetGrowth(Algo):
    """Cooper-Gulen-Schill (2008) asset growth anomaly. June formation."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AssetGrowth":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown assetgrowth mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return AssetGrowth(mode=key, **cfg, **kwargs)

    def __init__(self, mode="assetgrowth_ls", sleeve="ls", gamma=GAMMA, **kwargs):
        super().__init__()
        self.mode = mode
        self.sleeve = sleeve
        self.gamma = gamma
        self._coverage = {}

    # --------------------------------------------------------
    def _annual_weights(self, closes, fund):
        # Month labels are last TRADING days (§2.2; fixed 2026-11-14, #17):
        # the old resample("ME").last() labelled June anchors with
        # calendar month-ends. Same month coverage, labels moved.
        months = month_end(closes[closes.notna().any(axis=1)], "last").index
        # Fundamental panels are indexed by calendar month-ends; relabel
        # them to the same last-trading-day labels so reindex(months)
        # aligns (otherwise ~30% of months would reindex to NaN).
        fund = {k: relabel_month_end(v, closes.index) for k, v in fund.items()}
        tickers = list(closes.columns)
        ta = fund["ta"].reindex(months)
        fcols = set(ta.columns)

        rebals = [T for T in months if T.month == 6 and T >= months[12]]
        B = pd.DataFrame(0.0, index=rebals, columns=tickers)
        for T in rebals:
            tstr = T.date().isoformat()
            members = [t for t in members_on("sp500", tstr) if t in closes.columns and t in fcols]
            if not members:
                continue
            # 12-months-back lookup is positional: T - DateOffset(12) is a
            # calendar month-end that no longer exists in the relabelled
            # (last-trading-day) months index.
            T12 = months[months.get_loc(T) - 12]
            ta0 = ta.loc[T].reindex(members)
            ta1 = ta.loc[T12].reindex(members)
            g = (ta0 / ta1 - 1.0).dropna()
            g = g[np.isfinite(g) & (ta0 > 0) & (ta1 > 0)]
            self._coverage[T] = (len(members), len(g))
            if len(g) < 20:
                continue
            lo = g.quantile(0.1)
            hi = g.quantile(0.9)
            if self.sleeve == "ls":
                longs = g[g <= lo].index.tolist()
                shorts = g[g >= hi].index.tolist()
                if longs and shorts:
                    B.loc[T, longs] = 0.5 / len(longs)
                    B.loc[T, shorts] = -0.5 / len(shorts)
            else:
                q20 = g.quantile(0.2)
                longs = g[g <= q20].index.tolist()
                if longs:
                    B.loc[T, longs] = 1.0 / len(longs)
        return B

    # --------------------------------------------------------
    def _run_open(self, closes, opens, B_m, initial_wealth=1.0):
        """Annual decisions, honest next-open execution (long-only)."""
        tickers = list(closes.columns)
        n = len(tickers)
        idx = closes.index
        trade_map = {}
        for T, w in B_m.iterrows():
            if w.sum() > 0:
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
        eq_net = eq / eq.iloc[0] * initial_wealth
        X_s = X_d.loc[eq_net.index]
        B_s = B_d.loc[eq_net.index]

        # Fill-aware X (#177 pattern, cf. strategy_darvas.py). The honest
        # engine compounds overnight (close->open) and intraday (open->close)
        # separately and trades at the OPEN of the day after formation, while
        # the runner always computes (B.shift(1)*(X-1)) with X as
        # close-to-close. Encode the EXACT honest daily return R[d] uniformly
        # into X_s[d] so the runner reproduces the honest equity to machine
        # precision. (The LS sleeve needs no encoding: _run_ls already returns
        # Convention-A B/X whose runner recomputation IS the honest equity.)
        honest_rets = eq_net.pct_change().fillna(0.0)
        B_shifted = B_s.shift(1)
        n_cash_mismatch = 0
        for day in X_s.index:
            R = honest_rets.loc[day]
            w_sum = float(B_shifted.loc[day].sum())
            if w_sum > 1e-12:
                X_s.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 (all cash) so the runner records 0, but the honest
                # return is non-zero. Cannot be encoded with zero weights;
                # the runner will miss it. (Not observed for this sleeve.)
                n_cash_mismatch += 1
        res = AlgoResult(X_s, B_s, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq_net
        res.daily_turnover = to_s
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    # --------------------------------------------------------
    def _run_ls(self, closes, B_m, initial_wealth=1.0):
        """Dollar-neutral long/short via AlgoResult (pead-style)."""
        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        B_d = B_m.reindex(closes.index, method="ffill").fillna(0.0)
        # Convention A (fixed 2026-10-13): B_d[t] = weights decided at close t,
        # unshifted; the shared runner's B.shift(1) applies the one-day
        # execution lag. (The old extra .shift(1) here stacked with the
        # runner's shift into a two-day stale signal.)
        # trim leading flat period (no signal yet) for clean CAGR dating
        gross = B_d.abs().sum(axis=1)
        first = gross.ne(0).idxmax() if gross.ne(0).any() else closes.index[0]
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        # Standalone path (no runner shift): lag explicitly for honest stats.
        res.equity_net = (1 + (B_d.shift(1) * (X_d - 1)).sum(axis=1)).cumprod()
        res.daily_turnover = pd.Series(0.0, index=X_d.index)
        return res

    # --------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True):
        closes, opens = load_ohlcv()
        fund = load_fund_panel()
        B_m = self._annual_weights(closes, fund)
        if self.sleeve == "ls":
            res = self._run_ls(closes, B_m)
        else:
            res = self._run_open(closes, opens, B_m)
        self._last_result = res
        return res


MODE_REGISTRY = {k: AssetGrowth for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AssetGrowth": ["assetgrowth_ls", "assetgrowth_long"]}

# Per-algorithm ticker roles — the single place to update tickers
# for assetgrowth. Algo logic reads tickers from here; never
# hardcode ticker literals in logic. Role names are strategy-specific.
_TICKERS = {
    "cash": None,  # fully-invested sleeves; empty signal -> cash
}


# ============================================================
# VALIDATION
# ============================================================
from taa_common.metrics import _metrics


def main():
    print("=" * 72)
    print("ASSET GROWTH — validation vs published ~13%/yr EW spread (1968-2003)")
    print("=" * 72)
    rows = []
    for mode in MODE_PARAMS:
        print(f"\n--- {mode} ---", flush=True)
        algo = AssetGrowth.from_registry(mode)
        res = algo.run(None)
        eq = res.equity_net
        cagr, sharpe, maxdd, years = _metrics(eq)
        to = float(res.daily_turnover.sum() / years) if years and hasattr(res, "daily_turnover") else 0.0
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {cagr:.2%}  Sharpe {sharpe:.2f}  MaxDD {maxdd:.2%}  "
            f"ann. turnover {to:.2f}x",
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
            }
        )
    out = os.path.join(DATA, "assetgrowth_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
