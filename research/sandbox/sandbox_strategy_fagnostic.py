#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GUO & WACHTER (2025/2026) FORECAST-AGNOSTIC PORTFOLIOS.

META-PORTFOLIO form: for each predictor, build the zero-cost market-
timing weight demean -> sign -> scale (target 5%/month vol, market
weight truncated at +/-3), then average the weights across the
predictors active that month. Market vs cash, monthly.

SOURCE:
  - Paper: Hongye Guo (HKU) & Jessica A. Wachter (Wharton / NBER),
    "Forecast-Agnostic Portfolios", Wharton School Research Paper;
    SSRN posted 26 Nov 2025, revised 26 Mar 2026; NBER conference
    version Apr 2026; presented WFA 2026 ("Information, Expectations,
    and Asset Prices"). PDF saved: docs/literature/
    guo_wachter_forecast_agnostic_2026.pdf (NBER conference version,
    conference.nber.org/conf_papers/f235138/f235138.pdf; the
    unimelb mirror 403'd to programmatic fetch 2026-10-22).
    Surfaced by the 2026-10-22 deep-hunt conference lane; dedup greps
    for wachter / forecast-agnostic across root, sandbox, paper map,
    specs: ZERO hits.
  - Exact rule (paper, read in full text by the lane): for predictor
    x and the market excess return --
      1. DEMEAN: xd_t = x_t - expanding-window mean of x (authors use
         data back to 1871; evaluation burn-in never < 20 years).
      2. SIGN: if the unsigned demeaned-predictor strategy's
         cumulative average excess return through month t-1 is
         negative, flip: w_raw = sgn(rbar_unsigned) * xd_t.
      3. SCALE: w_t = w_raw * 0.05 / sigma_bar, sigma_bar = expanding
         volatility of the unscaled portfolio -- i.e. target vol 5%
         PER MONTH; TRUNCATE the market weight at [-3, +3].
    A zero-ex-ante-beta variant adds back estimated beta units
    (not built here -- see PAPER-UNIQUE ITEMS).
  - Published validation (across the 46 predictors of Goyal et al.
    2024): average CAPM alpha of the individual FA portfolios
    16.1 bp/month, t = 4.57 (post-1926; similar from 1946); the META
    portfolio averaging all 46 earns alpha 36 bp/month, t = 2.87.
    FA alphas correlate only 0.2-0.3 with OOS R^2; post-publication
    alphas decay (McLean-Pontiff pattern). Validation is alpha-based,
    not a CAGR/MaxDD headline.
  - What we implemented (LABELED subset reconstruction):
      - SIX predictors of the paper's 46, the ones constructible from
        repo caches: tbl (FRED TB3MS), lty (GS10), tms (GS10 - TB3MS),
        dfy (BAA - AAA), infl (CPIAUCSL 12m log change), ep (1/CAPE
        from data/cape_monthly.csv -- cyclically-adjusted E/P, a
        cousin of Goyal's 12m ep, labeled).
      - Market: French Mkt-RF (CRSP value-weighted -- the same market
        concept as Goyal-Welch) + RF, monthly, from 1963-07 (the FF5
        cache start). The paper's panel runs post-1926/1946; ours is
        the post-1963 segment only (D1).
      - Burn-in: a predictor activates after 240 months of ITS OWN
        history (the paper's evaluation convention); the binding
        start constraint in our run is the market window (q/u track
        records need 1963+ market returns), so trading starts
        1966-07 with tbl/dfy/ep active, all six by 1973.
  - Deviations:
      D1 (window): post-1963 only (FF5 cache), vs paper post-1926.
      D2 (predictor subset): 6 of 46 (above). The paper's meta
         tolerates subsets by construction (it averages whatever is
         available), but our alpha will NOT be the paper's 36 bp/mo
         number unless the subset carries the signal -- that gap is
         the validation result, not a tuning target.
      D3 (ep): 1/CAPE instead of trailing-12m E/P.
      D4 (timing recursion): sign uses the unsigned track record
         through t-1 exactly as the lane's full-text read specifies;
         sigma_bar is the expanding stdev of the unscaled portfolio
         returns q_s = xd_{s-1} * r_mkt,s. Weight at t is applied to
         month t+1 (single shift, no look-ahead).
      D5 (infl stamping): CPI stamped at month t per the Goyal-Welch
         standard convention (real-time release lags not modeled --
         the same convention the paper's dataset uses).
      D6 (returns basis): excess-return basis; "cash" months earn 0
         excess. No costs (paper's alphas are gross).

ALGORITHM INTUITION:
  Classical market timing dies on two rocks: the predictor's sign is
  unstable across decades, and its scale is arbitrary. FA removes
  both judgment calls: demeaning centers the signal, the track-
  record sign makes the strategy orientation-free (a predictor that
  has been "wrong-signed" gets flipped, mechanically), and vol
  scaling puts every predictor on the same 5%/month risk budget so
  averaging them is meaningful. The bet is that forecast CONTENT
  survives even when forecast SIGN doesn't -- most Goyal-Welch
  predictors carry some timing information in some orientation, and
  a forecast-agnostic harvester collects it without ever having to
  decide which way a ratio "should" point.

WHEN IT WORKS:
  Decades where valuation/rate predictors genuinely time the market
  in EITHER orientation (e.g. rate predictors flipping sign across
  the inflation regime change), and as an ensemble: single-predictor
  FA books are noisy, the meta-average is the product.

WHEN IT DOESN'T:
  When predictors carry no signal in any orientation (post-publication
  decay is the paper's own finding -- alphas go insignificant after
  publication), the sign-flip chases noise: the track record through
  t-1 is a lagging indicator of orientation, so regime breaks in a
  predictor's sign are harvested backwards for months. The +/-3
  truncation also caps the harvest exactly when a predictor screams.

PAPER-UNIQUE ITEMS:
  - The sign step: NO other library timing build flips a signal's
    orientation by its own track record. Every Keller/GTT/valuation
    timer in the library hard-codes orientation ex ante.
  - The zero-ex-ante-beta variant (add back estimated beta units so
    the book is a pure timing overlay on a fully-invested market
    position) is NOT built -- only the zero-cost form is.
  - Validation target is an ALPHA (36 bp/mo, t = 2.87 for the meta),
    not CAGR/Sharpe -- the file reports alpha + t-stat alongside the
    usual trio so the comparison is apples-to-apples.

DRAWDOWN ANATOMY:
  (All OBSERVED in our run, monthly excess basis.)
  - Meta worst: -71.82% (peak 1974-08 -> trough 2010-09) -- not one
    crash but a 36-year bleed: the 1970s rate regime put the rates
    predictors' orientations wrong-footed (their track records flip
    slowly), and the book never fully recovered the lost ground in
    excess-return terms. [observed]
  - Rates-only worst: -78.87% (peak 1974-08 -> trough 2011-08) --
    same mechanism, undiversified. [observed]
  - EP-only worst: -95.84% (peak 1968-10 -> trough 2013-06) -- a
    single-predictor FA book at avg |w| 1.14 is a leveraged timing
    bet; the 1970s-90s valuation regime whipsawed it. [observed]
  - Lesson: the meta-average diversifies the bleed (meta MaxDD <
    either subset's) but does not create alpha that the components
    lack on this window/subset. [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_fagnostic.py
  - Literature: docs/literature/guo_wachter_forecast_agnostic_2026.pdf
  - Our numbers (run 2026-10-22; monthly excess basis, 1966-07 ->
    2026-07):
      fa_meta   CAGR -0.93% / Sharpe -0.03 / MaxDD -71.82%;
                mean -2.9 bp/mo (t=-0.25); CAPM alpha -3.9 bp/mo
                (t=-0.33); avg |w| 0.44
      fa_rates  CAGR -1.89% / -0.11 / -78.87%; alpha -11.8 bp/mo
                (t=-0.93)
      fa_ep     CAGR -2.38% / -0.02 / -95.84%; alpha -1.8 bp/mo
                (t=-0.08)
      Sub-windows (same weights): meta 2000+ mean +15.6 bp/mo
      (t=1.59), ep 2000+ +51.8 bp/mo (t=1.73) -- positive but
      insignificant; rates negative in every sub-window.
  - VERDICT (2026-10-22): HONEST NEGATIVE for this labeled subset
    reconstruction. The paper's meta alpha (+36 bp/mo, t=2.87)
    does NOT replicate on the post-1963 window with the six
    repo-constructible predictors (D1/D2): our meta alpha is
    -3.9 bp/mo with |t| < 0.4, and no mode or sub-window reaches
    significance. This is NOT a falsification of the paper: its
    claim rests on 46 predictors (incl. dp/dy/svar/bm/ntis, not
    constructible from repo caches) over a post-1926 panel, and
    the paper itself documents post-publication alpha decay.
    What we can say: rate/valuation predictors alone, timed
    forecast-agnostically since 1966, earn nothing -- the 1970s
    destroy the rates book and the sign-flip's lag is the
    mechanism the paper's WHEN-IT-DOESN'T section predicts.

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
from dataclasses import dataclass, field

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402

TARGET_VOL_MO = 0.05
TRUNC = 3.0
BURN_IN_MONTHS = 240  # 20y, the paper's evaluation convention

PREDICTOR_SETS = {
    "fa_meta": ["tbl", "lty", "tms", "dfy", "infl", "ep"],
    "fa_rates": ["tbl", "lty", "tms", "dfy"],
    "fa_ep": ["ep"],
}

FA_MODE_REGISTRY = {
    "fa_meta": {
        "label": "Forecast-agnostic META portfolio: equal average of "
        "the six repo-constructible Goyal-Welch predictor "
        "FA weights (tbl, lty, tms, dfy, infl, ep-cape).",
        "tickers": {"market": "MKTRF_FF", "cash": "RF_FF"},
        "predictors": PREDICTOR_SETS["fa_meta"],
        "citation": "Guo & Wachter (2025/26): meta of 46 FA portfolios alpha 36 bp/mo, t=2.87 (post-1926).",
    },
    "fa_rates": {
        "label": "Rates-only FA subset: tbl, lty, tms, dfy.",
        "tickers": {"market": "MKTRF_FF", "cash": "RF_FF"},
        "predictors": PREDICTOR_SETS["fa_rates"],
        "citation": "Subset diagnostic (not a paper headline).",
    },
    "fa_ep": {
        "label": "Single-predictor FA: earnings-price (1/CAPE).",
        "tickers": {"market": "MKTRF_FF", "cash": "RF_FF"},
        "predictors": PREDICTOR_SETS["fa_ep"],
        "citation": "Single-predictor diagnostic; paper's average individual FA alpha 16.1 bp/mo, t=4.57.",
    },
}

MODE_REGISTRY = FA_MODE_REGISTRY


@dataclass
class FaResults:
    equity: pd.Series
    monthly_r: pd.Series
    weights: pd.DataFrame
    alpha_bp: float = float("nan")
    alpha_t: float = float("nan")
    extra: dict = field(default_factory=dict)


def _monthly_series() -> pd.DataFrame:
    """Month-start-stamped monthly frame: market excess return + RF +
    the six predictors (levels; infl as 12m log change)."""
    ff = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet"))
    fred = pd.read_csv(ensure_cache("fred_cache.csv"), parse_dates=["DATE"]).set_index("DATE")
    cape = pd.read_csv(ensure_cache("cape_monthly.csv"), index_col=0, parse_dates=True)

    def fred_monthly(col):
        s = fred[col].dropna()
        s.index = pd.to_datetime(s.index).as_unit("ns")
        return s

    tbl = fred_monthly("TB3MS")
    lty = fred_monthly("GS10")
    dfy = fred_monthly("BAA") - fred_monthly("AAA")
    cpi = fred_monthly("CPIAUCSL")
    infl = np.log(cpi / cpi.shift(12))
    ep = 1.0 / cape["CAPE"]
    ep.index = pd.to_datetime(ep.index).as_unit("ns")
    # UNION index: predictor history must extend back to each series'
    # own start (tbl 1934, ep 1871) -- the paper demeans and burns in
    # on the predictor's full history, not on the market window.
    full_idx = ff.index
    for s in (tbl, lty, dfy, infl, ep):
        full_idx = full_idx.union(s.index)
    out = pd.DataFrame(index=full_idx.sort_values())
    out["mkt_rf"] = (ff["Mkt-RF"] / 100.0).reindex(out.index)
    out["rf"] = (ff["RF"] / 100.0).reindex(out.index)
    for name, s in [("tbl", tbl), ("lty", lty), ("tms", lty - tbl), ("dfy", dfy), ("infl", infl), ("ep", ep)]:
        out[name] = s.reindex(out.index).ffill()
    # Predictor values stamped month t (month-start stamps treated as
    # the month-t observation, Goyal-Welch convention, D5).
    return out


def _fa_weights(x: pd.Series, r_mkt: pd.Series, active_from: pd.Timestamp) -> pd.Series:
    """FA weight series for one predictor (weight at t applies to the
    return in month t+1). Recursion per D4."""
    idx = r_mkt.index
    xd = x - x.expanding().mean()
    w = pd.Series(np.nan, index=idx, dtype=float)
    q_hist = []  # unscaled portfolio returns q_s (through t-1)
    u_hist = []  # scaled unsigned returns u_s (through t-1)
    for i, t in enumerate(idx):
        if i == 0:
            continue
        prev = idx[i - 1]
        # sigma as of the END of t-1 (the estimate the month-t
        # unsigned weight was scaled with).
        sigma_prev = float(np.std(q_hist, ddof=1)) if len(q_hist) >= 24 else np.nan
        q_t = float(xd.loc[prev]) * float(r_mkt.loc[t]) if pd.notna(xd.loc[prev]) and pd.notna(r_mkt.loc[t]) else np.nan
        # (1) sign from u_s for s <= t-1 (u_hist as it stands).
        # (2) sigma for the new weight: expanding std incl. q_t.
        q_all = q_hist + ([q_t] if pd.notna(q_t) else [])
        sigma = float(np.std(q_all, ddof=1)) if len(q_all) >= 24 else np.nan
        if t >= active_from and pd.notna(xd.loc[t]) and pd.notna(sigma) and sigma > 0 and len(u_hist) >= 12:
            sign = 1.0 if float(np.mean(u_hist)) >= 0 else -1.0
            w.loc[t] = float(np.clip(sign * float(xd.loc[t]) * TARGET_VOL_MO / sigma, -TRUNC, TRUNC))
        # (3) close month t: q_t joins the history; u_t is scaled with
        # sigma_prev (the estimate in force when month t began), so
        # u_hist holds s <= t for the NEXT weight's "through t-1".
        if pd.notna(q_t):
            q_hist.append(q_t)
            if pd.notna(sigma_prev) and sigma_prev > 0:
                u_hist.append(q_t * TARGET_VOL_MO / sigma_prev)
    return w


@dataclass
class _Loaded:
    frame: pd.DataFrame
    weights: dict


def _load_all() -> _Loaded:
    f = _monthly_series()
    r_mkt = f["mkt_rf"]
    weights = {}
    for name in PREDICTOR_SETS["fa_meta"]:
        x = f[name]
        first_valid = x.first_valid_index()
        active_from = first_valid + pd.DateOffset(months=BURN_IN_MONTHS)
        # Weights can only apply once market returns exist.
        weights[name] = _fa_weights(x, r_mkt, active_from)
    return _Loaded(frame=f, weights=weights)


class ForecastAgnostic(Algo):
    """Guo & Wachter forecast-agnostic market timing (meta form)."""

    def __init__(self, predictors: list = None, mode: str = "fa_meta", **kwargs):
        super().__init__(min_history_days=BURN_IN_MONTHS * 31, **kwargs)
        self.predictors = predictors or PREDICTOR_SETS["fa_meta"]
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "ForecastAgnostic":
        key = mode.lower()
        if key not in FA_MODE_REGISTRY:
            raise ValueError(f"Unknown fa mode: {mode}")
        cfg = FA_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return ForecastAgnostic(predictors=cfg["predictors"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> FaResults:
        L = _load_all()
        f = L.frame
        W = pd.DataFrame({p: L.weights[p] for p in self.predictors})
        w_meta = W.mean(axis=1, skipna=True)
        w_meta[W.isna().all(axis=1)] = np.nan
        # Weight at t earns the market excess return in month t+1.
        r_next = f["mkt_rf"].shift(-1)
        port = (w_meta * r_next).dropna()
        w_used = w_meta.loc[port.index]
        equity = (1.0 + port).cumprod()
        # CAPM alpha (monthly) of the portfolio vs the market.
        m = f["mkt_rf"].loc[port.index]
        X = np.column_stack([np.ones(len(port)), m.values])
        beta, *_ = np.linalg.lstsq(X, port.values, rcond=None)
        resid = port.values - X @ beta
        dof = max(len(port) - 2, 1)
        s2 = float(resid @ resid) / dof
        cov = s2 * np.linalg.inv(X.T @ X)
        alpha = float(beta[0])
        alpha_t = alpha / float(np.sqrt(cov[0, 0])) if cov[0, 0] > 0 else float("nan")
        return FaResults(
            equity=equity,
            monthly_r=port,
            weights=W,
            alpha_bp=alpha * 10000.0,
            alpha_t=float(alpha_t),
            extra={"w_mean": float(w_used.mean()), "w_abs": float(w_used.abs().mean())},
        )


__all__ = ["ForecastAgnostic", "FA_MODE_REGISTRY", "MODE_REGISTRY", "FaResults", "run_validation"]


def _stats(monthly_r: pd.Series) -> dict:
    r = monthly_r.dropna()
    eq = (1.0 + r).cumprod()
    yrs = len(r) / 12.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
    dd = eq / eq.cummax() - 1.0
    tstat = float(r.mean() / (r.std() / np.sqrt(len(r)))) if r.std() > 0 else 0.0
    return {
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": float(dd.min()),
        "mean_bp": float(r.mean() * 10000.0),
        "t": tstat,
        "start": r.index[0],
        "end": r.index[-1],
        "trough": dd.idxmin(),
        "peak": eq.loc[: dd.idxmin()].idxmax(),
    }


def run_validation() -> dict:
    print("=" * 72)
    print("GUO & WACHTER FORECAST-AGNOSTIC -- validation")
    print(
        "published: meta alpha 36 bp/mo (t=2.87), avg individual FA alpha 16.1 bp/mo (t=4.57), 46 predictors, post-1926"
    )
    print("ours: 6-predictor subset, French market, post-1963 (D1/D2)")
    print("=" * 72)
    out = {}
    for mode in FA_MODE_REGISTRY:
        res = ForecastAgnostic.from_registry(mode).run()
        s = _stats(res.monthly_r)
        out[mode] = s
        print(
            f"{mode}: {s['start'].date()} -> {s['end'].date()}: "
            f"CAGR {s['cagr']:.2%} / Sharpe {s['sharpe']:.2f} / "
            f"MaxDD {s['maxdd']:.2%}; mean {s['mean_bp']:+.1f} bp/mo "
            f"(t={s['t']:.2f}); CAPM alpha {res.alpha_bp:+.1f} bp/mo "
            f"(t={res.alpha_t:.2f}); avg |w| {res.extra['w_abs']:.2f}, "
            f"avg w {res.extra['w_mean']:+.2f}; DD peak "
            f"{s['peak'].date()} -> trough {s['trough'].date()}"
        )
        for sub in ("1983-01-01", "2000-01-01"):
            ss = _stats(res.monthly_r.loc[sub:])
            print(
                f"    sub {sub[:4]}+: mean {ss['mean_bp']:+.1f} bp/mo "
                f"(t={ss['t']:.2f}), CAGR {ss['cagr']:.2%}, "
                f"Sharpe {ss['sharpe']:.2f}, MaxDD {ss['maxdd']:.2%}"
            )
    return out


if __name__ == "__main__":
    run_validation()
