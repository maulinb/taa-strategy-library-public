#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MONTHLY-RETURN RANK-ORDER MOMENTUM (MRRO) — Pätäri, Ahmed, Luukka & Yeomans (2023).

Top-decile long-only portfolios formed on the monotonicity of a stock's
monthly returns over the past 11 months (most recent month skipped):
MRRO is the Spearman rank correlation between ordinal time and the
rank-order of monthly returns. Stocks whose monthly returns rise most
monotonically win; the paper's headline is that MRRO is particularly
useful at ANNUAL holding periods, where conventional return-momentum
indicators lose prediction power — and that annually-updated,
cost-mitigated MRRO is the only stand-alone top-quantile portfolio that
significantly outperforms the equal-weighted benchmark post-cost.

SOURCE:
  - Paper: Pätäri, Ahmed, Luukka & Yeomans (2023), "Can monthly-return
    rank order reveal a hidden dimension of momentum? The post-cost
    evidence from the U.S. stock markets", North American Journal of
    Economics and Finance 65, 101884, DOI 10.1016/j.najef.2023.101884.
    Upload: ~/workspace/user/files/mainext.pdf (28 pages, 1,168,649
    bytes, verified complete 2026-10-24). The PDF ends with a corrigendum
    (NAJEF 68 (2023) 101985) correcting only the acknowledgements (adds
    Tuomas Lankinen) — no results change.
  - Replication status: LABELED ADAPTATION (not a replication of the
    CRSP result). The rule is implemented exactly as specified, but on a
    different universe and window (see deviations); the paper's
    1963-2018 CRSP numbers are validation targets for ORDERING and
    mechanism, not for level.
  - What was implemented: §3.3 MRRO (T = [11..1], R = [r_{t-12}..r_{t-2}],
    B = rank scores with highest return = 1, Spearman(T, B)); decile
    sorts, top-decile long-only, equal weight; holding periods 1/6/12
    months (reformation frequency = holding length, as in the paper's
    "monthly-/semiannually-/annually-updated" portfolios); Novy-Marx &
    Velikov cost mitigation (hold entrants until they fall below the
    top-30% threshold); 11M-1M controls; equal-weighted benchmark of all
    investable stocks.
  - Deviations: (D1) Universe is S&P 500 point-in-time members (paper:
    broad CRSP NYSE/AMEX/Nasdaq ordinary common, share codes 10/11).
    S&P membership is STRICTER than the paper's non-microcap screen, so
    the NYSE bottom-quintile market-cap screen CANNOT be replicated
    (the panel carries no shares outstanding / market caps) — the
    screen is replaced by S&P membership itself, labeled here. (D2) Price
    returns, not total returns (the panel has no dividends); the paper
    uses total returns. (D3) Window 2016-2026 (panel starts Jan 2015)
    vs paper Jul 1963-Jun 2018 (660 months). (D4) Cost model is a
    labeled simplification of Appendix A: Abdi-Ranaldo half-spread from
    the prior month's daily high/low/close (negative inside-sqrt
    clipped at 0), + 0.12% modern one-way commission, + flat 10 bps
    price impact (paper: 0-20 bps by NYSE cap percentile, 10 bps
    average large-vs-small difference) — the paper's time-varying
    commission schedule (0.90% -> 0.12%) and cap-percentile impact are
    not replicable on this panel. (D5) Cost drag = one-way turnover x
    trade-weighted average one-way cost, charged against the first
    holding month after each reformation (the paper charges
    stock-specific costs with weight drift per Liu & Strong 2008; drift
    between reformations is modeled here, per-ticker cost timing is
    simplified). (D6) 6M-1M is NOT built (controls are 11M-1M only);
    the paper's §3.1 text for 6M-1M was not fully legible in extraction
    while the 11-month definition is explicit. (D7) Mitigated
    portfolios: the hold rule is evaluated at each reformation date
    (holdings = old holdings still in top 30% + new top-decile
    entrants); the paper's text does not fully specify the
    mitigated x holding-length interaction, so this reading is labeled.
    (D8) Statistics use the standard convention (mean x 12, vol x
    sqrt(12)); the paper uses geometric averages and Israelsen (2005)
    refined Sharpe ratios (identical to standard Sharpe when the mean
    is positive).
  - Validation (2026-10-24, S&P 500 PIT, Feb 2016-Oct 2026): see WHERE
    TO FIND RESULTS. Paper Table 3 post-cost top-quantile targets:
    monthly cost-mitigated MRRO 6.52%/SR 0.091/turnover 22.00% vs pure
    -1.02%/-0.010/54.44% vs benchmark 11.86%/0.377; semiannual mitigated
    11.29%/0.339/61.52% vs pure 9.43%/0.251 vs benchmark 11.60%/0.361;
    annual mitigated 14.15%/SR 0.493 (Ledoit-Wolf p=0.6% vs benchmark)/
    IR 0.449/turnover 50.36% vs pure 13.64%/0.480 (p=3.7%) vs benchmark
    11.76%/0.366. Paper Table 2 gross: monthly MRRO D10 9.99%,
    semiannual 12.80%, annual 15.15% (highest annual top-decile gross
    by a wide margin); spreads +1.33% semiannual, +4.38% annual.

ALGORITHM INTUITION:
  Cumulative past return confounds two things: HOW MUCH a stock rose
  and HOW it rose. MRRO isolates the HOW: a stock that rose a little
  every month (monotonically) is a steadier continuation bet than a
  stock that jumped once and stalled, even if their cumulative returns
  match. Because MRRO uses only rank order, it is immune to return
  magnitude outliers — one huge month cannot dominate the signal the
  way it dominates cumulative momentum. The bet is that steady,
  monotonic rises reflect gradual information diffusion (the same
  Hong-Stein mechanism behind momentum), while jumpy rises reflect
  news already fully priced. The annual-holding edge follows: monotonic
  trends persist longer than raw past-return ranks, which decay as the
  formation window ages.

WHEN IT WORKS:
  Trending regimes where winners keep grinding (the paper's annual
  result): monotonic risers continue rising for up to a year after
  formation, while conventional momentum's signal has decayed. Low-
  turnover environments: the cost-mitigation rule matters most when
  spreads are wide, because pure monthly MRRO turnover (54%) destroys
  the gross edge post-cost (pure monthly -1.02% vs mitigated +6.52%).

WHEN IT DOESN'T:
  Monthly holding periods: the paper's own result — monthly MRRO is
  hurt by same-calendar-month seasonality (the t-12 effect; only 320 of
  660 long-short months positive) and by turnover; monthly mitigated
  MRRO (6.52%) trails the benchmark (11.86%) badly. Sharp reversals:
  monotonic risers are still long-only equity exposure, so a market
  crash hits the top decile like any other long book (the paper's
  long-only legs carry full market beta; only the long-short spread
  would be hedged, and it is not built here).

PAPER-UNIQUE ITEMS:
  - MRRO = Spearman(T, B) with T = [11, 10, ..., 1] (oldest -> newest)
    and B = rank scores of R = [r_{t-12}, ..., r_{t-2}] with the HIGHEST
    monthly return scored 1 (lowest scored 11). Check: monotonically
    rising returns (oldest lowest, newest highest) give B = [11..1] =
    T, correlation +1. Range [-1, +1].
  - Lookback: 11 monthly returns, most recent month skipped (same skip
    as 11M-1M). Formation at month-end i uses monthly returns for
    months i-11..i-1 (11 values).
  - Controls: 11M-1M = cumulative return over the same 11 months
    (C_{i-1}/C_{i-12} - 1).
  - Universe (paper): CRSP ordinary common (share codes 10/11), price
    >= $5 at formation, market cap above the NYSE bottom-quintile
    breakpoint (non-microcap), complete return history required,
    delisting returns per Beaver/McNichols/Price (2007).
  - Portfolios: deciles; top-decile long-only; equal weight (1/N within
    quantile); holding periods 1/6/12 months; benchmark = equal-weighted
    portfolio of all investable stocks.
  - Cost mitigation (Novy-Marx & Velikov): hold top-decile entrants
    until they fall below the top-30% threshold.
  - Costs (Appendix A): one-way = Abdi-Ranaldo (2017) effective
    half-spread from daily high/low/close, half-spread =
    sqrt(E[(c_t - eta_t)(c_t - eta_{t+1})]), plus commissions (Jones
    2002 / Goldstein et al. 2009 / Di Maggio et al. 2022; one-way range
    0.90% -> 0.12%), plus price impact 0-20 bps by NYSE cap percentile
    (top-decile cap 2 bps, bottom-decile 18 bps).
  - Paper's own explanation for monthly weakness: same-calendar-month
    seasonality (t-12 effect), attenuating at longer holding periods.

DRAWDOWN ANATOMY (this build — observed on S&P PIT 2016-2026; see
main() output for figures):
  - Long-only MRRO legs carry full market beta: expect drawdowns to
    mirror the market (COVID crash, 2022 bear) — the paper's crash
    protection, if any, lives in the long-short spread, which this
    build does not implement (long-only per the paper's Table 3
    top-quantile focus). [mechanism noted; figures in output]
  Lesson: MRRO is a stock-selection signal inside a long equity book,
  not a hedge — judge it against the EW benchmark (its paper
  benchmark), not against cash.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_mrro.py`
    (CAGR/Sharpe/MaxDD per mode + mean one-way turnover per reformation).
  - Spec: docs/specs/mrro.md.
  - Literature: docs/literature/patari_mrro_2023/ (paper PDF + source.md).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (builder
    pull_ohlcv.py; daily OHLCV 2015-01-02–2026-10-09, 786 tickers) +
    PIT membership via data.investable_universe.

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

COMMISSION = 0.0012  # modern one-way commission (paper: 0.90% -> 0.12%)
IMPACT = 0.0010  # flat 10 bps price-impact midpoint (paper: 0-20 bps)

MODE_REGISTRY = {
    "mrro_pure_1m": {"label": "MRRO top decile, pure, 1m holding", "signal": "mrro", "mitigated": False, "k": 1},
    "mrro_mitigated_1m": {
        "label": "MRRO top decile, cost-mitigated, 1m holding",
        "signal": "mrro",
        "mitigated": True,
        "k": 1,
    },
    "mrro_pure_6m": {"label": "MRRO top decile, pure, 6m holding", "signal": "mrro", "mitigated": False, "k": 6},
    "mrro_mitigated_6m": {
        "label": "MRRO top decile, cost-mitigated, 6m holding",
        "signal": "mrro",
        "mitigated": True,
        "k": 6,
    },
    "mrro_pure_12m": {"label": "MRRO top decile, pure, 12m holding", "signal": "mrro", "mitigated": False, "k": 12},
    "mrro_mitigated_12m": {
        "label": "MRRO top decile, cost-mitigated, 12m holding",
        "signal": "mrro",
        "mitigated": True,
        "k": 12,
    },
    "mom11_1m": {"label": "11M-1M top decile control, 1m holding", "signal": "mom11", "mitigated": False, "k": 1},
    "mom11_6m": {"label": "11M-1M top decile control, 6m holding", "signal": "mom11", "mitigated": False, "k": 6},
    "mom11_12m": {"label": "11M-1M top decile control, 12m holding", "signal": "mom11", "mitigated": False, "k": 12},
    "ew_benchmark": {
        "label": "EW benchmark, all investable stocks, monthly",
        "signal": "benchmark",
        "mitigated": False,
        "k": 1,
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
    high = raw["High"].copy()
    high.columns = cols
    low = raw["Low"].copy()
    low.columns = cols
    me = close.resample("ME").last()
    me.index = me.index.normalize()
    _CACHE["panels"] = (close, high, low, me)
    return _CACHE["panels"]


def _signals(me):
    """MRRO / 11M-1M per month-end index i (formation month-end).

    Formation at month-end i uses monthly returns for months i-11..i-1
    (11 values, most recent month i skipped). Monthly return for month j
    is C_j / C_{j-1} - 1 from month-end closes.
    """
    rets = me.pct_change(fill_method=None)
    tickers = list(me.columns)
    mrro = pd.DataFrame(np.nan, index=me.index, columns=tickers)
    mom11 = pd.DataFrame(np.nan, index=me.index, columns=tickers)
    T = np.arange(11, 0, -1, dtype=float)  # [11..1], oldest -> newest
    T_c = T - T.mean()
    T_ss = float(np.sum(T_c**2))
    for i in range(12, len(me)):
        window = rets.iloc[i - 11 : i].to_numpy()  # (11, n): months i-11..i-1
        ok = ~np.isnan(window).any(axis=0)
        if not ok.any():
            continue
        W = window[:, ok]
        order = np.argsort(-W, axis=0)  # highest return first
        B = np.empty_like(W)
        ranks = np.arange(1, 12, dtype=float)[:, None]
        np.put_along_axis(B, order, np.broadcast_to(ranks, W.shape), axis=0)
        B_c = B - B.mean(axis=0, keepdims=True)
        corr = (B_c * T_c[:, None]).sum(axis=0) / np.sqrt((B_c**2).sum(axis=0) * T_ss)
        row = np.full(len(tickers), np.nan)
        row[np.flatnonzero(ok)] = corr
        mrro.iloc[i] = row
        mom11.iloc[i] = me.iloc[i - 1].to_numpy() / me.iloc[i - 12].to_numpy() - 1
    return mrro, mom11


def _ar_half_spread(close_d, high_d, low_d, tickers, end_date):
    """Abdi-Ranaldo half-spread over the calendar month preceding end_date.
    c = log close, eta = mean(log high, log low); spread =
    sqrt(mean((c_t - eta_t)(c_t - eta_{t+1}))), clipped at 0."""
    month_start = end_date.replace(day=1) - pd.DateOffset(months=1)
    sl = slice(month_start, end_date - pd.Timedelta(days=1))
    c = np.log(close_d.loc[sl, tickers].replace(0, np.nan))
    eta = (np.log(high_d.loc[sl, tickers].replace(0, np.nan)) + np.log(low_d.loc[sl, tickers].replace(0, np.nan))) / 2
    d = c - eta
    prod = (d * d.shift(-1)).mean(axis=0)
    return np.sqrt(prod.clip(lower=0)).fillna(0.0)


def _holdings_at(sig_row, px_row, pit, top30_holdings, mitigated):
    """Top-decile holdings at one reformation (mitigated: keep old holdings
    still in the top 30%, plus new top-decile entrants)."""
    srow = sig_row.dropna()
    srow = srow[[c for c in srow.index if c in pit and not pd.isna(px_row[c]) and px_row[c] >= 5]]
    if len(srow) < 20:
        return set(), srow
    ranked = srow.sort_values(ascending=False)
    n_top = max(1, len(ranked) // 10)
    top = set(ranked.head(n_top).index)
    if mitigated:
        n30 = max(1, int(round(len(ranked) * 0.30)))
        top30 = set(ranked.head(n30).index)
        return (top30_holdings & top30) | top, ranked
    return top, ranked


def compute_mode_returns(mode):
    """Monthly NET returns for one MODE_REGISTRY mode.

    Timeline: first formation at month-end index 12; first holding month
    is index 13. Weights set at a reformation month-end apply from the
    next month; between reformations weights drift with prices. Each
    reformation's one-way cost is charged against the first holding
    month that follows it. The final partial holding month (Oct 2026,
    incomplete daily data) is included only through the last full
    month-end close available in the panel.
    """
    cfg = MODE_REGISTRY[mode]
    close_d, high_d, low_d, me = _load()
    mrro, mom11 = _signals(me)
    sig = {"mrro": mrro, "mom11": mom11}.get(cfg["signal"])
    rets_m = me.pct_change(fill_method=None)
    months = list(me.index)
    k = cfg["k"]
    n = len(months)

    if cfg["signal"] == "benchmark":
        # Monthly-rebalanced EW over eligible stocks.
        out, idx = [], []
        for h in range(13, n):
            f = h - 1  # weights set at previous month-end
            pit = set(members_on("sp500", months[f].date()))
            px = me.iloc[f]
            elig = [c for c in me.columns if c in pit and not pd.isna(px[c]) and px[c] >= 5]
            r = rets_m.iloc[h]
            valid = [c for c in elig if not pd.isna(r[c])]
            if not valid:
                continue
            out.append(float(r[valid].mean()))
            idx.append(months[h])
        res = pd.Series(out, index=pd.DatetimeIndex(idx))
        res.attrs["mean_turnover"] = np.nan
        return res

    # --- selection modes -------------------------------------------------
    out, idx, turnovers = [], [], []
    holdings = set()
    w = pd.Series(0.0, index=me.columns)
    pending_cost = 0.0

    def reform(f):
        """Set holdings/weights at formation month-end index f; returns
        the one-way cost to charge against the next holding month."""
        nonlocal holdings, w
        t = months[f]
        pit = set(members_on("sp500", t.date()))
        new_hold, _ = _holdings_at(sig.iloc[f], me.iloc[f], pit, holdings, cfg["mitigated"])
        if not new_hold:
            return 0.0
        w_new = pd.Series(0.0, index=me.columns)
        w_new[list(new_hold)] = 1.0 / len(new_hold)
        traded = [c for c in set(w.index) if abs(w_new.get(c, 0.0) - w.get(c, 0.0)) > 1e-12]
        oneway = 0.5 * sum(abs(w_new.get(c, 0.0) - w.get(c, 0.0)) for c in traded)
        initial = w.abs().sum() == 0
        if not initial:
            turnovers.append(oneway)
        cost = 0.0
        if traded and (oneway > 0 or initial):
            spreads = _ar_half_spread(close_d, high_d, low_d, traded, t)
            wgt = np.array([abs(w_new.get(c, 0.0) - w.get(c, 0.0)) for c in traded])
            avg_cost = float((wgt * (spreads.values + COMMISSION + IMPACT)).sum() / wgt.sum())
            # Initial purchase buys the whole portfolio (oneway 1.0);
            # later reformations pay on the replaced fraction only.
            cost = (1.0 if initial else oneway) * avg_cost
        holdings = new_hold
        w = w_new.copy()
        return cost

    pending_cost = reform(12)  # initial formation; cost vs first holding month
    for h in range(13, n):
        r = rets_m.iloc[h]
        valid = r.notna() & (w != 0)
        if valid.any():
            wv = w[valid] / w[valid].sum()
            gross = float((wv * r[valid]).sum())
        else:
            gross = 0.0
        out.append(gross - pending_cost)
        idx.append(months[h])
        pending_cost = 0.0
        # Drift weights into next month.
        w = w * (1 + r.fillna(0.0))
        s = w.sum()
        if s != 0:
            w = w / s
        # Reformation at this month-end?
        if (h - 12) % k == 0:
            pending_cost = reform(h)
    res = pd.Series(out, index=pd.DatetimeIndex(idx))
    res.attrs["mean_turnover"] = float(np.mean(turnovers)) if turnovers else np.nan
    return res


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (12 / len(r)) - 1
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    return {"n": int(len(r)), "cagr": cagr, "sharpe": sharpe, "maxdd": maxdd}


class MrroAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it).

    Monthly stock-selection portfolios are returned as monthly returns +
    equity rather than forced through AlgoResult's daily weight engine.
    """

    SELF_LOADING = True

    def __init__(self, mode="mrro_mitigated_12m", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown mrro mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return MrroAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("MrroResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        out.mean_turnover = rets.attrs.get("mean_turnover", np.nan)
        return out


def run_mode(mode):
    return MrroAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("MRRO — Patari, Ahmed, Luukka & Yeomans (2023) [S&P 500 PIT adaptation]")
    print("Paper Table 3 post-cost targets: monthly mitigated 6.52%/0.091 vs bench 11.86%/0.377;")
    print("  semiannual mitigated 11.29%/0.339 vs bench 11.60%/0.361; annual mitigated 14.15%/0.493")
    print("  (p=0.6% vs bench) vs bench 11.76%/0.366. Levels NOT comparable (CRSP 1963-2018 vs")
    print("  S&P PIT 2016-2026); ordering + annual-mitigation edge is the check.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        to = res.mean_turnover
        to_s = f"  mean 1-way turnover/reform {to * 100:5.2f}%" if to == to else ""
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:4d}  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%{to_s}"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
