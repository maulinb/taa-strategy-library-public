#!/usr/bin/env python3
"""Pin Devanathan et al. Table 1 under the paper's excess-return convention.

Table 1 Sharpe is excess of the Fed Funds rate. This file's ``perf`` keeps
CAGR, volatility, and max drawdown on the net total-return series and puts
only the Sharpe on excess returns (mean(r - rf) / std(r) * sqrt(252), rf =
lagged DFF/252). On the frozen panel the closed-loop paper window
(2000-06-08 to 2024-12-31) has annualized volatility 14.79%.

Run: python3 tests/test_adaptlevvol.py
"""

from __future__ import annotations

import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(ROOT, "research", "sandbox"))

os.environ.setdefault("TAA_OFFLINE", "1")
os.environ.setdefault("SKIP_PLOTS", "1")
os.environ.setdefault("TAA_SKIP_FRESHNESS", "1")

from litscan_common import dff_daily, perf  # noqa: E402
from promote_nov9_panel import assert_close, load_panel, place_self_loader_caches  # noqa: E402

import strategy_adaptlevvol as alv  # noqa: E402


def main() -> int:
    place_self_loader_caches()
    panel = load_panel()
    result = alv.AdaptLevVol.from_registry("ivv_control").run_daily_direct(panel)
    paper = result.net_returns.dropna().loc["2000-06-08":"2024-12-31"]
    rf = dff_daily(paper.index)
    stats = perf(paper, rf=rf)

    excess = paper - rf.reindex(paper.index).fillna(0.0)
    excess_sharpe = float(excess.mean() / paper.std(ddof=1) * np.sqrt(252))
    total_sharpe = float(paper.mean() / paper.std(ddof=1) * np.sqrt(252))

    vol_pct = round(stats["vol"] * 100, 2)
    assert vol_pct == 14.79, f"Table 1 vol {vol_pct} != 14.79"
    assert abs(stats["sharpe"] - excess_sharpe) < 1e-12
    assert abs(excess_sharpe - total_sharpe) > 0.05
    assert round(stats["cagr"] * 100, 2) == 7.97
    assert round(stats["maxdd"] * 100, 2) == -39.47
    print(
        f"Table 1 window {stats['start']}->{stats['end']} n={stats['n']}: "
        f"CAGR {stats['cagr'] * 100:.2f}% vol {vol_pct:.2f}% "
        f"excess Sharpe {stats['sharpe']:.3f} (total Sharpe {total_sharpe:.3f}) "
        f"MaxDD {stats['maxdd'] * 100:.2f}%"
    )
    assert alv.DATA_SOURCES["yahoo"] == ["IVV"]
    assert "DFF" in alv.DATA_SOURCES["fred"]
    assert alv.AdaptLevVol.SELF_LOADING is True
    assert "PARTIAL" in (alv.__doc__ or "")
    for mode in alv.ADAPTLEVVOL_MODE_REGISTRY:
        mode_result = alv.AdaptLevVol.from_registry(mode).run_daily_direct(panel)
        assert_close(f"adaptlevvol__{mode}", mode_result, net=mode_result.net_returns)
        print(f"{mode}: 1e-9 OK")

    print("ALL ADAPTLEVVOL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
