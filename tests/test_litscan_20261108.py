#!/usr/bin/env python3
"""Pytest checks for the 2026-11-08 literature-scan sandbox.

Each strategy is constructed from its registry, exposes
run_daily_direct(prices_daily), and returns AlgoResult when it can run
on a supplied panel. AEGIS must still refuse. Asym-Sticky-NCO must
stay reproducible and must not move earlier weights when the last
month changes.

Run: python3 tests/test_litscan_20261108.py
 or: python3 -m pytest tests/test_litscan_20261108.py

Both Asym-Sticky-NCO implementations stay in research/sandbox.
Neither is a root strategy.
"""

from __future__ import annotations

import csv
import inspect
import os
import sys
from unittest.mock import patch

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "research", "sandbox"))

from result import AlgoResult  # noqa: E402

SECTIONS = [
    "SOURCE:",
    "ALGORITHM INTUITION:",
    "WHEN IT WORKS:",
    "WHEN IT DOESN'T:",
    "PAPER-UNIQUE ITEMS:",
    "DRAWDOWN ANATOMY:",
    "WHERE TO FIND RESULTS:",
    "MAINTENANCE NOTE FOR AI AGENTS:",
]

MODULES = [
    "sandbox_strategy_corraccel",
    "sandbox_strategy_adaptlevvol",
    "sandbox_strategy_seasmlv",
    "sandbox_strategy_opexweek",
    "sandbox_strategy_fomccycle",
    "sandbox_strategy_eqcurve",
    "sandbox_strategy_distresstaa",
    "sandbox_strategy_trendedmom",
    "sandbox_strategy_reversal5",
    "sandbox_strategy_rbmv",
    "sandbox_strategy_asymnco",
    "sandbox_strategy_aegis",
]

EXPECTED_REGISTRY = {
    "sandbox_strategy_corraccel": "CORRACCEL_MODE_REGISTRY",
    "sandbox_strategy_adaptlevvol": "ADAPTLEVVOL_MODE_REGISTRY",
    "sandbox_strategy_seasmlv": "SEASMLV_MODE_REGISTRY",
    "sandbox_strategy_opexweek": "OPEXWEEK_MODE_REGISTRY",
    "sandbox_strategy_fomccycle": "FOMCCYCLE_MODE_REGISTRY",
    "sandbox_strategy_eqcurve": "EQCURVE_MODE_REGISTRY",
    "sandbox_strategy_distresstaa": "DISTRESSTAA_MODE_REGISTRY",
    "sandbox_strategy_trendedmom": "TRENDEDMOM_MODE_REGISTRY",
    "sandbox_strategy_reversal5": "REVERSAL5_MODE_REGISTRY",
    "sandbox_strategy_rbmv": "RBMV_MODE_REGISTRY",
    "sandbox_strategy_asymnco": "ASYMNCO_MODE_REGISTRY",
    "sandbox_strategy_aegis": "AEGIS_MODE_REGISTRY",
}


def _load(name):
    return __import__(name)


def _algo_class(mod):
    fallback = None
    for attr in dir(mod):
        obj = getattr(mod, attr)
        if isinstance(obj, type) and hasattr(obj, "from_registry"):
            if obj.__module__ == mod.__name__:
                return obj
            if fallback is None:
                fallback = obj
    return fallback


def test_registry_name_matches_the_file():
    for name, reg_name in EXPECTED_REGISTRY.items():
        mod = _load(name)
        assert hasattr(mod, reg_name), f"{name} missing {reg_name}"
        assert isinstance(getattr(mod, reg_name), dict)


def test_docstring_sections_data_sources_and_construction():
    for name in MODULES:
        mod = _load(name)
        text = mod.__doc__ or ""
        for section in SECTIONS:
            assert section in text, f"{name} missing {section}"
        assert hasattr(mod, "DATA_SOURCES")
        reg = getattr(mod, EXPECTED_REGISTRY[name])
        cls = _algo_class(mod)
        assert cls is not None, name
        for mode, cfg in reg.items():
            assert "tickers" in cfg, f"{name}.{mode}"
            built = cls.from_registry(mode)
            assert built.mode == mode
            params = inspect.signature(cls.run_daily_direct).parameters
            assert "prices_daily" in params
            assert "initial_wealth" in params


def test_aegis_refuses_even_with_a_price_panel():
    mod = _load("sandbox_strategy_aegis")
    try:
        mod.main()
        raise AssertionError("aegis main() did not refuse")
    except RuntimeError as exc:
        assert "not implemented" in str(exc)
    idx = pd.bdate_range("2020-01-01", periods=5)
    px = pd.DataFrame({"SPY": np.linspace(100, 101, 5)}, index=idx)
    try:
        mod.Aegis.from_registry("refused").run_daily_direct(px)
        raise AssertionError("aegis run_daily_direct did not refuse")
    except RuntimeError as exc:
        assert "not implemented" in str(exc)
    before = dict(mod.AEGIS_MODE_REGISTRY["refused"]["tickers"])
    params_before = dict(mod.AEGIS_MODE_REGISTRY["refused"]["params"])
    built = mod.Aegis.from_registry("refused")
    built.tickers["benchmark"] = "QQQ"
    built.params["lookback"] = 1
    assert mod.AEGIS_MODE_REGISTRY["refused"]["tickers"] == before
    assert mod.AEGIS_MODE_REGISTRY["refused"]["params"] == params_before
    assert built.tickers is not mod.AEGIS_MODE_REGISTRY["refused"]["tickers"]


def test_asymnco_approval_and_no_lookahead():
    mod = _load("sandbox_strategy_asymnco")
    assert "November 8, 2026" in (mod.__doc__ or "")
    assert mod.PRESIDENT_APPROVAL == "2026-11-08"
    assert not os.path.exists(os.path.join(ROOT, "strategy_asymnco.py"))
    assert not os.path.exists(os.path.join(ROOT, "strategy_asymstickynco.py"))
    assert os.path.exists(os.path.join(ROOT, "research", "sandbox", "sandbox_strategy_asymstickynco.py"))
    idx = pd.bdate_range("2016-01-29", periods=36, freq="BME")
    rng = np.random.default_rng(2)
    level = np.ones(len(mod.SECTORS))
    rows = []
    for t in range(len(idx)):
        shock = 0.02 if t < 24 else -0.03
        level = level * (1.0 + shock + rng.normal(0, 0.01, len(mod.SECTORS)))
        rows.append(level.copy())
    sec = pd.DataFrame(rows, index=idx, columns=mod.SECTORS)
    spy = pd.Series(100 * np.cumprod(1 + np.where(np.arange(len(idx)) < 24, 0.015, -0.02)), index=idx)
    vix = pd.Series(np.where(np.arange(len(idx)) < 24, 14.0, 32.0), index=idx)
    irx = pd.Series(1.5, index=idx)
    w_a = mod.decisions_from_monthly(sec, spy, vix, irx)
    w_b = mod.decisions_from_monthly(sec, spy, vix, irx)
    assert np.allclose(w_a.to_numpy(), w_b.to_numpy())
    sec2 = sec.copy()
    sec2.iloc[-1] *= 2.5
    w_c = mod.decisions_from_monthly(sec2, spy, vix, irx)
    assert np.allclose(w_a.iloc[:-1].to_numpy(), w_c.iloc[:-1].to_numpy())
    assert abs(float(w_a.sum(axis=1).iloc[-1]) - 1.0) < 1e-8


def test_corraccel_weight_is_the_same_day_signal():
    mod = _load("sandbox_strategy_corraccel")
    idx = pd.bdate_range("2018-01-01", periods=120)
    rng = np.random.default_rng(1)
    data = {}
    for i, name in enumerate([*mod.SECTORS, "SPY", "BIL"]):
        shock = rng.normal(0.0003, 0.01, len(idx))
        if name != "BIL":
            shock = shock + (0.02 if i % 2 == 0 else -0.01)
        data[name] = 100 * np.cumprod(1 + shock)
    px = pd.DataFrame(data, index=idx)
    algo = mod.CorrAccel.from_registry("overlay_x115")
    result = algo.run_daily_direct(px)
    assert isinstance(result, AlgoResult)
    sig = mod.signals(px, mod.HEADLINE_X)
    both = pd.concat([sig.rename("sig"), result.B["SPY"].rename("w")], axis=1).dropna()
    assert len(both) > 10
    hedged = both["sig"] == 1
    assert (both.loc[hedged, "w"] == 0).all()
    assert (both.loc[~hedged, "w"] == 1).all()


def test_seasmlv_november_and_may_mix():
    seas = _load("sandbox_strategy_seasmlv")
    idx = pd.bdate_range("2019-01-01", "2019-12-31")
    w = seas.target_weights(idx, "published", "monthly")
    oct_end = w.loc["2019-10-31"]
    assert abs(oct_end["PDP"] - 0.70) < 1e-9
    assert abs(oct_end["DVOL"] - 0.30) < 1e-9
    apr_end = w.loc["2019-04-30"]
    assert abs(apr_end["PDP"] - 0.30) < 1e-9
    px = pd.DataFrame(
        {
            "PDP": np.linspace(100, 130, len(idx)),
            "DVOL": np.linspace(50, 55, len(idx)),
        },
        index=idx,
    )
    result = seas.SeasMLV.from_registry("switch_drift").run_daily_direct(px)
    assert isinstance(result, AlgoResult)
    assert list(result.B.columns) == ["PDP", "DVOL"]


def test_opex_expiration_day():
    opex = _load("sandbox_strategy_opexweek")
    cal = pd.bdate_range("2024-01-01", "2024-01-31")
    exps = opex.expiration_sessions(cal)
    assert pd.Timestamp("2024-01-19") in exps
    hold = opex.hold_mask(cal, exps)
    assert bool(hold.loc["2024-01-19"])
    assert not bool(hold.loc["2024-01-22"])


def test_fomc_week_index():
    fomc = _load("sandbox_strategy_fomccycle")
    idx = pd.bdate_range("2024-01-02", "2024-03-29")
    week = fomc.week_index(idx, pd.DatetimeIndex(["2024-01-31"]))
    loc = int(idx.searchsorted(pd.Timestamp("2024-01-31")))
    assert week.iloc[loc] == 0
    assert week.iloc[loc + 4] == 1
    assert week.iloc[loc - 1] == 0


def test_rbmv_toy_weights_sum_to_one():
    rbmv = _load("sandbox_strategy_rbmv")
    mu = np.array([0.08, 0.05])
    cov = np.array([[0.04, 0.01], [0.01, 0.03]])
    chol = np.linalg.cholesky(cov)
    w = rbmv._rbmv(mu, chol, mu_min=0.02, sigma_max=0.30)
    assert w is not None
    assert abs(w.sum() - 1) < 1e-6
    assert (w >= -1e-8).all()


def test_no_root_asymnco_file():
    assert not os.path.exists(os.path.join(ROOT, "strategy_asymnco.py"))
    assert not os.path.exists(os.path.join(ROOT, "strategy_asymstickynco.py"))


def _synthetic_sleeve_prices(n: int = 900) -> pd.DataFrame:
    """Long enough for SMA and 12-month sleeves. No disk."""
    idx = pd.bdate_range("2010-01-04", periods=n)
    rng = np.random.default_rng(0)
    cols = [
        "SPY",
        "TLT",
        "GLD",
        "QQQ",
        "EFA",
        "IEF",
        "SHY",
        "XLB",
        "XLE",
        "XLF",
        "XLI",
        "XLK",
        "XLP",
        "XLU",
        "XLV",
        "XLY",
    ]
    data = {}
    for i, name in enumerate(cols):
        shock = rng.normal(0.0002 + 0.00005 * (i % 3), 0.01, n)
        data[name] = 100 * np.cumprod(1.0 + shock)
    return pd.DataFrame(data, index=idx)


def test_distresstaa_and_eqcurve_main_expose_sleeves():
    """main() used to crash: run() never set .sleeves."""
    import litscan_common as common
    import sandbox_strategy_distresstaa as distress
    import sandbox_strategy_eqcurve as eqcurve

    px = _synthetic_sleeve_prices()

    def _load(tickers, start="1990-01-01"):
        missing = [t for t in tickers if t not in px.columns]
        if missing:
            raise RuntimeError(f"synthetic panel missing {missing}")
        return px[list(dict.fromkeys(tickers))].copy()

    def _tbill(index, series="DTB3"):
        return pd.Series(0.0001, index=index)

    with (
        patch.object(common, "tbill_daily", _tbill),
        patch.object(common, "load_etf", _load),
        patch.object(distress, "load_etf", _load),
        patch.object(distress, "tbill_daily", _tbill),
        patch.object(eqcurve, "load_etf", _load),
        patch.object(eqcurve, "tbill_daily", _tbill),
    ):
        distress.main()
        eqcurve.main()
        for mode in distress.DISTRESSTAA_MODE_REGISTRY:
            res = distress.DistressTAA.from_registry(mode).run(px)
            assert res.sleeves is not None
            assert set(distress.SLEEVE_NAMES) <= set(res.sleeves.columns)
        res = eqcurve.EqCurve.from_registry("ma_6_12").run(px)
        assert res.sleeves is not None
        avg = res.sleeves.dropna(how="any").mean(axis=1)
        assert len(avg) > 50


class _OfflineSkip(Exception):
    """Raised by main() when a strategy's offline cache is absent."""


def _skip(reason: str) -> None:
    """Skip under pytest. main() prints the reason and continues."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        import pytest

        pytest.skip(reason)
    raise _OfflineSkip(reason)


def _csv_gap(relpath: str, needed: list[str]) -> str | None:
    """None when every name is a header. Otherwise a reason, not invented data."""
    path = os.path.join(ROOT, relpath)
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return f"{relpath} is missing"
    with open(path, newline="") as handle:
        header = next(csv.reader(handle))
    missing = [name for name in needed if name not in header]
    if missing:
        return f"{relpath} has no {', '.join(missing)}"
    return None


def _level(idx: pd.DatetimeIndex, seed: int, drift: float, vol: float, start: float = 100.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return start * np.cumprod(1.0 + rng.normal(drift, vol, len(idx)))


def _smoke_adaptlevvol() -> None:
    mod = _load("sandbox_strategy_adaptlevvol")
    risky = mod.ADAPTLEVVOL_MODE_REGISTRY["ivv_control"]["tickers"]["risky"]
    idx = pd.bdate_range("2006-01-03", periods=400)
    px = pd.DataFrame({risky: _level(idx, 1, 0.0004, 0.012), "DFF": 1.5}, index=idx)
    for mode in mod.ADAPTLEVVOL_MODE_REGISTRY:
        result = mod.AdaptLevVol.from_registry(mode).run_daily_direct(px)
        assert isinstance(result, AlgoResult)
        assert list(result.B.columns) == [risky, mod.CASH_COLUMN]
        assert result.B[risky].notna().any()


def _smoke_aegis() -> None:
    mod = _load("sandbox_strategy_aegis")
    idx = pd.bdate_range("2020-01-01", periods=5)
    px = pd.DataFrame({"SPY": np.linspace(100, 101, 5)}, index=idx)
    try:
        mod.Aegis.from_registry("refused").run_daily_direct(px)
    except RuntimeError as exc:
        assert "not implemented" in str(exc)
        return
    raise AssertionError("aegis smoke did not refuse")


def _smoke_asymnco() -> None:
    mod = _load("sandbox_strategy_asymnco")
    idx = pd.bdate_range("2016-01-29", periods=40, freq="BME")
    data = {name: _level(idx, i + 3, 0.01, 0.04) for i, name in enumerate(mod.SECTORS)}
    data["SPY"] = _level(idx, 20, 0.008, 0.03)
    data["^VIX"] = 14.0 + (np.arange(len(idx)) % 5)
    data["^IRX"] = np.full(len(idx), 1.5)
    px = pd.DataFrame(data, index=idx)
    result = mod.AsymNCO.from_registry("published").run_daily_direct(px)
    assert isinstance(result, AlgoResult)
    assert result.B.notna().any().any()
    assert abs(float(result.B.dropna(how="any").sum(axis=1).iloc[-1]) - 1.0) < 1e-6


def _smoke_corraccel() -> None:
    mod = _load("sandbox_strategy_corraccel")
    idx = pd.bdate_range("2018-01-01", periods=120)
    names = list(mod.CORRACCEL_MODE_REGISTRY["overlay_x115_bil"]["tickers"].values())
    data = {name: _level(idx, i + 1, 0.0003, 0.01) for i, name in enumerate(names)}
    px = pd.DataFrame(data, index=idx)
    for mode in mod.CORRACCEL_MODE_REGISTRY:
        result = mod.CorrAccel.from_registry(mode).run_daily_direct(px)
        assert isinstance(result, AlgoResult)
        assert result.B["SPY"].notna().any()


def _smoke_sleeves() -> None:
    import litscan_common as common
    import sandbox_strategy_distresstaa as distress
    import sandbox_strategy_eqcurve as eqcurve

    px = _synthetic_sleeve_prices(900)
    px["DTB3"] = 1.5

    def _tbill(index, series="DTB3"):
        return pd.Series(0.0001, index=index)

    with (
        patch.object(common, "tbill_daily", _tbill),
        patch.object(distress, "tbill_daily", _tbill),
        patch.object(eqcurve, "tbill_daily", _tbill),
    ):
        for mode in distress.DISTRESSTAA_MODE_REGISTRY:
            result = distress.DistressTAA.from_registry(mode).run_daily_direct(px)
            assert isinstance(result, AlgoResult)
            assert result.sleeves is not None
        for mode in eqcurve.EQCURVE_MODE_REGISTRY:
            result = eqcurve.EqCurve.from_registry(mode).run_daily_direct(px)
            assert isinstance(result, AlgoResult)
            assert result.sleeves is not None


def _smoke_fomccycle() -> None:
    mod = _load("sandbox_strategy_fomccycle")
    idx = pd.bdate_range("2018-01-02", periods=80)
    equity = mod.FOMCCYCLE_MODE_REGISTRY["even_spy"]["tickers"]["equity"]
    px = pd.DataFrame({equity: _level(idx, 4, 0.0004, 0.01), "DTB3": 1.5}, index=idx)
    for mode in mod.FOMCCYCLE_MODE_REGISTRY:
        result = mod.FomcCycle.from_registry(mode).run_daily_direct(px)
        assert isinstance(result, AlgoResult)
        assert set(result.B.columns) == {equity, "CASH"}
        assert result.B.notna().any().any()


def _smoke_rbmv() -> None:
    mod = _load("sandbox_strategy_rbmv")
    idx = pd.bdate_range("2014-01-02", periods=560)
    names = list(mod.RBMV_MODE_REGISTRY["conservative"]["tickers"].values())
    data = {name: _level(idx, i + 2, 0.0003, 0.012) for i, name in enumerate(names)}
    data["DTB3"] = 1.0
    px = pd.DataFrame(data, index=idx)
    for mode in mod.RBMV_MODE_REGISTRY:
        result = mod.RBMV.from_registry(mode).run_daily_direct(px)
        assert isinstance(result, AlgoResult)
        assert result.B.notna().any().any()


def _smoke_reversal5() -> None:
    from data.investable_universe import members_on

    mod = _load("sandbox_strategy_reversal5")
    benchmark = mod.REVERSAL5_MODE_REGISTRY["sp500_pit_ledger"]["tickers"]["benchmark"]
    members = members_on("sp500", "2020-06-30")[:25]
    dates = pd.bdate_range("2019-06-03", periods=280)
    rows = []
    for i, ticker in enumerate(members):
        close = _level(dates, 30 + i, 0.0002, 0.02, start=40.0 + (i % 7))
        for j, dt in enumerate(dates):
            c = float(close[j])
            rows.append((dt, ticker, c, c * 1.01, c * 0.99, c, 1_000_000))
    bench = _level(dates, 90, 0.0003, 0.01, start=400.0)
    for j, dt in enumerate(dates):
        c = float(bench[j])
        rows.append((dt, benchmark, c, c * 1.01, c * 0.99, c, 1_000_000))
    panel = pd.DataFrame(rows, columns=["date", "ticker", "open", "high", "low", "close", "volume"])
    result = mod.Reversal5.from_registry("sp500_pit_ledger").run_daily_direct(panel)
    assert isinstance(result, AlgoResult)
    assert len(result.ledger_equity) == len(dates)
    assert "CASH" in result.B.columns


def _smoke_trendedmom() -> None:
    from data.investable_universe import members_on

    mod = _load("sandbox_strategy_trendedmom")
    names = members_on("sp500", "2017-06-30")[:80]
    idx = pd.bdate_range("2015-01-02", periods=700)
    data = {}
    for i, name in enumerate(names):
        if i % 5 == 0:
            data[name] = np.linspace(20.0, 80.0, len(idx))
        elif i % 5 == 1:
            data[name] = np.linspace(80.0, 20.0, len(idx))
        else:
            data[name] = _level(idx, 100 + i, 0.0001, 0.02, start=50.0)
    px = pd.DataFrame(data, index=idx)
    for mode in mod.TRENDEDMOM_MODE_REGISTRY:
        result = mod.TrendedMom.from_registry(mode).run_daily_direct(px)
        assert isinstance(result, AlgoResult)
        assert result.n_cohorts > 0
        assert result.B.notna().any().any()


def test_smoke_ten_strategies_on_synthetic_panels():
    """End-to-end run_daily_direct for every strategy that does not need a live cache.

    distresstaa and eqcurve share one sleeve panel. opexweek and seasmlv are
    the other two of the twelve; they run only when their caches exist.
    """
    _smoke_adaptlevvol()
    _smoke_aegis()
    _smoke_asymnco()
    _smoke_corraccel()
    _smoke_sleeves()
    _smoke_fomccycle()
    _smoke_rbmv()
    _smoke_reversal5()
    _smoke_trendedmom()


def test_smoke_opexweek_or_skip():
    """Real OEF/SPY and DTB3, or a named skip. Do not invent the series."""
    gaps = [
        _csv_gap("data/litscan_20261108_prices.csv", ["OEF", "SPY"]),
        _csv_gap("data/litscan_20261108_fred.csv", ["DTB3"]),
    ]
    gaps = [gap for gap in gaps if gap]
    if gaps:
        _skip("opexweek smoke not run: " + "; ".join(gaps) + ". Refusing to invent OEF prices or a T-bill path.")
    mod = _load("sandbox_strategy_opexweek")
    for mode in mod.OPEXWEEK_MODE_REGISTRY:
        result = mod.OpexWeek.from_registry(mode).run_daily_direct(None)
        assert isinstance(result, AlgoResult)


def test_smoke_seasmlv_or_skip():
    """Real PDP and DVOL, or a named skip. Do not invent the series."""
    gap = _csv_gap("data/litscan_20261108_prices.csv", ["PDP", "DVOL"])
    if gap:
        _skip("seasmlv smoke not run: " + gap + ". Refusing to invent PDP or DVOL history.")
    mod = _load("sandbox_strategy_seasmlv")
    for mode in mod.SEASMLV_MODE_REGISTRY:
        result = mod.SeasMLV.from_registry(mode).run_daily_direct(None)
        assert isinstance(result, AlgoResult)


def main() -> int:
    tests = [
        test_registry_name_matches_the_file,
        test_docstring_sections_data_sources_and_construction,
        test_aegis_refuses_even_with_a_price_panel,
        test_asymnco_approval_and_no_lookahead,
        test_corraccel_weight_is_the_same_day_signal,
        test_seasmlv_november_and_may_mix,
        test_opex_expiration_day,
        test_fomc_week_index,
        test_rbmv_toy_weights_sum_to_one,
        test_no_root_asymnco_file,
        test_distresstaa_and_eqcurve_main_expose_sleeves,
        test_smoke_ten_strategies_on_synthetic_panels,
        test_smoke_opexweek_or_skip,
        test_smoke_seasmlv_or_skip,
    ]
    for fn in tests:
        try:
            fn()
        except _OfflineSkip as exc:
            print(f"{fn.__name__}: SKIP {exc}")
            continue
        print(f"{fn.__name__}: OK")
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
