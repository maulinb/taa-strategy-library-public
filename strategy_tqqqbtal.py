#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TQQQ/BTAL ANTI-BETA PAIR — Algomatic original + TradeQuantiX re-engineering.

Two related rules built on one idea: pair 3x Nasdaq exposure (TQQQ) with
the AGFiQ U.S. Market Neutral Anti-Beta ETF (BTAL — long low-beta U.S.
stocks, short high-beta U.S. stocks). The leveraged equity sleeve supplies
the growth; the anti-beta sleeve spikes when high-beta names crash,
producing a smoother ride than the Nasdaq itself.

SOURCE:
  - Original 2-ETF rule (EXACT, fully specified): Algomatic Trading
    Database, "Strategy #2: This Simple 2-ETF Strategy Has Outperformed
    the Nasdaq for 13 Years",
    https://algomatictrading.substack.com/p/this-simple-2-etf-strategy-has-outperformed
    (published 2025-05-07; captured 2026-10-22). Concept sourced from
    @thechartist on X; backtests on PortfolioVisualizer, total return.
    Rules (verbatim): 67% BTAL + 33% TQQQ; "once a year, first trading
    day of January I restore those weights."
    Published numbers (verbatim from the post):
      Annual (calendar-year rebalance): 2012-2025: 19.57% CAGR /
        -15.72% MaxDD / 1.14 Sharpe ("8 of 13 years beat the Nasdaq").
      Quarterly rebalance: 17.28% CAGR / -23.45% MaxDD / 1.06 Sharpe.
      Monthly rebalance:   16.24% CAGR / -25.09% MaxDD / 1.03 Sharpe.
      (Footnote: backtests run January 2012 - May 2025, total return;
      the 2012-2025 headline is rounded from the same run.)
  - Re-engineered 5-ETF variant: TradeQuantiX ("Systematic Trading with
    TradeQuantiX"), "Increasing Robustness & Smoothing Returns:
    Re-engineering The 2-ETF Trading Strategy",
    https://www.tradequantixnewsletter.com/p/this-strategy-is-stable-during-adverse
    (published 2025-06-17; captured 2026-10-22). Labeled reconstruction:
    universe QLD (2x Nasdaq, not TQQQ) + GLD + TLT + DBC + BTAL;
    volatility-based (equal-risk) position sizing; each asset (except
    BTAL, which is always held as pure diversifier) is held only while
    its close is above its 200-day moving average; signals evaluated
    weekly (every Monday); a yearly rebalance is built in as a fallback.
    The post publishes NO numeric results for this variant — its charts
    are image-only with no readable values. Its claimed mechanism (not
    numbers) is: avoids the TQQQ wipeout risk, diversifies across macro
    regimes, and the trend filter dodges 2008/2022-style left tails.
  - Related: BestFolio strategy card "Carlson's Orthogonal Alpha
    (BTAL/QLD)" by Thomas Carlson (listed Sharpe 0.90, 2026-10-22) — the
    same BTAL-as-orthogonal-alpha sleeve idea; we did not recover its
    exact card rules (card URL not indexed; Pro-gated signals).
  - Replication status:
      tqqqbtal_annual — VERIFIED REPLICATION candidate (rules exact;
        validation target is the published 2012-2025 triple).
      tqqqbtal_tqxre  — LABELED RECONSTRUCTION (see assumptions A1-A4
        and deviations D1-D3 below).
  - Labeled assumptions (A) — the TradeQuantiX post leaves these open:
      A1 (vol window): the post says "volatility-based position sizing"
         and links its method to a paywalled "Volatility Targeting 101"
         article. We implement inverse-volatility weights among
         qualifying assets using trailing 60 trading days of daily
         returns — the standard equal-risk reading. The window is OUR
         choice, not the author's.
      A2 (excluded-asset weight): when the 200-day filter excludes an
         asset, its weight is re-normalized among the qualifying
         assets (BTAL always qualifies). The post does not say where
         the freed weight goes.
      A3 (weekly cadence): signals on the first trading day of each
         calendar week (Monday, or Tuesday after a holiday) — the post
         says "every Monday"; weights carry forward between signals and
         apply from the next trading day (repo Convention A).
      A4 (yearly rebalance): the post's built-in yearly reset is
         subsumed by the weekly signal updates — mathematically it only
         matters for tax lots, so we note it and do not add a separate
         mechanism.
  - Our deviations (D), both modes:
      D1 (BTAL history): BTAL is NOT in the repo panel
         (data/taa_prices.csv); we pull adjusted closes from Yahoo
         (first close 2011-09-13), the same pattern as
         sandbox_strategy_buythedip.py's SQQQ pull. The published
         2012-01 start is therefore fully covered.
      D2 (costs): gross of transaction costs and taxes (the published
         PortfolioVisualizer runs include ETF expense ratios via total
         return; transaction costs are PV's default 0 on rebalance —
         matched by our gross accounting).
      D3 (window): our headline window starts 2011-09-13 (BTAL's first
         Yahoo close); the published verification slice is
         2012-01-01 -> 2025-12-31 to match the post exactly.
      D4 (bad ticks): Yahoo's BTAL series has single-day bad prints
         (e.g. 2015-04-29: 12.96 vs 19.29 on both neighbors — a -33%
         phantom day). _clean_bad_ticks() replaces any >20% daily move
         that mostly reverses the next day with the prior close; every
         removal is printed at load.

ALGORITHM INTUITION:
  Return stacking plus an orthogonal hedge. 33% TQQQ is ~99% Nasdaq
  exposure at one-third the capital (3x leverage), so the remaining
  67% can sit in BTAL — a market-neutral anti-beta sleeve that is
  structurally uncorrelated to the Nasdaq (long low-beta / short
  high-beta). In calm bull markets TQQQ's 3x compounding does the
  work; when high-beta melts down (2008-style, 2022-style), BTAL's
  short-high-beta leg spikes and cushions the drawdown. The bet is
  that the anti-beta premium is real and lumpy (spikes arrive in
  crashes, not month to month) — which is exactly why the author's
  own tests show ANNUAL rebalancing beating quarterly/monthly: a
  yearly reset lets the hedge do its job instead of clipping the
  spike every month. The TradeQuantiX variant generalizes the idea:
  equal-risk sizing across five macro sleeves (2x Nasdaq, gold,
  bonds, commodities, anti-beta) with a 200-day trend gate so the
  leveraged sleeve can be exited in a left tail.

WHEN IT WORKS:
  Nasdaq-led bull markets with periodic sharp selloffs (the
  2012-2025 sample): TQQQ compounds at 3x in the trend; BTAL's spikes
  during the selloffs (COVID, 2022) more than pay for its flat-to-down
  drift in calm years. Any regime where high-beta crashes are followed
  by V-recoveries is ideal — the hedge pays off exactly when the
  leverage hurts most.

WHEN IT DOESN'T:
  Secular Nasdaq underperformance (the TQQQ sleeve is a static bet on
  the Nasdaq 100, no exit rule in the original — "if TQQQ begins to
  degrade ... you're simply holding it to zero," per TradeQuantiX).
  Long sideways grinds: TQQQ's volatility decay compounds against the
  book while BTAL drifts sideways — both sleeves bleed slowly. A
  crash deep enough to impair TQQQ structurally (>33% Nasdaq drop in
  a short window) is the tail the original cannot survive; the
  TradeQuantiX 200-day gate exists precisely for this. BTAL itself is
  a single-factor (anti-beta) fund: if low-beta stops outperforming
  high-beta in drawdowns, the hedge leg is dead weight.

PAPER-UNIQUE ITEMS:
  - The 67/33 split (not 50/50, not 60/40) — chosen so 33% x 3x =
    ~99% Nasdaq exposure, i.e. the book is "100% Nasdaq + 67% free
    anti-beta hedge" in notional terms.
  - Annual rebalancing on the FIRST TRADING DAY OF JANUARY — the
    post's own tests rank annual > quarterly > monthly on all three
    stats (19.57/1.14/-15.72 vs 17.28/1.06/-23.45 vs 16.24/1.03/-25.09),
    an unusual ordering the author attributes to BTAL spikes being
    lumpy (clipped by frequent rebalancing) and TQQQ decay being
    amplified by rebuying after pullbacks.
  - BTAL as the diversifier: no other library strategy holds BTAL
    (grep-verified 2026-10-22); the library's leveraged files time
    leverage with trend gates, none use a market-neutral anti-beta
    sleeve.
  - The TradeQuantiX variant's combination (weekly signals + 200-day
    gate on everything except an always-held BTAL + inverse-vol
    sizing) is unique in the library.

DRAWDOWN ANATOMY:
  - Episode 1 (worst, OBSERVED 2026-10-22): COVID crash,
    peak 2020-02-19 -> trough 2020-03-23: -21.95% (daily).
    Mechanism: the Jan-2020 rebalance reset to 33/67, but TQQQ's
    +~30% run into Feb 19 drifted its effective weight to ~38%;
    TQQQ then fell -69.9% peak-to-trough while BTAL rose only +8.9%
    (20.27 -> 22.08) — the hedge fired but could not offset a 70%
    fall in a 38%-weight 3x sleeve. The book recovered the loss
    within ~5 months (back above the Feb peak by Aug 2020).
    [observed]
  - Episode 2 (OBSERVED): 2022 growth bear market, in-year MaxDD
    -17.33% (trough 2022-10-06). BTAL's +21.7% 2022 gain did its
    advertised job — the book's -17.3% vs QQQ buy-hold's far deeper
    2022 fall — but the TQQQ sleeve (-79.7% in 2022) still dominated.
    [observed]
  - Measurement note: the published -15.72% MaxDD is a MONTHLY-
    measured artifact. On month-end data our book shows -14.69% —
    the intra-month COVID trough (-21.95% daily) is invisible at
    monthly frequency. Quote the author's number only with this
    caveat. [observed]
  - Structural: because TQQQ can fall ~70-80% in a real bear, the
    33% sleeve alone can drag the book ~-25% before the hedge —
    the published -15.72% is evidence the hedge fired in-sample at
    monthly resolution, not a guarantee it fires next time.

WHERE TO FIND RESULTS:
  - Root file: strategy_tqqqbtal.py (this file). Sandbox original
    (record): research/sandbox/sandbox_strategy_tqqqbtal.py.
  - Runner validation (Oct 2026 promotion; data/final_summary_report.
    strategy_tqqqbtal.csv): both modes OK, 0 omitted. Runner annual
    17.87%/0.99/-21.95% (2011-09-14 -> 2026-10-22; the -21.95% is the
    DAILY MaxDD — the monthly-measured validation figure is -14.69%,
    both disclosed in the spec §9); runner tqxre 8.16%/0.84/-14.32%
    (2011-12-06 -> 2026-10-22), matching the standalone validation.
    Spec §4.4 review: FAIL -> fix -> the §6 step-1 start condition
    now states SMA200 is required for the four risky assets only
    (BTAL is gate-exempt), per the reviewer's prescribed wording,
    verified against _run_tqxre's mask.
  - Spec: docs/specs/strategy_tqqqbtal.md. CI test:
    tests/test_tqqqbtal.py.
  - Paper map: strategy_tqqqbtal / modes tqqqbtal_annual +
    tqqqbtal_tqxre in data/paper_algorithm_map.csv (rows added by
    the promotion commit — this promotion package does not edit
    the shared map files).
  - Source numbers: Algomatic (2025-05-07): annual 19.57% / 1.14 /
    -15.72% (2012-2025); quarterly 17.28% / 1.06 / -23.45%; monthly
    16.24% / 1.03 / -25.09%.
  - Data: data/taa_prices.csv (TQQQ/QLD/GLD/TLT/DBC/QQQ) via
    data/ensure_cache.py + BTAL adjusted closes from Yahoo (first
    close 2011-09-13).
  - Literature: docs/literature/web/tradequantix-tqqqbtal/ (source.md
    with URLs + capture date + claims; page copies of the Algomatic
    and TradeQuantiX articles; full-page PDFs algomatic-page.pdf
    (798 KB) and tradequantix-page.pdf (2.1 MB) — captured and
    archived 2026-10-22, verified present at promotion).
  - Validation (run_validation(), 2026-10-22; gross of costs;
    RE-MEASURED at promotion on the root file, 2026-10-22 — the
    sandbox standalone re-run and the root run agree):
      tqqqbtal_annual, 2012-01-02 -> 2025-12-31 (the published slice):
        DAILY:    18.97% CAGR / 1.05 Sharpe / -21.95% MaxDD.
        MONTHLY:  18.79% CAGR / 1.22 Sharpe / -14.69% MaxDD
          vs published 19.57% / 1.14 / -15.72% — MATCH on the
          author's own (monthly, PortfolioVisualizer-default)
          measurement basis: CAGR within 0.8pp, Sharpe within 0.08,
          MaxDD within 1.1pp. VERDICT: VERIFIED REPLICATION.
        Full window 2011-09-15 -> 2026-10-22 (daily):
          17.82% / 0.99 / -21.95%.
        QQQ buy-hold, 2012-2025: 19.73% / 0.98 / -35.12% — the book
          trails QQQ by 0.8pp CAGR but cuts MaxDD nearly in half
          (-21.95% daily / -14.69% monthly vs -35.12%).
      tqqqbtal_tqxre (LABELED RECONSTRUCTION, no published numbers):
        2011-12-07 -> 2026-10-22: 8.14% CAGR / 0.84 Sharpe /
        -14.32% MaxDD; 777 weekly signals. (Promotion re-measure
        note: the sandbox ledger quoted Sharpe 0.83; the unrounded
        re-measured value is 0.835 (compute_stats Sharpe = CAGR/vol
        convention), which rounds to 0.84 — a rounding-cusp /
        data-vintage drift of 0.01, with CAGR and MaxDD identical.
        The 0.84 figure is the current one; do not chase 0.83.)
        Structural check only:
        the 200-day gate binds where it should — QLD held 23% of
        days in Mar-2020 (gated out into the COVID crash while TLT
        stayed 100% held) and 6% of days in 2022; in Jan-2022 the
        gate correctly dropped TLT (24% held, bonds falling) while
        keeping DBC (100% held, commodities surging). BTAL is always
        held (100% occupancy); weights re-normalize among qualifiers
        (A2). The variant halves the static book's MaxDD (-14.32%
        vs -21.95%) at the cost of CAGR — the risk reduction the
        TradeQuantiX article claims, directionally confirmed.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work follow-on set): promoted from
    research/sandbox/sandbox_strategy_tqqqbtal.py to this root
    file. Promotion changes are plumbing only — no rule, threshold,
    universe, or rebalance change:
    (1) DATA_SOURCES declared and SELF_LOADING = True added: run()
        ignores the runner's panel and self-loads via
        ensure_cache("taa_prices.csv") (ALREADY registered in
        data/ensure_cache.py, builder data/pull_taa_prices.py — no
        new registration needed for it) plus BTAL adjusted closes
        pulled live from Yahoo by _load_panel (deviation D1,
        inherited from the sandbox). BTAL has NO cache file, builder,
        or ensure_cache registration — reported to the coordinator
        in the spec (a future hardening could add one; not done
        here, and no shared file was edited for this package).
    (2) from_registry copies the registry dict (.copy(), incl. the
        nested "tickers" dict — AGENT_PROCEDURES S2.6); the instance
        keeps the copy as self.config / self.tickers. The sandbox
        validated the mode but stored no config.
    (3) RUNNER ENCODING for tqqqbtal_annual only: the sandbox
        returned, as B, the sparse January target frame
        forward-filled (constant 0.33/0.67 rows), while its equity
        came from the fixed-SHARES drift walk — runner accounting
        on that B would DAILY-rebalance to 33/67, a materially
        different book (the author's own tests rank frequent
        rebalancing far below annual). The root file returns, as B,
        the EFFECTIVE decision-date weights the drift walk actually
        held (each day's post-close share-implied weights; January
        rebalance rows are exactly 0.33/0.67). Standalone equity is
        unchanged, and (B.shift(1) * (X - 1)).sum(axis=1) now
        reproduces it exactly (asserted in the CI test). The
        tqqqbtal_tqxre B was already decision-date weekly weights;
        its construction is unchanged.
    (4) B/X are returned from the first valid date (the sandbox
        sliced them to the equity index, dropping that first row):
        one extra flat row at the head so the runner's shifted
        accounting captures the first day's return. Equity itself
        is byte-identical to the sandbox's; run_validation slices
        B to the equity index for its occupancy prints, so its
        printed output matches the sandbox's.
    (5) REPO_ROOT is one directory level (root file) instead of
        three (sandbox file); the canonical MAINTENANCE NOTE
        wording replaces the sandbox's shorthand note; the
        literature-PDF line above corrects the sandbox docstring
        (the PDFs were captured after the sandbox build).
    (6) run_validation additionally prints the MONTHLY-measured
        2012-2025 annual-mode triple (the published comparison
        basis) — validation display only, no logic change.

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
from utils_plotting import compute_stats  # noqa: E402

# Explicit data sources (declare-then-use): the strategy self-loads
# the repo price panel via ensure_cache("taa_prices.csv") (already
# registered in data/ensure_cache.py -> builder
# data/pull_taa_prices.py; TQQQ/QLD/GLD/TLT/DBC/QQQ come from that
# file) and pulls BTAL adjusted closes live from Yahoo in
# _load_panel (deviation D1 — BTAL is not in the repo panel and has
# no cache file / builder / ensure_cache registration; see the
# PROMOTION note (1) in the docstring). SELF_LOADING = True
# (declare-then-use exempt); the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": ["BTAL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention)
# ---------------------------------------------------------------------------
TQQQBTAL_MODE_REGISTRY = {
    "tqqqbtal_annual": {
        "label": "TQQQ/BTAL 2-ETF (Algomatic): 67% BTAL + 33% TQQQ, "
        "rebalanced once a year on the first trading day of "
        "January. Published 2012-2025: 19.57% / 1.14 / -15.72%.",
        "tickers": {
            "lev_nasdaq": "TQQQ",
            "antibeta": "BTAL",
            "benchmark": "QQQ",
        },
        "rebalance": "annual",
        "citation": (
            "Algomatic Trading Database (2025-05-07), 'Strategy #2: "
            "This Simple 2-ETF Strategy Has Outperformed the Nasdaq for "
            "13 Years'."
        ),
    },
    "tqqqbtal_tqxre": {
        "label": "TradeQuantiX re-engineered 2-ETF (LABELED "
        "RECONSTRUCTION): QLD/GLD/TLT/DBC/BTAL, weekly "
        "inverse-60d-vol sizing, 200-day trend gate on all but "
        "BTAL (always held).",
        "tickers": {
            "lev_nasdaq": "QLD",
            "gold": "GLD",
            "bonds": "TLT",
            "commodities": "DBC",
            "antibeta": "BTAL",
            "benchmark": "QQQ",
        },
        "rebalance": "weekly",
        "citation": (
            "TradeQuantiX (2025-06-17), 'Increasing Robustness & "
            "Smoothing Returns: Re-engineering The 2-ETF Trading "
            "Strategy'."
        ),
    },
}

MODE_REGISTRY = TQQQBTAL_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TqqqBtal": ["tqqqbtal_annual", "tqqqbtal_tqxre"]}

W_ANTIBETA = 0.67
W_LEV = 0.33
SMA_DAYS = 200  # TradeQuantiX trend gate
VOL_DAYS = 60  # inverse-vol window, OUR choice (A1)

PUBLISHED = {
    "annual": {"cagr": 0.1957, "sharpe": 1.14, "maxdd": -0.1572, "window": "2012-2025"},
    "quarterly": {"cagr": 0.1728, "sharpe": 1.06, "maxdd": -0.2345, "window": "2012-2025"},
    "monthly": {"cagr": 0.1624, "sharpe": 1.03, "maxdd": -0.2509, "window": "2012-2025"},
}


@dataclass
class TqqqBtalResults:
    B: pd.DataFrame  # daily signal-date weights (Convention A)
    X: pd.DataFrame  # gross leg returns (1 + r)
    equity: pd.Series
    notes: dict


def _clean_bad_ticks(s: pd.Series, thresh: float = 0.20) -> pd.Series:
    """Remove single-day bad ticks: a >thresh move that mostly reverses
    the next day is replaced by the previous close (forward fill).
    D4: Yahoo's BTAL series contains at least one such print
    (2015-04-29: 12.96 vs 19.29 on both neighboring days)."""
    s = s.copy()
    r = s.pct_change()
    r_next = r.shift(-1)
    bad = (r.abs() > thresh) & (r * r_next < 0) & (r_next.abs() > 0.5 * r.abs())
    n_bad = int(bad.sum())
    if n_bad:
        print(f"  _clean_bad_ticks: removed {n_bad} bad tick(s) on {[d.date() for d in s.index[bad]]}")
        s[bad] = np.nan
    return s.ffill()


def _load_panel(tk: dict) -> pd.DataFrame:
    """Daily adjusted closes: repo panel + BTAL from Yahoo (D1)."""
    path = ensure_cache("taa_prices.csv")
    need = sorted(set(tk.values()) - {"BTAL"})
    px = pd.read_csv(path, index_col=0, parse_dates=True, usecols=["Date"] + need)
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    import yfinance as yf

    btal = yf.download("BTAL", start="2010-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(btal, pd.DataFrame):
        btal = btal.iloc[:, 0]
    btal.index = pd.to_datetime(btal.index).tz_localize(None)
    btal.index = btal.index.as_unit("ns")
    btal = _clean_bad_ticks(btal)  # D4: Yahoo bad ticks
    px["BTAL"] = btal
    px = px[px.index.dayofweek < 5]
    return px.replace(0, np.nan).ffill()


def _run_annual(px: pd.DataFrame, tk: dict) -> TqqqBtalResults:
    """67/33 rebalance on the first trading day of each January, with
    weights DRIFTING between rebalances (true buy-and-hold segments —
    NOT daily rebalancing; the author's own tests show daily/monthly
    rebalancing materially degrades this book)."""
    legs = pd.DataFrame(index=px.index)
    legs[tk["lev_nasdaq"]] = px[tk["lev_nasdaq"]].pct_change()
    legs[tk["antibeta"]] = px[tk["antibeta"]].pct_change()
    ok = legs.notna().all(axis=1)
    start = legs.index[ok][0]
    idx = legs.index[legs.index >= start]
    legs = legs.loc[idx]
    # Rebalance dates: first trading day of each January (+ window start).
    is_first = idx.to_series().groupby(idx.year).cumcount() == 0
    is_jan_first = (idx.month == 1) & is_first
    rb = idx[is_jan_first].tolist()
    if rb[0] != idx[0]:
        rb = [idx[0]] + rb
    # Target weights set at each rebalance date; effective from the NEXT
    # trading day (repo Convention A). Between rebalances the book drifts.
    B = pd.DataFrame(np.nan, index=idx, columns=list(legs.columns))
    B.loc[rb, tk["lev_nasdaq"]] = W_LEV
    B.loc[rb, tk["antibeta"]] = W_ANTIBETA
    B = B.ffill().fillna(0.0)
    X = 1.0 + legs.fillna(0.0)
    # Drift-aware book: between rebalances, hold fixed SHARES.
    # B_eff (PROMOTION note (3)): the EFFECTIVE decision-date weights
    # the walk actually holds — each day's post-close share-implied
    # weights (sh_i * px_i(t) / equity(t)); a January rebalance row,
    # overwritten by the next segment below, is exactly 0.33/0.67.
    # Returning B_eff instead of the sparse target frame B makes the
    # runner's (B.shift(1) * (X - 1)).sum(axis=1) reproduce this
    # equity exactly; B itself is kept only as the target lookup.
    B_eff = pd.DataFrame(np.nan, index=idx, columns=list(legs.columns))
    equity = pd.Series(1.0, index=idx)
    val = 1.0
    for i, t0 in enumerate(rb):
        t1 = rb[i + 1] if i + 1 < len(rb) else idx[-1]
        seg = idx[(idx >= t0) & (idx <= t1)]
        if len(seg) < 2:
            continue
        # Buy at t0's close (Convention A: effective from t0+1 — the
        # t0->t0+1 return still accrues to old weights, negligible here
        # since t0 is the first day of the segment by construction).
        w_lev = float(B.loc[t0, tk["lev_nasdaq"]])
        w_ab = float(B.loc[t0, tk["antibeta"]])
        px0_lev = float(px.loc[t0, tk["lev_nasdaq"]])
        px0_ab = float(px.loc[t0, tk["antibeta"]])
        sh_lev = val * w_lev / px0_lev
        sh_ab = val * w_ab / px0_ab
        seg_val = sh_lev * px.loc[seg, tk["lev_nasdaq"]].values + sh_ab * px.loc[seg, tk["antibeta"]].values
        equity.loc[seg] = seg_val
        B_eff.loc[seg, tk["lev_nasdaq"]] = sh_lev * px.loc[seg, tk["lev_nasdaq"]].values / seg_val
        B_eff.loc[seg, tk["antibeta"]] = sh_ab * px.loc[seg, tk["antibeta"]].values / seg_val
        val = float(seg_val[-1])
    equity = equity[equity.index > start]
    notes = {"rebalance_dates": rb}
    # B/X from the first valid date (PROMOTION note (4)): one head row
    # beyond the equity slice, so shifted accounting captures the
    # first day's return. Equity is unchanged from the sandbox.
    return TqqqBtalResults(B=B_eff, X=X, equity=equity, notes=notes)


def _run_tqxre(px: pd.DataFrame, tk: dict) -> TqqqBtalResults:
    """Weekly inverse-vol sizing + 200d trend gate (BTAL exempt)."""
    risky = [tk["lev_nasdaq"], tk["gold"], tk["bonds"], tk["commodities"]]
    btal = tk["antibeta"]
    rets = px[risky + [btal]].pct_change()
    sma = px[risky].rolling(SMA_DAYS).mean()
    vol = rets.rolling(VOL_DAYS).std()
    ok = rets.notna().all(axis=1) & sma.notna().all(axis=1) & vol.notna().all(axis=1)
    start = rets.index[ok][0]
    idx = rets.index[rets.index >= start]
    # Signal dates: first trading day of each calendar week (A3).
    wk = idx.to_series().dt.to_period("W")
    sig = idx[~wk.duplicated(keep="first")]
    cols = risky + [btal]
    sig_w = pd.DataFrame(np.nan, index=sig, columns=cols)
    for t in sig:
        qual = [btal]  # BTAL always held
        for a in risky:
            if float(px.loc[t, a]) > float(sma.loc[t, a]):
                qual.append(a)
        v = vol.loc[t, qual]
        inv = 1.0 / v.replace(0.0, np.nan)
        inv = inv.fillna(0.0)
        w = inv / inv.sum() if inv.sum() > 0 else pd.Series(1.0 / len(qual), index=qual)
        # Excluded assets get an explicit 0.0 (NOT NaN — NaN would let
        # the ffill carry the previous week's weight forward and the
        # trend gate would never bind).
        for a in cols:
            sig_w.loc[t, a] = float(w.loc[a]) if a in qual else 0.0
    B = sig_w.reindex(idx).ffill().fillna(0.0)
    X = 1.0 + rets.loc[idx].fillna(0.0)
    port_r = (B.shift(1) * (X - 1.0)).sum(axis=1)
    equity = (1.0 + port_r).cumprod()
    equity = equity[equity.index > start]
    n_sig = len(sig)
    notes = {"signal_dates": n_sig}
    # B/X from the first valid date (PROMOTION note (4)): one head row
    # beyond the equity slice, so the runner's shifted accounting
    # captures the first day's return. Equity is unchanged.
    return TqqqBtalResults(B=B, X=X, equity=equity, notes=notes)


class TqqqBtal(Algo):
    """TQQQ/BTAL anti-beta pair: annual 67/33 or TradeQuantiX variant."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via ensure_cache + BTAL from Yahoo (see DATA_SOURCES).
    SELF_LOADING = True

    def __init__(self, mode: str = "tqqqbtal_annual", config: dict = None, **kwargs):
        super().__init__(**kwargs)
        self.mode = mode.lower()
        # Registry hygiene (S2.6): keep a COPY of the mode config —
        # never alias the shared registry entry or its tickers dict.
        if config is None:
            config = TQQQBTAL_MODE_REGISTRY[self.mode]
        self.config = config.copy()
        if "tickers" in self.config:
            self.config["tickers"] = dict(self.config["tickers"])
        self.tickers = self.config.get("tickers", {})

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TqqqBtal":
        key = mode.lower()
        if key not in TQQQBTAL_MODE_REGISTRY:
            raise ValueError(f"Unknown tqqqbtal mode: {mode}")
        cfg = TQQQBTAL_MODE_REGISTRY[key].copy()
        cfg["tickers"] = dict(cfg["tickers"])  # copy nested dicts too
        kwargs.pop("mode", None)
        return TqqqBtal(mode=key, config=cfg, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> TqqqBtalResults:
        cfg = TQQQBTAL_MODE_REGISTRY[self.mode]
        tk = cfg["tickers"]
        px = _load_panel(tk)
        if self.mode == "tqqqbtal_annual":
            return _run_annual(px, tk)
        return _run_tqxre(px, tk)


__all__ = ["TqqqBtal", "TQQQBTAL_MODE_REGISTRY", "MODE_REGISTRY", "TqqqBtalResults", "run_validation"]


def run_validation() -> dict:
    """Annual vs published 2012-2025 triple; TQX variant structural check."""
    print("=" * 72)
    print("TQQQ/BTAL — validation")
    p = PUBLISHED["annual"]
    print(
        f"published annual ({p['window']}, PortfolioVisualizer): "
        f"CAGR {p['cagr']:.2%} / Sharpe {p['sharpe']:.2f} / "
        f"MaxDD {p['maxdd']:.2%}"
    )
    print("=" * 72)
    out = {}
    res = TqqqBtal.from_registry("tqqqbtal_annual").run()
    tk = TQQQBTAL_MODE_REGISTRY["tqqqbtal_annual"]["tickers"]
    for name, eq in [
        ("tqqqbtal_annual full", res.equity),
        ("tqqqbtal_annual 2012-2025", res.equity.loc["2012-01-01":"2025-12-31"]),
    ]:
        s = compute_stats(eq)
        out[name] = s
        print(
            f"{name}: {s['Start']} -> {s['End']}: "
            f"CAGR {s['CAGR']:.2%} / Sharpe {s['Sharpe']:.2f} / "
            f"MaxDD {s['MaxDD']:.2%}"
        )
    # Monthly-measured 2012-2025 triple (PROMOTION note (6)): the
    # published comparison basis — month-end (last trading day)
    # values of the same equity slice, via compute_stats.
    _slice = res.equity.loc["2012-01-01":"2025-12-31"]
    _monthly = _slice.groupby(_slice.index.to_period("M")).tail(1)
    _sm = compute_stats(_monthly)
    out["tqqqbtal_annual 2012-2025 MONTHLY"] = _sm
    print(
        f"tqqqbtal_annual 2012-2025 MONTHLY: "
        f"CAGR {_sm['CAGR']:.2%} / Sharpe {_sm['Sharpe']:.2f} / "
        f"MaxDD {_sm['MaxDD']:.2%} "
        f"(published 19.57% / 1.14 / -15.72%)"
    )
    # QQQ buy-hold comparison, same windows.
    px = _load_panel(tk)
    q = px[tk["benchmark"]].pct_change()
    for name, sl in [("qqq_bh full", slice(None)), ("qqq_bh 2012-2025", slice("2012-01-01", "2025-12-31"))]:
        qeq = (1.0 + q.loc[res.equity.index][sl].fillna(0.0)).cumprod()
        s = compute_stats(qeq)
        print(f"{name}: CAGR {s['CAGR']:.2%} / Sharpe {s['Sharpe']:.2f} / MaxDD {s['MaxDD']:.2%}")
    # Drawdown anatomy: locate the worst episode.
    dd = res.equity / res.equity.cummax() - 1.0
    trough = dd.idxmin()
    peak = res.equity.loc[:trough].idxmax()
    print(f"worst episode (observed): peak {peak.date()} -> trough {trough.date()}: {dd.min():.2%}")
    # TradeQuantiX re-engineered variant (no published numbers).
    res2 = TqqqBtal.from_registry("tqqqbtal_tqxre").run()
    s2 = compute_stats(res2.equity)
    out["tqqqbtal_tqxre"] = s2
    print(
        f"tqqqbtal_tqxre: {s2['Start']} -> {s2['End']}: "
        f"CAGR {s2['CAGR']:.2%} / Sharpe {s2['Sharpe']:.2f} / "
        f"MaxDD {s2['MaxDD']:.2%} "
        f"(weekly signals: {res2.notes['signal_dates']})"
    )
    # B carries one head row beyond the equity slice (PROMOTION
    # note (4)); slice it back so occupancy matches the sandbox's.
    occ = (res2.B.loc[res2.equity.index] > 0).mean().to_dict()
    print("  sleeve occupancy (fraction of days held): " + ", ".join(f"{k} {v:.1%}" for k, v in sorted(occ.items())))
    # Trend-gate check: was the leveraged sleeve gated out in crises?
    for crisis in ["2008", "2020-02", "2022"]:
        try:
            sub = res2.B.loc[crisis]
        except KeyError:
            continue
        if len(sub):
            print(f"  QLD held {float((sub['QLD'] > 0).mean()):.0%} of days in {crisis}")
    return out


if __name__ == "__main__":
    run_validation()
