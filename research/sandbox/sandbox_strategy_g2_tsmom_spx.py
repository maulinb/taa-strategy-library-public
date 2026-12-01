def load_market() -> pd.DataFrame:
    """Shiller total return and French RF on Shiller month-end dates."""
    ensure_cache("shiller_ie_monthly.parquet")
    ensure_cache("french_ff3_monthly.parquet")
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zakamulin and Giner time-series momentum on the S&P Composite.

SOURCE: Valeriy Zakamulin and Javier Giner, "Time Series Momentum in the US
Stock Market: Empirical Evidence and Theoretical Analysis", SSRN 3585714,
revision 12 March 2022.
https://ssrn.com/abstract=3585714
PDF: docs/literature/zakamulin/zakamulin_ssrn_3585714.pdf
Replication status: approximate. The paper's market is the Schwert/Goyal
S&P Composite total return from January 1857, and the pre-1920 T-bill is the
Welch-Goyal commercial-paper instrument. This file uses Shiller price plus
dividend/12 from January 1871 and the French monthly RF from July 1926.
1857-1870 is not bundled. 1871-June 1926 has no bundled T-bill, so the
tradable sample starts in July 1926. Shiller dividends end June 2023.
What was implemented: monthly TSMOM. MOM_t(n) is the sum of the last n
monthly excess returns, including month t. A positive sum is long the market
over the next month. Long-only holds the T-bill when the sum is not positive.
Long-short earns 2*rf - r in that case (equation 2). The headline window is
n=9, the whole-sample AR order in Table 3. n=7 and n=8 are the paper's
first-half and second-half orders, not choices made on 2022-2026 data.
n=12 is the Moskowitz upper bound the paper cites.
Deviations: sample starts in 1926 rather than 1857; Shiller total return is
not the Goyal/Schwert splice; no transaction costs (the paper's Table 4 is
also gross).
Validation: approximate. Table 4 is arithmetic annualised percent and
excess Sharpe on 1857-2018. Ours can start only in July 1926. On
1926-07 to 2018-12, n=9: buy-and-hold mean/vol/Sharpe 10.79/15.48/0.484
versus the paper's full-sample 10.27/17.40/0.37; long-only 10.77/10.91/0.686
versus 10.06/12.88/0.48; long-short 10.86/15.57/0.487 versus 9.64/17.46/0.33.
The ordering matches: long-only raises the Sharpe ratio by cutting
volatility, and long-short does not. On the paper's second half,
1938-2018, n=9 long-only mean is 10.39 versus the paper's 10.37, with
lower vol (9.26 versus 11.64) and a higher Sharpe (0.741 versus 0.57).
Buy-and-hold in that window is 11.12/12.38/0.613 versus 11.56/15.34/0.52.
Canonical library stats for long-only n=9, 1926-07 to 2018-12: CAGR
10.64%, vol 10.92%, Sharpe 0.97, MaxDD -45.8%. The 2019-2023 extension,
rule unchanged: CAGR 8.23%, vol 12.94%, Sharpe 0.64, MaxDD -18.9%.

ALGORITHM INTUITION: If the last several months of market excess returns add
up to a gain, stay invested. If they add up to a loss, step into T-bills
(or, in the long-short variant, take the other side). The bet is that
monthly excess returns keep the same sign for a few months.

WHEN IT WORKS: The paper finds the long-only rule raises the Sharpe ratio
versus buy-and-hold over 1857-2018 (0.48 versus 0.37) by cutting volatility,
with the statistical edge visible only in the full sample.
WHEN IT DOESN'T: The long-short rule does not improve the Sharpe ratio
(0.33 versus 0.37) because its volatility stays as high as the market. The
paper also shows that samples shorter than many decades often fail a Sharpe
difference test even when the point estimate looks better.

PAPER-UNIQUE ITEMS:
- Signal: sum of the trailing n monthly excess returns, including the
  current month. Buy only when that sum is strictly positive.
- Headline n=9 because Table 3's whole-sample AR order is p=9 and the
  historical simulation sets n=p. Subsample orders are n=7 (1857-1937) and
  n=8 (1938-2018). n=12 is the cited Moskowitz bound.
- Long-only payoff: r if MOM>0 else rf. Long-short payoff: r if MOM>0 else
  2*rf - r.
- Rebalance: monthly, on the Shiller month-end date. There is no daily bar
  inside the month, so the runner's one-step lag is one month.
- Universe: S&P Composite total return. Ours is Shiller, from 1926-07 once
  a bundled T-bill exists.
- No volatility scaling. This is not the Moskowitz volatility-scaled TSMOM.

DRAWDOWN ANATOMY:
Table 4 does not report drawdowns. Observed on long-only n=9, 1926-07
to 2018-12, Shiller total return:
1. 1929-10 to 1933-02: -45.8%. Cause: the strategy was still long into
   the crash and only moved to bills after several down months. Recovery:
   February 1934. Lesson: a 9-month sum is slow at the start of a crash.
2. 1937-04 to 1941-12: -42.6%. Cause: the 1937-38 bear market and the
   long base that followed. Recovery: January 1945.
3. 1987-09 to 1987-11: -25.0%. Cause: October 1987, one month, while the
   trailing sum was still positive. Recovery: July 1989.
All three are observed on this sample. The market's own 1929-32 drawdown
was much deeper; the rule spent part of that bear market in bills.

WHERE TO FIND RESULTS:
- Sandbox file: research/sandbox/sandbox_strategy_g2_tsmom_spx.py
- Tests: tests/test_g2_trend_20261128.py
- Paper map: not registered. Promotion was not requested.
- Run: python research/sandbox/sandbox_strategy_g2_tsmom_spx.py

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

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from research.sandbox.g2_trend_common import (  # noqa: E402
    canonical_stats,
    drawdown_episodes,
    ensure_offline,
    french_rf_on_dates,
    level_from_simple,
    paper_arithmetic_stats,
    shiller_monthly,
)
from research.sandbox.litscan_common import algo_result_from_weights  # noqa: E402

ensure_offline()
PAPER_N = 9  # Table 3 whole-sample AR order; historical simulation uses n = p.

TSMOM_SPX_MODE_REGISTRY = {
    "long_only_n9": {
        "tickers": {"equity": "MKT", "cash": "CASH"},
        "params": {"n": 9, "long_short": False},
        "description": "Table 4 long-only TSMOM with the whole-sample window n=9.",
    },
    "long_short_n9": {
        "tickers": {"equity": "MKT", "cash": "CASH"},
        "params": {"n": 9, "long_short": True},
        "description": "Table 4 long-short TSMOM with the whole-sample window n=9.",
    },
    "long_only_n7": {
        "tickers": {"equity": "MKT", "cash": "CASH"},
        "params": {"n": 7, "long_short": False},
        "description": "Long-only TSMOM with the paper's first-half order n=7.",
    },
    "long_only_n8": {
        "tickers": {"equity": "MKT", "cash": "CASH"},
        "params": {"n": 8, "long_short": False},
        "description": "Long-only TSMOM with the paper's second-half order n=8.",
    },
    "long_only_n12": {
        "tickers": {"equity": "MKT", "cash": "CASH"},
        "params": {"n": 12, "long_short": False},
        "description": "Long-only TSMOM at the Moskowitz 12-month bound cited in the paper.",
    },
}

MODES = {"ZakamulinTsmomSpx": list(TSMOM_SPX_MODE_REGISTRY)}

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["shiller_ie_monthly.parquet", "french_ff3_monthly.parquet"],
    "csv": [],
}


def momentum_sum(excess: pd.Series, n: int) -> pd.Series:
    """Sum of the last n excess returns, including the current month."""
    if n < 1:
        raise ValueError("n must be positive")
    return excess.astype(float).rolling(n, min_periods=n).sum()


def decision_weights(excess: pd.Series, n: int, long_short: bool) -> pd.DataFrame:
    """Decision-date weights. Positive momentum is long; otherwise cash or short.

    The sum at month t uses excess returns through t and is the position for
    month t+1. The runner applies the one-month lag. Warm-up rows stay NaN.
    """
    mom = momentum_sum(excess, n)
    long = mom > 0
    equity = pd.Series(np.nan, index=excess.index, dtype=float)
    cash = pd.Series(np.nan, index=excess.index, dtype=float)
    known = mom.notna()
    if long_short:
        equity = equity.where(~known, np.where(long, 1.0, -1.0))
        cash = cash.where(~known, np.where(long, 0.0, 2.0))
    else:
        equity = equity.where(~known, np.where(long, 1.0, 0.0))
        cash = cash.where(~known, np.where(long, 0.0, 1.0))
    return pd.DataFrame({"MKT": equity, "CASH": cash})


def load_market() -> pd.DataFrame:
    """Shiller total return and French RF on Shiller month-end dates."""
    sh = shiller_monthly()
    rf = french_rf_on_dates(sh.index, "M")
    out = pd.DataFrame({"TR": sh["TR"], "RF": rf, "P": sh["P"]})
    out = out.dropna(subset=["TR", "RF"])
    out["EXCESS"] = out["TR"] - out["RF"]
    return out


def _prices_from_panel(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    mkt = level_from_simple(panel["TR"], start=100.0).rename("MKT")
    prices = pd.DataFrame({"MKT": mkt})
    return prices, panel["RF"]


class ZakamulinTsmomSpx(Algo):
    """Monthly S&P Composite time-series momentum, long-only or long-short."""

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self.params = config["params"]
        self.tickers = config["tickers"]

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "ZakamulinTsmomSpx":
        if mode not in TSMOM_SPX_MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        cfg = TSMOM_SPX_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for key, value in kwargs.items():
            if key not in cfg["params"]:
                raise ValueError(f"Unknown parameter: {key}")
            cfg["params"][key] = value
        return cls(cfg)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        """Return Convention A weights on the month-end total-return dates.

        ``prices_daily`` is accepted for the runner signature. The market is
        the Shiller/French panel, not the ETF prices in ``prices_daily``.
        A test may pass a DataFrame with TR and RF columns to bypass the cache.
        """
        if isinstance(prices_daily, pd.DataFrame) and {"TR", "RF"}.issubset(prices_daily.columns):
            panel = prices_daily[["TR", "RF"]].astype(float).sort_index()
            panel["EXCESS"] = panel["TR"] - panel["RF"]
        else:
            panel = load_market()
        weights = decision_weights(
            panel["EXCESS"],
            n=int(self.params["n"]),
            long_short=bool(self.params["long_short"]),
        )
        prices, rf = _prices_from_panel(panel)
        return algo_result_from_weights(prices, weights, initial_wealth=initial_wealth, cash_simple=rf)


def _slice_returns(result, start, end) -> pd.Series:
    simple = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1, min_count=1)
    simple = simple.loc[start:end]
    return simple


def main() -> None:
    panel = load_market()
    print(f"Tradable months {panel.index.min().date()} to {panel.index.max().date()} n={len(panel)}")
    print("Missing versus the paper: 1857-1870 (no Shiller) and 1871-1926-06 (no bundled T-bill).")
    windows = {
        "1926-07 to 2018-12": ("1926-07-01", "2018-12-31"),
        "1938-01 to 2018-12": ("1938-01-01", "2018-12-31"),
        "2019-01 to sample end (unchanged rule)": ("2019-01-01", "2099-01-01"),
    }
    for mode in ("long_only_n9", "long_short_n9", "long_only_n8"):
        strat = ZakamulinTsmomSpx.from_registry(mode)
        result = strat.run_daily_direct(panel)
        held = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1, min_count=1)
        rf = panel["RF"].reindex(held.index)
        bh = panel["TR"].reindex(held.index)
        print(f"\n== {mode}")
        for label, (a, b) in windows.items():
            r = held.loc[a:b]
            paper = paper_arithmetic_stats(r, 12, rf.reindex(r.index))
            canon = canonical_stats(r)
            bhr = bh.loc[a:b]
            bpaper = paper_arithmetic_stats(bhr, 12, rf.reindex(bhr.index))
            print(
                f"  {label}: ours mean {paper['mean']*100:.2f} vol {paper['vol']*100:.2f} "
                f"Sharpe {paper['sharpe']:.3f} | canonical CAGR {canon['CAGR']*100:.2f}% "
                f"vol {canon['Vol']*100:.2f}% Sharpe {canon['Sharpe']:.3f} "
                f"MaxDD {canon['MaxDD']*100:.2f}%"
            )
            print(
                f"    buy-hold mean {bpaper['mean']*100:.2f} vol {bpaper['vol']*100:.2f} "
                f"Sharpe {bpaper['sharpe']:.3f}"
            )
        if mode == "long_only_n9":
            r = held.loc["1926-07-01":"2018-12-31"]
            print("  drawdowns", drawdown_episodes(r, 3))


if __name__ == "__main__":
    main()
