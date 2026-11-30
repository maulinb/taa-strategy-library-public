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


def covariance_implied_expected_returns(
    weights: pd.DataFrame,
    daily_excess_returns: pd.DataFrame,
    *,
    lookback_days: int,
    min_pairwise_fraction: float = 0.8,
) -> pd.DataFrame:
    """Compute Appendix A's ER = Sigma_hat @ w cross-sectional score.

    The covariance estimator uses trailing daily excess returns through each
    formation date. Pairwise covariances require at least the requested
    fraction of the lookback observations; undefined pairs are set to zero.
    This missing-data convention is explicit because the paper does not
    specify one in the accessible appendix.
    """
    required = {"date", "asset", "weight"}
    missing = required.difference(weights.columns)
    if missing:
        raise ValueError(f"weights missing columns: {sorted(missing)}")
    if lookback_days < 2:
        raise ValueError("lookback_days must be at least 2")
    if not 0.0 < min_pairwise_fraction <= 1.0:
        raise ValueError("min_pairwise_fraction must be in (0, 1]")
    if weights.duplicated(["date", "asset"]).any():
        raise ValueError("weights must have one row per formation date/asset")
    daily = daily_excess_returns.copy()
    daily.index = pd.to_datetime(daily.index)
    daily.columns = daily.columns.map(str)
    if daily.index.has_duplicates:
        raise ValueError("daily excess-return index must be unique")
    if daily.columns.has_duplicates:
        raise ValueError("daily excess-return columns must be unique")
    daily = daily.sort_index()
    if not np.isfinite(weights["weight"].to_numpy(dtype=float)).all():
        raise ValueError("portfolio weights must be finite")
    min_obs = max(2, int(np.ceil(lookback_days * min_pairwise_fraction)))
    outputs: list[pd.DataFrame] = []
    work = weights.copy()
    work["date"] = pd.to_datetime(work["date"])
    work["asset"] = work["asset"].astype(str)
    for formation_date, group in work.groupby("date", sort=True):
        window = daily.loc[daily.index <= formation_date].tail(lookback_days)
        if len(window) < lookback_days:
            raise ValueError(
                f"insufficient daily history at {formation_date.date()}: "
                f"{len(window)} < {lookback_days}"
            )
        assets = group["asset"].tolist()
        absent = sorted(set(assets).difference(map(str, daily.columns)))
        if absent:
            raise ValueError(f"daily excess returns missing weighted assets: {absent[:5]}")
        window = window.loc[:, assets]
        covariance = window.cov(min_periods=min_obs).fillna(0.0)
        weight_vector = group.set_index("asset")["weight"].reindex(assets).astype(float)
        implied = covariance.dot(weight_vector)
        outputs.append(pd.DataFrame({
            "date": formation_date,
            "asset": assets,
            "implied_expected_return": implied.reindex(assets).to_numpy(dtype=float),
            "lookback_days": int(lookback_days),
        }))
    if not outputs:
        return pd.DataFrame(columns=["date", "asset", "implied_expected_return", "lookback_days"])
    return pd.concat(outputs, ignore_index=True).sort_values(
        ["date", "asset"]
    ).reset_index(drop=True)


def paper_implied_return_lookbacks() -> tuple[int, int, int]:
    """Trading-day approximations for the paper's 3-, 6-, and 12-month windows."""
    return (63, 126, 252)
