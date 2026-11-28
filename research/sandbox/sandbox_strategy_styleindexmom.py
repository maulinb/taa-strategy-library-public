#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Tibbs, Eakins & DeShurko, "Using Style Index Momentum to
    Generate Alpha", CMT Association 2008 Charles H. Dow Award winner,
    Journal of Technical Analysis, forthcoming (written Oct 1, 2008).
    SSRN 1276815, https://ssrn.com/abstract=1276815
  - PDF archived at research/sandbox/data/
    tibbs_eakins_deshurko_2008_ssrn1276815.pdf (13 pages; fetched from
    the CMT Association copy at
    https://docs.cmtassociation.org/pdfs/2008DowAwardWinner.pdf — the
    SSRN delivery endpoint returned an HTML block page, so the
    identical CMT-hosted PDF of the same paper was used).
  - Status: LABELED RECONSTRUCTION, implemented faithfully from the
    full text (not the abstract). The paper's rule is fully specified
    (see PAPER-UNIQUE ITEMS); the reconstruction label applies because
    the paper's 1972-2005 window cannot be reproduced with ETFs — its
    1969-1996 segment uses reconstructed Chan-Karceski-Lakonishok
    (2000) style-index data and its large-cap indexes are the Russell
    Top 200, neither of which exists as a tradable ETF. Our build
    validates the same rule on the ETF era only, so the comparison with
    the published +9.25%/yr is in spirit, not a replication.
  - What we implemented: the paper's headline (12,1) rule — each
    month-end, rank the six Russell style indexes by prior 12-month
    return; buy the top-ranked index and short the bottom-ranked
    index; hold 1 month; re-rank monthly (Exhibits 1-3). Two modes:
      ls_12_1: long top minus short bottom (the paper's headline
        portfolio).
      top_12_1: long the top-ranked index only (the paper's "Top"
        12,1 portfolio, Exhibit 3 — a paper-reported long portfolio,
        not our invention).
  - Universe (paper): SG, SV, MG, MV, LG, LV = Russell 2000
    Growth/Value (small), Russell Mid-Cap Growth/Value, Russell Top 200
    Growth/Value (large). Monthly data Jan 1969-Dec 2005; results
    Jan 1972-Dec 2005 (34 years; 36-month formation analysis consumes
    the first 3 years). 1969-1996: constructed Chan et al. (2000)
    data; 1997-2005: actual Russell index data. No costs deducted.
  - Validation targets (paper Exhibit 3, Jan 1972-Dec 2005, 408
    months):
      ls_12_1 (Long-Short): annualized return 9.25%, avg monthly
        return 0.85% (t=3.70), ann vol 16.01%, Sharpe 0.20,
        Jensen's alpha 4.43% ann, beta -0.01. Subperiod L/S ann
        returns (Exhibit 6): '72-'75 13.71%, '76-'80 28.57%, '81-'85
        5.80%, '86-'90 3.08%, '91-'95 3.88%, '96-'00 8.42%, '01-'05
        4.31%. Worst calendar year -20.35% (2000), best +50.11%
        (1999).
      top_12_1 (Top): annualized return 18.77%, Sharpe 0.65,
        Jensen's alpha 7.22% ann, beta 1.07, ann vol 19.51%.
        Bottom 12,1: 7.40%/0.07. EW of the six Russell indexes:
        12.42%/0.38; S&P 500: 7.64%/0.10; 30-day T-bill 6.06%.
        Fama-French 3-factor monthly alpha: Top +0.53%, Bottom
        -0.41%, Long-Short +0.45% (t=1.98).
  - Measured (this build, ETF era, Sep 2002-Oct 2026, 290 months,
    0 bps; __main__ prints measured vs published per mode; verified
    by brute-force spot check 2007-10-31 ranking and subperiod
    decomposition, 2026-11-07):
      ls_12_1: CAGR -1.46% (publ +9.25%), mean monthly -0.07%
        (publ +0.85%, t=-0.39 vs publ t=3.70), vol 10.99%
        (16.01%), Sharpe(rf=0) -0.08 (publ 0.20 T-bill-based),
        MaxDD -46.32%, total -29.95%. Subperiod CAGRs: 2002-05
        +0.80%, 2006-10 -4.75%, 2011-15 -4.34%, 2016-20 +3.91%,
        2021-26 -1.86%. Worst years 2021 -22.41%, 2009 -21.35%;
        best 2020 +24.02%.
      top_12_1: CAGR 9.24% (publ 18.77%), mean monthly 0.86%,
        vol 17.15% (19.51%), Sharpe(rf=0) 0.60 (publ 0.65
        T-bill-based), MaxDD -58.28% (GFC peak Jun 2007, trough
        Feb 2009, recovered Mar 2013), total +746.79%. Anchors over
        the same window: EW of the six style ETFs 10.65%, SPY
        11.12%/0.80/-50.78% — the Top leg trails BOTH.
      Diagnostics: top-leg mean monthly 0.86% vs bottom-leg 0.94%
        — the ranking is INVERTED in the ETF era (paper Exhibit 5:
        top 1.60% vs bottom 0.76%). Top allocation IWF 33.1% /
        IWN 16.9% / IWS 16.9% / IWO 15.9% / IWP 9.7% / IWD 7.6%
        (paper: SV 34.1% top); bottom allocation IWN 32.4% /
        IWF 19.7% (paper: LG 32.8%). Avg holding top 3.92 mo
        (paper 5.65), bottom 3.22 mo (paper 6.10) — leadership
        churns faster in the ETF era.
    Verdict: HONEST NEGATIVE. The headline long-short rule loses
    money in the ETF era (-1.46%/yr, mean spread indistinguishable
    from zero, t=-0.39) and the Top long-only leg earns 9.24%/yr —
    about half the paper's 18.77% and below both the equal-weighted
    six-style anchor (10.65%) and SPY (11.12%). The 2002-05 slice
    is also ~flat (+0.80%/yr vs the paper's 2001-05 +4.31%), so the
    gap is not just a window mismatch: the style-momentum edge
    documented for 1972-2005 does not survive into the ETF era on
    these proxies. No parameter was tuned — formation 12 / hold 1
    and the six-style universe are exactly as published.
  - LABELED ASSUMPTIONS (paper silent or data-forced):
    (A1) ETF mapping: Russell 1000 Value/Growth ETFs IWD/IWF stand
      in for the paper's Russell Top 200 Value/Growth (no Top 200
      style ETF exists); Russell Midcap Value/Growth IWS/IWP and
      Russell 2000 Value/Growth IWN/IWO match the paper's mid/small
      indexes by construction. IWP/IWS start Aug 2001, so the common
      ETF panel starts Aug 2001 and the first 12-month formation
      return is Aug 2002 (first holding month Sep 2002).
    (A2) Formation return: 12-month total (price) return through the
      month-end, i.e. price[t-1]/price[t-13] - 1 on month-end closes;
      the paper ranks on "return over that period" without stating
      total vs price return — ETF Adj Close (dividends reinvested)
      is used, so this is a total-return ranking.
    (A3) L/S portfolio return in month t is r_top(t) - r_bottom(t),
      a dollar-neutral spread; equity = cumprod(1 + spread). The
      paper reports the L/S annualized return (9.25%) as the
      geometric compounding of that monthly spread series; the
      0.85% average monthly return is its arithmetic mean.
    (A4) No costs, no short-borrow fee, no T-bill earned on short
      proceeds: the paper likewise deducts no costs and reports no
      borrow estimate.
    (A5) Ties in the 12-month ranking are broken by ticker order
      (deterministic); ties are rare (continuous returns) and the
      paper states no tie-break.
    (A6) Monthly Sharpe here is mean(monthly ret)/std(monthly ret)
      * sqrt(12) with rf = 0, matching this repo's smoke-test
      convention; the paper's Sharpe subtracts the T-bill rate
      (6.06% ann in its window), so the two Sharpes are NOT directly
      comparable — compare CAGR, vol, MaxDD and mean monthly return
      (0.85% for the L/S) instead.

ALGORITHM INTUITION:
  Styles go in and out of fashion for years at a time, and the
  investors who chase them (Barberis-Shleifer positive-feedback
  traders) push the winning style further before it mean-reverts.
  Ranking the six size x value/growth style indexes by their trailing
  12-month return and holding the winner while shorting the loser
  harvests that persistence with a single, diversified, index-level
  trade — no stock picking, no macro model, just last year's relative
  return. The bet: medium-term (8-14 month) style leadership
  persists for one more month, and the spread between the best and
  worst style is wider than the noise in either leg alone. The
  long-only Top leg is the same bet without the short: ride the
  leading style until another one overtakes it (average holding
  ~5.7 months, so the portfolio turns over only about twice a year).

WHEN IT WORKS:
  Persistent style leadership: the 1976-80 stretch (L/S +28.57%/yr)
  and the 1999 growth blow-off (+50.11% L/S calendar year) are the
  archetype — one style dominates for many months, the ranking stays
  put, and the spread compounds. Works when the cross-sectional
  dispersion between styles is large (top vs bottom prior-12m
  returns averaged 28.10% vs 1.12% in the paper) and when the
  leadership is driven by a durable regime (value in the 1970s,
  growth in the late 1990s). The Top leg additionally works whenever
  equities rise broadly, since it is always fully long one style
  (beta ~1.07 in the paper).

WHEN IT DOESN'T:
  Style leadership reversals: the worst L/S calendar year was
  -20.35% in 2000 — the 1999 growth winner became the 2000 loser
  and the 12-month lookback held the wrong style through the turn.
  The 1986-90 window (+3.08%/yr L/S, the weakest 5-year block) shows
  the strategy grinding sideways when no style leads durably and the
  ranking churns. Short-holding (1-month) momentum is exposed to
  month-end noise and to V-reversals: a style that crashes in month
  t is still ranked top on its 12-month return and is held long into
  month t+1. The L/S leg is market-neutral in beta (-0.01) but NOT
  risk-free: 16% annual vol on a spread whose two legs each carry
  ~19% vol, so a bad month can cost several percent with no equity
  cushion.

PAPER-UNIQUE ITEMS:
  - Universe is exactly six indexes: SG, SV, MG, MV, LG, LV
    (Russell 2000 G/V, Russell Mid-Cap G/V, Russell Top 200 G/V).
    No other assets, no cash leg, no market filter.
  - Formation 12 months / holding 1 month ("12,1") is the headline
    because Exhibit 1 peaks there: 0.85%/mo average L/S return
    (t=3.70), the highest cell in the 6 formation x 6 holding grid;
    formation 8-14 months is the consistently strong band and 12,1
    is not always the best in subsamples (endnote 4).
  - Single-index portfolios only: the paper tested holding multiple
    indexes simultaneously but reports single-index only, "due to
    larger momentum and significance relative to multiple index
    holdings" (endnote 3).
  - Performance is monotone in rank: Exhibit 3 Top 18.77% > 2nd
    16.54% > 3rd 13.07% > 4th 9.13% > 5th 7.93% > Bottom 7.40%,
    with Sharpe, Treynor and Jensen's alpha monotone as well — the
    ranking carries information across all six slots, not just the
    extremes.
  - No single style drives it (Exhibit 5): top-leg allocation SV
    34.1% / LG 23.3% / SG 15.4% / MV 12.3% / LV 9.1% / MG 5.9%,
    but the largest return contributor is MG (2.11%/mo), then SG,
    LV, SV. Bottom-leg allocation LG 32.8% / SG 31.1%.
  - Average holding period 5.65 months (top) / 6.10 months
    (bottom) despite monthly re-ranking; longest single holds: LG
    bottom Mar 1976-Apr 1978 (26 months), LG top May 1989-Apr 1991
    (24 months).
  - Risk-adjusted claims: FF3 monthly alpha Top +0.53%, Bottom
    -0.41%, L/S +0.45% (t=1.98); L/S beta -0.01.

DRAWDOWN ANATOMY:
  - Episode: 1999-2000 growth reversal. L/S +50.11% in calendar
    1999 (best year), then -20.35% in 2000 (worst year) [observed,
    paper p. 9]. Mechanism: the 12-month formation window kept
    growth ranked top deep into the dot-com unwind, so the long
    leg rode the collapse while the short leg (value) rallied;
    the 1-month hold re-ranks fast but the 12-month memory is
    slow. Lesson [inferred]: the strategy's worst losses come
    exactly when leadership flips, and the flip is visible only
    after the damage — there is no early-exit rule in the paper.
  - Episode: 1986-1990 grind. L/S +3.08%/yr, the weakest 5-year
    block, with FF3 alpha -2.07% ann [observed, Exhibit 6]. Mechanism:
    no durable style leadership; the ranking churned and the spread
    between top and bottom narrowed. Lesson [inferred]: in a
    leadership vacuum the strategy earns roughly nothing while still
    carrying ~11-16% spread vol.
  - Episode: ETF-era long-short drawdown (this build, measured).
    Peak Oct 2005, trough Sep 2017, depth -46.32%, NEVER recovered
    by Oct 2026 — a 12-year underwater stretch on a spread that
    averages -0.07%/month. Mechanism: the ranking inverted — the
    bottom leg earned 0.94%/month vs the top leg's 0.86%, so the
    spread bled in most subperiods (2006-10 -4.75%/yr, 2011-15
    -4.34%/yr); the two worst years, 2021 (-22.41%) and 2009
    (-21.35%), are leadership-reversal years in which the prior
    year's winner collapsed. Lesson: in the ETF era the 12,1 style
    signal is not merely weaker — it points the wrong way on
    average, and a market-neutral spread with 11% vol and a
    negative drift compounds into a permanent loss of capital.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_styleindexmom.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion).
  - Source paper PDF:
    research/sandbox/data/tibbs_eakins_deshurko_2008_ssrn1276815.pdf
    (SSRN 1276815; CMT-hosted copy of the same 13-page paper).
  - Pinned monthly panel:
    research/sandbox/data/styleindexmom_monthly.csv — written by
    _load_monthly() on first download; set
    STYLEINDEXMOM_REFRESH=1 to re-download and rewrite it.
  - Smoke output: run `python3
    research/sandbox/sandbox_strategy_styleindexmom.py` from the repo
    root; measured vs published stats print per mode, plus the SPY
    anchor, allocation shares and average holding periods.
    Measured (ETF era, Sep 2002-Oct 2026, 290 months, 0 bps;
    run 2026-11-07, pinned panel): ls_12_1 -1.46% CAGR / -0.07%
    mean monthly / 10.99% vol / -0.08 Sharpe(rf=0) / -46.32%
    MaxDD vs published +9.25% / +0.85% / 16.01% / 0.20 (1972-2005);
    top_12_1 9.24% / 0.86% / 17.15% / 0.60 / -58.28% vs published
    18.77% / 19.51% / 0.65; SPY anchor 11.12% / 14.68% / 0.80 /
    -50.78%; EW-6 anchor 10.65%. Verdict: HONEST NEGATIVE —
    see SOURCE.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections; stale docs are worse than no docs; mark "needs review" over wrong.
  Specifically: any change to formation/holding periods, universe mapping
  (A1) or ranking definition (A2/A3) -> PAPER-UNIQUE ITEMS + SOURCE
  validation targets + WHERE TO FIND RESULTS; any change to the data
  source or pinned panel -> SOURCE + WHERE TO FIND RESULTS; new
  validation run -> WHERE TO FIND RESULTS (replace the measured-numbers
  lines with the new run's figures, do not delete the published
  targets). The 1972-2005 published window is NOT reproducible with
  ETFs — never claim a replication of it; the ETF-era comparison is
  in spirit only.
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# Sandbox file lives at <root>/research/sandbox/; repo root is two levels up.
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402  (style parity with library strategies)
from result import AlgoResult  # noqa: E402

# ---------------------------------------------------------------------------
# MODE REGISTRY — ticker roles are per-algorithm; logic reads config, never
# literals. Paper roles: LV/LG = Russell Top 200 Value/Growth (proxied by
# Russell 1000 Value/Growth IWD/IWF, A1), MV/MG = Russell Mid-Cap
# Value/Growth (IWS/IWP), SV/SG = Russell 2000 Value/Growth (IWN/IWO).
# ---------------------------------------------------------------------------
STYLEINDEXMOM_MODE_REGISTRY = {
    "ls_12_1": {
        "label": "Style Index Momentum Long-Short 12,1 (Tibbs et al. 2008)",
        "tickers": {
            "LV": "IWD",
            "LG": "IWF",
            "MV": "IWS",
            "MG": "IWP",
            "SV": "IWN",
            "SG": "IWO",
            "benchmark": "SPY",
        },
        "formation_months": 12,
        "holding_months": 1,
        "long_only": False,
        "citation": (
            "Tibbs, Eakins & DeShurko (2008), SSRN 1276815 — rank six "
            "Russell style indexes by prior 12-month return, long top, "
            "short bottom, hold 1 month; published L/S 9.25%/yr, "
            "0.85%/mo, vol 16.01%, Sharpe 0.20, Jan 1972-Dec 2005."
        ),
    },
    "top_12_1": {
        "label": "Style Index Momentum Top 12,1 long-only (Tibbs et al. 2008)",
        "tickers": {
            "LV": "IWD",
            "LG": "IWF",
            "MV": "IWS",
            "MG": "IWP",
            "SV": "IWN",
            "SG": "IWO",
            "benchmark": "SPY",
        },
        "formation_months": 12,
        "holding_months": 1,
        "long_only": True,
        "citation": (
            "Tibbs, Eakins & DeShurko (2008), SSRN 1276815, Exhibit 3 "
            "Top 12,1 portfolio — long the top-ranked style index only; "
            "published 18.77%/yr, Sharpe 0.65, vol 19.51%, Jan 1972-Dec 2005."
        ),
    },
}

MODE_REGISTRY = STYLEINDEXMOM_MODE_REGISTRY

ROLES = ["LV", "LG", "MV", "MG", "SV", "SG"]
DATA_START = "2001-07-01"  # one extra month so Aug 2001 returns exist
DATA_END = "2026-11-01"  # data through Oct 2026 month-end (Nov is partial)
MONTHLY_CACHE = os.path.join(HERE, "data", "styleindexmom_monthly.csv")


# ---------------------------------------------------------------------------
# Data loading (yfinance; pinned monthly cache; labeled taa_prices fallback)
# ---------------------------------------------------------------------------
def _download_monthly():
    """Monthly Adj Close for the six style ETFs + SPY via yfinance,
    resampled to month-end. Falls back to the repo's shared
    data/taa_prices.csv cache (same Yahoo Finance data) if the
    download fails or comes back empty."""
    tickers = [STYLEINDEXMOM_MODE_REGISTRY["ls_12_1"]["tickers"][r] for r in ROLES] + ["SPY"]
    px = None
    try:
        import yfinance as yf

        raw = yf.download(tickers, start=DATA_START, end=DATA_END, progress=False, auto_adjust=False)
        if raw is not None and len(raw) > 0:
            adj = raw["Adj Close"] if "Adj Close" in raw else raw["Close"]
            px = adj.tz_localize(None) if hasattr(adj.index, "tz_localize") else adj
    except Exception as exc:  # noqa: BLE001 - network failure -> labeled fallback
        print(f"  [styleindexmom] yfinance download failed ({exc}); using taa_prices.csv fallback.")
        px = None
    if px is None or len(px) == 0:
        cache = os.path.join(REPO, "data", "taa_prices.csv")
        df = pd.read_csv(cache, index_col=0, parse_dates=True, usecols=["Date"] + tickers)
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()].sort_index()
        df.index = df.index.tz_localize(None)
        px = df.loc[DATA_START:DATA_END]
    m = px.resample("ME").last()
    m.index = m.index.tz_localize(None)
    return m


def _load_monthly():
    """Monthly closes -> (ret, spy_ret).

    Panel is PINNED to research/sandbox/data/styleindexmom_monthly.csv
    once downloaded (set STYLEINDEXMOM_REFRESH=1 to re-download and
    rewrite the cache) so reruns are bit-identical. Returns are
    month-end to month-end total returns (Adj Close). The panel runs
    Aug 2001-Oct 2026; the first 12-month formation return is Aug
    2002 and the first holding month is Sep 2002 (A1).
    """
    if os.path.exists(MONTHLY_CACHE) and os.environ.get("STYLEINDEXMOM_REFRESH") != "1":
        m = pd.read_csv(MONTHLY_CACHE, index_col=0, parse_dates=True)
        m.index = pd.to_datetime(m.index)
    else:
        m = _download_monthly()
        os.makedirs(os.path.dirname(MONTHLY_CACHE), exist_ok=True)
        m.to_csv(MONTHLY_CACHE)
    ret = m.pct_change(fill_method=None)
    return ret


# ---------------------------------------------------------------------------
# Signal: rank six style ETFs by prior-12m return at each month-end
# ---------------------------------------------------------------------------
def _compute_signal(ret_styles, formation_months=12):
    """Return (top, bottom, mom12) indexed by month-end.

    mom12[t] is the 12-month total return through month-end t. The
    portfolio held during month t+1 is ranked on mom12[t]: top[t] is
    the best style, bottom[t] the worst. No lookahead: the ranking
    uses only closes through t.
    """
    mom12 = (1.0 + ret_styles).rolling(formation_months).apply(np.prod, raw=True) - 1.0
    # Rank only on months where ALL six formation returns are defined
    # (idxmax/idxmin skip NaN by default, which would silently rank a
    # 4-style subset in the first months before IWP/IWS have 12 months).
    mom12_valid = mom12.dropna()
    top = mom12_valid.idxmax(axis=1)
    bottom = mom12_valid.idxmin(axis=1)
    return top, bottom, mom12


def _avg_holding_period(picks):
    """Mean run length (months) of consecutive identical picks."""
    if len(picks) == 0:
        return float("nan")
    # mean run length = n months / n runs
    n_runs = 1 + int(sum(1 for a, b in zip(picks[:-1], picks[1:], strict=False) if a != b))
    return len(picks) / n_runs


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class StyleIndexMom(Algo):
    """Tibbs, Eakins & DeShurko (2008) style-index momentum (sandbox).

    Monthly: at each month-end rank the six style ETFs by prior
    12-month return; hold the top-ranked (long-only mode) or long
    the top and short the bottom (long-short mode) for the next
    month. See module docstring for the full spec.
    """

    SELF_LOADING = True

    def __init__(self, mode="ls_12_1", **kwargs):
        super().__init__(min_history_days=0, **kwargs)
        self.mode = mode.lower()
        if self.mode not in STYLEINDEXMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown StyleIndexMom mode: {mode}")
        self.config = STYLEINDEXMOM_MODE_REGISTRY[self.mode]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "StyleIndexMom":
        key = mode.lower()
        if key not in STYLEINDEXMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown StyleIndexMom mode: {key}")
        kwargs.pop("mode", None)
        return StyleIndexMom(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        cfg = self.config
        tickers = cfg["tickers"]
        styles = [tickers[r] for r in ROLES]
        ret = _load_monthly()
        ret_s = ret[styles]
        spy_ret = ret[tickers["benchmark"]]

        top, bottom, mom12 = _compute_signal(ret_s, cfg["formation_months"])
        # Position held during month t is ranked on mom12 at t-1.
        top_h = top.shift(1)
        bottom_h = bottom.shift(1)
        valid = mom12.notna().all(axis=1) & ret_s.notna().all(axis=1)
        # First valid holding month is the month after the first
        # complete 12-month formation window (Sep 2002).
        valid = valid & top_h.notna() & bottom_h.notna()
        idx = ret_s.index[valid]
        r_top = pd.Series([ret_s.loc[d, top_h.loc[d]] for d in idx], index=idx)
        r_bot = pd.Series([ret_s.loc[d, bottom_h.loc[d]] for d in idx], index=idx)
        if cfg["long_only"]:
            port_ret = r_top.rename("ret")
        else:
            port_ret = (r_top - r_bot).rename("ret")
        equity = (1.0 + port_ret).cumprod()

        # RUNNER ENCODING (corraccel precedent): the runner recomputes
        # returns from B/X with no cost term, so run() returns a
        # synthetic single-column B/X (B = 1.0 on the mode column,
        # X = 1 + net monthly return). A leading flat row at the last
        # pre-signal date makes AlgoResult's B.shift(1) reproduce the
        # standalone equity exactly (first-row return is 0: no position
        # held yet). 0 bps costs, so gross = net.
        col = self.mode.upper()
        first_day = port_ret.index[0]
        prev_idx = ret_s.index[ret_s.index < first_day]
        first_dec = prev_idx[-1] if len(prev_idx) else first_day
        x_idx = pd.Index([first_dec]).append(port_ret.index)
        x_vals = np.r_[1.0, (1.0 + port_ret).to_numpy()]
        X_r = pd.DataFrame({col: x_vals}, index=x_idx)
        B_r = pd.DataFrame(1.0, index=x_idx, columns=[col])
        res = AlgoResult(X_r, B_r, initial_wealth=1.0)
        res.port_ret = port_ret
        res.top_pick = top_h.loc[idx]
        res.bottom_pick = bottom_h.loc[idx]
        res.r_top = r_top
        res.r_bottom = r_bot
        res.spy_ret = spy_ret.loc[idx]
        res.equity_curve = equity
        self._last_result = res
        return res


__all__ = ["StyleIndexMom", "STYLEINDEXMOM_MODE_REGISTRY", "MODE_REGISTRY"]


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------
def _stats(port_ret):
    """Monthly stats. Sharpe is arithmetic-mean based, rf=0 (A6 —
    matches this repo's smoke-test convention; the paper's Sharpe
    subtracts the T-bill rate). Calmar = CAGR/|MaxDD|."""
    n = len(port_ret)
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
    vol = float(port_ret.std() * np.sqrt(12.0))
    sharpe = float(port_ret.mean() / port_ret.std() * np.sqrt(12.0)) if port_ret.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    calmar = cagr / abs(maxdd) if maxdd < 0 else float("nan")
    return {
        "n": n,
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "calmar": calmar,
        "total": float(eq.iloc[-1] - 1.0),
        "final": float(eq.iloc[-1]),
        "mean_mo": float(port_ret.mean()),
    }


def _worst_drawdowns(port_ret, top=3):
    """Return the top drawdown episodes (peak date, trough date, depth,
    recovery date or None if not recovered by end of sample)."""
    eq = (1.0 + port_ret).cumprod()
    peak = eq.cummax()
    dd = eq / peak - 1.0
    episodes = []
    in_dd = False
    start = None
    for date, val in dd.items():
        if val < 0 and not in_dd:
            in_dd = True
            start = date
            trough = date
            depth = val
        elif in_dd:
            if val < depth:
                depth = val
                trough = date
            if val == 0:
                episodes.append((start, trough, depth, date))
                in_dd = False
    if in_dd:
        episodes.append((start, trough, depth, None))
    episodes.sort(key=lambda e: e[2])
    return episodes[:top]


if __name__ == "__main__":
    PUBLISHED = {
        # Exhibit 3, Jan 1972-Dec 2005. Sharpe here subtracts the
        # T-bill (A6) so it is NOT comparable to our rf=0 Sharpe;
        # compare CAGR / vol / MaxDD / mean monthly instead.
        "ls_12_1": {"cagr": 0.0925, "mean_mo": 0.0085, "vol": 0.1601, "sharpe": 0.20},
        "top_12_1": {"cagr": 0.1877, "vol": 0.1951, "sharpe": 0.65},
    }

    print("Tibbs, Eakins & DeShurko (2008) Style Index Momentum — sandbox smoke test (monthly, 0 bps)")
    print("ETF era only (IWP/IWS start Aug 2001); published window 1972-2005 is NOT reproducible with ETFs.")
    _spy_first = None
    for _mode in STYLEINDEXMOM_MODE_REGISTRY:
        _algo = StyleIndexMom.from_registry(_mode)
        _res = _algo.run()
        _st = _stats(_res.port_ret)
        _w0d = _res.port_ret.index[0].date()
        _w1d = _res.port_ret.index[-1].date()
        print(f"\n{_mode}  window {_w0d} -> {_w1d} (n={_st['n']} months)")
        print(
            f"  ours     : CAGR={_st['cagr']:6.2%} Total={_st['total']:7.2%} MeanMo={_st['mean_mo']:6.2%} "
            f"Vol={_st['vol']:5.2%} Sharpe(rf=0)={_st['sharpe']:5.2f} MaxDD={_st['maxdd']:7.2%} Calmar={_st['calmar']:4.2f}"
        )
        _pub = PUBLISHED.get(_mode)
        if _pub is not None:
            _pub_line = (
                f"  published: CAGR={_pub['cagr']:6.2%} Vol={_pub['vol']:5.2%} Sharpe(T-bill)={_pub['sharpe']:5.2f}"
            )
            if "mean_mo" in _pub:
                _pub_line += f" MeanMo={_pub['mean_mo']:6.2%}"
            _pub_line += " (1972-2005, Russell indexes, NOT the same window/universe)"
            print(_pub_line)
        print(
            f"  equity check: AlgoResult final={_res.equity.iloc[-1]:.4f} vs standalone={_st['final']:.4f} (must match)"
        )
        _alloc_top = _res.top_pick.value_counts(normalize=True).sort_index()
        _alloc_bot = _res.bottom_pick.value_counts(normalize=True).sort_index()
        print(f"  top allocation: {', '.join(f'{k}={v:.1%}' for k, v in _alloc_top.items())}")
        print(f"  bottom allocation: {', '.join(f'{k}={v:.1%}' for k, v in _alloc_bot.items())}")
        print(
            f"  avg holding: top={_avg_holding_period(_res.top_pick.tolist()):.2f} mo "
            f"(paper 5.65), bottom={_avg_holding_period(_res.bottom_pick.tolist()):.2f} mo (paper 6.10)"
        )
        for _s, _t, _d, _r in _worst_drawdowns(_res.port_ret):
            print(
                f"  drawdown : peak {_s.date()} trough {_t.date()} depth {_d:6.2%} recovered "
                f"{_r.date() if _r is not None else 'not by end of sample'}"
            )
        _spy_first = _res.port_ret.index[0]
    # SPY anchor over the same window.
    _ret = _load_monthly()
    _spy = _ret["SPY"].loc[_spy_first:]
    _st = _stats(_spy)
    print(f"\nSPY anchor window {_spy.index[0].date()} -> {_spy.index[-1].date()} (n={_st['n']} months)")
    print(
        f"  ours     : CAGR={_st['cagr']:6.2%} Total={_st['total']:7.2%} Vol={_st['vol']:5.2%} "
        f"Sharpe(rf=0)={_st['sharpe']:5.2f} MaxDD={_st['maxdd']:7.2%} Calmar={_st['calmar']:4.2f}"
    )
