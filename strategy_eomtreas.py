#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
END-OF-MONTH TREASURY RETURNS — Hartley & Schwarz (2019).

Long Treasury securities for just the last few days of each calendar
month, flat the rest of the month. The paper (zero-coupon curve fitted
to off-the-run Treasuries, 1990-2018, plus on-the-run / futures
robustness) finds average excess returns positive and highly
significant in the last few days of the month and ~zero at other
times; the self-financed long-Treasury EOM strategy earns an
annualised Sharpe ratio of around 1 after transaction costs. Excess
returns increase with maturity; the best risk-reward is at the 2-
and 5-year points, and the optimal holding window is the final 2-3
trading days. This build implements the trade with liquid Treasury
ETFs: IEF (7-10Y, ~10y note), TLT (20+Y, ~30y), SHY (1-3Y, ~2y).

Published (paper text, 1990-2018 — the paper's Tables 1/3/7/8 are
image tables in the PDF; the figures below are the numbers the
paper states in prose):
  - 10-year note, last 3 trading days: average excess return
    +0.25% per month (~3pp annualised). Excess returns largest and
    most significant over the last 3-5 days; the final day alone is
    positive for every calendar month at all maturities.
  - 30-year, last 2 trading days (on-the-run): 4.5% annualised
    excess return. Longest-maturity futures held only over the last
    few days: annualised excess returns can exceed 3pp.
  - Sharpe ratios ~1 across maturities for the EOM strategies
    (Table 3); best risk-reward at 2- and 5-year maturities.
  - Win rate: excess returns positive 55-70% of the time across
    maturities and windows.
  - Stability: positive in every 5-year subperiod 1990-2018;
    Bai-Perron sup-F test finds no structural break (p > 0.25).
  - Costs: off-the-run bid-ask 2-3bp vs ~25bp/month at the 10y —
    costs "barely make a dent" at long maturities.

SOURCE:
  - Paper: Hartley, J. & Schwarz, K. (2019), "Predictable
    End-of-Month Treasury Returns", SSRN 3440417, Nov 22, 2019.
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3440417
    (PDF saved at docs/literature/hartley_schwarz_eom_treasury_2019.pdf;
    read in full 2026-10-27.)
  - Cited by: Quantpedia (Dujava, Oct 2025), "The End-Of-Month
    Effect in Value-Growth and Real-Estate-Equity Spreads"
    (sandbox_strategy_eomspread.py) — this build is the backward
    snowball from that article's literature section.
  - Replication status: LABELED RECONSTRUCTION (ETF proxy of a
    cash-Treasury rule). The paper trades zero-coupon / on-the-run
    Treasury securities financed at the GC repo rate; we trade
    Treasury ETFs financed at BIL (T-bill ETF) as the repo proxy.
    The paper's table values are image-only in the PDF, so
    validation is against the prose figures above (avg monthly
    excess, annualised excess, Sharpe ~1, win rate) — not a
    cell-by-cell table match.
  - What was implemented: long one Treasury ETF over the last k
    trading days of each calendar month (k = 2 / 3 / 5), entered at
    the close of the (k+1)-th-to-last trading day, exited at the
    close of the last trading day. Daily strategy return =
    r_ETF - r_BIL on held days (self-financed excess return, BIL
    as the GC-repo proxy), 0 on flat days. Sample starts at the
    first date both the ETF and BIL have closes (BIL binds:
    2007-05-30; ETFs from 2002-07-30).
  - Deviations: (D1) ETF total returns (incl. coupons, fund fees,
    ETF premium/discount noise) vs the paper's fitted zero-coupon
    curve / on-the-run prices; ETF duration differs from the
    paper's exact maturities (IEF duration ~7.5y vs the paper's
    10y zero-coupon; TLT duration ~16y vs 30y zero-coupon).
    (D2) Financing at BIL (T-bill yield) vs the paper's GC repo
    rate; the spread between the two is small but nonzero, and
    BIL only exists from May 2007, so the paper window 1990-2018
    is covered only from 2007. (D3) Sample runs through the panel
    end (2026-10-26) while the paper ends Dec 2018; validation
    stats are reported for the paper window (2007-05-30 ->
    2018-12-31) separately from the full window. (D4) NO
    transaction costs — the paper models 2-3bp off-the-run spreads
    and finds them negligible at long maturities; ETF spreads are
    ~1bp for IEF/TLT, so the same conclusion holds a fortiori.
    (D5) A held day on which either leg lacks a close contributes
    0 that day (rare: liquid ETFs with near-complete panels).
  - Validation (2026-10-27, Yahoo adjusted closes, paper window
    2007-05-30 -> 2018-12-31; ours vs published prose figures):
      eom_ief3 (headline, 10y proxy, last 3d):
        avg monthly excess +0.238% (paper 10y: +0.25%/mo — within
        0.012pp); annualised mean excess +2.86% (paper ~3pp);
        monthly Sharpe 1.20 (paper Table 3: ~1); win rate 66.4%
        (paper: 55-70%); daily-series Sharpe 1.18, MaxDD -6.00%.
      eom_tlt2 (30y proxy, last 2d):
        annualised mean excess +4.25% (paper 30y 2-day: 4.5%);
        monthly Sharpe 1.01; win rate 61.4%.
      eom_tlt3 (30y proxy, last 3d):
        avg monthly excess +0.458%; monthly Sharpe 1.11;
        win rate 66.4%; MaxDD -12.01%.
      eom_ief5 (last 5d): avg monthly excess +0.288%; monthly
        Sharpe 1.32; win rate 69.3%.
      eom_shy3 (2y proxy, last 3d):
        avg monthly excess +0.065% (paper: 2y excesses small but
        positive); monthly Sharpe 1.65 — the best Sharpe in the
        build, matching the paper's "best risk-reward at the short
        end"; win rate 74.3% (just above the paper's 55-70% band);
        MaxDD -0.44% on the paper window.
    Verdict: VERIFIED (labelled reconstruction, prose-figure
    validation). The headline mode matches the paper's own figures
    almost exactly — mean monthly excess 0.238% vs 0.25%, Sharpe
    ~1.2 vs ~1, win rate inside the 55-70% band — and the TLT
    2-day mode lands within 0.25pp/year of the paper's 4.5%.
    Caveats: validation is against the paper's PROSE figures,
    not table cells (Tables 1/3/7/8 are image-only in the PDF);
    the ETF sample starts 2007, not 1990. Full window
    (to 2026-10-26): eom_ief3 monthly Sharpe 1.13, win 64.1% —
    the edge persists out of sample.

ALGORITHM INTUITION:
  The anomaly is a flow artefact, not a risk premium: insurers and
  index funds buy Treasuries into month-end (benchmark-index
  rebalancing on the final trading day; balance-sheet window
  dressing), pushing prices up in the last few days; the premium is
  earned on the final day itself for every calendar month. Because
  the buying is mechanical (index adds/drops, reporting snapshots),
  it repeats every month and is concentrated in the securities being
  added to indices. The trade is a pure calendar long: hold duration
  for 2-3 days a month, flat the other ~88% of the time, so its
  return is a sequence of small, mostly independent monthly bets
  with no equity beta.

WHEN IT WORKS:
  Month-ends and especially the final trading day, when index
  rebalancing and window-dressing flows peak — the paper finds the
  final day alone positive for every calendar month at all
  maturities. Longer maturities (10y/30y) earn the largest excess
  returns per month; the 2-5y points earn the best Sharpe (less
  duration risk per unit of premium). Flight-to-safety months, when
  Treasury demand is already elevated, amplify the month-end richening.

WHEN IT DOESN'T:
  Months where month-end flows reverse or duration sells off into
  the close (e.g. hawkish FOMC meetings landing on month-end, or
  Treasury auctions clustered at month-end — the paper shows
  auctions depress returns before the auction date, a distinct
  effect). Any regime in which index-driven month-end buying
  attenuates (the paper notes regulators have paid more attention
  to month-end balance-sheet snapshots since 2015-2018, and
  estimates in 2015-2018 are smaller, though still significant).
  Short-maturity legs (SHY) earn so little per month that costs
  and ETF noise dominate.

PAPER-UNIQUE ITEMS:
  - Universe: Treasury coupon securities by maturity (2/5/10/30y);
    ETF proxies IEF (~10y), TLT (~30y), SHY (~2y).
  - Window: last t trading days of the month, t = 2-3 optimal for
    Sharpe, 3-5 for excess-return magnitude; entry at the close of
    the (t+1)-th-to-last trading day, exit at the last close.
  - Financing: GC repo rate (paper) / BIL (this build); excess
    return = Treasury return minus financing rate.
  - Sample: 1990-2018 (paper); 2007-05-30 -> (this build, BIL-bound).
  - The entire term premium is earned at month-end: average excess
    returns over all other days are ~zero (paper Table 1, lower panel).
  - Quarter-ends do NOT drive it: quarter-end specification weakens
    significance for 5y/10y — the effect is a monthly, not quarterly,
    phenomenon (contrast with the IYR-SPY spread, which IS
    quarter-end-concentrated).

DRAWDOWN ANATOMY (this build — observed; full window 2007-05-30 ->
2026-10-26 unless noted):
  - Worst (headline eom_ief3, OBSERVED): MaxDD -6.00%, peak
    2008-12-29 -> trough 2009-05-27, recovered 2010-06-29 (18
    months). Grinding bear, not a crash: the 2008 flight-to-quality
    rally peaked at year-end, then yields rose through H1 2009
    (fiscal-stimulus supply, reflation) and month-end windows
    printed a sequence of small losses; worst single month Jan
    2009, -2.03%. Lesson: the edge is a flow premium ON TOP of
    duration — a duration bear market bleeds it slowly, and no
    single month can lose much (worst month -2%).
  - Worst (eom_tlt3, OBSERVED): MaxDD -12.01%, peak 2008-12-30 ->
    trough 2009-05-27, recovered 2010-02-25. Same episode, twice
    the depth — long duration is the amplifier; worst single month
    Jan 2009, -5.16% (best month Nov 2008, +4.55%).
  - Shallowest (eom_shy3, OBSERVED): MaxDD -0.67%, peak
    2022-09-28 -> trough 2023-07-27, recovered 2023-11-29 — the
    2022-23 hiking cycle is the SHY mode's only real drawdown
    (worst month Apr 2022, -0.31%). The 2y leg barely notices
    rate shocks, which is why its Sharpe is the highest.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row proposed to the
    promotion coordinator 2026-10-31; the shared CSV itself is
    coordinator-owned and is not edited by this promotion).
  - Full-library run context: Oct 31, 2026 post-split full-library
    run (data_as_of 2026-10-30, data/final_summary_report.csv;
    RUN COMPLETENESS 1683 ran / 0 omitted / 25 quarantined).
    eomtreas was still sandbox-only during that run, so its modes
    have no row in that CSV yet; they enter the next full-library
    run after promotion. This strategy's numbers below come from
    its standalone validation (2026-10-27, full window to
    2026-10-26), not from that run.
  - Strategy-specific: run
    `python3 strategy_eomtreas.py`
    (per-mode CAGR / ann. mean / vol / Sharpe / MaxDD / Calmar on
    the daily excess series, plus monthly excess stats — mean
    monthly excess, annualised mean, monthly Sharpe, win rate —
    for the paper window 2007-05-30 -> 2018-12-31 and the full
    window, plus a gross (non-excess) sensitivity for the headline
    mode).
  - Spec: docs/specs/eomtreas.md.
  - Literature: docs/literature/hartley_schwarz_eom_treasury_2019.pdf
    (paper PDF) + docs/literature/web/eom-treasury/source.md.
  - Data: data/taa_prices.csv (daily Yahoo adjusted closes;
    registered builder pull_taa_prices.py; loaded via
    data/ensure_cache.ensure_cache).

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
_ROOT = _HERE  # root file: the repo root is the file's own directory
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

TICKERS = ["IEF", "TLT", "SHY"]
FIN = "BIL"

DATA_SOURCES = {
    "yahoo": ("IEF", "TLT", "SHY", "BIL"),
}
# Paper window: 1990-2018, but BIL (the financing proxy) binds the
# sample start to 2007-05-30. Paper-window end = 2018-12-31.
PAPER_START = "2007-05-30"
PAPER_END = "2018-12-31"

MODE_REGISTRY = {
    "eom_ief3": {"label": "Long IEF, last 3 trading days (headline, 10y proxy)", "etf": "IEF", "k": 3},
    "eom_ief2": {"label": "Long IEF, last 2 trading days", "etf": "IEF", "k": 2},
    "eom_ief5": {"label": "Long IEF, last 5 trading days", "etf": "IEF", "k": 5},
    "eom_tlt2": {"label": "Long TLT, last 2 trading days (30y proxy)", "etf": "TLT", "k": 2},
    "eom_tlt3": {"label": "Long TLT, last 3 trading days", "etf": "TLT", "k": 3},
    "eom_shy3": {"label": "Long SHY, last 3 trading days (2y proxy)", "etf": "SHY", "k": 3},
}

_CACHE = {}


def _load():
    if "px" in _CACHE:
        return _CACHE["px"]
    # taa_prices.csv is registered in data/ensure_cache.py (builder
    # pull_taa_prices.py); with the cache present this is a no-op
    # returning the repo-root data/ path.
    path = ensure_cache("taa_prices.csv")
    df = pd.read_csv(path, usecols=["Date"] + TICKERS + [FIN], parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[df.notna().any(axis=1)]  # drop all-NaN rows (weekends)
    _CACHE["px"] = df
    return df


def _held_days(px, k):
    """Boolean mask: True on the last k trading days of each month."""
    held = pd.Series(False, index=px.index)
    groups = px.index.to_series().groupby([px.index.year, px.index.month])
    for _key, idx in groups:
        held.loc[idx.index[-k:]] = True
    return held


def compute_mode_returns(mode, excess=True):
    """Daily strategy returns for one mode (calendar-time series).

    Excess (default): r_ETF - r_BIL on held days, 0 otherwise.
    Gross (excess=False): r_ETF on held days, 0 otherwise.
    Sample starts at the first date both legs have closes.
    """
    cfg = MODE_REGISTRY[mode]
    px = _load()
    etf = cfg["etf"]
    pair = px[[etf, FIN]]
    start = pair.dropna().index.min()
    held = _held_days(px, cfg["k"])
    rets = px[etf].dropna().pct_change(fill_method=None)
    fin = px[FIN].dropna().pct_change(fill_method=None)
    leg = rets - fin if excess else rets
    leg = leg.reindex(px.index)
    daily = pd.Series(0.0, index=px.index)
    daily[held] = leg[held].fillna(0.0)
    daily = daily.loc[start:]
    held = held.loc[start:]
    daily.attrs["start"] = str(start.date())
    daily.attrs["invested_ratio"] = float(held.mean())
    daily.attrs["n_windows"] = int(held.groupby([held.index.year, held.index.month]).sum().gt(0).sum())
    return daily


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "cagr": np.nan,
            "ann_mean": np.nan,
            "vol": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
            "calmar": np.nan,
        }
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    ann_mean = r.mean() * 252
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = ann_mean / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    calmar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "ann_mean": ann_mean,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "calmar": calmar,
    }


def _monthly_stats(rets):
    """Monthly aggregation of the daily excess series: mean monthly
    excess, annualised mean (x12), monthly Sharpe (mean/std*sqrt(12)),
    win rate. This is the paper's unit of analysis (Table 1/3)."""
    r = pd.Series(rets).dropna()
    m = r.groupby([r.index.year, r.index.month]).sum()
    if len(m) == 0:
        return {
            "n": 0,
            "mean_mo": np.nan,
            "ann_mean": np.nan,
            "sharpe_mo": np.nan,
            "win_rate": np.nan,
            "worst_mo": np.nan,
        }
    return {
        "n": int(len(m)),
        "mean_mo": float(m.mean()),
        "ann_mean": float(m.mean() * 12),
        "sharpe_mo": float(m.mean() / m.std(ddof=1) * np.sqrt(12)) if m.std(ddof=1) > 0 else np.nan,
        "win_rate": float((m > 0).mean()),
        "worst_mo": float(m.min()),
    }


class EomtreasAlgo(Algo):
    """Algo-subclass wrapper (self-loading: loads its own daily closes
    from data/taa_prices.csv; the runner's panel is ignored)."""

    SELF_LOADING = True

    def __init__(self, mode="eom_ief3", config=None, **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown eomtreas mode: {mode}")
        self.mode = mode
        # Copy of the mode config (§2.6: never mutate the shared registry).
        self.config = dict(config) if config is not None else MODE_REGISTRY[mode].copy()

    @staticmethod
    def from_registry(mode, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown eomtreas mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()  # §2.6: copy, never mutate shared registry
        return EomtreasAlgo(mode=mode, config=cfg, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("EomtreasResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        # Runner compatibility (Nov 1, 2026 fix): run_all_strategies.py
        # rebuilds returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (Nov 1 run: all 6 modes skipped
        # with AttributeError). These modes have no weights panel in the
        # runner's sense, so B/X carry the mode's own return series on a
        # single synthetic sleeve: runner returns then equal rets (its
        # day-0 row drops via shift, as for every strategy). SYNTH is a
        # representation, not a holding: turnover/tax stats derived from
        # constant B are not meaningful for this strategy.
        out.B = pd.DataFrame({"SYNTH": 1.0}, index=rets.index)
        out.X = pd.DataFrame({"SYNTH": 1.0 + rets})
        out.start = rets.attrs.get("start", "")
        out.invested_ratio = rets.attrs.get("invested_ratio", np.nan)
        out.n_windows = rets.attrs.get("n_windows", 0)
        return out


def run_mode(mode):
    return EomtreasAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


def _fmt_mo(ms):
    return (
        f"mean/mo {ms['mean_mo'] * 100:+6.3f}%  ann.mean {ms['ann_mean'] * 100:+6.2f}%  "
        f"Sharpe(mo) {ms['sharpe_mo']:5.2f}  win {ms['win_rate'] * 100:5.1f}%  "
        f"worst/mo {ms['worst_mo'] * 100:+6.2f}%  (N={ms['n']} months)"
    )


def main():
    print("=" * 76)
    print("END-OF-MONTH TREASURY RETURNS — Hartley & Schwarz (2019)")
    print("Long IEF/TLT/SHY over the last k trading days; excess over BIL.")
    print("Published (prose, 1990-2018): 10y last-3d +0.25%/mo avg excess;")
    print("  30y last-2d 4.5% ann. excess; Sharpe ~1; win rate 55-70%.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        pap = res.returns.loc[PAPER_START:PAPER_END]
        st_pap = _stats(pap)
        st_full = _stats(res.returns)
        mo_pap = _monthly_stats(pap)
        mo_full = _monthly_stats(res.returns)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(f"  start {res.start}  invested {res.invested_ratio * 100:4.1f}%  windows {res.n_windows}")
        print(f"  PAPER window ({PAPER_START} to {PAPER_END}): N={st_pap['n']:5d}d  " + _fmt(st_pap))
        print("    monthly: " + _fmt_mo(mo_pap))
        print(f"  FULL window (to {res.returns.index[-1].date()}):    N={st_full['n']:5d}d  " + _fmt(st_full))
        print("    monthly: " + _fmt_mo(mo_full))
    # Gross (non-excess) sensitivity for the headline mode.
    print("\n--- sensitivities ---")
    _g = compute_mode_returns("eom_ief3", excess=False)
    _sg = _stats(_g.loc[PAPER_START:PAPER_END])
    _mg = _monthly_stats(_g.loc[PAPER_START:PAPER_END])
    print("  eom_ief3 GROSS (no BIL deduction), paper window: " + _fmt(_sg))
    print("    monthly: " + _fmt_mo(_mg))
    print("\nDone.")


if __name__ == "__main__":
    main()
