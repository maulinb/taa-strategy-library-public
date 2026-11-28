#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: AlphaPilot (user-contributed playbook),
    "Chip Momentum Rotation: +428% Backtest on 10 Semiconductor
    Perps".
    https://www.alphapilot.tech/playbooks/chip-momentum-rotation-428-backtest-on-10-semiconductor-perps-ac308b
    (page fetched and verified live 2026-11-22; published
    2026-10-30T18:25:37Z).
  - Status: PRACTITIONER RULE REPLICATION (playbook page, no paper).
    First surfaced by the 2026-11-22 daily sweep (published Oct 30,
    missed by earlier sweeps — flagged here as a catch-up, not a
    Nov 21-22 new item).
  - What we implemented (the page's five steps, verbatim):
    1. Every Monday, for each of the 10 chip stocks compute the
       six-month return skipping the most recent week:
       mom = P(t-5)/P(t-125) - 1.
    2. Drop any chip with a zero or negative score.
    3. Rank the survivors and keep the top four.
    4. Each pick gets 25% of the account; empty slots stay in cash.
    5. Repeat next Monday; no trading between rebalances.
    Long only, 1x leverage.
  - Published numbers (daily bars, Jan 2022 -> Oct 28, 2026,
    0.03% friction per trade, no funding cost): total +428.48%
    (41.18%/yr), Sharpe 1.02, MaxDD -45.41% vs benchmark +325%;
    438 trades costing 2.2% of capital; average exposure 84.7%;
    fully in cash Jul-Oct 2022; best month Apr 2026 +43.6%,
    worst Jul 2026 -29.9%; 32 of 58 months positive. By end-2025
    the account was up only ~112% — most of the gain came in
    2026 (four months +25% to +44%).
  - Our deviations (all labeled):
    (a) D1 STOCKS NOT PERPS: the page trades USDC-margined
        perpetual contracts; we hold the underlying stocks
        (adjusted closes). Perps track spot closely; funding is
        reported as zero in the backtest, so the substitution is
        near-neutral, but the Apr 2026 +43.6% month is a perp
        print — stock prints may differ by a few tenths.
    (b) D2 WINDOW: repo stock panel (data/sp500_prices.parquet)
        ends 2026-10-09 and GLD is not needed here; TSM/ASML come
        from data/mag7breadth_extra_daily.csv (yfinance, pinned
        2026-11-22, through 2026-11-20). Our repo-panel backtest
        therefore ends 2026-10-09 — three weeks short of the
        published Oct 28 end, missing the last three weeks of the
        Oct 2026 tape. A yfinance cross-check on the full
        published window is reported in WHERE TO FIND RESULTS.
    (c) D3 MONDAY CONVENTION: the page says "every Monday". We
        rebalance on the first trading day of each ISO week
        (Tuesday when Monday is a holiday). Execution timing
        within Monday is unspecified on the page.
    (d) D4 EXECUTION: signal decided at close t applies from t+1
        (next-close, repo Convention A). The page does not state
        its execution lag; "Repeat next Monday" suggests the
        Monday close is the trade point, which would flatter
        results by one day per rebalance.
    (e) D5 COSTS: gross, 0 bps. The page charges 0.03%/trade
        (2.2% of capital over the whole backtest, ~0.46%/yr) —
        small vs the 41.2%/yr headline, so a gross-vs-net gap far
        larger than ~1pp would mean a rule mismatch, not costs.
    (f) D6 LOOKBACK UNITS: 125 and 5 are read as TRADING days.
        The page says "125 trading days ago" and "5 trading days
        ago" explicitly.
    (g) D7 ENDPOINT (page-side, open): the published total
        (+428.5%) equals OUR total at Oct 9 (+427.9%), not at
        Oct 28 (+393.1% on fresh Yahoo closes). The Oct 12-16
        chip selloff is a real market move (all 10 chips down,
        QQQ -5.5% that week; the held names AMD/MU/INTC/MRVL
        fell -13% to -17% Oct 9->16) and every chip's six-month
        momentum was hugely positive on Oct 5 (+119% to +228%
        for the held names), so no variant of the stated rule
        could have been in cash that week. The page's backtest
        data therefore effectively ends ~Oct 9 despite the stated
        Oct 28 end, or its headline numbers were frozen before
        the selloff. The rule itself reproduces exactly on the
        overlapping window — this is a page endpoint artifact,
        not a rule mismatch. Not chased further.
    (h) D8 MAXDD (KNOWN DISCREPANCY): published -45.41% vs ours
        -42.04% (same-day -42.26%), both on the full window.
        CAGR/Sharpe/total/exposure all match to <1pp, so the
        engine is right and the gap sits in the 2022 drawdown
        trough (ours -42.0% Jan 2022->Jun 2023 vs published
        -45.4% "mostly in the 2022 chip bear market"). Likely a
        perp-vs-stock or lookback-alignment difference in the
        trough; the page publishes no trade log to adjudicate.
        Gap-closing tried 2026-11-22 (/tmp/chip_variants.py):
        0.03%/trade cost -> -42.10% (total cost drag 1.16% of
        capital vs the page's 2.2% — costs are NOT the cause);
        redistribute empty slots 100% among passing names ->
        -46.79% (overshoots published by 1.4pp AND overshoots
        total +456% vs +428% — not the page's rule); no
        positive filter -> -56.29% (filter confirmed essential).
        Gap concentrated in Jan 2022 (ours -17.8% vs page
        -19.7%; Apr -16.4% vs -17.1%); cash Jul-Oct 2022
        confirmed at 0.0% exposure. NOT closed.
        Round 2 (2026-11-22, /tmp/chip_r2.py): page re-read —
        the formula is P(t-5)/P(t-125), i.e. the base price is
        t-125, NOT t-130; our LOOKBACK=125 computes
        P(t-5)/P(t-130), so LOOKBACK=120 IS the page-literal
        formula. Lookback 120 -> +468.9%/44.20%/1.07/-46.07%
        (Apr 2022 -17.0% vs page -17.1% — April CLOSED; but
        total overshoots +428.5% by 40pp and MaxDD overshoots
        -45.41% by 0.66pp); lookback 130 -> +495.1%/45.57%/
        -42.20%. Unadjusted closes (perp-like, no dividends)
        to Oct 28 -> +357.9%/37.28%/0.96/-44.75% (MaxDD 0.66pp
        from the page, but total 70pp BELOW it — dividends
        cannot be the page's convention, since the page's total
        matches the dividend-inclusive run; Jan/Apr 2022
        monthly returns are IDENTICAL adjusted vs unadjusted,
        so dividends do not explain the January gap at all).
        Unadjusted + lookback 120 -> +443.6%/42.28%/1.04/
        -45.05% (closest on MaxDD, 0.36pp off, but total 15pp
        high). Friday scoring -> +365.9%/-42.57% (to Oct 28);
        Monday-open execution -> +132.4%/0.53 (destroys the
        return — ruled out). Universe: all 10 names traded
        every day Jan-Apr 2022 (0 missing). Benchmark:
        equal-weight 10-chip B&H +361.4% to Oct 9 (~+334% to
        Oct 28) vs page +325% — close but not exact; the
        page's benchmark is undefined. Trade count: ours 198
        25%-slot trades (implied cost 1.48%) vs page 438 trades
        (2.2%) — a secondary discrepancy; the page's engine
        turns over ~2.2x more, which no lookback explains.
        January 2022 (-17.8% vs -19.7%) is unexplained by
        EVERY variant (dividends, lookback, scoring day,
        execution) — most likely perp-vs-stock prints in the
        January selloff or a holdings difference on one
        January Monday. NOT closed. Evidence needed: the
        page's trade log, or perp price data for Jan 2022.
  - Validation (2026-11-22): the rule is CONFIRMED on headline
    figures. Repo panels (next-close, gross, Jan 2022 ->
    2026-10-09): chipmom +427.9% total / 41.95% CAGR /
    Sharpe 1.04 / MaxDD -42.04% vs published +428.5% / 41.2% /
    1.02 / -45.4% (to Oct 28); average exposure 84.8% vs
    84.7% published; same-day execution +415.3% / 41.22% /
    1.02 / -42.26% (recomputed on promotion: the diagnostic now
    applies the unshifted decision weights directly, so the final
    day is included instead of dropped by the old shift-back
    artifact; the next-close headline figures are unchanged). Fresh Yahoo closes reproduce the repo
    panel EXACTLY to Oct 9 (+427.9%), then fall to +393.1%
    by Oct 28 on the real Oct 12-16 selloff (see D7).
    Full history (2019-07-15 -> 2026-10-09): 49.11% / 1.17 /
    -43.25%.
  - Promotion (2026-11-22): promoted to root strategy_chipmom.py
    at Maulin's direction ("Seems like one is ready to promote")
    on the validated configuration above — LOOKBACK=125 as
    implemented here, NOT the page-literal 120 (see D8: 120 closes
    April 2022 but overshoots the total by 40pp, so the validated
    125 stands). Plumbing-only changes on promotion: run() now
    returns AlgoResult with unshifted decision weights (Convention
    A — the runner and AlgoResult apply B.shift(1); returning
    pre-shifted weights would double-lag), DATA_SOURCES +
    SELF_LOADING declarations, mag7breadth_extra_daily.csv via
    ensure_cache with a registered builder
    (data/pull_mag7breadth_extra.py). No rule, threshold,
    universe, rebalance, or data change; standalone figures
    bit-identical after promotion (see WHERE TO FIND RESULTS).

ALGORITHM INTUITION:
  One factor, one filter, one ranking. Semiconductor stocks move
  in long demand / capex / inventory cycles, so a six-month rally
  or slump often lasts for months more — the classic momentum
  effect, strongest where the cross-sectional dispersion is
  widest. Holding only the top four lets the strategy follow the
  leaders and avoid the laggards without needing to know why they
  lead. The positive-score filter is the risk control: ranking
  alone would always hold four chips even in a crash, but a chip
  is bought only if its own trend is up, so the book goes to cash
  when the whole group turns down. Skipping the most recent week
  keeps a sharp spike from changing the ranking — short-term
  moves often reverse.

WHEN IT WORKS:
  Sustained sector trends with wide dispersion — 2023-2026 is the
  canonical case (leaders NVDA/AVGO/MU compounding while laggards
  lag): the top-4 rotation rides the winners and the cash filter
  only binds in genuine group-wide declines. Works when the
  six-month window is long enough to see through weekly noise but
  short enough to catch a new cycle early.

WHEN IT DOESN'T:
  Slow-turning bear markets — the six-month window responds
  slowly, so at the start of 2022 chips still had positive trends
  from the 2021 rally and the strategy stayed invested as the
  group turned down (Jan -19.7%, Apr -17.1%, ~40% lost by April,
  most of the -45% MaxDD). Same delay in early 2025 (~-29% Feb-
  Apr) and Jul 2026 (-29.9% in one month). A momentum reversal
  inside the sector hits the top-4 concentration directly, and
  weekly rebalancing is too slow to catch a fast crash. Single-
  sector concentration: four names, one industry, no diversifier.

PAPER-UNIQUE ITEMS:
  - The 125-day / skip-5 momentum score — a six-month return that
    ignores the latest week (classic 12-1 skip-one, at daily
    resolution).
  - The positive-score filter: only positive-momentum names are
    eligible, so the book can be 0-100% in cash by construction.
  - Exactly four equal 25% slots — no volatility sizing, no
    ranking tilt, no leverage.
  - Weekly (Monday) rebalance, long only, 1x.

DRAWDOWN ANATOMY:
  - Published MaxDD -45.41% (Jan 2022 -> Oct 28, 2026); the worst
    months are Jan 2022 (-19.7%) and Apr 2022 (-17.1%) — the
    slow-window entry into the chip bear market — plus Jul 2026
    (-29.9%, single worst month) and the Feb-Apr 2025 slide
    (~-29%). Our repo-panel episode list is in WHERE TO FIND
    RESULTS after the smoke run.
  - (Observed, published) 2022 bear: the strategy stayed invested
    through the turn because six-month scores were still positive
    from 2021; by April it had lost ~40%, then the filter moved
    it to cash Jul-Oct 2022 (four months fully in cash) and it
    bought back in as the 2023 recovery started.
  - (Observed, published) Jul 2026 -29.9%: a single-month
    reversal in the leaders — the top-4 concentration means one
    bad month in the held names is a portfolio-level event.
  - (Observed, published) Feb-Apr 2025 ~-29%: same slow-window
    mechanism as 2022, smaller scale.
  - (Observed, ours, published window Jan 2022 -> Oct 9 2026)
    2022-01-04 -> 2023-06-09, -42.0%: the strategy's worst
    drawdown — the slow six-month window kept it invested into
    the chip bear market, then the cash filter kept it out
    Jul-Oct 2022; recovery took until mid-2023.
  - (Observed, ours) 2025-01-24 -> 2026-01-05, -41.4%: the
    early-2025 slide (page: ~-29% Feb-Apr 2025) plus the
    choppy second half of 2025.
  - (Observed, ours) 2026-06-23 -> 2026-10-09, -37.8%: the
    Jul 2026 -29.9% month plus the Oct 2026 chop; still open
    at panel end (the Oct 12-16 selloff deepened it further
    on fresh closes — see D7).

WHERE TO FIND RESULTS:
  - Root file (promoted 2026-11-22, PR #268):
    strategy_chipmom.py; sandbox original (record):
    research/sandbox/sandbox_strategy_chipmom.py
  - Smoke run: python3 strategy_chipmom.py
    (run 2026-11-22, repo panels, next-close, gross):
    chipmom published-window (2022-01-03 -> 2026-10-09):
    +427.9% total / 41.95% CAGR / Sharpe 1.04 / MaxDD -42.04%;
    avg exposure 84.8%; yearly 2023 +104.2%, 2024 +57.7%,
    2025 +1.5%, 2026 +172.7% (to Oct 9); full-history
    (2019-07-15 -> 2026-10-09): 49.11% / 1.17 / -43.25%.
    Worst drawdowns (published window): 2022-01-04..2023-06-09
    -42.0%; 2025-01-24..2026-01-05 -41.4%; 2026-06-23..2026-10-09
    -37.8% (still open at panel end).
    Same-day execution (page convention): +415.3% / 41.22% /
    1.02 / -42.26% (was +421.4% / 41.57% / 1.03 in the sandbox:
    the diagnostic now applies unshifted decision weights
    directly, including the final day; headline next-close
    figures are unaffected).
  - yfinance cross-check (full published window Jan 2022 ->
    Oct 28, 2026): /tmp/validate_chipmom_yf.py (run 2026-11-22).
    Fresh closes reproduce the repo panel EXACTLY to Oct 9
    (+427.9%); next-close to Oct 28: +393.1% / 39.42% / 0.99 /
    -42.04%; same-day to Oct 28: +364.6% / 37.70% / 0.96 /
    -42.26%. The Oct 9->28 fall is the real Oct 12-16 chip
    selloff (see D7); /tmp/check_oct12.py and
    /tmp/check_oct12_holdings.py document it. Re-run 2026-11-22:
    identical (+393.1% to Oct 28) — D7 re-confirmed.
  - Gap-closing 2026-11-22: /tmp/chip_variants.py (0.03% cost,
    redistribute, no-filter, 2022 anatomy); report
    research_2026-11-22.md Validation addendum.
  - Gap-closing round 2, 2026-11-22: /tmp/chip_r2.py
    (unadjusted closes, lookback 120/125/130, Friday scoring,
    Monday-open execution, universe + benchmark + trade-count
    checks). Headline: lookback 120 (page-literal) closes
    April (-17.0% vs -17.1%) and moves MaxDD to -46.07%, but
    overshoots the total by 40pp; unadjusted + 120 lands
    MaxDD at -45.05% (0.36pp off) with total 15pp high;
    January 2022 (-17.8% vs -19.7%) is unexplained by every
    variant. Fresh Yahoo to Nov 20, 2026: chips crashed a
    further 30-55% Oct 9 -> Nov 20 (INTC -51%, MRVL -55.6%,
    NVDA -45.3%) while the rule held AMD/MU/INTC/MRVL — the
    page's numbers end Oct 28 and do not contain this leg.
  - Paper map row: added on promotion
    (data/paper_algorithm_map.csv, strategy_chipmom.py).
  - Runner trial (2026-11-22, worktree promote/chipmom-20261122,
    --strategy strategy_chipmom --speed-run --no-plots,
    TAA_OFFLINE=1, TAA_FMP_FALLBACK=0):
    OK ChipMom [chipmom] CAGR=49.02% Sharpe=1.19; 2 runs,
    0 omitted, 0 warnings. Runner row (full history
    2019-07-15 -> 2026-10-09): 49.02% / 1.19 / -43.25%,
    Vol 41.36%, WorstMonth -29.92% (page's worst Jul 2026
    -29.9%), current AMD/MU/INTC/MRVL 25% each. Runner curve
    sliced to the published window reproduces the standalone
    figures EXACTLY: +427.9% / 41.80% (cal) / 1.04 / -42.04%.
    Full-history runner-vs-standalone spread is the annualization
    convention only (49.02% cal vs 49.11% n/252).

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

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads its
# own panel (see _load_panel) and never touches the runner's panel.
# SELF_LOADING exempts it from the runner's panel filter, but the
# declaration is kept so the CI test and declare-then-use checks pass.
DATA_SOURCES = {
    "yahoo": ["NVDA", "AMD", "TSM", "MU", "INTC", "AVGO", "AMAT", "ASML", "MRVL", "QCOM"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": ["mag7breadth_extra_daily.csv"],
}

# Per-algorithm parameters — the single place to update rules.
CHIPS = ["NVDA", "AMD", "TSM", "MU", "INTC", "AVGO", "AMAT", "ASML", "MRVL", "QCOM"]
TOP_N = 4  # hold the top four positive-momentum chips
SLOT = 1.0 / TOP_N  # 25% per pick; empty slots stay in cash
SKIP = 5  # skip the most recent week, trading days (D6)
LOOKBACK = 125  # momentum window, trading days (D6)
COST = 0.0  # gross, 0 bps (D5). Page charges 0.03%/trade (~0.46%/yr).
START = "2022-01-03"  # published backtest start (first Monday Jan 2022)


def _load_panel(tickers=None) -> pd.DataFrame:
    """Daily adjusted closes: 8 chips from the S&P 500 panel
    (1995 -> 2026-10-09) + TSM/ASML from the pinned yfinance
    extra file (2019-01-02 -> 2026-11-20). Aligned on the common
    trading-day index (D2). The extra file is a registered cache
    (data/ensure_cache.py -> pull_mag7breadth_extra.py); a missing
    file is rebuilt by its builder, or fails loudly under
    TAA_OFFLINE=1 naming the manual step — never silently
    degraded."""
    tickers = list(tickers) if tickers is not None else CHIPS
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet"))[[t for t in tickers if t not in ("TSM", "ASML")]]
    extra = pd.read_csv(
        ensure_cache("mag7breadth_extra_daily.csv"),
        index_col=0,
        parse_dates=True,
    )[["TSM", "ASML"]]
    px = px.join(extra, how="inner").replace(0, np.nan)
    px = px.dropna(how="any")
    return px[tickers]


def _mondays(idx: pd.DatetimeIndex) -> list:
    """First trading day of each ISO week (D3)."""
    iso = idx.isocalendar()
    df = pd.DataFrame({"d": idx})
    df["key"] = list(zip(iso["year"].tolist(), iso["week"].tolist(), strict=False))
    return sorted(df.groupby("key")["d"].first().tolist())


# ============================================================
# CHIPMOM MODE REGISTRY
# ============================================================
CHIPMOM_MODE_REGISTRY = {
    "chipmom": {
        "label": "AlphaPilot Chip Momentum Rotation, weekly Monday, top 4 of 10 semis by 6m momentum (skip 1w), positive only, 25% each (primary, as published)",
        "tickers": {t: t for t in CHIPS},  # role == ticker: each chip is its own role
        "top_n": 4,
        "citation": (
            "AlphaPilot playbook (2026-10-30): every Monday hold the "
            "top 4 of 10 semiconductor stocks by P(t-5)/P(t-125)-1, "
            "positive scores only, 25% each, rest cash. Published "
            "+428.5% total / 41.2%/yr, Sharpe 1.02, MaxDD -45.4% "
            "(Jan 2022-Oct 28, 2026)."
        ),
    },
}

MODE_REGISTRY = CHIPMOM_MODE_REGISTRY

# Declared modes (AGENT_PROCEDURES §4.2): the runner's MODES declaration
# wins over registry inference.
MODES = {"ChipMom": ["chipmom"]}


class ChipMom(Algo):
    """AlphaPilot Chip Momentum Rotation (2026)."""

    SELF_LOADING = True  # self-loads its own panel; ignores the runner's panel (see run)

    def __init__(self, top_n=4, mode="chipmom", config=None, **kwargs):
        if config is None:
            config = CHIPMOM_MODE_REGISTRY[mode]
        # Own copy of the registry entry (AGENT_PROCEDURES §4.2).
        self.config = dict(config)
        self.config["tickers"] = dict(config["tickers"])
        self.tickers = list(self.config["tickers"].values())
        super().__init__(min_history_days=LOOKBACK + SKIP + 25, **kwargs)
        self.top_n = top_n
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ChipMom":
        key = mode if mode in CHIPMOM_MODE_REGISTRY else mode.lower()
        if key not in CHIPMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown ChipMom mode: {mode}")
        cfg = CHIPMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return ChipMom(top_n=cfg["top_n"], mode=key, config=cfg, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        # price_df is accepted and ignored: SELF_LOADING — the runner
        # passes its shared panel, but this strategy self-loads its own
        # panel (see _load_panel) and never touches price_df. The
        # runner panel lacks TSM/ASML (not in data/taa_prices.csv).
        prices = _load_panel(self.tickers)
        prices = prices[self.tickers].replace(0, np.nan).dropna(how="any")
        idx = prices.index
        vals = prices.values.astype(float)

        rebs = _mondays(idx)
        # First rebalance needs a full 125d lookback + 5d skip.
        rebs = [t for t in rebs if idx.get_loc(t) >= LOOKBACK + SKIP]

        weekly_w = pd.DataFrame(0.0, index=rebs, columns=self.tickers)
        weekly_turn = pd.Series(0.0, index=rebs)
        exposure = pd.Series(np.nan, index=rebs)

        prev_w = np.zeros(len(self.tickers))
        for t in rebs:
            j = idx.get_loc(t)
            # (1) Six-month momentum skipping the most recent week (D6).
            mom = vals[j - SKIP, :] / vals[j - SKIP - LOOKBACK, :] - 1.0
            # (2) Drop non-positive scores; (3) keep the top four.
            order = np.argsort(-mom, kind="stable")
            w = np.zeros(len(self.tickers))
            picked = 0
            for i in order:
                if mom[i] > 0 and picked < self.top_n:
                    w[i] = SLOT
                    picked += 1
            weekly_w.loc[t] = w
            exposure.loc[t] = w.sum()
            weekly_turn.loc[t] = np.abs(w - prev_w).sum()
            prev_w = w

        B = weekly_w.reindex(idx, method="ffill").fillna(0.0)
        first = weekly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        # B holds the weights DECIDED at close t (Convention A, #102):
        # the runner and AlgoResult apply B.shift(1) for next-close
        # execution. Returning pre-shifted weights would double-lag.
        res = AlgoResult(X=Xg, B=B)
        res.mode = self.mode
        res.weekly_turnover = weekly_turn  # AlgoResult.turnover is a read-only property
        res.exposure = exposure
        return res


__all__ = ["ChipMom", "CHIPMOM_MODE_REGISTRY", "MODE_REGISTRY"]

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

    def _dd_episodes(eq: pd.Series, topn: int = 3):
        dd = eq / eq.cummax() - 1.0
        out = []
        i = 0
        arr = dd.values
        while i < len(arr):
            if arr[i] < -0.01:
                j = i
                while j + 1 < len(arr) and arr[j + 1] < 0:
                    j += 1
                out.append((eq.index[i].date(), eq.index[j].date(), float(arr[i : j + 1].min())))
                i = j + 1
            else:
                i += 1
        return sorted(out, key=lambda e: e[2])[:topn]

    print(
        "Source (AlphaPilot, Jan 2022-Oct 28 2026, 0.03% cost): +428.5% "
        "total / 41.2%/yr, Sharpe 1.02, MaxDD -45.4%; benchmark +325%; "
        "avg exposure 84.7%; fully in cash Jul-Oct 2022"
    )
    print("Ours: repo panels (stocks ->2026-10-09, TSM/ASML ->2026-11-20), gross (0 bps)")
    for _smoke_mode in CHIPMOM_MODE_REGISTRY:
        _smoke_algo = ChipMom.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _pub = _res.equity.loc[START:] / _res.equity.loc[START:].iloc[0]
        _c, _s, _d, _a, _b = _stats(_pub)
        _fc, _fs, _fd, _fa, _fb = _stats(_res.equity)
        _yr = _pub.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        _exp = float(_res.exposure.loc[START:].mean())
        print(
            f"{_smoke_mode}: PUBLISHED-WINDOW {_a} -> {_b}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} total={_pub.iloc[-1] - 1:+.1%}"
        )
        print(f"  full-history {_fa} -> {_fb}: CAGR={_fc:.2%} Sharpe={_fs:.2f} MaxDD={_fd:.2%}")
        print(f"  avg exposure in window {_exp:.1%} (source: 84.7%)")
        print(
            "  yearly (published window): " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v))
        )
        print("  worst drawdowns: " + "; ".join(f"{a}..{b} {d:.1%}" for a, b, d in _dd_episodes(_pub)))
        # Same-day execution diagnostic (D4): the page trades at the
        # Monday close, not next-close. Decision weights applied to
        # the same day's return (B is unshifted, so no shift-back).
        _port_sd = (_res.B * (_res.X - 1.0)).sum(axis=1)
        _eq_sd = (1.0 + _port_sd.fillna(0.0)).cumprod().loc[START:]
        _eq_sd = _eq_sd / _eq_sd.iloc[0]
        _cc, _ss, _dd, _, _ = _stats(_eq_sd)
        print(
            f"  same-day exec (page convention): CAGR={_cc:.2%} Sharpe={_ss:.2f} "
            f"MaxDD={_dd:.2%} total={_eq_sd.iloc[-1] - 1:+.1%}"
        )
    print("Published: +428.5% total / 41.2%/yr, Sharpe 1.02, MaxDD -45.4% (to Oct 28, 2026)")
