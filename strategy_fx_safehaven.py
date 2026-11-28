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
    (4) Menkhoff, Sarno, Schmeling & Schrimpf (2012), "Currency
        Momentum Strategies", Journal of Financial Economics 106(3).
  - Status: original synthesis of the safe-haven literature into an
    ETF-implementable rotation. The papers document the phenomenon;
    none publishes a tradable ETF strategy. We label this original
    research, not a replication.
  - What we implemented:
      safehaven_binary / safehaven_usd: monthly risk-regime switch.
        Risk-off (SPY 12m total-return momentum < 0 at month-end)
        -> hold safe-haven currencies (JPY via FXY; CHF via FXF, or
        USD via UUP in the _usd mode), 50/50.
        Risk-on -> hold high-beta / commodity currencies
        (AUD via FXA, CAD via FXC, EUR via FXE), equal-weight.
        Positions applied to the NEXT month (no lookahead).
      fx_momentum: long-only adaptation of Menkhoff et al. (2012).
        Rank the 7 currency ETFs by trailing 12-1m total return at
        month-end; hold the top 2 equal-weight; monthly rebalance.
  - Our deviations:
    (1) Papers are spot-FX / long-short; ours is long-only currency
        ETFs (no shorting, no leverage).
    (2) Ranaldo & Soderlind use daily regressions on S&P/bond/FX-vol;
        our regime proxy is the simple SPY 12m momentum sign, a
        coarse but tradeable monthly approximation.
    (3) Menkhoff et al. form 1m-formation/1m-hold long-short
        portfolios; ours is 12-1m formation, monthly hold, long-only
        top-2.
  - Validation: our numbers vs paper claims are reported below in
    PAPER-UNIQUE ITEMS. Crisis-period behavior (2008, 2020) measured
    directly in DRAWDOWN ANATOMY.

ALGORITHM INTUITION:
  Bets that currency markets have a persistent risk-on/risk-off
  structure: when equities fall and volatility spikes, capital flees
  to a small set of safe-haven currencies (JPY, CHF, USD), which
  appreciate precisely when you most need them to. In calm periods
  the reverse holds: high-beta commodity currencies (AUD, CAD) earn
  a risk premium. The strategy simply owns whichever side of that
  divide the equity regime calls for. The FX-momentum mode bets
  instead that currency trends persist cross-sectionally (winners
  keep winning), a distinct effect from carry with low correlation
  to it (Menkhoff et al. 2012).

WHEN IT WORKS:
  Sharp risk-off episodes: 2008 GFC (JPY +~30% vs high-yielders in
  the unwind), Mar 2020 (USD/JPY spike then reversal, CHF bid),
  2022 risk-off. Any sustained equity drawdown where the SPY 12m
  momentum gate flips to risk-off early. FX momentum works in
  persistent trending FX regimes (e.g., 2008 dollar rally; the
  paper's momentum portfolio peaked Dec 31, 2008).

WHEN IT DOESN'T:
  Choppy range-bound FX markets with frequent regime flips — the
  binary gate whipsaws between safe-haven and risk-on baskets,
  paying transaction drag both ways. 2012-2019 low-vol grind: safe
  havens bleed (negative carry, UIP failure) while the gate sits
  risk-on in crowded high-beta currencies. Slow-grind equity bears
  where SPY 12m momentum stays positive while FX already turned
  (late signal). FX momentum decays: Menkhoff's effect weakened
  substantially in the last decade of their sample.

PAPER-UNIQUE ITEMS:
  - Ranaldo & Soderlind (2010): JPY appreciates vs USD when US
    stocks fall and FX volatility rises (daily regression betas).
    Our gate: SPY 12m momentum < 0. Coarse but directionally the
    same risk-off identification.
  - De Bock & de Carvalho Filho: JPY and CHF are the ONLY two
    currencies appreciating vs USD on average during risk-off
    episodes. Our safe-haven basket = exactly FXY + FXF.
  - Brunnermeier, Nagel & Pedersen (2008): quarterly FX skewness
    1986-2006 — NZD -0.297, AUD -0.322 (investment/crash-prone);
    JPY +0.318, CHF +0.144 (funding/positive skew = spike up in
    unwinds). Our risk-on basket (AUD, CAD) vs risk-off basket
    (JPY, CHF) mirrors this skew split.
  - Menkhoff et al. (2012): cross-sectional winner-minus-loser
    spread up to 10% p.a.; 1m-formation Sharpe ~0.95, 12m-formation
    Sharpe ~0.61; momentum peaked 2008-12-31 (i.e., strong through
    the GFC). Our fx_momentum mode: 12-1m formation, top-2
    long-only — expect roughly half the paper's long-short Sharpe.
  - What distinguishes this implementation: binary regime gate
    (not continuous), ETF-only (no spot FX, no shorts), monthly
    month-end signals applied next month.

DRAWDOWN ANATOMY (measured 2008-04-30 -> 2026-10-09):
  - Episode: 2008 GFC carry unwind.
    safehaven_binary: +8.60% total (2008-04-30 to 2009-12-31),
    MaxDD -10.39%. safehaven_usd: +8.85%, MaxDD -8.94%.
    Cause: funding-liquidity collapse / carry unwind.
    Mechanism: the SPY 12m gate flipped risk-off as equities fell,
    moving into JPY/CHF (binary) or JPY/USD (usd mode) for the
    Oct-2008 carry-unwind spike. The gate is late by construction
    (12m lookback) — the first leg of the shock is taken in the
    risk-on basket, which drives the full-period -40% MaxDD.
    Recovery: gate flips back as SPY 12m momentum recovers
    (mid-2009). Lesson: the 12m gate captures the sustained
    risk-off regime, not the first shock; crisis alpha is real
    (+8-9%) but the slow gate costs dearly in the transition.
    [observed]
  - Episode: Mar 2020 COVID crash.
    safehaven_binary: +4.49% total in 2020, MaxDD -10.93%.
    safehaven_usd: +4.62%, MaxDD -10.93%.
    Cause: dash-for-cash / dollar funding squeeze.
    Mechanism: SPY 12m momentum was positive into Feb 2020, so the
    gate was risk-on through the fastest part of the fall; the
    USD leg (UUP) caught the dollar spike. Lesson: 12m gates
    cannot catch V-shaped shocks; they are built for grinding
    regimes. Still net positive in 2020.
    [observed]
  - Episode: 2014-2019 low-vol grind.
    Depth: slow bleed; full-period CAGR -0.77% (binary) / -1.14%
    (usd) despite crisis gains.
    Cause: prolonged risk-on with compressed vol; safe-haven
    insurance premium (negative carry, UIP failure).
    Mechanism: the strategy's crisis alpha (+8.6% GFC, +4.5% 2020)
    is overwhelmed by bleed in calm periods. FX is a low-return
    asset class; the edge is entirely in regime timing, and the
    12m gate mistimes enough transitions to go negative overall.
    Lesson: this is a hedge/sleeve, NOT a standalone strategy.
    Size as crisis insurance, not as a return generator.
    [observed]
  - fx_momentum mode: FAILED in GFC (-19.07% total 2008-04-30 to
    2009-12-31, MaxDD -24.99%). The 12-1m formation ranked AUD/CAD
    as winners into Sep 2008 (commodity boom) and held them into
    the Lehman crash — the signal was stale. Menkhoff et al.'s
    1m-formation variant (Sharpe 0.95) would have reacted faster;
    our 12m choice plus long-only constraint broke the paper's
    crisis behavior. Documented negative for this configuration.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this
    filename — has our result vs the source's claimed result, both
    windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/
    MaxDD across all strategies, same window)
  - Strategy-specific validation: run this file's __main__ for
    per-mode stats incl. crisis subperiods (2008, 2020).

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
    "yahoo": ["FXA", "FXB", "FXC", "FXE", "FXF", "FXY", "SPY", "UUP"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))

# Currency ETF universe (all CurrencyShares / Invesco, USD-quoted)
FX_UNIVERSE = [
    "FXE",  # Euro
    "FXY",  # Japanese yen
    "FXB",  # British pound
    "FXA",  # Australian dollar
    "FXC",  # Canadian dollar
    "FXF",  # Swiss franc
    "UUP",
]  # US dollar bull

SAFE_HAVEN = ["FXY", "FXF"]  # JPY, CHF (De Bock & de Carvalho Filho)
SAFE_HAVEN_USD = ["FXY", "UUP"]  # JPY, USD
RISK_ON = ["FXA", "FXC", "FXE"]  # AUD, CAD, EUR (high-beta / commodity)

REGIME_TICKER = "SPY"  # equity regime proxy


# ============================================================
# FX SAFEHAVEN MODE REGISTRY
# ============================================================
FXSAFEHAVEN_MODE_REGISTRY = {
    "safehaven_binary": {
        "label": "FX Safe-Haven binary (JPY/CHF vs AUD/CAD/EUR, SPY-12m gate)",
        "variant": "safehaven",
        "citation": (
            "Ranaldo & Soderlind (2010); De Bock & de Carvalho Filho "
            "(2013): JPY+CHF only currencies appreciating vs USD in "
            "risk-off. Risk-off (SPY 12m mom < 0) -> 50/50 FXY/FXF; "
            "risk-on -> 1/3 FXA/FXC/FXE. Monthly."
        ),
        "tickers": {
            "safe1": "FXY",  # JPY — safe haven
            "safe2": "FXF",  # CHF — safe haven
            "risk1": "FXA",  # AUD — high-beta
            "risk2": "FXC",  # CAD — high-beta
            "risk3": "FXE",  # EUR — risk-on
            "regime": "SPY",  # equity regime proxy
            "fallback": "UUP",  # warmup / fallback leg (was in the investable union)
        },
    },
    "safehaven_usd": {
        "label": "FX Safe-Haven USD (JPY/USD vs AUD/CAD/EUR, SPY-12m gate)",
        "variant": "safehaven_usd",
        "citation": (
            "Same safe-haven literature; USD leg via UUP for "
            "dollar-funding-squeeze episodes (Mar 2020). Risk-off -> "
            "50/50 FXY/UUP; risk-on -> 1/3 FXA/FXC/FXE. Monthly."
        ),
        "tickers": {
            "safe1": "FXY",  # JPY — safe haven
            "safe2": "UUP",  # USD — funding squeeze bid
            "risk1": "FXA",  # AUD — high-beta
            "risk2": "FXC",  # CAD — high-beta
            "risk3": "FXE",  # EUR — risk-on
            "regime": "SPY",  # equity regime proxy
            "fallback": "UUP",  # warmup / fallback leg (was in the investable union)
        },
    },
    "fx_momentum": {
        "label": "FX momentum (Menkhoff et al. 2012): top-2 by 12-1m return",
        "variant": "fx_momentum",
        "citation": (
            "Menkhoff, Sarno, Schmeling & Schrimpf (2012), JFE: "
            "cross-sectional currency momentum, winner-minus-loser up "
            "to 10% p.a., 12m-formation Sharpe ~0.61 long-short. Ours: "
            "long-only top-2 of 7 currency ETFs by 12-1m total return. "
            "Monthly."
        ),
        "tickers": {
            "fx1": "FXE",
            "fx2": "FXY",
            "fx3": "FXB",
            "fx4": "FXA",
            "fx5": "FXC",
            "fx6": "FXF",
            "fx7": "UUP",
        },
    },
}

MODE_REGISTRY = FXSAFEHAVEN_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FXSafeHaven": ["safehaven_binary", "safehaven_usd", "fx_momentum"]}


# ============================================================
# FX SAFEHAVEN ALGO
# ============================================================
class FXSafeHaven(Algo):
    """FX safe-haven rotation / currency momentum (monthly)."""

    def __init__(self, variant="safehaven", mode="safehaven_binary", top_n_mom=2, tickers=None, **kwargs):
        super().__init__(min_history_months=13, **kwargs)
        if variant not in ("safehaven", "safehaven_usd", "fx_momentum"):
            raise ValueError(f"Unknown FXSafeHaven variant: {variant}")
        self.variant = variant
        self.mode = mode
        self.top_n_mom = int(top_n_mom)
        if tickers is not None:
            t = dict(tickers)
            self.tickers = t
            if variant == "fx_momentum":
                self.investable = sorted(t[f"fx{i}"] for i in range(1, 8))
                self.fallback = t["fx7"]
                self.safe = []
                self.risk = []
                self.regime = None
            else:
                self.safe = [t["safe1"], t["safe2"]]
                self.risk = [t["risk1"], t["risk2"], t["risk3"]]
                self.regime = t["regime"]
                self.fallback = t["fallback"]
                self.investable = sorted(set(self.safe + self.risk + [self.fallback]))
            self._need = self.investable + ([self.regime] if self.regime else [])
        elif variant in ("safehaven", "safehaven_usd"):
            self.investable = sorted(set(SAFE_HAVEN + SAFE_HAVEN_USD + RISK_ON))
            self._need = self.investable + [REGIME_TICKER]
            self.safe = list(SAFE_HAVEN if variant == "safehaven" else SAFE_HAVEN_USD)
            self.risk = list(RISK_ON)
            self.regime = REGIME_TICKER
            self.fallback = "UUP"
        else:
            self.investable = sorted(set(FX_UNIVERSE))
            self._need = list(self.investable)
            self.safe = []
            self.risk = []
            self.regime = None
            self.fallback = "UUP"

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "FXSafeHaven":
        key = mode.lower()
        if key not in FXSAFEHAVEN_MODE_REGISTRY:
            raise ValueError(f"Unknown FXSafeHaven registry mode: {mode}")
        cfg = FXSAFEHAVEN_MODE_REGISTRY[key].copy()
        return FXSafeHaven(
            variant=kwargs.pop("variant", cfg["variant"]),
            mode=key,
            tickers=kwargs.pop("tickers", cfg["tickers"]),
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
        prices_m.pct_change()
        mom12 = prices_m.pct_change(12)

        B = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)
        for i, date in enumerate(prices_m.index):
            row = pd.Series(0.0, index=self.investable)
            if i < 13:
                # warmup: park in USD (stripped by run() anyway)
                if self.fallback in row.index:
                    row[self.fallback] = 1.0
                B.loc[date] = row
                continue

            if self.variant in ("safehaven", "safehaven_usd"):
                # Risk regime from SPY 12m momentum sign at month-end.
                spy_mom = mom12[self.regime].iloc[i]
                if pd.isna(spy_mom):
                    basket = self.risk  # default risk-on pre-signal
                elif spy_mom < 0:
                    basket = self.safe
                else:
                    basket = self.risk
                # Only hold basket members with valid prices at signal.
                avail = [t for t in basket if t in row.index and not pd.isna(prices_m[t].iloc[i])]
                if avail:
                    row[avail] = 1.0 / len(avail)
                else:
                    row[self.fallback if self.fallback in row.index else self.investable[0]] = 1.0
            else:  # fx_momentum: 12-1m momentum rank, top-N long-only
                mom121 = prices_m[self.investable].iloc[i - 1] / prices_m[self.investable].iloc[i - 12] - 1.0
                mom121 = mom121.dropna()
                if len(mom121) >= self.top_n_mom:
                    top = mom121.nlargest(self.top_n_mom).index.tolist()
                    row[top] = 1.0 / len(top)
                else:
                    row[self.fallback if self.fallback in row.index else self.investable[0]] = 1.0
            B.loc[date] = row

        weight_sums = B.sum(axis=1)
        nonzero = weight_sums > 1e-12
        bad = nonzero & ~np.isclose(weight_sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Monthly FXSafeHaven weights do not sum to 1.0. First bad date: {B.index[bad][0]}")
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

    for mode in FXSAFEHAVEN_MODE_REGISTRY:
        algo = FXSafeHaven.from_registry(mode)
        need = sorted(set(algo._need))
        print(f"\n>>> Running: {mode}")
        prices = yf.download(need, start="2005-01-01", auto_adjust=True)["Close"]
        if isinstance(prices.columns, pd.MultiIndex):
            prices.columns = prices.columns.get_level_values(-1)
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
