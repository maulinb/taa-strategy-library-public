#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
COOPER-GUTIERREZ-HAMEED (2004) MARKET STATES AND MOMENTUM.

Factor-level gate: hold the momentum factor (French UMD) only in
months that FOLLOW an UP market state -- the trailing 36-month
cumulative market return is positive. In DOWN states, sit in cash
(zero excess return). UMD itself is always fully held in the control.

SOURCE:
  - Paper: Michael J. Cooper, Roberto C. Gutierrez Jr., Allaudeen
    Hameed, "Market States and Momentum", Journal of Finance 59(3),
    June 2004, 1345-1365. DOI 10.1111/j.1540-6261.2004.00665.x.
    Surfaced 2026-10-22 by the deep-hunt BACKWARD citation lane
    (cited by Sepp 2026 trend-following systems review); never built
    in this library before (greps for Gutierrez/Hameed/"market
    states" across root, sandbox, paper map: zero hits).
  - Exact rule (paper): the market state at formation month t is UP
    if the CRSP value-weighted market's cumulative return over the
    PRIOR 36 MONTHS is positive, DOWN if negative. Momentum is the
    standard Jegadeesh-Titman cross-sectional sort (decile sort on
    past 6-month returns, 6-month holding, overlapping portfolios).
    Headline (Table I, 1929-1995): mean monthly momentum profit
    +0.93%/mo following UP states (t = 8.41) vs -0.37%/mo following
    DOWN states (t = -0.65); up-market momentum subsequently reverses
    in the long run; robust to macro-factor conditioning.
  - What we implemented (LABELED factor-level form): the paper is a
    conditional-moments test, not a strategy spec; the natural
    tradable form -- and the one every later citation uses -- is the
    state gate on a momentum book. We use the French UMD monthly
    factor as the momentum book (French's UMD is a 2x3-sort WML, not
    CGH's decile 6/6 JT sort -- a construction difference, labeled)
    and the French FF Mkt-RF + RF as the market. State at month-end
    t from the trailing 36 months of market TOTAL return through t;
    position for month t+1: UMD if UP, cash (0 excess) if DOWN.
    Monthly, single shift -- the state uses only data through t.
  - Published validation targets: conditional mean monthly momentum
    profit +0.93%/mo (UP) vs -0.37%/mo (DOWN), 1929-1995.
  - Our deviations:
      D1 (window): the repo's FF5 monthly cache starts 1963-07, so
         the first 36-month state is 1966-07 and the paper-window
         comparison covers holding months 1966-08..1996-01 -- the
         second half of the paper's 1929-1995 window, not all of it.
      D2 (momentum construction): French UMD (2x3, value-weighted,
         monthly rebalanced sorts) vs CGH's decile 6-month-formation /
         6-month-holding overlapping JT portfolios. Conditional means
         will differ in level; the UP-vs-DOWN spread and sign pattern
         are the validation target.
      D3 (gate timing): CGH measure profits over holding months 1-6
         after formation; the gate applies the state at formation to
         the single next month (the standard tradable reading).
      D4 (returns): UMD is a zero-investment excess-return factor;
         "cash" months earn exactly 0 excess. No costs (the paper's
         profits are gross; UMD turnover costs are a known separate
         drag, not modeled here or in the paper's headline).

ALGORITHM INTUITION:
  Behavioral overconfidence (Daniel-Hirshleifer-Subrahmanyam / Hong-
  Stein): after a long market rise, investors are more overconfident,
  overreaction is stronger, and cross-sectional momentum -- which is
  monetized overreaction/underreaction dynamics -- pays. After a
  long market decline there is no overconfidence premium to harvest
  and momentum profits vanish or go negative. The gate is brutally
  simple: one sign, 36 months, no estimation. The bet: momentum's
  crash-prone, state-dependent payoff is better harvested by refusing
  to hold it in DOWN states than by scaling it (Barroso) or timing it
  dynamically (Daniel-Moskowitz) -- at the cost of sitting out every
  DOWN-state month, including the sharp post-crash rebounds where the
  state is still DOWN by construction (the trailing window is slow).

WHEN IT WORKS:
  Long trending bulls (state UP for years at a time, momentum fully
  harvested) and long grinding bears (state flips DOWN early in a
  36-month window sense and keeps the book out of the worst momentum
  crashes, which cluster after market declines).

WHEN IT DOESN'T:
  V-shaped crashes and rebounds: the 36-month state is still DOWN for
  months after a bottom, so the gate misses the violent momentum
  rebound (e.g. post-2009), and it is still UP in the first months of
  a new bear (the state turns only after the cumulative 36m return
  crosses zero). Whipsaw decades where the 36m cumulative return
  hovers near zero flip the gate repeatedly.

PAPER-UNIQUE ITEMS:
  - The 36-month MARKET-STATE sign gate on cross-sectional momentum.
    No other library build uses it: Goulding-Harvey-Mazzoleni uses
    12m/1m return-sign combinations on TSMOM; Zakamulin uses
    market-state similarity; Barroso scales by realized vol;
    Ghazi et al. (strategy_vapswitch.py) gates on volatility-
    amplified pessimism. CGH is the canonical conditioning paper of
    this family and was missing.
  - Factor-level validation target is a CONDITIONAL MEAN spread
    (+0.93 vs -0.37 %/mo), not a CAGR/Sharpe headline.

DRAWDOWN ANATOMY:
  (All OBSERVED in our run, monthly excess basis, 1966-07 -> 2026-08.)
  - Gated worst: -27.79% (peak 2000-02 -> trough 2001-01). The gate
    was UP through the dot-com unwind (trailing 36m still positive),
    so it held UMD into the 2000 momentum drawdown -- the slow state
    variable's known blind spot at fresh bear starts. [observed]
  - Unconditional UMD worst: -57.78% (peak 2008-11 -> trough
    2009-09) -- the 2009 momentum crash. The gated book's worst
    episode is NOT this one: the trailing-36m market return was
    negative through the crash, so the gate sat in cash for the
    rebound-crash months. This single avoided episode is most of the
    gate's MaxDD advantage (-27.79% vs -57.78%). [observed]
  - Downonly worst: -66.66% (peak 2002-09 -> trough 2009-09) --
    holding momentum only after long market declines concentrates
    exactly the crash exposure the paper predicts. [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_cghstates.py
  - Literature: JF version paywalled; abstract + access note saved at
    docs/literature/cooper_gutierrez_hameed_2004/source.md and logged
    in docs/literature/DOWNLOAD_LOG.md (2026-10-22 deep hunt).
  - Our numbers (run 2026-10-22; monthly, excess basis):
      Conditional UMD means -- FULL sample (1966-08..2026-08):
        UP +0.71%/mo (n=632), DOWN -0.44%/mo (n=90)
        (paper 1929-1995: UP +0.93, DOWN -0.37)
      Conditional UMD means -- paper-window overlap (1966-08..1996-01):
        UP +0.89%/mo (n=320) vs paper +0.93 (near-exact);
        DOWN +0.10%/mo (n=34 only -- that sub-window is mostly UP
        states; the paper's DOWN estimate rests mainly on 1929-45,
        which our FF5 cache cannot reach, D1).
      Modes (1966-07 -> 2026-08):
        cgh_gated      CAGR 6.84% / Sharpe 0.58 / MaxDD -27.79%
        cgh_umd_always CAGR 5.81% / Sharpe 0.46 / MaxDD -57.78%
        cgh_downonly   CAGR -0.97% / Sharpe -0.09 / MaxDD -66.66%
  - VERDICT (2026-10-22): VALIDATED. The conditional-mean pattern
    replicates: UP-state momentum is strongly positive (near-exact
    +0.89 vs +0.93 in the overlap window), DOWN-state momentum is
    ~zero-to-negative (+0.10 on a thin n=34 in-window; -0.44 on the
    full sample vs the paper's -0.37), and the inverse-gate
    diagnostic is negative as predicted. As a strategy the gate
    beats unconditional UMD on CAGR (+1.03pp), Sharpe (+0.12) and
    halves the drawdown -- mostly by sitting out the 2009 momentum
    crash. Construction differs from the paper (French UMD vs JT
    decile sorts, D2) and the pre-1963 third of the paper's window
    is untestable on repo caches (D1); the claim validated is the
    state-dependence itself.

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

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402

CGH_MODE_REGISTRY = {
    "cgh_gated": {
        "label": "CGH gate (headline tradable form): UMD in months "
        "following UP states (trailing-36m market return > 0), "
        "cash in DOWN-state months.",
        "tickers": {"momentum": "UMD_FF", "market": "MKTRF_FF", "cash": "RF_FF"},
        "form": "gated",
        "citation": "Cooper, Gutierrez & Hameed (JF 2004): mean "
        "monthly momentum profit +0.93%/mo after UP vs "
        "-0.37%/mo after DOWN states, 1929-1995.",
    },
    "cgh_umd_always": {
        "label": "Control: unconditional French UMD (no gate).",
        "tickers": {"momentum": "UMD_FF", "market": "MKTRF_FF", "cash": "RF_FF"},
        "form": "always",
        "citation": "Control (not in the paper): the gate's value is the gated-minus-always gap.",
    },
    "cgh_downonly": {
        "label": "Diagnostic (inverse gate): UMD ONLY in DOWN-state "
        "months -- the paper predicts this leg is worthless.",
        "tickers": {"momentum": "UMD_FF", "market": "MKTRF_FF", "cash": "RF_FF"},
        "form": "downonly",
        "citation": "Diagnostic from CGH (JF 2004) Table I: DOWN-state momentum mean -0.37%/mo (t = -0.65).",
    },
}

MODE_REGISTRY = CGH_MODE_REGISTRY

STATE_MONTHS = 36
PUBLISHED = {"up_mean": 0.0093, "down_mean": -0.0037, "window": "1929-1995"}


@dataclass
class CghResults:
    equity: pd.Series  # monthly equity (excess-return basis)
    monthly_r: pd.Series  # monthly portfolio excess returns
    state_up: pd.Series  # state (formation month) -> True if UP
    cond: dict  # conditional UMD means by following state


def _load_monthly() -> pd.DataFrame:
    ff = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet"))
    mom = pd.read_parquet(ensure_cache("french_mom_monthly.parquet"))
    df = pd.DataFrame(
        {
            "mkt_rf": ff["Mkt-RF"] / 100.0,
            "rf": ff["RF"] / 100.0,
            "umd": mom["Mom"] / 100.0,
        }
    ).dropna()
    df.index = pd.to_datetime(df.index).as_unit("ns")
    return df.sort_index()


def _stats(monthly_r: pd.Series) -> dict:
    r = monthly_r.dropna()
    eq = (1.0 + r).cumprod()
    yrs = len(r) / 12.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
    dd = eq / eq.cummax() - 1.0
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": float(dd.min()),
        "mean_mo": float(r.mean()),
        "n": int(len(r)),
        "start": r.index[0],
        "end": r.index[-1],
        "trough": dd.idxmin(),
        "peak": eq.loc[: dd.idxmin()].idxmax(),
    }


class CghStates(Algo):
    """Cooper-Gutierrez-Hameed 36-month market-state gate on UMD."""

    def __init__(self, form: str = "gated", mode: str = "cgh_gated", **kwargs):
        super().__init__(min_history_days=STATE_MONTHS * 31, **kwargs)
        self.form = form
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CghStates":
        key = mode.lower()
        if key not in CGH_MODE_REGISTRY:
            raise ValueError(f"Unknown cgh mode: {mode}")
        cfg = CGH_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return CghStates(form=cfg["form"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> CghResults:
        df = _load_monthly()
        mkt_total = df["mkt_rf"] + df["rf"]
        # State at formation month t: sign of cumulative market total
        # return over months t-35..t (data through t only). NaN until
        # the full 36-month window exists -- a NaN comparison must NOT
        # silently read as DOWN.
        roll = np.log1p(mkt_total).rolling(STATE_MONTHS).sum()
        state_up = pd.Series(np.where(roll.notna(), (roll > 0).astype(float), np.nan), index=df.index)
        # Position for month t+1 is decided by state at t: single shift.
        hold_state = state_up.shift(1)
        umd_next = df["umd"]
        valid = hold_state.notna()
        hs = hold_state.loc[valid].astype(bool)
        u = umd_next.loc[valid]
        if self.form == "gated":
            r = u.where(hs, 0.0)
        elif self.form == "downonly":
            r = u.where(~hs, 0.0)
        else:  # always
            r = u.copy()
        equity = (1.0 + r).cumprod()
        cond = {
            "up_mean": float(u[hs].mean()),
            "down_mean": float(u[~hs].mean()),
            "up_n": int(hs.sum()),
            "down_n": int((~hs).sum()),
        }
        return CghResults(equity=equity, monthly_r=r, state_up=state_up, cond=cond)


__all__ = ["CghStates", "CGH_MODE_REGISTRY", "MODE_REGISTRY", "CghResults", "run_validation"]


def run_validation() -> dict:
    print("=" * 72)
    print("COOPER-GUTIERREZ-HAMEED (2004) MARKET STATES -- validation")
    print(f"published ({PUBLISHED['window']}): UMD mean +0.93%/mo after UP vs -0.37%/mo after DOWN states")
    print("ours: French UMD factor; FF5 cache starts 1963-07 -> first state 1966-07 (D1/D2)")
    print("=" * 72)
    out = {}
    res = CghStates.from_registry("cgh_gated").run()
    cond = res.cond
    print(
        f"conditional UMD means (FULL sample): UP months "
        f"{cond['up_mean']:+.2%}/mo (n={cond['up_n']}), DOWN months "
        f"{cond['down_mean']:+.2%}/mo (n={cond['down_n']})"
    )
    # Paper-window overlap: holding months 1966-08..1996-01
    df = _load_monthly()
    mkt_total = df["mkt_rf"] + df["rf"]
    roll = np.log1p(mkt_total).rolling(STATE_MONTHS).sum()
    state_up = pd.Series(np.where(roll.notna(), (roll > 0).astype(float), np.nan), index=df.index)
    hold = state_up.shift(1)
    win = (df.index >= "1966-08-01") & (df.index <= "1996-01-01")
    u = df["umd"].loc[win]
    h = hold.loc[win].astype(bool)
    print(
        f"conditional UMD means (paper-window overlap 1966-08.."
        f"1996-01): UP {u[h].mean():+.2%}/mo (n={int(h.sum())}), "
        f"DOWN {u[~h].mean():+.2%}/mo (n={int((~h).sum())})"
    )
    out["cond_full"] = cond
    out["cond_window"] = {"up": float(u[h].mean()), "down": float(u[~h].mean())}
    for mode in CGH_MODE_REGISTRY:
        s = _stats(CghStates.from_registry(mode).run().monthly_r)
        out[mode] = s
        print(
            f"{mode}: {s['start'].date()} -> {s['end'].date()}: "
            f"CAGR {s['cagr']:.2%} / Sharpe {s['sharpe']:.2f} / "
            f"MaxDD {s['maxdd']:.2%} (peak {s['peak'].date()} -> "
            f"trough {s['trough'].date()}); mean {s['mean_mo']:+.2%}/mo"
        )
    return out


if __name__ == "__main__":
    run_validation()
