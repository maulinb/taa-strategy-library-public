#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Original research — Choi & Kim (2024) tutor-student applied to Keller's strategies (Oct 2026)
  - URL: n/a
  - Status: original research
  - What we implemented: Tutor-student RL applied to Keller strategy family (15 modes).
  - Our deviations: n/a - original research (application of published method)
  - Validation: Standalone trial Nov 18 2026 (#22 fix; 33-ticker yfinance
    panel 1990-01-02 -> 2026-11-18, OMP_NUM_THREADS=1): faa valid
    pair-months 152 -> 219, first prediction 2015-12-31 -> 2013-08-30;
    laa 176 -> 251, first prediction 2013-01-31 -> 2010-12-31.
    faa_student_bc 4.90%/0.59/-23.69% -> 5.09%/0.69/-13.57%;
    faa_student_rl 4.77%/0.60/-20.08% -> 4.01%/0.63/-11.86%;
    laa_student_bc 9.70%/0.98/-19.61% -> 9.74%/0.99/-19.57%;
    laa_student_rl 8.82%/0.96/-20.25% -> 9.05%/0.95/-22.13%.
    haa/paa/vaa BC bit-identical (controls). Runner trial still open:
    file is quarantined (research/sandbox), runner only globs root.

Tutor-student dynamic portfolio selection applied to Keller's other
algorithms (HAA, PAA, VAA, LAA, FAA).

Extension of strategy_tutor_student.py (Choi & Kim 2024, "Outperforming the
tutor", Knowl.-Based Syst. 294, 111739). The pipeline there used BAA/DAA
tutors; the paper itself only implements BAA tutors (DAA was our extension).
Here we apply the IDENTICAL pipeline -- causal momentum features, behavioral-
cloning MLP, Sharpe-gradient RL polish, walk-forward annual refits -- to
Keller's HAA, PAA, VAA, LAA and FAA as tutors.

The pipeline building blocks (features, StudentNet, train_bc, rl_finetune,
daily engine, hyperparams) are IMPORTED from strategy_tutor_student, not
copied, so the two files cannot drift apart.

Tutor adapters (existing implementations reused untouched):
  haa: strategy_haa3.HybridAssetAllocation.from_registry("haa_standard")
       -> _compute_monthly_weights_haa (trading-day month-ends)
  paa: strategy_paa2.PAABreadth.from_registry("paa")  [paper-spec breadth]
       -> _compute_monthly_weights -> (weights, cp_pct) (trading-day MEs)
  vaa: strategy_vaa8.VigilantAssetAllocation.from_registry("vaa_g12")
       -> _compute_monthly_weights (trading-day month-ends)
  laa: strategy_laa2.LethargicAssetAllocation(risky=["QQQ","IWD","GLD"],
       safe="SHY") -> _compute_weights(px, "classic_laa", ue_rate=None)
       -> (prices_m, B_m) (trading-day month-ends; ue_rate=None => no FRED
       dependency, defensive = SPY/VFINX < 10m SMA only)
  faa: strategy_faa2.FlexibleAssetAllocation()
       -> compute_monthly_weights (trading-day month-ends)

CITATIONS
- Choi & Kim (2024), Knowl.-Based Syst. 294, 111739.
- Keller & Keuning: HAA (2023), PAA (2016), VAA (2017), LAA, FAA (2012).

ASSUMPTIONS / DEVIATIONS (flagged):
- K1: Same walk-forward discipline as strategy_tutor_student (A1 there):
  retrain every 12m on expanding window, train only on months < T to predict
  T..T+11. Strictly no lookahead.
- K2: Tutor choice is ours, not the paper's. The paper never uses
  HAA/PAA/VAA/LAA/FAA as tutors. These modes test whether the
  tutor->student transfer generalizes beyond BAA.
- K3: PAA tutor is PAABreadth ("paa", paper-spec breadth rule), not the
  older ProtectiveAssetAllocation class in the same file.
- K4: LAA uses ue_rate=None (no FRED download); the unemployment-regime
  leg is disabled, defensive = price < 10m SMA only. Labeled, not hidden.
- K5: HAA tutor is haa_standard (ETF G8/T4). VAA tutor is vaa_g12.
- K6: Same window caveat as the base file: ETF/mutual-fund inception dates
  bound the start (e.g. VAA's USERX/VIGRX, HAA's VWO/DBC).
- K7: No transaction costs (same as base file / paper).

ALGORITHM INTUITION:
  Same Choi & Kim tutor-student pipeline as strategy_tutor_student.py, but the tutors are Keller's HAA, PAA, VAA, LAA and FAA (15 modes) instead of BAA/DAA. Tests whether the tutor→student transfer generalizes beyond the paper's BAA tutors. Standalone validation still open.

WHEN IT WORKS:
  Unknown — validation open. The base file's negative result (students underperform tutors 27-41% Sharpe) is the prior.

WHEN IT DOESN'T:
  Same failure modes as the base file: regime shifts, RL polish hurting vs behavior cloning. Given the base result, expect students to trail their Keller tutors.

PAPER-UNIQUE ITEMS:
  No documented deviations — implemented per source spec. Replication status: unmapped.

DRAWDOWN ANATOMY:
  N/A — infrastructure/analysis tooling, not an investable strategy.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific:
      data/faa2_paper_replication.csv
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

import numpy as np
import pandas as pd
import yfinance as yf

from algo import Algo, relabel_to_trading_days

# ---- identical pipeline, imported not copied ----
from strategy_tutor_student import (
    MIN_TRAIN_MONTHS,
    REFIT_MONTHS,
    TutorStudent,  # for _daily_engine
    compute_features,
    flatten_features,
    rl_finetune,
    train_bc,
)

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [
        "BIL",
        "BND",
        "DBC",
        "EEM",
        "EWJ",
        "GLD",
        "HYG",
        "IEF",
        "IWD",
        "IWM",
        "LQD",
        "NAESX",
        "PCRIX",
        "QQQ",
        "SHY",
        "SPY",
        "TIP",
        "TLT",
        "USERX",
        "VBMFX",
        "VEA",
        "VEIEX",
        "VFINX",
        "VFISX",
        "VFITX",
        "VGK",
        "VGSIX",
        "VGTSX",
        "VIGRX",
        "VNQ",
        "VTI",
        "VUSTX",
        "VWO",
    ],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}


# ============================================================
# Tutor adapters
# ============================================================
def _get_keller_tutor(tutor_key: str):
    """Return (tutor_obj, kind) where kind selects the weight-extraction."""
    if tutor_key == "haa":
        from strategy_haa3 import HybridAssetAllocation

        return HybridAssetAllocation.from_registry("haa_standard"), "haa"
    if tutor_key == "paa":
        from strategy_paa2 import PAABreadth

        return PAABreadth.from_registry("paa"), "paa"
    if tutor_key == "vaa":
        from strategy_vaa8 import VigilantAssetAllocation

        return VigilantAssetAllocation.from_registry("vaa_g12"), "vaa"
    if tutor_key == "laa":
        from strategy_laa2 import LethargicAssetAllocation

        return LethargicAssetAllocation(risky_assets=["QQQ", "IWD", "GLD"], safe_asset="SHY"), "laa"
    if tutor_key == "faa":
        from strategy_faa2 import FlexibleAssetAllocation

        return FlexibleAssetAllocation(), "faa"
    raise ValueError(f"unknown keller tutor {tutor_key}")


def _keller_panel_universe(tutor_key: str):
    """Per-mode panel tickers for the runner's PANEL_UNIVERSE (#22).

    Derived from the tutor object itself (single source of truth), not
    literals — mirrors the need_tickers computed in
    keller_tutor_monthly_weights. The base TutorStudent got this in
    FX-TUTOR-01; the Keller file never did, so the runner trimmed every
    mode's panel to the common-valid period of the 33-ticker
    required_tickers() union instead of the mode's own tutor tickers.
    """
    tutor, kind = _get_keller_tutor(tutor_key)
    if kind in ("haa", "paa", "vaa"):
        return set(tutor.full_universe)
    if kind == "laa":
        # _compute_weights' permanent-core sleeve needs IEF, and the
        # defensive signal needs SPY/VFINX (laa2 internals; the adapter
        # already hardcodes the same risky/safe lists when constructing
        # the tutor, so this stays in sync with _get_keller_tutor).
        return set(tutor.risky_assets) | {tutor.safe_asset, "SPY", "VFINX", "IEF"}
    if kind == "faa":
        return set(tutor.risky_assets) | {tutor.safe_asset}
    raise ValueError(kind)


def keller_tutor_monthly_weights(tutor_key: str, prices_daily: pd.DataFrame):
    """
    Returns (B_monthly, universe, me_convention, need_tickers).
    B_monthly: DataFrame of tutor target weights indexed by the tutor's own
    month-end dates. me_convention is "trading" for every Keller tutor:
    faa2/laa2 emit last-trading-day labels (month_end "last"), same as
    haa/paa/vaa. (#22: laa/faa used to be labeled "calendar" here, which
    made walk_forward_keller build student features on resample("ME")
    calendar labels; the Xf ∩ B_tutor intersection then silently dropped
    ~30% of months and delayed faa/laa first predictions 2013-08 -> 2015-11.
    Same bug class as base-file A10/#98.)
    """
    tutor, kind = _get_keller_tutor(tutor_key)

    if kind == "haa":
        need = list(tutor.full_universe)
        B = tutor._compute_monthly_weights_haa(prices_daily[need])
        universe = list(tutor.investable)
        return B[universe], universe, "trading", need

    if kind == "paa":
        need = list(tutor.full_universe)
        W, _cp = tutor._compute_monthly_weights(prices_daily[need])
        universe = list(W.columns)
        return W[universe], universe, "trading", need

    if kind == "vaa":
        # _compute_monthly_weights aligns internally; pass wide frame
        W = tutor._compute_monthly_weights(prices_daily)
        universe = list(W.columns)
        need = sorted(set(universe) | set(tutor.offensive_assets) | set(tutor.defensive_assets))
        need = [t for t in need if t in prices_daily.columns]
        return W[universe], universe, "trading", need

    if kind == "laa":
        # _compute_weights returns (prices_m, B_m); trading-day month-ends
        # (laa2 _get_signals uses month_end "last").
        # Call _prepare_prices first -- same cleaning the tutor's own run()
        # applies (dedup, proxy fallbacks, trim/ffill).
        S_clean = tutor._prepare_prices(prices_daily)
        _pm, Bm = tutor._compute_weights(S_clean, "classic_laa", None)
        # Sorted (#35): Bm.columns comes from strategy_laa2's list(set(...))
        # -- hash order varies per process (PYTHONHASHSEED) -- which permuted
        # the student's feature order and changed trained weights run to run
        # (verified: Bm.columns differ across PYTHONHASHSEED 0/1/42).
        universe = sorted(Bm.columns)
        need = sorted(set(universe) | {"SPY", "VFINX"})
        need = [t for t in need if t in prices_daily.columns]
        return Bm[universe], universe, "trading", need

    if kind == "faa":
        # NB: compute_monthly_weights ranks over ALL passed columns, so pass
        # exactly the tutor's risky universe (not the wide frame).
        need = list(dict.fromkeys(list(tutor.risky_assets) + [tutor.safe_asset]))
        W = tutor.compute_monthly_weights(prices_daily[need])
        universe = list(W.columns)
        return W[universe], universe, "trading", need

    raise ValueError(kind)


TUTOR_KEYS = ["haa", "paa", "vaa", "laa", "faa"]

MODE_REGISTRY = {}
for _tk in TUTOR_KEYS:
    MODE_REGISTRY[f"{_tk}_tutor"] = {"tutor": _tk, "student": None}
    MODE_REGISTRY[f"{_tk}_student_bc"] = {"tutor": _tk, "student": "bc"}
    MODE_REGISTRY[f"{_tk}_student_rl"] = {"tutor": _tk, "student": "rl"}
del _tk


# ============================================================
# Walk-forward student engine (same discipline as base file)
# ============================================================
def walk_forward_keller(prices_daily: pd.DataFrame, tutor_key: str, do_rl: bool, log=print):
    B_tutor, universe, me, need = keller_tutor_monthly_weights(tutor_key, prices_daily)
    px = prices_daily[universe].sort_index()
    # Month-end alignment (#22): B_tutor carries last-trading-day labels for
    # every Keller tutor, so student features MUST be evaluated on the same
    # dates. The old calendar branch (resample "ME") labeled months by
    # calendar month-end; the Xf ∩ B_tutor intersection then silently
    # dropped every month whose calendar month-end fell on a weekend/holiday
    # (~30% of months: valid 219 -> 152), delaying faa/laa first predictions
    # 2013-08 -> 2015-11. Same bug class as base-file A10/#98. Always use
    # last-trading-day month-ends; `me` is retained for info only.
    # Track W: the groupby-tail(1) month-ends now come from the shared
    # algo.relabel_to_trading_days helper applied to the resampled
    # calendar index, verified identical on the live panel.
    valid_px = px[px.notna().any(axis=1)]
    me_idx = relabel_to_trading_days(valid_px.resample("ME").last().dropna(how="all").index, valid_px.index)
    prices_m = px.loc[me_idx]

    feats = compute_features(prices_m)
    Xf = flatten_features(feats, universe)
    Rnext = prices_m.pct_change(1).shift(-1)

    valid = Xf.dropna().index.intersection(B_tutor.index)
    valid = valid[valid.isin(Rnext.dropna(how="all").index)]
    valid = valid.sort_values()
    # drop months where tutor holds nothing (defensive NaN rows etc.)
    tutor_pos = B_tutor.loc[valid, universe].abs().sum(axis=1) > 1e-12
    valid = valid[tutor_pos.values]
    log(f"  [{tutor_key}] valid pair-months: {len(valid)} ({valid[0].date()} -> {valid[-1].date()})")

    n_assets = len(universe)
    B_stu = pd.DataFrame(np.nan, index=prices_m.index, columns=universe)

    X_all = Xf.loc[valid].values
    Y_all = B_tutor.loc[valid, universe].fillna(0.0).values
    Rn_all = Rnext.loc[valid, universe].values

    info = {"refits": 0, "frozen_frac": None, "rl_rewards": [], "universe": universe, "me": me}
    t = MIN_TRAIN_MONTHS
    n = len(valid)
    while t < n:
        T_idx = t
        pend = valid[T_idx : T_idx + REFIT_MONTHS]
        if len(pend) == 0:
            break
        X_tr, Y_tr, Rn_tr = X_all[:T_idx], Y_all[:T_idx], Rn_all[:T_idx]
        # guard: need finite features and non-degenerate targets
        if not np.isfinite(X_tr).all() or np.abs(Y_tr).sum() == 0:
            t += REFIT_MONTHS
            continue
        net = train_bc(X_tr, Y_tr, n_assets)
        if do_rl:
            if np.isfinite(Rn_tr).all() and (np.abs(Rn_tr).sum() > 0):
                net = rl_finetune(net, X_tr, Rn_tr)
                info["frozen_frac"] = net._frozen_frac
                info["rl_rewards"].append(net._rl_reward)
        mu, sd = net._feat_mu, net._feat_sd
        Xp = Xf.loc[pend].values
        # guard: skip prediction months with non-finite features
        good = np.isfinite(Xp).all(axis=1)
        if good.any():
            net.eval()
            import torch

            with torch.no_grad():
                Wp = net(torch.tensor((Xp[good] - mu) / sd, dtype=torch.float32)).numpy()
            B_stu.loc[pend[good], universe] = Wp
        info["refits"] += 1
        t += REFIT_MONTHS

    B_stu = B_stu.dropna(how="all")
    if len(B_stu) == 0:
        raise ValueError(f"[{tutor_key}] no student predictions produced")
    B_stu = B_stu.div(B_stu.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    info["pred_start"] = B_stu.index[0]
    info["pred_end"] = B_stu.index[-1]
    return B_stu, B_tutor, info


# ============================================================
# Algo class
# ============================================================
class KellerTutorStudent(Algo):
    """
    Tutor-student transfer over Keller's HAA/PAA/VAA/LAA/FAA.

    Modes (15): {haa,paa,vaa,laa,faa}_{tutor,student_bc,student_rl}
      *_tutor      - rule-based tutor (thin wrapper, implementation untouched)
      *_student_bc - behavioral-cloning student (walk-forward)
      *_student_rl - BC + Sharpe-objective RL polish (walk-forward)
    """

    PRICE_TYPE = "absolute"

    def __init__(self, mode="haa_student_bc", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown keller tutor-student mode: {mode}")
        self.mode = mode
        self.cfg = MODE_REGISTRY[mode]
        self._last_result = None
        self._info = {}
        # Per-mode panel (#22, FX-TUTOR-01 pattern): the runner trims the
        # panel to the common-valid period of PANEL_UNIVERSE. Without this,
        # the 33-ticker required_tickers() union lets one unrelated ticker's
        # late inception / NaN block truncate all 15 modes. Each mode gets
        # only its own tutor's need tickers.
        self.PANEL_UNIVERSE = set(_keller_panel_universe(self.cfg["tutor"]))

    @classmethod
    def from_registry(cls, mode="haa_student_bc", **kwargs):
        # Explicit MODE_REGISTRY reference: the runner greps from_registry
        # source for a registry name (see run_all_strategies.registry_for_class).
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown keller tutor-student mode: {mode}. Available: {list(MODE_REGISTRY.keys())}")
        return cls(mode=mode, **kwargs)

    def required_tickers(self):
        # Wide-but-safe: union of plausible tickers; run() trims to need.
        return sorted(
            {
                "SPY",
                "IWM",
                "VEA",
                "VWO",
                "VNQ",
                "DBC",
                "IEF",
                "TLT",
                "BIL",
                "TIP",
                "QQQ",
                "IWD",
                "GLD",
                "SHY",
                "VGK",
                "EWJ",
                "EEM",
                "HYG",
                "LQD",
                "VTI",
                "VBMFX",
                "VFINX",
                "NAESX",
                "VGTSX",
                "VEIEX",
                "VGSIX",
                "PCRIX",
                "USERX",
                "VUSTX",
                "VIGRX",
                "VFISX",
                "VFITX",
                "BND",
            }
        )

    def run(self, S, n_jobs=1, log_progress=True):
        tutor_key = self.cfg["tutor"]
        log = print if log_progress else (lambda *a, **k: None)

        if self.cfg["student"] is None:
            # Thin tutor wrapper: reuse existing implementation untouched.
            tutor, kind = _get_keller_tutor(tutor_key)
            if kind == "laa":
                res = tutor.run(S, mode="classic_laa", ue_rate=None)
            else:
                res = tutor.run(S)
            self._last_result = res
            return res

        do_rl = self.cfg["student"] == "rl"
        log(f"[keller-tutor-student] mode={self.mode} tutor={tutor_key} rl={do_rl}")
        B_stu, B_tutor, info = walk_forward_keller(S, tutor_key, do_rl, log=log)
        self._info = info
        log(f"  predictions {info['pred_start'].date()} -> {info['pred_end'].date()} ({info['refits']} refits)")
        res = TutorStudent._daily_engine(S, B_stu, info["pred_start"])
        self._last_result = res
        return res


# ============================================================
# Standalone test
# ============================================================
def _metrics(equity: pd.Series):
    eq = equity.dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1) if yrs > 0 else 0.0
    r = eq.pct_change().dropna()
    vol = float(r.std() * np.sqrt(252))
    sharpe = cagr / vol if vol > 0 else 0.0
    mdd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, mdd


def main():
    import time

    t0 = time.time()
    tickers = KellerTutorStudent("haa_tutor").required_tickers()
    print(f"downloading {len(tickers)} tickers...")
    px = yf.download(tickers, start="1990-01-01", auto_adjust=True, progress=False)["Close"].ffill()
    print(f"data: {px.index[0].date()} -> {px.index[-1].date()}")
    rows = []
    for mode in MODE_REGISTRY:
        print(f"\n=== {mode} ===")
        try:
            algo = KellerTutorStudent.from_registry(mode)
            res = algo.run(px, log_progress=False)
            eq = (1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()).cumprod()
            cagr, sharpe, mdd = _metrics(eq)
            print(
                f"{mode}: {eq.index[0].date()}->{eq.index[-1].date()} "
                f"CAGR {cagr:.2%} Sharpe {sharpe:.2f} MaxDD {mdd:.2%}"
            )
            rows.append((mode, eq.index[0].date(), eq.index[-1].date(), cagr, sharpe, mdd))
        except Exception as e:
            print(f"{mode}: FAILED {type(e).__name__}: {str(e)[:160]}")
            rows.append((mode, None, None, None, None, None))
    print("\n==== SUMMARY ====")
    for r in rows:
        print(r)
    print(f"\nTotal {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
