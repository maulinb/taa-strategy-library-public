#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Roberto Renò, Roméo Tédongap, Xinyi Zhang, "Pure momentum",
    Amundi Investment Institute Working Paper #188 (ESSEC-Amundi Chair),
    March 2026 (draft dated 2025-11-14). Free PDF:
    https://research-center.amundi.com/files/nuxeo/dl/d7bc1c57-7420-4526-8dd4-af51d5ff5fb3?inline=
    Saved at docs/literature/reno_pure_momentum_2026/paper-page.pdf
    (+ source.md). Method: drift test of Renò & Shi (2025), jump
    truncation of Mancini (2009), wild bootstrap (Davidson & Flachaire
    2008).
  - Status: LABELED RECONSTRUCTION of the paper's Section 4.1
    double-sort (5 return quintiles x 5 drift-p-value sub-quintiles;
    long High-Winners, short Low-Losers; equal-weighted; monthly
    rebalance; 1-month holding).
  - What we implemented (per formation month-end t):
    1. Formation window: daily log returns over the 11 calendar months
       ending at the PREVIOUS month-end, i.e. (month_end(t-12),
       month_end(t-1)] -- ~230 trading days. The just-ended month t is
       SKIPPED, exactly as the paper ("[t-12, t-1] skipping the last
       month", Sec. 6; Fig. 16 caption: "[t-12, t-1] formation period
       (11 months)").
    2. Eligibility: >=70% valid daily returns and >=40% non-zero daily
       returns in the window (paper's quality cuts, Sec. 2).
    3. Jump truncation (Mancini 2009): threshold
       thresh = 3 * MAD / Phi^{-1}(3/4), MAD = median(|r - median(r)|),
       Phi^{-1}(3/4) = 0.67448975. Daily log returns with |r| >= thresh
       are dropped from the test statistic.
    4. Test statistic R~ = sum of truncated daily log returns.
    5. Wild bootstrap, B = 1000: R~*_b = sum_b +/-1 * truncated_r
       (Bernoulli +-1 sign flips, seeded per month for determinism).
       One-sided p-value p* = (1/B) * sum_b 1{R~*_b <= R~}.
       Small p*  = significant NEGATIVE drift; large p* = significant
       POSITIVE drift (one-sided p for positive drift = 1 - p*).
    6. Double sort: 5 quintiles by cumulative formation (log) return x
       5 sub-quintiles by p* (ascending: Low = negative-drift
       significant ... High = positive-drift significant).
       HW (High-Winners) = top return quintile x top p* sub-quintile.
       LL (Low-Losers)   = bottom return quintile x bottom p* sub-quintile.
    7. puremom_ls: dollar-neutral long HW / short LL, equal-weighted
       legs, held over the next calendar month (buy-and-hold within the
       month). puremom_longonly: long HW only.
  - Published numbers (CRSP NYSE/Amex/Nasdaq common stocks, Jul 1963 -
    Dec 2022, 23,086 stocks, avg 3,835/month; annualized EXCESS over
    1-month T-bills):
      HW-LL (pure long-short):       19.20%  vol 30.29%  Sharpe 0.63
      W-L(25) (traditional, same # stocks as HW-LL):
                                     15.48%  vol 35.04%  Sharpe 0.44
      W-L(5) (classic 5-quintile):    9.21%  vol 21.41%  Sharpe 0.43
    Differences HW-LL vs both traditionals significant (paired t-test
    p = 0.04 vs W-L(25), p = 0.00 vs W-L(5); F-test on vol; Barillas et
    al. 2020 on Sharpe). Pure momentum also shows lower (less negative)
    skewness, lower kurtosis, and lower transaction costs; net of costs
    only the winner leg stays profitable (net Sharpe 0.55 at a=1% vs
    0.01 for traditional winners).
  - Our deviations (all labeled):
    (a) D1 universe: repo S&P 500 PIT constituents
        (data/membership/sp500.csv, ~500 large caps) instead of CRSP
        all-stocks (avg 3,835/month incl. small/micro caps). The paper's
        edge is STRONGER in small caps (Sec. 7.1: large-cap HW-LL Sharpe
        0.36 vs 0.46 for W-L(25), not significant) -- expect attenuation.
    (b) D2 price-only: repo panel has no dividends; paper uses CRSP
        total returns (~1.5-2pp/yr level drag, spread roughly intact).
    (c) D3 window: 2016-02 -> 2026-10 (panel starts 2015-01-02) vs
        1963-2022. Momentum crashes (2009, 2020) partly outside/inside
        window; validate the SPREAD direction, not absolute levels.
    (d) D4 no CRSP delisting returns / Shumway adjustments; stocks
        missing the holding-month end price are simply excluded from
        that month's leg return.
    (e) D5 no market-cap filter at formation (panel has no mcap series);
        PIT membership is the survivorship control.
    (f) D6 gross of transaction costs (paper's Table 1 is gross too).
  - CORRECTION vs the build brief: the brief sketched formation
    "[t-12,t-1] (no skip of last month)". The paper DOES skip the most
    recent month for the headline construction (Sec. 6; Fig. 16 caption).
    "No need to skip" is a robustness FINDING for winners (11-month vs
    12-month Sharpe statistically indistinguishable, Fig. 16), not the
    construction. We implement the faithful skipping version.
    Also: the brief's "15.48% classic 12-1 momentum" is the paper's
    W-L(25) (same-stock-count traditional), NOT the classic 5-quintile
    (9.21%). Table 1's return row is shifted one column left in the PDF
    text extraction; the vol/Sharpe rows (30.29/35.04/21.41 and
    0.63/0.44/0.43) pin the alignment: 15.48/35.04 = 0.44 (W-L(25)),
    9.21/21.41 = 0.43 (W-L(5)), 19.20/30.29 = 0.63 (HW-LL).
  - Validation: run_validation() below compares puremom_ls against
    classic momentum ON THE SAME universe/window (W-L(25) analog with
    matched stock counts + classic W-L(5)). The paper's claim is the
    SPREAD (pure wins, lower vol/tail risk) -- see WHERE TO FIND RESULTS
    for the measured spread.

ALGORITHM INTUITION:
  Past-year cumulative return is a noisy trend proxy: a huge 11-month
  return can come from one jump (news instantly priced in, then flat)
  or from high volatility (big up AND down days) -- neither predicts
  next month ("illusory momentum"). Conversely a genuine slow drift can
  cumulate to a modest total that never makes the top quintile
  ("hidden momentum", the Frog-in-the-Pan idea of Da et al. 2014).
  The drift test separates the two: truncate jumps (|r| >= 3*MAD/0.6745
  are treated as the jump component dJ, which the economics says does
  not persist), then ask -- via wild bootstrap sign flips, which are
  valid under heteroskedasticity -- whether the remaining truncated
  sum could plausibly be zero-drift noise. Stocks whose truncated sum
  sits in the tails of its own bootstrapped null have "pure" momentum.
  The double sort then buys winners whose big return is certified
  drift-driven (HW) and shorts losers whose collapse is certified
  drift-driven (LL), discarding jumpy/volatility-driven names from
  both tails. The bet: drift persists one month; jumps and vol do not.

WHEN IT WORKS:
  Slow-diffusion regimes where trends build gradually (the paper's
  Figure 3: positive-drift detections cluster in expansions). The
  winner leg does most of the work (paper: "profitability primarily
  driven by long positions in winners", consistent with overconfidence
  theories -- Daniel et al. 1998). Around momentum crashes (2009,
  2020) the pure sort cuts loser-rebound damage roughly in half vs
  traditional (pure losers lost ~40% of what traditional losers lost
  2009-2013 in the paper's Figure 11).

WHEN IT DOESN'T:
  V-shaped market rebounds where last year's losers snap back hardest
  (momentum-crash months still hurt pure momentum, just less). The
  short leg is structurally weak: net of transaction costs, shorting
  pure losers is unprofitable (paper Sec. 4.2) -- the long-only mode
  exists for that reason. In large caps the Sharpe edge over
  traditional momentum vanishes (paper Sec. 7.1: 0.36 vs 0.46, n.s.),
  which directly bounds what we can expect on an S&P 500 universe.
  High-volatility / illiquid pockets concentrate negative-drift
  detections (paper Fig. 2), so the short leg inherits crash beta.

PAPER-UNIQUE ITEMS:
  - The drift test itself: Mancini (2009) jump truncation at
    3*MAD/Phi^{-1}(3/4) on daily log returns + wild bootstrap
    (B = 1000, +-1 Bernoulli flips) + one-sided p-values. No other
    library strategy tests trend significance; all others rank on
    raw cumulative returns.
  - The 5x5 double sort on (cumulative return) x (drift p-value):
    HW = top return quintile x top p* sub-quintile; LL = bottom x
    bottom. Sorting the second leg on the p-value of NEGATIVE drift
    (ascending) is the paper's exact convention.
  - Formation = 11 months of daily data (~230 obs) ending one month
    before formation -- the "12-1" is [t-12, t-1] in continuous time,
    not 12 discrete months. B = 1000, quality cuts 70%/40%.
  - The tradable takeaway the paper pushes hardest is not the
    long-short but the LONG-ONLY pure-winner leg (net Sharpe 0.55 at
    1% significance vs 0.01 traditional) -- hence our puremom_longonly
    mode.

DRAWDOWN ANATOMY:
  - Episode: momentum crash after Mar 2009 (paper Fig. 11A, observed).
    Traditional losers rebounded violently; pure losers lost roughly
    40% of what traditional losers lost (3.55 vs 5.39 cumulative loss
    units to Mar 2013). Mechanism: loser-rebound is concentrated in
    jumpy, illiquid names the drift test excludes from LL.
    Lesson: the test dampens but does not eliminate crash risk.
  - Episode: COVID crash Apr 2020 - Jul 2021 (paper Fig. 11B,
    observed). Same pattern, milder: shorting pure losers still lost
    into the rebound, but less than shorting traditional losers.
  - Episode: 2022 bear market (in OUR window; to be measured in the
    smoke run). Momentum generally suffered; check whether the pure
    sort's lower vol/tail risk shows up here.
  - Structural: the short leg carries the crash beta; the paper's
    net-of-costs result says don't short at all. Our long-only mode is
    the drawdown-safer expression of the idea.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_puremomentum.py
    (this file).
  - Data: repo panel data/sp500_ohlcv.parquet (daily Close,
    2015-01-02 -> present, price-only) + data/membership/sp500.csv
    (PIT) + data/french_rf_daily.parquet (T-bill for excess stats).
  - Paper: docs/literature/reno_pure_momentum_2026/paper-page.pdf
    + source.md (claims ledger).
  - Source numbers: HW-LL 19.20% / Sharpe 0.63 / vol 30.29% vs
    W-L(25) 15.48% / 0.44 / 35.04% vs W-L(5) 9.21% / 0.43 / 21.41%
    (annualized excess, 1963-2022, CRSP).
  - Our smoke-run numbers (2016-02 -> 2026-10, S&P 500 PIT, price-only,
    129 holding months; annualized; Sharpe vs 1m T-bill from
    data/french_rf_daily.parquet):
      puremom_ls (HW-LL):        +4.66%  vol 26.85%  Sharpe +0.25
                                 skew -0.35  kurt 3.08  MaxDD -57.64%
      puremom_longonly (HW):    +16.21%  vol 18.50%  Sharpe +0.82
                                 skew +0.08  kurt 1.26  MaxDD -22.53%
      classic W-L(25) analog:    +0.90%  vol 31.15%  Sharpe +0.14
                                 skew -0.21  kurt 2.50  MaxDD -61.79%
      classic W-L(5) analog:     +0.44%  vol 17.35%  Sharpe +0.02
    Spreads (pure minus classic, same universe/window):
      vs W-L(25): +3.77pp return, vol ratio 0.86, Sharpe gap +0.11
      vs W-L(5):  +4.23pp return
    VERDICT: spread replicates DIRECTIONALLY at about the paper's
    relative magnitude (paper: +3.72pp vs W-L(25), vol ratio 0.86,
    Sharpe gap +0.19; ours: +3.77pp, 0.86, +0.11). Absolute levels are
    far lower (large-cap 2016-2026 momentum was weak: classic LS barely
    positive). Tail-risk claim does NOT replicate here (pure skew/kurt
    worse than classic25: -0.35/3.08 vs -0.21/2.50). The long-only HW
    leg is the strong leg (+16.21%/+0.82 Sharpe), exactly as the paper's
    net-of-costs analysis predicts. Avg leg sizes HW=18/LL=19 match the
    paper's construction (~19).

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
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
DATA_DIR = os.path.join(HERE, "data")

# --------------------------------------------------------------------------
# Paper parameters (verified against the PDF; see SOURCE above)
# --------------------------------------------------------------------------
FORM_MONTHS = 11  # formation window length in calendar months
SKIP_MONTHS = 1  # skip the most recent month ([t-12, t-1])
N_BOOT = 1000  # wild-bootstrap replications B (paper Sec. 2)
TRUNC_K = 3.0  # jump-truncation multiple of robust sigma
PHI_INV_3_4 = 0.6744897501960817  # Phi^{-1}(3/4); MAD/this ~= sigma
MIN_AVAIL = 0.70  # >=70% valid daily returns in formation (paper)
MIN_NONZERO = 0.40  # >=40% non-zero daily returns (paper)
MIN_FORM_DAYS = 200  # formation window must span >=200 trading days
N_QUINT = 5  # 5 x 5 double sort
RNG_SEED = 20261019  # base seed; per-month offset -> deterministic


def _load_panel() -> pd.DataFrame:
    """S&P 500 daily closes (repo panel, 2015-01-02 -> present, price-only)."""
    df = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    return px


def _load_membership() -> pd.DataFrame:
    m = pd.read_csv(os.path.join(REPO_ROOT, "data", "membership", "sp500.csv"))
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    return m


def _pit_members(m: pd.DataFrame, t: pd.Timestamp) -> list:
    sub = m[(m["date_added"] <= t) & (m["date_removed"].isna() | (m["date_removed"] > t))]
    return sub["ticker"].unique().tolist()


def _load_rf_daily() -> pd.Series | None:
    """Fama-French daily risk-free rate (for excess-return stats)."""
    p = os.path.join(REPO_ROOT, "data", "french_rf_daily.parquet")
    if not os.path.exists(p):
        return None
    df = pd.read_parquet(p)
    s = df.iloc[:, 0] if isinstance(df, pd.DataFrame) else df
    s.index = pd.to_datetime(s.index).tz_localize(None)
    return s.sort_index() / 100.0  # stored in percent


def _drift_pvalues(rets: np.ndarray, rng: np.random.Generator):
    """Wild-bootstrap drift test p-values (Renò & Shi 2025, paper Sec. 2).

    rets: (n_days, n_stocks) daily LOG returns over the formation window.
    Returns (p_star, stat, eligible): p_star in [0,1], small = significant
    negative drift, large = significant positive drift; eligible marks
    stocks passing the paper's quality cuts and a positive truncation
    threshold.
    """
    n_days, n_stocks = rets.shape
    valid = ~np.isnan(rets)
    avail = valid.mean(axis=0)
    with np.errstate(invalid="ignore"):
        nz = np.where(valid, rets != 0.0, False).sum(axis=0) / np.maximum(valid.sum(axis=0), 1)
    with warnings.catch_warnings():
        # All-NaN columns (no price history) warn; they fail the
        # availability cut below and are excluded downstream.
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(rets, axis=0)
        mad = np.nanmedian(np.abs(rets - med[None, :]), axis=0)
    thresh = TRUNC_K * mad / PHI_INV_3_4
    eligible = (avail >= MIN_AVAIL) & (nz >= MIN_NONZERO) & (thresh > 0) & np.isfinite(thresh)

    p_star = np.full(n_stocks, np.nan)
    stat = np.full(n_stocks, np.nan)
    if not eligible.any():
        return p_star, stat, eligible

    r = np.where(valid, rets, 0.0)
    keep = np.abs(r) < thresh[None, :]
    keep &= eligible[None, :]
    trunc = r * keep
    stat_all = trunc.sum(axis=0)

    # Vectorized wild bootstrap: (B, n_days) @ (n_days, n_stocks).
    signs = rng.integers(0, 2, size=(N_BOOT, n_days)).astype(np.float64)
    signs = signs * 2.0 - 1.0
    boot = signs @ trunc  # (B, n_stocks), null ~ symm. at 0
    with np.errstate(invalid="ignore"):
        p_all = (boot <= stat_all[None, :]).mean(axis=0)
    p_star[eligible] = p_all[eligible]
    stat[eligible] = stat_all[eligible]
    return p_star, stat, eligible


def _quintiles(values: np.ndarray) -> np.ndarray:
    """Rank-based quintile labels 0..4 (deterministic; handles ties)."""
    order = np.argsort(np.argsort(values, kind="stable"), kind="stable")
    q = (order * N_QUINT) // max(len(values), 1)
    return np.clip(q, 0, N_QUINT - 1).astype(int)


# ============================================================
# PUREMOM MODE REGISTRY
# ============================================================
PUREMOM_MODE_REGISTRY = {
    "puremom_ls": {
        "label": "Pure momentum long-short (paper Sec. 4.1 faithful): "
        "long High-Winners / short Low-Losers, dollar-neutral, "
        "equal-weighted legs, monthly rebalance",
        "longshort": True,
        "tickers": {"cash": None},  # PIT-managed universe; dollar-neutral
        "citation": (
            "Renò, Tédongap & Zhang (2026) 'Pure momentum', Amundi WP #188, "
            "Table 1: HW-LL 19.20%/0.63 Sharpe vs W-L(25) 15.48%/0.44 "
            "(1963-2022, CRSP). This build: labeled S&P 500 PIT "
            "reconstruction."
        ),
    },
    "puremom_longonly": {
        "label": "Pure momentum long-only: long High-Winners only (paper's net-of-costs recommendation)",
        "longshort": False,
        "tickers": {"cash": None},  # PIT-managed universe; residual in 0
        "citation": (
            "Renò, Tédongap & Zhang (2026) Sec. 4.2: net of transaction "
            "costs only the pure-winner leg stays profitable (net Sharpe "
            "0.55 at 1% vs 0.01 traditional)."
        ),
    },
}

MODE_REGISTRY = PUREMOM_MODE_REGISTRY


@dataclass
class PureMomResults:
    W: pd.DataFrame  # monthly weights at selection month-ends (+/-1/n legs)
    monthly: pd.DataFrame  # holding-month returns: hw, ll, classic legs, port
    equity: pd.Series  # holding-month-end equity curve (no warmup zero-fill)
    mode: str = ""


class PureMomentum(Algo):
    """Renò-Tédongap-Zhang (2026) pure momentum on the S&P 500 PIT panel."""

    # PIT stock-picker: manages its own point-in-time S&P 500 universe via
    # data/membership/sp500.csv; self-loads all data, ignores runner panel.
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, longshort=True, mode="puremom_ls", **kwargs):
        super().__init__(min_history_days=365, **kwargs)
        self.longshort = longshort
        self.mode = mode
        cfg = PUREMOM_MODE_REGISTRY[mode]
        self.tickers = dict(cfg["tickers"])  # per-mode tickers; Algo reads config

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "PureMomentum":
        key = mode if mode in PUREMOM_MODE_REGISTRY else mode.lower()
        if key not in PUREMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown puremom mode: {mode}")
        cfg = PUREMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return PureMomentum(longshort=cfg["longshort"], mode=key, **kwargs)

    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> PureMomResults:
        panels = _get_panels()  # cached: formation signals + holding returns
        W, monthly = _build_portfolio(panels, longshort=self.longshort)
        port = monthly["port"]
        equity = (1.0 + port.fillna(0.0)).cumprod()
        equity.name = self.mode
        return PureMomResults(W=W, monthly=monthly, equity=equity, mode=self.mode)

    # ----------------------------------------------------------
    def run_validation(self) -> dict:
        """Pure vs classic momentum on the SAME universe/window.

        Compares puremom_ls against two classic benchmarks built from the
        identical eligible set, formation window and holding months:
          classic25: W-L(25) analog -- top 20% within winner quintile long /
                     bottom 20% within loser quintile short (matches the
                     paper's stock-count-matched traditional).
          classic5:  W-L(5) analog -- winner quintile long / loser quintile
                     short (classic 12-1).
        Returns a dict of stat tables; also prints the spread verdict.
        """
        panels = _get_panels()
        W_ls, m_ls = _build_portfolio(panels, longshort=True)
        W_lo, m_lo = _build_portfolio(panels, longshort=False)
        rf = _monthly_rf(m_ls.index)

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
                "skew": float(r.skew()),
                "kurt": float(r.kurtosis()),
                "maxdd": maxdd,
            }

        out = {
            "pure_ls": stats(m_ls["port"], "puremom_ls (HW-LL)"),
            "pure_longonly": stats(m_lo["port"], "puremom_longonly (HW)"),
            "classic25": stats(m_ls["classic25"], "classic W-L(25) analog"),
            "classic5": stats(m_ls["classic5"], "classic W-L(5) analog"),
        }
        p, c25, c5 = (out["pure_ls"]["ann_ret"], out["classic25"]["ann_ret"], out["classic5"]["ann_ret"])
        out["spread_vs_classic25"] = p - c25
        out["spread_vs_classic5"] = p - c5
        out["sharpe_gap_vs_classic25"] = out["pure_ls"]["sharpe"] - out["classic25"]["sharpe"]
        out["vol_ratio_vs_classic25"] = out["pure_ls"]["ann_vol"] / max(out["classic25"]["ann_vol"], 1e-12)

        print("=== pure momentum vs classic momentum (same universe/window) ===")
        for k in ("pure_ls", "pure_longonly", "classic25", "classic5"):
            s = out[k]
            print(
                f"{s['label']:<28} ret={s['ann_ret']:+.2%} vol={s['ann_vol']:.2%} "
                f"sharpe={s['sharpe']:+.2f} skew={s['skew']:+.2f} "
                f"kurt={s['kurt']:.2f} maxdd={s['maxdd']:.2%} "
                f"(n={s['n_months']})"
            )
        print(
            f"spread pure-classic25: {out['spread_vs_classic25']:+.2%}  "
            f"sharpe gap: {out['sharpe_gap_vs_classic25']:+.2f}  "
            f"vol ratio: {out['vol_ratio_vs_classic25']:.2f}"
        )
        print(f"spread pure-classic5:  {out['spread_vs_classic5']:+.2%}")
        print("paper (1963-2022 CRSP): HW-LL 19.20%/0.63 vs W-L(25) 15.48%/0.44 vs W-L(5) 9.21%/0.43")
        # Graded verdict: the paper's claim has three parts -- (i) return
        # spread > 0, (ii) lower vol, (iii) Sharpe edge. On a large-cap
        # universe the paper itself (Sec. 7.1) finds (iii) attenuated.
        parts = []
        parts.append("return-spread>0" if out["spread_vs_classic25"] > 0 else "return-spread<=0")
        parts.append("vol-lower" if out["vol_ratio_vs_classic25"] < 1 else "vol-not-lower")
        parts.append("sharpe-edge" if out["sharpe_gap_vs_classic25"] > 0.05 else "no-sharpe-edge")
        if out["spread_vs_classic25"] > 0:
            verdict = (
                "SPREAD REPLICATES directionally "
                f"(+{out['spread_vs_classic25']:.2%} ann. return, "
                f"vol ratio {out['vol_ratio_vs_classic25']:.2f}, "
                f"Sharpe gap {out['sharpe_gap_vs_classic25']:+.2f}); "
                "magnitude attenuated vs paper -- large-cap PIT universe "
                "(cf. paper Sec. 7.1: large-cap Sharpe edge n.s.)"
            )
        else:
            verdict = "SPREAD NOT REPLICATED (negative)"
        print("checks:", ", ".join(parts))
        print("verdict:", verdict)
        out["verdict"] = verdict
        return out


__all__ = ["PureMomentum", "PUREMOM_MODE_REGISTRY", "PureMomResults", "MODE_REGISTRY", "run_validation"]

# ============================================================
# Panel construction (formation signals + holding-month returns)
# ============================================================
# NOTE on the datetime convention: this module never uses pd.merge_asof;
# all date alignment is done with get_indexer(..., method="ffill") on
# datetime64[ns] indexes, so the mixed-resolution merge hazard does not
# arise. Every timestamp here is tz-naive datetime64[ns].

_PANELS_CACHE = None


def _get_panels():
    """Compute formation signals and holding-month returns once; cached.

    Returns dict with:
      mret: DataFrame (holding month-end -> ticker -> buy-and-hold return)
      legs: dict selection month-end -> member lists per leg
      sel_dates: list of selection month-ends (signals start at month 13:
                 12 months of daily history, no zero-filling through warmup)
    """
    global _PANELS_CACHE
    if _PANELS_CACHE is not None:
        return _PANELS_CACHE

    prices = _load_panel().replace(0, np.nan)
    m = _load_membership()
    idx = prices.index
    cols = prices.columns.tolist()
    col_ix = {c: i for i, c in enumerate(cols)}
    pxv = prices.values  # (T, N)

    me = prices.resample("ME").last().index  # month-ends (datetime64[ns])
    # Selection dates: need me[t-12] >= panel start -> start at t = 12
    # (13th month-end), so the formation window is fully inside the panel.
    sel_dates = []
    for t in range(12, len(me)):
        i_end = idx.get_indexer([me[t - SKIP_MONTHS]], method="ffill")[0]
        i_start = idx.get_indexer([me[t - FORM_MONTHS - SKIP_MONTHS]], method="ffill")[0]
        if i_end - i_start < MIN_FORM_DAYS:
            continue
        i_hold_start = idx.get_indexer([me[t]], method="ffill")[0]
        if t + 1 >= len(me):
            continue
        i_hold_end = idx.get_indexer([me[t + 1]], method="ffill")[0]
        if i_hold_end <= i_hold_start:
            continue
        sel_dates.append((me[t], i_start, i_end, i_hold_start, i_hold_end))

    mret_rows = {}
    legs = {}
    for k, (t, i_start, i_end, i_hold_start, i_hold_end) in enumerate(sel_dates):
        members = set(_pit_members(m, t))
        cand = [c for c in cols if c in members]
        ci = np.array([col_ix[c] for c in cand], dtype=int)
        if len(ci) == 0:
            continue
        # Formation daily log returns: (i_start, i_end] in bar space.
        base = pxv[i_start:i_end, :][:, ci]  # P[i_start .. i_end-1]
        nxt = pxv[i_start + 1 : i_end + 1, :][:, ci]  # P[i_start+1 .. i_end]
        with np.errstate(divide="ignore", invalid="ignore"):
            rets = np.log(nxt / base)  # (n_days, n_cand)
        rng = np.random.default_rng(RNG_SEED + k)
        p_star, tstat, eligible = _drift_pvalues(rets, rng)
        cumret = np.nansum(np.where(np.isnan(rets), 0.0, rets), axis=0)

        ecand = [cand[j] for j in range(len(cand)) if eligible[j]]
        if len(ecand) < 2 * N_QUINT:
            continue
        ecr = cumret[eligible]
        ep = p_star[eligible]
        q_ret = _quintiles(ecr)
        # Paper Sec. 4.1: WITHIN each return quintile, split into five
        # sub-quintiles by p-value (ascending: 0 = significant negative
        # drift ... 4 = significant positive drift).
        sub = np.full(len(ecand), -1, dtype=int)
        for qq in range(N_QUINT):
            jm = np.where(q_ret == qq)[0]
            if len(jm):
                sub[jm] = _quintiles(ep[jm])

        hw = [ecand[j] for j in range(len(ecand)) if q_ret[j] == N_QUINT - 1 and sub[j] == N_QUINT - 1]
        ll = [ecand[j] for j in range(len(ecand)) if q_ret[j] == 0 and sub[j] == 0]
        # Classic W-L(25) analog: top/bottom 20% WITHIN extreme quintiles.
        win_q = [j for j in range(len(ecand)) if q_ret[j] == N_QUINT - 1]
        los_q = [j for j in range(len(ecand)) if q_ret[j] == 0]
        win_q.sort(key=lambda j: ecr[j], reverse=True)
        los_q.sort(key=lambda j: ecr[j])
        n_w = max(1, int(np.ceil(len(win_q) / N_QUINT)))
        n_l = max(1, int(np.ceil(len(los_q) / N_QUINT)))
        c25l = [ecand[j] for j in win_q[:n_w]]
        c25s = [ecand[j] for j in los_q[:n_l]]
        c5l = [ecand[j] for j in win_q]
        c5s = [ecand[j] for j in los_q]

        # Holding-month buy-and-hold returns for every candidate.
        p0 = pxv[i_hold_start, ci]
        p1 = pxv[i_hold_end, ci]
        with np.errstate(divide="ignore", invalid="ignore"):
            mr = p1 / p0 - 1.0
        mr[~np.isfinite(mr)] = np.nan
        mret_rows[t] = pd.Series(mr, index=cand)
        legs[t] = {
            "hw": hw,
            "ll": ll,
            "c25l": c25l,
            "c25s": c25s,
            "c5l": c5l,
            "c5s": c5s,
            "hold_end": idx[i_hold_end],
            "n_elig": len(ecand),
            "n_days": int(i_end - i_start),
        }

    # Rebuild mret indexed by HOLDING month-end (datetime64[ns]).
    mret = pd.DataFrame({t: mret_rows[t] for t in legs}, index=cols).T
    mret.index = pd.to_datetime([legs[t]["hold_end"] for t in mret.index]).tz_localize(None)
    mret = mret.sort_index()

    _PANELS_CACHE = {"mret": mret, "legs": legs, "sel_dates": list(legs.keys())}
    return _PANELS_CACHE


def _build_portfolio(panels, longshort: bool):
    """Monthly weights + holding-month return decomposition.

    Leg returns are equal-weighted buy-and-hold means over the holding
    month, computed vectorized via membership masks (no per-month loop).
    """
    mret = panels["mret"]  # holding month-end x ticker
    legs = panels["legs"]
    hold_idx = mret.index
    cols = mret.columns.tolist()
    sel_idx = pd.DatetimeIndex(list(legs.keys()))  # selection month-ends
    W = pd.DataFrame(0.0, index=sel_idx, columns=cols)

    def mask(names):
        M = pd.DataFrame(False, index=hold_idx, columns=cols)
        for info in legs.values():
            he = info["hold_end"]
            mem = [c for c in info[names] if c in cols]
            if mem:
                M.loc[he, mem] = True
        return M

    def leg_ret(M):
        n = M.sum(axis=1).replace(0, np.nan)
        return (mret.where(M).sum(axis=1) / n).fillna(0.0)

    M_hw, M_ll = mask("hw"), mask("ll")
    M_c25l, M_c25s = mask("c25l"), mask("c25s")
    M_c5l, M_c5s = mask("c5l"), mask("c5s")

    monthly = pd.DataFrame(index=hold_idx)
    monthly["hw"] = leg_ret(M_hw)
    monthly["ll"] = leg_ret(M_ll)
    monthly["c25l"] = leg_ret(M_c25l)
    monthly["c25s"] = leg_ret(M_c25s)
    monthly["c5l"] = leg_ret(M_c5l)
    monthly["c5s"] = leg_ret(M_c5s)
    monthly["classic25"] = monthly["c25l"] - monthly["c25s"]
    monthly["classic5"] = monthly["c5l"] - monthly["c5s"]
    monthly["port"] = (monthly["hw"] - monthly["ll"]) if longshort else monthly["hw"]
    monthly["n_hw"] = M_hw.sum(axis=1)
    monthly["n_ll"] = M_ll.sum(axis=1)
    monthly["n_elig"] = pd.Series({t: info["n_elig"] for t, info in legs.items()})
    monthly["n_elig"] = monthly["n_elig"].reindex(hold_idx).fillna(0).astype(int)

    # Selection-date weights: +1/n per HW name, -1/n per LL name (ls).
    for t, info in legs.items():
        hw, ll = info["hw"], info["ll"]
        if hw:
            W.loc[t, [c for c in hw if c in cols]] = 1.0 / len(hw)
        if longshort and ll:
            W.loc[t, [c for c in ll if c in cols]] = -1.0 / len(ll)
    return W, monthly


def _monthly_rf(holding_index: pd.DatetimeIndex) -> pd.Series | None:
    rf = _load_rf_daily()
    if rf is None:
        return None
    # Simple returns compound within the month: (1+r).prod() - 1.
    mrf = (1.0 + rf).resample("ME").prod() - 1.0
    mrf.index = pd.to_datetime(mrf.index).tz_localize(None)
    return mrf.reindex(holding_index)


def run_validation() -> dict:
    """Module-level convenience: validate both modes vs classic momentum."""
    return PureMomentum.from_registry("puremom_ls").run_validation()


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 12.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    print("Paper (1963-2022, CRSP, ann. excess): HW-LL 19.20%/Sharpe 0.63 vs W-L(25) 15.48%/0.44 vs W-L(5) 9.21%/0.43")
    print("Ours: 2016-02->2026-10, S&P 500 PIT, PRICE-ONLY (no dividends). Validating the SPREAD, not levels.")
    for _mode in PUREMOM_MODE_REGISTRY:
        _algo = PureMomentum.from_registry(_mode)
        _res = _algo.run()
        _c, _s, _d, _a, _b = _stats(_res.equity)
        _n_hw = int(_res.monthly["n_hw"].mean())
        _n_ll = int(_res.monthly["n_ll"].mean())
        print(
            f"{_mode}: CAGR={_c:+.2%} Sharpe={_s:+.2f} MaxDD={_d:.2%} "
            f"({_a} -> {_b}, n={len(_res.equity)}m, "
            f"avg HW={_n_hw}, LL={_n_ll})"
        )
    print()
    run_validation()
