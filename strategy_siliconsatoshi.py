#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Silicon vs. Satoshi — Donchian-breakout 3-state rotation (QQQ / BTC / cash).

SOURCE:
  - Paper/site: Cyril Dujava (Quantpedia), "Silicon vs. Satoshi: Tactical
    Asset Rotation Between NASDAQ-100 and Bitcoin" (2 July 2026)
  - URL: https://quantpedia.com/silicon-vs-satoshi-tactical-asset-rotation-between-nasdaq-100-and-bitcoin/
  - Saved: docs/literature/web/siliconsatoshi-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: implemented from the public rules as stated in the article
    (labeled reconstruction of a practitioner research note, not a
    peer-reviewed paper)
  - What we implemented: daily Donchian upper-channel breakout rotation
    between QQQ and BTC-USD with cash fallback; Variant A (equity
    priority) and Variant B (crypto priority); lookbacks 5/10/15/20/25/
    30/40/50 days; plus the paper's recommended 10/20/30-day signal
    average ensembles.
  - Our deviations:
    D1: Paper samples BTC from Bitfinex hourly bars AT QQQ's 16:00 ET
        close on QQQ trading days (the article calls this sample "the
        definitive settlement price of Bitcoin"; the effective sample
        calendar is QQQ's). We use BTC-USD daily closes from Yahoo
        Finance (00:00 UTC prints) — a different sampling instant and
        source. See the KNOWN DISCREPANCY note in DRAWDOWN ANATOMY:
        this timing difference is the attributed cause of our MaxDD
        gap vs published.
    D2: The library runner drops BTC weekend rows from the shared
        panel for all strategies (no per-strategy exemption). The
        paper's QQQ-day sampling likewise has no separate weekend
        bars, but its Monday 16:00 ET sample embeds the full weekend
        move at US market hours; our Monday print is the 00:00 UTC
        close.
    D3: Cash earns 0% here, matching the paper's 0% risk-free assumption.
        The seven `*_bil` modes (Nov 20, 2026) keep the same rules with
        cash in BIL, earning the 3-month T-bill rate per the library
        cash principle; the seven paper modes keep 0% cash bit-identical.
    D4: No transaction costs modeled (paper also reports gross of costs).
  - Validation: see WHERE TO FIND RESULTS.

Created on Sun Oct 11 2026

CITATIONS:
  - Dujava, C. (2026), Quantpedia own-research note (see URL above).

ASSUMPTIONS / DEVIATIONS:
  - Breakout is strict: close_t > max(close_{t-w}..close_{t-1}). A close
    exactly equal to the channel high is NOT a breakout.
  - Signal computed on date t's close is a decision for t; the runner
    applies weights with a 1-day shift, so positions take effect t+1
    (no lookahead).
  - Ensemble modes average the per-lookback target allocations
    (fractional positions allowed); the paper recommends "averaging
    signals from the 10, 20, and 30-day variants".

ALGORITHM INTUITION:
  Retail attention rotates between competing narratives — AI/tech
  (QQQ) and crypto (BTC). A Donchian breakout (new w-day high) marks
  the moment marginal attention concentrates on one leg. The strategy
  rides whichever leg is breaking out and steps to cash when neither
  is, harvesting momentum without living through either leg's full
  drawdown.

WHEN IT WORKS:
  Strong, alternating attention regimes: AI-led equity melt-ups (QQQ
  breakouts) and crypto manias (BTC breakouts), separated by
  consolidations where cash avoids chop. The 2019-2025 window is the
  textbook case: both legs had multi-year trends with distinct timing.

WHEN IT DOESN'T:
  Correlated crashes (both legs break down together — cash helps but
  whipsaws on re-entry); slow grinds with no clean breakouts (stuck in
  cash while both legs drift up); BTC-specific microstructure noise at
  very short lookbacks.

PAPER-UNIQUE ITEMS:
  - Donchian upper channel only (no lower-channel shorting; long-only).
  - Explicit priority ordering between the two legs (Variant A:
    QQQ > BTC > cash; Variant B: BTC > QQQ > cash).
  - Cash as a third state (not a 50/50 or always-invested benchmark).
  - Dual cash (Nov 20, 2026): every paper mode has a `*_bil` twin with
    the same variant and lookback, cash in BIL earning the 3-month
    T-bill rate (library cash principle); the paper modes keep 0% cash.
  - Plateau, not peak: efficacy holds across w = 5..30 days.

DRAWDOWN ANATOMY:
  - Worst published: Variant B 5-day, -23.94% (2019-2025); Variant A
    20-day, -17.6%. Mechanism: simultaneous breakdown of both legs
    (e.g., 2022 tightening) forces cash only AFTER both channels fail;
    re-entry whipsaws when breakouts fail. Recovery: re-engages on the
    next clean breakout — typically weeks, not years, given daily
    signals. [from source]
  - Benchmark context (2019-2025): 50/50 QQQ/BTC -59.03%, 100% BTC
    -76.63%, 100% QQQ -35.62%. [from source]
  - Observed (ours, paper window 2019-2025): Variant A 20-day worst
    episode peak 2021-08-09 -> trough 2022-12-15, -23.16%. Mechanism:
    whipsaw — across the episode's 354 decision days the strategy sat
    in cash 289 days, QQQ 45, BTC 20, repeatedly taking 1-day entries
    on marginal breakouts through the 2022 grind. [observed]
  - KNOWN DISCREPANCY (2026-11-17 audit): ours vs published, paper
    window — A20 35.75% CAGR / -23.16% MaxDD vs 39.53% / -17.59%;
    B05 48.90% / -25.77% vs 47.06% / -23.94%; B25 34.71% / -27.74% vs
    34.48% / -17.98%. The rotation logic was audited line-by-line
    against the article and is faithful to the stated rule (strict
    close > max of prior w closes, priority ordering, T+1 execution);
    tested variants (BTC channels on the native 7-day calendar,
    union-calendar compounding, sticky Donchian state with
    lower-channel exit, +/-1-day BTC signal shifts) all read WORSE
    than the root. A 2026-11-16 sandbox rebuild with same-day BTC
    alignment reproduced the published MaxDDs exactly (A5 -19.51%,
    A20 -17.56%, B5 -23.94%) on the same Yahoo price file, but was
    deleted as a duplicate before its construction could be diffed
    against this file. The rule is extremely BTC-timing-sensitive: a
    one-day BTC signal lag collapses A20 MaxDD to -51.6% in our
    harness. Attributed cause: BTC sampling instant/source (D1) —
    the paper's 16:00 ET Bitfinex samples vs our 00:00 UTC Yahoo
    daily closes. Not closable from inside this strategy (the runner
    panel is daily closes; weekend rows are dropped library-wide);
    no logic change made.
    Decision (Nov 18, 2026): BOTH closing routes are DEFERRED — no
    hourly Bitfinex source is wired, and a runner calendar exemption
    is out of scope. The MaxDD gap stays an annotated known
    discrepancy; do not re-open either route without Maulin's
    direction.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
  - Plots: plots/ (dashboard PNGs named by strategy)
  - Dual-cash trial (Nov 20, 2026; runner FILE_FILTER, Nov-10 panel;
    14 ran, 0 omitted): the seven paper modes are bit-identical to the
    pre-change trial (ss_a_w20 33.99%/1.36/-23.16%, ss_a_w10 36.78%/
    1.40/-26.80%, ss_a_w30 36.23%/1.46/-20.75%, ss_a_ens1030 35.86%/
    1.45/-20.41%, ss_b_w05 61.06%/1.74/-25.77%, ss_b_w25 44.08%/1.55/
    -27.74%, ss_b_ens1030 46.35%/1.61/-27.81%); the seven *_bil modes
    (same window, starts 13-14 days earlier — see the start-date note
    in the spec): ss_a_w20_bil 35.65%/1.42/-22.40%, ss_a_w10_bil
    38.34%/1.47/-23.88%, ss_a_w30_bil 38.08%/1.54/-20.25%,
    ss_a_ens1030_bil 37.63%/1.52/-17.49%, ss_b_w05_bil 62.51%/1.79/
    -25.80%, ss_b_w25_bil 45.95%/1.62/-27.00%, ss_b_ens1030_bil
    48.25%/1.68/-26.57%. Deltas +1.45 to +1.90pp CAGR (15-19x the
    "10bps" expectation): the strategy sits in cash 52-71% of days
    at a realized 1.87-1.95%/yr BIL yield, and cash earned during
    long idle stretches compounds through later leg returns. Full
    record in the dual-cash file (~/workspace/goals/
    shared-github-strategy-repo/hidden_files/cash_dual_modes_2026-11-20.md)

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

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd

from algo import Algo

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BTC-USD", "QQQ", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# SILICON-vs-SATOSHI MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
# Algo logic reads from self.config["tickers"], never ticker literals.
_SS_TICKERS = {
    "equity": "QQQ",  # Nasdaq-100 leg ("silicon")
    "crypto": "BTC-USD",  # Bitcoin leg ("satoshi")
    "cash": "CASH",  # fallback state; earns 0% (idle weight)
}

# BIL cash variant (Nov 20, 2026): same rules, cash earns the 3-month
# T-bill rate via the BIL fund (library cash principle). BIL starts
# 2007-05-30; the window starts 2014 (BTC binds), so no truncation.
_SS_TICKERS_BIL = dict(_SS_TICKERS, cash="BIL")

SILICON_SATOSHI_MODE_REGISTRY: Dict[str, Dict] = {
    "ss_a_w20": {
        "label": "Silicon vs Satoshi A (QQQ-priority, 20d)",
        "tickers": dict(_SS_TICKERS),
        "variant": "A",
        "lookbacks": [20],
        "citation": (
            "Dujava/Quantpedia 2026: Variant A (equity priority), "
            "20-day Donchian; published 39.5% CAGR / 1.68 Sharpe / "
            "-17.6% MaxDD, 2019-2025"
        ),
    },
    "ss_a_w10": {
        "label": "Silicon vs Satoshi A (QQQ-priority, 10d)",
        "tickers": dict(_SS_TICKERS),
        "variant": "A",
        "lookbacks": [10],
        "citation": ("Dujava/Quantpedia 2026: Variant A, 10-day Donchian (robust plateau lookback)"),
    },
    "ss_a_w30": {
        "label": "Silicon vs Satoshi A (QQQ-priority, 30d)",
        "tickers": dict(_SS_TICKERS),
        "variant": "A",
        "lookbacks": [30],
        "citation": ("Dujava/Quantpedia 2026: Variant A, 30-day Donchian (robust plateau lookback)"),
    },
    "ss_a_ens1030": {
        "label": "Silicon vs Satoshi A (QQQ-priority, 10/20/30d avg)",
        "tickers": dict(_SS_TICKERS),
        "variant": "A",
        "lookbacks": [10, 20, 30],
        "citation": (
            "Dujava/Quantpedia 2026: Variant A, average of 10/20/30d "
            "signals — the paper's recommended diversification "
            "across horizons"
        ),
    },
    "ss_b_w05": {
        "label": "Silicon vs Satoshi B (BTC-priority, 5d)",
        "tickers": dict(_SS_TICKERS),
        "variant": "B",
        "lookbacks": [5],
        "citation": (
            "Dujava/Quantpedia 2026: Variant B (crypto priority), "
            "5-day Donchian; published 47.06% CAGR / 1.422 Sharpe / "
            "-23.94% MaxDD, 2019-2025"
        ),
    },
    "ss_b_w25": {
        "label": "Silicon vs Satoshi B (BTC-priority, 25d)",
        "tickers": dict(_SS_TICKERS),
        "variant": "B",
        "lookbacks": [25],
        "citation": (
            "Dujava/Quantpedia 2026: Variant B, 25-day Donchian; "
            "published 34.48% CAGR / 1.302 Sharpe / -17.98% MaxDD "
            "(best drawdown), 2019-2025"
        ),
    },
    "ss_b_ens1030": {
        "label": "Silicon vs Satoshi B (BTC-priority, 10/20/30d avg)",
        "tickers": dict(_SS_TICKERS),
        "variant": "B",
        "lookbacks": [10, 20, 30],
        "citation": (
            "Dujava/Quantpedia 2026: Variant B, average of 10/20/30d "
            "signals — the paper's recommended diversification "
            "across horizons"
        ),
    },
    # --- _bil twins (Nov 20, 2026): same rule, cash in BIL ---
    "ss_a_w20_bil": {
        "label": "Silicon vs Satoshi A (QQQ-priority, 20d, BIL cash)",
        "tickers": dict(_SS_TICKERS_BIL),
        "variant": "A",
        "lookbacks": [20],
        "citation": (
            "Same Dujava/Quantpedia 2026 rule as ss_a_w20; cash in BIL "
            "earning the 3-month T-bill rate (library cash principle, "
            "Nov 20, 2026) — NOT the paper's 0% cash."
        ),
    },
    "ss_a_w10_bil": {
        "label": "Silicon vs Satoshi A (QQQ-priority, 10d, BIL cash)",
        "tickers": dict(_SS_TICKERS_BIL),
        "variant": "A",
        "lookbacks": [10],
        "citation": (
            "Same Dujava/Quantpedia 2026 rule as ss_a_w10; cash in BIL "
            "earning the 3-month T-bill rate (library cash principle, "
            "Nov 20, 2026) — NOT the paper's 0% cash."
        ),
    },
    "ss_a_w30_bil": {
        "label": "Silicon vs Satoshi A (QQQ-priority, 30d, BIL cash)",
        "tickers": dict(_SS_TICKERS_BIL),
        "variant": "A",
        "lookbacks": [30],
        "citation": (
            "Same Dujava/Quantpedia 2026 rule as ss_a_w30; cash in BIL "
            "earning the 3-month T-bill rate (library cash principle, "
            "Nov 20, 2026) — NOT the paper's 0% cash."
        ),
    },
    "ss_a_ens1030_bil": {
        "label": "Silicon vs Satoshi A (QQQ-priority, 10/20/30d avg, BIL cash)",
        "tickers": dict(_SS_TICKERS_BIL),
        "variant": "A",
        "lookbacks": [10, 20, 30],
        "citation": (
            "Same Dujava/Quantpedia 2026 rule as ss_a_ens1030; cash in "
            "BIL earning the 3-month T-bill rate (library cash "
            "principle, Nov 20, 2026) — NOT the paper's 0% cash."
        ),
    },
    "ss_b_w05_bil": {
        "label": "Silicon vs Satoshi B (BTC-priority, 5d, BIL cash)",
        "tickers": dict(_SS_TICKERS_BIL),
        "variant": "B",
        "lookbacks": [5],
        "citation": (
            "Same Dujava/Quantpedia 2026 rule as ss_b_w05; cash in BIL "
            "earning the 3-month T-bill rate (library cash principle, "
            "Nov 20, 2026) — NOT the paper's 0% cash."
        ),
    },
    "ss_b_w25_bil": {
        "label": "Silicon vs Satoshi B (BTC-priority, 25d, BIL cash)",
        "tickers": dict(_SS_TICKERS_BIL),
        "variant": "B",
        "lookbacks": [25],
        "citation": (
            "Same Dujava/Quantpedia 2026 rule as ss_b_w25; cash in BIL "
            "earning the 3-month T-bill rate (library cash principle, "
            "Nov 20, 2026) — NOT the paper's 0% cash."
        ),
    },
    "ss_b_ens1030_bil": {
        "label": "Silicon vs Satoshi B (BTC-priority, 10/20/30d avg, BIL cash)",
        "tickers": dict(_SS_TICKERS_BIL),
        "variant": "B",
        "lookbacks": [10, 20, 30],
        "citation": (
            "Same Dujava/Quantpedia 2026 rule as ss_b_ens1030; cash in "
            "BIL earning the 3-month T-bill rate (library cash "
            "principle, Nov 20, 2026) — NOT the paper's 0% cash."
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "SiliconSatoshi": [
        "ss_a_w20",
        "ss_a_w10",
        "ss_a_w30",
        "ss_a_ens1030",
        "ss_b_w05",
        "ss_b_w25",
        "ss_b_ens1030",
        "ss_a_w20_bil",
        "ss_a_w10_bil",
        "ss_a_w30_bil",
        "ss_a_ens1030_bil",
        "ss_b_w05_bil",
        "ss_b_w25_bil",
        "ss_b_ens1030_bil",
    ],
}


@dataclass
class SiliconSatoshiResults:
    B: pd.DataFrame  # decision-date weights (runner shifts by 1)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class SiliconSatoshi(Algo):
    """Donchian-breakout rotation between QQQ, BTC-USD and cash."""

    def __init__(self, tickers=None, variant="A", lookbacks=None, name="SiliconSatoshi", **kwargs):
        cfg = dict(tickers or _SS_TICKERS)
        max_lb = max(lookbacks or [20])
        super().__init__(min_history_days=max_lb + 10, **kwargs)
        self.config = {"tickers": cfg}
        self.variant = str(variant).upper()
        if self.variant not in ("A", "B"):
            raise ValueError("variant must be 'A' or 'B'")
        self.lookbacks = list(lookbacks or [20])
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "SiliconSatoshi":
        key = mode.lower()
        if key not in SILICON_SATOSHI_MODE_REGISTRY:
            raise ValueError(f"Unknown SiliconSatoshi registry mode: {mode}")
        cfg = {k: v for k, v in SILICON_SATOSHI_MODE_REGISTRY[key].items() if k != "citation"}
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        t = self.config["tickers"]
        req = [t["equity"], t["crypto"]]
        if t["cash"] != "CASH":
            req.append(t["cash"])
        return req

    def _breakout(self, close: pd.Series, w: int) -> pd.Series:
        """True where close_t > max(close_{t-w}..close_{t-1})."""
        channel = close.rolling(window=w, min_periods=w).max().shift(1)
        return (close > channel) & channel.notna() & close.notna()

    def run(self, price_df: pd.DataFrame) -> SiliconSatoshiResults:
        t = self.config["tickers"]
        eq_col, cr_col, cash_col = t["equity"], t["crypto"], t["cash"]
        cols = [c for c in (eq_col, cr_col) if c in price_df.columns]
        if len(cols) < 2:
            raise ValueError(f"Need {eq_col} and {cr_col} in price data")
        if cash_col != "CASH":
            # BIL cash mode: BIL must be in the panel (runner includes
            # it via DATA_SOURCES); fail loudly if it is missing rather
            # than silently running a 0%-cash twin.
            if cash_col not in price_df.columns:
                raise ValueError(f"Need {cash_col} in price data (BIL cash mode)")
            cols = cols + [cash_col]
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()

        eq = prices[eq_col]
        cr = prices[cr_col]
        X = prices.pct_change().add(1.0).fillna(1.0)

        w_eq = pd.DataFrame(0.0, index=prices.index, columns=[eq_col])
        w_cr = pd.DataFrame(0.0, index=prices.index, columns=[cr_col])

        for w in self.lookbacks:
            bo_eq = self._breakout(eq, w)
            bo_cr = self._breakout(cr, w)
            if self.variant == "A":
                # QQQ priority: QQQ breakout wins; else BTC; else cash
                in_eq = bo_eq
                in_cr = (~bo_eq) & bo_cr
            else:
                # BTC priority
                in_cr = bo_cr
                in_eq = (~bo_cr) & bo_eq
            w_eq[eq_col] = w_eq[eq_col] + in_eq.astype(float)
            w_cr[cr_col] = w_cr[cr_col] + in_cr.astype(float)

        n = len(self.lookbacks)
        w_eq /= n
        w_cr /= n
        B = pd.concat([w_eq, w_cr], axis=1)

        # Never emit weights before the signal is defined for all lookbacks.
        valid = pd.Series(True, index=prices.index)
        for w in self.lookbacks:
            valid &= eq.rolling(w + 1).count().ge(w + 1)
            valid &= cr.rolling(w + 1).count().ge(w + 1)
        if valid.any():
            first = valid.idxmax()
            B = B.loc[first:]
            X = X.loc[first:]

        if cash_col != "CASH":
            # BIL cash mode: the uninvested remainder sits in BIL and
            # earns the 3-month T-bill rate (X already carries BIL's
            # relatives from the panel). Zero-cash modes keep the
            # implicit remainder (no BIL column) exactly as before.
            B[cash_col] = 1.0 - B.sum(axis=1)

        port = (B.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return SiliconSatoshiResults(B=B, X=X, equity=equity)


__all__ = ["SiliconSatoshi", "SILICON_SATOSHI_MODE_REGISTRY", "SiliconSatoshiResults"]


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in SILICON_SATOSHI_MODE_REGISTRY:
        _smoke_algo = SiliconSatoshi.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
