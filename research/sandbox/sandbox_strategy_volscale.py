#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Chih-Hsiang Hsu & Donald Lien (2026), "From Time-Series to
    Cross-Sectional Volatility Scaling: Extending Volatility Management
    to Sector Rotation," Quarterly Review of Economics and Finance,
    Vol. 107 (2026), Article 102138.
  - Status: LABELED RECONSTRUCTION. PDF download-blocked (ScienceDirect,
    abstract-only). Rule details recovered from the published abstract
    and introduction (captured 2026-10-18; see
    docs/literature/hsu_lien_crosssectional_volscaling_2026_abstract.html
    and docs/literature/DOWNLOAD_LOG.md).
  - What the paper does: extends Moreira & Muir (2017) volatility-managed
    portfolios from the time-series to the cross-sectional dimension.
    Sector weights are inversely proportional to each sector's recent
    realized volatility (daily log returns within each calendar month),
    tilting toward less-volatile sectors while staying fully invested.
    Compares total-volatility (VM) vs downside-volatility (DVM, negative
    return variation) scaling. Sample: 11 GICS sectors, monthly excess
    returns Sep 1989–May 2025, long-only. Claims: higher Sharpe and
    positive alphas vs buy-and-hold at sector level; EW and VW portfolio
    aggregations show higher Sharpe/Sortino, lower vol, lower MaxDD.
  - What we implemented:
    Universe: 11 SPDR GICS sector ETFs (XLB XLC XLE XLF XLI XLK XLP XLRE
      XLU XLV XLY) from data/taa_prices.csv. Nine start 1998-12-22;
      XLRE starts 2015-10-08; XLC starts 2018-06-19. Sectors enter the
      universe point-in-time as data becomes available (labeled D1).
    Signal (month-end m): for each sector, realized vol = std of daily
      log returns within calendar month m * sqrt(21) (paper's spec);
      downside vol = std of negative daily log returns in month m *
      sqrt(21) (floor 1e-4 to avoid div-by-zero).
    Weights for month m+1: w_i = (1/sigma_i) / sum(1/sigma_j),
      long-only, fully invested. Rebalanced monthly, T+1 execution.
    Modes:
      - volscale_vm: inverse total-vol weighting (paper's VM).
      - volscale_dvm: inverse downside-vol weighting (paper's DVM).
      - volscale_ew: equal-weight of available sectors (benchmark).
    No costs (paper reports gross). Window: 1999-01 -> 2026-10.
  - Our deviations / choices:
    (a) D1 ETF proxies for DataStream total-return indices; XLRE/XLC
        enter late (paper has full 1989+ history for all 11).
    (b) D2 total returns (paper uses excess returns; the ranking by
        inverse vol is unaffected by a common risk-free subtraction).
    (c) D3 equal-weighted aggregation only (paper also value-weights
        by sector market cap; we lack sector-cap history).
  - OUR RESULT (2026-10-18, 1999-2026, 11 SPDR sectors):
    volscale_vm  8.91% / 0.58 / -48.99%;
    volscale_dvm 8.69% / 0.57 / -49.84%;
    volscale_ew  9.16% / 0.57 / -52.53%.
    Verdict: WEAK PARTIAL. The MaxDD reduction replicates directionally
    (-49% vs -52.5%), but the Sharpe improvement the paper claims does
    not materialize (0.58 vs 0.57). VM and DVM are nearly identical,
    consistent with the paper's "robust to volatility measure" note.
    Caveats: ETF proxies from 1998 (paper: 1989+ DataStream indices);
    1-month vol window is our reading of "recent".

ALGORITHM INTUITION:
  Volatility-managed portfolios scale exposure down when vol is high.
  Hsu & Lien apply the same idea across sectors instead of over time:
  each month, own more of the calm sectors and less of the wild ones.
  The bet is that low-vol sectors are compensated at least as well per
  unit of risk, so the inverse-vol tilt harvests a better risk-adjusted
  return without timing the market.

WHEN IT WORKS:
  When cross-sectional vol dispersion predicts risk-adjusted returns
  (calm sectors hold up). Should shine in volatile regimes where the
  tilt away from high-vol sectors avoids the worst drawdowns.

WHEN IT DOESN'T:
  When high-vol sectors lead rallies (the tilt underweights the
  winners). In strong momentum-driven bull markets, inverse-vol can
  lag a cap-weighted benchmark.

PAPER-UNIQUE ITEMS:
  - Cross-sectional (not time-series) volatility scaling at sector level.
  - Total-vol vs downside-vol comparison (paper finds similar results).
  - Long-only, fully invested (unlike long-short factor VM literature).

DRAWDOWN ANATOMY:
  (To be filled from our run.)

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (volscale entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_volscale.py

  - Recalibration 2026-10-22: DOUBLE LAG found and fixed. Monthly
    weights were stamped on the NEXT trading day (W.loc[idx[j0 + 1]])
    and then W.shift(1) was applied -- T+2 in effect, contradicting
    the stated T+1 execution. Fixed: weights are stamped at the signal
    close idx[j0]; the single W.shift(1) is the only lag. Before ->
    after (standalone re-run 2026-10-22, CAGR / Sharpe / MaxDD):
    volscale_vm 8.93%/0.58/-48.99% -> 8.97%/0.58/-49.17%; volscale_dvm
    8.70%/0.57/-49.84% -> 8.82%/0.57/-49.76%; volscale_ew
    9.18%/0.57/-52.53% -> 9.17%/0.57/-52.53%. Verdict unchanged:
    WEAK PARTIAL.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  point-in-time sector entry (D1) is load-bearing — do not backfill
  XLRE/XLC. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

SECTORS = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"]


def _load():
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=["Date"] + SECTORS, parse_dates=["Date"]
    )
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5].replace(0, np.nan)
    return px


def run_backtest(px: pd.DataFrame, kind: str = "vm"):
    """Month-end inverse-vol sector rotation."""
    px = px.ffill()
    logrets = np.log(px / px.shift(1))
    months = px.resample("ME").last().index
    months = months[months >= "1999-01-31"]
    idx = px.index
    W = pd.DataFrame(0.0, index=idx, columns=SECTORS)

    for m in months:
        # Daily log returns within calendar month m (paper's spec).
        m_start = m.replace(day=1)
        dlr = logrets.loc[m_start:m]
        avail = [s for s in SECTORS if dlr[s].notna().sum() >= 15]
        if len(avail) < 2:
            continue
        vols = {}
        for s in avail:
            r = dlr[s].dropna()
            if kind == "dvm":
                rn = r[r < 0]
                v = rn.std() if len(rn) >= 5 else r.std()
            else:
                v = r.std()
            vols[s] = max(float(v) * np.sqrt(21), 1e-4)
        if kind == "ew":
            w = 1.0 / len(avail)
            wts = {s: w for s in avail}
        else:
            inv = {s: 1.0 / v for s, v in vols.items()}
            tot = sum(inv.values())
            wts = {s: v / tot for s, v in inv.items()}
        j0 = idx.searchsorted(m, side="right") - 1
        if j0 + 1 >= len(idx):
            continue
        # Single-lag execution: stamp at the signal close idx[j0];
        # the W.shift(1) below is the one T+1 lag.
        d = idx[j0]
        for s, w in wts.items():
            W.loc[d, s] = w

    W = W.replace(0, np.nan).ffill().fillna(0.0)
    Be = W.shift(1).fillna(0.0)
    rets = px.pct_change(fill_method=None)
    Xg = rets.loc[Be.index]
    port = (Be * Xg.fillna(0.0)).sum(axis=1).fillna(0.0)
    equity = (1.0 + port).cumprod()
    nz = W.abs().sum(axis=1)
    if (nz > 0).any():
        first = nz[nz > 0].index.min()
        equity = equity.loc[first:]
        port = port.loc[first:]
    return equity, port


VOLSCALE_MODE_REGISTRY = {
    "volscale_vm": {
        "label": "Cross-sectional inverse total-vol sector rotation (Hsu & Lien VM)",
        "kind": "vm",
        "tickers": {"sectors": SECTORS},
        "citation": "Hsu & Lien (2026): weights inversely proportional to each sector's recent realized volatility.",
    },
    "volscale_dvm": {
        "label": "Cross-sectional inverse downside-vol sector rotation (Hsu & Lien DVM)",
        "kind": "dvm",
        "tickers": {"sectors": SECTORS},
        "citation": "Hsu & Lien (2026): downside-volatility variant on negative return variation.",
    },
    "volscale_ew": {
        "label": "Equal-weight 11-sector benchmark",
        "kind": "ew",
        "tickers": {"sectors": SECTORS},
        "citation": "Buy-and-hold benchmark.",
    },
}

MODE_REGISTRY = VOLSCALE_MODE_REGISTRY


class VolScale(Algo):
    """Hsu & Lien (2026) cross-sectional volatility scaling."""

    def __init__(self, kind: str = "vm", mode: str = "volscale_vm", **kwargs):
        super().__init__(min_history_days=60, **kwargs)
        self.kind = kind
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VolScale":
        key = mode if mode in VOLSCALE_MODE_REGISTRY else mode.lower()
        if key not in VOLSCALE_MODE_REGISTRY:
            raise ValueError(f"Unknown volscale mode: {mode}")
        cfg = VOLSCALE_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return VolScale(kind=cfg["kind"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px = _load()
        equity, port = run_backtest(px, kind=self.kind)
        return {"equity": equity, "returns": port}


__all__ = ["VolScale", "VOLSCALE_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    res = {}
    for mname in VOLSCALE_MODE_REGISTRY:
        algo = VolScale.from_registry(mname)
        out = algo.run()
        c, s, d = _stats(out["equity"])
        res[mname] = (c, s, d)
        print(f"{mname}: CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}")
    vm, dvm, ew = res["volscale_vm"], res["volscale_dvm"], res["volscale_ew"]
    print(f"\nVM Sharpe {vm[1]:.2f} vs EW {ew[1]:.2f}; DVM Sharpe {dvm[1]:.2f} vs EW {ew[1]:.2f}")
