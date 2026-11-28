#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Girgin, Serhat (2026), "Navigating Mean Reversion: Breaking
    Down the Base Mechanism" (QuanterLab Research, registered Sep 24,
    2026; compiled Sep 26, 2026; study b345b7fc5960).
    https://quanterlab.com/research/navigating-mean-reversion-breaking-down-the-base-mechanism
  - Status: LABELED RECONSTRUCTION of a practitioner research article
    (not peer-reviewed). The article is unusually transparent: full
    methodology, 12 registered walks, per-year tables, per-step Sharpe
    table, paired comparison with bootstrap. Our build follows its
    stated rule exactly; the Hurst estimator is NOT specified in the
    article, so that arm uses a standard rescaled-range (R/S) Hurst
    over the prior 252 sessions and is labeled a reconstruction choice.
  - What we implemented: the paper's exact dip rule on PIT S&P 500
    members, one-year windows, $100,000 per window, each new dip takes
    1/10 of the book (shared equally when cash is short), size held to
    exit, dips skipped when the book is full. Entry: RSI(2) < 10 AND
    close above 200-day MA. Exit: first close back above 5-day MA.
    Long only, buy at signal close. Four arms: (a) every dip;
    (b) stressed-market dips only — VIX closed >= 20 the session
    before; (c) quiet slides — 3-day volume < 0.8x 50-day average
    volume AND less than half of the 3-day fall came in overnight gaps;
    (d) Hurst thirds — most mean-reverting third vs most trending
    third (R/S Hurst over the prior year, tertile split at each Jan 1
    anchor).
  - Our deviations:
    (a) WINDOW: paper 2006-2025 (20 windows); our panel
        data/sp500_ohlcv.parquet starts 2015-01-02, so we run
        2015-2025 (11 windows). 2006-2014 is NOT covered — no price
        data is invented. The 2015 window only trades once the 200-day
        MA warms up (~Oct 2015), so its yearly return is partial;
        2016-2025 are full windows.
    (b) Universe: paper's vendor had 345 members priced in 2006
        rising to 498 by 2021; our panel has 413 of 500 members in
        2015, 724 in 2020, 772 in 2025 (ever-member OHLCV panel,
        PIT-gated per year via data/membership/sp500.csv). Same
        direction of coverage gap (missing names are mostly names that
        later left the index), same flattery risk in early years.
    (c) Prices are Yahoo/FMP adjusted closes (total-return, split
        adjusted) — the paper's vendor prices leave out dividends.
        Our book therefore captures a little dividend return the paper
        does not; SPY benchmark below is price-only (spy_daily close),
        matching the paper's price-only SPY.
    (d) RSI(2): standard Wilder smoothing (ewm alpha=1/2). The paper
        does not state its RSI smoothing; Wilder is the textbook
        Connors-Alvarez convention.
    (e) Hurst: R/S estimator (see SOURCE above); the paper states only
        "split by the Hurst exponent over the prior year".
    (f) Quiet slides: "less than half of the fall came in the
        overnight gaps" implemented as (sum of overnight log returns
        over the last 3 sessions) / (3-day log return) < 0.5, with the
        3-day log return required negative. Reconstruction of the
        wording; the paper gives no formula.
    (g) The paper's book asks for 1/10 of the book per dip; we read
        "the book" as current book value (cash + marked positions).
        A day's new dips share free cash equally when the total ask
        exceeds it.
  - Validation: paper, 2006-2025, Table 1/2 (see WHERE TO FIND
    RESULTS for our 2015-2025 measured numbers). Paper headline:
    every-dip 14.2%/yr, Sharpe 0.92 pooled, no costs; at 0.1%/side
    every-dip 3.6% (Sharpe 0.30), stressed-dips 5.1% (Sharpe 0.47),
    SPY price 8.4% (Sharpe 0.52). Stressed-dips cut trades ~70%
    (740/yr vs 2,480/yr). Lead concentrated in 2020-2022; excluding
    those years the two books grow at the same pace. Gated book made
    zero trades in 2017.
  - SPY figures in the paper are PRICE-ONLY (no dividends) — labeled
    as such wherever quoted.

ALGORITHM INTUITION:
  Short-term reversal: holders forced to sell at once (margin calls,
  fund outflows, stop orders, fear) push a price below what the news
  justifies, and whoever buys from them is paid when it drifts back
  (Lehmann 1990; Jegadeesh 1990). The plainest tradeable form is
  Connors-Alvarez's two-day RSI dip: buy a sharp two-day fall while
  the long trend is still up (close above its 200-day average), sell
  at the first close back above the 5-day average. The bet is that a
  two-day washout in an uptrending stock is mostly liquidity, not
  information. The VIX gate tests Nagel (2012): reversal profits are
  largest when the VIX is high, because that is when few people are
  willing to buy — the dips that pay are the ones bought when buyers
  are scarce. The quiet-slides arm tests the same story from the
  tape: a slide on thin volume with no overnight news gap reads as
  selling that runs out. The Hurst arm tests whether the stock's own
  prior-year character (mean-reverting vs trending) predicts which
  dips pay.

WHEN IT WORKS:
  Stressed markets where forced selling is broad and liquidity is
  scarce — the paper's lead was made in 2020-2022, and the gated
  book gained in 2022 while every-dip and SPY both lost. Wide,
  high-dispersion tapes with many simultaneous dips (the book holds
  many names, so the edge is a cross-sectional average, not a single
  call). Before costs it beat the index in most windows.

WHEN IT DOESN'T:
  Calm bull years: the gated book sits almost idle (zero trades in
  2017; a small part of every-dip's gain in 2013) and forfeits the
  market's drift while sitting in cash that earns nothing. Grinding
  declines where the 200-day filter fails late: it did not protect in
  2008 (lost a little more than every-dip). Any cost above ~0.05%
  a side: every-dip trades ~2,480 times a year, and each hundredth
  of a percent a side takes about one point of growth a year off it;
  it matches SPY's price at about 0.05% a side. Excluding 2020-2022
  the two books grow at the same pace — the edge is
  2020-2022-concentrated, not a standing property.

PAPER-UNIQUE ITEMS:
  - The book mechanic is the paper's fingerprint: 1/10-of-book per
    dip, shared equally among a day's dips when cash is short, size
    held to exit, skipped dips never re-entered mid-move. Most
    mean-reversion backtests use fixed fractional or equal-weight
    sizing; this one is deliberately cash-constrained and usually
    holds far more than ten names at far less than a tenth each.
  - The VIX gate level (20) was fixed from 1990-2005 data the walk
    does not test (VIX averaged 19.45 then), not tuned on the walk —
    a stressed market here means "VIX above its long-run average".
  - The paper reports what happens AFTER a dip with no trading
    (Table 3): 20 days after a dip the stock was up just under 1%
    on average, only 0.06pp ahead of SPY; stressed dips +2.13% vs
    calm dips +0.53% at 20 days. Most of the bounce is the market's.
  - Twelve registered walks (3 designs x 4 costs), each window
    registered before it was run; paired comparison with block
    bootstrap gives P(stressed beats every-dip) = 69%.
  - Distinct from the library's sandbox_strategy_connorsrsi.py
    (Connors RSI(4) on ETFs) and root strategy_rsi2.py (Krueger's
    index-level RSI(2) holdout): this is the only stock-level PIT
    S&P 500 RSI(2)-dip rule with a VIX gate in the library.

DRAWDOWN ANATOMY:
  - Episode: 2008 (paper Table 4, at 0.1%/side). Every-dip -12.0%,
    stressed -13.9%, SPY price -37.7%. The rule did NOT protect: the
    200-day filter keeps the book out of stocks in a long decline,
    but in a market-wide crash the dips keep coming and the bounce
    does not. [observed in paper]
  - Episode: 2013 opportunity cost (paper Table 4). Every-dip
    +22.9% vs stressed +3.8% vs SPY +26.4% at 0.1%/side. In a calm
    bull year the gate forfeits nearly the whole rally — the gated
    book's worst failure mode is idleness, not loss. [observed in
    paper]
  - Episode: 2022 divergence (paper Table 5). Every-dip -1.8%,
    stressed +12.8%, SPY -19.9%. The one year the gate both made
    money and beat the market outright — the stressed-dip bounce in
    a down year. [observed in paper]
  - Episode: cost grind (paper Figure 3/Table 1). Every-dip falls
    from 14.2%/yr at no cost to 3.6%/yr at 0.1%/side — 10.6pp of
    edge consumed by ~2,480 round trips a year. The mechanism is
    trade-count, not bad picks: each hundredth of a percent a side
    costs about one point of growth a year. [observed in paper]
  - Our-window episodes: see WHERE TO FIND RESULTS (measured
    2015-2025 MaxDD per mode). 2022 (measured): every-dip -5.21%,
    stressed +8.18%, SPY price -19.48% — the gated book's one year
    of outright outperformance, as in the paper (+12.8% there).
    2024 (measured): every-dip +21.50% vs stressed +6.33% — the
    calm-bull opportunity cost of the gate in our window, mirroring
    the paper's 2013 (+22.9% vs +3.8%). 2018 (measured): every-dip
    -11.01%, stressed -4.39%, SPY -6.35% — the gate cushioned but
    did not avoid the drawdown. [observed in our run]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_qlrsi2dips.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: QuanterLab, Girgin (Sep 2026), study b345b7fc5960.
    Paper headline (2006-2025): every-dip 14.2%/yr, Sharpe 0.92
    pooled, no costs; at 0.1%/side every-dip 3.6% (Sharpe 0.30),
    stressed 5.1% (Sharpe 0.47), SPY price 8.4% (Sharpe 0.52).
  - Our validation (2015-2025, 11 windows, PIT S&P 500, price-only
    SPY benchmark): run `python3 research/sandbox/
    sandbox_strategy_qlrsi2dips.py` — measured numbers below.
    At 0.1%/side, 2015-2025: every-dip 4.39% CAGR, pooled Sharpe
    0.37, MaxDD -27.06%, 2,482 trades/yr (paper 2006-2025: 3.6%,
    0.30, -32.2%, 2,480); stressed 6.86%, 0.65, -20.91%, 617/yr
    (paper: 5.1%, 0.47, -27.5%, 740); quiet slides -1.19%, -0.06,
    -27.54%, 546/yr (paper: 1.3%, 0.17, -33.8%, 700); Hurst-low
    2.47%, 0.25, -31.88%, 804/yr (paper: 3.5%, 0.32, -40.7%, 790);
    Hurst-high 1.85%, 0.21, -34.44%, 725/yr (paper: 2.7%, 0.27,
    -27.5%, 770). SPY price 11.53% CAGR, pooled Sharpe 0.70 on our
    window (paper full-period: 8.4%, 0.52). Cost ladder, every-dip:
    no cost 15.13%/1.03 (paper 14.2%/0.92), 0.02% 12.76%/0.89
    (12.0%/0.80), 0.05% 9.55%/0.69 (8.8%/0.61), 0.1% 4.39%/0.37
    (3.6%/0.30); stressed: no cost 10.29%/0.93 (8.6%/0.73), 0.1%
    6.86%/0.65 (5.1%/0.47). Crossover (stressed overtakes every-dip)
    between 0.05% and 0.1%/side, as in the paper (~0.08%). Per-year
    tracking is tight: 2017 stressed made ZERO trades in both ours
    and the paper; 2020 stressed +26.18% vs paper +23.4%; 2021
    every-dip 4,144 trades vs paper 4,302; 2024 every-dip 3,761 vs
    3,765. Concentration confirmed: growth excl. 2020-2022 every-dip
    +26.0% vs stressed +29.7% (same pace, as the paper says);
    2020-2022 only every-dip +27.3% vs stressed +60.0%. The 2015
    window is partial in ours (200-day MA warms up ~Oct 2015; 259
    trades vs paper 2,005) — its yearly return is not comparable.
    VERDICT: GENUINELY WORKS as a replication — every paper claim
    tested (levels, ordering, trade counts, crossover, concentration,
    zero-trade 2017) reproduces on the overlap window. The strategy
    itself trails SPY after costs (6.86% gated vs 11.53% SPY price
    on our window), exactly as the paper discloses — the edge is
    cost-fragile and 2020-2022-concentrated, and the VIX-gated
    variant is the interesting mode.
  - Spec: docs/specs/qlrsi2dips.md (builder-grade, all modes).
  - Literature: docs/literature/web/quanterlab-rsi2-dips/ (source.md
    + article copy).
  - Paper map row: added only if/when promoted to
    strategy_qlrsi2dips.py.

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

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache
from result import AlgoResult  # noqa: F401

ensure_cache("sp500_ohlcv.parquet")
ensure_cache("substack_ohlc.parquet")
ensure_cache("spy_daily.parquet")

# ============================================================
# Paper parameters (single place to update rules)
# ============================================================
RSI_LEN = 2  # two-day RSI (Connors-Alvarez)
RSI_THRESH = 10.0  # buy when RSI(2) closes below 10
MA_LONG = 200  # close must be above its 200-day average
MA_SHORT = 5  # sell at first close back above 5-day average
VIX_THRESH = 20.0  # stressed-market gate: VIX close >= 20, session before
VOL_RATIO = 0.8  # quiet slides: 3-day volume < 0.8x 50-day avg volume
VOL_SHORT = 3  # quiet-slide volume window (days)
VOL_LONG = 50  # quiet-slide volume baseline (days)
OVERNIGHT_SHARE = 0.5  # quiet slides: < half the 3-day fall overnight
HURST_LOOKBACK = 252  # Hurst exponent over the prior year (sessions)
BOOK_FRAC = 0.10  # each new dip asks for a tenth of the book
START_CAPITAL = 100_000.0  # each one-year window starts with $100,000
YEARS = list(range(2015, 2026))  # paper: 2006-2025; panel starts 2015
SQRT252 = np.sqrt(252.0)


# ============================================================
# Data loading (declare-then-use; caches linked via ensure_cache)
# ============================================================
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "substack_ohlc.parquet", "spy_daily.parquet"],
    "csv": ["membership/sp500.csv"],
}


def _load_panel():
    """S&P 500 ever-member OHLCV panel (wide, MultiIndex field/ticker).

    Returns dict of DataFrames: close, open, volume, indexed by trading
    day. Restricted to weekdays; holiday rows with flat/NaN bars are
    dropped by requiring a valid SPY close (trading calendar).
    """
    px = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    px = px[~px.index.duplicated(keep="first")].sort_index()
    px.index = pd.to_datetime(px.index)
    spy = pd.read_parquet(os.path.join(REPO_ROOT, "data", "spy_daily.parquet"))
    cal = pd.DatetimeIndex(pd.to_datetime(spy.index))
    px = px.loc[px.index.intersection(cal)].sort_index()
    close = px["Close"].astype(float)
    open_ = px["Open"].astype(float)
    volume = px["Volume"].astype(float)
    return close, open_, volume


def _load_vix(idx):
    """VIX daily closes (^VIX via substack_ohlc.parquet), reindexed to the
    panel calendar. The gate uses the close of the session BEFORE the dip,
    so callers shift(1)."""
    sub = pd.read_parquet(os.path.join(REPO_ROOT, "data", "substack_ohlc.parquet"))
    vix = sub["Close_VIX"].astype(float)
    vix.index = pd.to_datetime(vix.index)
    return vix.reindex(idx)


def _load_spy(idx):
    """SPY daily closes (price-only, no dividends — the paper's benchmark
    convention), reindexed to the panel calendar."""
    spy = pd.read_parquet(os.path.join(REPO_ROOT, "data", "spy_daily.parquet"))
    s = spy.iloc[:, 0].astype(float)
    s.index = pd.to_datetime(s.index)
    return s.reindex(idx)


def _membership_matrix(tickers, idx):
    """Point-in-time S&P 500 membership (T x N bool): ticker is a member
    on date T iff date_added <= T and (date_removed empty or > T)."""
    m = pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp500.csv"))
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    added = m.set_index("ticker")["date_added"]
    removed = m.set_index("ticker")["date_removed"]
    add = pd.Series({t: added.get(t, pd.NaT) for t in tickers})
    rem = pd.Series({t: removed.get(t, pd.NaT) for t in tickers})
    dates = idx.values[:, None]
    a = add.values[None, :].astype("datetime64[ns]")
    r = rem.values[None, :]
    member = dates >= a
    has_rem = ~pd.isna(r)
    member = member & (~has_rem | (dates < r.astype("datetime64[ns]")))
    return member


def _rsi_wilder(close, n=RSI_LEN):
    """Wilder RSI(n) on a wide close frame (columns = tickers)."""
    chg = close.diff()
    gain = chg.clip(lower=0.0)
    loss = (-chg).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    avg_loss = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    return 100.0 - 100.0 / (1.0 + rs)


def _hurst_rs(logret, scales=(8, 16, 32, 64, 126)):
    """Rescaled-range Hurst exponent of a 1-D log-return array.

    For each scale, split into non-overlapping blocks, compute mean
    R/S per block, then fit log(E[R/S]) vs log(scale). Returns NaN
    when the series is too short or degenerate. The paper does not
    specify its Hurst estimator; R/S is the textbook choice and is
    labeled a reconstruction in SOURCE.
    """
    x = np.asarray(logret, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < max(scales):
        return np.nan
    rs_vals, ns = [], []
    for n in scales:
        k = len(x) // n
        if k < 2:
            continue
        blocks = x[: k * n].reshape(k, n)
        m = blocks.mean(axis=1, keepdims=True)
        dev = blocks - m
        cum = np.cumsum(dev, axis=1)
        rng = cum.max(axis=1) - cum.min(axis=1)
        sd = blocks.std(axis=1, ddof=1)
        ok = sd > 0
        if ok.sum() < 2:
            continue
        rs_vals.append(np.mean(rng[ok] / sd[ok]))
        ns.append(n)
    if len(ns) < 3:
        return np.nan
    slope, _ = np.polyfit(np.log(ns), np.log(rs_vals), 1)
    return float(slope)


def _hurst_tertiles(close, years):
    """Per-year Hurst thirds: for each anchor Jan 1, R/S Hurst over the
    prior 252 sessions per member; returns dict year -> (low_third_mask,
    high_third_mask) as boolean Series over tickers. Years whose prior
    year is not fully in the panel are skipped (2015: no 2014 data)."""
    out = {}
    logret = np.log(close / close.shift(1))
    for y in years:
        anchor = pd.Timestamp(year=y, month=1, day=1)
        prior = logret.loc[: anchor - pd.Timedelta(days=1)].tail(HURST_LOOKBACK)
        if len(prior) < 200:
            continue
        h = {}
        for t in prior.columns:
            h[t] = _hurst_rs(prior[t].values)
        hs = pd.Series(h).dropna()
        if len(hs) < 30:
            continue
        lo, hi = hs.quantile(1.0 / 3.0), hs.quantile(2.0 / 3.0)
        out[y] = (hs <= lo, hs >= hi)
    return out


# ============================================================
# Simulation
# ============================================================
@dataclass
class QLDipsResults:
    equity: pd.Series  # chained equity, $100k at first window start
    daily_returns: pd.Series  # pooled daily returns across all windows
    yearly: pd.DataFrame  # per-year return / trades per arm
    trades: pd.DataFrame  # completed trades (entry/exit/return)
    diagnostics: dict = field(default_factory=dict)


def _simulate(arm, cost=0.001, years=YEARS, verbose=False):
    """Run one arm over the one-year windows.

    arm: 'everydip' | 'stressed' | 'quietslides' | 'hurst_low' |
         'hurst_high'. cost: fraction of traded value per side.
    Each window starts with START_CAPITAL, trades only its own year,
    liquidates at the year's last close; yearly returns compound.
    """
    close, open_, volume = _load_panel()
    idx = close.index
    tickers = list(close.columns)
    n_t = len(idx)
    n_n = len(tickers)

    rsi2 = _rsi_wilder(close)
    sma200 = close.rolling(MA_LONG).mean()
    sma5 = close.rolling(MA_SHORT).mean()

    vix = _load_vix(idx)
    vix_prev_ok = (vix.shift(1) >= VIX_THRESH).values

    # Quiet slides: 3-day volume vs 50-day average; overnight share of
    # the 3-day fall.
    vol3 = volume.rolling(VOL_SHORT).mean()
    vol50 = volume.rolling(VOL_LONG).mean()
    vol_ok = vol3 < VOL_RATIO * vol50
    fall3 = np.log(close / close.shift(VOL_SHORT))
    overnight = np.log(open_ / close.shift(1)).rolling(VOL_SHORT).sum()
    overnight_share = overnight / fall3.replace(0.0, np.nan)
    quiet_ok = vol_ok & (fall3 < 0) & (overnight_share < OVERNIGHT_SHARE)

    member = _membership_matrix(tickers, idx)
    entry = (rsi2 < RSI_THRESH) & (close > sma200)
    entry = entry & member & close.notna()
    # A "new dip" is the first day the rule holds (rising edge), not a
    # repeat of yesterday's signal; a skipped dip is never re-entered
    # mid-move (paper §1).
    entry_new = entry & (~entry.shift(1, fill_value=False))
    exit_sig = (close > sma5) & close.notna()

    hurst = _hurst_tertiles(close, years) if arm.startswith("hurst") else {}

    close_v = close.values
    entry_new_v = entry_new.values
    exit_v = exit_sig.values
    quiet_v = quiet_ok.values
    member_v = member

    # Precompute per-year Hurst masks aligned to tickers.
    hurst_low = {y: np.zeros(n_n, dtype=bool) for y in years}
    hurst_high = {y: np.zeros(n_n, dtype=bool) for y in years}
    for y, (lo, hi) in hurst.items():
        for t, v in lo.items():
            if t in tickers and v:
                hurst_low[y][tickers.index(t)] = True
        for t, v in hi.items():
            if t in tickers and v:
                hurst_high[y][tickers.index(t)] = True

    all_rets = []
    yearly_rows = []
    trade_rows = []
    chained = [START_CAPITAL]
    total_trades = 0

    for y in years:
        ymask = idx.year == y
        yidx = np.where(ymask)[0]
        if len(yidx) == 0:
            continue
        cash = START_CAPITAL
        shares = np.zeros(n_n)
        active = np.zeros(n_n, dtype=bool)
        entry_px = np.zeros(n_n)
        eq = np.empty(len(yidx))
        n_trades_y = 0
        for k, t in enumerate(yidx):
            px = close_v[t]
            valid = np.isfinite(px)
            # --- exits first: first close back above the 5-day average.
            ex = active & exit_v[t] & valid
            if ex.any():
                notional = shares[ex] * px[ex]
                cash += float(np.sum(notional * (1.0 - cost)))
                for j in np.where(ex)[0]:
                    trade_rows.append(
                        {
                            "year": y,
                            "ticker": tickers[j],
                            "entry_date": None,
                            "exit_date": idx[t],
                            "entry_px": entry_px[j],
                            "exit_px": px[j],
                            "ret": px[j] / entry_px[j] - 1.0 if entry_px[j] else np.nan,
                        }
                    )
                    # NOTE: entry_date filled below from open-trade ledger.
                shares[ex] = 0.0
                active[ex] = False
            # --- entries: new dips only, arm filter, member, valid.
            new = entry_new_v[t] & (~active) & valid & member_v[t]
            if arm == "stressed":
                new = new & vix_prev_ok[t]
            elif arm == "quietslides":
                new = new & quiet_v[t]
            elif arm == "hurst_low":
                new = new & hurst_low[y]
            elif arm == "hurst_high":
                new = new & hurst_high[y]
            j_new = np.where(new)[0]
            if len(j_new) > 0 and cash > 0:
                book = cash + float(np.nansum(shares * px))
                ask = BOOK_FRAC * book
                total_ask = ask * len(j_new)
                alloc = ask if total_ask <= cash else cash / len(j_new)
                for j in j_new:
                    if px[j] <= 0 or not np.isfinite(px[j]):
                        continue
                    sh = alloc / px[j]
                    shares[j] = sh
                    active[j] = True
                    entry_px[j] = px[j]
                    cash -= alloc * (1.0 + cost)
                    n_trades_y += 1
                    trade_rows.append(
                        {
                            "year": y,
                            "ticker": tickers[j],
                            "entry_date": idx[t],
                            "exit_date": pd.NaT,
                            "entry_px": px[j],
                            "exit_px": np.nan,
                            "ret": np.nan,
                            "kind": "entry",
                        }
                    )
            eq[k] = cash + float(np.nansum(shares * px))
        # --- year end: liquidate at the last close (with cost).
        t_last = yidx[-1]
        px = close_v[t_last]
        held = active & np.isfinite(px)
        if held.any():
            cash += float(np.nansum(shares[held] * px[held] * (1.0 - cost)))
            shares[held] = 0.0
            active[held] = False
        eq[-1] = cash
        year_ret = cash / START_CAPITAL - 1.0
        # daily returns inside the year (first day vs START_CAPITAL).
        prev = START_CAPITAL
        for v in eq:
            all_rets.append(v / prev - 1.0)
            prev = v
        chained.append(chained[-1] * (1.0 + year_ret))
        yearly_rows.append({"year": y, "return": year_ret, "trades": n_trades_y})
        total_trades += n_trades_y
        if verbose:
            print(f"  {y}: {year_ret:+.2%} on {n_trades_y} trades")

    # Fix trade ledger: pair entries with exits by (ticker, year) order.
    trades = _pair_trades(trade_rows)
    equity = pd.Series(
        chained[1:],
        index=pd.DatetimeIndex([pd.Timestamp(year=y, month=12, day=31) for y in [r["year"] for r in yearly_rows]]),
    )
    # Chained yearly equity is not daily; build the daily pooled series
    # for the paper-basis Sharpe instead.
    daily = pd.Series(all_rets)
    yearly = pd.DataFrame(yearly_rows).set_index("year")
    n_years = max(len(yearly_rows), 1)
    cagr = (chained[-1] / START_CAPITAL) ** (1.0 / n_years) - 1.0
    # Pooled Sharpe (paper basis): daily returns across all windows.
    r = daily.values
    pooled_sharpe = (r.mean() / r.std(ddof=1) * SQRT252) if r.std(ddof=1) > 0 else np.nan
    # Runner-basis stats on the chained yearly equity are meaningless
    # (11 points); report MaxDD on the pooled daily series instead.
    cum = np.cumprod(1.0 + r)
    dd = cum / np.maximum.accumulate(cum) - 1.0
    diag = {
        "arm": arm,
        "cost": cost,
        "years": [r["year"] for r in yearly_rows],
        "n_years": n_years,
        "cagr": cagr,
        "pooled_sharpe": pooled_sharpe,
        "maxdd_pooled": float(dd.min()) if len(dd) else np.nan,
        "n_trades": total_trades,
        "trades_per_year": total_trades / n_years,
        "growth": chained[-1] / START_CAPITAL - 1.0,
        "final": chained[-1],
    }
    return QLDipsResults(equity=equity, daily_returns=daily, yearly=yearly, trades=trades, diagnostics=diag)


def _pair_trades(rows):
    """Pair entry/exit ledger rows into completed trades.

    The simulation appends an 'entry' row per open and an exit row per
    close; pair them FIFO per (year, ticker). Unpaired entries are
    year-end liquidations (exit at year-end close, ret computed from
    the yearly close in _simulate — here marked NaN and dropped from
    the completed-trade table).
    """
    entries = {}
    out = []
    for r in rows:
        key = (r["year"], r["ticker"])
        if r.get("kind") == "entry":
            entries.setdefault(key, []).append(r)
        else:
            q = entries.get(key)
            if q:
                e = q.pop(0)
                out.append(
                    {
                        "year": r["year"],
                        "ticker": r["ticker"],
                        "entry_date": e["entry_date"],
                        "exit_date": r["exit_date"],
                        "entry_px": e["entry_px"],
                        "exit_px": r["exit_px"],
                        "ret": (r["exit_px"] / e["entry_px"] - 1.0) if e["entry_px"] else np.nan,
                    }
                )
    return pd.DataFrame(out)


# ============================================================
# Algo wrapper + MODE REGISTRY
# ============================================================
QL_MODE_REGISTRY = {
    "ql_everydip": {
        "label": "Every dip: RSI(2)<10 + close>200d MA, sell at close>5d MA (paper's base book, 0.1%/side costs)",
        "arm": "everydip",
        "cost": 0.001,
        "tickers": {"universe": "SP500_PIT", "benchmark": "SPY"},
        "citation": (
            "Girgin (2026), QuanterLab 'Navigating Mean Reversion' — "
            "every-dip book: 14.2%/yr, Sharpe 0.92 pooled, no costs; "
            "3.6%/yr, Sharpe 0.30 at 0.1%/side (2006-2025)."
        ),
    },
    "ql_stressed": {
        "label": "Stressed-market dips only: every-dip rule + VIX closed >= 20 the session before (0.1%/side costs)",
        "arm": "stressed",
        "cost": 0.001,
        "tickers": {"universe": "SP500_PIT", "benchmark": "SPY"},
        "citation": (
            "Girgin (2026), QuanterLab 'Navigating Mean Reversion' — "
            "stressed-dips book: 8.6%/yr no costs; 5.1%/yr, Sharpe 0.47 "
            "at 0.1%/side; ~740 trades/yr vs 2,480 (2006-2025)."
        ),
    },
    "ql_quietslides": {
        "label": "Quiet slides only: every-dip rule + 3-day volume < 0.8x "
        "50d avg and < half the fall overnight (0.1%/side)",
        "arm": "quietslides",
        "cost": 0.001,
        "tickers": {"universe": "SP500_PIT", "benchmark": "SPY"},
        "citation": (
            "Girgin (2026), QuanterLab 'Navigating Mean Reversion' — "
            "quiet-slides book: 8.2%/yr no costs; 1.3%/yr, Sharpe 0.17 "
            "at 0.1%/side; ~700 trades/yr (2006-2025)."
        ),
    },
    "ql_hurst": {
        "label": "Mean-reverting third only: every-dip rule on the "
        "lowest-Hurst third of the index (R/S Hurst, prior "
        "year; 0.1%/side)",
        "arm": "hurst_low",
        "cost": 0.001,
        "tickers": {"universe": "SP500_PIT", "benchmark": "SPY"},
        "citation": (
            "Girgin (2026), QuanterLab 'Navigating Mean Reversion' — "
            "mean-reverting (Hurst) third: 11.6%/yr no costs; 3.5%/yr, "
            "Sharpe 0.32 at 0.1%/side (2006-2025). Hurst estimator "
            "unspecified in the article; R/S used here."
        ),
    },
    "ql_hurst_trend": {
        "label": "Trending third only: every-dip rule on the "
        "highest-Hurst third of the index (R/S Hurst, prior "
        "year; 0.1%/side) — contrast arm",
        "arm": "hurst_high",
        "cost": 0.001,
        "tickers": {"universe": "SP500_PIT", "benchmark": "SPY"},
        "citation": (
            "Girgin (2026), QuanterLab 'Navigating Mean Reversion' — "
            "trending (Hurst) third: 10.6%/yr no costs; 2.7%/yr, "
            "Sharpe 0.27 at 0.1%/side (2006-2025). Contrast arm."
        ),
    },
}

MODE_REGISTRY = QL_MODE_REGISTRY


class QLRsi2Dips(Algo):
    """QuanterLab (Girgin 2026) RSI(2) dip-buying on PIT S&P 500 members.

    PIT stock-picker: manages its own S&P 500 point-in-time universe;
    self-loads all data, ignores the runner panel. Daily signals at
    close, execution at the signal close (paper §1).
    """

    PIT_MANAGED_UNIVERSE = True

    def __init__(self, arm: str = "everydip", cost: float = 0.001, mode: str = "ql_everydip", **kwargs):
        super().__init__(min_history_days=MA_LONG + 5, **kwargs)
        self.arm = arm
        self.cost = cost
        self.mode = mode
        # Ticker-role convention: per-mode "tickers" dict; logic reads
        # config, never literals.
        self.tickers = QL_MODE_REGISTRY.get(mode, {}).get("tickers", {})

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "QLRsi2Dips":
        key = mode if mode in QL_MODE_REGISTRY else mode.lower()
        if key not in QL_MODE_REGISTRY:
            raise ValueError(f"Unknown QLRsi2Dips mode: {mode}")
        cfg = QL_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return QLRsi2Dips(arm=cfg["arm"], cost=cfg["cost"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> QLDipsResults:
        return _simulate(arm=self.arm, cost=self.cost)


__all__ = ["QLRsi2Dips", "QL_MODE_REGISTRY", "QLDipsResults", "MODE_REGISTRY", "run_validation"]


# ============================================================
# Validation
# ============================================================
# Paper per-year returns at 0.1%/side (Tables 4/5) for the overlap
# window, and Table 1 cost ladder (2006-2025). SPY is price-only.
PAPER_YEARLY = {  # year: (everydip, stressed, spy_price) at 0.1%/side
    2015: (-0.042, 0.116, -0.008),
    2016: (-0.019, 0.018, 0.112),
    2017: (0.010, 0.000, 0.185),
    2018: (-0.114, -0.036, -0.070),
    2019: (0.081, 0.081, 0.287),
    2020: (0.123, 0.234, 0.151),
    2021: (0.130, 0.193, 0.288),
    2022: (-0.018, 0.128, -0.199),
    2023: (-0.017, 0.016, 0.248),
    2024: (0.186, 0.070, 0.240),
    2025: (0.024, 0.039, 0.166),
}
PAPER_TRADES = {  # year: (everydip, stressed) trades opened
    2015: (2005, 264),
    2016: (2432, 412),
    2017: (3164, 0),
    2018: (2393, 667),
    2019: (2751, 82),
    2020: (2394, 1871),
    2021: (4302, 1893),
    2022: (1662, 1560),
    2023: (2175, 604),
    2024: (3765, 574),
    2025: (2566, 568),
}


def _spy_yearly():
    """SPY price-only yearly returns. Uses the raw SPY series (starts
    2006-11-22) so the first window year has a prior year-end."""
    spy = pd.read_parquet(os.path.join(REPO_ROOT, "data", "spy_daily.parquet"))
    s = spy.iloc[:, 0].astype(float)
    s.index = pd.to_datetime(s.index)
    y = s.resample("YE").last().pct_change().dropna()
    return {int(d.year): float(v) for d, v in y.items()}


def run_validation():
    """Run all modes + cost ladder; print measured-vs-published."""
    print("Paper targets (2006-2025, Table 1/2; SPY price-only):")
    print("  every-dip: 14.2%/yr, Sharpe 0.92, no costs; 3.6%/yr, Sharpe 0.30 at 0.1%/side; ~2,480 trades/yr")
    print("  stressed : 8.6%/yr, Sharpe 0.73, no costs; 5.1%/yr, Sharpe 0.47 at 0.1%/side; ~740 trades/yr")
    print("  quiet    : 8.2%/yr, Sharpe 0.72, no costs; 1.3%/yr, Sharpe 0.17 at 0.1%/side; ~700 trades/yr")
    print("  hurst-low: 11.6%/yr, Sharpe 0.87, no costs; 3.5%/yr, Sharpe 0.32 at 0.1%/side; ~790 trades/yr")
    print("  hurst-hi : 10.6%/yr, Sharpe 0.82, no costs; 2.7%/yr, Sharpe 0.27 at 0.1%/side; ~770 trades/yr")
    print("  SPY price: 8.4%/yr, Sharpe 0.52")
    print(
        "Ours: S&P 500 PIT, 2015-2025 (11 windows; 2015 partial — "
        "200d MA warms up ~Oct 2015; Hurst arms 2016-2025). "
        "Sharpe is the paper's pooled-daily basis.\n"
    )

    results = {}
    for mode in QL_MODE_REGISTRY:
        algo = QLRsi2Dips.from_registry(mode)
        res = _simulate(arm=algo.arm, cost=algo.cost)
        results[mode] = res
        d = res.diagnostics
        print(
            f"[{mode}] {d['n_years']}y CAGR={d['cagr']:.2%} "
            f"pooledSharpe={d['pooled_sharpe']:.2f} "
            f"MaxDD(pooled)={d['maxdd_pooled']:.2%} "
            f"trades/yr={d['trades_per_year']:.0f} "
            f"growth={d['growth']:+.1%}"
        )

    print("\nCost ladder (Table 1 comparison, 2015-2025):")
    for arm in ("everydip", "stressed"):
        for c in (0.0, 0.0002, 0.0005, 0.001):
            res = _simulate(arm=arm, cost=c)
            d = res.diagnostics
            print(
                f"  {arm} cost={c:.4f}: CAGR={d['cagr']:.2%} "
                f"pooledSharpe={d['pooled_sharpe']:.2f} "
                f"trades/yr={d['trades_per_year']:.0f}"
            )

    print("\nPer-year returns at 0.1%/side, ours vs paper (everydip / stressed / SPY price):")
    spy_y = _spy_yearly()
    ev = results["ql_everydip"].yearly["return"]
    st = results["ql_stressed"].yearly["return"]
    ev_t = results["ql_everydip"].yearly["trades"]
    st_t = results["ql_stressed"].yearly["trades"]
    for y in sorted(PAPER_YEARLY):
        p_ev, p_st, p_spy = PAPER_YEARLY[y]
        print(
            f"  {y}: ours {ev.get(y, float('nan')):+.2%} / "
            f"{st.get(y, float('nan')):+.2%} / {spy_y.get(y, float('nan')):+.2%}  "
            f"paper {p_ev:+.2%} / {p_st:+.2%} / {p_spy:+.2%}  "
            f"trades ours {int(ev_t.get(y, 0))}/{int(st_t.get(y, 0))} "
            f"paper {PAPER_TRADES[y][0]}/{PAPER_TRADES[y][1]}"
        )

    # 2020-2022 concentration check (paper: excluding those years the
    # two books grow at the same pace).
    def _growth_excl(res, excl):
        g = 1.0
        for y, r in res.yearly["return"].items():
            if y not in excl:
                g *= 1.0 + r
        return g - 1.0

    print("\nGrowth excl. 2020-2022 (paper: same pace for both books):")
    print(
        f"  everydip: {_growth_excl(results['ql_everydip'], {2020, 2021, 2022}):+.1%}  "
        f"stressed: {_growth_excl(results['ql_stressed'], {2020, 2021, 2022}):+.1%}"
    )
    print(
        f"  growth 2020-2022 only: everydip "
        f"{_growth_excl(results['ql_everydip'], set(range(2015, 2020)) | {2023, 2024, 2025}):+.1%}  "
        f"stressed "
        f"{_growth_excl(results['ql_stressed'], set(range(2015, 2020)) | {2023, 2024, 2025}):+.1%}"
    )
    return results


if __name__ == "__main__":
    run_validation()
