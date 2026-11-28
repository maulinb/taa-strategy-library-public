#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Practitioner variants of Meb Faber's 10-month SMA timing
    rule ("A Quantitative Approach to Tactical Asset Allocation," 2007),
    as discussed on Capital Spectator (James Picerno). Two variants:
      (a) Percentile-Band (hysteresis) variant
      (b) Relative-Strength-Gated variant
  - URL: —
  - Status: labeled reconstruction (Capital Spectator discusses the
    concepts; the exact band/gate parameters below are our specification,
    documented in PAPER-UNIQUE ITEMS)
  - What we implemented:
      faber_hysteresis_base — per-asset 10m-SMA timing on a 5-asset
        universe (SPY/EFA/AGG/VNQ/DBC), but the signal only flips at
        extremes of the price/SMA ratio's own history: BUY only when
        P(t)/SMA10(t) exceeds its trailing 36m 70th percentile; SELL only
        when it falls below the trailing 36m 30th percentile; HOLD the
        prior signal in between (hysteresis band). Each of the five
        equal legs sits in its asset when "in", in T-bills (BIL) when
        "out". Monthly rebalance.
      faber_rsgated — per-asset 10m-SMA timing, but entries are limited
        to assets in the top half of trailing-10m performance, and exits
        fire only for bottom-half assets; otherwise the prior position is
        held (a relative-strength hysteresis on top of the SMA rule).
  - Our deviations: band percentiles (70/30), the 36m percentile
    lookback, the 10m performance window for the RS gate, and the
    top-half/bottom-half split convention are reconstruction choices
    (see PAPER-UNIQUE ITEMS). Initial state is flat (all legs in BIL)
    until the first BUY trigger — a conservative, documented choice.
  - Validation: measured in main() on first clean run; figures to be
    recorded here (see WHERE TO FIND RESULTS).

Faber Percentile-Band (Hysteresis) & Relative-Strength-Gated Variants
=====================================================================
Plain 10-month SMA timing whipsaws: price oscillates around the average
and the rule flips in/out repeatedly, bleeding on every crossing. These
two variants add memory to the signal:

  Hysteresis band: the buy and sell thresholds differ. A BUY requires
  the price/SMA ratio to be unusually stretched to the upside (above its
  own 70th percentile over the last 36 months); a SELL requires it to be
  unusually weak (below the 30th percentile). Between the bands, the
  prior position stands — small wiggles around the SMA do nothing.

  RS gate: the SMA signal is necessary but not sufficient. A fresh BUY
  also requires the asset to rank in the top half of the universe by
  trailing-10m performance; a SELL requires it to rank in the bottom
  half. A broken-trend asset that still leads the pack is not sold; a
  recovered asset that still lags is not bought.

ALGORITHM INTUITION:
  Timing rules fail more from overtrading than from bad direction —
  every round-trip pays the whipsaw tax. The hysteresis band encodes the
  belief that a trend must prove itself (stretched ratio) before you pay
  entry, and must genuinely break (weak ratio) before you pay exit. The
  RS gate adds the belief that leadership is sticky: buy strength, sell
  weakness, and don't let a noisy moving average overrule the ranking.

WHEN IT WORKS:
  Choppy, range-bound markets where plain SMA timing churns (2015-16,
  2018): the band suppresses most false crossings, keeping the portfolio
  invested through noise that would have stopped out a plain rule.
  Trending markets with clear leadership (2019, 2021): the RS gate
  concentrates entries in leaders and delays exits, riding winners
  longer than the raw SMA would.

WHEN IT DOESN'T:
  Fast V-crashes (Mar 2020): the band delays the exit — the ratio must
  fall through the 30th percentile before selling, so the strategy rides
  further into the crash than plain SMA timing. Genuine regime breaks
  where the laggard becomes the leader: the RS gate keeps you out of the
  new leader (it must reach the top half first) and keeps you in the old
  one too long. Both variants are slower than the rule they modify —
  the whipsaw savings are paid for with lag.

PAPER-UNIQUE ITEMS:
  - Hysteresis: BUY at ratio > trailing-36m 70th pct; SELL at ratio <
    trailing-36m 30th pct; prior state held between. Percentile history
    uses months t-36..t-1 only (shifted — the current month never enters
    its own benchmark; no lookahead).
  - Ratio = P(t) / SMA10(t), SMA over the last 10 month-end closes
    including t.
  - 36m percentile lookback is a RECONSTRUCTION choice (not from a
    published spec); documented as such.
  - RS gate: trailing-10m total return ranks the 5-asset universe;
    top half = rank <= ceil(5/2) = 3; bottom half = rank > floor(5/2)
    = 2 (ranks 4-5). New BUY needs SMA-buy AND top-half; SELL needs
    SMA-sell AND bottom-half; else hold prior state.
  - Five equal 1/5 legs; "out" legs park in BIL (T-bills), not synthetic
    cash.
  - Initial state: all legs OUT (in BIL) until the first BUY trigger.
  - Replication status: labeled reconstruction.
  Key parameters (reconstruction): 70/30 percentiles, 36m band history,
  10m RS window.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020 (expected): delayed exit in a V-crash
    Cause: hysteresis lag — the price/SMA ratio had to fall through its
    30th percentile before the sell fired.
    Mechanism: plain SMA timing exits when price crosses below the
    average; the band waits for an extreme reading, so the strategy
    held equities deeper into the March waterfall than the unmodified
    rule, then re-entered only on an extreme upside stretch — slower
    both ways.
    Recovery: with the market, typically lagging plain SMA timing by
    1-3 months at turning points.
    Lesson: the band trades whipsaw protection for crash lag. In a
    genuine vertical crash, expect worse drawdown than the plain rule.
    [inferred from strategy type]
  - Episode: 2022 (expected): RS gate holds duration too long
    Cause: bonds' trailing-10m performance stayed mid-pack while the
    trend broke.
    Mechanism: the SMA sell fired for AGG but the RS gate blocked it
    (AGG not yet bottom-half), so the bond leg rode further down the
    rate shock.
    Recovery: gate releases once the ranking catches up.
    Lesson: the RS gate is a lag amplifier in regime breaks — it assumes
    leadership persists, which is exactly what fails in a regime change.
    [inferred from strategy type]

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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "DBC", "EFA", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Per-algorithm ticker roles — each MODE_PARAMS entry carries its own
# "tickers" dict. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
MODE_PARAMS = {
    "faber_hysteresis_base": {
        "tickers": {
            "us_stocks": "SPY",
            "foreign": "EFA",
            "bonds": "AGG",
            "reits": "VNQ",
            "commodities": "DBC",
            "bills": "BIL",
        },
        "sma_months": 10,
        "band_months": 36,  # trailing history for the percentile band
        "buy_pct": 0.70,  # buy only above this percentile
        "sell_pct": 0.30,  # sell only below this percentile
        "label": "Faber percentile-band (hysteresis) timing",
    },
    "faber_rsgated": {
        "tickers": {
            "us_stocks": "SPY",
            "foreign": "EFA",
            "bonds": "AGG",
            "reits": "VNQ",
            "commodities": "DBC",
            "bills": "BIL",
        },
        "sma_months": 10,
        "rs_months": 10,  # trailing window for the RS ranking
        "label": "Faber relative-strength-gated timing",
    },
}


class FaberHysteresis(Algo):
    """Faber 10m-SMA timing with percentile-band or RS-gate hysteresis."""

    PRICE_TYPE = "absolute"

    ASSET_ROLES = ("us_stocks", "foreign", "bonds", "reits", "commodities")

    def __init__(self, mode="faber_hysteresis_base", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.assets = [tickers[r] for r in self.ASSET_ROLES]
        self.bills = tickers["bills"]
        self.sma_n = int(self.config.get("sma_months", 10))
        self.band_n = int(self.config.get("band_months", 36))
        self.buy_pct = float(self.config.get("buy_pct", 0.70))
        self.sell_pct = float(self.config.get("sell_pct", 0.30))
        self.rs_n = int(self.config.get("rs_months", 10))
        self.investable = sorted(set(self.assets) | {self.bills})
        self.tickers = list(self.investable)
        self.all_assets = list(self.investable)

    @classmethod
    def from_registry(cls, mode="faber_hysteresis_base", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown FaberHysteresis mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _monthly_close(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        # Trading-days-only: drop any weekend rows on the tickers we use,
        # then take the last trading close of each month.
        px = prices_daily[self.investable].copy()
        px = px[px.index.dayofweek < 5]
        return month_end(px, "last").ffill().sort_index()

    # ---- state paths -------------------------------------------------
    def _states_hysteresis(self, px_m: pd.DataFrame) -> pd.DataFrame:
        """Per-asset in/out state from the percentile-band rule."""
        sma = px_m[self.assets].rolling(self.sma_n, min_periods=self.sma_n).mean()
        ratio = px_m[self.assets] / sma
        # Percentile bands from PRIOR months only (shifted): the current
        # month never enters its own benchmark.
        hist = ratio.shift(1)
        q_buy = hist.rolling(self.band_n, min_periods=self.band_n).quantile(self.buy_pct)
        q_sell = hist.rolling(self.band_n, min_periods=self.band_n).quantile(self.sell_pct)

        states = pd.DataFrame(False, index=px_m.index, columns=self.assets)
        in_pos = {a: False for a in self.assets}
        for date in px_m.index:
            for a in self.assets:
                r, qb, qs = ratio.at[date, a], q_buy.at[date, a], q_sell.at[date, a]
                if pd.isna(r) or pd.isna(qb) or pd.isna(qs):
                    continue  # warmup: hold prior (starts False)
                if r > qb:
                    in_pos[a] = True
                elif r < qs:
                    in_pos[a] = False
                # else: hold prior state (hysteresis)
                states.at[date, a] = in_pos[a]
        return states

    def _states_rsgated(self, px_m: pd.DataFrame) -> pd.DataFrame:
        """Per-asset in/out state from the RS-gated SMA rule."""
        sma = px_m[self.assets].rolling(self.sma_n, min_periods=self.sma_n).mean()
        above = px_m[self.assets] > sma
        perf = px_m[self.assets].pct_change(self.rs_n)
        n = len(self.assets)
        top_k = (n + 1) // 2  # top half: ranks 1..ceil(n/2)
        bottom_below = n // 2  # bottom half: ranks > floor(n/2)

        states = pd.DataFrame(False, index=px_m.index, columns=self.assets)
        in_pos = {a: False for a in self.assets}
        for date in px_m.index:
            prow = perf.loc[date].dropna()
            ranks = prow.rank(ascending=False, method="min") if len(prow) >= 2 else pd.Series(dtype=float)
            for a in self.assets:
                sig = above.at[date, a]
                if pd.isna(sig):
                    continue  # warmup: hold prior (starts False)
                rk = ranks.get(a, np.nan)
                if in_pos[a]:
                    # SELL only on SMA-sell AND bottom-half RS.
                    if not sig and pd.notna(rk) and rk > bottom_below:
                        in_pos[a] = False
                else:
                    # BUY only on SMA-buy AND top-half RS.
                    if sig and pd.notna(rk) and rk <= top_k:
                        in_pos[a] = True
                states.at[date, a] = in_pos[a]
        return states

    # ---- weights ------------------------------------------------------
    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp]:
        px_m = self._monthly_close(prices_daily)
        if self.mode == "faber_rsgated":
            states = self._states_rsgated(px_m)
        else:
            states = self._states_hysteresis(px_m)

        leg = 1.0 / len(self.assets)
        B = pd.DataFrame(0.0, index=px_m.index, columns=self.investable)
        for date in px_m.index:
            row = pd.Series(0.0, index=self.investable)
            for a in self.assets:
                row[a if states.at[date, a] else self.bills] += leg
            B.loc[date] = row

        # Warmup: no weights before every asset has full SMA history (and
        # for hysteresis, full band history). Drop leading all-cash rows
        # so the backtest never measures pre-data periods.
        need = self.sma_n + (self.band_n if self.mode != "faber_rsgated" else self.rs_n)
        ok = px_m[self.assets].notna().all(axis=1).cumsum() >= need
        ok = ok & px_m[self.bills].notna()
        if not ok.any():
            raise ValueError("Insufficient history for warmup.")
        start_month = px_m.index[ok][0]
        return B.loc[start_month:], start_month

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights, start_month = self._compute_monthly_weights(prices_daily)
        px = prices_daily[self.investable].loc[prices_daily.index >= start_month.replace(day=1)].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        # Convention A: B_d[t] = weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag.
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        daily_sums = B_d.sum(axis=1)
        active = daily_sums > 1e-12
        if active.any():
            bad = ~np.isclose(daily_sums.loc[active].values, 1.0, atol=1e-10)
            if bad.any():
                raise RuntimeError("FaberHysteresis weights do not sum to 1.0")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: FaberHysteresis for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FaberHysteresis": ["faber_hysteresis_base", "faber_rsgated"]}


def main():
    from utils_plotting import compute_stats

    for mode in MODE_PARAMS:
        cfg = MODE_PARAMS[mode]
        tickers = sorted(set(cfg["tickers"].values()))
        print(f"\n>>> Running: {mode}")
        print("Downloading tickers...")
        px = yf.download(tickers, start="2000-01-01", auto_adjust=True)["Close"]
        if isinstance(px.columns, pd.MultiIndex):
            px.columns = px.columns.get_level_values(-1)
        px = px.ffill()

        algo = FaberHysteresis.from_registry(mode)
        res = algo.run(px)

        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + rets).cumprod()
        first = (res.B.sum(axis=1).abs() > 1e-12).idxmax()
        equity = equity.loc[first : res.B.index[-1]]
        stats = compute_stats(equity)
        print(
            f"  {equity.index[0].date()} -> {equity.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%} / Sharpe {stats['Sharpe']:.2f} / "
            f"MaxDD {stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
