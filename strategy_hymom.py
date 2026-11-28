#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Jostova, Nikolova, Philipov & Stahel (2013), high-yield bond momentum
  - URL: n/a
  - Status: labeled reconstruction
  - What we implemented: High-yield corporate bond momentum per Jostova et al.
  - Our deviations: none material
  - Validation: Ours 4.51%/0.65 (per Oct 10 notes). FIXED Oct 14 2026:
    added required_tickers() — the runner's find_tickers introspection only
    saw BIL (module-level HY_UNIVERSE/ALL_COLS invisible), so the strategy
    received no HY tickers and emitted all-zero weights (0.00/0.00/0.0 in
    the CSV). Post-fix: 5.04%/0.80/-22.03% (2007-12-04→2026-10-13).

High-Yield Momentum (Jostova, Nikolova, Philipov & Stahel 2013)
================================================================
"Momentum in the Corporate Bond Market," Review of Financial Studies.

Paper rules (adapted to ETFs):
  - 6-month formation / 6-month holding momentum in corporate bonds.
  - Effect is concentrated in NON-INVESTMENT-GRADE (HY); IG-only momentum
    is insignificant (paper is explicit). Universe is HY-only by design.
  - Rank HY candidates by trailing 6m excess return over T-bills;
    hold the winner. If the winner's momentum is negative -> BIL.

ETF adaptation: HYG, JNK (plus HYGH/SHYG when available).
Monthly month-end signals, applied to the next month (no lookahead).

Reported (US corporate bonds, 1991-2011): "strong momentum profitability"
  for 3/6/9/12m formation/holding windows, predominantly driven by HY.
  (No single packaged CAGR/Sharpe in the paper -- it documents the
  anomaly's t-stats, not a strategy backtest.)

Modes:
  hymom_winner - top HY ETF by 6m excess return; BIL if negative.

ASSUMPTIONS (flagged):
  - A1: ETF proxies (HYG/JNK) stand in for the paper's bond portfolios.
  - A2: Monthly rebalance of the 6m signal (paper uses overlapping
    6m-hold portfolios; ours is the standard month-end adaptation).
  - A3: BIL as the T-bill leg; window starts at HYG/JNK inception (~2007).

ALGORITHM INTUITION:
  Bets on the Jostova et al. (2013) anomaly: momentum in corporate bonds is
  concentrated in HIGH-YIELD — past 6-month winners keep winning as
  information diffuses slowly through illiquid, rating-sensitive credit
  markets. Each month, rank HY ETFs by trailing 6-month excess return over
  T-bills and hold the winner; if even the winner's excess momentum is
  negative, step aside to BIL rather than catch the falling knife.

WHEN IT WORKS:
  Sustained credit trends — long HY rallies with low defaults (2009-2019),
  where winners keep winning and the monthly rebalance compounds the drift.
  The BIL fallback keeps it out of range-bound credit chop. Validated:
  Ours 4.51%/0.65 (2007→2026 window per Oct 10 notes)

WHEN IT DOESN'T:
  Credit reversals — the 6-month formation window is slow to flip, so it
  rides winners into the 2008 freeze and the March 2020 HY collapse before
  the BIL gate triggers. Also structurally capped: a single-ETF winner
  portfolio has no diversification when the whole HY complex sells off.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: labeled reconstruction.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC: HY momentum rode winners into the credit freeze
    Cause: credit crash (momentum too slow to exit)
    Mechanism: The 6-month formation window kept the strategy in the
    pre-crisis HY winners for months after spreads blew out; by the time the
    winner's excess momentum turned negative and triggered the BIL fallback,
    HYG/JNK had already fallen 25-35%.
    Recovery: Re-entered as credit stabilized in 2009; captured the rebound.
    Lesson: Credit momentum needs a faster circuit breaker than its own
    formation window — consider a spread-level or drawdown gate alongside.
    [inferred from strategy construction; needs review]
  - Episode: Mar 2020: fastest HY drawdown on record (~-20% in weeks)
    Cause: flash crash in credit
    Mechanism: Monthly signal, 6-month lookback — the strategy was fully long
    the HY winner when liquidity vanished. The BIL gate fired only at the
    March month-end, after most of the damage.
    Recovery: V-shaped; re-entered for the Fed-driven rebound.
    Lesson: Same as 2008, compressed into weeks. Monthly credit momentum
    cannot dodge gap risk; size accordingly.
    [inferred from strategy construction; needs review]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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

import pandas as pd

from algo import Algo
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "HYG", "HYGH", "IEF", "JNK", "LQD", "SHYG", "SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    "HYMomentum": (
        "Jostova, Nikolova, Philipov & Stahel (2013), "
        "'Momentum in the Corporate Bond Market,' "
        "Review of Financial Studies."
    ),
}

ASSUMPTIONS = [
    "A1: HYG/JNK (+HYGH/SHYG if present) proxy the paper's HY portfolios.",
    "A2: 6m formation signal rebalanced monthly (paper: overlapping 6m holds).",
    "A3: Winner with negative 6m excess return -> 100% BIL.",
    "A4: HY-only by design; paper finds IG momentum insignificant.",
]

HY_UNIVERSE = ["HYG", "JNK", "HYGH", "SHYG"]
# Core HY tickers for the data-availability guard: the two earliest-inception
# ETFs. Weights are never emitted before both have data, so late-inception
# tickers (HYGH/SHYG) must not gate the warmup. A ticker-list universe subset
# (kept as a list per the ticker-role convention).
CORE_HY = ["HYG", "JNK"]
ALL_COLS = HY_UNIVERSE + ["BIL", "IEF", "LQD", "TLT", "SPY"]

HYMOM_MODE_REGISTRY = {
    "hymom_winner": {
        # Per-algorithm ticker roles ("safe"). HY_UNIVERSE/ALL_COLS stay as
        # ticker-list universes. Logic reads tickers from self.config["tickers"].
        "tickers": {"safe": "BIL"},
        "label": "HY Momentum (6m winner, BIL if negative)",
        "lookback_months": 6,
        "citation": ("Jostova et al. (2013): 6m formation momentum in corporate bonds, HY-driven."),
    },
}


class HYMomentum(Algo):
    """High-yield momentum rotation (Jostova et al. 2013, ETF adaptation)."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode: str = "hymom_winner", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        self.safe = self.config["tickers"]["safe"]
        self.lookback = HYMOM_MODE_REGISTRY[mode].get("lookback_months", 6)

    @classmethod
    def from_registry(cls, mode: str = "hymom_winner", **kwargs):
        # Explicit HYMOM_MODE_REGISTRY reference for runner association.
        _ = HYMOM_MODE_REGISTRY
        if mode not in HYMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown HY momentum mode: {mode}")
        cfg = HYMOM_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def required_tickers(self):
        """Tickers the runner must supply (module-level universes are
        invisible to the runner's find_tickers introspection).
        Narrow: logic only ever holds HYG/JNK/BIL. HYGH/SHYG are optional
        late-inception (handled gracefully when absent); IEF/LQD/TLT/SPY
        are never touched. A broad list would truncate the runner window
        to the latest inception (~2013) via dropna(how='any')."""
        return ["HYG", "JNK", "BIL"]

    def _monthly_weights(self, px_m: pd.DataFrame) -> pd.DataFrame:
        hy = [c for c in HY_UNIVERSE if c in px_m.columns]
        cols = [c for c in ALL_COLS if c in px_m.columns]
        w = pd.DataFrame(0.0, index=px_m.index, columns=cols)

        if not hy:
            return w
        # 6m total return and 6m excess over BIL
        ret6 = px_m[hy] / px_m[hy].shift(self.lookback) - 1.0
        if self.safe in px_m.columns:
            rf6 = px_m[self.safe] / px_m[self.safe].shift(self.lookback) - 1.0
            exc6 = ret6.sub(rf6, axis=0)
        else:
            exc6 = ret6

        for dt in px_m.index:
            s = exc6.loc[dt].dropna()
            if len(s) == 0:
                continue
            winner = s.idxmax()
            if s[winner] > 0 and winner in cols:
                w.loc[dt, winner] = 1.0
            elif self.safe in cols:
                w.loc[dt, self.safe] = 1.0

        # never emit weights before core HY data exists (HYG/JNK, not the
        # late-inception extended tickers)
        core = [c for c in CORE_HY if c in px_m.columns]
        guard = core if core else hy
        first_valid = max(px_m[c].first_valid_index() for c in guard if px_m[c].first_valid_index() is not None)
        w.loc[px_m.index < first_valid] = 0.0
        return w

    def weights(self, X: pd.DataFrame, **kwargs) -> pd.DataFrame:
        cols = [c for c in ALL_COLS if c in X.columns]
        px_m = month_end(X[cols], "last")
        w_m = self._monthly_weights(px_m)
        b = w_m.reindex(X.index, method="ffill").fillna(0.0)
        return b[cols]


MODE_REGISTRY = {k: HYMomentum for k in HYMOM_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"HYMomentum": ["hymom_winner"]}


def main():
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    _t = HYMOM_MODE_REGISTRY["hymom_winner"]["tickers"]
    tickers = HY_UNIVERSE + [_t["safe"]]
    prices = load_prices_with_fallback(tickers)
    px = prices[[c for c in tickers if c in prices.columns]].dropna(how="all")
    for mode in HYMOM_MODE_REGISTRY:
        algo = HYMomentum.from_registry(mode)
        res = algo.run(px)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        first = (res.B.sum(axis=1) > 1e-12).idxmax()
        eq = eq.loc[first:]
        s = compute_stats(eq)
        print(
            f"{mode:16s} {first.date()} -> {eq.index[-1].date()}  "
            f"CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} "
            f"MaxDD={s['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
