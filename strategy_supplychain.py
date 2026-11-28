#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Supply-Chain Propagation Momentum (sector-level proxy).

SOURCE:
  - Academic basis: Cohen & Frazzini (2008), "Economic Links and
    Predictable Returns" (J. Finance) — customer/supplier return
    predictability with a 1-3 month propagation lag (paper direction:
    customer momentum predicts supplier returns).
  - Repo spec: https://github.com/MauveAndromeda/Alpha-Research (V10
    "Causal Alpha Engine") lists "Supply Chain Propagation" as one of
    three novel alpha sources: "If a stock's suppliers have strong
    recent momentum, the stock follows with 1-3 month lag" (repo's
    stated direction is supplier -> stock, the reverse of the paper).
  - Replication status: LABELED RECONSTRUCTION — NOT a replication of
    Cohen & Frazzini (2008) and NOT a replication of the V10 repo.
    Reasons: (1) no supplier-relationship (firm-level customer/
    supplier link) data exists in this library; (2) the V10 repo is
    an unvalidated, machine-generated research project whose own bias
    audit discloses FAILED data-snooping (60+ variants tested, best
    selected post-hoc) and survivorship issues (uses current S&P 500
    constituents) — there is no validated figure to replicate.
  - What we implemented (the documented proxy): sector-level
    propagation. For each of 11 SPDR sector ETFs, a STYLIZED upstream
    supplier set is defined from BEA input-output logic (documented in
    SUPPLIERS below — an economic mapping, not a measured IO table).
    At each month-end, supplier momentum = equal-weighted mean
    63-trading-day return of the supplier sectors (1-3 month lag
    window, per the paper); hold all downstream sectors with positive
    supplier momentum, equal-weighted; if none qualify, hold BIL.
  - Direction choice: we follow the REPO's stated direction
    (supplier momentum -> downstream sector), flagged as reversed vs
    the paper's customer->supplier finding.
  - Our deviations from any "true" implementation: everything about
    the proxy — sector aggregation washes out the firm-level effect
    the paper documents; the supplier mapping is stylized, not
    estimated; equal-weighting is a simplification. Treat results as
    a test of "do supplier-sector trends lead downstream sectors,"
    not as evidence about Cohen & Frazzini.

ALGORITHM INTUITION:
  Economic shocks travel along the supply chain with a lag: strong
  orders today mean strong supplier revenues now and strong
  downstream earnings next quarter. If supplier-sector prices have
  trended up over the last 1-3 months, the demand impulse may not yet
  be priced into downstream sectors — so tilt toward downstream
  sectors whose suppliers are strong and avoid those whose suppliers
  are weak. At the sector level this is a weak, slow signal; the
  binary positive/negative gate keeps it simple.

WHEN IT WORKS:
  Earnings-driven trends that propagate along real input linkages —
  e.g. an energy price boom lifting Materials/Industrials with a lag,
  or a tech capex cycle lifting Comm Services equipment demand. Works
  when sector trends are driven by fundamentals rather than by
  macro factor rotation.

WHEN IT DOESN'T:
  Macro-factor regimes (rate shocks, risk-on/risk-off) where all
  sectors move together on discount rates, not on input-output
  linkages — the supplier signal is pure noise then. Fails when the
  stylized mapping is wrong (sectors' true input mixes differ from
  the assumed sets) or when the 1-3 month lag window mismatches the
  actual propagation speed. The binary gate whipsaws when supplier
  momentum hovers near zero.

PAPER-UNIQUE ITEMS:
  - Supplier-momentum (not own-momentum) as the ranking signal:
    downstream sectors are selected by their SUPPLIERS' 63d returns.
  - Stylized BEA-IO-inspired supplier mapping (SUPPLIERS dict) —
    documented assumption, the reconstruction's core.
  - Binary inclusion (supplier momentum > 0) with equal weighting;
    BIL when the whole opportunity set is negative.
  - Explicitly labeled reconstruction: mode name, docstring, and
    citation all state this is a sector proxy, not the firm-level
    paper effect.

DRAWDOWN ANATOMY:
  - Episode: 2002-03 tech-bust aftermath (OBSERVED): MaxDD -23.57%
    troughing 2003-02-26 — the strategy's worst drawdown, from holding
    cyclicals whose suppliers were still (falsely) strong early in the
    bust. [observed 2026-10-14]
  - Episode: 2008 GFC (OBSERVED): calendar-2008 -5.9%. Supplier
    momentum went negative early and the gate sat heavily in BIL
    (in cash 17% of all months overall) — the propagation signal
    exited before the worst. [observed 2026-10-14]
  - Episode: 2020 COVID crash (OBSERVED): calendar-2020 +9.2% — the
    63d supplier window flipped negative in March and the strategy
    largely sidestepped the crash, then re-entered for the rebound.
    [observed 2026-10-14]
  - Episode: 2022 bear/rate shock (OBSERVED): calendar-2022 -13.7% —
    the predicted failure: a discount-rate regime where input-output
    linkages explain little, and the signal churned. [observed
    2026-10-14]
  - Honest benchmark context (OBSERVED, same data/window):
    supplier-proxy 10.64%/0.83/-23.57% vs equal-weight 11-sector
    buy-and-hold 9.11%/0.59/-40.58% vs own-63d-momentum with the
    identical binary gate 8.45%/0.55/-38.80%. The supplier-momentum
    ranking beats both naive alternatives — but the mapping is
    stylized and this does NOT validate the firm-level Cohen &
    Frazzini effect. [observed 2026-10-14]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "supplychain")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/supplychain_validation.csv (written by __main__)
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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "XLB",
        "XLC",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLRE",
        "XLU",
        "XLV",
        "XLY",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["supplychain_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles.
_TICKERS = {"cash": "BIL"}

# Stylized upstream supplier mapping (BEA input-output LOGIC, not a measured
# IO table — the core documented assumption of this reconstruction).
# Downstream sector -> supplier sectors whose input-price/demand trends
# plausibly lead it.
SUPPLIERS = {
    "XLY": ["XLE", "XLI", "XLB"],  # Cons Disc: fuel, transport equipment, materials
    "XLP": ["XLB", "XLE", "XLU"],  # Cons Staples: packaging/chemicals, energy, utilities
    "XLE": ["XLI"],  # Energy: equipment & services (upstream-most)
    "XLF": ["XLK", "XLRE"],  # Financials: tech infra, real estate
    "XLV": ["XLB", "XLK"],  # Health Care: chemicals, devices/tech
    "XLI": ["XLE", "XLB", "XLK"],  # Industrials: fuel, materials, automation
    "XLB": ["XLE", "XLU"],  # Materials: energy, utilities
    "XLK": ["XLI", "XLB", "XLU"],  # Tech: equipment, materials, power
    "XLU": ["XLE", "XLI"],  # Utilities: fuel, equipment
    "XLRE": ["XLF", "XLI"],  # Real Estate: financing, construction
    "XLC": ["XLK", "XLI"],  # Comm Services: network equipment, infra
}

SUP_MOM_WINDOW = 63  # supplier-momentum window (trading days ~ 3 months)

# ============================================================
# SUPPLY-CHAIN MODE REGISTRY
# ============================================================
SUPPLYCHAIN_MODE_REGISTRY = {
    "supplychain_sectorproxy": {
        "tickers": _TICKERS,
        "label": ("Supply-chain propagation (SECTOR PROXY): hold sectors with positive 63d supplier-sector momentum"),
        "citation": (
            "LABELED RECONSTRUCTION — sector-level proxy of the "
            "Cohen & Frazzini (2008) propagation mechanism as "
            "stated by MauveAndromeda/Alpha-Research V10 "
            "(supplier -> stock, 1-3m lag). No firm-level "
            "supplier data in library; upstream sets are "
            "stylized BEA-IO-inspired mappings (see SUPPLIERS), "
            "not measured linkages. Not a replication of the "
            "paper or the repo."
        ),
    },
}

MODE_REGISTRY = SUPPLYCHAIN_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"SupplyChain": ["supplychain_sectorproxy"]}

SECTORS = sorted(SUPPLIERS)


class SupplyChain(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SupplyChain":
        key = mode.lower()
        if key not in SUPPLYCHAIN_MODE_REGISTRY:
            raise ValueError(f"Unknown SupplyChain mode: {key}")
        cfg = SUPPLYCHAIN_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return SupplyChain(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="supplychain_sectorproxy", **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.cash = self.tickers["cash"]
        self.investable = []

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        # Trading-days-only: drop weekend rows the panel carries.
        px = px[px.index.weekday < 5]
        needed = list(dict.fromkeys(SECTORS + [self.cash]))
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px[needed]

    def _compute_monthly_weights(self, px_daily):
        # 63d supplier momentum per sector, on dropna'd series (the panel
        # carries market-holiday NaN rows that would poison rolling()).
        mom63 = {}
        first_valid = {}
        for t in SECTORS:
            s = px_daily[t].dropna()
            first_valid[t] = s.index.min()
            mom63[t] = s / s.shift(SUP_MOM_WINDOW) - 1.0

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .index.to_series()
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        cols = SECTORS + [self.cash]
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols

        for rdate in months:
            # Last daily observation on or before month-end (no lookahead).
            d = px_daily.index[px_daily.index <= rdate].max()
            if pd.isna(d):
                continue
            qualifying = []
            for down in SECTORS:
                # Eligibility: downstream + all suppliers need 63d history.
                if d < first_valid[down]:
                    continue
                sups = SUPPLIERS[down]
                if any(d < first_valid[s] for s in sups):
                    continue
                try:
                    vals = [mom63[s].loc[d] for s in sups]
                except KeyError:
                    continue
                if not all(np.isfinite(vals)):
                    continue
                if float(np.mean(vals)) > 0.0:
                    qualifying.append(down)
            if not qualifying:
                B.loc[rdate, self.cash] = 1.0
            else:
                w = 1.0 / len(qualifying)
                for t in qualifying:
                    B.loc[rdate, t] = w

        # Trim pre-history: no weights before first valid signal.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active.reindex(months).fillna(False) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"SupplyChain weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in SUPPLYCHAIN_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = SupplyChain.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "supplychain_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
