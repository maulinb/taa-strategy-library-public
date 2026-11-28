#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Fattinger, Hanspal, Koval & Steshkova, "Binary Bias and Stock
    Returns", SSRN 7460480, 68 pp. (working paper; PDF created
    2026-09-14). Uploaded PDF verified complete: 68 pages,
    5,018,340 bytes, clean text extraction; byte-identical copy at
    docs/literature/fattinger_binary_bias_2026/fattinger_hanspal_
    koval_steshkova_binary_bias_ssrn7460480.pdf with source.md.
  - Status: RULE REPLICATION of the paper's headline portfolio sort
    (Tables 1, 3, A7). The paper is a working paper, not a
    peer-reviewed publication; its lab-experiment and brokerage
    evidence are not replicated here — only the return sort.
  - What the paper implemented (Sec. 2.3, 3.1):
    Universe: U.S. common stocks, NYSE/AMEX/Nasdaq, CRSP daily +
    monthly, Jul 1963 - Dec 2023 (results from Jun 1963).
    Filters: end-of-month price >= $1; >= 15 daily return
    observations in the formation month.
    BBM(i,t) = sum_j wtilde(i,j) * I(r(i,j)) over the trading days
    of formation month t, I = -1 if r < 0, 0 if r = 0, +1 if r > 0,
    wtilde = w / sum(w), w(.,j) = exp[delta * (j-1)], delta ~= 0.13
    (Da, Huang & Jin 2021 estimate), most recent day largest
    weight. BBM in [-1, +1].
    Sorting: monthly, NYSE breakpoints, deciles; P1 = highest BBM,
    P10 = lowest BBM. Strategy = long P10 / short P1.
    Weighting: value-weighted by market capitalization.
    Holding: one month, monthly rebalance. Winsorized 0.5%/99.5%;
    delisting-adjusted (Shumway 1997; Beaver, McNichols & Price
    2007); t-stats Newey-West, 6 lags.
  - Paper headline numbers:
    Full universe (Tables 1, 3): long-short excess 12.31% p.a.,
    1.03% per month, t = 7.63, SD 12.57% p.a., Sharpe 0.98.
    Decile monthly excess means rise monotonically 0.03% (P1) to
    1.06% (P10). Alphas 0.83-1.13%/mo across CAPM/FF3/FFC/FFCPS/
    FFCPS+STR/+PEAD+FIN/+SENT/+QMJ/+MISP; FFCPS+STR alone 0.85%/mo.
    Ex-micro-cap 1.02%/mo; NYSE-only 1.00%/mo; early (1963-1993)
    1.12%/mo; late (1993-2023) 0.93%/mo.
    S&P 500 subsample (Table A7, closest to a repo panel):
    gross 1.10%/mo (13.20%/yr), t = 8.54; turnover ~92% per leg
    per month; bid-ask ~0.28-0.30%; net-of-cost alpha 0.46%/mo,
    5.52%/yr (t = 3.28), Dec 1992 - Dec 2023 cost window.
    Fama-MacBeth: one cross-sectional SD fall in BBM (SD = 0.14)
    predicts +0.28% next-month return.
  - Our deviations / choices (all labeled, none hidden):
    (D1) EQUAL-WEIGHTING, not value-weighting: the repo panel
    (data/sp500_ohlcv.parquet) carries prices and volume but no
    shares outstanding, so market caps cannot be built. Within
    each decile leg, stocks are equal-weighted. This is the
    largest structural gap vs the paper and biases our legs
    toward smaller S&P names relative to the paper's VW legs.
    (D2) FULL-PANEL breakpoints, not NYSE breakpoints: the panel
    has no exchange flag, so deciles are cut on the full eligible
    panel each month (rank-based, near-equal counts).
    (D3) Weight renormalization over valid days: a stock missing
    some formation-month prints has its exp(delta*k) weights
    renormalized over its valid days (paper is silent on missing
    days beyond the >= 15-obs screen). This preserves BBM in
    [-1, +1]; the alternative (normalizing over all month days)
    would shrink BBM toward 0 for patchy names.
    (D4) Universe = repo S&P 500-ish daily panel (786 tickers,
    2015-01-02 -> 2026-10-09), NOT the paper's full CRSP universe
    (1963-2023, thousands of names incl. AMEX/Nasdaq small caps).
    Our window is 2015-2026 only, and the paper itself reports
    performance tapering after COVID-19 — so a shortfall vs the
    1963-2023 headline is expected even before D1-D3.
    (D5) Execution: month-end signal, weights effective from the
    next trading day's return (single T+1 lag, the library
    month-end convention). The paper reports month-end to
    month-end monthly returns without an explicit T+0/T+1
    statement; T+1 is the more conservative reading.
    (D6) No delisting adjustment and no winsorization: the panel
    is a price series with no delisting-return field, and no
    return winsorization is applied. Names that stop printing
    mid-holding-month contribute 0% on missing days (their
    weights are not redistributed), which mildly understates
    delisting losses.
    (D7) Costs: headline modes are GROSS (no trading costs),
    matching the paper's headline gross figures. The paper's
    net-of-cost S&P 500 figure (5.52%/yr) is quoted for
    comparison only; no cost model is invented here. Turnover
    is reported in the standalone run so a reader can apply
    their own cost haircut (paper: ~92% per leg per month).
  - Validation: see WHERE TO FIND RESULTS (standalone run
    2026-10-24; verdict PARTIAL — direction and monotonicity
    replicate on the repo panel, magnitude does not reach the
    paper's full-universe headline, for documented reasons).

ALGORITHM INTUITION:
  Investors simplify a month of daily returns into a count of up
  days vs down days and extrapolate that count: a stock that was
  green most days "feels" like a winner, so they buy it; a stock
  that was red most days "feels" like a loser, so they sell or
  avoid it. That coarse sign-counting ignores magnitudes — a
  month of tiny up days and one huge down day still reads as a
  winner — so up-day-dominated stocks get overpriced and
  down-day-dominated stocks get underpriced, and the mispricing
  reverses over the next month. The bet is therefore a
  contrarian sign trade: buy last month's most down-day-heavy
  stocks, short last month's most up-day-heavy stocks, hold one
  month, repeat. Recency weighting (delta = 0.13) matters because
  extrapolation is recency-driven: yesterday's sign moves beliefs
  more than a sign from three weeks ago, and the paper shows the
  effect weakens without it. It is deliberately NOT short-term
  reversal (which keys on return magnitude): within a given
  past-month return magnitude, sign imbalance still sorts future
  returns, and controlling for reversal leaves ~85% of the effect.

WHEN IT WORKS:
  Broad cross-sections where retail-style coarse extrapolation is
  the marginal price setter and mispricing reverses within a
  month: the paper's effect is insignificant for
  institutionally-held stocks and strengthens with retail
  ownership share. It also survives the paper's micro-cap
  exclusion and NYSE-only cut, so it is not purely a
  micro-cap/illiquidity artifact. The CAR evidence (accrual over
  ~12 trading days, not day 1) says it works as a slow monthly
  correction, not a microstructure bounce — so a monthly holder
  can capture it without day-1 timing.

WHEN IT DOESN'T:
  When the marginal holder is institutional/sophisticated (paper:
  insignificant for institutionally-dominated stocks); when
  sign imbalance proxies for genuine bad news rather than
  mispricing (the paper notes P10 names have slightly worse
  earnings surprises and lower quality — if a down-day cluster
  is a real information event, the "reversal" never comes);
  post-COVID the paper reports tapering performance; and in any
  month where the down-day leg keeps falling (momentum crash /
  distress continuation), the long leg bleeds while the short
  leg squeezes. High turnover (~92% per leg per month in the
  paper) also means costs eat a large share of the gross edge
  (S&P 500 gross 13.20%/yr -> net 5.52%/yr in the paper).

PAPER-UNIQUE ITEMS:
  - The sign-only signal: magnitudes enter only through the sign
    function I(r); a +0.1% day and a +10% day count identically.
  - Exponential recency weights with delta ~= 0.13 from Da,
    Huang & Jin (2021) — not a free parameter fitted in-sample
    by this paper.
  - Classification cutoff exactly zero: the paper's threshold
    sweep peaks at zero and falls sharply away from it, i.e. the
    effect is about the sign, not about beating some hurdle.
  - Zero-return days score 0 (neither up nor down), not +1/-1.
  - Monthly formation AND monthly holding (not weekly/daily);
    one-month reversal horizon, not the 12-month momentum
    horizon.

DRAWDOWN ANATOMY:
  - Reported by source: no dated drawdown episodes are published
    for the BBM strategy; the paper reports only full-period
    volatility (strategy SD 12.57% p.a.) and notes performance
    tapers after COVID-19 (Figure 2, cumulative log excess
    returns flatten post-2020). [reported by source]
  - Episode (observed in our replication): binarybias_ls MaxDD
    -40.61%, peak 2021-04-01 -> trough 2026-05-15 — a five-year
    grind, not a crash: the spread earned essentially nothing
    after 2021 (2022-2023 -0.36%/mo, 2024-2026 -0.45%/mo) while
    carrying 14.56% vol, so the equity curve bled slowly through
    repeated fresh monthly losses. Worst single holding months:
    Feb 2026 signal (-9.17%: long -1.65%, short +7.51% — a
    winner-squeeze month) and Mar 2020 signal (-8.60%: long
    -22.04% vs short -13.44% — the COVID crash hit the
    down-day leg harder than the up-day leg, the distress-
    continuation failure mode). [observed in our replication]
  - Lesson (inferred, not observed): because BBM has near-zero
    month-to-month persistence (paper: near-uniform redistribution
    across deciles monthly) and ~92% monthly turnover per leg,
    the book cannot be "held through" a bad month — every month
    is a fresh contrarian bet, so drawdowns compound through
    repeated fresh losses rather than one stale position.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_binarybias.py
    (this file).
  - Spec: docs/specs/binarybias.md.
  - Literature: docs/literature/fattinger_binary_bias_2026/
    (verified PDF + source.md).
  - Data: data/sp500_ohlcv.parquet via ensure_cache (builder
    data/pull_ohlcv.py); 786 tickers, 2015-01-02 -> 2026-10-09.
  - Paper numbers (see SOURCE): full universe 12.31% p.a. /
    1.03%/mo / t = 7.63 / Sharpe 0.98 (1963-2023); S&P 500
    subsample gross 1.10%/mo, t = 8.54, net 5.52%/yr.
  - Our standalone run 2026-10-24 (repo S&P 500 OHLCV panel,
    2015-02-02 -> 2026-10-09, gross, T+1, equal-weighted legs,
    ~71 names per leg, 141 monthly signals):
      binarybias_ls: CAGR 1.09% / vol 14.56% / Sharpe 0.14 /
        MaxDD -40.61% (2021-04-01 -> 2026-05-15); monthly spread
        mean +0.13%, t = 0.45; mean one-way turnover 178%.
      binarybias_longonly: CAGR 13.96% / vol 22.60% / Sharpe 0.69 /
        MaxDD -43.61% (2020-02-05 -> 2020-03-23); long-leg monthly
        mean +1.18% (mostly market beta, not spread edge).
      binarybias_ls_norecency (delta = 0): CAGR 0.53% / vol 16.03% /
        Sharpe 0.11 / MaxDD -51.96%; monthly spread mean +0.04%,
        t = 0.11 — recency weighting helps directionally, as the
        paper claims, but both are statistically zero here.
    Subperiod spreads (headline LS mode): 2015-2019 +0.69%/mo
    (t = 1.70, n = 60); 2020-2021 +0.03%/mo (t = 0.04);
    2022-2023 -0.36%/mo (t = -0.53); 2024-2026 -0.45%/mo
    (t = -0.70). Decile monthly means show NO monotonicity on
    this panel (lowest-BBM decile 1.31%/mo vs second decile
    1.62%/mo vs highest-BBM decile 1.13%/mo).
    VERDICT: PARTIAL. Direction (+), recency ordering (delta =
    0.13 beats delta = 0), and 2015-2019 strength all point the
    paper's way, and the post-2021 fade matches the paper's own
    post-COVID taper note — but the full-period spread is
    statistically zero (t = 0.45 vs paper S&P 500 t = 8.54) and
    there is no decile monotonicity. Plausible mechanisms for
    the gap, in order: (a) window — ours is 2015-2026 only,
    entirely inside the paper's weaker late regime and its
    tapering tail; (b) equal-weighting vs the paper's
    value-weighting (D1); (c) S&P-only large caps vs the full
    CRSP cross-section, where the paper's retail-driven effect
    is strongest. This is NOT a falsification of the paper: a
    2015-2026 S&P-only equal-weighted cut cannot reject a
    1963-2023 value-weighted CRSP result. It does mean the
    strategy, as implementable from repo data, earns no reliable
    spread — do not promote on this evidence alone.
  - Paper map row: added only if/when promoted to
    strategy_binarybias.py (do NOT edit
    data/paper_algorithm_map.csv from the sandbox).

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
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402

DELTA = 0.13  # Da, Huang & Jin (2021) recency decay (paper eq. 2)
MIN_OBS = 15  # paper Sec. 3.1: >= 15 daily returns in formation month
MIN_PRICE = 1.0  # paper Sec. 3.1: end-of-month price >= $1
N_GROUPS = 10  # deciles


def _load_panel(panel_file: str) -> pd.DataFrame:
    """Daily closes from the repo S&P 500 OHLCV panel via ensure_cache.

    Fails loudly (via ensure_cache, fatal) if the cache is missing and
    its registered builder (data/pull_ohlcv.py) cannot regenerate it —
    never silently degrades to a smaller universe.
    """
    path = ensure_cache(panel_file)
    px = pd.read_parquet(path).sort_index()
    close = px["Close"].astype(float)
    close.index = pd.to_datetime(close.index).as_unit("ns")
    close = close[~close.index.duplicated(keep="first")].sort_index()
    close = close[close.index.dayofweek < 5]
    return close.replace(0, np.nan)


def _month_groups(index: pd.DatetimeIndex) -> list:
    """Last trading day of each calendar month present in the panel."""
    months = {}
    for d in index:
        months[(d.year, d.month)] = d
    return [months[k] for k in sorted(months)]


def _compute_signals(close: pd.DataFrame, delta: float):
    """Monthly BBM signals.

    Returns (signals, meta_rows) where signals maps formation
    month-end date -> (long_tickers, short_tickers, bbm_series) and
    meta_rows carries per-signal diagnostics. Formation month m's
    signal is held during calendar month m+1.
    """
    rets = close.pct_change(fill_method=None)
    month_ends = _month_groups(close.index)
    # Trading days per calendar month, in chronological order.
    days_by_month = {}
    for d in close.index:
        days_by_month.setdefault((d.year, d.month), []).append(d)

    signals = {}
    meta_rows = []
    for me_date in month_ends:
        key = (me_date.year, me_date.month)
        days = days_by_month[key]
        if len(days) < MIN_OBS:
            continue
        sub_rets = rets.loc[days]
        n_days = len(days)
        # Oldest day k=0 ... most recent day k=n_days-1.
        w = np.exp(delta * np.arange(n_days, dtype=float))
        signs = np.sign(sub_rets.values)  # NaN stays NaN via mask below
        valid = np.isfinite(sub_rets.values)
        n_obs = valid.sum(axis=0)
        w_valid = (w[:, None] * valid).sum(axis=0)
        bbm_vals = (w[:, None] * np.where(valid, signs, 0.0)).sum(axis=0)
        bbm_vals = np.where(w_valid > 0, bbm_vals / np.maximum(w_valid, 1e-12), np.nan)
        bbm = pd.Series(bbm_vals, index=close.columns)
        me_close = close.loc[me_date]
        eligible = bbm[(n_obs >= MIN_OBS) & (me_close >= MIN_PRICE) & bbm.notna()]
        if len(eligible) < 2 * N_GROUPS:
            continue
        ordered = eligible.sort_values(ascending=True)  # lowest BBM first
        k = len(ordered) // N_GROUPS
        if k < 1:
            continue
        long_tk = ordered.index[:k].tolist()  # P10: most down days
        short_tk = ordered.index[-k:].tolist()  # P1: most up days
        signals[me_date] = (long_tk, short_tk, eligible)
        meta_rows.append(
            {
                "signal_date": me_date,
                "n_eligible": int(len(eligible)),
                "n_long": int(len(long_tk)),
                "n_short": int(len(short_tk)),
                "bbm_long_mean": float(eligible.loc[long_tk].mean()),
                "bbm_short_mean": float(eligible.loc[short_tk].mean()),
            }
        )
    return signals, meta_rows


def _expand_daily_weights(close: pd.DataFrame, signals: dict, long_only: bool) -> pd.DataFrame:
    """Daily target weights: signal at month-end close m is held over
    the trading days after m up to and including the next month-end.
    That mapping IS the single T+1 lag (no extra shift is applied).
    """
    sig_dates = sorted(signals)
    W = pd.DataFrame(0.0, index=close.index, columns=close.columns)
    # Holding month for signal s = the calendar month after s's month.
    day_month = close.index.to_period("M")
    for i, s in enumerate(sig_dates):
        nxt = sig_dates[i + 1] if i + 1 < len(sig_dates) else close.index[-1]
        hold_period = pd.Period(s, freq="M") + 1
        long_tk, short_tk, _ = signals[s]
        hold_days = close.index[(close.index > s) & (close.index <= nxt) & (day_month == hold_period)]
        if len(hold_days) == 0:
            continue
        wl = 1.0 / len(long_tk)
        for t in long_tk:
            W.loc[hold_days, t] = wl
        if not long_only:
            ws = -1.0 / len(short_tk)
            for t in short_tk:
                W.loc[hold_days, t] = ws
    # No zero-filling through warmup: trim leading all-zero rows.
    nz = W.abs().sum(axis=1)
    if (nz > 1e-12).any():
        W = W.loc[nz[nz > 1e-12].index.min() :]
    return W


def _monthly_leg_returns(close: pd.DataFrame, signals: dict):
    """Per-signal holding-month leg returns from month-end closes."""
    rows = []
    day_month = close.index.to_period("M")
    for s, (long_tk, short_tk, _) in sorted(signals.items()):
        hold_period = pd.Period(s, freq="M") + 1
        cand = close.index[(close.index > s) & (day_month == hold_period)]
        if len(cand) == 0:
            continue
        h_end = cand[-1]
        base = close.loc[s]
        end = close.loc[h_end]
        r_long = (end[long_tk] / base[long_tk] - 1.0).mean()
        r_short = (end[short_tk] / base[short_tk] - 1.0).mean()
        rows.append(
            {
                "signal_date": s,
                "holding_end": h_end,
                "ret_long": float(r_long),
                "ret_short": float(r_short),
                "spread": float(r_long - r_short),
            }
        )
    return pd.DataFrame(rows)


# ============================================================
# BINARYBIAS MODE REGISTRY
# ============================================================
BINARYBIAS_MODE_REGISTRY = {
    "binarybias_ls": {
        "label": "Paper headline: long lowest-BBM decile / short "
        "highest-BBM decile, equal-weighted (paper: "
        "value-weighted), monthly rebalance",
        "long_only": False,
        "delta": DELTA,
        "tickers": {"panel": "sp500_ohlcv.parquet", "universe": "repo S&P 500 daily OHLCV panel"},
        "citation": (
            "Fattinger et al. (SSRN 7460480) Tables 1/3: long-short "
            "12.31% p.a. / 1.03%/mo / t = 7.63 / Sharpe 0.98 "
            "(1963-2023, value-weighted, full CRSP universe); "
            "S&P 500 subsample gross 1.10%/mo (Table A7)."
        ),
    },
    "binarybias_longonly": {
        "label": "Investable leg only: long lowest-BBM decile, 100%, no short leg (comparison mode)",
        "long_only": True,
        "delta": DELTA,
        "tickers": {"panel": "sp500_ohlcv.parquet", "universe": "repo S&P 500 daily OHLCV panel"},
        "citation": (
            "Same lowest-BBM decile as binarybias_ls long leg; "
            "short leg disabled. Measures what the long leg alone "
            "delivers without shorting."
        ),
    },
    "binarybias_ls_norecency": {
        "label": "Diagnostic: long-short deciles with delta = 0 "
        "(equal-weighted sign frequency, no recency "
        "weighting) — paper says performance weakens",
        "long_only": False,
        "delta": 0.0,
        "tickers": {"panel": "sp500_ohlcv.parquet", "universe": "repo S&P 500 daily OHLCV panel"},
        "citation": (
            "Paper Sec. 5 / robustness (i): BBM performance weakens "
            "without recency weighting. This mode tests that claim "
            "on the repo panel."
        ),
    },
}

MODE_REGISTRY = BINARYBIAS_MODE_REGISTRY


@dataclass
class BinaryBiasResults:
    B: pd.DataFrame  # daily weights (executed, held during day d)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    meta: pd.DataFrame  # per-signal diagnostics + holding-month returns


class BinaryBias(Algo):
    """Fattinger et al. Binary Bias Measure (BBM) decile strategy."""

    def __init__(
        self,
        long_only: bool = False,
        delta: float = DELTA,
        panel: str = "sp500_ohlcv.parquet",
        mode: str = "binarybias_ls",
        **kwargs,
    ):
        super().__init__(min_history_days=40, **kwargs)
        self.long_only = long_only
        self.delta = delta
        self.panel = panel
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "BinaryBias":
        key = mode if mode in BINARYBIAS_MODE_REGISTRY else mode.lower()
        if key not in BINARYBIAS_MODE_REGISTRY:
            raise ValueError(f"Unknown binarybias mode: {mode}")
        cfg = BINARYBIAS_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return BinaryBias(
            long_only=cfg["long_only"], delta=cfg["delta"], panel=cfg["tickers"]["panel"], mode=key, **kwargs
        )

    def run(self, price_df: pd.DataFrame = None) -> BinaryBiasResults:
        close = _load_panel(self.panel)
        signals, meta_rows = _compute_signals(close, self.delta)
        if not signals:
            raise RuntimeError(
                "binarybias: no valid monthly signals from panel "
                f"{self.panel} — check data/sp500_ohlcv.parquet "
                "(regenerate with data/pull_ohlcv.py via ensure_cache)"
            )
        W = _expand_daily_weights(close, signals, self.long_only)
        daily_rets = close.pct_change(fill_method=None).loc[W.index]
        Xg = daily_rets.add(1.0).fillna(1.0)
        # Weights held during day d earn day d's return; the holding
        # mapping already starts the day after the signal close (T+1).
        port = (W * daily_rets.fillna(0.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        monthly = _monthly_leg_returns(close, signals)
        meta = pd.DataFrame(meta_rows).set_index("signal_date")
        if len(monthly):
            monthly = monthly.set_index("signal_date")
            meta = meta.join(monthly[["holding_end", "ret_long", "ret_short", "spread"]], how="left")
        return BinaryBiasResults(B=W, X=Xg, equity=equity, meta=meta)


__all__ = ["BinaryBias", "BINARYBIAS_MODE_REGISTRY", "BinaryBiasResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        vol = float(r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        dd_end = (eq / eq.cummax() - 1.0).idxmin()
        peak = eq.loc[:dd_end].idxmax()
        return (cagr, vol, sharpe, maxdd, eq.index.min().date(), eq.index.max().date(), peak.date(), dd_end.date())

    print(
        "Paper: full universe 12.31% p.a. / 1.03%/mo / t=7.63 / "
        "Sharpe 0.98 (1963-2023, VW); S&P 500 gross 1.10%/mo, "
        "t=8.54, net 5.52%/yr (Table A7)."
    )
    print(
        "Ours: repo S&P 500 OHLCV panel, EQUAL-weighted legs "
        "(no share counts in panel), full-panel deciles, "
        "gross, T+1, 2015-2026 window."
    )
    for _mode in BINARYBIAS_MODE_REGISTRY:
        _algo = BinaryBias.from_registry(_mode)
        _res = _algo.run()
        _eq = _res.equity
        _c, _v, _s, _d, _a, _b, _pk, _tr = _stats(_eq)
        _m = _res.meta.dropna(subset=["spread"])
        _sp = _m["spread"]
        _t = float(_sp.mean() / (_sp.std(ddof=1) / np.sqrt(len(_sp)))) if len(_sp) > 1 else float("nan")
        # Mean monthly one-way turnover: 0.5 * sum|dW| at each signal.
        _W = _res.B
        _sig_dates = _m.index
        _turns = []
        _prev = None
        for _sd in _sig_dates:
            _w = _W.loc[_W.index > _sd]
            if len(_w) == 0:
                continue
            _cur = _w.iloc[0]
            if _prev is not None:
                _turns.append(0.5 * float((_cur - _prev).abs().sum()))
            _prev = _cur
        _turn = float(np.mean(_turns)) if _turns else float("nan")
        print(
            f"{_mode}: CAGR={_c:.2%} vol={_v:.2%} Sharpe={_s:.2f} "
            f"MaxDD={_d:.2%} (peak {_pk} -> trough {_tr}) "
            f"({_a} -> {_b}); monthly spread mean={_sp.mean():.2%} "
            f"t={_t:.2f} n={len(_sp)}; avg names "
            f"long={_m['n_long'].mean():.0f} short={_m['n_short'].mean():.0f}; "
            f"mean one-way turnover={_turn:.0%}"
        )
