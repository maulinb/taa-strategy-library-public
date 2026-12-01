#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper: Richman, Peter, "Beyond Binary: A Ternary Regime Framework for
    Tactical Asset Allocation" (TRAF), SSRN 6683618, posted May 8, 2026.
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6683618
  - Status: VERIFIED against the full PDF (docs/literature/
    ssrn-6683618.pdf, 18 pp, supplied by Maulin 2026-11-08; the
    earlier LABELED RECONSTRUCTION status is superseded). The exact
    rule is: 13-month EMA slope + MACD-histogram (12/26/9) slope,
    both measured month-over-month; Green = both rising, Red = both
    falling, Blue = any disagreement (incl. a flat slope); Green ->
    100% equity, Red -> 100% T-bills, Blue -> hold the prior
    allocation; signals at month-end t, implemented for month t+1.
    Equity = VFINX adjusted close (total return); defensive =
    FRED TB3MS / 12 monthly. Window Jan 1977-Feb 2026 (590 months),
    36-month warm-up from Jan 1973, no trades during warm-up.
  - Published (full PDF, Exhibit 1, 1977-2026):
      TRAF Sticky: CAGR 11.21%, Vol 9.84%, Sharpe 0.63, Sortino 0.89,
        MaxDD -14.15%, Ulcer 2.84, Turnover 64.20%/yr.
      S&P 500 B&H: CAGR 11.42%, Vol 15.12%, Sharpe 0.44, Sortino 0.62,
        MaxDD -50.97%, Ulcer 12.45, Turnover 0%.
      Binary Elder: CAGR 10.85%, Vol 11.23%, Sharpe 0.52, Sortino 0.74,
        MaxDD -19.82%, Ulcer 4.12, Turnover 112.40%/yr.
    Regime counts Jan 1977-Feb 2026: Green 281 (47.6%), Red 77
    (13.1%), Blue 232 (39.3%). Sensitivity (Exhibit 6): Sharpe 0.58
    (EMA 10), 0.61 (12), 0.63 (13, base), 0.62 (15), 0.60 (18), 0.59
    (20) — a plateau across EMA 10-20. Sub-period TRAF CAGRs
    (Exhibit 4): 1977-82: 12.1% / -6.2%; 1983-99: 17.9% / -10.4%;
    2000-09: 5.4% / -14.1%; 2010-21: 13.5% / -11.1%; 2022-26:
    9.1% / -13.8% (CAGR / MaxDD). The author's replication code was
    fetched Nov 8, 2026 and is archived at
    docs/literature/richman-6683618-replication-code.txt. It implements
    the same stated slope rule and next-month timing; on our panel it
    also fails to reproduce the published headline statistics.
  - Measured (this build, paper-faithful rule, 0 bps; __main__ prints
    measured vs published per mode):
      Paper window Jan 1977-Feb 2026 (590 months):
      ternary_ema13: CAGR=10.64% (publ 11.21%), Vol=11.96% (9.84%),
        Sharpe=0.55 (0.63), Sortino=0.89 (0.89), MaxDD=-24.18%
        (-14.15%), Ulcer=6.90 (2.84), Turnover=97.6%/yr (64.2%),
        regimes G286 R71 B233 (publ G281 R77 B232), switches=48,
        equity months=80.7%.
      ternary_ema11: CAGR=10.74%, Vol=11.84%, Sharpe=0.56,
        Sortino=0.91, MaxDD=-24.18%, Ulcer=6.73, Turn=105.8%/yr,
        regimes G286 R81 B223.
      ternary_ema15: CAGR=10.44%, Vol=12.17%, Sharpe=0.53,
        Sortino=0.84, MaxDD=-24.18%, Ulcer=7.27, Turn=93.6%/yr,
        regimes G286 R65 B239.
      Full window to Sep 2026: ema13 10.76%/12.02%/0.56/-24.18%/
        Ulcer 6.86; ema11 10.86%/11.90%/0.57/-24.18%/6.69; ema15
        10.56%/12.23%/0.54/-24.18%/7.23.
      S&P 500 total-return anchor (paper window, spliced series):
        CAGR=11.64% (publ 11.42%), Vol=14.95% (15.12%), Sharpe=0.53
        (0.44), Sortino=0.83 (0.62), MaxDD=-50.78% (-50.97%),
        Ulcer=12.23 (12.45) — data and window confirmed.
    Verdict: PARTIAL — rule now VERIFIED, gap STANDS. Fixing the one
    real reconstruction error (the Nov 8 build used the MACD
    histogram's SIGN; the paper uses its SLOPE) moved ema13 from
    9.54%/Ulcer 7.26 to 10.64%/Ulcer 6.90 and, decisively, the regime
    counts now match the paper (G286/R71/B233 vs G281/R77/B232,
    vs G361/R113/B116 for the sign rule) — the classification rule
    is the paper's. But the headline numbers are NOT reproduced:
    CAGR 0.57pp low, vol 2.12pp high, MaxDD -24.18% vs -14.15%,
    Ulcer 6.90 vs 2.84, turnover 97.6% vs 64.2%/yr. The MaxDD gap
    is arithmetically irreconcilable with the stated rule: the Sep
    1987 regime is Blue holding prior equity under the verified
    rule, so the portfolio takes the full -21.5% October 1987
    equity month — any faithful implementation has MaxDD at or
    below -21.5%, never -14.15%. A same-month (lookahead) timing
    variant dodges Oct 1987 (Ulcer 2.23) but overshoots CAGR to
    17.74% and Sharpe to 1.18, so it is not the paper's rule
    either. The paper's Binary Elder comparator is likewise not
    reproduced (ours 7.84%/Ulcer 4.54 vs publ 10.85%/4.12, same
    Green-else-cash reading). The published Exhibit 1 numbers
    therefore cannot be produced from the stated rule on the
    stated data: the gap is a PAPER-SIDE inconsistency (its
    backtest code evidently differs from its text — the paper
    discloses AI-assisted coding), not a reconstruction error.
    DO NOT promote as a validated replication; promote only as a
    paper-faithful implementation with a documented known
    discrepancy, if at all. Author's replication code fetched Nov 8,
    2026 (archived at docs/literature/richman-6683618-replication-
    code.txt): it implements exactly this slope rule with next-month
    timing, and run on our own panel it gives 10.77%/0.56/-24.18%/
    Ulcer 6.88 — our numbers, not the paper's. The gap is therefore
    confirmed against the author's own code; only his input CSVs
    (not shared) could change the result.

ALGORITHM INTUITION:
  Binary regime filters force a choice every month: in or out. When the
  trend signal (EMA slope) and the momentum signal (MACD histogram
  slope) disagree, that forced choice is a coin flip — and flipping it
  every month is what generates whipsaw turnover and the round-trip
  losses that eat a binary model's edge. TRAF's bet is that
  disagreement is itself informative: it is a distinct, observable
  third state, not noise to be resolved. In Blue months the portfolio
  simply does nothing, holding whatever it held. The cost is lag — a
  Blue month at a turning point delays the exit or the re-entry by a
  month — but the payoff is that the portfolio only trades on
  agreement, so it spends far fewer months churning at tops and
  bottoms. The Elder Impulse System is the vehicle because it is
  exactly two signals that can disagree: EMA slope (trend) and MACD
  histogram slope (momentum).

WHEN IT WORKS:
  Trending markets with clean agreement: sustained bull phases where
  EMA rises and the MACD histogram rises (portfolio 100% equity,
  capturing the premium), and sustained bears where both agree
  negative (100% T-bills, sidestepping the drawdown). Long, grinding
  bears are the best case — the 2000-02 and 2008 episodes are where the
  Ulcer Index improvement comes from. Works when disagreement months
  cluster around turning points and resolve in the direction of the
  prior regime, so holding is right more often than switching.

WHEN IT DOESN'T:
  Fast V-shaped reversals: a Blue month at the bottom delays re-entry,
  so the portfolio misses the first leg of the recovery in T-bills
  (the 2009 and 2020 bottoms are the expensive Blues). Prolonged
  disagreement in a choppy, range-bound market: the sticky rule holds a
  stale allocation while the market drifts the other way — the price of
  patience. A bear that begins with a long Blue disagreement phase
  (EMA still rising while momentum has already turned) rides the first
  leg down in equities. The worst drawdown in our window is -24.18%
  (Oct 1987, a one-month crash no monthly system can dodge): the
  sticky rule mitigates grinding bears, it does not eliminate them.
  Note the paper claims MaxDD -14.15% — impossible under its own
  stated rule, since the portfolio holds equities through Oct 1987
  (Sep 1987 is Blue holding prior equity) and that month alone is
  -21.5%; see SOURCE verdict and DRAWDOWN ANATOMY.

PAPER-UNIQUE ITEMS:
  - Three regimes from ONE indicator system (Elder Impulse), not from a
    separate trend + momentum pair: Green = EMA rising AND MACD
    histogram RISING (slope, not sign — the Nov 8 build used the
    histogram's sign and was wrong; corrected 2026-11-08 after the
    full PDF arrived); Red = EMA falling AND MACD histogram falling;
    Blue = any disagreement. Most ternary models add a third rule; this
    one reads the disagreement out of a single system.
  - The Blue state is STATE-PERSISTENT (sticky), not a neutral third
    allocation: Blue holds the prior 100/0 allocation rather than
    moving to 50/50 or cash. That is the whole turnover story.
  - Robustness claimed across EMA 11-15 months (abstract) and a Sharpe
    plateau across EMA 10-20 (Exhibit 6) — implemented here as three
    modes, one per EMA length (11/13/15).
  - Defensive leg is a T-bill TOTAL-RETURN approximation (TB3MS/12),
    not a T-bill ETF and not zero-yield cash.
  - VERIFIED ASSUMPTIONS (checked against the full PDF 2026-11-08;
    the Nov 8 LABELED RECONSTRUCTION labels are superseded):
    (A1) MACD is the standard 12/26/9: MACD line = EMA(12) - EMA(26)
      of monthly closes, signal line = EMA(9) of the MACD line,
      histogram = MACD line - signal line. VERIFIED — the paper
      states these parameters explicitly.
    (A2) Regime = joint SLOPES: rising iff the indicator's value
      exceeds its prior-month value; falling iff below; a flat
      slope on either engine counts as disagreement (Blue).
      VERIFIED in definition from the paper's Methodology ("the
      slopes of both indicators are determined by calculating the
      change in their values from the previous month"). CORRECTED
      2026-11-08: the Nov 8 implementation used the histogram's
      SIGN (hist > 0) instead of its slope — that build's regime
      counts (G361/R113/B116) did not match the paper's
      (G281/R77/B232); the slope implementation does (G286/R71/B233
      for ema13). The sign variant is retained nowhere; do not
      reintroduce it.
    (A3) Signal timing: the regime is determined at month-end t from
      closes through t and applied to month t+1 returns. Strictly
      non-anticipative; no lookahead. VERIFIED — the paper's
      Execution Timing section states this explicitly.
    (A4) Initial allocation (before the first signal, Dec 1976) is
      100% equity. The first Blue month therefore holds equity.
      UNVERIFIED — the paper is silent on the starting allocation
      (it says only that no trades occur during the warm-up). Kept;
      affects only the first Blue months.
    (A5) Equity leg = S&P 500 TOTAL RETURN, spliced: 1977-1992 from
      ^GSPC price returns plus the Shiller monthly dividend
      (annual dividend rate D/12 divided by the prior month-end price);
      1993-2026 from SPY Adj Close total returns (yfinance). The
      paper uses VFINX adjusted closes (total return). SUBSTANTIALLY
      VERIFIED — our spliced anchor reproduces the paper's B&H on
      the paper window within 0.22pp CAGR (11.64% vs 11.42%),
      0.17pp vol, 0.19pp MaxDD, 0.22 Ulcer. Data fix 2026-11-08:
      the splice had a one-month hole at Jan 1993 (SPY's first
      trade was 1993-01-29, so its first pct_change is NaN); the
      boundary is now <= 1993-01-31 so Jan 1993 comes from the
      Shiller series. The hole moved measured figures by <0.02pp
      but broke numpy-based stats (Sortino was NaN).
    (A6) Only the trend EMA length varies across modes (11/13/15);
      the MACD (12/26/9) and the signal line (9) are fixed.
      VERIFIED — the paper varies only the EMA lookback (10-20).
    (A7) Indicators are computed on the TOTAL-RETURN (adjusted)
      close — the paper's VFINX adjusted closing prices — not the
      price-only ^GSPC close. VERIFIED from the paper's Data section
      ("Adjusted closing prices are used so that dividends ... are
      fully reinvested"). Implemented as the cumulated eq_tr series.
      Price-close indicators give near-identical regime counts
      (G282/R85/B223) and slightly worse performance (10.52% vs
      10.64% CAGR for ema13), so this choice is not what drives
      the replication gap.
  - Replication status: VERIFIED RULE against the full PDF; the
    remaining gap is a documented PAPER-SIDE inconsistency (see
    SOURCE verdict), not a reconstruction error.

DRAWDOWN ANATOMY:
  - Episode: October 1987 crash [observed, this build, paper-faithful
    slope rule]. Worst drawdown in the window: -24.18% (peak Oct 1987,
    trough Mar 1988, recovery Jul 1989; S&P 500's worst is -50.78%).
    Mechanism: the Sep 1987 month-end regime was Blue (EMA still
    rising, histogram falling) holding prior equity, so the portfolio
    took the full -21.5% October in equities; Red arrived only at the
    Oct month-end and the portfolio sat in T-bills from November.
    Lesson: a MONTHLY system cannot dodge a one-month crash — and
    this episode is the proof the paper's published MaxDD (-14.15%)
    cannot come from the stated rule: any faithful implementation
    holds equities in Oct 1987 and therefore has MaxDD at or below
    -21.5%. See SOURCE verdict.
  - Episode: 2008 financial crisis [observed, this build]. Drawdown
    -17.73% (peak Jan 2008, trough Jun 2008, recovery Apr 2010).
    Mechanism: Blue holds at the Nov and Dec 2007 month-ends
    kept the portfolio in equities through the -6.0% January; Red
    arrived at the Jan 2008 month-end (cash Feb-Apr, Blue holding
    cash in May); a Green re-entry at the May month-end put it back
    into equities for June's -8.6% decline. Lesson: the slope rule's Blue holds delay exits AND its
    quick Green re-entries can buy back into a falling market — the
    sticky rule's cost shows up as drawdown depth in grinding bears,
    not just as lagged re-entry. (The Nov 8 sign-rule build did
    better here, -10.70% — the slope rule trades some 2008
    protection for the faster COVID exit below.)
  - Episode: 2022 bear market [observed, this build]. Drawdown
    -16.74% (peak Jan 2022, trough Dec 2022, recovery Jul 2023).
    Mechanism: repeated Green/Blue months kept the portfolio mostly
    in equities through the grinding 2022 decline, with Red exits
    too brief to shelter much of it. Lesson: a slow, choppy bear
    with frequent momentum upticks defeats a monthly regime filter
    that re-enters on any Green month.
  - Counter-episode: COVID crash, Feb-Mar 2020 [observed, this
    build]. Drawdown only -7.95% (trough Feb 2020). Mechanism: the
    February crash flipped BOTH slopes down by the Feb month-end, so
    the Mar 2020 regime was Red and the portfolio sat in T-bills
    for March (S&P -12.4%), taking only February's -8.2%. Lesson:
    fast crashes CAN produce a fast Red under the slope rule — the
    histogram's slope reacts within one month — which is why this
    build's COVID drawdown (-7.95%) is far better than the Nov 8
    sign-rule build's (-22.88%, where the histogram stayed positive
    through March).
  - Counter-episode: 2000-02 bear [observed, this build]. Drawdown
    -12.95% (peak Sep 2000, trough Nov 2000, recovery Oct 2003).
    Mechanism: Red agreement arrived early in the bear and the
    portfolio spent most of 2001-02 in T-bills; the 2000-09
    sub-period CAGR of 4.6% (paper 5.4%) is the closest sub-period
    match. Lesson: when the bear grinds rather than gaps, the
    monthly filter works as advertised.
  - Note: the paper's Ulcer Index (2.84 vs 12.45) is the headline
    drawdown claim; our measured Ulcer 6.90 vs 12.23 does not
    reproduce it, and the sub-period MaxDDs in Exhibit 4 (worst
    -14.1%, Lost Decade) are all shallower than our -24.18% Oct
    1987 episode — consistent with the paper's backtest not
    holding equities in Oct 1987, which its stated rule requires.
    The gap is paper-side (see SOURCE).

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_richmanternary.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion).
  - Literature: docs/literature/ssrn-6683618.pdf (full PDF, 18 pp,
    supplied by Maulin 2026-11-08; committed locally ead1f069).
  - Pinned monthly panel (633 month-end rows, Jan 1974-Sep 2026):
    research/sandbox/data/richmanternary_monthly.csv — columns
    gspc_close (^GSPC month-end close), eq_tr (spliced S&P 500 total
    return), tbill_ret (FRED TB3MS/100/12). Written by _build_panel()
    on first load; set RICHMANTERNARY_REFRESH=1 to rebuild (re-runs
    the yfinance SPY download). Strategy window Jan 1977-Sep 2026
    (597 months); 1974-1976 closes are indicator warmup only.
    Panel fix 2026-11-08: Jan 1993 eq_tr hole filled (see A5).
  - Smoke output: run `python3 research/sandbox/sandbox_strategy_richmanternary.py`
    from the repo root; per mode it prints the paper-window
    (Jan 1977-Feb 2026) measured vs published Exhibit 1 stats,
    regime counts vs the paper's G281/R77/B232, turnover, and the
    full-window (to Sep 2026) stats, plus the S&P 500 total-return
    anchor over the paper window.
    Measured (paper window, 2026-11-08 re-verification): ema13
    10.64%/0.55/-24.18%/Ulcer 6.90; ema11 10.74%/0.56/-24.18%/6.73;
    ema15 10.44%/0.53/-24.18%/7.27; anchor 11.64%/14.95%/-50.78%/
    Ulcer 12.23. Full window to Sep 2026: ema13 10.76%/0.56/
    -24.18%/6.86; ema11 10.86%/0.57/-24.18%/6.69; ema15 10.56%/
    0.54/-24.18%/7.23.
  - Source: full PDF and the author's replication code are both
    archived and reviewed (see SOURCE). The author's code reproduces
    our result on our panel, not the paper's published headline
    statistics. The remaining data-level follow-up is to obtain the
    author's exact input CSVs, if they become available; do not infer
    that code inspection alone resolves the paper-side discrepancy.

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections; stale docs are worse than no docs; mark "needs review" over wrong.
  Specifically: any change to EMA/MACD lengths, the Green/Red/Blue
  definitions, the Blue sticky rule, or the signal timing -> PAPER-UNIQUE
  ITEMS (assumptions A1-A4, A7) + SOURCE validation targets + WHERE TO FIND
  RESULTS; any change to the equity splice or the T-bill leg -> assumption
  A5 + SOURCE validation targets. The histogram rule is SLOPE (A2) — do
  NOT revert to histogram sign; the sign variant's regime counts
  (G361/R113/B116) prove it is not the paper's rule. The author's
  replication code is archived at docs/literature/
  richman-6683618-replication-code.txt and has been run on our panel
  (10.77%/0.56/-24.18%/Ulcer 6.88). If the author's exact input CSVs
  become available, rerun the comparison and update SOURCE verdict +
  DRAWDOWN ANATOMY with what they show.
  New validation run -> WHERE TO FIND RESULTS (replace the
  measured-numbers lines with the new run's figures, do not delete the
  published targets). Data refresh (RICHMANTERNARY_REFRESH=1)
  re-downloads SPY Adj Close and can move measured figures slightly —
  re-run the smoke test and update the measured numbers whenever the
  pinned panel changes.
"""

import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# Sandbox file lives at <root>/research/sandbox/; repo root is two levels up.
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402  (style parity with library strategies)
from result import AlgoResult  # noqa: E402

# ---------------------------------------------------------------------------
# MODE REGISTRY — ticker roles are per-algorithm; logic reads config, never
# literals.
# ---------------------------------------------------------------------------
RICHMANTERNARY_MODE_REGISTRY = {
    "ternary_ema13": {
        "label": "Richman TRAF ternary (Elder Impulse, EMA 13, monthly)",
        "tickers": {
            "equity": "SP500TR",  # spliced S&P 500 total return (see A5)
            "cash": "TB3MS",  # FRED 3-month T-bill, /12 monthly
        },
        "ema_len": 13,
        "macd_fast": 12,
        "macd_slow": 26,
        "macd_signal": 9,
        "citation": (
            "Richman (2026), SSRN 6683618 — Ternary Regime Allocation "
            "Framework (TRAF); published 11.21%/9.84%/Ulcer 2.84 over "
            "1977-2026. VERIFIED against the full PDF (rule: Elder "
            "histogram SLOPE + TR close); replication gap stands — see "
            "module docstring."
        ),
    },
    "ternary_ema11": {
        "label": "Richman TRAF ternary (Elder Impulse, EMA 11, monthly)",
        "tickers": {
            "equity": "SP500TR",
            "cash": "TB3MS",
        },
        "ema_len": 11,
        "macd_fast": 12,
        "macd_slow": 26,
        "macd_signal": 9,
        "citation": (
            "Richman (2026), SSRN 6683618 — TRAF robustness mode, EMA 11; "
            "paper claims consistent performance across EMA 11-15 "
            "(Exhibit 6 Sharpe plateau 10-20 months). VERIFIED rule."
        ),
    },
    "ternary_ema15": {
        "label": "Richman TRAF ternary (Elder Impulse, EMA 15, monthly)",
        "tickers": {
            "equity": "SP500TR",
            "cash": "TB3MS",
        },
        "ema_len": 15,
        "macd_fast": 12,
        "macd_slow": 26,
        "macd_signal": 9,
        "citation": (
            "Richman (2026), SSRN 6683618 — TRAF robustness mode, EMA 15; "
            "paper claims consistent performance across EMA 11-15 "
            "(Exhibit 6 Sharpe plateau 10-20 months). VERIFIED rule."
        ),
    },
}

MODE_REGISTRY = RICHMANTERNARY_MODE_REGISTRY

# Strategy window: first return month Jan 1977 (paper window start).
# Panel starts Jan 1974 so the EMA(26)/MACD indicators have 36 months
# of warmup before the first decision (Dec 1976).
STRATEGY_START = "1977-01-31"
MONTHLY_CACHE = os.path.join(HERE, "data", "richmanternary_monthly.csv")


# ---------------------------------------------------------------------------
# Data loading (pinned monthly panel; rebuild from repo caches + yfinance)
# ---------------------------------------------------------------------------
def _build_panel():
    """Build the monthly panel from repo caches + one yfinance download.

    Columns: gspc_close (^GSPC month-end close, data/GSPC_daily.csv),
    eq_tr (S&P 500 total return — 1974-1992 ^GSPC price return + Shiller
    dividend D/12, 1993+ SPY Adj Close total return via yfinance),
    tbill_ret (FRED TB3MS/100/12, data/fred_cache.csv). Index: month-end,
    Jan 1974-Sep 2026. The caller slices the strategy window from 1977.
    """
    g = pd.read_csv(os.path.join(REPO, "data", "GSPC_daily.csv"), index_col=0, parse_dates=True)
    g.index = pd.to_datetime(g.index)
    gspc_m = g["GSPC"].resample("ME").last()
    gspc_m.index = gspc_m.index.tz_localize(None)

    sh = pd.read_parquet(os.path.join(REPO, "data", "shiller_ie_monthly.parquet"))
    sh.index = pd.to_datetime(sh.index)

    import yfinance as yf

    raw = yf.download("SPY", start="1992-12-01", end="2026-11-01", progress=False, auto_adjust=False)
    adj = raw["Adj Close"] if "Adj Close" in raw else raw["Close"]
    if hasattr(adj, "columns"):
        adj = adj["SPY"] if "SPY" in adj.columns else adj.iloc[:, 0]
    adj.index = pd.to_datetime(adj.index)
    adj.index = adj.index.tz_localize(None)
    spy_m = adj.resample("ME").last()

    idx = pd.date_range("1973-12-31", "2026-09-30", freq="ME")
    px = gspc_m.reindex(idx)
    price_ret = px.pct_change(fill_method=None)
    div_y = (sh["D"] / 12.0 / px.shift(1)).reindex(idx)
    tr_pre93 = price_ret + div_y
    spy_ret = spy_m.pct_change(fill_method=None).reindex(idx)
    # SPY's first trade was 1993-01-29, so spy_ret is NaN at 1993-01-31;
    # take Jan 1993 from the Shiller-based total-return series (<=, not <).
    eq_tr = tr_pre93.where(idx <= "1993-01-31", spy_ret)

    fred = pd.read_csv(os.path.join(REPO, "data", "fred_cache.csv"), index_col=0, parse_dates=True)
    fred.index = pd.to_datetime(fred.index)
    tb_m = (fred["TB3MS"] / 100.0 / 12.0).resample("ME").last()
    tb_m.index = tb_m.index.tz_localize(None)
    tb = tb_m.reindex(idx)
    tb.index = tb.index.tz_localize(None)

    panel = pd.DataFrame({"gspc_close": px, "eq_tr": eq_tr, "tbill_ret": tb})
    return panel.loc["1974-01-31":].dropna(subset=["gspc_close", "tbill_ret"])


def _load_monthly():
    """Monthly panel -> DataFrame indexed by month-end (Jan 1974-Sep 2026).

    Pinned to research/sandbox/data/richmanternary_monthly.csv once built
    (set RICHMANTERNARY_REFRESH=1 to rebuild and rewrite the cache).
    """
    if os.path.exists(MONTHLY_CACHE) and os.environ.get("RICHMANTERNARY_REFRESH") != "1":
        m = pd.read_csv(MONTHLY_CACHE, index_col=0, parse_dates=True)
        m.index = pd.to_datetime(m.index)
        return m
    m = _build_panel()
    os.makedirs(os.path.dirname(MONTHLY_CACHE), exist_ok=True)
    m.to_csv(MONTHLY_CACHE)
    return m


# ---------------------------------------------------------------------------
# Elder Impulse regimes (assumptions A1-A3)
# ---------------------------------------------------------------------------
def _elder_regimes(close, ema_len, macd_fast=12, macd_slow=26, macd_signal=9):
    """Regime per month-end: 'Green' / 'Red' / 'Blue'.

    Paper rule, verified against the full PDF (SSRN 6683618,
    Methodology): the regime is set by the SLOPES of the two engines —
    the month-over-month change in each indicator's value.
    Green: EMA(ema_len) rising AND MACD histogram rising.
    Red:   EMA(ema_len) falling AND MACD histogram falling.
    Blue:  any disagreement (including a flat EMA or flat histogram).
    All EMAs use adjust=False (recursive, standard Elder/MACD).
    `close` is the total-return (adjusted) close — the paper computes
    the indicators on VFINX adjusted closing prices (A7).
    """
    ema = close.ewm(span=ema_len, adjust=False).mean()
    ema_rising = ema > ema.shift(1)
    ema_falling = ema < ema.shift(1)
    macd_line = close.ewm(span=macd_fast, adjust=False).mean() - close.ewm(span=macd_slow, adjust=False).mean()
    signal = macd_line.ewm(span=macd_signal, adjust=False).mean()
    hist = macd_line - signal
    hist_rising = hist > hist.shift(1)
    hist_falling = hist < hist.shift(1)
    regimes = pd.Series("Blue", index=close.index)
    regimes[ema_rising & hist_rising] = "Green"
    regimes[ema_falling & hist_falling] = "Red"
    return regimes


# ---------------------------------------------------------------------------
# Algo
# ---------------------------------------------------------------------------
class RichmanTernary(Algo):
    """Richman (2026) Ternary Regime Framework (TRAF), sandbox.

    Monthly Elder Impulse regimes on the S&P 500; Green -> 100% equity,
    Red -> 100% T-bills, Blue -> hold the prior allocation (sticky).
    See module docstring for the full spec and labeled assumptions A1-A6.
    """

    SELF_LOADING = True

    def __init__(self, mode="ternary_ema13", **kwargs):
        super().__init__(min_history_months=36, **kwargs)
        self.mode = mode.lower()
        if self.mode not in RICHMANTERNARY_MODE_REGISTRY:
            raise ValueError(f"Unknown RichmanTernary mode: {mode}")
        self.config = RICHMANTERNARY_MODE_REGISTRY[self.mode]

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "RichmanTernary":
        key = mode.lower()
        if key not in RICHMANTERNARY_MODE_REGISTRY:
            raise ValueError(f"Unknown RichmanTernary mode: {mode}")
        kwargs.pop("mode", None)
        return RichmanTernary(mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        cfg = self.config
        panel = _load_monthly()
        # Indicators on the total-return (adjusted) close (A7): the paper
        # computes the EMA/MACD on VFINX adjusted closing prices, i.e. a
        # total-return index — not the price-only ^GSPC close.
        tr_index = (1.0 + panel["eq_tr"]).cumprod()
        regimes = _elder_regimes(
            tr_index,
            cfg["ema_len"],
            cfg["macd_fast"],
            cfg["macd_slow"],
            cfg["macd_signal"],
        )
        # Return months Jan 1977-Sep 2026; the decision for return month m
        # is the regime at the prior month-end (A3). Initial allocation
        # (A4): 100% equity.
        ret_months = panel.loc[STRATEGY_START:].index
        alloc = 1.0  # equity weight (1.0 = equity, 0.0 = T-bills)
        n_switches = 0
        alloc_rows = []
        regime_rows = []
        port_rows = []
        for m in ret_months:
            dec = panel.index[panel.index.get_loc(m) - 1]  # prior month-end
            regime = regimes.loc[dec]
            if regime == "Green":
                new_alloc = 1.0
            elif regime == "Red":
                new_alloc = 0.0
            else:  # Blue: sticky — hold the prior allocation.
                new_alloc = alloc
            if new_alloc != alloc:
                n_switches += 1
            alloc = new_alloc
            r = float(alloc * panel.loc[m, "eq_tr"] + (1.0 - alloc) * panel.loc[m, "tbill_ret"])
            alloc_rows.append(pd.Series({"eq_w": alloc}, name=dec))
            regime_rows.append(pd.Series({"regime": regime}, name=dec))
            port_rows.append(pd.Series({"ret": r}, name=m))
        allocs = pd.DataFrame(alloc_rows)["eq_w"]
        regime_s = pd.DataFrame(regime_rows)["regime"]
        port_ret = pd.DataFrame(port_rows)["ret"]
        equity = (1.0 + port_ret).cumprod()

        # RUNNER ENCODING (trinitypub / etfrot precedent): the runner
        # recomputes returns from B/X with no cost term, so run() returns a
        # synthetic single-column B/X (B = 1.0 on the mode column, X = 1 +
        # net monthly return). A leading flat row at the last pre-window
        # month-end (Dec 1976) makes AlgoResult's B.shift(1) reproduce the
        # standalone equity exactly (first-row return is 0: no position
        # held yet). The real decision-date-aligned allocations are in
        # res.allocations; regimes in res.regimes. 0 bps costs.
        col = self.mode.upper()
        first_dec = allocs.index[0]
        x_idx = pd.Index([first_dec]).append(port_ret.index)
        x_vals = np.r_[1.0, (1.0 + port_ret).to_numpy()]
        X_r = pd.DataFrame({col: x_vals}, index=x_idx)
        B_r = pd.DataFrame(1.0, index=x_idx, columns=[col])
        res = AlgoResult(X_r, B_r, initial_wealth=1.0)
        res.allocations = allocs
        res.regimes = regime_s
        res.port_ret = port_ret
        res.n_switches = n_switches
        res.equity_curve = equity
        self._last_result = res
        return res


__all__ = ["RichmanTernary", "RICHMANTERNARY_MODE_REGISTRY", "MODE_REGISTRY"]


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------
def _ulcer(port_ret):
    """Ulcer Index in percent points: 100*sqrt(mean(squared drawdown))."""
    eq = (1.0 + port_ret).cumprod()
    dd = eq / eq.cummax() - 1.0
    return float(100.0 * np.sqrt((dd**2).mean()))


def _stats(port_ret, rf_monthly):
    """CAGR / vol / Sharpe / Sortino / MaxDD / Ulcer.

    Sharpe: annualised mean monthly excess over the T-bill leg
    (sharpe); sharpe_paper is the (CAGR - mean annual T-bill) / vol
    form, the convention that best matches the paper's Exhibit 1
    Sharpe values. Sortino: annualised mean excess over the T-bill
    leg divided by the annualised downside deviation of monthly
    returns below MAR 0 — this convention reproduces the paper's
    TRAF Sortino (0.89) and Binary Sortino (0.74) on our series;
    the B&H anchor reads 0.83 vs the paper's 0.62 (series effect,
    see SOURCE). Ulcer in percent points.
    """
    n = len(port_ret)
    eq = (1.0 + port_ret).cumprod()
    cagr = float(eq.iloc[-1] ** (12.0 / n) - 1.0)
    vol = float(port_ret.std() * np.sqrt(12.0))
    exc = port_ret - rf_monthly.reindex(port_ret.index)
    sharpe = float(exc.mean() / exc.std() * np.sqrt(12.0)) if exc.std() > 0 else 0.0
    avg_rf = float(rf_monthly.reindex(port_ret.index).mean() * 12.0)
    sharpe_paper = float((cagr - avg_rf) / vol) if vol > 0 else 0.0
    dd_dev = float(np.sqrt((np.minimum(port_ret.values, 0.0) ** 2).mean()) * np.sqrt(12.0))
    sortino = float(exc.mean() * 12.0 / dd_dev) if dd_dev > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {
        "n": n,
        "cagr": cagr,
        "vol": vol,
        "sharpe": sharpe,
        "sharpe_paper": sharpe_paper,
        "sortino": sortino,
        "maxdd": maxdd,
        "ulcer": _ulcer(port_ret),
        "final": float(eq.iloc[-1]),
    }


if __name__ == "__main__":
    # Exhibit 1 (paper, Jan 1977-Feb 2026, 590 months):
    #   TRAF:  CAGR 11.21% Vol 9.84% Sharpe 0.63 Sortino 0.89
    #          MaxDD -14.15% Ulcer 2.84 Turnover 64.20%/yr
    #   B&H:   CAGR 11.42% Vol 15.12% Sharpe 0.44 Sortino 0.62
    #          MaxDD -50.97% Ulcer 12.45 Turnover 0%
    #   Binary Elder: CAGR 10.85% Vol 11.23% Sharpe 0.52 Sortino 0.74
    #          MaxDD -19.82% Ulcer 4.12 Turnover 112.40%/yr
    # Regime counts (paper, same window): Green 281 Red 77 Blue 232.
    PUBLISHED = {
        "cagr": 0.1121,
        "vol": 0.0984,
        "sharpe": 0.63,
        "sortino": 0.89,
        "maxdd": -0.1415,
        "ulcer": 2.84,
        "turnover": 0.642,
    }
    SPY_PUBLISHED = {
        "cagr": 0.1142,
        "vol": 0.1512,
        "sharpe": 0.44,
        "sortino": 0.62,
        "maxdd": -0.5097,
        "ulcer": 12.45,
    }
    PAPER_END = "2026-02-28"

    panel = _load_monthly()
    rf_m = panel["tbill_ret"]
    print(
        "Richman (2026) TRAF — sandbox smoke test [VERIFIED rule vs full "
        "PDF SSRN 6683618; paper window Jan 1977-Feb 2026, 0 bps]"
    )
    for _mode in RICHMANTERNARY_MODE_REGISTRY:
        _algo = RichmanTernary.from_registry(_mode)
        _res = _algo.run()
        _pw_ret = _res.port_ret.loc[:PAPER_END]
        _st = _stats(_pw_ret, rf_m)
        _st_full = _stats(_res.port_ret, rf_m)
        _counts = _res.regimes.loc["1976-12-31":"2026-01-31"].value_counts().to_dict()
        # Paper-window allocations are the decisions Dec 1976-Jan 2026
        # (590), i.e. the ones producing the Jan 1977-Feb 2026 returns.
        _pw_alloc = _res.allocations.loc[:"2026-01-31"]
        _pw_switches = int(_pw_alloc.diff().abs().sum())
        _to = float(_pw_alloc.diff().abs().sum() / (len(_pw_alloc) / 12.0))
        _eq_months = float((_pw_alloc == 1.0).mean())
        print(f"\n{_mode}  paper window Jan 1977-Feb 2026 (n={_st['n']}m)")
        print(
            f"  ours     : CAGR={_st['cagr']:6.2%} Vol={_st['vol']:5.2%} Sharpe={_st['sharpe']:5.2f} "
            f"(paper-form {_st['sharpe_paper']:5.2f}) Sortino={_st['sortino']:4.2f} "
            f"MaxDD={_st['maxdd']:7.2%} Ulcer={_st['ulcer']:5.2f} Turn={_to:5.1%}/yr"
        )
        print(
            f"  published: CAGR={PUBLISHED['cagr']:6.2%} Vol={PUBLISHED['vol']:5.2%} "
            f"Sharpe={PUBLISHED['sharpe']:4.2f} Sortino={PUBLISHED['sortino']:4.2f} "
            f"MaxDD={PUBLISHED['maxdd']:7.2%} Ulcer={PUBLISHED['ulcer']:5.2f} "
            f"Turn={PUBLISHED['turnover']:5.1%}/yr"
        )
        print(
            f"  regimes  : G{_counts.get('Green', 0)} R{_counts.get('Red', 0)} "
            f"B{_counts.get('Blue', 0)}  (paper G281 R77 B232)  "
            f"equity months={_eq_months:5.1%}  switches={_pw_switches} (paper window)"
        )
        print(
            f"  full window to Sep 2026: CAGR={_st_full['cagr']:6.2%} Vol={_st_full['vol']:5.2%} "
            f"Sharpe={_st_full['sharpe']:5.2f} MaxDD={_st_full['maxdd']:7.2%} Ulcer={_st_full['ulcer']:5.2f}"
        )
        print(
            f"  equity check: AlgoResult final={_res.equity.iloc[-1]:.4f} vs standalone={_st_full['final']:.4f} (must match)"
        )
    # S&P 500 total-return anchor over the paper window.
    _anchor = panel.loc[STRATEGY_START:PAPER_END, "eq_tr"]
    _sa = _stats(_anchor, rf_m)
    print(
        f"\nS&P 500 anchor (paper window): CAGR={_sa['cagr']:6.2%} Vol={_sa['vol']:5.2%} "
        f"Sharpe={_sa['sharpe']:5.2f} (paper-form {_sa['sharpe_paper']:5.2f}) Sortino={_sa['sortino']:4.2f} "
        f"MaxDD={_sa['maxdd']:7.2%} Ulcer={_sa['ulcer']:5.2f} "
        f"| published 11.42%/15.12%/0.44/0.62/-50.97%/12.45"
    )
    print("Note: Sharpe is excess over monthly FRED TB3MS/12; Ulcer in percent points; turnover annualised one-way.")
