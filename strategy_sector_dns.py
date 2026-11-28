#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: DNS Research, "Sector Rotation and Momentum Trading:
    Capturing Leading Industries" (Sep 2026)
  - URL: https://digitalninjasystems.wpcomstaging.com/2026/09/13/sector-rotation-and-momentum-trading-capturing-leading-industries/
  - Status: specified; macro overlay rules not specified -> core only
    (labeled omission, we do NOT invent macro rules)
  - What we implemented: 11 XL* sectors; composite RS score = 40% 3-mo +
    30% 6-mo + 20% 1-mo + 10% 12-mo total returns; 50/200-day MA trend
    overlay; hold top 3 (or top 4); failing slots -> BIL; monthly
  - Our deviations: "hold top 3-4" implemented as two modes; the 50/200d MA
    overlay read as an absolute trend filter (see PAPER-UNIQUE ITEMS);
    XLC/XLRE excluded before inception
  - Validation: headline is +3-5%/yr OVER the S&P 500 (1990-2023) — ours is
    2008-2026 (BIL inception constrains start); our CAGR vs SPY over the
    same window recorded below honestly
  - Forensic replication (Oct 2026): spec verified line-by-line against the
    Sep 2026 article (primary source fetched and read in full). Composite
    40/30/20/10 weights verbatim; monthly rebalance verbatim; macro overlay
    (curve/PMI/credit) has no tradable rules in the article — omitted by
    design, not reconstructed. Six implementation readings tested
    (absolute vs RS-ratio composite; golden-cross vs price-above-both MA
    filter; filter-vs-multiplier overlay; no overlay): THIS file's reading
    performs best and still trails SPY (-0.82%/yr top4, 2007-2026).
    1990-2023 extension (French 48->11 GICS monthly proxy for 1990-98,
    FRED DTB3 T-bill cash pre-2007, validated vs BIL at corr 0.95):
    top4 -1.91%/yr vs SPX; 1990-2007 subperiod -4.95%/yr (dot-com: held
    tech through the crash on the slow MA overlay). The May 2026 DNS
    article is a different weekly framework with no competing +3-5%
    claim — no spec-identity error; survey attribution correct.
    Caveat: the paper's 1990 backtest methodology is undisclosed — 9 of
    11 XL* ETFs start Dec 1998 (XLC 2018, XLRE 2015), and only 10 GICS
    sectors existed before Sep 2016.

DNS Research — Sector Rotation and Momentum Trading scorecard (Sep 2026)
=========================================================================
Rule (survey entry #31):
  - 11 sectors; composite score = 40% 3-mo + 30% 6-mo + 20% 1-mo + 10%
    12-mo relative strength + 50/200-day MA overlay.
  - Hold top 3-4; monthly; macro overlay (yield curve, PMI, credit).

Lineage: Faber-2010 with blended lookbacks (per the survey's
reparameterization map).

The macro overlay (yield curve, PMI, credit) is NOT implemented: the
survey gives no tradable rules for it, and we do not invent macro rules.
Core RS + MA only, labeled omission.

Modes:
  dns_top3  - hold top 3 by composite score behind the MA overlay
  dns_top4  - hold top 4 by composite score behind the MA overlay

ALGORITHM INTUITION:
  Bets that blending several momentum horizons (heavy on 3m, light on 12m)
  ranks sector leadership more stably than any single lookback, and that a
  50/200-day moving-average overlay keeps the portfolio out of sectors in
  structural decline even when their multi-month score still looks okay.
  It is Faber's top-N rotation with a smoother ranking signal and a
  slower, moving-average-based exit instead of a single absolute-momentum
  gate.

WHEN IT WORKS:
  Sustained leadership regimes where the same 3-4 sectors lead for many
  months (2023-24 tech-led market): the blended score is stable, turnover
  is low, and the MA overlay stays quiet. Also in sector-specific bear
  markets where the overlay cuts losers the score hasn't caught yet.
  Validated: ours printed below (full window 2008-2026).

WHEN IT DOESN'T:
  Correlated crashes (Mar 2020): the score still ranked the "least-bad"
  sectors highly and the MA overlay flipped only after the damage, so the
  portfolio held equities through the fall. Also sharp V-recoveries where
  the 200d overlay keeps the portfolio in cash while leaders rebound above
  it — slow to re-risk.

PAPER-UNIQUE ITEMS:
  - Composite = 0.40*R3 + 0.30*R6 + 0.20*R1 + 0.10*R12 on month-end total
    returns ending AT the signal month-end (no skip-month; the source does
    not mention skipping).
  - "50/200-day MA overlay" read as an absolute trend filter: a sector is
    eligible only if close > 200d SMA AND 50d SMA > 200d SMA (golden-cross
    alignment). Failing slots go to BIL. Documented interpretation.
  - "Hold top 3-4" -> two modes (dns_top3, dns_top4).
  - Macro overlay (curve/PMI/credit): rules unspecified in the survey;
    OMITTED by design, not reconstructed. Replication status: core
    specified; macro overlay not implementable from the survey.
  - Cash = BIL. Sector eligible only with >=200 trading days of history.

DRAWDOWN ANATOMY:
  - Episode: Mar 2020 (inferred from strategy type): at the Feb month-end
    the composite still ranked equity sectors at the top (12m scores near
    highs) and the MA overlay was still bullish, so the portfolio held 3-4
    sectors through the crash; the overlay flipped at the Mar month-end,
    moving failed slots to BIL after the drawdown.
    Cause: blended multi-horizon scores and 200d MAs are slow by design.
    Mechanism: heavy 3m weight reacts within a quarter, but the MA overlay
    — the actual exit — needs a sustained break.
    Lesson: this is a leadership-capture strategy, not a timing strategy;
    expect full drawdown participation in fast crashes.
  - Episode: 2022 (inferred): the MA overlay did its job — most sectors
    broke their 200d MAs and slots went to BIL — but whipsawed in H2 as
    sectors crossed back above/below, generating turnover while the market
    ground lower.
    Lesson: MA overlays whipsaw in choppy bears; the protection is real
    but expensive in turnover.

WHERE TO FIND RESULTS:
  - Paper map: ~/workspace/sector_build/map_rows_C.csv (our result vs the
    +3-5%/yr-over-SPX headline; windows stated)
  - Full library run: data/final_summary_report.csv (after merge)
  - Plots: data/plots/ (dashboard PNGs named by strategy)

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
from taa_common.loaders import read_panel_parquet, yf_closes
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "SPY",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["sector_etf_prices_11.parquet"],
    "csv": [],
}

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
PANEL_11 = os.path.join(REPO_DIR, "data", "sector_etf_prices_11.parquet")

CITATIONS = {
    "DNS": (
        "DNS Research. Sector Rotation and Momentum Trading: Capturing "
        "Leading Industries (Sep 2026). "
        "https://digitalninjasystems.wpcomstaging.com/2026/09/13/"
        "sector-rotation-and-momentum-trading-capturing-leading-industries/"
    ),
}

ASSUMPTIONS = [
    "A1: Score = 0.40*R3 + 0.30*R6 + 0.20*R1 + 0.10*R12, month-end total "
    "returns ending AT the signal month-end (no skip-month).",
    "A2: MA overlay = close > 200d SMA AND 50d SMA > 200d SMA; failing slots -> BIL (documented interpretation).",
    "A3: Macro overlay (curve/PMI/credit) OMITTED — no tradable rules given.",
    "A4: Sector eligible only with >=200 trading days of history.",
    "A5: Cash = BIL.",
]

SECTORS_11 = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY", "XLRE"]

SCORE_W = {1: 0.20, 3: 0.40, 6: 0.30, 12: 0.10}
SMA_FAST = 50
SMA_SLOW = 200
ELIG_DAYS = 200
COST_BPS = 0.0002  # 2bps on one-way turnover

MODE_REGISTRY = {
    "dns_top3": {
        "label": "DNS Research sector rotation (top 3)",
        "tickers": {
            "cash": "BIL",  # MA-overlay failures park here
        },
        "sectors": list(SECTORS_11),
        "top_n": 3,
    },
    "dns_top4": {
        "label": "DNS Research sector rotation (top 4)",
        "tickers": {
            "cash": "BIL",
        },
        "sectors": list(SECTORS_11),
        "top_n": 4,
    },
}


# ============================================================
# DATA LOADERS (in-memory; never write to shared files)
# ============================================================
def load_sector_panel():
    """Daily closes for the 11 XL* sector ETFs (cached parquet)."""
    return read_panel_parquet(PANEL_11)


def load_broad_prices(tickers):
    """Daily closes for broad tickers via yfinance (in-memory only)."""
    return yf_closes(tickers, start="1998-01-01")


# ============================================================
# DNS SECTOR ROTATION
# ============================================================
class DNSSectorRotation(Algo):
    """DNS Research sector rotation: blended-RS + 50/200d MA overlay."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="dns_top3", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        tickers = self.config["tickers"]
        self.sectors = list(self.config["sectors"])
        self.cash = tickers["cash"]
        self.top_n = int(self.config["top_n"])
        self.tickers = list(self.sectors) + [self.cash]
        self.investable = list(self.tickers)
        self.all_assets = list(self.tickers)

    @classmethod
    def from_registry(cls, mode="dns_top3", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown DNS mode: {mode}")
        cfg = {
            k: (list(v) if isinstance(v, list) else dict(v) if isinstance(v, dict) else v)
            for k, v in MODE_REGISTRY[mode].items()
            if k != "label"
        }
        return cls(mode=mode, config=cfg, **kwargs)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        cols = self.tickers
        px = prices_daily[cols].sort_index()
        sec = self.sectors
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        me_idx = px_m.index

        # Composite RS score on month-end closes (PIT-safe).
        score = pd.DataFrame(0.0, index=me_idx, columns=sec)
        for k, w in SCORE_W.items():
            rk = px_m[sec] / px_m[sec].shift(k) - 1.0
            score = score + rk * w
        score = score.where(px_m[sec].notna())

        # 50/200d MA overlay on daily closes (PIT-safe: trailing only).
        sma50 = px[sec].rolling(SMA_FAST, min_periods=SMA_FAST).mean()
        sma200 = px[sec].rolling(SMA_SLOW, min_periods=SMA_SLOW).mean()
        overlay_d = (px[sec] > sma200) & (sma50 > sma200)
        hist_cnt = px[sec].notna().rolling(ELIG_DAYS, min_periods=ELIG_DAYS).sum()
        elig_d = hist_cnt >= ELIG_DAYS
        overlay_me = overlay_d.reindex(me_idx, method="ffill")
        elig_me = elig_d.reindex(me_idx, method="ffill")

        Bm = pd.DataFrame(np.nan, index=me_idx, columns=cols)

        for me in me_idx:
            sc = score.loc[me].dropna()
            if len(sc) < self.top_n:
                continue
            if pd.isna(px_m[self.cash].loc[me]):
                continue
            ok = [s for s in sc.index if bool(elig_me.loc[me, s]) and bool(overlay_me.loc[me, s])]
            ranked = sc[sc.index.isin(ok)].sort_values(ascending=False)
            top = list(ranked.head(self.top_n).index)
            row = pd.Series(0.0, index=cols)
            n_fail = self.top_n - len(top)
            for s in top:
                row[s] = 1.0 / self.top_n
            if top:
                # Failed overlay slots (and empty slots) park in cash.
                row[self.cash] = n_fail / self.top_n
            else:
                row[self.cash] = 1.0
            Bm.loc[me] = row

        # Monthly signal at month-end t applies from the next trading day.
        combined = Bm.index.union(px.index).sort_values()
        B_d = Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)

        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # B_d[t] = target weights decided at close t (Convention A); apply
        # the one-day execution lag here for the file's own net returns
        # (the runner applies it via res.B.shift(1)).
        B_exec = B_d.shift(1).fillna(0.0)
        turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0
        port = (B_exec * (X_d - 1.0)).sum(axis=1) - turnover * COST_BPS

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.turnover_ = turnover
        res.port_rets_ = port
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Direct delegation (no strip): the eligibility filter is the
        # warmup mechanism — sectors join as their history builds.
        return self.run_daily_direct(S)


def main():
    import matplotlib

    matplotlib.use("Agg")
    from utils_plotting import compute_stats, plot_standard_dashboard

    px_sec = load_sector_panel()
    cfg0 = MODE_REGISTRY["dns_top3"]
    broad = load_broad_prices([cfg0["tickers"]["cash"], "SPY"])
    broad = broad.reindex(px_sec.index).ffill()
    px = px_sec.join(broad, how="left").sort_index()

    for mode in MODE_REGISTRY:
        algo = DNSSectorRotation.from_registry(mode)
        try:
            res = algo.run_daily_direct(px)
        except Exception as exc:
            print(f"{mode}: FAILED ({exc})")
            continue
        port = res.port_rets_.dropna()
        active = res.B.sum(axis=1) > 1e-12
        if not active.any():
            print(f"{mode}: FAILED (no active weights)")
            continue
        first = active.idxmax()
        eq = (1.0 + port).cumprod().loc[first:]
        s = compute_stats(eq)
        print(
            f"{mode:12s} {first.date()} -> {eq.index[-1].date()}  "
            f"{s['CAGR']:6.2%} / {s['Sharpe']:.2f} / {s['MaxDD']:7.2%}"
        )

        bench = (1.0 + px["SPY"].pct_change().loc[first:].fillna(0.0)).cumprod()
        plot_standard_dashboard(
            equity=eq,
            benchmark=bench,
            port_rets=port.loc[first:],
            weights=res.B.loc[first:],
            title=f"DNS Research Sector Rotation ({mode})",
        )


if __name__ == "__main__":
    main()
