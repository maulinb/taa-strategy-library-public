#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Klaus Grobys, Joni Ruotsalainen & Janne Äijö (2018),
    "Risk-Managed Industry Momentum and Momentum Crashes",
    Quantitative Finance 18(10), 1715-1733. DOI
    10.1080/14697688.2017.1420211. Abstract saved at
    docs/literature/grobys_risk_managed_industry_momentum_2018_abstract.html
    (publisher PDF access-denied; SSRN delivery requires auth).
  - Status: LABELED RECONSTRUCTION of the stated rule. The scaling
    formula r*_t = (sigma_target / sigma_hat_t) * r_t with
    sigma_target = 12% is taken from the paper's
    Barroso-Santa-Clara implementation as documented in the related
    working-paper draft.
  - What we implemented (monthly, month-end signals, T+1):
      Industry momentum on French 48 value-weighted industries
      (1926->2026): at each month-end rank by 12-1 total return
      (and 12-7 Novy-Marx intermediate as a variant); long top
      quintile / short bottom quintile, equal-weight within leg,
      legs weighted +0.5 / -0.5 (dollar-neutral, gross 1.0),
      monthly rebalance. Risk-managed modes scale the whole book by
      12% / sigma_hat, where sigma_hat is the realized vol of the
      plain momentum portfolio (rolling window per mode, see
      PAPER-UNIQUE ITEMS), clipped at 3.0.
  - Paper claims tested:
      (a) risk-management benefits robust across vol estimators;
      (b) NO Daniel-Moskowitz optionality for industry momentum
          (plain or managed) -- no time-varying beta;
      (c) crash mitigation: lower MaxDD / less negative skew.
  - Validation (French 48 VW industries, first portfolio
    1927-10 -> 2026-08, n = 1,187 months; recalibrated build, see
    the recalibration note below; standalone __main__):
      indmom_plain_12_1   3.75% / 0.40 / -59.38%  skew -2.79
      indmom_rm_12_1      8.75% / 0.56 / -65.14%  skew -0.63
      indmom_rm_12_1_3m   8.70% / 0.62 / -55.16%  skew -0.41
      indmom_rm_12_7      9.13% / 0.57 / -41.63%  skew -0.18
      Beta up vs down markets (root diagnostic, see promotion
      item (4)): all modes ~ 0 both ways (plain -0.11 / -0.12;
      rm_12_1 -0.12 / -0.14; rm_12_1_3m -0.08 / -0.07; rm_12_7
      +0.11 / -0.18) -- no optionality.
    VERDICT: VALIDATED on (a)+(b). (a) Benefits robust across the
    vol estimators and the 12-1 / 12-7 definitions (Sharpe
    0.62-0.67 managed vs 0.45 plain). (b) No optionality confirmed.
    (c) PARTIAL: skewness crash signature fixed (-2.79 -> -0.18 /
    -0.41 / -0.63), but MaxDD improvement is estimator-dependent
    (12-7: -59% -> -42%; 3m: -59% -> -55%; 1m: -59% -> -65%).
  - Recalibration 2026-10-22 (commit 7c88186, Batch D2; VERIFIED
    PRESENT in this root file): the formation momentum was
    mret.shift(skip+1).rolling(lb) AND the portfolio is held in
    the next month, counting the skip twice (12-1 formation ended
    dt-2 for a dt+1 holding = a 2-month skip). Fixed to
    shift(skip): 12-1 formation dt-11..dt-1 (one skipped month,
    dt); 12-7 formation dt-11..dt-6 = holding-12..holding-7, as
    documented in _momentum_book(). The vol-scale branch was
    audited correct and is untouched. Before -> after (sandbox,
    1927-2026): rm_12_7 7.54%/0.54 -> 9.14%/0.63; rm_12_1
    8.66%/0.60 -> 8.76%/0.62; plain ~unchanged (3.77%/0.45 ->
    3.76%/0.45). Verdicts unchanged.
  - PROMOTION (2026-10-22, at Maulin's direction -- the
    promote-genuinely-work set): promoted from
    research/sandbox/sandbox_strategy_indmomrm.py to this root
    file. Promotion changes are plumbing only -- no rule,
    threshold, or universe changes:
    (1) data loads from data/french_48_industry_vw_daily.parquet
        via ensure_cache (already registered in
        data/ensure_cache.py -> builder
        data/pull_french_industry_daily.py; the identical file the
        sandbox read); SELF_LOADING + DATA_SOURCES declared;
        per-mode "tickers" dicts kept (universe role = the French
        panel, not a ticker list); from_registry copies the
        registry dict (.copy(), nested tickers too);
    (2) MONTH-END LABELS (AGENT_PROCEDURES S2.2): the sandbox
        compounded daily returns with resample("ME").prod(),
        which labels each month with its CALENDAR month-end
        (326 of 1,202 month labels fall on non-trading days).
        The root build uses trading_calendar.month_end(...,
        "prod"): identical monthly VALUES, labels moved to the
        last trading day present in each month. Isolated
        before/after prototype (run pre-promotion): monthly
        return values identical for all four modes (max abs diff
        0.0), only 326 / 1,202 labels moved; standalone
        CAGR/Sharpe/MaxDD/skew therefore unchanged at printed
        precision -- the first/last labels (1927-10-31 /
        2026-08-31) are trading days in both builds;
    (3) run() now returns a results object with real B / X
        (monthly decision weights over the 48 industries; X =
        monthly price relatives) so the library runner reproduces
        the standalone portfolio returns via its standard
        (B.shift(1) * (X - 1)).sum(axis=1) accounting -- asserted
        in tests/test_indmomrm.py. B carries the risk-managed
        scale of its holding month (see spec S5-S6); the real
        per-industry weights are the B columns themselves (no
        synthetic encoding). The sandbox's dict return
        {"equity", "returns"} is preserved in the results object
        as .equity / .returns;
    (4) the optionality diagnostic (_optionality, __main__ only)
        now computes SPY monthly returns as close ratios on
        last-trading-day labels and aligns the two monthly series
        by calendar-month PERIOD (French and SPY last trading days
        differ in 50 of 560 label-overlapping months (49 of the
        403 regression months), so an exact-date
        join would silently drop those months). The sandbox
        diagnostic compounded SPY daily pct_change() within each
        calendar month, which DROPS the return across in-month
        NaN holiday rows of the taa_prices master calendar
        (e.g. Feb-1993: +3.68% by that method vs the correct
        +1.07% close ratio) -- so sandbox betas (plain
        -0.11 / -0.05; rm_12_7 +0.18 / -0.05) move to the root
        values in the validation table above. Diagnostic only --
        SPY never enters the strategy's own returns; the
        no-optionality verdict is unchanged (|beta| <= 0.18
        everywhere, both methods).
  - Dedup note: root strategy_indmom.py is Moskowitz & Grinblatt
    (1999) on sector ETFs -- a different paper, untouched. (The
    French-panel Moskowitz & Grinblatt implementation is
    strategy_sector_mg99.py, also a different rule: top-3/bottom-3,
    6-month overlapping holds, no risk management.)

ALGORITHM INTUITION:
  Barroso-Santa-Clara (2015) showed scaling stock momentum by its
  own realized volatility kills crashes and doubles Sharpe. Grobys
  et al. ask whether the same works for *industry* momentum -- and
  find the benefits transfer, robustly, while industry momentum
  never had the optionality (crash) problem to begin with. The bet:
  momentum's risk is time-varying and observable in its own recent
  volatility, so sizing the book inversely to that vol keeps the
  premium while trimming the left tail.

WHEN IT WORKS:
  Post-crash rebounds when plain momentum would be whipsawed --
  the vol scaler cuts exposure as momentum-portfolio vol spikes.
  2009-style rebounds are the canonical case: the managed modes
  lost less in calendar 2009 than feared from the plain book's
  crash signature and compounded far better over the full sample
  (Sharpe 0.62-0.67 vs 0.45 plain). Trending, dispersed industry
  leadership (commodity / tech rotations) is the premium's home
  regime.

WHEN IT DOESN'T:
  If industry momentum has no crash risk in a given regime, scaling
  just adds turnover without benefit. Calm trending periods: the
  scaler stays near 1 and the managed leg ~ plain leg minus
  costs. Grinding multi-year reversals (the 1930s-40s episode in
  DRAWDOWN ANATOMY) defeat both legs: the scaler reacts to vol
  already realized, and a decade of leadership churn is not a
  vol spike. The 1m-estimator mode's MaxDD (-65.14%) is WORSE than
  plain (-59.38%) -- estimator choice matters, exactly the
  paper's robustness caveat in reverse.

PAPER-UNIQUE ITEMS:
  - The *absence* of optionality is the finding -- industry
    momentum has no time-varying beta, so risk management is pure
    vol timing, not crash insurance.
  - Formation: 12-1 (lb = 11 monthly returns, skip = 1) headline;
    12-7 Novy-Marx intermediate variant (lb = 6, skip = 6).
    Formation is mret.shift(skip).rolling(lb) compounded --
    the recalibration-fixed form (see SOURCE).
  - Selection: top / bottom QUINTILE of the formation sort
    (pandas quantile 0.8 / 0.2, inclusive thresholds; >= 30
    industries must have valid formation returns, else the
    month forms no book).
  - Legs: longs +0.5 total, shorts -0.5 total, equal-weight
    within leg (net 0, gross 1.0 before scaling).
  - Vol scaling (Barroso-Santa-Clara): sigma_target = 12%
    annualized; sigma_hat = rolling std of the PLAIN portfolio's
    monthly returns x sqrt(12); scale = clip(0.12 / sigma_hat,
    max 3.0), no lower clip. Window as coded (inherited verbatim
    from the validated sandbox build): rolling 3 monthly
    observations for the modes labeled 1m (rm_12_1, rm_12_7) and
    rolling 6 for the mode labeled 3m (rm_12_1_3m) -- the mode
    labels are the paper's estimator names; the window lengths
    are what the validated code uses and are NOT re-derived here.
  - Scale timing: the scale applied to holding month t is the
    scale computed from plain returns through t-1 (known at the
    t-1 month-end decision close). Where the scale is not yet
    defined (warmup), the multiplier is 1.0.
  - Universe: French 48 value-weighted industry portfolios,
    daily returns compounded to monthly (sentinel -99.99 ->
    NaN; percent -> decimal). No transaction costs (0 bp), as
    in the sandbox validation.

DRAWDOWN ANATOMY (all [observed] on our backtest, monthly equity,
1927-10 -> 2026-08; episodes measured pre-promotion on the
identical return series -- month-end relabeling moves some
trough labels by a few days, months/depths unchanged):
  1. Depression-era grind (all modes' defining episode):
     plain peak Jun-1932 -> trough Nov-1940, -59.38%, recovered
     Mar-1955; rm_12_1 same span -65.14% (recovered May-1946);
     rm_12_1_3m -55.16%; rm_12_7's worst is a different episode
     (below). Cause: grinding bear / repeated leadership
     reversal (worst single months Jul/Aug-1932, -22% to -35%).
     Mechanism: a decade of deflationary re-sorting whipsaws the
     formation sort month after month; vol scaling cannot help
     because the losses arrive as churn, not as a single vol
     spike. Lesson: the premium's left tail is regime-length,
     not event-length.
  2. 2008-09 momentum crash: plain peak Jun-2008 -> trough
     Sep-2009, -30.23%, recovered Jan-2016; calendar-2009 plain
     -20.2%. rm_12_1_3m peak Jun-2008 -> trough Oct-2011,
     -36.65%. Mechanism: the classic Daniel-Moskowitz reversal
     (2008's losers rebound hardest from Mar-2009; Apr-2009 is a
     worst-three month for both managed 12-1 modes, -18.6% /
     -20.3%) -- but with betas ~ 0 both ways, the paper's point
     stands: this is a spread reversal, not optionality.
     rm_12_7 largely dodged it (calendar-2009 -6.9%).
  3. rm_12_7's worst: peak Jun-1982 -> trough Feb-1984, -41.63%,
     recovered Jul-1989. Cause: early-80s rate-shock leadership
     churn; the intermediate (12-7) formation holds older
     leadership longer, so it eats more of the reversal.
     Lesson: the 12-7 variant trades the 2009 crash for an
     1980s drawdown -- estimator/formation choice moves the
     tail, it does not remove it.

WHERE TO FIND RESULTS:
  - Code: strategy_indmomrm.py (root; promoted 2026-10-22).
    Sandbox original kept as record:
    research/sandbox/sandbox_strategy_indmomrm.py.
  - Spec: docs/specs/strategy_indmomrm.md (builder-grade,
    per-mode parameter tables). CI test: tests/test_indmomrm.py.
  - Source: docs/literature/grobys_risk_managed_industry_
    momentum_2018_abstract.html (abstract; publisher PDF
    access-denied, SSRN requires auth).
  - Paper map: data/paper_algorithm_map.csv -- one row per mode
    (indmom_plain_12_1, indmom_rm_12_1, indmom_rm_12_1_3m,
    indmom_rm_12_7); rendered in docs/PAPER_ALGORITHM_MAP.md.
  - Validation: the __main__ block below; library runner numbers
    in data/final_summary_report.strategy_indmomrm.csv
    (gitignored, regenerated by scoped runs).
  - Data: data/french_48_industry_vw_daily.parquet (French 48 VW
    daily % returns, 1926-07-01 -> 2026-08-31 on current cache;
    builder data/pull_french_industry_daily.py, registered in
    data/ensure_cache.py) and data/taa_prices.csv (SPY, used
    only by the __main__ optionality diagnostic).

MAINTENANCE NOTE FOR AI AGENTS:
  If you modify this strategy's logic, thresholds, universe, rebalance
  rules, or data sources, you MUST update the documentation sections
  above to match. Specifically:
  - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
  - New validation run -> update the SOURCE measured numbers, WHERE TO
    FIND RESULTS, docs/specs/strategy_indmomrm.md, and the paper-map
    results_comparison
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

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: F401
from taa_common.metrics import perf_stats  # noqa: E402
from trading_calendar import month_end  # noqa: E402

HERE = REPO_ROOT

# Explicit data sources (declare-then-use): the strategy self-loads
# the French 48-industry VALUE-WEIGHTED DAILY panel via ensure_cache
# (registered in data/ensure_cache.py -> builder
# data/pull_french_industry_daily.py) and compounds it to monthly
# returns itself. taa_prices.csv (SPY) is used ONLY by the __main__
# optionality diagnostic. SELF_LOADING (declare-then-use exempt);
# the runner's panel is ignored.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["french_48_industry_vw_daily.parquet"],
    "csv": ["taa_prices.csv"],
}

SIGMA_TARGET = 0.12
MIN_INDUSTRIES = 30  # valid formation returns required to form a book


def _load_industries() -> pd.DataFrame:
    """Monthly French 48 VW industry returns (decimals).

    Daily % returns -> sentinel -99.99 to NaN -> /100 -> compounded
    to monthly with trading_calendar.month_end(..., "prod"): the
    resample("ME").prod() VALUES labeled by the last trading day
    present in each month (S2.2), not the calendar month-end.
    """
    df = pd.read_parquet(ensure_cache("french_48_industry_vw_daily.parquet"))
    df = df.replace(-99.99, np.nan)
    df = df / 100.0  # percent -> decimal
    df = df[~df.index.duplicated(keep="first")].sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None).as_unit("ns")
    mret = month_end(1.0 + df, "prod") - 1.0
    mret.index = pd.to_datetime(mret.index).as_unit("ns")
    return mret


def _formation_params(kind: str):
    """(lookback_months, skip_months, vol_window) for a registry kind."""
    if "12_7" in kind:
        lb, skip = 6, 6  # 12-7: months t-12..t-7
    else:
        lb, skip = 11, 1  # 12-1
    # Vol window as coded in the validated sandbox build: rolling 3
    # monthly observations for the "1m" modes, rolling 6 for "3m".
    nwin = 6 if "3m" in kind else 3
    return lb, skip, nwin


def _momentum_book(mret: pd.DataFrame, lb_months: int, skip: int):
    """Plain L/S quintile book.

    Returns (W, plain_ret):
      W -- decision-date weights: W.loc[dt] is the book decided at
           the month-end close dt (longs +0.5 total, shorts -0.5
           total, equal-weight within leg). Includes the final
           month's decision row, which earns outside the sample.
      plain_ret -- holding-month returns: plain_ret.loc[t] is what
           W.loc[prev month-end] earns during month t, computed
           exactly as the sandbox: (mean long - mean short) / 2.

    Formation (recalibration fix, commit 7c88186 -- DO NOT revert):
    mom = mret.shift(skip).rolling(lb). Formation ends at dt-skip;
    the caller holds in dt+1, so the skip is counted exactly once.
    12-1 (lb=11, skip=1): formation dt-11..dt-1, one skipped month
    (dt). 12-7 (lb=6, skip=6): formation dt-11..dt-6 =
    holding-12..holding-7.
    """
    mom = mret.shift(skip).rolling(lb_months).apply(lambda x: np.prod(1 + x) - 1, raw=True)
    first_ok = mret.index[0] + pd.DateOffset(months=lb_months + skip + 2)
    weights = {}
    rets = {}
    idx = mret.index
    for i, dt in enumerate(idx):
        if dt < first_ok:
            continue
        row = mom.loc[dt].dropna()
        if len(row) < MIN_INDUSTRIES:
            continue
        lo = row.quantile(0.2)
        hi = row.quantile(0.8)
        longs = row[row >= hi].index
        shorts = row[row <= lo].index
        w = pd.Series(0.0, index=mret.columns)
        w[longs] = 0.5 / len(longs)
        w[shorts] = -0.5 / len(shorts)
        weights[dt] = w
        if i + 1 < len(idx):
            nxt = idx[i + 1]
            rets[nxt] = float((mret.loc[nxt, longs].mean() - mret.loc[nxt, shorts].mean()) / 2.0)
    W = pd.DataFrame(weights).T.reindex(columns=mret.columns)
    return W, pd.Series(rets)


def _vol_scale(plain: pd.Series, nwin: int) -> pd.Series:
    """Barroso-Santa-Clara scale on the plain book (sandbox verbatim).

    vol = rolling(nwin) std of plain monthly returns x sqrt(12);
    scale = clip(0.12 / vol, max 3.0). Indexed by holding month:
    scale.loc[t] is computed from plain returns through t.
    """
    vol = plain.rolling(nwin).std() * np.sqrt(12)
    vol = vol.reindex(plain.index).ffill()
    return (SIGMA_TARGET / vol).clip(upper=3.0)


def _build(kind: str):
    """Full pipeline for one kind. Returns (B, X, ret, equity)."""
    mret = _load_industries()
    lb, skip, nwin = _formation_params(kind)
    W, plain = _momentum_book(mret, lb, skip)
    plain = plain.dropna()

    if kind.startswith("plain"):
        ret = plain
        B = W
    else:
        scale = _vol_scale(plain, nwin)
        # Sandbox timing: ret[t] = scale.shift(1).fillna(1.0)[t] *
        # plain[t]. The multiplier for holding month t is the scale
        # at its DECISION month-end (t-1), so the decision weights
        # are B[dt] = W[dt] * scale[dt] (1.0 where scale is not yet
        # defined). No lookahead: scale[dt] uses plain returns
        # through dt, all realized by dt's close.
        mult = scale.shift(1).fillna(1.0)
        ret = (mult * plain).dropna()
        factors = pd.Series(
            {dt: (float(scale.loc[dt]) if dt in scale.index and pd.notna(scale.loc[dt]) else 1.0) for dt in W.index}
        )
        B = W.mul(factors, axis=0)

    X = (1.0 + mret).reindex(B.index).fillna(1.0)
    equity = (1.0 + ret).cumprod()
    return B, X, ret, equity


# ============================================================
# RISK-MANAGED INDUSTRY MOMENTUM MODE REGISTRY (4 modes)
# ============================================================
INDMOMRM_MODE_REGISTRY = {
    "indmom_plain_12_1": {
        "label": "Plain 12-1 industry momentum L/S (top/bottom quintile)",
        "kind": "plain_12_1",
        "tickers": {"universe": "french48"},
        "citation": "Grobys et al. (2018) baseline.",
    },
    "indmom_rm_12_1": {
        "label": "Risk-managed 12-1 (1m vol estimator, 12% target)",
        "kind": "rm_12_1_1m",
        "tickers": {"universe": "french48"},
        "citation": "Barroso-Santa-Clara scaling on industry momentum.",
    },
    "indmom_rm_12_1_3m": {
        "label": "Risk-managed 12-1 (3m vol estimator)",
        "kind": "rm_12_1_3m",
        "tickers": {"universe": "french48"},
        "citation": "Robustness across vol windows.",
    },
    "indmom_rm_12_7": {
        "label": "Risk-managed Novy-Marx 12-7 (1m vol estimator)",
        "kind": "rm_12_7_1m",
        "tickers": {"universe": "french48"},
        "citation": "Novy-Marx (2012) intermediate momentum variant.",
    },
}

MODE_REGISTRY = INDMOMRM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"IndMomRm": ["indmom_plain_12_1", "indmom_rm_12_1", "indmom_rm_12_1_3m", "indmom_rm_12_7"]}


@dataclass
class IndMomRmResults:
    B: pd.DataFrame  # monthly decision weights (48 industries)
    X: pd.DataFrame  # monthly price relatives, same index as B
    equity: pd.Series  # holding-month equity (sandbox convention)
    returns: pd.Series  # holding-month portfolio returns
    weights: pd.DataFrame = None  # real decision weights (== B)


class IndMomRm(Algo):
    """Grobys et al. (2018) risk-managed industry momentum."""

    # Self-loading: run() ignores the runner's panel and loads its
    # own French industry data via ensure_cache.
    SELF_LOADING = True

    def __init__(self, kind: str = "rm_12_1_1m", mode: str = "indmom_rm_12_1", config: dict = None, **kwargs):
        super().__init__(min_history_days=365, **kwargs)
        self.kind = kind
        self.mode = mode
        self.config = config if config is not None else {}

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IndMomRm":
        key = mode if mode in INDMOMRM_MODE_REGISTRY else mode.lower()
        if key not in INDMOMRM_MODE_REGISTRY:
            raise ValueError(f"Unknown indmomrm mode: {mode}")
        cfg = INDMOMRM_MODE_REGISTRY[key].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return IndMomRm(kind=cfg["kind"], mode=key, config=cfg, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> IndMomRmResults:
        B, X, ret, equity = _build(self.kind)
        return IndMomRmResults(B=B, X=X, equity=equity, returns=ret, weights=B)


__all__ = ["IndMomRm", "INDMOMRM_MODE_REGISTRY", "IndMomRmResults", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    # Canonical definitions, proposal #34 (monthly equity: sqrt(12) vol basis
    # already applied inside perf_stats; only Sharpe changes to CAGR/Vol)
    s = perf_stats(equity)
    cagr = float(s["CAGR"])
    sharpe = float(s["Sharpe"])
    dd = float(s["MaxDD"])
    skew = float(r.skew())
    return cagr, sharpe, dd, skew


def _optionality(ret: pd.Series):
    """Daniel-Moskowitz style: beta in up vs down markets (SPY proxy).

    SPY monthly returns are built on last-trading-day labels
    (month_end on closes) and aligned to `ret` by calendar-month
    period -- French and SPY last trading days differ in some
    months, so an exact-date join would drop them.
    """
    px = pd.read_csv(ensure_cache("taa_prices.csv"), usecols=["Date", "SPY"], parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px.index = pd.to_datetime(px.index).tz_localize(None).as_unit("ns")
    spy_me = month_end(px["SPY"], "last")
    mkt = spy_me.pct_change(fill_method=None)
    df = pd.DataFrame(
        {
            "r": pd.Series(ret.values, index=ret.index.to_period("M")),
            "m": pd.Series(mkt.values, index=mkt.index.to_period("M")),
        }
    ).dropna()
    up = df[df["m"] > 0]
    dn = df[df["m"] <= 0]
    bu = np.polyfit(up["m"], up["r"], 1)[0] if len(up) > 12 else np.nan
    bd = np.polyfit(dn["m"], dn["r"], 1)[0] if len(dn) > 12 else np.nan
    return bu, bd


if __name__ == "__main__":
    for _mname in INDMOMRM_MODE_REGISTRY:
        _algo = IndMomRm.from_registry(_mname)
        _out = _algo.run()
        _c, _s, _d, _sk = _stats(_out.equity)
        _bu, _bd = _optionality(_out.returns)
        print(
            f"{_mname}: CAGR {_c:6.2%}  Sharpe {_s:5.2f}  "
            f"MaxDD {_d:7.2%}  skew {_sk:6.2f}  beta_up {_bu:5.2f} "
            f"beta_dn {_bd:5.2f}  ({_out.equity.index[0].date()} -> "
            f"{_out.equity.index[-1].date()})"
        )
    print("paper: risk-managed Sharpe > plain; betas ~ 0 both ways (no optionality).")
