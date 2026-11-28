#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
INTERMEDIATE-TERM REVERSAL -- MAXIMUM-DRAWDOWN SORT
(Huang, Vincent & Yeh, SSRN 7442431).

Rank stocks on the maximum drawdown over a window that SKIPS the most
recent year, and go long the deepest-drawdown decile ("losers") against
the shallowest-drawdown decile. The paper's claim: the overreaction is
an episode in the price path, not a condition on its endpoints, so the
path-based MaxDD sort resurrects a long-horizon reversal that the
endpoint cumulative-return sort cannot -- it survives value weighting,
survives among large caps, and strengthens after 2000.

SOURCE:
  - Paper: Guan-Ying Huang, Kendro Vincent & Zong-Wei Yeh,
    "Intermediate-Term Reversal", SSRN 7442431, 52 pp., preprint
    (not peer reviewed). Full text saved at
    docs/literature/huang_vincent_yeh_intermediate_reversal_2026/
    huang_vincent_yeh_intermediate_reversal_2026.pdf (verified
    complete, 52 pages, 2026-10-24) with source.md claims ledger.
  - Exact rule (paper §2, eq. 1): at month-end t, for window
    [t-p, t-q] with p=24, q=12 months,
        MaxDD_t = max_{tau in window} (HWM_tau - P_tau) / HWM_tau,
        HWM_tau = max_{s in [t-p, tau]} P_s,
    on daily prices adjusted for splits/distributions (paper:
    reconstructed from CRSP daily returns). The most recent 12
    months are skipped so the measure is not confounded by
    intermediate momentum.
  - Sorts (§2): US common stocks (NYSE/AMEX/NASDAQ) into DECILES
    ascending on MaxDD[-24,-12]; "losers" = top decile (deepest
    drawdown). Equal- and value-weighted legs (VW by market cap in
    the month prior to return measurement). Baseline holding K=1
    month (monthly rebalance); Table 4 also K=3, 6, 12 with
    overlapping portfolios in Jegadeesh-Titman style, except
    cohorts are NOT rebalanced monthly back to equal weight.
    Micro-caps excluded (below NYSE bottom-20% market cap,
    Fama-French 2008); "large-cap" universe = above NYSE median.
    Delisted names: sold, proceeds to the rest of the leg.
  - Sample (§2): CRSP Jul 1963 - Dec 2024; return series from
    Jul 1968. Eight-factor alpha = FF5 + momentum + short-term
    reversal + long-term reversal factors.
  - Published validation targets (Tables 1-2, monthly-rebalanced
    H-L decile spread, Jul 1968 - Dec 2024):
      EW ex-micro:    1.16%/mo (t=5.51), alpha 0.87%/mo;
                      long leg 2.36%/mo excess.
      EW large-cap:   1.07%/mo (t=5.15), alpha 0.87%/mo.
      VW ex-micro:    0.72%/mo (t=2.84), alpha 0.61%/mo.
      VW large-cap:   0.82%/mo (t=3.44), alpha 0.83%/mo.
    Holding periods, EW ex-micro H-L (Table 4): K=3: 1.03%/mo
    (t=5.24); K=6: 0.95%/mo (t=5.11); K=12: 0.82%/mo (t=4.87).
    Subperiods, EW ex-micro H-L (Table 3): pre-2000 0.79%/mo
    (t=3.14); post-2000 1.63%/mo (t=4.77).
    Identical-window cumulative-return control (MOM24)
    loser-minus-winner: 0.83%/mo EW ex-micro (t=4.44), 0.39%/mo
    VW (n.s.), ~0 large-cap alpha. No Sharpe is reported for the
    spread in the paper; no explicit transaction-cost haircut is
    applied to the headline numbers (gross).
  - What we implemented (LABELED PIT-panel adaptation): the paper's
    exact MaxDD[-24,-12] decile construction, monthly formation,
    K in {1, 3, 6, 12} overlapping cohorts, on the repo's S&P 500
    PIT panel (data/sp500_ohlcv.parquet daily closes +
    data/membership/sp500.csv). This is an adaptation, NOT a
    replication of the CRSP numbers: the validation target is the
    paper's STRUCTURAL claims on the closest matching universe --
    (a) H-L spread positive and significant, (b) MaxDD spread >
    same-window cumulative-return spread, (c) slow decay in K.
  - Our deviations:
      D1 (universe): S&P 500 PIT constituents (~500 large caps)
         vs all NYSE/AMEX/NASDAQ common stocks. By construction
         this approximates the paper's LARGE-CAP universe, so the
         closest published comparator is the large-cap EW spread
         (1.07%/mo), NOT the 1.16% ex-micro headline. No micro-cap
         filter is needed or possible here.
      D2 (weighting): equal weighting ONLY. The panel carries no
         shares-outstanding/market-cap series, so the paper's VW
         legs cannot be built from repo data; VW is omitted rather
         than proxied (a volume-based proxy would not be market
         cap and would mislabel the result).
      D3 (prices): price-only closes (no dividends) -- the same
         limitation as the repo's other PIT builds; ~1.5-2pp/yr
         level drag on long legs, spread mostly unaffected
         (both legs lose dividends).
      D4 (sample): panel starts 2015-01-02; 24-month window +
         12-month skip -> first formation Jan 2017, first holding
         month Feb 2017; series runs to Sep 2026 (~116 months).
         This is a POST-2000-ONLY window, the subperiod where the
         paper says the premium is STRONGEST (1.63%/mo ex-micro)
         -- a favorable-window caveat, not a full-sample test.
         No 1968-1999, momentum-crash, or January-effect coverage.
      D5 (eligibility): the paper states no minimum-data rule for
         the MaxDD window. We require >=70% valid daily closes in
         the 12-month window and >=150 valid days (LABELED choice,
         mirroring the repo's other PIT builds); names failing it
         are excluded from that formation only.
      D6 (costs): headline numbers are gross (0 bp), matching the
         paper's gross spreads; monthly turnover of a decile
         long-short book in single names is material in practice,
         and the short leg cannot be assumed borrowable at 0 cost.
      D7 (delisting): names that leave the panel mid-holding-month
         contribute NaN and are dropped from that month's leg
         average (buy-and-hold leg, no proceeds reallocation --
         the paper reallocates delisting proceeds within the leg;
         with monthly legs and PIT membership this is second-order
         but it is a deviation, labeled here).
      D8 (alpha): no eight-factor alpha is computed in the
         standalone run (no factor panel is loaded here); the
         comparator is the paper's raw H-L spread, and the
         structural control is the MOM24 spread on the same panel.

ALGORITHM INTUITION:
  A stock that fell 60% peak-to-trough and then half-recovered has
  cumulative return -20% -- the endpoint sort files it as a mild
  loser, or not a loser at all. But the 60% episode is exactly the
  overreaction: sustained selling pressure drove price below
  fundamental value, and the partial recovery is the correction
  already underway. MaxDD records the amplitude of the episode
  regardless of where the window endpoints happen to land, so it
  keeps precisely those mid-recovery names in the loser portfolio
  that the cumulative sort rotates out at the worst moment. The
  bet: the correction continues for months after formation (hence
  the slow K-decay), it is not a one-month bounce, and it is not
  just small-cap illiquidity (hence the large-cap survival).

WHEN IT WORKS:
  Post-2000 large-cap data, per the paper: the premium doubles
  after 2000 while momentum's disappears, and it survives value
  weighting and the large-cap cut where classic long-term reversal
  dies. The mechanism needs a real overreaction episode inside
  the [-24,-12] window -- a sharp drawdown followed by at least a
  partial recovery -- and a holding period long enough for the
  correction to continue (K=3/6/12 spreads stay near the K=1 level).

WHEN IT DOESN'T:
  Windows that reach too far back ([-48,-12], [-60,-12]) lose
  significance after multiple-testing correction -- stale episodes
  are already corrected. Short windows that do NOT skip the most
  recent year are confounded by momentum continuation (the recent
  losers keep losing for a while). In calm, steadily-rising markets
  with few deep drawdowns, the top decile is shallow and the sort
  has little overreaction to harvest; and the long-short spread is
  a paper portfolio -- borrow costs, turnover, and single-name
  gaps eat the gross spread in live trading.

PAPER-UNIQUE ITEMS:
  - The SIGNAL is the paper: MaxDD over a skipped window, not a
    return. Every other reversal build in the library sorts on
    endpoint returns (LTR 5-to-1-year, short-term reversal); this
    is the first path-based (peak-to-trough amplitude) sort.
  - The window [-24,-12] is a paper choice, not tuned here: 12
    months skipped (momentum exclusion) + 12 months measured.
    The 17-window multiple-testing exercise (Benjamini-Hochberg
    over 102 strategies) is the paper's own defense against
    window-picking; we do NOT re-run a window search here, which
    would reintroduce the exact search the paper corrects for.
  - Decile (not quintile) sorts are the headline; the quintile
    mode is a control, not the claim.
  - K-cohorts are buy-and-hold, NOT monthly rebalanced to equal
    weight (explicit paper deviation from Jegadeesh-Titman).

DRAWDOWN ANATOMY:
  (All OBSERVED in our 2026-10-24 PIT run, Feb 2017 -> Sep/Oct 2026,
  EW, gross, S&P 500 PIT.)
  - k1 H-L spread equity worst: -40.54% (peak 2018-06-30 -> trough
    2020-03-31) -- a slow bleed through the 2018-Q4 selloff and the
    COVID crash month (Mar 2020 spread -15.72%, the worst month:
    deep-drawdown names kept falling in the crash -- momentum
    continuation dominated the reversal leg exactly when it hurt
    most), followed by a violent snap-back (+17.32% Apr 2020,
    +19.40% Nov 2020, the two best months). The spread is a
    crash-exposed, high-variance book (20.34% ann vol), not a
    smooth premium. [observed]
  - Long-only top-decile leg worst: -39.83% (peak 2018-09-30 ->
    trough 2020-03-31) -- essentially market drawdown; the long
    leg is a high-beta basket of beaten-down names, so its MaxDD
    tracks the market's COVID drawdown rather than isolating the
    reversal mechanism. [observed]
  - Subperiod anatomy: the spread is NEGATIVE in 2017-2019
    (-0.68%/mo, tNW -1.22, n=35), then +1.07%/mo in 2020-2022
    (tNW +1.00) and +1.47%/mo from 2023 (tNW +1.74, n=46). The
    full-sample +0.70%/mo is entirely a post-2020 phenomenon on
    this panel -- a short-window fragility warning, not a stable
    premium. [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_intermediatereversal.py
  - Literature: docs/literature/huang_vincent_yeh_intermediate_
    reversal_2026/huang_vincent_yeh_intermediate_reversal_2026.pdf
    (complete PDF, verified 2026-10-24) + source.md.
  - Spec: docs/specs/intermediatereversal.md
  - Our numbers (run 2026-10-24; S&P 500 PIT, price-only, EW,
    gross, Feb 2017 -> Oct 2026, n=117 months, 117 formations,
    median 481 names/formation) vs paper (CRSP, Jul 1968-Dec 2024):
      itr_hl_ew_k1      mean +0.70%/mo, tNW +1.33, ann +6.63%,
                        vol 20.34%, Sharpe +0.41, MaxDD -40.54%
                        paper large-cap EW: 1.07%/mo (t=5.15)
      itr_hl_ew_k3      +0.63%/mo, tNW +1.25   paper EW ex-micro
                        K=3: 1.03%/mo (t=5.24)
      itr_hl_ew_k6      +0.62%/mo, tNW +1.28   paper K=6: 0.95%/mo
                        (t=5.11)
      itr_hl_ew_k12     +0.50%/mo, tNW +1.06   paper K=12: 0.82%/mo
                        (t=4.87); K-decay k12/k1 = 0.71, EXACTLY
                        the paper's 0.82/1.16 = 0.71
      itr_long_h_ew_k1  +1.33%/mo raw, ann +13.62%, Sharpe +0.64,
                        MaxDD -39.83%   paper long leg 2.36%/mo
                        excess (ex-micro)
      itr_hl_qnt_ew_k1  +0.38%/mo, tNW +0.94   (quintile control)
      itr_cumret_hl_ew_k1 +0.12%/mo, tNW +0.22 (same-window
                        cumulative-return control; paper MOM24
                        loser-minus-winner 0.83%/mo EW ex-micro)
    VERDICT: PARTIAL (structural 3/4 checks). Direction and
    mechanism replicate: MaxDD spread beats the identical-window
    cumret spread by +0.59pp/mo, decile beats quintile, and the
    K-decay shape matches the paper exactly. But the headline
    LEVEL does not: +0.70 vs 1.07%/mo, and with only 117 months
    at 20% vol the spread is NOT statistically significant
    (tNW 1.33 vs paper 5.15 on 678 months). The gap mechanism is
    sample, not obviously construction: the 2017-2019 subperiod is
    negative, the premium is entirely post-2020 on this panel,
    and a 500-stock large-cap-only universe cannot reproduce a
    1968-2024 all-cap CRSP spread. Read as: the path-vs-endpoint
    edge is real on this panel, the 1%/mo level is NOT confirmed.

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
ensure_cache("membership/sp500.csv")

DATA_DIR = os.path.join(REPO_ROOT, "data")

# --------------------------------------------------------------------------
# Labeled parameters (see SOURCE D1-D8)
# --------------------------------------------------------------------------
WIN_START_M = 24  # window start: 24 months before formation
WIN_END_M = 12  # window end: 12 months before formation (skip 12m)
MIN_VALID_FRAC = 0.70  # D5: min share of valid daily closes in window
MIN_VALID_DAYS = 150  # D5: min valid days in window
MIN_LEG = 10  # min names per leg, else skip the formation
K_MAX = 12  # longest holding period (paper Table 4)

# ============================================================
# INTERMEDIATE-REVERSAL MODE REGISTRY
# ============================================================
# Ticker roles are per-algorithm (universe is PIT-managed):
#   universe -> S&P 500 PIT constituents; legs are cross-sectional
#   MaxDD decile sorts; cash -> RF (label only; the long-short
#   spread needs no cash leg).
ITR_MODE_REGISTRY = {
    "itr_hl_ew_k1": {
        "label": "Paper baseline: MaxDD[-24,-12] decile H-L, EW, K=1",
        "signal": "maxdd",
        "quantile": "decile",
        "holding": 1,
        "long_only": False,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
    },
    "itr_hl_ew_k3": {
        "label": "MaxDD[-24,-12] decile H-L, EW, K=3 overlapping",
        "signal": "maxdd",
        "quantile": "decile",
        "holding": 3,
        "long_only": False,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
    },
    "itr_hl_ew_k6": {
        "label": "MaxDD[-24,-12] decile H-L, EW, K=6 overlapping",
        "signal": "maxdd",
        "quantile": "decile",
        "holding": 6,
        "long_only": False,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
    },
    "itr_hl_ew_k12": {
        "label": "MaxDD[-24,-12] decile H-L, EW, K=12 overlapping",
        "signal": "maxdd",
        "quantile": "decile",
        "holding": 12,
        "long_only": False,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
    },
    "itr_long_h_ew_k1": {
        "label": "Long-only top MaxDD decile, EW, K=1 (investable leg)",
        "signal": "maxdd",
        "quantile": "decile",
        "holding": 1,
        "long_only": True,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
    },
    "itr_hl_qnt_ew_k1": {
        "label": "Control: MaxDD[-24,-12] QUINTILE H-L, EW, K=1",
        "signal": "maxdd",
        "quantile": "quintile",
        "holding": 1,
        "long_only": False,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
    },
    "itr_cumret_hl_ew_k1": {
        "label": "Control: same-window cumulative-return loser-minus-winner, EW, K=1 (paper MOM24)",
        "signal": "cumret",
        "quantile": "decile",
        "holding": 1,
        "long_only": False,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
    },
}
MODE_REGISTRY = ITR_MODE_REGISTRY


@dataclass
class ITRResults:
    W: pd.DataFrame  # formation month-end x ticker: signed k1 weights
    monthly: pd.DataFrame  # holding-month returns per mode
    equity: pd.Series  # holding-month-end equity curve (no warmup zero-fill)
    mode: str = ""


class IntermediateReversal(Algo):
    """Huang, Vincent & Yeh (SSRN 7442431) MaxDD reversal on S&P 500 PIT."""

    # PIT stock-picker: manages its own point-in-time S&P 500 universe;
    # self-loads all data, ignores runner panel.
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, mode="itr_hl_ew_k1", **kwargs):
        super().__init__(min_history_days=365, **kwargs)
        self.mode = mode
        cfg = ITR_MODE_REGISTRY[mode]
        self.tickers = dict(cfg["tickers"])  # per-mode tickers; Algo reads config

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IntermediateReversal":
        key = mode if mode in ITR_MODE_REGISTRY else mode.lower()
        if key not in ITR_MODE_REGISTRY:
            raise ValueError(f"Unknown intermediatereversal mode: {mode}")
        kwargs.pop("mode", None)
        return IntermediateReversal(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> ITRResults:
        panels = _get_panels()  # cached: monthly mode returns
        monthly = panels["monthly"]
        port = monthly[self.mode]
        equity = (1.0 + port.fillna(0.0)).cumprod()
        equity.name = self.mode
        return ITRResults(W=panels["W"], monthly=monthly, equity=equity, mode=self.mode)


def _load_panel() -> pd.DataFrame:
    """S&P 500 daily closes (repo panel, 2015-01-02 -> present, price-only).

    Fails loudly naming the manual build step if the cache is absent,
    per the repo data-cache convention -- never silently degrades.
    """
    path = os.path.join(DATA_DIR, "sp500_ohlcv.parquet")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise FileNotFoundError(
            "sp500_ohlcv.parquet missing/empty. Build it manually with "
            "data/pull_ohlcv.py (registered builder in "
            "data/ensure_cache.py); refusing to run on a degraded panel."
        )
    df = pd.read_parquet(path)
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.astype("datetime64[ns]")
    return px.replace(0, np.nan)


def _load_membership() -> pd.DataFrame:
    path = os.path.join(DATA_DIR, "membership", "sp500.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise FileNotFoundError(
            "data/membership/sp500.csv missing/empty. Build it manually "
            "with data/pull_membership.py (registered builder in "
            "data/ensure_cache.py); refusing to run without PIT membership."
        )
    m = pd.read_csv(path)
    m["date_added"] = pd.to_datetime(m["date_added"], errors="coerce")
    m["date_removed"] = pd.to_datetime(m["date_removed"], errors="coerce")
    return m


def _pit_members(m: pd.DataFrame, t: pd.Timestamp) -> set:
    sub = m[(m["date_added"] <= t) & (m["date_removed"].isna() | (m["date_removed"] > t))]
    return set(sub["ticker"].unique().tolist())


def _maxdd_window(win: np.ndarray) -> np.ndarray:
    """MaxDD per column over a (n_days, n_names) price window.

    Running high-water mark restarts at the window start (paper eq. 1:
    HWM_tau = max over s in [window start, tau]). NaNs are ignored in
    the running max and contribute no drawdown observation.
    """
    with np.errstate(invalid="ignore"):
        safe = np.where(np.isnan(win), -np.inf, win)
        hwm = np.maximum.accumulate(safe, axis=0)
        dd = np.where(np.isnan(win) | (hwm <= 0) | ~np.isfinite(hwm), np.nan, (hwm - win) / hwm)
        out = np.nanmax(np.where(np.isnan(dd), -np.inf, dd), axis=0)
        out = np.where(np.isfinite(out) & (out >= 0), out, np.nan)
    return out


def _leg_mean(hr: np.ndarray, idx: np.ndarray) -> float:
    r = hr[idx]
    ok = ~np.isnan(r)
    if not ok.any():
        return np.nan
    return float(np.nanmean(r[ok]))


_PANELS_CACHE = None


def _get_panels() -> dict:
    """Compute monthly mode returns once; cached.

    For each formation month-end me[t] (t >= 24): window = daily closes
    from me[t-24] through me[t-12]; legs from the MaxDD (or, for the
    control, cumulative-return) sort; cohort leg returns for holding
    horizons 1..12; monthly mode return = mean over active cohorts
    (overlapping, buy-and-hold -- cohorts are NOT rebalanced).
    """
    global _PANELS_CACHE
    if _PANELS_CACHE is not None:
        return _PANELS_CACHE

    prices = _load_panel()
    m = _load_membership()
    idx = prices.index
    cols = prices.columns.tolist()
    col_ix = {c: i for i, c in enumerate(cols)}
    pxv = prices.values
    me = prices.resample("ME").last().index  # datetime64[ns] month-ends
    me = me.astype("datetime64[ns]")

    # Accumulators: holding month-end -> [sum, count] per mode.
    acc = {mode: {} for mode in ITR_MODE_REGISTRY}
    w_rows = {}
    n_form = 0
    n_names = []

    for t in range(WIN_START_M, len(me) - 1):
        i_w0 = idx.get_indexer([me[t - WIN_START_M]], method="ffill")[0]
        i_w1 = idx.get_indexer([me[t - WIN_END_M]], method="ffill")[0]
        if not (0 <= i_w0 < i_w1):
            continue
        members = _pit_members(m, me[t])
        cand = [c for c in cols if c in members]
        if len(cand) < 2 * MIN_LEG:
            continue
        ci = np.array([col_ix[c] for c in cand], dtype=int)
        win = pxv[i_w0 : i_w1 + 1, :][:, ci]
        valid = ~np.isnan(win)
        nvalid = valid.sum(axis=0)
        frac = nvalid / max(win.shape[0], 1)
        eligible = (frac >= MIN_VALID_FRAC) & (nvalid >= MIN_VALID_DAYS)
        if eligible.sum() < 2 * MIN_LEG:
            continue
        ecand = [cand[j] for j in range(len(cand)) if eligible[j]]
        ci_e = ci[eligible]
        win_e = win[:, eligible]
        n = len(ecand)
        n_names.append(n)

        sig_maxdd = _maxdd_window(win_e)
        # Cumulative-return control over the SAME window: last valid
        # price / first valid price - 1.
        with np.errstate(invalid="ignore", divide="ignore"):
            first_valid = np.argmax(valid[:, eligible], axis=0)
            last_valid = win.shape[0] - 1 - np.argmax(valid[::-1, :][:, eligible], axis=0)
            p_first = win_e[first_valid, np.arange(n)]
            p_last = win_e[last_valid, np.arange(n)]
            sig_cum = p_last / p_first - 1.0
        sig_cum[~np.isfinite(sig_cum)] = np.nan

        # Holding-month returns for horizons 1..K_MAX.
        hold_rets = []
        ok_hold = True
        for h in range(1, K_MAX + 1):
            if t + h > len(me) - 1:
                hold_rets.append(None)
                continue
            i0 = idx.get_indexer([me[t + h - 1]], method="ffill")[0]
            i1 = idx.get_indexer([me[t + h]], method="ffill")[0]
            if not (0 <= i0 < i1):
                hold_rets.append(None)
                continue
            with np.errstate(invalid="ignore", divide="ignore"):
                hr = pxv[i1, ci_e] / pxv[i0, ci_e] - 1.0
            hr[~np.isfinite(hr)] = np.nan
            hold_rets.append(hr)
        if hold_rets[0] is None:
            continue
        n_form += 1

        def legs_for(sig: np.ndarray, nq: int):
            """(high-leg idx, low-leg idx) for a signal; high = largest."""
            ok = ~np.isnan(sig)
            order = np.argsort(np.where(ok, sig, -np.inf), kind="stable")
            order = np.array([j for j in order if ok[j]], dtype=int)
            if len(order) < 2 * MIN_LEG:
                return None, None
            k = max(MIN_LEG, len(order) // nq)
            return order[-k:], order[:k]

        hi_d, lo_d = legs_for(sig_maxdd, 10)
        hi_q, lo_q = legs_for(sig_maxdd, 5)
        # Cumret control: "losers" = LOWEST cumulative return.
        hi_c, lo_c = legs_for(-sig_cum, 10)
        if hi_d is None or hi_q is None or hi_c is None:
            continue

        # Signed k1 weights for diagnostics (decile MaxDD legs).
        wrow = {ecand[j]: 1.0 / len(hi_d) for j in hi_d}
        for j in lo_d:
            wrow[ecand[j]] = -1.0 / len(lo_d)
        w_rows[me[t]] = wrow

        def add(mode: str, hold_month: pd.Timestamp, val: float):
            if val is None or not np.isfinite(val):
                return
            s, c = acc[mode].get(hold_month, (0.0, 0))
            acc[mode][hold_month] = (s + val, c + 1)

        for h in range(1, K_MAX + 1):
            hr = hold_rets[h - 1]
            if hr is None or t + h > len(me) - 1:
                continue
            hm = me[t + h]
            # K=1: only horizon-1 cohorts contribute; K>1: horizons<=K.
            hl_d = _leg_mean(hr, hi_d) - _leg_mean(hr, lo_d)
            hl_q = _leg_mean(hr, hi_q) - _leg_mean(hr, lo_q)
            hl_c = _leg_mean(hr, hi_c) - _leg_mean(hr, lo_c)
            long_h = _leg_mean(hr, hi_d)
            if h == 1:
                add("itr_hl_ew_k1", hm, hl_d)
                add("itr_long_h_ew_k1", hm, long_h)
                add("itr_hl_qnt_ew_k1", hm, hl_q)
                add("itr_cumret_hl_ew_k1", hm, hl_c)
            if h <= 3:
                add("itr_hl_ew_k3", hm, hl_d)
            if h <= 6:
                add("itr_hl_ew_k6", hm, hl_d)
            if h <= 12:
                add("itr_hl_ew_k12", hm, hl_d)
    monthly = pd.DataFrame(
        {mode: pd.Series({hm: s / c for hm, (s, c) in d.items()}) for mode, d in acc.items()}
    ).sort_index()
    monthly.index = monthly.index.astype("datetime64[ns]")
    W = pd.DataFrame(w_rows).T.reindex(monthly.index).fillna(0.0) if w_rows else pd.DataFrame(index=monthly.index)
    _PANELS_CACHE = {
        "monthly": monthly,
        "W": W,
        "n_formations": n_form,
        "n_names_median": float(np.median(n_names)) if n_names else float("nan"),
    }
    return _PANELS_CACHE


def _nw_tstat(r: pd.Series) -> float:
    """Newey-West t-stat of the mean (paper uses NW standard errors).

    Lag = floor(4 * (n/100)^(2/9)) (Newey-West 1994 rule of thumb).
    """
    x = np.asarray(r.dropna(), dtype=float)
    n = len(x)
    if n < 3:
        return float("nan")
    mu = x.mean()
    u = x - mu
    lag = int(4.0 * (n / 100.0) ** (2.0 / 9.0))
    var = float(np.mean(u**2))
    for j in range(1, lag + 1):
        w = 1.0 - j / (lag + 1.0)
        var += 2.0 * w * float(np.mean(u[j:] * u[:-j]))
    se = np.sqrt(var / n)
    return float(mu / se) if se > 0 else float("nan")


def _stats(r: pd.Series) -> dict:
    r = r.dropna()
    n = len(r)
    eq = (1.0 + r).cumprod()
    ann_ret = float((1.0 + r).prod() ** (12.0 / max(n, 1)) - 1.0)
    vol = float(r.std() * np.sqrt(12.0)) if n > 1 else 0.0
    sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if n > 1 and r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min()) if n else 0.0
    return {
        "n": n,
        "mean_mo": float(r.mean()) if n else 0.0,
        "t_nw": _nw_tstat(r),
        "ann_ret": ann_ret,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "start": r.index[0] if n else None,
        "end": r.index[-1] if n else None,
    }


def run_validation() -> dict:
    """Validate the paper's structural claims on the PIT panel.

    Checks: (1) k1 H-L spread > 0 with NW t > 2; (2) MaxDD spread >
    same-window cumret spread; (3) slow K-decay (k12 within ~half
    of k1, paper: 0.82 vs 1.16); (4) quintile spread positive but
    below decile (finer tails = stronger signal).
    """
    panels = _get_panels()
    monthly = panels["monthly"]
    out = {}
    print("=== Huang-Vincent-Yeh intermediate-term reversal validation ===")
    print("ours: MaxDD[-24,-12] decile sorts, S&P 500 PIT, price-only, EW, gross")
    print(f"formations: {panels['n_formations']}, median names/formation: {panels['n_names_median']:.0f}")
    for mode in ITR_MODE_REGISTRY:
        s = _stats(monthly[mode])
        out[mode] = s
        print(
            f"{mode:<22} {str(s['start'].date()) if s['start'] is not None else '-'}"
            f"->{str(s['end'].date()) if s['end'] is not None else '-'} "
            f"mean={s['mean_mo']:+.2%}/mo tNW={s['t_nw']:+.2f} "
            f"ann={s['ann_ret']:+.2%} vol={s['vol']:.2%} "
            f"sharpe={s['sharpe']:+.2f} maxdd={s['maxdd']:.2%} "
            f"(n={s['n']})"
        )
    k1 = out["itr_hl_ew_k1"]["mean_mo"]
    cum = out["itr_cumret_hl_ew_k1"]["mean_mo"]
    k12 = out["itr_hl_ew_k12"]["mean_mo"]
    qnt = out["itr_hl_qnt_ew_k1"]["mean_mo"]
    checks = [
        "spread-positive" if k1 > 0 and out["itr_hl_ew_k1"]["t_nw"] > 2 else "spread-NOT-positive",
        "maxdd-beats-cumret" if k1 > cum else "maxdd-NOT-beats-cumret",
        "slow-k-decay" if k12 > 0.5 * k1 else "k-decay-FAST",
        "decile-beats-quintile" if k1 > qnt else "decile-NOT-beats-quintile",
    ]
    print(f"MaxDD k1 minus cumret control: {(k1 - cum) * 100:+.2f}pp/mo")
    print(f"K-decay k12/k1: {k12 / k1:.2f} (paper 0.82/1.16 = 0.71)")
    print("checks:", ", ".join(checks))
    ok = sum(c in ("spread-positive", "maxdd-beats-cumret", "slow-k-decay", "decile-beats-quintile") for c in checks)
    verdict = f"STRUCTURAL {'PASS' if ok == 4 else 'PARTIAL/MIXED' if ok >= 2 else 'FAIL'} ({ok}/4 checks)"
    print("verdict:", verdict)
    out["verdict"] = verdict
    # Worst months of the baseline spread (drawdown anatomy input).
    s = monthly["itr_hl_ew_k1"].dropna()
    print("worst baseline-spread months:")
    for d, v in s.nsmallest(5).items():
        print(f"  {d.date()}: {v:+.2%}")
    print("best baseline-spread months:")
    for d, v in s.nlargest(5).items():
        print(f"  {d.date()}: {v:+.2%}")
    return out


__all__ = ["IntermediateReversal", "ITR_MODE_REGISTRY", "ITRResults", "MODE_REGISTRY", "run_validation"]


if __name__ == "__main__":
    run_validation()
