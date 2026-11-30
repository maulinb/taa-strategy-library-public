#!/usr/bin/env python3
"""BestFolio HAA-Gated Triplet — explicit reconstruction.

Rule source: https://bestfolio.app/strategies/haa-gated-triplet
Monthly month-end signals, next-month execution. TIP 13612U is the regime
gate. Risk-off: best 13612U momentum of IEF/BIL. Risk-on: score the ten
risk assets by mean 3/6/12m return, retain those beating BIL, take top five,
then choose the three with lowest mean pairwise trailing 12m correlation.

The ten ETF proxies below are a documented reconstruction of the asset
classes described by BestFolio, not a claim that every historical stand-in
matches its internal database. No synthetic history is backfilled.


SOURCE:
  BestFolio HAA Gated Triplet methodology (2026), as captured in the
  repository's HAA literature notes. This is an ETF-era proxy
  reconstruction; the exact source universe/history is not claimed.

ALGORITHM INTUITION:
  TIP 13612U is the canary. When it is healthy, rank the offensive
  universe by 13612U, retain the top five, then choose the three
  least-correlated candidates using trailing 12-month returns.
  When the canary fails, rotate to the stronger defensive asset.

WHEN IT WORKS / WHEN IT DOESN'T:
  The correlation filter may diversify a concentrated momentum
  basket during ordinary rotations. It can lag a sharp reversal,
  and correlation estimates are unstable during crises. No local
  performance claim is made until a real price-panel run completes.

PAPER-UNIQUE ITEMS:
  This is a distinct top-five-then-lowest-correlation-three design,
  not ordinary HAA top-four. The universe is a documented proxy;
  do not describe it as an exact replication.

DRAWDOWN ANATOMY:
  Not yet measured on the repository's official daily panel.
  Do not infer a drawdown profile from the published source or
  from synthetic unit-test data.

WHERE TO FIND RESULTS:
  Rules: docs/specs/strategy_haa_gated_triplet.md.
  Implementation: strategy_haa_gated_triplet.py.
  Unit tests: tests/test_haa_gated_triplet.py. Performance results
  are pending a completed data-backed run.

MAINTENANCE NOTE:
  Preserve month-end signal timing and next-period execution.
  Update this docstring and the spec together if the universe,
  canary, correlation window, or selection count changes.
"""
import itertools
import numpy as np
import pandas as pd
from algo import Algo
from result import AlgoResult

DATA_SOURCES = {
    "yahoo": ["BIL", "EEM", "GLDM", "IEF", "IEFA", "IWM", "PDBC", "QQQ", "SPY", "TIP", "TLT", "VNQ"],
    "fmp": [], "fred": [], "parquet": [], "csv": [],
}

HAA_GATED_TRIPLET_REGISTRY = {
    "haa_gated_triplet": {
        "label": "HAA-Gated Triplet (BestFolio reconstruction)",
        "risk_assets": ["SPY", "QQQ", "IWM", "VNQ", "IEF", "TLT", "IEFA", "EEM", "PDBC", "GLDM"],
        "canary": "TIP", "defensive": ["IEF", "BIL"], "cash": "BIL",
        "canary_months": [1, 3, 6, 12], "score_months": [3, 6, 12],
        "top_k": 5, "group_n": 3, "corr_months": 12,
    }
}
MODE_REGISTRY = HAA_GATED_TRIPLET_REGISTRY
MODES = {"HAAGatedTriplet": ["haa_gated_triplet"]}


class HAAGatedTriplet(Algo):
    PRICE_TYPE = "absolute"

    @classmethod
    def from_registry(cls, mode="haa_gated_triplet", **kwargs):
        key = mode.lower()
        if key not in HAA_GATED_TRIPLET_REGISTRY:
            raise ValueError(f"Unknown HAA-Gated Triplet mode: {mode}")
        cfg = dict(HAA_GATED_TRIPLET_REGISTRY[key])
        return cls(config=cfg, mode=key, **kwargs)

    def __init__(self, config=None, mode="haa_gated_triplet", **kwargs):
        cfg = dict(config or HAA_GATED_TRIPLET_REGISTRY["haa_gated_triplet"])
        super().__init__(min_history_months=14, **kwargs)
        self.config, self.mode = cfg, mode
        self.funds = list(cfg["risk_assets"])
        self.canary = cfg["canary"]
        self.defensive = list(cfg["defensive"])
        self.cash = cfg["cash"]
        self.investable = sorted(set(self.funds + self.defensive + [self.canary]))
        self._start_date = None

    @staticmethod
    def _score(prices, months):
        # Missing observations remain missing. Do not let pandas' implicit
        # pct_change fill policy manufacture returns across data gaps.
        return sum(
            prices.pct_change(m, fill_method=None) for m in months
        ) / len(months)

    def compute_valid_start_date(self, prices_daily):
        missing = [a for a in self.investable if a not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")
        pm = prices_daily[self.investable].groupby(prices_daily.index.to_period("M")).tail(1)
        need = max(max(self.config["canary_months"]), max(self.config["score_months"]),
                   self.config["corr_months"]) + 1
        valid = []
        for a in self.investable:
            s = pm[a].dropna()
            if len(s) < need:
                raise ValueError(f"{a} has {len(s)} monthly observations; {need} required")
            valid.append(s.index[need - 1])
        return max(valid)

    def _compute_monthly_weights(self, prices_daily):
        pm = prices_daily[self.investable].groupby(
            prices_daily.index.to_period("M")
        ).tail(1)
        canary_score = self._score(pm[self.canary], self.config["canary_months"])
        score_cols = self.funds + [self.cash]
        score = self._score(pm[score_cols], self.config["score_months"])
        # Correlation inputs use explicit no-fill monthly returns too.
        returns = pm[self.funds].pct_change(fill_method=None)
        B = pd.DataFrame(np.nan, index=pm.index, columns=self.investable)

        for date in pm.index:
            tip = canary_score.loc[date]
            if pd.isna(tip):
                continue
            if tip <= 0:
                defensive_scores = self._score(
                    pm.loc[:date, self.defensive], self.config["canary_months"]
                ).iloc[-1]
                if defensive_scores.notna().any():
                    B.loc[date, defensive_scores.idxmax()] = 1.0
                continue

            row = score.loc[date]
            if self.cash not in row or pd.isna(row[self.cash]):
                continue
            qualified = [a for a in self.funds
                         if pd.notna(row[a]) and row[a] > row[self.cash]]
            ranked = sorted(qualified, key=lambda a: row[a], reverse=True)[
                :self.config["top_k"]
            ]
            if len(ranked) < self.config["group_n"]:
                B.loc[date, self.cash] = 1.0
                continue
            corr = returns.loc[:date].tail(self.config["corr_months"]).corr()
            best_group, best_corr = None, np.inf
            for group in itertools.combinations(ranked, self.config["group_n"]):
                vals = [corr.loc[a, b] for a, b in itertools.combinations(group, 2)]
                vals = [v for v in vals if pd.notna(v)]
                if len(vals) != 3:
                    continue
                mean_corr = float(np.mean(vals))
                if mean_corr < best_corr:
                    best_group, best_corr = group, mean_corr
            chosen = list(best_group) if best_group else ranked[:self.config["group_n"]]
            for asset in chosen:
                B.loc[date, asset] = 1.0 / len(chosen)
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        weights = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        self._start_date = start
        px = prices_daily[self.investable].loc[start:].sort_index()
        # Do not forward-fill across missing observations: an absent close
        # must not manufacture a return from a stale price.
        X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        decided = weights.notna().any(axis=1)
        weights = weights.copy()
        weights.loc[decided] = weights.loc[decided].fillna(0.0)
        B = weights.reindex(weights.index.union(px.index).sort_values()).ffill()
        B = B.reindex(px.index).fillna(0.0).reindex(columns=self.investable)
        sums = B.sum(axis=1)
        active = sums > 1e-12
        if active.any() and not np.allclose(sums.loc[active], 1.0, atol=1e-10):
            raise RuntimeError("HAA-Gated Triplet weights do not sum to one")
        result = AlgoResult(X, B, initial_wealth=initial_wealth)
        result.mode = self.mode
        return result

    def run(self, S, n_jobs=1, log_progress=True):
        clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(clean)
