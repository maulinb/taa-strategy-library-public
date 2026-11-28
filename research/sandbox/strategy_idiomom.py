#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RESIDUAL (IDIOSYNCRATIC) MOMENTUM — Blitz, Huij & Martens (2011) on
S&P 500 point-in-time members.

Academic basis: David Blitz, Joop Huij & Martin Martens (2011),
"Residual Momentum", Journal of Empirical Finance 18(3), pp. 506-521.
The paper decomposes stock returns with the Fama-French 3-factor model
and ranks stocks on their RESIDUAL return — the part unexplained by
market/size/value. Finding: residual momentum earns roughly the same
return as conventional total-return momentum but with about HALF the
volatility — i.e. roughly DOUBLE the Sharpe ratio — and markedly lower
crash risk, because total-return momentum inadvertently loads on
time-varying factor premia and market beta (the source of momentum
crashes when the market reverses). A 2017 revisit (Huij & Lansdorp)
confirms the result is robust across global universes and out-of-sample.

SOURCE:
  - Paper: Blitz, Huij & Martens (2011), "Residual Momentum", Journal
    of Empirical Finance 18(3), 506-521.
  - Status: verified rules via the paper's procedure as documented in
    Kakushadze & Serur (2018) §3.7 (36-month FF3 time-series regression
    -> 12-month formation residuals -> risk-adjusted residual return).
  - What we implemented: at each month-end t, per stock: OLS of monthly
    EXCESS returns on FF3 over the 36 months ending at t-2; residuals
    over the 12-month formation window [t-13, t-2] (most recent month
    skipped, matching the reversal-avoidance convention); signal =
    mean(residuals) / std(residuals) (risk-adjusted residual return);
    long top decile (~50 stocks) or top 30, equal weight, monthly
    rebalance. CAPM variant: regression on market excess only.
  - Our deviations: (D1) Universe is S&P 500 PIT large-caps (paper:
    broad US CRSP). (D2) Paper's headline strategy is long-SHORT
    (top/bottom residual deciles); we implement long-only variants per
    build spec — the long-short analog is documented but not built
    (see D3 below... actually the longshort mode IS included for the
    FF3 variant as the faithful paper analog). (D3) Long-only legs keep
    full market exposure, so the "half the vol" claim applies to the
    long-short spread, not the long-only modes. (D4) Gross of costs.
  - Validation (re-measured 2026-10-15 after #102 _recalculate lookahead
    fix): paper (1926-2009 CRSP, long-short): residual momentum
    ~2x the Sharpe of total-return momentum, ~half the vol, lower crash
    drawdowns. Ours on S&P 500 PIT 1998-03-31 -> 2026-10-09: top10_ff3
    14.32% / 0.69 / -53.02%; top30_ff3 14.59% / 0.71 / -50.35%;
    top10_capm 16.70% / 0.78 / -52.98%; top30_capm 15.57% / 0.75 /
    -52.89%; longshort_ff3 (paper analog, dollar-neutral) 0.70% /
    0.10 / -28.60% vs same-universe 12-1 total-momentum long-short
    ablation -2.47% / -0.18 / -79.02% (re-measured Nov 2026). The
    paper's RELATIVE claims replicate cleanly: residual vol 7.16% vs
    total-mom 13.64% (~half, as claimed), Sharpe 0.10 vs -0.18, MaxDD
    -28.60% vs -79.02%.
    (Ablation fix history: Oct 2026 — ablation momentum corrected from
    11-1 to true 12-1 (P(t-1)/P(t-13)); pre-fix ablation was
    -2.07% / -0.16 / -75.07%. Main residual signal was already correct.)
    But the ABSOLUTE premium is ~zero on this universe/window: the
    residual spread peaked 2000-09-29, never recovered (0.89x of peak
    in Oct 2026), positive in only 49% of rolling 12m windows.
    Cross-sectional momentum long-short is essentially dead money on
    S&P 500 PIT large-caps post-1998 (consistent with the library's
    pead.py documented negative) — the residual construction loses
    less, it does not win. Long-only legs are strong stock pickers
    (15-16.5% CAGR) but carry full market beta.
    (Nov 2026 #42: the 1.43pp drift vs the Oct 15 baseline is NOT the
    month-end conversion — pre/post code are bit-identical on the same
    data on all 5 modes — and the other two commits since the baseline
    (63a70cd SELF_LOADING flag, 5fa559b DATA_SOURCES) are
    result-neutral by construction. The drift predates the month-end
    change and is data vintage: the Oct 15 23:41 panel pull gives
    top10_ff3 14.19% vs the baseline's 13.17%, and the Oct 16 rerun on
    snapshot data gave 13.87% — the baseline's exact pull is not among
    the survivors. No logic change; re-baseline on a frozen snapshot
    to close the gate.)
  - Regression verified: vectorized per-stock OLS matches a manual
    lstsq recomputation exactly (AAPL, 2020-01-31); signal uses data
    only through t-2 (no lookahead).
  - Coverage caveat: the price panel holds ~503 tickers (survivors +
    current members); delisted historical constituents without price
    history cannot be picked, which flatters all stock-picker modes
    (documented data-coverage gap).
  - FF data: data/french_ff5_monthly.parquet (Mkt-RF/SMB/HML/RF,
    1963-07 -> 2026-08, month-start stamps). No download needed.

ALGORITHM INTUITION:
  Bets that the stock-specific (idiosyncratic) component of returns
  exhibits slow information diffusion / underreaction, while the
  factor-driven component is the noisy, crash-prone part of momentum.
  Stripping beta/size/value exposure before ranking isolates the
  behavioural edge from incidental factor bets — the same premium with
  structurally lower volatility and no built-in crash trigger when the
  market turns.

WHEN IT WORKS:
  Factor-rotation regimes that whipsaw raw momentum (2000-02, 2008-09,
  2022): the residual sort stays invested in genuine idiosyncratic
  winners instead of loading the prevailing factor. On this universe
  the spread is positive in only 49% of rolling 12m windows — the
  "works" case is relative (loses far less than raw momentum), not
  absolute.

WHEN IT DOESN'T:
  Strong single-factor melt-ups (e.g. 1999 growth, 2020 mega-cap): raw
  momentum's factor loading PAYS and the residual version lags by
  construction. The long-only modes still carry full market beta, so
  they draw down with the market (GFC -38-44%) — only the long-short
  spread is crash-hedged.

PAPER-UNIQUE ITEMS:
  - 36-month FF3 time-series regression PER STOCK (not a cross-sectional
    factor neutralization); residuals — not alphas — are the signal
    (alpha is not subtracted in the formation window; Kakushadze §3.7).
  - Signal = risk-adjusted residual return: mean / std of the 12
    formation-month residuals (not raw cumulative residual).
  - 1-month skip: both estimation and formation windows end at t-2,
    dodging short-term reversal.
  - The paper's headline comparison is long-short residual vs long-short
    total momentum: same return, half the vol. Our longshort_ff3 mode +
    totalmom_ls ablation reproduce that comparison on our universe.
  - Nov 2026 #42 verdict: month-end conversion result-neutral
    (bit-identical pre/post on the same data, all 5 modes); 63a70cd /
    5fa559b result-neutral by construction; drift vs the Oct 15
    baseline is data vintage (see SOURCE). No logic change in this fix.

DRAWDOWN ANATOMY (longshort_ff3, measured 1998-03-31 -> 2026-10-09,
re-measured Nov 2026):
  - Episode 1 (the MaxDD): peak 2000-09-29, trough 2020-11-10, -28.60%,
    NEVER recovered (0.89x of peak in Oct-2026). Cause: not a crash but
    a 20-year grind — the cross-sectional momentum premium decayed to
    ~zero on large-cap PIT after 2000. Mechanism: post-publication
    crowding/decay plus the coverage gap (delisted losers unshortable);
    the spread earned nothing while grinding sideways. [observed]
    (On the Oct 12 data vintage this episode read peak 2008-01-09,
    trough 2022-01-14, -27.45%, 0.96x of peak — the early-2000s peak
    is vintage-sensitive; the grind itself is not.)
  - Episode 2: peak 1999-01-28, trough 1999-09-13, -10.15%, recovered
    2000-02-15. Cause: 1999 growth melt-up — raw momentum's factor
    loading paid and the residual version lagged by construction.
    Mechanism: factor-neutral ranking holds no growth tilt into a
    single-factor melt-up. [observed]
    (COVID-2020, previously documented here as a -14.02% dip, is far
    shallower on current data: from the Jan-2020 level the spread
    dipped at most -5.3% in 2020 — the crash-hedge property held up
    better than the Oct 12 vintage showed.)
  Lesson: factor-neutralization dampens momentum's left tail (the
  paper's crash claim holds: -28.60% vs ablation -79.02%) but cannot
  manufacture a premium where none exists — on this universe the
  residual spread is capital preservation vs total momentum, not
  alpha.
  (Long-only modes' drawdowns mirror the market: GFC -47-54%,
  COVID -30-33% — full beta, no hedge.)

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: run `python3 strategy_idiomom.py` (validation
    output below, incl. the total-momentum ablation comparison)
  - Plots: plots/ (dashboard PNGs named by strategy)
  - FF factors: data/french_ff5_monthly.parquet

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

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": ["french_ff5_monthly.parquet", "sp500_prices.parquet"],
    "csv": [],
}

# All caches resolve via data.ensure_cache (repo data dir); the old
# HERE/data/... constants were dead (panels already loaded that way)
# and are removed (Nov 2026 #42).

EST_WIN = 36  # estimation window (months) for the factor regression
FORM_WIN = 12  # formation window (months) for residual averaging
SKIP = 1  # skip the most recent month (reversal avoidance)
MIN_EST = 24  # min valid months required in the estimation window
MIN_FORM = 8  # min valid months required in the formation window


# ============================================================
# MODE REGISTRY
# ============================================================
MODE_REGISTRY = {
    "idiomom_top10_ff3": {
        "label": "Residual momentum (FF3), long top decile (~50 stocks), monthly rebalance",
        "citation": "Blitz, Huij & Martens (2011), JEF 18(3): residual "
        "momentum ~2x Sharpe of total momentum; long leg of "
        "the paper's spread.",
        "tickers": {"cash": None},  # long-only; uninvested weight sits in 0
        "factors": "ff3",
        "n_long": "decile",
        "longshort": False,
    },
    "idiomom_top30_ff3": {
        "label": "Residual momentum (FF3), long top 30, monthly rebalance (concentrated long-only)",
        "citation": "Blitz, Huij & Martens (2011): concentrated long leg of the residual sort.",
        "tickers": {"cash": None},
        "factors": "ff3",
        "n_long": 30,
        "longshort": False,
    },
    "idiomom_top10_capm": {
        "label": "Idiosyncratic momentum (CAPM/market-only residual), long top decile, monthly rebalance",
        "citation": "Blitz, Huij & Martens (2011) variant with market-only "
        "residual (cf. Chaves 2012 idiosyncratic momentum).",
        "tickers": {"cash": None},
        "factors": "capm",
        "n_long": "decile",
        "longshort": False,
    },
    "idiomom_top30_capm": {
        "label": "Idiosyncratic momentum (CAPM), long top 30, monthly rebalance",
        "citation": "Blitz, Huij & Martens (2011) market-residual variant, concentrated long-only.",
        "tickers": {"cash": None},
        "factors": "capm",
        "n_long": 30,
        "longshort": False,
    },
    "idiomom_longshort_ff3": {
        "label": "Residual momentum long/short (FF3): top decile long / "
        "bottom decile short, dollar-neutral — the paper's "
        "headline construction",
        "citation": "Blitz, Huij & Martens (2011), Tables 2-3: residual "
        "momentum long-short ~2x Sharpe of total-return "
        "momentum, ~half the vol.",
        "tickers": {"cash": None},  # dollar-neutral; no cash leg
        "factors": "ff3",
        "n_long": "decile",
        "longshort": True,
    },
}


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panels():
    if "panels" in _panel_cache:
        return _panel_cache["panels"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    px.columns = [c.replace(".", "-") for c in px.columns]
    ff = pd.read_parquet(ensure_cache("french_ff5_monthly.parquet")).sort_index()
    # FF file is month-start stamped; align to month-end periods.
    ff_p = ff.copy()
    ff_p.index = pd.PeriodIndex(ff.index, freq="M")
    _panel_cache["panels"] = (px, ff_p)
    return _panel_cache["panels"]


# ============================================================
# STRATEGY
# ============================================================
class IdioMomAlgo(Algo):
    PRICE_TYPE = "absolute"
    # run() ignores the runner panel and loads sp500/FF caches itself. Its only
    # discovered "ticker" was the FF "RF" column (= Regions Financial on Yahoo);
    # declare it so the runner gives it a SPY placeholder panel (Oct 15 2026).
    SELF_LOADING = True

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IdioMomAlgo":
        key = mode.lower()
        if key not in MODE_REGISTRY:
            raise ValueError(f"Unknown idiomom mode: {mode}")
        cfg = MODE_REGISTRY[key].copy()
        tickers = cfg.pop("tickers")
        return IdioMomAlgo(mode=key, tickers=tickers, **cfg, **kwargs)

    def __init__(
        self,
        mode="idiomom_top10_ff3",
        tickers=None,
        factors="ff3",
        n_long="decile",
        longshort=False,
        index="sp500",
        **kwargs,
    ):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        if factors not in ("ff3", "capm"):
            raise ValueError(f"factors must be 'ff3' or 'capm', got {factors}")
        self.factors = factors
        self.n_long = n_long
        self.longshort = bool(longshort)
        self.index = index
        self.investable = []
        self._diag = {}  # month-end -> dict (n_pit, n_long_names)

    # --------------------------------------------------------
    def _residual_signal(self, px_m, ff_p):
        """Risk-adjusted residual return per stock per month-end.

        Fully vectorized across stocks; strictly causal (all windows end
        at t-SKIP-... i.e. t-2, never touching month t or later).
        """
        months = px_m.index
        r_m = px_m.pct_change(fill_method=None)  # monthly returns
        # Align FF factors (month-start stamps -> PeriodIndex) to month-ends.
        ff_al = ff_p.reindex(pd.PeriodIndex(months, freq="M"))
        rf = ff_al["RF"].to_numpy() / 100.0  # FF file is in %
        f1 = ff_al["Mkt-RF"].to_numpy() / 100.0
        if self.factors == "ff3":
            f2 = ff_al["SMB"].to_numpy() / 100.0
            f3 = ff_al["HML"].to_numpy() / 100.0
            F_all = np.column_stack([np.ones(len(months)), f1, f2, f3])
        else:
            F_all = np.column_stack([np.ones(len(months)), f1])
        R_ex = r_m.to_numpy() - rf[:, None]  # (T, n) excess

        T, n = R_ex.shape
        sig = pd.DataFrame(np.nan, index=months, columns=r_m.columns)

        for i in range(EST_WIN + SKIP, T):
            # estimation window: months [i-EST_WIN-SKIP, i-SKIP)
            e0, e1 = i - EST_WIN - SKIP, i - SKIP
            # formation window: months [i-FORM_WIN-SKIP, i-SKIP)
            f0 = i - FORM_WIN - SKIP
            if np.isnan(F_all[e0:e1]).any():
                continue  # FF factors missing -> no signal this month
            Y = R_ex[e0:e1]  # (36, n)
            X = F_all[e0:e1]  # (36, k)
            k = X.shape[1]
            M = (~np.isnan(Y)).astype(float)
            cnt = M.sum(axis=0)
            ok = cnt >= MIN_EST
            if not ok.any():
                continue
            Yf = np.nan_to_num(Y)
            # Per-stock OLS via stacked normal equations (NaN-aware):
            # XtX[n,k,k] = sum_t M[t,n] X[t,k] X[t,l]
            XtX = np.einsum("tn,tk,tl->nkl", M, X, X)
            XtY = np.einsum("tn,tk,tn->nk", M, X, Yf)
            beta = np.full((n, k), np.nan)
            try:
                beta[ok] = np.linalg.solve(XtX[ok], XtY[ok])
            except np.linalg.LinAlgError:
                # fall back per-stock lstsq for the rare singular case
                for j in np.flatnonzero(ok):
                    b, _, _, _ = np.linalg.lstsq(X[M[:, j] > 0], Yf[M[:, j] > 0, j], rcond=None)
                    beta[j] = b
            # Formation residuals (alpha NOT subtracted — Kakushadze §3.7)
            Yf_f = np.nan_to_num(R_ex[f0:e1])
            Mf = (~np.isnan(R_ex[f0:e1])).astype(float)
            E = Yf_f - np.einsum("tk,nk->tn", F_all[f0:e1], beta)  # (12, n)
            E = np.where(Mf > 0, E, np.nan)
            cntf = (~np.isnan(E)).sum(axis=0)
            okf = (cntf >= MIN_FORM) & ok
            s = np.full(n, np.nan)
            if okf.any():
                with np.errstate(invalid="ignore", divide="ignore"):
                    mu = np.nanmean(E[:, okf], axis=0)
                    sd = np.nanstd(E[:, okf], axis=0, ddof=1)
                    s[okf] = np.where(sd > 0, mu / sd, np.nan)
            sig.iloc[i] = s
        return sig

    def _compute_monthly_weights(self, px_daily):
        px, ff_p = _load_panels()
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index  # last tradable day of each month
        sig_m = self._residual_signal(px_m, ff_p)

        tickers = list(px.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=months, columns=tickers)

        for t in months:
            pit = set(members_on(self.index, t.date()))
            srow = sig_m.loc[t].dropna()
            cand = [c for c in srow.index if c in pit]
            if not cand:
                continue
            ranked = srow.loc[cand].sort_values(ascending=False)
            if self.n_long == "decile":
                n = max(1, len(ranked) // 10)
            else:
                n = min(int(self.n_long), len(ranked))
            top = ranked.head(n).index.tolist()
            w = pd.Series(0.0, index=tickers)
            if self.longshort:
                bot = ranked.tail(n).index.tolist()
                w.loc[top] = 0.5 / len(top)  # dollar-neutral (pead.py A5)
                w.loc[bot] = -0.5 / len(bot)
                self._diag[t] = {"n_pit": len(cand), "n_long": len(top), "n_short": len(bot)}
            else:
                w.loc[top] = 1.0 / len(top)
                self._diag[t] = {"n_pit": len(cand), "n_long": len(top)}
            B.loc[t] = w
        return B

    def compute_valid_start_date(self, prices_daily):
        # Binding constraint: EST_WIN + SKIP months of monthly returns.
        px, _ = _load_panels()
        px_m = month_end(px[px.notna().any(axis=1)], "last")
        # last-tradable-day labels (values unchanged; signal dates must be trading days)
        _td = px[px.notna().any(axis=1)].groupby(px[px.notna().any(axis=1)].index.to_period("M")).tail(1).index
        px_m = px_m.set_axis(px_m.index.to_period("M")).reindex(_td.to_period("M"))
        px_m.index = _td
        months = px_m.index  # last tradable day of each month
        start_m = months[min(EST_WIN + SKIP + 1, len(months) - 1)]
        months_d = month_end(prices_daily[prices_daily.notna().any(axis=1)], "last").index
        return max(start_m, months_d[0])

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # Next-day trades: month-end signal applies from the next trading day.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        px, _ = _load_panels()
        return self.run_daily_direct(px)


def _total_momentum_ls_ablation():
    """Same-universe 12-1 total-return momentum long/short (paper's
    comparison leg): top decile long / bottom decile short, monthly."""
    px, _ = _load_panels()
    px_m = month_end(px[px.notna().any(axis=1)], "last")
    mom = px_m.shift(1) / px_m.shift(13) - 1.0
    # 12-1: P(t-1)/P(t-13) = 12 monthly returns ending one month ago.
    # (Fixed Oct 2026: was shift(12), an 11-1, off-by-one.)
    months = px_m.index
    tickers = list(px.columns)
    B = pd.DataFrame(0.0, index=months, columns=tickers)
    for t in months:
        pit = set(members_on("sp500", t.date()))
        srow = mom.loc[t].dropna()
        cand = [c for c in srow.index if c in pit]
        if len(cand) < 20:
            continue
        ranked = srow.loc[cand].sort_values(ascending=False)
        n = max(1, len(ranked) // 10)
        w = pd.Series(0.0, index=tickers)
        w.loc[ranked.head(n).index] = 0.5 / n
        w.loc[ranked.tail(n).index] = -0.5 / n
        B.loc[t] = w
    return B, px


def main():
    from utils_plotting import compute_stats

    print("=" * 72)
    print("RESIDUAL MOMENTUM — validation vs Blitz, Huij & Martens (2011)")
    print("Paper (long-short, 1926-2009): residual momentum ~2x Sharpe of")
    print("total-return momentum, ~half the vol, lower crash risk.")
    print("=" * 72)
    for mode in MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = IdioMomAlgo.from_registry(mode)
        res = algo.run(None)
        eq = res.equity
        stats = compute_stats(eq)
        B = res.B
        assert not B.isna().any().any(), "NaN weights found!"
        diag = algo._diag
        avg_names = np.mean([d["n_long"] for d in diag.values()]) if diag else float("nan")
        avg_pit = np.mean([d["n_pit"] for d in diag.values()]) if diag else float("nan")
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}  avg pit {avg_pit:.0f}  "
            f"avg longs {avg_names:.1f}  NaN-check OK",
            flush=True,
        )
    # Paper's headline comparison: residual LS vs total-momentum LS.
    print("\n--- ablation: 12-1 total-return momentum long/short (paper's comparison leg) ---", flush=True)
    B_m, px = _total_momentum_ls_ablation()
    algo = IdioMomAlgo.from_registry("idiomom_longshort_ff3")
    start = algo.compute_valid_start_date(px)
    pxs = px.loc[start:].sort_index()
    X_d = pxs.pct_change(fill_method=None).add(1.0).fillna(1.0)
    B_d = B_m.reindex(pxs.index).ffill().fillna(0.0).reindex(columns=list(px.columns))
    res = AlgoResult(X_d, B_d)
    stats = compute_stats(res.equity)
    print(
        f"  {res.equity.index[0].date()} -> {res.equity.index[-1].date()}  "
        f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
        f"MaxDD {stats['MaxDD']:.2%}",
        flush=True,
    )
    print(
        "\nTest = residual-momentum spread Sharpe/vol/MaxDD vs total-momentum spread on the same universe and window."
    )


if __name__ == "__main__":
    main()
