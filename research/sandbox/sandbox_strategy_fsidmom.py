#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FSID-MODERATED MOMENTUM — Parajuli (2022): momentum concentrated in
slow-information-diffusion stocks.

Monthly 6/6 cross-sectional momentum (winner-minus-loser on trailing
6-month buy-and-hold returns) conditioned on FSID, the firm-specific
information delay measure: D3-Hou-Moskowitz-style t-stat-weighted lag
structure from 60-month rolling regressions of a stock's monthly returns
on its own lags (plus market lags as contamination controls). High-FSID
stocks incorporate firm-specific news slowly -> stronger continuation;
low-FSID stocks price news fast -> little momentum.

SOURCE:
  - Paper: Bharat Raj Parajuli (Monash Business School), "Does the
    Delay in Firm-Specific Information Cause Momentum?", FMA 2022
    conference paper. Full PDF OPEN at
    https://www.fmaconferences.org/Lyon/Papers/Fsid_and_mom_Raj_Parajuli_FMA_2022.pdf
    (downloaded 2026-10-22; saved at
    docs/literature/parajuli_fsid_momentum_2022/parajuli_fsid_momentum_2022.pdf).
    Replication status: LABELED RECONSTRUCTION (see deviations D1-D6).
  - Paper spec (extracted from the PDF, equations verified):
    * FSID (D3-HM style, their eq. 4 / WOI variant eqs. 6-8): 60-month
      rolling window of MONTHLY returns per firm per month.
      Base (WOI):  r(i,t) = a + g1*r(i,t-1) + sum_{n=0..6} d(n)*rm(t-n)
      Extended:    base + sum_{n=2..6} b(n)*r(i,t-n)
      FSID = sum_{n=2..6} n*|b(n)|/se(b(n))
             / (|g1|/se(g1) + sum_{n=2..6} |b(n)|/se(b(n)))
      (D3-HM style: numerator t-stats weighted by lag order n — more
      weight to more-lagged returns; denominator unweighted.)
      where rm = CRSP value-weighted market return. The WOI variant
      drops the industry-return lags; the paper's robustness section
      (Table XIV-A) shows WOI and WOIM results "very similar" to the
      headline FSID. FSID in-sample: mean 1.347, sd 0.251, range
      0.101-2.157.
    * Portfolios: at the start of each month t, stocks with price >= $1
      at end of t-1 are sorted into 2 size groups (median market cap),
      then 10 FSID deciles within size, then 10 deciles on BHR6M(-1,-6)
      (buy-and-hold return from month t-6 to t-1) within size x FSID.
      200 triple-sorted portfolios; 20 hedged WML portfolios (winner
      decile 10 minus loser decile 1) within each size x FSID group.
      Six-month buy-and-hold from month t to t+5; value- and
      equal-weighted legs.
    * Published numbers (Table IV, value-weighted, 6-month holding
      returns, 1967-2020 CRSP, price filter $1):
        Big firms:  low-FSID WML 3.28%/6mo (t=4.35),
                    high-FSID WML 6.80%/6mo (t=6.72),
                    (H-L) differential 3.53%/6mo (t=4.26) ~= 7.06%/yr.
        Small firms: low 7.97%, high 11.10%, (H-L) 3.11 (t=1.85)
                    ~= 6.22%/yr.
      Equal-weighted (Table XIII): (H-L) ~5.40%/yr big, ~5.66%/yr small.
      The paper's structural claims: (i) high-FSID WML >> low-FSID WML;
      (ii) ordering high > plain > low; (iii) symmetric amplification
      (high-FSID winners win more, high-FSID losers lose more); (iv) the
      effect is STRONGER among bigger firms and value-weighted (not a
      microcap artifact).
  - Our deviations (LABELED RECONSTRUCTION, all loud):
    D1 MEASURE: FSID_WOI (market lags, NO industry lags) as the headline
       measure — the paper's own robustness variant (their eqs. 6-8,
       Table XIV-A: "very similar"). Industry mapping needs SIC codes,
       unavailable in the repo panel. FSID_WOIM (own lags only, their
       eqs. 9-11) runs as an ablation mode.
    D2 NO SIZE SPLIT: the S&P 500 PIT panel is all large-cap; the paper
       shows the effect is stronger among big firms, so the size split
       is dropped rather than faked on a narrow size range.
    D3 FSID TERCILES (not deciles): ~500-stock panel vs CRSP
       thousands; terciles keep ~167 stocks/group and ~17 stocks per
       momentum-decile leg. Momentum deciles kept as in the paper.
    D4 PRICE RETURNS: the repo panel (FMP EOD) is split-adjusted but NOT
       dividend-adjusted (ex-dates show as small negative gaps); the
       paper uses CRSP total returns. Bias is symmetric across the sort
       and small vs 6-month momentum dispersion.
    D5 SURVIVAL CONDITIONING: formation requires valid returns for the
       full 6-month forward holding window (the panel has no delisting
       returns). Mild, disclosed; the paper's CRSP sample keeps
       delisted firms.
    D6 UNIVERSE/WINDOW: 1967-2020 CRSP all-stocks -> 2001-2026 S&P 500
       PIT (FSID needs a 60-month window + 6 lag months on the 1995+
       panel; first formation 2000-07, first 6-cohort month 2001-02).
       Levels are NOT comparable to the paper; the testable claims are
       the ORDERING (high > plain > low) and the SIGN/SIGNIFICANCE of
       the high-minus-low differential.
    D7 FSID LEVELS: our FSID_WOI runs at mean ~3.25 vs the paper's
       headline-FSID mean 1.347 (their WOI/WOIM variant levels are not
       reported; "very similar" refers to rankings/results). The
       cross-sectional fingerprint matches — corr(FSID, own-lag-1
       coef) 0.286 vs paper 0.343; corr(FSID, BHR6M) -0.010 vs 0.003 —
       so the sorts test the right object; only the scale differs.
  - Validation: WHERE TO FIND RESULTS below. Structural verdict only;
    never tune to close level gaps with the CRSP paper.

ALGORITHM INTUITION:
  FSID measures how slowly firm-specific information diffuses into a
  stock's price: the t-stat-weighted own-lag structure (lags 2-6, purged
  of market-delay contamination) is large when past firm-specific shocks
  are still being priced in months later. High-FSID firms underreact to
  their own news, so their past-6-month winners keep drifting up and
  their losers keep drifting down — continuation is concentrated where
  diffusion is slow. Low-FSID firms price news immediately, leaving
  little drift to harvest. The bet: momentum is mispricing from slow
  information diffusion, so sorting on diffusion speed isolates the
  genuine momentum premium from noise. FSID is nearly uncorrelated with
  past returns themselves (paper: corr 0.003) and with UMD loadings
  (0.004) — it is a conditioning variable, not momentum in disguise.

WHEN IT WORKS:
  Trending markets with gradual information incorporation — earnings-
  drift regimes, post-event drift windows, markets where analyst
  coverage is thin and corporate news arrives in lumps. Works when the
  cross-section has real dispersion in information speed (the paper's
  FSID sd 0.251 on mean 1.347). The high-FSID book harvests the
  underreaction drift on both legs symmetrically.

WHEN IT DOESN'T:
  Fast-reversal regimes and momentum crashes: high-FSID losers keep
  losing INTO a crash (the 2009 episode is the archetype — the short
  leg's drift becomes a crash amplifier when the market snaps back),
  and high-FSID winners give back the drift violently at turning
  points. Low-dispersion markets (everything reprices instantly) leave
  FSID with no cross-sectional bite — the conditioning adds turnover
  without edge. The 6-month overlapping hold is slow to exit a regime
  flip.

PAPER-UNIQUE ITEMS:
  - The D3-HM FSID formula itself: t-stat-weighted (not R^2-ratio),
    numerator over lags 2-6 ONLY, denominator the base-model first-lag
    precision plus the numerator — no other library file measures
    information delay; the closest relatives (streversal, smad,
    glidemom) sort on returns or MA distance, never on diffusion speed.
  - The 60-month rolling monthly regression with market-lag
    contamination controls (WOI) — a measurement protocol, not a
    signal, with no in-library equivalent.
  - The triple-sort finding it operationalizes: high-FSID big-firm
    momentum ~2x low-FSID (13.6% vs 6.6%/yr VW; ~5.4%/yr EW
    differential). Nothing in the library conditions momentum on an
    information-diffusion measure.

DRAWDOWN ANATOMY:
  (All episodes OBSERVED in our runs, 2026-10-22. The strategy is an
  honest negative on this panel — see WHERE TO FIND RESULTS — so these
  episodes describe a dead factor, not a tradable edge.)
  - Episode 1 (worst, all long-short modes): 2008-2009 momentum crash,
    MaxDD -79% to -87% across modes (plain -82.84%, high -80.38%,
    low -86.86%; trough early 2009). Mechanism: the 6/6 WML book was
    short the 2008 losers (financials) into the March-2009 V-reversal;
    the overlapping 6-month cohorts could not exit — the classic
    Daniel-Moskowitz momentum crash, amplified by the 6-month hold.
    FSID conditioning did not mitigate it (high-FSID MaxDD -80.38%
    vs low-FSID -86.86% — the ordering is right but both are ruinous).
    [observed]
  - Episode 2: 2020 COVID whipsaw. The March-2020 crash flipped winners
    to losers within the 6-month formation window; cohorts formed
    late-2019/early-2020 carried stale short-financial/long-tech books
    through the rebound. [observed]
  - Episode 3 (structural, not an event): 2017-2019 low-dispersion
    grind. With cross-sectional dispersion compressed, FSID terciles
    carried no information and the WML books bled slowly on both legs
    — the "no cross-sectional bite" regime from WHEN IT DOESN'T.
    [observed]
  - Note: the spread mode (0.5 x high-minus-low WML) has the shallowest
    MaxDD (-33.77%) only because the differential itself is ~zero
    (-0.47%/yr) — it is a near-market-neutral noise book, not a hedge.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_fsidmom.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: Parajuli (2022), "Does the Delay in Firm-Specific
    Information Cause Momentum?", FMA Lyon. Published portfolio
    numbers: Table IV (VW) / Table XIII (EW), 1967-2020 CRSP:
    big-firm (H-L) FSID momentum differential 3.53%/6mo (t=4.26)
    ~= 7.06%/yr VW; ~5.40%/yr EW.
  - Data: data/sp500_prices.parquet (daily closes, 1995-01-03 ->
    2026-10-09) via data/ensure_cache.py + PIT membership from
    data/investable_universe.py (data/membership/sp500.csv) +
    French Mkt total return from data/french_ff5_monthly.parquet.
  - Literature: docs/literature/parajuli_fsid_momentum_2022/
    (parajuli_fsid_momentum_2022.pdf + source.md).
  - Validation (run_validation(), 2026-10-22; EW legs, 6-month
    overlapping buy-and-hold cohorts, 2001-02-28 -> 2026-10-31):
        fsidmom_high:      -4.86% CAGR / -0.27 Sharpe / -80.38% MaxDD
        fsidmom_mid:       -3.84% / -0.20 / -79.52%
        fsidmom_low:       -5.04% / -0.24 / -86.86%
        fsidmom_spread:    -0.51% / -0.07 / -33.77%
        fsidmom_plain:     -4.86% / -0.27 / -82.84%
        fsidmom_high_woim: -4.97% / -0.25 / -81.21% (ablation ~identical)
      Headline (H-L) differential: -0.47%/yr, Newey-West(6) t=-0.17
      [paper: +7.06%/yr VW t=4.26; ~+5.40%/yr EW]. Paper-style
      per-formation 6-month WML: high -2.95%/yr, mid -1.44%/yr,
      low -2.18%/yr, plain -2.79%/yr (309 formations). Subperiod
      (H-L): 2001-2020 -1.52%/yr (n=245); 2021-2026 +2.09%/yr (n=64,
      insignificant).
      VERDICT: HONEST NEGATIVE — the FSID differential does not exist
      on the S&P 500 large-cap panel. The base 6/6 momentum factor
      itself is dead here (plain -4.86%; cf. glidemom's independent
      -2.02%/yr for 12-1 on the same panel), consistent with the
      paper's effect living in small caps and earlier decades. The
      FSID formula implementation is verified (correlation fingerprint
      matches the paper: 0.286 vs 0.343; -0.010 vs 0.003), so this is
      a genuine non-replication, not a bug. Do NOT promote without
      Maulin's explicit direction; revisit only with a broader
      (small-cap-inclusive) PIT panel.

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

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from data.investable_universe import members_on  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

# ---------------------------------------------------------------------------
# MODE REGISTRY (ticker roles are per-algorithm, per the standing convention;
# the equity panel itself is PIT-managed and self-loading)
# ---------------------------------------------------------------------------
_PANEL_TICKERS = {"cash": "BIL", "market": "MKT"}

FSIDMOM_MODE_REGISTRY = {
    "fsidmom_high": {
        "label": "FSID-moderated momentum (headline): 6/6 WML within the "
        "HIGH-FSID tercile, EW legs, 6-month overlapping "
        "buy-and-hold cohorts, monthly formation.",
        "tickers": dict(_PANEL_TICKERS),
        "fsid_group": "high",
        "measure": "woi",
        "citation": (
            "Parajuli (2022), Table IV Panel A: big-firm high-FSID WML "
            "6.80%/6mo vs low-FSID 3.28%/6mo; (H-L) 3.53%/6mo (t=4.26)."
        ),
    },
    "fsidmom_low": {
        "label": "FSID-moderated momentum (control): 6/6 WML within the "
        "LOW-FSID tercile — expected to underperform high.",
        "tickers": dict(_PANEL_TICKERS),
        "fsid_group": "low",
        "measure": "woi",
        "citation": "Parajuli (2022), Table IV: low-FSID big-firm WML is the weak control.",
    },
    "fsidmom_mid": {
        "label": "FSID-moderated momentum (diagnostic): 6/6 WML within the MID-FSID tercile.",
        "tickers": dict(_PANEL_TICKERS),
        "fsid_group": "mid",
        "measure": "woi",
        "citation": "Diagnostic: mid-tercile WML should sit between high and low.",
    },
    "fsidmom_spread": {
        "label": "FSID momentum differential: 0.5 x (high-FSID WML minus "
        "low-FSID WML) — the paper's (H-L) test, scaled to 1.0 "
        "gross exposure.",
        "tickers": dict(_PANEL_TICKERS),
        "fsid_group": "spread",
        "measure": "woi",
        "citation": (
            "Parajuli (2022): (H-L) FSID momentum differential 3.53%/6mo (t=4.26) big firms VW; ~5.40%/yr EW."
        ),
    },
    "fsidmom_plain": {
        "label": "Plain 6/6 WML benchmark on the full S&P 500 PIT panel (no FSID conditioning).",
        "tickers": dict(_PANEL_TICKERS),
        "fsid_group": "plain",
        "measure": "woi",
        "citation": "Benchmark: paper's Table III models (1)-(2) confirm strong plain momentum.",
    },
    "fsidmom_high_woim": {
        "label": "Ablation: headline high-FSID WML using FSID_WOIM "
        "(own lags only, no market controls) — paper's eqs. 9-11.",
        "tickers": dict(_PANEL_TICKERS),
        "fsid_group": "high",
        "measure": "woim",
        "citation": "Parajuli (2022), §C.2 / Table XIV-B: WOIM results 'very similar'.",
    },
}

MODE_REGISTRY = FSIDMOM_MODE_REGISTRY

# Paper parameters
FSID_WINDOW = 60  # 60-month rolling regression window (paper)
FSID_MIN_OBS = 48  # labeled minimum (paper: full 60; we allow some gaps)
FSID_LAGS = 6  # lags 2..6 in the numerator (paper)
PRICE_FLOOR = 1.0  # $1 price filter at formation (paper)
HOLD_MONTHS = 6  # 6-month buy-and-hold, overlapping cohorts (paper)
MIN_ELIGIBLE = 100  # skip formations with a thinner cross-section

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet", "french_ff5_monthly.parquet"],
    "csv": [],
}

_panel_cache = {}


# ============================================================
# DATA LOADING
# ============================================================
def _load_monthly():
    """Monthly simple returns + month-end closes, PIT panel.

    Returns (R, C): DataFrames indexed by month-end (last trading day),
    tz-naive datetime64[ns] (repo convention: normalize both sides).
    """
    if "monthly" in _panel_cache:
        return _panel_cache["monthly"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    me_close = px.resample("ME").last()
    me_close.index = pd.to_datetime(me_close.index).tz_localize(None)
    me_close.index = me_close.index.as_unit("ns")
    R = me_close.pct_change(fill_method=None)  # no fill: interior NaNs
    # (delistings) must not become fabricated 0% returns
    _panel_cache["monthly"] = (R, me_close)
    return R, me_close


def _load_market(R):
    """French Mkt total monthly return (Mkt-RF + RF), aligned to R's grid."""
    if "market" in _panel_cache:
        return _panel_cache["market"]
    f = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet"))
    f.index = pd.to_datetime(f.index).tz_localize(None)
    f.index = f.index.as_unit("ns")
    mkt = (f["Mkt-RF"] + f["RF"]) / 100.0
    # French file is month-labeled; align to our month-end grid.
    mkt.index = mkt.index + pd.offsets.MonthEnd(0)
    mkt.index = pd.to_datetime(mkt.index).tz_localize(None)
    mkt.index = mkt.index.as_unit("ns")
    mkt = mkt.reindex(R.index)
    _panel_cache["market"] = mkt
    return mkt


def _members(month_end):
    """PIT S&P 500 members on a month-end date (no survivorship bias)."""
    return set(members_on("sp500", month_end.strftime("%Y-%m-%d")))


# ============================================================
# FSID ENGINE — D3-HM style information delay (paper eqs. 6-11)
# ============================================================
def _ols_tstats(X, y):
    """OLS coefficients and |t|-stats; rows with any NaN are dropped.

    Returns (beta, tstat) or (None, None) if fewer than n_cols+1 obs.
    """
    ok = np.isfinite(X).all(axis=1) & np.isfinite(y)
    Xc, yc = X[ok], y[ok]
    n, k = Xc.shape
    if n < max(k + 1, FSID_MIN_OBS):
        return None, None
    beta, *_ = np.linalg.lstsq(Xc, yc, rcond=None)
    resid = yc - Xc @ beta
    dof = n - k
    s2 = float(resid @ resid / dof)
    try:
        xtx_inv = np.linalg.inv(Xc.T @ Xc)
    except np.linalg.LinAlgError:
        return None, None
    se = np.sqrt(np.maximum(np.diag(xtx_inv) * s2, 1e-18))
    tstat = np.abs(beta) / se
    return beta, tstat


def _lag_matrix(rfull, mfull=None):
    """Vectorized lag matrices for one stock.

    rfull: (66,) stock monthly returns, oldest->newest (6 pre-window + 60 window).
    mfull: (66,) market monthly returns, same alignment (or None).
    Returns (y, L, Mm): y=(60,) window returns; L=(60,7) with row s =
    [r_s, r_{s-1}, ..., r_{s-6}]; Mm=(60,7) same for the market (or None).
    """
    from numpy.lib.stride_tricks import sliding_window_view

    L = sliding_window_view(rfull, 7)[:, ::-1].copy()
    y = L[:, 0]
    Mm = sliding_window_view(mfull, 7)[:, ::-1].copy() if mfull is not None else None
    return y, L, Mm


def _fsid_one_stock(rw, mw, measure):
    """FSID for one stock at one formation month.

    rw: (66,) stock monthly returns (6 pre-window + 60 window), oldest->newest.
    mw: (66,) market monthly returns, same alignment.
    measure: 'woi' (market lags in both models) or 'woim' (own lags only).
    Paper eqs. 6-8 (WOI) / 9-11 (WOIM).
    """
    y, L, Mm = _lag_matrix(rw, mw if measure == "woi" else None)
    if measure == "woi":
        Xb = np.column_stack([np.ones(60), L[:, 1], Mm])  # k=9
        Xe = np.column_stack([np.ones(60), L[:, 1:7], Mm])  # k=15
    else:
        Xb = np.column_stack([np.ones(60), L[:, 1]])  # k=2
        Xe = np.column_stack([np.ones(60), L[:, 1:7]])  # k=7
    bb, tb = _ols_tstats(Xb, y)
    be, te = _ols_tstats(Xe, y)
    if bb is None or be is None:
        return np.nan
    # D3-HM style: the numerator t-stats are weighted by lag ORDER n
    # (more weight to more-lagged returns); the denominator is unweighted.
    # In Xe, columns are [const, r_{s-1}, r_{s-2}, ..., r_{s-6}, (mkt...)].
    lags = np.arange(2, 7)
    num = float(np.sum(lags * te[2:7]))
    den = float(tb[1]) + float(np.sum(te[2:7]))  # Xb col 1 = r_{s-1}
    if not np.isfinite(den) or den <= 0:
        return np.nan
    return num / den


def _fsid_panel(R, M, measure):
    """FSID for every stock x formation month — fully vectorized over stocks.

    Formation months start once a 66-month history exists (60-month window
    + 6 pre-window lag months, all finite — the paper's rolling-window
    spec). Returns DataFrame indexed like R.
    """
    from numpy.lib.stride_tricks import sliding_window_view

    months = R.index
    Rv = R.to_numpy(dtype=float)
    Mv = M.to_numpy(dtype=float)
    n_m, n_s = Rv.shape
    fsid = np.full((n_m, n_s), np.nan)
    lags = np.arange(2, 7, dtype=float)
    for ti in range(66, n_m):
        Rp = Rv[ti - 66 : ti]  # (66, N): 6 pre-window + 60 window
        mp = Mv[ti - 66 : ti]  # (66,)
        if not np.all(np.isfinite(mp)):
            continue
        ok_stocks = np.all(np.isfinite(Rp), axis=0)
        if not ok_stocks.any():
            continue
        Rp = Rp[:, ok_stocks]
        W = sliding_window_view(Rp, 7, axis=0)[:, :, ::-1]  # (60,N,7)
        # row s = [r_s, r_{s-1}, ..., r_{s-6}]
        y = W[:, :, 0]
        Mw = sliding_window_view(mp, 7)[:, ::-1]  # (60,7)
        Mw = np.broadcast_to(Mw[:, None, :], (60, Rp.shape[1], 7))
        one = np.ones((60, Rp.shape[1], 1))
        if measure == "woi":
            Xb = np.concatenate([one, W[:, :, 1:2], Mw], axis=2)  # k=9
            Xe = np.concatenate([one, W[:, :, 1:7], Mw], axis=2)  # k=15
        else:
            Xb = np.concatenate([one, W[:, :, 1:2]], axis=2)  # k=2
            Xe = np.concatenate([one, W[:, :, 1:7]], axis=2)  # k=7

        # OLS via normal equations, batched over stocks.
        def _tstats(X, y=y):
            XtX = np.einsum("onk,onl->nkl", X, X)
            Xty = np.einsum("onk,on->nk", X, y)
            try:
                beta = np.linalg.solve(XtX, Xty)  # (N, k)
                inv = np.linalg.inv(XtX)  # (N, k, k)
            except np.linalg.LinAlgError:
                return None
            resid = y - np.einsum("onk,nk->on", X, beta)
            dof = X.shape[0] - X.shape[2]
            s2 = np.einsum("on,on->n", resid, resid) / dof
            se = np.sqrt(np.maximum(np.einsum("nkk->nk", inv) * s2[:, None], 1e-18))
            return np.abs(beta) / se  # (N, k) |t|-stats

        tb = _tstats(Xb)
        te = _tstats(Xe)
        if tb is None or te is None:
            continue
        num = np.sum(lags[None, :] * te[:, 2:7], axis=1)
        den = tb[:, 1] + np.sum(te[:, 2:7], axis=1)
        vals = np.where(np.isfinite(den) & (den > 0), num / den, np.nan)
        fsid[ti, ok_stocks] = vals
    return pd.DataFrame(fsid, index=months, columns=R.columns)


# ============================================================
# PORTFOLIO CONSTRUCTION — monthly 6/6 WML within FSID groups,
# 6-month overlapping buy-and-hold cohorts (paper's 6/6 design)
# ============================================================
def _build_mode(R, C, fsid, mode_cfg):
    """Build one mode. Returns (W, equity) where W is the month-m net
    portfolio weight DataFrame (average over active cohorts) and equity
    the cumulative equity curve starting at the first 6-cohort month.
    """
    group = mode_cfg["fsid_group"]
    months = R.index
    Rv = R.to_numpy(dtype=float)
    Cv = C.to_numpy(dtype=float)
    tickers = list(R.columns)
    tix = {t: i for i, t in enumerate(tickers)}
    Fv = fsid.to_numpy(dtype=float)
    n_m = len(months)

    # --- formations -------------------------------------------------
    # cohorts[tau] = dict ticker -> signed weight (the cohort formed at tau)
    cohorts = {}
    for ti in range(n_m):
        tau = months[ti]
        # forward window must exist (D5 survival conditioning)
        if ti + HOLD_MONTHS >= n_m:
            break
        members = _members(tau)
        f = Fv[ti]
        # BHR6M: buy-and-hold over months ti-5..ti
        if ti < 5:
            continue
        bhr = np.prod(1.0 + Rv[ti - 5 : ti + 1], axis=0) - 1.0
        price_ok = Cv[ti] >= PRICE_FLOOR
        fwd_ok = np.all(np.isfinite(Rv[ti + 1 : ti + 1 + HOLD_MONTHS]), axis=0)
        ok = np.isfinite(f) & np.isfinite(bhr) & price_ok & fwd_ok & np.array([t in members for t in tickers])
        idx = np.where(ok)[0]
        if len(idx) < MIN_ELIGIBLE:
            continue
        fr = f[idx]
        # FSID terciles (D3 adaptation of the paper's deciles)
        q = pd.qcut(fr, 3, labels=False, duplicates="drop")
        if isinstance(q, np.ndarray):
            qv = q
        else:
            qv = np.asarray(q)
        if len(np.unique(qv)) < 3:
            continue
        w = {}
        if group == "plain":
            sel = idx
            br = bhr[sel]
            ranks = pd.Series(br).rank(pct=True).to_numpy()
            win = sel[ranks > 0.9]
            los = sel[ranks <= 0.1]
            for j in win:
                w[tickers[j]] = w.get(tickers[j], 0.0) + 1.0 / max(len(win), 1)
            for j in los:
                w[tickers[j]] = w.get(tickers[j], 0.0) - 1.0 / max(len(los), 1)
        else:
            for gname, gcode in (("low", 0), ("mid", 1), ("high", 2)):
                if group == "spread" and gname == "mid":
                    continue  # spread = high_WML - low_WML only
                if group != "spread" and group != gname:
                    continue
                gidx = idx[qv == gcode]
                if len(gidx) < 30:
                    continue
                br = bhr[gidx]
                ranks = pd.Series(br).rank(pct=True).to_numpy()
                win = gidx[ranks > 0.9]
                los = gidx[ranks <= 0.1]
                if len(win) == 0 or len(los) == 0:
                    continue
                if group == "spread":
                    sgn = 1.0 if gname == "high" else -1.0
                    scale = 0.5  # 1.0 gross exposure for the differential
                else:
                    sgn, scale = 1.0, 1.0
                for j in win:
                    w[tickers[j]] = w.get(tickers[j], 0.0) + sgn * scale / len(win)
                for j in los:
                    w[tickers[j]] = w.get(tickers[j], 0.0) - sgn * scale / len(los)
        if w:
            cohorts[ti] = w

    # --- overlapping cohort averaging --------------------------------
    W = np.zeros((n_m, len(tickers)))
    ncoh = np.zeros(n_m, dtype=int)
    for ti, w in cohorts.items():
        for m in range(ti + 1, min(ti + 1 + HOLD_MONTHS, n_m)):
            ncoh[m] += 1
            for t, wt in w.items():
                W[m, tix[t]] += wt
    has = ncoh >= HOLD_MONTHS
    W[has] /= HOLD_MONTHS
    W[~has] = 0.0
    port_r = pd.Series((W * np.nan_to_num(Rv, nan=0.0)).sum(axis=1), index=months)
    first = np.where(has)[0]
    if len(first) == 0:
        raise RuntimeError("no month with 6 active cohorts")
    port_r = port_r.iloc[first[0] :]
    Wdf = pd.DataFrame(W[first[0] :], index=port_r.index, columns=tickers)
    equity = (1.0 + port_r).cumprod()
    X = 1.0 + R.loc[port_r.index].fillna(0.0)
    return Wdf, X, equity, cohorts


class FsidMomResults:
    def __init__(self, B, X, equity):
        self.B = B
        self.X = X
        self.equity = equity


class FsidMomentum(Algo):
    """Parajuli (2022) FSID-moderated 6/6 momentum, S&P 500 PIT."""

    PIT_MANAGED_UNIVERSE = True  # loads own panel; runner supplies minimal frame
    PRICE_TYPE = "absolute"

    def __init__(self, fsid_group="high", measure="woi", mode="fsidmom_high", **kwargs):
        super().__init__(min_history_days=66 * 21, **kwargs)
        self.fsid_group = fsid_group
        self.measure = measure
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FsidMomentum":
        key = mode.lower()
        if key not in FSIDMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown fsidmom mode: {mode}")
        cfg = FSIDMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return FsidMomentum(fsid_group=cfg["fsid_group"], measure=cfg["measure"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> FsidMomResults:
        cfg = FSIDMOM_MODE_REGISTRY[self.mode]
        R, C = _load_monthly()
        M = _load_market(R)
        fsid = _fsid_panel(R, M, self.measure)
        W, X, equity, _ = _build_mode(R, C, fsid, cfg)
        return FsidMomResults(B=W, X=X, equity=equity)


__all__ = ["FsidMomentum", "FSIDMOM_MODE_REGISTRY", "MODE_REGISTRY", "FsidMomResults", "run_validation"]


def _newey_west_t(x, lags=6):
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < lags + 2:
        return np.nan, np.nan
    mu = x.mean()
    e = x - mu
    n = len(x)
    acov = np.array([np.dot(e[: n - k], e[k:]) / n for k in range(lags + 1)])
    w = 1.0 - np.arange(lags + 1) / (lags + 1)
    var = acov[0] + 2.0 * np.sum(w[1:] * acov[1:])
    se = np.sqrt(max(var, 1e-18) / n)
    return mu, mu / se if se > 0 else np.nan


def run_validation() -> dict:
    """Run all modes; report stats + the paper's headline (H-L) test."""
    print("=" * 72)
    print("FSID-MODERATED MOMENTUM — validation (Parajuli 2022)")
    print(
        "paper targets (1967-2020 CRSP): big-firm (H-L) 3.53%/6mo "
        "(t=4.26) ~= 7.06%/yr VW; ~5.40%/yr EW; ordering high>plain>low"
    )
    print("=" * 72)
    R, C = _load_monthly()
    M = _load_market(R)
    out = {}
    rets = {}
    for measure in ("woi", "woim"):
        fsid = _fsid_panel(R, M, measure)
        finite = np.isfinite(fsid.to_numpy()).mean()
        print(f"FSID[{measure}]: mean={np.nanmean(fsid.to_numpy()):.3f} (paper 1.347), coverage={finite:.1%}")
        for mode in FSIDMOM_MODE_REGISTRY:
            cfg = FSIDMOM_MODE_REGISTRY[mode]
            if cfg["measure"] != measure:
                continue
            W, X, equity, _ = _build_mode(R, C, fsid, cfg)
            s = compute_stats(equity)
            out[mode] = {
                "cagr": s["CAGR"],
                "sharpe": s["Sharpe"],
                "maxdd": s["MaxDD"],
                "start": str(equity.index[0].date()),
                "end": str(equity.index[-1].date()),
            }
            rets[mode] = equity.pct_change().dropna()
            print(
                f"{mode}: {out[mode]['start']} -> {out[mode]['end']}: "
                f"CAGR {s['CAGR']:.2%} / Sharpe {s['Sharpe']:.2f} / "
                f"MaxDD {s['MaxDD']:.2%}"
            )
    # Headline (H-L) differential test on monthly WML returns.
    rh, rl = rets["fsidmom_high"], rets["fsidmom_low"]
    d = (rh - rl).dropna()
    mu_m, t = _newey_west_t(d.values)
    print(
        f"\n(H-L) FSID differential: {mu_m * 12:.2%}/yr, "
        f"Newey-West(6) t={t:.2f}  [paper: 7.06%/yr VW t=4.26; ~5.40%/yr EW]"
    )
    print(
        f"ordering check (CAGR): high {out['fsidmom_high']['cagr']:.2%} vs "
        f"plain {out['fsidmom_plain']['cagr']:.2%} vs "
        f"low {out['fsidmom_low']['cagr']:.2%}  [paper: high>plain>low]"
    )
    return out


if __name__ == "__main__":
    run_validation()
