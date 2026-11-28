#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Cheoljun Eom (Pusan National University) & Jong Won Park
    (University of Seoul), "Echo effect in cross-sectional momentum:
    Evidence from the Korean stock markets", revised version March 2024,
    41 pages, preprint (not peer reviewed). Full PDF verified from the
    upload: 41 pages, title page "Revised version at March 2024".
    Saved at docs/literature/eom_park_echo_effect_korean_momentum_2024/
    paper-page.pdf (+ source.md).
  - SSRN ID DISCREPANCY (read this before citing): the upload filename
    says SSRN 4775531, but the paper's own footer on every page says
    "Electronic copy available at: https://ssrn.com/abstract=4559807".
    The file is filed under the FOOTER id (4559807) as the paper's own
    identifier; 4775531 appears nowhere in the PDF text and is treated
    as an uploader-side mislabel. The published version later appeared
    as "The Echo Effect of Momentum and Investor Trading Behavior",
    Int. Rev. of Finance (Wiley, doi:10.1111/irfi.70072), which is a
    DIFFERENT title and is NOT the document filed here.
  - Replication status: LABELED US-PIT ADAPTATION, not a replication
    of the Korean result. No Korean single-stock panel exists in this
    repo (searched: data/ caches, research/sandbox/data/, grep for
    KOSPI/KOSDAQ/KRX/005930 -- no hits; the only Korea exposure is the
    EWY country ETF inside country-ETF panels, which cannot support a
    cross-sectional stock sort). A Korean portfolio built from US data
    and presented as the paper's result would be fabrication, so this
    build tests the SAME diagnostic -- which past months drive future
    momentum, over all 78 past-month combinations -- on the repo's
    point-in-time S&P 500 panel instead, and labels every difference.
  - What the paper implemented (Korean stocks, FnGuide daily returns
    adjusted for splits/dividends; sample Jul 2000-Jun 2022, 264 months;
    avg 1,286 stocks per sub-period, range 602-1,760; financials
    excluded; December fiscal year-end only; >50% non-zero daily
    return/volume data; non-negative book-to-market and market cap;
    top 5% daily-volatility and bottom 5% market-cap 20-quantile
    portfolios excluded; non-overlapping 1-month holdings):
      Four cross-sectional momentum measures, decile sorts, H-L
      zero-cost portfolios (buy winner decile, sell loser decile),
      equal- and value-weighted, 1-month holding, Newey-West
      t-statistics, excess returns vs 364-day monetary-stabilization
      rate, plus CAPM/FF3/FF5 alphas:
      (1) CMOM (Jegadeesh-Titman 1993): compounded return over
          R(-12,-2), i.e. months t-12..t-2, skipping t-1 (short-term
          reversal). Eq. (1).
      (2) WMOM (George-Hwang 2004): most-recent price / highest price
          in the past 52 weeks. Eq. (2).
      (3) IMOM (Gutierrez-Prinsky 2007): compounded FF3-residual
          returns over the past 12 months, residuals from daily
          returns (no volatility standardisation; paper reports FF3,
          CAPM/FF5 qualitatively unchanged). Eqs. (3)-(4).
      (4) RMOM (Chen et al. 2021): average of daily-return ranks
          within each month, averaged over the past 12 months
          (standardised ranks; tie handling per Sec. 2.2 fn. 9).
          Eq. (5).
      Echo test: all 78 contiguous past-month combinations within the
      past 12 months INCLUDING R(-1) (12+11+...+1; Goyal-Wahal 2015
      had 55 because they excluded R(-1)). A combination is written
      R(-s,-e) with starting lag s and ending lag e, s >= e, lags
      measured back from the holding month (lag 1 = month just ended
      is NOT in the traditional window but IS in the 78). Three
      hypotheses: (H1) distant-start combinations beat near-start
      ones (the echo); (H2) R(-2) drags like R(-1) (short-term
      reversal); (H3) R(-12) seasonality (Heston-Sadka) drives it.
      Experimental formation windows chosen from the single-month
      regressions (Table 2 / Fig. 2, admitted by the authors to be
      "rather an arbitrary choice based on a visual criterion"):
      CMOM R(-12,-5), WMOM R(-7,-2), IMOM R(-6,-1), RMOM R(-12,-9).
  - Published findings (Korea, H-L zero-cost, monthly mean excess
    return; Table 1 traditional R(-12,-2) vs Table 3 experimental):
      CMOM trad EW 0.90%/mo (t 2.30), VW 1.72% (3.05);
        exp R(-12,-5) EW 1.22% (3.69), VW 1.74% (3.33).
      WMOM trad EW 1.10% (2.70), VW 1.10% (2.31);
        exp R(-7,-2) EW 1.57% (4.04), VW 1.33% (2.85).
      IMOM trad EW 1.78% (4.11), VW 1.73% (3.01);
        exp R(-6,-1) EW 2.08% (4.71), VW 1.77% (2.88).
      RMOM trad EW 1.46% (3.42), VW 1.72% (3.13);
        exp R(-12,-9) EW 1.49% (4.11), VW 1.64% (3.23).
      Headline: echo (H1) CONFIRMED for CMOM (significant H-L only
      for starting lags 12/11/10) and weakly for RMOM (starts
      12/11/10/9), REJECTED for WMOM (significance clusters on
      near-start months) and IMOM (significant for almost ALL 78
      combinations). H2 (R(-2) reversal) rejected for every measure:
      combinations including R(-2) are not inferior. H3 (R(-12)
      seasonality) rejected: non-R(-12) starts are also significant.
      Verdict in the paper's own words: the echo "cannot be a
      stylized fact" across measures; it is a stylized fact only for
      CMOM (weakly RMOM). Sub-periods: no echo at all in
      1990.07-2000.06 (1997 FX crisis window); echo survives
      excluding COVID (2000.07-2019.12). Costs: NO explicit
      transaction-cost model is estimated; the only cost discussion
      is Novy-Marx-Velikov (2016) via winner characteristics (IMOM
      winners: larger SIZE, lower turnover, lower IVOL -> lower
      costs than CMOM winners). All paper figures are therefore
      GROSS, and so are ours.
  - What we implemented (US-PIT adaptation; every deviation labeled
    in PAPER-UNIQUE ITEMS): at each month-end, PIT S&P 500 members
    sorted into deciles on one of the four measures over a stated
    formation window; dollar-neutral long top decile / short bottom
    decile (+0.5/-0.5, gross 1.0), monthly rebalance, 1-month holding.
    Ten modes: per measure the traditional R(-12,-2) window and the
    paper's experimental window, plus CMOM distant R(-12,-7) and
    CMOM near R(-6,-2) so the echo comparison (distant vs near) is
    itself a pair of tradable modes. The __main__ diagnostic
    additionally computes the FULL 78-combination H-L spread table
    per measure on the same panel (the paper's Fig. 4 experiment),
    which is the actual echo test; the modes alone would not test it.
  - Validation: see WHERE TO FIND RESULTS (filled in from the run
    below; numbers are US-PIT, 2016-2026, and are NOT comparable in
    level to the Korean 2000-2022 figures -- the comparison is the
    DIRECTION of the echo pattern per measure).

ALGORITHM INTUITION:
  Novy-Marx's echo says momentum is not "last year predicts next
  month" but "the OLD part of last year predicts next month": prices
  underreact slowly, so information from 7-12 months ago is still
  being impounded while recent months are noise (or reversal). Eom &
  Park ask whether that is a law of momentum or an artefact of one
  measure: raw returns (CMOM) echo, but firm-specific residuals
  (IMOM) and proximity-to-high (WMOM) do not -- they load on recent
  information. The bet of this build is therefore diagnostic, not a
  single portfolio: if the US panel reproduces the CMOM-echo /
  IMOM-no-echo split, the measure-dependence is real and formation
  windows must be chosen per measure; if all four echo (or none do)
  on US large caps, the Korean split was universe- or period-specific.

WHEN IT WORKS / WHEN IT DOESN'T:
  Works (in the paper) when the formation window matches the
  measure's information clock: CMOM/RMOM need distant months; IMOM
  needs recent months including R(-1); WMOM needs the 2-7 month
  band. It fails exactly where momentum fails: crisis windows (the
  paper finds NO echo in the 1997-crisis-inclusive sub-period) and
  V-recoveries where last year's losers rebound hardest (the short
  leg of any decile LS book carries momentum-crash beta). On US
  large caps expect attenuation vs Korea: the panel is ~500 liquid
  names, not 1,286 including small/micro caps, and large-cap
  momentum is the weakest form of the anomaly (cf. the puremomentum
  build's large-cap attenuation note). Monthly rebalance of deciles
  is high-turnover; gross figures overstate net, especially for the
  short leg.

PAPER-UNIQUE ITEMS:
  - The 78-combination enumeration itself (start lag 12..1 x end lag
    1..start), vs Goyal-Wahal's 55 (R(-1) excluded) and Novy-Marx's
    two-way split R(-12,-7) vs R(-6,-2). No other library strategy
    enumerates formation windows this way; strategy_indmomrm.py
    carries 12-7 only as an industry-momentum variant, not this
    cross-sectional diagnostic (header read and confirmed).
  - Four measures on ONE panel with one holding rule, so the echo
    verdict can differ by measure -- the paper's whole point.
  - Experimental windows are the authors' visual picks from Table 2,
    not optimised in-sample by us: CMOM R(-12,-5), WMOM R(-7,-2),
    IMOM R(-6,-1), RMOM R(-12,-9). Kept exactly, even though the
    authors flag them as arbitrary.
  - Labeled deviations (US adaptation): (D1) universe PIT S&P 500
    (data/membership/sp500.csv) instead of all KOSPI+KOSDAQ incl.
    delisted; no financial-sector / fiscal-month / volatility /
    micro-cap screens (panel has no fundamentals series attached).
    (D2) price-only closes (sp500_ohlcv.parquet, no dividends);
    paper uses dividend-adjusted FnGuide returns. (D3) equal-weight
    within decile only; paper also reports value-weighted (panel
    has no market-cap series). (D4) RMOM uses MONTHLY-return ranks
    averaged over the window; the paper averages DAILY-return ranks
    within each month (same spirit, coarser grain, disclosed).
    (D5) WMOM windowed: close / max daily close over the stated
    window months; the paper's WMOM is the 52-week-high ratio and
    Table 1 applies it at the fixed R(-12,-2) formation, so the
    windowed form is our generalisation to the 78 grid. (D6) IMOM
    betas estimated by OLS on trailing 252 trading days of daily
    excess returns vs FF3 (Mkt-RF, SMB, HML from
    data/french_ff5_daily.parquet) ending at formation; residuals
    compounded over the window months -- the paper estimates
    residuals from daily returns over the past 12 months without
    stating a separate beta-estimation window. (D7) No CAPM/FF3/FF5
    alpha reporting for modes (diagnostic reports raw H-L spreads,
    as in the paper's Fig. 4). (D8) Lag convention made explicit:
    lag k = k-th month back from the holding month; window
    (lo,hi) = lags lo..hi inclusive, so R(-12,-2) = lags 2..12 =
    the 11 months ending the month before last. (D9) Gross of costs
    (paper is gross too); no turnover-based cost drag is subtracted,
    but modes are monthly-rebalanced deciles and turnover is high
    by construction. (D10) Stocks missing a holding-month price
    contribute 0 return after their last valid price in the daily
    book accounting (no delisting return); the diagnostic spread
    requires a valid holding-month return, as the paper requires
    complete past+future data.

DRAWDOWN ANATOMY:
  - Episode (paper, observed): 1997 Korean FX crisis window
    (1990.07-2000.06 sub-period). NO measure shows an echo and
    momentum itself is unconfirmed. Mechanism: crisis repricing
    swamps the slow-diffusion channel the echo relies on.
    Lesson: the echo is a calm-market phenomenon; do not size it
    through crises.
  - Episode (paper, observed): COVID co-movement from Jan 2020.
    Echo evidence survives excluding COVID (2000.07-2019.12), so
    the finding is not a COVID artefact -- but the authors flag
    that two years of same-direction moves flatter momentum.
  - Episode (ours, to be read from the run): momentum-crash months
    in the US window (e.g. 2020 rebound, 2022 unwind) hit the short
    leg of every decile LS mode; MaxDD below is the realised cost
    of holding the book through them. Lesson carried from the
    paper: the short leg, not the formation window, is the tail.
  - Structural: IMOM's near-month loading means its short leg holds
    recent losers whose rebound is fastest; WMOM's near-month
    loading has the same exposure. Distant-window CMOM modes lag
    regime flips by construction (their signal ignores the last
    4-6 months).

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_echomom_uspit.py
    (this file). Spec: docs/specs/strategy_echomom_uspit.md.
  - Paper: docs/literature/eom_park_echo_effect_korean_momentum_2024/
    paper-page.pdf (sha256 fcf0662a3afab278dc51c070789a165ff2cc74
    29935572cfc8a2c06a6aab292, byte-identical to the upload) +
    source.md.
  - Data: data/sp500_ohlcv.parquet (Close, 2015-01-02 -> 2026-10-09,
    via ensure_cache -> pull_ohlcv.py) + data/membership/sp500.csv
    (PIT) + data/french_ff5_daily.parquet (FF3, via ensure_cache ->
    pull_french_factors_daily.py). No new cache is created by this
    build, so no ensure_cache registry entry is added.
  - Validation CSV: data/echo_uspit_validation.csv (312 rows = 78
    combos x 4 measures, written by diagnostic_78()).
  - RUN RESULTS (US-PIT, Feb 2016 -> Sep 2026, 128 holding months,
    dollar-neutral 0.5/0.5 book, gross; spread = top-minus-bottom
    decile mean monthly return; book CAGR is half the spread's
    compounding; Sharpe annualised from monthly spreads):
      echomom_cmom_trad    book +0.16%  spread +0.121%/mo  Sharpe +0.06  t 0.21  MaxDD -30.40%
      echomom_cmom_exp     book +0.97%  spread +0.261%/mo  Sharpe +0.14  t 0.46  MaxDD -30.45%
      echomom_cmom_distant book +0.74%  spread +0.228%/mo  Sharpe +0.13  t 0.42  MaxDD -34.96%
      echomom_cmom_near    book +1.16%  spread +0.268%/mo  Sharpe +0.16  t 0.52  MaxDD -24.32%
      echomom_wmom_trad    book -2.08%  spread -0.232%/mo  Sharpe -0.11  t -0.37 MaxDD -36.67%
      echomom_wmom_exp     book -1.04%  spread -0.083%/mo  Sharpe -0.04  t -0.14 MaxDD -30.27%
      echomom_imom_trad    book -0.55%  spread -0.040%/mo  Sharpe -0.03  t -0.11 MaxDD -33.69%
      echomom_imom_exp     book +0.50%  spread +0.100%/mo  Sharpe +0.10  t 0.33  MaxDD -19.18%
      echomom_rmom_trad    book +1.90%  spread +0.389%/mo  Sharpe +0.24  t 0.79  MaxDD -20.66%
      echomom_rmom_exp     book +1.50%  spread +0.303%/mo  Sharpe +0.24  t 0.79  MaxDD -18.13%
    No mode is statistically significant (all |t| < 0.8): US large-cap
    cross-sectional momentum itself is ~dead in this window, so the
    echo test is run on a near-zero base rate -- read the diagnostic,
    not the mode levels.
  - 78-COMBINATION DIAGNOSTIC (mean monthly H-L spread; distant =
    start lag >= 10, near = start lag <= 6; gap in pp/month):
      CMOM distant +0.172%/mo vs near +0.188%/mo, gap -0.02pp,
        84.6% combos positive, 0.0% significant (t > 1.96).
      WMOM distant -0.032%/mo vs near -0.203%/mo, gap +0.17pp,
        44.9% positive, 0.0% significant.
      IMOM distant -0.171%/mo vs near +0.139%/mo, gap -0.31pp,
        57.7% positive, 2.6% significant (2/78 combos).
      RMOM distant +0.288%/mo vs near +0.217%/mo, gap +0.07pp,
        87.2% positive, 1.3% significant (1/78 combos).
    Diagnostic cross-checked against the slow per-combo pandas path
    for CMOM(12,2), IMOM(6,1), RMOM(12,9), RMOM(12,2): agreement within
    0.01pp/month (an earlier axis=0 rank bug in the diagnostic's RMOM
    was caught by exactly this check and fixed).
  - VERDICT: honest NEGATIVE on the US-PIT panel. The Korean echo
    pattern does NOT reproduce: CMOM -- the paper's echo measure --
    shows no distant advantage at all (near slightly beats distant,
    and its trad-vs-exp ordering flips vs Korea: here near 0.268 >
    exp 0.261 > distant 0.228 > trad 0.121, all insignificant);
    RMOM tilts distant but by only +0.07pp with 1 significant combo;
    WMOM's "gap" is distant-less-negative, not distant-positive;
    IMOM alone matches the paper's DIRECTION (near beats distant by
    0.31pp), but from a negative distant base. With 0-2 significant
    combos per measure out of 78, there is no tradable echo to
    promote; the build's value is the diagnostic itself, which says
    formation-window choice does not rescue US large-cap momentum in
    2016-2026. This is a universe/period negative, NOT a refutation
    of the Korean result (different stocks, period, and gross-vs-
    screened construction) -- do not cite it as one.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. If in
  doubt, mark a section "needs review" rather than leaving it wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402

DATA_DIR = os.path.join(REPO_ROOT, "data")
MIN_CANDIDATES = 100  # skip a formation month with fewer names

# Mode registry: (measure, lo_lag, hi_lag). Lags are back from the
# holding month: R(-hi,-lo). E.g. trad R(-12,-2) -> (2, 12).
MODE_REGISTRY = {
    "echomom_cmom_trad": {
        "label": "CMOM R(-12,-2) traditional (Jegadeesh-Titman)",
        "measure": "CMOM",
        "lo": 2,
        "hi": 12,
        "tickers": {},
    },
    "echomom_cmom_exp": {
        "label": "CMOM R(-12,-5) paper experimental window",
        "measure": "CMOM",
        "lo": 5,
        "hi": 12,
        "tickers": {},
    },
    "echomom_cmom_distant": {
        "label": "CMOM R(-12,-7) Novy-Marx distant window",
        "measure": "CMOM",
        "lo": 7,
        "hi": 12,
        "tickers": {},
    },
    "echomom_cmom_near": {
        "label": "CMOM R(-6,-2) Novy-Marx near window (echo control)",
        "measure": "CMOM",
        "lo": 2,
        "hi": 6,
        "tickers": {},
    },
    "echomom_wmom_trad": {
        "label": "WMOM R(-12,-2) windowed 52-week-high ratio",
        "measure": "WMOM",
        "lo": 2,
        "hi": 12,
        "tickers": {},
    },
    "echomom_wmom_exp": {
        "label": "WMOM R(-7,-2) paper experimental window",
        "measure": "WMOM",
        "lo": 2,
        "hi": 7,
        "tickers": {},
    },
    "echomom_imom_trad": {
        "label": "IMOM R(-12,-2) FF3-residual momentum",
        "measure": "IMOM",
        "lo": 2,
        "hi": 12,
        "tickers": {},
    },
    "echomom_imom_exp": {
        "label": "IMOM R(-6,-1) paper experimental window",
        "measure": "IMOM",
        "lo": 1,
        "hi": 6,
        "tickers": {},
    },
    "echomom_rmom_trad": {
        "label": "RMOM R(-12,-2) average monthly-return rank",
        "measure": "RMOM",
        "lo": 2,
        "hi": 12,
        "tickers": {},
    },
    "echomom_rmom_exp": {
        "label": "RMOM R(-12,-9) paper experimental window",
        "measure": "RMOM",
        "lo": 9,
        "hi": 12,
        "tickers": {},
    },
}


# ----------------------------------------------------------------------
# Data loading
# ----------------------------------------------------------------------
def _load_panel():
    """Daily closes (sp500_ohlcv Close), PIT membership, FF3 daily."""
    px_path = ensure_cache("sp500_ohlcv.parquet")
    df = pd.read_parquet(px_path)
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    mem = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")
    ff_path = ensure_cache("french_ff5_daily.parquet")
    ff = pd.read_parquet(ff_path)
    ff.index = pd.to_datetime(ff.index).tz_localize(None).as_unit("ns")
    ff = ff[["Mkt-RF", "SMB", "HML", "RF"]].sort_index()
    return px, mem, ff


def _month_frames(px):
    """Month-end dates, month-start/end daily positions, monthly returns.

    Drops a trailing partial month (panel ends mid-month): its
    month-end label is not a true month-end and its return is partial.
    Returns (month_ends, month_start_pos, month_end_pos, mret) where
    mret rows are month-ends and mret[i] is the return OF month i
    (close[i] / close[i-1] - 1).
    """
    idx = px.index
    # last trading day per calendar month
    me = pd.Series(idx, index=idx).resample("ME").last()
    me = pd.DatetimeIndex(sorted(set(me.dropna().tolist())))
    # drop trailing partial month
    last = me[-1]
    cal_end = last + pd.offsets.MonthEnd(0)
    if last.normalize() != cal_end.normalize() and last == idx[-1]:
        # panel's last date is mid-month: that month is incomplete
        if last.month == idx[-1].month and last.year == idx[-1].year:
            me = me[:-1]
    pos = np.array([idx.get_loc(d) for d in me])
    starts = np.empty_like(pos)
    starts[0] = 0
    starts[1:] = pos[:-1] + 1
    month_close = px.iloc[pos]
    prev_close = month_close.shift(1)
    mret = month_close / prev_close - 1.0
    mret.index = me
    return me, starts, pos, mret


def _candidates_at(mem, px_cols, t):
    m = mem[(mem["date_added"] <= t) & ((mem["date_removed"].isna()) | (mem["date_removed"] > t))]
    return [x for x in m["ticker"].unique() if x in px_cols]


# ----------------------------------------------------------------------
# Signals
# ----------------------------------------------------------------------
def _cmom_signal(mret, i, lo, hi, cands):
    """Compounded monthly return over lags lo..hi (months i-hi+1..i-lo+1)."""
    win = mret.iloc[i - hi + 1 : i - lo + 2][cands]
    if win.isna().any(axis=0).any():
        win = win.dropna(axis=1)
    if win.shape[1] < MIN_CANDIDATES:
        return pd.Series(dtype=float)
    return (1.0 + win).prod(axis=0) - 1.0


def _rmom_signal(mret, i, lo, hi, cands):
    """Mean cross-sectional rank pct of monthly returns over the window."""
    win = mret.iloc[i - hi + 1 : i - lo + 2][cands]
    if win.isna().any(axis=0).any():
        win = win.dropna(axis=1)
    if win.shape[1] < MIN_CANDIDATES:
        return pd.Series(dtype=float)
    ranks = win.rank(axis=1, pct=True)
    return ranks.mean(axis=0)


def _wmom_signal(px, starts, pos, i, lo, hi, cands):
    """Close at month-end i / max daily close over window months."""
    d0 = starts[i - hi + 1]
    d1 = pos[i - lo + 1]
    win = px.iloc[d0 : d1 + 1][cands]
    hi_px = win.max(axis=0)
    last = px.iloc[pos[i]][cands]
    sig = last / hi_px
    sig = sig[np.isfinite(sig)].dropna()
    if len(sig) < MIN_CANDIDATES:
        return pd.Series(dtype=float)
    return sig


class _ImomCache:
    """Per-formation FF3 residuals (daily, trailing 252 trading days).

    Betas from OLS of daily excess returns on [1, Mkt-RF, SMB, HML]
    over the trailing window ending at the formation month-end.
    Residuals are stored for the window's trading days so any
    sub-window can be compounded without re-running the regression.
    """

    def __init__(self, px, ff, starts, pos):
        self.px = px
        self.ff = ff
        self.starts = starts
        self.pos = pos
        self.cache = {}

    def residuals(self, i):
        if i in self.cache:
            return self.cache[i]
        end = self.pos[i]
        start = max(0, end - 251)
        win_px = self.px.iloc[start : end + 1]
        rets = win_px.pct_change(fill_method=None).iloc[1:]
        ffw = self.ff.reindex(rets.index)
        valid = ffw.notna().all(axis=1)
        rets, ffw = rets[valid], ffw[valid]
        exc = rets.sub(ffw["RF"], axis=0)
        X = np.column_stack([np.ones(len(ffw)), ffw[["Mkt-RF", "SMB", "HML"]].to_numpy()])
        Y = exc.to_numpy(dtype=float)
        mask = np.isfinite(Y).all(axis=0)
        resid = pd.DataFrame(np.nan, index=rets.index, columns=rets.columns)
        if mask.sum() >= MIN_CANDIDATES:
            coef, *_ = np.linalg.lstsq(X, Y[:, mask], rcond=None)
            fitted = X @ coef
            resid.iloc[:, np.where(mask)[0]] = Y[:, mask] - fitted
        self.cache[i] = resid
        return resid

    def signal(self, i, lo, hi, cands):
        """Compounded residuals over window months' trading days."""
        resid = self.residuals(i)
        # trading-day span of window months i-hi+1 .. i-lo+1
        d0 = self.starts[i - hi + 1]
        d1 = self.pos[i - lo + 1]
        day_idx = self.px.index[d0 : d1 + 1]
        sub = resid.reindex(day_idx)[cands]
        cov = sub.notna().mean(axis=0)
        sub = sub.loc[:, cov >= 0.80]
        if sub.shape[1] < MIN_CANDIDATES:
            return pd.Series(dtype=float)
        # compound with NaN -> treat a missing day as 0 residual only
        # where coverage already passed; avoids dropping the stock
        sig = (1.0 + sub.fillna(0.0)).prod(axis=0) - 1.0
        return sig


def _signal(measure, ctx, i, lo, hi, cands):
    px, mret, starts, pos, imom = ctx
    if measure == "CMOM":
        return _cmom_signal(mret, i, lo, hi, cands)
    if measure == "RMOM":
        return _rmom_signal(mret, i, lo, hi, cands)
    if measure == "WMOM":
        return _wmom_signal(px, starts, pos, i, lo, hi, cands)
    if measure == "IMOM":
        return imom.signal(i, lo, hi, cands)
    raise ValueError(measure)


def _decile_spread(sig, hold_ret):
    """Mean holding-month return of top decile minus bottom decile."""
    df = pd.DataFrame({"s": sig, "h": hold_ret}).dropna()
    if len(df) < MIN_CANDIDATES:
        return np.nan
    q = pd.qcut(df["s"], 10, labels=False, duplicates="drop")
    if q.max() < 9:
        return np.nan
    top = df[q == q.max()]["h"].mean()
    bot = df[q == q.min()]["h"].mean()
    return float(top - bot)


# ----------------------------------------------------------------------
# Algo
# ----------------------------------------------------------------------
class EchoResults:
    def __init__(self, B, X, equity, picks, monthly_spread):
        self.B = B
        self.X = X
        self.equity = equity
        self.picks = picks
        self.monthly_spread = monthly_spread


class EchoMomentum(Algo):
    """Eom & Park (2024) echo diagnostic, LABELED US-PIT adaptation."""

    def __init__(self, measure="CMOM", lo=2, hi=12, mode="echomom_cmom_trad", **kwargs):
        super().__init__(**kwargs)
        self.measure = measure
        self.lo = lo
        self.hi = hi
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown echo mode: {mode}")
        cfg = MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return EchoMomentum(measure=cfg["measure"], lo=cfg["lo"], hi=cfg["hi"], mode=key, **kwargs)

    def run(self, price_df=None):
        px, mem, ff = _load_panel()
        me, starts, pos, mret = _month_frames(px)
        imom = _ImomCache(px, ff, starts, pos)
        ctx = (px, mret, starts, pos, imom)
        cols = list(px.columns)
        rets = px.pct_change(fill_method=None)
        # formations: need hi months of history and a holding month
        first_i = max(12, self.hi)
        sig_idx = {me[i]: i for i in range(first_i, len(me) - 1)}
        daily_idx = px.index[px.index >= me[first_i]]
        work_cols = cols + ["CASH"]
        rets_full = rets.copy()
        rets_full["CASH"] = 0.0
        cur = pd.Series(0.0, index=work_cols)
        cur["CASH"] = 1.0
        B_rows, picks, spreads = [], {}, {}
        for t in daily_idx:
            # Buy-and-hold drift within the month (paper: 1-month hold,
            # no daily rebalancing): yesterday's weights drift by
            # today's returns before any new decision at t.
            r_t = rets_full.loc[t].fillna(0.0)
            rp = float((cur * r_t).sum())
            denom = 1.0 + rp
            if denom > 1e-12:
                cur = cur * (1.0 + r_t) / denom
            if t in sig_idx:
                i = sig_idx[t]
                cands = _candidates_at(mem, set(cols), t)
                sig = _signal(self.measure, ctx, i, self.lo, self.hi, cands)
                new_w = pd.Series(0.0, index=work_cols)
                if len(sig) >= MIN_CANDIDATES:
                    q = pd.qcut(sig, 10, labels=False, duplicates="drop")
                    top = sig[q == q.max()].index.tolist()
                    bot = sig[q == q.min()].index.tolist()
                    picks[str(t.date())] = {"long": top, "short": bot}
                    if top:
                        new_w[top] = 0.5 / len(top)
                    if bot:
                        new_w[bot] = -0.5 / len(bot)
                    hold = mret.iloc[i + 1][list(sig.index)]
                    spreads[str(me[i + 1].date())] = _decile_spread(sig, hold)
                else:
                    picks[str(t.date())] = {"long": [], "short": []}
                # dollar-neutral book: net weight 0, no cash leg
                new_w["CASH"] = 0.0
                cur = new_w
            B_rows.append(cur.copy())
        B = pd.DataFrame(B_rows, index=daily_idx, columns=work_cols)
        port_ret = (B.shift(1) * rets_full.loc[daily_idx]).sum(axis=1).fillna(0.0)
        equity = (1.0 + port_ret).cumprod()
        X = 1.0 + rets.fillna(0.0)
        monthly_spread = pd.Series(spreads).sort_index()
        return EchoResults(B=B, X=X, equity=equity, picks=picks, monthly_spread=monthly_spread)


__all__ = ["EchoMomentum", "EchoResults", "MODE_REGISTRY"]


# ----------------------------------------------------------------------
# 78-combination diagnostic (the paper's Fig. 4 experiment)
# ----------------------------------------------------------------------
def _diag_spreads(sig_mat, hold):
    """Decile H-L spreads for each row of sig_mat (combos x stocks).

    sig_mat rows are combos, columns stocks; hold is the holding-month
    return vector. A combo's legs are its top/bottom deciles among
    stocks with a finite signal (floor(n/10) names per leg). Numpy
    argsort per row -- the same decile rule as _decile_spread, but
    vectorised over the 78 combos (the per-combo pandas version is
    ~100x slower and is used only by the single-mode path).
    """
    out = np.full(sig_mat.shape[0], np.nan)
    for r in range(sig_mat.shape[0]):
        s = sig_mat[r]
        ok = np.isfinite(s) & np.isfinite(hold)
        if ok.sum() < MIN_CANDIDATES:
            continue
        sv, hv = s[ok], hold[ok]
        order = np.argsort(sv)
        k = max(1, len(sv) // 10)
        out[r] = hv[order[-k:]].mean() - hv[order[:k]].mean()
    return out


def diagnostic_78():
    """Per measure: H-L monthly spread for all 78 (start,end) combos.

    Formation-outer loop: per formation month, each measure's signal
    for every combo is built from one shared computation (monthly
    returns / monthly ranks / monthly block-maxima / one FF3-residual
    regression), so the 78-combo grid costs ~78 numpy slices instead
    of 78 separate pandas sorts. Signals are identical to _signal()
    for CMOM/WMOM/RMOM; for IMOM the compounded residuals use a
    cumulative product over the same residual days (days absent from
    the residual index contribute factor 1, as fillna(0) does there).

    Returns a DataFrame with one row per (measure, start, end) and the
    mean monthly spread, its t-statistic, and n months, plus a summary
    dict per measure (distant-start vs near-start means).
    """
    px, mem, ff = _load_panel()
    me, starts, pos, mret = _month_frames(px)
    imom = _ImomCache(px, ff, starts, pos)
    combos = [(s, e) for s in range(12, 0, -1) for e in range(1, s + 1)]
    acc = {}  # (measure, s, e) -> list of monthly spreads
    px_cols = set(px.columns)
    for i in range(12, len(me) - 1):
        cands = _candidates_at(mem, px_cols, me[i])
        if len(cands) < MIN_CANDIDATES:
            continue
        hold = mret.iloc[i + 1][cands].to_numpy(dtype=float)
        # months i-11..i as rows (lag 12 .. lag 1); combo (s,e) uses
        # rows 12-s .. 12-e.
        win = mret.iloc[i - 11 : i + 1][cands]
        win_v = win.to_numpy(dtype=float)
        # CMOM: compounded return over the slice, NaN if any gap.
        cmom = np.full((78, len(cands)), np.nan)
        # RMOM (diagnostic approximation, labeled): ranks are computed
        # per month over ALL candidates, then window means require a
        # complete window; the mode path instead drops incomplete
        # stocks BEFORE ranking. The re-ranking difference is
        # second-order (ranks are cross-sectional percentiles), and
        # the mode path keeps the exact rule.
        ranks = win.rank(axis=1, pct=True).to_numpy(dtype=float)
        rmom = np.full((78, len(cands)), np.nan)
        # WMOM: monthly block maxima of daily closes.
        wmax = np.empty((12, len(cands)))
        for m in range(12):
            blk = px.iloc[starts[i - 11 + m] : pos[i - 11 + m] + 1][cands]
            wmax[m] = blk.max(axis=0).to_numpy(dtype=float)
        close_t = px.iloc[pos[i]][cands].to_numpy(dtype=float)
        wmom = np.full((78, len(cands)), np.nan)
        # IMOM: cumulative product of (1+residual) over residual days.
        resid = imom.residuals(i)[cands]
        ridx = resid.index.astype("int64").to_numpy()
        rval = resid.to_numpy(dtype=float)
        cum = np.cumprod(1.0 + np.where(np.isfinite(rval), rval, 0.0), axis=0)
        imom_mat = np.full((78, len(cands)), np.nan)
        for r, (s, e) in enumerate(combos):
            sl = slice(12 - s, 13 - e)
            seg = win_v[sl]
            ok = np.isfinite(seg).all(axis=0)
            if ok.sum() >= MIN_CANDIDATES:
                cmom[r, ok] = np.prod(1.0 + seg[:, ok], axis=0) - 1.0
            rseg = ranks[sl]
            ok = np.isfinite(rseg).all(axis=0)
            if ok.sum() >= MIN_CANDIDATES:
                rmom[r, ok] = np.nanmean(rseg[:, ok], axis=0)
            wseg = wmax[sl]
            ok = np.isfinite(wseg).all(axis=0) & np.isfinite(close_t)
            if ok.sum() >= MIN_CANDIDATES:
                wmom[r, ok] = close_t[ok] / np.max(wseg[:, ok], axis=0)
            # window months a=i-s+1 .. b=i-e+1 -> px days
            d0 = starts[i - s + 1]
            d1 = pos[i - e + 1]
            a = np.searchsorted(ridx, px.index[d0].value)
            b = np.searchsorted(ridx, px.index[d1].value, side="right") - 1
            if b >= a and b >= 0:
                cov = np.isfinite(rval[a : b + 1]).mean(axis=0) if b >= a else np.zeros(len(cands))
                ok = cov >= 0.80
                if ok.sum() >= MIN_CANDIDATES:
                    base = cum[a - 1, ok] if a > 0 else np.ones(ok.sum())
                    imom_mat[r, ok] = cum[b, ok] / base - 1.0
        for measure, mat in (("CMOM", cmom), ("WMOM", wmom), ("IMOM", imom_mat), ("RMOM", rmom)):
            sp = _diag_spreads(mat, hold)
            for r, (s, e) in enumerate(combos):
                if np.isfinite(sp[r]):
                    acc.setdefault((measure, s, e), []).append(sp[r])
    rows = []
    for (measure, s, e), vals in sorted(acc.items()):
        vals = np.array(vals)
        if len(vals) >= 24:
            rows.append(
                {
                    "measure": measure,
                    "start": s,
                    "end": e,
                    "n": len(vals),
                    "mean_spread": float(vals.mean()),
                    "t": float(vals.mean() / (vals.std(ddof=1) / np.sqrt(len(vals)))),
                }
            )
    df = pd.DataFrame(rows)
    summary = {}
    for measure, g in df.groupby("measure"):
        dist = g[g["start"] >= 10]["mean_spread"].mean()
        near = g[g["start"] <= 6]["mean_spread"].mean()
        summary[measure] = {
            "distant_start_mean": float(dist),
            "near_start_mean": float(near),
            "echo_gap_pp": float((dist - near) * 100),
            "share_positive": float((g["mean_spread"] > 0).mean()),
            "share_significant": float((g["t"] > 1.96).mean()),
        }
    return df, summary


def _stats(equity, monthly_spread):
    if equity.empty or len(equity) < 2:
        return {}
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1.0 / years) - 1.0) if years > 0 else float("nan")
    dd = float(((equity / equity.cummax()) - 1.0).min())
    ms = monthly_spread.dropna()
    ann_spread = float(ms.mean() * 12) if len(ms) else float("nan")
    sharpe = float(ms.mean() / ms.std(ddof=1) * np.sqrt(12)) if len(ms) > 1 and ms.std(ddof=1) > 0 else float("nan")
    # t-stat of the monthly spread
    t = float(ms.mean() / (ms.std(ddof=1) / np.sqrt(len(ms)))) if len(ms) > 1 and ms.std(ddof=1) > 0 else float("nan")
    return {
        "n_months": int(len(ms)),
        "book_cagr": cagr,
        "maxdd": dd,
        "mean_monthly_spread": float(ms.mean()) if len(ms) else float("nan"),
        "ann_spread": ann_spread,
        "sharpe_ann": sharpe,
        "t": t,
        "first": str(monthly_spread.index[0]) if len(ms) else "",
        "last": str(monthly_spread.index[-1]) if len(ms) else "",
    }


if __name__ == "__main__":
    import json

    out = {}
    for mode in MODE_REGISTRY:
        algo = EchoMomentum.from_registry(mode)
        res = algo.run()
        st = _stats(res.equity, res.monthly_spread)
        out[mode] = st
        print(
            f"{mode:24s} n={st['n_months']} bookCAGR={st['book_cagr'] * 100:6.2f}% "
            f"spread={st['mean_monthly_spread'] * 100:6.3f}%/mo "
            f"annSpread={st['ann_spread'] * 100:6.2f}% Sharpe={st['sharpe_ann']:5.2f} "
            f"t={st['t']:5.2f} MaxDD={st['maxdd'] * 100:6.2f}% "
            f"eq_end={res.equity.iloc[-1]:.4f} flat={bool(res.equity.nunique() <= 1)} "
            f"[{st['first']} -> {st['last']}]",
            flush=True,
        )
    diag, summ = diagnostic_78()
    diag_path = os.path.join(DATA_DIR, "echo_uspit_validation.csv")
    diag.to_csv(diag_path, index=False)
    print("DIAGNOSTIC SUMMARY (78 combos, mean monthly H-L spread):")
    for m, s in summ.items():
        print(
            f"  {m}: distant-start={s['distant_start_mean'] * 100:.3f}%/mo "
            f"near-start={s['near_start_mean'] * 100:.3f}%/mo "
            f"gap={s['echo_gap_pp']:+.2f}pp "
            f"share_pos={s['share_positive']:.2f} "
            f"share_sig={s['share_significant']:.2f}",
            flush=True,
        )
    print(f"WROTE {diag_path} ({len(diag)} rows)")
    print(json.dumps({"modes": out, "diagnostic": summ}, indent=1))
