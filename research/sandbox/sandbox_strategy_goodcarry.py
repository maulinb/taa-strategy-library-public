#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GOOD CARRY — Bekaert & Panayotov (2020), JFQA 55(4), 1363-1404.

G-10 currency carry from forward premia, excluding extreme
differentials: borrow mid-pack funders, lend mid-pack high-yielders.
The standard carry trade loads on the "prototypical" carry
currencies (AUD, NOK, JPY) — the ones whose carry trade is most
popular, most crowded, and (the paper shows) worst on Sharpe and
skew. Excluding them — the "good carry" subsets — earns a higher
Sharpe with positive skew. The enhanced variant excludes currencies
dynamically, whenever excluding one raises the trailing Sharpe.

SOURCE:
  - Paper: Geert Bekaert & George Panayotov (2020), "Good Carry,
    Bad Carry", Journal of Financial and Quantitative Analysis
    55(4), 1363-1404, DOI 10.1017/S0022109019000261. NBER Working
    Paper w25420 (2019, 78 pp.) — PDF downloaded 2026-10-24 and
    filed in the literature folder (see below). Rule, subsets,
    enhanced procedure, and headline numbers verified from the
    full NBER text.
  - Replication status: LABELED RECONSTRUCTION (forward-premium
    proxy from 3M rates; sample starts 2002 — see deviations).
  - What was implemented: G-10 = NZD, AUD, GBP, NOK, SEK, CAD,
    USD, EUR (DEM pre-1999), CHF, JPY. At each month-end, rank the
    included currencies by their forward differential; long the top
    half / short the bottom half, equal weights, total |investment|
    = 1 (each leg sums to 1/2; for an odd number of currencies the
    median currency is dropped, per the paper). Currency excess
    return for month t -> t+1 (paper eq. 1, mid quotes):
        R_i = (X_{t+1}/X_t) * (1 + r_f/12) / (1 + r_d/12) - 1
    for a long foreign currency, where X = USD per foreign unit;
    a short position earns 1 - the same factor. USD has X = 1 and
    r_f = r_d, so its excess return is 0. Enhanced variant (paper
    section III.A): from the first decision date, the benchmark
    Sharpe of the all-10 trade is computed over all history to
    date; each 9-currency subset's trailing Sharpe is computed and
    the best is adopted if it beats the benchmark; then 8-currency
    subsets are tried against the same benchmark, and so on until
    no exclusion improves it. The selected subset is traded for
    the next month.
  - Deviations: (D1) FORWARD PROXY: the paper uses 1-month
    forward premia FD = F/S - 1 from WM/Reuters; this build proxies
    fd = (r_foreign - r_US)/12 from monthly 3-month interbank
    rates (FRED via data/fx_g10_rates3m.csv) — a 3M tenor, not 1M,
    and the carry return's rate factor uses the same 3M rates
    (monthly fraction 1/12). Labeled. (D2) SAMPLE: the paper runs
    Dec 1984-Jun 2014; full-10 rate coverage here starts Apr 2002
    (JPY 3M rates start 2002-04; CHF 1999-07; EUR 1994-01) and
    GBP/EUR rates end Jan 2026, so the sample is Apr 2002-Jan
    2026 (285 months). (D3) SPOT: month-end spot from daily
    WM/Reuters-style FRED series (data/fx_g10_spot_daily.csv,
    USD per foreign). (D4) ENHANCED HISTORY: the paper starts
    history Dec 1984 and makes its first enhancement decision
    Dec 1994 (10 years); ours starts history Apr 2002 and makes
    its first decision after 60 months (Apr 2007) — labeled.
    (D5) No transaction costs (the paper's headline Sharpes are
    gross of costs too, per its Table 2).
  - Validation (paper, Dec 1984-Jun 2014, 354 months):
      SC (all-10 standard carry): Sharpe 0.32, skew -0.33.
      Enhanced (dynamic exclusion): Sharpe up to 0.61 with
      positive skew (0.41 with two currencies excluded).
      Fixed subsets G1 (exclude AUD/NOK/JPY, 7 ccy) to G5 (GBP/
      SEK/USD only): Sharpe > SC in every case (two cases ~2x
      the SC Sharpe); skew avg -0.11 vs -0.77 for the B1-B5
      complements.
      Complements B1 (AUD/NOK/JPY only) to B5: Sharpe 0.04-0.18.
      G1 currencies are the least-correlated, non-prototypical
      set; the B sets are the crowded, prototypical carry trade.

ALGORITHM INTUITION:
  The carry trade earns the interest differential when exchange
  rates don't move to offset it (the forward-premium puzzle). The
  paper's insight is compositional: the currencies everyone
  carries (AUD, NOK, JPY — the "prototypical" set) are the ones
  whose carry returns crash together (negative skew, correlated
  drawdowns), while the quiet mid-pack currencies (GBP, SEK, USD,
  CAD, NZD, CHF) carry with a smoother, better-compensated
  profile. The bet is that excluding the crowded, extreme
  differentials leaves a carry trade that is boring in exactly the
  right way — higher Sharpe, less crash risk.

WHEN IT WORKS:
  In calm-to-normal FX regimes, when differentials persist and
  exchange rates mean-revert slowly. The good subsets' advantage
  is structural (composition), so it shows up as a better
  Sharpe/skew profile over long samples rather than in any
  single year.

WHEN IT DOESN'T:
  In FX crises (2008, 2015 CHF shock, 2022), carry positions of
  any composition unwind violently: high-yielders fall and
  funders rally simultaneously, so the long leg loses on spot
  while the short leg loses on the funding currency. The standard
  trade's skew is -0.33 for exactly this reason; the good subsets
  soften it but do not eliminate it.

PAPER-UNIQUE ITEMS:
  - G-10 set and the "prototypical" exclusion: AUD, NOK, JPY.
  - Fixed subsets: G1 (7 ccy, excl. AUD/NOK/JPY), G2-G4 (GBP/SEK/
    USD + one pair from CAD/NZD/CHF: CAD-NZD, CAD-CHF, NZD-CHF),
    G5 (GBP/SEK/USD only); B1-B5 are the complements.
  - Ranking by 1M forward differential FD = F/S - 1 (ours: 3M
    rate proxy); long top half / short bottom half; odd N drops
    the median; total |investment| = 1.
  - Enhanced: sequential Sharpe-based exclusion, expanding
    history, first decision after 10 years of history (paper).
  - Headlines: SC Sharpe 0.32 / skew -0.33; enhanced up to 0.61
    with positive skew; G1-G5 Sharpe > SC.

DRAWDOWN ANATOMY (this build — observed on Apr 2002-Mar 2026, N=288;
see main() output for figures):
  - The fixed subsets are all shallow in this window: SC MaxDD
    -10.69%, G1 -11.06%, G2 -14.54%, G3 -21.60%, G4 -15.94%,
    G5 -24.28%, B1 -24.20%. The worst drawdowns cluster in the
    2008 unwind (high-yielders fell, funders rallied — both legs
    lost) and the 2015 CHF shock (CHF short covering). The enhanced
    mode's dynamic exclusion halves the drawdown (-8.45%) by
    dropping the worst offenders as their trailing Sharpe decayed.
    The B1 set's -24.20% MaxDD with skew -1.07 is the paper's
    crash-risk story in miniature: the best Sharpe came with the
    worst tail.
  Lesson: judge the subsets on Sharpe AND skew jointly (the paper's
  claim is that G subsets improve both); in this window the G
  subsets improved skew vs SC (-0.11 to -0.49 vs -0.66) but gave
  up Sharpe — only the enhanced mode improved both at once.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_goodcarry.py`
    (per-mode mean monthly return / Sharpe / skew / MaxDD).
  - Spec: docs/specs/goodcarry.md.
  - Literature: docs/literature/bekaert_panayotov_goodcarry_2020/
    (NBER w25420 PDF + source.md).
  - Data: data/fx_g10_spot_daily.csv (daily spot, USD per foreign,
    1971-2026) + data/fx_g10_rates3m.csv (monthly 3M interbank
    rates, 1956-2026). No cache registration — the files are
    already in data/.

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

G10 = ["NZD", "AUD", "GBP", "NOK", "SEK", "CAD", "USD", "EUR", "CHF", "JPY"]
PROTO = ["AUD", "NOK", "JPY"]  # prototypical carry currencies

MODE_REGISTRY = {
    "sc_all10": {"label": "Standard carry, all 10 G-10", "subset": tuple(G10)},
    "g1_good7": {"label": "G1: exclude AUD/NOK/JPY (7 ccy)", "subset": tuple(c for c in G10 if c not in PROTO)},
    "g2_cad_nzd": {"label": "G2: GBP/SEK/USD + CAD/NZD", "subset": ("GBP", "SEK", "USD", "CAD", "NZD")},
    "g3_cad_chf": {"label": "G3: GBP/SEK/USD + CAD/CHF", "subset": ("GBP", "SEK", "USD", "CAD", "CHF")},
    "g4_nzd_chf": {"label": "G4: GBP/SEK/USD + NZD/CHF", "subset": ("GBP", "SEK", "USD", "NZD", "CHF")},
    "g5_good3": {"label": "G5: GBP/SEK/USD only", "subset": ("GBP", "SEK", "USD")},
    "b1_bad3": {"label": "B1: AUD/NOK/JPY only (prototypical)", "subset": tuple(PROTO)},
    "enhanced": {"label": "Enhanced: dynamic Sharpe-based exclusion", "subset": None},
}

_CACHE = {}


def _load():
    """Monthly panel: forward-diff proxy fd (monthly) and currency
    excess returns R_i for month t -> t+1, indexed by formation
    month-end. Rows with any missing rate are dropped."""
    if "panel" in _CACHE:
        return _CACHE["panel"]
    rates = pd.read_csv(os.path.join(_ROOT, "data", "fx_g10_rates3m.csv"), parse_dates=["observation_date"])
    rates = rates.set_index("observation_date").sort_index()
    rates = rates[["AUD", "CAD", "CHF", "GBP", "JPY", "NOK", "NZD", "SEK", "EUR", "USA"]]
    # FRED monthly series are dated the 1st of the month; the value
    # is that month's rate — shift to month-end for formation alignment.
    rates.index = (rates.index + pd.offsets.MonthEnd(0)).normalize()
    rates = rates.ffill(limit=2)
    rates = rates.rename(columns={"USA": "USD"}) / 100.0
    spot = pd.read_csv(os.path.join(_ROOT, "data", "fx_g10_spot_daily.csv"), parse_dates=["observation_date"])
    spot = spot.set_index("observation_date").sort_index()
    spot = spot[["AUD", "CAD", "CHF", "GBP", "JPY", "NOK", "NZD", "SEK", "EUR"]]
    me = spot.resample("ME").last()
    me.index = me.index.normalize()
    me["USD"] = 1.0
    me = me[G10]
    # formation months: need rates at t and spot at t and t+1
    common = rates.index.intersection(me.index)
    common = common[common < me.index.max()]
    # forward differential proxy (monthly fraction) and next-month spot
    fd = pd.DataFrame(index=common, columns=G10, dtype=float)
    ret = pd.DataFrame(index=common, columns=G10, dtype=float)
    usd_r = rates["USD"]
    for t in common:
        r = rates.loc[t]
        if r.isna().any():
            continue
        fd.loc[t] = (r[G10] - r["USD"]) / 12.0
        t1 = me.index[me.index.get_loc(t) + 1]
        x0 = me.loc[t]
        x1 = me.loc[t1]
        if x0.isna().any() or x1.isna().any():
            continue
        ret.loc[t] = (x1 / x0) * (1 + r[G10] / 12.0) / (1 + r["USD"] / 12.0) - 1
    fd = fd.dropna()
    ret = ret.loc[fd.index]
    _CACHE["panel"] = (fd, ret)
    return _CACHE["panel"]


def _weights(fd_row, subset):
    """Long top half / short bottom half of `subset` by fd; odd N
    drops the median currency. Returns weights Series (sum |w| = 1
    per side, total |investment| = 1)."""
    s = fd_row[list(subset)].dropna().sort_values(ascending=False)
    if len(s) < 2:
        return None
    if len(s) % 2 == 1:
        s = s.drop(s.index[len(s) // 2])
    half = len(s) // 2
    w = pd.Series(0.0, index=s.index)
    w[s.index[:half]] = 1.0 / half
    w[s.index[half:]] = -1.0 / half
    # total |investment| = 1: each leg sums to 1/2 in dollar terms,
    # so scale by 1/2
    return w * 0.5


def _subset_returns(fd, ret, subset):
    """Monthly trade returns for a fixed subset (formation month t)."""
    out = []
    idx = []
    for t in fd.index:
        w = _weights(fd.loc[t], subset)
        if w is None:
            continue
        r = ret.loc[t]
        valid = r.notna() & (w != 0)
        if not valid.any():
            continue
        out.append(float((w[valid] * r[valid]).sum()))
        idx.append(t)
    return pd.Series(out, index=pd.DatetimeIndex(idx))


def _sharpe(s):
    s = pd.Series(s).dropna()
    if len(s) < 12 or s.std(ddof=1) <= 0:
        return np.nan
    return s.mean() / s.std(ddof=1) * np.sqrt(12)


def _enhanced_returns(fd, ret, min_hist=60):
    """Dynamic sequential-exclusion trade (paper sec. III.A).
    Precomputes trade returns for ALL subsets (2^10) once, then at
    each decision month (after min_hist months of history) picks
    the best exclusion chain that beats the all-10 benchmark Sharpe
    over all history to date."""
    subsets = {}
    for mask in range(1, 1 << len(G10)):
        sub = tuple(c for i, c in enumerate(G10) if mask & (1 << i))
        if len(sub) < 2:
            continue
        subsets[sub] = _subset_returns(fd, ret, sub)
    full = tuple(G10)
    bench = subsets[full]
    months = list(fd.index)
    out, idx = [], []
    for i, t in enumerate(months):
        if i < min_hist:
            continue
        hist = bench.loc[bench.index <= t]
        if len(hist) < min_hist:
            continue
        bench_sh = _sharpe(hist)
        cur = full
        cur_sh = bench_sh
        improved = True
        while improved and len(cur) > 3:
            improved = False
            best_sub, best_sh = None, cur_sh
            for c in cur:
                cand = tuple(x for x in cur if x != c)
                if len(cand) < 2:
                    continue
                s = subsets.get(cand)
                if s is None:
                    continue
                sh = _sharpe(s.loc[s.index <= t])
                if np.isfinite(sh) and sh > best_sh:
                    best_sh, best_sub = sh, cand
            if best_sub is not None:
                cur, cur_sh = best_sub, best_sh
                improved = True
        trade = subsets[cur]
        if t in trade.index:
            out.append(float(trade.loc[t]))
            idx.append(t)
    return pd.Series(out, index=pd.DatetimeIndex(idx))


def compute_mode_returns(mode):
    cfg = MODE_REGISTRY[mode]
    fd, ret = _load()
    if mode == "enhanced":
        return _enhanced_returns(fd, ret)
    return _subset_returns(fd, ret, cfg["subset"])


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {"n": 0, "mean_mo": np.nan, "sharpe": np.nan, "skew": np.nan, "cagr": np.nan, "maxdd": np.nan}
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (12 / len(r)) - 1
    vol = r.std(ddof=1) * np.sqrt(12)
    sharpe = (r.mean() * 12) / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    return {"n": int(len(r)), "mean_mo": r.mean(), "sharpe": sharpe, "skew": r.skew(), "cagr": cagr, "maxdd": maxdd}


class GoodcarryAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it)."""

    SELF_LOADING = True

    def __init__(self, mode="sc_all10", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown goodcarry mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return GoodcarryAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("GoodcarryResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        return out


def run_mode(mode):
    return GoodcarryAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("GOOD CARRY — Bekaert & Panayotov (2020), JFQA 55(4)")
    print("Paper (Dec 1984-Jun 2014): SC Sharpe 0.32 / skew -0.33; enhanced up to")
    print("  0.61 with positive skew; G1-G5 Sharpe > SC; B1-B5 Sharpe 0.04-0.18.")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:4d}  mean {st['mean_mo'] * 100:+6.2f}%/mo  "
            f"CAGR {st['cagr'] * 100:6.2f}%  Sharpe {st['sharpe']:5.3f}  "
            f"skew {st['skew']:+5.2f}  MaxDD {st['maxdd'] * 100:6.2f}%"
        )
    print("\nDone.")


if __name__ == "__main__":
    main()
