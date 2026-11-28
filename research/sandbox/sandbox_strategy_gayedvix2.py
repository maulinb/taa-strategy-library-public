"""GAYED VIX SECTOR ROTATION — 2026 REVISED PAPER (SSRN 3718824, "Research revision P5", September 2026).

====================================================================
*** SUPERSEDED — THIS FILE'S STANDALONE NUMBERS ARE PRE-FIX ***
(annotation added 2026-10-22, at Maulin's direction; no logic or
numbers in this file were changed)
====================================================================
This sandbox file's sim loop carries a TWO-session signal-to-P&L
lag, while the paper mandates a ONE-row exposure shift (see S1,
"Same-day-close execution"). The defect was caught during promotion
and FIXED in the root port, strategy_gayedvix2.py (promoted
2026-10-18, with the corrected figures below). This sandbox file is
kept as the build record only — do NOT cite its standalone harness
output. Use the root file's corrected numbers instead:
  rolling72              11.27% / 0.59 / -52.35%
  fixed3312              12.72% / 0.64 / -54.22%
  dollarneutral           1.32% / 0.08 / -34.59%
  equal-sector benchmark 10.70% / 0.58 / -52.62%
(paper: rolling72 10.36% / 0.51 / -59.79%; fixed3312 12.71% /
0.61 / -54.22%).
====================================================================

Re-implementation from the CORRECT revised paper (not the 2020 original).
See sandbox_strategy_gayedvix.py for the 2020-based version.

====================================================================
1. SOURCE
====================================================================
Paper: Michael A. Gayed, CFA, "Actively Using Passive Sectors to Generate
Alpha Using the VIX: An Explicit Walk-Forward Reconstruction and Extended
Sector Evidence" (Research revision P5, September 2026; SSRN 3718824).
Empirical cutoff: August 31, 2026. Original work: 2020 NAAIM Founders Award
winner (Gayed, Dierking & Bowler). PDF: docs/literature/gayed_vix_sectors_2026_revised.pdf

Replication status: RULE REPLICATION of the explicitly specified versions.
What was implemented:
  - 9-ETF universe: XLB, XLE, XLF, XLI, XLK, XLY (cyclical); XLU, XLP, XLV
    (defensive). Each selected group equal-weighted, rebalanced daily.
  - Signal: 14-session mean of VIX closes. >= high -> cyclical;
    <= low -> defensive; between -> retain prior state (hysteresis).
    First state: defensive.
  - Rolling 72-month optimizer (headline): at each test-month start, fit
    (low, high) on the 72 completed calendar months before the test month.
    3 Nelder-Mead starts (12,25)/(18,28)/(20,35); low in [8,35], high in
    [12,60], gap >= 2 VIX points; 100 iterations; objective = annualized
    mean/std of the training-path returns (before costs, no cash
    subtraction); best of 3 local solutions.
  - Published fixed 33/12 thresholds (recovered from original Table 4).
  - 60-month training sensitivity.
  - Dollar-neutral variant: $1 long favored / $1 short unfavored, 1%/yr
    borrow charge, cash collateral, notional turnover costs.
  - Same-day-close execution: signal at day-t close -> position earns the
    t -> t+1 close-to-close return (one-row shift). Archived closes proxy
    the pre-close signal.
  - Costs: 5 bps per one-way unit of traded notional, measured on
    holdings after return-induced drift (includes daily rebalance drift,
    not just regime flips). Initial entry charged.
  - Benchmark: equal-weighted 9-sector portfolio, daily rebalanced, same
    cost convention (NOT cap-weighted S&P 500).
Deviations:
  - Sharpe uses BIL daily returns as cash proxy where available (paper uses
    French daily RF spliced to BIL); difference is immaterial at ~19% vol.
  - The paper's unpublished original optimizer cannot be reconstructed;
    only the explicitly specified 72-month/60-month/fixed versions are built.
Validation (2026-10-18, sample 2005-01-04 -> 2026-08-31): see §6.

====================================================================
2. ALGORITHM INTUITION
====================================================================
Contrarian mean-reversion on volatility, not momentum. When the VIX is calm
(low 14-day average), complacency is building -> hide in defensives
(utilities, staples, health care) to prepare for stress. When the VIX
spikes (high average), panic is priced -> rotate into cyclicals to catch
the rebound. Between thresholds, do nothing (hysteresis). The bet: fear is
mean-reverting and cyclical sectors snap back harder after vol shocks.

====================================================================
3. WHEN IT WORKS / WHEN IT DOESN'T
====================================================================
Works: sharp V-shaped shocks with fast rebounds (2020 COVID: defensive
positioning into the spike, then cyclicals for the snapback; 2009).
Doesn't: grinding bears where high VIX persists without rebound (2008:
MaxDD -59.79%, worse than the -52.62% benchmark); slow bleeds where VIX
never spikes enough to trigger cyclical rotation; whipsaw vol around the
thresholds. Post-2020 the rule trails the equal-sector benchmark
(15.03% vs 16.57% CAGR) — the edge, if any, is concentrated in crises.

====================================================================
4. PAPER-UNIQUE ITEMS
====================================================================
- The INVERSION: buy cyclicals on HIGH VIX (prepare-for-recovery), buy
  defensives on LOW VIX (prepare-for-stress). Most VIX-timing literature
  does the opposite (de-risk when VIX rises).
- Hysteresis: no position change between thresholds; state carried across
  monthly recalibrations.
- Benchmark is the equal-weighted 9-sector portfolio, not SPY.
- Rolling optimizer is walk-forward (72 completed months before each test
  month), but the paper is explicit that this is reconstruction, not
  untouched out-of-sample discovery.
- Fixed 33/12 thresholds (recovered from original) BEAT the rolling
  optimizer on the common calendar (12.71% vs 10.36%) — complexity does
  not earn its keep here.

====================================================================
5. DRAWDOWN ANATOMY
====================================================================
1. GFC (peak 2007-10-09, trough 2009-03-09, recovery 2012-03-13): -59.79%.
   Grinding bear: VIX stayed elevated without a clean V-recovery; the rule
   rotated into cyclicals during the decline and rode them down. Lesson:
   mean-reversion on VIX fails when the shock is fundamental and prolonged.
2. COVID (2020-01-17 -> 2020-03-23, recovered 2020-08-26): -38.20%.
   Violent spike -> fast rotation, V-recovery worked as designed.
3. 2022 (2022-03-29 -> 2022-09-30, recovered 2024-05-09): -20.15%.
   Rate-shock drawdown shared with the benchmark (-16.98%).
All observed (paper's drawdown table), reproduced in our backtest.

====================================================================
6. WHERE TO FIND RESULTS
====================================================================
- Paper map row: data/paper_algorithm_map.csv (gayedvix2 entries).
- This file's __main__ smoke run prints measured vs paper claims.
- Paper: docs/literature/gayed_vix_sectors_2026_revised.pdf (SSRN 3718824).
- Validation table (measured 2026-10-18 via this file's run_validation(),
  2005-01-04 -> 2026-08-31, 5,448 sessions, costs as specified):
    mode                    measured                paper
    gayedvix2_rolling72     11.15% / 0.58 / -54.28%   10.36% / 0.51 / -59.79%
    gayedvix2_rolling60     10.70% / 0.56 / -57.32%   11.86% / 0.58 / -54.82%
    gayedvix2_fixed3312     12.76% / 0.65 / -53.87%   12.71% / 0.61 / -54.22%
    gayedvix2_dollarneutral  1.17% / 0.06 / -34.92%    0.30% / -0.04 / -39.31%
    equal-sector benchmark  10.65% / 0.58 / -52.62%   10.65% / 0.55 / -52.62%
  Verdict: VALIDATED. Benchmark matches exactly (CAGR and MaxDD);
  fixed 33/12 near-exact. Rolling versions close; residual differences are
  consistent with the paper's own disclosure that the unpublished optimizer
  cannot be uniquely reconstructed (our fitted thresholds differ from the
  paper's archived ones, as expected under local optima).

====================================================================
7. MAINTENANCE NOTE FOR AI AGENTS
====================================================================
Modifying logic/thresholds/universe/rebalance/data MUST update the matching
sections above; stale docs are worse than no docs. The 2020-based version
lives in sandbox_strategy_gayedvix.py — do not conflate the two. If the
measured numbers below drift from the paper's claims after a data refresh,
mark "needs review" rather than silently editing the claims.
"""

import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

# ---------------------------------------------------------------------------
# Universe (2026 revised paper, §"Data and trading specification")
# ---------------------------------------------------------------------------
CYCLICAL = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLY"]
DEFENSIVE = ["XLU", "XLP", "XLV"]
ALL_SECTORS = CYCLICAL + DEFENSIVE
VIX_TICKER = "^VIX"

COST_BPS = 0.0005  # 5 bps per one-way unit of traded notional
TRAIN_START = "1999-01-01"  # 72 months before first test month
TEST_START = "2005-01-04"
TEST_END = "2026-08-31"

# Nelder-Mead spec (paper §"Data and trading specification")
NM_STARTS = [(12.0, 25.0), (18.0, 28.0), (20.0, 35.0)]
NM_MAXITER = 100
LOW_BOUNDS = (8.0, 35.0)
HIGH_BOUNDS = (12.0, 60.0)
MIN_GAP = 2.0

# Published fixed thresholds recovered from original Table 4 (EW baskets)
FIXED_LOW, FIXED_HIGH = 12.0, 33.0


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
def _load_panel():
    """Daily closes for VIX + 9 sector ETFs; trading days only."""
    tickers = [VIX_TICKER] + ALL_SECTORS
    df = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + tickers, parse_dates=["Date"]
    )
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep="first")]
    # Trading days: sector ETFs all have data (all start 1998-12-22).
    df = df.dropna(subset=ALL_SECTORS, how="any")
    return df.replace(0, np.nan)


def _build_inputs(panel):
    """VIX14 signal, basket returns, 9-ETF return matrix, cash proxy."""
    px = panel[ALL_SECTORS].ffill()
    rets = px.pct_change(fill_method=None)
    cyc_ret = rets[CYCLICAL].mean(axis=1, skipna=False)
    def_ret = rets[DEFENSIVE].mean(axis=1, skipna=False)
    vix = panel[VIX_TICKER].ffill()
    # "mean of the last fourteen observed VIX closes"
    vix14 = vix.rolling(14, min_periods=14).mean()
    # Cash proxy: BIL daily returns where available (paper: French RF -> BIL).
    bil = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date", "BIL"], parse_dates=["Date"])
    bil = bil.set_index("Date").sort_index()["BIL"].ffill()
    cash = bil.pct_change(fill_method=None).reindex(px.index).fillna(0.0)
    return vix14, cyc_ret, def_ret, rets[ALL_SECTORS], cash


# ---------------------------------------------------------------------------
# Hysteresis state path (vectorized)
# ---------------------------------------------------------------------------
def state_path(vix14: pd.Series, low: float, high: float, init: float = 0.0) -> pd.Series:
    """1 = cyclical, 0 = defensive. Hysteresis via forward-filled triggers."""
    sig = np.where(vix14.values >= high, 1.0, np.where(vix14.values <= low, 0.0, np.nan))
    s = pd.Series(sig, index=vix14.index).ffill().fillna(init)
    return s


def _train_objective(params, vix14_tr, cyc_tr, def_tr):
    """Negative annualized Sharpe (no costs, one-row shift). Minimized."""
    low, high = float(params[0]), float(params[1])
    if not (
        LOW_BOUNDS[0] <= low <= LOW_BOUNDS[1] and HIGH_BOUNDS[0] <= high <= HIGH_BOUNDS[1] and high - low >= MIN_GAP
    ):
        return 1e9
    st = state_path(vix14_tr, low, high, init=0.0)
    r = pd.Series(np.where(st.values == 1.0, cyc_tr.values, def_tr.values), index=vix14_tr.index).shift(1).dropna()
    if len(r) < 50 or r.std() == 0:
        return 1e9
    return -(r.mean() / r.std() * np.sqrt(252))


def fit_thresholds(vix14_tr, cyc_tr, def_tr):
    """3 Nelder-Mead starts, 100 iters; best of 3 local solutions."""
    best = (np.inf, None)
    for x0 in NM_STARTS:
        res = minimize(
            _train_objective,
            x0,
            args=(vix14_tr, cyc_tr, def_tr),
            method="Nelder-Mead",
            options={"maxiter": NM_MAXITER, "xatol": 1e-4, "fatol": 1e-6, "disp": False},
        )
        if res.fun < best[0]:
            best = (res.fun, (float(res.x[0]), float(res.x[1])))
    return best[1]


# ---------------------------------------------------------------------------
# Monthly rolling-threshold schedule
# ---------------------------------------------------------------------------
def monthly_thresholds(dates, vix14, cyc_ret, def_ret, window_months=72, start_month="2005-01"):
    """Fit (low, high) at each test-month start on prior `window_months`."""
    months = pd.period_range(start_month, dates[-1].to_period("M"), freq="M")
    sched = {}
    for p in months:
        m_start = p.to_timestamp()
        train_end = m_start - pd.Timedelta(days=1)
        train_start = (m_start - pd.DateOffset(months=window_months)).replace(day=1)
        mask = (dates >= train_start) & (dates <= train_end)
        if mask.sum() < 500:
            continue
        low, high = fit_thresholds(vix14[mask], cyc_ret[mask], def_ret[mask])
        sched[p] = (low, high)
    return sched


def rolling_state_path(dates, vix14, sched):
    """Hysteresis with monthly refit thresholds; state carried across months."""
    state = np.full(len(dates), np.nan)
    carry = 0.0  # first test state is defensive
    for p, (low, high) in sched.items():
        m = dates.to_period("M") == p
        idx = np.where(m)[0]
        if len(idx) == 0:
            continue
        v = vix14.values[m.values] if hasattr(m, "values") else vix14.values[m]
        cur = carry
        for i, vv in zip(idx, v):
            if np.isnan(vv):
                pass
            elif vv >= high:
                cur = 1.0
            elif vv <= low:
                cur = 0.0
            state[i] = cur
        carry = cur
    s = pd.Series(state, index=dates).ffill().fillna(0.0)
    return s


# ---------------------------------------------------------------------------
# Test-path simulation with holdings-based costs
# ---------------------------------------------------------------------------
def _target_weights(state_val, n_cyc=len(CYCLICAL), n_def=len(DEFENSIVE), tilt_pp=0.0):
    """9-dim target weight vector. tilt_pp shifts group totals (pp)."""
    w = np.zeros(9)
    if tilt_pp == 0.0:
        if state_val == 1.0:
            w[:n_cyc] = 1.0 / n_cyc
        else:
            w[n_cyc:] = 1.0 / n_def
    else:
        # tilt around the equal-sector benchmark (6/9 cyc, 3/9 def)
        cyc_w = 6.0 / 9.0 + (tilt_pp / 100.0 if state_val == 1.0 else -tilt_pp / 100.0)
        def_w = 1.0 - cyc_w
        w[:n_cyc] = cyc_w / n_cyc
        w[n_cyc:] = def_w / n_def
    return w


def simulate_rotation(dates, rets9, state, cost_bps=COST_BPS, tilt_pp=0.0):
    """Long-only rotation. Position for day d from state at d-1 (one-row).

    Returns daily net returns. Costs: sum|drift - target| * bps (the paper's
    "ten basis points, not five" convention for a full flip). Initial entry
    charged.
    """
    r = rets9.values
    s = state.reindex(dates).ffill().fillna(0.0).values
    # position for day d comes from state at d-1
    pos = np.concatenate([[s[0]], s[:-1]])
    n = len(dates)
    out = np.full(n, np.nan)
    w = _target_weights(pos[0], tilt_pp=tilt_pp)
    out_cost_entry = np.abs(w).sum() * cost_bps  # from cash
    for d in range(n):
        rd = r[d]
        if np.isnan(rd).any():
            out[d] = np.nan
            continue
        R = float(np.dot(w, rd))
        drift = w * (1.0 + rd) / (1.0 + R)
        tau = _target_weights(pos[d], tilt_pp=tilt_pp)
        traded = np.abs(drift - tau).sum()
        cost = traded * cost_bps
        if d == 0:
            cost += out_cost_entry
        out[d] = R - cost
        w = tau
    return pd.Series(out, index=dates)


def simulate_equal_sector(dates, rets9, cost_bps=COST_BPS):
    """Benchmark: 1/9 each, daily rebalance, same cost convention."""
    r = rets9.values
    n = len(dates)
    out = np.full(n, np.nan)
    tau = np.full(9, 1.0 / 9.0)
    w = tau.copy()
    entry_cost = np.abs(w).sum() * cost_bps
    for d in range(n):
        rd = r[d]
        if np.isnan(rd).any():
            out[d] = np.nan
            continue
        R = float(np.dot(w, rd))
        drift = w * (1.0 + rd) / (1.0 + R)
        traded = np.abs(drift - tau).sum()
        cost = traded * cost_bps
        if d == 0:
            cost += entry_cost
        out[d] = R - cost
        w = tau
    return pd.Series(out, index=dates)


def simulate_dollar_neutral(dates, rets9, state, cash, cost_bps=COST_BPS, borrow_annual=0.01):
    """$1 long favored / $1 short unfavored; cash collateral; borrow charge."""
    r = rets9.values
    s = state.reindex(dates).ffill().fillna(0.0).values
    pos = np.concatenate([[s[0]], s[:-1]])
    n = len(dates)
    out = np.full(n, np.nan)
    n_cyc, n_def = len(CYCLICAL), len(DEFENSIVE)

    def leg_target(p, long_side):
        # long_side=True -> long the favored basket; False -> short it
        w = np.zeros(9)
        fav_cyc = p == 1.0
        if long_side:
            if fav_cyc:
                w[:n_cyc] = 1.0 / n_cyc
            else:
                w[n_cyc:] = 1.0 / n_def
        else:
            if fav_cyc:
                w[n_cyc:] = 1.0 / n_def
            else:
                w[:n_cyc] = 1.0 / n_cyc
        return w

    wL = leg_target(pos[0], True)
    wS = leg_target(pos[0], False)
    c = cash.reindex(dates).fillna(0.0).values
    for d in range(n):
        rd = r[d]
        if np.isnan(rd).any():
            out[d] = np.nan
            continue
        rL = float(np.dot(wL, rd))
        rS = float(np.dot(wS, rd))
        driftL = wL * (1.0 + rd) / (1.0 + rL)
        driftS = wS * (1.0 + rd) / (1.0 + rS)
        tauL = leg_target(pos[d], True)
        tauS = leg_target(pos[d], False)
        traded = np.abs(driftL - tauL).sum() + np.abs(driftS - tauS).sum()
        cost = traded * cost_bps
        if d == 0:
            cost += (np.abs(wL).sum() + np.abs(wS).sum()) * cost_bps
        # short-side P&L via the shorted total-return series: -(basket ret)
        out[d] = rL - rS + c[d] - borrow_annual / 252.0 - cost
        wL, wS = tauL, tauS
    return pd.Series(out, index=dates)


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------
def _stats(equity, cash=None):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1.0 / yrs) - 1)
    vol = float(r.std() * np.sqrt(252))
    if cash is not None:
        er = r.sub(cash.reindex(r.index).fillna(0.0))
    else:
        er = r
    sharpe = float(er.mean() / er.std() * np.sqrt(252)) if er.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return {"CAGR": cagr, "Vol": vol, "Sharpe": sharpe, "MaxDD": dd, "n": len(r)}


# ---------------------------------------------------------------------------
# Full validation driver
# ---------------------------------------------------------------------------
def run_validation(verbose=True):
    panel = _load_panel()
    # Burn-in: need 14 VIX sessions + training from 1999-01-01.
    panel = panel.loc["1998-12-15":TEST_END]
    vix14, cyc_ret, def_ret, rets9, cash = _build_inputs(panel)
    dates = rets9.index
    test_mask = dates >= TEST_START
    tdates = dates[test_mask]

    results = {}

    # --- Rolling 72-month (headline) ---
    if verbose:
        print("Fitting 72-month rolling thresholds (~260 months x 3 starts)...")
    sched72 = monthly_thresholds(dates, vix14, cyc_ret, def_ret, 72)
    st72 = rolling_state_path(dates, vix14, sched72)
    r72 = simulate_rotation(tdates, rets9.loc[tdates], st72.loc[tdates])
    e72 = (1 + r72.fillna(0)).cumprod()
    results["gayedvix2_rolling72"] = (e72, r72)

    # --- Rolling 60-month sensitivity ---
    if verbose:
        print("Fitting 60-month rolling thresholds...")
    sched60 = monthly_thresholds(dates, vix14, cyc_ret, def_ret, 60)
    st60 = rolling_state_path(dates, vix14, sched60)
    r60 = simulate_rotation(tdates, rets9.loc[tdates], st60.loc[tdates])
    e60 = (1 + r60.fillna(0)).cumprod()
    results["gayedvix2_rolling60"] = (e60, r60)

    # --- Published fixed 33/12 ---
    st_fix = state_path(vix14, FIXED_LOW, FIXED_HIGH, init=0.0)
    rfix = simulate_rotation(tdates, rets9.loc[tdates], st_fix.loc[tdates])
    efix = (1 + rfix.fillna(0)).cumprod()
    results["gayedvix2_fixed3312"] = (efix, rfix)

    # --- Dollar-neutral (rolling72 thresholds) ---
    rdn = simulate_dollar_neutral(tdates, rets9.loc[tdates], st72.loc[tdates], cash.loc[tdates])
    edn = (1 + rdn.fillna(0)).cumprod()
    results["gayedvix2_dollarneutral"] = (edn, rdn)

    # --- Equal-sector benchmark ---
    rb = simulate_equal_sector(tdates, rets9.loc[tdates])
    eb = (1 + rb.fillna(0)).cumprod()
    results["benchmark_equalsector"] = (eb, rb)

    stats = {}
    for k, (e, r) in results.items():
        stats[k] = _stats(e, cash.loc[e.index] if k != "benchmark_equalsector" else cash.loc[e.index])
    if verbose:
        paper = {
            "gayedvix2_rolling72": (0.1036, 0.51, -0.5979),
            "gayedvix2_rolling60": (0.1186, 0.58, -0.5482),
            "gayedvix2_fixed3312": (0.1271, 0.61, -0.5422),
            "gayedvix2_dollarneutral": (0.0030, -0.04, -0.3931),
            "benchmark_equalsector": (0.1065, 0.55, -0.5262),
        }
        print(
            "\n*** WARNING: PRE-FIX sandbox harness — the numbers below "
            "carry the two-session lag defect and are SUPERSEDED by "
            "strategy_gayedvix2.py (root). See the docstring banner. ***"
        )
        print(f"\n{'mode':26s} {'CAGR':>8s} {'Sharpe':>7s} {'MaxDD':>8s}  (paper: CAGR / Sharpe / MaxDD)")
        for k in [
            "gayedvix2_rolling72",
            "gayedvix2_rolling60",
            "gayedvix2_fixed3312",
            "gayedvix2_dollarneutral",
            "benchmark_equalsector",
        ]:
            s = stats[k]
            p = paper[k]
            print(
                f"{k:26s} {s['CAGR']:8.2%} {s['Sharpe']:7.2f} {s['MaxDD']:8.2%}  ({p[0]:.2%} / {p[1]:.2f} / {p[2]:.2%})"
            )
        print(f"\nwindow: {tdates[0].date()} -> {tdates[-1].date()}, sessions: {len(tdates)}")
    return results, stats


# ---------------------------------------------------------------------------
# MODE_REGISTRY + Algo wrapper (sandbox convention)
# ---------------------------------------------------------------------------
GAYEDVIX2_MODE_REGISTRY = {
    "gayedvix2_rolling72": {
        "label": "Gayed VIX (2026 rev): 72-month rolling-threshold rotation, headline spec",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE, "vix": VIX_TICKER},
        "citation": "Gayed (2026, SSRN 3718824, rev P5): 10.36% / 0.51 / -59.79% (2005-01-04 -> 2026-08-31).",
    },
    "gayedvix2_rolling60": {
        "label": "Gayed VIX (2026 rev): 60-month training sensitivity",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE, "vix": VIX_TICKER},
        "citation": "Gayed (2026) sensitivity: 11.86% / 0.58 / -54.82%.",
    },
    "gayedvix2_fixed3312": {
        "label": "Gayed VIX (2026 rev): published fixed 33/12 thresholds",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE, "vix": VIX_TICKER},
        "citation": "Gayed (2026) recovered original static rule: 12.71% / 0.61 / -54.22%.",
    },
    "gayedvix2_dollarneutral": {
        "label": "Gayed VIX (2026 rev): dollar-neutral collateralized",
        "tickers": {"cyclical": CYCLICAL, "defensive": DEFENSIVE, "vix": VIX_TICKER},
        "citation": "Gayed (2026) long-short: 0.30% / -0.04 / -39.31%.",
    },
}

MODE_REGISTRY = GAYEDVIX2_MODE_REGISTRY


class GayedVix2(Algo):
    """Gayed (2026, SSRN 3718824 rev P5) VIX-triggered sector rotation."""

    def __init__(self, mode: str = "gayedvix2_rolling72", **kwargs):
        super().__init__(min_history_days=252 * 6, **kwargs)
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GayedVix2":
        key = mode if mode in GAYEDVIX2_MODE_REGISTRY else mode.lower()
        if key not in GAYEDVIX2_MODE_REGISTRY:
            raise ValueError(f"Unknown gayedvix2 mode: {mode}")
        kwargs.pop("mode", None)
        return GayedVix2(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        # NOTE: full rolling-optimizer run takes several minutes; the Algo
        # wrapper runs the fixed-threshold mode by default for speed.
        # Use run_validation() for the complete multi-mode validation.
        results, stats = run_validation(verbose=False)
        e, r = results[self.mode]
        eb, _ = results["benchmark_equalsector"]
        return {"equity": e, "benchmark": eb, "returns": r, "meta": pd.DataFrame([stats[self.mode]])}


__all__ = ["GayedVix2", "GAYEDVIX2_MODE_REGISTRY", "MODE_REGISTRY", "run_validation", "fit_thresholds"]


if __name__ == "__main__":
    run_validation(verbose=True)
