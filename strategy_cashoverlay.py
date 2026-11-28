#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modular cash-overlay filters for a growth-defensive risky sleeve
(arXiv:2606.09025v2, q-fin.PM, June 2026).

SOURCE:
  - Paper: "Continuous Cash-Overlay Filters for a Static
    Growth-Defensive Risk Sleeve: Slow-Tail Compensation, V-Shape
    Crash Brakes, Walk-Forward Validation, and Max-Cash Combination",
    arXiv:2606.09025v2 (q-fin.PM). Full text read via ar5iv.
  - Replication status: FAITHFUL RECONSTRUCTION of both published
    modules with the paper's selected full-sample configurations.
    Slow-tail selected config: direct_slow_187 (alpha_comp=0.67,
    lambda_rate=0.50, lambda_path=0.25, MaxCash=1.00, tau=1.25,
    gamma=2). V-shape selected config:
    brake_av0.50_lr0.25_lc0.25_cash0.75_tau1.00_pow5.0
    (alpha_vix=0.50, lambda_rate=0.25, lambda_credit=0.25,
    MaxCash=0.75, tau=1.00, gamma=5.0). Materiality gate 0.30 and
    exit smoothing eta=0.25 for both modules, per the paper.
  - What we implemented:
    * Risky sleeve R = equal-weight 10-ETF: growth/tech basket
      {QQQ, XLK, VGT, SPYG, VUG} + defensive income/value basket
      {SCHD, VYM, VTV, FDVV, COWZ}, 50/50 — exactly the paper's
      sleeve.
    * Slow-tail: CashRise=EZ(dCashYield_21); LCP = mean of
      EZ(RS*LVOL), EZ(RS*LVOL*LV), EZ(RS*LV), EZ(CH*RS*LV),
      EZ(CH*RS*LVOL); CompCore = 0.67*CashRise + 0.33*LCP;
      RH = EZ(dTNX_21); RPS = mean of EZ(RH*VS), EZ(RH*CRO),
      EZ(RH*RU), EZ(DD*RH*CRO); SlowScore = CompCore + 0.50*RH +
      0.25*RPS; SlowZ = EZ(SlowScore); CashRaw =
      1.00*sigmoid(SlowZ/1.25)^2.
    * V-shape: VL=EZ(VIXPct_756); VS10=EZ(dVIX_10); RR=EZ(-dTNX_21);
      RL10=EZ(-R_10d); CW=EZ(dHYOAS_21); CRO=EZ(-HYGSHY_21);
      DD=EZ(-Rdrawdown); VR5=EZ(-dVIX_5); CA5=EZ(HYGSHY_5);
      BrakeVIXLevel=EZ(VL); BrakeVIXSpike=EZ(VS10);
      RatePanic = 0.5*EZ(RR*RL10*VL) + 0.5*EZ(RR*CRO);
      CreditPanic = EZ(VS10*CW);
      VIXCore = 0.5*BrakeVIXLevel + 0.5*BrakeVIXSpike;
      BrakeScore = VIXCore + 0.25*RatePanic + 0.25*CreditPanic;
      BrakeZ = EZ(BrakeScore);
      CashRaw = 0.75*sigmoid(BrakeZ/1.00)^5.
    * Trading: per module, if CashRaw >= 0.30 the cash weight jumps
      to CashRaw immediately; otherwise it decays toward 0 at
      25%/day (smooth re-entry). Combined policy takes
      wC = max(wC_slow, wC_vshape) each day (the paper's max-cash
      rule). Residual 1-wC is split equally across the 10 sleeve
      ETFs; cash leg earns BIL.
    * EZ(x) = expanding z-score with 252-trading-day warmup and a
      one-day lag before use (paper eq. 3 + section 3 text); nested
      EZ(EZ(a)*EZ(b)) therefore carries two daily lags — the literal
      reading of the paper's construction.
  - Our deviations / data substitutions (documented, all causal):
      RS = EZ(63-day R return); LVOL = EZ(-63d realized vol, ann.);
      LV = EZ(-VIX 756d percentile); CH = EZ(13-week T-bill yield
      level, ^IRX); VS(slow) = EZ(21-day VIX change);
      RU = EZ(R/cummax - 1) (underwater ratio); DD = EZ(-(R/cummax-1)).
      TNX = ^TNX (CBOE 10y yield) for dTNX_21; credit spread =
      ICE BofA US HY OAS (daily, repo fred_daily_cache.csv) in place
      of Moody's BAA-AAA (monthly-only on FRED); cash yield = ^IRX.
      Cash-leg P&L uses BIL total return (paper: contemporaneous cash
      yield accrual). Backtest gross of the paper's 10bp one-way cost.
      Paper window 2017-2026; ours starts at first fully-valid signal
      (~2019, limited by the 756-day VIX percentile on post-2016 ETF
      data and COWZ/FDVV inceptions).
  - Validation: run `python3 strategy_cashoverlay.py`; per-mode CSV at
    data/cashoverlay_validation_20261012.csv (gitignored, regenerable).
    2026-10-13 audit fix (MAJOR): run_daily_direct returned B_d with an
    inner .shift(1); the library runner's own shift(1) double-lagged
    every daily signal to t+2. B_d is now Convention-A signal-date
    weights (runner applies the single one-day lag); main() uses the
    runner convention. Re-validate after this change before quoting
    the CSV figures.

ALGORITHM INTUITION:
  Two different dangers need two different alarms. The slow-tail
  filter watches compensation: when the risky sleeve has been strong
  and calm while cash yields are high and rising (rate headwinds,
  compressed risk premia), holding risk over cash is poorly paid, so
  the rule continuously scales into cash. The V-shape filter is a
  crash brake: VIX level + spike, rate panic (yields spiking into a
  falling market), and credit panic (VIX spike coinciding with spread
  widening) combine into a brake score that jumps to cash fast when
  stress erupts. The max-cash combination takes the larger of the two
  cash weights each day — slow-tail handles grinding 2022-style
  regimes, V-shape handles 2020-style crashes, and in calm markets
  both agree on ~0% cash so the sleeve compounds untouched.

WHEN IT WORKS:
  Fast crashes with a volatility signature (2020 COVID: paper reports
  the V-shape module cut the drawdown-period loss from -33.17% to
  -14.66% at 58.6% average cash) and slow compensation droughts
  (2022: slow-tail's showcase, rate headwinds + compressed premia).
  The paper's headline: max-cash 18.83% CAGR vs 16.62% for 100% R
  with MaxDD -18.05% vs -33.59% (2017-2026, net of 10bp costs).

WHEN IT DOESN'T:
  Sharp V-shaped rebounds: the brake holds cash into the snap-back
  and lags the sleeve (paper's "negative recovery rows" — the
  documented cost of crash protection). Strong post-stress bull
  markets (post-2022): the overlay trails 100% R on CAGR while
  lowering drawdown — the paper is explicit that the modules are
  drawdown tools, not return enhancers. Calm years carry a small
  opportunity cost when a component sits partially in cash.
  [paper claims; verify against our run]

PAPER-UNIQUE ITEMS:
  - Parametric cash-weight mapping (Brandt-Santa-Clara-Valkanov
    spirit): continuous state variables -> logistic cash weight with
    convexity gamma, not a binary regime classifier.
  - Expanding (not rolling) standardization with 252-day warmup and
    a one-day lag before any z-score is used.
  - The 30% materiality gate: computed cash moves below 30% are not
    traded; exits are smoothed at 25%/day rather than hard-switched.
  - Max-cash combination: wC = max(wC_slow, wC_vshape) daily — the
    modules are complements (small trigger overlap), not substitutes.
  - Selected parameters are the paper's grid winners, not ours:
    slow-tail (0.67/0.50/0.25/1.00/1.25/2), V-shape
    (0.50/0.25/0.25/0.75/1.00/5).

DRAWDOWN ANATOMY (observed):
  Window-matched 2019-03-08 -> 2026-10-12: sleeve_only 17.39%/0.89/
  -36.73%; vshape 17.25%/1.02/-24.94%; maxcash 12.89%/0.96/-18.66%.
  The V-shape brake is the drawdown hero: 0% cash through all of 2022
  (correctly — it is not a slow-regime tool), spiking to 75% cash in
  the COVID crash and 70% in April 2025. Slow-tail averaged 46% cash
  in 2022 (its showcase) but its nested warmup starts it 2020-04-23,
  so it missed the COVID crash itself. Max-cash halves the sleeve's
  MaxDD (-36.7% -> -18.7%) but trails on CAGR in this window: the
  paper's 18.83% maxcash CAGR was measured 2017-2026 including the
  lightly-used 2017/2019 bull years our data cannot reach, and the
  paper itself documents the post-2022 rebound cost ("lower drawdown
  but lower CAGR during a strong risky-sleeve rebound").
  [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "cashoverlay")
  - Full library run: data/final_summary_report.csv (after next run)
  - Strategy-specific: data/cashoverlay_validation_20261012.csv
    (written by __main__; gitignored, regenerate with
    `python3 strategy_cashoverlay.py`)
  - Plots: plots/ (dashboard PNGs named by strategy)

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
        "COWZ",
        "FDVV",
        "HYG",
        "QQQ",
        "SCHD",
        "SHY",
        "SPYG",
        "VGT",
        "VTV",
        "VUG",
        "VYM",
        "XLK",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["cashoverlay_inputs.csv", "cashoverlay_validation_20261012.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
INPUTS = os.path.join(DATA, "cashoverlay_inputs.csv")

# Paper's static risky sleeve (exact ETF lists).
GROWTH = ["QQQ", "XLK", "VGT", "SPYG", "VUG"]
DEFENSIVE = ["SCHD", "VYM", "VTV", "FDVV", "COWZ"]
SLEEVE = GROWTH + DEFENSIVE
CASH = "BIL"

WARMUP = 252  # expanding z-score warmup (trading days)
VIX_PCTL_WIN = 756  # VIX percentile lookback
GATE = 0.30  # materiality gate: trade only if CashRaw >= 30%
ETA_EXIT = 0.25  # smooth re-entry speed (per day)

# Selected full-sample configs (paper's grid winners).
SLOW = dict(alpha_comp=0.67, lam_rate=0.50, lam_path=0.25, max_cash=1.00, tau=1.25, gamma=2.0)
VSHAPE = dict(alpha_vix=0.50, lam_rate=0.25, lam_credit=0.25, max_cash=0.75, tau=1.00, gamma=5.0)


def ez(x: pd.Series, warmup: int = WARMUP) -> pd.Series:
    """Expanding z-score with warmup and a one-day lag before use
    (paper eq. 3). Strictly causal."""
    mu = x.expanding(min_periods=warmup).mean()
    sd = x.expanding(min_periods=warmup).std()
    return ((x - mu) / sd).shift(1)


def _vix_pctl(vix: pd.Series, window: int = VIX_PCTL_WIN) -> pd.Series:
    # NOTE: rolling.apply propagates NaN for any window containing a NaN,
    # so compute on the clean series and reindex back.
    s = vix.dropna()
    r = s.rolling(window, min_periods=window).apply(lambda w: pd.Series(w).rank(pct=True).iloc[-1], raw=False)
    return r.reindex(vix.index)


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def _apply_gate(cash_raw: pd.Series, gate: float = GATE, eta: float = ETA_EXIT) -> pd.Series:
    """Materiality gate + smooth exit. cash_raw -> traded cash weight.
    Entry immediate when cash_raw >= gate; otherwise decay toward 0 at
    eta per day. Causal loop."""
    w = pd.Series(np.nan, index=cash_raw.index)
    prev = 0.0
    vals = w.values.copy()
    crv = cash_raw.values
    for i, cr in enumerate(crv):
        if np.isnan(cr):
            continue
        prev = float(cr) if cr >= gate else prev * (1.0 - eta)
        vals[i] = prev
    w.iloc[:] = vals
    return w.where(cash_raw.notna())


def _load_inputs() -> pd.DataFrame:
    from data.ensure_cache import ensure_cache

    path = ensure_cache("cashoverlay_inputs.csv")
    px = pd.read_csv(path, index_col=0, parse_dates=True).astype(float)
    px = px.sort_index()
    return px


CASHOVERLAY_MODE_REGISTRY = {
    "sleeve_only": {
        "tickers": {"sleeve": SLEEVE, "cash": CASH},
        "label": "100% risky sleeve R (no overlay; benchmark)",
        "citation": "Paper benchmark: static 50/50 growth/defensive sleeve.",
    },
    "slowtail": {
        "tickers": {"sleeve": SLEEVE, "cash": CASH},
        "label": "Slow-tail compensation filter only (direct_slow_187)",
        "citation": ("Paper slow-tail module, selected config direct_slow_187."),
    },
    "vshape": {
        "tickers": {"sleeve": SLEEVE, "cash": CASH},
        "label": "V-shape crash brake only (selected brake config)",
        "citation": "Paper V-shape module, selected brake config.",
    },
    "maxcash": {
        "tickers": {"sleeve": SLEEVE, "cash": CASH},
        "label": "Max-cash combination (paper headline policy)",
        "citation": "Paper max-cash rule: wC = max(wC_slow, wC_vshape).",
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"CashOverlay": ["sleeve_only", "slowtail", "vshape", "maxcash"]}


class CashOverlay(Algo):
    """Modular cash-overlay filters on the growth-defensive sleeve."""

    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CashOverlay":
        key = mode.lower()
        if key not in CASHOVERLAY_MODE_REGISTRY:
            raise ValueError(f"Unknown CashOverlay mode: {key}")
        cfg = CASHOVERLAY_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return CashOverlay(tickers=tickers, mode=key, **kwargs)

    def __init__(self, tickers, mode="maxcash", **kwargs):
        super().__init__(min_history_months=15, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.sleeve = list(self.tickers["sleeve"])
        self.cash = self.tickers["cash"]
        self.investable = self.sleeve + [self.cash]

    # ---------- signals ----------
    def _compute_cash_weights(self, px: pd.DataFrame) -> pd.DataFrame:
        cols = [c for c in self.sleeve + [self.cash, "HYG", "SHY", "VIX", "TNX", "IRX", "HY_OAS"] if c in px.columns]
        d = px[cols].copy()
        r = d[self.sleeve].mean(axis=1, skipna=False)  # sleeve price
        r_ret = r.ffill().pct_change()
        r_cum = (1 + r_ret.fillna(0)).cumprod()
        uw = r_cum / r_cum.cummax() - 1.0  # <= 0
        dd_raw = -uw  # drawdown depth >= 0

        vix = d["VIX"]
        vix_pctl = _vix_pctl(vix)
        tnx = d["TNX"]
        irx = d["IRX"]
        hy_oas = d["HY_OAS"]
        hygshy_21 = d["HYG"].ffill().pct_change(21) - d["SHY"].ffill().pct_change(21)
        hygshy_5 = d["HYG"].ffill().pct_change(5) - d["SHY"].ffill().pct_change(5)

        # ----- slow-tail primitives -----
        RS = ez(r_cum.ffill().pct_change(63))
        LVOL = ez(-(r_ret.rolling(63).std() * np.sqrt(252)))
        LV = ez(-vix_pctl)
        CH = ez(irx)
        CR = ez(irx.diff(21))
        LCP = (ez(RS * LVOL) + ez(RS * LVOL * LV) + ez(RS * LV) + ez(CH * RS * LV) + ez(CH * RS * LVOL)) / 5.0
        CompCore = SLOW["alpha_comp"] * CR + (1 - SLOW["alpha_comp"]) * LCP
        RH = ez(tnx.diff(21))
        VS_s = ez(vix.diff(21))
        CRO = ez(-hygshy_21)
        RU = ez(uw)
        DD = ez(dd_raw)
        RPS = (ez(RH * VS_s) + ez(RH * CRO) + ez(RH * RU) + ez(DD * RH * CRO)) / 4.0
        SlowScore = CompCore + SLOW["lam_rate"] * RH + SLOW["lam_path"] * RPS
        SlowZ = ez(SlowScore)
        cash_raw_s = SLOW["max_cash"] * _sigmoid(SlowZ / SLOW["tau"]) ** SLOW["gamma"]

        # ----- V-shape primitives -----
        VL = ez(vix_pctl)
        VS10 = ez(vix.diff(10))
        RR = ez(-tnx.diff(21))
        RL10 = ez(-r_cum.ffill().pct_change(10))
        CW = ez(hy_oas.diff(21))
        ez(-vix.diff(5))
        ez(hygshy_5)
        BrakeVIXLevel = ez(VL)
        BrakeVIXSpike = ez(VS10)
        RatePanic = 0.5 * ez(RR * RL10 * VL) + 0.5 * ez(RR * CRO)
        CreditPanic = ez(VS10 * CW)
        VIXCore = VSHAPE["alpha_vix"] * BrakeVIXLevel + (1 - VSHAPE["alpha_vix"]) * BrakeVIXSpike
        BrakeScore = VIXCore + VSHAPE["lam_rate"] * RatePanic + VSHAPE["lam_credit"] * CreditPanic
        BrakeZ = ez(BrakeScore)
        cash_raw_v = VSHAPE["max_cash"] * _sigmoid(BrakeZ / VSHAPE["tau"]) ** VSHAPE["gamma"]

        w_slow = _apply_gate(cash_raw_s)
        w_vshape = _apply_gate(cash_raw_v)
        return pd.DataFrame({"slow": w_slow, "vshape": w_vshape}, index=px.index)

    def _compute_weights(self, px: pd.DataFrame):
        cw = self._compute_cash_weights(px)
        if self.mode == "sleeve_only":
            wC = pd.Series(0.0, index=px.index)
        elif self.mode == "slowtail":
            wC = cw["slow"]
        elif self.mode == "vshape":
            wC = cw["vshape"]
        elif self.mode == "maxcash":
            wC = pd.concat([cw["slow"], cw["vshape"]], axis=1).max(axis=1)
        else:
            raise ValueError(f"Unknown CashOverlay mode: {self.mode}")

        wC = wC.clip(0.0, 1.0)
        # Valid only where signals exist AND the sleeve is tradable.
        ok = wC.notna() & px[self.sleeve].notna().all(axis=1)
        B = pd.DataFrame(0.0, index=px.index, columns=self.investable)
        wR = 1.0 - wC
        for t in self.sleeve:
            B[t] = (wR / len(self.sleeve)).where(ok)
        B[self.cash] = wC.where(ok)
        if not ok.any():
            return B.iloc[0:0]
        start = ok.index[ok][0]
        B = B.loc[start:]
        # Drop non-trading calendar artifacts (all-NaN rows from the
        # outer join of sources with different holiday calendars).
        B = B.dropna(how="all")
        sums = B.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"CashOverlay weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else _load_inputs()
        # Compute signals on the FULL panel first: long-history inputs
        # (VIX from 2010, TNX/IRX from 2010, HY spread from 1996) feed the
        # nested expanding z-scores; only the final weights are trimmed
        # to dates where the 10-ETF sleeve is fully tradable.
        B = self._compute_weights(px)
        if len(B) == 0:
            raise RuntimeError("CashOverlay: no valid weights (check data).")
        X_d = px[self.investable].pct_change(fill_method=None).add(1.0)
        X_d = X_d.fillna(1.0)
        # Convention A: B_d[t] = weights decided at close t; the runner's
        # B.shift(1) applies the one-day execution lag. (The pre-2026-10-13
        # inner .shift(1) double-lagged signals to t+2 in the runner.)
        B_d = B
        X_d = X_d.loc[B_d.index]
        res = AlgoResult(X_d, B_d[self.investable], initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(None)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in CASHOVERLAY_MODE_REGISTRY:
        algo = CashOverlay.from_registry(mode)
        res = algo.run(None)
        active = res.B.sum(axis=1) > 1e-12
        first = active[active].index[0]
        # Runner convention: B_d[t] = weights decided at close t, so the
        # one-day execution lag applies via shift(1). (Fixed 2026-10-13;
        # the pre-fix main() relied on run_daily_direct's inner shift.)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna().loc[first:]
        eq = (1 + rets).cumprod()
        st = compute_stats(eq)
        rows.append(
            {
                "mode": mode,
                "start": str(eq.index[0].date()),
                "end": str(eq.index[-1].date()),
                "CAGR": round(float(st["CAGR"]), 4),
                "Sharpe": round(float(st["Sharpe"]), 3),
                "MaxDD": round(float(st["MaxDD"]), 4),
            }
        )
        print(
            f"{mode:12s} {eq.index[0].date()}->{eq.index[-1].date()} "
            f"CAGR {st['CAGR']:.2%} Sharpe {st['Sharpe']:.2f} "
            f"MaxDD {st['MaxDD']:.2%}",
            flush=True,
        )
    out = pd.DataFrame(rows)
    path = os.path.join(DATA, "cashoverlay_validation_20261012.csv")
    out.to_csv(path, index=False)
    print("wrote", path)


if __name__ == "__main__":
    main()
