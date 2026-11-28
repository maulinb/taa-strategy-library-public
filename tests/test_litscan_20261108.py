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

from litscan_common import runner_simple_returns  # noqa: E402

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
    "sandbox_strategy_corraccel_litscan",
    # adaptlevvol/fomccycle live at root now (promoted PR #80); their B/X
    # coverage is the root panels in test_run_returns_algo_result_with_bx.
    "sandbox_strategy_seasmlv",
    "sandbox_strategy_opexweek",
    "sandbox_strategy_eqcurve",
    "sandbox_strategy_distresstaa",
    "sandbox_strategy_trendedmom",
    "sandbox_strategy_reversal5",
    "sandbox_strategy_rbmv",
    "sandbox_strategy_asymnco",
    "sandbox_strategy_aegis",
]

EXPECTED_REGISTRY = {
    "sandbox_strategy_corraccel_litscan": "CORRACCEL_LITSCAN_MODE_REGISTRY",
    "strategy_adaptlevvol": "ADAPTLEVVOL_MODE_REGISTRY",
    "strategy_fomccycle": "FOMCCYCLE_MODE_REGISTRY",
    "sandbox_strategy_seasmlv": "SEASMLV_MODE_REGISTRY",
    "sandbox_strategy_opexweek": "OPEXWEEK_MODE_REGISTRY",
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
    # Promoted Nov 10, 2026 (PR #80): the paper-code engine is now the root file.
    assert os.path.exists(os.path.join(ROOT, "strategy_asymstickynco.py"))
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
    import strategy_corraccel as mod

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
    import strategy_fomccycle as fomc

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


def _synthetic_prices(tickers, start, periods, seed, drift=0.0004, vol=0.012):
    idx = pd.bdate_range(start, periods=periods)
    rng = np.random.default_rng(seed)
    data = {}
    for t in tickers:
        shocks = rng.normal(drift, vol, len(idx))
        data[t] = 100.0 * np.cumprod(1.0 + shocks)
    return pd.DataFrame(data, index=idx)


def test_run_returns_algo_result_with_bx():
    """Regression (2026-11-09): run() must return the AlgoResult (B/X).

    Ten files used to wrap run_daily_direct in a bare XxxResult object with
    .returns/.stats but no .B/.X; the runner reads res.B at
    run_all_strategies.py:1614-1615. For every mode of every fixed file,
    run(panel) must return an AlgoResult whose B/X rebuild
    (B.shift(1) * (X - 1)).sum equals the runner's own returns exactly.
    Synthetic panels only; no data files (except the repo's membership CSV,
    which trendedmom/reversal5 read for PIT membership) and no network.
    build_sleeves calls tbill_daily, which would read the missing FRED
    cache, so eqcurve/distresstaa run under a constant-rate stub.
    """
    import litscan_common

    stub = lambda index, series="DTB3": pd.Series(0.04 / 252.0, index=pd.DatetimeIndex(index)).shift(1)  # noqa: E731
    orig_tbill = litscan_common.tbill_daily
    litscan_common.tbill_daily = stub
    try:
        eqcurve = _load("sandbox_strategy_eqcurve")
        distresstaa = _load("sandbox_strategy_distresstaa")
        for mod in (eqcurve, distresstaa):
            if hasattr(mod, "tbill_daily"):
                mod.tbill_daily = stub
        sectors9 = list(eqcurve.SECTORS9)
        sleeve_tickers = ["SPY", "TLT", "GLD", "QQQ", "EFA", "IEF", "SHY", *sectors9]
        sleeve_px = _synthetic_prices(sleeve_tickers, "2019-01-01", 1260, seed=7)
        sleeve_px["DTB3"] = 4.0
        # distresstaa needs 240 months of sleeve history before its y20
        # modes emit any weight (calib_months=240), so it gets its own
        # 25-year panel; the m60 mode qualifies after 60 months.
        distress_px = _synthetic_prices(sleeve_tickers, "2000-01-03", 6500, seed=10)
        distress_px["DTB3"] = 4.0

        panels = {
            "sandbox_strategy_corraccel_litscan": _synthetic_prices(
                [*_load("sandbox_strategy_corraccel_litscan").SECTORS, "SPY", "BIL"],
                "2018-01-01",
                120,
                seed=1,
            ),
            "strategy_adaptlevvol": None,  # root now (promoted PR #80; built below, needs DFF)
            "sandbox_strategy_seasmlv": pd.DataFrame(
                {
                    "PDP": np.linspace(100, 130, 252),
                    "DVOL": np.linspace(50, 55, 252),
                },
                index=pd.bdate_range("2019-01-01", periods=252),
            ),
            "sandbox_strategy_opexweek": None,  # built below (needs DTB3)
            "strategy_fomccycle": None,  # root now (promoted PR #80; built below, needs DTB3)
            "sandbox_strategy_eqcurve": sleeve_px,
            "sandbox_strategy_distresstaa": distress_px,
            "sandbox_strategy_trendedmom": None,  # built below (member tickers)
            "sandbox_strategy_reversal5": None,  # built below (long OHLCV)
            "sandbox_strategy_rbmv": None,  # built below (needs DTB3)
        }
        ivv = _synthetic_prices(["IVV"], "2020-01-01", 400, seed=3)
        ivv["DFF"] = 4.0
        panels["strategy_adaptlevvol"] = ivv
        opex = _synthetic_prices(["OEF", "SPY"], "2024-01-01", 120, seed=4)
        opex["DTB3"] = 4.0
        panels["sandbox_strategy_opexweek"] = opex
        fomc = _synthetic_prices(["SPY"], "2024-01-02", 65, seed=5)
        fomc["DTB3"] = 4.0
        panels["strategy_fomccycle"] = fomc
        rbmv_px = _synthetic_prices(sectors9, "2021-01-01", 756, seed=6)
        rbmv_px["DTB3"] = 4.0
        panels["sandbox_strategy_rbmv"] = rbmv_px

        # trendedmom: real long-time S&P 500 members (PIT lookup reads the
        # repo membership CSV) with synthetic prices; 13+ month-ends so
        # cohorts form, 200+ sessions per 12m window for the clarity fit.
        members = [
            "AAPL",
            "MSFT",
            "AMZN",
            "NVDA",
            "GOOGL",
            "META",
            "BRK-B",
            "JPM",
            "JNJ",
            "XOM",
            "UNH",
            "HD",
            "PG",
            "MA",
            "V",
            "CVX",
            "ABBV",
            "LLY",
            "BAC",
            "WMT",
            "AVGO",
            "COST",
            "MRK",
            "CRM",
            "AMD",
            "NFLX",
            "TMO",
            "ACN",
            "CSCO",
            "ABT",
            "DHR",
            "LIN",
            "TXN",
            "NEE",
            "HON",
            "PM",
            "UNP",
            "IBM",
            "AMGN",
            "LOW",
            "CAT",
            "SPG",
            "ADP",
            "MDLZ",
            "GILD",
            "SBUX",
            "AXP",
            "GS",
            "MS",
            "BLK",
            "SCHW",
            "CB",
            "MMC",
            "AON",
            "KO",
            "PEP",
            "MCD",
            "DIS",
            "NKE",
            "CHTR",
            "APH",
            "ADI",
            "ISRG",
            "REGN",
            "VRTX",
            "ADBE",
            "INTC",
            "QCOM",
            "AMAT",
            "MU",
            "LRCX",
        ]
        panels["sandbox_strategy_trendedmom"] = _synthetic_prices(members, "2022-01-03", 750, seed=8)

        # reversal5: long OHLCV panel. Uptrend (close above a rising 200d
        # SMA) plus an engineered 5-day dip ending on a Friday, so the
        # bottom-decile reversal signal fires at least once.
        rev_tickers = [
            "AAPL",
            "MSFT",
            "JPM",
            "JNJ",
            "XOM",
            "UNH",
            "HD",
            "PG",
            "V",
            "CVX",
            "BAC",
            "WMT",
            "COST",
            "MRK",
            "ABT",
            "DHR",
            "TXN",
            "NEE",
            "HON",
            "IBM",
        ]
        rev_idx = pd.bdate_range("2023-01-03", periods=300)
        rng = np.random.default_rng(9)
        closes = {}
        for t in rev_tickers:
            shocks = rng.normal(0.0006, 0.012, len(rev_idx))
            closes[t] = 100.0 * np.cumprod(1.0 + shocks)
        closes = pd.DataFrame(closes, index=rev_idx)
        fridays = rev_idx[rev_idx.weekday == 4]
        dip_end = fridays[fridays > rev_idx[220]][0]
        dip_loc = int(rev_idx.get_loc(dip_end))
        for j in range(5):
            closes.iloc[dip_loc - 4 + j] *= 0.99 ** (j + 1)
        mdy = pd.Series(
            400.0 * np.cumprod(1.0 + rng.normal(0.0004, 0.008, len(rev_idx))),
            index=rev_idx,
            name="MDY",
        )
        rows = []
        for t in rev_tickers:
            c = closes[t]
            o = c.shift(1).fillna(c.iloc[0])
            rows.append(
                pd.DataFrame(
                    {
                        "date": rev_idx,
                        "ticker": t,
                        "open": o.to_numpy(),
                        "high": np.maximum(o, c).to_numpy() * 1.002,
                        "low": np.minimum(o, c).to_numpy() * 0.998,
                        "close": c.to_numpy(),
                        "volume": 2_000_000.0,
                    }
                )
            )
        rows.append(
            pd.DataFrame(
                {
                    "date": rev_idx,
                    "ticker": "MDY",
                    "open": mdy.to_numpy(),
                    "high": mdy.to_numpy() * 1.002,
                    "low": mdy.to_numpy() * 0.998,
                    "close": mdy.to_numpy(),
                    "volume": 5_000_000.0,
                }
            )
        )
        panels["sandbox_strategy_reversal5"] = pd.concat(rows, ignore_index=True)

        for name, panel in panels.items():
            mod = _load(name)
            cls = _algo_class(mod)
            reg = getattr(mod, EXPECTED_REGISTRY[name])
            assert panel is not None, name
            for mode in reg:
                algo = cls.from_registry(mode)
                result = algo.run(panel)
                assert isinstance(result, AlgoResult), f"{name}.{mode}: run() did not return AlgoResult"
                assert hasattr(result, "B") and hasattr(result, "X"), f"{name}.{mode}: no .B/.X"
                assert result.B.shape[0] == result.X.shape[0], f"{name}.{mode}: B/X length mismatch"
                assert len(result.B.columns) > 0, f"{name}.{mode}: empty B"
                assert result.B.notna().any().any(), f"{name}.{mode}: B all-NaN"
                rebuilt = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1, min_count=1).dropna()
                gross = runner_simple_returns(result).dropna()
                assert len(rebuilt) > 0 and len(gross) > 0, f"{name}.{mode}: empty returns"
                common = rebuilt.index.intersection(gross.index)
                assert len(common) > 0, f"{name}.{mode}: no common returns"
                assert np.max(np.abs(rebuilt.reindex(common) - gross.reindex(common))) <= 1e-12, (
                    f"{name}.{mode}: rebuilt != runner returns"
                )
        # reversal5: a separately passed MDY series merges as MDY rows.
        rev = _load("sandbox_strategy_reversal5")
        no_mdy = panels["sandbox_strategy_reversal5"]
        no_mdy = no_mdy[no_mdy["ticker"] != "MDY"]
        merged = rev.Reversal5.from_registry("sp500_pit_ledger").run(no_mdy, mdy)
        assert isinstance(merged, AlgoResult), "reversal5 merge path did not return AlgoResult"
        assert len(merged.B.columns) > 0, "reversal5 merge path empty B"
    finally:
        litscan_common.tbill_daily = orig_tbill
        for mod_name in ("sandbox_strategy_eqcurve", "sandbox_strategy_distresstaa"):
            if mod_name in sys.modules:
                sys.modules[mod_name].tbill_daily = orig_tbill


def test_root_asymstickynco_promoted_litscan_engine_stays_sandbox():
    # Nov 10, 2026 (PR #80): the paper-code engine is promoted to root;
    # the litscan engine (strategy_asymnco.py) stays sandbox-only.
    assert os.path.exists(os.path.join(ROOT, "strategy_asymstickynco.py"))
    assert not os.path.exists(os.path.join(ROOT, "strategy_asymnco.py"))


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
    import strategy_adaptlevvol as mod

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
    import strategy_corraccel as mod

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
    import strategy_fomccycle as mod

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
        test_run_returns_algo_result_with_bx,
        test_root_asymstickynco_promoted_litscan_engine_stays_sandbox,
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
