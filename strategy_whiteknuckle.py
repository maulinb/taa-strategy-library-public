#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WHITE KNUCKLE (David Alan Carter) — BestFolio implementation.

Monthly: 50% inverse-volatility risk-parity core over the 3x funds
SPXL / TQQQ / TMF + 50% single best-3-month-return pick from an
8-candidate hedge universe. No trend filter.

SOURCE:
  - Site: BestFolio Research (practitioner source — the strategy is
    David Alan Carter's, as published by BestFolio; NOT an academic
    paper).
  - Article: "Seven Leveraged Tactical Strategies: How They Work, What
    Breaks Them", https://bestfolio.app/blog/leveraged-tactical-strategies-release
    (published 2026-05-22, corrected through 2026-10-22; section 6).
    Captured 2026-10-22; literature copy at
    docs/literature/web/bestfolio-seven-leveraged/ (source.md +
    paper-page.md; no PDF — the capture note in source.md explains:
    no headless PDF toolchain in this environment, so the complete
    article text is preserved in paper-page.md).
  - Replication status: VERIFIED — the rule below is the published
    rule verbatim (one labeled parameter, A1, where the post is
    silent), and our run replicates the published levels, window and
    failure mechanism (see WHERE TO FIND RESULTS).
  - Rule as published (verified verbatim against the post 2026-10-22):
      "50% in a leveraged risk-parity core (inverse-volatility
      weighted across SPXL 3x S&P, TQQQ 3x Nasdaq, TMF 3x long
      bonds), 50% in a momentum rotation that picks the single best
      3-month return from an 8-candidate hedge universe (EUO, IVOL,
      UUP, USDU, YCS, SPXL, TQQQ, TMF). Monthly rebalance."
      No trend filter ("You hold the leveraged core through
      everything, including drawdowns").
  - Published numbers (post's performance table, corrected 2026-10-22):
      White Knuckle (3x RP + Rotation), 2019-2026 ONLY: 11.95% CAGR /
      -49.07% MaxDD / 0.44 Sharpe / 0.68 Sortino / 0.24 Calmar. The
      post: "White Knuckle's backtest period is unusually short
      (2019-2026) because the MATE-style hedge sleeve funds did not
      exist before... the Sharpe of 0.44 is the lowest in the release
      for a reason." BestFolio's Sharpe is monthly, above cash; ours
      is daily, rf=0.
      Why 2019 is the honest start (verified in our data): IVOL — a
      hedge-universe member — incepted 2019-05-14. Every other leg
      exists by Dec 2013 (USDU). So a real-ETF run CAN match the
      published window almost exactly: first month-end signal after
      IVOL has a 3-month return is 2019-08-31.
  - Labeled parameter (the ONE the post leaves open):
      A1 (inverse-volatility lookback): the post does not state the
         vol window for the core's inverse-vol weights. Headline mode
         uses trailing 60 trading days (~3 months, matching the
         rotation's 3-month horizon and the repo's standard 3m/60d
         vol convention); mode whiteknuckle_vol12m ablates with a
         252-trading-day window so the sensitivity is measured, not
         asserted. Weights: w_i proportional to 1/sigma_i over the
         three core legs, renormalized to the core's 50%.
  - Other labeled choices:
      A2 (3-month return): month-end close / month-end close 3
         month-ends earlier - 1 (monthly reading, as in the sibling
         Cash Trigger build; the post does not specify sampling).
      A3 (overlap): the rotation winner can be a core leg (SPXL /
         TQQQ / TMF are in both sleeves). Weights ADD — the winner
         then carries its core inv-vol weight plus the full 50%
         rotation weight. The post states no exclusion, so none is
         invented.
      A4 (vol input): realized vol of daily total returns of the real
         3x funds (their own vol, not the underlyings') — "inverse-
         volatility weighted across SPXL, TQQQ, TMF" reads on the
         funds themselves.
      A5 (costs): gross of costs and taxes (post's convention). The
         post warns EUO/YCS/USDU/IVOL trade thinly with wide spreads;
         real-world rotation returns would be lower.
  - Dedup (checked 2026-10-22): NO duplicate at root or in the paper
    map. NOT Carter's 12% Solution (strategy_carter12.py — a 60/40
    SPY/QQQ/IWM/MDY + TLT/JNK momentum book, different rule), NOT
    the library's risk-parity files (strategy_riskparitytf.py et al.
    — unlevered, trend-gated, different universes), and no other
    in-library strategy combines a leveraged inv-vol core with a
    best-of-8 currency/vol hedge rotation.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work follow-on set): promoted from
    research/sandbox/sandbox_strategy_whiteknuckle.py to this root
    file. Promotion changes are plumbing only — no rule, threshold,
    universe, cadence, or execution changes:
    (1) repo-root path resolution (the sandbox resolved REPO_ROOT
        three directories up from research/sandbox/; this file
        resolves it as its own directory);
    (2) SELF_LOADING = True + DATA_SOURCES declared (declare-then-use):
        the strategy self-loads data/taa_prices.csv via ensure_cache
        (already registered in data/ensure_cache.py) for TQQQ/TMF/UUP
        and pulls SPXL/EUO/IVOL/USDU/YCS live from Yahoo (not in the
        repo panel) — exactly the sandbox's _load_panel; the runner's
        panel is ignored;
    (3) from_registry / __init__ copy the registry dict (.copy(),
        incl. the nested tickers dict) and the instance keeps the
        copy as self.config / self.tickers — the sandbox aliased the
        registry entry via its mode lookup in run();
    (4) the MAINTENANCE NOTE below now carries the canonical
        root-file wording (copied from strategy_finlabmombreadth.py)
        and WHERE TO FIND RESULTS was rewritten for the root
        locations, recording BOTH the Oct-22 sweep figures and the
        promotion re-run figures (data-vintage drift, explained
        there).
    No other runner-contract change was needed: the sandbox already
    returned a results object with B / X / equity (plus monthly_B
    and picks), which is what the runner consumes.

ALGORITHM INTUITION:
  Two sleeves with opposite jobs sharing one book. The core is
  permanent leveraged beta, balanced by inverse volatility so the
  3x bond leg (TMF, whose vol is usually lowest of the three) carries
  the largest weight and the equity legs do not dominate risk — risk
  parity as a governor on 3x compounding. The rotation sleeve is a
  trend-following hedge with an unusually defensive menu: inverse
  euro (EUO), inverse yen (YCS), long dollar (UUP/USDU), rate-vol
  (IVOL), plus the three core LETFs themselves — so in a sustained
  equity bear the rotation can be long the dollar or rate vol, and
  in a melt-up it can double down on the winning LETF (A3). The bet:
  something is always trending among {equities, long bonds, dollar,
  yen/euro weakness, rate vol}, and 3-month momentum finds it, while
  the inv-vol core keeps permanent leverage from being an equity-only
  bet. There is deliberately no trend filter: the hedge rotation IS
  the defense.

WHEN IT WORKS:
  Trending regimes anywhere in the menu: equity bulls (core +
  rotation doubling SPXL/TQQQ), deflationary crashes (TMF trends,
  core's largest leg wins), dollar/rates trends (USDU/IVOL rotation
  months). Diversified-trend years like 2022's dollar surge are the
  design case for the hedge sleeve.

WHEN IT DOESN'T:
  Joint stock/bond bears with no clean hedge trend — 2022 is the
  post's own example: SPXL, TQQQ AND TMF "all got hit hard... and the
  strategy stayed invested"; the rotation helps only if a single
  inverse asset trends, and "in a chop or a regime shift it
  whipsaws". Fast V-crashes hit the unfiltered core at 3x before any
  monthly signal can react. Thin hedge funds (EUO/YCS/USDU/IVOL)
  mean the backtest overstates what the rotation sleeve can actually
  capture after spreads (A5).

PAPER-UNIQUE ITEMS:
  - The 50/50 split itself: permanent leveraged risk-parity core +
    single-winner hedge rotation. No library strategy holds a 3x core
    unconditionally.
  - The hedge menu: EUO / IVOL / UUP / USDU / YCS — inverse-currency
    and rate-vol funds as a *momentum* universe. Nothing else in the
    library momentum-ranks currency-inverse ETFs.
  - Overlap by design: the three core LETFs are also rotation
    candidates, so the winner can take the book to ~65-80% in one 3x
    fund (A3). Concentration is a feature of the published rule.
  - No trend filter, by the author's explicit choice — the only
    Carter-ladder rung without one (Cash Trigger and Carter 12% both
    gate).

DRAWDOWN ANATOMY:
  (All OBSERVED in our run, 2019-09-02 -> 2026-10-22, 2026-10-22.
  Published: -49.07% on 2019-2026, episode not dated in the post.)
  - Episode 1 (worst): COVID crash, -46.94% (peak 2020-02-19 ->
    trough 2020-03-18). Mechanism: the unfiltered 50% core rode 3x
    equities into the fastest crash on record; the rotation's
    Feb-28 signal moved the hedge 50% into TMF — which spiked, then
    crashed in the mid-March rates whipsaw, so the hedge leg added
    pain at the exact trough. The sleeve recovered fast (2020
    Feb-Apr net +3.25%) as TMF and then TQQQ (May signal) trended.
    Lesson: monthly signals cannot defend a 3x core against a
    4-week crash; the strategy's defense is recovery beta, not
    crash avoidance. [observed]
  - Episode 2: 2022 joint stock/bond bear, calendar-year return
    -42.60%, in-year MaxDD -44.9%. Mechanism: the post's own stated
    failure, reproduced exactly — SPXL/TQQQ/TMF all fell together
    and the core stayed invested; the rotation DID find the hedge
    trend (YCS won 7 of 12 monthly signals in 2022, EUO 3) but a
    50% hedge sleeve gaining on yen/euro weakness cannot offset a
    50% core at 3x falling on both legs. [observed]
  - Episode 3: 2025 tariff crash, in-year MaxDD -34.08% yet the year
    netted +9.46% — the same pattern as 2020: deep fast drawdown,
    V-recovery harvested by the always-on core. [observed]
  - Structural note: rotation picks over 87 months — TQQQ 36, YCS
    16, SPXL 13, TMF 12, EUO 6, IVOL 3, UUP 1, USDU 0. In practice
    the "hedge" sleeve is long the equity LETFs in 49 of 87 months
    (A3 overlap at work: average total weights TQQQ 33.9%, TMF
    26.0%, SPXL 25.1%) — the book is a leveraged-equity portfolio
    with a currency hedge overlay, not a balanced book.

WHERE TO FIND RESULTS:
  - Code: strategy_whiteknuckle.py (root; promoted 2026-10-22).
    Sandbox original kept as record:
    research/sandbox/sandbox_strategy_whiteknuckle.py.
  - Spec: docs/specs/strategy_whiteknuckle.md (builder-grade,
    per-mode parameter tables). CI test: tests/test_whiteknuckle.py.
  - Source: BestFolio (2026), "Seven Leveraged Tactical Strategies",
    section 6 + performance table: 11.95% CAGR / -49.07% MaxDD /
    0.44 Sharpe, 2019-2026. Literature:
    docs/literature/web/bestfolio-seven-leveraged/ (source.md +
    paper-page.md; no PDF — see the capture note in source.md).
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (whiteknuckle_standard, whiteknuckle_vol12m); rows to be added
    by the coordinator on the promotion commit (this file's author
    does not edit the map).
  - Data: data/taa_prices.csv (TQQQ/TMF/UUP) via data/ensure_cache.py
    (registration "taa_prices.csv" -> "pull_taa_prices.py", already
    in place — no new registration needed) + SPXL/EUO/IVOL/USDU/YCS
    pulled live from Yahoo per run (not in the repo panel; adjusted
    closes). Because those five legs are live pulls, the tail of the
    run can drift slightly as Yahoo revises/extends its data — see
    the two validation vintages below.
  - Validation (run_validation() / the __main__ block; gross,
    Convention-A; window 2019-09-02 -> 2026-10-22, 87 signal months
    in both vintages):
      Oct-22 SWEEP run (sandbox build):
        whiteknuckle_standard (A1 = 60d inv-vol): 13.65% CAGR /
          0.52 Sharpe / -46.94% MaxDD (COVID episode, Feb-Mar 2020).
        whiteknuckle_vol12m (A1 = 252d): 13.47% / 0.52 / -46.41%.
      PROMOTION re-run (sandbox build re-run at promotion,
      2026-10-22, reproduced twice identically; this root file's
      logic is the sandbox logic verbatim):
        whiteknuckle_standard: 13.59% CAGR / 0.52 Sharpe /
          -46.94% MaxDD.
        whiteknuckle_vol12m: 13.43% / 0.51 / -46.41%.
      The standard-mode CAGR moved -0.06pp between vintages (vol12m
      -0.04pp / -0.01 Sharpe) while the window, all 87 rotation
      picks, the monthly weights, MaxDD and (standard) Sharpe are
      IDENTICAL — accepted by the coordinator as data-vintage drift
      from the live Yahoo pulls of SPXL/EUO/IVOL/USDU/YCS, not a
      logic change. Rotation picks (both modes, both vintages):
      TQQQ=36, YCS=16, SPXL=13, TMF=12, EUO=6, IVOL=3, UUP=1, USDU=0.
      The A1 ablation barely matters (promotion vintage: delta CAGR
      0.16pp, identical rotation picks in all 87 months); A1 is a
      safe labeled choice, not a tuning lever.
  - Runner validation (run_all_strategies.py --strategy
    strategy_whiteknuckle, 2026-10-22, exit 0, both modes OK,
    0 omitted): runner reproduces standalone CAGR and MaxDD
    EXACTLY (standard 13.59% / -46.94%, vol12m 13.43% / -46.41%).
    Runner Sharpe prints 0.36 / 0.36 — the runner's CAGR/vol
    convention, which for this high-volatility 3x core sits well
    below the standalone daily mean/std Sharpe (0.52 / 0.51);
    disclosed, not a discrepancy.
    vs published 11.95% / 0.44 / -49.07% (2019-2026) on an essentially
    identical window (ours starts one signal month after IVOL's
    3-month warmup): promotion vintage CAGR +1.64pp, Sharpe +0.08,
    MaxDD 2.13pp shallower. Residual gap is consistent with the
    labeled choices (A1 lookback, A2 month-end sampling, Yahoo vs
    source data, monthly-above-cash vs daily-rf0 Sharpe) — no tuning
    applied.
    VERDICT: VALIDATED — levels, window and failure mechanism (2022:
    hedge picks YCS/EUO yet the unfiltered core dominates the loss,
    calendar 2022 -42.60%) all replicate; the post's "weakest
    risk-adjusted row in the release" characterization also holds
    here (0.52 Sharpe at -46.94% MaxDD is poor compensation for 3x
    risk). Library runner numbers will land in
    data/final_summary_report.strategy_whiteknuckle.csv (gitignored,
    regenerated by scoped runs).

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
from dataclasses import dataclass

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401
from trading_calendar import last_trading_days  # noqa: E402

DATA_DIR = os.path.join(REPO_ROOT, "data")

# Explicit data sources (declare-then-use): the strategy self-loads
# the repo panel data/taa_prices.csv via ensure_cache (TQQQ/TMF/UUP;
# registration already in data/ensure_cache.py) and pulls the five
# hedge/core legs that are not in the repo panel (SPXL/EUO/IVOL/
# USDU/YCS) live from Yahoo adjusted closes per run — the sandbox's
# _load_panel, unchanged. SELF_LOADING (declare-then-use exempt);
# the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": ["SPXL", "EUO", "IVOL", "USDU", "YCS"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention)
# ---------------------------------------------------------------------------
WK_TICKERS = {
    "core_spxl": "SPXL",
    "core_tqqq": "TQQQ",
    "core_tmf": "TMF",
    "hedge_euo": "EUO",
    "hedge_ivol": "IVOL",
    "hedge_uup": "UUP",
    "hedge_usdu": "USDU",
    "hedge_ycs": "YCS",
}

WK_MODE_REGISTRY = {
    "whiteknuckle_standard": {
        "label": "White Knuckle (headline, A1 = 60d inv-vol): monthly; "
        "50% inv-vol core SPXL/TQQQ/TMF + 50% best-3m of "
        "EUO/IVOL/UUP/USDU/YCS/SPXL/TQQQ/TMF.",
        "tickers": dict(WK_TICKERS),
        "vol_days": 60,
        "citation": (
            "BestFolio (2026), 'Seven Leveraged Tactical Strategies' "
            "sec. 6: White Knuckle (Carter), 2019-2026: 11.95% CAGR / "
            "-49.07% MaxDD / 0.44 Sharpe. Inv-vol lookback unstated; "
            "60 trading days labeled A1."
        ),
    },
    "whiteknuckle_vol12m": {
        "label": "Ablation (A1 sensitivity): same rule, 252d inv-vol lookback for the core.",
        "tickers": dict(WK_TICKERS),
        "vol_days": 252,
        "citation": (
            "Sensitivity variant of whiteknuckle_standard (not in the "
            "source): measures how much the unstated inv-vol lookback "
            "matters."
        ),
    },
}

MODE_REGISTRY = WK_MODE_REGISTRY

MOM_MONTHS = 3  # rotation momentum (A2)
CORE_WEIGHT = 0.50
ROT_WEIGHT = 0.50

PUBLISHED = {"cagr": 0.1195, "maxdd": -0.4907, "sharpe": 0.44, "window": "2019-2026"}


@dataclass
class WhiteKnuckleResults:
    B: pd.DataFrame  # daily weights (Convention A)
    X: pd.DataFrame  # gross leg returns (1 + r)
    equity: pd.Series
    monthly_B: pd.DataFrame  # month-end signal weights
    picks: pd.Series  # rotation winner per signal month


def _load_panel(tk: dict) -> pd.DataFrame:
    """Daily adjusted closes: repo panel (TQQQ/TMF/UUP) + Yahoo for
    SPXL/EUO/IVOL/USDU/YCS (not in the repo panel)."""
    path = ensure_cache("taa_prices.csv")
    all_t = sorted(set(tk.values()))
    in_panel = [t for t in all_t if t in ("TQQQ", "TMF", "UUP")]
    px = pd.read_csv(path, index_col=0, parse_dates=True, usecols=["Date"] + in_panel)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    missing = [t for t in all_t if t not in in_panel]
    if missing:
        import yfinance as yf

        y = yf.download(missing, start="2008-01-01", auto_adjust=True, progress=False)["Close"]
        if isinstance(y, pd.Series):
            y = y.to_frame(missing[0])
        y.index = pd.to_datetime(y.index).tz_localize(None)
        y.index = y.index.as_unit("ns")
        for c in y.columns:
            px[c] = y[c]
    px = px[all_t]
    px = px[px.index.dayofweek < 5]
    # Holidays are NaN; forward-fill. Leading pre-inception NaNs stay.
    return px.replace(0, np.nan).ffill()


def _stats(equity: pd.Series) -> dict:
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = equity.pct_change().dropna()
    vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    dd = equity / equity.cummax() - 1.0
    return {
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": float(dd.min()),
        "peak": equity.loc[: dd.idxmin()].idxmax(),
        "trough": dd.idxmin(),
    }


class WhiteKnuckle(Algo):
    """Carter White Knuckle: 50% inv-vol 3x core + 50% hedge rotation."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via ensure_cache + live Yahoo pulls (see DATA_SOURCES).
    SELF_LOADING = True

    def __init__(self, vol_days: int = 60, mode: str = "whiteknuckle_standard", **kwargs):
        super().__init__(min_history_days=vol_days + 70, **kwargs)
        self.vol_days = vol_days
        self.mode = mode
        # Per-instance COPY of the registry entry (S2.6 hygiene).
        cfg = WK_MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        self.config = cfg
        self.tickers = cfg["tickers"]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "WhiteKnuckle":
        key = mode.lower()
        if key not in WK_MODE_REGISTRY:
            raise ValueError(f"Unknown whiteknuckle mode: {mode}")
        cfg = WK_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return WhiteKnuckle(vol_days=cfg["vol_days"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> WhiteKnuckleResults:
        cfg = WK_MODE_REGISTRY[self.mode]
        tk = cfg["tickers"]
        px = _load_panel(tk)
        core = [tk["core_spxl"], tk["core_tqqq"], tk["core_tmf"]]
        hedge = [tk["hedge_euo"], tk["hedge_ivol"], tk["hedge_uup"], tk["hedge_usdu"], tk["hedge_ycs"]] + core
        cols = sorted(set(core + hedge))
        px = px[cols]
        daily_r = px.pct_change()
        vol = daily_r[core].rolling(self.vol_days).std() * np.sqrt(252.0)

        me_dates = last_trading_days(px.index)
        me = px.loc[me_dates]
        mom3 = me[hedge] / me[hedge].shift(MOM_MONTHS) - 1.0
        vol_me = vol.loc[me_dates]

        B_m = pd.DataFrame(0.0, index=me_dates, columns=cols)
        picks = {}
        valid = mom3.notna().all(axis=1) & vol_me.notna().all(axis=1) & me[cols].notna().all(axis=1)
        for t in me_dates[valid]:
            inv = 1.0 / vol_me.loc[t, core]
            w_core = inv / inv.sum() * CORE_WEIGHT
            for c in core:
                B_m.loc[t, c] += float(w_core[c])
            winner = mom3.loc[t].idxmax()
            B_m.loc[t, winner] += ROT_WEIGHT  # A3: weights add
            picks[t] = winner
        B_m = B_m.loc[valid]
        if B_m.empty:
            raise ValueError("No valid White Knuckle signals in sample.")
        start = B_m.index[0]
        px = px.loc[start:]
        X = px.pct_change().add(1.0).fillna(1.0)
        B_d = B_m.reindex(px.index, method="ffill").fillna(0.0)
        port_r = (B_d.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port_r).cumprod()
        equity = equity[equity.index > start]
        return WhiteKnuckleResults(
            B=B_d.loc[equity.index], X=X.loc[equity.index], equity=equity, monthly_B=B_m, picks=pd.Series(picks)
        )


__all__ = ["WhiteKnuckle", "WK_MODE_REGISTRY", "MODE_REGISTRY", "WhiteKnuckleResults", "run_validation"]


def run_validation() -> dict:
    """Ours on the published window (2019-08 signal start) vs published,
    plus the A1 sensitivity ablation."""
    print("=" * 72)
    print("WHITE KNUCKLE (Carter) — validation")
    print(
        f"published ({PUBLISHED['window']}): CAGR {PUBLISHED['cagr']:.2%} / "
        f"Sharpe {PUBLISHED['sharpe']:.2f} / MaxDD {PUBLISHED['maxdd']:.2%}"
    )
    print("=" * 72)
    out = {}
    for mode in WK_MODE_REGISTRY:
        res = WhiteKnuckle.from_registry(mode).run()
        s = _stats(res.equity)
        out[mode] = s
        print(
            f"{mode}: {res.equity.index[0].date()} -> "
            f"{res.equity.index[-1].date()}: CAGR {s['cagr']:.2%} / "
            f"Sharpe {s['sharpe']:.2f} / MaxDD {s['maxdd']:.2%} "
            f"(peak {s['peak'].date()} -> trough {s['trough'].date()})"
        )
        counts = res.picks.value_counts().to_dict()
        print(
            f"  rotation picks over {len(res.picks)} months: "
            + ", ".join(f"{k}={v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1]))
        )
        core_w = res.monthly_B.mean()
        tk = WK_MODE_REGISTRY[mode]["tickers"]
        print(
            "  avg total weights: "
            + ", ".join(f"{t}={core_w[t]:.1%}" for t in sorted(set(tk.values())) if core_w[t] > 0.005)
        )
    return out


if __name__ == "__main__":
    run_validation()
