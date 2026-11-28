#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FACTOR MOMENTUM — EHSANI & LINNAINMAA (2022, JFE).
==================================================
"Factor Momentum and the Momentum Factor" (Ehsani & Linnainmaa,
Journal of Finance, vol. 77(3), 2022): momentum exists ACROSS FACTORS, not just
across stocks. A strategy that each month buys the factors with the
highest recent returns earns a large premium (~8%/yr in the paper)
that is DISTINCT from stock-level momentum — factor momentum survives
controlling for the UMD stock-momentum factor, and stock momentum
does not fully explain it.

Implementation here (ETF tradable version): at each month-end, rank
five liquid US factor ETFs by trailing 12-1 month return (skip the
most recent month, the standard Jegadeesh-Titman reversal guard),
long the top 2 equal-weighted, monthly rebalance:

  momentum = MTUM  (MSCI USA Momentum)
  value    = VLUE  (MSCI USA Value Factor)
  quality  = QUAL  (MSCI USA Quality Factor)
  min vol  = USMV  (MSCI USA Minimum Volatility)
  size     = IJR   (S&P SmallCap 600)

Modes:
  top2_12m — paper analog: top 2 by 12-1 return, equal weight.
  top1_12m — concentrated: top 1 by 12-1 return.
  top2_6m  — shorter lookback: top 2 by 6-1 return (tests signal decay).

INCEPTION LIMITS (binding): QUAL starts 2013-07-18, VLUE/MTUM
2013-04-18. No weights are emitted until ALL five ETFs have a full
lookback+skip of history, so the 12-1 modes start ~2014-08 and the
6-1 mode ~2014-02. This is the honest tradable window — the paper's
1960s-start factor series are academic long/shorts, not ETFs.

SOURCE:
  - Paper: Ehsani, S. & Linnainmaa, J.T. (2022), "Factor Momentum
    and the Momentum Factor", Journal of Finance 77(3): 1877-1919.
    DOI: 10.1111/jofi.13131.
  - Status: labeled reconstruction (paper uses academic long-short
    factor portfolios from 1963; ours is a 5-ETF long-only tradable
    analog from 2013 — different universe, different period, long-only).
  - What we implemented: month-end rank of 5 factor ETFs by trailing
    12-1 (or 6-1) total return; long top 2 (or top 1) equal-weighted;
    monthly rebalance; signal at month-end close, traded at the NEXT
    trading day's close; 2bps half-turnover cost.
  - Deviations from Ehsani & Linnainmaa (2022):
      * Academic long-short factors (HML/SMB/RMW/CMA/UMD/STR/LTR...)
        -> 5 liquid long-only factor ETFs (no shorting, no academic
        construction).
      * Paper formation window is 1-month-lagged 12-month return on
        monthly factor series; we use the same 12-1 (or 6-1) on ETF
        month-end closes.
      * Paper sample 1963-2019; ours starts 2014 (ETF inception bound).
      * Equal weight within the top-N vs the paper's volatility-scaled
        factor weights — OUR SPEC (5 ETFs, no vol targeting).
  - Published numbers we validate against:
      * Factor momentum long-short earns ~8% annual premium, Sharpe
        ~0.8-1.0, distinct from stock momentum (paper Table II / abstract).
      * Our long-only 5-ETF analog CANNOT match a long-short academic
        number; validation is directional (positive premium, low
        correlation to SPY momentum) not numeric.
  - Validation (measured) 2026-10-11, monthly rebalance,
    next-trading-day close execution, 2bps half-turnover:
      top2_12m  11.26% CAGR / 0.68 Sharpe / -33.80% MaxDD
                (TO 2.0x/yr, 2014-09-01 -> 2026-10-09)
      top1_12m  13.63% / 0.75 / -34.60% (TO 2.7x/yr)
      top2_6m   12.36% / 0.74 / -34.84% (TO 2.9x/yr,
                2014-03-03 -> 2026-10-09)
    vs SPY 13.76% / 0.83 / -33.72% over 2014-09-01 -> 2026-10-09.
    Directional verdict: the long-only 5-ETF analog roughly matches
    buy-and-hold (top1_12m edges it at 13.63% vs 13.76%) but does NOT
    reproduce the paper's ~8%/yr long-short premium — expected, given
    the different construction (long-only, 5 liquid ETFs, 2014+
    window vs academic long-short factors from 1963). Factor rotation
    added no value vs cap-weight in this window; concentration
    (top1) helped. No NaN warmup weights; signals start only when
    all 5 ETFs have full lookback+skip history.

ALGORITHM INTUITION:
  Factor returns persist: the economic regimes that reward value (or
  momentum, or quality) last longer than a month. Buying last year's
  winning factors is a bet that regime persistence > factor rotation
  speed. Ehsani & Linnainmaa's twist: this works even after hedging
  out stock-level momentum, so it is a distinct premium — possibly
  compensation for the crash risk of being long crowded factors, or
  slow capital moving between styles.

WHEN IT WORKS:
  Trending factor regimes: long value rallies (2021-2022), sustained
  momentum-factor runs (2017-2020), quality bid in late-cycle
  environments. Works when one or two factors dominate for quarters.

WHEN IT DOESN'T:
  Factor rotations/whipsaws: sharp style reversals (growth->value
  snap-backs, momentum crashes like 2009 or Mar-2020) — the strategy
  holds yesterday's winner into the reversal. Also suffers in
  "everything correlates to 1" drawdowns since all 5 ETFs are US
  equity beta (no defensive leg by construction).

PAPER-UNIQUE ITEMS:
  - 12-1 formation (skip 1 month) is the paper's formation; 6-1 mode
    tests the paper's finding that factor momentum decays with horizon.
  - Rank on TOTAL-RETURN (adjusted) closes — Yahoo auto_adjust=True.
  - All-5-valid rule: a month-end emits weights only if every ETF has
    lookback+skip months of history (no partial ranks, no NaN warmup
    weights — the plotting/data rule).
  - Execution: month-end signal -> traded at next trading day's CLOSE
    (B_d = monthly weights ffill+shift(1)). LABELED DEVIATION from the
    library's open-price convention: no daily open panel exists for
    these factor ETFs, so next-day close is the honest implementable
    choice. No lookahead: the signal uses only closes <= T.
  - Costs: 2bps half-turnover (GAMMA) charged on trade days on target-
    weight turnover (drift between rebalances ignored — approximation,
    documented).
  - Ticker roles live in MODE_REGISTRY "tickers" (momentum/value/
    quality/minvol/size) — logic never uses ticker literals.

DRAWDOWN ANATOMY:
  (From Oct 11, 2026 validation.)
  - All three modes share SPY-like drawdowns because all 5 factor
    ETFs are US equity beta: MaxDD -33.8% to -34.8% vs SPY -33.7%
    over the same window. There is NO defensive benefit by
    construction — factor momentum rotates within equity, it does
    not hedge it.
  - The 2020-03 and 2022 episodes hit every mode regardless of which
    factors were held (verified holdings: QUAL/USMV at 2019-12,
    MTUM/USMV at 2020-02, QUAL/IJR at 2021-12, VLUE/USMV at 2022-09)
    — diversification across factors did not diversify the market
    leg.
  - Observed vs inferred: MaxDD depths observed; episode attribution
    inferred from holdings — needs review.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "factormom")
  - Strategy-specific: data/factormom_validation_20261011.csv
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

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IJR", "MTUM", "QUAL", "USMV", "VLUE"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["factormom_validation_20261011.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PRICES = os.path.join(DATA, "taa_prices.csv")

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)

FACTOR_TICKERS = {
    "momentum": "MTUM",
    "value": "VLUE",
    "quality": "QUAL",
    "minvol": "USMV",
    "size": "IJR",
}

MODE_PARAMS = {
    # Paper analog: top 2 by trailing 12-1m return, equal weight.
    "top2_12m": {"n": 2, "lookback": 12, "skip": 1, "tickers": dict(FACTOR_TICKERS)},
    # Concentrated: top 1 by trailing 12-1m return.
    "top1_12m": {"n": 1, "lookback": 12, "skip": 1, "tickers": dict(FACTOR_TICKERS)},
    # Shorter lookback: top 2 by trailing 6-1m return.
    "top2_6m": {"n": 2, "lookback": 6, "skip": 1, "tickers": dict(FACTOR_TICKERS)},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class FactorMomentum(Algo):
    """Ehsani & Linnainmaa (2022) factor momentum on 5 factor ETFs."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FactorMomentum":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown factormom mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return FactorMomentum(mode=key, **cfg, **kwargs)

    def __init__(self, mode="top2_12m", n=2, lookback=12, skip=1, tickers=None, gamma=GAMMA, **kwargs):
        # Warmup: need lookback+skip months of history on every ETF.
        super().__init__(min_history_months=lookback + skip + 1, **kwargs)
        self.mode = mode
        self.n = int(n)
        self.lookback = int(lookback)
        self.skip = int(skip)
        self.tickers = tickers or dict(FACTOR_TICKERS)
        self.etfs = [
            self.tickers["momentum"],
            self.tickers["value"],
            self.tickers["quality"],
            self.tickers["minvol"],
            self.tickers["size"],
        ]
        self.gamma = float(gamma)
        self._first_signal = None

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _monthly_weights(self, closes_m: pd.DataFrame) -> pd.DataFrame:
        px = closes_m[self.etfs]
        # Formation return over months [T-skip-lookback, T-skip], i.e.
        # 12-1 for the paper analog (most recent month skipped).
        mom = px.shift(self.skip) / px.shift(self.skip + self.lookback) - 1.0
        B = pd.DataFrame(0.0, index=px.index, columns=self.etfs)
        for T in px.index:
            r = mom.loc[T].dropna()
            # All five ETFs must have a valid formation return — no
            # partial ranks, no NaN warmup weights.
            if len(r) != len(self.etfs):
                continue
            top = r.sort_values(ascending=False).head(self.n).index.tolist()
            B.loc[T, top] = 1.0 / len(top)
            if self._first_signal is None:
                self._first_signal = T
        # Trim the pre-signal warmup: no zero rows before the first signal.
        if self._first_signal is not None:
            B = B.loc[self._first_signal :]
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION (next-trading-day close, no lookahead)
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        px = prices_daily[self.etfs].sort_index()
        # Drop weekend rows (the panel keeps the raw Yahoo calendar).
        px = px[px.index.weekday < 5]
        closes_m = month_end(px[px.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be
        # real trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        closes_m = closes_m.set_axis(closes_m.index.to_period("M")).reindex(_td.to_period("M"))
        closes_m.index = _td
        B_m = self._monthly_weights(closes_m)
        if (B_m.sum(axis=1) <= 1e-12).all():
            raise ValueError("No valid factor-momentum signal in sample.")

        # Signal at month-end T close is tradable from the next trading
        # day: ffill month-end weights to daily (B_d[t] = decision at t;
        # the one-day execution lag is applied by the consumer).
        combined = B_m.index.union(px.index).sort_values()
        B_d = (B_m.reindex(combined).ffill().reindex(px.index)).fillna(0.0)
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        # Keep only the active window (first trade day onward).
        active = B_d.sum(axis=1) > 1e-12
        first = active.idxmax()
        B_d = B_d.loc[first:]
        X_d = X_d.loc[first:]

        # B_d[t] = target weights decided at close t (Convention A). The
        # one-day execution lag is applied here for the file's own net
        # equity (the runner applies it via res.B.shift(1)).
        B_exec = B_d.shift(1).fillna(0.0)
        rets = (B_exec * (X_d - 1.0)).sum(axis=1)
        # 2bps half-turnover on trade days (target-weight turnover;
        # intra-month drift ignored — documented approximation).
        to = B_exec.diff().abs().sum(axis=1) / 2.0
        to.iloc[0] = 0.0  # nothing held before the first decision day
        equity = ((1.0 + rets) * (1.0 - self.gamma * to)).cumprod()
        equity = equity / equity.iloc[0] * initial_wealth

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "nextday_close"
        res.equity_net = equity
        res.daily_turnover = to
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        if S is None:
            S = pd.read_csv(PRICES, index_col=0, parse_dates=True)
        return self.run_daily_direct(S[self.etfs])


MODE_REGISTRY = {k: FactorMomentum for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FactorMomentum": ["top2_12m", "top1_12m", "top2_6m"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    px = pd.read_csv(PRICES, index_col=0, parse_dates=True)
    rows = []
    for mode in MODE_PARAMS:
        a = FactorMomentum.from_registry(mode)
        res = a.run(px)
        eq = res.equity_net
        rets = eq.pct_change().dropna()
        years = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
        sharpe = rets.mean() / rets.std() * np.sqrt(252) if rets.std() > 0 else 0.0
        maxdd = (eq / eq.cummax() - 1).min()
        to_yr = res.daily_turnover.sum() / years
        # No-NaN warmup check: monthly weight rows must be clean.
        B_m = a._monthly_weights(month_end(px[a.etfs][px.index.weekday < 5], "last"))
        assert not B_m.isna().any().any(), "NaN in monthly weights!"
        assert (B_m.sum(axis=1) > 1e-12).all(), "Zero-weight month emitted!"
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(years, 2),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:10s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  TO/yr {to_yr:5.1f}x  "
            f"{eq.index[0].date()} -> {eq.index[-1].date()}"
        )
    out = os.path.join(DATA, "factormom_validation_20261011.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
