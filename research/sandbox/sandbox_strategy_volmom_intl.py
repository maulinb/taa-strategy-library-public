#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VOLATILITY-MANAGED AND DYNAMIC INTERNATIONAL MOMENTUM — Feng, Huang & Su (2026).

Strictly ex-ante volatility scaling of the Fama-French international momentum
factor (WML) for developed and emerging markets, plus a dynamic market-state
variant. The paper's headline: scaling WML by its own lagged variance roughly
doubles the Sharpe ratio in developed markets and cuts the maximum drawdown
from -43.61% to -10.74%; in emerging markets the managed rules also smooth the
path, but their advantage fades after 2010 (vol-managed Sharpe 1.290 vs static
1.356 post-2010).

SOURCE:
  - Paper: Feng, Huang & Su (2026), "Momentum crashes across developed and
    emerging markets" (title as published), Applied Economics,
    DOI 10.1080/00036846.2026.2749703. SSRN abstract_id=7612298.
    Upload: ~/workspace/user/files/ssrn-7612298.pdf (30 pages, 1,364,621
    bytes, verified complete 2026-10-24).
  - Replication status: VERIFIED against the authors' own replication
    package (github.com/XUAN-FENG9/Quant-Finance-and-Investment-Research,
    folder AE_Momentum_Crashes_across_Developed_and_Emerging_Markets,
    202604 Bloomberg database vintage). The four CSVs used here are the
    paper's own data files, NOT a fresh French-library pull (a fresh pull
    may revise slightly); see DATA below.
  - What was implemented: §3.6 volatility-managed rule (Eqs. 11-12) and
    §3.7 dynamic market-state rule (Eqs. 6, 13-15), exactly as specified,
    for both market groups, plus the static WML benchmark. No costs
    (factor-level gross experiment, as in the paper).
  - Deviations: NONE in the rules. (D1) Statistics use the paper's own
    convention (mean x 12, vol x sqrt(12), Sharpe = mean/vol); the library
    runner's compute_stats convention (CAGR by calendar years, Sharpe =
    CAGR/vol) would give slightly different Sharpe figures — equities are
    identical, only the annualisation differs. (D2) The dynamic rule's
    expanding OLS is plain OLS (the paper uses Newey-West 6-lag standard
    errors for INFERENCE only; point estimates — and hence fitted means
    and weights — are identical under OLS). (D3) Post-2010 window is
    months >= 2010-01, matching the paper's Panel C N=196.
  - Validation (2026-10-24, paper-vintage data, paper stats convention):
    see WHERE TO FIND RESULTS and the main() output below. Full-sample
    paper targets (Table 6 Panel A): Developed static 6.85%/12.85%/0.533/
    -43.61%, vol-managed 6.52%/7.54%/0.865/-10.74%, dynamic 10.03%/12.21%/
    0.821/-26.18%; Emerging static 10.24%/10.45%/0.980/-37.26%, vol-managed
    15.65%/12.14%/1.289/-15.45%, dynamic 11.31%/9.24%/1.224/-11.66%.
    Sample sizes must match exactly: Developed static N=426, vol-managed
    N=414, dynamic N=342; Emerging static N=436, vol-managed N=424,
    dynamic N=352 (dynamic loses exactly 84 observations to the burn-in).

ALGORITHM INTUITION:
  Momentum crashes are volatility events: when WML itself has been
  turbulent, the next month's WML is a worse bet per unit of risk, so
  scale the position DOWN by lagged variance (and up when calm), with
  the scale normalised by an EXPANDING average so the rule stays
  ex-ante (no full-sample calibration). The dynamic variant goes one
  step further: it forecasts next month's WML from the market state
  (bear market? how volatile is the market?) with an expanding-window
  regression, then sizes the bet by forecast/variance. The bet is that
  momentum's expected return is state-dependent and its variance is
  persistent — both observable before the month starts.

WHEN IT WORKS:
  Crash-prone regimes where momentum volatility clusters (2008-09,
  2020): vol-scaling mechanically cuts exposure before the worst
  months, which is where the entire drawdown improvement comes from
  (developed MaxDD -43.61% -> -10.74% is almost entirely pre-2008).
  High-volatility bear states where the dynamic forecast correctly
  flips the position short or to zero.

WHEN IT DOESN'T:
  Calm, trending momentum regimes: vol-scaling levers UP (up to 3x)
  into a factor whose edge is already thin, adding variance without
  adding mean — post-2010 emerging markets are the paper's own
  counterexample (managed Sharpe BELOW static). Post-2010 in general:
  the paper's abstract flags gains "considerably smaller" after 2010,
  and the dynamic rule's edge decays with the momentum premium itself.
  The 3x cap also means the rule cannot fully exploit very calm
  periods, by design.

PAPER-UNIQUE ITEMS:
  - WML = French international momentum factor (developed / emerging),
    NOT a US/ETF construction. The library's strategy_volmanaged.py and
    volmanaged_multifactor.py are US/ETF Moreira-Muir rules and are NOT
    this paper (dedup confirmed by reading their headers).
  - Lagged 12-month WML variance: sigma^2_{m,t-1} = variance of WML over
    months t-12..t-1 (sample variance, ddof=1).
  - Expanding normalisation c^vol_{m,t} = [ (1/N_t) sum_{s<=t}
    1/sigma^2_{m,s-1} ]^{-1}; weight w = min(3, c^vol/sigma^2).
    The normaliser INCLUDES the current month's signal because that
    signal uses only returns through t-1 — still strictly ex-ante.
  - Dynamic: expanding-window OLS of WML on Bear_{t-1} (24-month
    cumulative total market return < 0), 12-month market vol
    (std of monthly Mkt-RF over t-12..t-1), and their interaction;
    >= 60 complete observations; fitted mean mu_hat; raw exposure
    mu_hat/sigma^2; expanding scale c^dyn = [ (1/K_t) sum
    |mu_hat/sigma^2| ]^{-1}; final weight clipped to [-3, 3].
  - Burn-in: 24 (bear) + 60 (regression) = 84 months; first dynamic
    return after 84 months (developed N 426 -> 342, emerging 436 -> 352).
  - No target vol, no post-hoc rescaling to static vol, no per-market
    cap optimisation (cap 3 fixed for both groups, all subperiods).
  - No transaction costs (factor-level gross experiment).

DRAWDOWN ANATOMY (paper, Table 6 — observed in the source, not re-measured
on a different universe):
  - Developed static, worst episode: MaxDD -43.61% (pre-2008 period
    -43.05%), the momentum-crash signature: a long calm run-up in WML
    followed by a violent reversal when the market turns. Mechanism:
    unscaled WML carries full crash beta; vol-scaling cuts exposure
    exactly when lagged WML variance spikes, so the managed MaxDD is
    only -10.74% over the same history. [observed in paper]
  - Emerging static, worst episode: MaxDD -37.26% full-sample
    (-21.61% pre-2008, -14.52% post-2010). Managed rules cut this to
    -15.45% (vol) / -11.66% (dynamic) full-sample, but post-2010 the
    drawdown edge narrows (-12.91% / -11.23% vs -14.52%) as the premium
    itself thins. [observed in paper]
  Lesson: volatility scaling is crash insurance, not alpha — it
  removes the left tail; when there is no tail to remove (post-2010
  emerging), it can slightly hurt risk-adjusted return.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (NO row added — sandbox
    only until promotion is approved).
  - Strategy-specific: run `python3 research/sandbox/sandbox_strategy_volmom_intl.py`
    (paper-convention stats per mode + post-2010 decay check).
  - Spec: docs/specs/volmom_intl.md.
  - Literature: docs/literature/feng_huang_su_volmom_intl_2026/
    (paper PDF + source.md).
  - Data: research/sandbox/data/Developed_MOM_Factor.csv,
    Developed_5_Factors.csv, Emerging_MOM_Factor.csv,
    Emerging_5_Factors.csv (authors' replication package, 202604
    vintage; regenerable — see DATA below; NOT committed).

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
import sys
import urllib.request

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402

# ---------------------------------------------------------------- DATA
# Sandbox-local cache (NOT the root ensure_cache registry: this strategy
# is sandbox-only, so no root file is touched). If a CSV is missing, it
# is downloaded once from the authors' replication package with a printed
# notice; if the download fails, the strategy FAILS LOUDLY naming the
# manual step — it never silently degrades to a thinner panel.
DATA_DIR = os.path.join(_HERE, "data")
_RAW_BASE = (
    "https://raw.githubusercontent.com/XUAN-FENG9/"
    "Quant-Finance-and-Investment-Research/main/"
    "AE_Momentum_Crashes_across_Developed_and_Emerging_Markets/"
)
_FILES = {
    "dev_mom": "Developed_MOM_Factor.csv",
    "dev_5f": "Developed_5_Factors.csv",
    "emg_mom": "Emerging_MOM_Factor.csv",
    "emg_5f": "Emerging_5_Factors.csv",
}
_MANUAL_STEP = (
    "Manually clone "
    "https://github.com/XUAN-FENG9/Quant-Finance-and-Investment-Research "
    "and copy AE_Momentum_Crashes_across_Developed_and_Emerging_Markets/*.csv "
    "into research/sandbox/data/"
)


def _ensure_file(fname):
    path = os.path.join(DATA_DIR, fname)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path
    os.makedirs(DATA_DIR, exist_ok=True)
    print(f"[volmom_intl] cache miss: downloading {fname} ...", flush=True)
    try:
        urllib.request.urlretrieve(_RAW_BASE + fname, path)
    except Exception as exc:  # noqa: BLE001 — fail loudly, name the fix
        raise RuntimeError(f"[volmom_intl] FAILED to download {fname}: {exc}. {_MANUAL_STEP}") from exc
    if os.path.getsize(path) == 0:
        raise RuntimeError(f"[volmom_intl] downloaded {fname} is empty. {_MANUAL_STEP}")
    print(f"[volmom_intl] downloaded {fname}.", flush=True)
    return path


def _read_ff_csv(fname):
    """French-format CSV: preamble lines, then a 'Date,' header row; keep
    monthly YYYYMM rows only (French files append annual rows at the end,
    which the authors' own notebook drops with the same filter)."""
    path = _ensure_file(fname)
    lines = open(path, "r", encoding="utf-8-sig", errors="replace").read().splitlines()
    hr = [i for i, ln in enumerate(lines) if ln.strip().startswith("Date,")][0]
    df = pd.read_csv(path, skiprows=hr)
    dt = df["Date"].astype(str).str.strip()
    monthly = dt.str.fullmatch(r"\d{6}")
    df = df.loc[monthly].copy()
    df["Date"] = pd.to_datetime(dt.loc[monthly], format="%Y%m") + pd.offsets.MonthEnd(0)
    for col in df.columns:
        if col != "Date":
            df[col] = pd.to_numeric(df[col], errors="coerce").replace(-99.99, np.nan)
    return df.sort_values("Date").reset_index(drop=True)


def _load_market(mom_file, five_file):
    mom = _read_ff_csv(mom_file)[["Date", "WML"]].copy()
    ff = _read_ff_csv(five_file)
    df = pd.merge(ff, mom, on="Date", how="inner").sort_values("Date").reset_index(drop=True)
    for col in ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF", "WML"]:
        df[col] = df[col] / 100.0
    df["MKT_total"] = df["Mkt-RF"] + df["RF"]
    return df


def _add_state(df):
    """Lagged state variables, exactly as in the paper / authors' notebook.
    Bear_lag[t]: 24-month cumulative total market return through t-1 < 0.
    Mkt_vol_12_lag[t]: std of monthly Mkt-RF over t-12..t-1.
    WML_var_12_lag[t]: variance of WML over t-12..t-1 (ddof=1)."""
    x = df.copy()
    x["MKT_cum_24_lag"] = (1 + x["MKT_total"]).rolling(24).apply(np.prod, raw=True).shift(1) - 1
    x["Bear_lag"] = (x["MKT_cum_24_lag"] < 0).astype(float)
    x.loc[x["MKT_cum_24_lag"].isna(), "Bear_lag"] = np.nan
    x["Mkt_vol_12_lag"] = x["Mkt-RF"].rolling(12).std(ddof=1).shift(1)
    x["WML_vol_12_lag"] = x["WML"].rolling(12).std(ddof=1).shift(1)
    x["WML_var_12_lag"] = x["WML_vol_12_lag"] ** 2
    x["Bear_x_MktVol"] = x["Bear_lag"] * x["Mkt_vol_12_lag"]
    return x


# ------------------------------------------------------------- MODES
MODE_REGISTRY = {
    "dev_static": {
        "label": "Developed WML, static (unscaled)",
        "market": "dev",
        "rule": "static",
        "citation": "Feng, Huang & Su (2026), Table 6: 6.85%/12.85%/0.533/-43.61%.",
    },
    "dev_volmanaged": {
        "label": "Developed WML, volatility-managed (Eqs. 11-12)",
        "market": "dev",
        "rule": "volmanaged",
        "citation": "Feng, Huang & Su (2026), Table 6: 6.52%/7.54%/0.865/-10.74%.",
    },
    "dev_dynamic": {
        "label": "Developed WML, dynamic market-state (Eqs. 6, 13-15)",
        "market": "dev",
        "rule": "dynamic",
        "citation": "Feng, Huang & Su (2026), Table 6: 10.03%/12.21%/0.821/-26.18%.",
    },
    "emg_static": {
        "label": "Emerging WML, static (unscaled)",
        "market": "emg",
        "rule": "static",
        "citation": "Feng, Huang & Su (2026), Table 6: 10.24%/10.45%/0.980/-37.26%.",
    },
    "emg_volmanaged": {
        "label": "Emerging WML, volatility-managed (Eqs. 11-12)",
        "market": "emg",
        "rule": "volmanaged",
        "citation": "Feng, Huang & Su (2026), Table 6: 15.65%/12.14%/1.289/-15.45%.",
    },
    "emg_dynamic": {
        "label": "Emerging WML, dynamic market-state (Eqs. 6, 13-15)",
        "market": "emg",
        "rule": "dynamic",
        "citation": "Feng, Huang & Su (2026), Table 6: 11.31%/9.24%/1.224/-11.66%.",
    },
}

_MARKET_FILES = {
    "dev": ("Developed_MOM_Factor.csv", "Developed_5_Factors.csv"),
    "emg": ("Emerging_MOM_Factor.csv", "Emerging_5_Factors.csv"),
}

_PANELS = {}


def _panel(market):
    if market not in _PANELS:
        mom_f, five_f = _MARKET_FILES[market]
        _PANELS[market] = _add_state(_load_market(mom_f, five_f))
    return _PANELS[market]


def _paper_stats(rets):
    """Paper convention: mean x 12, vol x sqrt(12), Sharpe = mean/vol."""
    r = pd.Series(rets).dropna()
    mean_ann = r.mean() * 12
    vol_ann = r.std(ddof=1) * np.sqrt(12)
    sharpe = mean_ann / vol_ann if vol_ann > 0 else np.nan
    eq = (1 + r).cumprod()
    maxdd = (eq / eq.cummax() - 1).min()
    return {"n": int(len(r)), "mean_ann": mean_ann, "vol_ann": vol_ann, "sharpe": sharpe, "maxdd": maxdd, "equity": eq}


def compute_mode_returns(mode):
    """Monthly strategy returns for one MODE_REGISTRY mode (paper rules)."""
    cfg = MODE_REGISTRY[mode]
    x = _panel(cfg["market"])
    rule = cfg["rule"]
    if rule == "static":
        return x["WML"].copy()
    raw_vol = (1 / x["WML_var_12_lag"]).replace([np.inf, -np.inf], np.nan)
    if rule == "volmanaged":
        # Eq. 11: expanding mean of inverse variance, inverted; Eq. 12.
        c_vol = 1 / raw_vol.expanding(min_periods=1).mean()
        w = (c_vol * raw_vol).clip(upper=3.0)
        return (w * x["WML"]).copy()
    # Dynamic: expanding OLS on strictly-prior complete observations.
    xvars = ["Bear_lag", "Mkt_vol_12_lag", "Bear_x_MktVol"]
    pred = pd.Series(np.nan, index=x.index, dtype=float)
    for i in range(len(x)):
        train = x.iloc[:i][["WML"] + xvars].dropna()
        cur = x.loc[i, xvars]
        if len(train) >= 60 and cur.notna().all():
            X = np.column_stack([np.ones(len(train))] + [train[v].to_numpy() for v in xvars])
            beta, *_ = np.linalg.lstsq(X, train["WML"].to_numpy(), rcond=None)
            pred.iloc[i] = beta[0] + sum(beta[j + 1] * cur[v] for j, v in enumerate(xvars))
    raw_dyn = (pred / x["WML_var_12_lag"]).replace([np.inf, -np.inf], np.nan)
    c_dyn = 1 / raw_dyn.abs().expanding(min_periods=1).mean()
    w = (c_dyn * raw_dyn).clip(-3.0, 3.0)
    return (w * x["WML"]).copy()


class VolMomIntlAlgo(Algo):
    """Algo-subclass wrapper (sandbox-only; the runner never sees it).

    Factor-level timing rules carry leverage exposures (weights up to 3,
    or negative for the dynamic rule), not portfolio weights summing to
    1, so run() returns monthly strategy returns + equity directly
    rather than forcing them through AlgoResult's daily weight engine.
    """

    SELF_LOADING = True

    def __init__(self, mode="dev_volmanaged", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown volmom_intl mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return VolMomIntlAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        x = _panel(MODE_REGISTRY[self.mode]["market"])
        rets.index = x["Date"]
        rets = rets.dropna()
        equity = (1 + rets).cumprod()
        out = type("VolMomResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = equity
        return out


def run_mode(mode):
    """Standalone entry point used by main() and by reviewers."""
    return VolMomIntlAlgo.from_registry(mode).run()


def main():
    print("=" * 76)
    print("VOLATILITY-MANAGED / DYNAMIC INTERNATIONAL MOMENTUM — Feng, Huang & Su (2026)")
    print("Paper Table 6 Panel A targets (mean/vol/Sharpe/MaxDD, paper convention):")
    print("  Dev static 6.85/12.85/0.533/-43.61 | vol 6.52/7.54/0.865/-10.74 | dyn 10.03/12.21/0.821/-26.18")
    print("  Emg static 10.24/10.45/0.980/-37.26 | vol 15.65/12.14/1.289/-15.45 | dyn 11.31/9.24/1.224/-11.66")
    print("=" * 76)
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        st = _paper_stats(res.returns)
        post = res.returns[res.returns.index >= "2010-01-01"]
        st_post = _paper_stats(post)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  FULL  N={st['n']:4d}  mean {st['mean_ann'] * 100:6.2f}%  "
            f"vol {st['vol_ann'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
            f"MaxDD {st['maxdd'] * 100:6.2f}%"
        )
        print(
            f"  POST-2010 N={st_post['n']:4d}  mean {st_post['mean_ann'] * 100:6.2f}%  "
            f"vol {st_post['vol_ann'] * 100:5.2f}%  Sharpe {st_post['sharpe']:5.3f}  "
            f"MaxDD {st_post['maxdd'] * 100:6.2f}%"
        )
    print("\nDone. N must match paper exactly: dev 426/414/342, emg 436/424/352.")


if __name__ == "__main__":
    main()
