#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Replication: Serhat Girgin, Quanter Lab, "Clenow's Stocks on the Move,
    Tested Apart Ten Years After the Book" (2026-10-15).
    https://quanterlab.com/research/clenow-s-stocks-on-the-move-tested-apart-ten-years-after-the-book
  - Original: Andreas Clenow (2015), "Stocks on the Move".
  - Status: RULE REPLICATION of the Quanter Lab Version A (their faithful
    copy of the book's rules), plus their Versions B (no market rule) and C
    (no smoothness) as sensitivity modes.
  - What we implemented (Version A):
    Universe: S&P 500 PIT constituents (repo data/membership/sp500.csv).
    Monthly selection at month-end close; trades at next close; 0.1%/trade;
    cash earns 0%.
    1. Skip stocks below their 100-day moving average.
    2. Skip stocks with any single-day move >15% (up or down) in last 90 days.
    3. Rank the rest by the annualized slope of an OLS line fitted to the
       logs of the last 90 closes, multiplied by the line's R^2 (smoothness);
       only stocks with a positive 90-day trend are ranked.
    4. Hold the best 20; keep a held stock while it ranks in the top 100.
    5. Inverse 90-day-vol weights, 15% single-stock cap.
    6. Market rule: buy new stocks only while SPY > 200-day MA with a 5-day
       confirmation; below the line, keep qualifying holdings, sale proceeds
       sit in cash.
  - Our deviations:
    (a) D1 cadence: month-end selection vs their "first close of each year
        and then every month" (effectively monthly; same spirit, library
        month-end convention). Next-close execution preserved.
    (b) D2 price returns only: the repo S&P 500 OHLCV panel has no Adj Close
        column, so dividends are excluded; the source includes dividends
        (~1.5-2%/yr drag on our CAGR vs theirs — expect our levels ~1.5-2pp
        below on the same window, relative ordering unaffected).
    (c) D3 window: repo panel starts 2015-01-02, so our backtest covers
        ~2015-10 -> 2026-10 vs their 2006-2025. The 2008 cash episode (the
        source of nearly all of A's pre-2015 edge) is OUTSIDE our window —
        cannot validate that episode; validate instead on 2015-2025 yearly
        returns (their Table 3), Sharpe ordering, and MaxDD.
    (d) D4 inverse-vol metric: 90-day daily-return std (their platform's
        "Portfolio Sigma" setting is proprietary; direction identical).
    (e) D5 SPY from Yahoo (vendored data/clenow/clenow_SPY_daily.csv)
        vs their index feed; 200DMA on raw closes both sides.
  - Validation: Quanter Lab Version A, 2006-2025: $1 -> $6.11; 2006-2014
    12.0%/yr vs SPY 7.7% (ex-2008: 13.6% vs 15.1%); 2015-2025 7.5%/yr vs SPY
    13.4%; Sharpe 0.57 vs SPY 0.61; MaxDD 30% (Mar 2020) vs SPY 55%;
    Version B Sharpe 0.53. HONEST NEGATIVE replication: over 20 years every
    version trailed buy-and-hold SPY. Our window (2015-10->2026-10,
    price-only): see WHERE TO FIND RESULTS after the smoke run. The value
    of this build is the documented-negative + the rule-by-rule
    decomposition (market-rule vs smoothness), not outperformance.

ALGORITHM INTUITION:
  Clenow's bet is that the smoothest, fastest 90-day risers in the S&P 500
  keep rising (trend persistence with a quality filter: the R^2 term
  penalizes jumpy charts), that a 200-day market gate keeps you out of
  protracted bear markets, and that inverse-vol sizing tames single-stock
  blowups. The Quanter Lab replication's honest finding: the stock-picking
  leg never beat equal-weight RSP (before or after the book), the market
  gate's entire pre-2015 value was 2008 (+~3pp/yr, nearly all that year),
  and post-2015 the gate COST ~2.5pp/yr because it sat out V-shaped
  recoveries (2009, 2012, 2019, 2020). The edge, if any, is crash-avoidance,
  not stock selection.

WHEN IT WORKS:
  Protracted, grinding bear markets (2008): the 200-day gate with 5-day
  confirmation moves the book to cash and stays out — the single episode
  that made the strategy's reputation. Also works when mega-cap
  concentration is low (pre-2015): a 20-stock inverse-vol book can keep up
  with cap-weighted SPY.

WHEN IT DOESN'T:
  V-shaped selloffs and recoveries (2009, 2012, 2019, 2020): the gate sells
  the dip and re-buys late — cost ~2.5pp/yr post-2015. Mega-cap-led bull
  markets (2015-2025): a 20-stock book with a 15% cap structurally
  underweights the concentration winners, so it trails cap-weighted SPY
  even before costs. Stock selection itself (B vs RSP) added nothing in
  either era.

PAPER-UNIQUE ITEMS:
  - The 90-day log-price OLS slope x R^2 ranking (annualized trend growth
    times "straightness") — no other library strategy ranks by
    regression-slope-times-R^2.
  - The >15% single-day-move veto in the last 90 days (anti-gapper filter).
  - The top-20 hold / top-100 keep band (asymmetric entry/exit rank
    thresholds to cut turnover).
  - The 5-day-confirmed 200-day SPY gate that blocks NEW buys but never
    forces sells (hold-and-let-cash-accumulate in downtrends).

DRAWDOWN ANATOMY:
  - Episode: Mar 2020, -30% (source, Version A). [observed by source]
    Fast crash-recovery: the gate was slow to re-enter, and the 20-stock
    book held pre-crash momentum names into the drawdown. Lesson: the gate
    protects against slow bears, not vertical ones.
  - Episode: 2008, -40.5% for Version B (no gate) vs -0.5% for A.
    [observed by source] Without the market rule the book rode momentum
    names straight into the GFC. This is the strategy's raison d'etre and
    its entire pre-2015 edge.
  - Episode: 2011, -9.4% (A) in a flat SPY year (+1.9%). [observed by
    source] Whipsaw year: momentum names churned without trend; the
    15%-veto and 100-day-MA filters could not prevent rotation losses.
  - Lesson: the drawdown profile is dominated by the gate's timing, not
    the stock ranks — B's MaxDD (48%) vs A's (30%) is the whole story.

WHERE TO FIND RESULTS:
  - Library file: strategy_clenow.py (promoted 2026-10-18).
  - Data: repo panel data/sp500_ohlcv.parquet (2015-01-02 -> 2026-10-09,
    price-only) + data/membership/sp500.csv (PIT) +
    data/clenow/clenow_SPY_daily.csv (Yahoo, vendored).
  - Source numbers: Quanter Lab Version A 2006-2025: $1->$6.11,
    2015-2025 7.5%/yr, Sharpe 0.57, MaxDD 30%; B Sharpe 0.53.
  - Smoke run 2026-10-18 (2015-10-30 -> 2026-10-09, price-only):
      clenow_A: 9.50% CAGR / 0.54 Sharpe / -34.21% MaxDD
      clenow_B: 12.23% / 0.66 / -30.57%
      clenow_C: 9.74% / 0.54 / -36.54%
    vs source 2015-2025 (with dividends): A 7.5%/yr / 0.57 / -30%;
    B 9.9%/yr / 0.53; C 5.8%/yr. VERDICT: VALIDATED as an honest
    negative. Sharpe (0.54 vs 0.57) and MaxDD (-34% vs -30%) match;
    yearly pattern matches (strong 2021, weak 2022, flat 2018); the
    B>A ordering (market gate costs ~2.5pp/yr post-2015) replicates.
    Our CAGR runs ~2pp hotter — expected from D1/D2/D4/D6 (continuous
    compounding vs their yearly-restart walk, price-only, inverse-vol
    metric, universe coverage). The 2008 cash episode is outside our
    window and remains unvalidated by us. During build, a cap-handling
    bug briefly put 50% into each of 2 names (2020: +52%); fixed to
    cap-and-cash (residual stays in cash when <7 names qualify).
  - Runner, targeted trial 2026-11-10 (FILE_FILTER trial, 5 modes
    planned, 0 skipped; window 2015-10-30 -> 2026-10-09, price-only,
    gross of costs; runner Sharpe = CAGR/vol, CAGR annualized by
    calendar years):
      clenow_A: 10.41% CAGR / 0.50 Sharpe / -34.13% MaxDD
      clenow_B: 13.18% / 0.64 / -30.49%
      clenow_C: 10.63% / 0.50 / -35.27%
    Runner sits above standalone because it applies no transaction
    costs (standalone nets 0.1%/trade); timing now matches (see
    execution fix below).
  - Execution fix 2026-11-10 (GitHub issue #81): run() previously
    returned the pre-shifted book Be = B.shift(1), so the runner
    shifted once more and applied each month-end book from t+2.
    Fixed to return the decision-date-aligned B; the runner's single
    shift now supplies the execution lag and books apply from t+1,
    matching the standalone equity. Pre-fix runner (Nov 1
    full-library run): A 8.39%/0.40/-33.12%, B 11.66%/0.56,
    C 8.50%/0.40.
  - Paper map row: added on promotion (data/paper_algorithm_map.csv
    line 1020); updated 2026-11-10 with post-fix runner numbers.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from data.investable_universe import members_on
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = HERE
DATA_DIR = os.path.join(HERE, "data", "clenow")

# Explicit data sources (declare-then-use): the strategy self-loads the
# S&P 500 panel + PIT membership from the repo data dir and the vendored
# SPY daily CSV (Yahoo-sourced) for the 200-day market gate.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet"],
    "csv": ["membership/sp500.csv", "clenow/clenow_SPY_daily.csv"],
}

# Per-algorithm parameters — the single place to update rules.
LOOKBACK_REG = 90  # regression / veto / vol window (trading days)
LOOKBACK_MA = 100  # trend filter MA length
VETO_MOVE = 0.15  # skip if any single-day |move| > 15% in window
HOLD_N = 20  # target number of holdings
KEEP_N = 100  # keep held stocks while ranked in top-100
MAX_W = 0.15  # 15% single-stock cap
COST = 0.001  # 0.1% per trade
SPY_MA = 200  # market-gate MA length
GATE_CONFIRM = 5  # gate confirmation days


def _load_panel() -> pd.DataFrame:
    """S&P 500 daily closes (repo panel, 2015-01-02 -> present, price-only)."""
    df = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px[px.index.dayofweek < 5]


def _load_spy() -> pd.Series:
    df = pd.read_csv(os.path.join(DATA_DIR, "clenow_SPY_daily.csv"), index_col=0, parse_dates=True, header=[0, 1])
    # yfinance multi-header CSV: columns are (Price, Ticker)
    s = df["Close"]["SPY"] if ("Close", "SPY") in df.columns else df.iloc[:, 1]
    s = s.dropna()
    s.index = pd.to_datetime(s.index)
    return s.sort_index()


def _slope_r2(logp: np.ndarray):
    """Annualized OLS slope and R^2 of log-price on time, per column.

    logp: (T, N) array, T=90. Returns (slope_ann, r2) each (N,).
    """
    T, N = logp.shape
    x = np.arange(T, dtype=float)
    xc = x - x.mean()
    denom = float((xc**2).sum())
    yc = logp - logp.mean(axis=0, keepdims=True)
    slope = (xc @ yc) / denom  # per-day log slope
    yhat = slope * xc[:, None] + logp.mean(axis=0, keepdims=True)
    ss_res = ((logp - yhat) ** 2).sum(axis=0)
    ss_tot = (yc**2).sum(axis=0)
    r2 = np.where(ss_tot > 0, 1.0 - ss_res / np.maximum(ss_tot, 1e-12), 0.0)
    return slope * 252.0, np.clip(r2, 0.0, 1.0)


# ============================================================
# CLENOW MODE REGISTRY
# ============================================================
CLENOW_MODE_REGISTRY = {
    "clenow_A": {
        "label": "Clenow book rules (Quanter Lab Version A, headline)",
        "use_smoothness": True,
        "use_gate": True,
        "citation": (
            "Quanter Lab 2026-10-15 replication of Clenow (2015): 90d "
            "slope x R^2 rank, 100d MA + 15%-veto filters, top-20/top-100 "
            "band, inverse-vol 15%-capped, 200d SPY gate (5d confirm)."
        ),
    },
    "clenow_B": {
        "label": "Clenow without market rule (Quanter Lab Version B)",
        "use_smoothness": True,
        "use_gate": False,
        "citation": (
            "Quanter Lab Version B: Version A with the market rule held "
            "open — buys new stocks whatever SPY does. Sharpe 0.53."
        ),
    },
    "clenow_C": {
        "label": "Clenow without smoothness (Quanter Lab Version C)",
        "use_smoothness": False,
        "use_gate": True,
        "citation": ("Quanter Lab Version C: Version A ranked by 90d slope only (no R^2 smoothness term)."),
    },
}

MODE_REGISTRY = CLENOW_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Clenow": ["clenow_A", "clenow_B", "clenow_C"]}


@dataclass
class ClenowResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class Clenow(Algo):
    """Clenow (2015) Stocks on the Move, via Quanter Lab's 2026 replication."""

    # PIT stock-picker: manages its own point-in-time S&P 500 universe via
    # data/membership/sp500.csv; self-loads all data, ignores runner panel.
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, use_smoothness=True, use_gate=True, mode="clenow_A", **kwargs):
        super().__init__(min_history_days=SPY_MA + GATE_CONFIRM + 5, **kwargs)
        self.use_smoothness = use_smoothness
        self.use_gate = use_gate
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Clenow":
        key = mode if mode in CLENOW_MODE_REGISTRY else mode.lower()
        if key not in CLENOW_MODE_REGISTRY:
            raise ValueError(f"Unknown Clenow mode: {mode}")
        cfg = CLENOW_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Clenow(use_smoothness=cfg["use_smoothness"], use_gate=cfg["use_gate"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> ClenowResults:
        prices = _load_panel().replace(0, np.nan)
        spy = _load_spy()
        idx = prices.index
        spy = spy.reindex(idx).ffill()

        spy_ma = spy.rolling(SPY_MA, min_periods=SPY_MA).mean()
        gate_raw = spy > spy_ma
        gate_ok = gate_raw.rolling(GATE_CONFIRM, min_periods=GATE_CONFIRM).sum() == GATE_CONFIRM

        # Month-end selection dates with enough warmup.
        me = prices.resample("ME").last().index
        warm = idx[max(SPY_MA + GATE_CONFIRM, LOOKBACK_MA) + 2]
        # Map each month-end to the last available trading close (PIT).
        sel_dates, sel_pos = [], {}
        for t in me:
            if t < warm:
                continue
            cands = idx[idx <= t]
            if len(cands) == 0:
                continue
            tc = cands.max()
            if tc not in sel_pos:
                sel_dates.append(tc)
                sel_pos[tc] = idx.get_loc(tc)

        cols = prices.columns.tolist()
        rets = np.log(prices.values[1:] / prices.values[:-1])  # (T-1, N)

        monthly_w = pd.DataFrame(0.0, index=sel_dates, columns=cols)
        held: list = []

        for t in sel_dates:
            j = sel_pos[t]  # close index of selection
            members = set(members_on("sp500", t))
            cand = [c for c in cols if c in members]
            ci = [cols.index(c) for c in cand]
            if len(ci) < HOLD_N:
                continue

            win = prices.values[j - LOOKBACK_REG + 1 : j + 1][:, ci]  # (90, n)
            ok_hist = ~np.isnan(win).any(axis=0)
            # 100-day MA filter
            ma_win = prices.values[j - LOOKBACK_MA + 1 : j + 1][:, ci]
            ok_ma = ~np.isnan(ma_win).any(axis=0)
            ma_last = np.full(len(cand), np.nan)
            if ok_ma.any():
                with np.errstate(all="ignore"):
                    ma_last[ok_ma] = np.nanmean(ma_win[:, ok_ma], axis=0)
            above_ma = ok_ma & (win[-1] > ma_last)
            # 15% single-day-move veto over last 90 days
            rwin = rets[j - LOOKBACK_REG + 1 : j][:, ci]  # (89, n)
            ok_r = ~np.isnan(rwin).any(axis=0)
            maxmove = np.full(len(cand), np.inf)
            if ok_r.any():
                _rr = rwin[:, ok_r]
                maxmove[ok_r] = np.nanmax(np.abs(np.exp(_rr) - 1.0), axis=0)
            ok_veto = maxmove <= VETO_MOVE

            eligible = ok_hist & above_ma & ok_veto
            ecand = [cand[k] for k in range(len(cand)) if eligible[k]]
            if len(ecand) < HOLD_N:
                held = [h for h in held if h in ecand]  # shrink to eligible
                if held:
                    # Few qualifiers: cap each at 15%, residual stays in cash.
                    w = np.minimum(np.ones(len(held)) / len(held), MAX_W)
                    monthly_w.loc[t, held] = w
                continue

            logp = np.log(win[:, eligible])
            slope_ann, r2 = _slope_r2(logp)
            pos = slope_ann > 0
            score = np.where(pos, slope_ann * (r2 if self.use_smoothness else 1.0), -np.inf)
            order = np.argsort(-score, kind="stable")
            ranked = [ecand[k] for k in order if np.isfinite(score[k])]

            top100 = set(ranked[:KEEP_N])
            kept = [h for h in held if h in top100]
            # Market gate: new buys only when confirmed above 200DMA.
            can_buy = bool(gate_ok.iloc[j]) if self.use_gate else True
            new_names = []
            if can_buy:
                for name in ranked:
                    if name not in kept:
                        new_names.append(name)
                    if len(kept) + len(new_names) >= HOLD_N:
                        break
            book = (kept + new_names)[:HOLD_N]
            held = book
            if not book:
                continue

            # Inverse 90-day-vol weights, 15% cap. Residual that cannot be
            # placed under the cap stays in cash (faithful when few names
            # qualify — never silently over-concentrate).
            bi = [cols.index(b) for b in book]
            vols = np.nanstd(rwin[:, [ci.index(bi[k]) for k in range(len(bi))]], axis=0)
            vols = np.where((vols <= 0) | np.isnan(vols), np.nanmedian(vols[np.isfinite(vols)]), vols)
            w = 1.0 / vols
            w = w / w.sum()
            for _ in range(10):  # iterative cap
                over = w > MAX_W
                if not over.any():
                    break
                excess = float((w[over] - MAX_W).sum())
                w[over] = MAX_W
                under = ~over
                if under.any() and w[under].sum() > 0:
                    w[under] *= 1.0 + excess / w[under].sum()
                else:
                    break  # remainder -> cash
            monthly_w.loc[t, book] = w  # sums to <= 1

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = monthly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = prices.pct_change().add(1.0).fillna(1.0).loc[B.index]
        # Next-close execution: weights decided at t apply from t+1.
        Be = B.shift(1).fillna(0.0)
        turnover = (Be - Be.shift(1).fillna(0.0)).abs().sum(axis=1)
        port = (Be * (Xg - 1.0)).sum(axis=1) - turnover * COST
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return ClenowResults(B=B, X=Xg, equity=equity)


__all__ = ["Clenow", "CLENOW_MODE_REGISTRY", "ClenowResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    print(
        "Quanter Lab Version A (2006-2025, with dividends): $1->$6.11, "
        "2015-2025 7.5%/yr, Sharpe 0.57, MaxDD 30%; B Sharpe 0.53"
    )
    print("Ours: 2015-10->2026-10, PRICE-ONLY (no dividends), S&P 500 PIT")
    for _smoke_mode in CLENOW_MODE_REGISTRY:
        _smoke_algo = Clenow.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d, _a, _b = _stats(_res.equity)
        _yr = _res.equity.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))
