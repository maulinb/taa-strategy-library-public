#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Minervini Trend Template — Stage-2 stock selection system.

SOURCE:
  - Paper/site: Mark Minervini, "Trade Like a Stock Market Wizard" (2013,
    McGraw-Hill) and "Think & Trade Like a Champion" (2017). The 8-condition
    Trend Template is Minervini's published Stage-2 (uptrend) checklist from
    the books and his Minervini Private Access materials.
  - Replication status: RULES FROM PUBLISHED SOURCE, with labeled proxies.
    Minervini publishes no single composite backtest with CAGR/Sharpe/MaxDD
    for the template itself (his documented results are contest/audited
    personal trading records, not a rules-based index) — so there is no
    published number to validate against. Our measured numbers stand alone.
  - What we implemented: monthly screen of the S&P 500 point-in-time
    membership (data.investable_universe.members_on — no survivorship bias
    by construction). A stock qualifies only if ALL 8 hold at month-end:
      1. price > 150-day MA and price > 200-day MA
      2. 150-day MA > 200-day MA
      3. 200-day MA trending up (today > 20 trading days ago)
      4. 50-day MA > 150-day MA and 50-day MA > 200-day MA
      5. price > 50-day MA
      6. price >= 30% above 52-week low
      7. price within 25% of 52-week high (price >= 0.75 * 52wk high)
      8. relative-strength proxy: 12-1 momentum percentile rank >= 70
         within the screened universe (Minervini's RS rating is IBD's
         proprietary 1-99 score; our percentile proxy is labeled)
    Equal-weight all qualifiers (cap 50 names; fewest-qualifier months may
    hold fewer). Months with zero qualifiers -> 100% BIL.
  - Validation: ours 16.35%/0.69/-51.31%, avg 23.1 names
    (1995-10-31->2026-10-09; runner convention B.shift(1), next-day
    execution; clean BIL cash series). No published composite backtest
    exists; numbers stand alone. See data/minervini_validation.csv.
    NOTE 2026-10-12: main() used res.equity (same-day weights = 1-day
    lookahead) — measured 19.01%/0.80/-52.23% on the same data. Fixed to
    B.shift(1); docstring updated. The older 13.43%/0.57/-56.58% figure
    was from the pre-Oct-10 narrower price panel and is superseded.
  - Our deviations: (1) RS rating -> momentum-percentile proxy (labeled).
    (2) Minervini's 7-8% stop-loss is a per-trade rule; a monthly-rebalanced
    index backtest cannot model intra-month stops faithfully, so it is NOT
    modeled — documented, not hidden. (3) Minervini also uses earnings/
    sales growth and institutional sponsorship screens; we implement the
    price-template core only (labeled subset).

ALGORITHM INTUITION:
  Stage-2 uptrends are where the big money is made: institutional
  accumulation pushes price above all major moving averages in the right
  order (50 > 150 > 200), the long trend is rising, the stock is closer to
  its highs than its lows, and it's already outperforming 70% of peers.
  The template is a consensus filter — each condition is weak alone, but a
  stock passing all eight is statistically in the market's leadership
  cohort. Equal-weighting the qualifiers bets the leadership cohort beats
  the index.

WHEN IT WORKS:
  Sustained bull markets with clear leadership (2013, 2017, 2019, 2021):
  qualifiers concentrate in leaders and ride them. Works when trends
  persist for months, because the monthly screen holds winners while they
  keep qualifying.
  [inferred from strategy type]

WHEN IT DOESN'T:
  Choppy / rotational markets: qualifiers get stopped out of the template
  and the screen churns (high turnover, whipsaw). Bear markets: zero
  qualifiers -> BIL, which protects capital but the re-entry lags the
  V-bottom (the template needs 200 days of repair before re-qualifying).
  Flash crashes: no intra-month stop is modeled, so the backtest understates
  what a real stop would have saved — and overstates recovery speed.
  [inferred from strategy type]

PAPER-UNIQUE ITEMS:
  - The 8 conditions are Minervini's verbatim template (books, 2013/2017).
  - PIT membership via data.investable_universe (no survivorship bias) —
    critical for a leadership screen, since dropped laggards would
    otherwise flatter results.
  - Price panel: data/sp500_prices.parquet overlaid with
    data/sp500_pit_prices.parquet (removed members), same as
    strategy_stockmom.py.
  - 52-week high/low from daily closes (252 trading days).
  - BIL cash slot from data/taa_prices.csv when no qualifiers.

DRAWDOWN ANATOMY:
  - Episode: 2020 COVID crash. Template names collapsed through all MAs;
    screen went largely to BIL, but names that qualified in Feb were held
    into March (monthly rebalance, no stop modeled).
    Cause: exogenous shock.
    Mechanism: monthly cadence + no stop = full-month exposure to the
    fastest down-months.
    Recovery: re-qualification lagged the V-recovery (200d MA repair).
    Lesson: the template is a bull-market system; expect deep participation
    in the first month of any crash.
    [inferred — update with observed episodes after validation]
  - Episode: 2022 bear market. Expect extended BIL periods with whipsaw
    re-entries on bear rallies.
    [inferred — update with observed episodes after validation]
  - Episode: observed episodes appended after the validation run below.
    [to be observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "minervini")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/minervini_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_pit_prices.parquet", "sp500_prices.parquet"],
    "csv": ["minervini_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
MAIN_PANEL = os.path.join(DATA, "sp500_prices.parquet")
PIT_PANEL = os.path.join(DATA, "sp500_pit_prices.parquet")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# ============================================================
# MINERVINI MODE REGISTRY
# ============================================================
MINERVINI_MODE_REGISTRY = {
    "minervini_template": {
        "label": "Minervini 8-point Trend Template (SP500 PIT, monthly, EW)",
        "tickers": {"cash": "BIL"},
        "index": "sp500",
        "max_names": 50,
        "rs_percentile": 70,
        "citation": (
            "Minervini (2013/2017) Trend Template: price>150d&200d MA, "
            "150d>200d MA, 200d rising, 50d>150d&200d, price>50d, +30% above "
            "52wk low, within 25% of 52wk high, RS>=70 (momentum-percentile "
            "proxy). PIT membership, monthly rebalance, BIL when empty."
        ),
    },
}

MODE_REGISTRY = MINERVINI_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"MinerviniTemplate": ["minervini_template"]}


def load_stock_panel():
    main = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    pit = pd.read_parquet(ensure_cache("sp500_pit_prices.parquet")).sort_index()
    extra = [c for c in pit.columns if c not in main.columns]
    if extra:
        combined = pd.concat([main, pit[extra].reindex(main.index)], axis=1)
    else:
        combined = main
    return combined


class MinerviniTemplate(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MinerviniTemplate":
        key = mode.lower()
        if key not in MINERVINI_MODE_REGISTRY:
            raise ValueError(f"Unknown Minervini mode: {mode}")
        cfg = MINERVINI_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return MinerviniTemplate(
            tickers=tickers,
            mode=key,
            index=kwargs.pop("index", cfg.get("index", "sp500")),
            max_names=kwargs.pop("max_names", cfg.get("max_names", 50)),
            rs_percentile=kwargs.pop("rs_percentile", cfg.get("rs_percentile", 70)),
            **kwargs,
        )

    def __init__(self, tickers, mode="minervini_template", index="sp500", max_names=50, rs_percentile=70, **kwargs):
        super().__init__(min_history_months=14, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.index = index
        self.max_names = max_names
        self.rs_percentile = rs_percentile
        self.cash = self.tickers["cash"]
        self.investable = []
        self._picks = {}

    def _compute_monthly_weights(self, px_daily):
        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        ma50 = px_daily.rolling(50).mean()
        ma150 = px_daily.rolling(150).mean()
        ma200 = px_daily.rolling(200).mean()
        hi52 = px_daily.rolling(252).max()
        lo52 = px_daily.rolling(252).min()
        # 12-1 momentum for RS proxy (month-end based)
        px_m = month_end(px_daily[px_daily.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = (
            px_daily[px_daily.notna().any(axis=1)]
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index
        mom = px_m.shift(1) / px_m.shift(13) - 1.0

        all_tickers = sorted(set(px_daily.columns) - {self.cash})
        cols = all_tickers + [self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        first_valid = ma200.dropna(how="all").index.min()
        for rdate in months:
            if rdate < first_valid:
                continue
            try:
                members = set(members_on(self.index, rdate.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            # month-end snapshot values (use last trading day <= month end)
            d = px_daily.index[px_daily.index <= rdate].max()
            p = px_daily.loc[d]
            m50, m150, m200 = ma50.loc[d], ma150.loc[d], ma200.loc[d]
            m200_prev = ma200.loc[px_daily.index[px_daily.index <= d][-21]]
            h52, l52 = hi52.loc[d], lo52.loc[d]
            mrow = mom.loc[rdate] if rdate in mom.index else pd.Series(dtype=float)

            qual = []
            # Sorted for determinism: set iteration order is hash-randomized
            # per process (PYTHONHASHSEED), which used to make picks vary
            # run to run.
            for t in sorted(members):
                if t not in px_daily.columns:
                    continue
                try:
                    pv = p[t]
                    if not np.isfinite([pv, m50[t], m150[t], m200[t], m200_prev[t], h52[t], l52[t]]).all():
                        continue
                except KeyError:
                    continue
                if not (pv > m150[t] and pv > m200[t]):
                    continue
                if not (m150[t] > m200[t]):
                    continue
                if not (m200[t] > m200_prev[t]):
                    continue
                if not (m50[t] > m150[t] and m50[t] > m200[t]):
                    continue
                if not (pv > m50[t]):
                    continue
                if not (pv >= 1.30 * l52[t]):
                    continue
                if not (pv >= 0.75 * h52[t]):
                    continue
                qual.append(t)
            # RS proxy: 12-1 momentum percentile >= threshold among qualifiers
            if qual and len(mrow):
                mq = mrow[qual].dropna()
                if len(mq):
                    cutoff = np.percentile(mq.values, self.rs_percentile)
                    qual = [t for t in qual if mrow[t] >= cutoff]
            # Deterministic truncation: sort qualifiers by the RS proxy
            # (12-1 momentum) descending before taking the top max_names.
            # Previously qual inherited set-iteration order from `members`
            # (hash-randomized per process), so results varied run to run.
            if qual and len(mrow):
                qual = sorted(qual, key=lambda t: mrow[t], reverse=True)
            qual = qual[: self.max_names]
            self._picks[rdate] = qual
            if qual:
                w = 1.0 / len(qual)
                for t in qual:
                    B.loc[rdate, t] = w
            else:
                B.loc[rdate, self.cash] = 1.0

        # ffill holdings between monthly rebalances
        first_r = next((d for d in months if d in self._picks and d >= first_valid), None)
        if first_r is None:
            return B
        rvalid = [d for d in months if d >= first_r]
        B = B.loc[rvalid].reindex(months).ffill().fillna(0.0)
        sums = B.sum(axis=1)
        active = sums > 1e-12
        bad = active & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"Minervini weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        panel = prices_daily if prices_daily is not None else load_stock_panel()
        B_m = self._compute_monthly_weights(panel)
        if prices_daily is not None:
            bil_d = prices_daily[self.cash].astype(float)
        else:
            bil_d = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True)[self.cash].astype(float)
        px = panel.copy()
        px[self.cash] = bil_d
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in MINERVINI_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = MinerviniTemplate.from_registry(mode)
            res = algo.run(None)
            # Standalone main(): no runner shift — lag explicitly.
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
            s = compute_stats(eq)
            n_picks = np.mean([len(v) for v in algo._picks.values()]) if algo._picks else 0
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  avg names {n_picks:.1f}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "avg_names": n_picks,
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "minervini_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    print("Note: no published composite backtest exists for the template; numbers stand alone.")


if __name__ == "__main__":
    main()
