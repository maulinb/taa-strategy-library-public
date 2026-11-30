"""Liu, Zhou & Zhu (2021/2026): GP Sharpe-maximization research sandbox.

Primary source: Liu, Zhou & Zhu, "Maximizing the Sharpe Ratio: A Genetic
Programming Approach", SSRN 3726609 (latest SSRN revision 2026-07-12).

The spread-portfolio implementation follows the paper's stated objective:
evolve an expression G(X_{i,t-1}), rank stocks monthly, form a value-weighted
top-decile minus bottom-decile spread, and maximize that spread's annualized
monthly Sharpe ratio. The paper's main design uses 15 characteristics, five
independent GP runs, an average of the top five training-fitness models, and
validation selection over Pop={100,200,400}, Gen={10,20,40}. The reported
main-sample choice is Pop=200, Gen=40.

This module is a research implementation, not a completed empirical
replication. The exact CMP encoding and several stochastic GP details are
not specified in the accessible main text/appendix. They are exposed below
as documented reconstruction conventions. The current 2026 SSRN revision
also discusses an all-underlying-stocks/SDF application; that is a distinct
objective and is not implemented by this spread-only class.

Input contract:
- one row per formation month and asset;
- date is the formation month-end;
- features are already lagged/known at that formation date;
- next_ret is the subsequent holding-month total return;
- mcap is formation-date market equity used for value weights.

No CRSP panel builder or point-in-time security filter is included. Do not
supply same-month features with same-month returns. See the rule sheet and
progress log for the remaining data and source-verification gates.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import math
from typing import Any

import numpy as np
import pandas as pd

_TERMINAL = "x"
_UNARY = ("neg", "sin", "cos", "abs")
_BINARY = ("add", "sub", "mul", "div", "cmp")
_EPS = 1e-12

# Main 15-characteristic specification in the paper. These are canonical
# input names, not a claim that this module computes them from raw CRSP.
PAPER_FEATURES = (
    "size",
    "srev_1m",
    "mom_12_2",
    "lrev_60_13",
    "ma_3d",
    "ma_5d",
    "ma_10d",
    "ma_20d",
    "ma_50d",
    "ma_100d",
    "ma_200d",
    "ma_400d",
    "ma_600d",
    "ma_800d",
    "ma_1000d",
)
PAPER_TRAIN_START = "1945-01-31"
PAPER_TRAIN_END = "1980-12-31"
PAPER_VALIDATION_START = "1981-01-31"
PAPER_VALIDATION_END = "1990-12-31"
PAPER_OOS_START = "1991-01-31"
PAPER_OOS_END = "2021-12-31"


@dataclass(frozen=True)
class GPConfig:
    # Main paper validation selects <Pop, Gen> = <200, 40>.
    population: int = 200
    generations: int = 40
    max_depth: int = 30
    ensemble_runs: int = 5
    top_models: int = 5

    # The paper describes fitness-biased parent selection and mutation but
    # does not disclose a complete probability law in the accessible text.
    # Tournament selection and this mutation rate are explicit conventions.
    mutation_probability: float = 0.25
    tournament_size: int = 5

    # Reproducibility and practical panel guard.
    random_state: int = 7
    min_assets_per_month: int = 20

    # The paper gives a max depth of 30 but not the initial-depth schedule or
    # constant distribution. These defaults are reconstruction conventions.
    initial_max_depth: int = 4
    constant_low: float = -2.0
    constant_high: float = 2.0

    def __post_init__(self) -> None:
        if self.population < 2:
            raise ValueError("population must be at least 2")
        if self.generations < 1:
            raise ValueError("generations must be at least 1")
        if self.max_depth < 1:
            raise ValueError("max_depth must be positive")
        if self.ensemble_runs < 1 or self.top_models < 1:
            raise ValueError("ensemble_runs and top_models must be positive")
        if not 0.0 <= self.mutation_probability <= 1.0:
            raise ValueError("mutation_probability must be in [0, 1]")
        if self.tournament_size < 1:
            raise ValueError("tournament_size must be positive")
        if self.min_assets_per_month < 10:
            raise ValueError("min_assets_per_month must be at least 10")
        if self.initial_max_depth < 1:
            raise ValueError("initial_max_depth must be positive")
        if self.constant_low >= self.constant_high:
            raise ValueError("constant_low must be below constant_high")


@dataclass
class GPModel:
    tree: Any
    fitness: float
    run: int
    generation: int


def paper_hyperparameter_grid(base: GPConfig | None = None) -> list[GPConfig]:
    """Return the paper's 3x3 Pop/Gen validation grid.

    The source reports <Pop, Gen> = <200, 40> as the best validation choice
    in its main specification. The caller must still evaluate all candidates
    on a chronologically separate validation panel.
    """
    base = base or GPConfig()
    return [
        replace(base, population=pop, generations=gen)
        for pop in (100, 200, 400)
        for gen in (10, 20, 40)
    ]


def _tree_depth(tree: Any) -> int:
    if not isinstance(tree, tuple) or tree[0] in {"x", "c"}:
        return 0
    return 1 + max((_tree_depth(x) for x in tree[1:]), default=0)


def _random_tree(
    rng: np.random.Generator,
    n_features: int,
    depth: int,
    full: bool = False,
    constant_low: float = -2.0,
    constant_high: float = 2.0,
) -> Any:
    if depth <= 0 or (not full and rng.random() < 0.28):
        if rng.random() < 0.85:
            return ("x", int(rng.integers(n_features)))
        return ("c", float(rng.uniform(constant_low, constant_high)))
    op = str(rng.choice(_UNARY + _BINARY))
    arity = 1 if op in _UNARY else 2
    return (
        op,
        *[
            _random_tree(
                rng, n_features, depth - 1, full,
                constant_low=constant_low, constant_high=constant_high,
            )
            for _ in range(arity)
        ],
    )


def _eval(tree: Any, x: np.ndarray) -> np.ndarray:
    op = tree[0]
    if op == "x":
        return x[:, tree[1]]
    if op == "c":
        return np.full(x.shape[0], tree[1], dtype=float)
    a = _eval(tree[1], x)
    if op == "neg":
        out = -a
    elif op == "sin":
        out = np.sin(np.clip(a, -30, 30))
    elif op == "cos":
        out = np.cos(np.clip(a, -30, 30))
    elif op == "abs":
        out = np.abs(a)
    else:
        b = _eval(tree[2], x)
        if op == "add":
            out = a + b
        elif op == "sub":
            out = a - b
        elif op == "mul":
            out = a * b
        elif op == "div":
            denominator = np.where(
                np.abs(b) < _EPS,
                np.where(b < 0, -_EPS, _EPS),
                b,
            )
            out = a / denominator
        elif op == "cmp":
            # CMP is listed as a boolean-type primitive in the paper. The
            # accessible source does not define its truth encoding; use
            # 1[a>b] as a transparent, testable reconstruction convention.
            out = (a > b).astype(float)
        else:
            raise ValueError(f"unknown GP primitive: {op}")
    return np.nan_to_num(out, nan=0.0, posinf=1e6, neginf=-1e6).clip(-1e6, 1e6)


def _replace_subtree(tree: Any, path: tuple[int, ...], replacement: Any) -> Any:
    if not path:
        return replacement
    parts = list(tree)
    idx = path[0]
    parts[idx] = _replace_subtree(parts[idx], path[1:], replacement)
    return tuple(parts)


def _subtree(tree: Any, path: tuple[int, ...]) -> Any:
    node = tree
    for idx in path:
        node = node[idx]
    return node


def _paths(tree: Any, prefix: tuple[int, ...] = ()) -> list[tuple[int, ...]]:
    """Return valid node paths; terminal payloads are not tree nodes."""
    result = [prefix]
    if isinstance(tree, tuple) and tree and tree[0] not in {"x", "c"}:
        for i in range(1, len(tree)):
            result.extend(_paths(tree[i], prefix + (i,)))
    return result


def _crossover_pair(
    a: Any,
    b: Any,
    rng: np.random.Generator,
    max_depth: int,
) -> tuple[Any, Any]:
    """Swap one random subtree in each parent and return both offspring."""
    for _ in range(20):
        path_a = _paths(a)[int(rng.integers(len(_paths(a))))]
        path_b = _paths(b)[int(rng.integers(len(_paths(b))))]
        node_a = _subtree(a, path_a)
        node_b = _subtree(b, path_b)
        child_a = _replace_subtree(a, path_a, node_b)
        child_b = _replace_subtree(b, path_b, node_a)
        if _tree_depth(child_a) <= max_depth and _tree_depth(child_b) <= max_depth:
            return child_a, child_b
    return a, b


def _mutate(
    tree: Any,
    n_features: int,
    rng: np.random.Generator,
    max_depth: int,
    constant_low: float = -2.0,
    constant_high: float = 2.0,
) -> Any:
    paths = _paths(tree)
    path = paths[int(rng.integers(len(paths)))]
    available_depth = max_depth - len(path)
    if available_depth < 0:
        return tree
    replacement_depth = int(rng.integers(0, min(4, available_depth) + 1))
    replacement = _random_tree(
        rng, n_features, replacement_depth,
        constant_low=constant_low, constant_high=constant_high,
    )
    child = _replace_subtree(tree, path, replacement)
    return child if _tree_depth(child) <= max_depth else tree


def _monthly_spread(frame: pd.DataFrame, score: np.ndarray, min_assets: int) -> pd.Series:
    work = frame[["date", "next_ret", "mcap"]].copy()
    work["score"] = score
    spreads: dict[pd.Timestamp, float] = {}
    for date, group in work.groupby("date", sort=True):
        group = group.replace([np.inf, -np.inf], np.nan).dropna(
            subset=["score", "next_ret", "mcap"]
        )
        if len(group) < min_assets or group["score"].nunique() < 2:
            continue
        ranks = group["score"].rank(method="first", pct=True)
        long_leg = group.loc[ranks > 0.9]
        short_leg = group.loc[ranks <= 0.1]
        if long_leg.empty or short_leg.empty:
            continue
        long_weights = long_leg["mcap"].clip(lower=0)
        short_weights = short_leg["mcap"].clip(lower=0)
        if long_weights.sum() <= 0 or short_weights.sum() <= 0:
            continue
        long_return = float((long_leg["next_ret"] * long_weights).sum() / long_weights.sum())
        short_return = float((short_leg["next_ret"] * short_weights).sum() / short_weights.sum())
        spreads[pd.Timestamp(date)] = long_return - short_return
    return pd.Series(spreads, dtype=float).sort_index()


def _sharpe(returns: pd.Series) -> float:
    values = returns.dropna().to_numpy(dtype=float)
    if len(values) < 12:
        return -1e6
    volatility = float(np.std(values, ddof=1))
    if not np.isfinite(volatility) or volatility <= _EPS:
        return -1e6
    return float(np.sqrt(12.0) * np.mean(values) / volatility)


class GeneticProgrammingSharpe:
    """Fit a GP ensemble to maximize monthly value-weighted spread Sharpe."""

    def __init__(self, config: GPConfig | None = None):
        self.config = config or GPConfig()
        self.models_: list[GPModel] = []
        self.features_: list[str] = []
        self.validation_sharpe_: float | None = None

    @staticmethod
    def _prepare_features(
        panel: pd.DataFrame,
        features: list[str],
    ) -> tuple[pd.DataFrame, np.ndarray]:
        required = {"date", "asset", *features}
        missing = required.difference(panel.columns)
        if missing:
            raise ValueError(f"panel missing required columns: {sorted(missing)}")
        frame = panel.copy()
        frame["date"] = pd.to_datetime(frame["date"])
        if frame.duplicated(["date", "asset"]).any():
            raise ValueError("panel must have at most one row per date/asset")
        frame = frame.sort_values(["date", "asset"]).reset_index(drop=True)
        if not np.isfinite(frame[features].to_numpy(dtype=float)).all():
            raise ValueError("characteristics must be finite")
        # The paper standardizes each characteristic cross-sectionally each
        # month. Inputs must already be lagged/available at the formation date.
        x = frame[features].groupby(frame["date"]).transform(
            lambda col: (
                col - col.mean()
            ) / (col.std(ddof=0) if col.std(ddof=0) > _EPS else 1.0)
        ).to_numpy(dtype=float)
        return frame, x

    @classmethod
    def _prepare_training_panel(
        cls,
        panel: pd.DataFrame,
        features: list[str],
    ) -> tuple[pd.DataFrame, np.ndarray]:
        frame, x = cls._prepare_features(panel, features)
        required = {"next_ret", "mcap"}
        missing = required.difference(frame.columns)
        if missing:
            raise ValueError(f"training panel missing required columns: {sorted(missing)}")
        if not np.isfinite(frame[["next_ret", "mcap"]].to_numpy(dtype=float)).all():
            raise ValueError("returns and market caps must be finite")
        if (frame["mcap"] < 0).any():
            raise ValueError("market capitalization must be non-negative")
        return frame, x

    def _fitness(self, tree: Any, frame: pd.DataFrame, x: np.ndarray) -> float:
        spread = _monthly_spread(
            frame, _eval(tree, x), self.config.min_assets_per_month
        )
        return _sharpe(spread)

    def fit(self, panel: pd.DataFrame, features: list[str]) -> "GeneticProgrammingSharpe":
        if not features:
            raise ValueError("at least one characteristic is required")
        frame, x = self._prepare_training_panel(panel, features)
        self.features_ = list(features)
        cfg = self.config
        all_models: list[GPModel] = []

        for run in range(cfg.ensemble_runs):
            rng = np.random.default_rng(cfg.random_state + run)
            initial_depth = min(cfg.initial_max_depth, cfg.max_depth)
            population = [
                _random_tree(
                    rng,
                    len(features),
                    int(rng.integers(1, initial_depth + 1)),
                    full=bool(i % 2),
                    constant_low=cfg.constant_low,
                    constant_high=cfg.constant_high,
                )
                for i in range(cfg.population)
            ]
            fitness = [self._fitness(tree, frame, x) for tree in population]

            def parent() -> Any:
                # Tournament selection is a reconstruction of the paper's
                # qualitative fitness-biased parent selection rule.
                sample_size = min(cfg.tournament_size, len(population))
                ids = rng.integers(0, len(population), size=sample_size)
                best = max(ids, key=lambda idx: fitness[int(idx)])
                return population[int(best)]

            for generation in range(cfg.generations):
                offspring: list[Any] = []
                while len(offspring) < cfg.population:
                    parent_a, parent_b = parent(), parent()
                    child_a, child_b = _crossover_pair(
                        parent_a, parent_b, rng, cfg.max_depth
                    )
                    if rng.random() < cfg.mutation_probability:
                        child_a = _mutate(
                            child_a, len(features), rng, cfg.max_depth,
                            cfg.constant_low, cfg.constant_high,
                        )
                    if rng.random() < cfg.mutation_probability:
                        child_b = _mutate(
                            child_b, len(features), rng, cfg.max_depth,
                            cfg.constant_low, cfg.constant_high,
                        )
                    offspring.extend((child_a, child_b))

                offspring = offspring[:cfg.population]
                offspring_fitness = [
                    self._fitness(tree, frame, x) for tree in offspring
                ]

                # The paper evaluates offspring and then selects survivors.
                # Exact survivor-selection probabilities are not specified;
                # deterministic top-Pop truncation is the explicit convention.
                combined = list(zip(fitness, population)) + list(
                    zip(offspring_fitness, offspring)
                )
                combined.sort(key=lambda item: item[0], reverse=True)
                selected = combined[:cfg.population]
                fitness = [float(item[0]) for item in selected]
                population = [item[1] for item in selected]

            ranked = sorted(zip(fitness, population), key=lambda item: item[0], reverse=True)
            all_models.extend(
                GPModel(tree, float(score), run, cfg.generations)
                for score, tree in ranked[:cfg.top_models]
            )

        all_models.sort(key=lambda model: model.fitness, reverse=True)
        # The paper's final mapping averages the top M models across the
        # five independent runs; by default M=5 and runs=5.
        self.models_ = all_models[:cfg.top_models]
        return self

    def predict(self, panel: pd.DataFrame) -> pd.Series:
        if not self.models_ or not self.features_:
            raise RuntimeError("fit must be called before predict")
        frame, x = self._prepare_features(panel, self.features_)
        scores = np.mean([_eval(model.tree, x) for model in self.models_], axis=0)
        return pd.Series(scores, index=frame.index, name="gp_expected_return")

    def spread_returns(self, panel: pd.DataFrame) -> pd.Series:
        if not self.models_ or not self.features_:
            raise RuntimeError("fit must be called before spread_returns")
        frame, _ = self._prepare_training_panel(panel, self.features_)
        scores = self.predict(frame).to_numpy()
        return _monthly_spread(frame, scores, self.config.min_assets_per_month)


def select_validation_config(
    training_panel: pd.DataFrame,
    validation_panel: pd.DataFrame,
    features: list[str],
    configs: list[GPConfig],
) -> tuple[GPConfig, float]:
    """Select Pop/Gen on a strictly later validation period, never on OOS."""
    if not configs:
        raise ValueError("at least one validation configuration is required")
    for label, panel in (("training", training_panel), ("validation", validation_panel)):
        if "date" not in panel.columns or panel.empty:
            raise ValueError(f"{label} panel must contain a non-empty date column")
    train_end = pd.to_datetime(training_panel["date"]).max()
    validation_start = pd.to_datetime(validation_panel["date"]).min()
    if train_end >= validation_start:
        raise ValueError(
            "training dates must end strictly before validation dates start"
        )

    results: list[tuple[float, GPConfig]] = []
    for config in configs:
        model = GeneticProgrammingSharpe(config).fit(training_panel, features)
        validation_spread = model.spread_returns(validation_panel)
        score = _sharpe(validation_spread)
        results.append((score, config))
    best_score, best_config = max(results, key=lambda item: item[0])
    return best_config, float(best_score)



def validate_point_in_time_panel(
    panel: pd.DataFrame,
    *,
    formation_date_col: str = "date",
    feature_asof_col: str = "feature_asof_date",
    return_end_col: str = "return_period_end",
) -> pd.DataFrame:
    """Validate explicit feature-availability and forward-return timestamps.

    The GP fit API accepts precomputed lagged characteristics. This helper is
    the ingestion gate for raw vendor panels: every feature snapshot must be
    available no later than formation, and the return label must end strictly
    after formation. It returns a copy with normalized datetime columns.
    """
    required = {formation_date_col, feature_asof_col, return_end_col, "asset"}
    missing = required.difference(panel.columns)
    if missing:
        raise ValueError(
            "point-in-time panel missing required columns: "
            f"{sorted(missing)}"
        )
    if panel.empty:
        raise ValueError("point-in-time panel must not be empty")
    frame = panel.copy()
    for column in (formation_date_col, feature_asof_col, return_end_col):
        frame[column] = pd.to_datetime(frame[column], errors="coerce")
        if frame[column].isna().any():
            raise ValueError(f"{column} contains invalid or missing dates")
    if frame.duplicated([formation_date_col, "asset"]).any():
        raise ValueError("point-in-time panel has duplicate formation-date/asset rows")
    future_features = frame[feature_asof_col] > frame[formation_date_col]
    if future_features.any():
        raise ValueError("feature snapshot occurs after its formation date")
    non_forward_labels = frame[return_end_col] <= frame[formation_date_col]
    if non_forward_labels.any():
        raise ValueError("return label must end strictly after formation date")
    return frame
