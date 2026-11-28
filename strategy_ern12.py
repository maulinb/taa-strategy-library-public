#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ERN 12-Signal Momentum (Early Retirement Now SWR Series Part 63).

SOURCE:
  - Paper/site: Early Retirement Now, "SWR Series Part 63: Momentum /
    Trend-Following" (Nov 12, 2025), https://earlyretirementnow.com/
    2025/11/12/momentum-trend-following-swr-series-part-63/
  - Implementation spec: https://github.com/wae505/momentum (README, MIT).
  - Replication status: FAITHFUL PORT of the repo's signal/allocation
    rules (see "What we implemented"), adapted from the repo's monthly
    engine to this library's monthly month-end-signal / next-open
    execution convention. Not a replication of ERN's own spreadsheet
    backtest.
  - What we implemented: For each asset (equity/bond/gold) and each
    lookback N in {8, 9, 10} months, four 0/1 signals on month-end
    closes: (1) SMA crossover raw: C_t > mean(C_{t-1}..C_{t-N});
    (2) point-in-time raw: C_t > C_{t-N}; (3)/(4) the same two computed
    on the excess-of-cash series E = rebased asset / rebased T-bill.
    Equities get 2 extra signals: mean(C_t, C_{t-1}) > 9m SMA (raw and
    excess). Combined signal per asset = mean of its 0/1 signals
    (12 for bonds/gold, 14 for equities), in [0, 1]. Hierarchical
    cascade allocation: gold_w = 10% * gold_sig;
    equity_w = (70% + unused_gold) * equity_sig;
    bond_w = (20% + unused_equity) * bond_sig; cash = remainder.
  - Validation (repo README, Aug 2000 - Jan 2026): 4.3% ann. return,
    5.4% vol, 0.81 Sharpe, -11.4% MaxDD vs 70/20/10 buy-and-hold
    3.8%/7.8%/0.52/-35.5%; 2008 +1.3%, 2020 -4.2%, 2022 -6.8%.
  - Our deviations: (a) bond leg = IEF (7-10Y Treasury ETF) vs the
    repo's DGS10-derived 10Y total-return series; (b) gold starts at
    GLD inception (Nov 2004), so our backtest starts ~Sep 2005, not
    Aug 2000 (repo used GC=F futures for pre-2004 gold); (c) repo
    models 0.03% expense ratios + 0.03%/rebalance costs — we model no
    costs, per library convention; (d) avg-2m equity signals use the
    9-month SMA (median lookback; repo does not pin the SMA length for
    these two signals — documented assumption); (e) BIL (the cash
    holding) only starts May 2007, so the excess-of-cash signal
    denominators use SHY (1-3Y Treasury, from Jul 2002) via a separate
    "cash_signal" role — the allocation remainder still goes to BIL.

ALGORITHM INTUITION:
  Twelve (equities: fourteen) weak trend votes per asset class are
  averaged into a conviction score in [0,1], and the score scales the
  asset's base weight instead of making a binary in/out call. Mixing
  lookbacks (8/9/10m), signal styles (SMA crossover vs point-in-time),
  and raw vs excess-of-cash return definitions diversifies across the
  ways "momentum" can be measured, so no single lookback dominates.
  The cascade means weak gold momentum frees budget for equities, and
  weak equity momentum frees budget for bonds — unused risk budget
  flows downhill to the next asset instead of piling into cash.

WHEN IT WORKS:
  Prolonged multi-month trends where most lookbacks agree — e.g. the
  repo reports +1.3% through 2008 (equity signals collapsed early and
  the cascade parked in bonds/cash) and a -11.4% MaxDD vs -35.5% for
  buy-and-hold. Works when bond momentum is positively correlated
  with equity stress (flight-to-quality decades).

WHEN IT DOESN'T:
  Fast V-shaped whipsaws (repo: -4.2% in the 2020 COVID crash vs the
  speed of the rebound the signals missed). Fails when the bond leg's
  momentum disagrees with its safe-haven role — 2022-style rate shocks
  where bonds fall alongside equities (repo: -6.8% in 2022). The
  gradual signal averaging is slow to re-risk after sharp recoveries.

PAPER-UNIQUE ITEMS:
  - 12 signals per asset (14 for equities): the 3x2x2 lookback x style
    x raw/excess grid plus 2 equity-only avg-2m signals.
  - Excess-of-cash signals: momentum measured on the asset/T-bill
    ratio, not just raw price — a stricter "beat cash" hurdle.
  - Hierarchical cascade: unused_gold -> equities -> bonds -> cash,
    rather than independent per-asset scaling.
  - Base weights 70/20/10 (equity/bond/gold); ern12_aggressive is our
    own extension at 80/15/5 (higher equity cap).

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC (repo-reported): +1.3% for the strategy while
    70/20/10 B&H lost -35.5%. Mechanism: equity 8/9/10m signals
    flipped to 0 within months of the top; cascade pushed weight to
    bonds (positive momentum) and cash. [repo-reported, our window
    starts Oct 2005 so we capture the tail of this episode]
  - Episode: 2020 COVID crash (repo-reported): -4.2% vs B&H -13.5%.
    Faster, shallower — signals exited late and re-entered late.
    [repo-reported]
  - Episode: 2022 bear market (repo-reported): -6.8% vs B&H -20.7%.
    Bond signals failed (bonds fell too), so the cascade's middle
    tier offered no shelter; only the cash remainder cushioned.
    [repo-reported]
  - Episode: 2020 COVID crash (OBSERVED in our run, ern12_base):
    MaxDD -21.86% troughing 2020-03-23, full-year +5.46%. The 8/9/10m
    signals were too slow for the 30-day crash — the strategy rode
    equities down, then the averaged signals re-risked into the
    rebound. Deeper than the repo's reported -11.4% full-window MaxDD,
    consistent with our IEF bond proxy and no-cost modeling.
    [observed 2026-10-14]
  - Episode: 2008 GFC (OBSERVED in our run, ern12_base): calendar-2008
    +7.11% (repo reported +1.3% on their series). Equity signals
    collapsed early; cascade parked in IEF (which rallied) and cash.
    [observed 2026-10-14]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "ern12")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/ern12_validation.csv (written by __main__)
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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "GLD", "IEF", "SHY", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["ern12_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles (per the Oct 10, 2026 ticker-role convention:
# roles live here, not in universe8).
_TICKERS = {
    "equity": "SPY",  # S&P 500 (repo: S&P 500 Total Return)
    "bond": "IEF",  # 7-10Y Treasury TR (repo: DGS10-derived 10Y TR)
    "gold": "GLD",  # gold (repo: GC=F futures pre-2004)
    "cash": "BIL",  # 3M T-bills (repo: DTB3-derived cash) — allocation leg
    # BIL only starts May 2007, so the excess-of-cash signal denominators
    # use SHY (1-3Y Treasury, from Jul 2002) — a documented deviation; the
    # cash *holding* remains BIL.
    "cash_signal": "SHY",
}

LOOKBACKS = (8, 9, 10)  # months, per repo spec
AVG2_SMA_LOOKBACK = 9  # documented assumption for the 2 equity-only
# avg-2m signals (median of 8/9/10)

# ============================================================
# ERN 12-SIGNAL MODE REGISTRY
# ============================================================
ERN12_MODE_REGISTRY = {
    "ern12_base": {
        "tickers": _TICKERS,
        "label": "ERN 12-signal momentum, 70/20/10 base (repo spec)",
        "base_weights": (0.70, 0.20, 0.10),  # (equity, bond, gold)
        "citation": (
            "12 momentum signals per asset (8/9/10m x SMA-xover / "
            "point-in-time x raw / excess-of-cash) + 2 equity-only "
            "avg-2m signals; signal strength scales the 70/20/10 "
            "base weights via the hierarchical cascade; remainder "
            "to cash. Early Retirement Now SWR Series Part 63 / "
            "wae505/momentum."
        ),
    },
    "ern12_aggressive": {
        "tickers": _TICKERS,
        "label": "ERN 12-signal momentum, 80/15/5 base (higher equity cap)",
        "base_weights": (0.80, 0.15, 0.05),
        "citation": (
            "Same 12/14-signal engine as ern12_base with a higher "
            "equity cap (80/15/5 base). Our extension — not in the "
            "repo."
        ),
    },
}

MODE_REGISTRY = ERN12_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"ERN12": ["ern12_base", "ern12_aggressive"]}


class ERN12(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ERN12":
        key = mode.lower()
        if key not in ERN12_MODE_REGISTRY:
            raise ValueError(f"Unknown ERN12 mode: {key}")
        cfg = ERN12_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return ERN12(
            tickers=tickers,
            mode=key,
            base_weights=kwargs.pop("base_weights", cfg["base_weights"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="ern12_base", base_weights=(0.70, 0.20, 0.10), **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.base_weights = base_weights
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        # Trading-days-only: drop weekend rows the panel carries.
        px = px[px.index.weekday < 5]
        needed = [self.tickers[r] for r in ("equity", "bond", "gold", "cash", "cash_signal")]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px[needed]

    @staticmethod
    def _month_ends(dates):
        return dates.to_series().groupby(dates.to_period("M")).tail(1).index

    def _signals(self, closes: pd.Series, cash: pd.Series):
        """Return DataFrame of 0/1 signals (columns) indexed by month-end.

        Rows are NaN until every input to every signal is computable —
        comparisons against a NaN SMA/lookback price must yield NaN, not
        0, so the strategy emits no weights through the warmup.
        """
        months = closes.index
        # Excess-of-cash series: rebased asset / rebased cash.
        exc = (closes / closes.iloc[0]) / (cash / cash.iloc[0])
        sig = pd.DataFrame(index=months)
        for n in LOOKBACKS:
            sma = closes.shift(1).rolling(n).mean()
            sma_e = exc.shift(1).rolling(n).mean()
            ok = sma.notna() & closes.shift(n).notna()
            ok_e = sma_e.notna() & exc.shift(n).notna()
            sig[f"sma{n}"] = (closes > sma).astype(float).where(ok)
            sig[f"pit{n}"] = (closes > closes.shift(n)).astype(float).where(ok)
            sig[f"sma{n}x"] = (exc > sma_e).astype(float).where(ok_e)
            sig[f"pit{n}x"] = (exc > exc.shift(n)).astype(float).where(ok_e)
        return sig

    def _compute_monthly_weights(self, px_daily):
        cols = [self.tickers[r] for r in ("equity", "bond", "gold", "cash")]
        eq, bd, gd, cs = (self.tickers[r] for r in ("equity", "bond", "gold", "cash"))
        csh_sig = self.tickers["cash_signal"]
        # Month-end closes (last trading day of each month).
        me = month_end(px_daily, "last")
        months = me.index

        eq_s = self._signals(me[eq].dropna(), me[csh_sig].dropna())
        bd_s = self._signals(me[bd].dropna(), me[csh_sig].dropna())
        gd_s = self._signals(me[gd].dropna(), me[csh_sig].dropna())

        # Equity-only extra: avg of last 2 months vs 9m SMA, raw + excess.
        c = me[eq].dropna()
        cash = me[csh_sig].dropna().reindex(c.index)
        exc = (c / c.iloc[0]) / (cash / cash.iloc[0])
        avg2 = (c + c.shift(1)) / 2.0
        avg2e = (exc + exc.shift(1)) / 2.0
        n = AVG2_SMA_LOOKBACK
        sma = c.shift(1).rolling(n).mean()
        smae = exc.shift(1).rolling(n).mean()
        ok = sma.notna() & c.shift(1).notna()
        eq_s["avg2"] = (avg2 > sma).astype(float).where(ok)
        eq_s["avg2x"] = (avg2e > smae).astype(float).where(ok)

        # Align every signal frame to the full month grid (dropna() above
        # shortens the index; reindex restores it with NaN = not computable).
        eq_s = eq_s.reindex(months)
        bd_s = bd_s.reindex(months)
        gd_s = gd_s.reindex(months)

        def combined(s):
            # Row-wise mean of available signals; NaN until all computable.
            return s.mean(axis=1, skipna=False)

        sig_eq, sig_bd, sig_gd = combined(eq_s), combined(bd_s), combined(gd_s)

        w_eq_base, w_bd_base, w_gd_base = self.base_weights
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        valid = sig_eq.notna() & sig_bd.notna() & sig_gd.notna()
        for rdate in months[valid]:
            se, sb, sg = sig_eq.loc[rdate], sig_bd.loc[rdate], sig_gd.loc[rdate]
            # Hierarchical cascade (repo allocation logic).
            w_gd = w_gd_base * sg
            unused_gd = w_gd_base * (1.0 - sg)
            w_eq = (w_eq_base + unused_gd) * se
            unused_eq = (w_eq_base + unused_gd) * (1.0 - se)
            w_bd = (w_bd_base + unused_eq) * sb
            w_cs = 1.0 - w_gd - w_eq - w_bd
            B.loc[rdate, gd] = w_gd
            B.loc[rdate, eq] = w_eq
            B.loc[rdate, bd] = w_bd
            B.loc[rdate, cs] = w_cs

        # Trim pre-history: no weights before first valid signal row.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active.reindex(months).fillna(False) & ~np.isclose(sums.values, 1.0, atol=1e-8)
        if bad.any():
            raise RuntimeError(f"ERN12 weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in ERN12_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = ERN12.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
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
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "ern12_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
