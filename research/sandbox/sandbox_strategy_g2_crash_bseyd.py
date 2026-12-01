def load_daily() -> pd.DataFrame:
    """GSPC close, Shiller earnings, monthly DGS10, and the French market."""
    for cache in (
        "gspc_ohlc_cache.csv",
        "shiller_ie_monthly.parquet",
        "fred_cache.csv",
        "french_mkt_rf_daily.parquet",
        "french_rf_daily.parquet",
    ):
        ensure_cache(cache)
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zakamulin crash-signal switching on the log bond-stock earnings yield.

SOURCE: Valeriy Zakamulin, "Reassessing the Predictive Power of P/E Ratios
and the Bond-Stock Yield Differential for Market Crashes", SSRN 6513421,
30 March 2026.
https://ssrn.com/abstract=6513421
PDF: docs/literature/zakamulin/zakamulin_ssrn_6513421.pdf
Replication status: approximate. Section 6 evaluates one specification,
chosen in the paper as the ex-post best statistical model: log BSEYD with
the Cantelli threshold. This file implements that specification and does
not search the other 15. The search result is the paper's, not a choice
made on 2022-2026 returns.
What was implemented: log BSEYD = log(10-year yield) - log(earnings/price).
The yield is the bundled monthly DGS10, held constant through the calendar
month. Earnings are Shiller trailing earnings, held constant through the
calendar month, divided into the daily S&P 500 close. The threshold is the
252-day rolling mean plus sqrt(3) rolling standard deviations (Cantelli,
alpha = 0.25). After a signal, the investor leaves the market for H
trading days. A new signal restarts the clock. H is 252 or 504. Long-only
holds the T-bill. Long-short is short the market and earns 2*rf - r.
Deviations: the traded asset is the French value-weighted market, not the
value-weighted largest 20% of US stocks. DGS10 in the bundle is monthly,
not a daily yield. Shiller earnings end June 2023, so the signal stops
there; the paper's table runs to January 2026. The valuation sample is
restricted to dates on or after 2 January 1962 so the 252-day warm-up
lands near the paper's January 1963 start.
Validation: approximate. Table 4 is January 1963-January 2026 on the
largest 20% of US stocks. Ours is the French market from 1963-01-02 to
2023-07-03, which is where Shiller earnings run out. Arithmetic
annualised percent mean / vol / excess Sharpe. Buy-and-hold paper
15.08/16.37/0.658, ours 11.31/16.19/0.434 (vol matches; the mean is
lower because the sample ends in 2023 and the portfolio is the full
market). H=252 long-only 8.57/8.88/0.482 versus 9.20/8.70/0.562.
H=504 long-only 6.30/6.28/0.320 versus 6.21/5.86/0.323. H=252
long-short 5.82/16.21/0.095 versus 3.32/16.38/-0.060. H=504 long-short
1.29/16.21/-0.185 versus -2.67/16.38/-0.426. About 64% of H=252
decision days are in cash. Lengthening the horizon cuts the mean
again, and the short side does not help. On our lower buy-and-hold
Sharpe, H=252 long-only is slightly ahead (0.482 versus 0.434); in
the paper it is slightly behind (0.562 versus 0.658). Canonical
library stats, H=252 long-only: CAGR 8.51%, vol 8.88%, Sharpe 0.96,
MaxDD -37.5%. Buy-and-hold canonical: CAGR 10.51%, vol 16.20%,
Sharpe 0.65, MaxDD -54.6%.

ALGORITHM INTUITION: When the Treasury yield is far above the stock
market's earnings yield, relative to the last year of that gap, the signal
says equities are expensive and a crash is more likely. The trade is blunt:
after the signal, step out of the market (or short it) for one or two
years, and if another signal arrives, start the clock over.

WHEN IT WORKS: The paper's own economic section says it does not. Even
this ex-post best signal lowers the Sharpe ratio versus buy-and-hold at
both horizons. The result is a negative replication of the earlier
crash-timing claim, and that negative result is the finding.
WHEN IT DOESN'T: False alarms keep the investor in T-bills, or short,
through long bull markets. Lengthening the protection window from 252 to
504 days makes that worse (Sharpe 0.562 to 0.323 for the long-only rule).

PAPER-UNIQUE ITEMS:
- Measure: log BSEYD, not the raw P/E and not BSEYD10. Cantelli k = sqrt(3),
  rolling window h = 252, standard deviation with denominator h-1.
- The economic section does not use the Normal 95% threshold. That
  alternative is described in the paper and is not a mode here.
- Protection: the next H trading days, clock restarted by a new signal.
  Decision date t uses the signal at t; the runner earns it on t+1.
- Horizons: H = 252 and H = 504. Both are reported. Neither was picked
  from 2022-2026 performance.
- Long-short payoff during protection: 2*rf - r.
- Crash identification (D=10%, d=90) is how the paper scores hit rates.
  The trading rule does not need the crash dates. It only needs the signal.
- Earnings after June 2023 are not bundled. The signal stops. It is not
  forward-filled.

DRAWDOWN ANATOMY:
Table 4 does not report drawdowns. Observed on long-only H=252,
1963-01-02 to 2023-07-03:
1. 1974-03-15 to 1974-10-03: -37.5%. Cause: the 1973-74 bear market.
   The one-year protection did not keep the book out for the whole
   decline. Recovery: April 1978.
2. 2020-02-20 to 2020-03-23: -34.2%. Cause: the signal did not fire
   before the COVID crash, so the book was still long. Recovery:
   August 2020.
3. 2000-09-05 to 2001-04-04: -30.0%. Cause: the book was back in the
   market during part of the dot-com decline. Recovery: June 2003.
All three are observed here. They are the paper's point in portfolio
form: the signals do not reliably step aside before the large declines.

WHERE TO FIND RESULTS:
- Sandbox file: research/sandbox/sandbox_strategy_g2_crash_bseyd.py
- Tests: tests/test_g2_trend_20261128.py
- Paper map: not registered. Promotion was not requested.
- Run: python research/sandbox/sandbox_strategy_g2_crash_bseyd.py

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
    DATA,
    canonical_stats,
    ensure_offline,
    french_rf_on_dates,
    level_from_simple,
    map_monthly_to_dates,
    paper_arithmetic_stats,
    shiller_monthly,
)
from research.sandbox.litscan_common import algo_result_from_weights  # noqa: E402

ensure_offline()
CANTELLI_K = np.sqrt(3.0)  # alpha = 0.25
ROLL = 252
SAMPLE_START = pd.Timestamp("1962-01-02")
TABLE4 = {
    "buy_hold": (15.08, 16.37, 0.658),
    "long_only_h252": (9.20, 8.70, 0.562),
    "long_short_h252": (3.32, 16.38, -0.060),
    "long_only_h504": (6.21, 5.86, 0.323),
    "long_short_h504": (-2.67, 16.38, -0.426),
}


def _registry() -> dict:
    reg = {}
    for horizon in (252, 504):
        for side, label in ((False, "long-only"), (True, "long-short")):
            name = f"{'long_short' if side else 'long_only'}_h{horizon}"
            reg[name] = {
                "tickers": {"equity": "MKT", "cash": "CASH"},
                "params": {"horizon": horizon, "long_short": side},
                "description": f"log BSEYD Cantelli signal, {label}, protection {horizon} trading days.",
            }
    return reg


CRASH_BSEYD_MODE_REGISTRY = _registry()
MODES = {"ZakamulinCrashBseyd": list(CRASH_BSEYD_MODE_REGISTRY)}

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": ["DGS10"],
    "parquet": ["shiller_ie_monthly.parquet", "french_mkt_rf_daily.parquet", "french_rf_daily.parquet"],
    "csv": ["gspc_ohlc_cache.csv", "fred_cache.csv"],
}


def log_bseyd(price: pd.Series, earnings: pd.Series, yield_decimal: pd.Series) -> pd.Series:
    """log(bond yield) - log(earnings/price). All inputs aligned to `price`."""
    ey = earnings / price
    valid = (price > 0) & (earnings > 0) & (yield_decimal > 0) & ey.notna()
    out = pd.Series(np.nan, index=price.index, dtype=float)
    out.loc[valid] = np.log(yield_decimal.loc[valid]) - np.log(ey.loc[valid])
    return out


def cantelli_signal(measure: pd.Series, window: int = ROLL) -> pd.Series:
    """True when the measure exceeds its trailing mean by sqrt(3) standard deviations."""
    mu = measure.rolling(window, min_periods=window).mean()
    sigma = measure.rolling(window, min_periods=window).std(ddof=1)
    return (measure > mu + CANTELLI_K * sigma).where(mu.notna() & sigma.notna())


def protection_flag(signal: pd.Series, horizon: int) -> pd.Series:
    """Decision-date defensive flag. A signal covers the next H sessions.

    The flag is true on decision dates t, ..., t+H-1 when a signal fires at t,
    which is the set of dates whose trailing H observations contain a signal.
    Rows before the signal exists stay missing.
    """
    known = signal.notna().to_numpy()
    fired_arr = np.zeros(len(signal), dtype=bool)
    if known.any():
        fired_arr[known] = np.asarray(signal.to_numpy()[known], dtype=bool)
    fired = pd.Series(fired_arr, index=signal.index)
    covered = fired.astype(int).rolling(horizon, min_periods=1).max() > 0
    return covered.where(signal.notna())


def load_daily() -> pd.DataFrame:
    """GSPC close, Shiller earnings, monthly DGS10, and the French market."""
    gspc = pd.read_csv(DATA / "gspc_ohlc_cache.csv", parse_dates=["Date"]).set_index("Date").sort_index()
    price = gspc["Close"].astype(float)
    price = price.loc[price.index >= SAMPLE_START]
    sh = shiller_monthly()
    earnings = map_monthly_to_dates(sh["E"], price.index)
    fred = pd.read_csv(DATA / "fred_cache.csv", parse_dates=["DATE"]).set_index("DATE").sort_index()
    dgs = fred["DGS10"].astype(float).dropna() / 100.0
    bond = map_monthly_to_dates(dgs, price.index)
    mkt = pd.read_parquet(DATA / "french_mkt_rf_daily.parquet")["Mkt-RF"].astype(float) / 100.0
    mkt.index = pd.DatetimeIndex(mkt.index).tz_localize(None)
    rf = french_rf_on_dates(price.index, "D")
    mkt = mkt.reindex(price.index)
    # French Mkt-RF is excess of the T-bill. Add rf back to get the total simple return.
    total = mkt + rf
    measure = log_bseyd(price, earnings, bond)
    # Stop when earnings have run out. Do not carry the last earnings print forward.
    return pd.DataFrame({
        "P": price,
        "E": earnings,
        "BY": bond,
        "MEASURE": measure,
        "MKT": total,
        "RF": rf,
    })


def decision_weights(panel: pd.DataFrame, horizon: int, long_short: bool) -> pd.DataFrame:
    signal = cantelli_signal(panel["MEASURE"])
    defensive = protection_flag(signal, horizon)
    equity = pd.Series(np.nan, index=panel.index, dtype=float)
    known = defensive.notna()
    is_defensive = defensive.eq(True)
    if long_short:
        equity = equity.where(~known, np.where(is_defensive, -1.0, 1.0))
    else:
        equity = equity.where(~known, np.where(is_defensive, 0.0, 1.0))
    # No position on days the market return or the bill is missing.
    tradable = panel["MKT"].notna() & panel["RF"].notna()
    equity = equity.where(tradable)
    cash = 1.0 - equity
    return pd.DataFrame({"MKT": equity, "CASH": cash})


class ZakamulinCrashBseyd(Algo):
    """Leave the market for H days after a log-BSEYD Cantelli signal."""

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self.params = config["params"]
        self.tickers = config["tickers"]

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "ZakamulinCrashBseyd":
        if mode not in CRASH_BSEYD_MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        cfg = CRASH_BSEYD_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for key, value in kwargs.items():
            if key not in cfg["params"]:
                raise ValueError(f"Unknown parameter: {key}")
            cfg["params"][key] = value
        return cls(cfg)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        needed = {"MEASURE", "MKT", "RF"}
        if isinstance(prices_daily, pd.DataFrame) and needed.issubset(prices_daily.columns):
            panel = prices_daily
        else:
            panel = load_daily()
        weights = decision_weights(
            panel,
            horizon=int(self.params["horizon"]),
            long_short=bool(self.params["long_short"]),
        )
        prices = pd.DataFrame({"MKT": level_from_simple(panel["MKT"])})
        return algo_result_from_weights(
            prices, weights, initial_wealth=initial_wealth, cash_simple=panel["RF"]
        )


def main() -> None:
    panel = load_daily()
    valid = panel["MEASURE"].dropna()
    print(
        f"log BSEYD {valid.index.min().date()} .. {valid.index.max().date()} "
        f"({len(valid)} days). Earnings end with Shiller, so this stops before the paper's January 2026."
    )
    print("Traded asset is the French market, not the paper's largest-20% portfolio.")
    rf = panel["RF"]
    bh = panel["MKT"]
    # Compare on the dates the H=252 long-only rule actually has a weight.
    # That drops the 252-day threshold warm-up and stops when earnings end.
    probe = ZakamulinCrashBseyd.from_registry("long_only_h252").run_daily_direct(panel)
    live = probe.B["MKT"].notna().to_numpy()
    # The runner earns a decision on the next session, so the sample is those days.
    live_ret = np.r_[False, live[:-1]]
    start = panel.index[live_ret][0]
    end = panel.index[live_ret][-1]
    in_cash = probe.B["MKT"].eq(0).mean()
    print(f"Evaluation {start.date()} .. {end.date()}. Share of decision days in cash (H=252): {in_cash:.1%}.")
    paper_bh = paper_arithmetic_stats(bh.loc[start:end], 252, rf.loc[start:end])
    canon_bh = canonical_stats(bh.loc[start:end])
    target = TABLE4["buy_hold"]
    print(
        f"buy-hold paper {target[0]:.2f}/{target[1]:.2f}/{target[2]:.3f}  "
        f"ours {paper_bh['mean']*100:.2f}/{paper_bh['vol']*100:.2f}/{paper_bh['sharpe']:.3f}  "
        f"canonical CAGR {canon_bh['CAGR']*100:.2f}% vol {canon_bh['Vol']*100:.2f}% "
        f"Sharpe {canon_bh['Sharpe']:.3f} MaxDD {canon_bh['MaxDD']*100:.2f}%"
    )
    for mode, target in TABLE4.items():
        if mode == "buy_hold":
            continue
        strat = ZakamulinCrashBseyd.from_registry(mode)
        result = strat.run_daily_direct(panel)
        simple = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1, min_count=1).loc[start:end]
        paper = paper_arithmetic_stats(simple, 252, rf.reindex(simple.index))
        canon = canonical_stats(simple)
        print(
            f"{mode:18} paper {target[0]:6.2f}/{target[1]:6.2f}/{target[2]:6.3f}  "
            f"ours {paper['mean']*100:6.2f}/{paper['vol']*100:6.2f}/{paper['sharpe']:6.3f}  "
            f"CAGR {canon['CAGR']*100:5.2f}% vol {canon['Vol']*100:5.2f}% "
            f"Sharpe {canon['Sharpe']:.3f} MaxDD {canon['MaxDD']*100:.1f}%"
        )


if __name__ == "__main__":
    main()
