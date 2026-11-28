#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHRONOLOGICAL TURNOVER ORDERING (CTO) — Li, Yihan (2024), International
Review of Financial Analysis 95(PC), 103518.

CTO is the correlation between a stock's historical daily TURNOVER and
the TIME ELAPSED since each turnover observation — the turnover analog
of Mohrschladt's (2021) CRO (correlation between historical returns
and elapsed time). High CTO = low recent turnover, high distant
turnover (turnover declining over the window); low CTO = high recent
turnover, low distant turnover (turnover rising). High-CTO stocks earn
high future returns; low-CTO stocks earn low future returns — the
ordering of past volume predicts the cross-section, beyond what the
LEVEL of turnover predicts.

  - CTO3 / CRO3: daily observations over the past 3 months
    (~63 trading days).
  - CTO1 / CRO1: daily observations over the past 1 month.
  - Monthly decile sorts at month-end; long top decile / short bottom
    decile; hold the subsequent month; equal- and value-weighted.

SOURCE:
  - Paper: Yihan Li (2024), "Trading on trends: How the ordering of
    historical volume predicts Chinese stock returns?", International
    Review of Financial Analysis 95(PC), 103518,
    DOI 10.1016/j.irfa.2024.103518. OpenAlex W4401418303. Extends
    Mohrschladt (2021) CRO from returns to turnover.
  - Replication status: LABELED US-PIT ADAPTATION (not a replication
    of the China numbers). Full text PAYWALLED (Elsevier/ScienceDirect)
    — NO PDF obtained; design and headline numbers verified from the
    ScienceDirect article text itself (abstract, highlights,
    introduction, further analyses, conclusion — filed at
    docs/literature/li_cto3_2024/source.md and page-text.md). The body
    tables (t-stats, US Section 7 numbers) were not exposed; do NOT
    quote US figures from this paper.
  - What was implemented: CTO = Pearson correlation between the
    vector of past daily turnover (daily share volume / shares
    outstanding) and the vector of elapsed times since each turnover
    observation (elapsed time largest for the OLDEST observation),
    computed with the identical _corr_with_elapsed routine as
    sandbox_strategy_cro.py (rows oldest->newest, NaN-aware,
    >=70% valid rule). CTO3 uses the daily turnover of the 3 calendar
    months ending at the formation month-end; CTO1 the calendar month
    just ended; CRO3 the same 3-month window of daily price returns
    (return-ordering control). Deciles on eligible stocks; long top /
    short bottom; 1-month hold; EW and VW (PIT market cap). A
    long-only top-decile mode is added as the investable, no-shorting
    variant.
  - Deviations: (D1) Universe is S&P 500 point-in-time members
    (paper: all A-share Shanghai/Shenzhen stocks, Jan 2000-Dec 2021,
    CSMAR). (D2) Price returns, not total returns (the panel has no
    dividends). (D3) Window Feb 2016-Oct 2026 (panel starts Jan 2015;
    first CTO3 formation needs 3 full calendar months of daily data).
    (D4) Shares outstanding are QUARTERLY PIT values (latest filing,
    acceptedDate <= observation date) vs the paper's daily CSMAR
    shares outstanding — turnover is therefore measured with a
    step-function denominator, labeled. (D5) VW uses PIT market cap
    (month-end close x latest PIT shares). (D6) Costs: the paper
    reports gross spreads; this build reports gross AND net of 0.1%
    one-way slippage (net = gross - 0.20%/mo for long-short modes,
    0.1% on each leg's full monthly re-sort; -0.10%/mo for the
    long-only mode). (D7) Eligibility is PIT membership + price >= $5
    + >=70% valid daily turnover observations in the window.
  - Validation (paper, China A-shares Jan 2000-Dec 2021, monthly
    long-short decile EXCESS returns): CTO3 EW +1.479%/mo,
    VW +1.319%/mo; CRO3 EW +1.111%/mo, VW +0.832%/mo. CRO1/CTO1
    (1-month) INEFFECTIVE in China — decile excess returns
    non-monotonic (CRO1 lowest decile 0.503% -> fifth 1.397% ->
    highest 0.974%). CTO3 survives Carhart 4-factor, FF5, Liu et al.
    China 4-factor, and 16 characteristics (effect falls 33% after
    controlling for monthly turnover, still significant); CRO3 loses
    significance after controlling for REV and IVOL. CTO3 stronger
    2011-2021, in high-sentiment months, and in high-attention
    stocks; also works with a 6-month window. Section 7 covers US
    evidence but its numbers were NOT obtainable.

ALGORITHM INTUITION:
  Two stocks can have the same average turnover over three months but
  very different paths: one traded heavily early and has gone quiet,
  the other was quiet and has just lit up. Investors extrapolate
  trading volume: a stock with high RECENT volume looks hot and gets
  bought up (the paper's buy-sell imbalance evidence: low-CTO3
  stocks show net buying BSI 0.0177 vs 0.0089 for high-CTO3), so it
  is overvalued and subsequently disappoints; a stock whose volume
  has faded is neglected and underpriced. CTO isolates the SHAPE of
  past volume rather than its level. The bet is that the market
  prices the recent volume leg too heavily, so the declining-turnover
  stock (high CTO) is underpriced relative to the rising-turnover
  one (low CTO). It is momentum's volume twin: CRO prices the shape
  of past returns, CTO prices the shape of past attention.

WHEN IT WORKS:
  The paper's effect survives factor and characteristic controls and
  is stronger in the later subsample (2011-2021), in high-sentiment
  months, and in high-attention stocks — i.e. where investor
  extrapolation of volume is most active. It is a pure cross-sectional
  signal, so it should work in both up and down markets as long as
  the cross-section of turnover paths disperses. The 3-month window
  is the paper's window: long enough for the ordering pattern to be
  measured (63 daily observations) but short enough to stay current.

WHEN IT DOESN'T:
  The 1-month window is ineffective in the paper (CRO1/CTO1 decile
  returns non-monotonic) — 21 daily observations are too noisy to
  measure an ordering pattern, and the paper's own verdict is that
  the effect needs the 3-month window. In the S&P 500 the signal is
  further diluted: large caps are heavily covered and their turnover
  is dominated by index flows rather than the attention-driven
  trading the paper's mechanism needs, and a decile holds only
  ~45-50 names (vs hundreds in the China cross-section), so
  idiosyncratic risk dominates. As a monthly-rebalanced long-short
  it carries full monthly re-sorts (high portfolio turnover) and the
  short leg (recent-volume stars) is exposed to momentum-style
  crashes. CTO3 also loses a third of its effect after controlling
  for the LEVEL of monthly turnover — part of the signal is plain
  turnover, not ordering.

PAPER-UNIQUE ITEMS:
  - CTO = corr(daily turnover, elapsed time since observation).
    Elapsed time is LARGEST for the oldest observation: high CTO <=>
    distant turnover high, recent turnover low. (Sign convention
    unit-checked in main(): distant-high/recent-low series -> CTO > 0.)
  - Daily turnover = daily share volume / shares outstanding.
  - CTO3 / CRO3: 3-month window of daily observations. CTO1 / CRO1:
    1-month window (ineffective in China — negative control).
  - Portfolios: monthly decile sorts at month-end; long highest
    decile / short lowest decile; hold subsequent month; equal- and
    value-weighted.
  - Headlines (China, monthly LS decile excess returns): CTO3 EW
    +1.479%/mo, VW +1.319%/mo; CRO3 EW +1.111%/mo, VW +0.832%/mo.
  - Sample: all A-share Shanghai/Shenzhen stocks, Jan 2000-Dec 2021,
    CSMAR. Mechanism: investors extrapolate volume and overvalue
    high-recent-volume stocks (low-CTO3 BSI 0.0177 vs high-CTO3
    0.0089).

DRAWDOWN ANATOMY (this build — observed on S&P PIT Mar 2016-Oct 2026,
N=139 months CTO3 / 140 CTO1; see main() output for figures):
  - cto3_ls_ew MaxDD -35.09% (gross): worst month Jun 2020 -8.30%
    (drawdown -32.97% at that point) — the post-COVID rebound month,
    when the short leg (recent-volume stars) rallied hardest; next
    worst Jul 2015 -5.40% and Jan 2016 -5.09%. The spread bleeds in
    sharp risk-on reversals, not in crashes.
  - cto3_ls_vw MaxDD -48.82% (gross), notably deeper than EW: worst
    month May 2026 -15.00% (drawdown -40.57% at that point), Feb 2025
    -14.16%, Jul 2022 -11.05% — value weighting concentrates the legs
    in a few mega-caps, so single-name volume-driven moves dominate.
  - cto3_longonly_ew MaxDD -31.80%: worst month Mar 2020 -22.81%
    (COVID crash; drawdown -31.80% at that point), Jun 2022 -11.52%,
    Sep 2022 -10.27% — plain market beta, not signal-specific: the
    top-CTO3 decile is a diversified large-cap basket.
  Lesson: judge CTO on its average monthly spread and its t-stat,
  not on CAGR alone — the paper's headline is a monthly spread. On
  the S&P sample the decile profile is FLAT (top-CTO3 decile +0.75%/mo
  vs bottom decile +0.87%/mo next-month mean; spread -0.11%/mo), so
  there is no ordering gradient to harvest here at all — the
  drawdowns are noise on a zero-mean spread, not the price of an
  edge. Verdict: honest NEGATIVE for the long-short (see spec).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_cto3.py`
    (per-mode mean monthly spread / CAGR / Sharpe / MaxDD, gross and
    net of 0.1% one-way slippage).
  - Spec: docs/specs/cto3.md.
  - Literature: docs/literature/li_cto3_2024/ (source.md and
    page-text.md; NO PDF — Elsevier paywall; design and headlines
    verified from the ScienceDirect article text, see SOURCE).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (daily OHLCV
    2015-01-02–2026-10-09, 786 tickers; Volume = share volume) +
    PIT membership via data.investable_universe + PIT shares from
    data/fundamentals_pit_q.csv (quarterly, acceptedDate <= date).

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
from data.investable_universe import members_on  # noqa: E402

SLIPPAGE_ONE_WAY = 0.001  # 0.1% one-way; LS net = gross - 2x, long-only - 1x

MODE_REGISTRY = {
    "cto3_ls_ew": {
        "label": "CTO3 decile LS, equal weight (paper rule)",
        "signal": "cto3",
        "weight": "ew",
        "kind": "ls",
    },
    "cto3_ls_vw": {
        "label": "CTO3 decile LS, value weight (paper rule)",
        "signal": "cto3",
        "weight": "vw",
        "kind": "ls",
    },
    "cto3_cro3_ew": {
        "label": "CRO3 decile LS, equal weight (return-ordering control)",
        "signal": "cro3",
        "weight": "ew",
        "kind": "ls",
    },
    "cto3_ls_ew_1m": {
        "label": "CTO1 decile LS, equal weight (1m negative control)",
        "signal": "cto1",
        "weight": "ew",
        "kind": "ls",
    },
    "cto3_longonly_ew": {
        "label": "CTO3 long top decile only, equal weight (investable)",
        "signal": "cto3",
        "weight": "ew",
        "kind": "longonly",
    },
}

_CACHE = {}


def _load():
    if "panels" in _CACHE:
        return _CACHE["panels"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    cols = [str(c).replace(".", "-") for c in raw["Close"].columns]
    close = raw["Close"].copy()
    close.columns = cols
    vol = raw["Volume"].copy()
    vol.columns = cols
    me = close.resample("ME").last()
    me.index = me.index.normalize()
    _CACHE["panels"] = (close, vol, me)
    return _CACHE["panels"]


def _shares_daily(close):
    """PIT shares outstanding at each daily date: latest quarterly
    filing with acceptedDate <= date (step-function denominator).
    Returns DataFrame (daily index x ticker).

    NOTE: built per ticker with searchsorted, NOT via pivot +
    reindex(method='ffill') — reindex-ffill propagates the value at
    the nearest preceding index label, which is NaN for a ticker
    with no filing on that date, so the pivot route silently yields
    an all-NaN panel.
    """
    if "shares_daily" in _CACHE:
        return _CACHE["shares_daily"]
    f = pd.read_csv(
        os.path.join(_ROOT, "data", "fundamentals_pit_q.csv"),
        usecols=["symbol", "acceptedDate", "weightedAverageShsOutDil"],
    )
    f = f.dropna(subset=["weightedAverageShsOutDil"])
    f["acceptedDate"] = pd.to_datetime(f["acceptedDate"]).astype("datetime64[ns]")
    f = f.sort_values("acceptedDate")
    daily_idx = pd.DatetimeIndex(close.index).astype("datetime64[ns]")
    daily_vals = daily_idx.values
    out = pd.DataFrame(np.nan, index=daily_idx, columns=close.columns, dtype=float)
    grouped = dict(tuple(f.groupby("symbol")))
    for sym in close.columns:
        sub = grouped.get(sym)
        if sub is None or len(sub) == 0:
            continue
        pos = np.searchsorted(sub["acceptedDate"].values, daily_vals, side="right") - 1
        vals = sub["weightedAverageShsOutDil"].to_numpy(dtype=float)
        col = np.where(pos >= 0, vals[np.maximum(pos, 0)], np.nan)
        out[sym] = col
    _CACHE["shares_daily"] = out
    return out


def _mcap_at(me, date):
    """PIT market cap at month-end `date`: close x latest quarterly
    shares outstanding (acceptedDate <= date). Returns Series."""
    if "shares" not in _CACHE:
        f = pd.read_csv(
            os.path.join(_ROOT, "data", "fundamentals_pit_q.csv"),
            usecols=["symbol", "acceptedDate", "weightedAverageShsOutDil"],
        )
        f = f.dropna(subset=["weightedAverageShsOutDil"])
        f["acceptedDate"] = pd.to_datetime(f["acceptedDate"])
        f = f.sort_values("acceptedDate")
        _CACHE["shares"] = f
    f = _CACHE["shares"]
    sub = f[f["acceptedDate"] <= pd.Timestamp(date)]
    last = sub.drop_duplicates("symbol", keep="last").set_index("symbol")["weightedAverageShsOutDil"].astype(float)
    px = me.loc[pd.Timestamp(date)]
    common = px.index.intersection(last.index)
    return px[common] * last[common]


def _corr_with_elapsed(R):
    """R: (T, N) series, rows oldest->newest. Elapsed time since
    realisation is largest for the oldest row: e = T-1, ..., 0.
    Returns per-column Pearson corr(R, e) with NaN-aware handling.
    Copied exactly from sandbox_strategy_cro.py."""
    T, N = R.shape
    e = np.arange(T - 1, -1, -1, dtype=float)
    e_c = e - e.mean()
    e_ss = float((e_c**2).sum())
    out = np.full(N, np.nan)
    valid = ~np.isnan(R)
    cnt = valid.sum(axis=0)
    ok = cnt >= max(5, int(0.7 * T))
    if not ok.any():
        return out
    Rc = np.where(valid, R, 0.0)
    # per-column mean over valid obs only
    means = np.where(cnt > 0, Rc.sum(axis=0) / np.maximum(cnt, 1), np.nan)
    Rc = np.where(valid, R - means[None, :], 0.0)
    num = (Rc * e_c[:, None]).sum(axis=0)
    den = np.sqrt((Rc**2).sum(axis=0) * e_ss)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(ok & (den > 0), num / np.where(den == 0, np.nan, den), np.nan)
    return out


def _signals(close, vol, me):
    """CTO3 / CTO1 / CRO3 per month-end index i. CTO3 and CRO3 use the
    daily observations of the 3 calendar months ending at i; CTO1
    uses the calendar month ending at i. Daily turnover = daily
    Volume / PIT shares outstanding as of that day."""
    if "signals" in _CACHE:
        return _CACHE["signals"]
    shares = _shares_daily(close)
    turnover = vol / shares
    rets_d = close.pct_change(fill_method=None)
    tickers = list(me.columns)
    n = len(me)
    cto3 = pd.DataFrame(np.nan, index=me.index, columns=tickers)
    cto1 = pd.DataFrame(np.nan, index=me.index, columns=tickers)
    cro3 = pd.DataFrame(np.nan, index=me.index, columns=tickers)
    for i in range(1, n):
        m_end = me.index[i]
        # 1-month window: calendar month ending at i
        m1_start = m_end.replace(day=1)
        sl1 = turnover.loc[m1_start:m_end]
        if len(sl1) >= 15:
            cto1.iloc[i] = _corr_with_elapsed(sl1.to_numpy(dtype=float))
        # 3-month window: calendar months i-2 .. i
        m3_start = (m_end - pd.DateOffset(months=2)).replace(day=1)
        sl3 = turnover.loc[m3_start:m_end]
        if len(sl3) >= 45:
            cto3.iloc[i] = _corr_with_elapsed(sl3.to_numpy(dtype=float))
            R = rets_d.loc[m3_start:m_end].to_numpy(dtype=float)
            cro3.iloc[i] = _corr_with_elapsed(R)
    _CACHE["signals"] = (cto3, cto1, cro3)
    return _CACHE["signals"]


def _decile_ls(sig_row, px_row, pit, mcap, weight, kind):
    """Top-decile long / bottom-decile short weights (+/-1 legs), or
    top-decile long-only weights. Returns (weights Series, n_long,
    n_short)."""
    s = sig_row.dropna()
    s = s[[c for c in s.index if c in pit and not pd.isna(px_row[c]) and px_row[c] >= 5]]
    if len(s) < 20:
        return None, 0, 0
    ranked = s.sort_values(ascending=False)
    n_dec = max(1, len(ranked) // 10)
    longs = ranked.head(n_dec).index.tolist()
    shorts = ranked.tail(n_dec).index.tolist()
    w = pd.Series(0.0, index=s.index)
    if weight == "ew":
        w[longs] = 1.0 / len(longs)
        if kind == "ls":
            w[shorts] = -1.0 / len(shorts)
    else:
        mc = mcap.reindex(s.index).fillna(0.0)
        wl = mc[longs]
        ws = mc[shorts]
        if wl.sum() <= 0 or (kind == "ls" and ws.sum() <= 0):
            return None, 0, 0
        w[longs] = wl / wl.sum()
        if kind == "ls":
            w[shorts] = -ws / ws.sum()
    return w, len(longs), len(shorts) if kind == "ls" else 0


def compute_mode_returns(mode):
    """Monthly returns for one mode (gross; slippage applied in _stats
    via the mode kind). Formation at month-end f; holding month is
    f+1 (next month's returns). First CTO3/CRO3 formation needs 3
    full calendar months of daily data."""
    cfg = MODE_REGISTRY[mode]
    close, vol, me = _load()
    cto3, cto1, cro3 = _signals(close, vol, me)
    sig_map = {"cto3": cto3, "cto1": cto1, "cro3": cro3}
    sig = sig_map[cfg["signal"]]
    rets_m = me.pct_change(fill_method=None)
    months = list(me.index)
    n = len(months)
    out, idx = [], []
    for f in range(1, n - 1):
        t = months[f]
        pit = set(members_on("sp500", t.date()))
        px = me.iloc[f]
        mcap = _mcap_at(me, t) if cfg["weight"] == "vw" else None
        w, nl, ns = _decile_ls(sig.iloc[f], px, pit, mcap, cfg["weight"], cfg["kind"])
        if w is None:
            continue
        r = rets_m.iloc[f + 1]
        valid = r.notna() & (w != 0)
        if not valid.any():
            continue
        ret = float((w[valid] * r[valid]).sum())
        out.append(ret)
        idx.append(months[f + 1])
    return pd.Series(out, index=pd.DatetimeIndex(idx))


def _stats(rets, kind="ls"):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "mean_mo": np.nan,
            "tstat": np.nan,
            "mean_mo_net": np.nan,
            "cagr": np.nan,
            "cagr_net": np.nan,
            "sharpe": np.nan,
            "sharpe_net": np.nan,
            "maxdd": np.nan,
            "maxdd_net": np.nan,
        }
    cost = 2 * SLIPPAGE_ONE_WAY if kind == "ls" else SLIPPAGE_ONE_WAY
    rn = r - cost
    eq = (1 + r).cumprod()
    eqn = (1 + rn).cumprod()
    cagr = eq.iloc[-1] ** (12 / len(r)) - 1
    cagr_n = eqn.iloc[-1] ** (12 / len(rn)) - 1
    vol = r.std(ddof=1) * np.sqrt(12)
    vol_n = rn.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    sharpe_n = (rn.mean() * 12) / vol_n if vol_n > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    maxdd_n = (eqn / eqn.cummax() - 1).min()
    tstat = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if r.std() > 0 else np.nan
    return {
        "n": int(len(r)),
        "mean_mo": r.mean(),
        "tstat": tstat,
        "mean_mo_net": rn.mean(),
        "cagr": cagr,
        "cagr_net": cagr_n,
        "sharpe": sharpe,
        "sharpe_net": sharpe_n,
        "maxdd": maxdd,
        "maxdd_net": maxdd_n,
    }


def _worst_months(rets, k=3):
    """Worst (most negative) holding months with equity drawdown depth
    at that point — for DRAWDOWN ANATOMY."""
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return []
    eq = (1 + r).cumprod()
    dd = eq / eq.cummax() - 1
    worst = r.nsmallest(k)
    return [(str(d.date()), float(r[d]), float(dd[d])) for d in worst.index]


class Cto3Algo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="cto3_ls_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown cto3 mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return Cto3Algo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("Cto3Result", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return Cto3Algo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("CTO — Li, Yihan (2024), IRFA 95(PC), 103518 [S&P 500 PIT adaptation]")
    print("Paper (China A-shares 2000-2021, monthly LS decile excess returns):")
    print("  CTO3 EW +1.479%/mo, VW +1.319%/mo; CRO3 EW +1.111%/mo, VW +0.832%/mo.")
    print("  CTO1/CRO1 (1m) INEFFECTIVE in China (non-monotonic deciles).")
    print("Execution: formation at month-end f, hold month f+1 (month-end close")
    print("  to next month-end close, price returns). Net = gross - 0.20%/mo (LS)")
    print("  or - 0.10%/mo (long-only) for 0.1% one-way slippage on full re-sorts.")
    # unit check: distant-high / recent-low -> CTO > 0
    T = np.array([[0.05], [0.04], [0.03], [0.01], [-0.01], [-0.02]])
    c = _corr_with_elapsed(T)[0]
    print(
        f"Unit check (distant-high/recent-low turnover): CTO = {c:+.3f} (must be > 0) — {'PASS' if c > 0 else 'FAIL'}"
    )
    assert c > 0, "CTO sign convention wrong!"
    print("=" * 76)
    results = {}
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns, MODE_REGISTRY[mode]["kind"])
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        assert len(res.returns) > 0, f"{mode}: no returns!"
        results[mode] = st
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:4d}  mean {st['mean_mo'] * 100:+6.2f}%/mo "
            f"(t={st['tstat']:+.2f})  net {st['mean_mo_net'] * 100:+6.2f}%/mo  "
            f"CAGR {st['cagr'] * 100:6.2f}% (net {st['cagr_net'] * 100:6.2f}%)  "
            f"Sharpe {st['sharpe']:5.3f} (net {st['sharpe_net']:5.3f})  "
            f"MaxDD {st['maxdd'] * 100:6.2f}% (net {st['maxdd_net'] * 100:6.2f}%)"
        )
        for d, r, dd in _worst_months(res.returns):
            print(f"    worst month {d}: {r * 100:+6.2f}%  (DD at that point {dd * 100:6.2f}%)")
    print("\n--- Ours vs paper (monthly LS spread, gross) ---")
    paper = {"cto3_ls_ew": 1.479, "cto3_ls_vw": 1.319, "cto3_cro3_ew": 1.111}
    for m, p in paper.items():
        o = results[m]["mean_mo"] * 100
        print(f"  {m:16s} ours {o:+6.2f}%/mo  vs paper {p:+.2f}%/mo  ({o / p * 100:5.1f}% of paper)")
    print("\n--- Directional checks (paper) ---")
    print(
        f"  CTO3 > CRO3: {results['cto3_ls_ew']['mean_mo']:.4f} vs "
        f"{results['cto3_cro3_ew']['mean_mo']:.4f} -> "
        f"{'YES' if results['cto3_ls_ew']['mean_mo'] > results['cto3_cro3_ew']['mean_mo'] else 'NO'}"
    )
    print(
        f"  CTO3 (3m) > CTO1 (1m): {results['cto3_ls_ew']['mean_mo']:.4f} vs "
        f"{results['cto3_ls_ew_1m']['mean_mo']:.4f} -> "
        f"{'YES' if results['cto3_ls_ew']['mean_mo'] > results['cto3_ls_ew_1m']['mean_mo'] else 'NO'}"
    )
    print(
        f"  EW > VW (CTO3): {results['cto3_ls_ew']['mean_mo']:.4f} vs "
        f"{results['cto3_ls_vw']['mean_mo']:.4f} -> "
        f"{'YES' if results['cto3_ls_ew']['mean_mo'] > results['cto3_ls_vw']['mean_mo'] else 'NO'}"
    )
    print("\nDone.")


if __name__ == "__main__":
    main()
