#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RSI(2) DIPS — QuanterLab "Navigating Mean Reversion: RSI(2) dips, costs
and the VIX" (Girgin, Sep 2026).

Textbook two-day-RSI dip rule on PIT S&P 500 members: buy when RSI(2) < 10
while the close is above its 200-day average; sell at the first close back
above the 5-day average. Long only, buy at the signal close. Three arms:
every dip, stressed-market dips only (VIX >= 20 the session before), and
quiet slides (thin volume, little of the fall overnight). A Hurst-thirds
arm (most mean-reverting third vs most trending third) is included as two
extra modes.

SOURCE:
  - QuanterLab Research, Serhat Girgin, "Navigating Mean Reversion:
    Breaking Down the Base Mechanism" (registered Sep 24, 2026):
    https://quanterlab.com/research/navigating-mean-reversion-breaking-down-the-base-mechanism
    (read verbatim from the live page Oct 28, 2026; all figures below are
    from that page unless marked OURS).
  - Underlying rule from Connors & Alvarez (2008), "Short Term Trading
    Strategies That Work" (two-day RSI rule with 200-day and 5-day
    averages). Mechanism literature cited by the paper: Lehmann (1990),
    Jegadeesh (1990), Lo & MacKinlay (1990), Nagel (2012) — reversal
    profits largest when the VIX is high.
  - Replication status: LABELED RECONSTRUCTION. The paper's platform
    circuit is fully specified on the page (universe, signal, book,
    costs, windows), so this is a close re-implementation, not a loose
    paraphrase — but the vendor price series, the exact RSI variant, and
    two quiet-slide definitions are inferred (see deviations).
  - What was implemented: Wilder's RSI(2); entry close > 200-day SMA
    AND RSI(2) < 10; exit close > 5-day SMA; buy/sell at the signal
    close; one-year windows (Jan 1 - Dec 31) each starting with $100k
    flat; each new dip asks for 1/10 of the book and keeps its size to
    exit; same-day new dips share free cash equally when it is short;
    a dip that finds no free cash is skipped; positions liquidated at
    the last close of each window so yearly returns are self-contained
    and compound like the paper's. Costs charged per side on every buy
    and sell (0 / 0.02 / 0.05 / 0.10% ladder).
  - Deviations:
    (D1) WINDOW: paper 2006-2025 (20 windows); ours 2016-2025 (10
    windows). The repo's single-stock panel (data/sp500_ohlcv.parquet)
    starts 2015-01-02 and the 200-day SMA needs ~10 months of warmup,
    so the first full window is 2016 (2015 is warmup only — the SMA
    is ready ~Oct 2015 but no 2015 window is run). The 2008 GFC and
    2009-2015 are NOT in our window.
    (D2) UNIVERSE COVERAGE: paper's vendor priced 345 members in 2006
    rising to 498 by 2021; ours prices 413 of 500 PIT members on
    2015-01-02 rising to ~500 by 2025 (see main() output for the exact
    yearly counts). Same flavour of missing-name gap as the paper's
    own data, same direction of bias (missing names are mostly
    companies that later left the index, which flatters early years).
    (D3) UNIVERSE TIMING: paper fixes the universe at each window's
    Jan 1 anchor and keeps members "whatever became of them later";
    ours does the same (PIT membership from data/membership/sp500.csv,
    FMP change-log). A member removed mid-year stays tradeable for
    that window.
    (D4) RSI VARIANT: paper says "two-day RSI" without specifying
    Wilder vs SMA smoothing; ours uses Wilder's (ewm alpha=1/2), the
    Connors convention used by strategy_rsi2.py / sandbox connorsrsi.
    (D5) QUIET-SLIDE DEFINITIONS (inferred, paper gives prose only):
    3-day mean volume < 0.8x 50-day mean volume (trailing, incl. the
    last 3 days), and the overnight-gap share of the 2-day fall < 0.5,
    where the fall is close[t-2]-close[t] and the overnight part is
    the sum of the downward overnight gaps into t-1 and t.
    (D6) HURST: paper splits by "the Hurst exponent over the prior
    year"; ours is a rescaled-range (R/S) Hurst on daily log returns
    over the prior 252 sessions, scales 8/16/32/64/126, thirds ranked
    at each Jan 1. The paper's exact estimator is not stated.
    (D7) PRICES: FMP split-adjusted closes, price-only (no dividends),
    matching the paper's "prices leave out dividends, for the stocks
    and for SPY alike". The SPY benchmark here is the S&P 500 index
    price (data/GSPC_daily.csv), not SPY the ETF — the two differ by
    ETF fees/tracking only.
    (D8) SHARPE BASIS: paper's pooled Sharpe is over the daily returns
    of all windows (RF = 0, arithmetic mean / daily vol, annualised);
    ours uses the same basis so the numbers are comparable. Repo
    compute_stats (CAGR/vol) is NOT used for the headline Sharpe.
  - Validation (paper, 2006-2025, 20 windows): every-dip 14.2%/yr at
    no cost (Sharpe 0.92 pooled), 3.6% at 0.1%/side (Sharpe 0.30);
    stressed-dips 8.6% at no cost (0.73), 5.1% at 0.1%/side (0.47);
    quiet slides 8.2% / 1.3% (0.72 / 0.17); Hurst mean-reverting
    third 11.6% / 3.5% (0.87 / 0.32), trending third 10.6% / 2.7%
    (0.82 / 0.27); SPY price 8.4%/yr (Sharpe 0.52). Trades/yr:
    every-dip 2,480; stressed 740; quiet 700; Hurst ~770-790.
  - Validation (OURS, 2016-2025, 10 windows; run Oct 28, 2026):
    every-dip 15.59%/yr at no cost (Sharpe 1.02), 3.90% at 0.1%/side
    (0.33); stressed 10.71% (0.93), 6.89% at 0.1%/side (0.63); quiet
    slides 4.40% (0.45), -2.12% at 0.1%/side (-0.15); Hurst MR
    10.04% (0.75), 1.45% at 0.1%/side (0.17); Hurst TR 11.59%
    (0.88), 2.84% at 0.1%/side (0.28); SPY price 12.96%/yr (0.77)
    on our window (bull-market window, not comparable to the paper's
    8.4% — ours excludes the GFC). Trades/yr: every-dip 2,734;
    stressed 689; quiet 571; Hurst ~885. The paper's core claims
    replicate: cost ladder shape, Sharpe collapse with costs,
    stressed > every-dip at 0.1%/side, 2020-22 concentration, zero
    stressed trades in 2017. Two divergences: quiet slides FAIL in
    our window (negative at 0.1%/side vs +1.3% in the paper) and the
    Hurst ordering REVERSES (trending third beats mean-reverting at
    every cost; paper has MR ahead). Event bounce (Table 3 analogue):
    stressed 20d +1.80% (+0.38 vs SPY) vs paper +2.13% (+0.49);
    calm +0.46% (-0.25) vs +0.53% (-0.08); 33,697 dips.

ALGORITHM INTUITION:
  A stock that falls hard in two days while its long trend is still up
  has usually been pushed below what the news justifies by holders who
  must sell at once (margin calls, outflows, stops, fear). Whoever buys
  from them is paid when the price drifts back. The 200-day average
  keeps the rule out of stocks in a long decline; the 5-day-average
  exit takes the first part of the bounce and gets out fast. The bet
  is that the bounce is a liquidity premium, not a repricing — which
  is why the paper finds it largest when the VIX is high (few buyers
  around, Nagel 2012) and why the edge is per-trade and small, so
  trading 2,480 times a year lets costs eat it. The VIX gate is the
  whole point of the paper: it does not find better dips, it finds the
  same dips at the times the premium is fattest, and it trades ~70%
  less to get them.

WHEN IT WORKS:
  Stressed markets with sharp, fast selloffs inside intact uptrends —
  2020-2022 is where the paper's gated lead was made (stressed book
  +23.4%/+19.3%/+12.8% in 2020/21/22 at 0.1%/side vs every-dip
  +12.3%/+13.0%/-1.8%). High-VIX regimes generally: the bounce 20
  days after a stressed dip averaged +2.13% vs +0.53% for a calm dip,
  and only stressed dips beat SPY over the same 20 days (+0.49%).

WHEN IT DOESN'T:
  Calm bull years: the gated book sits almost idle (zero trades in
  2017, 82 in 2019) and earns ~nothing while the index runs — the
  paper's stressed book made +0.0% in 2017 vs SPY +18.5%. Long
  grinding declines where the 200-day guard stays green too long
  (2008: every-dip -12.0%, stressed -13.9% at 0.1%/side — the gate
  did NOT protect). Any cost regime at or above ~0.05%/side for the
  every-dip book: it matches SPY's price at ~0.05% and keeps only
  3.6% at 0.1%. Quiet slides and Hurst thirds kept less than every
  dip at every cost in the paper — shape-of-the-fall filters did not
  help.

PAPER-UNIQUE ITEMS:
  - Entry: RSI(2) < 10 AND close > 200-day SMA. Exit: close > 5-day
    SMA. Long only. Buy/sell at the signal close (NOT next open). A
    dip is its FIRST day (RSI(2) newly below 10); a dip skipped for
    lack of cash is never bought mid-move.
  - Book: each window starts with $100,000; a new dip asks for 1/10
    of the book and keeps its size to exit; same-day new dips share
    free cash equally when short; a dip finding no free cash is
    skipped, never bought mid-move. Book usually holds many more than
    ten names; most positions end up far smaller than a tenth.
  - Costs: 0 / 0.02 / 0.05 / 0.10% per side; a round trip pays twice.
    Every 0.01%/side costs the every-dip book ~1pp of growth a year;
    the gated book only ~1/3pp.
  - Windows: twenty one-year windows, 2006-2025, each registered
    before it was run; growth a year compounds the twenty yearly
    returns; Sharpe is pooled over daily returns of all windows.
  - VIX gate: VIX closed >= 20 the session before the dip; level
    fixed from 1990-2005 (mean 19.45), not tuned on the walk years.
    About a quarter of all dips fell on such days.
  - Quiet slides: 3-day volume < 0.8x 50-day average volume AND less
    than half the fall in overnight gaps.
  - Hurst thirds: index split by Hurst exponent over the prior year;
    most mean-reverting third vs most trending third.
  - Event table: 65,205 dips pooled; 20 days after a dip the stock
    averaged +0.94% (next-open entry), only +0.06% ahead of SPY;
    stressed dips +2.13% (+0.49% vs SPY), calm dips +0.53% (-0.08%).

DRAWDOWN ANATOMY (OURS — 2016-2025 chained windows, 0.1%/side;
paper's 2006-2025 worst drawdowns at 0.1%/side in parentheses:
every-dip -32.2%, stressed -27.5%, quiet -33.8%, Hurst MR -40.7%):
  - Every-dip worst: peak 2018-01-26 -> trough 2020-03-16, -29.50%,
    recovery 2020-12-04. Mechanism: a slow bleed plus a crash leg.
    2018's repeated failed bounces (-13.7% for the year) left the
    book underwater going into COVID; the 200-day guard stayed green
    through the 2018 topping process, so dips kept being bought into
    a grinding decline, and the March 2020 flush broke it. Costs
    compound the bleed (same episode is -19.35% at no cost).
  - 2022 bear: peak 2022-03-30 -> trough 2022-09-26, -17.92%,
    recovery 2024-05-13 — nearly 20 months to recover, because the
    book earned ~nothing in 2023 (-0.7% at 0.1%/side) while the
    index ran +24.7%.
  - 2025 tariff shock: peak 2024-12-03 -> trough 2025-04-08,
    -15.43%, recovery 2025-08-19 — a fast V-recovery, the rule's
    best regime: sharp flush, fast bounce, gate or no gate.
  - Stressed book's worst is the same COVID trough but shallower:
    peak 2018-10-22 -> trough 2020-03-16, -20.96%, recovered by
    2020-07-20. The gate kept it out of most of the 2018 bleed and
    let it buy the March 2020 flush hard (+21.5% in 2020 at 0.1%).
    Its 2022 episode (-15.88%) recovered by Nov 2023, five months
    ahead of every-dip.
  - Quiet slides never recovered its worst drawdown: peak 2018-01-26
    -> trough 2022-09-26, -33.81%, NOT recovered by 2025-12-31. The
    filter kept the worst of both worlds — it traded through the
    2018/2022 grinds and missed the bounce years. Lesson: in our
    window the shape-of-the-fall filter is not just weaker, it is
    destructive at realistic costs (CAGR -2.12% at 0.1%/side).
  - Common thread (observed): the books' drawdowns are much
    shallower than buy-and-hold (SPY price -33.92% on our window)
    because they sit in cash much of the time, but the drawdowns
    that do occur are LONG — the book grinds sideways for months
    between bounces, and costs turn a flat stretch into a losing
    one. Judge this rule on cost-adjusted CAGR, not on MaxDD alone.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_rsidips.py`
    (per-mode CAGR / pooled Sharpe / MaxDD at 0 and 0.1%/side, full
    4-cost ladder, trades/yr, win rate, avg trade, avg hold, yearly
    returns 2016-2025 vs the paper's Tables 4/5, and the event-table
    bounce check vs the paper's Table 3).
  - OURS vs PAPER (2016-2025 vs 2006-2025; CAGR / pooled Sharpe):
    every-dip 15.59%/1.02 (0 cost), 3.90%/0.33 (0.1%/side) vs paper
    14.2%/0.92, 3.6%/0.30. Stressed 10.71%/0.93, 6.89%/0.63 vs
    8.6%/0.73, 5.1%/0.47. Quiet 4.40%/0.45, -2.12%/-0.15 vs 8.2%/0.72,
    1.3%/0.17 — DIVERGENCE, quiet fails in our window. Hurst MR
    10.04%/0.75, 1.45%/0.17 vs 11.6%/0.87, 3.5%/0.32; Hurst TR
    11.59%/0.88, 2.84%/0.28 vs 10.6%/0.82, 2.7%/0.27 — DIVERGENCE,
    ordering reverses in our window. SPY price 12.96%/0.77 on our
    window vs paper 8.4%/0.52 (different windows). Verdict: PARTIAL —
    mechanism and cost ladder replicate; the VIX gate's edge over
    every-dip at 0.1%/side replicates (+3.0pp CAGR); both books lag
    buy-and-hold at realistic costs, as in the paper.
  - Spec: docs/specs/rsidips.md.
  - Literature: QuanterLab web source (no PDF — practitioner web
    page; rule verified from the live page Oct 28, 2026, see SOURCE).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (FMP OHLCV,
    2015-01-02 -> 2026-10-09) + data/membership/sp500.csv (PIT) +
    data/vix_cache.csv via ensure_cache + data/GSPC_daily.csv
    (S&P 500 index price benchmark).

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

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

DATA_DIR = os.path.join(_ROOT, "data")

RSI_LEN = 2
ENTRY_RSI = 10
MA_LONG = 200
MA_EXIT = 5
VIX_GATE = 20.0
BOOK_START = 100_000.0
SLOT = 10  # each new dip asks for 1/SLOT of the book
YEARS = list(range(2016, 2026))  # headline full-year windows
COSTS = [0.0, 0.0002, 0.0005, 0.001]
HURST_SCALES = (8, 16, 32, 64, 126)
HURST_MIN_RET = 200  # min valid daily log returns for a Hurst estimate

MODE_REGISTRY = {
    "everydip": {"label": "Every dip: RSI(2)<10, close>200d MA, exit close>5d MA", "gate": "none"},
    "stressed": {"label": "Stressed dips only: VIX>=20 prior session", "gate": "vix"},
    "quietslides": {"label": "Quiet slides: thin 3d volume, <half fall overnight", "gate": "quiet"},
    "hurst_mr": {"label": "Most mean-reverting Hurst third", "gate": "hurst_mr"},
    "hurst_tr": {"label": "Most trending Hurst third", "gate": "hurst_tr"},
}

_CACHE = {}


def _load():
    """Panel (Close/Open/Volume), PIT membership, VIX, S&P 500 price."""
    if "data" in _CACHE:
        return _CACHE["data"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet"))
    close = raw["Close"].sort_index()
    op = raw["Open"].sort_index()
    vol = raw["Volume"].sort_index()
    for df in (close, op, vol):
        df = df[~df.index.duplicated(keep="first")]
    close = close[~close.index.duplicated(keep="first")]
    op = op[~op.index.duplicated(keep="first")]
    vol = vol[~vol.index.duplicated(keep="first")]
    close = close[close.index.dayofweek < 5]
    op = op.reindex(close.index)
    vol = vol.reindex(close.index)
    close.index = pd.to_datetime(close.index).tz_localize(None).as_unit("ns")
    op.index = close.index
    vol.index = close.index

    mem = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
    mem["date_added"] = pd.to_datetime(mem["date_added"]).dt.as_unit("ns")
    mem["date_removed"] = pd.to_datetime(mem["date_removed"], errors="coerce").dt.as_unit("ns")

    vix = pd.read_csv(ensure_cache("vix_cache.csv"), parse_dates=["Date"])
    vix = vix.set_index("Date")["^VIX"]
    vix.index = pd.to_datetime(vix.index).tz_localize(None).as_unit("ns")
    vix = vix.reindex(close.index)

    gspc = pd.read_csv(os.path.join(DATA_DIR, "GSPC_daily.csv"), parse_dates=["Date"])
    gspc = gspc.set_index("Date")["GSPC"]
    gspc.index = pd.to_datetime(gspc.index).tz_localize(None).as_unit("ns")
    gspc = gspc.reindex(close.index)

    out = {"close": close, "open": op, "vol": vol, "mem": mem, "vix": vix, "gspc": gspc}
    _CACHE["data"] = out
    return out


def _members_on(mem, tickers, t):
    """PIT S&P 500 members on date t that have a price column."""
    m = mem[(mem["date_added"] <= t) & ((mem["date_removed"].isna()) | (mem["date_removed"] > t))]
    return [x for x in m["ticker"].unique() if x in tickers]


def _rsi_wilder(close, n=RSI_LEN):
    """Wilder's RSI (exponential smoothing, alpha=1/n)."""
    chg = close.diff()
    gain = chg.clip(lower=0)
    loss = (-chg).clip(lower=0)
    ag = gain.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    al = loss.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = ag / al
    return 100 - 100 / (1 + rs)


def _rs_hurst(rets):
    """Rescaled-range Hurst exponent of a 1-D log-return array."""
    x = np.asarray(rets, dtype=float)
    x = x[np.isfinite(x)]
    if len(x) < HURST_MIN_RET:
        return np.nan
    x = x[-252:]
    n = len(x)
    rs_vals = []
    for scale in HURST_SCALES:
        k = n // scale
        if k < 2:
            continue
        block = x[: k * scale].reshape(k, scale)
        dm = block - block.mean(axis=1, keepdims=True)
        cum = np.cumsum(dm, axis=1)
        rng = cum.max(axis=1) - cum.min(axis=1)
        sd = block.std(axis=1, ddof=1)
        ok = sd > 0
        if ok.sum() < 2:
            continue
        rs_vals.append((scale, float(np.mean(rng[ok] / sd[ok]))))
    if len(rs_vals) < 3:
        return np.nan
    lx = np.log([s for s, _ in rs_vals])
    ly = np.log([v for _, v in rs_vals])
    slope = np.polyfit(lx, ly, 1)[0]
    return float(slope)


def _hurst_thirds(close, mem):
    """Per window year: (mean-reverting-third tickers, trending-third tickers).

    Hurst over the prior 252 sessions, ranked at each Jan 1.
    """
    lret = np.log(close / close.shift(1))
    out = {}
    for y in YEARS:
        anchor = pd.Timestamp(f"{y}-01-01").as_unit("ns")
        uni = _members_on(mem, list(close.columns), anchor)
        # prior-year returns: sessions strictly before the anchor
        hist = lret.loc[lret.index < anchor]
        est = {}
        for t in uni:
            s = hist[t].dropna()
            if len(s) >= HURST_MIN_RET:
                est[t] = _rs_hurst(s.to_numpy())
        est = {t: v for t, v in est.items() if np.isfinite(v)}
        if len(est) < 30:
            out[y] = (set(), set())
            continue
        ranked = sorted(est, key=est.get)
        third = max(1, len(ranked) // 3)
        out[y] = (set(ranked[:third]), set(ranked[-third:]))
    return out


def _signals():
    """Entry/exit boolean masks per mode + diagnostics. Cached."""
    if "signals" in _CACHE:
        return _CACHE["signals"]
    d = _load()
    close, op, vol, vix = d["close"], d["open"], d["vol"], d["vix"]
    rsi = _rsi_wilder(close)
    sma200 = close.rolling(MA_LONG).mean()
    sma5 = close.rolling(MA_EXIT).mean()
    base_entry = (close > sma200) & (rsi < ENTRY_RSI)
    exit_m = close > sma5
    # A dip is a NEW event: the first day the rule fires, not every day
    # RSI(2) stays below 10 during the same fall. The paper's book buys
    # a dip at its start ("not bought later in the middle of its move")
    # and its event table counts "every new dip".
    new_dip = base_entry & base_entry.shift(1).ne(True)

    # VIX gate: VIX closed >= 20 the session before the dip day
    vix_prev = vix.shift(1)
    vix_gate = pd.DataFrame(
        np.broadcast_to((vix_prev >= VIX_GATE).to_numpy()[:, None], base_entry.shape),
        index=close.index,
        columns=close.columns,
    )

    # Quiet slides (inferred definitions, see SOURCE D5)
    vol3 = vol.rolling(3).mean()
    vol50 = vol.rolling(50).mean()
    thin = vol3 < 0.8 * vol50
    fall2 = close.shift(2) - close
    gap_t = op - close.shift(1)
    gap_tm1 = op.shift(1) - close.shift(2)
    overnight_down = -(gap_t.clip(upper=0) + gap_tm1.clip(upper=0))
    share = overnight_down / fall2.where(fall2 > 0)
    quiet = thin & (share < 0.5)

    thirds = _hurst_thirds(close, d["mem"])

    # per-year universe masks (fixed at each Jan 1 anchor, paper §1)
    uni_mask = pd.DataFrame(False, index=close.index, columns=close.columns)
    for y in YEARS:
        anchor = pd.Timestamp(f"{y}-01-01").as_unit("ns")
        uni = _members_on(d["mem"], list(close.columns), anchor)
        rows = close.index.year == y
        uni_mask.loc[rows, uni] = True

    gates = {
        "none": new_dip,
        "vix": new_dip & vix_gate,
        "quiet": new_dip & quiet,
    }
    # Hurst modes: entry restricted to the year's third
    for key, pos in (("hurst_mr", 0), ("hurst_tr", 1)):
        m = pd.DataFrame(False, index=close.index, columns=close.columns)
        for y in YEARS:
            rows = close.index.year == y
            tickers = thirds[y][pos]
            if tickers:
                m.loc[rows, list(tickers)] = True
        gates[key] = new_dip & m

    sig = {
        "close": close,
        "open": op,
        "exit": exit_m,
        "gates": gates,
        "uni_mask": uni_mask,
        "thirds": thirds,
        "vix": vix,
        "base_entry": new_dip,
    }
    _CACHE["signals"] = sig
    return sig


def _simulate(mode, cost):
    """Yearly-window book simulation for one mode at one cost per side.

    Returns dict with daily returns (concatenated across windows),
    yearly returns, trade stats, and per-year diagnostics.
    """
    sig = _signals()
    close = sig["close"]
    entry = sig["gates"][MODE_REGISTRY[mode]["gate"]] & sig["uni_mask"]
    exit_m = sig["exit"]
    close_v = close.to_numpy(dtype=float)
    entry_v = entry.to_numpy(dtype=bool)
    exit_v = exit_m.to_numpy(dtype=bool)
    idx = close.index
    years_arr = idx.year.to_numpy()
    n_tick = close.shape[1]

    daily_rets = []
    daily_idx = []
    yearly = {}
    trades = []  # (entry_day, exit_day, return)
    n_signals = 0
    n_skipped_nocash = 0
    n_opened = 0
    invested_days = 0
    total_days = 0

    for y in YEARS:
        rows = np.where(years_arr == y)[0]
        if len(rows) == 0:
            continue
        cash = BOOK_START
        shares = np.zeros(n_tick)
        entry_dollars = np.zeros(n_tick)
        entry_day = np.full(n_tick, -1)
        prev_book = BOOK_START
        for pos_i, i in enumerate(rows):
            px = close_v[i]
            valid = np.isfinite(px)
            last_day = pos_i == len(rows) - 1
            # --- exits at close i (positions earn day i's move first) ---
            held = shares > 0
            ex = held & exit_v[i] & valid
            if ex.any():
                proceeds = shares[ex] * px[ex] * (1.0 - cost)
                cash += float(proceeds.sum())
                for j in np.where(ex)[0]:
                    ret = (shares[j] * px[j] * (1.0 - cost) / entry_dollars[j] - 1.0) if entry_dollars[j] > 0 else 0.0
                    trades.append((int(entry_day[j]), int(i), float(ret)))
                    shares[j] = 0.0
                    entry_dollars[j] = 0.0
                    entry_day[j] = -1
            # --- entries at close i (buy at the signal close) ---
            if not last_day:
                en = entry_v[i] & (~(shares > 0)) & valid
                n_signals += int(en.sum())
                if en.any() and cash > 0:
                    n_new = int(en.sum())
                    # book after exits, marked at close i
                    pos_val = np.where(valid, shares * np.where(valid, px, 0.0), 0.0)
                    book_now = cash + pos_val.sum()
                    target = book_now / SLOT
                    per = min(target, cash / n_new)
                    if per > 0:
                        for j in np.where(en)[0]:
                            shares[j] = per * (1.0 - cost) / px[j]
                            entry_dollars[j] = per
                            entry_day[j] = int(i)
                            n_opened += 1
                            cash -= per
                    else:
                        n_skipped_nocash += n_new
                elif en.any():
                    n_skipped_nocash += int(en.sum())
            # --- window end: liquidate everything at the last close ---
            if last_day:
                held = shares > 0
                if held.any():
                    h = held & valid
                    proceeds = shares[h] * px[h] * (1.0 - cost)
                    cash += float(proceeds.sum())
                    for j in np.where(h)[0]:
                        ret = (
                            (shares[j] * px[j] * (1.0 - cost) / entry_dollars[j] - 1.0) if entry_dollars[j] > 0 else 0.0
                        )
                        trades.append((int(entry_day[j]), int(i), float(ret)))
                        shares[j] = 0.0
            # --- daily return on the POST-trade book ---
            # (costs land in the day they are paid; a pre-trade ratio
            # would let the drag cancel out of the daily series)
            pos_val = np.where(valid, shares * np.where(valid, px, 0.0), 0.0)
            book_post = cash + pos_val.sum()
            daily_rets.append(book_post / prev_book - 1.0)
            daily_idx.append(idx[i])
            prev_book = book_post
            total_days += 1
            if (shares > 0).any():
                invested_days += 1
        yearly[y] = cash / BOOK_START - 1.0

    rets = pd.Series(daily_rets, index=pd.DatetimeIndex(daily_idx))
    t_rets = np.array([t[2] for t in trades]) if trades else np.array([])
    holds = np.array([t[1] - t[0] for t in trades]) if trades else np.array([])
    stats = {
        "n_trades": int(len(trades)),
        "n_signals": int(n_signals),
        "n_skipped_nocash": int(n_skipped_nocash),
        "win_rate": float((t_rets > 0).mean()) if len(t_rets) else np.nan,
        "avg_trade": float(t_rets.mean()) if len(t_rets) else np.nan,
        "avg_hold": float(holds.mean()) if len(holds) else np.nan,
        "invested": float(invested_days / total_days) if total_days else np.nan,
    }
    return {"returns": rets, "yearly": yearly, "trade_stats": stats}


def _pooled_stats(rets, yearly):
    """CAGR (compound of yearly window returns), pooled Sharpe, MaxDD."""
    r = pd.Series(rets).dropna()
    eq = (1 + r).cumprod()
    n_years = len(yearly)
    growth = float(np.prod([1 + v for v in yearly.values()]) - 1) if yearly else np.nan
    cagr = (1 + growth) ** (1 / n_years) - 1 if n_years else np.nan
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = (r.mean() * 252) / vol if vol and vol > 0 else np.nan
    maxdd = float((eq / eq.cummax() - 1).min()) if len(eq) else np.nan
    return {"cagr": cagr, "sharpe": sharpe, "maxdd": maxdd, "growth": growth, "n_days": int(len(r))}


def _spy_benchmark():
    """S&P 500 index price (no dividends) over the same windows."""
    d = _load()
    gspc = d["gspc"]
    idx = gspc.index
    yearly = {}
    rets = []
    ridx = []
    for y in YEARS:
        rows = np.where(idx.year.to_numpy() == y)[0]
        if len(rows) < 2:
            continue
        s = gspc.iloc[rows].dropna()
        yearly[y] = float(s.iloc[-1] / s.iloc[0] - 1)
        dr = s.pct_change().dropna()
        rets.extend(dr.tolist())
        ridx.extend(dr.index.tolist())
    r = pd.Series(rets, index=pd.DatetimeIndex(ridx))
    return {"returns": r, "yearly": yearly, **_pooled_stats(r, yearly)}


def _event_bounce():
    """Paper Table 3 analogue: forward returns after every dip, next-open
    entry, split by VIX>=20 the session before. 2016-2025 windows."""
    sig = _signals()
    close, op = sig["close"], sig["open"]
    dips = sig["base_entry"] & sig["uni_mask"]
    vix_prev = sig["vix"].shift(1)
    stressed = (vix_prev >= VIX_GATE).to_numpy()[:, None]
    stressed = np.broadcast_to(stressed, dips.shape)
    close_v = close.to_numpy(dtype=float)
    open_v = op.to_numpy(dtype=float)
    dip_v = dips.to_numpy(dtype=bool)
    n = len(close)
    out = {}
    for h in (1, 5, 10, 20):
        # buy at next open (day i+1), hold h sessions: close[i+h]/open[i+1]-1
        seg = np.full(dip_v.shape, np.nan)
        seg[: n - h, :] = close_v[h:, :] / open_v[1 : n - h + 1, :] - 1.0
        fwd = np.where(dip_v, seg, np.nan)
        # SPY-relative: subtract GSPC return over the same span
        g = _load()["gspc"].to_numpy(dtype=float)
        gseg = np.full(n, np.nan)
        gseg[: n - h] = g[h:] / g[1 : n - h + 1] - 1.0
        rel = fwd - gseg[:, None]
        for name, mask in (("stressed", stressed), ("calm", ~stressed), ("all", np.ones_like(dip_v))):
            vals = fwd[mask & dip_v]
            vals = vals[np.isfinite(vals)]
            rvals = rel[mask & dip_v]
            rvals = rvals[np.isfinite(rvals)]
            up5 = None
            if h == 5:
                up5 = float((vals > 0).mean()) if len(vals) else np.nan
            out[(name, h)] = {
                "n": int(len(vals)),
                "mean": float(vals.mean()) if len(vals) else np.nan,
                "vs_spy": float(rvals.mean()) if len(rvals) else np.nan,
                "up_share": up5,
            }
    return out


class RsidipsAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="everydip", cost=0.001, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown rsidips mode: {mode}")
        self.mode = mode
        self.cost = cost

    @staticmethod
    def from_registry(mode, cost=0.001, **kwargs):
        return RsidipsAlgo(mode=mode, cost=cost, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        res = _simulate(self.mode, self.cost)
        out = type("RsidipsResult", (), {})()
        out.mode = self.mode
        out.cost = self.cost
        out.returns = res["returns"]
        out.equity = (1 + res["returns"]).cumprod()
        out.yearly = res["yearly"]
        out.trade_stats = res["trade_stats"]
        out.stats = _pooled_stats(res["returns"], res["yearly"])
        return out


def run_mode(mode, cost=0.001):
    return RsidipsAlgo.from_registry(mode, cost=cost).run()


def main():
    print("=" * 78)
    print("RSI(2) DIPS — QuanterLab / Girgin (Sep 2026), S&P 500 PIT members")
    print("Windows 2016-2025 (paper: 2006-2025); buy at signal close; book")
    print("$100k/window, 1/10 of book per dip, size held to exit, skip if full.")
    print("=" * 78)
    d = _load()
    close = d["close"]
    # universe coverage per window year
    print("\nPIT members priced (universe per window):")
    for y in YEARS:
        anchor = pd.Timestamp(f"{y}-01-01").as_unit("ns")
        uni = _members_on(d["mem"], list(close.columns), anchor)
        priced = close.loc[close.index.year == y, uni].notna().any().sum()
        print(f"  {y}: {len(uni)} members on Jan 1, {priced} with prices (paper 2006: 345, 2021: 498 priced)")
    sig = _signals()
    n_dips = int((sig["base_entry"] & sig["uni_mask"]).sum().sum())
    print(f"\nTotal NEW dips signalled 2016-2025 (all members): {n_dips:,}")
    for y in YEARS:
        mr, tr = sig["thirds"][y]
        print(f"  Hurst thirds {y}: MR {len(mr)} / TR {len(tr)} tickers")

    bench = _spy_benchmark()
    print(
        f"\nS&P 500 price benchmark 2016-2025: CAGR {bench['cagr'] * 100:.2f}%  "
        f"Sharpe {bench['sharpe']:.3f}  MaxDD {bench['maxdd'] * 100:.2f}%  "
        f"(paper 2006-2025: 8.4% / 0.52 / -57.4%)"
    )
    print("  yearly: " + " ".join(f"{y}:{bench['yearly'][y] * 100:+.1f}%" for y in YEARS))

    results = {}
    for mode in MODE_REGISTRY:
        for cost in COSTS:
            res = run_mode(mode, cost)
            st = res.stats
            ts = res.trade_stats
            results[(mode, cost)] = res
            assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
            print(f"\n--- {mode} @ {cost * 100:.2f}%/side — {MODE_REGISTRY[mode]['label']} ---")
            print(
                f"  CAGR {st['cagr'] * 100:6.2f}%  pooled Sharpe {st['sharpe']:5.3f}  "
                f"MaxDD {st['maxdd'] * 100:6.2f}%  growth {st['growth'] * 100:+.1f}%"
            )
            print(
                f"  trades {ts['n_trades']:5d} ({ts['n_trades'] / len(YEARS):6.1f}/yr)  "
                f"signals {ts['n_signals']:5d}  skipped-no-cash {ts['n_skipped_nocash']:4d}  "
                f"win {ts['win_rate'] * 100:5.1f}%  avg trade {ts['avg_trade'] * 100:+5.2f}%  "
                f"avg hold {ts['avg_hold']:4.1f}d  invested {ts['invested'] * 100:4.1f}%"
            )
            print("  yearly: " + " ".join(f"{y}:{res.yearly[y] * 100:+.1f}%" for y in YEARS))

    print("\n" + "=" * 78)
    print("EVENT BOUNCE (paper Table 3 analogue, next-open entry, 2016-2025)")
    print("Paper 2006-2025: stressed 20d +2.13% (+0.49 vs SPY), calm +0.53%")
    print("  (-0.08 vs SPY), all +0.94% (+0.06 vs SPY); 65,205 dips.")
    ev = _event_bounce()
    for name in ("stressed", "calm", "all"):
        row = "  {:9s}".format(name)
        for h in (1, 5, 10, 20):
            e = ev[(name, h)]
            row += f"  {h}d {e['mean'] * 100:+5.2f}% (vs SPY {e['vs_spy'] * 100:+5.2f}%, n={e['n']:,})"
        print(row)
    print(
        f"  up-after-5d share: stressed {ev[('stressed', 5)]['up_share'] * 100:.1f}%  "
        f"calm {ev[('calm', 5)]['up_share'] * 100:.1f}%  "
        f"(paper: 57.5% / 54.2%)"
    )
    print("\nDone.")


if __name__ == "__main__":
    main()
