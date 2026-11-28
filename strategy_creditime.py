#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Credit-spread equity timing -- ORIGINAL SYNTHESIS (not a paper replication)
==========================================================================

Each month-end, compute a credit-stress signal from liquid credit ETFs
(HYG high yield, LQD investment grade). When credit deteriorates, rotate
from SPY to a defensive Treasury holding; when credit is healthy, hold
SPY.

MODES
-----
  credit_hyg_lqd_3m   Relative signal: trailing 3-month return of the
                      HYG/LQD price ratio < 0 -> defensive.
  credit_hyg_ma10m    Absolute signal: HYG month-end close below its
                      10-month simple moving average -> defensive.
  credit_combined     Either trigger -> defensive.

All three modes hold SPY when the signal is healthy and the
per-mode defensive holding (role "defensive", default IEF) when the
signal is stressed.

TIMING (repo convention)
------------------------
Monthly signals are computed from prices through the month-end close t
and earn returns from t+1. run_daily_direct() returns signal-date daily
weights in B (X = daily price relatives for the investable assets only);
the repo runner's B.shift(1) turns them into holdings. Standalone equity
must likewise shift B by 1 first. Trades execute on the next trading
day's open price (standard repo convention).

SOURCE:
  - Paper/site: NONE. This is an ORIGINAL SYNTHESIS authored for this
    library (Oct 2026); it replicates no published strategy. Credit
    markets leading equities in stress is long-standing practitioner
    lore (e.g. credit-spread widening as a recession indicator), but no
    single paper prescribes "HYG/LQD 3m ratio momentum" or "HYG 10m MA"
    as an equity-timing gate.
  - Replication status: not applicable (original research). There are no
    published figures to validate against; validation here means
    end-to-end tests (no lookahead, weights sum to 1, no NaN emissions
    in warmup) plus comparison against SPY buy-and-hold on the same
    sample.
  - What we implemented: month-end binary timing, SPY <-> IEF,
    driven by the two credit signals above; combined mode = OR of both.
    Monthly month-end signals, next-trading-day open execution.
  - Validation: run __main__ for per-mode CAGR/Sharpe/MaxDD and
    2008/2020 calendar-year returns vs SPY.
  - _ext modes (Nov 25, 2026; low-drawdown audit §3): credit_combined_ext,
    credit_hyg_lqd_3m_ext — same rules; HYG leg chain-linked from VWEHX
    (Vanguard High-Yield Corporate, 1980-01-02) at HYG's first valid date
    2007-04-11 (PROXY, different index: VWEHX is an actively managed
    high-yield corporate fund vs HYG's iBoxx HY index — never called a
    splice). Measured overlap cost VWEHX vs HYG +0.64pp/yr
    (2007-04-11→2026-11-23). Unused BIL dropped from the panel (never
    held). Earliest start 2002-10-31 (LQD/IEF 2002-07-30 + 3m ratio).
    Trial (Nov 25, 2026): overlap window reproduces the original TO THE
    DIGIT for both modes (max|equity-ratio − 1| ≈ 1e-15; dCAGR −0.0000pp).
    The pre-build KNOWN DISCREPANCY (absolute trigger valid from the start
    in the _ext vs relative-only for the original's first ~6 months) did
    NOT materialize — the combined signal agrees in every month Aug
    2007–Jan 2008, so no correction is owed. Full windows 2002-10-31→
    2026-11-23: credit_combined_ext 9.33%/0.87/−26.79%/−23.75%;
    credit_hyg_lqd_3m_ext 9.11%/0.77/−28.28%/−25.54% (CAGR/Sharpe/
    MaxDD-d/MaxDD-m).

ALGORITHM INTUITION:
  Credit markets often crack before equities: when credit stress rises,
  the high-yield segment (HYG) underperforms investment grade (LQD)
  because default/liquidity risk reprices faster in junk bonds than in
  stocks. HYG/LQD is a liquid, daily, tradeable proxy for the credit
  spread itself. The bet: deteriorating credit momentum is an early
  warning of equity drawdowns, and parking in intermediate Treasuries
  (IEF, which rally on flight-to-quality) while credit is stressed
  avoids the worst equity legs. The 10-month MA on HYG is the absolute
  counterpart: a long downtrend in high-yield prices is itself stress,
  even if IG is falling too (e.g. 2022, when HYG and LQD both fell but
  only equities' defensive rotation mattered for timing).

WHEN IT WORKS:
  Credit-led drawdowns where HY deteriorates ahead of or alongside
  equities: 2008 (HYG collapsed Sep-Oct while the ratio had been
  deteriorating since mid-2007), 2020 (Feb-Mar HY blowout). Works when
  stress is gradual enough that a month-end signal catches the rotation
  before the equity leg bottoms.

WHEN IT DOESN'T:
  Flash crashes with no credit preamble (e.g. Aug 2011 US-downgrade
  shock, Mar 2020's fastest leg was simultaneous). False positives
  when credit lags equities or when HY underperforms for technical
  reasons (supply gluts, ETF flows) without equity damage. Whipsaw in
  V-shaped recoveries: credit turns healthy at the trough, but the
  month-end signal may stay defensive through the first rebound month.
  2022: HYG stayed weak for months while SPY's decline was rate-driven;
  defensive IEF also fell (duration), so the "defensive" leg was not
  defensive — the strategy rotated from one losing asset to another.

PAPER-UNIQUE ITEMS:
  Not a paper strategy. Spec choices made here (documented as such):
  - Relative signal: HYG/LQD *price ratio* trailing 3-month return < 0
    (equivalent to HYG 3m return < LQD 3m return).
  - Absolute signal: HYG month-end close < 10-month SMA of HYG month-end
    closes (Faber's 10-month rule applied to HYG instead of SPY).
  - Combined = OR (either trigger -> defensive).
  - Defensive asset is the per-mode "defensive" role, default IEF
    (intermediate Treasuries; flight-to-quality beneficiary).
  - Binary 100%/100% rotation, no partial allocation, no re-entry
    confirmation window.

DRAWDOWN ANATOMY (expected behavior, to be confirmed by __main__ run):
  - 2008 GFC: credit stress began mid-2007 (HY underperformed IG from
    Aug 2007); the relative signal should have rotated defensive well
    before Sep-Oct 2008. Expected: shallow or avoided drawdown vs SPY's
    -55%. [expected from logic; check run output]
  - 2020 COVID: credit blew out in late Feb; a month-end signal at
    Feb 28 should catch most of the March drawdown, then re-enter on
    the Fed-intervention rebound. Expected: avoided most of -34%.
    [expected from logic; check run output]
  - 2022 rate shock: both HYG and LQD fell; HYG 10m MA signal stayed
    defensive while IEF also drew down ~-18%. Expected: strategy still
    loses, just in Treasuries instead of equities — a regime where the
    premise fails. [expected from logic; check run output]

  Sahm-gated variants (#78, added 2026-10-15 per Maulin's decision): every
  registry mode has a "<mode>_sahm" twin that is identical except the
  defensive trigger is gated by the Sahm Rule recession indicator
  (data/sahm_gate.py; Sahm >= 0.5 on monthly UNRATE with one-month release
  lag). The strategy goes defensive only when its own defensive signal fires
  AND the Sahm Rule signals a recession; otherwise it stays risk-on.
  Research (research/beargate_reentry/, Oct 2026): +0.7pp to +3.7pp CAGR
  across the 10 defensive algos, ~80% fewer false defensive months, at the
  cost of halved crisis hit rate. Existing modes are untouched.

WHERE TO FIND RESULTS:
  - This file: strategy_creditime.py; run `python3 strategy_creditime.py`
    for per-mode CAGR/Sharpe/MaxDD and 2008/2020 returns.
  - Full library run: data/final_summary_report.csv (via
    run_all_strategies.py, auto-discovers MODE_REGISTRY).

MAINTENANCE NOTE FOR AI AGENTS:
  This file uses the standard 7-section docstring format. Modifying logic/
  thresholds/universe/rebalance/data MUST update the matching sections.
  Stale docs are worse than no docs. If any section is wrong, mark it
  "needs review" rather than leaving it incorrect.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402
from taa_common.ext_splice import scope_like_runner, splice_and_scope  # noqa: E402

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "HYG", "IEF", "LQD", "SPY", "VWEHX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

CITATIONS = {
    # Instrument facts only (no strategy replication).
    "ETF_facts": (
        "LQD (iShares iBoxx $ Investment Grade Corporate Bond ETF) "
        "incepted July 2002; HYG (iShares iBoxx $ High Yield Corporate "
        "Bond ETF) incepted April 2007; IEF (iShares 7-10 Year Treasury "
        "Bond ETF) incepted July 2002; SPY (SPDR S&P 500 ETF Trust) "
        "incepted 1993. HYG inception is the binding warmup constraint: "
        "the first 10-month MA on HYG completes around Feb 2008."
    ),
}

ASSUMPTIONS = [
    "A1 (signal calendars): month-end signals computed from month-end "
    "adjusted closes, held from the next trading day's open (repo "
    "convention via B.shift(1)).",
    "A2 (relative trigger): stress iff trailing 3-month return of the "
    "HYG/LQD price ratio is negative (i.e. HYG underperforms LQD over "
    "the trailing 3 months). Threshold 0 is our spec.",
    "A3 (absolute trigger): stress iff HYG month-end close < 10-month "
    "simple moving average of HYG month-end closes. 10-month window "
    "mirrors Faber's trend rule, applied to HYG. Our spec.",
    "A4 (combined): defensive if EITHER trigger fires (logical OR).",
    "A5 (missing data): no signal is emitted until all required history "
    "exists (HYG 10m MA -> ~10 month-ends after HYG inception). Warmup "
    "rows carry zero weights, never NaN.",
    "A6 (defensive asset): per-mode 'defensive' role, default IEF. Edit "
    "the registry tickers to change it (e.g. to BIL); logic reads roles "
    "only.",
]

# Credit-time universes. HYG/LQD are signal-only; SPY/IEF/BIL investable.
ALL_TICKERS = ["SPY", "HYG", "LQD", "IEF", "BIL"]
SIGNAL_TICKERS = ["HYG", "LQD"]
INVESTABLE = ["SPY", "IEF", "BIL"]

# Per-algorithm ticker roles. Algo logic reads these from
# self.config["tickers"], never from ticker literals.
_TICKERS = {
    "equity": "SPY",  # risk asset held when credit is healthy
    "hy": "HYG",  # high-yield credit (signal)
    "ig": "LQD",  # investment-grade credit (signal)
    "defensive": "IEF",  # defensive holding when credit stressed
    "cash": "BIL",  # unused by modes below; kept for registry shape
}

CREDITIME_MODE_REGISTRY = {
    "credit_hyg_lqd_3m": {
        "tickers": _TICKERS,
        "label": "Credit timing: HYG/LQD 3m ratio momentum (relative)",
        "signal": "hyg_lqd_3m",
        "citation": "Original synthesis — HYG/LQD 3m ratio trigger ours.",
    },
    "credit_hyg_ma10m": {
        "tickers": _TICKERS,
        "label": "Credit timing: HYG vs 10-month MA (absolute)",
        "signal": "hyg_ma10m",
        "citation": "Original synthesis — HYG 10m-MA trigger ours.",
    },
    "credit_combined": {
        "tickers": _TICKERS,
        "label": "Credit timing: either trigger -> defensive (OR)",
        "signal": "combined",
        "citation": "Original synthesis — OR combination ours.",
    },
}

MODE_PARAMS = {k: {"tickers": list(ALL_TICKERS)} for k in CREDITIME_MODE_REGISTRY}


# --- Sahm-gated variants (ticket #78; Maulin decision 2026-10-15) ---
# Each existing mode gets a "<mode>_sahm" twin that is IDENTICAL except the
# credit-stress defensive trigger is gated by the Sahm Rule recession
# indicator: the strategy goes defensive only when its credit signal fires
# AND the Sahm Rule signals a recession (research/beargate_reentry/, Oct
# 2026: +0.7pp to +3.7pp CAGR across the 10 defensive algos, ~80% fewer
# false defensive months). Existing modes are untouched.
for _k in list(CREDITIME_MODE_REGISTRY):
    if _k.endswith("_sahm"):
        continue
    _cfg = dict(CREDITIME_MODE_REGISTRY[_k])
    _cfg["sahm_gate"] = True
    _cfg["label"] = _cfg.get("label", _k) + " (Sahm-gated)"
    CREDITIME_MODE_REGISTRY[_k + "_sahm"] = _cfg
del _k, _cfg
MODE_PARAMS.update({k: {"tickers": list(ALL_TICKERS)} for k in CREDITIME_MODE_REGISTRY if k.endswith("_sahm")})


# --- Low-drawdown extensions (Nov 25, 2026; audit §3) ---
# credit_combined_ext / credit_hyg_lqd_3m_ext: same rules; the HYG leg is
# chain-linked from VWEHX at 2007-04-11 (PROXY, different index). The
# unused BIL column is dropped from the _ext panel (never held). Trial
# (Nov 25, 2026): overlap window reproduces the original TO THE DIGIT for
# BOTH modes — the predicted credit_combined MA-validity gap did not
# materialize (see docstring). Added after the Sahm loop on purpose:
# _ext modes get no auto-twins.
_CREDITIME_EXT_BASES = {
    "credit_combined_ext": "credit_combined",
    "credit_hyg_lqd_3m_ext": "credit_hyg_lqd_3m",
}
for _ext, _base in _CREDITIME_EXT_BASES.items():
    _cfg = dict(CREDITIME_MODE_REGISTRY[_base])
    _cfg["label"] = _cfg.get("label", _base) + " [extended: HYG<-VWEHX proxy]"
    _cfg["_ext_splice"] = {"HYG": "VWEHX"}
    _cfg["exclude_tickers"] = ["BIL"]
    CREDITIME_MODE_REGISTRY[_ext] = _cfg
    MODE_PARAMS[_ext] = {"tickers": [t for t in ALL_TICKERS if t != "BIL"]}
del _ext, _base, _cfg, _CREDITIME_EXT_BASES


class CreditTime(Algo):
    """Credit-spread equity timing, three modes. Original synthesis."""

    PRICE_TYPE = "absolute"

    def __init__(self, mode="credit_hyg_lqd_3m", config=None, **kwargs):
        super().__init__(min_history_months=10, **kwargs)
        if mode not in CREDITIME_MODE_REGISTRY:
            raise ValueError(f"Unknown credit-time mode: {mode}")
        cfg = CREDITIME_MODE_REGISTRY[mode]
        self.mode = mode
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.equity = tickers["equity"]
        self.hy = tickers["hy"]
        self.ig = tickers["ig"]
        self.defensive = tickers["defensive"]
        self.signal = cfg["signal"]
        # _ext chain-link map (None for originals) + panel exclusions.
        self._ext_splice_map = self.config.get("_ext_splice")
        _excl = set(self.config.get("exclude_tickers", []))
        self.tickers = [t for t in ALL_TICKERS if t not in _excl]
        self.full_universe = list(self.tickers)
        self.investable = [t for t in INVESTABLE if t not in _excl]
        self.non_investable_assets = list(SIGNAL_TICKERS)

    @classmethod
    def from_registry(cls, mode="credit_hyg_lqd_3m", **kwargs):
        if mode not in CREDITIME_MODE_REGISTRY:
            raise ValueError(f"Unknown credit-time mode: {mode}. Available: {list(CREDITIME_MODE_REGISTRY)}")
        cfg = CREDITIME_MODE_REGISTRY[mode].copy()
        return cls(mode=mode, config=cfg, **kwargs)

    def prepare_panel(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Panel contract (Nov 25, 2026): _ext modes chain-link the HYG leg
        from VWEHX, then restrict to the mode's tickers and trim to the
        common valid period (run() blanket-strips, so the panel must be
        column-scoped or the module trim re-binds the mode; run_daily_direct
        also raises if any of self.tickers is missing). Originals keep the
        runner's exact panel: rows trimmed on the mode's tickers list, all
        columns kept (no column scope)."""
        ext = getattr(self, "_ext_splice_map", None)
        if ext:
            return splice_and_scope(panel, ext, self.tickers)
        return scope_like_runner(panel, self.tickers, column_scope=False)

    # ----------------------------------------------------------
    # Monthly signal weights (signal-date, month-end index)
    # ----------------------------------------------------------
    def _monthly_weights(self, px: pd.DataFrame):
        prices_m = px[self.full_universe].groupby(px.index.to_period("M")).tail(1)
        hyg = prices_m[self.hy]
        lqd = prices_m[self.ig]

        # A2: relative stress = negative trailing 3m return of HYG/LQD.
        ratio = hyg / lqd
        rel_ret = ratio.pct_change(3)
        rel_valid = rel_ret.notna()
        # A3: absolute stress = HYG below its 10-month MA.
        ma10 = hyg.rolling(10).mean()
        abs_valid = hyg.notna() & ma10.notna()

        # NaN comparisons yield False, so guard with explicit validity
        # masks: no signal may be emitted before the inputs exist.
        if self.signal == "hyg_lqd_3m":
            valid, stress = rel_valid, rel_ret < 0.0
        elif self.signal == "hyg_ma10m":
            valid, stress = abs_valid, hyg < ma10
        elif self.signal == "combined":
            valid = rel_valid | abs_valid
            stress = (rel_ret < 0.0) | (hyg < ma10)
        else:  # pragma: no cover
            raise ValueError(f"Unknown signal: {self.signal}")

        B_m = pd.DataFrame(0.0, index=prices_m.index, columns=self.investable)

        # Sahm gate (#78): defensive only when the credit-stress signal
        # fires AND the Sahm Rule signals a recession.
        sahm_gate = bool(self.config.get("sahm_gate", False))
        sahm_trig = None
        if sahm_gate:
            from data.sahm_gate import sahm_trigger_at

            sahm_trig = sahm_trigger_at(prices_m.index)

        for date in prices_m.index:
            if not valid.loc[date]:
                continue  # A5: no signal until history exists
            is_stress = bool(stress.loc[date])
            if sahm_gate and is_stress:
                # #78: gate the defensive trigger on the Sahm Rule.
                is_stress = bool(sahm_trig.get(date, False))
            if is_stress:
                B_m.loc[date, self.defensive] = 1.0
            else:
                B_m.loc[date, self.equity] = 1.0
        return B_m, pd.DataFrame({"rel_valid": rel_valid, "abs_valid": abs_valid})

    # ----------------------------------------------------------
    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        missing = [t for t in self.tickers if t not in prices_daily.columns]
        if missing:
            raise ValueError(f"Missing required assets: {missing}")

        px = prices_daily[self.tickers].sort_index().ffill()
        B_m, signals = self._monthly_weights(px)

        active = B_m.sum(axis=1) > 1e-12
        if not active.any():
            raise ValueError("No valid monthly signals (history?)")
        first_sig = active.idxmax()

        # Daily signal frame: each day carries the most recent
        # month-end signal (decided at that month-end close).
        B = B_m.reindex(px.index, method="ffill").fillna(0.0)
        B = B.loc[first_sig:, self.investable]

        X = px.loc[B.index, self.investable].pct_change().add(1.0)
        X = X.fillna(1.0)

        if not (np.isfinite(X.values).all() and np.isfinite(B.values).all()):
            raise RuntimeError("Non-finite X or B produced.")
        sums = B.sum(axis=1)
        live = sums > 1e-12
        if live.any() and not np.allclose(sums[live].values, 1.0, atol=1e-10):
            raise RuntimeError("Daily weights do not sum to 1.0.")

        res = AlgoResult(X, B, initial_wealth=initial_wealth)
        res.mode = self.mode
        res.monthly_weights = B_m
        res.monthly_signals = signals
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # Repo runner pattern: algo.run(Close frame) delegates to
        # run_daily_direct; the runner applies B.shift(1).
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


MODE_REGISTRY = {k: CreditTime for k in CREDITIME_MODE_REGISTRY}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "CreditTime": [
        "credit_hyg_lqd_3m",
        "credit_hyg_ma10m",
        "credit_combined",
        "credit_hyg_lqd_3m_sahm",
        "credit_hyg_ma10m_sahm",
        "credit_combined_sahm",
        "credit_combined_ext",
        "credit_hyg_lqd_3m_ext",
    ],
}


from taa_common.metrics import stats_550c74a as _stats


def main():
    import yfinance as yf

    px = yf.download(ALL_TICKERS, start="2006-01-01", auto_adjust=True, progress=False)["Close"]
    if isinstance(px.columns, pd.MultiIndex):
        px.columns = px.columns.get_level_values(-1)
    px = px.ffill()

    spy_rets = None
    for mode in CREDITIME_MODE_REGISTRY:
        algo = CreditTime.from_registry(mode)
        res = algo.run_daily_direct(px)
        port = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        equity = (1 + port).cumprod()
        cagr, sharpe, maxdd = _stats(port)
        r2008 = (1 + port["2008"]).prod() - 1
        r2020 = (1 + port["2020"]).prod() - 1
        n_def = int((res.monthly_weights[algo.defensive] > 0).sum())
        print(
            f"{mode:18s} CAGR {cagr:6.2%}  Sharpe {sharpe:5.2f}  "
            f"MaxDD {maxdd:7.2%}  | 2008 {r2008:6.2%}  2020 {r2020:6.2%}  | "
            f"{equity.index[0].date()}->{equity.index[-1].date()}  "
            f"defensive months: {n_def}"
        )

        if spy_rets is None:
            spy_rets = px["SPY"].pct_change()
    spy_rets = spy_rets.reindex(port.index).fillna(0.0)
    sc, ss, sd = _stats(spy_rets)
    s2008 = (1 + spy_rets["2008"]).prod() - 1
    s2020 = (1 + spy_rets["2020"]).prod() - 1
    print(
        f"{'SPY buy-hold':18s} CAGR {sc:6.2%}  Sharpe {ss:5.2f}  "
        f"MaxDD {sd:7.2%}  | 2008 {s2008:6.2%}  2020 {s2020:6.2%}  "
        f"(aligned to strategy window)"
    )


if __name__ == "__main__":
    main()
