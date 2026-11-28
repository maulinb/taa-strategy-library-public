#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Short-Term Reversal — Jegadeesh (1990), Lehmann (1990).

SOURCE:
  - Paper/site: Narasimhan Jegadeesh (1990). "Evidence of Predictable
    Behavior of Security Returns." Journal of Finance 45(3), 881-898.
    Bruce N. Lehmann (1990). "Fads, Martingales, and Market Efficiency."
    Quarterly Journal of Economics 105(1), 1-28.
  - URL: n/a (standard academic citations)
  - Replication status: LABELED RECONSTRUCTION. The papers used CRSP
    (Jegadeesh: 1934-1987 NYSE/AMEX weekly; Lehmann: 1962-1985 weekly,
    arbitrage-portfolio construction). We use S&P 500 PIT members,
    2015-2026, decile sorts, monthly/weekly cadence — the classic
    short-horizon reversal bet, not a replication of their statistics.
  - What we implemented:
      weekly_ls       - Each week-end, rank PIT S&P 500 members by prior
                        5-trading-day return; long bottom decile (losers),
                        short top decile (winners), equal weight within
                        each leg (0.5/0.5 gross, dollar-neutral), weekly
                        rebalance, next-open execution.
      weekly_longonly - Same formation; long bottom decile only.
      monthly_ls      - Same sort on 21-trading-day formation, monthly
                        rebalance, long bottom decile / short top decile.
      monthly_longonly- Same 21d formation, monthly rebalance; long bottom
                        decile only (added Oct 14, 2026: the monthly L/S
                        leg was negative, long-only isolates the loser
                        leg).
  - Our deviations: S&P 500 large-cap 2015+ instead of CRSP all-stocks
    1934-1987 (the papers' profits were strongest in SMALL stocks;
    large-cap reversal is weaker — this is the known-hard version of
    the test); decile sorts instead of Lehmann's arbitrage weights;
    no bid-ask spread / market-impact costs beyond the repo-standard
    2bp half-turnover charge (costs bite THIS strategy hardest — see
    turnover report); no short rebate, no borrow fee modeled.
  - Validation: ours (net of 2bp half-turnover at each rebalance,
    next-open execution, PIT, 2015-01 -> 2026-10) vs papers' qualitative
    finding: weekly reversal profits significant 1934-1987 (Jegadeesh),
    ~2-3%/month on contrarian arbitrage portfolios 1962-1985 (Lehmann),
    concentrated in small stocks. Expect ours to be FAR weaker on
    large caps and possibly negative net of weekly churn — the turnover
    section below is the point of this build. See
    data/streversal_validation.csv.
    Execution note (observed): true next-open execution beats the
    shifted close-to-close approximation by ~1-1.4pp/yr gross
    (weekly_ls 4.75% vs 3.33% at zero cost) — the reversal payoff
    concentrates around the open: last week's losers keep sliding into
    Monday's open (old book absorbs it) then bounce intraday (new book
    captures it). Headline numbers below use the honest engine.

ALGORITHM INTUITION:
  Short-horizon returns reverse: last week's losers bounce, last week's
  winners fade. The bet is on microstructure overreaction — bid-ask
  bounce, liquidity demand, and investors overreacting to transient news
  — plus the behavioral story that the market corrects its own
  week-scale excesses. Long losers / short winners harvests the snap-back.

WHEN IT WORKS:
  Choppy, news-driven markets with frequent transient dislocations and
  quick mean reversion (2015-2019 range-bound stretches, post-earnings
  drift reversals). Works when the "loser" label is noise, not news —
  i.e., when last week's drop was liquidity, not a broken business.

WHEN IT DOESN'T:
  Trending / crash markets: losers keep losing (momentum dominates at
  the weekly scale when real information arrives — 2020 COVID crash,
  2022 bear). The short-winners leg gets squeezed in melt-ups (2021
  meme/squeeze episodes, 2023-2025 mega-cap melt-up). Costs: weekly
  rebalancing of ~100 names churns the whole book every 5 trading days —
  at institutional spreads this anomaly is widely considered
  unharvestable (the papers' profits shrink ~50%+ net of realistic
  costs; see turnover report in validation).

PAPER-UNIQUE ITEMS:
  - Formation: 5 trading days (weekly modes) / 21 trading days
    (monthly_ls), measured close-to-close ending at the signal date.
    No skip-day (our choice; the papers test with/without).
  - Sort universe: PIT S&P 500 members on the signal date
    (data.investable_universe.members_on — no survivorship bias);
    requires a full formation window of valid closes.
  - Legs: bottom decile long / top decile short, equal-weight within
    leg, 0.5/0.5 gross (dollar-neutral, daily-reset book).
  - Execution: next trading day's open (stock_pit.execute_next_open),
    2bp half-turnover cost (GAMMA), no short rebate.
  - Execution accounting (fixed 2026-11-14, dual-paths #177 pattern):
    the runner-facing X_d encodes the EXACT honest daily return on
    every day (not close-to-close), so the library runner's
    (B.shift(1)*(X-1)) reproduces the simulated equity to machine
    precision — the docstring's ~1-1.4pp/yr runner-vs-honest gap is
    CLOSED on all five modes (verified max |daily-return diff| <=
    6.3e-17, terminal-wealth ratio 1.0000, 0 cash-mismatch days).
    The L/S modes are dollar-neutral (sum w = 0 every day), so a
    uniform X cannot encode a nonzero return there; those days use
    the minimum-norm encoding X_i = 1 + R*w_i/||w||^2 (exact by
    construction: sum w_i*(X_i - 1) = R).
  - The papers' headline profits were SMALL-STOCK phenomena; our
    large-cap universe is the deliberately hard version.
  - REFRAMED MODE `monthly_reframed` (our addition, Oct 2026; approach B
    -- momentum-regime-gated short): the short prior-winners leg is
    taken only when SPY's trailing 6m return <= +15% at the signal date
    (PIT). Shorting winners bleeds most in runaway momentum regimes
    where winners keep winning; the gate stands aside exactly then.
    Long losers leg (0.5 gross) identical to `monthly_ls` every month.

DRAWDOWN ANATOMY (observed, 2015-01 -> 2026-10, net of 2bp costs):
  - Episode: COVID crash, weekly_ls. Peak 2019-08-06 -> trough 2020-03-18
    (-31.4%), recovered 2020-04-28. Cause: exogenous crash.
    Mechanism: losers kept losing into real information; the long-losers
    leg caught falling knives while shorts covered into dead-cat bounces.
    Lesson: reversal assumes transient noise; crashes are persistent
    repricing — the strategy's worst enemy.
  - Episode: weekly_longonly COVID. Peak 2020-01-16 -> trough 2020-03-18
    (-58.8%), recovered 2020-06-08. Same mechanism, unhedged: the
    long-only leg rode losers down -58.8% with no short offset. Lesson:
    the long-only mode is a crash-magnifier, not a hedge.
  - Episode: 2015-16 grind, weekly_ls. Peak 2015-11-18 -> trough
    2016-07-06 (-12.4%), not recovered until 2018-10-04. Cause: choppy
    selloff + whipsaw. Mechanism: weekly churn bled through repeated
    false snap-backs. Lesson: in grinding bears the turnover itself is
    the drawdown engine.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "streversal")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/streversal_validation.csv (written by __main__)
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
import sys

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stock_pit as sp  # noqa: E402
from data.investable_universe import members_on  # noqa: E402
from stock_pit import GAMMA  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["streversal_validation.csv", "taa_prices.csv"],
}

DATA = os.path.join(HERE, "data")

# ============================================================
# SHORT-TERM REVERSAL MODE REGISTRY
# ============================================================
STREVERSAL_MODE_REGISTRY = {
    "weekly_ls": {
        "label": "Weekly short-term reversal L/S (5d formation, deciles, weekly)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "formation_days": 5,
        "freq": "weekly",
        "long_only": False,
        "citation": (
            "Jegadeesh (1990, JF): weekly reversal profits 1934-1987; "
            "Lehmann (1990, QJE): contrarian arbitrage portfolios 1962-1985, "
            "strongest in small stocks. Labeled reconstruction on S&P 500 "
            "PIT 2015+."
        ),
    },
    "weekly_longonly": {
        "label": "Weekly short-term reversal long-only (5d formation, losers)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "formation_days": 5,
        "freq": "weekly",
        "long_only": True,
        "citation": (
            "Jegadeesh (1990, JF) long side: prior-week losers outperform. Labeled reconstruction on S&P 500 PIT 2015+."
        ),
    },
    "monthly_ls": {
        "label": "Monthly short-term reversal L/S (21d formation, deciles, monthly)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "formation_days": 21,
        "freq": "monthly",
        "long_only": False,
        "citation": (
            "Slower Jegadeesh/Lehmann variant: 21d formation, monthly "
            "rebalance — trades less, keeps the reversal bet. Labeled "
            "reconstruction on S&P 500 PIT 2015+."
        ),
    },
    "monthly_longonly": {
        "label": "Monthly short-term reversal long-only (21d formation, losers)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "formation_days": 21,
        "freq": "monthly",
        "long_only": True,
        "citation": (
            "Monthly Jegadeesh/Lehmann long leg: prior-21d losers only, "
            "short-leg capital parked in BIL. Long-only adaptation, "
            "labeled reconstruction on S&P 500 PIT 2015+."
        ),
    },
    "monthly_reframed": {
        "label": "Monthly reversal, momentum-regime-gated short (reframed)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "formation_days": 21,
        "freq": "monthly",
        "long_only": "gated",
        "citation": (
            "Our reframe of monthly_ls (approach B, Oct 2026): the short "
            "prior-winners leg is taken only when SPY's trailing 6m "
            "return <= +15% at the signal date (PIT). Rationale: shorting "
            "winners bleeds most in runaway momentum regimes where "
            "winners keep winning; the gate stands aside exactly then. "
            "Long losers leg identical to monthly_ls every month."
        ),
    },
}

MODE_REGISTRY = STREVERSAL_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "ShortTermReversal": ["weekly_ls", "weekly_longonly", "monthly_ls", "monthly_longonly", "monthly_reframed"],
}


def _signal_dates(closes: pd.DataFrame, freq: str) -> pd.DatetimeIndex:
    # Last TRADING day of each week / month (calendar resample can land on
    # non-trading days, which would silently skip signals).
    s = closes.index.to_series()
    if freq == "weekly":
        dates = s.groupby(s.dt.to_period("W")).tail(1)
    else:
        dates = s.groupby(s.dt.to_period("M")).tail(1)
    return pd.DatetimeIndex(sorted(dates.unique()))


class ShortTermReversal(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ShortTermReversal":
        key = mode.lower()
        if key not in STREVERSAL_MODE_REGISTRY:
            raise ValueError(f"Unknown ShortTermReversal mode: {mode}")
        cfg = STREVERSAL_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return ShortTermReversal(
            tickers=tickers,
            mode=key,
            index=kwargs.pop("index", cfg.get("index", "sp500")),
            formation_days=kwargs.pop("formation_days", cfg["formation_days"]),
            freq=kwargs.pop("freq", cfg["freq"]),
            long_only=kwargs.pop("long_only", cfg["long_only"]),
            **kwargs,
        )

    def __init__(
        self, tickers, mode="weekly_ls", index="sp500", formation_days=5, freq="weekly", long_only=False, **kwargs
    ):
        super().__init__(min_history_months=3, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        self.formation_days = formation_days
        self.freq = freq
        # "gated" = momentum-regime-gated short (reframed mode).
        self.gated = long_only == "gated"
        self.long_only = bool(long_only) if not self.gated else False
        self.investable = []
        self._picks = {}
        self._eq_net = None
        self._turnover = None

    @staticmethod
    def _momentum_gate(dates: pd.DatetimeIndex) -> pd.Series:
        """PIT gate: True iff SPY trailing 6m return <= +15% at signal date.

        Shorting prior winners (the reversal short leg) bleeds most in
        runaway momentum regimes where winners keep winning. The gate
        stands the short leg aside exactly then.
        """
        spy = pd.read_csv(os.path.join(DATA, "taa_prices.csv"), index_col=0, parse_dates=True)["SPY"].dropna()
        spy = spy[spy.index.weekday < 5]  # 126 trading days ~= 6 months
        ret6 = spy / spy.shift(126) - 1.0
        out = {}
        for T in dates:
            hist = ret6.loc[:T]
            out[T] = True if len(hist) == 0 or not np.isfinite(hist.iloc[-1]) else bool(hist.iloc[-1] <= 0.15)
        return pd.Series(out)

    def _compute_signal_weights(self, closes: pd.DataFrame) -> pd.DataFrame:
        """Signal-date target weights (rows = signal dates, no lookahead)."""
        dates = _signal_dates(closes, self.freq)
        f = self.formation_days
        cols = list(closes.columns)
        B = pd.DataFrame(0.0, index=dates, columns=cols)
        gate = self._momentum_gate(dates) if self.gated else None

        pos_of = {d: i for i, d in enumerate(closes.index)}
        for T in dates:
            i = pos_of.get(T)
            if i is None or i < f:
                continue  # warmup: no full formation window
            try:
                members = set(members_on(self.index, T.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            window = closes.iloc[i - f : i + 1]
            ok = window.notna().all(axis=0)
            elig = [t for t in members if t in closes.columns and ok[t]]
            if len(elig) < 100:
                continue  # too thin to form deciles; skip signal
            fret = closes.iloc[i][elig] / closes.iloc[i - f][elig] - 1.0
            fret = fret.dropna()
            n = len(fret)
            d = max(1, n // 10)
            ranked = fret.sort_values()
            losers = ranked.index[:d].tolist()
            winners = ranked.index[-d:].tolist()
            short_on = True if gate is None else bool(gate.loc[T])
            self._picks[T] = {"long": losers, "short": [] if (self.long_only or not short_on) else winners}
            if self.long_only:
                w = 1.0 / len(losers)
                B.loc[T, losers] = w
            elif self.gated and not short_on:
                # Reframed: long losers leg identical to monthly_ls; the
                # gated-off short notional sits in implicit cash.
                B.loc[T, losers] = 0.5 / len(losers)
            else:
                wl, ws = 0.5 / len(losers), -0.5 / len(winners)
                B.loc[T, losers] = wl
                B.loc[T, winners] = ws
        # drop skipped (all-zero) signal rows — never trade to cash by accident
        B = B.loc[B.abs().sum(axis=1) > 1e-12]
        return B

    def run(self, S=None, n_jobs=1, log_progress=True) -> AlgoResult:
        closes, opens = sp.load_ohlcv()
        B_sig = self._compute_signal_weights(closes)
        if B_sig.empty:
            raise ValueError("No valid reversal signals in sample.")
        # Honest engine: next-open execution, 2bp half-turnover cost.
        eq_net, to = sp.execute_next_open(closes, opens, B_sig, gamma=GAMMA)
        self._eq_net = eq_net
        self._turnover = to

        X_d = closes.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in B_sig.columns if c in X_d.columns]
        X_d, B_sig = X_d[keep], B_sig[keep]
        # Open-execution convention: weights from signal T earn from the
        # next trading day's close-to-close relative (execution assumed
        # at T+1 open, priced at T close).
        B_d = B_sig.reindex(X_d.index).ffill().fillna(0.0)
        # No zero-filling through the warmup: trim to the first signaled day
        # (matches the engine's trim to first traded day).
        first = B_d.abs().sum(axis=1).gt(1e-12).idxmax()
        X_d, B_d = X_d.loc[first:], B_d.loc[first:]
        self.investable = keep
        # Fill-aware X (#177 pattern; dual-paths fix 2026-11-14): the honest
        # engine above compounds next-open fills, but the runner ALWAYS
        # recomputes returns as (B.shift(1) * (X - 1)).sum(axis=1) and
        # ignores equity_net, so plain close-to-close X misstated the
        # runner numbers (the docstring's ~1-1.4pp/yr gap). Encode the
        # EXACT honest daily return R[d] into X_d[d] so
        # B.shift(1)[d] @ (X_d[d] - 1) == R[d] to machine precision.
        # Generalized from darvas/accruals: abs(w_sum) so net-short days
        # encode, plus a minimum-norm fallback X_i = 1 + R*w_i/||w||^2 on
        # zero-net days. The fallback is REQUIRED here, not optional: the
        # L/S modes are dollar-neutral (sum w_i = 0 on every day), so a
        # uniform X cannot encode a nonzero R (the runner sum is 0 for any
        # uniform X) — without it weekly_ls/monthly_ls would stay unfixed.
        honest_rets = eq_net.pct_change().fillna(0.0)
        B_shifted = B_d.shift(1)
        n_cash_mismatch = 0
        for day in eq_net.index:
            R = float(honest_rets.loc[day])
            w = B_shifted.loc[day].values.astype(float)
            w_sum = float(w.sum())
            if abs(w_sum) > 1e-12:
                X_d.loc[day] = 1.0 + R / w_sum
            else:
                w_sq = float((w * w).sum())
                if w_sq > 1e-12:
                    X_d.loc[day] = pd.Series(1.0 + R * w / w_sq, index=B_d.columns)
                elif abs(R) > 1e-12:
                    # B = 0 (all cash) but the honest return is non-zero;
                    # cannot be encoded with zero weights. (Rare.)
                    n_cash_mismatch += 1
        res = AlgoResult(X_d.loc[eq_net.index], B_d.loc[eq_net.index], initial_wealth=1.0)
        res.mode = self.mode
        res.execution = "open"
        res.equity_net = eq_net
        res.daily_turnover = to
        res.n_cash_mismatch_days = n_cash_mismatch
        return res


def _annual_turnover(to: pd.Series) -> float:
    return float(to.mean() * 252.0) if to is not None and len(to) else float("nan")


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in STREVERSAL_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = ShortTermReversal.from_registry(mode)
            res = algo.run(None)
            s_net = compute_stats(algo._eq_net)
            s_gross = compute_stats(res.equity)
            to_ann = _annual_turnover(algo._turnover)
            n_trades = int((algo._turnover > 1e-9).sum())
            n_picks = np.mean([len(v["long"]) + len(v["short"]) for v in algo._picks.values()]) if algo._picks else 0
            cost_drag = s_gross["CAGR"] - s_net["CAGR"]
            print(
                f"  NET   CAGR {s_net['CAGR']:.2%}  Sharpe {s_net['Sharpe']:.2f}  "
                f"MaxDD {s_net['MaxDD']:.2%}  ({s_net['Start']} -> {s_net['End']})"
            )
            print(
                f"  GROSS CAGR {s_gross['CAGR']:.2%}  cost drag {cost_drag:.2%}pp  "
                f"annual turnover {to_ann:.1f}x  rebalances {n_trades}  "
                f"avg names/signal {n_picks:.0f}"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR_net": s_net["CAGR"],
                    "Sharpe_net": s_net["Sharpe"],
                    "MaxDD_net": s_net["MaxDD"],
                    "CAGR_gross": s_gross["CAGR"],
                    "cost_drag_pp": cost_drag,
                    "annual_turnover": to_ann,
                    "rebalances": n_trades,
                    "avg_names": n_picks,
                    "start": str(s_net["Start"]),
                    "end": str(s_net["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR_net": None, "error": str(e)})
    out_path = os.path.join(DATA, "streversal_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    print(
        "Paper: Jegadeesh (1990) weekly reversal 1934-1987, Lehmann (1990) "
        "contrarian portfolios 1962-1985 — significant, strongest in small "
        "stocks. Ours is the large-cap 2015+ labeled reconstruction; "
        "expect weaker and cost-dominated."
    )


if __name__ == "__main__":
    main()
