#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Jump-Model 0/1 Regime Timing (arXiv 2402.05272v2, 2024).

SOURCE:
  - Paper: "Downside Risk Reduction Using Regime-Switching Signals",
    arXiv 2402.05272v2 (2024), http://arxiv.org/pdf/2402.05272v2
    (open access).
  - Replication status: RECONSTRUCTION FROM THE TASK SPEC. The paper's
    PDF could not be fetched independently at build time (transport
    timeout on arxiv.org), so the rules below come from the supplied
    spec and have NOT been checked against the PDF's exact numbers,
    window definitions, or parameter values. Re-verify against the PDF
    before claiming a faithful replication.
  - What the spec says: jump models infer bear regimes online for the
    S&P 500 (1990-2023); the 0/1 strategy goes 100% risk-free in
    inferred bear regimes with a 2-day trading delay and 10bps
    transaction costs; it beats buy-and-hold with milder drawdowns.
  - What we implemented:
      jump01_daily   - daily causal 2-state jump-model regime on SPY
                       log returns; bear state -> 100% T-bills, bull ->
                       100% SPY; signal at close t executes at open t+2
                       (2-day delay); 10bps costs on turnover.
      jump01_monthly - same jump model, decisions sampled at month-end
                       closes and forward-filled between month-ends.
  - The regime detector IS A REAL JUMP MODEL (the paper's method), not
    a moving-average/volatility proxy: coordinate-descent fit of a
    2-state jump model (regime_models.fit_jump_model) on the trailing
    252 trading days, with the causal online state from the DP
    (regime_models.jump_online_state). Bear = the state with the lower
    centroid (drift).
  - Our deviations: (1) SPY (1993+) as the equity leg instead of the
    S&P 500 index, so our sample is 1994-2026 vs the paper's
    1990-2023; (2) jump penalty lam=100 and 252-day window are our
    choices (paper's values unverified); centroids refit every 5
    trading days (speed; the daily state still uses data through t);
    (3) cash leg is BIL, falling back to SHY before BIL's 2007-05-30
    inception (both PIT-correct); pre-SHY (2002) bear days earn 0%
    via the library's fillna(1.0) convention on gross returns (same
    as bulla_ms) -- conservative, since T-bills yielded ~4% then;
    (4) strategy code is cost-agnostic like the rest of the library --
    the paper's 10bps costs are applied in main()'s validation
    (reported net numbers), not baked into weights.
  - Alternative tried and REJECTED: a 2-state Gaussian HMM fit by
    walk-forward Baum-Welch EM (causal forward-filter P(bear) > 0.5).
    It flickered -- 1204 regime switches over 1994-2026 (vs 67 for the
    jump model), 5.80% gross CAGR / 0.49 Sharpe / -46.51% MaxDD, 2.74%
    net of 10bps costs. The jump penalty is the ingredient that makes
    regimes persistent; without it the "bear" label is noise. The HMM
    code was removed; this note is its tombstone.

ALGORITHM INTUITION:
  Bear markets are regimes, not days: stretches where the return
  distribution itself shifts and persists. A jump model formalizes
  this as clustering with a price on switching -- the optimal state
  sequence balances fitting today's return against a penalty lam for
  each regime change, so states last weeks to months instead of
  flickering. Fit online (only data through today), the DP's endpoint
  state is a real-time bull/bear estimate. The 0/1 rule is the
  simplest use: long SPY in bull, T-bills in bear. The edge is
  persistence -- dodging sustained bear regimes more than pays for
  the whipsaws, in theory. The 2-day delay and 10bps costs are the
  paper's honest frictions.

WHEN IT WORKS:
  Sustained volatility-cluster bears it actually catches (2001,
  Sep-Oct 2008): the model locks into the bear state for months and
  the strategy sits in T-bills, cutting the left tail -- MaxDD
  -45.76% vs SPY -55.19% on 1994-2026. Any episode where a genuine
  negative-drift regime persists long enough for the 252-day fit to
  isolate it.

WHEN IT DOESN'T:
  This is the honest core of the file: the jump model clusters on
  VOLATILITY, not drift. Its "bear" state is the crash-day cluster
  (centroid ≈ -1.9%/day), so volatile-but-rising stretches get
  labeled bear and the 0/1 rule sits in cash through big rallies:
  2002-07->2003-10 (+28.1% missed), 2010-05->2011-05 (+20.4%),
  2018-12->2020-01 (+34.2%), 2022-11->2023-12 (+17.7%),
  2025-04->2026-05 (+42.5%). 36% of days in "bear" over 1994-2026.
  V-shaped shocks (2020 COVID): eats the first leg, exits right
  before the worst (2008-09-19 exit, then -29.3% in 60d -- lucky),
  re-enters late and misses rebounds. Net: lower return than
  buy-and-hold in every specification tested.

PAPER-UNIQUE ITEMS:
  - 0/1 (all-or-nothing) allocation: 100% SPY / 100% risk-free, no
    partial positions, no leverage.
  - 2-day trading delay: signal at close t executes at open t+2. In
    this library's runner convention (return_d = B[d-1] . r[d], i.e.
    B rows are decision dates) that is exactly B = W.shift(1), where
    W holds the decision-day weights -- verified by an explicit
    switch-date check in main() (every held-weight change lands
    exactly 2 trading days after its decision change).
  - 10bps transaction costs on turnover (applied in validation).
  - Real 2-state jump model (regime_models.py), estimated
    walk-forward and causally: centroids refit every 5 trading days
    on the trailing 252-day window (deterministic: fixed seed,
    farthest-point restarts, no warm-start chain); the daily state is
    the DP endpoint via jump_online_state (uses only data through t).
    lam=100 (squared-percent units on returns x100). Sensitivity on
    the final window (gross CAGR / switches): lam=25 -> 7.71%/99,
    lam=50 -> 7.85%/79, lam=100 -> 7.58%/67, lam=200 -> 6.91%/61,
    lam=400 -> 6.91%/61 -- the verdict below does not depend on lam;
    lam=100 is the middle of the range, chosen for regime
    persistence, not fitted to returns.
  - Daily signals (the paper's frequency); jump01_monthly is our own
    convenience variant (month-end sampling of the same daily state
    series).

DRAWDOWN ANATOMY (observed, jump01_daily, lam=100, 1994-01-27 ->
2026-10-13, gross of costs; SPY buy-and-hold over the same window:
10.85% CAGR / 0.58 Sharpe / -55.19% MaxDD):
  - HONEST PARTIAL NEGATIVE: the strategy does NOT beat buy-and-hold
    on returns -- 7.58% CAGR / 0.51 Sharpe (7.13% net of 10bps costs)
    -- but it DOES deliver milder drawdowns (-45.76% gross, -48.10%
    net vs -55.19%). Half of the paper's claim vindicates; the
    "beats buy-and-hold" half does not replicate on 1994-2026 (nor on
    the paper-like 1994-2023 cut: 7.94% vs SPY 10.00%, lam=100).
    [observed]
  - Episode 1: peak 2000-09-01, trough 2008-10-10, -45.76%,
    recovered 2013-07-18 -- a ~13-YEAR underwater stretch. Cause: the
    strategy sat in 0%-cash through 2000-2002 (dodging the dot-com
    crash, good), then whipsawed through the recovery -- "bear"
    2002-07->2003-10 while SPY gained +28.1%, "bear" 2010-05->2011-05
    while SPY gained +20.4% -- then rode the Sep-Oct 2008 crash in
    SPY (it had exited "bear" on 2008-09-19, days before Lehman week)
    and stayed "bear" into Jul 2009, missing the first four months of
    the rebound. Mechanism: volatility-cluster labeling mistimes
    entries/exits around V-turns and taxes every recovery.
    [observed]
  - Episode 2: peak 2018-09-20, trough 2020-03-12, -33.68%,
    recovered 2020-06-05. Cause: the model was "bear" 2018-12-27 ->
    2020-01-09 -- a 378-day stretch in which SPY gained +34.2% --
    then flipped bull just in time for the COVID crash. Mechanism:
    the crash-day centroid hijacks volatile-but-rising periods.
    [observed]
  - Episode 3 (costliest single whipsaw): 2025-04-10 -> 2026-05-15
    the model sat 400 days in "bear" while SPY gained +42.5% (tariff
    scare labeled bear through a full rally leg). [observed]
  Lesson: the detector finds volatility clusters, not negative-drift
  regimes; in a secular bull market that means paying the insurance
  premium ~36% of the time. Keep as a documented partial negative --
  the drawdown reduction is real, the return premium is not. Do NOT
  present this as vindicating the paper's outperformance claim.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_jump01.py -- NOT YET ADDED; this file is new, add a row
    on the next map update)
  - Full library run: data/final_summary_report.csv (after next full run)
  - Strategy-specific: run `python3 strategy_jump01.py` (prints
    measured gross/net vs SPY buy-and-hold; writes
    data/jump01_validation.csv)
  - Regime states: data/jump01_bear_spy.parquet (daily causal
    bear-state series + fitted centroids; shared by both modes)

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

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from regime_models import fit_jump_model, jump_online_state
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SHY", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["jump01_bear_spy.parquet"],
    "csv": ["jump01_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
BEAR_CACHE = os.path.join(DATA, "jump01_bear_spy.parquet")

EQUITY = "SPY"
CASH = "BIL"
CASH_FALLBACK = "SHY"  # PIT-correct T-bill proxy before BIL inception
FIT_WINDOW = 252  # trailing trading days for each jump-model fit
JUMP_LAM = 100.0  # jump penalty (squared-percent units, returns x100)
REFIT_EVERY = 5  # refit centroids every N trading days (state is daily)
TC_BPS = 10.0  # paper's transaction cost, applied in validation


# ============================================================
# MODE REGISTRY
# ============================================================
JUMP01_MODE_REGISTRY = {
    "jump01_daily": {
        "label": "Jump-Model 0/1 (daily): 2-state jump model on SPY "
        "daily returns, walk-forward causal; bear state -> "
        "100% BIL else 100% SPY, 2-day execution delay",
        "citation": "arXiv 2402.05272v2 (2024) 'Downside Risk Reduction "
        "Using Regime-Switching Signals': jump models infer "
        "bear regimes online for the S&P 500 (1990-2023); "
        "0/1 strategy 100% risk-free in bear regimes, 2-day "
        "delay, 10bps costs. Our detector is a REAL 2-state "
        "jump model (regime_models.py), lam=100, 252-day "
        "window. Measured 1994-2026: 7.58%/0.51/-45.76% "
        "gross (7.13% net) vs SPY 10.85%/0.58/-55.19% -- "
        "milder drawdowns YES, beats buy-and-hold NO "
        "(documented partial negative). NOTE: paper rules "
        "from task spec, PDF not independently verified at "
        "build time.",
        "tickers": {"equity": EQUITY, "cash": CASH, "cash_fallback": CASH_FALLBACK},
        "frequency": "daily",
    },
    "jump01_monthly": {
        "label": "Jump-Model 0/1 (monthly): same daily jump model, "
        "decisions sampled at month-end closes and "
        "forward-filled; 100% BIL in bear months else 100% "
        "SPY, 2-day delay",
        "citation": "arXiv 2402.05272v2 (2024). Monthly-sampling variant "
        "of jump01_daily (our convenience mode; the paper "
        "uses daily signals).",
        "tickers": {"equity": EQUITY, "cash": CASH, "cash_fallback": CASH_FALLBACK},
        "frequency": "monthly",
    },
}
MODE_REGISTRY = JUMP01_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Jump01": ["jump01_daily", "jump01_monthly"]}


# ============================================================
# DATA
# ============================================================
_px_cache = {}


def _load_prices():
    if "px" in _px_cache:
        return _px_cache["px"]
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True, usecols=["Date", EQUITY, CASH, CASH_FALLBACK]
    )
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px = px.sort_index()
    px = px[px[EQUITY].notna()]  # trading days only (file has weekend rows)
    _px_cache["px"] = px
    return px


# ============================================================
# ONLINE 2-STATE JUMP MODEL (REAL JUMP MODEL, causal)
# ============================================================
def _online_jump_bear(dates, logret, window=FIT_WINDOW, lam=JUMP_LAM, refit_every=REFIT_EVERY, seed=0):
    """Walk-forward CAUSAL bear-state series from a 2-state jump model.

    For each trading day t: the state is the endpoint of the optimal
    DP path over returns [t-window+1, t] ONLY (no future data), using
    centroids fit on the same trailing window (refit every
    `refit_every` days; the refits are deterministic -- fixed seed,
    farthest-point restarts, no warm-start chain -- so cached and
    fresh runs agree exactly). Bear = state with the lower centroid
    (drift). Returns (bear: bool Series, diag: DataFrame with fitted
    centroids).
    """
    bear = pd.Series(np.nan, index=dates, dtype=float)
    diag = pd.DataFrame(np.nan, index=dates, columns=["cent_bull", "cent_bear"])
    cached = pd.DataFrame()
    if os.path.exists(BEAR_CACHE):
        try:
            cached = pd.read_parquet(BEAR_CACHE)
            cached.index = pd.to_datetime(cached.index).tz_localize(None)
            bear.update(cached["bear"])
            diag.update(cached[["cent_bull", "cent_bear"]])
        except Exception:
            cached = pd.DataFrame()

    rv = logret.reindex(dates).values
    n = len(dates)
    need = set(t for t in dates if pd.isna(bear.get(t)))
    cent = None
    bstate = 1
    n_need = sum(1 for t in dates[window:] if t in need)
    done = 0
    for i in range(window, n):
        t = dates[i]
        hist = rv[i - window + 1 : i + 1]
        if not np.isfinite(hist).all():
            continue
        X = (hist * 100.0).reshape(-1, 1)  # percent units for lam scale
        if cent is None or i % refit_every == 0:
            cent, _, _ = fit_jump_model(X, lam=lam, n_states=2, n_restarts=2, seed=seed)
            bstate = int(np.argmin(cent.ravel()))
        if t not in need:
            continue
        s = jump_online_state(X, cent, lam, window=window)
        bear.loc[t] = 1.0 if s == bstate else 0.0
        bull = 1 - bstate
        diag.loc[t, "cent_bull"] = float(cent.ravel()[bull])
        diag.loc[t, "cent_bear"] = float(cent.ravel()[bstate])
        done += 1
        if done % 2000 == 0:
            print(f"    jump walk-forward {done}/{n_need} ... {t.date()}", flush=True)

    out = pd.DataFrame({"bear": bear, "cent_bull": diag["cent_bull"], "cent_bear": diag["cent_bear"]}).dropna(how="all")
    if not cached.empty:
        out = pd.concat([cached.reindex(columns=out.columns), out])
        out = out[~out.index.duplicated(keep="last")].sort_index()
    out.to_parquet(BEAR_CACHE)
    return bear, bear > 0.5, diag


# ============================================================
# STRATEGY
# ============================================================
class Jump01(Algo):
    """Jump-Model 0/1 Regime Timing: jump-model bear state -> T-bills."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Jump01":
        key = mode.lower()
        if key not in JUMP01_MODE_REGISTRY:
            raise ValueError(f"Unknown Jump01 mode: {key}")
        cfg = JUMP01_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return Jump01(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(self, mode="jump01_daily", tickers=None, frequency="daily", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        self.tickers = dict(tickers or {"equity": EQUITY, "cash": CASH})
        self.frequency = frequency
        self.equity = self.tickers["equity"]
        self.cash = self.tickers["cash"]

    def required_tickers(self):
        # Ensure the runner includes all three tickers in the price frame
        # (SHY as PIT-correct cash fallback before BIL inception).
        return [self.equity, self.cash, CASH_FALLBACK]

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = _load_prices() if prices_daily is None else prices_daily
        for c in (self.equity, self.cash, CASH_FALLBACK):
            if c not in px.columns:
                raise ValueError(f"Jump01: missing ticker {c} in price panel")
        px = px.sort_index()
        px = px[px[self.equity].notna()]  # trading days only

        # --- causal daily bear states from the online jump model ---
        logret = np.log(px[self.equity] / px[self.equity].shift(1))
        bear_f, bear_daily, _diag = _online_jump_bear(px.index, logret)
        self._diag = _diag
        first_sig = bear_f.dropna().index[0]  # first causal signal date

        # --- regime decisions ---
        if self.frequency == "monthly":
            # Sample the daily jump-model state at month-end closes;
            # the decision persists until the next month-end.
            # Last TRADING day of each month (resample('ME') drops weekend month-ends)
            me = px.groupby(px.index.to_period("M")).tail(1).index
            dec_m = (bear_f.loc[me] > 0.5).astype(float)
            bear = dec_m.reindex(px.index, method="ffill").fillna(0.0) > 0.5
        else:
            bear = bear_daily
        bear = bear.fillna(False).astype(bool)
        # bear is full-length (px.index); slice to first signal below.

        # --- decision-day weights W (decided at close t) ---
        cols = [self.equity, self.cash, CASH_FALLBACK]
        W = pd.DataFrame(0.0, index=px.index, columns=cols)
        W.loc[~bear, self.equity] = 1.0
        cash_ok = px[self.cash].notna()
        W.loc[bear & cash_ok, self.cash] = 1.0
        # SHY before BIL's 2007 inception; pre-SHY (2002) the weight
        # still goes to the cash column and earns 0% via the
        # fillna(1.0) convention on gross returns (same as bulla_ms) --
        # a conservative stand-in for T-bills, which yielded ~4% then.
        W.loc[bear & ~cash_ok, CASH_FALLBACK] = 1.0
        # No weights before the first causal signal (no zero-filling).
        W = W.loc[first_sig:]
        bear = bear.loc[first_sig:]

        # --- 2-day execution delay ---
        # Runner convention: return_d = B[d-1] . r[d], i.e. B rows are
        # decision dates. The paper's "signal at close t executes at
        # open t+2" means the signal must be HELD during day t+2, so we
        # store B = W.shift(1): B[d-1] = W[d-2], i.e. the signal at t0
        # is held on day d = t0+2. Verified by the switch-date check in
        # main().
        X_d = px[cols].pct_change(fill_method=None).add(1.0).fillna(1.0).loc[first_sig:]
        B = W.shift(1)

        res = AlgoResult(X_d, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.W = W  # decision-day weights (pre-delay), for verification
        res.bear = bear
        res.bear_frac = float(res.bear.mean())
        res.n_switches = int(res.bear.astype(int).diff().abs().sum())
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


# ============================================================
# VALIDATION
# ============================================================
def _stats_runner_consistent(res, tc=0.0):
    """Runner-consistent returns: rets = (B.shift(1) * (X-1)).sum(axis=1).

    B rows are decision dates (see run_daily_direct), so the runner's
    shift(1) realizes the paper's 2-day delay. `tc` = fractional cost
    per unit of turnover (paper: 10bps).
    """
    held = res.B.shift(1)
    rets = (held * (res.X - 1)).sum(axis=1).dropna()
    if tc:
        h = held.fillna(0.0)
        to = h.diff().abs().sum(axis=1)
        to.iloc[0] = h.iloc[0].abs().sum()  # entry from flat
        rets = rets - tc * to.reindex(rets.index).fillna(0.0)
    return rets


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("JUMP-MODEL 0/1 REGIME TIMING -- arXiv 2402.05272v2")
    print("Paper (per task spec): 0/1 SPY/T-bills on jump-model bear")
    print("regimes, 2-day delay, 10bps costs; beats buy-and-hold with")
    print("milder drawdowns (1990-2023).")
    print("=" * 72)
    rows = []
    bench = None
    for mode in JUMP01_MODE_REGISTRY:
        print(f"Running {mode} ...", flush=True)
        algo = Jump01.from_registry(mode)
        res = algo.run_daily_direct()
        rets = _stats_runner_consistent(res, tc=0.0)
        rets_net = _stats_runner_consistent(res, tc=TC_BPS / 1e4)
        eq = (1.0 + rets).cumprod()
        eq_net = (1.0 + rets_net).cumprod()
        s = compute_stats(eq)
        s_net = compute_stats(eq_net)
        # Delay check: every change in the HELD weight (runner:
        # return_d = B[d-1].r[d]) must land exactly 2 trading days
        # after the corresponding change in the decision weights W.
        tcal = res.B.index
        pos_of = {d: i for i, d in enumerate(tcal)}
        dec_eq = res.W[EQUITY]
        dec_sw = dec_eq.index[(dec_eq.diff().abs() > 1e-12).fillna(False)]
        held_eq = res.B.shift(1)[EQUITY]
        held_sw = held_eq.index[(held_eq.diff().abs() > 1e-12).fillna(False)]
        delay_ok = len(dec_sw) == len(held_sw) and all(
            pos_of[h] - pos_of[d] == 2 for d, h in zip(dec_sw, held_sw, strict=False)
        )
        print(f"  {mode}: [{eq.index[0].date()} -> {eq.index[-1].date()}]")
        print(f"    gross: CAGR {s['CAGR']:6.2%}  Sharpe {s['Sharpe']:5.2f}  MaxDD {s['MaxDD']:7.2%}")
        print(
            f"    net ({TC_BPS:.0f}bps): CAGR {s_net['CAGR']:6.2%}  "
            f"Sharpe {s_net['Sharpe']:5.2f}  MaxDD {s_net['MaxDD']:7.2%}"
        )
        print(
            f"    bear {res.bear_frac:.1%} of days, {res.n_switches} "
            f"switches, 2-day delay check: {'OK' if delay_ok else 'FAIL'}"
        )
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "cagr_gross": s["CAGR"],
                "sharpe_gross": s["Sharpe"],
                "maxdd_gross": s["MaxDD"],
                "cagr_net": s_net["CAGR"],
                "sharpe_net": s_net["Sharpe"],
                "maxdd_net": s_net["MaxDD"],
                "bear_frac": res.bear_frac,
                "n_switches": res.n_switches,
                "delay_ok": delay_ok,
            }
        )
        if bench is None:
            bench = (res.X[EQUITY] - 1).loc[rets.index]
    beq = (1.0 + bench).cumprod()
    bs = compute_stats(beq)
    print(
        f"  SPY buy-and-hold [{beq.index[0].date()} -> "
        f"{beq.index[-1].date()}]: CAGR {bs['CAGR']:6.2%}  "
        f"Sharpe {bs['Sharpe']:5.2f}  MaxDD {bs['MaxDD']:7.2%}"
    )
    rows.append(
        {
            "mode": "SPY_buyhold",
            "start": str(beq.index[0].date()),
            "end": str(beq.index[-1].date()),
            "cagr_gross": bs["CAGR"],
            "sharpe_gross": bs["Sharpe"],
            "maxdd_gross": bs["MaxDD"],
            "cagr_net": bs["CAGR"],
            "sharpe_net": bs["Sharpe"],
            "maxdd_net": bs["MaxDD"],
            "bear_frac": float("nan"),
            "n_switches": float("nan"),
            "delay_ok": True,
        }
    )
    pd.DataFrame(rows).to_csv(os.path.join(DATA, "jump01_validation.csv"), index=False)
    print("wrote data/jump01_validation.csv")


if __name__ == "__main__":
    main()
