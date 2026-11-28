#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Clifford Asness, Antti Ilmanen & Thomas Maloney,
    "Market Timing: Sin a Little" (AQR; Journal of Investment Management
    2017; white paper 2015).
    https://www.aqr.com/Insights/Research/Journal-Article/Market-Timing-Sin-a-Little
  - URL: https://www.aqr.com/Insights/Research/Journal-Article/Market-Timing-Sin-a-Little
  - Status: labeled reconstruction (the paper's headline design is a
    Shiller-E/P-vs-median value signal on the equity market with
    50%/150% floors/caps; our ETF implementation below is an honest
    proxy of its "mild contrarian value tilt + momentum conflict
    resolution" idea — see PAPER-UNIQUE ITEMS for every parameter
    choice)
  - What we implemented: base 60/40 stock/bond portfolio (SPY/AGG); a
    value-spread signal — trailing-12m return of value (IVE) minus
    growth (IVW), z-scored against its trailing 60m history — drives a
    CONTRARIAN equity tilt of up to +/-15pp (cheap value -> overweight
    equity); a 12-1 SPY momentum signal resolves value/momentum
    conflict — if momentum opposes the tilt direction, the tilt is
    halved. Position changes stay modest by construction. Monthly
    rebalance.
  - Our deviations: everything below the paper's concept level is our
    specification — IVE/IVW spread as the value proxy (paper: Shiller
    E/P deviation from median), 60m z-window, +/-15pp tilt cap, linear
    z-to-tilt mapping, 12-1 momentum gate with 50% haircut. All
    documented in PAPER-UNIQUE ITEMS.
  - Validation: measured in main() on first clean run; figures to be
    recorded here (see WHERE TO FIND RESULTS). The paper's own verdict
    is pessimistic: pure value timing Sharpe 0.37 vs 0.38 buy-and-hold
    (1900-2015), value+momentum 0.43 — expect, at best, a modest
    improvement over 60/40, and treat outperformance with skepticism.

AQR "Sin a Little" — Mild Factor Timing (reconstruction)
=========================================================
Asness/Ilmanen/Maloney's compromise on market timing: timing is a sin,
but you may sin a LITTLE. Pure contrarian value timing of one market is
very hard — it underweights momentum exactly when momentum is working
("fighting momentum", beta_mom ~ -0.3 in the paper) — so add a momentum
signal to resolve the conflict, and keep every position change modest.

Our reconstruction on ETFs, at each month-end t:
  1. Value spread:  S(t) = R12(IVE,t) - R12(IVW,t)
     (trailing-12m total return of value minus growth)
  2. Z-score:       z(t) = (S(t) - mean(S[t-60..t-1])) / std(S[t-60..t-1])
     (60-month trailing history, PRIOR months only — no lookahead)
  3. Contrarian tilt: tilt(t) = -0.15 * clip(z(t), -1, +1)
     (value cheap <=> spread low <=> z<0 => tilt>0 => MORE equity)
  4. Momentum gate: m(t) = SPY return from t-13 to t-1 (12-1 momentum).
     If sign(m(t)) != sign(tilt(t)) and tilt(t) != 0: tilt(t) *= 0.5
     (momentum opposes the value signal -> halve the sin).
  5. Weights: w_SPY = clip(0.60 + tilt(t), 0.45, 0.75);
     w_AGG = 1 - w_SPY. Monthly rebalance, month-end signals.

ALGORITHM INTUITION:
  The bet is the paper's: valuation spreads mean-revert a little, so a
  small contrarian tilt leans against extremes — but value signals fight
  momentum, and fighting momentum is where timing sins get punished.
  The momentum gate is the confessional: when trend disagrees with the
  valuation read, cut the bet in half rather than picking a fight with
  the tape. The +/-15pp cap is the "little" in "sin a little" — the
  base 60/40 decision dominates any timing overlay.

WHEN IT WORKS:
  Slow valuation-driven regime shifts where spreads widen and then
  compress over multi-year horizons (value's 2000-2007 run, the 2020-22
  value snapback): the z-scored spread catches the extreme cheapness
  and the tilt leans in before the turn. Works best when momentum
  AGREES with value (gate leaves the tilt whole) — the paper's own
  value+momentum blend beat pure value timing on every downside
  metric (max relative DD -17% vs -32%).

WHEN IT DOESN'T:
  Momentum-driven markets where value stays cheap for years (2010s
  growth mega-trend): the spread z stays negative, the tilt stays long
  equity into a value drawdown — and the momentum gate, seeing positive
  SPY momentum agreeing with the tilt, does nothing to stop it. Also
  fails in fast crashes: 12m spreads and 60m z-scores move far too
  slowly to matter on a 1-month horizon. Expect the strategy to track
  60/40 closely — the tilt is capped at 15pp by design.

PAPER-UNIQUE ITEMS (all reconstruction choices, documented per the
"labeled reconstruction" contract):
  - Value proxy: IVE-vs-IVW trailing-12m RETURN spread (paper: trimmed
    Shiller E/P deviation from median scaled by 5-95pct range).
  - Z-window: 60 months trailing, prior-months only.
  - Tilt mapping: linear in clipped z, +/-15pp max (paper: weight =
    100% + deviation with 50%/150% floors/caps on a 100% equity base —
    ours is deliberately milder: 15pp on a 60% base).
  - Momentum gate: 12-1 SPY total return; opposing sign -> halve tilt.
    "Opposes" = strict sign disagreement; zero tilt or zero momentum =
    no haircut.
  - Equity bounds: w_SPY in [0.45, 0.75] (60% +/- 15pp hard clamp).
  - Base: 60/40 SPY/AGG, monthly rebalance.
  - Replication status: labeled reconstruction. The paper's headline
    numbers (value timing Sharpe 0.37 vs 0.38 B&H; VM blend 0.43) are
    on a 1900-2015 equity-only design — not comparable to this ETF
    60/40 overlay; do not benchmark against them.
  Key parameters (reconstruction): 12m spread, 60m z-window, +/-15pp
  tilt, 50% momentum haircut.

DRAWDOWN ANATOMY:
  - Episode: 2022 (expected): value tilt meets rate shock
    Cause: the tilt is equity-directional; in 2022 both legs fell.
    Mechanism: with value cheap through 2021-22 (negative spread z),
    the tilt sat near +15pp equity — overweighting stocks into a
    -20% equity drawdown while the AGG leg also fell. The momentum
    gate saw negative 12-1 SPY momentum opposing the tilt and halved
    it, but a halved overweight is still an overweight.
    Recovery: with 60/40.
    Lesson: the gate softens but cannot invert the value read; when the
    valuation signal is wrong, the strategy is just a levered 60/40.
    [inferred from strategy type]
  - Episode: 2020 (expected): spread too slow for a V-crash
    Cause: 12m spread + 60m z-window cannot react to a 1-month event.
    Mechanism: the tilt in Feb 2020 reflected 2019's value/growth
    dynamics — irrelevant to the COVID crash. The strategy rode it as
    plain 60/40 plus a stale tilt.
    Recovery: with 60/40.
    Lesson: this is a multi-year-horizon overlay; judge it on
    decade-scale value cycles, not event drawdowns.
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
    "yahoo": ["AGG", "IVE", "IVW", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# Per-algorithm ticker roles — each MODE_PARAMS entry carries its own
# "tickers" dict. Algo logic reads tickers from self.config["tickers"],
# never from literals. Role names are strategy-specific.
MODE_PARAMS = {
    "sinalittle_base": {
        "tickers": {
            "stocks": "SPY",  # equity leg of the 60/40 base
            "bonds": "AGG",  # bond leg of the 60/40 base
            "value": "IVE",  # value leg of the spread
            "growth": "IVW",  # growth leg of the spread
        },
        "base_equity": 0.60,
        "max_tilt": 0.15,  # +/-15pp contrarian tilt ("sin a little")
        "spread_months": 12,  # trailing window for the value spread
        "z_months": 60,  # trailing history for the z-score
        "label": "AQR 'Sin a Little' mild factor timing (reconstruction)",
    },
}


class SinALittle(Algo):
    """AQR 'Sin a Little': mild contrarian value tilt on 60/40, momentum-gated."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="sinalittle_base", config=None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.stocks = tickers["stocks"]
        self.bonds = tickers["bonds"]
        self.value = tickers["value"]
        self.growth = tickers["growth"]
        self.base_equity = float(self.config.get("base_equity", 0.60))
        self.max_tilt = float(self.config.get("max_tilt", 0.15))
        self.spread_n = int(self.config.get("spread_months", 12))
        self.z_n = int(self.config.get("z_months", 60))
        self.investable = sorted({self.stocks, self.bonds, self.value, self.growth})
        self.tickers = list(self.investable)
        self.all_assets = list(self.investable)

    @classmethod
    def from_registry(cls, mode="sinalittle_base", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown SinALittle mode: {mode}")
        cfg = MODE_PARAMS[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def _monthly_close(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        # Trading-days-only: drop any weekend rows on the tickers we use,
        # then take the last trading close of each month.
        px = prices_daily[self.investable].copy()
        px = px[px.index.dayofweek < 5]
        return month_end(px, "last").ffill().sort_index()

    def _compute_monthly_weights(self, prices_daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.Timestamp]:
        px_m = self._monthly_close(prices_daily)

        # 1-2. Value spread: 12m return(IVE) - 12m return(IVW), z-scored
        # vs its trailing 60m history (PRIOR months only — shifted).
        r12 = px_m.pct_change(self.spread_n)
        spread = r12[self.value] - r12[self.growth]
        hist = spread.shift(1)
        mu = hist.rolling(self.z_n, min_periods=self.z_n).mean()
        sd = hist.rolling(self.z_n, min_periods=self.z_n).std(ddof=1)
        z = (spread - mu) / sd.replace(0, np.nan)

        # 4. Momentum gate: 12-1 SPY total return (skip most recent month).
        mom = px_m[self.stocks].shift(1).pct_change(self.spread_n)

        need = self.spread_n + self.z_n  # 12m spread + 60m z-history
        ok = px_m[self.investable].notna().all(axis=1).cumsum() >= need
        if not ok.any():
            raise ValueError("Insufficient history for z-window.")
        start_month = px_m.index[ok][0]

        B = pd.DataFrame(0.0, index=px_m.loc[start_month:].index, columns=self.investable)
        for date in B.index:
            zt, mt = z.at[date], mom.at[date]
            tilt = 0.0
            if pd.notna(zt) and pd.notna(mt) and sd.at[date] > 0:
                # 3. Contrarian tilt: cheap value (z<0) -> +equity.
                tilt = -self.max_tilt * float(np.clip(zt, -1.0, 1.0))
                # 4. Momentum opposes the value signal -> halve the tilt.
                if tilt != 0.0 and np.sign(mt) != np.sign(tilt):
                    tilt *= 0.5
            w_eq = float(
                np.clip(self.base_equity + tilt, self.base_equity - self.max_tilt, self.base_equity + self.max_tilt)
            )
            B.at[date, self.stocks] = w_eq
            B.at[date, self.bonds] = 1.0 - w_eq
            # value/growth legs are signal-only; never held.
        return B, start_month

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
                raise RuntimeError("SinALittle weights do not sum to 1.0")
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: SinALittle for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SinALittle": ["sinalittle_base"]}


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

        algo = SinALittle.from_registry(mode)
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

        # 60/40 buy-and-hold benchmark over the same window
        bh = 0.6 * (res.X["SPY"] - 1) + 0.4 * (res.X["AGG"] - 1)
        bh_eq = (1 + bh.shift(1).fillna(0)).cumprod().loc[first:]
        bh_stats = compute_stats(bh_eq)
        print(
            f"  60/40 B&H same window: CAGR {bh_stats['CAGR']:.2%} / "
            f"Sharpe {bh_stats['Sharpe']:.2f} / MaxDD {bh_stats['MaxDD']:.2%}"
        )


if __name__ == "__main__":
    main()
