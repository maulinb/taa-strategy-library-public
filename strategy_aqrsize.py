#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Asness, C., Frazzini, A., Israel, R., Moskowitz, T. &
      Pedersen, L., "Size Matters, If You Control Your Junk",
      Journal of Financial Economics, 2018
    - Status: rule-replicated (the paper's headline result -- the size
      premium re-emerges once quality/junk is controlled for -- and its
      long small / short large construction are public; the exact
      quality score is the paper's QMJ composite).
    - What we implemented: the paper's tradable core as liquid ETFs.
      Long-short mode: long small-cap quality (50% IJR + 50% QUAL),
      short large-cap (100% SPY, which contains the "junk" the paper
      shorts against) -- dollar-neutral, 200% gross. Long-only mode:
      50% IJR + 50% QUAL, no short leg. Monthly rebalance (static
      target weights).
    - Our deviations:
      [D1] The paper sorts individual stocks on size and its QMJ
           (quality-minus-junk) composite and goes long small/high-
           quality, short large/low-quality. We proxy: IJR (S&P
           SmallCap 600) for small, QUAL (MSCI USA Quality) for the
           quality control, SPY for the large-cap short leg. No
           within-cap quality double-sort is possible with these ETFs.
      [D2] Static weights (the paper rebalances monthly on fresh sorts;
           the ETF tilt is the through-time average of that idea).
      [D3] QUAL inception (2013-07) binds the window: 2013-08 ->.
    - Validation: the paper's headline is a premium EXISTENCE claim
      (size works once junk is controlled), not a single backtest
      figure to match. Measured (2013-08-01 -> 2026-10-14): LS -1.87%
      CAGR / -0.37 Sharpe / -26.94% MaxDD; long-only 11.88% / 0.77 /
      -38.19%. The LS mode's negative result is the honest 2013-2026
      outcome (mega-cap concentration regime) -- a documented contrary
      result for this window, not a replication failure of the paper's
      long-horizon claim. Dollar-neutrality (LS) verified daily.

ALGORITHM INTUITION:
  The small-cap premium looks dead because small-cap indexes are full
  of junk -- unprofitable, lottery-ticket firms that drag the average
  down. Control for quality (require profitability, the paper's QMJ
  leg) and the size effect comes back to life: small, profitable
  firms beat large firms. The bet is a structural characteristic
  premium, not timing: hold small-cap quality against large-cap
  (which embeds the junk) and collect the spread.

WHEN IT WORKS:
  Quality-led small-cap regimes: profitable small caps compounding
  while large-cap junk (unprofitable mega-cap concept stocks) lags.
  Broad small-cap rallies where the quality filter keeps the portfolio
  in the compounders rather than the lottery tickets.

WHEN IT DOESN'T:
  Junk rallies: speculative, unprofitable small caps leading (meme
  episodes, late-cycle risk-on) -- the quality control underperforms
  the junk it excludes, and the SPY short leg owns the winners.
  Mega-cap concentration regimes (the short SPY leg bleeds).

PAPER-UNIQUE ITEMS:
  - "Size matters IF you control your junk": the size premium is
    conditional on quality, not unconditional -- the paper's central
    reversal of the "size is dead" consensus.
  - QMJ (quality-minus-junk) as the control leg: profitability-based
    quality, not value or momentum.
  - Long small / short large CONSTRUCTION with the quality screen
    applied (not small-minus-big alone).
  - REFRAMED MODE `aqrsize_reframed` (our addition, Oct 2026; approach B
    -- regime-gated short): the -100% SPY short is taken only when SPY's
    month-end close < 200-day MA (defensive regime, PIT); otherwise the
    book runs long-only 50% IJR + 50% QUAL. Long leg byte-identical to
    `aqrsize_ls` in every month. Rationale: the drawdown anatomy shows
    the short leg bled for nine straight years (2017-2025) while the
    long leg lagged -- the hedge only pays in defensive regimes.

DRAWDOWN ANATOMY:
  (From this implementation's own backtest, 2013-08 -> 2026-10-13;
  observed, not inferred.)
  - Episode 1 (LS): 2016-12-08 -> 2025-11-03: -26.94% (not recovered as
    of 2026-10-13). Cause: the 2017-2025 mega-cap concentration regime.
    Mechanism: the short-SPY leg bled for nine years while long
    small-cap quality lagged -- BOTH legs wrong-footed at once, which
    is why the LS mode's full-window CAGR is -1.87%. Lesson: the
    quality-controlled size premium is a multi-decade proposition; a
    13-year window dominated by large-cap growth can keep it underwater
    the entire time. This is a documented contrary result for the LS
    mode in this window, not a replication failure of the paper's
    long-horizon claim.
  - Episode 2 (long-only): 2020-01-17 -> 2020-03-23: -38.19%
    (recovered 2020-11-09). Cause: COVID small-cap crash. Mechanism:
    50% IJR wore the small-cap liquidity selloff (-40%+) in full; the
    quality leg (QUAL) cushioned only at the margin.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename --
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none -- see paper map and full library run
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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IJR", "QUAL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# TICKER ROLES (per-algorithm; read from config, never literals)
# ============================================================
_TICKERS = {
    "small": "IJR",  # small-cap leg
    "quality": "QUAL",  # quality control leg [D1]
    "large": "SPY",  # large-cap short leg (embeds the "junk")
}

AQRSIZE_MODE_REGISTRY = {
    "aqrsize_ls": {
        "tickers": _TICKERS,
        "label": "AQR Size + Quality - Long/Short (Asness et al. 2018)",
        "long_short": True,
        "citation": (
            "Asness et al. 2018 (JFE, 'Size Matters, If You Control Your "
            "Junk'): long small-cap quality (IJR/QUAL), short large-cap "
            "(SPY); dollar-neutral"
        ),
    },
    "aqrsize_longonly": {
        "tickers": _TICKERS,
        "label": "AQR Size + Quality - Long-only (Asness et al. 2018)",
        "long_short": False,
        "citation": ("Asness et al. 2018 (JFE): long-only leg -- 50% IJR + 50% QUAL, no short"),
    },
    "aqrsize_reframed": {
        "tickers": _TICKERS,
        "label": "AQR Size + Quality - Regime-gated short (reframed)",
        "long_short": "gated",
        "citation": (
            "Our reframe of aqrsize_ls (approach B, Oct 2026): the -100% "
            "SPY short leg bleeds in bull markets, so it is taken only "
            "in defensive regimes (SPY month-end close < 200-day MA); in "
            "bull regimes the book runs long-only 50% IJR + 50% QUAL. "
            "Long leg identical to aqrsize_ls in all months."
        ),
    },
}

MODE_REGISTRY = AQRSIZE_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AQRSize": ["aqrsize_ls", "aqrsize_longonly", "aqrsize_reframed"]}


class AQRSize(Algo):
    """Small-cap quality vs large-cap: the quality-controlled size bet."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AQRSize":
        key = mode.lower()
        if key not in AQRSIZE_MODE_REGISTRY:
            raise ValueError(f"Unknown aqrsize mode: {mode}")
        cfg = AQRSIZE_MODE_REGISTRY[key].copy()
        return AQRSize(mode=key, config=cfg, **kwargs)

    def __init__(self, mode="aqrsize_ls", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        t = self.config["tickers"]
        self.small, self.quality, self.large = t["small"], t["quality"], t["large"]
        self.investable = [self.small, self.quality, self.large]
        self.long_short = self.config.get("long_short", True)
        # "gated" = regime-gated short (reframed mode): short leg only in
        # defensive regimes, long-only otherwise.
        self.gated = self.long_short == "gated"

    # --------------------------------------------------------
    # MONTHLY WEIGHTS (static targets; monthly rebalance [D2])
    # --------------------------------------------------------
    def _target_weights(self, short_on: bool = True) -> dict:
        w = {self.small: 0.5, self.quality: 0.5, self.large: 0.0}
        do_short = (self.long_short is True) or (self.gated and short_on)
        if do_short:
            w[self.large] = -1.0
        return w

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily[self.investable]
        valid = px.notna().all(axis=1)
        me = px[valid].groupby(px[valid].index.to_period("M")).tail(1).index
        if me[-1] != me[-1].to_period("M").to_timestamp("M"):
            me = me[:-1]

        # Regime gate (reframed mode only): defensive iff SPY month-end
        # close < 200-day MA, computed PIT (rolling mean is causal).
        # NOTE: taa_prices has weekend/holiday NaN rows -- dropna first
        # so the 200-observation window is 200 trading days.
        gate = None
        if self.gated:
            spy = prices_daily[self.large].dropna().sort_index()
            spy = spy[spy.index.weekday < 5]
            ma200 = spy.rolling(200, min_periods=200).mean()
            gate = pd.Series(
                {
                    t: bool(spy.loc[t] < ma200.loc[t]) if t in ma200.index and pd.notna(ma200.loc[t]) else True
                    for t in me
                }
            )

        W = pd.DataFrame(0.0, index=me, columns=self.investable)
        for t in me:
            tw = self._target_weights(short_on=True if gate is None else gate.loc[t])
            for k, v in tw.items():
                W.loc[t, k] = v
        # no pre-history emission: QUAL (2013-07) binds via the all-valid
        # gate on `me`, so every emitted month has full history.
        sums = W.sum(axis=1)
        if self.gated:
            ok = np.isclose(sums.values, 0.0, atol=1e-10) | np.isclose(sums.values, 1.0, atol=1e-10)
        else:
            target = 0.0 if self.long_short else 1.0
            ok = np.isclose(sums.values, target, atol=1e-10)
        if not ok.all():
            bad = W.index[~ok][0]
            raise RuntimeError(f"AQRSize net weights invalid at {bad}")
        return W

    # --------------------------------------------------------
    # DAILY EXECUTION (Convention A: runner applies B.shift(1))
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights(prices_daily)
        start_date = monthly_weights.index[0].normalize() + pd.Timedelta(days=1)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# MAIN -- smoke test + rule-conformance checks
# ============================================================
from taa_common.metrics import _stats_from_weights


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback

    tickers = sorted(set(_TICKERS.values()))
    print(f"Loading prices {tickers} ...")
    prices = load_prices_with_fallback(tickers)
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    for mode in ["aqrsize_ls", "aqrsize_longonly"]:
        algo = AQRSize.from_registry(mode)
        res = algo.run(prices)
        s, eq, _ = _stats_from_weights(res.B, res.X)
        start = res.B[res.B.abs().sum(axis=1) > 1e-12].index[0]
        print(f"\n>>> {mode}  {start.date()} -> {eq.index[-1].date()}")
        for k in ("CAGR", "Sharpe", "MaxDD"):
            print(f"    {k}: {s[k]}")

        # rule-conformance: static target weights every active month
        W = algo._compute_monthly_weights(prices)
        tw = algo._target_weights()
        for col, want in tw.items():
            assert np.allclose(W[col].values, want, atol=1e-12), f"{col} weight != target"
        net = W.sum(axis=1)
        want_net = 0.0 if algo.long_short else 1.0
        assert np.allclose(net.values, want_net, atol=1e-10)
        gross = W.abs().sum(axis=1)
        want_gross = 2.0 if algo.long_short else 1.0
        assert np.allclose(gross.values, want_gross, atol=1e-10)
        print(f"    dollar-neutral={algo.long_short}, gross {want_gross:.0f}x: OK")
        print("    rule checks passed.")


if __name__ == "__main__":
    main()
