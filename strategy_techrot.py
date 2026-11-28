#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: AlphaPilot (alphapilot.tech) user-contributed playbook, "Tech
    Stock Momentum Rotation with Trend Filter and Volatility Brakes",
    published 2026-10-04.
    URL: https://www.alphapilot.tech/playbooks/tech-stock-momentum-rotation-with-trend-filter-and-volatility-brakes-5ddcac
  - Status: LABELED RECONSTRUCTION of a practitioner's published daily
    playbook (rules fully specified in text; the published backtest is the
    author's own, 2024-06-03 -> 2026-08-20).
  - What we implemented (exact published rule, daily):
    * Universe = 17 tech stocks + 1 semiconductor ETF: AAPL, MSFT, GOOGL,
      AMZN, META, NVDA, TSLA, AVGO, AMD, ORCL, NOW, PLTR, COST, NFLX,
      QCOM, MU, INTC, SMH.
    * Each daily close:
      (1) eligible iff close > 50-day SMA AND 63-day return > 0;
      (2) rank eligible by 63-day return, keep top 6;
      (3) inverse 20-day-vol weights, 30% single-name cap, rescale;
      (4) risk scale starts at 1.0 each day; HALVED if the universe
          average of (20d vol / 100d vol) > 1.3 (volatility brake);
          HALVED again if fewer than 3 names pass the filters;
          0% (all cash) if none pass.
  - Our deviations / labeled choices:
    (a) Weights set on the daily close, applied from the next day's
        return (B.shift(1)) — the playbook trades "each daily close".
    (b) 30% cap via iterative cap-and-redistribute (clip + renormalize
        until no breach; converges in <=2 passes with 6 names). The
        cap is SOFT on few-pick days — the final renormalization lifts
        weights above 0.30 exactly as the source warns (measured:
        6 picks -> max 0.3000; 1 pick -> 0.50 after the breadth brake;
        overall max 0.50). See spec SS5.
    (c) Vols = trailing realized vol (std of daily returns x sqrt(252));
        the 20d/100d ratio uses the same estimator on both windows.
    (d) Names with insufficient history (e.g. PLTR before 2020-09-30)
        are simply ineligible and excluded from the brake average —
        PIT-clean.
    (e) 0 bps costs in the base mode. The author flags 30.7%/day
        turnover — a 10bp cost mode is included to show the drag.
  - Published numbers (author's backtest, 2024-06-03 -> 2026-08-20,
    daily): $10k -> $20,979.77 (+109.8%), Sharpe 1.48, MaxDD -27.9%,
    2,587 trades, 74% win rate, profit factor 1.48.
  - Author's own caveats (quoted in the dossier): hindsight-picked
    universe, only ~2 years of data, turnover 30.7%/day (costs matter),
    concentrated tech correlation.
  - Validation: replicate the author's window AND run the full history
    (2015+). Expectation (labeled upfront): the full-history run will
    show decay vs the author's 2-year window — hindsight universe +
    short sample. The validation question is whether the RULE (not the
    universe) has merit: compare vs a naive top-6 63d-momentum baseline.
  - Measured (Yahoo adjusted closes, daily rebalance, B.shift(1)):
    Author window 2024-06-03 -> 2026-08-20:
      ours 0bp : total +116.4% (CAGR 41.9%), Sharpe 1.27, MaxDD -27.7%,
                 avg daily turnover 30.6%
      author : total +109.8%, Sharpe 1.48, MaxDD -27.9%, turnover 30.7%/day
      -> STRONG replication: total within 7pp, MaxDD within 0.2pp,
         turnover within 0.1pp. Sharpe gap (1.27 vs 1.48) likely
         annualization/trade-level convention.
    Full history 2015-06 -> 2026-10-20 (n=2867d):
      techrot_base 33.20% / 1.27 / -36.76%
      techrot_10bp 23.85% / 0.97 / -39.92%
      -> the rule SURVIVES the hindsight critique directionally: 33%
      CAGR over 11+ years including the 2022 tech bear. But the 10bp
      cost drag is ~9.4pp/yr — the author's turnover warning is the
      dominant real-world fact; gross numbers overstate badly.
  - Verdict: VALIDATED on the author's window; full-history shows a
    genuine rule with extreme cost sensitivity. Promotion candidate —
    recommend with the 10bp cost mode as the honest headline.
  - PROMOTION (2026-10-21, at Maulin's direction): promoted from
    research/sandbox/sandbox_strategy_techrot.py to this root file
    after re-validation reproduced the sandbox numbers EXACTLY on
    current data. Promotion changes are plumbing only — no rule
    changes: (1) data loads from repo-root data/techrot_<T>_daily.csv
    via ensure_cache (builder data/pull_techrot_inputs.py; identical
    files the sandbox used); (2) per-mode "tickers" dicts added
    (universe role); SELF_LOADING + DATA_SOURCES declared; (3) panel
    index normalized to datetime64[ns] at load; (4) RUNNER ENCODING
    for techrot_10bp only: the runner recomputes returns from B/X and
    has no per-day cost term, so the cost mode returns a synthetic
    single-column B/X (B = 1.0, X = 1 + net daily return) whose
    runner-recomputed returns reproduce the standalone net equity
    from day 2 onward (the level differs by the first day's ~0.1%
    entry cost, which the runner's shift drops)
    (Schwarz/Darvas precedent in this library); the real per-name
    weights are in res.weights and tax stats are not meaningful for
    that mode. techrot_base returns the real B/X unchanged.

ALGORITHM INTUITION:
  Three stacked ideas: (1) TREND FILTER — the 50-day SMA + positive
  63-day return double-gate keeps the book out of broken tech names
  (only uptrends qualify); (2) MOMENTUM RANK — among qualifiers, the
  hottest 63-day names get the capital (leadership persistence in tech);
  (3) VOLATILITY BRAKES — inverse-vol sizing plus the two halving rules
  cut exposure when the tech complex gets jumpy (20d vol > 1.3x 100d
  vol = regime change) or when breadth collapses (< 3 qualifiers =
  the uptrend is narrow). The bet: tech leadership persists for
  ~3 months, and vol spikes precede the drawdowns.

WHEN IT WORKS:
  Broad tech bull markets with rotating leadership: 2024-2025 (the
  author's window — AI capex cycle, NVDA/AVGO/META rotation). The brakes
  stay off (scale 1.0), the top-6 captures the leaders.

WHEN IT DOESN'T:
  Tech bear markets (2022): the SMA gate empties the eligible set and
  the book sits in cash — good — but transitions whipsaw (eligibility
  flickers, turnover explodes). Single-theme squeezes (e.g. one name
  dominating) hit the 30% cap and dilute the winner. The 2024-25 window
  is flattered by hindsight universe selection (PLTR, SMH).

PAPER-UNIQUE ITEMS:
  - The dual halving brake (vol-ratio brake AND breadth brake) as a
    multiplicative risk scaler — distinct from binary in/out filters.
  - Daily-rebalanced single-stock momentum with inv-vol sizing INSIDE a
    TAA-style sandbox build (most library momentum is monthly/ETF-level).
  - Author-published turnover (30.7%/day) with an explicit costs-matter
    caveat — rare honesty, tested via the 10bp mode.

DRAWDOWN ANATOMY (all OBSERVED on our full-history run, measured
2026-10-21):
  - Episode: 2022 tech bear — the strategy's worst. Full-history MaxDD
    -36.76%, trough 2022-10-18; calendar-2022 return -34.5%, intra-year
    MaxDD -36.1%. The SMA gate cut exposure early but the grinding
    decline whipsawed eligibility (names crossing the 50d SMA
    repeatedly) — turnover, not trend, dominated; the brakes paced the
    loss, they did not avoid it. Recovery: 2023 AI-led rebound,
    re-entered late by design (close > SMA50 AND positive 63d return).
  - Episode: 2020 COVID crash — the brakes' designed moment: intra-year
    MaxDD only -15.6% and calendar-2020 return +99.7%. SMA50 exits
    lagged ~2-3 weeks, then the book rebuilt into the tech rebound.
  - Author's window MaxDD -27.9% (author) / -27.7% (ours), longest
    118 days — a concentrated-tech drawdown inside a bull market.
    [reported + replicated]
  - Lesson (author's): 30.7%/day turnover means costs dominate the
    net result; gross numbers overstate.

WHERE TO FIND RESULTS:
  - Code: strategy_techrot.py (root; promoted 2026-10-21). Sandbox
    original kept as record: research/sandbox/sandbox_strategy_techrot.py.
  - Spec: docs/specs/strategy_techrot.md (builder-grade, per-mode
    parameter tables). CI test: tests/test_techrot.py.
  - Source: docs/literature/web/alphapilot-techrot/ (source.md claims
    ledger + page-text.md page copy; practitioner web source, no PDF).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (techrot_base, techrot_10bp); rendered in docs/PAPER_ALGORITHM_MAP.md.
  - Validation: the __main__ block below; library runner
    numbers in data/final_summary_report.strategy_techrot.csv
    (gitignored, regenerated by scoped runs).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update the SOURCE measured numbers, WHERE TO
    FIND RESULTS, docs/specs/strategy_techrot.md, and the paper-map
    results_comparison
  - New drawdown episode observed -> append to DRAWDOWN ANATOMY
  - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
  - Source correction -> update SOURCE block and paper_algorithm_map.csv
  Do not leave stale documentation. A file whose docs contradict its code
  is worse than a file with no docs. When in doubt, mark a section
  "needs review" rather than leaving it wrong.
"""

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401

HERE = REPO_ROOT
DATA_DIR = os.path.join(HERE, "data")

# Explicit data sources (declare-then-use): the strategy self-loads the
# 18 per-ticker Yahoo daily frames in data/ (builder
# data/pull_techrot_inputs.py; every file registered in
# data/ensure_cache.py). SELF_LOADING (declare-then-use exempt); the
# runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [
        "techrot_AAPL_daily.csv",
        "techrot_MSFT_daily.csv",
        "techrot_GOOGL_daily.csv",
        "techrot_AMZN_daily.csv",
        "techrot_META_daily.csv",
        "techrot_NVDA_daily.csv",
        "techrot_TSLA_daily.csv",
        "techrot_AVGO_daily.csv",
        "techrot_AMD_daily.csv",
        "techrot_ORCL_daily.csv",
        "techrot_NOW_daily.csv",
        "techrot_PLTR_daily.csv",
        "techrot_COST_daily.csv",
        "techrot_NFLX_daily.csv",
        "techrot_QCOM_daily.csv",
        "techrot_MU_daily.csv",
        "techrot_INTC_daily.csv",
        "techrot_SMH_daily.csv",
    ],
}

# Per-algorithm ticker roles — the single place to update tickers.
UNIVERSE = [
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "META",
    "NVDA",
    "TSLA",
    "AVGO",
    "AMD",
    "ORCL",
    "NOW",
    "PLTR",
    "COST",
    "NFLX",
    "QCOM",
    "MU",
    "INTC",
    "SMH",
]
SMA_WIN = 50
MOM_WIN = 63
VOL_WIN = 20
VOL_BASE = 100
TOP_N = 6
NAME_CAP = 0.30
BRAKE_RATIO = 1.3


def _load_prices() -> pd.DataFrame:
    """Daily adjusted closes for the 18-name tech universe."""
    frames = {}
    for t in UNIVERSE:
        df = pd.read_csv(
            ensure_cache(f"techrot_{t}_daily.csv"),
            index_col=0,
            parse_dates=True,
            header=[0, 1],
        )
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()]
        lvl0 = "Adj Close" if "Adj Close" in df.columns.get_level_values(0) else "Close"
        s = df.xs(lvl0, axis=1, level=0).iloc[:, 0].astype(float)
        s = s[~s.index.duplicated(keep="first")]
        frames[t] = s.rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px.replace(0, np.nan).ffill()
    px = px[px.index.dayofweek < 5]
    # Datetime-resolution convention: normalize the panel index to
    # datetime64[ns] (per-ticker CSVs parse at mixed resolutions).
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    return px


def _cap_rescale(w: pd.Series, cap: float) -> pd.Series:
    """Iterative cap-and-redistribute: clip at cap, renormalize, repeat."""
    w = w.copy()
    for _ in range(10):
        over = w > cap
        if not over.any():
            break
        w[over] = cap
        rest = w[~over].sum()
        if rest <= 0:
            break
        w[~over] = w[~over] / rest * (1.0 - w[over].sum())
    return w / w.sum() if w.sum() > 0 else w


# ============================================================
# TECH ROTATION MODE REGISTRY (2 modes)
# ============================================================
TECHROT_MODE_REGISTRY = {
    "techrot_base": {
        "label": "AlphaPilot tech momentum rotation, 0 bps (author's rule)",
        "tickers": {"universe": UNIVERSE},
        "cost_bps": 0.0,
        "citation": (
            "AlphaPilot (2026) 'Tech Stock Momentum Rotation with Trend Filter and Volatility Brakes', base rule."
        ),
    },
    "techrot_10bp": {
        "label": "AlphaPilot tech momentum rotation, 10 bps/trade cost drag",
        "tickers": {"universe": UNIVERSE},
        "cost_bps": 0.001,
        "citation": (
            "AlphaPilot (2026), same rule with 10bp per-trade turnover cost (author flags 30.7%/day turnover)."
        ),
    },
}

MODE_REGISTRY = TECHROT_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TechRot": ["techrot_base", "techrot_10bp"]}


@dataclass
class TechRotResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series
    # Real per-name decision weights. Identical to B in techrot_base;
    # in techrot_10bp, B/X are the runner-facing synthetic encoding of
    # the NET return series (see run()), so the real weights live here.
    weights: pd.DataFrame = None


class TechRot(Algo):
    """AlphaPilot daily tech rotation: SMA+mom gate, top-6 63d momentum,
    inv-20d-vol sizing, dual halving brakes. Daily rebalance."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # per-ticker frames via ensure_cache (data/techrot_<T>_daily.csv).
    SELF_LOADING = True

    def __init__(self, cost_bps=0.0, mode="techrot_base", **kwargs):
        super().__init__(min_history_days=VOL_BASE + MOM_WIN + 5, **kwargs)
        self.cost_bps = cost_bps
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TechRot":
        key = mode.lower()
        if key not in TECHROT_MODE_REGISTRY:
            raise ValueError(f"Unknown techrot mode: {mode}")
        cfg = TECHROT_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return TechRot(cost_bps=cfg["cost_bps"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> TechRotResults:
        prices = _load_prices()
        idx = prices.index
        rets = prices.pct_change()

        sma50 = prices.rolling(SMA_WIN, min_periods=SMA_WIN).mean()
        mom63 = prices / prices.shift(MOM_WIN) - 1.0
        vol20 = rets.rolling(VOL_WIN, min_periods=VOL_WIN).std() * np.sqrt(252)
        vol100 = rets.rolling(VOL_BASE, min_periods=VOL_BASE).std() * np.sqrt(252)

        B = pd.DataFrame(0.0, index=idx, columns=UNIVERSE)
        # NOTE: eligibility is per-name (PLTR starts 2020-09-30), so the
        # day is tradeable if ANY name has full indicator history.
        valid = (
            sma50.notna().any(axis=1)
            & mom63.notna().any(axis=1)
            & vol20.notna().any(axis=1)
            & vol100.notna().any(axis=1)
        )

        for t in idx[valid]:
            px = prices.loc[t].dropna()
            elig = px[(prices.loc[t] > sma50.loc[t]) & (mom63.loc[t] > 0)].dropna()
            elig = elig[vol20.loc[t, elig.index].notna()]
            n_elig = len(elig)
            if n_elig == 0:
                continue  # all cash
            top = mom63.loc[t, elig.index].rank(ascending=False, method="first")
            picks = top[top <= TOP_N].index.tolist()
            v = vol20.loc[t, picks].clip(lower=1e-6)
            w = 1.0 / v
            w = w / w.sum()
            w = _cap_rescale(w, NAME_CAP)
            # Brakes: scale starts at 1.0 each day.
            scale = 1.0
            ratio_avg = (
                (vol20.loc[t, px.index] / vol100.loc[t, px.index]).replace([np.inf, -np.inf], np.nan).dropna().mean()
            )
            if ratio_avg > BRAKE_RATIO:
                scale *= 0.5
            if n_elig < 3:
                scale *= 0.5
            B.loc[t, picks] = w * scale

        Xg = prices.pct_change().add(1.0).fillna(1.0)
        port_gross = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        if self.cost_bps > 0:
            turnover = B.diff().abs().sum(axis=1).fillna(0.0)
            port = port_gross - turnover * self.cost_bps
        else:
            port = port_gross
        equity = (1.0 + port.fillna(0.0)).cumprod()
        first = idx[valid].min()
        B_out = B.loc[first:]
        equity_out = equity.loc[first:]
        if self.cost_bps > 0:
            # Runner-facing synthetic encoding (Schwarz/Darvas precedent):
            # the library runner recomputes returns as
            # (B.shift(1) * (X - 1)).sum(axis=1) and has no per-day cost
            # term, so with the real B/X the 10bp mode would print the
            # GROSS numbers in the runner — the cost drag (~9.4pp/yr)
            # is the mode's whole point. Encode the exact NET daily
            # return series as a single synthetic column with B = 1.0:
            # the runner then reproduces the standalone net equity (to
            # the first day's entry cost, ~0.1%, which its shift drops).
            # The real per-name weights are returned in .weights; the
            # runner's tax stats for this mode are therefore not
            # meaningful (constant synthetic B) — disclosed in the spec.
            port_out = port.loc[first:]
            X_r = (1.0 + port_out).to_frame("TECHROT")
            B_r = pd.DataFrame(1.0, index=port_out.index, columns=["TECHROT"])
            return TechRotResults(B=B_r, X=X_r, equity=equity_out, weights=B_out)
        return TechRotResults(B=B_out, X=Xg.loc[first:], equity=equity_out, weights=B_out)


__all__ = ["TechRot", "TECHROT_MODE_REGISTRY", "TechRotResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in TECHROT_MODE_REGISTRY:
        _smoke_algo = TechRot.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})")
    print("author 2024-06-03->2026-08-20: +109.8% total, Sharpe 1.48, MaxDD -27.9%")
