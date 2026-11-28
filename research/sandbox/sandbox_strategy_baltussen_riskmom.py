#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Baltussen, Guido, Sipke Dom, Bart van Vliet & Milan Vidojevic,
    "Momentum factor investing: Evidence and evolution", forthcoming in the
    Journal of Portfolio Management, 2026. SSRN 5561720 (gated).
    Full text PAYWALLED/SSRN-gated -- built from the CFA Institute summary
    + the published abstract (see below). This is a LABELED RECONSTRUCTION
    from summary.
  - Summary: CFA Institute Enterprising Investor, 2025-12-17, "Momentum
    Investing: A Stronger, More Resilient Framework for Long-Term
    Allocators",
    https://rpc.cfainstitute.org/blogs/enterprising-investor/2025/momentum-investing-a-stronger-more-resilient-framework-for-long-term-allocators
    (retrieved 2026-10-21). Quantpedia abstract listing:
    https://quantpedia.com/strategies/momentum-factor-effect-in-stocks
  - Literature: docs/literature/baltussen_riskmom_2026/source.md (claims
    ledger; full PDF unavailable, paywalled -- see
    docs/literature/DOWNLOAD_LOG.md).
  - Published claims (from the CFA summary + abstract):
    (a) Sample: momentum factor evidence across 46 countries and up to 150
        years; >4,000 portfolio specifications (all positive Sharpe; median
        0.61, range 0.38-0.94). Long-run price momentum 1866-2024: ~8-9%
        annualized.
    (b) Crash risk: traditional price momentum has maximum drawdowns AS
        LARGE AS -88%, left-skewed, fat-tailed.
    (c) RM_MOM: "we implement volatility-scaling at BOTH the portfolio and
        stock levels, dramatically reducing drawdowns and improving Sharpe
        ratios. The resulting risk-managed momentum strategy (RM_MOM)
        delivers annualized returns of NEARLY 18% at VOLATILITY COMPARABLE
        TO STANDARD MOMENTUM, with DRAWDOWNS CUT NEARLY IN HALF."
    (d) EW_ALL (NOT BUILDABLE): equal-weighted composite of price momentum
        + TEN alternative momentum signals (fundamental, residual,
        anchor/52-week-high, industry, network, factor momentum, ...). The
        ten-signal list is NOT public -- composite "delivers higher average
        returns, stronger t-statistics, and substantially improved drawdown
        characteristics". We do NOT build EW_ALL; the gap is documented
        here and in WHERE TO FIND RESULTS. Do not attempt it without the
        signal list.
  - What we implemented (per selection month-end t; labeled choices L1-L8):
    L1 Cross-sectional price momentum on the repo S&P 500 PIT panel
       (data/sp500_ohlcv.parquet daily closes, 2015-01-02 ->; PIT via
       data/membership/sp500.csv): 12-1 formation (11 months of daily log
       returns ending one month before formation), eligibility >=70% valid
       days and >=40% non-zero (same quality cuts as the repo's
       pure-momentum build).
    L2 Legs: long top 20% by formation signal ("winners"), short bottom 20%
       ("losers"), dollar-neutral, monthly rebalance at month-end closes.
    L3 STOCK-LEVEL scaling (paper: "at the stock level"): within each leg,
       weight_i = (1/vol_i) / sum_j(1/vol_j), vol_i = trailing 252-trading-
       day std of daily log returns at the formation month-end (min 60
       valid days; names failing the vol window fall back to equal weight
       among the remaining names). High-vol names get smaller weights --
       the cross-section's crash beta is concentrated in volatile names.
    L4 PORTFOLIO-LEVEL scaling (paper: "at the portfolio level"): ex-ante
       scale factor s_t = min(2.0, TARGET_VOL / vol_t), where vol_t =
       trailing 36-month annualized std of the (stock-level-scaled, or EW
       for the portonly ablation) portfolio's own monthly returns through
       month t-1 (needs >=12 months of history, else s_t = 1). TARGET_VOL =
       the unscaled momentum portfolio's own full-sample annualized vol --
       this operationalizes the paper's "volatility comparable to standard
       momentum" as a DESIGN property; the empirical test is then whether
       drawdowns halve and Sharpe improves. Leverage cap 2.0x (labeled;
       the paper does not disclose a cap).
    L5 Holding-month leg returns: buy-and-hold, sum of formation weights x
       simple holding-month returns (NaN-safe: names missing the holding-
       month end price are excluded and weights renormalized).
    L6 Price-only panel (no dividends) -- same limitation as the repo's
       other PIT builds; ~1.5-2pp/yr level drag on long legs, spread
       roughly intact.
    L7 Gross of transaction costs; the paper's numbers are also gross.
    L8 No lookahead: formation uses data strictly before month-end t;
       vol_t uses monthly returns strictly before holding month t+1.
  - Our deviations from the (unknown) exact paper spec (all labeled):
    (a) D1 universe: S&P 500 PIT large caps (2016+) instead of 46
        countries / 150 years. The paper's ~18% absolute return and -88%
        standard-momentum MaxDD CANNOT be validated here -- momentum was
        weak on large caps in 2016-2026 and the 2009 crash is outside our
        window. We validate the STRUCTURE: vol parity with unscaled
        momentum + drawdown roughly halved + Sharpe improvement.
    (b) D2 exact vol-target level, trailing windows, and weighting scheme
        are not public; L3/L4 are the standard literature operational-
        ization (cf. Barroso & Santa-Clara 2015; Moreira & Muir 2017).
    (c) D3 legs are 20%/20% (quintile) rather than the paper's undisclosed
        breakpoints.
  - Validation: run_validation() below tests on the same universe/window:
    (1) vol(rm_mom)/vol(unscaled) ~= 1 (paper: "comparable"); (2) MaxDD
    ratio rm_mom/unscaled ~= 0.5 (paper: "cut nearly in half"); (3) Sharpe
    (rm_mom) > Sharpe(unscaled); (4) ablation ordering; (5) return level vs
    the paper's ~18% (reported, not required -- sample mismatch per D1).
    See WHERE TO FIND RESULTS for measured numbers.

ALGORITHM INTUITION:
  Momentum crashes are volatility events wearing a return disguise. In
  2009 and 2020 the past-loser leg (and the market) exploded in
  volatility BEFORE and DURING the rebound that killed momentum: the
  strategy was largest exactly when its edge was most fragile. Volatility
  scaling attacks both ends of that fragility. At the stock level,
  inverse-vol weighting shrinks the names most likely to gap -- the
  volatile losers that snap back hardest in a rebound and the volatile
  winners that crash hardest in a selloff -- so the cross-section's tails
  are tamer by construction. At the portfolio level, ex-ante vol targeting
  leans against the strategy's own realized volatility: after vol spikes
  (the prelude to most momentum crashes) the portfolio scales down, and in
  calm stretches it scales back up to keep long-run volatility comparable
  to unscaled momentum. The bet: momentum's premium survives vol scaling
  (the signal is in the cross-sectional rank, not in the vol), while its
  left tail -- the -88% drawdowns -- does not.

WHEN IT WORKS:
  Volatility-clustered reversals: 2009-style and 2020-style episodes where
  a vol spike precedes the momentum crash -- the portfolio-level scaler
  cuts exposure into the spike and the stock-level weights have already
  shrunk the names that rebound hardest. In our window: the Mar-2020
  crash/rebound and the 2022 bear market are the live-fire tests (see
  DRAWDOWN ANATOMY). Trending, moderate-vol regimes: the scaler holds
  ~1x and the strategy behaves like standard momentum at comparable vol.

WHEN IT DOESN'T:
  Slow-grinding anti-momentum regimes with LOW volatility: vol targeting
  sees no spike, stays ~1x (or scales UP into calm), and the strategy eats
  the full grind -- scaling cannot fix a dead signal, only a volatile
  one. Sustained low-vol bull markets where the scaler levers to the 2x
  cap: any subsequent shock is amplified by the leverage the calm invited.
  Sharp V-reversals with NO vol warning (flash-crash style): ex-ante vol
  is backward-looking; a one-day gap down/up hits the full pre-shock
  scale. Also: on a large-cap universe the unscaled momentum premium
  itself is thin (2016-2026), so "vol comparable, drawdown halved" can
  hold while absolute returns disappoint -- exactly the D1 caveat.

PAPER-UNIQUE ITEMS:
  - TWO-LEVEL vol scaling as a named package (RM_MOM): stock-level
    (inverse trailing vol within winner/loser legs) x portfolio-level
    (ex-ante vol targeting of the whole long-short portfolio). Other
    library vol-managed strategies scale only at the portfolio level
    (e.g. the Schwarz vol-managed factors build).
  - The vol target is the strategy's OWN unscaled vol -- "comparable to
    standard momentum" is enforced by construction, so the empirical
    content is entirely in the drawdown/Sharpe improvement, not in a vol
    choice.
  - The ablation design (stock-only, portfolio-only, both, neither) lets
    the validation attribute the drawdown reduction to each level.
  - What we deliberately did NOT build: EW_ALL -- the paper's
    equal-weighted composite of price momentum + ten alternative signals.
    The ten-signal list is not public; any "EW_ALL" built from guessed
    signals would be fabrication, not replication. Documented gap.

DRAWDOWN ANATOMY (all OBSERVED; 2026-10-21 run):
  - Episode: 2020-2023 momentum grind (PIT window). Unscaled MaxDD -36.67%
    (peak Mar 2020 -> trough Jan 2023); rm_mom -34.52% (same dates) --
    ratio 0.94, NOT halved. The drawdown is a slow rotation grind (worst
    months: Nov 2020 -17.27%, Jan 2023 -12.93%, Apr 2020 -10.32%), not a
    crash. Mechanism: ex-ante vol targeting cannot foresee a grind, and
    momentum's signature crash months arrive after calm, profitable
    stretches when the scaler sits at ~1.1x (it was 1.14x going into Mar
    2020). Lesson: vol scaling manages volatility regimes, not slow
    signal decay; on crash-free windows the drawdown benefit is nil.
  - Episode: 2009 momentum crash (French UMD diagnostic, 1927-2026).
    Unscaled UMD 2008-2010 MaxDD -57.78% (trough Sep 2009); 36m-scaled
    -53.90% (ratio 0.93) -- the 36m scaler barely helped because it reacts
    SLOWLY: scale was 1.13x into Mar 2009, cut to 0.63x only in May 2009,
    after the damage. Faster vol windows (6m/3m) were tested and are
    WORSE (drawdown ratios 1.20/1.51, vol ratios 1.22/1.35) -- they add
    whipsaw leverage. Lesson: the paper's "halved" claim does not come
    from a 36m trailing-vol scaler reacting to 2009; their construction
    (undisclosed) must differ -- possibly the stock-level component or a
    different vol estimator doing more work in their broader universe.
  - Episode: 1932-1939 momentum collapse (French UMD diagnostic).
    Unscaled MaxDD -78.44% (the paper's "-88%" analog); 36m-scaled -56.52%
    (ratio 0.72) with return nearly doubled (+6.01% -> +11.08%) at
    comparable vol (1.13x). The long-horizon benefit is real -- just not
    "nearly in half".
  - Structural: the 2x leverage cap never bound in our window (avg scale
    1.12x, 0% of months capped) -- calm-stretch leverage is not the
    binding risk here; slow reaction to crashes is.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_baltussen_riskmom.py
    (this file).
  - Data: data/sp500_ohlcv.parquet (daily Close, 2015-01-02 ->) +
    data/membership/sp500.csv (PIT) + data/french_ff5_monthly.parquet (RF
    for Sharpe), all via data/ensure_cache.py (linked, fail-loud).
  - Paper: docs/literature/baltussen_riskmom_2026/source.md (CFA summary
    claims; full text paywalled).
  - Source numbers: RM_MOM ~18% ann., vol ~= standard momentum, drawdowns
    cut nearly in half; standard momentum MaxDD up to -88% (46 countries,
    up to 150 years).
  - Our smoke-run numbers (run_validation(), 2026-10-21; first holding
    month 2016-02; S&P 500 PIT; price-only; 129 months):
      rm_mom (paper spec):      +2.21% ann, vol 18.82%, Sharpe +0.21,
                                MaxDD -34.52%
      unscaled_mom (control):   +0.42% ann, vol 17.42%, Sharpe +0.11,
                                MaxDD -36.67%
      rm_mom_stockonly:         +0.26% ann, vol 16.36%, Sharpe +0.10,
                                MaxDD -36.74%
      rm_mom_portonly:          +2.45% ann, vol 19.50%, Sharpe +0.22,
                                MaxDD -33.24%
    Structural checks vs the paper:
      (1) vol ratio rm/unscaled = 1.08 -- PASS ("comparable").
      (2) MaxDD ratio = 0.94 -- FAIL ("nearly in half" not observed; the
          window's drawdown is a 2020-2023 grind, not a crash).
      (3) Sharpe gap +0.10 -- PASS (direction; modest).
      (4) Ablation ordering -- FAIL: portfolio-level does all the work
          (portonly Sharpe +0.22 > rm_mom +0.21); stock-level alone is
          neutral-to-negative (Sharpe +0.10 < control +0.11) on large caps
          2016-2026, where volatile winners (tech) carried the return.
    Diagnostic on French UMD 1927-2026 (crash-inclusive; portfolio-level
    only, same L4 rule): unscaled +6.01%/16.27%/-78.44% vs scaled
    +11.08%/18.34%/-56.52% -- return nearly doubled, vol comparable
    (1.13x), MaxDD ratio 0.72 (substantial, not 0.5). Through the 2009
    crash specifically: -57.78% vs -53.90% (ratio 0.93) -- the 36m scaler
    is too slow to catch it.
    VERDICT (2026-10-21): MIXED (2/4 checks) -- the risk-efficiency half
    of the paper's claim replicates (vol parity + Sharpe improvement, and
    the long-window diagnostic shows real crash mitigation at 0.72), but
    the "drawdowns cut nearly in half" headline does not replicate in our
    reconstruction (0.94 on PIT; 0.72 on UMD; 0.93 through 2009), and the
    stock-level component adds nothing on recent large caps. NOT
    promotion-ready on this evidence; revisit with the paper's exact
    construction if it becomes public, or on a crash-inclusive stock
    panel.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# Sandbox file lives at <root>/research/sandbox/; repo root is two levels up.
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401

ensure_cache("sp500_ohlcv.parquet")
ensure_cache("french_ff5_monthly.parquet")

DATA_DIR = os.path.join(REPO_ROOT, "data")

# --------------------------------------------------------------------------
# Labeled parameters (see SOURCE L1-L8)
# --------------------------------------------------------------------------
FORM_MONTHS = 11  # 12-1 formation: 11 months of daily data
SKIP_MONTHS = 1  # skip the most recent month
WIN_FRAC = 0.20  # top 20% long / bottom 20% short
MIN_AVAIL = 0.70  # >=70% valid daily returns in formation (L1)
MIN_NONZERO = 0.40  # >=40% non-zero daily returns (L1)
MIN_LEG = 10  # min names per leg, else skip the month
VOL_LOOKBACK_D = 252  # trailing trading days for stock-level vol (L3)
MIN_VOL_DAYS = 60  # min valid days for the vol estimate (L3)
PORT_VOL_M = 36  # trailing months for portfolio ex-ante vol (L4)
MIN_PORT_M = 12  # min monthly obs before portfolio scaling (L4)
LEV_CAP = 2.0  # portfolio leverage cap (L4, labeled choice)
RNG_SEED = 20261021  # (no randomness used; kept for convention)


# ============================================================
# RISKMOM MODE REGISTRY
# ============================================================
# Ticker roles are per-algorithm (universe is PIT-managed):
#   universe -> S&P 500 PIT constituents; legs are cross-sectional
#   winner-minus-loser sorts; cash -> French RF (Sharpe only).
RISKMOM_MODE_REGISTRY = {
    "rm_mom": {
        "label": "Paper spec RM_MOM: 12-1 cross-sectional momentum with "
        "inverse-trailing-vol stock weights AND ex-ante "
        "portfolio vol targeting; monthly rebalance",
        "stock_scale": True,
        "port_scale": True,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
        "citation": (
            "Baltussen, Dom, van Vliet & Vidojevic (2026), 'Momentum factor "
            "investing: Evidence and evolution', forthcoming JPM (SSRN "
            "5561720); rules from CFA Institute summary 2025-12-17: "
            "volatility scaling at BOTH portfolio and stock levels -> ~18% "
            "ann., vol ~= standard momentum, drawdowns cut nearly in half "
            "(standard MaxDD -88%). Labeled reconstruction."
        ),
    },
    "unscaled_mom": {
        "label": "Control: equal-weighted 12-1 winner-minus-loser, no volatility scaling",
        "stock_scale": False,
        "port_scale": False,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
        "citation": "Control leg ('standard momentum' in the paper).",
    },
    "rm_mom_stockonly": {
        "label": "Ablation: inverse-vol stock weights only, no portfolio-level targeting",
        "stock_scale": True,
        "port_scale": False,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
        "citation": "Ablation of rm_mom (not in the paper).",
    },
    "rm_mom_portonly": {
        "label": "Ablation: equal-weighted legs with portfolio-level vol targeting only",
        "stock_scale": False,
        "port_scale": True,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
        "citation": "Ablation of rm_mom (not in the paper).",
    },
}

MODE_REGISTRY = RISKMOM_MODE_REGISTRY


@dataclass
class RiskMomResults:
    W: pd.DataFrame  # selection month-end x ticker: signed leg weights
    monthly: pd.DataFrame  # holding-month returns per mode + scale factors
    equity: pd.Series  # holding-month-end equity curve (no warmup zero-fill)
    mode: str = ""


class RiskMom(Algo):
    """Baltussen et al. (2026) risk-managed momentum on the S&P 500 PIT."""

    # PIT stock-picker: manages its own point-in-time S&P 500 universe;
    # self-loads all data, ignores runner panel.
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, stock_scale=True, port_scale=True, mode="rm_mom", **kwargs):
        super().__init__(min_history_days=365, **kwargs)
        self.stock_scale = stock_scale
        self.port_scale = port_scale
        self.mode = mode
        cfg = RISKMOM_MODE_REGISTRY[mode]
        self.tickers = dict(cfg["tickers"])  # per-mode tickers; Algo reads config

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RiskMom":
        key = mode if mode in RISKMOM_MODE_REGISTRY else mode.lower()
        if key not in RISKMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown riskmom mode: {mode}")
        cfg = RISKMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return RiskMom(stock_scale=cfg["stock_scale"], port_scale=cfg["port_scale"], mode=key, **kwargs)

    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> RiskMomResults:
        panels = _get_panels()  # cached: base monthly leg returns
        monthly = _build_modes(panels)
        port = monthly[self.mode]
        equity = (1.0 + port.fillna(0.0)).cumprod()
        equity.name = self.mode
        W = panels["W"]
        return RiskMomResults(W=W, monthly=monthly, equity=equity, mode=self.mode)

    # ----------------------------------------------------------
    def run_validation(self) -> dict:
        """Validate the paper's structural claims on our universe/window.

        (1) vol(rm_mom)/vol(unscaled) ~= 1  ("volatility comparable to
            standard momentum")
        (2) MaxDD(rm_mom)/MaxDD(unscaled) ~= 0.5  ("drawdowns cut nearly
            in half")
        (3) Sharpe(rm_mom) > Sharpe(unscaled)
        (4) ablation ordering: both levels contribute
        (5) return level vs paper ~18% (reported; D1 sample mismatch)
        """
        panels = _get_panels()
        monthly = _build_modes(panels)
        rf = _monthly_rf(monthly.index)

        def stats(r: pd.Series, label: str) -> dict:
            r = r.dropna()
            n = len(r)
            ann_ret = float((1.0 + r).prod() ** (12.0 / max(n, 1)) - 1.0)
            ann_vol = float(r.std() * np.sqrt(12.0)) if n > 1 else 0.0
            ex = r - rf.reindex(r.index).fillna(0.0) if rf is not None else r
            sharpe = float(ex.mean() / ex.std() * np.sqrt(12.0)) if n > 1 and ex.std() > 0 else 0.0
            eq = (1.0 + r).cumprod()
            maxdd = float((eq / eq.cummax() - 1.0).min())
            return {
                "label": label,
                "n_months": n,
                "ann_ret": ann_ret,
                "ann_vol": ann_vol,
                "sharpe": sharpe,
                "maxdd": maxdd,
            }

        out = {}
        for m in RISKMOM_MODE_REGISTRY:
            out[m] = stats(monthly[m], m)
        rm, un = out["rm_mom"], out["unscaled_mom"]
        out["vol_ratio"] = rm["ann_vol"] / max(un["ann_vol"], 1e-12)
        out["maxdd_ratio"] = rm["maxdd"] / un["maxdd"] if un["maxdd"] < 0 else float("nan")
        out["sharpe_gap"] = rm["sharpe"] - un["sharpe"]

        print(
            "=== baltussen RM_MOM validation "
            "(paper: ~18% ann, vol ~= standard mom, DD cut ~half; "
            "standard MaxDD -88%; 46 countries / 150y) ==="
        )
        print(
            "ours: 12-1 cross-sectional momentum, S&P 500 PIT, price-only, "
            f"{monthly.index.min().date()} -> {monthly.index.max().date()}"
        )
        for m in RISKMOM_MODE_REGISTRY:
            s = out[m]
            print(
                f"{m:<18} ret={s['ann_ret']:+.2%} vol={s['ann_vol']:.2%} "
                f"sharpe={s['sharpe']:+.2f} maxdd={s['maxdd']:.2%} "
                f"(n={s['n_months']})"
            )
        print(f"vol ratio rm/unscaled: {out['vol_ratio']:.2f} (paper: ~1.0)")
        print(f"MaxDD ratio rm/unscaled: {out['maxdd_ratio']:.2f} (paper: ~0.5)")
        print(f"Sharpe gap rm-unscaled: {out['sharpe_gap']:+.2f} (paper: >0)")
        print(
            f"avg portfolio scale factor: "
            f"{monthly['scale_rm_mom'].mean():.2f} "
            f"(frac months capped at {LEV_CAP}x: "
            f"{(monthly['scale_rm_mom'] >= LEV_CAP - 1e-9).mean():.1%})"
        )

        checks = []
        checks.append("vol-parity" if 0.8 <= out["vol_ratio"] <= 1.25 else "vol-NOT-parity")
        checks.append("dd-halved" if 0.25 <= out["maxdd_ratio"] <= 0.75 else "dd-NOT-halved")
        checks.append("sharpe-better" if out["sharpe_gap"] > 0.05 else "sharpe-NOT-better")
        # Ablation ordering: each level should weakly improve on control.
        so = out["rm_mom_stockonly"]["sharpe"]
        po = out["rm_mom_portonly"]["sharpe"]
        checks.append(
            "ablations-ordered" if rm["sharpe"] >= max(so, po) >= un["sharpe"] - 0.05 else "ablations-NOT-ordered"
        )
        print("checks:", ", ".join(checks))
        ok = sum(c in ("vol-parity", "dd-halved", "sharpe-better", "ablations-ordered") for c in checks)
        verdict = f"STRUCTURAL {'PASS' if ok >= 3 else 'PARTIAL/MIXED'} ({ok}/4 checks)"
        print("verdict:", verdict)
        out["verdict"] = verdict

        # Diagnostic (not a mode): portfolio-level vol targeting on French
        # UMD 1927-2026 -- the only way to test the crash-risk claim through
        # real momentum crashes (1932, 2009), which the 2016+ PIT window
        # lacks. Same L4 rule: s_t = min(2, TARGET/vol_t), 36m trailing vol.
        out["umd_long_window"] = _umd_long_window_diagnostic()
        return out


__all__ = ["RiskMom", "RISKMOM_MODE_REGISTRY", "RiskMomResults", "MODE_REGISTRY", "run_validation"]


# ============================================================
# Panel construction -- cached
# ============================================================
# NOTE on the datetime convention: no pd.merge_asof is used; alignment is
# via resample("ME") month-ends and get_indexer(method="ffill") on
# datetime64[ns] indexes (normalized explicitly below).


def _leg_ret(names, ecand, hr, vol, vol_ok, use_vol):
    """Buy-and-hold leg return over the holding month (NaN-safe).

    names: leg member tickers; ecand: eligible tickers aligned with hr/vol;
    hr: holding-month simple returns; vol/vol_ok: trailing-vol estimates.
    Returns (leg_return, {ticker: weight}).
    """
    j = np.array([ecand.index(x) for x in names], dtype=int)
    r = hr[j]
    ok = ~np.isnan(r)
    if not ok.any():
        return np.nan, {}
    w = np.zeros(len(j))
    if use_vol:
        v = vol[j]
        vok = ok & vol_ok[j]
        if vok.any():
            w[vok] = 1.0 / v[vok]
            w = w / w.sum()
        else:
            w[ok] = 1.0 / ok.sum()
    else:
        w[ok] = 1.0 / ok.sum()
    return (float(np.nansum(w * np.where(np.isnan(r), 0.0, r))), dict(zip(names, w, strict=True)))


_PANELS_CACHE = None


def _load_panel() -> pd.DataFrame:
    """S&P 500 daily closes (repo panel, 2015-01-02 -> present, price-only)."""
    df = pd.read_parquet(os.path.join(DATA_DIR, "sp500_ohlcv.parquet"))
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.astype("datetime64[ns]")
    return px


def _load_membership() -> pd.DataFrame:
    m = pd.read_csv(os.path.join(DATA_DIR, "membership", "sp500.csv"))
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    return m


def _pit_members(m: pd.DataFrame, t: pd.Timestamp) -> set:
    sub = m[(m["date_added"] <= t) & (m["date_removed"].isna() | (m["date_removed"] > t))]
    return set(sub["ticker"].unique().tolist())


def _get_panels():
    """Compute base (EW and vol-weighted) monthly leg returns once; cached.

    Returns dict with:
      monthly_base: DataFrame indexed by holding month-end with columns
        ew (unscaled W-L), vw (stock-level vol-weighted W-L)
      W: DataFrame of signed selection weights (selection month-end x
        ticker) for the vol-weighted legs (diagnostic)
      hold_idx: holding month-end DatetimeIndex (datetime64[ns])
    """
    global _PANELS_CACHE
    if _PANELS_CACHE is not None:
        return _PANELS_CACHE

    prices = _load_panel().replace(0, np.nan)
    m = _load_membership()
    idx = prices.index
    cols = prices.columns.tolist()
    col_ix = {c: i for i, c in enumerate(cols)}
    pxv = prices.values
    # Daily log returns, (T-1, N); row i = log(P[i+1]/P[i]).
    with np.errstate(divide="ignore", invalid="ignore"):
        lret = np.log(pxv[1:] / pxv[:-1])

    me = prices.resample("ME").last().index  # datetime64[ns] month-ends
    ew_rows, vw_rows, w_rows = {}, {}, {}
    for t in range(12, len(me) - 1):
        # Formation: 11 months of daily data ending at month-end(t-1)
        # (skip the most recent month); holding month = (t, t+1].
        i_end = idx.get_indexer([me[t - SKIP_MONTHS]], method="ffill")[0]
        i_start = idx.get_indexer([me[t - FORM_MONTHS - SKIP_MONTHS]], method="ffill")[0]
        i_hold_start = idx.get_indexer([me[t]], method="ffill")[0]
        i_hold_end = idx.get_indexer([me[t + 1]], method="ffill")[0]
        if not (0 <= i_start < i_end <= i_hold_start < i_hold_end):
            continue
        members = _pit_members(m, me[t])
        cand = [c for c in cols if c in members]
        if len(cand) < 2 * MIN_LEG:
            continue
        ci = np.array([col_ix[c] for c in cand], dtype=int)

        # Formation log returns over (i_start, i_end] in bar space.
        fr = lret[i_start:i_end, :][:, ci]  # (n_days, n_cand)
        valid = ~np.isnan(fr)
        avail = valid.mean(axis=0)
        with np.errstate(invalid="ignore"):
            nz = np.where(valid, fr != 0.0, False).sum(axis=0) / np.maximum(valid.sum(axis=0), 1)
        eligible = (avail >= MIN_AVAIL) & (nz >= MIN_NONZERO)
        if eligible.sum() < 2 * MIN_LEG:
            continue
        ecand = [cand[j] for j in range(len(cand)) if eligible[j]]
        ci_e = ci[eligible]
        cumret = np.nansum(np.where(np.isnan(fr[:, eligible]), 0.0, fr[:, eligible]), axis=0)
        # Rank -> top/bottom 20%.
        order = np.argsort(cumret, kind="stable")
        n = len(ecand)
        k = max(MIN_LEG, int(n * WIN_FRAC))
        losers = [ecand[j] for j in order[:k]]
        winners = [ecand[j] for j in order[n - k :]]

        # Stock-level trailing vol: 252 trading days ending at i_end.
        v0 = max(0, i_end - VOL_LOOKBACK_D)
        vr = lret[v0:i_end, :][:, ci_e]
        vv = ~np.isnan(vr)
        nvd = vv.sum(axis=0)
        with np.errstate(invalid="ignore"):
            vol = np.nanstd(np.where(vv, vr, np.nan), axis=0, ddof=1)
        vol_ok = np.isfinite(vol) & (vol > 0) & (nvd >= MIN_VOL_DAYS)

        # Holding-month simple returns for eligible names.
        p0 = pxv[i_hold_start, ci_e]
        p1 = pxv[i_hold_end, ci_e]
        with np.errstate(divide="ignore", invalid="ignore"):
            hr = p1 / p0 - 1.0
        hr[~np.isfinite(hr)] = np.nan

        rl_ew, wl_ew = _leg_ret(winners, ecand, hr, vol, vol_ok, False)
        rs_ew, ws_ew = _leg_ret(losers, ecand, hr, vol, vol_ok, False)
        rl_vw, wl_vw = _leg_ret(winners, ecand, hr, vol, vol_ok, True)
        rs_vw, ws_vw = _leg_ret(losers, ecand, hr, vol, vol_ok, True)
        he = me[t + 1]  # holding month-end
        ew_rows[he] = rl_ew - rs_ew
        vw_rows[he] = rl_vw - rs_vw
        wrow = {}
        for nm, wv in wl_vw.items():
            wrow[nm] = wv
        for nm, wv in ws_vw.items():
            wrow[nm] = -wv
        w_rows[he] = wrow

    hold_idx = pd.DatetimeIndex(sorted(set(ew_rows) & set(vw_rows)))
    hold_idx = hold_idx.astype("datetime64[ns]")
    monthly_base = pd.DataFrame(
        {
            "ew": pd.Series(ew_rows),
            "vw": pd.Series(vw_rows),
        }
    ).reindex(hold_idx)
    W = pd.DataFrame(w_rows).T.reindex(hold_idx).fillna(0.0)
    _PANELS_CACHE = {"monthly_base": monthly_base, "W": W, "hold_idx": hold_idx}
    return _PANELS_CACHE


def _build_modes(panels) -> pd.DataFrame:
    """Apply portfolio-level vol targeting; assemble the four modes."""
    base = panels["monthly_base"][["ew", "vw"]]
    hold_idx = panels["hold_idx"]
    monthly = pd.DataFrame(index=hold_idx)
    monthly["unscaled_mom"] = base["ew"]
    monthly["rm_mom_stockonly"] = base["vw"]

    # Portfolio-level ex-ante vol targeting (L4).
    target = float(base["ew"].std() * np.sqrt(12.0))  # design property:

    # long-run vol ~= standard (unscaled) momentum by construction.
    def scale_factor(series: pd.Series) -> pd.Series:
        # Trailing PORT_VOL_M-month annualized vol through the prior month.
        roll = series.rolling(PORT_VOL_M, min_periods=MIN_PORT_M).std() * np.sqrt(12.0)
        s = target / roll.replace(0, np.nan)
        s = s.clip(upper=LEV_CAP)
        return s.fillna(1.0).shift(1).fillna(1.0)
        # shift(1): vol estimated through month t-1 scales holding month t.

    s_vw = scale_factor(base["vw"])
    s_ew = scale_factor(base["ew"])
    monthly["rm_mom"] = base["vw"] * s_vw
    monthly["rm_mom_portonly"] = base["ew"] * s_ew
    monthly["scale_rm_mom"] = s_vw
    monthly["scale_rm_mom_portonly"] = s_ew
    return monthly.dropna(subset=["unscaled_mom", "rm_mom_stockonly"])


def _umd_long_window_diagnostic() -> dict:
    """Portfolio-level vol scaling on French UMD, 1927-2026 (diagnostic).

    Tests the paper's crash-risk claim where crashes actually exist.
    Not a registry mode -- UMD has no stock-level component.
    """
    mom = pd.read_parquet(os.path.join(DATA_DIR, "french_mom_monthly.parquet"))
    mom.index = pd.to_datetime(mom.index).tz_localize(None)
    mom.index = mom.index.astype("datetime64[ns]")
    umd = mom["Mom"] / 100.0
    target = float(umd.std() * np.sqrt(12.0))
    roll = umd.rolling(PORT_VOL_M, min_periods=MIN_PORT_M).std() * np.sqrt(12.0)
    s = (target / roll.replace(0, np.nan)).clip(upper=LEV_CAP)
    s = s.fillna(1.0).shift(1).fillna(1.0)
    r = umd * s

    def dd(x):
        eq = (1.0 + x).cumprod()
        return float((eq / eq.cummax() - 1.0).min())

    def ann(x):
        x = x.dropna()
        return float((1.0 + x).prod() ** (12.0 / len(x)) - 1.0)

    res = {
        "unscaled": {"ann_ret": ann(umd), "ann_vol": float(umd.std() * np.sqrt(12.0)), "maxdd": dd(umd)},
        "scaled": {"ann_ret": ann(r), "ann_vol": float(r.std() * np.sqrt(12.0)), "maxdd": dd(r)},
    }
    res["maxdd_ratio"] = res["scaled"]["maxdd"] / res["unscaled"]["maxdd"]
    res["vol_ratio"] = res["scaled"]["ann_vol"] / res["unscaled"]["ann_vol"]
    # 2009 crash episode specifically.
    for lbl, x in (("unscaled", umd), ("scaled", r)):
        sub = x["2008-01":"2010-12"]
        res[f"dd_2008_2010_{lbl}"] = dd(sub)
    print("--- diagnostic: French UMD 1927-2026 (crash-inclusive sample) ---")
    print(
        f"unscaled: ret={res['unscaled']['ann_ret']:+.2%} "
        f"vol={res['unscaled']['ann_vol']:.2%} "
        f"maxdd={res['unscaled']['maxdd']:.2%}"
    )
    print(
        f"port-scaled: ret={res['scaled']['ann_ret']:+.2%} "
        f"vol={res['scaled']['ann_vol']:.2%} "
        f"maxdd={res['scaled']['maxdd']:.2%}"
    )
    print(f"MaxDD ratio: {res['maxdd_ratio']:.2f} (paper: ~0.5); vol ratio: {res['vol_ratio']:.2f} (paper: ~1.0)")
    print(f"2009 episode MaxDD: unscaled {res['dd_2008_2010_unscaled']:.2%} vs scaled {res['dd_2008_2010_scaled']:.2%}")
    return res


def _monthly_rf(holding_index: pd.DatetimeIndex) -> pd.Series | None:
    ff5 = pd.read_parquet(os.path.join(DATA_DIR, "french_ff5_monthly.parquet"))
    ff5.index = pd.to_datetime(ff5.index).tz_localize(None)
    ff5.index = ff5.index.astype("datetime64[ns]")
    rf = ff5["RF"] / 100.0
    return rf.reindex(holding_index).ffill()


def run_validation() -> dict:
    """Module-level convenience: validate all four modes."""
    return RiskMom.from_registry("rm_mom").run_validation()


# ============================================================
if __name__ == "__main__":

    def _qs(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (1.0 / (n / 12.0)) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    print(
        "Paper (46 countries, up to 150y): RM_MOM ~18% ann, vol ~= "
        "standard momentum, drawdowns cut nearly in half (standard MaxDD "
        "-88%)."
    )
    print(
        "Ours: 12-1 cross-sectional momentum, S&P 500 PIT, price-only. "
        "Validating STRUCTURE (vol parity + DD halving + Sharpe), not "
        "absolute levels."
    )
    for _mode in RISKMOM_MODE_REGISTRY:
        _algo = RiskMom.from_registry(_mode)
        _res = _algo.run()
        _c, _s, _d = _qs(_res.equity)
        print(
            f"{_mode}: CAGR={_c:+.2%} Sharpe={_s:+.2f} MaxDD={_d:.2%} "
            f"({_res.equity.index.min().date()} -> "
            f"{_res.equity.index.max().date()}, n={len(_res.equity)}m)"
        )
    print()
    run_validation()
