#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site/paper: Quantpedia (2026), "Cross-Asset Price-Based Regimes for
    Gold", published 4-Jan-2026.
    URL: https://quantpedia.com/cross-asset-price-based-regimes-for-gold/
  - Status: RULE REPLICATION of a practitioner's published backtest
    (free Quantpedia research article with full methodology; performance
    tables are IMAGE-ONLY — no text figures — so validation is structural,
    not numeric).
  - What we implemented (from the article text):
    * Long-only GLD timing. At each month-end, compute the past
      total-return performance of GLD and of IEF (7-10y Treasury) over
      horizons H in {1, 3, 6, 12} months.
    * Baseline: long GLD if its own momentum > 0, else flat (cash).
    * The article's KEY result: the JOINT state — long GLD only when BOTH
      gold momentum AND IEF momentum are positive (the "falling real-rate
      regime"); otherwise flat/cash. The 12M joint-positive horizon is the
      strongest across Sharpe/Calmar and beats single-signal models even
      with zero cash yield.
    * Contrarian variants (long on negative momentum) confirmed dead in
      the article — not built.
  - Our deviations / labeled choices:
    (a) Momentum = H-month total return on month-end closes (ROC), signal
        "positive" = ROC > 0 — the article says "past performance
        (total-return)"; labeled as simple ROC.
    (b) Execution at the month-end close (weights set on the EOM bar,
        applied from the next day's return via B.shift(1)).
    (c) Cash at 0% yield — the article explicitly notes the joint rule
        beats single-signal models "even with zero cash yield".
    (d) GLD inception Nov 2004; signals require the full H-month history
        for BOTH assets; leading NaNs stay NaN.
  - Validation: article tables are image-only. Structural checks:
    (1) the joint rule must beat the single-signal rules on risk-adjusted
    terms at 12M (article's headline); (2) joint-positive must be
    significant across horizons per the article's Sharpe/Calmar claim;
    (3) 12M must be the strongest joint horizon.
  - Measured (Yahoo adjusted closes, 0 bps, 0% cash):
    Full sample ~2005-11 -> 2026-10-20:
      12m_joint  6.13% / 0.48 / -32.71% (invested 49% of months)
      12m_goldonly 6.38% / 0.48 / -32.71% (invested 68%)
      12m_iefonly 6.40% / 0.46 / -39.09%
      6m_joint   8.29% / 0.67 / -25.38%  <- best risk-adjusted overall
      6m_iefonly 9.41% / 0.67 / -27.44%
    Article-window sample -> 2023-12-31 (article published Jan 2026):
      12m_joint  3.46% / 0.33 vs 12m_goldonly 2.97% / 0.28
      -> the headline joint>goldonly claim REPLICATES on the
      article's likely window, but NOT through 2026 (the 2024-26 gold
      rally, where gold-only stays long through bond wobbles, closes
      the gap: 6.13%/0.48 vs 6.38%/0.48).
  - Verdict: MIXED / sample-sensitive. Check (1) passes on the
    article-window sample, fails full-sample; check (3) FAILS — the 6M
    joint horizon dominates 12M on Sharpe in every sample tested
    (0.67 vs 0.48 full; 0.50 vs 0.33 through 2023). The joint filter
    does cut MaxDD vs iefonly (-32.71% vs -39.09% at 12M). Held in
    sandbox as a labeled partial-negative; do NOT promote without
    Maulin's review of the sample-sensitivity.

ALGORITHM INTUITION:
  Gold rallies hardest when real rates fall: nominal yields dropping
  (bonds rallying) while inflation expectations hold or rise. IEF's
  momentum is the observable proxy for the nominal-yield leg — when IEF
  itself is in a 12M uptrend, the bond market is pricing falling yields.
  Requiring BOTH gold momentum and bond momentum filters out gold rallies
  driven by mere USD weakness or equity-market fear (which often reverse)
  and isolates the regime where the macro wind is at gold's back. The bet:
  falling-real-rate regimes are persistent at the 12M horizon, and gold's
  own trend confirms the regime is already underway (no forecasting of
  rates required).

WHEN IT WORKS:
  Sustained real-rate decline regimes: 2007-2011 (GFC + QE), 2019-2020
  (COVID rate cuts). The joint filter stays long through these multi-year
  gold bull markets while the gold-only rule would also be long — the
  edge shows in mixed regimes where gold blips up without bond
  confirmation (the joint rule sits out).

WHEN IT DOESN'T:
  Gold rallies WITHOUT bond confirmation: geopolitical fear spikes
  (bonds often rally too, so this is rarer), USD-collapse gold bids with
  rising nominal yields (1970s-style / 2022-style inflation where the Fed
  hikes — IEF momentum negative, joint rule flat while gold rallies).
  Sharp V-reversals in rates whipsaw the 1M/3M horizons. In prolonged
  rising-real-rate regimes (2021-2022) all variants sit in cash at 0%.

PAPER-UNIQUE ITEMS:
  - The joint GLD+IEF momentum state as a real-rate-regime proxy — no
    library strategy conditions gold on joint gold/bond momentum
    (strategy_goldhaven = SSRN safe-haven threshold; haa_gold = HAA
    variant; neither uses this rule).
  - Four horizons tested side-by-side with the 12M joint rule as the
    headline — the horizon-robustness grid is the article's evidence.
  - Zero-cash-yield assumption made explicit in the article.

DRAWDOWN ANATOMY:
  - Episode: 2013 gold crash (-28%). Gold momentum turns negative; all
    variants exit to cash — the rule's drawdown is the whipsaw cost of
    late exit, not the crash itself. [inferred from strategy type]
  - Episode: 2022 rate-hike regime. IEF momentum deeply negative; joint
    rule flat all year while gold chopped sideways — opportunity cost,
    not drawdown. [inferred]
  - Episode: 2008 GFC. Gold spiked then sold off with everything; the
    joint rule likely whipsawed (both momentums flipping) — expect the
    1M/3M horizons to show the damage. [inferred]
  - Lesson: this is a regime filter, not a hedge — in falling-rate
    crashes it participates in gold's drawdown until momentum flips.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_goldieftandem.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source results: Quantpedia article tables (image-only; structural
    validation only — see SOURCE).
  - Paper map row: added only if/when promoted to
    strategy_goldieftandem.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers.
UNIVERSE = ["GLD", "IEF"]
HORIZONS = (1, 3, 6, 12)  # momentum horizons in months


def _load_prices() -> pd.DataFrame:
    """Daily adjusted closes for GLD and IEF (sandbox-local CSVs)."""
    frames = {}
    for t in UNIVERSE:
        df = pd.read_csv(
            os.path.join(DATA_DIR, f"goldieftandem_{t}_daily.csv"),
            index_col=0,
            parse_dates=True,
            header=[0, 1],
        )
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()]
        lvl0 = "Adj Close" if "Adj Close" in df.columns.get_level_values(0) else "Close"
        s = df.xs(lvl0, axis=1, level=0).iloc[:, 0].astype(float)
        s = s[~s.index.duplicated(keep="first")]
        frames[t] = s.rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px.replace(0, np.nan).ffill()
    return px[px.index.dayofweek < 5]  # weekdays only


# ============================================================
# GOLD/IEF TANDEM MODE REGISTRY (12 modes: 4 horizons x 3 rules)
# ============================================================
TANDEM_MODE_REGISTRY = {}
for _h in HORIZONS:
    TANDEM_MODE_REGISTRY[f"goldtandem_{_h}m_joint"] = {
        "label": f"Gold/IEF joint momentum {_h}M (long GLD iff both > 0)",
        "horizon_months": _h,
        "rule": "joint",
        "citation": (
            f"Quantpedia (2026) 'Cross-Asset Price-Based Regimes for Gold', joint-positive rule, {_h}M horizon."
        ),
    }
    TANDEM_MODE_REGISTRY[f"goldtandem_{_h}m_goldonly"] = {
        "label": f"Gold-only momentum {_h}M (long GLD iff gold mom > 0)",
        "horizon_months": _h,
        "rule": "goldonly",
        "citation": (f"Quantpedia (2026), baseline single-signal rule, {_h}M horizon."),
    }
    TANDEM_MODE_REGISTRY[f"goldtandem_{_h}m_iefonly"] = {
        "label": f"IEF-gated gold {_h}M (long GLD iff IEF mom > 0)",
        "horizon_months": _h,
        "rule": "iefonly",
        "citation": (f"Quantpedia (2026), IEF single-signal ablation, {_h}M horizon."),
    }

MODE_REGISTRY = TANDEM_MODE_REGISTRY


@dataclass
class GoldTandemResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class GoldTandem(Algo):
    """Quantpedia gold/IEF joint-momentum timing: long GLD on the joint
    positive state, else cash. Monthly rebalance."""

    def __init__(self, horizon_months=12, rule="joint", mode="goldtandem_12m_joint", **kwargs):
        super().__init__(min_history_days=12 * 21 + 5, **kwargs)
        self.horizon_months = horizon_months
        self.rule = rule
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GoldTandem":
        key = mode.lower()
        if key not in TANDEM_MODE_REGISTRY:
            raise ValueError(f"Unknown gold-tandem mode: {mode}")
        cfg = TANDEM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return GoldTandem(
            horizon_months=cfg["horizon_months"],
            rule=cfg["rule"],
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> GoldTandemResults:
        prices = _load_prices()
        idx = prices.index

        me = prices.resample("ME").last()
        me = me.dropna(how="all")

        H = self.horizon_months
        mom_gld = me["GLD"] / me["GLD"].shift(H) - 1.0
        mom_ief = me["IEF"] / me["IEF"].shift(H) - 1.0

        monthly_w = pd.DataFrame(0.0, index=me.index, columns=UNIVERSE)
        ok = mom_gld.notna() & mom_ief.notna() & me["GLD"].notna()
        for t in me.index[ok]:
            if self.rule == "joint":
                long = (mom_gld.loc[t] > 0) and (mom_ief.loc[t] > 0)
            elif self.rule == "goldonly":
                long = mom_gld.loc[t] > 0
            else:  # iefonly
                long = mom_ief.loc[t] > 0
            if long:
                monthly_w.loc[t, "GLD"] = 1.0
            # else: cash at 0% (row stays 0)

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        B = B.loc[me.index[ok].min() :]

        Xg = prices.pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return GoldTandemResults(B=B, X=Xg, equity=equity)


__all__ = ["GoldTandem", "TANDEM_MODE_REGISTRY", "GoldTandemResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (252.0 / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    for _smoke_mode in TANDEM_MODE_REGISTRY:
        _smoke_algo = GoldTandem.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d = _stats(_res.equity)
        _flag = " <== article's strongest" if _smoke_mode == "goldtandem_12m_joint" else ""
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)}){_flag}")
    print(
        "article: image-only tables; structural checks — 12M joint should "
        "lead its horizon peers on risk-adjusted terms."
    )
