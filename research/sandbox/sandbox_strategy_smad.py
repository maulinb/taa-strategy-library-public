#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SHORT-TERM MOVING AVERAGE DISTANCE (SMAD) — Ko, Wang & Yang (2025).

Signal: at each month-end, SMAD = close / 10-trading-day moving average,
contextualized against the stock's OWN trailing-12-month month-end SMAD
distribution (percentile rank of current SMAD within its 12m history).
Sort the cross-section by that percentile; NEGATIVE predictability:
contrarian LONG the bottom decile (oversold vs own history) / SHORT the
top decile (overbought vs own history). Monthly rebalance, S&P 500 PIT.

SOURCE:
  - Paper: Kuan-Cheng Ko, Yanzhi Wang & Nien-Tzu Yang (2025).
    "Short-Term Moving Average Distance and the Cross-Section of Stock
    Returns." Financial Analysts Journal 81(4), Q4 2025; online
    2025-08-06. DOI: 10.1080/0015198X.2025.2533099.
  - Replication status: LABELED RECONSTRUCTION from the abstract +
    freely-available summaries (FAJ is paywalled; full text NOT read).
    Rule verified from two independent public sources:
      (a) CFA Institute abstract: "distance between the end-of-month
          price and past-10-day moving average"; "investors tend to
          overreact to the information embedded in SMAD when extreme
          short-term prices are more salient, leading to a negative
          return predictability"; salience theory confirmed; SMAD
          predicts the return premia of mispricing anomalies.
      (b) Practitioner summary (the-wealth-expedition.beehiiv.com,
          captured 2026-10-19): SMAD = end-of-month close / 10-day MA;
          "comparing the stock's most recent end-of-month SMAD to its
          values over the past year. If today's end-of-month SMAD is
          outside its typical range... it has often preceded a
          short-term reversal"; high SMAD (price way above average)
          often preceded POOR near-future performance.
  - Assumptions we had to make (labeled A1-A4):
      A1 — Sort key is the CONTEXTUALIZED SMAD (percentile of current
           month-end SMAD within the stock's own trailing-12-month
           month-end SMAD distribution), not the raw close/10d-MA ratio.
           Supported by source (b)'s "values over the past year...
           outside its typical range" language; the abstract is silent
           on contextualization.
      A2 — The 12-month window INCLUDES the current month-end SMAD
           (rank among 12 readings, percentile in (0,1]); excluding it
           shifts every rank by at most 1/12 and rarely changes deciles.
      A3 — Decile legs, equal-weight within leg, monthly rebalance,
           0.5/0.5 gross dollar-neutral for L/S. The abstract reports a
           "SMAD premium" without portfolio-construction detail; decile
           spreads are the standard cross-sectional construction. No
           published CAGR/Sharpe to validate against (abstract gives no
           numbers), so validation is directional only: sign of the
           low-minus-high spread + the incrementality test below.
      A4 — S&P 500 PIT members as the universe (paper used CRSP, per
           FAJ norms; we follow the repo's labeled-reconstruction
           convention). The short-term-reversal literature's profits are
           strongest in SMALL stocks; our large-cap universe is the
           deliberately hard version.
  - How SMAD differs from the repo's two look-alikes (verified by
    reading both files):
      vs strategy_streversal.py (Jegadeesh 1990 / Lehmann 1990):
        Streversal sorts on RAW prior returns — 5-trading-day (weekly
        modes) or 21-trading-day (monthly modes) close-to-close
        formation, no moving average, no contextualization. SMAD sorts
        on close/10d-MA RATIO contextualized against the stock's own
        12m SMAD distribution. These are different characteristics: a
        stock can be DOWN over the prior 21d yet sit at a 12m-HIGH SMAD
        percentile (spiked mid-month, then faded), or UP over 21d at a
        12m-LOW percentile (slow grind with no sharp deviation from
        its 10d average). The incrementality test in run_validation()
        measures exactly this overlap.
      vs strategy_madistance.py (Avramov/Kaplanski/Subrahmanyam via
        Aligrithm): MADIST = 21d-MA / 200d-MA ratio with POSITIVE
        predictability — long the most extended-above-trend decile
        (trend persistence / underreaction). SMAD = close / 10d-MA with
        NEGATIVE predictability — FADE the most extended names
        (overreaction snap-back), and the extension is contextualized
        against the stock's OWN 12m history. Literally opposite bets at
        an order of magnitude different horizons (10d vs 200d
        denominator). If both work, they trade different time scales.
  - Our deviations from the paper: S&P 500 PIT 1995+ instead of CRSP;
    equal-weight instead of (unknown) weighting; close-to-close
    execution (AlgoResult shift-1 convention) instead of the paper's
    (unstated) timing; gross returns, no cost model in equity
    (turnover reported for the cost discussion).

ALGORITHM INTUITION:
  When a stock's price sits far from its own recent 10-day average —
  far beyond what the stock's own last-12-months distribution calls
  normal — the move is SALIENT. Recency bias and the belief-adjustment
  model (Hogarth & Einhorn) say investors overweight the salient
  recent move: they chase the spike and dump the plunge, pushing the
  price past fundamentals. The bet is the snap-back: the washed-out
  (bottom-percentile SMAD) bounce and the euphoric (top-percentile
  SMAD) fade, over the next month. Contextualization is the point:
  "far from the average" means nothing until you know what far means
  FOR THIS STOCK — a 4% deviation is noise for a biotech and a five-
  sigma event for a utility.

WHEN IT WORKS:
  Choppy, news-driven, range-bound markets where sharp deviations from
  the 10d trend are liquidity/attention events rather than real
  information (2015-2019 stretches, post-earnings overreactions). Works
  when the "oversold" label is overreaction, not a broken business.

WHEN IT DOESN'T:
  Real-information regimes: when the deviation IS the news (earnings
  blowups, fraud, takeovers), the contextualized percentile keeps
  screaming "oversold" while the stock reprices permanently — the long
  leg catches falling knives (same failure mode as weekly streversal).
  Trending / crash markets: persistent repricing defeats any snap-back
  bet (2020 COVID crash, 2022 bear). And in calm low-volatility grinds
  the 12m-percentile sort is mostly noise (everyone's SMAD hovers near
  its median), so the deciles churn on trivia — turnover bleeds.

PAPER-UNIQUE ITEMS:
  - The signal: close / 10-day MA at MONTH-END (not intraday, not
    weekly). 10 days is much shorter than the literature's usual
    21d/200d MA-distance constructions.
  - Contextualization against the stock's OWN 12m SMAD history — the
    distinguishing feature. The sort is on "how extreme is this month's
    deviation FOR THIS STOCK", a stock-specific salience gauge, not a
    raw ratio.
  - NEGATIVE predictability (fade the extended names), explained by
    salience theory / overreaction — the opposite sign of MA-distance
    (positive) and the same sign as short-term reversal (but a
    different characteristic — see A-note above).
  - SMAD predicts the return premia of MISPRICING anomalies (abstract)
    — the paper positions it as an anomaly-timing characteristic, not
    just a standalone sort.

DRAWDOWN ANATOMY:
  (Episodes below are OBSERVED on our 1996-01-31 -> 2026-10-09 S&P 500 PIT
  window, gross of costs, close-to-close execution. The paper gives no
  numbers to validate against.)
  - Episode 1: smad_ls. Peak 2000-10-04 -> trough 2001-04-03 (-14.10%),
    recovered 2001-09-18. Cause: dot-com unwind / momentum persistence.
    Mechanism: the short-overbought leg bled as extended mega-cap tech
    kept ripping into the top while the long-oversold leg held value
    traps. Lesson: SMAD fades SALIENT moves; when the salient move is
    the start of a persistent repricing (bubble top), the fade is early
    and the short leg carries the pain. [observed]
  - Episode 2: smad_ls. Peak 2025-02-21 -> trough 2026-03-06 (-12.93%,
    second-deepest; not yet recovered at 2026-10-09). Cause: 2025-2026
    mega-cap melt-up persistence. Mechanism: same as Episode 1 — the
    overbought decile kept winning. Consistent with the subperiod decay:
    spread CAGR +9.69% (1996-2007) -> +3.32% (2008-2012) -> +1.25%
    (2020) -> +0.77% (2021-2026). [observed]
  - Episode 3: smad_longonly. Peak 2008-05-19 -> trough 2009-03-09
    (-53.92%), recovered 2010-03-17. Cause: GFC — real-information
    selloff. Mechanism: the contextualized percentile stayed pinned at
    the bottom decile while financials repriced permanently; the
    long-oversold leg caught falling knives with no short offset.
    Lesson: the long-only mode is a crash-magnifier, exactly like the
    reversal long-losers leg. [observed]
  - Structural note (inferred): in calm low-volatility grinds the 12m-
    percentile sort is mostly noise (everyone's SMAD hovers near its
    own median), so deciles churn on trivia — but measured turnover is
    only ~0.5x/year one-way, so the bleed is small; the real risk is
    regime, not churn.

WHERE TO FIND RESULTS:
  - Sandbox: research/sandbox/sandbox_strategy_smad.py (this file)
  - Validation CSV: research/sandbox/data/smad_validation.csv
    (written by run_validation())
  - Headline (1996-01-31 -> 2026-10-09, S&P 500 PIT, gross, monthly):
    smad_ls 5.10% CAGR / 0.70 Sharpe / -14.10% MaxDD; smad_longonly
    19.78% / 0.92 / -53.92% (long-only flattered by the known
    delisted-constituent coverage gap — missing bankruptcies = dodged
    losers; the L/S spread +5.17%/yr, t=4.51 is the honest headline).
    Incrementality vs strategy_streversal.monthly_ls (141 shared
    months): alpha +2.54%/yr, beta +0.24, R^2 0.141, corr +0.38 —
    distinct characteristic, KEEP candidate.
  - Paper page: docs/literature/web/ko_wang_yang_smad_2025/
    (source.md + paper-page.pdf; FAJ paywalled, abstract captured)
  - Sweep note:
    ~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/research_2026-10-19.md
  - Not in the paper map (sandbox only; promotion is on Maulin's review).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  contextualization choice (A1: percentile-within-own-12m, A2:
  including-current) is the load-bearing assumption — if the full paper
  is ever read and the sort turns out to be on RAW SMAD, the SOURCE
  block and the sort key must change together, and the incrementality
  verdict must be re-run. When in doubt, mark a section "needs review"
  rather than leaving it wrong.
"""

import logging
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import members_on
from result import AlgoResult

log = logging.getLogger(__name__)

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_prices.parquet"],
    "csv": [],
}

# ============================================================
# MODE REGISTRY
# ============================================================
SMAD_MODE_REGISTRY = {
    "smad_ls": {
        "label": "SMAD contrarian deciles L/S (low-SMAD long / high-SMAD short, monthly)",
        "tickers": {"cash": "BIL"},
        "citation": (
            "Ko, Wang & Yang (2025, FAJ 81(4)): short-term MA distance "
            "(close/10d-MA, contextualized vs own 12m history) has "
            "NEGATIVE return predictability via overreaction/salience. "
            "Faithful contrarian decile construction. Labeled "
            "reconstruction, S&P 500 PIT."
        ),
        "long_only": False,
    },
    "smad_longonly": {
        "label": "SMAD contrarian long-only (low-SMAD decile, monthly)",
        "tickers": {"cash": "BIL"},
        "citation": (
            "Long leg of the Ko, Wang & Yang (2025) SMAD sort: stocks "
            "oversold relative to their own 12m SMAD history snap back. "
            "Labeled reconstruction, S&P 500 PIT."
        ),
        "long_only": True,
    },
}

MODE_REGISTRY = SMAD_MODE_REGISTRY

MA_WINDOW = 10  # 10-trading-day moving average (paper)
HIST_WINDOW = 12  # contextualization: own trailing-12m month-end SMADs
MIN_ELIGIBLE = 100  # skip signals with a thinner cross-section


# ============================================================
# DATA LOADING
# ============================================================
_panel_cache = {}


def _load_panel():
    if "px" in _panel_cache:
        return _panel_cache["px"]
    px = pd.read_parquet(ensure_cache("sp500_prices.parquet")).sort_index()
    # normalize BOTH sides of any datetime merge to datetime64[ns] (repo
    # convention, Oct 17 2026): parquet index is already ns, tz-naive.
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.columns = [c.replace(".", "-") for c in px.columns]
    _panel_cache["px"] = px
    return px


def _pct_within_history(w):
    """Percentile rank of the current month-end SMAD within the stock's
    own trailing-12-month month-end SMAD distribution (A1/A2): includes
    the current reading; ties get average rank. Returns a value in
    (0, 1]."""
    v = w[-1]
    lt = np.sum(w < v)
    eq = np.sum(w == v)
    return (lt + 0.5 * eq) / len(w)


# ============================================================
# STRATEGY
# ============================================================
class SmadAlgo(Algo):
    PIT_MANAGED_UNIVERSE = True  # loads own panel; runner supplies minimal frame
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "SmadAlgo":
        key = mode.lower()
        if key not in SMAD_MODE_REGISTRY:
            raise ValueError(f"Unknown SMAD mode: {mode}")
        cfg = SMAD_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return SmadAlgo(
            mode=key,
            tickers=tickers,
            long_only=kwargs.pop("long_only", cfg["long_only"]),
            **kwargs,
        )

    def __init__(self, mode="smad_ls", tickers=None, long_only=False, index="sp500", **kwargs):
        super().__init__(**kwargs)
        self.mode = mode
        # Ticker ROLES live in config; logic never uses ticker literals.
        self.tickers = dict(tickers) if tickers else {}
        self.long_only = bool(long_only)
        self.index = index
        self.investable = []
        self._picks = {}  # month -> {"long": [...], "short": [...]}
        self._pct = None  # month-end contextualized-SMAD percentile panel

    # --------------------------------------------------------
    def _compute_monthly_weights(self, px_daily):
        px = _load_panel()
        # Last trading day of each calendar month (trading-day labels, so
        # signals never land on non-trading days).
        any_px = px[px.notna().any(axis=1)]
        sig_dates = any_px.groupby(any_px.index.to_period("M")).tail(1).index
        sig_dates = pd.DatetimeIndex(sorted(sig_dates.unique()))
        sig_dates = pd.to_datetime(sig_dates).tz_localize(None)  # ns, naive

        # Month-end SMAD = close / 10-trading-day MA (A3: MA includes the
        # signal day's close — this is the paper's end-of-month reading).
        ma10 = px.rolling(MA_WINDOW, min_periods=MA_WINDOW).mean()
        smad = px / ma10
        smad_m = smad.reindex(sig_dates)
        # Contextualized SMAD: percentile of current month-end SMAD within
        # the stock's own trailing-12m month-end SMAD distribution (A1/A2).
        pct = smad_m.rolling(HIST_WINDOW, min_periods=HIST_WINDOW).apply(_pct_within_history, raw=True)
        self._pct = pct
        self._sig_dates = sig_dates

        tickers = list(px.columns)
        self.investable = tickers
        B = pd.DataFrame(0.0, index=sig_dates, columns=tickers)

        for T in sig_dates:
            prow = pct.loc[T].dropna()
            if len(prow) < MIN_ELIGIBLE:
                continue  # too thin to form deciles; skip signal
            try:
                pit = set(members_on(self.index, T.date().isoformat()))
            except FileNotFoundError as e:
                raise RuntimeError(str(e)) from e
            cand = prow.index[prow.index.isin(pit)]
            if len(cand) < MIN_ELIGIBLE:
                continue
            ranked = prow.loc[cand].sort_values()  # ascending: low = oversold
            n = len(ranked)
            d = max(1, n // 10)
            longs = ranked.index[:d].tolist()
            shorts = ranked.index[-d:].tolist()
            self._picks[T] = {"long": longs, "short": shorts}
            if self.long_only:
                w = 1.0 / len(longs)
                B.loc[T, longs] = w
            else:
                wl, ws = 0.5 / len(longs), -0.5 / len(shorts)
                B.loc[T, longs] = wl
                B.loc[T, shorts] = ws
        # Drop skipped (all-zero) signal rows — never trade to cash by accident.
        B = B.loc[B.abs().sum(axis=1) > 1e-12]
        # No zero-filling through the warmup: the first valid signal needs
        # 12 monthly SMADs (each needing a 10d MA), so rows before the first
        # signal simply do not exist. Signals start ~month 13 of the panel.
        self._first_signal = B.index[0] if len(B) else None
        return B

    def compute_valid_start_date(self, prices_daily):
        if getattr(self, "_first_signal", None) is not None:
            return self._first_signal
        return prices_daily.index[0]

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        B_m = self._compute_monthly_weights(prices_daily)
        if B_m.empty:
            raise ValueError("No valid SMAD signals in sample.")
        start = self.compute_valid_start_date(prices_daily)
        px = prices_daily.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        # AlgoResult shifts B by 1 day internally: decision-month labels,
        # weights held from the next trading day (no lookahead).
        B_d = B_m.reindex(px.index).ffill().fillna(0.0).reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        # single-stock sleeve: load constituent panel internally
        px = _load_panel()
        return self.run_daily_direct(px)


# ============================================================
# VALIDATION
# ============================================================
def _monthly_returns(r_daily: pd.Series) -> pd.Series:
    # AlgoResult.r is a gross return FACTOR (1 + daily return); compound
    # directly.
    return r_daily.resample("ME").prod() - 1.0


def run_validation():
    """(a) Sign test: is the low-minus-high SMAD spread positive (the
    paper's negative-predictability claim)? (b) INCREMENTALITY TEST vs
    strategy_streversal.py monthly_ls on the same universe: regress the
    SMAD spread on the streversal spread; if SMAD adds nothing beyond
    streversal, the verdict is REJECT."""
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    print("=" * 72)
    print("SMAD — validation (Ko, Wang & Yang 2025, labeled reconstruction)")
    print("=" * 72)

    results, spreads = {}, {}
    for mode in SMAD_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        algo = SmadAlgo.from_registry(mode)
        res = algo.run(None)
        eq, r = res.equity, res.r
        stats = compute_stats(eq)
        n_sig = len(algo._picks)
        avg_names = np.mean([len(v["long"]) + len(v["short"]) for v in algo._picks.values()]) if algo._picks else 0
        # Annual one-way turnover from month-to-month weight changes.
        B_m = res.B.loc[res.B.abs().sum(axis=1) > 1e-12]
        to_ann = float((B_m.diff().abs().sum(axis=1).mean() / 2.0) * 12.0)
        print(
            f"  {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {stats['CAGR']:.2%}  Sharpe {stats['Sharpe']:.2f}  "
            f"MaxDD {stats['MaxDD']:.2%}"
        )
        print(
            f"  signals {n_sig}  avg names/signal {avg_names:.0f}  "
            f"annual one-way turnover {to_ann:.1f}x (gross, no costs)"
        )
        spreads[mode] = _monthly_returns(r)
        results[mode] = {
            "CAGR": stats["CAGR"],
            "Sharpe": stats["Sharpe"],
            "MaxDD": stats["MaxDD"],
            "start": str(eq.index[0].date()),
            "end": str(eq.index[-1].date()),
            "signals": n_sig,
            "avg_names": avg_names,
            "annual_turnover": to_ann,
        }

    # (a) Spread sign test on the L/S mode (low-SMAD long / high-SMAD
    # short, 0.5/0.5 gross). Positive mean => negative predictability
    # confirmed (contrarian spread pays).
    spr = spreads["smad_ls"].dropna()
    mu_ann = float(spr.mean() * 12.0)
    sd_ann = float(spr.std() * np.sqrt(12.0))
    t_stat = float(spr.mean() / (spr.std() / np.sqrt(len(spr)))) if spr.std() > 0 else float("nan")
    sharpe = mu_ann / sd_ann if sd_ann > 0 else float("nan")
    print("\n(a) SPREAD SIGN TEST (smad_ls low-minus-high, monthly):")
    print(f"    annualized mean {mu_ann:+.2%}, Sharpe {sharpe:+.2f}, t-stat {t_stat:+.2f} over {len(spr)} months")
    print(
        "    => "
        + (
            "NEGATIVE-PREDICTABILITY CONFIRMED (spread > 0)"
            if mu_ann > 0
            else "SPREAD NEGATIVE — paper's sign NOT confirmed on this universe/window"
        )
    )
    results["spread_sign_test"] = {"mean_ann": mu_ann, "sharpe": sharpe, "t_stat": t_stat, "n_months": len(spr)}

    # (b) Incrementality vs strategy_streversal.py monthly_ls on the same
    # universe: same monthly rebalancing, same PIT membership, both
    # contrarian. OLS: smad_spread = alpha + beta * strev_spread + eps.
    # Verdict: material positive alpha (or low correlation) => SMAD is a
    # distinct characteristic worth keeping; ~zero alpha with high R^2 =>
    # SMAD is streversal in a trench coat => REJECT.
    print("\n(b) INCREMENTALITY TEST vs strategy_streversal.monthly_ls:")
    inc = {}
    try:
        import strategy_streversal as strev

        strev_algo = strev.ShortTermReversal.from_registry("monthly_ls")
        strev_res = strev_algo.run(None)
        strev_spr = _monthly_returns(strev_res.r).dropna()
        common = spr.index.intersection(strev_spr.index)
        y = spr.loc[common].to_numpy()
        x = strev_spr.loc[common].to_numpy()
        X = np.column_stack([np.ones_like(x), x])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        alpha_m, beta_m = float(beta[0]), float(beta[1])
        yhat = X @ beta
        ss_res = float(np.sum((y - yhat) ** 2))
        ss_tot = float(np.sum((y - y.mean()) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
        corr = float(np.corrcoef(x, y)[0, 1]) if len(y) > 2 else float("nan")
        alpha_ann = alpha_m * 12.0
        print(f"    overlap months: {len(common)} ({common[0].date()} -> {common[-1].date()})")
        print(f"    alpha (annualized) {alpha_ann:+.2%}/yr, beta {beta_m:+.2f}, R^2 {r2:.3f}, corr {corr:+.2f}")
        if abs(alpha_ann) < 0.01 and r2 > 0.5:
            verdict = "REJECT — SMAD adds nothing beyond streversal (~zero alpha, high R^2): same characteristic."
        elif corr > 0.7 and alpha_ann <= 0.01:
            verdict = "REJECT — SMAD is highly correlated with streversal and carries no incremental alpha."
        elif alpha_ann > 0.01:
            verdict = (
                "KEEP CANDIDATE — positive incremental alpha over "
                "streversal; SMAD is a distinct characteristic. "
                "Recommend promotion review."
            )
        else:
            verdict = (
                "UNCLEAR — low correlation but no incremental "
                "alpha; likely a noisy/weak sort. Recommend REJECT "
                "unless the full paper justifies the construction."
            )
        print(f"    VERDICT: {verdict}")
        inc = {
            "alpha_ann": alpha_ann,
            "beta": beta_m,
            "r2": r2,
            "corr": corr,
            "n_months": len(common),
            "verdict": verdict,
        }
    except Exception as e:
        print(f"    could not run streversal comparison: {type(e).__name__}: {e}")
        inc = {"error": f"{type(e).__name__}: {e}", "verdict": "INCOMPLETE — rerun after fixing the comparison."}
    results["incrementality"] = inc

    out_dir = os.path.join(HERE, "data")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "smad_validation.csv")
    rows = []
    for mode in SMAD_MODE_REGISTRY:
        r = dict(results[mode])
        r["mode"] = mode
        rows.append(r)
    r = dict(results["spread_sign_test"])
    r["mode"] = "SPREAD_SIGN_TEST"
    rows.append(r)
    r = {k: v for k, v in results["incrementality"].items()}
    r["mode"] = "INCREMENTALITY_VS_STREVERSAL"
    rows.append(r)
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")
    return results


def main():
    run_validation()


if __name__ == "__main__":
    main()
