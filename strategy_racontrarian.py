#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Research Affiliates Contrarian Factor Timing (2016).

Implements Arnott, Beck & Kalesnik, "Timing 'Smart Beta' Strategies? Of
Course! Buy Low, Sell High!" (Research Affiliates, Sep 2016). The paper's
core finding: factor returns MEAN-REVERT over multi-year horizons. Buying
factors with the highest trailing returns (trend-chasing) destroys value;
buying the recent LOSERS — a cheapness proxy — earns a persistent premium.
The paper tests formation lookbacks of 1, 3, 5 and 10 years on smart-beta
and long-short factor portfolios (1977-2016).

Our ETF-tradable version: at each year-end, rank six liquid US factor ETFs
by trailing L-year total return, hold the 3 WORST performers equal-weighted
(1/3 each), rebalance annually at year-end, next-trading-day execution:

  value      = VLUE  (MSCI USA Value Factor)
  momentum   = MTUM  (MSCI USA Momentum)
  small-cap  = IJR   (S&P SmallCap 600)
  low-vol    = USMV  (MSCI USA Minimum Volatility)
  quality    = QUAL  (MSCI USA Quality Factor; doubles as the profitability
                     proxy — its index selects on ROE, low leverage and
                     earnings variability)
  div growth = VIG   (Dividend Appreciation)

Modes: 5yr lookback (primary — the paper's middle tested horizon), 3yr, 1yr.
The 10yr horizon the paper tests is not implemented: it would leave only
~3 years of tradable history (first signal Dec 2023).

INCEPTION LIMITS (binding): QUAL starts 2013-07-18 (VLUE/MTUM 2013-04-18).
No weights are emitted until ALL six ETFs have a full lookback of year-end
history, so the 5yr mode's first signal is Dec 2018 (held 2019+), the 3yr
mode starts Dec 2016, the 1yr mode Dec 2014.

SOURCE:
  - Paper: Arnott, R., Beck, N. & Kalesnik, V. (2016), "Timing 'Smart Beta'
      Strategies? Of Course! Buy Low, Sell High!", Research Affiliates,
      Sep 2016. (Paper read directly — verified replication.)
  - What was implemented: year-end rank of 6 factor ETFs by trailing
      L-year total return (L = 5/3/1); long the 3 WORST equal-weighted;
      annual rebalance at the last tradable day of December; signal at
      close, traded at the NEXT trading day's close (single shift);
      2bps half-turnover cost; no lookahead, PIT data only, real tickers.
  - Our deviations from Arnott, Beck & Kalesnik (2016):
      * Academic long-short factor portfolios (1977-2016) -> 6 liquid
        long-only factor ETFs (no shorting, no academic construction).
      * Universe is 6 factors, not the paper's 8 smart-beta styles: no
        clean profitability-only or investment-only ETF exists with full
        history (VFQY/COWZ unavailable in the price panel), so QUAL
        doubles as the profitability proxy and there is no investment
        factor. DOCUMENTED here, not silently substituted.
      * Paper formation uses trailing 1/3/5/10yr returns on annual
        factor series; we use the same 1/3/5 (10yr infeasible on ETF
        history) on December year-end closes.
      * Paper sample 1977-2016; ours starts 2014-2019 (ETF inception bound).
      * Equal weight within the bottom-3 vs the paper's rank-based
        weighting — OUR SPEC (simple, matches the paper's long-only
        smart-beta variant).
  - Published numbers we validate against (1977-2016, paper):
      * Smart-beta contrarian: +2.2% p.a. value-add over the market vs
        +1.5% for equal-weight (IR 0.34).
      * Long-short factor contrarian: +3.3% vs +2.4% (Sharpe 0.39 vs 0.52).
      * Our ETF history is far shorter than the paper's 1977 start, so
        validation is DIRECTIONAL (contrarian >= equal-weight of the same
        six ETFs, positive value-add) not numeric against the paper.
  - Validation (measured) 2026-10-12, annual rebalance, next-trading-day
    execution, 2bps half-turnover, vs annually-rebalanced equal-weight of
    the same six ETFs (same execution/costs):
      racontrarian_5y  16.97% CAGR / 0.89 Sharpe / -37.27% MaxDD
                       (2018-12-31 -> 2026-10-12)
        equal-weight-6: 16.99% / 0.93 -> value-add -0.02pp p.a.
        SPY buy-and-hold: 17.44% over the same window.
      racontrarian_3y  14.06% / 0.82 / -37.71% (2016-12-30 -> 2026-10-12)
        equal-weight-6: 14.89% / 0.88 -> value-add -0.83pp p.a.
        SPY: 15.40%.
      racontrarian_1y  14.08% / 0.84 / -38.03% (2014-12-31 -> 2026-10-12)
        equal-weight-6: 13.41% / 0.82 -> value-add +0.67pp p.a.
        SPY: 13.83%.
    HONEST VERDICT: on the short ETF window available, the contrarian
    value-add does NOT reproduce the paper's +2.2pp p.a. — the 5yr primary
    mode ties equal-weight (-0.02pp), the 3yr mode detracts (-0.83pp),
    only the 1yr mode adds (+0.67pp). The paper's result spans 1977-2016:
    multiple full factor cycles (value's 2000s run, its 2010s drought).
    Our window is a single secular growth/momentum regime in which the
    trailing losers (VLUE/IJR held persistently 2018-2024) kept losing —
    exactly the WHEN IT DOESN'T case. The ordering also inverts the
    paper's (ours: 1yr > 5yr > 3yr). This is a regime-bound datapoint, not
    a falsification of the 40-year result.
    Directional contrast with factormom (measured 2026-10-11, from
    strategy_factormom.py): factormom top2_12m (buys WINNERS, monthly)
    11.26% / 0.68 / -33.80% vs racontrarian_1y 14.08% / 0.84 / -38.03%
    over a comparable window — the contrarian (loser-buying) construction
    earned ~2.8pp/yr MORE than the winner-chasing construction on the
    same six-factor universe. The paper's core claim (buy losers, not
    winners) holds up directionally against our own factormom.

ALGORITHM INTUITION:
  Factor leadership is cyclical, not persistent: the style that dominated
  the last five years is usually expensive and due for reversion. Buying
  the trailing losers is a bet that factor returns mean-revert — value's
  rebound after growth's run, small-cap's recovery after large-cap
  dominance — while equal-weighting three losers diversifies the
  "which factor snaps back first" timing risk.

WHEN IT WORKS:
  Style rotations: value's 2021-2022 rebound after a lost decade, momentum
  factor's snap-back after momentum crashes, small-cap recoveries in
  early-cycle reflations. Works when trailing losers are genuinely cheap
  relative to their own history rather than structurally impaired.
WHEN IT DOESN'T:
  Secular factor trends that keep running: a decade-long growth/momentum
  regime keeps the "losers" losing (value's 2013-2020 grind is the classic
  case — five years of cheapness can get cheaper). Also suffers in "all
  equity beta correlates to 1" drawdowns — all six ETFs are US equity by
  construction, so there is no defensive leg. The 1yr lookback whipsaws
  on annual style reversals.

PAPER-UNIQUE ITEMS:
  - DELIBERATE CONTRAST with strategy_factormom.py (Ehsani & Linnainmaa
    2022): factormom buys past WINNERS (top-2 by trailing 12-1m return,
    monthly) — the exact trend-chasing the RA paper shows destroys value.
    This strategy buys past LOSERS (bottom-3 by trailing 1/3/5yr return,
    annual) — the cheapness proxy the paper finds earns the premium. No
    contrarian factor rotation existed in the library before this file.
  - Annual (not monthly) rebalance: multi-year mean reversion cannot be
    harvested on a monthly clock — the signal is the 5yr trailing return,
    so trading more often only adds turnover.
  - Formation return measured year-end-close to year-end-close (L full
    years), matching the paper's annual-rebalance construction.
  - All six ETFs must have a valid formation return for a signal to fire —
    no partial ranks, no NaN warmup weights, no zero-filling.
  - Execution accounting (fixed 2026-11-14 per #177): the honest engine
    charges the 2bps half-turnover cost in its own equity; the
    runner-facing X_d encodes the EXACT honest daily return uniformly
    on every day (not close-to-close), so the library runner's
    (B.shift(1)*(X-1)) reproduces the costed simulated equity to
    machine precision — no engine change was needed, the encoding
    carries the costs automatically. Same issue class as #165 (nr7
    fill-aware X).

DRAWDOWN ANATOMY (all [observed]; measured 2026-10-12):
  - 5yr mode: Feb 25 2020 - Mar 23 2020: -37.3%. Cause: COVID flash crash.
    Mechanism: all six ETFs are US equity beta; the bottom-3 losers held
    (VLUE/IJR/USMV — value/small-cap tilt) fell hardest in the liquidity
    panic; annual cadence cannot react intra-year.
  - 5yr mode: Apr 22 2022 - Sep 30 2022: -19.8% (trough). Cause: 2022
    rate-hike bear. Mechanism: the losers kept losing — rate-sensitive
    small caps stayed cheap through the hiking cycle; mean reversion
    arrived in 2023, after the drawdown.
  - 5yr mode: Mar 4 2025 - Apr 8 2025: -17.6%. Cause: 2025 tariff selloff.
    Mechanism: same equity-beta channel — value/small-cap led the
    drawdown; recovered as the scare faded.
  - 1yr mode: Feb 19 2020 - Mar 23 2020: -38.0%. Cause: COVID. Mechanism:
    same as the 5yr mode, amplified by the 1yr formation's concentration
    in 2019's deepest losers.
  - 1yr mode: Nov 9 2018 - Jan 3 2019: -20.4%. Cause: 2018-Q4 selloff.
    Mechanism: the 1yr formation had loaded 2018's losers (VLUE/IJR/QUAL)
    just as the Q4 rotation punished them further — the classic
    cheap-gets-cheaper whipsaw.
  - 1yr mode: Apr 22 2022 - Sep 30 2022: -19.8%. Cause: 2022 bear.
    Mechanism: 2021's losers rebounded early-2022 then rolled over again;
    annual lock-in held through the round trip.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: data/racontrarian_validation_20261012.csv
  - Strategy-specific: plots/strategy_racontrarian_<mode>.png dashboards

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

import pandas as pd

from algo import Algo
from result import AlgoResult
from taa_common.metrics import perf_stats

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IJR", "MTUM", "QUAL", "SPY", "USMV", "VIG", "VLUE"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["racontrarian_validation_20261012.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
# TAA_PRICES env var lets a validation run pin to a stable snapshot when
# another process is rewriting data/taa_prices.csv (torn reads otherwise).
PRICES = os.environ.get("TAA_PRICES", os.path.join(DATA, "taa_prices.csv"))

GAMMA = 0.0002  # 2bps half-turnover cost (Maulin's standing realistic cost)

RACONTRARIAN_ETFS = {
    "value": "VLUE",
    "momentum": "MTUM",
    "small": "IJR",
    "lowvol": "USMV",
    "quality": "QUAL",
    "dividend": "VIG",
}

RACONTRARIAN_MODE_REGISTRY = {
    # Primary: 5yr formation (paper's middle tested horizon).
    "racontrarian_5y": {
        "lookback": 5,
        "n_hold": 3,
        "label": "RA contrarian factor timing (5yr formation)",
        "tickers": dict(RACONTRARIAN_ETFS),
    },
    "racontrarian_3y": {
        "lookback": 3,
        "n_hold": 3,
        "label": "RA contrarian factor timing (3yr formation)",
        "tickers": dict(RACONTRARIAN_ETFS),
    },
    "racontrarian_1y": {
        "lookback": 1,
        "n_hold": 3,
        "label": "RA contrarian factor timing (1yr formation)",
        "tickers": dict(RACONTRARIAN_ETFS),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RAContrarian": ["racontrarian_5y", "racontrarian_3y", "racontrarian_1y"]}
MODE_PARAMS = list(RACONTRARIAN_MODE_REGISTRY)


# ============================================================
# STRATEGY
# ============================================================
class RAContrarian(Algo):
    """Arnott, Beck & Kalesnik (2016): buy the trailing factor losers."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="racontrarian_5y", lookback=5, n_hold=3, config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self.lookback = lookback
        self.n_hold = n_hold
        self.etfs = list(RACONTRARIAN_ETFS.values())
        self._first_signal = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RAContrarian":
        key = mode.lower()
        if key not in RACONTRARIAN_MODE_REGISTRY:
            raise ValueError(f"Unknown RA contrarian mode: {mode}")
        cfg = RACONTRARIAN_MODE_REGISTRY[key].copy()
        cfg.update(kwargs)
        return RAContrarian(mode=key, config=cfg, **cfg)

    def required_tickers(self):
        return []

    def _annual_weights(self, px_daily: pd.DataFrame) -> pd.DataFrame:
        """Year-end signals: hold the n_hold worst trailing-L-year factors."""
        px = px_daily[self.etfs].sort_index()
        px = px[px.index.weekday < 5]
        # Last tradable day of each December — real trading-day labels.
        # Trailing partial calendar years (data ends mid-year) are excluded:
        # a signal requires a full year-end formation endpoint.
        yend_dates = px.groupby(px.index.to_period("Y")).tail(1).index
        yend_dates = yend_dates[yend_dates.month == 12]
        yend = px.loc[yend_dates]
        # Trailing L-YEAR total return, year-end close to year-end close.
        form = yend / yend.shift(self.lookback) - 1.0
        B = pd.DataFrame(0.0, index=yend.index, columns=self.etfs)
        for T in yend.index:
            r = form.loc[T].dropna()
            # All six ETFs must have a full lookback — no partial ranks,
            # no NaN warmup weights, nothing before sufficient history.
            if len(r) != len(self.etfs):
                continue
            losers = r.sort_values(ascending=True).head(self.n_hold).index.tolist()
            B.loc[T, losers] = 1.0 / len(losers)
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
        px = px[px.index.weekday < 5]
        B_y = self._annual_weights(px)
        if (B_y.sum(axis=1) <= 1e-12).all():
            raise ValueError("No valid RA-contrarian signal in sample.")

        # Signal at year-end T close is tradable from the next trading day:
        # ffill year-end weights to daily (B_d[t] = decision at t; the
        # one-day execution lag is applied by the consumer via shift).
        combined = B_y.index.union(px.index).sort_values()
        B_d = (B_y.reindex(combined).ffill().reindex(px.index)).fillna(0.0)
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
        # intra-year drift ignored — documented approximation).
        to = B_exec.diff().abs().sum(axis=1) / 2.0
        to.iloc[0] = 0.0  # nothing held before the first decision day
        equity = ((1.0 + rets) * (1.0 - self.gamma * to)).cumprod()
        equity = equity / equity.iloc[0] * initial_wealth

        # Fill-aware X (#177 pattern; cf. strategy_darvas.py _run_open).
        # The honest engine above already charges the 2bps half-turnover
        # cost, so encoding its EXACT daily return R[d] into X_d[d]
        # carries the costs into the runner path automatically — no
        # engine change was needed. The runner always computes
        # (B.shift(1)*(X-1)) with X as close-to-close, which would
        # otherwise miss the costed return; with the encoding below,
        # B.shift(1)[d] @ (X_d[d]-1) == R[d] to machine precision.
        # B rows sum to 1.0 (long-only), so the uniform encoding applies
        # on every day.
        honest_rets = equity.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in X_d.index:
            R = honest_rets.loc[day]
            w_sum = float(B_shifted.loc[day].sum())
            if w_sum > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            elif abs(R) > 1e-12:
                # B=0 but honest return non-zero; the runner will miss
                # it. (Rare.)
                n_cash_mismatch += 1

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "nextday_close"
        res.equity_net = equity
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        if S is None:
            S = pd.read_csv(PRICES, index_col=0, parse_dates=True)
        return self.run_daily_direct(S[self.etfs])

    @property
    def gamma(self):
        return GAMMA


__all__ = ["RAContrarian", "RACONTRARIAN_MODE_REGISTRY"]


# ============================================================
# EQUAL-WEIGHT BENCHMARK (paper analog: contrarian vs equal-weight)
# ============================================================
def run_equal_weight(px_daily, etfs, yend_from, initial_wealth=1.0):
    """Annually rebalanced 1/N of the same six ETFs, same execution/costs."""
    px = px_daily[etfs].sort_index()
    px = px[px.index.weekday < 5]
    yend_dates = px.groupby(px.index.to_period("Y")).tail(1).index
    yend_dates = yend_dates[yend_dates.month == 12]
    B_y = pd.DataFrame(0.0, index=yend_dates, columns=etfs)
    B_y.loc[yend_from:] = 1.0 / len(etfs)
    combined = B_y.index.union(px.index).sort_values()
    B_d = (B_y.reindex(combined).ffill().reindex(px.index)).fillna(0.0)
    X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
    active = B_d.sum(axis=1) > 1e-12
    first = active.idxmax()
    B_d = B_d.loc[first:]
    X_d = X_d.loc[first:]
    B_exec = B_d.shift(1).fillna(0.0)
    rets = (B_exec * (X_d - 1.0)).sum(axis=1)
    to = B_exec.diff().abs().sum(axis=1) / 2.0
    to.iloc[0] = 0.0
    equity = ((1.0 + rets) * (1.0 - GAMMA * to)).cumprod()
    return equity / equity.iloc[0] * initial_wealth


def daily_stats(equity):
    eq = equity.dropna()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    # Canonical definitions, proposal #34
    s = perf_stats(eq)
    return {
        "CAGR": s["CAGR"],
        "Sharpe": s["Sharpe"],
        "MaxDD": s["MaxDD"],
        "start": str(s["Start"]),
        "end": str(s["End"]),
        "years": years,
    }


def _buyhold(px, col, idx):
    """Buy-and-hold benchmark over idx (ffill handles raw-panel weekends)."""
    s = px[col].loc[idx].ffill().dropna()
    e = (1.0 + s.pct_change(fill_method=None)).dropna().cumprod()
    return e / e.iloc[0]


# ============================================================
# VALIDATION
# ============================================================
def main():
    print("prices:", PRICES)
    px = pd.read_csv(PRICES, index_col=0, parse_dates=True)
    rows = []
    for mode in MODE_PARAMS:
        a = RAContrarian.from_registry(mode)
        res = a.run(px)
        eq = res.equity_net
        st = daily_stats(eq)
        to_yr = res.daily_turnover.sum() / st["years"]
        # No-NaN warmup check: annual weight rows must be clean.
        B_y = a._annual_weights(px[a.etfs][px.index.weekday < 5])
        assert not B_y.isna().any().any(), "NaN in annual weights!"
        assert (B_y.sum(axis=1) > 1e-12).all(), "Zero-weight year emitted!"
        # Paper analog: contrarian vs equal-weight of the same six ETFs,
        # same annual rebalance, same execution and costs.
        ew = run_equal_weight(px, a.etfs, B_y.index[0])
        ew = ew.reindex(eq.index).ffill()
        st_ew = daily_stats(ew)
        spy_eq = _buyhold(px, "SPY", eq.index)
        st_spy = daily_stats(spy_eq)
        rows.append(
            {
                "mode": mode,
                "CAGR": round(st["CAGR"], 4),
                "Sharpe": round(st["Sharpe"], 4),
                "MaxDD": round(st["MaxDD"], 4),
                "turnover_yr": round(to_yr, 2),
                "years": round(st["years"], 2),
                "start": st["start"],
                "end": st["end"],
                "ew_CAGR": round(st_ew["CAGR"], 4),
                "ew_Sharpe": round(st_ew["Sharpe"], 4),
                "value_add_vs_ew": round(st["CAGR"] - st_ew["CAGR"], 4),
                "spy_CAGR": round(st_spy["CAGR"], 4),
            }
        )
        print(
            f"{mode:16s} CAGR {st['CAGR']:7.2%}  Sharpe {st['Sharpe']:5.2f}  "
            f"MaxDD {st['MaxDD']:7.2%}  TO/yr {to_yr:4.1f}x  "
            f"{st['start']} -> {st['end']}"
        )
        print(
            f"{'':16s} equal-weight-6: CAGR {st_ew['CAGR']:7.2%}  "
            f"Sharpe {st_ew['Sharpe']:5.2f}  "
            f"value-add {st['CAGR'] - st_ew['CAGR']:+6.2%} p.a."
        )
        print(f"{'':16s} SPY buy-and-hold: CAGR {st_spy['CAGR']:7.2%}")
    out = os.path.join(DATA, "racontrarian_validation_20261012.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)
    # Dashboards (same plotting method as the rest of the library).
    try:
        import matplotlib.pyplot as plt

        from utils_plotting import plot_standard_dashboard

        for mode in MODE_PARAMS:
            a = RAContrarian.from_registry(mode)
            res = a.run(px)
            eq = res.equity_net
            bench = _buyhold(px, "SPY", eq.index)
            plot_standard_dashboard(
                eq,
                bench.reindex(eq.index).ffill(),
                port_rets=eq.pct_change().reindex(eq.index),
                weights=res.B,
                title=f"RA contrarian {mode}",
            )
            outp = os.path.join(HERE, "plots", f"strategy_racontrarian_{mode}.png")
            os.makedirs(os.path.dirname(outp), exist_ok=True)
            plt.savefig(outp, dpi=110, bbox_inches="tight")
            plt.close()
            print("wrote", outp)
    except Exception as e:
        print("plot skipped:", e)


if __name__ == "__main__":
    main()
