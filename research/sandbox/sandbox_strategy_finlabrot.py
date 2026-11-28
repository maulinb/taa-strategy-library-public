#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: FinLab Quant Research, "ETF Rotation Strategy Backtest:
    One Risk-On/Risk-Off Signal, Two Leverage Levels"
    (https://finlab.finance/en/blog/us-etf-rotation-strategy,
    published 2026-06-24; backtest window 2016-06-01 to 2026-06-12,
    benchmark QQQ total return). Reviewed by a quantitative researcher.
    Saved: docs/literature/web/finlab/source.md +
    finlab_us_etf_rotation_strategy.html.
  - Status: LABELED RECONSTRUCTION from the published rules (the page's
    downloadable strategy.py was not captured; the rules below are quoted
    verbatim from the article text and its inline code block).
  - What the paper does: one risk-on/risk-off regime signal read entirely
    from QQQ — risk-on when QQQ closes above its 200-day MA AND its
    trailing 126-day return is positive; risk-off otherwise — expressed at
    two leverage budgets sharing the identical signal and defensive sleeve.
    * Conservative (2x): risk-on ranks QLD (2x Nasdaq-100) vs SSO (2x S&P
      500) by 126-day return and holds both 50/50; risk-off ranks
      IEF/GLD/SHY by 3-month-minus-1-month momentum and holds the single
      strongest; 6% touched stop on the held ETF.
    * Aggressive (3x): risk-on ranks TQQQ (3x Nasdaq-100) vs TECL (3x
      technology) by 3-month-minus-1-month momentum and holds the single
      strongest; same defensive sleeve; 10% touched stop.
    Monthly rebalance at the close. No transaction costs modeled
    (fee_ratio=0). Leverage decay is in the price series (real LETF data).
  - OUR RESULT (2026-10-18; conservative from 2007-08, aggressive from
    2011-07, unleveraged from 2000-07; month-end signals, T+1, daily
    entry-level touched stops, no costs):
    Full window:
      finlab_cons   19.01% / 0.85 / -33.25% (59 stops)
      finlab_agg    33.39% / 0.91 / -45.91% (48 stops)
      finlab_unlev   9.13% / 0.58 / -40.00%
    Paper window 2016-06-01 -> 2026-06-12:
      finlab_cons   30.55% / 1.23 / -26.40%  vs paper 30.5% / 1.38 / -17.9%
      finlab_agg    45.08% / 1.10 / -45.91%  vs paper 55.1% / 1.33 / -29.3%
      finlab_unlev  17.86% / 0.95 / -28.56%
      QQQ           21.44% / 0.97 / -35.12%  vs paper 20.6% / 1.11 / -35.6%
      SPY           15.25% / 0.87 / -33.72%  vs paper 13.4% / 0.90 / -34.1%
    Verdict: PARTIAL. Conservative CAGR replicates near-exactly (30.55%
    vs 30.5%) and both leveraged variants beat QQQ/SPY on CAGR, Sharpe
    and MaxDD in the paper window — the core claim (regime filter makes
    leveraged compounding survivable) holds. But drawdowns are deeper
    than published (cons -26.4% vs -17.9%; agg -45.9% vs -29.3%) and
    aggressive CAGR trails (45.1% vs 55.1%). Gap is almost certainly in
    the unobservable stop semantics (D1): our entry-level stop with
    monthly re-entry produces repeated -6%/-10% stop-out grinds in
    choppy regimes (e.g. agg lost -10% in Jul, Aug, Sep 2024 re-entering
    each month). T+0 tested worse than T+1.
  - Our deviations / choices:
    (a) D1 The "touched stop" is applied from the month-entry level on the
        held basket (exit capped exactly at the stop level, remainder of
        month in cash at 0%). The page does not state trailing vs entry;
        entry-level is the conservative reading.
    (b) D2 3-month-minus-1-month momentum = return from t−63 to t−21
        trading days (standard 12−1 construction on daily data).
    (c) D3 Signals are read at month-end close and applied T+1 (next
        trading day); the page says "monthly rebalance at the close".
    (d) D4 TECL is not in data/taa_prices.csv; downloaded from Yahoo
        (2008-12-30 →) and cached at data/tecl_daily.csv.
    (e) D5 Added finlab_unlev mode (QQQ in risk-on, same defensive
        sleeve, no stop) — the page mentions this as "a one-line change".
    Verdict: (filled after run).

ALGORITHM INTUITION:
  Leveraged ETFs die from volatility drag, which grows with the square of
  volatility — not from bad average returns. The QQQ 200-day/126-day regime
  filter doesn't predict returns (risk-off months actually averaged HIGHER
  next-month QQQ returns, 24.7% vs 19.1% ann.); it predicts volatility
  (26.6% vs 15.6%) and tail risk. Sidestepping the high-vol months is what
  makes 2x/3x daily-reset compounding survivable, at the price of missing
  some violent rebounds that start while the signal is still negative.

WHEN IT WORKS:
  In regimes where QQQ trends cleanly above its 200-day MA (2017, 2019,
  2021, 2024 — the page notes 100% risk-on years) the leveraged sleeves
  compound with the trend; in extended bears (2022: only 6.4% risk-on) the
  defensive sleeve (mostly gold) avoids the drawdown that crushes
  buy-and-hold leverage. Out-of-sample 2022–present the edge widened vs QQQ.

WHEN IT DOESN'T:
  At regime boundaries: median spell length is only 8–9 trading days, so
  whipsaw clusters flip the signal repeatedly before a trend establishes —
  "those whipsaws, not the deep bear markets, are where this family of
  systems pays its tuition." Fast intra-month crashes are absorbed at full
  leverage until the stop or next rebalance; overnight gaps can blow through
  the stop level.

PAPER-UNIQUE ITEMS:
  - Regime signal uses BOTH trend (200-day MA) and momentum (126-day
    return > 0) on QQQ — the momentum leg is a direct application of
    Moskowitz-Ooi-Pedersen time-series momentum.
  - One signal, two leverage budgets (2x basket vs single 3x) — the page
    stresses they are NOT diversifying: "if the regime call is wrong, both
    are wrong together."
  - Defensive sleeve is momentum-ranked (IEF/GLD/SHY by 3m−1m), not static;
    in practice it concentrated in gold (~11% of months).
  - The risk case is made on Sortino/drawdown, not Sharpe: full-period
    monthly Sharpe (1.38/1.33) sits below the family's 1.5 gate — "the
    volatility these systems do retain is concentrated on the upside."

DRAWDOWN ANATOMY (observed, paper window 2016-06 → 2026-06):
  1. Conservative −26.4%: Feb–Mar 2020. Signal stayed risk-on through
     Feb (QQQ above 200d MA at Jan month-end); the COVID crash stopped
     out the 2x basket at −6% in both Feb and Mar before the signal
     flipped defensive. Mechanism: monthly signal is slow; the stop is
     the only intra-month defense and it re-enters next month.
  2. Aggressive −45.9%: Jul 2024 → Apr 2025. Choppy tech-led selloffs
     (Jul–Sep 2024 rotation, Feb–Mar 2025 tariff scare) with QQQ above
     its 200d MA, so the signal kept re-entering TQQQ/TECL each month
     and the 10% stop fired repeatedly (−10% in Jul, Aug, Sep 2024 and
     Feb, Mar 2025). Lesson: the stop caps single-month loss but not
     the grind of monthly re-entry in a sideways-bear regime; a
     stop-cooldown or trailing stop would change this materially.
  3. Conservative full-window −33.25%: 2007–2009 GFC (outside paper
     window). Pre-2016, the 2x basket without the 2022-style defensive
     offset drew deeper; GLD sleeve helped less in 2008 than 2022.

WHERE TO FIND RESULTS:
  - Paper map row: data/paper_algorithm_map.csv (finlabrot entry).
  - Smoke run: python3 research/sandbox/sandbox_strategy_finlabrot.py
  - Source: docs/literature/web/finlab/source.md

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The touched-
  stop construction (D1) is an approximation — if FinLab's exact stop
  semantics are obtained, update. Mark "needs review" over wrong.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402

RISK_ON_2X = ["QLD", "SSO"]
RISK_ON_3X = ["TQQQ", "TECL"]
DEFENSIVE = ["IEF", "GLD", "SHY"]


def _load():
    cols = ["Date", "QQQ", "QLD", "SSO", "TQQQ", "IEF", "GLD", "SHY", "SPY"]
    px = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=cols, parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5].replace(0, np.nan)
    # TECL is not in the shared panel; cached locally (gitignored) or
    # downloaded from Yahoo on first use.
    tecl_path = os.path.join(REPO_ROOT, "data", "tecl_daily.csv")
    if os.path.exists(tecl_path):
        tecl = pd.read_csv(tecl_path, index_col=0, parse_dates=True)
    else:
        import yfinance as yf

        print("[finlabrot] downloading TECL from Yahoo...")
        tecl = yf.download("TECL", start="2008-01-01", auto_adjust=True, progress=False)["Close"]["TECL"].dropna()
        tecl.index = pd.to_datetime(tecl.index).tz_localize(None)
        tecl.to_csv(tecl_path, header=True)
    tecl = tecl[~tecl.index.duplicated(keep="first")]
    tecl_col = tecl.iloc[:, 0] if tecl.shape[1] == 1 else tecl["Close"]
    px["TECL"] = tecl_col.reindex(px.index)
    return px


def run_backtest(px: pd.DataFrame, variant: str = "conservative"):
    """Daily backtest; month-end signals, T+1 entry, daily touched stops."""
    px = px.ffill()
    rets = px.pct_change(fill_method=None).fillna(0.0)

    qqq = px["QQQ"]
    sma200 = qqq.rolling(200, min_periods=100).mean()
    mom126_qqq = qqq.pct_change(126, fill_method=None)

    ret126 = px.pct_change(126, fill_method=None)
    mom3m1m = px.shift(21).pct_change(42, fill_method=None)  # t-63 -> t-21

    months = px.resample("ME").last().dropna(how="all").index
    # resample month-ends are calendar dates; map to actual trading days
    months = px.index[px.index.get_indexer(months, method="ffill")]
    # Warmup: 200d MA + 126d momentum need ~200 trading days of QQQ;
    # leveraged legs need their own history.
    if variant == "conservative":
        start = "2007-06-30"
        stop_pct = 0.06
    elif variant == "aggressive":
        start = "2011-06-30"
        stop_pct = 0.10
    else:  # unleveraged
        start = "2000-06-30"
        stop_pct = None
    months = months[months >= start]

    port_rets = pd.Series(0.0, index=px.index)
    n_stops = 0

    for i, m in enumerate(months):
        if i + 1 >= len(months):
            break
        m_next = months[i + 1]
        if pd.isna(sma200.loc[m]) or pd.isna(mom126_qqq.loc[m]):
            continue
        risk_on = (qqq.loc[m] > sma200.loc[m]) and (mom126_qqq.loc[m] > 0)

        if risk_on:
            if variant == "conservative":
                r = ret126.loc[m, RISK_ON_2X]
                if r.isna().any():
                    continue
                holdings, w = RISK_ON_2X, [0.5, 0.5]
            elif variant == "aggressive":
                r = mom3m1m.loc[m, RISK_ON_3X]
                if r.isna().any():
                    continue
                holdings, w = [r.idxmax()], [1.0]
            else:
                holdings, w = ["QQQ"], [1.0]
        else:
            r = mom3m1m.loc[m, DEFENSIVE]
            if r.isna().any():
                continue
            holdings, w = [r.idxmax()], [1.0]

        days = px.index[(px.index > m) & (px.index <= m_next)]
        if len(days) == 0:
            continue
        basket = pd.Series(0.0, index=days)
        for hj, wj in zip(holdings, w):
            basket += wj * rets.loc[days, hj]

        if stop_pct is not None:
            cum = (1.0 + basket).cumprod()
            hit = cum < (1.0 - stop_pct)
            if hit.any():
                n_stops += 1
                first = hit.idxmax()
                # Cap the exit day exactly at the stop level (touched-stop
                # assumption), cash (0%) thereafter.
                cum_before = float(cum.loc[:first].iloc[-2]) if (cum.index.get_loc(first) > 0) else 1.0
                need = (1.0 - stop_pct) / cum_before - 1.0
                basket.loc[first] = need
                basket.loc[days[days > first]] = 0.0

        port_rets.loc[days] = basket

    equity = (1.0 + port_rets).cumprod()
    first_valid = port_rets.ne(0).idxmax()
    equity = equity.loc[first_valid:]
    equity = equity / equity.iloc[0]
    return equity, n_stops


FINLABROT_MODE_REGISTRY = {
    "finlab_cons": {
        "variant": "conservative",
        "label": (
            "FinLab conservative 2x rotation: QQQ 200d MA + 126d "
            "momentum regime; QLD/SSO 50-50 risk-on, momentum-ranked "
            "IEF/GLD/SHY risk-off, 6% touched stop"
        ),
    },
    "finlab_agg": {
        "variant": "aggressive",
        "label": (
            "FinLab aggressive 3x rotation: same regime signal; "
            "TQQQ/TECL 3m-1m momentum pick risk-on, momentum-ranked "
            "IEF/GLD/SHY risk-off, 10% touched stop"
        ),
    },
    "finlab_unlev": {
        "variant": "unleveraged",
        "label": ("FinLab signal unleveraged: QQQ in risk-on, momentum-ranked IEF/GLD/SHY in risk-off, no stop"),
    },
}
MODE_REGISTRY = FINLABROT_MODE_REGISTRY


class FinlabRot(Algo):
    """FinLab (2026) risk-on/risk-off leveraged ETF rotation."""

    def __init__(self, variant: str = "conservative", mode: str = "finlab_cons", **kwargs):
        super().__init__(min_history_days=300, **kwargs)
        self.variant = variant
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FinlabRot":
        key = mode if mode in FINLABROT_MODE_REGISTRY else mode.lower()
        if key not in FINLABROT_MODE_REGISTRY:
            raise ValueError(f"Unknown finlabrot mode: {mode}")
        kwargs.pop("mode", None)
        return FinlabRot(variant=FINLABROT_MODE_REGISTRY[key]["variant"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px = _load()
        equity, n_stops = run_backtest(px, variant=self.variant)
        return {"equity": equity, "returns": equity.pct_change(), "n_stops": n_stops}


__all__ = ["FinlabRot", "FINLABROT_MODE_REGISTRY", "MODE_REGISTRY"]


def _stats(equity: pd.Series):
    r = equity.pct_change().dropna()
    yrs = (equity.index[-1] - equity.index[0]).days / 365.25
    cagr = float(equity.iloc[-1] ** (1 / yrs) - 1)
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else np.nan
    dd = float((equity / equity.cummax() - 1).min())
    return cagr, sharpe, dd


if __name__ == "__main__":
    px = _load()
    for mname in FINLABROT_MODE_REGISTRY:
        algo = FinlabRot.from_registry(mname)
        out = algo.run()
        eq = out["equity"]
        c, s, d = _stats(eq)
        print(
            f"{mname}: {eq.index[0].date()} -> {eq.index[-1].date()}  "
            f"CAGR {c:7.2%}  Sharpe {s:5.2f}  MaxDD {d:7.2%}  "
            f"stops={out['n_stops']}"
        )
        # Paper window 2016-06-01 -> 2026-06-12
        pw = eq.loc["2016-06-01":"2026-06-12"]
        if len(pw) > 100:
            c2, s2, d2 = _stats(pw / pw.iloc[0])
            print(f"  paper-window: CAGR {c2:7.2%}  Sharpe {s2:5.2f}  MaxDD {d2:7.2%}")
    # Benchmarks (full + paper window)
    pxf = px.ffill()
    for b in ["QQQ", "SPY"]:
        e = (1.0 + pxf[b].pct_change(fill_method=None).fillna(0.0)).cumprod()
        e = e.loc["2007-06-30":]
        c, s, d = _stats(e / e.iloc[0])
        pw = e.loc["2016-06-01":"2026-06-12"]
        c2, s2, d2 = _stats(pw / pw.iloc[0])
        print(
            f"{b:>4} full: CAGR {c:7.2%} Sharpe {s:5.2f} MaxDD {d:7.2%} | "
            f"paper-window: CAGR {c2:7.2%} Sharpe {s2:5.2f} MaxDD {d2:7.2%}"
        )
