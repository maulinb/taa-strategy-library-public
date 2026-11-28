#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Wei Dai, Xing Hong, Robert C. Merton & Mathieu Pellerin
    (2025), "Forecasting and Managing Volatility: An S&P 500 Case
    Study", Journal of Investment Management 23(1); 2025 Harry
    Markowitz Award Special Distinction. Award announcement saved at
    docs/literature/dai_hong_merton_pellerin_targetvol_2024_abstract.html.
    Key paper findings (per JOIM): daily + intraday data 1997-2023;
    lower forecast errors do NOT necessarily give more stable
    strategy volatility; simpler forecasts (fewer parameters, IV +
    historical) give effective vol control with lower turnover;
    viable under realistic costs, delays, and rebalancing
    constraints.
  - Status: LABELED RECONSTRUCTION from the paper's stated design:
    practical target-volatility strategies on the S&P 500 testing
    simple volatility forecasts (realized, implied/VIX, and
    combinations), with implementation delay and transaction costs.
  - What we implemented (daily, T+1 implementation lag):
      Target vol = 10% annualized. Each day, forecast next-day vol
      via (a) trailing 21-row realized vol, (b) VIX/100 (implied,
      annualized), (c) 50/50 combination; position =
      target/forecast, capped at 2x, remainder in BIL. Rebalanced
      daily with 5bp one-way costs on the SPY-leg weight change.
      The T+1 lag means today's close signal drives tomorrow's
      exposure (the paper's "implementation delay").
  - Paper claims tested: viability (positive risk-adjusted
    performance) AFTER costs and delays; comparison of forecast
    variants.
  - Validation (sandbox build, 2026-10-18, SPY/BIL daily, T+1, 5bp
    costs; recalibration ledger 2026-10-22, row targetvol):
      targetvol_rv    8.41%/0.61/-25.33% (vol 11.31%, TO 9.2x/yr);
      targetvol_iv    5.67%/0.65/-23.05% (vol 6.92%);
      targetvol_combo 6.88%/0.66/-23.64% (vol 8.29%);
      spy_bh         10.64%/0.54/-55.19% (vol 17.28%).
    VERDICT: VALIDATED on viability. All three target-vol variants
    deliver higher Sharpe (0.61-0.66 vs 0.54) at roughly half the
    MaxDD after costs and T+1 delay. Consistent with the paper:
    simplest (RV) has the best CAGR; IV undershoots the 10% target
    (6.92% realized vol — the VIX variance-risk premium: implied >
    realized on average, so the book is under-invested); combo lands
    closest to target (8.29%). Lower forecast error != tighter vol
    control.
  - PROMOTION (2026-10-22, at Maulin's direction — the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_targetvol.py to this root
    file. Promotion changes are plumbing only — no rule, threshold,
    or universe changes:
    (1) data loads from data/taa_prices.csv via ensure_cache
        (already registered in data/ensure_cache.py, builder
        data/pull_taa_prices.py — the identical file the sandbox
        read); SELF_LOADING + DATA_SOURCES declared; per-mode
        "tickers" dicts kept from the sandbox registry;
    (2) from_registry copies the registry dict (.copy(), incl. the
        nested tickers dict);
    (3) the panel index is de-duplicated and normalized to
        datetime64[ns] at load;
    (4) RUNNER ENCODING for the three target-vol modes only: the
        runner recomputes returns from B/X and has no per-day cost
        term, so each cost mode returns a synthetic single-column
        B/X (B = 1.0, X = 1 + net daily return) whose
        runner-recomputed returns reproduce the standalone net
        equity lagged one panel row (techrot/etfrot precedent);
        the real SPY/BIL decision weights are in res.weights and
        tax stats are not meaningful for those modes. spy_bh (no
        costs) returns the real B/X unchanged;
    (5) MONTH-END HANDLING: not applicable — and explicitly
        compliant. This is a DAILY strategy: there is no
        resample("ME"), no calendar month-end label, and no monthly
        rebalance anywhere in the sandbox or this file, so the
        AGENT_PROCEDURES S2.2 last-trading-day rule has nothing to
        act on. No month-end fix was needed or applied.
    (6) RUNNER STATS CONVENTION (verified 2026-10-22): the scoped
        runner (data/final_summary_report.strategy_targetvol.csv)
        printed targetvol_rv 8.46%/0.75/-25.33%, targetvol_iv
        5.69%/0.82/-23.05%, targetvol_combo 6.90%/0.83/-23.64%,
        spy_bh 10.71%/0.62/-55.19% — vs the standalone figures
        below (8.50%/0.61, 5.71%/0.65, 6.93%/0.66, 10.71%/0.54).
        CAGR reconciles within 0.04pp and MaxDD is identical, but
        the runner Sharpe (0.75/0.82/0.83, spy_bh 0.62) is NOT the
        standalone Sharpe (0.61/0.65/0.66, spy_bh 0.54) — it is
        CAGR/vol under the utils_plotting convention: the runner
        delegates to utils_plotting.compute_stats, whose Sharpe =
        CAGR / vol (vol = std of daily returns x sqrt(252), in
        utils_plotting.annualized_vol_and_sharpe) and whose CAGR
        is calendar-annualized ((last-first).days/365.25) — NOT
        the standalone mean/std Sharpe. CAGR/vol reproduces each
        printed Sharpe exactly from the CSV (rv
        0.084643/0.113115 = 0.748289; iv 0.056874/0.069230 =
        0.821527; combo 0.068952/0.082918 = 0.831573; spy_bh
        0.107137/0.172785 = 0.620060). Do not read the runner
        Sharpe as the validation Sharpe. The CI test's
        encoded-equity simulation, scored under the STANDALONE
        stats convention, is the check that reproduces Sharpe
        identically to 2dp (CAGR within 0.04pp, MaxDD exact) —
        that statement does not describe the runner's own printed
        Sharpe.
    Measured, ROOT build (current cache, 2007 -> 2026-10-22; the
    sandbox formula and stats convention, reproduced exactly):
      targetvol_rv    8.50%/0.61/-25.33% (vol 11.31%, TO 9.1x/yr)
      targetvol_iv    5.71%/0.65/-23.05% (vol 6.92%, TO 5.7x/yr)
      targetvol_combo 6.93%/0.66/-23.64% (vol 8.29%, TO 5.5x/yr)
      spy_bh         10.71%/0.54/-55.19% (vol 17.28%)
    The small drift vs the 2026-10-18 sandbox validation (+0.04 to
    +0.09pp CAGR) is data vintage (three more trading days plus
    cache refresh), not a promotion change: the sandbox file re-run
    on the same cache prints the identical root numbers.

ALGORITHM INTUITION:
  Target-vol is the practitioner's vol timing: hold
  target/forecast_vol in the index so the portfolio's vol stays
  near target. When markets are calm the forecast is low and the
  book levers up (capped at 2x); when vol spikes the book cuts
  exposure mechanically, before any view on direction. The paper's
  question is practical — which simple forecast (backward-looking
  realized, forward-looking VIX, or a blend) survives the frictions
  of real trading: costs, a one-day implementation delay, and
  daily rebalancing? The bet is that volatility is persistent
  enough that yesterday's vol estimate sizes today's risk better
  than a constant 100% equity weight does.

WHEN IT WORKS:
  Persistent vol regimes where the forecast is informative — the
  strategy harvests the equity premium at controlled vol. The GFC
  is the designed case: as realized/implied vol exploded in late
  2008 the weight collapsed (to ~0.11 at the Mar-2020-style extreme;
  the GFC path is analogous), and the family's worst drawdown is
  roughly half of buy-and-hold's (-23% to -25% vs -55.19%). Calm
  trending years (2017: rv +37.7%) pay for the insurance: the RV
  book runs levered (weight > 1 on ~41% of days) at low forecast
  vol.

WHEN IT DOESN'T:
  Forecast whipsaws (VIX spikes that mean-revert in days) cause
  churn — the book de-levers after the spike and re-levers after
  the calm, selling low and buying back high; daily rebalancing
  at 5bp compounds (turnover 5.5-9.1x/yr). Grinding bears with
  persistently elevated-but-not-extreme vol (2022: rv -14.26%,
  intra-year MaxDD -16.61%) bleed at reduced beta — the rule sizes
  risk, it does not call direction, so a slow decline is still a
  loss. The IV variant structurally under-earns in calm regimes:
  VIX carries a variance-risk premium (mean forecast 19.5% vs
  ~14% realized), so its mean weight is only 0.58 and its realized
  vol (6.92%) undershoots the 10% target.

PAPER-UNIQUE ITEMS:
  - The forecast horse race (RV vs IV vs combo) under realistic
    frictions — the paper's central design; each forecast is its
    own mode here, never collapsed.
  - The explicit implementation-delay test: signals earn from the
    NEXT day (T+1), the paper's delay constraint, implemented as
    the library's single Convention-A shift.
  - The paper's counter-intuitive headline: lower forecast error
    does NOT imply tighter realized-vol control — visible in our
    numbers (IV is the best vol forecaster ex ante yet lands
    farthest from target, 6.92% vs 10%, because of the premium).
  - Target 10% annualized, leverage cap 2.0x, 21-row realized-vol
    window, VIX/100 implied forecast, 50/50 combo — all as in the
    sandbox build of the paper's stated design (labeled
    reconstruction: the paper's exact production parameters are
    theirs; these are the stated-design values).
  - Cost model: 5bp one-way on the absolute SPY-leg weight change
    |dw| (the BIL leg is the residual; a full 0->1 rotation charges
    5bp, not 10bp). No financing cost on the levered (negative-BIL)
    days — the sandbox/paper convention, labeled.

DRAWDOWN ANATOMY (all OBSERVED on our backtest, measured
2026-10-22 on the root build; the sandbox file's episodes were
inferred — these supersede them):
  - Episode 1: the GFC — every mode's worst. Peak 2007-10-09 (rv,
    bh) / 2007-07-19 (iv, combo) -> trough 2009-03-09: rv -25.33%
    (recovered 2010-11-04), iv -23.05% (recovered 2012-09-13),
    combo -23.64% (recovered 2011-01-14), vs SPY buy-and-hold
    -55.19% (recovered 2012-08-16). Cause: grinding bear + vol
    explosion. Mechanism: forecasts lag the first leg down (the
    book enters Oct-2007 near full weight), then the collapsed
    weight right-sizes the rest of the decline — the drawdown is
    roughly the target/realized vol ratio times SPY's, as designed.
    Lesson: target-vol halves the crash, it does not dodge it.
    [observed]
  - Episode 2: COVID crash, Feb-Mar 2020. Intra-year MaxDD: rv
    -13.87%, iv -10.87%, combo -11.74% vs SPY -33.72%; all three
    modes finished calendar-2020 positive (+13.14% / +6.55% /
    +8.55%). Mechanism: the VIX forecast de-levers fastest (IV
    weight ~0.58 in Feb-2020 -> ~0.12 at the March extreme) but
    also whipsaws most on the snap-back; RV follows a few days
    behind. Lesson: forecast speed trades off against whipsaw —
    the paper's horse race in one episode. [observed]
  - Episode 3: the 2022 grinding bear. Calendar-2022: rv -14.26%
    (intra-year MaxDD -16.61%), iv -9.50% (-11.91%), combo
    -11.32% (-13.71%) vs SPY -18.18% (-24.50%). Mechanism: vol
    stayed elevated for a year, so weights stayed middling
    (neither levered nor out) and the book bled at reduced beta
    through a slow decline. Lesson: the strategy's worst regime
    is not the crash but the grind — controlled vol, negative
    drift. [observed]

WHERE TO FIND RESULTS:
  - Code: strategy_targetvol.py (root; promoted 2026-10-22).
    Sandbox original kept as record:
    research/sandbox/sandbox_strategy_targetvol.py.
  - Spec: docs/specs/strategy_targetvol.md (builder-grade,
    per-mode parameter tables). CI test: tests/test_targetvol.py.
  - Source: Dai, Hong, Merton & Pellerin (2025), JOIM 23(1);
    award announcement on file:
    docs/literature/dai_hong_merton_pellerin_targetvol_2024_abstract.html.
  - Paper map: data/paper_algorithm_map.csv — one row per mode
    (targetvol_rv, targetvol_iv, targetvol_combo, spy_bh); rows
    added by the coordinator on the promotion commit (this file's
    author does not edit the map); rendered in
    docs/PAPER_ALGORITHM_MAP.md.
  - Data: data/taa_prices.csv (SPY, BIL, ^VIX columns; builder
    data/pull_taa_prices.py, already registered in
    data/ensure_cache.py — no new registration needed).
  - Validation: the __main__ block below; library runner numbers
    in data/final_summary_report.strategy_targetvol.csv
    (gitignored, regenerated by scoped runs).
  - Measured, ROOT file (SPY/BIL daily, T+1, 5bp costs on |dw|;
    stats = calendar-year CAGR, sample-std Sharpe — the sandbox
    convention; see the spec S6):
      targetvol_rv    2007-07-02 -> 2026-10-22 (n=6301):
                      8.50%/0.61/-25.33%, vol 11.31%, TO 9.1x/yr
      targetvol_iv    2007-06-01 -> 2026-10-22 (n=6322):
                      5.71%/0.65/-23.05%, vol 6.92%, TO 5.7x/yr
      targetvol_combo 2007-07-02 -> 2026-10-22 (n=6301):
                      6.93%/0.66/-23.64%, vol 8.29%, TO 5.5x/yr
      spy_bh          2007-05-31 -> 2026-10-22 (n=6323):
                      10.71%/0.54/-55.19%, vol 17.28%
    Viability verdict stands on the root build: every target-vol
    variant beats buy-and-hold on Sharpe (0.61-0.66 vs 0.54) at
    roughly half its MaxDD, net of costs and the T+1 delay; the
    RV variant has the best CAGR of the three, as in the paper.
    Trade-off, stated plainly: all three variants' CAGRs
    (8.50% / 5.71% / 6.93%) are BELOW SPY buy-and-hold's 10.71%
    — the viability claim is risk-adjusted only (higher Sharpe,
    roughly half the MaxDD).
  - Runner-stats disclosure (scoped runner, verified 2026-10-22;
    mirror of the PROMOTION note (6) above and spec S9): the
    scoped runner in data/final_summary_report.strategy_targetvol.csv
    printed targetvol_rv 8.46%/0.75/-25.33%, targetvol_iv
    5.69%/0.82/-23.05%, targetvol_combo 6.90%/0.83/-23.64%,
    spy_bh 10.71%/0.62/-55.19%. CAGR reconciles within 0.04pp
    and MaxDD is identical to the standalone figures above, but
    the runner Sharpe (0.75/0.82/0.83, spy_bh 0.62) is NOT the
    standalone Sharpe (0.61/0.65/0.66, spy_bh 0.54) — it is
    CAGR/vol under the utils_plotting convention (runner
    delegates to utils_plotting.compute_stats; Sharpe = CAGR /
    vol, vol = std of daily returns x sqrt(252) in
    utils_plotting.annualized_vol_and_sharpe; CAGR
    calendar-annualized (last-first).days/365.25), NOT the
    standalone mean/std Sharpe. Do not read the runner Sharpe
    as the validation Sharpe.
  - _ext MODES (low-drawdown extension, Nov 25 2026 — branch
    batch/lowdd-ext-D1, merged Nov 25, 2026): targetvol_rv_ext /
    targetvol_combo_ext hold the synthetic DTB3 T-bill series (TBILL)
    as the cash leg instead of the BIL fund; forecast, target (10%),
    cap (2x), 5bp costs and T+1 lag unchanged. BIL is HELD (the
    1-w residual sleeve, including levered negative-BIL days — the
    _ext earns/pays the T-bill rate on that sleeve instead).
    Cash-leg construction: _synthetic_tbill_prices (this file; ivy /
    kalmantrend construction — monthly DTB3/12 accrued at the prior
    month-end rate, spread geometrically over the month's trading
    days), substituted for the BIL column in _load_panel(cash=
    "TBILL"). Seam: none — TBILL is a series, not a splice. The
    runner-facing synthetic B/X encoding is unchanged (the cost
    modes still return the single-column net-return encoding; the
    real SPY/TBILL decision weights are in res.weights). Measured
    overlap cost and full-window figures: see docs/specs/
    strategy_targetvol.md and the batch-D1 report
    (lowdd_ext_batch_D1_2026-11-25.md). No stress throttle on any
    targetvol mode.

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
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401

HERE = REPO_ROOT

# Explicit data sources (declare-then-use): the strategy self-loads
# SPY / BIL / ^VIX from data/taa_prices.csv via ensure_cache
# (registered in data/ensure_cache.py -> builder
# data/pull_taa_prices.py). SELF_LOADING (declare-then-use exempt);
# the runner's panel is ignored. The _ext modes self-load the same
# panel with the synthetic DTB3 T-bill series (TBILL) in place of the
# BIL column; DTB3 comes from the local FRED cache (force_local).
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": ["DTB3"],
    "parquet": [],
    "csv": ["fred_cache.csv", "taa_prices.csv"],
}

TARGET = 0.10  # 10% annualized volatility target (paper design)
RV_WIN = 21  # realized-vol window, in panel rows (sandbox)
CAP = 2.0  # leverage cap on the SPY weight
COST_BPS = 5  # one-way cost, bp of |SPY weight change|


def _load_panel(cash: str = "BIL") -> pd.DataFrame:
    """SPY / cash / ^VIX closes from data/taa_prices.csv.

    Identical cleaning to the sandbox build: duplicate dates dropped
    (first kept), zeros -> NaN, forward-fill, joint dropna (the
    binding start is BIL's inception, 2007-05-30, for the originals).
    The panel index is the cache's calendar-daily index as-is
    (forward-filled weekend rows carry zero returns — the validated
    convention; see the spec S4). Index normalized to datetime64[ns].

    _ext modes (cash="TBILL"): the BIL column is replaced by the
    synthetic DTB3 T-bill total-return series (same PIT-fixed
    construction as strategy_ivy.py / strategy_kalmantrend.py), so
    the panel starts at SPY inception (1993-01-29) instead.
    """
    px = pd.read_csv(ensure_cache("taa_prices.csv"), usecols=["Date", "SPY", "BIL", "^VIX"], parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    px = px.replace(0, np.nan).ffill()
    if cash == "TBILL":
        px["TBILL"] = _synthetic_tbill_prices(px.index, _load_dtb3())
        px = px.drop(columns=["BIL"])
    return px.dropna()


# ============================================================
# SYNTHETIC T-BILL CASH LEG (low-drawdown _ext, Nov 25, 2026)
# ============================================================
# Same PIT-fixed construction as strategy_ivy.py /
# strategy_kalmantrend.py: monthly simple return = (DTB3 annualized %)
# / 12, spread evenly (geometric) across the month's trading days,
# accruing at the rate observed at the end of month m-1 — the rate
# actually known when month m begins. Validated Nov 2026 (ivy):
# 1.52% CAGR vs BIL's 1.39% over 2007-05-30 -> 2026-11-10 (gap ~
# BIL's expense ratio; the synthetic series carries no fund fee).
# The _ext modes hold TBILL, never VFISX (VFISX is 1-3y duration,
# not cash — audit §3.1 rule 4 / §4).


@lru_cache(maxsize=1)
def _load_dtb3():
    """Daily 3-month T-bill rate (annualized %, FRED DTB3), local cache."""
    from data_loader import load_fred_with_fallback

    dtb3 = load_fred_with_fallback("DTB3", csv_path=os.path.join(HERE, "data", "fred_cache.csv"), force_local=True)
    if dtb3 is None or dtb3.dropna().empty:
        raise ValueError("FRED DTB3 unavailable — cannot build T-bill leg.")
    return dtb3.ffill()


def _synthetic_tbill_prices(dates: pd.DatetimeIndex, dtb3: pd.Series) -> pd.Series:
    """Daily synthetic T-bill total-return price series (see above)."""
    dtb3 = dtb3.reindex(dates).ffill().bfill()
    me = dtb3.dropna(how="all").groupby(dtb3.dropna(how="all").index.to_period("M")).tail(1)
    me.index = pd.DatetimeIndex(me.index).to_period("M").to_timestamp("M")
    monthly_ret = me / 100.0 / 12.0
    # Shift by one month: month m's accrual uses month m-1's month-end
    # rate. The first month has no prior rate; the bfill below covers
    # that single edge month.
    monthly_ret = monthly_ret.set_axis(monthly_ret.index.to_period("M")).shift(1)
    monthly_ret.index = monthly_ret.index.to_timestamp("M")
    month_end = dates.to_period("M").to_timestamp("M")
    months = pd.DatetimeIndex(sorted(set(month_end)))
    r_m = monthly_ret.reindex(months).ffill().bfill()
    n_days = month_end.value_counts()
    r_m_day = r_m.reindex(month_end).to_numpy()
    n_day = n_days.reindex(month_end).to_numpy()
    r_d = (1.0 + r_m_day) ** (1.0 / n_day) - 1.0
    return pd.Series(1.0 + r_d, index=dates).cumprod()


# ============================================================
# TARGET-VOL MODE REGISTRY (4 modes — never collapsed)
# ============================================================
TARGETVOL_MODE_REGISTRY = {
    "targetvol_rv": {
        "label": "Target-vol 10%, 21-row realized-vol forecast (T+1)",
        "kind": "rv",
        "tickers": {"equity": "SPY", "cash": "BIL", "vol": "^VIX"},
        "citation": "Dai et al. (2025): realized-vol forecast.",
    },
    "targetvol_iv": {
        "label": "Target-vol 10%, VIX implied-vol forecast (T+1)",
        "kind": "iv",
        "tickers": {"equity": "SPY", "cash": "BIL", "vol": "^VIX"},
        "citation": "Dai et al. (2025): implied-vol forecast.",
    },
    "targetvol_combo": {
        "label": "Target-vol 10%, 50/50 RV+VIX forecast (T+1)",
        "kind": "combo",
        "tickers": {"equity": "SPY", "cash": "BIL", "vol": "^VIX"},
        "citation": "Dai et al. (2025): combined forecast.",
    },
    "spy_bh": {
        "label": "SPY buy-and-hold (benchmark)",
        "kind": "bh",
        "tickers": {"equity": "SPY", "cash": "BIL", "vol": "^VIX"},
        "citation": "Benchmark.",
    },
    # _ext modes (low-drawdown extension, Nov 25 2026): the held BIL
    # cash leg is replaced by the synthetic DTB3 T-bill series (TBILL;
    # see _load_panel(cash="TBILL") + _synthetic_tbill_prices below).
    # BIL the fund starts 2007-05-30 and binds the originals; TBILL
    # extends the window to SPY inception + the 21d RV warmup.
    # Forecast, target, cap, costs and T+1 lag unchanged. No stress
    # throttle on any targetvol mode.
    "targetvol_rv_ext": {
        "label": "Target-vol 10%, 21-row realized-vol forecast, DTB3 cash (T+1)",
        "kind": "rv",
        "tickers": {"equity": "SPY", "cash": "TBILL", "vol": "^VIX"},
        "citation": "Dai et al. (2025): realized-vol forecast; cash leg DTB3 TBILL (lowdd _ext).",
    },
    "targetvol_combo_ext": {
        "label": "Target-vol 10%, 50/50 RV+VIX forecast, DTB3 cash (T+1)",
        "kind": "combo",
        "tickers": {"equity": "SPY", "cash": "TBILL", "vol": "^VIX"},
        "citation": "Dai et al. (2025): combined forecast; cash leg DTB3 TBILL (lowdd _ext).",
    },
}

MODE_REGISTRY = TARGETVOL_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "TargetVol": [
        "targetvol_rv",
        "targetvol_iv",
        "targetvol_combo",
        "spy_bh",
        "targetvol_rv_ext",
        "targetvol_combo_ext",
    ]
}


@dataclass
class TargetVolResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series
    # Real SPY/BIL decision weights (decision-date aligned,
    # Convention A). Identical to B in spy_bh; in the three cost
    # modes B/X are the runner-facing synthetic encoding of the NET
    # return series (see run()), so the real weights live here.
    weights: pd.DataFrame = None
    turnover: float = 0.0  # annualized one-way turnover (sandbox def)


class TargetVol(Algo):
    """Dai/Hong/Merton/Pellerin (2025) target-vol forecasting:
    daily SPY weight = 10% / vol forecast, capped at 2x, rest BIL."""

    # Self-loading: run() ignores the runner's panel and loads its
    # own series via ensure_cache (data/taa_prices.csv).
    SELF_LOADING = True

    def __init__(self, kind: str = "rv", mode: str = "targetvol_rv", **kwargs):
        super().__init__(min_history_days=30, **kwargs)
        self.kind = kind
        self.mode = mode
        self.config = TARGETVOL_MODE_REGISTRY[mode].copy()
        self.config["tickers"] = self.config["tickers"].copy()

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TargetVol":
        key = mode if mode in TARGETVOL_MODE_REGISTRY else mode.lower()
        if key not in TARGETVOL_MODE_REGISTRY:
            raise ValueError(f"Unknown targetvol mode: {mode}")
        cfg = TARGETVOL_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return TargetVol(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> TargetVolResults:
        cash = self.config["tickers"]["cash"]
        px = _load_panel(cash=cash)
        rets = px.pct_change(fill_method=None)

        if self.kind == "bh":
            # Buy-and-hold: constant decision weight, no costs, real
            # B/X (runner accounting reproduces the equity exactly).
            port = rets["SPY"].dropna()
            equity = (1 + port).cumprod()
            B = pd.DataFrame({"SPY": 1.0, cash: 0.0}, index=equity.index)
            Xg = px.pct_change(fill_method=None).add(1.0).fillna(1.0)[["SPY", cash]].loc[equity.index]
            return TargetVolResults(B=B, X=Xg, equity=equity, weights=B.copy(), turnover=0.0)

        rv = rets["SPY"].rolling(RV_WIN).std() * np.sqrt(252)
        iv = px["^VIX"] / 100.0
        if self.kind == "rv":
            fc = rv
        elif self.kind == "iv":
            fc = iv
        else:  # combo
            fc = 0.5 * rv + 0.5 * iv
        # Decision weights at close t (Convention A: B is stamped t;
        # the single shift below / the runner's shift applies them
        # from t+1 — the paper's T+1 implementation delay).
        w_raw = (TARGET / fc).clip(upper=CAP)
        B_real = pd.DataFrame({"SPY": w_raw, cash: 1.0 - w_raw})
        B_real = B_real.loc[w_raw.first_valid_index() :]

        # Sandbox accounting, verbatim: held weight is the shifted
        # decision weight; cost is 5bp on its absolute change.
        w = w_raw.shift(1)
        port = w * rets["SPY"] + (1 - w) * rets[cash]
        dw = w.diff().abs()
        port = port - dw * (COST_BPS / 1e4)
        port = port.dropna()
        turnover = float(dw.mean() * 252)  # annualized one-way turnover
        equity = (1 + port).cumprod()

        # Runner-facing synthetic encoding (techrot/etfrot
        # precedent): the runner recomputes returns as
        # (B.shift(1) * (X - 1)).sum(axis=1) and has no per-day cost
        # term, so with the real B/X the mode would print its GROSS
        # numbers in the runner — the cost drag is part of the
        # paper's viability claim. Encode the exact NET daily return
        # series as a single synthetic column with B = 1.0: the
        # runner then reproduces the standalone net RETURNS lagged
        # one panel row (under the standalone stats convention the
        # CI test's encoded simulation agrees on CAGR/MaxDD and
        # Sharpe to 2dp; the runner's own printed Sharpe differs
        # by convention — see PROMOTION note (6)).
        # The real per-name weights are returned in .weights; the
        # runner's tax stats for these modes are therefore not
        # meaningful (constant synthetic B) — disclosed in the spec.
        X_r = (1.0 + port).to_frame("TARGETVOL")
        B_r = pd.DataFrame(1.0, index=port.index, columns=["TARGETVOL"])
        return TargetVolResults(B=B_r, X=X_r, equity=equity, weights=B_real, turnover=turnover)


__all__ = ["TargetVol", "TARGETVOL_MODE_REGISTRY", "TargetVolResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(equity: pd.Series):
        # The sandbox stats convention (calendar-year CAGR, sample
        # std Sharpe) so root numbers compare directly to the ledger.
        r = equity.pct_change().dropna()
        yrs = (equity.index[-1] - equity.index[0]).days / 365.25
        cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
        sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
        dd = float((equity / equity.cummax() - 1).min())
        vol = float(r.std() * np.sqrt(252))
        return cagr, sharpe, dd, vol

    for _smoke_mode in TARGETVOL_MODE_REGISTRY:
        _algo = TargetVol.from_registry(_smoke_mode)
        _res = _algo.run()
        _c, _s, _d, _v = _stats(_res.equity)
        print(
            f"{_smoke_mode}: CAGR {_c:6.2%}  Sharpe {_s:5.2f}  "
            f"MaxDD {_d:7.2%}  vol {_v:5.2%}  "
            f"turnover {_res.turnover:5.1f}x/yr  "
            f"(n={len(_res.equity)}, "
            f"{_res.equity.index[0].date()}->{_res.equity.index[-1].date()})"
        )
    print("paper claim: viability after costs/delays — all variants Sharpe > SPY at ~half the MaxDD.")
