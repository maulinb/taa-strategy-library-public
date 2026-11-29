"""Algo wrapper for Kan, Wang & Zhou (2022), no-risk-free-asset RO2F.

This remains in research/sandbox until the paper's table-level validation is
complete. The source panel is the French 10 monthly momentum deciles plus
French RF; the paper sample is truncated at December 2018. The portfolio is
fully invested across the ten risky deciles and may short/lever assets.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from algo import Algo
from research.sandbox.sandbox_strategy_kan_wang_zhou_2022 import (
    apply_next_period_weights,
    apply_transaction_costs,
    paper_rebalance_turnover,
    rolling_ro2f_weights,
    rolling_ro2f_weights_lw2004,
    rolling_ro2f_weights_lw2017,
    rolling_ro2f_weights_mp,
)
from result import AlgoResult

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_10_mom_monthly.parquet", "french_ff3_monthly.parquet"],
    "csv": [],
}

PAPER_START = "1927-01-31"
PAPER_END = "2018-12-31"

KAN_WANG_ZHOU_2022_MODES = {
    f"kwz_ro2f_h{window}": {
        "label": f"Kan-Wang-Zhou (2022) optimal risky-only two-fund, h={window}",
        "window": window,
        "risk_aversion": 3.0,
        "citation": (
            "Kan, Wang & Zhou (2022), Optimal Portfolio Choice with Estimation Risk: "
            "No Risk-Free Asset Case, Eqs. (11), (20)-(26); adjusted psi^2 estimator."
        ),
    }
    for window in (120, 240, 360, 480, 600)
}
for _window in (120, 240, 360, 480, 600):
    KAN_WANG_ZHOU_2022_MODES[f"kwz_lw2004_q_h{_window}"] = {
        "label": f"Kan-Wang-Zhou (2022) optimal combining + Ledoit-Wolf 2004, h={_window}",
        "window": _window,
        "risk_aversion": 3.0,
        "covariance_estimator": "lw2004",
        "citation": (
            "Kan, Wang & Zhou (2022), Eqs. (33)-(37), (43); Ledoit-Wolf (2004) "
            "linear shrinkage covariance with KWZ optimal combining coefficient."
        ),
    }
    KAN_WANG_ZHOU_2022_MODES[f"kwz_lw2017_q_h{_window}"] = {
        "label": f"Kan-Wang-Zhou (2022) optimal combining + Ledoit-Wolf 2017, h={_window}",
        "window": _window,
        "risk_aversion": 3.0,
        "covariance_estimator": "lw2017",
        "citation": (
            "Kan, Wang & Zhou (2022), Eqs. (38)-(44); Ledoit-Wolf (2017), "
            "direct nonlinear shrinkage, Eqs. (4.3)-(4.6), (5.2)-(5.4)."
        ),
    }
    KAN_WANG_ZHOU_2022_MODES[f"kwz_mp_q_h{_window}"] = {
        "label": f"Kan-Wang-Zhou (2022) optimal combining + MacKinlay-Pastor, h={_window}",
        "window": _window,
        "risk_aversion": 3.0,
        "covariance_estimator": "mp",
        "citation": (
            "Kan, Wang & Zhou (2022), Eqs. (45)-(51); Tu & Zhou (2011), "
            "Appendix C semi-analytical MacKinlay-Pastor MLE."
        ),
    }
MODE_REGISTRY = KAN_WANG_ZHOU_2022_MODES
MODES = {"KanWangZhou2022": list(MODE_REGISTRY)}


def _month_end_index(frame):
    out = frame.copy()
    out.index = pd.DatetimeIndex(out.index) + pd.offsets.MonthEnd(0)
    out.index.name = "Date"
    return out


def load_paper_returns():
    """Load the French 10 momentum deciles and matching monthly RF series."""
    from data.ensure_cache import ensure_cache

    mom_path = ensure_cache("french_10_mom_monthly.parquet")
    ff3_path = ensure_cache("french_ff3_monthly.parquet")
    mom = _month_end_index(pd.read_parquet(mom_path)) / 100.0
    ff3 = _month_end_index(pd.read_parquet(ff3_path))
    if "RF" not in ff3.columns:
        raise ValueError("French FF3 cache is missing its RF column")
    rf = ff3["RF"].astype(float).replace([-99.99, -999.0], np.nan) / 100.0
    mom = mom.replace([-99.99, -999.0], np.nan)
    common = mom.index.intersection(rf.dropna().index)
    mom = mom.loc[common, "Lo PRIOR":"Hi PRIOR"]
    rf = rf.loc[common]
    sample = pd.concat([mom, rf.rename("RF")], axis=1).loc[PAPER_START:PAPER_END]
    sample = sample.replace([-99.99, -999.0], np.nan).dropna(how="any")
    if sample.empty:
        raise ValueError("No complete French momentum/RF observations in paper sample")
    total = sample[mom.columns]
    risk_free = sample["RF"]
    excess = total.sub(risk_free, axis=0)
    return total, excess, risk_free


class KanWangZhou2022(Algo):
    """Implementable optimal combining portfolio for the no-RF-asset case."""

    SELF_LOADING = True

    def __init__(self, mode="kwz_ro2f_h120", transaction_cost_bps=0.0, **kwargs):
        cfg = MODE_REGISTRY.get(mode.lower())
        if cfg is None:
            raise ValueError(f"Unknown Kan-Wang-Zhou 2022 mode: {mode}")
        self.transaction_cost_bps = float(transaction_cost_bps)
        if not np.isfinite(self.transaction_cost_bps) or self.transaction_cost_bps < 0.0:
            raise ValueError("transaction_cost_bps must be finite and non-negative")
        super().__init__(min_history_months=cfg["window"], **kwargs)
        self.mode = mode.lower()
        self.config = dict(cfg)

    @staticmethod
    def from_registry(mode="kwz_ro2f_h120", **kwargs):
        kwargs.pop("mode", None)
        return KanWangZhou2022(mode=mode, **kwargs)

    def run(self, price_df=None):
        total, excess, rf = load_paper_returns()
        estimator = self.config.get("covariance_estimator", "sample")
        if estimator == "lw2004":
            weight_builder = rolling_ro2f_weights_lw2004
        elif estimator == "lw2017":
            weight_builder = rolling_ro2f_weights_lw2017
        elif estimator == "mp":
            weight_builder = rolling_ro2f_weights_mp
        else:
            weight_builder = rolling_ro2f_weights
        weights = weight_builder(
            excess,
            window=self.config["window"],
            risk_aversion=self.config["risk_aversion"],
        )
        gross_port_ret = apply_next_period_weights(total, weights).dropna()
        turnover = paper_rebalance_turnover(total, weights)
        port_ret = apply_transaction_costs(
            gross_port_ret, turnover, self.transaction_cost_bps
        )
        port_rf = rf.loc[port_ret.index]
        excess_ret = port_ret - port_rf
        if port_ret.empty:
            raise ValueError("No out-of-sample returns; check window and paper sample")

        col = self.mode.upper()
        first_signal = weights.dropna(how="any").index[0]
        x_index = pd.DatetimeIndex([first_signal]).append(port_ret.index)
        x_values = np.r_[1.0, 1.0 + port_ret.to_numpy(dtype=float)]
        X = pd.DataFrame({col: x_values}, index=x_index)
        B = pd.DataFrame(1.0, index=x_index, columns=[col])
        result = AlgoResult(X, B, initial_wealth=1.0)
        result.decision_weights = weights.dropna(how="any")
        result.port_ret = port_ret
        result.gross_port_ret = gross_port_ret
        result.excess_ret = excess_ret
        result.rf = port_rf
        result.transaction_costs = gross_port_ret - port_ret
        result.transaction_cost_bps = self.transaction_cost_bps
        result.equity_curve = (1.0 + port_ret).cumprod()
        result.paper_turnover = turnover
        result.mean_turnover = (
            float(result.paper_turnover.mean())
            if not result.paper_turnover.empty else float("nan")
        )
        self._last_result = result
        return result


if __name__ == "__main__":
    from taa_common.metrics import stats_monthly_excess

    for mode in MODE_REGISTRY:
        result = KanWangZhou2022.from_registry(mode).run()
        stats = stats_monthly_excess(result.port_ret, result.rf)
        excess = result.excess_ret
        gamma = MODE_REGISTRY[mode]["risk_aversion"]
        cer_monthly = float(excess.mean() - (gamma / 2.0) * excess.var())
        sharpe_monthly = float(excess.mean() / excess.std()) if excess.std() > 0 else 0.0
        print(
            f"{mode}: {stats['cagr']:.2%} CAGR | {stats['vol']:.2%} vol | "
            f"{stats['sharpe']:.2f} annual Sharpe | {stats['maxdd']:.2%} MaxDD | "
            f"CER_m={cer_monthly:.5f} | SR_m={sharpe_monthly:.4f} | "
            f"Eq60 turnover={result.mean_turnover:.4f} | n={len(result.port_ret)}"
        )
