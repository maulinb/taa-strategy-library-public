#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Anginer, D., Ray, S., Seyhun, H.N. & Xu, Z. (2024),
    "Expensive anomalies and the cross-section of stock returns"
    (title reconstructed from abstract), Journal of Empirical Finance
    75: 101440. DOI: 10.1016/j.jempfin.2023.101440
  - Status: LABELED RECONSTRUCTION — built from the paper's abstract/
    headline claims only (full text not available). Do NOT attribute
    specific thresholds, anomaly sets, or results to Anginer et al.
  - What we implemented: time four standard long-short anomaly legs by
    their "orientation" — whether each anomaly looks cheap or expensive
    relative to its own history, conditioned on its recent momentum:
      legs (all ETF-implementable):
        value         long IWD / short IWF   (HML proxy)
        momentum      long MTUM / short SPY  (UMD proxy)
        size          long IWM / short SPY   (SMB proxy)
        profitability long QUAL / short SPY  (RMW proxy)
      orientation at month-end T (PIT):
        value_spread_i(T) = (cumret_long / cumret_short)(T) vs its
          trailing 36-month median -> cheap_i = below median
          (task spec: "cheap = value spread below median").
        mom_i(T) = 12-1 month return of the leg's long-minus-short
          spread -> positive if > 0
          (task spec: "(or value leg positive momentum)").
      favorable_i   = cheap_i AND mom_i > 0  -> hold the leg
      unfavorable_i = NOT cheap_i AND mom_i < 0 -> avoid (longonly) or
                      REVERSE the leg (longshort)
      neutral (mixed signals) -> no position.
    Modes: anomalyorient_longonly (favorable legs' long ETFs, equal
    weight; all-neutral -> SHY), anomalyorient_longshort (favorable
    +1/-1 per leg, unfavorable -1/+1 per leg, neutral flat;
    dollar-neutral, gross <= 2x).
  - Deviations from the paper (abstract-only; all labeled):
      * Anomaly legs are ETF pairs, not the paper's characteristic-
        sorted stock portfolios; the "value spread" is a relative
        price ratio of the two ETFs, not a book-to-market spread.
      * Only 4 legs (value/momentum/size/profitability); no investment
        (CMA) leg — no clean single-ETF investment-factor proxy exists
        in the local panel (documented gap, not silent).
      * Orientation windows (36m median, 12-1 momentum) are OUR labeled
        parameterization of "vs history"; the abstract gives no windows.
      * Monthly rebalance, month-end signal -> position from the next
        trading day (daily shift-1 book, close-to-close; NOT next-open —
        ETF opens unavailable locally; labeled).
      * No short rebate / no financing cost on the longshort mode
        (engine semantics, same as strategy_bab.py — labeled).
      * Window: QUAL inception 2013-07 -> 36m orientation warmup puts
        the first signal ~2016-08.
  - Published numbers we validate against: none quotable from the
    abstract; validation is directional — does timing by orientation
    beat static equal-weight legs?
  - Validation (measured) 2026-10-14, see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Anomalies are not always worth holding: a value or momentum leg that
  has become expensive relative to its own history (long basket bid up
  vs the short basket) has, on average, lower forward returns — the
  premium has been "used up". Conversely a cheap anomaly with positive
  momentum is being re-priced in the right direction: hold it. Timing
  anomalies by orientation is the cross-sectional analogue of value-
  timing the market: buy the premium when it is on sale and trending,
  step aside (or fade it) when it is expensive and rolling over.

WHEN IT WORKS:
  Factor rotations with clean leadership changes (2020-2021 value
  comeback: value leg cheap + momentum turning positive -> held; 2022
  derating: expensive growth/momentum legs reversed or avoided). Long
  factor trends where 12-1 momentum aligns with the cheap/expensive
  read for months at a time.

WHEN IT DOESN'T:
  Whipsaw rotations where the orientation flips monthly (2018-2019,
  2025): the 12-1 momentum leg lags the turn and the strategy holds the
  wrong side through the reversal. Secular drifts where a leg stays
  "expensive" for years while still earning its premium (quality/
  profitability 2017-2021: QUAL persistently "expensive" vs SPY on the
  relative-price ratio — the orientation shorts/avoid a winner).

PAPER-UNIQUE ITEMS:
  - cumret series: (1 + daily simple returns).cumprod() from the first
    common valid date, per leg; rel_ratio_i = cumret_long/cumret_short.
  - cheap_i(T): rel_ratio_i(T) < trailing-36-month median of the
    month-end rel_ratio series (min_periods=36; strictly trailing, PIT).
  - mom_i(T): rel_ratio_i(T-1m)/rel_ratio_i(T-12m) - 1 > 0 (12-1 on the
    spread; the T-1m skip avoids microstructure reversal; PIT).
  - Weights, N=4 legs:
      longonly:   w = 1/K on the LONG ETF of each favorable leg
                  (K = # favorable); K = 0 -> 100% SHY.
      longshort:  favorable   -> +1/N long ETF, -1/N short ETF
                  unfavorable -> -1/N long ETF, +1/N short ETF
                  neutral     -> 0. Net 0, gross <= 2.
  - Execution: month-end signal at close -> daily target book ffill +
    shift(1) (position earns from the next trading day's close).
  - Trading-days-only: weekend rows filtered on the tickers used.
  - Costs: none charged (labeled; monthly rebalance, turnover modest).
  - Ticker roles per leg in MODE_PARAMS (per-algorithm convention).

DRAWDOWN ANATOMY:
  (Measured 2026-10-14; see WHERE TO FIND RESULTS.)
  - longonly: MaxDD -19.17%, peak 2021-11-08 -> trough 2023-03-13 (the
    2022 bear market). Worst months: Apr-2024 -5.5%, Mar-2026 -5.0%.
    Mechanism (observed): the strategy sat in SHY 60.6% of the time,
    so the drawdown is NOT a crash — it is a grinding opportunity-cost
    bleed: held equity legs through the 2022 derating while the
    orientation stayed "favorable" too long, then sat in cash through
    the 2023-2024 recovery (value/momentum legs never jointly cheap +
    positive-momentum). Classic timing whipsaw, slow-motion.
  - longshort: MaxDD -5.61%, peak 2016-11-23 -> trough 2022-05-24; worst
    month May-2026 -2.4%. Mechanism (observed): the book is flat most
    months (avg gross 0.33x — mixed signals are common), so losses come
    from the reversed (unfavorable) legs drifting against the position
    in years when "expensive" anomalies kept earning premia (notably
    profitability/quality 2017-2021, shorted as "expensive").
  - Observed vs inferred: depths/dates observed; the 2023-24 cash-drag
    and quality-short attributions are inferred from the position book
    — needs review.
  - Honest verdict: vs SPY (15.40%/0.90/-33.72% same window) the
    longonly mode trades ~5.5pp of CAGR for a much smaller drawdown
    (Sharpe 1.08 vs 0.90). The longshort mode (0.23%/0.13) beats static
    equal-weight legs (-2.46%/-0.47) but is economically ~zero — the
    orientation timing does not rescue the 2016-2026 factor drought in
    dollar-neutral form.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "anomalyorient")
  - Strategy-specific: data/anomalyorient_validation_20261014.csv
  - Plots: plots/ (dashboard PNGs named by strategy)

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

import pandas as pd

from algo import Algo
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["IWD", "IWF", "IWM", "MTUM", "QUAL", "SHY", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["anomalyorient_validation_20261014.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PRICES = os.path.join(DATA, "taa_prices.csv")

MED_WINDOW_M = 36  # trailing months for the value-spread median
CASH = "SHY"

# leg -> (long ETF, short ETF)
LEGS = {
    "value": ("IWD", "IWF"),  # HML proxy
    "momentum": ("MTUM", "SPY"),  # UMD proxy
    "size": ("IWM", "SPY"),  # SMB proxy
    "profitability": ("QUAL", "SPY"),  # RMW proxy
}

MODE_PARAMS = {
    # Favorable legs' long ETFs, equal weight; none favorable -> SHY.
    "anomalyorient_longonly": {"longshort": False, "legs": LEGS, "tickers": {"cash": CASH}},
    # Favorable +1/-1, unfavorable -1/+1 per leg, neutral flat.
    "anomalyorient_longshort": {"longshort": True, "legs": LEGS, "tickers": {"cash": CASH}},
}
MODE_REGISTRY = {k: None for k in MODE_PARAMS}  # filled after class def


# ============================================================
# STRATEGY
# ============================================================
class AnomalyOrient(Algo):
    """Anginer, Ray, Seyhun & Xu (2024) expensive-anomalies timing —
    labeled reconstruction with ETF legs."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "AnomalyOrient":
        key = mode.lower()
        if key not in MODE_PARAMS:
            raise ValueError(f"Unknown anomalyorient mode: {mode}")
        cfg = MODE_PARAMS[key].copy()
        return AnomalyOrient(mode=key, **cfg, **kwargs)

    def __init__(
        self,
        mode="anomalyorient_longonly",
        longshort=False,
        legs=None,
        tickers=None,
        med_window_m=MED_WINDOW_M,
        **kwargs,
    ):
        super().__init__(min_history_months=med_window_m + 13, **kwargs)
        self.mode = mode
        self.longshort = bool(longshort)
        self.legs = legs or {}
        self.cash = (tickers or {}).get("cash", CASH)
        self.med_window_m = int(med_window_m)
        etfs = {t for pair in self.legs.values() for t in pair}
        self.investable = sorted(etfs | {self.cash})

    # ---------------- data ----------------
    def _load_data(self):
        px = pd.read_csv(PRICES, index_col=0, parse_dates=True)
        px = px[[t for t in self.investable if t in px.columns]]
        px = px[px.index.weekday < 5]  # trading-days-only (tickers used)
        return px.dropna()  # common valid history

    # ---------------- orientation ----------------
    def _orientation(self, px):
        """Month-end orientation per leg: (cheap, mom_pos) booleans."""
        months = month_end(px, "last").index
        month_end(px, "last")
        orient = {}
        for leg, (lo, sh) in self.legs.items():
            cum_l = (1 + px[lo].pct_change(fill_method=None)).cumprod()
            cum_s = (1 + px[sh].pct_change(fill_method=None)).cumprod()
            ratio = month_end(cum_l / cum_s, "last")
            med = ratio.rolling(self.med_window_m, min_periods=self.med_window_m).median()
            cheap = ratio < med
            mom_raw = ratio.shift(1) / ratio.shift(12) - 1
            mom = mom_raw > 0
            ready = med.notna() & mom_raw.notna()
            orient[leg] = pd.DataFrame({"cheap": cheap, "mom_pos": mom, "ready": ready}, index=months)
        return orient, months

    # ---------------- weights ----------------
    def _monthly_weights(self, px):
        orient, months = self._orientation(px)
        n = len(self.legs)
        B = pd.DataFrame(0.0, index=months, columns=self.investable)
        for T in months:
            fav, unfav = [], []
            skip = False
            for leg, (lo, sh) in self.legs.items():  # noqa: B007, B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                row = orient[leg].loc[T]
                if not bool(row["ready"]):
                    skip = True
                    break  # warmup: orientation not ready for this month
                if bool(row["cheap"]) and bool(row["mom_pos"]):
                    fav.append(leg)
                elif (not bool(row["cheap"])) and (not bool(row["mom_pos"])):
                    unfav.append(leg)
            if skip:
                continue
            if self.longshort:
                for leg in fav:
                    lo, sh = self.legs[leg]
                    B.loc[T, lo] += 1.0 / n
                    B.loc[T, sh] -= 1.0 / n
                for leg in unfav:
                    lo, sh = self.legs[leg]
                    B.loc[T, lo] -= 1.0 / n
                    B.loc[T, sh] += 1.0 / n
            else:
                if fav:
                    for leg in fav:
                        B.loc[T, self.legs[leg][0]] += 1.0 / len(fav)
                else:
                    B.loc[T, self.cash] = 1.0
        nz = B.abs().sum(axis=1) > 1e-12
        return B.loc[nz[nz].index[0] :] if nz.any() else B.iloc[0:0]

    # ---------------- execution ----------------
    def run_daily_direct(self, px, B_m, initial_wealth=1.0) -> AlgoResult:
        start = B_m.index[0]
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = B_m.index.union(px.index).sort_values()
        # Convention A (2026-10-15 #136 fix): B[t] = weights DECIDED at
        # close t. The runner's B.shift(1) applies the one trading-day
        # execution lag. (The inner .shift(1) used to bake the lag into
        # the returned B, so the runner double-lagged by two days.)
        B_d = B_m.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.execution = "close+1 (shift-1 daily book; see PAPER-UNIQUE ITEMS)"
        return res

    def run(self, S=None, n_jobs=1, log_progress=True):
        px = self._load_data()
        B_m = self._monthly_weights(px)
        if B_m.empty or (B_m.abs().sum(axis=1) <= 1e-12).all():
            raise ValueError("No valid anomaly orientation signal.")
        return self.run_daily_direct(px, B_m)


MODE_REGISTRY = {k: AnomalyOrient for k in MODE_PARAMS}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"AnomalyOrient": ["anomalyorient_longonly", "anomalyorient_longshort"]}


# ============================================================
# VALIDATION
# ============================================================
def main():
    from stock_pit import metrics

    rows = []
    for mode in MODE_PARAMS:
        a = AnomalyOrient.from_registry(mode)
        res = a.run()
        eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod()
        active = res.B.abs().sum(axis=1) > 1e-12
        eq = eq.loc[active[active].index[0] :]
        cagr, sharpe, maxdd, years = metrics(eq)
        assert not res.B.isna().any().any(), "NaN in daily weights!"
        rows.append(
            {
                "mode": mode,
                "CAGR": round(cagr, 4),
                "Sharpe": round(sharpe, 4),
                "MaxDD": round(maxdd, 4),
                "years": round(years, 2),
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
            }
        )
        print(
            f"{mode:26s} CAGR {cagr:7.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  {eq.index[0].date()} -> "
            f"{eq.index[-1].date()}"
        )
    out = os.path.join(DATA, "anomalyorient_validation_20261014.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print("wrote", out)


if __name__ == "__main__":
    main()
