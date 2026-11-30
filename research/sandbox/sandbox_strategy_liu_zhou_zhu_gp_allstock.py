"""Liu-Zhou-Zhu GP mean-variance-efficient all-stock portfolio objective.

Specification source: 2023 AEA version of "Maximizing the Sharpe Ratio: A
Genetic Programming Approach", Internet Appendix A. The GP maps stock
characteristics to signed raw weights and normalizes them to unit gross
exposure: w_i = G(Phi_i) / sum_j |G(Phi_j)|. Fitness is the Sharpe ratio of
the resulting portfolio excess-return time series. This is distinct from the
main-paper top-decile-minus-bottom-decile spread objective.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from research.sandbox.sandbox_strategy_liu_zhou_zhu_gp_sharpe import (
    GPConfig,
    GeneticProgrammingSharpe,
    _EPS,
    _eval,
    _sharpe,
)


class GeneticProgrammingMaxSharpePortfolio(GeneticProgrammingSharpe):
    """GP portfolio weights over all stocks, maximizing portfolio excess Sharpe."""

    def __init__(self, config: GPConfig | None = None):
        # Appendix A selects Pop=200, Gen=10 for the all-stock objective.
        config = config or GPConfig(
            population=200,
            generations=10,
            ensemble_runs=5,
            top_models=5,
        )
        super().__init__(config)

    @classmethod
    def _prepare_training_panel(
        cls,
        panel: pd.DataFrame,
        features: list[str],
    ) -> tuple[pd.DataFrame, np.ndarray]:
        frame, x = cls._prepare_features(panel, features)
        if "next_excess_ret" not in frame.columns:
            raise ValueError("all-stock GP panel requires next_excess_ret")
        if not np.isfinite(frame["next_excess_ret"].to_numpy(dtype=float)).all():
            raise ValueError("next_excess_ret must be finite")
        return frame, x

    def _ensemble_scores(self, x: np.ndarray) -> np.ndarray:
        if not self.models_:
            raise RuntimeError("fit must be called before scoring")
        return np.mean([_eval(model.tree, x) for model in self.models_], axis=0)

    def _portfolio_returns_from_scores(
        self,
        frame: pd.DataFrame,
        scores: np.ndarray,
        excess_returns: np.ndarray,
        gross_exposure: float = 1.0,
    ) -> pd.Series:
        if not np.isfinite(gross_exposure) or gross_exposure <= 0:
            raise ValueError("gross_exposure must be finite and positive")
        work = frame[["date"]].copy()
        work["score"] = np.asarray(scores, dtype=float)
        work["excess_ret"] = np.asarray(excess_returns, dtype=float)
        groups = work.groupby("date", sort=True)
        counts = groups.size()
        gross_scores = groups["score"].transform(lambda s: s.abs().sum()).to_numpy(dtype=float)
        raw_scores = work["score"].to_numpy(dtype=float)
        weights = np.divide(
            raw_scores,
            gross_scores,
            out=np.zeros_like(raw_scores),
            where=gross_scores > _EPS,
        ) * gross_exposure
        work["weighted_excess_ret"] = weights * work["excess_ret"].to_numpy(dtype=float)
        returns = work.groupby("date", sort=True)["weighted_excess_ret"].sum()
        valid_dates = counts[counts >= self.config.min_assets_per_month].index
        valid_gross = work.groupby("date", sort=True)["score"].apply(
            lambda s: float(s.abs().sum())
        )
        valid_dates = valid_dates.intersection(valid_gross[valid_gross > _EPS].index)
        return returns.loc[valid_dates].astype(float).sort_index()

    def _fitness(self, tree, frame: pd.DataFrame, x: np.ndarray) -> float:
        scores = _eval(tree, x)
        portfolio = self._portfolio_returns_from_scores(
            frame,
            scores,
            frame["next_excess_ret"].to_numpy(dtype=float),
            gross_exposure=1.0,
        )
        return _sharpe(portfolio)

    def spread_returns(self, panel: pd.DataFrame) -> pd.Series:
        raise NotImplementedError(
            "the all-stock GP optimizes a weighted portfolio; use portfolio_returns()"
        )

    def portfolio_weights(
        self,
        panel: pd.DataFrame,
        *,
        gross_exposure: float = 0.5,
    ) -> pd.Series:
        """Return signed weights; sum(abs(weights)) equals gross_exposure per month."""
        if not self.models_ or not self.features_:
            raise RuntimeError("fit must be called before portfolio_weights")
        if not np.isfinite(gross_exposure) or gross_exposure <= 0:
            raise ValueError("gross_exposure must be finite and positive")
        frame, x = self._prepare_features(panel, self.features_)
        scores = self._ensemble_scores(x)
        work = pd.DataFrame({"date": frame["date"], "score": scores}, index=frame.index)
        denom = work.groupby("date", sort=True)["score"].transform(
            lambda s: s.abs().sum()
        ).to_numpy(dtype=float)
        counts = work.groupby("date", sort=True)["score"].transform("size").to_numpy(dtype=int)
        weights = np.divide(
            scores,
            denom,
            out=np.zeros_like(scores),
            where=denom > _EPS,
        ) * gross_exposure
        weights[counts < self.config.min_assets_per_month] = 0.0
        # _prepare_features sorts and resets the frame index. Map the sorted
        # weights back to the caller's original row order/index for safe joins.
        order = panel[["date", "asset"]].copy()
        order["_row_position"] = np.arange(len(panel))
        order["date"] = pd.to_datetime(order["date"])
        order = order.sort_values(["date", "asset"]).reset_index(drop=True)
        sorted_positions = order["_row_position"].to_numpy(dtype=int)
        original_order_weights = np.empty(len(panel), dtype=float)
        original_order_weights[sorted_positions] = weights
        return pd.Series(
            original_order_weights,
            index=panel.index,
            name="portfolio_weight",
        )

    def portfolio_returns(
        self,
        panel: pd.DataFrame,
        *,
        gross_exposure: float = 0.5,
    ) -> pd.Series:
        """Return monthly portfolio excess returns at the requested gross exposure."""
        if not self.models_ or not self.features_:
            raise RuntimeError("fit must be called before portfolio_returns")
        frame, x = self._prepare_training_panel(panel, self.features_)
        scores = self._ensemble_scores(x)
        return self._portfolio_returns_from_scores(
            frame,
            scores,
            frame["next_excess_ret"].to_numpy(dtype=float),
            gross_exposure=gross_exposure,
        )


def paper_allstock_generation_grid(base: GPConfig | None = None) -> list[GPConfig]:
    """Appendix A tests Pop=200 and Gen={10,20,40}; validation selects Gen=10."""
    base = base or GPConfig(
        population=200,
        generations=10,
        ensemble_runs=5,
        top_models=5,
    )
    return [replace(base, population=200, generations=gen) for gen in (10, 20, 40)]


def select_allstock_validation_config(
    training_panel: pd.DataFrame,
    validation_panel: pd.DataFrame,
    features: list[str],
    configs: list[GPConfig],
) -> tuple[GPConfig, float]:
    """Select the all-stock GP generation count on a strictly later validation panel."""
    if not configs:
        raise ValueError("at least one validation configuration is required")
    for label, panel in (("training", training_panel), ("validation", validation_panel)):
        if "date" not in panel.columns or panel.empty:
            raise ValueError(f"{label} panel must contain a non-empty date column")
    train_end = pd.to_datetime(training_panel["date"]).max()
    validation_start = pd.to_datetime(validation_panel["date"]).min()
    if train_end >= validation_start:
        raise ValueError("training dates must end strictly before validation dates start")
    results = []
    for config in configs:
        model = GeneticProgrammingMaxSharpePortfolio(config).fit(training_panel, features)
        score = _sharpe(model.portfolio_returns(validation_panel, gross_exposure=1.0))
        results.append((score, config))
    best_score, best_config = max(results, key=lambda item: item[0])
    return best_config, float(best_score)
