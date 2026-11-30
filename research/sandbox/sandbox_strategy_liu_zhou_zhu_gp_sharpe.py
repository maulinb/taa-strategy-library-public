"""Liu, Zhou & Zhu (2021/2026): GP Sharpe maximization research sandbox.

This implements the paper's core objective: evolve characteristic expressions,
sort each month, and maximize the value-weighted top-decile minus bottom-decile
spread Sharpe. The paper's exact GP primitive details and selection probabilities
are only partially exposed in the accessible manuscript; this module labels its
tournament selection, protected operators, and RNG conventions as explicit
reconstruction choices rather than exact paper replication.

Input panel: one row per asset-month, with date, asset, next_ret, mcap and
characteristic columns. Characteristics are cross-sectionally standardized
within each month using only that month's lagged features. next_ret must already
be aligned to the subsequent holding month.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

import numpy as np
import pandas as pd

_TERMINAL = "x"
_UNARY = ("neg", "sin", "cos", "abs")
_BINARY = ("add", "sub", "mul", "div")
_EPS = 1e-12


@dataclass(frozen=True)
class GPConfig:
    population: int = 100
    generations: int = 10
    max_depth: int = 30
    ensemble_runs: int = 5
    top_models: int = 5
    mutation_probability: float = 0.25
    tournament_size: int = 5
    random_state: int = 7
    min_assets_per_month: int = 20


@dataclass
class GPModel:
    tree: Any
    fitness: float
    run: int
    generation: int


def _tree_depth(tree: Any) -> int:
    if not isinstance(tree, tuple):
        return 0
    return 1 + max((_tree_depth(x) for x in tree[1:]), default=0)


def _random_tree(rng: np.random.Generator, n_features: int, depth: int,
                 full: bool = False) -> Any:
    if depth <= 0 or (not full and rng.random() < 0.28):
        return ("x", int(rng.integers(n_features))) if rng.random() < 0.85 else ("c", float(rng.uniform(-2, 2)))
    op = str(rng.choice(_UNARY + _BINARY))
    arity = 1 if op in _UNARY else 2
    return (op, *[_random_tree(rng, n_features, depth - 1, full) for _ in range(arity)])


def _eval(tree: Any, x: np.ndarray) -> np.ndarray:
    op = tree[0]
    if op == "x":
        return x[:, tree[1]]
    if op == "c":
        return np.full(x.shape[0], tree[1], dtype=float)
    a = _eval(tree[1], x)
    if op == "neg": out = -a
    elif op == "sin": out = np.sin(np.clip(a, -30, 30))
    elif op == "cos": out = np.cos(np.clip(a, -30, 30))
    elif op == "abs": out = np.abs(a)
    else:
        b = _eval(tree[2], x)
        if op == "add": out = a + b
        elif op == "sub": out = a - b
        elif op == "mul": out = a * b
        elif op == "div": out = a / np.where(np.abs(b) < _EPS, np.where(b < 0, -_EPS, _EPS), b)
        else: raise ValueError(f"unknown GP primitive: {op}")
    return np.nan_to_num(out, nan=0.0, posinf=1e6, neginf=-1e6).clip(-1e6, 1e6)


def _replace_subtree(tree: Any, path: tuple[int, ...], replacement: Any) -> Any:
    if not path:
        return replacement
    parts = list(tree)
    idx = path[0]
    parts[idx] = _replace_subtree(parts[idx], path[1:], replacement)
    return tuple(parts)


def _paths(tree: Any, prefix: tuple[int, ...] = ()) -> list[tuple[int, ...]]:
    result = [prefix]
    if isinstance(tree, tuple):
        for i in range(1, len(tree)):
            result.extend(_paths(tree[i], prefix + (i,)))
    return result


def _crossover(a: Any, b: Any, rng: np.random.Generator, max_depth: int) -> Any:
    for _ in range(20):
        pa = _paths(a); pb = _paths(b)
        path_a = pa[int(rng.integers(len(pa)))]
        path_b = pb[int(rng.integers(len(pb)))]
        node_b = b
        for i in path_b: node_b = node_b[i]
        child = _replace_subtree(a, path_a, node_b)
        if _tree_depth(child) <= max_depth:
            return child
    return a


def _mutate(tree: Any, n_features: int, rng: np.random.Generator, max_depth: int) -> Any:
    paths = _paths(tree)
    path = paths[int(rng.integers(len(paths)))]
    replacement = _random_tree(rng, n_features, int(rng.integers(0, min(4, max_depth) + 1)))
    child = _replace_subtree(tree, path, replacement)
    return child if _tree_depth(child) <= max_depth else tree


def _monthly_spread(frame: pd.DataFrame, score: np.ndarray, min_assets: int) -> pd.Series:
    work = frame[["date", "next_ret", "mcap"]].copy()
    work["score"] = score
    spreads = {}
    for date, g in work.groupby("date", sort=True):
        g = g.replace([np.inf, -np.inf], np.nan).dropna(subset=["score", "next_ret", "mcap"])
        if len(g) < min_assets or g["score"].nunique() < 2:
            continue
        ranks = g["score"].rank(method="first", pct=True)
        long = g.loc[ranks > 0.9]
        short = g.loc[ranks <= 0.1]
        if long.empty or short.empty:
            continue
        lw = long["mcap"].clip(lower=0)
        sw = short["mcap"].clip(lower=0)
        if lw.sum() <= 0 or sw.sum() <= 0:
            continue
        spreads[pd.Timestamp(date)] = float((long["next_ret"] * lw).sum() / lw.sum()
                                             - (short["next_ret"] * sw).sum() / sw.sum())
    return pd.Series(spreads, dtype=float).sort_index()


def _sharpe(returns: pd.Series) -> float:
    r = returns.dropna().to_numpy(dtype=float)
    if len(r) < 12:
        return -1e6
    vol = float(np.std(r, ddof=1))
    if not np.isfinite(vol) or vol <= _EPS:
        return -1e6
    return float(np.sqrt(12.0) * np.mean(r) / vol)


class GeneticProgrammingSharpe:
    """Fit an ensemble of GP expressions to maximize monthly spread Sharpe."""

    def __init__(self, config: GPConfig | None = None):
        self.config = config or GPConfig()
        self.models_: list[GPModel] = []
        self.features_: list[str] = []
        self.validation_sharpe_: float | None = None

    @staticmethod
    def _prepare(panel: pd.DataFrame, features: list[str]) -> tuple[pd.DataFrame, np.ndarray]:
        required = {"date", "asset", "next_ret", "mcap", *features}
        missing = required.difference(panel.columns)
        if missing:
            raise ValueError(f"panel missing required columns: {sorted(missing)}")
        frame = panel.copy()
        frame["date"] = pd.to_datetime(frame["date"])
        if frame.duplicated(["date", "asset"]).any():
            raise ValueError("panel must have at most one row per date/asset")
        frame = frame.sort_values(["date", "asset"]).reset_index(drop=True)
        if not np.isfinite(frame[["next_ret", "mcap", *features]].to_numpy(float)).all():
            raise ValueError("returns, market caps and characteristics must be finite")
        if (frame["mcap"] < 0).any():
            raise ValueError("market capitalization must be non-negative")
        # Point-in-time cross-sectional normalization, date by date.
        x = frame[features].groupby(frame["date"]).transform(
            lambda col: (col - col.mean()) / (col.std(ddof=0) if col.std(ddof=0) > _EPS else 1.0)
        ).to_numpy(dtype=float)
        return frame, x

    def _fitness(self, tree: Any, frame: pd.DataFrame, x: np.ndarray) -> float:
        spread = _monthly_spread(frame, _eval(tree, x), self.config.min_assets_per_month)
        return _sharpe(spread)

    def fit(self, panel: pd.DataFrame, features: list[str]) -> "GeneticProgrammingSharpe":
        if not features:
            raise ValueError("at least one characteristic is required")
        frame, x = self._prepare(panel, features)
        self.features_ = list(features)
        cfg = self.config
        all_models: list[GPModel] = []
        for run in range(cfg.ensemble_runs):
            rng = np.random.default_rng(cfg.random_state + run)
            population = [_random_tree(rng, len(features), min(4, cfg.max_depth), bool(i % 2))
                          for i in range(cfg.population)]
            fitness = [self._fitness(t, frame, x) for t in population]
            for gen in range(cfg.generations):
                ranked = sorted(zip(fitness, population), key=lambda z: z[0], reverse=True)
                survivors = [t for _, t in ranked[:max(2, cfg.population // 5)]]
                all_models.extend(GPModel(t, f, run, gen) for f, t in ranked[:cfg.top_models])
                next_pop = survivors[:]
                def parent() -> Any:
                    ids = rng.integers(0, len(population), size=min(cfg.tournament_size, len(population)))
                    best = max(ids, key=lambda j: fitness[int(j)])
                    return population[int(best)]
                while len(next_pop) < cfg.population:
                    p1, p2 = parent(), parent()
                    child = _crossover(p1, p2, rng, cfg.max_depth)
                    if rng.random() < cfg.mutation_probability:
                        child = _mutate(child, len(features), rng, cfg.max_depth)
                    next_pop.append(child)
                population = next_pop
                fitness = [self._fitness(t, frame, x) for t in population]
            ranked = sorted(zip(fitness, population), key=lambda z: z[0], reverse=True)
            all_models.extend(GPModel(t, f, run, cfg.generations) for f, t in ranked[:cfg.top_models])
        all_models.sort(key=lambda m: m.fitness, reverse=True)
        # Retain top models across independent runs; ensemble score is their mean.
        self.models_ = all_models[:max(cfg.top_models, cfg.ensemble_runs)]
        return self

    def predict(self, panel: pd.DataFrame) -> pd.Series:
        if not self.models_ or not self.features_:
            raise RuntimeError("fit must be called before predict")
        frame, x = self._prepare(panel, self.features_)
        scores = np.mean([_eval(m.tree, x) for m in self.models_], axis=0)
        return pd.Series(scores, index=frame.index, name="gp_expected_return")

    def spread_returns(self, panel: pd.DataFrame) -> pd.Series:
        frame, _ = self._prepare(panel, self.features_)
        scores = self.predict(panel).to_numpy()
        return _monthly_spread(frame, scores, self.config.min_assets_per_month)


def select_validation_config(training_panel: pd.DataFrame, validation_panel: pd.DataFrame,
                             features: list[str], configs: list[GPConfig]) -> tuple[GPConfig, float]:
    """Select GP population/generation settings on a separate validation period."""
    results = []
    for cfg in configs:
        model = GeneticProgrammingSharpe(cfg).fit(training_panel, features)
        score = _sharpe(model.spread_returns(validation_panel))
        results.append((score, cfg))
    if not results:
        raise ValueError("at least one validation configuration is required")
    best_score, best_cfg = max(results, key=lambda item: item[0])
    return best_cfg, float(best_score)
