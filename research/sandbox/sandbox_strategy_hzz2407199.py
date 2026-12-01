def load_decile_panel(path: str | None = None, ff3_path: str | None = None) -> pd.DataFrame:
    """French decile total returns and RF, in percent, month-start index."""
    ensure_cache("french_10_mom_monthly.parquet")
    ensure_cache("french_ff3_monthly.parquet")
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE: Taming Momentum Crashes: A Simple Stop-Loss Strategy, Yufeng Han,
Guofu Zhou and Yingzi Zhu, September 2016, SSRN 2407199.
https://ssrn.com/abstract=2407199
Repository PDF: docs/literature/ssrn-2407199.pdf
Rule sheet: docs/research/zhou_han_zhou_zhu_2016_stoploss_momentum_rule_sheet.md
Replication status: failed for the published stop-loss table; the unstopped
winner-minus-loser comparison is a French prior-12-2 proxy, not the paper's
six-month decile.
What was implemented: the paper's two-stage daily stop (trigger on the day's
low or high, no fill on the trigger day, next-day limit or gap-through close,
then Treasury bills). That rule is a function of each constituent's adjusted
open/high/low/close. It is unit-tested. It is not run on a return series.
The tradable modes hold Ken French's prior-12-2 momentum deciles: long decile
10, short decile 1, cash residual. Equal-weight and value-weight are separate
modes. There is no stop in those modes.
Deviations: French deciles are formed on months t-12 through t-2. The paper's
Table I deciles use months t-7 through t-2, drop prices below $5, and drop the
smallest NYSE size decile. Table XI is the paper's twelve-month sort and is
the closer comparison, and it still uses those two screens. French does not.
The September 2016 version's sample is January 1926-December 2013. French
deciles start in January 1927. No parameter was chosen to fit 2022-2026.
Validation: January 1927-December 2013, monthly mean / standard deviation /
mean-over-standard-deviation / minimum. Equal-weight French WML 0.84% / 7.76%
/ 0.108 / -87.44% versus Table XI (twelve-month) 1.12% / 6.21% / 0.181 /
-55.10% and versus Table I (six-month) 0.99% / 6.01% / 0.165 / -49.79%.
Value-weight French WML 1.22% / 7.85% / 0.155 / -77.66% versus Table IX
(six-month value-weight) 0.74% / 6.97% / 0.107 / -64.97%. The market excess
return over the same months is 0.65% / 5.44% / 0.119 / -28.74%, against Table
I's market 0.65% / 5.43% / 0.119 / -29.13%, so the window and the excess-return
definition line up. The momentum gap is the portfolio construction. Stop-loss
rows in Tables I, IX and XI are not estimated: decile returns have no
constituent high and low.

ALGORITHM INTUITION: A momentum book buys recent winners and sells recent
losers. The crashes come from losers rebounding and winners collapsing inside
the month. The paper's stop sells a winner after its low falls 15% from the
prior month-end close, and covers a loser after its high rises 15%, but only
on a later day and only at a limit that is another half-stop through the
trigger. The French modes here do not apply that stop. They are the plain
decile spread the stop would have been compared with, built from the public
decile file rather than from CRSP names.

WHEN IT WORKS: The paper's stopped book works in the months when many winners
gap down or many losers gap up, including the 1930s and the momentum crashes
after 2000. The unstopped French spread is a different portfolio. It still
earns a positive average winner-minus-loser return in 1927-2013.
WHEN IT DOESN'T: Equal-weight French losers include the tiny names the paper
drops. That leg's crashes (the September 1939 month is the worst) wipe out
the spread. The same months are large in the paper, and they are not this
large. A portfolio-level stop on the decile's close would be a third strategy
and is not used.

PAPER-UNIQUE ITEMS:
- Lookback: paper formation is six months, t-7 through t-2, skip t-1. French
  file used here is twelve months, t-12 through t-2. Table XI uses t-13
  through t-2, which is the same twelve-month window.
- Threshold: L = 15% is the headline. The paper also reports 10% and 20%.
  Trigger is (1-L)P0 for a long and (1+L)P0 for a short. The next-day limit
  is another L/2 through that trigger: 0.78625 P0 and 1.23625 P0 when L is
  15%. No fill on the trigger day.
- Universe: paper is NYSE/AMEX/Nasdaq common stocks, price at least $5, not
  in the smallest NYSE size decile. Ours is French's 10 prior-12-2 portfolios,
  with neither screen.
- Rebalance: monthly. The French return labeled month t is the holding-month
  return. The weight that earns it is stamped on month t-1. Convention A
  applies that weight to month t. There is no second shift.
- Stop performance: not computed. The state machine is tested on synthetic
  bars only.

DRAWDOWN ANATOMY:
1. 1932-06 to 1939-09: equal-weight French WML -99.3% [observed]. The trough
   month is September 1939, when the equal-weight spread is -87.4%. The paper
   drops stocks below $5 and the smallest size decile, so its worst equal-weight
   month is -49.79%, not this one. Recovery inside the paper window: 1972-07.
2. 2008-12 to 2009-09: equal-weight French WML -80.2% [observed]. Not recovered
   by December 2013. This is the post-crisis momentum crash the paper's stop
   is designed to cut. The stop is not applied here.
3. 2000-12 to 2001-01: equal-weight French WML -60.2% [observed]. Recovered
   2008-06. The paper's value-weight stop still loses 22.10% in January 2001
   because of overnight gaps. That path is not in the French file.
Value-weight French drawdowns, same window: 1932-05 to 1939-09, -95.5%,
recovered 1960-05; 2009-02 to 2009-09, -80.8%, not recovered by December 2013;
2002-09 to 2004-08, -50.5%, recovered 2008-05.

WHERE TO FIND RESULTS:
- Sandbox file: research/sandbox/sandbox_strategy_hzz2407199.py
- Run: TAA_OFFLINE=1 python3 research/sandbox/sandbox_strategy_hzz2407199.py
- Tests: tests/test_hzz2407199_sandbox.py
- Decile cache: data/french_10_mom_monthly.parquet
- Not in data/paper_algorithm_map.csv. No promotion requested.

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Headline stop. Also the levels the paper tabulates. Not fitted.
STOP_LEVELS = (0.10, 0.15, 0.20)
HEADLINE_STOP = 0.15
PAPER_START = "1927-01-01"
PAPER_END = "2013-12-01"

# Table I is the six-month equal-weight sort. Table XI is the twelve-month
# equal-weight sort (French's horizon). Table IX is the six-month value-weight
# sort. Units are percent per month. Sharpe is mean/std, not annualized.
PAPER_ORIGINAL = {
    "table_i_ew_6m": {
        "losers": (0.24, 8.81, 0.028, 1.17, -39.50, 66.10),
        "winners": (1.24, 7.75, 0.160, -0.29, -33.06, 44.86),
        "wml": (0.99, 6.01, 0.165, -1.18, -49.79, 45.11),
    },
    "table_xi_ew_12m": {
        "losers": (0.18, 8.71, 0.020, 1.45, -38.79, 84.84),
        "winners": (1.30, 8.05, 0.161, -0.17, -33.96, 50.50),
        "wml": (1.12, 6.21, 0.181, -1.20, -55.10, 41.76),
    },
    "table_ix_vw_6m": {
        "losers": (0.28, 8.30, 0.034, 1.31, -39.18, 77.94),
        "winners": (1.03, 7.21, 0.142, -0.51, -33.60, 37.70),
        "wml": (0.74, 6.97, 0.107, -1.69, -64.97, 44.41),
    },
}
# Stop-loss performance from the paper. Not reproduced.
PAPER_STOP_15 = {
    "table_i_ew": {"wml_mean": 1.93, "wml_std": 4.85, "wml_sharpe": 0.399, "wml_min": -17.43},
    "table_xi_ew_12m": {"wml_mean": 2.09, "wml_std": 5.06, "wml_sharpe": 0.412, "wml_min": -13.48},
    "table_ix_vw": {"wml_mean": 1.42, "wml_std": 5.67, "wml_sharpe": 0.251, "wml_min": -22.10},
}

HZZ2407199_MODE_REGISTRY = {
    "hzz2407199_ew_wml": {
        "label": "French equal-weight prior-12-2 decile WML, no stop",
        "weighting": "ew",
        "tickers": {"winners": "WINNERS", "losers": "LOSERS", "cash": "CASH"},
        "params": {},
    },
    "hzz2407199_vw_wml": {
        "label": "French value-weight prior-12-2 decile WML, no stop",
        "weighting": "vw",
        "tickers": {"winners": "WINNERS", "losers": "LOSERS", "cash": "CASH"},
        "params": {},
    },
}

MODES = {"HanZhouZhuMomentum": list(HZZ2407199_MODE_REGISTRY)}

DECILE_PATH = os.path.join(ROOT, "data", "french_10_mom_monthly.parquet")
FF3_PATH = os.path.join(ROOT, "data", "french_ff3_monthly.parquet")
SENTINELS = (-99.99, -999.0, -99.9, -999)


def limit_prices(p0: float, level: float = HEADLINE_STOP) -> dict:
    """Paper Section III prices for one holding month.

    Long trigger SPD = (1-L) P0. Next-day sell limit LPD = (1-0.5 L) SPD.
    Short trigger SPU = (1+L) P0. Next-day cover limit LPU = (1+0.5 L) SPU.
    For L=0.15 these are 0.85 P0, 0.78625 P0, 1.15 P0 and 1.23625 P0.
    """
    if not np.isfinite(p0) or p0 <= 0.0:
        raise ValueError("p0 must be a positive finite price.")
    if not np.isfinite(level) or level <= 0.0 or level >= 1.0:
        raise ValueError("level must be strictly between 0 and 1.")
    spd = (1.0 - level) * p0
    spu = (1.0 + level) * p0
    return {
        "spd": spd,
        "lpd": (1.0 - 0.5 * level) * spd,
        "spu": spu,
        "lpu": (1.0 + 0.5 * level) * spu,
    }


def simulate_leg(
    high,
    low,
    close,
    p0: float,
    side: str,
    level: float = HEADLINE_STOP,
    rf_daily=None,
) -> dict:
    """One holding month of the paper's stop for a single name.

    ``side`` is ``long`` (winner) or ``short`` (loser). Bars are in session
    order and are the holding month only. P0 is the prior month-end adjusted
    close, not the first bar's open. The trigger day is never an execution
    day. If the trigger is the last session, the position is held through the
    close: there is no following session in the month. After an exit, later
    sessions earn ``rf_daily`` when it is supplied, otherwise a zero simple
    return. The simple return is from P0, not from each day's open.
    """
    if side not in ("long", "short"):
        raise ValueError("side must be 'long' or 'short'.")
    high = np.asarray(high, dtype=float)
    low = np.asarray(low, dtype=float)
    close = np.asarray(close, dtype=float)
    if not (len(high) == len(low) == len(close)) or len(close) == 0:
        raise ValueError("high, low and close must be non-empty and the same length.")
    if np.any(low > high):
        raise ValueError("A bar has low above high.")
    prices = limit_prices(p0, level)
    trigger = prices["spd"] if side == "long" else prices["spu"]
    limit = prices["lpd"] if side == "long" else prices["lpu"]
    triggered_on = None
    exit_price = None
    exit_on = None
    for i in range(len(close)):
        if triggered_on is None:
            hit = low[i] <= trigger if side == "long" else high[i] >= trigger
            if hit:
                triggered_on = i
            continue
        if side == "long":
            if low[i] <= limit <= high[i]:
                exit_price = limit
                exit_on = i
                break
            if high[i] < limit:
                exit_price = close[i]
                exit_on = i
                break
        else:
            if low[i] <= limit <= high[i]:
                exit_price = limit
                exit_on = i
                break
            if low[i] > limit:
                exit_price = close[i]
                exit_on = i
                break
    if exit_price is None:
        end = close[-1]
        simple = end / p0 - 1.0 if side == "long" else (p0 - end) / p0
        return {
            "triggered_on": triggered_on,
            "exit_on": None,
            "exit_price": None,
            "simple_return": float(simple),
            "limit": float(limit),
            "trigger": float(trigger),
        }
    stock = exit_price / p0 - 1.0 if side == "long" else (p0 - exit_price) / p0
    after = 1.0
    if rf_daily is not None:
        rf = np.asarray(rf_daily, dtype=float)
        if len(rf) != len(close):
            raise ValueError("rf_daily must have one value per bar.")
        if exit_on + 1 < len(close):
            after = float(np.prod(1.0 + rf[exit_on + 1 :]))
    return {
        "triggered_on": triggered_on,
        "exit_on": exit_on,
        "exit_price": float(exit_price),
        "simple_return": float((1.0 + stock) * after - 1.0),
        "limit": float(limit),
        "trigger": float(trigger),
    }


def _percent_series(frame: pd.DataFrame, column: str) -> pd.Series:
    values = pd.to_numeric(frame[column], errors="coerce")
    values = values.mask(values.isin(SENTINELS))
    return values


def load_decile_panel(path: str | None = None, ff3_path: str | None = None) -> pd.DataFrame:
    """French decile total returns and RF, in percent, month-start index."""
    deciles = pd.read_parquet(path or DECILE_PATH)
    ff3 = pd.read_parquet(ff3_path or FF3_PATH)
    deciles = deciles.copy()
    deciles.index = pd.to_datetime(deciles.index)
    ff3 = ff3.copy()
    ff3.index = pd.to_datetime(ff3.index)
    panel = deciles.join(ff3[["RF"]], how="left")
    for column in panel.columns:
        panel[column] = _percent_series(panel, column)
    return panel.sort_index()


def leg_returns(panel: pd.DataFrame, weighting: str) -> pd.DataFrame:
    """Winner and loser total returns and RF, decimal, for one weighting."""
    if weighting not in ("ew", "vw"):
        raise ValueError("weighting must be 'ew' or 'vw'.")
    winners = "%s_d10" % weighting
    losers = "%s_d01" % weighting
    missing = [c for c in (winners, losers, "RF") if c not in panel.columns]
    if missing:
        raise ValueError("Panel missing %s" % missing)
    out = pd.DataFrame(
        {
            "winners": panel[winners] / 100.0,
            "losers": panel[losers] / 100.0,
            "rf": panel["RF"] / 100.0,
        },
        index=panel.index,
    )
    return out


def decision_weights(legs: pd.DataFrame) -> pd.DataFrame:
    """Decision-date weights for an unstopped decile WML.

    The row dated month t earns nothing by itself. It is the position for
    month t+1, and it is NaN when month t+1's winner, loser or RF print is
    missing. Weights are +1 winner, -1 loser, +1 cash, which sums to 1.
    The portfolio excess return is then the winner total return minus the
    loser total return.
    """
    nxt = legs[["winners", "losers", "rf"]].shift(-1)
    ok = nxt.notna().all(axis=1)
    weights = pd.DataFrame(np.nan, index=legs.index, columns=["WINNERS", "LOSERS", "CASH"])
    weights.loc[ok, "WINNERS"] = 1.0
    weights.loc[ok, "LOSERS"] = -1.0
    weights.loc[ok, "CASH"] = 1.0
    return weights


def relatives(legs: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "WINNERS": 1.0 + legs["winners"],
            "LOSERS": 1.0 + legs["losers"],
            "CASH": 1.0 + legs["rf"],
        },
        index=legs.index,
    )


def wml_excess(legs: pd.DataFrame) -> pd.Series:
    """Winner total minus loser total. RF cancels, so this is the excess spread."""
    spread = legs["winners"] - legs["losers"]
    return spread.where(legs[["winners", "losers"]].notna().all(axis=1)).rename("wml")


def monthly_moments(returns: pd.Series) -> dict:
    """PAPER-CONVENTION moments. Sharpe is mean/std of the monthly series, not annualized."""
    r = pd.to_numeric(returns, errors="coerce").dropna() * 100.0
    if len(r) < 3:
        return {"n": int(len(r)), "mean": np.nan, "std": np.nan, "sharpe": np.nan, "skew": np.nan, "min": np.nan, "max": np.nan}
    std = float(r.std(ddof=1))
    return {
        "n": int(len(r)),
        "mean": float(r.mean()),
        "std": std,
        "sharpe": float(r.mean() / std) if std > 0 else np.nan,
        "skew": float(r.skew()),
        "min": float(r.min()),
        "max": float(r.max()),
    }


class HanZhouZhuMomentum(Algo):
    """Unstopped French decile WML. The stop-loss function is not this class."""

    SELF_LOADING = True
    PRICE_TYPE = "ratio"
    REPLACE_MISSING = False

    def __init__(self, mode: str = "hzz2407199_ew_wml", panel: pd.DataFrame | None = None):
        super().__init__()
        if mode not in HZZ2407199_MODE_REGISTRY:
            raise ValueError("Unknown mode: %s" % mode)
        cfg = HZZ2407199_MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["params"] = cfg["params"].copy()
        self.mode = mode
        self.config = cfg
        self.panel_override = None if panel is None else panel.copy()

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "HanZhouZhuMomentum":
        if kwargs:
            raise ValueError("This strategy has no parameter overrides: %s" % sorted(kwargs))
        return cls(mode=mode)

    def load_panel(self) -> pd.DataFrame:
        if self.panel_override is not None:
            return self.panel_override.copy()
        return load_decile_panel()

    def run_daily_direct(self, prices_daily=None, initial_wealth: float = 1.0) -> AlgoResult:
        panel = self.load_panel()
        legs = leg_returns(panel, self.config["weighting"])
        weights = decision_weights(legs)
        result = AlgoResult(relatives(legs), weights, initial_wealth=initial_wealth)
        result.mode = self.mode
        return result


def _fmt(stats: dict) -> str:
    if stats["n"] < 3 or not np.isfinite(stats["mean"]):
        return "n=%d" % stats["n"]
    return "n=%d  mean %.3f  std %.3f  sharpe %.3f  skew %.3f  min %.2f  max %.2f" % (
        stats["n"],
        stats["mean"],
        stats["std"],
        stats["sharpe"],
        stats["skew"],
        stats["min"],
        stats["max"],
    )


def comparison_rows(panel: pd.DataFrame) -> list[dict]:
    """Paper-window moments for the French deciles. Stop-loss rows are explicit gaps."""
    window = panel.loc[PAPER_START:PAPER_END]
    rows = []
    mapping = (
        ("ew", "table_xi_ew_12m", "Table XI EW 12-month original (closest French horizon)"),
        ("ew", "table_i_ew_6m", "Table I EW 6-month original (different formation)"),
        ("vw", "table_ix_vw_6m", "Table IX VW 6-month original (different formation)"),
    )
    for weighting, key, label in mapping:
        legs = leg_returns(window, weighting)
        rf = legs["rf"]
        pieces = {
            "losers": legs["losers"] - rf,
            "winners": legs["winners"] - rf,
            "wml": wml_excess(legs),
        }
        for name, series in pieces.items():
            ours = monthly_moments(series)
            paper = PAPER_ORIGINAL[key][name]
            rows.append(
                {
                    "comparison": label,
                    "leg": name,
                    "paper_mean": paper[0],
                    "paper_std": paper[1],
                    "paper_sharpe": paper[2],
                    "paper_min": paper[4],
                    "ours": ours,
                }
            )
    return rows


def main() -> None:
    """Print the paper-versus-French table. The runner does not call this."""
    panel = load_decile_panel()
    print("French prior-12-2 deciles, %s to %s." % (PAPER_START, PAPER_END))
    print("Stop-loss columns are not estimated. The file has portfolio returns, not constituent highs and lows.")
    for row in comparison_rows(panel):
        ours = row["ours"]
        print(
            "%s | %s | paper mean/std/sharpe/min % .3f / %.3f / %.3f / %.2f | ours %s"
            % (
                row["comparison"],
                row["leg"],
                row["paper_mean"],
                row["paper_std"],
                row["paper_sharpe"],
                row["paper_min"],
                _fmt(ours),
            )
        )
    for key, stats in PAPER_STOP_15.items():
        print(
            "STOP NOT RUN | %s | paper WML mean/std/sharpe/min %.2f / %.2f / %.3f / %.2f | ours n/a"
            % (key, stats["wml_mean"], stats["wml_std"], stats["wml_sharpe"], stats["wml_min"])
        )
    ff3 = pd.read_parquet(FF3_PATH)
    ff3.index = pd.to_datetime(ff3.index)
    mkt = _percent_series(ff3, "Mkt-RF").loc[PAPER_START:PAPER_END] / 100.0
    print("Market excess check (Table I 0.65 / 5.43 / 0.119 / min -29.13): %s" % _fmt(monthly_moments(mkt)))
    ext = wml_excess(leg_returns(panel.loc["2014-01-01":], "ew"))
    print("Equal-weight WML after Dec 2013, unchanged rule: %s" % _fmt(monthly_moments(ext)))


if __name__ == "__main__":
    main()
