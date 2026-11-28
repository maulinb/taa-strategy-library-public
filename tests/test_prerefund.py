#!/usr/bin/env python3
"""CI test for strategy_prerefund.py
(Wang & Zhao 2024, Pre-Refunding Announcement Gains — VERIFIED
replication of the paper's ETF leg).

Validates:
  - All 7 modes construct via from_registry(); each MODE_REGISTRY
    entry carries its own "tickers" dict (ticker-role convention)
  - TRA_DATES: 141 hand-collected dates, sorted, unique, 129 of
    them through 2023-12-31 (the paper's Table 1 count)
  - DATA_SOURCES declared (taa_prices.csv) and SELF_LOADING set
  - Every mode runs end-to-end with non-degenerate equity
  - Headline paper-window replication bounds (N=85 events):
    IEF mean pre-TRA day +15.67bp (paper +15.11bp), TLT +25.31bp
    (paper +23.87bp), SHY +3.31bp (paper +3.33bp); event-day
    Sharpe IEF 6.37 (paper 6.08), TLT 5.00 (paper 4.71) — bounds
    below are tight because this is a verified replication
  - Q2 is the weakest quarter for headline modes (paper Table 15
    ordering, ETF window)
  - Thru variants underperform headline modes on event-day Sharpe
    (TRA-day leg ~zero/negative — the Fig. 1 close-to-close finding)
  - Reproducibility: re-running a mode reproduces its equity

Run: python3 tests/test_prerefund.py
Exit 0 = pass. Any failure prints the error, exit 1.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import strategy_prerefund as m  # noqa: E402
from strategy_prerefund import PrerefundAlgo  # noqa: E402

MODES = {"tlt", "ief", "blend", "tlt_thru", "ief_thru", "blend_thru", "shy"}


def main():
    # 1. Registry + construction + ticker-role convention
    assert hasattr(m, "MODE_REGISTRY"), "MODE_REGISTRY missing"
    assert set(m.MODE_REGISTRY.keys()) == MODES, f"unexpected modes: {sorted(m.MODE_REGISTRY.keys())}"
    for mode in sorted(MODES):
        algo = PrerefundAlgo.from_registry(mode)
        assert algo.mode == mode
        cfg = m.MODE_REGISTRY[mode]
        assert isinstance(cfg.get("tickers"), dict) and cfg["tickers"], (
            f"{mode}: MODE_REGISTRY entry must carry its own tickers dict"
        )
        assert isinstance(cfg.get("thru"), bool), f"{mode}: thru flag missing"
        print(f"{mode}: constructed OK (tickers={cfg['tickers']}, thru={cfg['thru']})")

    # 2. Declare-then-use compliance
    assert hasattr(m, "DATA_SOURCES"), "DATA_SOURCES missing"
    assert m.DATA_SOURCES.get("csv") == ["taa_prices.csv"], f"unexpected DATA_SOURCES: {m.DATA_SOURCES}"
    assert getattr(PrerefundAlgo, "SELF_LOADING", False) is True, "SELF_LOADING must be True"
    print("declare-then-use OK")

    # 3. TRA date list integrity: 141 dates, sorted, unique, 129
    #    through 2023-12-31 (paper Table 1: 129 TRAs Q4 1991-Q4 2023).
    dates = pd.to_datetime(list(m.TRA_DATES))
    assert len(dates) == 141, f"TRA_DATES has {len(dates)} dates, want 141"
    assert len(set(dates)) == 141, "duplicate TRA dates!"
    assert (dates == dates.sort_values()).all(), "TRA_DATES not sorted"
    assert int((dates <= "2023-12-31").sum()) == 129, "paper-era TRA count != 129"
    assert str(dates[0].date()) == "1991-10-28"
    assert str(dates[-1].date()) == "2026-11-04"
    print("TRA_DATES OK (141 dates, 129 paper-era, sorted, unique)")

    # 4. Every mode runs end-to-end; non-degenerate equity; 96 events.
    res = {}
    for mode in sorted(MODES):
        r = PrerefundAlgo.from_registry(mode).run()
        eq = r.equity.dropna()
        assert (eq > 0).all(), f"{mode}: degenerate equity!"
        assert r.n_events == 96, f"{mode}: {r.n_events} events, want 96"
        assert len(r.event_returns) == 96, f"{mode}: {len(r.event_returns)} event returns, want 96"
        res[mode] = r
        print(f"{mode}: ran OK, {r.n_events} events, flat {(eq.iloc[-1] - 1) * 100:+.2f}%")

    # 5. Headline paper-window replication bounds (verified numbers,
    #    2026-10-28 run): IEF +15.67bp / Sharpe 6.37, TLT +25.31bp /
    #    Sharpe 5.00, SHY +3.31bp / Sharpe 6.91 (paper: +15.11bp /
    #    6.08, +23.87bp / 4.71, +3.33bp / 6.46).
    pap = lambda ev: ev.loc["2002-10-25":"2023-12-31"]  # noqa: E731
    checks = {
        "ief": (13.0, 18.0, 5.5, 7.0),
        "tlt": (20.0, 29.0, 4.0, 5.8),
        "shy": (2.5, 4.0, 5.5, 7.5),
    }
    for mode, (lo_bp, hi_bp, lo_sh, hi_sh) in checks.items():
        st = m._event_stats(pap(res[mode].event_returns))
        assert st["n"] == 85, f"{mode}: paper-window N={st['n']}, want 85"
        assert lo_bp <= st["mean_bp"] <= hi_bp, (
            f"{mode}: paper-window mean {st['mean_bp']:.2f}bp outside [{lo_bp}, {hi_bp}]"
        )
        assert lo_sh <= st["sharpe_ev"] <= hi_sh, (
            f"{mode}: paper-window Sharpe(ev) {st['sharpe_ev']:.2f} outside [{lo_sh}, {hi_sh}]"
        )
        print(f"{mode}: paper window mean {st['mean_bp']:+.2f}bp, Sharpe(ev) {st['sharpe_ev']:.2f} — within bounds")

    # 6. Q2 is the weakest quarter for headline modes (paper Table 15
    #    ordering, ETF window — positive here, but weakest).
    for mode in ("ief", "tlt", "blend"):
        ev = res[mode].event_returns
        qm = {q: ev[ev.index.quarter == q].mean() for q in (1, 2, 3, 4)}
        assert qm[2] < qm[1] and qm[2] < qm[3], f"{mode}: Q2 not weakest: " + ", ".join(
            f"Q{q} {v * 1e4:+.1f}bp" for q, v in qm.items()
        )
        print(f"{mode}: Q2 weakest OK ({', '.join(f'Q{q} {v * 1e4:+.1f}bp' for q, v in qm.items())})")

    # 7. Thru variants underperform headline modes on event-day
    #    Sharpe (TRA-day leg ~zero/negative close-to-close).
    for head, thru in (("ief", "ief_thru"), ("tlt", "tlt_thru"), ("blend", "blend_thru")):
        sh_h = m._event_stats(res[head].event_returns)["sharpe_ev"]
        sh_t = m._event_stats(res[thru].event_returns)["sharpe_ev"]
        assert sh_t < sh_h, f"{thru} Sharpe(ev) {sh_t:.2f} not below {head} {sh_h:.2f}"
        print(f"{thru} Sharpe(ev) {sh_t:.2f} < {head} {sh_h:.2f} OK")

    # 8. Reproducibility: re-run reproduces the equity exactly.
    r2 = PrerefundAlgo.from_registry("tlt").run()
    assert np.allclose(r2.equity.values, res["tlt"].equity.values, equal_nan=True), "tlt equity not reproducible!"
    print("reproducibility OK")

    print("ALL PREREFUND TESTS PASSED")


if __name__ == "__main__":
    main()
