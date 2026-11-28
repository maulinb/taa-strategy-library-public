#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LEFT-TAIL MOMENTUM — Atilgan, Bali, Demirtas & Gunaydin (2020), JFE 135(3), 725-753.

Left-tail risk is measured by value-at-risk (VaR) and expected
shortfall (ES) from daily returns. Stocks with HIGH left-tail risk
earn LOW future returns (the opposite of the risk/return trade-off):
investors underestimate the persistence of large losses, overprice
stocks that crashed recently, and are negatively surprised when the
losses drift into the future. Long low-tail-risk / short high-tail-risk
deciles; hold 1 month.

SOURCE:
  - Paper: Yigit Atilgan, Turan G. Bali, K. Ozgur Demirtas & A. Doruk
    Gunaydin (2020), "Left-tail momentum: Underreaction to bad news,
    costly arbitrage and equity returns", Journal of Financial
    Economics 135(3), 725-753, DOI 10.1016/j.jfineco.2019.07.006.
    Full text paywalled (Elsevier/ScienceDirect) — NO PDF obtained;
    rule and headline verified from the RePEc record and the Alpha
    Architect summary, which restates the VaR/ES definitions, the
    1962-2014 sample, and the headline abnormal return, plus the
    Korean follow-up's methods section (Eom, Eom & Park 2023, IRFA
    87, 102570 — via Emerald), which restates the paper's
    measurement verbatim: VaR at the end of month t is the 1st (5th)
    percentile of daily returns for the prior year (months t-11 to
    t), requiring at least 180 valid daily observations; ES is the
    average of the values at/below the VaR threshold; both are
    multiplied by -1 so higher values mean greater tail risk.
  - Replication status: LABELED RECONSTRUCTION from the published
    measurement (not a replication of the CRSP result).
  - What was implemented: at each month-end, VaR1/VaR5 and ES1/ES5
    from the trailing 12 months of daily returns (>=180 valid obs);
    decile sort on each measure; long the lowest-tail-risk decile /
    short the highest-tail-risk decile; 1-month hold; EW and VW
    (PIT market cap).
  - Deviations: (D1) Universe is S&P 500 point-in-time members
    (paper: CRSP 1962-2014). (D2) Price returns, not total returns.
    (D3) Window 2016-2026 (panel starts Jan 2015; first formation
    needs 12 months of daily data). (D4) VW uses PIT market cap.
    (D5) No transaction costs; the paper reports raw and
    risk-adjusted (alpha) spreads — our validation target is the
    raw abnormal return, since factor alphas are not computable
    here. (D6) TAIL-FATNESS CONDITIONING NOT IMPLEMENTED: the
    brief notes the anomaly "lives only in the low tail-fatness
    group" — the exact tail-fatness measure and its breakpoints
    could not be verified from the readable sources, so no
    conditioning mode is built rather than inventing one.
  - Validation (paper, CRSP 1962-2014): the abnormal return to the
    zero-cost portfolio (highest minus lowest tail-risk decile) is
    -0.94%/mo (t=-4.42) — i.e. long-low / short-high earns +0.94%/mo.
    The effect is driven by the underperformance of high-tail-risk
    stocks (decile-10 alpha significantly negative; decile-1 alpha
    insignificant) and holds out-of-sample in international markets.
  - KOREAN FOLLOW-UP: Eom, Eom & Park (2023), International Review
    of Financial Analysis 87, 102570 ("Retail investors and
    overpricing of left-tail risk: evidence from the Korean stock
    market") — NOT built as a separate mode family: no Korean stock
    panel exists in the repo. Logged in REJECTED.md as data-gated.

ALGORITHM INTUITION:
  A stock that just suffered a large daily loss is, in investors'
  minds, "due" a bounce — the disposition effect (holders refuse to
  realise the loss) and overconfidence in mean reversion keep its
  price too high. But left-tail risk is persistent: the same
  stocks keep producing large losses (bad news arrives in clusters,
  and the firms are often distressed, illiquid, or lottery-like).
  The market underreacts to the persistence, so the crash drifts
  forward. The bet is that yesterday's crashers are tomorrow's
  underperformers — a momentum of the left tail, not of the return.

WHEN IT WORKS:
  The paper finds the effect across the full 1962-2014 sample, after
  controlling for firm characteristics and risk factors, and in
  international markets. It is strongest where arbitrage is costly
  and institutional ownership is low — the stocks the market
  neglects. It is a pure cross-sectional signal, so it works in both
  up and down markets.

WHEN IT DOESN'T:
  The short leg (high-tail-risk stocks) is where the money is made
  (decile-10 alpha is the significant one), and those names are the
  hardest to borrow and the most gap-prone — in sharp relief
  rallies / short squeezes the short leg can gap up. The signal is
  persistent (tail risk is a slow-moving characteristic), so
  turnover is low but the edge accrues slowly; in calm, low-tail
  months the decile spread compresses.

PAPER-UNIQUE ITEMS:
  - Left-tail risk = VaR / ES from daily returns over the prior
    year (months t-11 to t), >=180 valid daily observations.
  - VaR1 / VaR5: 1st / 5th percentile of daily returns (x -1).
  - ES1 / ES5: average of daily returns at/below the VaR
    threshold (x -1).
  - Portfolios: deciles; long low-tail / short high-tail; 1-month
    hold. Headline: H-L abnormal return -0.94%/mo (t=-4.42).
  - Mechanism evidence: stronger where institutional ownership is
    low and arbitrage is costly; present in mutual funds too.
  - Sample: 1962-2014 (paper); international OOS confirmed.

DRAWDOWN ANATOMY (this build — observed on S&P PIT Jan 2016-Oct 2026,
N=129 months; see main() output for figures):
  - HONEST NEGATIVE: every mode loses, consistently across VaR1/VaR5,
    ES1/ES5, EW and VW (mean spreads -0.92% to -1.42%/mo, t=-1.46
    to -1.84; CAGRs -12.82% to -19.82%; MaxDDs -76.86% to -91.21%).
    The sign is REVERSED vs the paper: high-tail-risk stocks
    OUTPERFORMED low-tail-risk stocks in this large-cap window, so
    the short leg (recent crashers) is what loses. Plausible
    mechanism: the window contains the COVID crash and the 2022
    bear market — the names that crashed hardest then rebounded
    hardest (the short leg), while the low-tail long leg (steady
    defensives) lagged the recovery. The paper's effect lives in
    small caps and in 1962-2014; on S&P 500 large caps in
    2016-2026 the left-tail "risk premium" is positive, i.e.
    investors ARE compensated for tail risk here.
  Lesson: the paper's mechanism (underreaction to bad news in
    neglected, costly-to-arbitrage stocks) does not survive the
    large-cap, post-2015 universe — do not trade the low-tail
    screen as a long-only sleeve either, since the long leg is not
    the source of the paper's alpha and underperformed here too.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_lefttailmom.py`
    (per-mode mean monthly spread / CAGR / Sharpe / MaxDD).
  - Spec: docs/specs/lefttailmom.md.
  - Literature: docs/literature/atilgan_bali_demirtas_gunaydin_lefttailmom_2020/
    (source.md; NO PDF — Elsevier paywall; measurement verified
    from RePEc/Alpha Architect + Korean follow-up methods, see
    SOURCE).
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

LOOKBACK_DAYS = 252  # prior year of daily returns
MIN_OBS = 180  # paper: at least 180 valid daily observations

MODE_REGISTRY = {
    "var5_ew": {"label": "VaR5 (5% tail) long-low / short-high, EW", "signal": "var5", "weight": "ew"},
    "var5_vw": {"label": "VaR5 long-low / short-high, VW", "signal": "var5", "weight": "vw"},
    "es5_ew": {"label": "ES5 (5% tail) long-low / short-high, EW", "signal": "es5", "weight": "ew"},
    "es5_vw": {"label": "ES5 long-low / short-high, VW", "signal": "es5", "weight": "vw"},
    "var1_ew": {"label": "VaR1 (1% tail) long-low / short-high, EW", "signal": "var1", "weight": "ew"},
    "es1_ew": {"label": "ES1 (1% tail) long-low / short-high, EW", "signal": "es1", "weight": "ew"},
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


def _signals(close, me):
    """VaR/ES per month-end from the trailing 252 trading days."""
    rets_d = close.pct_change(fill_method=None)
    tickers = list(me.columns)
    n = len(me)
    out = {k: pd.DataFrame(np.nan, index=me.index, columns=tickers) for k in ("var5", "es5", "var1", "es1")}
    # month-end positions in the daily index
    me_pos = [close.index.get_indexer([d], method="pad")[0] for d in me.index]
    for i in range(n):
        p = me_pos[i]
        if p < LOOKBACK_DAYS:
            continue
        W = rets_d.iloc[p - LOOKBACK_DAYS + 1 : p + 1].to_numpy(dtype=float)
        cnt = (~np.isnan(W)).sum(axis=0)
        ok = cnt >= MIN_OBS
        if not ok.any():
            continue
        with np.errstate(invalid="ignore"):
            var5 = -np.nanpercentile(W, 5, axis=0)
            var1 = -np.nanpercentile(W, 1, axis=0)
            # ES: mean of returns at/below the VaR threshold
            thr5 = np.nanpercentile(W, 5, axis=0)
            thr1 = np.nanpercentile(W, 1, axis=0)
            es5 = np.array(
                [-np.nanmean(W[W[:, j] <= thr5[j], j]) if np.isfinite(thr5[j]) else np.nan for j in range(W.shape[1])]
            )
            es1 = np.array(
                [-np.nanmean(W[W[:, j] <= thr1[j], j]) if np.isfinite(thr1[j]) else np.nan for j in range(W.shape[1])]
            )
        for k, v in (("var5", var5), ("es5", es5), ("var1", var1), ("es1", es1)):
            v = np.where(ok, v, np.nan)
            out[k].iloc[i] = v
    return out, me.pct_change(fill_method=None)


def _decile_ls(sig_row, px_row, pit, mcap, weight):
    """Long LOW tail-risk decile / short HIGH tail-risk decile."""
    s = sig_row.dropna()
    s = s[[c for c in s.index if c in pit and not pd.isna(px_row[c]) and px_row[c] >= 5]]
    if len(s) < 20:
        return None
    ranked = s.sort_values(ascending=True)  # low tail risk first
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
            return None
        w[longs] = wl / wl.sum()
        w[shorts] = -ws / ws.sum()
    return w


def compute_mode_returns(mode):
    """Monthly long-low / short-high decile-spread returns.
    Formation at month-end f; holding month f+1."""
    cfg = MODE_REGISTRY[mode]
    close, me = _load()
    sigs, rets_m = _signals(close, me)
    sig = sigs[cfg["signal"]]
    months = list(me.index)
    n = len(months)
    out, idx = [], []
    for f in range(1, n - 1):
        t = months[f]
        pit = set(members_on("sp500", t.date()))
        px = me.iloc[f]
        mcap = _mcap_at(me, t) if cfg["weight"] == "vw" else None
        w = _decile_ls(sig.iloc[f], px, pit, mcap, cfg["weight"])
        if w is None:
            continue
        r = rets_m.iloc[f + 1]
        valid = r.notna() & (w != 0)
        if not valid.any():
            continue
        out.append(float((w[valid] * r[valid]).sum()))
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


class LefttailmomAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="var5_ew", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown lefttailmom mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return LefttailmomAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("LefttailmomResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return LefttailmomAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("LEFT-TAIL MOMENTUM — Atilgan, Bali, Demirtas & Gunaydin (2020), JFE 135(3)")
    print("Paper (CRSP 1962-2014): H-L abnormal return -0.94%/mo (t=-4.42), i.e.")
    print("  long-low / short-high earns +0.94%/mo.")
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
