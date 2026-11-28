#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper/site: Amara Mulliner, Campbell R. Harvey, Chao Xia, Ed Fang &
    Otto Van Hemert (2025), "Regimes" — SSRN 5164863 (posted 4 Mar 2025,
    revised 21 Apr 2026); Journal of Portfolio Management, February 2026.
  - URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5164863
  - Authors' affiliations: Man Group (Mulliner, Van Hemert), Duke/Man (Harvey).
  - Status: labeled reconstruction (paper is 4 pages; the exact K and the
    exact portfolio-weighting rule are not stated in the public abstract;
    the 7 state variables and the z-score transform are taken from the
    paper's public replication repos, cross-confirmed across two of them).
  - What we implemented: the paper's core regime-timing rule — at each
    month-end, find the K historically most similar months by Euclidean
    distance over the 7-variable state vector; for each of the 6 long-short
    equity factors (Mkt-RF, SMB, HML, RMW, CMA, Mom), go long if the mean
    next-month return over the similar months is positive, short if
    negative; the combined mode also trades the anti-regime inversion
    (long most-similar winners / short most-dissimilar), vol-scaled to a
    15% annualized target — the paper's headline specification.
  - Our deviations:
    [D1] K = max(24, 10% of eligible months); the paper does not publish K.
    [D2] State vector starts 2003-01 (copper PCOPPUSDM starts 1992; 12m
         diff + 10y z-score need 11 years), so our window is 2008->2026 vs
         the paper's 1985-2024.
    [D3] 10Y total-return leg of the stock-bond correlation is proxied from
         GS10 yield changes (r = y/252 - 8*dy); the replications compute
         "stock-bond correlation from daily data" without publishing the
         bond leg.
    [D4] Equal-weight across the 6 factors with nonzero signal (paper's
         sign rule); per-factor vol scaling of the composite to 15% target
         using trailing 12m realized vol, scale capped at 3.0x.
    [D5] SPX_D is sourced from the shared ^GSPC cache (data/GSPC_daily.csv,
         1950->present) instead of the Yahoo + FMP path; the FMP fallback
         truncated history to 2006-11 (#8). Strategy window unchanged
         (copper-bound at 2003); measured figures identical before/after
         (combined 10.91%/0.656/-27.95%, similar 4.26%/0.301/-38.11%,
         windows ending 2026-08-31).
  - Validation: measured vs the paper's published qualitative stats in
    __main__ (the paper publishes no CAGR/Sharpe/MaxDD figure).

ALGORITHM INTUITION:
  Instead of predefining regimes (bull/bear, NBER dates), define "today" by
  a 7-variable macro fingerprint and ask: when the economy looked like this
  before, what did factors do next? If winners in analogous episodes are
  long, position with them; the anti-regime (most dissimilar episodes) is
  used as an inverted signal — what worked when conditions were opposite is
  faded. The bet is that factor premia are regime-dependent and that
  similarity in macro state is a better conditioning variable than the
  calendar.

WHEN IT WORKS:
  Distinct macro regimes with persistent factor behavior — e.g. inflationary
  episodes where value/carry analogues repeat, or risk-off episodes where
  momentum analogues repeat. Works when the 7-variable fingerprint is
  informative (low cross-correlation of variables, per the paper) and when
  similar episodes are genuinely analogous rather than coincidental.

WHEN IT DOESN'T:
  Novel regimes with no historical analogue (the similarity search returns
  poor matches); abrupt structural breaks where past analogues stop
  predicting; factor crowding episodes where the subsequent-return estimate
  over similar months is dominated by one unusual episode. Early in the
  sample the eligible pool is small (K = 24 = the whole pool), so signals
  are coarse.

PAPER-UNIQUE ITEMS:
  - 7 state variables, equally weighted, Euclidean distance (no predefined
    regimes) — the paper's central innovation vs Markov-switching models.
  - Transform per variable: 12-month difference -> rolling 10-year z-score
    -> winsorize at +/-3.
  - Most-recent-36-months exclusion from the analogue pool (per the
    public replications; avoids momentum contamination).
  - Anti-regimes (most dissimilar periods) carry inverted predictive power
    — the paper's second finding; our regimes_combined mode.
  - 15% annualized vol target for the timing portfolio.
  - Replication status: labeled reconstruction (see SOURCE deviations).

DRAWDOWN ANATOMY:
  - Episode: novel-regime episodes (e.g. 2020 COVID fiscal/monetary regime,
    2022 inflation shock) — analogues are poor matches.
    Cause: regime without precedent
    Mechanism: the similarity search returns the least-bad historical
    matches, whose subsequent factor returns mislead the sign rule; the
    anti-regime inversion can compound the error.
    Recovery: as the new regime persists, it enters the analogue pool and
    signals adapt.
    Lesson: monitor average analogue distance; when it spikes, the signal
    is extrapolating, not interpolating. [inferred from strategy type]
  - Episode: factor momentum crashes (e.g. 2009 momentum reversal).
    Cause: whipsaw / V-recovery
    Mechanism: similar-period subsequent returns embed the crash month,
    flipping signs late; the strategy can be long into the reversal.
    Recovery: 1-3 months as the analogue window rolls past the episode.
    Lesson: the sign rule has no stop-loss; the 15% vol target is the only
    risk control. [inferred from strategy type]
  - Episode: small-sample early window (2008-2011): K = 24 = entire pool.
    Cause: data limitation
    Mechanism: coarse analogue selection; one unusual month dominates the
    similar mean.
    Recovery: structural — pool grows over time.
    Lesson: treat pre-2012 signals as lower-conviction. [observed in build]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for strategy_regimes —
    has our result vs the source's published stats, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: data/regimes_validation.csv (per-mode stats +
    % positive years + conditional return stats vs paper's figures)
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
from trading_calendar import month_end

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["^GSPC"],
    "fmp": [],
    "fred": ["DCOILWTICO", "GS10", "PCOPPUSDM", "TB3MS", "VIXCLS"],
    "parquet": [
        "french_ff5_monthly.parquet",
        "french_mom_monthly.parquet",
        "regimes_macro_cache.parquet",
    ],
    "csv": ["regimes_validation.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))

# ============================================================
# REGIMES MODE REGISTRY
# ============================================================
# Per-algorithm ticker roles — the single place to update tickers.
# Roles are the 6 long-short equity factors; values are the factor
# column names in the French-library cache. Algo logic reads tickers
# from self.config["tickers"], never from literals.
REGIMES_MODE_REGISTRY = {
    "regimes_similar": {
        "label": "Regimes (2025): similar-period factor timing",
        "tickers": {
            "mkt": "Mkt-RF",
            "smb": "SMB",
            "hml": "HML",
            "rmw": "RMW",
            "cma": "CMA",
            "mom": "Mom",
        },
        "use_anti_regime": False,
        "k_frac": 0.10,
        "k_min": 24,
        "recency_exclusion_months": 36,
        "vol_target": 0.15,
        "vol_lookback_months": 12,
        "max_scale": 3.0,
        "citation": (
            "Mulliner, Harvey, Xia, Fang & Van Hemert (2025), 'Regimes', "
            "SSRN 5164863 / JPM Feb 2026: long (short) each of 6 L/S equity "
            "factors when mean next-month return over K most-similar macro "
            "months is positive (negative); 15% vol target."
        ),
    },
    "regimes_combined": {
        "label": "Regimes (2025): similar + anti-regime (paper headline)",
        "tickers": {
            "mkt": "Mkt-RF",
            "smb": "SMB",
            "hml": "HML",
            "rmw": "RMW",
            "cma": "CMA",
            "mom": "Mom",
        },
        "use_anti_regime": True,
        "k_frac": 0.10,
        "k_min": 24,
        "recency_exclusion_months": 36,
        "vol_target": 0.15,
        "vol_lookback_months": 12,
        "max_scale": 3.0,
        "citation": (
            "Mulliner, Harvey, Xia, Fang & Van Hemert (2025), 'Regimes', "
            "SSRN 5164863 / JPM Feb 2026: position = sign(similar mean) - "
            "sign(dissimilar mean) per factor (long most-similar, short "
            "least-similar); 15% vol target."
        ),
    },
}
MODE_REGISTRY = dict(REGIMES_MODE_REGISTRY)

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RegimesTiming": ["regimes_similar", "regimes_combined"]}


# ============================================================
# DATA PANEL
# ============================================================
def _ensure_caches():
    from data.ensure_cache import ensure_cache

    return (
        ensure_cache("french_ff5_monthly.parquet"),
        ensure_cache("french_mom_monthly.parquet"),
        ensure_cache("regimes_macro_cache.parquet"),
    )


def load_factor_panel(tickers):
    """Monthly long-short factor returns (decimal), month-start index."""
    ff5_path, mom_path, _ = _ensure_caches()
    ff5 = pd.read_parquet(ff5_path) / 100.0
    mom = pd.read_parquet(mom_path) / 100.0
    cols = [tickers["mkt"], tickers["smb"], tickers["hml"], tickers["rmw"], tickers["cma"], tickers["mom"]]
    frame = pd.concat([ff5[[c for c in cols[:5]]], mom[[cols[5]]]], axis=1)
    frame.columns = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]
    frame = frame.sort_index()
    frame.index = pd.to_datetime(frame.index)
    # drop sentinel rows (French uses -99.99/-999)
    frame = frame.mask((frame.abs() > 1.0))
    return frame.dropna()


def _month_end(s):
    # s may be a Series (single macro indicator) or DataFrame (panel).
    # For Series, "trading-day filter" is just dropna(); for DataFrame,
    # keep rows where at least one column is non-NaN.
    clean = s.dropna() if isinstance(s, pd.Series) else s[s.notna().any(axis=1)]
    return month_end(clean, "last")


def build_state_vector():
    """7-variable macro state vector, monthly, paper transform applied.

    Transform per variable: 12-month difference -> rolling 10-year
    (120m) z-score -> winsorize at +/-3.  [D2/D3 documented above]
    """
    _, _, macro_path = _ensure_caches()
    macro = pd.read_parquet(macro_path)

    spx = _month_end(macro["SPX_D"].dropna())
    yc = _month_end(macro["GS10"].dropna()) - _month_end(macro["TB3MS"].dropna())
    oil = _month_end(macro["DCOILWTICO"].dropna())
    copper = _month_end(macro["PCOPPUSDM"].dropna())
    tb3 = _month_end(macro["TB3MS"].dropna())
    vix_raw = macro["VIXCLS"].dropna()

    # Pre-1990 VIX: splice with S&P realized vol (annualized, trailing 252d),
    # month-end. (Paper's replications splice realized vol before 1990.)
    spx_d = macro["SPX_D"].dropna()
    rvol_d = np.log(spx_d).diff().rolling(252, min_periods=126).std() * np.sqrt(252)
    rvol_m = _month_end(rvol_d)
    vix_full = _month_end(vix_raw).combine_first(rvol_m).sort_index()

    # Rolling 3y stock-bond correlation from daily data (month-end).
    bond_d = macro["BOND_TR_D"].dropna()
    common = pd.DataFrame({"spx": np.log(spx_d).diff(), "bnd": np.log(bond_d).diff()}).dropna()
    corr = common["spx"].rolling(756, min_periods=504).corr(common["bnd"])
    corr_m = _month_end(corr.dropna())

    raw = pd.DataFrame(
        {
            "spx": np.log(spx),
            "yc": yc,
            "oil": np.log(oil),
            "copper": np.log(copper),
            "tb3": tb3,
            "vix": np.log(vix_full),
            "sbcorr": corr_m,
        }
    ).dropna()

    diff12 = raw.diff(12)
    z = (diff12 - diff12.rolling(120).mean()) / diff12.rolling(120).std()
    z = z.clip(-3.0, 3.0).dropna()
    z.index = z.index.to_period("M").to_timestamp()
    return z


# ============================================================
# REGIMES TIMING ALGO
# ============================================================
class RegimesTiming(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RegimesTiming":
        key = mode.lower()
        if key not in REGIMES_MODE_REGISTRY:
            raise ValueError(f"Unknown Regimes registry mode: {mode}")
        cfg = REGIMES_MODE_REGISTRY[key].copy()
        return RegimesTiming(
            tickers=kwargs.pop("tickers", cfg["tickers"]),
            use_anti_regime=kwargs.pop("use_anti_regime", cfg["use_anti_regime"]),
            k_frac=kwargs.pop("k_frac", cfg["k_frac"]),
            k_min=kwargs.pop("k_min", cfg["k_min"]),
            recency_exclusion_months=kwargs.pop("recency_exclusion_months", cfg["recency_exclusion_months"]),
            vol_target=kwargs.pop("vol_target", cfg["vol_target"]),
            vol_lookback_months=kwargs.pop("vol_lookback_months", cfg["vol_lookback_months"]),
            max_scale=kwargs.pop("max_scale", cfg["max_scale"]),
            mode=key,
            config=cfg,
            **kwargs,
        )

    def __init__(
        self,
        tickers,
        use_anti_regime=False,
        k_frac=0.10,
        k_min=24,
        recency_exclusion_months=36,
        vol_target=0.15,
        vol_lookback_months=12,
        max_scale=3.0,
        mode="regimes_similar",
        config=None,
        **kwargs,
    ):
        super().__init__(min_history_months=1, **kwargs)
        self.config = config if config is not None else {}
        self.tickers = dict(tickers)
        self.factors = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]
        self.investable = list(self.factors)
        self.use_anti_regime = bool(use_anti_regime)
        self.k_frac = float(k_frac)
        self.k_min = int(k_min)
        self.recency_exclusion_months = int(recency_exclusion_months)
        self.vol_target = float(vol_target)
        self.vol_lookback_months = int(vol_lookback_months)
        self.max_scale = float(max_scale)
        self.mode = mode
        self._start_date = None
        self._panel = None  # (factors, state_z, signals, scales)

    # --------------------------------------------------------
    # MONTHLY SIGNALS
    # --------------------------------------------------------
    def _build_panel(self):
        if self._panel is not None:
            return self._panel
        factors = load_factor_panel(self.tickers)
        z = build_state_vector()

        months = z.index.intersection(factors.index)
        z = z.loc[months]
        # subsequent factor returns must exist (need m+1)
        months = months[months < factors.index.max()]
        z = z.loc[months]

        pos = pd.DataFrame(0.0, index=months, columns=self.factors)
        n_elig = pd.Series(0, index=months)
        for _i, t in enumerate(months):
            cutoff = t - pd.DateOffset(months=self.recency_exclusion_months)
            elig = z.index[(z.index <= cutoff)]
            n_elig.loc[t] = len(elig)
            if len(elig) < self.k_min:
                continue
            d = ((z.loc[elig] - z.loc[t]) ** 2).sum(axis=1)
            k = max(self.k_min, int(self.k_frac * len(elig)))
            sim_m = d.nsmallest(k).index
            # next-month factor returns after each analogue month
            nxt = [m + pd.DateOffset(months=1) for m in sim_m]
            sim_mean = factors.reindex(nxt).mean()
            if self.use_anti_regime:
                dis_m = d.nlargest(k).index
                nxt_d = [m + pd.DateOffset(months=1) for m in dis_m]
                dis_mean = factors.reindex(nxt_d).mean()
                row = np.sign(sim_mean) - np.sign(dis_mean)
            else:
                row = np.sign(sim_mean)
            pos.loc[t] = row.fillna(0.0).values

        raw_w = pos.div(6.0)
        # Vol targeting on the realized composite (trailing 12m realized vol):
        # composite return series uses weights set at t applied to month t+1.
        comp_ret = (raw_w.shift(1) * factors.reindex(months)).sum(axis=1)
        vol = comp_ret.rolling(self.vol_lookback_months).std() * np.sqrt(12)
        scale = (self.vol_target / vol.replace(0, np.nan)).clip(upper=self.max_scale)
        scale = scale.fillna(0.0)
        w = raw_w.mul(scale, axis=0)

        self._panel = (factors, z, w, n_elig)
        return self._panel

    def _compute_monthly_weights(self):
        factors, z, w, n_elig = self._build_panel()
        valid = w.index[(n_elig >= self.k_min) & (w.abs().sum(axis=1) > 0)]
        return w.loc[valid]

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        w = self._compute_monthly_weights()
        return w.index[0]

    # --------------------------------------------------------
    # DAILY EXECUTION
    # --------------------------------------------------------
    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth: float = 1.0) -> AlgoResult:
        monthly_weights = self._compute_monthly_weights()
        start_date = monthly_weights.index[0]
        self._start_date = start_date

        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)

        combined_index = monthly_weights.index.union(px.index).sort_values()
        B_d = monthly_weights.reindex(combined_index).ffill().reindex(px.index)
        B_d = B_d.fillna(0.0).reindex(columns=self.investable)

        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def required_tickers(self):
        # The shared runner downloads one yfinance price frame for all
        # strategies; factor "tickers" are not downloadable. The strategy
        # is self-contained (French + FRED + Yahoo panels built internally),
        # but exposing the S&P leg keeps the runner's get_safe() frame
        # non-empty so algo.run(sub) is reached.
        return ["^GSPC"]

    def run(self, S, n_jobs=1, log_progress=True):
        # Own data (French factor + FRED/Yahoo macro panels); the passed
        # daily price frame is not used beyond the validity strip.
        # The runner's S is an ETF panel without the factor columns
        # (KeyError "None of ['Mkt-RF', ...]"), so always self-load.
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
    for mode in REGIMES_MODE_REGISTRY:
        algo = RegimesTiming.from_registry(mode)
        print(f"\n>>> Running: {mode}")
        daily = build_daily_prices(algo.tickers)
        res = algo.run(daily)
        eq = res.r.cumprod() * res.initial_wealth
        st = compute_stats(eq)
        # paper-style stats: % positive years, conditional means
        yr = eq.resample("YE").last().pct_change().dropna()
        pos_pct = float((yr > 0).mean() * 100)
        up_avg = float(yr[yr > 0].mean() * 100) if (yr > 0).any() else 0.0
        dn_avg = float(yr[yr <= 0].mean() * 100) if (yr <= 0).any() else 0.0
        print(f"    window {st['Start']} -> {st['End']}")
        print(f"    CAGR {st['CAGR'] * 100:.2f}%  Sharpe {st['Sharpe']:.3f}  MaxDD {st['MaxDD'] * 100:.2f}%")
        print(f"    positive years {pos_pct:.1f}% | avg up-year {up_avg:.1f}% | avg down-year {dn_avg:.1f}%")
        rows.append(
            {
                "mode": mode,
                "start": str(st["Start"]),
                "end": str(st["End"]),
                "cagr": round(st["CAGR"] * 100, 2),
                "sharpe": round(st["Sharpe"], 3),
                "maxdd": round(st["MaxDD"] * 100, 2),
                "positive_years_pct": round(pos_pct, 1),
                "avg_up_year_pct": round(up_avg, 1),
                "avg_down_year_pct": round(dn_avg, 1),
            }
        )
    out = os.path.join(HERE, "data", "regimes_validation.csv")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"\nwrote {out}")
    print(
        "\nPaper's published stats (1985-2024, 15% vol target): 80% of "
        "years positive; avg +13.3% conditional on outperformance vs "
        "-5.1% conditional on underperformance; long-similar/short-"
        "dissimilar alpha significant at 3 std dev. No published "
        "CAGR/Sharpe/MaxDD."
    )


if __name__ == "__main__":
    main()
