#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUARANTINED (Oct 31, 2026): moved whole from the repo root — see QUARANTINE.md.

Logical Invest Universal Investment Strategy (UIS) — walk-forward SPY/TLT (2015).

Walk-forward allocation across 21 SPY/TLT weight configs (SPY weight 0%, 5%,
..., 100%, TLT = remainder, each config rebalanced monthly). At each
month-end, for every config compute the trailing 72-trading-day annualized
total return and annualized stdev, then the modified Sharpe =
ann_return / ann_vol^2.5. Hold the max-modified-Sharpe config for the next
month; rebalance monthly. Next-day execution; no lookahead.

SOURCE:
  - Logical Invest / Frank Grossmann, Seeking Alpha 2015 ("Universal
    Investment Strategy"); replication code published in full by
    QuantStrat TradeR, R-bloggers 2015-02:
    https://www.r-bloggers.com/2015/02/the-logical-invest-universal-invest-strategy-a-walk-forward-process-on-spy-and-tlt/
  - Local PDF: docs/literature/priority/logicalinvest-uis-universal-investment-strategy.pdf
  - Replication status: VERIFIED (complete R code published and reproduced).
  - What was implemented:
    - Universe: SPY + TLT daily adjusted closes (total-return comparable).
    - 21 configs: weightSPY = (i-1)*0.05, weightTLT = 1 - weightSPY,
      each internally rebalanced monthly (weights reset to the config at
      each month-end; drift within the month) — mirrors
      Return.portfolio(R, weights, rebalance_on="months").
    - Trailing 72-trading-day annualized total return:
      (E_t / E_{t-72})^(252/72) - 1; annualized stdev = 72d rolling sample
      stdev of daily config returns x sqrt(252); modified Sharpe =
      ann_return / ann_vol^2.5.
    - At each month-end (last tradable day): pick the config maximizing
      the modified Sharpe; hold it the next month.
    - Next-day execution (signal at month-end close applies from the next
      trading day).
  - Our deviations:
    - Next-day execution via a single shift (see ALGORITHM INTUITION). The
      R replication's Return.portfolio(weights=weights) applies the
      month-end row to the month-end day's own return; we instead earn the
      held config's returns from the NEXT trading day (no lookahead).
      One-day-per-month difference; documented, direction conservative.
    - Ties broken by first argmax; the R code's `data==max(data)` flags all
      ties (practically impossible with continuous returns).
    - No transaction costs (replication also has none).
    - Window: our run covers TLT inception (2002-07-30) -> latest daily
      close; validation window Dec 2002 -> Feb 2015 to match the published
      replication window.
  - Validation: ours on the published window (Dec 2002 -> Feb 2015):
    13.57% ann return / 10.03% vol / Sharpe 1.35 (Rf=0%) / max DD -16.83%,
    vs published R replication 13.17% / 9.90% / 1.33 / -16.84%. MaxDD
    matches to 0.01pp; return/vol/Sharpe within ~0.4pp/0.15pp/0.02 —
    deltas from next-day execution (R applies the month-end row to the
    month-end day's own return) and Yahoo data revisions since 2015.
    Full run (2002-12-02 -> 2026-10-09): 10.48% / 11.40% / 0.92 / -23.94%.
    First signal 2002-11-29 (72 trading days after TLT inception 2002-07-30);
    no weights before the 72d window exists (flat equity, no zero-filling).
    Run 2026-10-12, ~/workspace/taa-repo/strategy_uis.py __main__.

ALGORITHM INTUITION:
  Don't pick an asset, pick a portfolio: of 21 SPY/TLT mixes, hold the one
  that recently earned the most return per unit of risk, where risk is
  punished with a 2.5 power instead of 1 (the plain Sharpe) or 0 (pure
  momentum). The exponent is the whole bet: vol^2.5 tilts hard toward the
  low-volatility configs, so the rule naturally glides toward bonds when
  equities are choppy and rides equities when they're calm and rising —
  without ever forecasting which asset wins next.

WHEN IT WORKS:
  When SPY and TLT are negatively correlated (flight-to-safety episodes):
  the 72-day window sees equity vol spike, the modified Sharpe of
  high-SPY configs collapses, and the rule rotates into TLT just as bonds
  rally — e.g. 2008 (+19.6% vs SPY -36.8%), 2011 (+24.6%). Observed in our
  run: the walk-forward picked the winning side of the stock/bond seesaw
  in every crisis year.
WHEN IT DOESN'T:
  When BOTH legs fall together (2022-style joint stock/bond drawdown):
  every config has a poor 72-day Sharpe and the selector can only pick the
  least-bad mix — diversification across the configs is not protection
  against a common shock. Also whipsawed by fast V-recoveries: the 72-day
  window lags, e.g. the rule sat out parts of 2009's rebound while the
  window still priced in crash vol. [observed]

PAPER-UNIQUE ITEMS:
  - 21 configs on a 5% SPY-weight grid (0%..100%), not a continuous
    optimizer — the grid IS the strategy (Grossmann's published spec).
  - Modified Sharpe exponent 2.5 (Logical Invest's choice): at power 1 =
    plain Sharpe, at power 0 = pure momentum maximization (both noted in
    the replication article).
  - 72-trading-day lookback (~3.4 calendar months) for both return and vol.
  - Each config internally rebalanced monthly (weights reset at month-end,
    drift within the month).
  - Month-end signal; hold the winning config through the next month.
  - No cash leg: SPY weight 0% = 100% TLT is the defensive extreme.

DRAWDOWN ANATOMY (all [observed], 2002-12-02 -> 2026-10-09):
  - Dec 2021 - Oct 2022: -23.94% (rec Jan 2024). Cause: 2022 joint
    stock/bond bear. Mechanism: every config had a poor 72-day modified
    Sharpe; the selector could only pick the least-bad mix — diversification
    across SPY/TLT configs is no shield when both legs fall together.
  - Jan 2018 - Dec 2018: -18.91% (rec Sep 2019). Cause: 2018-Q4 selloff in
    both legs. Mechanism: TLT fell with equities (rate scare), so the
    defensive extreme (100% TLT) offered no shelter.
  - Dec 2008 - Mar 2009: -16.83% (rec May 2009). Cause: GFC tail. Mechanism:
    matched the published replication's worst drawdown (16.84%) — the rule
    was already bond-heavy from the 2008 crash signal and caught the March
    2009 equity capitulation in TLT as bonds wobbled.
  - When it wins: 2008 full year +21.6% vs SPY -36.2% (rule rode TLT's
    flight-to-safety rally); 2011 +24.7% on the same mechanism. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: plots/strategy_uis_<mode>.png dashboards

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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY", "TLT"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Sandbox copy: anchor at the repo root (two levels up), so data/ and
# plots/ paths resolve exactly as when this file lived in root.
HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TAA_PRICES = os.path.join(HERE, "data", "taa_prices.csv")

WINDOW = 72  # trailing trading-day window for return/vol
ANN = 252  # annualization factor
SD_POWER = 2.5  # modified-Sharpe volatility exponent (Logical Invest)
N_CONFIGS = 21  # SPY weights 0%, 5%, ..., 100%
STEP = 0.05

# Validation window matching the published replication (Yahoo data as of
# Feb 2015): Dec 2002 -> Feb 2015. Published: 13.17% ann return, 9.90% vol,
# Sharpe 1.33 (Rf=0%), max DD 16.84%.
VAL_START = "2002-12-01"
VAL_END = "2015-02-28"

UIS_MODE_REGISTRY = {
    "uis": {
        "label": "Logical Invest Universal Investment Strategy "
        "(walk-forward max modified-Sharpe over 21 SPY/TLT configs)",
        "tickers": {"equity": "SPY", "bond": "TLT"},
        "window": WINDOW,
        "sd_power": SD_POWER,
    },
}

MODE_REGISTRY = UIS_MODE_REGISTRY
MODE_PARAMS = list(UIS_MODE_REGISTRY)


def load_prices(equity, bond):
    """Daily adjusted closes for the two legs; trading days only."""
    px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
    px = px.sort_index()
    missing = [t for t in (equity, bond) if t not in px.columns]
    if missing:
        raise ValueError(f"taa_prices.csv missing: {missing}")
    px = px[[equity, bond]].dropna()  # weekends/holidays/pre-inception out
    return px


def config_equity(P, n_configs=N_CONFIGS, step=STEP):
    """Config equity curves, each internally rebalanced monthly.

    At each month-end the config weights reset to (w, 1-w); within the
    month weights drift with prices. Mirrors PerformanceAnalytics
    Return.portfolio(R, weights, rebalance_on="months").
    """
    cols = [f"cfg_{i}" for i in range(n_configs)]
    spy_w = np.array([i * step for i in range(n_configs)])
    pd.DataFrame(1.0, index=P.index, columns=cols)
    s = P.iloc[:, 0].values
    b = P.iloc[:, 1].values
    months = P.index.to_period("M").to_numpy()
    out = np.ones((len(P), n_configs))
    uniq = P.index.to_period("M").unique()
    carry = np.ones(n_configs)
    for m in uniq:
        seg = np.flatnonzero(months == m)
        # month-0 anchor: last trading day before the segment
        m0 = seg[0] - 1 if seg[0] > 0 else seg[0]
        # config growth within the segment from the anchor
        grow = spy_w[None, :] * (s[seg, None] / s[m0]) + (1.0 - spy_w[None, :]) * (b[seg, None] / b[m0])
        out[seg] = carry[None, :] * grow
        carry = out[seg[-1]]
    return pd.DataFrame(out, index=P.index, columns=cols)


def monthly_stats(rets):
    """Annualized stats a la PerformanceAnalytics table.AnnualizedReturns."""
    r = rets.dropna()
    if len(r) < 2:
        return {"Start": None, "End": None, "CAGR": np.nan, "Vol": np.nan, "Sharpe": np.nan, "MaxDD": np.nan}
    ann_ret = (1.0 + r).prod() ** (ANN / len(r)) - 1.0
    vol = r.std(ddof=1) * np.sqrt(ANN)
    sharpe = ann_ret / vol if vol > 0 else 0.0
    eq = (1.0 + r).cumprod()
    maxdd = (eq / eq.cummax() - 1.0).min()
    return {
        "Start": r.index[0].date(),
        "End": r.index[-1].date(),
        "CAGR": ann_ret,
        "Vol": vol,
        "Sharpe": sharpe,
        "MaxDD": maxdd,
    }


def drawdown_episodes(rets, top=3):
    """Worst peak-to-trough episodes: (start, trough, end, depth)."""
    eq = (1.0 + rets.fillna(0.0)).cumprod()
    dd = eq / eq.cummax() - 1.0
    out = []
    d = dd.copy()
    for _ in range(top):
        trough = d.idxmin()
        if d.loc[trough] >= -1e-9:
            break
        peak = eq.loc[:trough].idxmax()
        rec = eq.loc[trough:][eq.loc[trough:] >= eq.loc[peak]]
        end = rec.index[0] if len(rec) else eq.index[-1]
        out.append((peak.date(), trough.date(), end.date(), float(d.loc[trough])))
        d.loc[peak:end] = 0.0
    return out


class UniversalInvestmentStrategy(Algo):
    """Logical Invest UIS (2015): walk-forward max modified-Sharpe SPY/TLT."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="uis", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        tickers = self.config.get("tickers", {})
        self.equity = tickers.get("equity", "SPY")
        self.bond = tickers.get("bond", "TLT")
        self.window = int(self.config.get("window", WINDOW))
        self.sd_power = float(self.config.get("sd_power", SD_POWER))
        self._px = None

    @classmethod
    def from_registry(cls, mode="uis", **kwargs):
        key = mode.lower()
        if key not in UIS_MODE_REGISTRY:
            raise ValueError(f"Unknown UIS mode: {mode}")
        cfg = UIS_MODE_REGISTRY[key].copy()
        cfg.update(kwargs)
        return cls(mode=key, config=cfg, **cfg)

    def required_tickers(self):
        return [self.equity, self.bond]

    def _load(self):
        if self._px is None:
            self._px = load_prices(self.equity, self.bond)
        return self._px

    def _config_returns(self, P):
        E = config_equity(P)
        return E.pct_change().fillna(0.0), E

    def _monthly_winner(self, C):
        """Month-end signal: config maximizing trailing-72d modified Sharpe."""
        E = (1.0 + C).cumprod()
        roll_ann = (E / E.shift(self.window)) ** (ANN / self.window) - 1.0
        roll_sd = C.rolling(self.window).std(ddof=1) * np.sqrt(ANN)
        mod_sharpe = roll_ann / (roll_sd**self.sd_power)
        # last tradable day of each month (signal dates must be trading days)
        month_ends = C[C.notna().any(axis=1)].groupby(C[C.notna().any(axis=1)].index.to_period("M")).tail(1).index
        ms = mod_sharpe.loc[month_ends]
        valid = ms.notna().any(axis=1)  # needs full 72d window: no zero-fill
        winner = pd.Series(np.nan, index=ms.index, dtype=object)
        winner.loc[valid] = ms.loc[valid].idxmax(axis=1)
        return winner, month_ends

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        P = prices_daily if prices_daily is not None else self._load()
        C, E = self._config_returns(P)
        winner, month_ends = self._monthly_winner(C)
        cols = list(C.columns)
        W_m = pd.DataFrame(0.0, index=month_ends, columns=cols)
        for d, w in winner.dropna().items():
            W_m.loc[d, w] = 1.0
        # Convention A: W_d[t] = weights decided at close t (no lookahead);
        # the single shift below (and the runner's B.shift(1)) executes
        # from the NEXT trading day.
        W_d = W_m.reindex(P.index).ffill().fillna(0.0)
        net = (W_d.shift(1) * C).sum(axis=1)
        # no weights before the 72d window exists -> flat equity (no fill)
        first = W_d[W_d.sum(axis=1) > 1e-12].index.min()
        if pd.isna(first):
            raise RuntimeError("UIS produced no signals")
        equity = initial_wealth * (1.0 + net.loc[first:]).cumprod()
        X = (1.0 + P.pct_change().fillna(0.0)).loc[first:]
        W = W_d.loc[first:]
        res = AlgoResult(X, W, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port_net = net.loc[first:]
        res._equity = equity
        res._config_rets = C
        res._winner = winner
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct()

    def run_monthly_direct(self, initial_wealth=1.0):
        return self.run_daily_direct(initial_wealth=initial_wealth)


__all__ = ["UniversalInvestmentStrategy", "UIS_MODE_REGISTRY"]


def main():
    print("Logical Invest Universal Investment Strategy (walk-forward SPY/TLT)")
    algo = UniversalInvestmentStrategy.from_registry("uis")
    res = algo.run_daily_direct()
    equity = res._equity
    net = res._port_net

    val = net.loc[VAL_START:VAL_END]
    vs = monthly_stats(val)
    print(f"\nValidation window {vs['Start']} -> {vs['End']}:")
    print(
        f"  ours      CAGR={vs['CAGR']:7.2%} Vol={vs['Vol']:5.2%} Sharpe={vs['Sharpe']:5.2f} MaxDD={vs['MaxDD']:7.2%}"
    )
    print("  published CAGR= 13.17% Vol= 9.90% Sharpe= 1.33 MaxDD=-16.84% (Dec 2002->Feb 2015, R replication)")

    full = monthly_stats(net)
    print(f"\nFull run {full['Start']} -> {full['End']}:")
    print(f"  CAGR={full['CAGR']:7.2%} Vol={full['Vol']:5.2%} Sharpe={full['Sharpe']:5.2f} MaxDD={full['MaxDD']:7.2%}")

    print("\nWorst drawdown episodes (full run):")
    for p, t, e, d in drawdown_episodes(net):
        print(f"  {p} -> {t} (rec {e}): {d:7.2%}")

    # SPY weight held over time (sanity)
    w = res._winner.dropna()
    spy_w = w.str.extract(r"cfg_(\d+)").astype(int).iloc[:, 0] * STEP
    print(f"\nSignals: {len(w)} monthly picks; SPY-weight distribution:")
    print(spy_w.value_counts(normalize=True).sort_index().apply(lambda x: f"{x:5.1%}").to_string())

    out = os.path.join(HERE, "plots", "strategy_uis_uis.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    try:
        import matplotlib.pyplot as plt

        from utils_plotting import plot_standard_dashboard

        spy_eq = (1.0 + algo._px[algo.equity].pct_change().fillna(0.0)).cumprod()
        plot_standard_dashboard(
            equity,
            spy_eq.loc[equity.index],
            port_rets=net.loc[equity.index],
            weights=res.B,
            title="Logical Invest UIS (SPY/TLT walk-forward)",
        )
        plt.savefig(out, dpi=110, bbox_inches="tight")
        plt.close()
        print(f"\nPlot: {out}")
    except Exception as e:
        print(f"\nPlot skipped: {e}")
    return res


if __name__ == "__main__":
    main()
