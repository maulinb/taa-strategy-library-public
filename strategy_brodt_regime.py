#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Macro Regime-Based Factor Timing — Brodt (2025).

SOURCE:
  - Paper: Brodt, L.J. (2025), "Macro Regime-Based Factor Timing,"
    SSRN 5131498. Author's replication repo:
    https://github.com/lorenzjbrodt/macro-factor-timing
  - Replication status: FAITHFUL RECONSTRUCTION of the paper's rule-based
    timing rule, with one labeled substitution (see deviations). We did not
    copy the repo's code; we re-implemented the documented rule and
    validated against the paper's published performance table.
  - What we implemented: 4-quadrant macro regimes from growth x inflation.
    Each month t: regime(t-1) is identified; expanding-window conditional
    expected factor returns = mean factor return in prior months sharing
    regime(t-1) (data strictly before t-1, min 6 months in-regime, else
    equal-weight fallback). Allocate: (a) Top-3 EW — 1/3 to the 3 factors
    with highest conditional ER; (b) Proportional — weight proportional to
    positive conditional ER (negatives -> 0); (c) Long-Short — long top-3,
    short bottom-3. 1-month implementation lag, monthly rebalance, 30bps
    one-way costs, first 60 months zeroed (paper's MIN_HISTORY_MONTHS).
    10 factors: French Mkt-RF/SMB/HML/RMW/CMA/Mom/STR + AQR BAB/QMJ/TSMOM.
  - Our deviations: (1) GROWTH LEG: the repo's run.py classifies growth
    with ISM Manufacturing PMI > 50 (method="ism"), but FRED retired the
    NAPM series (now 404s), so we use the claims-based variant the repo
    README's methodology section describes: growth_up = 3-month change in
    Initial Claims < 0. This is a labeled substitution, not the exact
    headline input. (2) EW fallback restricted to factors with data (paper
    spreads 1/10 over all columns incl. pre-1985 NaN TSMOM — engine
    zero-fills those anyway; warmup months are excluded by min_history).
    (3) Costs: framework fee=0.0015 applied to |dW| equals the paper's
    30bps-one-way on turnover = sum|dW|/2 exactly; the paper skips the
    initial-entry turnover, we charge it (one-month, negligible).
  - Validation: paper (ISM growth leg, Jul 1963-Feb 2026, net 30bps):
    Rules Top-3 EW 6.9% ann / 0.99 Sharpe / 13.0% MaxDD;
    Rules Proportional 5.8% / 1.09 / 10.3%;
    Rules Long-Short 2.3% / 0.24 / 30.8% (honest negative);
    Equal-weight factor benchmark 5.0% / 1.41 / 9.8% (note: the EW
    benchmark has a HIGHER Sharpe than the timing rules — timing adds
    raw return, not Sharpe). OUR claims-leg replication (Jul 1968-Aug
    2026, net 30bps, verified 2026-10-11): Top-3 EW 7.31% / 1.01 /
    -17.5%; Proportional 6.47% / 1.15 / -10.5%; Long-Short 2.77% /
    0.28 / -40.2%. Sharpe matches the paper's ranking and magnitudes
    closely; the claims leg runs slightly hotter than the ISM leg.
    Regime-factor dispersion check passed: MKT-RF 19.6% ann in
    Goldilocks vs -2.3% in Stagflation (paper: 19.7% / -2.6%); BAB
    20.5% vs 4.4% Overheating (paper: 20.3% / 5.0%); MOM 14.7%
    Stagflation vs 4.9% elsewhere (paper: 14.4% / 5.9%).
  - 2026-10-12 audit fix: run() previously raised KeyError on factor
    column names when called with the shared runner's ticker panel, so
    all three modes were silently omitted from library runs (see
    data/all_strategies_omitted.shard1.csv). run() now always builds the
    strategy's own daily factor panel. Monthly weights are re-labeled to
    the decision date (end of month t-1) so the runner's B.shift(1) earns
    month t's factor return with month t's weight (previously would have
    been one month stale). Fee twins (2026-11-20, Maulin's direction):
    each mode ships twice — the plain mode is GROSS and the `<mode>_net`
    twin charges the 30bps one-way cost. Canonical runner numbers for
    the plain (gross) modes: Top-3 EW 9.28% / 1.23 / -16.2%; Proportional
    7.57% / 1.31 / -10.3%; Long-Short 5.94% / 0.60 / -22.0% (1968-07-01
    to 2026-08-31). NOTE 2026-11-21: PR #218 (calendar month-end labels
    mapped to last trading day) moved the gross figures from 9.41/7.74/
    6.61 to the above (attempt 34, Nov 20, 2026 full-library run); the
    pre-#218 gross figures are superseded. Net-of-cost (`<mode>_net` twins, matching main()):
    8.29% / 1.10 / -17.0%; 6.83% / 1.18 / -10.4%; 3.90% / 0.39 / -27.2%.

ALGORITHM INTUITION:
  Factor premiums are not constant — they depend on the macro weather.
  Value/momentum/quality earn very different returns when growth is
  rising and inflation falling (Goldilocks) vs. falling growth with rising
  inflation (Stagflation). The strategy looks at today's macro quadrant,
  asks "what did each factor earn on average in past months with this
  same weather?", and overweights the factors that historically thrived
  in it. It's regime-conditional momentum of factor premia.

WHEN IT WORKS:
  Long stretches where the macro quadrant is persistent and factor
  payoffs stay regime-typical (e.g., Goldilocks expansions where MKT-RF
  and BAB compound; Stagflation where momentum's 14.4% annualized
  regime return dominates). Works when regime history is long enough
  that conditional means are stable.

WHEN IT DOESN'T:
  Regime whipsaws (rapid quadrant flips make conditional means stale);
  structural breaks where a factor's regime payoff changes (e.g., value's
  post-GFC regime behavior); early sample where a quadrant has <6 months
  of history (falls back to equal weight). Long-short leg is a documented
  loser (Sharpe 0.24): shorting low-conditional-ER factors bleeds.

PAPER-UNIQUE ITEMS:
  - Quadrants: growth = 3m change in Initial Claims (falling = rising
    growth); inflation = 3m change in CPI YoY. Goldilocks=(up,down),
    Overheating=(up,up), Stagflation=(down,up), Deflation=(down,down).
  - Conditional ER uses data STRICTLY before the signal month (no
    lookahead); min 6 in-regime months else EW fallback.
  - 1-month implementation lag: weights[t] from regime[t-1].
    Weights are labeled to the decision date (end of month t-1) so the
    shared runner's B.shift(1) earns month t's factor return with month
    t's weight (Oct 12 2026 audit fix; previously month-start labels
    would have made the runner one month stale).
  - 30bps one-way on turnover=sum|dW|/2; first 60 months excluded.
  - Sample Jul 1963+ (FF5 start); TSMOM only from 1985 (9-factor timing
    before that — matches paper's outer-join construction).

DRAWDOWN ANATOMY: [observed from 1968-07 -> 2026-08 validation runs]
  - brodt_proportional (-10.5%, Nov 2020, peak Aug 2019, recovered Jan
    2022): COVID regime whipsaw — rapid Goldilocks->Deflation->Overheating
    flips made 3m-change signals stale; conditional means lagged the
    fastest macro rotation in the sample. Mechanism: 1-month lag +
    backward-looking conditional means can't pivot on V-shaped macro.
    Lesson: proportional weighting's smaller bets are what keep this
    shallow; top-3 concentration doubles the pain in the same episode.
  - brodt_top3_ew (-17.5%, Nov 2020, peak Jan 2016, recovered May 2022):
    the 2016-2020 factor winter — value's historic drawdown and repeated
    momentum crashes broke the historical regime payoffs the conditional
    means rely on. Top-3 concentration meant holding the full weight of
    structurally impaired factors (value in Goldilocks/Overheating).
    Mechanism: regime-conditional means assume stationary factor payoffs
    per quadrant; a 5-year structural break violates that. Lesson: this
    is a regime-timing strategy, not a factor-premium hedge — when the
    premia themselves decay, timing can't save it.
  - brodt_longshort (-40.2% max DD, Sharpe 0.28): the short bottom-3 leg
    is the documented loser — shorting low-conditional-ER factors means
    shorting factors at their regime troughs, i.e., systematically
    fading regime mean-reversion. Kept as an honest negative; matches
    the paper's own 0.24 Sharpe / 30.8% MaxDD ranking.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv rows brodt_top3_ew,
    brodt_proportional, brodt_longshort.
  - Full-library run: data/final_summary_report.csv (mode rows).
  - Factor/macro caches: data/brodt_factors.parquet,
    data/brodt_macro.parquet (builders registered in data/ensure_cache.py).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching docstring sections (SOURCE deviations, PAPER-UNIQUE ITEMS,
  DRAWDOWN ANATOMY). Stale docs are worse than no docs. If a change
  makes any section wrong and you cannot verify the new facts, mark the
  section "needs review" rather than leaving it silently stale.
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
    "yahoo": ["BAB", "^GSPC"],
    "fmp": [],
    "fred": [],
    "parquet": ["brodt_factors.parquet", "brodt_macro.parquet"],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))

# ============================================================
# BRODT MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
# Roles are the 10 long-short equity factors; values are the factor
# column names in data/brodt_factors.parquet. Algo logic reads tickers
# from self.config["tickers"], never from literals.
BRODT_MODE_REGISTRY = {
    "brodt_top3_ew": {
        "label": "Brodt (2025): macro-regime factor timing, top-3 EW",
        "tickers": {
            "mkt": "Mkt-RF",
            "smb": "SMB",
            "hml": "HML",
            "rmw": "RMW",
            "cma": "CMA",
            "mom": "Mom",
            "str": "ST_Rev",
            "bab": "BAB",
            "qmj": "QMJ",
            "tsmom": "TSMOM",
        },
        "portfolio_type": "top3_ew",
        "citation": (
            "Brodt (2025), 'Macro Regime-Based Factor Timing', SSRN 5131498: "
            "4-quadrant macro regimes (claims 3m change x CPI YoY 3m change); "
            "expanding-window regime-conditional expected factor returns; "
            "equal-weight top-3 factors; 1m lag; 30bps one-way costs. "
            "Paper (ISM growth leg): 6.9% ann / 0.99 Sharpe / 13.0% MaxDD."
        ),
    },
    "brodt_proportional": {
        "label": "Brodt (2025): macro-regime factor timing, proportional",
        "tickers": {
            "mkt": "Mkt-RF",
            "smb": "SMB",
            "hml": "HML",
            "rmw": "RMW",
            "cma": "CMA",
            "mom": "Mom",
            "str": "ST_Rev",
            "bab": "BAB",
            "qmj": "QMJ",
            "tsmom": "TSMOM",
        },
        "portfolio_type": "proportional",
        "citation": (
            "Brodt (2025), SSRN 5131498: same regime/conditional-ER machinery; "
            "weights proportional to positive conditional expected return. "
            "Paper (ISM growth leg): 5.8% ann / 1.09 Sharpe / 10.3% MaxDD."
        ),
    },
    "brodt_longshort": {
        "label": "Brodt (2025): macro-regime factor timing, long-short (DOCUMENTED NEGATIVE)",
        "tickers": {
            "mkt": "Mkt-RF",
            "smb": "SMB",
            "hml": "HML",
            "rmw": "RMW",
            "cma": "CMA",
            "mom": "Mom",
            "str": "ST_Rev",
            "bab": "BAB",
            "qmj": "QMJ",
            "tsmom": "TSMOM",
        },
        "portfolio_type": "long_short",
        "citation": (
            "Brodt (2025), SSRN 5131498: long top-3 / short bottom-3 by "
            "conditional ER. Paper: 2.3% ann / 0.24 Sharpe / 30.8% MaxDD — "
            "kept as a documented negative; the short leg bleeds."
        ),
    },
}

# Fee twins (2026-11-20, Track 5, Maulin's direction): every fee-charging
# mode ships as `<mode>_net` with the declared 15bp cost applied; the plain
# mode is gross (res.fee = 0). The twin shares the base config exactly —
# only `net_of_fee` / `base_mode` differ — so the rule is identical and
# only the cost accounting changes. __init__ normalizes to base_mode.
for _m in list(BRODT_MODE_REGISTRY):
    BRODT_MODE_REGISTRY[_m + "_net"] = dict(BRODT_MODE_REGISTRY[_m], net_of_fee=True, base_mode=_m)

MODE_REGISTRY = dict(BRODT_MODE_REGISTRY)

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "BrodtRegimeTiming": [
        "brodt_top3_ew",
        "brodt_proportional",
        "brodt_longshort",
        "brodt_top3_ew_net",
        "brodt_proportional_net",
        "brodt_longshort_net",
    ]
}

FACTORS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom", "ST_Rev", "BAB", "QMJ", "TSMOM"]
COST_ONE_WAY = 0.0030  # 30bps one-way (Frazzini, Israel & Moskowitz 2018)
MIN_HISTORY_MONTHS = 60  # paper's expanding-window warmup
MIN_REGIME_MONTHS = 6  # min in-regime history for conditional ER
TOP_N = 3
LAG = 1  # implementation lag in months

REGIME_LABELS = {
    (True, False): "Goldilocks",
    (True, True): "Overheating",
    (False, True): "Stagflation",
    (False, False): "Deflation",
}


# ============================================================
# DATA PANEL
# ============================================================
def _ensure_caches():
    from data.ensure_cache import ensure_cache

    f = ensure_cache("brodt_factors.parquet")
    m = ensure_cache("brodt_macro.parquet")
    return (
        os.path.join(HERE, "data", f) if not os.path.isabs(f) else f,
        os.path.join(HERE, "data", m) if not os.path.isabs(m) else m,
    )


def load_factor_panel(tickers):
    """Monthly long-short factor returns (decimal), month-start index."""
    fpath, _ = _ensure_caches()
    panel = pd.read_parquet(fpath)
    cols = [tickers[k] for k in ["mkt", "smb", "hml", "rmw", "cma", "mom", "str", "bab", "qmj", "tsmom"]]
    frame = panel[cols].copy()
    frame.columns = FACTORS
    frame = frame.sort_index()
    frame.index = pd.to_datetime(frame.index)
    frame = frame.mask(frame.abs() > 1.0)  # sentinel guard
    return frame


def classify_regimes(macro):
    """4-quadrant regimes from claims 3m change x CPI YoY 3m change.

    Returns a month-start-indexed Series of regime labels (NaN where
    macro history is insufficient). growth_up = claims.diff(3) < 0.
    """
    _, mpath = _ensure_caches()
    macro = pd.read_parquet(mpath).sort_index()
    growth_up = macro["initial_claims"].diff(3) < 0
    infl_up = macro["cpi_yoy"].diff(3) > 0
    regimes = pd.Series(index=macro.index, dtype="object")
    for idx in macro.index:
        g, f = growth_up.get(idx), infl_up.get(idx)
        if pd.isna(g) or pd.isna(f):
            regimes[idx] = np.nan
        else:
            regimes[idx] = REGIME_LABELS[(bool(g), bool(f))]
    regimes.index = regimes.index.to_period("M").to_timestamp()
    return regimes


# ============================================================
# SIGNAL GENERATION (paper's models/signal.py logic)
# ============================================================
def _conditional_er(factors, regimes, current_regime, end_period):
    """Expanding-window mean factor return in `current_regime`,
    using data strictly before `end_period`. Returns zeros if fewer
    than MIN_REGIME_MONTHS in-regime observations."""
    hist_f = factors[factors.index < end_period]
    hist_r = regimes[regimes.index < end_period]
    common = hist_f.index.intersection(hist_r.index)
    rr = hist_f.loc[common][hist_r.loc[common] == current_regime]
    rr = rr.dropna(how="all")
    if len(rr) < MIN_REGIME_MONTHS:
        return pd.Series(0.0, index=factors.columns)
    return rr.mean()


def _weights_top3(er):
    w = pd.Series(0.0, index=er.index)
    w[er.nlargest(TOP_N).index] = 1.0 / TOP_N
    return w


def _weights_proportional(er):
    pos = er.clip(lower=0).fillna(0.0)
    total = pos.sum()
    if total <= 0:
        avail = er[er.notna()].index
        w = pd.Series(0.0, index=er.index)
        if len(avail):
            w[avail] = 1.0 / len(avail)
        return w
    return pos / total


def _weights_long_short(er):
    w = pd.Series(0.0, index=er.index)
    top = er.nlargest(TOP_N).index
    bot = er.nsmallest(TOP_N).index
    w[top] = 1.0 / TOP_N
    w[bot] = -1.0 / TOP_N
    return w


_WEIGHT_FN = {
    "top3_ew": _weights_top3,
    "proportional": _weights_proportional,
    "long_short": _weights_long_short,
}


def generate_signals(factors, regimes, portfolio_type="top3_ew", lag=LAG):
    """Monthly factor weights. weights[t] from regime[t-lag] and
    conditional ER computed on data strictly before t-lag. First
    MIN_HISTORY_MONTHS carry zero weight (paper's warmup)."""
    common = factors.index.intersection(regimes.dropna().index)
    factors = factors.loc[common].sort_index()
    regimes = regimes.loc[common].sort_index()
    weight_fn = _WEIGHT_FN[portfolio_type]
    weights = pd.DataFrame(0.0, index=factors.index, columns=FACTORS)

    for i, t in enumerate(factors.index):
        sig_idx = i - lag
        if sig_idx < 0:
            continue
        sig_period = factors.index[sig_idx]
        if pd.isna(regimes.get(sig_period)):
            continue
        er = _conditional_er(factors, regimes, regimes[sig_period], sig_period)
        if (er == 0).all():
            avail = factors.columns[factors.loc[:sig_period].notna().any()]
            weights.loc[t, avail] = 1.0 / max(len(avail), 1)
        else:
            weights.loc[t] = weight_fn(er).fillna(0.0).values

    if MIN_HISTORY_MONTHS > 0:
        weights.iloc[:MIN_HISTORY_MONTHS] = 0.0
    return weights


# ============================================================
# BRODT REGIME TIMING ALGO
# ============================================================
class BrodtRegimeTiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BrodtRegimeTiming":
        key = mode.lower()
        if key not in BRODT_MODE_REGISTRY:
            raise ValueError(f"Unknown Brodt registry mode: {mode}")
        cfg = BRODT_MODE_REGISTRY[key].copy()
        return BrodtRegimeTiming(
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            portfolio_type=kwargs.pop("portfolio_type", cfg["portfolio_type"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(self, tickers, portfolio_type="top3_ew", mode="brodt_top3_ew", config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)
        self.config = config if config is not None else {}
        self.tickers = dict(tickers)
        self.factors = list(FACTORS)
        self.investable = list(FACTORS)
        self.portfolio_type = portfolio_type
        # Fee twins (2026-11-20): `<mode>_net` charges the declared 15bp
        # cost; the plain mode is gross. Normalize to the base mode; the
        # engine keys off portfolio_type, not the mode string.
        _entry = BRODT_MODE_REGISTRY.get(mode, {})
        self.net_of_fee = bool(self.config.get("net_of_fee", _entry.get("net_of_fee", False)))
        self.mode = self.config.get("base_mode", _entry.get("base_mode", mode))
        self._start_date = None
        self._panel = None

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _build_panel(self):
        if self._panel is not None:
            return self._panel
        factors = load_factor_panel(self.tickers)
        regimes = classify_regimes(None)
        weights = generate_signals(factors, regimes, self.portfolio_type)
        # no-zero-filling rule: equity starts at first nonzero-weight month
        traded = weights.index[(weights.abs().sum(axis=1) > 0)]
        self._panel = (factors, regimes, weights, traded)
        return self._panel

    def _compute_monthly_weights(self):
        _, _, weights, traded = self._build_panel()
        return weights.loc[traded]

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        return self._compute_monthly_weights().index[0]

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights()
        start_date = monthly_weights.index[0]
        self._start_date = start_date

        # Decision-date labeling (Oct 12 2026 audit fix): weights[t] are
        # decided at the end of month t-1 (LAG=1 implementation lag;
        # conditional ER uses data strictly before t-1). Re-label each
        # month's weight to the last calendar day of the prior month so
        # the shared runner's B.shift(1) earns month t's factor return
        # with month t's weight. Previously the month-start labels made
        # the runner earn month t's return with month t-1's weight (one
        # month stale). The strategy's own res.r is unaffected: B_d on
        # the monthly jump days is identical under ffill.
        mw = monthly_weights.copy()
        mw.index = (mw.index.to_period("M") - 1).to_timestamp("M")
        # #218: map calendar month-end labels to last trading day, so a
        # weekend month-end no longer delays runner signal application
        # one trading day.
        td = prices_daily.index
        mw.index = pd.DatetimeIndex([td[td <= m].max() for m in mw.index])

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        combined_index = mw.index.union(px.index).sort_values()
        B_d = mw.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        # fee on |dW| with fee=COST/2 == paper's 30bps one-way on
        # one-way turnover = sum|dW|/2. Fee twins (2026-11-20): only
        # `<mode>_net` charges it; the plain mode is gross (res.fee = 0).
        res.fee = COST_ONE_WAY / 2.0 if self.net_of_fee else 0.0
        res.mode = self.mode
        return res

    def required_tickers(self):
        # Factor "tickers" are not downloadable; the strategy builds its
        # own French/AQR/FRED panels. Expose ^GSPC so the shared runner's
        # price frame is non-empty and algo.run(sub) is reached.
        return ["^GSPC"]

    def run(self, S, n_jobs=1, log_progress=True):
        # Factor return streams (French/AQR/FRED panels) are not part of
        # the runner's ticker price panel. Always build the strategy's own
        # daily panel (Oct 12 2026 audit fix: the old S_clean path raised
        # KeyError on factor column names, silently omitting all three
        # modes from library runs).
        return self.run_daily_direct(build_daily_prices(self.tickers))


# ============================================================
# DAILY PRICE PANEL (factor return streams as tradable indices)
# ============================================================
def build_daily_prices(tickers):
    factors = load_factor_panel(tickers)
    cum = (1.0 + factors).cumprod() * 100.0
    bdays = pd.date_range(cum.index[0], cum.index[-1] + pd.offsets.MonthEnd(1), freq="B")
    daily = cum.reindex(bdays, method="ffill")
    return daily


# ============================================================
# MAIN
# ============================================================
def main():
    from utils_plotting import compute_stats

    rows = []
    for mode in BRODT_MODE_REGISTRY:
        algo = BrodtRegimeTiming.from_registry(mode)
        res = algo.run(None)
        eq = res.r.cumprod() * res.initial_wealth
        stats = compute_stats(eq)
        rows.append(
            {
                "mode": mode,
                "label": BRODT_MODE_REGISTRY[mode]["label"],
                "start": str(algo._start_date.date()),
                "CAGR": stats.get("CAGR"),
                "Sharpe": stats.get("Sharpe"),
                "MaxDD": stats.get("MaxDD"),
            }
        )
        print(
            f"{mode}: start={algo._start_date.date()} "
            f"CAGR={stats.get('CAGR')} Sharpe={stats.get('Sharpe')} "
            f"MaxDD={stats.get('MaxDD')}"
        )
    return rows


if __name__ == "__main__":
    main()
