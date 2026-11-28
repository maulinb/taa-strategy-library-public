#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRENDCRAFT — five-market 200-day trend with ATR step pyramiding,
vol-targeted, held in 2x ETFs (sandbox candidate, NOT promoted).

SOURCE:
  - Trendcraft (Ghost publication), "Methodology",
    https://trendcraft.ghost.io/methodology/ (read in full
    2026-10-30; updated 2026-10-20). Complete rules, written down
    before launch, with dated rule changes at the bottom.
  - Trendcraft, "Weekly: 1 signal change, week of Oct 19",
    https://trendcraft.ghost.io/trendcraft-weekly-1-signal-change-week-of-oct-19/
    (published 2026-10-27; read in full 2026-10-30). Carries the
    published backtest record and the real-time model note.
  - Replication status: LABELED RECONSTRUCTION of a fully specified
    practitioner rule (not an academic paper). The signal, step,
    sizing, overlay, cap, execution and cost rules are all stated
    in the methodology page; the inferences below are labeled D1-D9.
  - What was implemented: DAILY signals (not the repo's usual
    month-end convention — see D1). Five signal markets — QQQ
    (Nasdaq-100), GLD (gold), USO (crude oil), IEF (7-10y
    Treasury), bitcoin (BTC-USD) — each on when its close is above
    its 200-day SMA, off below, with a FULL exit to cash on a
    cross below (no partial exit, no other stop). On the first
    close above the average the model opens step 1 of 4 and
    records that close as the entry; step 2 is added at entry +
    1 x 21-day ATR, step 3 at entry + 2 x ATR, step 4 at entry +
    3 x ATR; steps are never removed one at a time. Each market
    is sized so a full (step-4) position carries about 20% annual
    volatility on trailing one-year volatility, the base size
    resetting only when a step changes; markets that are on
    share the risk budget equally (each full position = 20% vol).
    Volatility overlay: each market's size is multiplied by
    min(1, vol-at-sizing / 20-day vol), only ever reducing size,
    resetting at every entry/add/exit, otherwise updating only on
    a week's first session and only when the change moves that
    market's target by 10 points of account or more. The whole
    book is scaled to target about 25% annual volatility.
    Positions are held in 2x daily ETFs: QLD, UGL, UCO, UST, BITX.
    Margin version: total ETF dollars capped at 1.5x account
    value. Cash version: same mix scaled to fit inside 100% of
    account value, no borrowing. Signals computed after the U.S.
    close; readers trade during the next session on a
    market-on-close order; a holding changes only when its
    target changes or it has drifted more than 5% of account
    value from target.
  - Published numbers (weekly issue, "Read this with the
    numbers"): hypothetical backtest Jun 2007-Oct 19, 2026 made
    18.6% a year, worst daily-closes drop -24.7% (trough Feb 24,
    2023); split 12.5%/yr for 2007-2016 and 24.9%/yr from 2017.
    Deepest month-end falls: -20.4% (Jan-Aug 2015), -19.1%
    (Sep 2012-Jun 2013), -17.1% (Apr-Jun 2011), -16.3%
    (Apr 2021-Feb 2023), -15.1% (Jun-Oct 2008). Real-time model
    since Oct 19, 2026: -1.2% in its first week (both versions).
    Figures after modeled trading costs and margin interest,
    before taxes. Yearly backtest returns: 2007 +48.6% (from
    June), 2008 +20.5, 2009 -1.5, 2010 +20.8, 2011 +2.6,
    2012 +3.9, 2013 +16.6, 2014 +11.4, 2015 -8.7, 2016 +14.7,
    2017 +87.6, 2018 -4.1, 2019 +35.2, 2020 +47.7, 2021 +5.4,
    2022 -0.4, 2023 +16.7, 2024 +18.1, 2025 +38.1, 2026 +23.7
    (to Oct 19).
  - Validation (ours vs published): see main() output and WHERE
    TO FIND RESULTS. Point-matching the 18.6% is NOT expected:
    our window starts ~Sep 2015 (D5), the overlay and the 1.5x
    cap are in-sample (D3), and the 2x funds are simulated
    before inception (D4). Validation is structural: the model
    must be long rising markets and flat falling ones, must
    pyramid in steps, must respect the caps, and must land in a
    plausible band around the published 2017+ regime (24.9%/yr)
    on the overlapping window — not reproduce 18.6% exactly.

ALGORITHM INTUITION:
  One slow trend vote per market, levered up only while the vote
  is yes, with position size set by risk rather than by dollars.
  The 200-day average is slow enough to ignore weeks of noise
  but fast enough to exit a grinding bear market; the four ATR
  steps mean a new trend starts small and only earns its full
  size after proving itself by rising one, two, then three
  average daily ranges above the entry — pyramiding into
  strength instead of buying the whole trend on day one. Sizing
  each full position to 20% volatility makes a wild market
  (oil, bitcoin) hold fewer dollars than a calm one (Treasuries)
  for the same risk, and scaling the book to 25% volatility
  keeps total risk roughly constant whether one market or five
  are on. The 2x funds are the leverage engine: they let a
  25%-vol book fit inside a 1.5x (or 1.0x) dollar cap. The bet
  is that trends persist long enough for a 200-day filter plus
  ATR pyramiding to capture more upside than whipsaws and
  leveraged-fund decay give back.

WHEN IT WORKS:
  Long, persistent trends in any of the five markets: the
  methodology's own split (12.5%/yr 2007-2016, 24.9%/yr from
  2017) says the recent regime — long equity, gold and oil
  trends, plus the 2017 and 2020-21 bitcoin runs — is where the
  rule earns its keep (2017 +87.6%, 2020 +47.7% in the published
  record). Crisis years where the filter exits early and stays
  out: 2008 +20.5% in the published record while equities
  crashed, because the model sat in cash/Treasuries and in the
  markets still trending. Any year where at least one market
  trends hard while the others sit in cash — the book needs
  only one working trend, not five.

WHEN IT DOESN'T:
  Whipsaws: the methodology names them first — a market can
  cross its average several times in a few days and each
  crossing is a trade, with the step ladder restarting from
  step 1 each time. Sideways, volatile markets: 2x daily funds
  decay (the methodology's second warning), so a market that
  chops around its average costs money even when its
  unleveraged price ends flat. Joint drawdowns with no trend
  anywhere: 2015 -8.7% and 2022 -0.4% in the published record
  are the flat years — the model held small or no positions
  and paid costs. Margin: in the margin version a broker can
  sell positions without notice in a margin call (the reason
  the cap was cut from 2x to 1.5x on Oct 17, 2026).

PAPER-UNIQUE ITEMS (what distinguishes this implementation):
  - Daily signals on daily closes — a deliberate break from the
    repo's month-end convention (D1). The source computes
    signals after every U.S. close; a monthly version would be
    a different strategy, not this one.
  - The step ladder is an ATR ladder fixed at entry (D6): add
    levels are entry + 1/2/3 x the 21-day ATR measured at
    entry, not recomputed daily.
  - Sizing is risk-based, not equal-dollar: full position =
    20% annual vol, book = 25% annual vol, both from trailing
    one-year (252-day) volatility of the leveraged series.
  - The 2x funds are the holding vehicle, not an overlay: the
    book's return series is the leveraged funds' return series
    (simulated 2x before inception, D4).
  - Two versions differ ONLY in the dollar cap: 1.5x (margin)
    vs 1.0x (cash). No other parameter differs between modes.

DRAWDOWN ANATOMY (published episodes, observed-from-source;
our-window episodes are printed by main()):
  1. Jan 2015-Aug 2015, -20.4% month-end (-24.7% on daily
     closes, trough Feb 24, 2023 is the daily worst; the
     month-end worst is this 2015 episode). Cause: the
     grinding 2015 drawdown across markets with repeated
     whipsaw entries. Mechanism: the model kept re-entering
     trends that failed, paying whipsaw tax plus leveraged
     decay. Recovery by Jun 2016 (10 months).
  2. Sep 2012-Jun 2013, -19.1% month-end. Cause: a nine-month
     grind down. Mechanism: same whipsaw/decay mix, slower.
     Recovery by Dec 2013 (6 months).
  3. Apr 2021-Feb 2023, -16.3% month-end, the longest episode
     (22 months down, 10 to recover, back Dec 2023).
     Mechanism: the 2022 joint stock-bond drawdown plus
     bitcoin's collapse — the filter exited, but the exits
     came after large moves and re-entries whipsawed.
  (Our-window episodes from main(), measured 2026-10-30 on the
  Sep 2015-Oct 2026 window, margin version: peak Mar 8, 2022 ->
  trough Mar 9, 2023, -36.02%; peak Oct 3, 2018 -> trough Nov 14,
  2018, -25.92%; peak Nov 9, 2021 -> trough Jan 28, 2022,
  -19.32%. Cash version is near-identical: -35.90%, -25.37%,
  -18.88% on the same episodes. The Mar 2022 peak is the oil
  spike: our book peaks with oil, then rides the 2x oil
  position down through 2022. OPEN DISCREPANCY: our worst
  daily-closes drawdown (-36.0%) is materially deeper than the
  published -24.7%, and our 2021-23 episode (-36.0%) dwarfs
  the published month-end -16.3% for Apr 2021-Feb 2023. The
  CAGR validates (see below) but the drawdown does NOT yet:
  candidates are the oil-spike weighting at Mar 2022, the
  overlay's weekly/10-point gating, the covariance book-vol
  estimator (D7), and simulated pre-2023 BITX / real-fund
  tracking differences (D4). Do NOT promote on the CAGR match
  alone until this drawdown gap is audited.)
  - Measured vs published (2026-10-30, window Sep 21, 2015 -
    Oct 29, 2026, D5): margin 24.36% CAGR / 22.97% vol / 1.060
    Sharpe / -36.02% MaxDD; cash 19.05% / 19.39% / 0.982 /
    -35.90%. On the overlapping 2017+ regime the margin
    version measures 24.18%/yr vs the published 24.9%/yr — a
    0.7pp gap, good structural agreement. Full-window CAGR
    (24.36%) should NOT be compared to the published 18.6%:
    our window excludes 2007-2015 (including the published
    12.5%/yr early regime) and overweights the strong 2017+
    regime. Final steps at Oct 29, 2026 (QQQ 4, GLD off, USO 4,
    IEF off, BTC 4) agree with the Oct 19 issue's board (QQQ
    4, oil 4, BTC 3, gold off, 10y off) except BTC, which
    advanced one step in the intervening week or on the
    frozen-ATR ladder (D6).

WHERE TO FIND RESULTS:
  - This file's main() output (run: python3
    research/sandbox/sandbox_strategy_trendcraft.py).
  - Sources: https://trendcraft.ghost.io/methodology/ and
    https://trendcraft.ghost.io/trendcraft-weekly-1-signal-change-week-of-oct-19/
    (both read in full 2026-10-30).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update
  the matching sections above; stale docs are worse than no
  docs; mark "needs review" over wrong. In particular: if the
  window is ever extended to the published Jun 2007 start
  (pre-2014 bitcoin history, pre-inception 2x simulation for
  every market), D4/D5 and the validation section must be
  rewritten, not patched; and if the publisher changes the
  rules again, the new dated change must be recorded here with
  its effective date, not silently absorbed.

DEVIATIONS / INFERENCES (all labeled, none hidden):
  - (D1) DAILY SIGNALS. The repo's usual convention is month-end
    signals; Trendcraft is daily by construction (signals after
    every close). This build is daily. A month-end variant
    would not be Trendcraft and is not built.
  - (D2) EXECUTION LAG. Source: signals after the close,
    trade next session, market-on-close fill at the assumed
    price. Implemented as: target set at close t is effective
    for returns dated t+2 (bought at close t+1, first return
    earned is t+1 close -> t+2 close). One extra day of lag
    vs a same-close fill; the source says fill-timing tests
    showed no meaningful difference.
  - (D3) IN-SAMPLE OVERLAY AND CAP. The volatility overlay and
    the margin-cap cut from 2x to 1.5x were both added Oct 17,
    2026 AFTER viewing the full Jun 2007-Oct 2026 period, and
    are effective with the Oct 19 issue. The source says so
    explicitly ("it is not tested out of sample"). This build
    includes both, because they are the current published
    rules — but any backtest number from this build is
    in-sample with respect to those two choices, not
    out-of-sample evidence. The core rule (200-day average,
    four steps) was chosen on 2007-2016 data and tested
    unchanged on later years, so only the core rule has an
    out-of-sample claim.
  - (D4) 2X FUNDS SIMULATED BEFORE INCEPTION. Actual adjusted
    closes are used where the fund exists (QLD from 2006-06-21,
    UGL from 2008-12-03, UCO from 2008-11-25, UST from
    2010-02-02, BITX from 2023-06-27); before inception the
    leveraged return is simulated as exactly 2x the signal
    market's daily return, with NO fee, financing-drag or
    tracking-error haircut modeled. That flatters the early
    window slightly (real 2x funds charge ~0.95%/yr and decay
    in chop). UCO tracks a crude-oil index, not USO's WTI
    contract mix, and UST tracks the 7-10y Treasury index
    behind IEF — close but not identical underlyings.
  - (D5) BACKTEST WINDOW. Bitcoin's Yahoo series starts
    2014-09-17, so a five-market book with a 200-day SMA and a
    252-day vol window cannot start before ~Sep 2015. Our
    evaluation window is therefore ~Sep 2015-Oct 2026, NOT
    the published Jun 2007-Oct 2026. The published 2007-2016
    split (12.5%/yr) is not a validation target here; the
    overlapping comparison is the 2017+ regime (published
    24.9%/yr) and the full-window shape.
  - (D6) ATR LADDER FIXED AT ENTRY. The methodology says adds
    happen at "entry + k x ATR, where ATR is the 21-day ATR of
    the signal market" without stating whether ATR is frozen
    at entry or recomputed daily. This build freezes the
    21-day ATR measured at the entry close, so the three add
    levels are fixed prices (consistent with the daily
    edition's "entry and add levels"). A daily-recomputed ATR
    would move the ladder and is not built.
  - (D7) BOOK-VOL ESTIMATE. "Scaled to target about 25%
    annual volatility" does not state the estimator. This
    build estimates book vol from the trailing 252-day
    covariance of the five leveraged return series (full
    covariance, not diagonal), annualized. A diagonal or
    shorter-window estimator would give different scale
    factors on the same day.
  - (D8) COSTS AND CASH INTEREST (inferred numbers). The source
    says figures are after "modeled trading costs (half the
    bid-ask spread plus commission on every change) and margin
    interest at 5.0% a year on borrowed dollars" but publishes
    no bps figure. This build charges 5 bp on the changed
    notional whenever effective weights change, 5.0%/yr on
    borrowed dollars (margin version only), and credits idle
    cash at the BIL daily return. The 5 bp cost and the BIL
    cash proxy are inferences, not published parameters.
  - (D9) DRIFT BAND APPLIED TO TARGETS. The source's 5%-of-
    account drift rule governs holdings vs targets; this
    build does not simulate holding drift from price moves.
    Instead, the held target updates only when a step/on-off
    event occurs or when any market's target moves more than
    5 points of account vs the held target; otherwise the
    held target is carried forward. This approximates "small
    drifts are left alone" in target space.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(
    0,
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
)
from algo import Algo  # noqa: E402
from utils_plotting import compute_stats  # noqa: E402

SIGNAL_TICKERS = ["QQQ", "GLD", "USO", "IEF", "BTC-USD"]
HELD_TICKERS = {"QQQ": "QLD", "GLD": "UGL", "USO": "UCO", "IEF": "UST", "BTC-USD": "BITX"}
COST_BPS = 0.0005  # 5 bp on changed notional (D8, inferred)
MARGIN_RATE = 0.05  # 5.0%/yr on borrowed dollars (published)
TARGET_MARKET_VOL = 0.20  # full (step-4) position = 20% annual vol
TARGET_BOOK_VOL = 0.25  # whole book scaled to 25% annual vol
DRIFT_BAND = 0.05  # 5 points of account (D9)
OVERLAY_MOVE = 0.10  # 10 points of account (published overlay rule)

MODE_REGISTRY = {
    "trendcraft_margin": {
        "label": "Trendcraft margin version (1.5x cap, published headline)",
        "tickers": {"QQQ": "QQQ", "GLD": "GLD", "USO": "USO", "IEF": "IEF", "BTC": "BTC-USD"},
        "cap": 1.5,
    },
    "trendcraft_cash": {
        "label": "Trendcraft cash version (1.0x cap, no borrowing)",
        "tickers": {"QQQ": "QQQ", "GLD": "GLD", "USO": "USO", "IEF": "IEF", "BTC": "BTC-USD"},
        "cap": 1.0,
    },
}


def _load_data():
    """Yahoo OHLC for signal markets + 2x ETFs + BIL (cached in /tmp).

    Returns a dict with trading-calendar-aligned frames: signal
    closes/highs/lows, leveraged daily returns (actual ETF where it
    exists, simulated 2x underlying before inception — D4), BIL
    returns, and the ETF inception dates.
    """
    import yfinance as yf

    cache = "/tmp/trendcraft_data.parquet"
    tickers = SIGNAL_TICKERS + sorted(set(HELD_TICKERS.values())) + ["BIL"]
    if os.path.exists(cache):
        raw = pd.read_parquet(cache)
    else:
        df = yf.download(tickers, start="2006-01-01", end="2026-10-30", auto_adjust=True, progress=False)
        parts = {}
        for t in tickers:
            for field in ("Close", "High", "Low"):
                parts[f"{t}__{field}"] = df[field][t]
        raw = pd.DataFrame(parts)
        raw.to_parquet(cache)
    cal = raw["QQQ__Close"].dropna().index
    sig_close = pd.DataFrame({t: raw[f"{t}__Close"].reindex(cal).ffill() for t in SIGNAL_TICKERS})
    sig_high = pd.DataFrame({t: raw[f"{t}__High"].reindex(cal).ffill() for t in SIGNAL_TICKERS})
    sig_low = pd.DataFrame({t: raw[f"{t}__Low"].reindex(cal).ffill() for t in SIGNAL_TICKERS})
    sig_ret = sig_close.pct_change()
    lev_ret = pd.DataFrame(index=cal, dtype=float)
    inceptions = {}
    for t in SIGNAL_TICKERS:
        held = HELD_TICKERS[t]
        s = raw[f"{held}__Close"].reindex(cal)
        inc = raw[f"{held}__Close"].dropna().index.min()
        inceptions[held] = inc
        s.loc[s.index < inc] = np.nan
        s = s.ffill()
        r_held = s.pct_change()
        r_sim = 2.0 * sig_ret[t]
        lev_ret[t] = np.where(s.index >= inc, r_held, r_sim)
        # Inception day has no prior ETF close (pct_change NaN);
        # use the simulated 2x return for that single day (D4).
        lev_ret[t] = lev_ret[t].fillna(r_sim)
    bil_ret = raw["BIL__Close"].reindex(cal).ffill().pct_change().fillna(0.0)
    return {
        "cal": cal,
        "sig_close": sig_close,
        "sig_high": sig_high,
        "sig_low": sig_low,
        "sig_ret": sig_ret,
        "lev_ret": lev_ret,
        "bil_ret": bil_ret,
        "inceptions": inceptions,
    }


def _indicators(data):
    """200-day SMA, 21-day ATR, 252-day and 20-day leveraged vols."""
    close = data["sig_close"]
    high = data["sig_high"]
    low = data["sig_low"]
    sma200 = close.rolling(200).mean()
    prev_close = close.shift(1)
    tr = pd.DataFrame(
        np.maximum(
            np.maximum((high - low).values, np.abs(high - prev_close).values),
            np.abs(low - prev_close).values,
        ),
        index=close.index,
        columns=close.columns,
    )
    atr21 = tr.rolling(21).mean()
    lev = data["lev_ret"]
    vol252 = lev.rolling(252).std() * np.sqrt(252)
    vol20 = lev.rolling(20).std() * np.sqrt(252)
    return sma200, atr21, vol252, vol20


def compute_mode_returns(data, cap):
    """Daily equity curve for one cap version. Signals at close t,
    effective for returns dated t+2 (D2); 5pp drift band (D9)."""
    close = data["sig_close"]
    lev_ret = data["lev_ret"]
    bil_ret = data["bil_ret"]
    sma200, atr21, vol252, vol20 = _indicators(data)
    markets = SIGNAL_TICKERS
    n = len(close)
    idx = close.index
    # Week-change flags: True on a week's first trading session.
    iso = idx.isocalendar()
    week_id = list(zip(iso.year.tolist(), iso.week.tolist(), strict=True))
    first_session = np.array([True] + [week_id[i] != week_id[i - 1] for i in range(1, n)], dtype=bool)
    defined = sma200.notna().all(axis=1) & atr21.notna().all(axis=1) & vol252.notna().all(axis=1)
    start = int(np.argmax(defined.values)) if defined.any() else n
    step = {m: 0 for m in markets}
    entry = {m: np.nan for m in markets}
    entry_atr = {m: np.nan for m in markets}
    sigma_sized = {m: np.nan for m in markets}
    base_full = {m: 0.0 for m in markets}
    overlay = {m: 1.0 for m in markets}
    held = np.zeros(len(markets))
    prev_step_vec = np.zeros(len(markets), dtype=int)
    targets = np.zeros((n, len(markets)))
    n_step_events = 0
    for t in range(start, n):
        step_changed = np.zeros(len(markets), dtype=bool)
        for j, m in enumerate(markets):
            c = close.iloc[t][m]
            sma = sma200.iloc[t][m]
            on = c > sma
            if not on:
                if step[m] != 0:
                    step[m] = 0
                    step_changed[j] = True
                entry[m] = np.nan
            elif step[m] == 0:
                step[m] = 1
                entry[m] = c
                entry_atr[m] = atr21.iloc[t][m]
                step_changed[j] = True
            else:
                while step[m] < 4 and c >= entry[m] + step[m] * entry_atr[m]:
                    step[m] += 1
                    step_changed[j] = True
            if step_changed[j]:
                sigma_sized[m] = vol252.iloc[t][m]
                v = sigma_sized[m]
                base_full[m] = TARGET_MARKET_VOL / v if v and v > 0 else 0.0
                v20 = vol20.iloc[t][m]
                overlay[m] = min(1.0, v / v20) if v20 and v20 > 0 else 1.0
        if step_changed.any():
            n_step_events += 1
        # Weekly overlay refresh (only for on-markets with no step
        # change today); the 10-point test is applied after scaling.
        cand_overlay = dict(overlay)
        if first_session[t]:
            for j, m in enumerate(markets):
                if step[m] > 0 and not step_changed[j]:
                    v20 = vol20.iloc[t][m]
                    v = sigma_sized[m]
                    if v20 and v20 > 0 and v and not np.isnan(v):
                        cand_overlay[m] = min(1.0, v / v20)
        pre = np.array([base_full[m] * (step[m] / 4.0) * cand_overlay[m] if step[m] > 0 else 0.0 for m in markets])
        # Book scaling to 25% annual vol (D7: trailing 252d cov).
        win = lev_ret.iloc[max(0, t - 251) : t + 1].values
        cov = None
        if len(win) >= 30 and pre.any():
            cov = np.cov(win, rowvar=False)
            if cov.ndim == 0:
                cov = np.array([[cov]])
            var = float(pre @ cov @ pre) * 252.0
            vol_est = np.sqrt(var) if var > 0 else 0.0
            scale = TARGET_BOOK_VOL / vol_est if vol_est > 0 else 1.0
        else:
            scale = 1.0
        cand = pre * scale
        total = cand.sum()
        if total > cap:
            cand = cand * (cap / total)
        # 10-point overlay hold-back: if a weekly candidate moves a
        # market's target by <10 points vs held, keep the old factor.
        if first_session[t] and any(cand_overlay[m] != overlay[m] for m in markets):
            redo = False
            for j, m in enumerate(markets):
                if cand_overlay[m] != overlay[m] and abs(cand[j] - held[j]) < OVERLAY_MOVE:
                    cand_overlay[m] = overlay[m]
                    redo = True
            if redo:
                pre = np.array(
                    [base_full[m] * (step[m] / 4.0) * cand_overlay[m] if step[m] > 0 else 0.0 for m in markets]
                )
                if len(win) >= 30 and pre.any() and cov is not None:
                    var = float(pre @ cov @ pre) * 252.0
                    vol_est = np.sqrt(var) if var > 0 else 0.0
                    scale = TARGET_BOOK_VOL / vol_est if vol_est > 0 else 1.0
                else:
                    scale = 1.0
                cand = pre * scale
                total = cand.sum()
                if total > cap:
                    cand = cand * (cap / total)
            overlay = cand_overlay
        # Drift band (D9): update held only on a step/on-off event
        # or a >5-point move in any market's target.
        step_vec = np.array([step[m] for m in markets])
        if (step_vec != prev_step_vec).any() or np.abs(cand - held).max() > DRIFT_BAND:
            held = cand
        prev_step_vec = step_vec
        targets[t] = held
    w = pd.DataFrame(targets, index=idx, columns=markets)
    eff = w.shift(2).fillna(0.0)  # D2 execution lag
    eff.iloc[: start + 2] = 0.0
    rets = eff.values * lev_ret.values
    port = pd.Series(rets.sum(axis=1), index=idx)
    total_w = eff.sum(axis=1)
    idle = np.maximum(1.0 - total_w, 0.0)
    borrowed = np.maximum(total_w - 1.0, 0.0)
    port = port + idle * bil_ret - borrowed * (MARGIN_RATE / 252.0)
    # 5 bp on changed notional (D8).
    changed = eff.diff().abs().sum(axis=1).fillna(0.0)
    port = port - COST_BPS * changed
    port.iloc[: start + 2] = 0.0
    equity = (1.0 + port).cumprod()
    equity = equity.iloc[start + 2 :]
    eff = eff.iloc[start + 2 :]
    diag = {
        "eval_start": equity.index[0],
        "eval_end": equity.index[-1],
        "step_events": n_step_events,
        "final_steps": {m: step[m] for m in markets},
        "max_total_weight": float(total_w.iloc[start + 2 :].max()),
        "mean_total_weight": float(total_w.iloc[start + 2 :].mean()),
        "invested": float((total_w.iloc[start + 2 :] > 0.01).mean()),
        "worst_day": float(port.iloc[start + 2 :].min()),
    }
    return equity, diag


class TrendcraftAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    def __init__(self, mode="trendcraft_margin", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"unknown mode {mode}")
        self.mode = mode

    @classmethod
    def from_registry(cls, mode, **kwargs):
        return cls(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        data = _load_data()
        equity, diag = compute_mode_returns(data, MODE_REGISTRY[self.mode]["cap"])
        return equity, diag


def _drawdown_episodes(equity, top=3):
    out = []
    run_peak = equity.iloc[0]
    peak_dt = equity.index[0]
    trough_dt = equity.index[0]
    worst = 0.0
    for dt, v in equity.items():
        if v >= run_peak:
            if worst < 0:
                out.append((peak_dt, trough_dt, worst))
            run_peak, peak_dt, worst = v, dt, 0.0
        dd = (v - run_peak) / run_peak
        if dd < worst:
            worst, trough_dt = dd, dt
    if worst < 0:
        out.append((peak_dt, trough_dt, worst))
    return sorted(out, key=lambda x: x[2])[:top]


def _cagr(equity, start=None, end=None):
    s = equity.loc[start:end] if start or end else equity
    if len(s) < 2:
        return float("nan")
    years = (s.index[-1] - s.index[0]).days / 365.25
    return float((s.iloc[-1] / s.iloc[0]) ** (1.0 / years) - 1.0) if years > 0 else float("nan")


def main():
    print("=" * 76)
    print("TRENDCRAFT — 200-day trend, ATR steps, vol-targeted, 2x ETFs")
    print("Sources: trendcraft.ghost.io/methodology + weekly Oct 19 issue")
    print("(both read in full 2026-10-30). DAILY signals (D1).")
    print("=" * 76)
    data = _load_data()
    print("ETF inceptions (actual series start):")
    for k, v in data["inceptions"].items():
        print(f"  {k}: {v.date()}")
    print(f"BTC-USD series start: {data['sig_close']['BTC-USD'].first_valid_index().date()}")
    for mode, cfg in MODE_REGISTRY.items():
        equity, diag = compute_mode_returns(data, cfg["cap"])
        st = compute_stats(equity)
        assert equity.notna().all() and (equity > 0).all(), "degenerate!"
        print(f"\n--- {mode} — {cfg['label']} ---")
        print(f"  window {diag['eval_start'].date()} -> {diag['eval_end'].date()}")
        print(
            f"  CAGR {st['CAGR'] * 100:6.2f}%  Vol {st['Vol'] * 100:5.2f}%  "
            f"Sharpe {st['Sharpe']:6.3f}  MaxDD {st['MaxDD'] * 100:6.2f}%  "
            f"final {equity.iloc[-1]:.3f}x"
        )
        print(
            f"  CAGR 2017+ {_cagr(equity, '2017-01-01') * 100:6.2f}%  "
            f"CAGR 2020+ {_cagr(equity, '2020-01-01') * 100:6.2f}%  "
            f"worst day {diag['worst_day'] * 100:6.2f}%  "
            f"max total weight {diag['max_total_weight']:.2f}x  "
            f"mean weight {diag['mean_total_weight']:.2f}x  "
            f"invested {diag['invested'] * 100:5.1f}%  "
            f"step events {diag['step_events']}"
        )
        print(f"  final steps: {diag['final_steps']}")
        for pk, tr, dep in _drawdown_episodes(equity):
            print(f"  DD episode: peak {pk.date()} -> trough {tr.date()}  {dep * 100:6.2f}%")
    print("\nPublished (Jun 2007-Oct 19, 2026): 18.6%/yr, worst daily-closes")
    print("drop -24.7% (trough Feb 24, 2023); 12.5%/yr 2007-2016, 24.9%/yr")
    print("2017+. Our window starts ~Sep 2015 (D5); overlay + 1.5x cap are")
    print("in-sample (D3); 2x funds simulated pre-inception (D4).")
    print("\nDone.")


if __name__ == "__main__":
    main()
