#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHRONOLOGICAL RETURN ORDERING (CRO) — Mohrschladt (2021), J. Banking & Finance 125, 106064.

CRO is the correlation between a stock's historical returns and the TIME
ELAPSED since each return was realised. Low CRO = low distant returns and
high recent payoffs (an "accelerating" stock); high CRO = high distant
returns and low recent payoffs (a "decelerating" stock). High-CRO stocks
earn high future returns; low-CRO stocks earn low future returns — the
ordering of past returns predicts the cross-section, beyond what the
LEVEL of past returns (momentum / reversal) predicts.

  - CROM: daily returns over the past 1 month (~21 trading days).
  - CROA: monthly returns over the past 1 year (12 months).
  - Decile sort at month-end; long top decile / short bottom decile;
    hold 1 month; monthly rebalance.

SOURCE:
  - Paper: Hannes Mohrschladt (2021), "The ordering of historical
    returns and the cross-section of subsequent returns", Journal of
    Banking & Finance 125, 106064, DOI 10.1016/j.jbankfin.2021.106064.
    Full text paywalled (Elsevier/ScienceDirect) — NO PDF obtained;
    rule and headlines verified from the paper's abstract/record and
    the Evidence Investor summary of Cakici & Zaremba (2023), which
    restates the CRO definition and interpretation verbatim
    (https://www.evidenceinvestor.com/post/the-impact-of-recency-bias-on-equity-markets),
    plus the MRRO paper's summary (Pätäri et al. 2023, §2: "over
    1926-2018, the U.S. stocks with comparably high recent and low
    distant returns have experienced low subsequent returns and vice
    versa").
  - Replication status: LABELED RECONSTRUCTION from the published
    definition (not a replication of the CRSP result). The CRO
    definition is exact; the universe/window differ (see deviations).
  - What was implemented: CRO = Pearson correlation between the
    vector of past returns and the vector of elapsed times since each
    return was realised (elapsed time largest for the OLDEST return).
    CROM uses the ~21 daily returns of the calendar month just ended;
    CROA uses the 12 monthly returns ending at the formation
    month-end. Deciles on eligible stocks; long top / short bottom;
    1-month hold; equal weight and value weight (PIT market cap).
    A residualized CROM mode orthogonalizes CRO against the prior
    month's return each month (cross-sectional rank neutralization)
    as a portfolio-level analogue of the paper's "controlling for
    short-term reversal" result.
  - Deviations: (D1) Universe is S&P 500 point-in-time members
    (paper: CRSP, 1926-2018). (D2) Price returns, not total returns
    (the panel has no dividends). (D3) Window Feb 2016-Oct 2026
    (panel starts Jan 2015). (D4) VW weights use market cap = month-
    end close x latest PIT quarterly shares outstanding
    (fundamentals_pit_q.csv, acceptedDate <= formation date); the
    paper's VW uses CRSP market caps. (D5) No transaction costs
    (paper reports gross spreads). (D6) CROM requires >=15 valid
    daily returns in the formation month; CROA requires all 12
    monthly returns.
  - Validation (paper, CRSP 1926-2018, value-weighted decile
    spreads): CROM +0.81%/mo; CROA +0.96%/mo; after controlling for
    short-term reversal still +0.23%/mo (CROM) / +0.62%/mo (CROA).
  - INTERNATIONAL MODE FAMILY: Cakici & Zaremba (2023), "Salience
    theory and the cross-section of stock returns: International and
    further evidence" (JFE 146(2), 689-725; SSRN 3832358), test CRO
    in 49 countries (+0.91%/mo VW) — NOT built: a 49-country
    stock-level panel is infeasible here (only a country-ETF panel
    exists, which cannot replicate stock-level CRO sorts). Logged in
    REJECTED.md as data-gated.

ALGORITHM INTUITION:
  Two stocks can have the same past-month return but very different
  paths: one rose early and faded, the other fell early and surged
  late. Investors overweight recent experience (recency / salience)
  and extrapolate the recent leg: the recent winner looks like a
  winner and gets bid up (then disappoints), the recent loser looks
  like a loser and gets sold off (then recovers). CRO isolates the
  path: it is momentum's neglected twin — the SHAPE of past returns
  rather than their sum. The bet is that the market prices the recent
  leg too heavily, so the decelerating stock (high CRO) is
  underpriced relative to the accelerating one (low CRO).

WHEN IT WORKS:
  The paper's effect survives controls for short-term reversal,
  momentum, size, value, and illiquidity, and replicates
  internationally (49 countries) — it is not a US-only artefact.
  It is a pure cross-sectional signal, so it should work in both up
  and down markets as long as the cross-section disperses.

WHEN IT DOESN'T:
  CROM is a one-month daily-window signal: it is noisy (21
  observations per stock) and its edge is partly a reversal-control
  artefact — after controlling short-term reversal the CROM spread
  falls from 0.81% to 0.23%/mo. In calm, low-dispersion months the
  decile spread compresses toward zero. As a monthly-rebalanced
  long-short it carries high turnover (full monthly re-sort) and the
  short leg (recent winners) is exposed to momentum crashes.

PAPER-UNIQUE ITEMS:
  - CRO = corr(returns, elapsed time since realisation). Elapsed
    time is LARGEST for the oldest return: high CRO <=> distant
    returns high, recent returns low. (Sign convention unit-checked
    in main(): distant-high/recent-low series -> CRO > 0.)
  - CROM: daily returns, 1-month window. CROA: monthly returns,
    12-month window.
  - Portfolios: deciles; long top / short bottom; 1-month holding;
    value-weighted headline spreads (EW also reported in the paper's
    robustness tests).
  - Paper sample: CRSP 1926-2018. Universe screens in the paper:
    price filters and standard CRSP screens (exact screens not
    verifiable from the abstract; our eligibility is PIT membership
    + price >= $5 + complete window).

DRAWDOWN ANATOMY (this build — observed on S&P PIT Mar 2015-Oct 2026,
N=140 months CROM / 129 CROA; see main() output for figures):
  - Long-short decile spreads carry no market beta by construction,
    but the short leg is concentrated in recent winners: in sharp
    momentum-reversal months the short leg can gap up and the spread
    can lose several percent in a month. Observed MaxDDs: crom_vw
    -37.49%, crom_ew -36.10%, croa_vw -41.20%, croa_ew -31.38%;
    the residualized CROM mode is notably shallower (-18.77%),
    consistent with the paper's point that much of raw CROM's
    volatility is the short-term-reversal component.
  Lesson: judge CRO on its average monthly spread and its t-stat,
  not on CAGR alone — the paper's headline is a monthly spread, and
  on the short S&P sample no mode reaches t=2 (best: crom_vw
  +0.58%/mo, t=1.56, vs paper +0.81%).

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_cro.py`
    (per-mode mean monthly spread / CAGR / Sharpe / MaxDD).
  - Spec: docs/specs/cro.md.
  - Literature: docs/literature/mohrschladt_cro_2021/ (source.md;
    NO PDF — Elsevier paywall; rule verified from abstract/record
    + secondary summaries, see SOURCE).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (daily OHLCV
    2015-01-02–2026-10-09, 786 tickers) + PIT membership via
    data.investable_universe + PIT shares from
    data/fundamentals_pit_q.csv (VW modes only).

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

MIN_DAILY = 15  # min valid daily returns in the formation month (CROM)

MODE_REGISTRY = {
    "crom_ew": {"label": "CROM (daily 1m) decile LS, equal weight", "signal": "crom", "weight": "ew"},
    "crom_vw": {"label": "CROM (daily 1m) decile LS, value weight", "signal": "crom", "weight": "vw"},
    "crom_resid_ew": {"label": "CROM residualized vs prior-month return, EW", "signal": "crom_resid", "weight": "ew"},
    "croa_ew": {"label": "CROA (monthly 12m) decile LS, equal weight", "signal": "croa", "weight": "ew"},
    "croa_vw": {"label": "CROA (monthly 12m) decile LS, value weight", "signal": "croa", "weight": "vw"},
}

_CACHE = {}


def _load():
    if "panels" in _CACHE:
        return _CACHE["panels"]
    raw = pd.read_parquet(ensure_cache("sp500_ohlcv.parquet")).sort_index()
    cols = [str(c).replace(".", "-") for c in raw["Close"].columns]
    close = raw["Close"].copy()
    close.columns = cols
    me = close.resample("ME").last()
    me.index = me.index.normalize()
    _CACHE["panels"] = (close, me)
    return _CACHE["panels"]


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
    """R: (T, N) returns, rows oldest->newest. Elapsed time since
    realisation is largest for the oldest row: e = T-1, ..., 0.
    Returns per-column Pearson corr(R, e) with NaN-aware handling."""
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


def _signals(close, me):
    """CROM / CROA per month-end index i. CROM at i uses daily returns
    of the calendar month ending at i; CROA at i uses the 12 monthly
    returns ending at i (months i-11..i)."""
    rets_d = close.pct_change(fill_method=None)
    rets_m = me.pct_change(fill_method=None)
    tickers = list(me.columns)
    n = len(me)
    crom = pd.DataFrame(np.nan, index=me.index, columns=tickers)
    croa = pd.DataFrame(np.nan, index=me.index, columns=tickers)
    for i in range(1, n):
        # --- CROM: daily returns in calendar month i ---
        m_start = me.index[i].replace(day=1)
        m_end = me.index[i]
        sl = rets_d.loc[m_start:m_end]
        if len(sl) >= MIN_DAILY:
            R = sl.to_numpy(dtype=float)
            # require >= MIN_DAILY valid per stock (handled in corr fn
            # via the 70% rule; also drop stocks with too few obs)
            cnt = (~np.isnan(R)).sum(axis=0)
            vals = _corr_with_elapsed(R)
            vals = np.where(cnt >= MIN_DAILY, vals, np.nan)
            crom.iloc[i] = vals
        # --- CROA: 12 monthly returns ending at i ---
        if i >= 12:
            R = rets_m.iloc[i - 11 : i + 1].to_numpy(dtype=float)
            croa.iloc[i] = _corr_with_elapsed(R)
    return crom, croa, rets_m


def _decile_ls(sig_row, px_row, pit, mcap, weight):
    """Top-decile long / bottom-decile short weights (+/-1 legs).
    Returns (weights Series, n_long, n_short)."""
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
        w[shorts] = -1.0 / len(shorts)
    else:
        mc = mcap.reindex(s.index).fillna(0.0)
        wl = mc[longs]
        ws = mc[shorts]
        if wl.sum() <= 0 or ws.sum() <= 0:
            return None, 0, 0
        w[longs] = wl / wl.sum()
        w[shorts] = -ws / ws.sum()
    return w, len(longs), len(shorts)


def compute_mode_returns(mode):
    """Monthly long-short decile-spread returns for one mode.

    Formation at month-end f; holding month is f+1 (next month's
    returns). First CROM formation needs 1 full calendar month of
    daily data; first CROA formation needs 13 month-end closes.
    """
    cfg = MODE_REGISTRY[mode]
    close, me = _load()
    crom, croa, rets_m = _signals(close, me)
    months = list(me.index)
    n = len(months)
    out, idx = [], []
    for f in range(1, n - 1):
        t = months[f]
        pit = set(members_on("sp500", t.date()))
        px = me.iloc[f]
        if cfg["signal"] == "crom_resid":
            sig = crom.iloc[f].copy()
            # residualize CRO cross-sectionally vs prior-month return
            # (rank neutralization: regress CRO rank on return rank)
            r1 = rets_m.iloc[f]
            common = sig.dropna().index.intersection(r1.dropna().index)
            common = [c for c in common if c in pit]
            if len(common) < 20:
                continue
            rs = sig[common].rank()
            rr = r1[common].rank()
            xm = rr - rr.mean()
            beta = float((xm * (rs - rs.mean())).sum() / (xm**2).sum()) if (xm**2).sum() > 0 else 0.0
            sig = rs - beta * rr
            sig_row = sig
        elif cfg["signal"] == "crom":
            sig_row = crom.iloc[f]
        else:
            sig_row = croa.iloc[f]
        mcap = _mcap_at(me, t) if cfg["weight"] == "vw" else None
        w, nl, ns = _decile_ls(sig_row, px, pit, mcap, cfg["weight"])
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


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "mean_mo": np.nan, "tstat": np.nan, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (12 / len(r)) - 1
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    tstat = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if r.std() > 0 else np.nan
    return {"n": int(len(r)), "mean_mo": r.mean(), "tstat": tstat, "cagr": cagr, "sharpe": sharpe, "maxdd": maxdd}


class CroAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="crom_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown cro mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return CroAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("CroResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return CroAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("CRO — Mohrschladt (2021), JBF 125, 106064 [S&P 500 PIT adaptation]")
    print("Paper (CRSP 1926-2018, VW decile spreads): CROM +0.81%/mo, CROA +0.96%/mo;")
    print("  after controlling short-term reversal: +0.23%/mo (CROM) / +0.62%/mo (CROA).")
    # unit check: distant-high / recent-low -> CRO > 0
    R = np.array([[0.05], [0.04], [0.03], [0.01], [-0.01], [-0.02]])
    c = _corr_with_elapsed(R)[0]
    print(f"Unit check (distant-high/recent-low series): CRO = {c:+.3f} (must be > 0) — {'PASS' if c > 0 else 'FAIL'}")
    assert c > 0, "CRO sign convention wrong!"
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:4d}  mean spread {st['mean_mo'] * 100:+6.2f}%/mo "
            f"(t={st['tstat']:+.2f})  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
