#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ORNSTEIN-UHLENBECK MEAN REVERSION — Quanter Lab (Serhat Girgin, Oct 2026).

Every six months, rank the S&P 500 (as then constituted) by the half-life
of mean reversion of each stock's detrended log price, take the five
shortest half-lives (or five trending stocks as the control arm), and trade
each with the same Ornstein-Uhlenbeck z-score rule: buy when the price is
1.25 stationary standard deviations below its 60-day OU mean, sell when it
comes back above -0.5, stop out below -3.5. Long only, equal fifths, the
out-of-trade fifths wait in cash.

SOURCE:
  - Practitioner research article: Serhat Girgin (Quanter Lab),
    "Ornstein-Uhlenbeck Mean Reversion Process Applied on S&P 500
    Point-in-Time Constituents over 20 Years: Short Half-Life Against
    Trending Assets",
    https://quanterlab.com/research/ornstein-uhlenbeck-mean-reversion-process-applied-on-s-p-500-point-in-time
    (published ~2026-10-24; featured in the Quantocracy roundup
    2026-10-24). Full article text read (1,220 lines).
  - This is a LABELED RECONSTRUCTION: the article publishes the complete
    rule and headline figures; the implementation below is built from
    that spec. The article is itself a registered, locked-before-running
    walk-forward study (40 six-month tests, 2006-2025), but it discloses
    that it has NO recorded search lineage ("no count of alternatives
    tried is claimed"), so the headline figures carry an unquantified
    multiple-testing caveat the author states himself.
  - The published rule, complete (Avellaneda & Lee 2010 settings):
    * Universe: S&P 500 members as the index stood on each selection
      date (point-in-time).
    * Selection: every six months, first trading day of January and
      July. For each member: past year of daily closes, log price minus
      least-squares straight line, AR(1) fit to the residual (Kendall
      small-sample correction), half-life = -ln(2)/ln(b) trading days;
      b >= 1 -> half-life capped at 999 days.
    * Short half-life portfolio: the five stocks with the shortest
      half-life (~1 week). Trending portfolio (control): five with long
      half-life, ranked half on half-life and half on the past-year
      line slope.
    * Trade (daily, same rule for every stock): mean and stationary SD
      from the past 60 trading days; z = (close - mean)/std. Buy when
      z < -1.25; sell when z rises above -0.5; stop out when z < -3.5
      and do not re-buy until z is back above -3.5. Long only, fills
      at that day's close.
    * Sizing: equal shares - each of the five holds 1/5 of the money
      while in a trade; out-of-trade fifths wait in cash. (Half/full
      Kelly variants exist as separate studies; equal-share is the main
      record.)
    * Re-select every six months; 40 six-month tests, Jan 2006-Dec 2025.
  - Published numbers (before trading costs, prices without dividends):
      Short half-life: $1 -> $2.78 (2006-2025), 5.2%/yr, Sharpe 0.55,
        win rate 67%, MaxDD -33% (2008), 913 trades, ~9 trades per
        stock per year, ~3/4 of money in cash on average.
      Trending: $1 -> $1.90, 3.3%/yr, Sharpe 0.29, MaxDD -41%,
        win rate 64%, 844 trades.
      SPY: $1 -> $5.38, 8.8%/yr, Sharpe 0.51, MaxDD -56%.
      At SPY's risk (each share 1.88x bigger): short half-life
        $1 -> $5.75 vs SPY $5.38 (9.1%/yr vs 8.8%/yr, MaxDD 55% vs 56%).
      Kelly: half Kelly $2.90, full Kelly $3.01; at SPY's risk full
        Kelly 7.9%/yr - WORSE than equal shares. "Kelly changed little."
      Costs at 0.1% per purchase and sale: -1.8pp/yr from the short
        half-life portfolio as run, -3.4pp at SPY's risk.
      Year-by-year (short half-life): 2007 +18.8%, 2008 -20.2%,
        2009 -1.2%, 2011 +7.1%, 2018 +8.7%, 2022 +7.0%, 2023 -2.3%,
        2024 +19.4%, 2025 +2.8% (SPY 2008 -38.3%, 2022 -19.5%).
      The short half-life arm beat the trending arm in 23 of 40 windows;
        paired Sharpe of the difference 0.14; block bootstrap
        P(short beats trending) = 74.9%.
      Median short half-life stock: half-life 4-9 trading days in every
        test. Most-picked: NiSource (4 tests), TJX, ExxonMobil,
        Cencora, Mastercard, Dominion, Aptiv, FirstEnergy (3 each).
        Trending most-picked: AMD, NVIDIA (6 each), Apple, Meta (4).
    - Author's own caveats (carried verbatim): the test cannot say how
      much of the gap comes from the half-life itself vs avoiding
      trending stocks; ~1/3 of 2006 index members missing from the
      author's data; the Kelly formula changed little because most
      stocks made too few trades for it.
  - Labeled deviations in this build:
      D1 (dividends): the article's prices EXCLUDE dividends; this build
        uses repo adjusted (total-return) closes, so our levels run
        higher - most for SPY B&H (+~2pp/yr, per the rocmom build),
        least for the arms (in stocks only ~25% of days). Sharpe/MaxDD/
        win-rate comparisons are the meaningful replication check, not
        the $1-> level.
      D2 (coverage): repo PIT membership starts 1996, but
        taa_prices.csv has NO column at all for ~150 of the 480 members
        on 2006-01-03 (delisted names the repo never carried), and a
        further ~50 fail the >=200-valid-closes rule, so only 280/480
        (58%) are measurable in 2006 vs the author's ~2/3. Early
        selections are drawn from a survivor-tilted pool; coverage
        rises to 489/506 (97%) by Jul 2025. The 2006-2010 numbers are
        the least comparable.
      D3 (Kelly): half/full Kelly modes are NOT built. The author's own
        finding is that Kelly changed little (half $2.90 vs $2.78; at
        SPY's risk full Kelly was worse), and Kelly sizing needs a
        prior-year trade simulation per stock per window. Equal-share
        is the article's main record; Kelly is documented in the spec
        for a later build.
      D4 (membership): a stock removed ON the selection date is already
        out (date_removed > s required), matching the quanterlab_rocmom
        build; the article does not state its convention.
      D5 (z-score AR): the article specifies the Kendall correction for
        the half-life measurement; this build applies the SAME
        Kendall-corrected AR(1) coefficient to the daily z-score's
        stationary SD (sigma_e / sqrt(1 - b^2)), since the z is the
        same OU model fit on 60 days. Uncorrected, the 60-day beta is
        biased toward 0 and the stationary SD is overstated.
      D6 (gaps): scattered price gaps are forward-filled up to 5
        trading days, window-local; a longer gap disqualifies the
        candidate for that selection. The article says only "reliable
        price history".
      D7 (sleeves): "each stock gets a fifth of the money" is read as
        five INDEPENDENT fifths: at each window start the money is
        split into five equal sleeves, one per stock; a sleeve is either
        fully in its stock or fully in cash, and its value drifts
        independently (no rebalancing between sleeves, no cash cap on
        a later buy - its fifth was waiting in cash). The portfolio
        return is the drifting-weight average of the sleeve returns.
      D8 (window stitching): each six-month test starts in cash and the
        day between tests is carried with what the portfolio held at
        the previous close, exactly as the article states: the return
        ON a selection date is earned by the PREVIOUS window's final
        positions, not by the new sleeve. A builder concatenating
        per-window sleeve returns would differ on all 39 transition
        days.
      D9 (costs): the article's tests charge NO costs; this build also
        charges none (the 0.1% figures above are the author's
        after-the-fact cost estimates, not charged in the tests).
      D10 (data-quality screen): the repo panel carries broken series
        for some delisted names (CPWR, EP: price flat for weeks, then a
        jump to an exact multiple - a stale-vendor artifact, not a
        market price). A candidate is disqualified at selection if its
        raw 252-day window has 5+ consecutive unchanged closes or any
        one-day |return| > 100%. Without the screen CPWR was picked in
        4 windows and produced +100-376% "trades" from the artifact.
        The screen is a data-hygiene rule, not a signal filter; the
        article's clean vendor data needs none of it.
  - Our numbers (run 2026-10-25; pre-cost, total-return closes,
    2006-01-03 -> 2025-12-31, 40 six-month tests):
      ou_shorthl: $1 -> $2.51, CAGR 4.72%, Sharpe 0.52, MaxDD -25.26%
        (peak 2008-09-19 -> trough 2009-03-09); 722 trades, win rate
        68.6%, avg win +3.19%, avg loss -4.68%, avg exposure 20.6%
        (3.6 trades/stock/yr); at SPY's risk (x1.97): $5.10, 8.49%/yr,
        MaxDD -45.74%. Median short half-life 5.4d (range 3.9-7.7d
        across tests) vs article 4-9d. H2-2006 five: SNA, BAX, AXP,
        GL, MET (article: AXP among them, half-life ~6d); AXP traded
        3 times (article: 6).
      ou_trending: $1 -> $3.10, CAGR 5.83%, Sharpe 0.52, MaxDD -30.27%
        (peak 2018-06-29 -> trough 2020-03-23); 675 trades, win rate
        66.8%, avg win +4.63%, avg loss -6.53%, avg exposure 19.6%;
        at SPY's risk (x1.58): $5.22, 8.62%/yr, MaxDD -44.60%.
        Median trending half-life 413d.
      SPY B&H same window (total-return): $7.80, 10.82%, Sharpe 0.63,
        MaxDD -55.19% (article ex-div: $5.38 / 8.8% / 0.51 / -56%).
      Paired windows: short beat trending in 20/40 (article 23/40).
      B/X-implied equity matches the sleeve equity exactly
        (max abs diff 0.000000), so the runner recomputation is exact.
      Coverage: first selection 279 measurable of 330 in-panel members
        (480 total members; 150 have no repo price column), last
        489/495. D10 screen disqualified 26 candidate-selections
        (EP 13, CPWR 8).
    VERDICT: VALIDATED-WITH-DISCLOSED-GAPS (partial). The short arm's
      mechanics replicate nearly exactly - win rate 68.6% vs 67%,
      avg win +3.19% vs +3.2%, avg loss -4.68% vs -4.7%, median
      half-life 5.4d vs 4-9d, level within 0.5pp/yr ($2.51 vs $2.78),
      Sharpe 0.52 vs 0.55. The CONTRAST does not replicate on our
      data: our trending arm ends HIGHER ($3.10 vs $2.51) and the
      paired win rate is 20/40 vs the article's 23/40 - most plausibly
      the survivor-tilted early pool (D2: the delisted trending names
      that crashed are missing from the repo panel, so our trending
      arm avoids the article's -41% drawdown). The at-equal-risk SPY
      edge also does not replicate in total-return terms ($5.10 vs
      SPY $7.80; the article's $5.75 vs $5.38 is ex-div and its margin
      is thin). A raw-price (non-detrended) z-score variant was tested
      and REJECTED: win rate 0.6%, CAGR ~0% - the detrended reading
      of section 3.6 is confirmed by the experiment.

ALGORITHM INTUITION:
  The Ornstein-Uhlenbeck process is the textbook model of mean reversion:
  a price pulled toward a level, with the pull strength read off as a
  half-life. A short half-life means the spring is stiff - a dip below
  the mean is pulled back within days, so a rule that buys 1.25
  stationary SDs below the mean and sells at -0.5 gets many quick
  round trips. A trending stock has almost no pull: its price keeps
  moving away, the rule buys too early into a fall that keeps going,
  and the -3.5 stop is the only thing that limits the damage. The
  half-life is therefore not a signal itself but a SELECTION filter:
  it tells the trader WHERE the same mean-reversion rule is worth
  running. The bet is that the half-life measured on the past year
  persists into the next six months - the article checks this directly
  (median short half-life stock re-measured ~12 days on the six months
  traded, vs ~16 days for made-up random prices with no pull at all).

WHEN IT WORKS:
  Sharp, short-lived dislocations in otherwise range-bound names -
  utilities and staples dominate the most-picked list (NiSource,
  Dominion, FirstEnergy), the classic mean-reverting cohort. In the
  six-month tests where SPY fell, the short half-life portfolio beat
  SPY 9 times out of 10: the rule is mostly in cash and only buys
  dips, so it sidesteps the crash leg. 2007 (+18.8% vs SPY +3.2%),
  2018 (+8.7% vs SPY -6.3%), 2022 (+7.0% vs SPY -19.5%) are the
  showcase years. The edge is defensive: it loses less, and at equal
  risk it roughly matches SPY.

WHEN IT DOESN'T:
  Strong trending bull years, where the rule's selectivity is a tax:
  it sits in cash ~75% of the time and holds little of the market's
  rise - 2009 (-1.2% vs SPY +23.5%), 2013 (+11.6% vs +29.7%), 2019
  (+7.2% vs +28.8%), 2021 (+5.6% vs +27.0%). Unlevered it trails
  buy-and-hold by ~3.6pp/yr over the full 20 years. The trending arm
  is the failure mode made visible: the same rule on long half-life
  names wins less often on bigger swings (avg win +4.2% vs avg loss
  -6.3%) and ends at $1.90. The 2023 window is the widest single
  loss of the comparison: short -17.0pp behind trending in H2 2023
  (trending +13.6% in the half).

PAPER-UNIQUE ITEMS:
  - The half-life itself as a SELECTION filter (not a signal): 252-day
    detrended log-price AR(1) with Kendall small-sample correction,
    capped at 999 days; the five shortest vs a composite-ranked
    trending five (50% half-life rank + 50% slope rank).
  - The Avellaneda & Lee (2010) settings used verbatim and fixed in
    advance for every stock in every test: 60-day OU window, buy
    z < -1.25, sell z > -0.5, stop z < -3.5 with no re-buy until
    z > -3.5. The article notes its optimizer card held a single
    setting, so nothing was fitted.
  - Semiannual cadence on the FIRST TRADING DAY of January and July,
    40 locked tests, 2006-2025 - not the library's monthly convention.
  - Five independent equal fifths with the out-of-trade fifth in cash
    earning 0% (D7); ~3/4 of the money in cash on average.
  - The paired, window-by-window comparison design (same 40 windows,
    same rule, only the selection differs) with a block-bootstrap
    P(beat) = 74.9% and a paired Sharpe of 0.14 - the claim is the
    DIFFERENCE between arms, not the level of either.
  - No other library file selects stocks by OU half-life:
    strategy_spectralarb.py mentions Ornstein-Uhlenbeck only as an
    entry/exit inside a spectral-clustering long-short book (different
    universe, rule, and selection); strategy_volmanaged.py mentions
    Avellaneda only in passing. Not a duplicate.

DRAWDOWN ANATOMY:
  (Article figures, 2006-2025, OBSERVED in the source; our run's episodes
  are appended after the first run.)
  - Worst episode, short half-life: -33% in the 2008 crash (article).
    The rule was buying dips into a falling market that kept falling:
    2008 -20.2% for the year, H2 2008 -20.0% in a single six-month
    test. The -3.5 stop limited each trade's loss (worst single trade
    -43%), but the losses came in sequence as every dip reverted
    downward instead of up. Mechanism: the half-life filter selects
    for fast reversion, and in a crash the reversion is to a LOWER
    level - the detrended residual keeps making new lows, so the
    spring never snaps back. Lesson: the rule's protection is
    position size and cash, not the stop. [observed in source]
  - Worst episode, trending arm: -41% (2008), worst single trade -56%.
    Same mechanism, larger swings: trending stocks swung ~34%/yr vs
    ~25%/yr for short half-life names, so both wins (+4.2% avg) and
    losses (-6.3% avg) were a third larger. [observed in source]
  - SPY's worst: -56% (2008-2009). The short half-life portfolio's
    -33% is its main selling point: it fell materially less than the
    market it trails in bull years. At SPY's risk (1.88x) the
    short half-life MaxDD rises to -55%, i.e. the drawdown advantage
    is entirely a low-exposure effect, not a timing effect. [observed
    in source]
  - [OUR RUN] Worst episode, short half-life: peak 2008-09-19 ->
    trough 2009-03-09, -25.26%. The rule bought dips through the
    post-Lehman slide and the -3.5 stops fired repeatedly; the
    drawdown is shallower than the article's -33% because our 2008
    year was milder (-7.7% vs the article's -20.2%) - our H2-2008
    five (drawn from the survivor-tilted pool) avoided the worst
    names. The drawdown is a slow grind, not a single crash ride:
    the equity peaked before Lehman and did not recover until after
    the March 2009 bottom. [observed]
  - [OUR RUN] Worst episode, trending arm: peak 2018-06-29 -> trough
    2020-03-23, -30.27%. The 2018-2020 trending picks rode the
    late-cycle growth names into the COVID crash; the rule's dips
    kept triggering buys into a falling market and the stops did not
    prevent a two-year drawdown. [observed]
  - [OUR RUN] The 2020 COVID crash is NOT the short arm's worst
    episode (-1.5% for the year vs the article's +11.3%): our
    H1-2020 five caught the March dip-buying window poorly (the
    z-score stayed below -3.5 through the fastest fall, blocking
    re-buys until the bounce was half over). [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_oumeanrev.py
  - Literature: docs/literature/web/quanterlab-oumeanrev/
  - Spec: docs/specs/oumeanrev.md
  - Our numbers (run 2026-10-25; pre-cost, total-return closes,
    2006-01-03 -> 2025-12-31, 40 six-month tests):
      ou_shorthl: $1 -> $2.51, CAGR 4.72%, Sharpe 0.52, MaxDD -25.26%
        (2008-09-19 -> 2009-03-09); 722 trades, win 68.6%, avg win
        +3.19%, avg loss -4.68%, avg exposure 20.6%.
      ou_trending: $1 -> $3.10, CAGR 5.83%, Sharpe 0.52, MaxDD -30.27%
        (2018-06-29 -> 2020-03-23); 675 trades, win 66.8%, avg win
        +4.63%, avg loss -6.53%, avg exposure 19.6%.
      SPY B&H same window (total-return): $7.80, 10.82%, 0.63, -55.19%.
      Paired windows: short beat trending 20/40 (article 23/40).
      Verdict: VALIDATED-WITH-DISCLOSED-GAPS - short-arm mechanics
      replicate nearly exactly; the short-vs-trending contrast and the
      at-equal-risk SPY edge do not replicate on our data (see SOURCE).
    SPY buy-and-hold same window is printed for context; the article's
      SPY figures are ex-dividend, ours are total-return, so the SPY
      level gap is expected (see D1).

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

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401

DATA_DIR = os.path.join(REPO_ROOT, "data")

HL_WINDOW = 252  # trading days for the half-life selection window
Z_WINDOW = 60  # trading days for the OU z-score window (A&L 2010)
Z_ENTRY = -1.25  # buy when z falls below this
Z_EXIT = -0.5  # sell when z rises above this
Z_STOP = -3.5  # stop out below this; no re-buy until z > this
TOP_N = 5  # stocks per arm
HL_CAP = 999.0  # half-life ceiling when b >= 1 (no pull-back)
MIN_VALID = 200  # min valid closes in the 252-day selection window
FIRST_YEAR, LAST_YEAR = 2006, 2025
VALID_END = pd.Timestamp("2025-12-31")
LEADIN_DAYS = 120  # calendar days of lead-in for the 60-day z window


# ============================================================
# OU MEAN REVERSION MODE REGISTRY
# ============================================================
OU_MODE_REGISTRY = {
    "ou_shorthl": {
        "label": "OU mean reversion: five shortest half-life S&P 500 "
        "(PIT), equal fifths, Avellaneda & Lee z thresholds",
        "arm": "short",
        "tickers": {},  # universe is the PIT S&P 500 panel, not fixed tickers
    },
    "ou_trending": {
        "label": "OU mean reversion control: five trending S&P 500 (PIT, long half-life + rising slope), same rule",
        "arm": "trending",
        "tickers": {},
    },
}
MODE_REGISTRY = OU_MODE_REGISTRY


def _load_panel():
    """PIT price panel: taa_prices.csv (adjusted = total-return closes),
    trading days only, plus S&P 500 membership history."""
    taa_path = ensure_cache("taa_prices.csv")
    px = pd.read_csv(taa_path, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px = px[px.index.dayofweek < 5]
    # Trading days only: the panel carries weekday rows for market
    # holidays (all-NaN, e.g. 2006-01-02); drop them so the first
    # trading day of January 2006 is 2006-01-03, as in the article,
    # and so 252-row windows are 252 true trading days.
    px = px[px["SPY"].notna()]
    mem = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")
    return px, mem


def _signal_dates(px):
    """First trading day of January and July, 2006->2025 (40 tests)."""
    dates = []
    for y in range(FIRST_YEAR, LAST_YEAR + 1):
        for m in (1, 7):
            d = pd.Timestamp(y, m, 1).as_unit("ns")
            loc = px.index.searchsorted(d)
            if loc < len(px.index):
                dates.append(px.index[loc])
    return pd.DatetimeIndex(sorted(set(dates)))


def _members_at(mem, t):
    """PIT S&P 500 members at t (D4: removed ON t is already out)."""
    m = mem[(mem["date_added"] <= t) & ((mem["date_removed"].isna()) | (mem["date_removed"] > t))]
    return list(m["ticker"].unique())


def _kendall_beta(beta, n_pairs):
    """Kendall (1954) small-sample correction for an AR(1) coefficient.

    Inverts E[b_hat] ~= b - (1 + 3b)/n: b_corrected = (n*b_hat + 1)/(n-3).
    """
    return (n_pairs * beta + 1.0) / (n_pairs - 3.0)


def _select(px, mem, s):
    """Half-life selection at selection date s.

    Returns (short5, trending5, diag). short5 = five shortest half-lives;
    trending5 = top five by composite rank (50% half-life rank + 50%
    slope rank). diag carries coverage and median-half-life diagnostics.
    """
    diag = {"n_members": 0, "n_cands": 0, "med_hl_short": np.nan, "med_hl_trend": np.nan, "n_dq": 0, "dq_sample": []}
    members = [t for t in _members_at(mem, s) if t in px.columns]
    diag["n_members"] = len(members)
    if not members:
        return [], [], diag
    loc = px.index.get_loc(s)
    if loc < HL_WINDOW:
        return [], [], diag
    win = px.iloc[loc - HL_WINDOW + 1 : loc + 1][members]
    valid = win.notna().sum()
    cands = [t for t in members if valid[t] >= MIN_VALID]
    # D10 data-quality screen on the RAW window (before ffill): a
    # candidate is disqualified if its price was unchanged for 5+
    # consecutive trading days (stale vendor series - the CPWR/EP
    # artifact: flat for weeks, then a jump to an exact multiple) or
    # if any one-day |return| exceeds 100% (bad tick or a corporate
    # event that makes the 252-day half-life meaningless). A genuine
    # S&P 500 stock essentially never closes unchanged 5 days running.
    rets_raw = win[cands].pct_change(fill_method=None)
    flat5 = (rets_raw == 0.0).rolling(5, min_periods=5).sum().ge(5).any()
    maxjump = rets_raw.abs().max()
    dq = [t for t in cands if bool(flat5.get(t, False)) or float(maxjump.get(t, 0.0)) > 1.0]
    diag["n_dq"] = len(dq)
    diag["dq_sample"] = dq[:10]
    cands = [t for t in cands if t not in set(dq)]
    w = win[cands].ffill(limit=5)  # D6: window-local ffill, max 5 days
    ok = w.notna().all()
    cands = [t for t in cands if ok[t]]
    diag["n_cands"] = len(cands)
    if not cands:
        return [], [], diag
    Y = np.log(w[cands].to_numpy(dtype=float))  # (252, n_cands)
    n = HL_WINDOW
    t = np.arange(n, dtype=float)
    tc = t - t.mean()
    denom = float((tc**2).sum())
    slope = (tc @ Y) / denom
    intercept = Y.mean(axis=0) - slope * t.mean()
    R = Y - (intercept + np.outer(t, slope))
    r_lag, r_cur = R[:-1], R[1:]
    den = (r_lag**2).sum(axis=0)
    beta = np.where(den > 0, (r_cur * r_lag).sum(axis=0) / np.where(den > 0, den, 1.0), np.nan)
    beta_c = _kendall_beta(beta, n - 1)
    with np.errstate(divide="ignore", invalid="ignore"):
        hl = np.where(
            (beta_c > 0) & (beta_c < 1),
            -np.log(2.0) / np.log(np.where((beta_c > 0) & (beta_c < 1), beta_c, np.nan)),
            HL_CAP,
        )
    hl = np.where(np.isfinite(hl), hl, HL_CAP)
    df = pd.DataFrame({"ticker": cands, "hl": hl, "slope": slope})
    short = df.sort_values(["hl", "ticker"], ascending=[True, True])
    short5 = short["ticker"].head(TOP_N).tolist()
    diag["med_hl_short"] = float(np.median(df.loc[df["ticker"].isin(short5), "hl"]))
    df["hl_pct"] = df["hl"].rank(pct=True)
    df["slope_pct"] = df["slope"].rank(pct=True)
    df["comp"] = 0.5 * df["hl_pct"] + 0.5 * df["slope_pct"]
    trend = df.sort_values(["comp", "hl", "slope", "ticker"], ascending=[False, False, False, True])
    trend5 = trend["ticker"].head(TOP_N).tolist()
    diag["med_hl_trend"] = float(np.median(df.loc[df["ticker"].isin(trend5), "hl"]))
    return short5, trend5, diag


def _ou_z(logc, window=Z_WINDOW):
    """OU z-score series for one stock's log closes (D5).

    Each day, OLS-detrend the past `window` log closes, fit an AR(1)
    (Kendall-corrected) to the residual, and return
    z = residual[-1] / sigma_stat where sigma_stat is the stationary SD
    sigma_e / sqrt(1 - b^2) (fallback: residual std when b is outside
    [0, 1)). Days without a full window return NaN.
    """
    y = logc.to_numpy(dtype=float)
    n = len(y)
    z = np.full(n, np.nan)
    t = np.arange(window, dtype=float)
    tc = t - t.mean()
    denom = float((tc**2).sum())
    for i in range(window - 1, n):
        w = y[i - window + 1 : i + 1]
        if not np.isfinite(w).all():
            continue
        slope = float(tc @ w) / denom
        inter = float(w.mean()) - slope * t.mean()
        r = w - (inter + slope * t)
        rl, rc = r[:-1], r[1:]
        den = float((rl**2).sum())
        if den <= 0:
            continue
        beta = float((rc * rl).sum()) / den
        beta_c = _kendall_beta(beta, window - 1)
        e = rc - beta_c * rl
        sig_e = float(np.std(e, ddof=1)) if len(e) > 1 else np.nan
        if 0.0 <= beta_c < 1.0:
            sig_stat = sig_e / np.sqrt(1.0 - beta_c**2)
        else:
            sig_stat = float(np.std(r, ddof=1))
        if np.isfinite(sig_stat) and sig_stat > 1e-12:
            z[i] = r[-1] / sig_stat
    return pd.Series(z, index=logc.index)


def _simulate_window(px, picks, s, dates):
    """Simulate one six-month window for the five picks (D7 sleeves).

    `dates` are the window's decision days [s, next selection date).
    Returns (in_after, G, trades, open_trades):
      in_after: DataFrame of post-decision in/out (1/0) per pick per day
      G: DataFrame of sleeve growth from the window start (G[s] = 1)
      trades: completed trades (entry/exit closes, gain, exit reason)
      open_trades: [(ticker, entry_px)] still held at window end
    """
    in_after = pd.DataFrame(0.0, index=dates, columns=picks)
    G = pd.DataFrame(1.0, index=dates, columns=picks)
    trades = []
    open_trades = []
    ext_start = s - pd.Timedelta(days=LEADIN_DAYS)
    for tk in picks:
        close_ext = px.loc[ext_start : dates[-1], tk].ffill(limit=5)
        if close_ext.isna().any():
            continue
        z = _ou_z(np.log(close_ext)).reindex(dates)
        closes = close_ext.reindex(dates)
        held = False
        entry_px = np.nan
        entry_dec = None
        status = np.zeros(len(dates), dtype=float)
        prev_close = np.nan
        for i, d in enumerate(dates):
            c = float(closes.iloc[i])
            zv = z.iloc[i]
            if held:
                if np.isfinite(zv) and (zv > Z_EXIT or zv < Z_STOP):
                    trades.append(
                        {
                            "ticker": tk,
                            "entry_dec": entry_dec,
                            "entry_px": entry_px,
                            "exit_dec": d,
                            "exit_px": c,
                            "gain": c / entry_px - 1.0,
                            "via": "exit" if zv > Z_EXIT else "stop",
                        }
                    )
                    held = False
            else:
                if np.isfinite(zv) and (Z_STOP < zv < Z_ENTRY):
                    held = True
                    entry_px = c
                    entry_dec = d
            status[i] = 1.0 if held else 0.0
            prev_close = c
        if held:
            open_trades.append((tk, entry_px, entry_dec))
        in_after[tk] = status
        # Sleeve growth: sleeve earns the stock return on day u only if
        # it was in after the decision at u-1 (D7). G[s] = 1.
        rets = closes.pct_change(fill_method=None)
        sr = pd.Series(0.0, index=dates)
        for i in range(1, len(dates)):
            if status[i - 1] > 0 and np.isfinite(rets.iloc[i]):
                sr.iloc[i] = float(rets.iloc[i])
        G[tk] = (1.0 + sr).cumprod()
    return in_after, G, trades, open_trades


class OuMeanRevResults:
    def __init__(self, B, X, equity, picks, trades, diags):
        self.B = B
        self.X = X
        self.equity = equity
        self.picks = picks  # {date: {"short": [...], "trending": [...]}}
        self.trades = trades  # completed trades (incl. boundary closes)
        self.diags = diags  # per-selection coverage diagnostics


class OuMeanRev(Algo):
    """Quanter Lab OU half-life mean reversion (Girgin), labeled
    reconstruction."""

    def __init__(self, arm: str = "short", mode: str = "ou_shorthl", **kwargs):
        super().__init__(min_history_days=HL_WINDOW + Z_WINDOW, **kwargs)
        self.arm = arm
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "OuMeanRev":
        key = mode.lower()
        if key not in OU_MODE_REGISTRY:
            raise ValueError(f"Unknown OuMeanRev mode: {mode}")
        cfg = OU_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return OuMeanRev(arm=cfg["arm"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> OuMeanRevResults:
        px, mem = _load_panel()
        sig = _signal_dates(px)
        sig = sig[sig <= VALID_END]
        last_day = px.index[px.index <= VALID_END][-1]
        daily_idx = px.index[(px.index >= sig[0]) & (px.index <= last_day)]
        # Window k decision days: [s_k, s_{k+1}); last window runs to
        # the last data day inclusive.
        ends = list(sig[1:]) + [last_day + pd.Timedelta(days=1)]
        win_days = []
        for k, s in enumerate(sig):
            win_days.append(daily_idx[(daily_idx >= s) & (daily_idx < ends[k])])

        picks_rec, diags = {}, {}
        all_trades = []
        # Per-window simulation outputs, kept for the equity stitching.
        win_out = []  # (s, dates, picks, in_after, G)
        for k, s in enumerate(sig):
            dates = win_days[k]
            if len(dates) == 0:
                continue
            short5, trend5, dg = _select(px, mem, s)
            picks_rec[str(s.date())] = {"short": short5, "trending": trend5}
            diags[str(s.date())] = dg
            picks = short5 if self.arm == "short" else trend5
            in_after, G, trades, open_tr = _simulate_window(px, picks, s, dates)
            all_trades.extend(trades)
            # Open trades close at the next window's first close (the
            # boundary day's close is earned by the old position, D8);
            # the last window's open trades close at the final date.
            if k + 1 < len(sig):
                exit_dec = sig[k + 1]
            else:
                exit_dec = last_day
            for tk, entry_px, entry_dec in open_tr:
                exit_px = (
                    float(px.loc[exit_dec, tk])
                    if tk in px.columns and exit_dec in px.index and np.isfinite(px.loc[exit_dec, tk])
                    else np.nan
                )
                if np.isfinite(exit_px):
                    all_trades.append(
                        {
                            "ticker": tk,
                            "entry_dec": entry_dec,
                            "entry_px": entry_px,
                            "exit_dec": exit_dec,
                            "exit_px": exit_px,
                            "gain": exit_px / entry_px - 1.0,
                            "via": "window-end",
                        }
                    )
            win_out.append((s, dates, picks, in_after, G))

        # ---- Equity stitching (D7/D8) ----
        E = pd.Series(np.nan, index=daily_idx, dtype=float)
        prev = None  # (last_day, picks, G, in_after, E_at_last)
        for k, (s, dates, picks, in_after, G) in enumerate(win_out):
            # Five fifths (D7): a missing pick's fifth stays in cash
            # (growth 1.0), so L averages over 5 sleeves, not len(picks).
            n_cash = TOP_N - len(picks)
            L = (G.sum(axis=1) + float(n_cash)) / float(TOP_N) if picks else pd.Series(1.0, index=dates)
            if k == 0:
                e_s = 1.0
            else:
                p_last, p_picks, p_G, p_in, e_last = prev
                # Boundary return on day s, earned by the previous
                # window's final sleeve weights (D8). Only sleeves
                # actually HELD in the stock at the last decision day
                # earn it - a sleeve in cash earns 0, not the stock's
                # return (a cash sleeve's G is its frozen value).
                p_L_last = (
                    (float(p_G.sum(axis=1).iloc[-1]) + float(TOP_N - len(p_picks))) / float(TOP_N) if p_picks else 1.0
                )
                rp = 0.0
                for tk in p_picks:
                    held_last = float(p_in[tk].iloc[-1]) if tk in p_in.columns else 0.0
                    if held_last <= 0:
                        continue
                    w_old = 0.2 * float(p_G[tk].iloc[-1]) / p_L_last if p_L_last > 0 else 0.0
                    c0 = float(px.loc[p_last, tk])
                    c1 = float(px.loc[s, tk])
                    if np.isfinite(c0) and np.isfinite(c1) and c0 > 0:
                        rp += w_old * (c1 / c0 - 1.0)
                e_s = e_last * (1.0 + rp)
            E.loc[dates] = e_s * L
            prev = (dates[-1], picks, G, in_after, float(E.loc[dates[-1]]))
        E = E.ffill()

        # ---- B matrix (post-decision weights as fractions of E) ----
        all_picks = sorted({t for _, _, p, _, _ in win_out for t in p})
        cols = all_picks + ["CASH"]
        B = pd.DataFrame(0.0, index=daily_idx, columns=cols)
        for k, (s, dates, picks, in_after, G) in enumerate(win_out):
            e_s = float(E.loc[s])
            for tk in picks:
                held = in_after[tk].to_numpy(dtype=float)
                w = 0.2 * e_s * G[tk].to_numpy(dtype=float) / E.loc[dates].to_numpy(dtype=float)
                B.loc[dates, tk] = np.where(held > 0, w, 0.0)
        B["CASH"] = 1.0 - B[all_picks].sum(axis=1)
        B = B.clip(lower=0.0)

        X = 1.0 + px.pct_change(fill_method=None).fillna(0.0)
        return OuMeanRevResults(B=B, X=X, equity=E, picks=picks_rec, trades=all_trades, diags=diags)


__all__ = ["OuMeanRev", "OU_MODE_REGISTRY", "MODE_REGISTRY", "OuMeanRevResults"]

# ============================================================
# Validation / smoke test
# ============================================================


def _stats(eq: pd.Series, freq: int = 252):
    """Article-style stats: CAGR, daily Sharpe (rf=0), MaxDD."""
    eq = eq.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    vol = r.std()
    sharpe = float(r.mean() / vol * np.sqrt(freq)) if vol > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


if __name__ == "__main__":
    _px, _mem = _load_panel()
    _sig = _signal_dates(_px)
    _sig = _sig[_sig <= VALID_END]
    _last = _px.index[_px.index <= VALID_END][-1]
    _idx = _px.index[(_px.index >= _sig[0]) & (_px.index <= _last)]
    _spy = _px["SPY"].loc[_idx]
    _spy_eq = (_spy / _spy.iloc[0]).copy()
    _sc, _ssh, _sdd = _stats(_spy_eq)
    print(
        f"SPY B&H (total-return closes, same window): "
        f"${_spy_eq.iloc[-1]:.2f} CAGR={_sc:.2%} Sharpe={_ssh:.2f} "
        f"MaxDD={_sdd:.2%}  [article ex-div: $5.38 / 8.8% / 0.51 / -56%]"
        f"",
        flush=True,
    )
    _results = {}
    for _mode in OU_MODE_REGISTRY:
        _algo = OuMeanRev.from_registry(_mode)
        _res = _algo.run()
        _results[_mode] = _res
        _eq = _res.equity
        _c, _sh, _dd = _stats(_eq)
        _tr = _res.trades
        _wins = [t for t in _tr if t["gain"] > 0]
        _aw = float(np.mean([t["gain"] for t in _wins])) if _wins else 0.0
        _al = float(np.mean([t["gain"] for t in _tr if t["gain"] <= 0])) if _tr else 0.0
        _expo = float((1.0 - _res.B["CASH"]).mean())
        print(
            f"{_mode}: {_eq.index[0].date()}->{_eq.index[-1].date()} "
            f"${_eq.iloc[-1]:.2f} CAGR={_c:.2%} Sharpe={_sh:.2f} "
            f"MaxDD={_dd:.2%}",
            flush=True,
        )
        print(
            f"   trades={len(_tr)} win_rate="
            f"{len(_wins) / max(len(_tr), 1):.1%} avg_win={_aw:.2%} "
            f"avg_loss={_al:.2%} avg_exposure={_expo:.1%} "
            f"trades/stock/yr="
            f"{len(_tr) / 40.0 / 5.0:.1f}",
            flush=True,
        )
        # At-SPY-risk scaling (article: daily returns x vol ratio).
        _r = _eq.pct_change().dropna()
        _sr = _spy.pct_change().dropna()
        _scale = float(_sr.std() / _r.std()) if _r.std() > 0 else 1.0
        _scaled = (1.0 + _r * _scale).cumprod()
        _cc, _csh, _cdd = _stats(_scaled)
        print(
            f"   at SPY risk (x{_scale:.2f}): ${_scaled.iloc[-1]:.2f} "
            f"CAGR={_cc:.2%} Sharpe={_csh:.2f} MaxDD={_cdd:.2%}",
            flush=True,
        )
        # B/X consistency: runner-style equity from B and X must match.
        _rets = _px.pct_change(fill_method=None)
        _br = (_res.B.shift(1) * _rets.loc[_idx]).sum(axis=1).fillna(0.0)
        _beq = (1.0 + _br).cumprod()
        _diff = float(np.abs(_beq - _eq).max())
        print(f"   B/X-implied equity max abs diff vs sleeve equity: {_diff:.6f}", flush=True)
        _dd = _eq / _eq.cummax() - 1.0
        _tr_d = _dd.idxmin()
        _pk = _eq.loc[:_tr_d].idxmax()
        print(f"   worst episode: peak {_pk.date()} -> trough {_tr_d.date()} ({_dd.min():.2%})", flush=True)
        # Selection diagnostics: median half-life + coverage.
        _meds = [d["med_hl_short"] for d in _res.diags.values()]
        _medt = [d["med_hl_trend"] for d in _res.diags.values()]
        _cov0 = list(_res.diags.values())[0]
        _covL = list(_res.diags.values())[-1]
        print(
            f"   selection: median short half-life "
            f"{np.nanmedian(_meds):.1f}d (range {np.nanmin(_meds):.1f}-"
            f"{np.nanmax(_meds):.1f}d); median trending "
            f"{np.nanmedian(_medt):.0f}d; coverage first "
            f"{_cov0['n_cands']}/{_cov0['n_members']}, last "
            f"{_covL['n_cands']}/{_covL['n_members']}",
            flush=True,
        )
        # Window win-rate vs the other arm is computed after both runs.
        # Year-by-year returns vs the article's Table 1/2. The first
        # year is measured from the first close of the window (the
        # article's 2006 starts at its first close, not end-2005).
        _yr = _eq.resample("YE").last()
        _yr_ret = _yr.pct_change()
        _yr_ret.iloc[0] = _yr.iloc[0] / _eq.iloc[0] - 1.0
        _yr_ret.index = _yr_ret.index.year
        _art = (
            {
                2006: 4.9,
                2007: 18.8,
                2008: -20.2,
                2009: -1.2,
                2010: 5.4,
                2011: 7.1,
                2012: 2.3,
                2013: 11.6,
                2014: 0.6,
                2015: 5.8,
                2016: 5.8,
                2017: 10.9,
                2018: 8.7,
                2019: 7.2,
                2020: 11.3,
                2021: 5.6,
                2022: 7.0,
                2023: -2.3,
                2024: 19.4,
                2025: 2.8,
            }
            if _mode == "ou_shorthl"
            else {
                2006: 3.3,
                2007: 4.6,
                2008: -23.1,
                2009: 1.5,
                2010: -2.0,
                2011: 19.2,
                2012: 10.7,
                2013: 11.7,
                2014: -3.2,
                2015: 13.3,
                2016: 13.9,
                2017: 1.4,
                2018: -5.1,
                2019: 1.3,
                2020: 2.1,
                2021: 10.6,
                2022: -12.3,
                2023: 29.0,
                2024: 2.6,
                2025: -2.3,
            }
        )
        print("   year-by-year (ours % vs article %):", flush=True)
        for _y in sorted(_art):
            _o = float(_yr_ret.get(_y, np.nan)) * 100.0 if _y in _yr_ret.index else float("nan")
            print(f"     {_y}: {_o:+.1f}% vs {_art[_y]:+.1f}%", flush=True)
    # Paired window comparison: short vs trending, 40 windows.
    _s_eq = _results["ou_shorthl"].equity
    _t_eq = _results["ou_trending"].equity
    _wins_s = 0
    for _k, _s in enumerate(_sig):
        _e = _sig[_k + 1] if _k + 1 < len(_sig) else _last + pd.Timedelta(days=1)
        _w = _idx[(_idx >= _s) & (_idx < _e)]
        if len(_w) < 5:
            continue
        _rs = float(_s_eq.loc[_w[-1]] / _s_eq.loc[_w[0]] - 1.0) if _w[0] in _s_eq.index else np.nan
        _rt = float(_t_eq.loc[_w[-1]] / _t_eq.loc[_w[0]] - 1.0) if _w[0] in _t_eq.index else np.nan
        if np.isfinite(_rs) and np.isfinite(_rt) and _rs > _rt:
            _wins_s += 1
    print(f"paired windows: short half-life beat trending in {_wins_s}/40 (article: 23/40)", flush=True)
    # Sanity check on the article's Figure 2 example: AXP in H2 2006.
    _h2 = _results["ou_shorthl"].picks.get("2006-07-03", {})
    print(f"H2-2006 short five: {_h2.get('short', [])} (article: AXP among them, half-life ~6 days)", flush=True)
    _axp_tr = [
        t
        for t in _results["ou_shorthl"].trades
        if t["ticker"] == "AXP"
        and t["entry_dec"] >= pd.Timestamp("2006-07-03")
        and t["entry_dec"] < pd.Timestamp("2007-01-03")
    ]
    print(f"AXP H2-2006 trades: {len(_axp_tr)} (article: 6, all gains)", flush=True)
