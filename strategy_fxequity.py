#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Papers:
    (1) Ranaldo & Soderlind (2010), "Safe Haven Currencies",
        Review of Finance 14(2), 385-407.
        URL: https://doi.org/10.1093/rof/rfq007
    (2) De Bock & de Carvalho Filho (2013/2015), "The Behavior of
        Currencies during Risk-Off Episodes", IMF WP.
        URL: https://www.elibrary.imf.org/view/journals/001/2013/228/article-A001-en.xml
    (3) Brunnermeier, Nagel & Pedersen (2008), "Carry Trades and
        Currency Crashes", NBER Macro Annual 2008.
        URL: https://www.nber.org/papers/w14473
    (4) Asness, Moskowitz & Pedersen (2013), "Value and Momentum
        Everywhere", Journal of Finance 68(3), 929-985.
        URL: https://doi.org/10.1111/jofi.12021
  - Practitioner concepts (no published backtest; cited as motivation only):
    Dollar-smile theory (dollar strengthens both on US outperformance
    and in extreme risk-off); risk-on/risk-off cross-asset rotation
    (ATAC/Gayed lumber-gold framework uses a different signal).
  - Status: ORIGINAL SYNTHESIS. The papers document safe-haven FX
    behavior and cross-asset momentum commonality; none publishes a
    tradable strategy that rotates BETWEEN currencies and equities.
    strategy_fx_safehaven.py (same repo) rotates WITHIN FX
    (safe-haven vs commodity currencies). This file fills the gap:
    the defensive leg is currencies, the offensive leg is equities,
    and a monthly regime gate switches between the two asset classes.
    Labeled original research, not a replication.
  - What we implemented (monthly, month-end signals, applied next
    month, no lookahead):
      fxeq_spy12m:     risk-off (SPY 12m total-return momentum < 0)
                       -> 50/50 FXY (JPY) / FXF (CHF); else 100% SPY.
      fxeq_spy12m_usd: same gate; defensive leg 50/50 FXY / UUP (USD)
                       for dollar-funding-squeeze episodes (Mar 2020).
      fxeq_dollar:     risk-off only when SPY 12m < 0 AND UUP 12m > 0
                       (dollar strength confirms the risk-off regime);
                       defensive 50/50 FXY/FXF; else 100% SPY.
      fxeq_qqq:        same gate as fxeq_spy12m; risk-on leg 100% QQQ
                       (growth tilt) instead of SPY.
  - Our deviations:
    (1) Papers are spot-FX / cross-country regressions; ours is
        long-only currency ETFs vs equity ETFs (no shorts, no leverage).
    (2) Ranaldo & Soderlind identify risk-off from daily equity/bond/
        FX-vol regressions; our gate is the coarse monthly SPY 12m
        momentum sign — tradeable but slow.
    (3) Asness et al. document momentum commonality across asset
        classes; we use it only to justify a momentum gate that spans
        FX and equities, not to build their long-short factors.
  - Validation: our numbers vs the (non-existent) source claim —
    there is no published FX-equity rotation backtest to replicate
    against. Crisis-period behavior (2008 tail, 2020, 2022) measured
    directly in DRAWDOWN ANATOMY.

ALGORITHM INTUITION:
  Bets that the risk-on/risk-off divide cuts ACROSS asset classes,
  not just within them. When equities enter a sustained drawdown,
  capital flees to safe-haven currencies (JPY, CHF, USD), which
  appreciate precisely when equities fall — a natural hedge with
  near-zero correlation to the equity leg in normal times. When the
  regime is risk-on, nothing beats owning equities themselves, so
  the strategy holds SPY (or QQQ) outright rather than settling for
  the low expected return of FX. The edge, if any, is entirely in
  the timing of the switch: dodge the grinding bear in appreciating
  currencies, then ride the recovery in stocks.

WHEN IT WORKS:
  Grinding, multi-month equity bears where the 12m gate flips early
  enough: 2008H2-2009H1 (JPY/CHF bid through the unwind), 2022
  (dollar wrecking-ball year — UUP mode shines). Any sustained
  risk-off regime lasting longer than the gate's ~6-12m recognition
  lag. The dollar-confirmed mode works when risk-off coincides with
  actual dollar strength (2008, 2022) rather than dollar weakness.

WHEN IT DOESN'T:
  V-shaped shocks (Mar 2020): the 12m gate is still risk-on through
  the fastest part of the fall, so the strategy rides equities down
  and flips defensive for the choppy recovery — the worst of both.
  Choppy range-bound markets: the binary gate whipsaws between SPY
  and FX, paying drag both ways while FX legs bleed negative carry.
  Dollar-weak risk-off (rare): the dollar-confirmed mode stays in
  equities through a genuine drawdown because UUP momentum never
  confirms. Prolonged equity bull markets: the strategy IS the market
  (100% SPY) and adds nothing over buy-and-hold.

PAPER-UNIQUE ITEMS:
  - Ranaldo & Soderlind (2010): JPY appreciates vs USD when US stocks
    fall and FX volatility rises (daily regression betas). Our gate:
    SPY 12m momentum < 0. Same directional identification, coarser.
  - De Bock & de Carvalho Filho: JPY and CHF are the ONLY two
    currencies appreciating vs USD on average during risk-off
    episodes. Our defensive basket = exactly FXY + FXF (mirrors
    strategy_fx_safehaven.py).
  - Brunnermeier, Nagel & Pedersen (2008): funding currencies (JPY,
    CHF) have positive return skewness — they spike UP in unwinds,
    which is when an equity-timing strategy most needs its hedge to
    work. This is the theoretical core of the FX defensive leg.
  - Asness, Moskowitz & Pedersen (2013): momentum works across asset
    classes with common comovement. Justifies using ONE momentum gate
    (equity 12m) to time a cross-asset switch rather than separate
    per-asset signals.
  - What distinguishes this implementation: the switch is BETWEEN
    asset classes (currencies <-> equities), not within FX. No paper
    publishes this construction; it is our synthesis of the cited
    literatures.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC unwind (Sep 2008 - Mar 2009).
    Depth: strategy MaxDD only -10.39% (fxeq_spy12m); +12.41%
    total return 2007-2009 while SPY lost ~-50%.
    Cause: funding-liquidity collapse / carry unwind.
    Mechanism: SPY 12m momentum was already negative by the Sep
    2008 signal date, so the strategy sat in JPY/CHF through the
    worst of the unwind (both appreciated ~20-30% vs high-beta FX).
    The UUP defensive variant did even better (+17.63%, -8.94%
    MaxDD) as the dollar rallied. Lesson: the 12m gate is slow but
    the GFC was a slow, grinding regime — exactly what the gate is
    built for. [measured 2008-03-31->2026-10-09 run]
  - Episode: Mar 2020 COVID crash.
    Depth: -33.72% MaxDD — the strategy's WORST drawdown, all from
    this episode. Full-year 2020 only +3.91%.
    Cause: dash-for-cash / dollar funding squeeze; -34% SPY in
    ~5 weeks.
    Mechanism: SPY 12m momentum was positive into Feb 2020, so the
    gate held 100% SPY through the entire crash; flipped defensive
    (JPY/CHF) only for the choppy recovery, missing the rebound.
    Worst of both worlds. Lesson: 12m gates cannot catch V-shaped
    shocks; they are built for grinding regimes. This single
    episode defines the strategy's MaxDD. [measured]
  - Episode: 2022 bear market (Jan - Oct 2022).
    Depth: -12.74% total, -21.71% MaxDD (fxeq_spy12m).
    Cause: rate shock; SPY -25%, bonds down simultaneously.
    Mechanism: grinding decline let the 12m gate flip defensive
    mid-year; the defensive FX leg cushioned but did not erase the
    first-half equity losses. The UUP variant (-12.61%, -18.22%
    MaxDD) edged ahead via dollar strength. Lesson: slow bears are
    the strategy's home turf, but the gate still eats the first
    ~6 months of decline before recognizing the regime. [measured]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this
    filename — original synthesis, no source claim to beat)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/
    MaxDD across all strategies, same window)
  - Strategy-specific validation: run this file's __main__ for
    per-mode stats incl. crisis subperiods (2008, 2020, 2022).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe,
  rebalance rules, or data sources, you MUST update the
  documentation sections above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update WHERE TO FIND RESULTS with new file paths
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its
  code is worse than a file with no docs. When in doubt, mark a
  section "needs review" rather than leaving it wrong.
"""

import os

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["FXF", "FXY", "QQQ", "SPY", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))

# Universe: equity legs + safe-haven currency ETFs (all USD-quoted)
EQUITY_SPY = "SPY"
EQUITY_QQQ = "QQQ"
SAFE_FX = ["FXY", "FXF"]  # JPY, CHF (De Bock & de Carvalho Filho)
SAFE_FX_USD = ["FXY", "UUP"]  # JPY, USD (dollar funding-squeeze variant)
DOLLAR_TICKER = "UUP"  # dollar-strength confirmation leg
REGIME_TICKER = "SPY"  # equity regime proxy


# ============================================================
# FX-EQUITY MODE REGISTRY
# ============================================================
FXEQUITY_MODE_REGISTRY = {
    "fxeq_spy12m": {
        "label": "FX-Equity switch (SPY 12m gate): SPY vs 50/50 FXY/FXF",
        "variant": "spy12m",
        "citation": (
            "Original synthesis of Ranaldo & Soderlind (2010) safe-haven "
            "FX + equity momentum regime timing. Risk-off (SPY 12m mom < 0) "
            "-> 50/50 FXY/FXF; else 100% SPY. Monthly."
        ),
        "tickers": {
            "equity": "SPY",  # risk-on leg
            "safe1": "FXY",  # JPY — safe haven
            "safe2": "FXF",  # CHF — safe haven
            "regime": "SPY",  # equity regime proxy
        },
    },
    "fxeq_spy12m_usd": {
        "label": "FX-Equity switch (SPY 12m gate): SPY vs 50/50 FXY/UUP",
        "variant": "spy12m_usd",
        "citation": (
            "Same synthesis; defensive leg 50/50 FXY/UUP for "
            "dollar-funding-squeeze episodes (Mar 2020). Risk-off "
            "(SPY 12m mom < 0) -> 50/50 FXY/UUP; else 100% SPY. Monthly."
        ),
        "tickers": {
            "equity": "SPY",  # risk-on leg
            "safe1": "FXY",  # JPY — safe haven
            "safe2": "UUP",  # USD — funding squeeze bid
            "regime": "SPY",  # equity regime proxy
        },
    },
    "fxeq_dollar": {
        "label": "FX-Equity switch (dollar-confirmed): SPY vs 50/50 FXY/FXF",
        "variant": "dollar",
        "citation": (
            "Original synthesis; defensive only when SPY 12m < 0 AND "
            "UUP 12m > 0 (dollar strength confirms risk-off). Else 100% "
            "SPY. Tests whether the dollar adds signal beyond equity "
            "momentum alone. Monthly."
        ),
        "tickers": {
            "equity": "SPY",  # risk-on leg
            "safe1": "FXY",  # JPY — safe haven
            "safe2": "FXF",  # CHF — safe haven
            "dollar": "UUP",  # confirmation leg
            "regime": "SPY",  # equity regime proxy
        },
    },
    "fxeq_qqq": {
        "label": "FX-Equity switch (SPY 12m gate): QQQ vs 50/50 FXY/FXF",
        "variant": "qqq",
        "citation": (
            "Same synthesis with growth-tilted risk-on leg. Risk-off "
            "(SPY 12m mom < 0) -> 50/50 FXY/FXF; else 100% QQQ. Monthly."
        ),
        "tickers": {
            "equity": "QQQ",  # risk-on leg (growth tilt)
            "safe1": "FXY",  # JPY — safe haven
            "safe2": "FXF",  # CHF — safe haven
            "regime": "SPY",  # equity regime proxy (kept on SPY)
        },
    },
}

MODE_REGISTRY = FXEQUITY_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FXEquity": ["fxeq_spy12m", "fxeq_spy12m_usd", "fxeq_dollar", "fxeq_qqq"]}


# ============================================================
# FX-EQUITY ALGO
# ============================================================
class FXEquity(Algo):
    """FX-to-equity regime switch (monthly, binary)."""

    def __init__(self, variant="spy12m", mode="fxeq_spy12m", **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        if variant not in ("spy12m", "spy12m_usd", "dollar", "qqq"):
            raise ValueError(f"Unknown FXEquity variant: {variant}")
        self.variant = variant
        self.mode = mode
        cfg = FXEQUITY_MODE_REGISTRY[mode]
        tickers = cfg["tickers"]
        self.equity = tickers["equity"]
        self.safe = [tickers["safe1"], tickers["safe2"]]
        self.regime = tickers["regime"]
        self.dollar = tickers.get("dollar")
        self._need = sorted(
            set([self.equity, self.regime] + self.safe + ([self.dollar] if variant == "dollar" and self.dollar else []))
        )
        self.investable = sorted(set([self.equity] + self.safe))

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "FXEquity":
        key = mode.lower()
        if key not in FXEQUITY_MODE_REGISTRY:
            raise ValueError(f"Unknown FXEquity registry mode: {mode}")
        cfg = FXEQUITY_MODE_REGISTRY[key].copy()
        return FXEquity(
            variant=kwargs.pop("variant", cfg["variant"]),
            mode=key,
            **kwargs,
        )

    # --------------------------------------------------------
    # VALID START DATE
    # --------------------------------------------------------
    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        missing = [a for a in self._need if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        prices_m = prices_daily[self._need].groupby(prices_daily.index.to_period("M")).tail(1)
        valid = []
        for asset in self._need:
            s = prices_m[asset].dropna()
            if len(s) < 14:
                raise ValueError(f"{asset}: only {len(s)} monthly obs")
            valid.append(s.index[13])
        return max(valid)

    # --------------------------------------------------------
    # MONTHLY WEIGHTS
    # --------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame):
        prices_m = prices_daily[self._need].groupby(prices_daily.index.to_period("M")).tail(1)
        # 12m total-return momentum (month-end to month-end), no lookahead:
        # signal at month-end t uses data through t, applied to t+1.
        mom12 = prices_m.pct_change(12)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for i, date in enumerate(prices_m.index):
            row = pd.Series(0.0, index=self.investable)
            if i < 13:
                # warmup: park in equity leg (stripped by run() anyway)
                row[self.equity] = 1.0
                B.loc[date] = row
                continue

            spy_mom = mom12[self.regime].iloc[i]
            if pd.isna(spy_mom):
                defensive = False  # default risk-on pre-signal
            elif self.variant == "dollar":
                # Dollar must confirm the risk-off regime.
                uup_mom = mom12[self.dollar].iloc[i]
                defensive = spy_mom < 0 and not pd.isna(uup_mom) and uup_mom > 0
            else:
                defensive = spy_mom < 0

            if defensive:
                avail = [t for t in self.safe if not pd.isna(prices_m[t].iloc[i])]
                if avail:
                    row[avail] = 1.0 / len(avail)
                else:
                    row[self.equity] = 1.0
            else:
                row[self.equity] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly FXEquity weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
        return B

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, log_progress=True):
        Bm = self._compute_monthly_weights(prices_daily)
        # Expand monthly weights to daily (hold through the month).
        B = Bm.reindex(prices_daily.index, method="ffill").fillna(0.0)
        # No allocation before the first monthly signal date.
        first_sig = Bm.index[13]
        B.loc[prices_daily.index < first_sig] = 0.0
        X = prices_daily[self.investable].pct_change().fillna(0.0) + 1.0
        return AlgoResult(B=B, X=X)

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean, log_progress=log_progress)


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    for mode in FXEQUITY_MODE_REGISTRY:
        algo = FXEquity.from_registry(mode)
        need = sorted(set(algo._need))
        print(f"\n>>> Running: {mode}")
        prices = yf.download(need, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
        prices = prices.dropna(how="all")
        prices = prices.ffill()

        res = algo.run(prices)
        active = res.B.sum(axis=1) > 1e-12
        first_active = active[active].index[0]
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).loc[first_active:]
        equity = (1 + rets).cumprod()
        stats = compute_stats(equity)
        print(
            f"Window: {equity.index[0].date()} -> {equity.index[-1].date()} | "
            f"CAGR: {stats['CAGR']:.2%} | Sharpe: {stats['Sharpe']:.2f} | "
            f"MaxDD: {stats['MaxDD']:.2%}"
        )
        # Crisis subperiods
        for label, s, e in [
            ("GFC 2007-2009", "2007-01-01", "2009-12-31"),
            ("COVID 2020", "2020-01-01", "2020-12-31"),
            ("2022 bear", "2022-01-01", "2022-12-31"),
        ]:
            sub = equity.loc[s:e]
            if len(sub) > 1:
                tot = sub.iloc[-1] / sub.iloc[0] - 1
                dd = (sub / sub.cummax() - 1).min()
                print(f"  {label}: {tot:+.2%} total, MaxDD {dd:.2%}")


if __name__ == "__main__":
    main()
