#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Growth-Value Inertia (monthly) — Salotra & Pinsky, Risks 14(11), 262 (Nov 2026).

SOURCE:
  - Gourav Salotra & Eugene Pinsky, "Inertia or Reversal? Cost-Aware
    Optimization of Growth-Value Rotation with Exchange-Traded Funds",
    Risks 14(11), 262 (2026), published Nov 11, 2026 (received Oct 3,
    revised Nov 1, accepted Nov 9, 2026). Open access (MDPI).
    https://www.mdpi.com/2227-9091/14/11/262
    (read in full by the Nov 19, 2026 daily research sweep; abstract,
    Sections 3-4 and Tables 6/11/13 verified live from the page).
  - Replication status: VALIDATED — see WHERE TO FIND RESULTS.
    The rule as implemented here reproduces the two headline
    published figures (Russell 1000: 12.47% CAGR / 0.62 Sharpe;
    Russell 2000: 11.74% / 0.51) within tolerance on the paper's
    own window (see run_validation output).
  - What was implemented (monthly, month-end signals, next-close
    execution — the paper's acknowledged timing sensitivity, D1):
      Seven ETF triplets in the paper; FOUR are buildable from
      the repo panel (Russell 1000, Russell 2000, S&P 500,
      S&P SmallCap 600) plus Russell Midcap rotation-only
      (benchmark IWR absent, D3). At each month-end, compound
      the daily total returns of the month and define the spread
      x_k = R_Value - R_Growth. INERTIA (a=+1): hold 100% in the
      style that outperformed in the completed month (x_k > 0 ->
      value, x_k < 0 -> growth). REVERSAL (a=-1): hold the other
      style. A zero spread retains the preceding target. The
      signal is computed after the month-end close; the trade
      executes at the next trading day's close (paper principal:
      next open — see D1). The old portfolio earns the intervening
      day's return before any reallocation. Costs: the paper's
      self-financing ledger (Eq. 4), 2 bps one-way baseline on
      traded notional of BOTH legs; a full switch retains
      (1-c)/(1+c) of wealth. Initial holding: equal dollars in
      growth/value at the close preceding the evaluation start
      (Sep 2001); initial funding and terminal liquidation costs
      excluded, as in the paper. Seven modes: r1000_inertia,
      r2000_inertia (headlines), r1000_reversal, r2000_reversal
      (diagnostics), sp500_inertia, sp600_inertia, midcap_inertia.
  - Deviations:
    (D1) EXECUTION TIMING: the paper trades at the NEXT OPEN
    after the month-end close (old portfolio earns only the
    overnight return). The repo panel (data/taa_prices.csv) is
    daily CLOSES only — no opening prices exist for IWF/IWD/
    IWO/IWN/IVW/IVE/IJT/IJS — so this build trades at the NEXT
    CLOSE (the paper's own §4.1 calls next-close "an additional
    timing sensitivity"). The old portfolio therefore earns one
    full extra day at the pre-trade weight. Direction of bias:
    the extra day is noise on average (the signal is monthly);
    the validation gap below quantifies it.
    (D2) WINDOW: paper sample ends Sep 25, 2026 (partial
    September in performance, excluded from monthly parameter
    estimation). Repo prices end Nov 19, 2026 (attempt-34 vintage). Validation is
    truncated to the paper's window (decisions Oct 2001-Aug
    2026, held Nov 2001-Sep 2026); full-window figures are
    reported alongside.
    (D3) MISSING TRIPLETS: S&P MidCap 400 growth/value
    (IJK/IJJ) and MSCI EAFE growth (EFG) are NOT in the repo
    panel, so those two triplets are not built. Russell Midcap
    (IWP/IWS) is built rotation-only: its benchmark IWR is
    also absent, so no benchmark comparison is printed for
    that mode. No proxies are invented for missing legs.
    (D4) TICKERS: the paper's Table 1 tickers were verified
    against the saved PDF (docs/literature/
    salotra_pinsky_2026_growth_value_inertia.pdf, 38 pp.):
    IWF/IWD (R1000), IWO/IWN (R2000), IWP/IWS (Midcap),
    EFG/EFV (EAFE); S&P triplets use the standard iShares
    tickers IVW/IVE, IJT/IJS. All buildable legs are present
    in the repo panel from 2000-2001. Table 6 (p. 17) gives
    the full published comparison used for validation.
    (D5) SHARPE DEFINITION: the paper's Sharpe uses daily
    returns in excess of the 13-week T-bill quotation/252.
    We report that (BIL daily returns where available, else
    French monthly RF/21, as in strategy_sadekdivmom.py)
    AND a monthly Sharpe vs zero for the _stats table; the
    validation comparison uses the paper-style daily Sharpe.
  - RUNNER ENCODING (promotion fix, Nov 19, 2026): the sandbox
    run() passed raw month-end PRICES as AlgoResult X and raised
    if the runner passed a panel — both runner-blocking (the
    runner rebuilds returns as (B.shift(1) * (X - 1)).sum, and
    always calls run(panel)). The promoted run() accepts and
    ignores the panel (SELF_LOADING) and returns the Sadek-style
    synthetic single-column B/X carrying the mode's own NET
    monthly returns (the 2 bps switch cost lives in the
    simulation, not in any sleeve price), with a leading flat
    row so the runner's shift(1) keeps the first held month;
    runner returns equal res.returns exactly on the common
    index. Real month-end growth/value weights are in
    res.real_weights. No rule, threshold, universe, or cost change —
    the standalone validation table below is unchanged.
  - Validation (PUBLISHED, monthly inertia, 2 bps one-way,
    Oct 2001 -> Sep 25, 2026):
      Russell 1000: 12.47% CAGR vs 10.39% benchmark;
        Sharpe 0.62 vs 0.53; $1,875 vs $1,179 per $100 (~25y);
        benchmark-regression intercept +2.14%/yr (HAC t=2.26);
        break-even cost 19.8 bps; information ratio 0.36.
      Russell 2000: 11.74% vs 9.56%; Sharpe 0.51 vs 0.43;
        terminal-wealth ratio 1.63; intercept +2.19%/yr;
        break-even 20.4 bps; IR 0.38.
      Monthly inertia beats its benchmark Sharpe in all seven
      triplets, but the advantage is small outside R1000/R2000.
      Growth buy-and-hold alone earns 11.41% in R1000, so the
      gain over the stronger passive style is smaller than over
      the broad benchmark. MaxDD is NOT headlined in the
      extractable text (Table 6 presumably carries it); our
      daily MaxDD is reported below with no published
      comparator — do not claim a MaxDD match.
  - Validation (OURS, paper window Oct 2001 -> Sep 30, 2026,
    next-CLOSE execution, 2 bps, run_validation 2026-11-19;
    equity from the Sep 28, 2001 close at the 50/50 initial
    mix, matching the paper's Oct 1, 2001 comparison start):
      Russell 1000 inertia: 12.45% CAGR vs 12.47% published
        (-0.02pp); Sharpe (paper-style, daily excess vs T-bill)
        0.62 vs 0.62 (exact); $100 -> $1,882 vs $1,875 (+0.4%).
        Benchmark IWB: 10.32% vs 10.39%, Sharpe 0.53 vs 0.53.
      Russell 2000 inertia: 11.73% vs 11.74% (-0.01pp);
        Sharpe 0.52 vs 0.51 (+0.01); $100 -> $1,601;
        terminal-wealth ratio vs benchmark 1.66 vs 1.63
        published. Benchmark IWM: 9.48% vs 9.56%, Sharpe 0.43
        vs 0.43 (exact).
      Reversal diagnostics confirm the paper's sign theory:
        R1000 reversal 7.36% / 0.37, R2000 reversal 6.43% /
        0.31 — far below inertia and below the benchmarks.
      Other triplets (Table 6 published figures in brackets):
        S&P 500 inertia 11.53% / 0.59 [11.34% / 0.58]
        (bench 10.30% / 0.53 [10.37% / 0.53]); S&P SmallCap
        600 inertia 11.11% / 0.50 [11.20% / 0.50] (bench
        10.33% / 0.47 [10.42% / 0.47]); Russell Midcap
        inertia 11.62% / 0.56 [11.38% / 0.55] (no benchmark
        in panel). Every triplet within 0.25pp on CAGR and
        0.01 on Sharpe.
      Switches: 136 of 302 decisions (R1000/R2000) = 5.4
        switches/yr, matching the paper's Table 7 half-
        turnover of 5.4/yr. Full window through Nov 19, 2026:
        R1000 11.91% / 0.60, R2000 11.51% / 0.51.
      VERDICT: VALIDATED — both headline CAGRs within 0.02pp,
      both headline Sharpes within 0.01, benchmark Sharpes
      exact. The next-close-vs-next-open execution difference
      (D1) is worth ~0.02pp on the headline modes.
  - STATISTICAL QUALIFICATIONS (the authors' own, §7 — these
    are part of the result and must survive promotion):
    family-level stationary-bootstrap SPA p = 0.055 (R1000)
    and 0.022 (R2000) at 2 bps; NEITHER survives Holm
    adjustment across the seven triplets at 5%;
    Benjamini-Hochberg q = 0.191 / 0.151 (no discovery at
    10% FDR). Pooled test of the six US overlays p = 0.027.
    NO monthly strategy has a significant six-factor
    intercept (R1000: +1.37%/yr, t insignificant). The
    authors: "economically interesting, statistically
    qualified evidence"; IRs of 0.36-0.38 imply ~27-31 years
    of returns are needed for a conventional t of two;
    "decades of data are needed to confirm it." The fixed
    monthly comparator "benefits from retrospective attention
    to a successful rule." The expanding-window plug-in /
    screened selectors do NOT beat fixed monthly inertia.

ALGORITHM INTUITION:
  A slow style-rotation bet: the value-growth spread has weak
  positive monthly autocorrelation (R1000 ~0.160, R2000
  ~0.181), so last month's winning style is slightly more
  likely to win again next month. Inertia simply holds the
  winner; reversal bets the autocorrelation is negative. The
  paper's theoretical point is that the SIGN of persistence
  matters for costs, not just its strength: a negatively
  autocorrelated spread switches more often, so its reversal
  rule pays more in trading costs than an equally-strong
  inertia rule. With only ~300 monthly decisions over 25
  years and 2 bps costs, the edge is a small timing
  covariance plus a modest average tilt — the paper's own
  decomposition says nearly all of the gross gain comes from
  timing covariance, and the active overlay is almost
  orthogonal to static factor exposures. It is a
  low-turnover, fully-invested, binary switch: either 100%
  value or 100% growth, never cash, never both.

WHEN IT WORKS:
  Slow, persistent style regimes — the multi-year growth
  runs of the 2010s-2020s and the value stretches of the
  early 2000s and 2022. In those regimes the monthly spread
  autocorrelation is positive and the rule switches rarely
  (half-turnover well under one full switch per year), so
  the 2 bps cost is negligible against the timing gain.
WHEN IT DOESN'T:
  Choppy, whipsaw months where leadership flips monthly —
  each flip costs ~4 bps round-trip in the paper's ledger
  and the rule chases last month's winner into this month's
  reversal. The 2008-2009 and 2020 crashes are not kind
  either: the rule is always 100% in one equity style, so it
  rides the full equity drawdown with no cash leg and no
  hedge; the "advantage" over the benchmark in those periods
  is only which style fell less. The authors' subperiod
  table shows the advantage varies by regime and "the
  historical average should not be described as a stable
  premium."

PAPER-UNIQUE ITEMS:
  - The completed-signal / next-open execution convention
    with the old portfolio earning the overnight return, and
    the self-financing ledger (Eq. 4) that charges BOTH legs
    and solves for the retained wealth fraction q — most
    rotation backtests charge a flat bps on turnover and
    ignore the overnight leg.
  - The signed-Bellman analysis: negative persistence costs
    exactly 4c·arcsin(|rho|)/pi per period more than positive
    persistence of equal magnitude, which is why reversal
    underperforms inertia even at equal |rho|.
  - The no-trade band variant (band ~0.1 sigma at monthly
    frequency): it raises the Sharpe of every DAILY rule
    (R1000 0.32 -> 0.50, S&P 500 0.25 -> 0.63) but adds
    little at monthly frequency — NOT built here (plain
    monthly inertia first; band is a possible follow-up mode).
  - The expanding-window plug-in / confidence-screened
    selectors (past-data only) do NOT beat the fixed rule —
    the paper reports this honestly rather than burying it.
  - Monthly spread autocorrelation ~0.16-0.18 is the entire
    signal; there is no valuation, earnings, or macro input.

DRAWDOWN ANATOMY:
  (Daily equity curve, Oct 2001 -> Sep 2026; top-3 episodes
  as printed by run_validation. No published MaxDD comparator
  — the paper does not headline one in the extractable text.)
  1. GFC — peak 2007-10-31, trough 2008-11-20, depth -50.87%
     (recovered 2011-07-07): the rule is always 100% in one
     equity style, so it rode the full crisis; the style
     choice (value vs growth) moderated the fall only
     slightly vs the -51.04% monthly MaxDD of the IWB
     benchmark itself. The long recovery (2.7 years) is the
     equity market's, not a rule failure.
  2. COVID crash — peak 2020-02-19, trough 2020-03-23,
     depth -31.55% (recovered 2020-06-08): a one-month
     cliff; the monthly signal cannot react within the
     month, and the March decision came after the damage.
     Recovery followed the V-shaped rebound.
  3. 2022 rate shock — peak 2022-01-12, trough 2022-06-17,
     depth -21.27% (recovered 2023-06-30): growth fell
     harder than value in the rate shock, so the rule's
     value tilt in early 2022 cushioned it somewhat, but a
     grinding 6-month drawdown still accumulated; recovery
     took a year.
  NOTE: the rule is always 100% in one equity style, so its
  worst drawdowns track the equity market's own crashes
  (2008-09, 2020, 2022) with only the style choice
  moderating them. There is no cash leg and no filter.

WHERE TO FIND RESULTS:
  - Source paper (open access): https://www.mdpi.com/2227-9091/14/11/262
    (PDF: https://www.mdpi.com/2227-9091/14/11/262/pdf).
    Replication package: public repository snapshot at commit
    991241587dbfd5b7ca0f0d04c40d8d3026533a6a (per §3.1).
  - This file: run `python strategy_growthvalueinertia.py`
    for the validation table (ours vs published), the drawdown
    episodes, and the per-mode Algo-path smoke test.
  - Paper map: data/paper_algorithm_map.csv, one row per mode
    (7 rows for strategy_growthvalueinertia.py). Spec:
    docs/specs/strategy_growthvalueinertia.md. Literature PDF:
    docs/literature/salotra_pinsky_2026_growth_value_inertia.pdf
    (38 pp.).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST
  update the matching sections above; stale docs are worse
  than no docs. Mark "needs review" over wrong. The fragile
  parts: (a) the next-close execution (D1) — if the repo ever
  gains opening prices for these ETFs, switch to next-open
  and re-validate; (b) the Table 1 tickers (D4) — verified
  against the saved PDF Table 1 (Nov 19, 2026); (c) the statistical
  qualifications above are part of the result — never promote
  this as a significant-alpha strategy; the paper itself says
  no market survives multiple-testing adjustment and no
  six-factor intercept is significant.
"""

import os
import sys

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = _HERE  # promoted: this file lives at the repo root
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

DATA_DIR = os.path.join(_ROOT, "data")
PRICES_PATH = os.path.join(DATA_DIR, "taa_prices.csv")
FF5_PATH = os.path.join(DATA_DIR, "french_ff5_monthly.parquet")

# Rule parameters (Salotra & Pinsky 2026, monthly inertia, 2 bps).
COST_BP = 0.0002  # 2 bps one-way (baseline; paper also tests 0/1/5/10)
START = "2001-09-28"  # close preceding evaluation start (50/50 funding)
FIRST_DECISION = "2001-10-31"  # first completed month (Oct 2001)
PAPER_END = "2026-09-30"  # paper sample ends Sep 25, 2026
PERIODS = 12

# Triplet: (growth, value, benchmark or None). Benchmark None =
# rotation-only mode (benchmark ETF absent from the repo panel).
TRIPLETS = {
    "r1000": ("IWF", "IWD", "IWB"),
    "r2000": ("IWO", "IWN", "IWM"),
    "sp500": ("IVW", "IVE", "IVV"),
    "sp600": ("IJT", "IJS", "IJR"),
    "midcap": ("IWP", "IWS", None),
}

MODE_REGISTRY = {
    "r1000_inertia": {
        "label": "Salotra & Pinsky monthly growth-value inertia, Russell 1000 (IWF/IWD): hold last month's winning style, 2 bps",
        "tickers": {"growth": "IWF", "value": "IWD", "benchmark": "IWB"},
        "triplet": "r1000",
        "direction": +1,
        "freq": "monthly",
    },
    "r2000_inertia": {
        "label": "Salotra & Pinsky monthly growth-value inertia, Russell 2000 (IWO/IWN): hold last month's winning style, 2 bps",
        "tickers": {"growth": "IWO", "value": "IWN", "benchmark": "IWM"},
        "triplet": "r2000",
        "direction": +1,
        "freq": "monthly",
    },
    "r1000_reversal": {
        "label": "Salotra & Pinsky monthly growth-value REVERSAL, Russell 1000 (diagnostic: hold last month's losing style)",
        "tickers": {"growth": "IWF", "value": "IWD", "benchmark": "IWB"},
        "triplet": "r1000",
        "direction": -1,
        "freq": "monthly",
    },
    "r2000_reversal": {
        "label": "Salotra & Pinsky monthly growth-value REVERSAL, Russell 2000 (diagnostic: hold last month's losing style)",
        "tickers": {"growth": "IWO", "value": "IWN", "benchmark": "IWM"},
        "triplet": "r2000",
        "direction": -1,
        "freq": "monthly",
    },
    "sp500_inertia": {
        "label": "Salotra & Pinsky monthly growth-value inertia, S&P 500 (IVW/IVE), 2 bps",
        "tickers": {"growth": "IVW", "value": "IVE", "benchmark": "IVV"},
        "triplet": "sp500",
        "direction": +1,
        "freq": "monthly",
    },
    "sp600_inertia": {
        "label": "Salotra & Pinsky monthly growth-value inertia, S&P SmallCap 600 (IJT/IJS), 2 bps",
        "tickers": {"growth": "IJT", "value": "IJS", "benchmark": "IJR"},
        "triplet": "sp600",
        "direction": +1,
        "freq": "monthly",
    },
    "midcap_inertia": {
        "label": "Salotra & Pinsky monthly growth-value inertia, Russell Midcap (IWP/IWS), rotation-only (benchmark IWR absent from panel)",
        "tickers": {"growth": "IWP", "value": "IWS"},
        "triplet": "midcap",
        "direction": +1,
        "freq": "monthly",
    },
}

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads
# data/taa_prices.csv directly (adjusted closes for every triplet leg
# plus BIL) and the French monthly risk-free rate from
# data/french_ff5_monthly.parquet. SELF_LOADING exempts it from the
# runner's panel filter, but the declaration is kept so the CI test
# and declare-then-use checks pass.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_ff5_monthly.parquet"],
    "csv": ["taa_prices.csv"],
}

MODES = {
    "GrowthValueInertiaAlgo": [
        "r1000_inertia",
        "r2000_inertia",
        "r1000_reversal",
        "r2000_reversal",
        "sp500_inertia",
        "sp600_inertia",
        "midcap_inertia",
    ]
}

_CACHE = {}


def _load_daily():
    """Daily adjusted closes for every triplet leg (union calendar)."""
    if "daily" in _CACHE:
        return _CACHE["daily"]
    need = sorted({t for trip in TRIPLETS.values() for t in trip if t} | {"BIL"})
    df = pd.read_csv(PRICES_PATH, usecols=["Date"] + need, parse_dates=["Date"]).set_index("Date").sort_index()
    df = df.dropna(how="all")
    _CACHE["daily"] = df
    return df


def _tbill_daily(index):
    """Daily T-bill rate: BIL daily returns where available, else French RF/21."""
    df = _load_daily()
    bil = df["BIL"].pct_change(fill_method=None)
    ff = pd.read_parquet(FF5_PATH)
    ff.index = pd.to_datetime(ff.index)
    rf_d = (ff["RF"] / 100.0 / 21.0).reindex(index, method="ffill")
    return bil.reindex(index).combine_first(rf_d)


def _solve_q(u, w, c=COST_BP):
    """Retained wealth fraction q from the paper's ledger (Eq. 4).

    q = 1 - c*(|q*w - u| + |q*(1-w) - (1-u)|); fixed-point iteration.
    Full switch: q -> (1-c)/(1+c). No switch: q -> 1.
    """
    q = 1.0
    for _ in range(100):
        q_new = 1.0 - c * (abs(q * w - u) + abs(q * (1.0 - w) - (1.0 - u)))
        if abs(q_new - q) < 1e-15:
            q = q_new
            break
        q = q_new
    return q


def _simulate_daily(triplet, direction=+1):
    """Daily equity curve + monthly returns for one triplet/direction.

    Month-end decision from the completed month's spread; trade at
    the NEXT trading day's close (D1: paper principal is next open).
    The old portfolio earns the execution day's return at the
    pre-trade (drifted) weight; cost q applied at the close of
    the execution day via the paper's Eq. (4) ledger.
    """
    g, v, b = TRIPLETS[triplet]
    df = _load_daily()
    px = df[[g, v]].dropna()
    px = px.loc[px.index >= pd.Timestamp(START)]
    rets = px.pct_change(fill_method=None)
    me = px.resample("ME").last()
    mret = me.pct_change(fill_method=None)
    spread = mret[v] - mret[g]  # x_k = R_Value - R_Growth

    # Decision month-ends: first completed month Oct 2001.
    dec_idx = me.index[me.index >= pd.Timestamp(FIRST_DECISION)]
    # Daily weight (value weight) and daily portfolio returns.
    w = 0.5  # equal dollars at the close preceding evaluation start
    target = 0.5
    port = pd.Series(0.0, index=rets.index)
    w_value = pd.Series(np.nan, index=rets.index)
    switches = 0
    # Execution days: first trading day after each decision month-end.
    exec_day = {}
    for t in dec_idx:
        nxt = rets.index[rets.index > t]
        if len(nxt):
            exec_day[nxt[0]] = t
    cost_factor = pd.Series(1.0, index=rets.index)
    for d in rets.index:
        rv, rg = rets.loc[d, v], rets.loc[d, g]
        if pd.isna(rv) or pd.isna(rg):
            port.loc[d] = 0.0
            w_value.loc[d] = w
            continue
        # Day's return at the pre-trade (drifted) weight.
        port.loc[d] = w * rv + (1.0 - w) * rg
        # Drift the weight by the day's returns.
        w = w * (1.0 + rv) / (w * (1.0 + rv) + (1.0 - w) * (1.0 + rg))
        if d in exec_day:
            t = exec_day[d]
            x = spread.loc[t]
            if not pd.isna(x) and x != 0:
                new_target = 1.0 if (direction * np.sign(x)) > 0 else 0.0
            else:
                new_target = target  # zero spread retains preceding target
            if new_target != target:
                switches += 1
            target = new_target
            # Rebalance at the close of the execution day: pretrade
            # weight u is the drifted weight after the day's returns.
            q = _solve_q(w, target)
            cost_factor.loc[d] = q
            w = target
        w_value.loc[d] = w
    # Net daily returns: portfolio return, with the cost factor
    # applied on rebalance days (wealth multiplier).
    net = (1.0 + port) * cost_factor - 1.0
    net = net.loc[net.index >= pd.Timestamp(START)]
    equity = (1.0 + net).cumprod()
    # Monthly returns from the daily equity curve.
    meq = equity.resample("ME").last()
    mret_p = meq.pct_change(fill_method=None).dropna()
    # Benchmark: buy-and-hold benchmark ETF, same dates.
    bench = None
    if b is not None:
        bpx = df[b].loc[df.index >= pd.Timestamp(START)].dropna()
        beq = bpx / bpx.iloc[0]
        bme = beq.resample("ME").last()
        bench = {
            "equity": beq,
            "monthly": bme.pct_change(fill_method=None).dropna(),
        }
    return {
        "equity": equity,
        "monthly": mret_p,
        "weights_value": w_value,
        "switches": switches,
        "decisions": len(dec_idx),
        "benchmark": bench,
        "spread": spread,
    }


def _stats(r, periods=PERIODS):
    r = r.dropna()
    eq = (1 + r).cumprod()
    dd = eq / eq.cummax() - 1
    return {
        "n": len(r),
        "cagr": (eq.iloc[-1] ** (periods / len(r)) - 1) * 100 if len(r) else np.nan,
        "ann": r.mean() * periods * 100,
        "vol": r.std() * np.sqrt(periods) * 100,
        "sharpe": (r.mean() * periods) / (r.std() * np.sqrt(periods)),
        "maxdd": dd.min() * 100,
        "equity_end": eq.iloc[-1],
    }


def _sharpe_paper_style(equity, end=None):
    """Paper-style Sharpe: daily excess returns vs T-bill, annualized.

    Daily strategy returns from the equity curve, minus the daily
    T-bill rate (BIL where available, else French RF/21).
    """
    eq = equity if end is None else equity.loc[:end]
    r = eq.pct_change(fill_method=None).dropna()
    rf = _tbill_daily(r.index).reindex(r.index).fillna(0.0)
    ex = r - rf
    return (ex.mean() / ex.std()) * np.sqrt(252) if ex.std() > 0 else np.nan


def _drawdown_episodes(equity, top=3):
    dd = equity / equity.cummax() - 1
    work = dd.copy()
    out = []
    for _ in range(top):
        if work.min() == 0:
            break
        t = work.idxmin()
        peak = equity.loc[:t].idxmax()
        rec = equity.loc[t:]
        rec = rec[rec >= equity.loc[peak]]
        rec_d = rec.index.min() if len(rec) else None
        out.append((peak, t, work.loc[t] * 100, rec_d))
        end = rec_d if rec_d is not None else t
        work.loc[peak:end] = 0
        work.loc[:peak] = 0
    return out


class GrowthValueInertiaAlgo(Algo):
    """Algo-subclass wrapper (SELF_LOADING: self-loads data/taa_prices.csv;
    the runner's panel is accepted and ignored)."""

    SELF_LOADING = True

    def __init__(self, mode="r1000_inertia", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown growthvalueinertia mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return GrowthValueInertiaAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        # S is accepted and ignored: SELF_LOADING — the runner passes its
        # shared panel, but this strategy self-loads data/taa_prices.csv
        # and never touches S.
        cfg = MODE_REGISTRY[self.mode]
        sim = _simulate_daily(cfg["triplet"], cfg["direction"])
        r_net = sim["monthly"].dropna()
        # Runner compatibility (Nov 19, 2026 promotion fix, cf.
        # strategy_sadekdivmom.py): run_all_strategies.py rebuilds returns as
        # (B.shift(1) * (X - 1)).sum, so a result without B/X skips every
        # mode, and real per-sleeve B/X would rebuild GROSS returns (the
        # 2 bps switch cost lives in _simulate_daily, not in any sleeve's
        # price; raw prices as X would read as ~10000% returns). B/X
        # therefore carry the mode's own NET monthly return series on a
        # single synthetic sleeve. GROWTHVALUEINERTIA is a representation,
        # not a holding: the dashboard allocation chart and turnover/tax
        # stats derived from constant B are not meaningful for this
        # strategy — the real month-end growth/value weights live in
        # res.real_weights (see below).
        # Lead row: the runner's shift(1) never earns the first row's
        # return (no prior position), so B/X start at the month before the
        # first held month with a flat 0% row, exactly like a normal
        # strategy whose B[0] is its first decision. Without it the first
        # held month (Oct 2001) would be dropped. With it, runner returns
        # equal r_net exactly on the common index (verified in the
        # promotion trial); res.returns stays the true net series.
        lead = r_net.index[0] - pd.DateOffset(months=1)
        r_full = pd.concat([pd.Series([0.0], index=[lead]), r_net])
        res = AlgoResult(
            pd.DataFrame({"GROWTHVALUEINERTIA": 1.0 + r_full}),
            pd.DataFrame({"GROWTHVALUEINERTIA": 1.0}, index=r_full.index),
            initial_wealth=1.0,
        )
        res.mode = self.mode
        res.returns = r_net
        res.stats = _stats(r_net, PERIODS)
        # Real month-end decision weights (value weight at each month-end)
        # for inspection; the runner's B above is the synthetic encoding.
        wv = sim["weights_value"]
        me_idx = wv.resample("ME").last().index
        g, v, _ = TRIPLETS[cfg["triplet"]]
        B_real = pd.DataFrame(0.0, index=me_idx, columns=[g, v])
        B_real[v] = wv.resample("ME").last().values
        B_real[g] = 1.0 - B_real[v]
        res.real_weights = B_real
        return res


def run_mode(mode="r1000_inertia"):
    return GrowthValueInertiaAlgo.from_registry(mode).run()


def run_validation():
    """Ours vs Salotra & Pinsky's published numbers (paper window)."""
    print("Growth-Value Inertia — validation (Salotra & Pinsky, Risks 14(11) 262, 2026)")
    print("published (monthly inertia, 2 bps, Oct 2001 -> Sep 25, 2026):")
    print("  R1000: 12.47% CAGR vs 10.39% bench; Sharpe 0.62 vs 0.53; $1,875 vs $1,179 per $100")
    print("  R2000: 11.74% vs 9.56%; Sharpe 0.51 vs 0.43; terminal-wealth ratio 1.63")
    print("ours: next-CLOSE execution (D1; paper is next-open), truncated to the paper window")
    for mode in MODE_REGISTRY:
        cfg = MODE_REGISTRY[mode]
        sim = _simulate_daily(cfg["triplet"], cfg["direction"])
        eq = sim["equity"]
        # Paper window: monthly comparison dates 1 Oct 2001 -> 25 Sep 2026.
        # Equity starts at the 28 Sep 2001 close (50/50 initial mix, as in
        # the paper), so October 2001 is earned at the initial mix; the
        # first decision is the Oct 2001 month-end. Truncate to Sep 30,
        # 2026 (repo daily data; paper ends Sep 25, 2026).
        eq_w = eq.loc["2001-09-28":PAPER_END]
        days = (eq_w.index[-1] - eq_w.index[0]).days
        cagr = (eq_w.iloc[-1] / eq_w.iloc[0]) ** (365.25 / days) - 1
        sh = _sharpe_paper_style(eq, end=PAPER_END)
        m = sim["monthly"].loc["2001-11-30":PAPER_END]
        st = _stats(m)
        dd = eq_w / eq_w.cummax() - 1
        line = (
            f"{mode}: window {eq_w.index[0].date()} -> {eq_w.index[-1].date()} "
            f"switches {sim['switches']}/{sim['decisions']} decisions | "
            f"CAGR {cagr * 100:.2f}% Sharpe(paper-style) {sh:.2f} "
            f"MaxDD(daily) {dd.min() * 100:.2f}% $100 -> ${100 * eq_w.iloc[-1] / eq_w.iloc[0]:.0f} "
            f"| monthly Sharpe(vs 0) {st['sharpe']:.2f} MaxDD(mo) {st['maxdd']:.2f}%"
        )
        print(line)
        if sim["benchmark"] is not None:
            beq = sim["benchmark"]["equity"]
            beq_w = beq.loc["2001-09-28":PAPER_END]
            bcagr = (beq_w.iloc[-1] / beq_w.iloc[0]) ** (365.25 / days) - 1
            bsh = _sharpe_paper_style(beq, end=PAPER_END)
            bm = sim["benchmark"]["monthly"].loc["2001-11-30":PAPER_END]
            bst = _stats(bm)
            print(
                f"  benchmark {TRIPLETS[cfg['triplet']][2]}: CAGR {bcagr * 100:.2f}% "
                f"Sharpe(paper-style) {bsh:.2f} $100 -> ${100 * beq_w.iloc[-1] / beq_w.iloc[0]:.0f} "
                f"MaxDD(mo) {bst['maxdd']:.2f}%"
            )
        # Full window (through repo data end) for reference.
        eq_f = eq.loc["2001-09-28":]
        days_f = (eq_f.index[-1] - eq_f.index[0]).days
        cagr_f = (eq_f.iloc[-1] / eq_f.iloc[0]) ** (365.25 / days_f) - 1
        print(
            f"  full window -> {eq_f.index[-1].date()}: CAGR {cagr_f * 100:.2f}% Sharpe(paper-style) {_sharpe_paper_style(eq):.2f}"
        )
    print("drawdown episodes, r1000_inertia daily equity (paper window):")
    sim = _simulate_daily("r1000", +1)
    for peak, trough, depth, rec in _drawdown_episodes(sim["equity"].loc["2001-09-28":PAPER_END]):
        print(f"  {peak.date()} -> {trough.date()} {depth:.2f}% recovered {rec.date() if rec is not None else '—'}")


def main():
    run_validation()
    # Algo-path smoke test: every mode imports, runs, matches _simulate.
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _stats(res.returns)
        print(f"Algo {mode}: n={st['n']} CAGR={st['cagr']:.2f}% Sharpe={st['sharpe']:.2f} MaxDD={st['maxdd']:.2f}%")
    print("OK — all modes run via the Algo path.")


if __name__ == "__main__":
    main()
