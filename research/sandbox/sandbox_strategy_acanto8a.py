#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Peter Lusk, Jr., "Persistent Coincidental Prediction: Why
    Momentum + Risk Parity May Work Without Predicting the Future,"
    Acanto LLC institutional research paper, March 2026.
  - URL: https://www.acantollc.com/documents/research/Persistent_Coincidental_Prediction_v6.pdf
  - Companion: Peter Lusk (2026), "Acanto's All Asset Adaptive_8:
    Momentum + Risk Parity," Acanto LLC White Paper, February 2026
    (contains the 4,228-combination grid search; not publicly linked
    from the March paper's distribution page — referenced as Table 4).
  - Status: RULE REPLICATION of a published institutional research
    paper. The paper's strategy rules are fully stated in prose:
    monthly rebalance, rank all universe assets by a blended trailing
    momentum score, select the top N, weight by inverse realized
    volatility (naive risk parity). Two details the paper leaves
    unspecified are DOCUMENTED INFERENCES below (marked as such).
  - What we implemented: the Acanto Adaptive All Asset 8 (8A) default
    model and its 6/7/9-breadth siblings, exactly per the paper's
    Table 3:
      Universe (paper §6; 21 tradeable tickers): U.S. equities —
        QQQ, SPY, DIA, MDY, VBR, VTI, XLF, XLE; international equities
        — VEU, VPL; fixed income — TLT, IEF, SHY, BIL; real assets —
        GLD, SLV, DBC; REITs — AMT, PSA, EQIX, WELL.
        (The paper says "22 ETFs spanning eight asset classes" plus
        "select alternatives" but lists only these 21 tickers; the
        paper's own grid search marks the current configuration
        "(8/21, risk parity)". We use the 21 listed tickers.)
      Signal: each month-end, score every asset by the white paper's exact
        blended momentum: 0.30*r3m + 0.25*r4m + 0.25*r5m + 0.20*r6m
        (total returns on month-end closes; Feb 2026 white paper §2.2,
        confirmed Oct 16 2026 — the 3m/6m equal blend was our earlier
        inference).
      Selection: hold the top N by blended score, N in {6, 7, 8, 9};
        N=8 is the default "8A".
      Sizing: naive risk parity — weight_i = (1/vol_i) / sum(1/vol_j),
        where vol_i is trailing realized volatility of daily returns.
        DOCUMENTED INFERENCE: the paper tested vol windows of 1, 2, 3,
        and 6 months and does not state which the live model uses;
        we use 63 trading days (3 months). Fully invested at all times
        (weights sum to 1); no leverage; no cash leg in the paper's
        construction.
      Rebalance: monthly, at the month-end close; positions held for
        the following calendar month.
  - Our deviations:
    (a) Execution at the month-end close via the standard B.shift(1)
        convention (paper: monthly rebalance; exact execution timing
        unspecified).
    (b) Window: paper reports Jan 2008 → Mar 2026 (Portfolio Visualizer);
        ours runs Jan 2008 → latest data pull (we ALSO report the fixed
        Jan 2008 → Mar 2026 window for comparability).
    (c) Prices: Yahoo Finance adjusted closes (paper: Portfolio
        Visualizer; data vendor unspecified).
    (d) Transaction costs 0 bps, risk-free 0% (paper: gross of fees,
        no transaction costs modeled).
    (e) Signals require the full 6-month + 63-day history (no partial
        warmup); first signals appear once 6 months of history exist.
  - Validation: paper Table 3, Jan 2008 → Mar 2026 (gross, no costs):
      Top 6: 11.48% CAGR, 11.36% vol, Sharpe 1.01, Sortino 1.91, MaxDD -13.88%
      Top 7: 11.49% CAGR, 10.84% vol, Sharpe 1.06, Sortino 2.03, MaxDD -11.07%
      Top 8: 11.60% CAGR, 10.18% vol, Sharpe 1.14, Sortino 2.17, MaxDD -10.36%
      Top 9: 11.07% CAGR,  9.70% vol, Sharpe 1.14, Sortino 2.19, MaxDD  -8.17%
      S&P 500: 11.01% CAGR, 15.64% vol, Sharpe 0.62, MaxDD -46.33%
    REPLICATION GAP (measured Oct 16, 2026, Yahoo adjusted closes,
    faithful implementation of the stated rules, INCLUDING the Feb 2026
    white paper's exact published defaults — 0.30/0.25/0.25/0.20 blend,
    42d vol, next-day-close execution): our top-8 gives
    7.11% CAGR / 0.72 Sharpe (0% rf) / -17.50% MaxDD on the same
    Jan 2008 → Mar 2026 window — a ~4.5pp CAGR shortfall vs the paper. Diagnostics run: 9
    momentum-blend schemes (6.48–7.71% CAGR), vol windows 21–252d
    (7.31–7.42%), rank-blended scores (4.73%), risk-adjusted scores
    (4.80%), 2–12m blend (7.61%), excess/cash and demeaned scores
    (identical — ranking is translation-invariant), a no-lag look-ahead
    check (7.75%), vol floors 5%/10% (8.53%/8.44% but MaxDD worsens to
    -24%/-26%), 25% weight cap (7.82%), true ERC sizing (ruled out —
    even more cash-concentrated), and dropping negative-score selectees
    (7.86%, ruling out a "dual momentum" absolute filter). NONE closes
    the gap; 15+ variants cluster at 7.1–8.6%.
    DOCUMENTED EVIDENCE THE PUBLISHED FIGURES ARE NOT REPRODUCIBLE:
    (1) The author's own two documents disagree with each other by more
    than our replication disagrees with either: the Feb 2026 white paper
    claims 12.25% CAGR / 1.19 Sharpe / -7.58% MaxDD / 2008 +8.2% /
    2022 -3.6% for the same strategy/universe/period the March paper's
    Table 3 reports as 11.60% / 1.14 / -10.36% / +4.7% / -6.4%.
    (2) The white paper admits the reported config is the ex-post
    optimum: "99th percentile for Sharpe Ratio, 98th percentile for
    Sortino, 100th percentile for Alpha Sharpe among all 4,228 tested
    models." (3) The paper's own Figure 7 (17-year allocation chart)
    contradicts raw 1/vol sizing: it shows ~40–45% cash in 2022 and
    balanced books throughout, while faithful 1/vol gives 94% BIL
    (Jan 2022) and 66% BIL (Jul 2008) — the real implementation must
    have undisclosed caps/floors. (4) Year-level: our 2008 +1.4% /
    2022 -9.6% vs paper +4.7%/-6.4% (March) or +8.2%/-3.6% (Feb) —
    their numbers require heavy TLT/GLD (2008) and DBC/XLE (2022)
    weights that raw 1/vol cannot produce.
    CONCLUSION: the gap is structural to the paper (ex-post optimum +
    undisclosed sizing details), not to our code. Per the library's
    replication-gap policy we document the gap and do NOT chase the
    paper's number. Logged in research/sandbox/REJECTED.md; not
    recommended for promotion without explicit direction.
    NOTE on Sharpe comparability: Portfolio Visualizer defaults to the
    3-month T-bill as the risk-free rate; we compute Sharpe at 0%
    risk-free, so expect our Sharpe to run ~0.1 higher (avg T-bill
    ~1.2% / ~10% vol ≈ 0.12). The paper's other headline claims: 2008
    the 8A returned +4.7% (S&P -36.8%); 2022 it lost -6.4% (60/40 lost
    double digits); live trading since Nov 1, 2021; a 154-year 4-asset
    (stocks/bonds/cash/gold) momentum-rotation variant delivered
    11.2% CAGR / -24.6% MaxDD vs S&P Composite 9.3% / -81.8%.

ALGORITHM INTUITION:
  Two durable ideas stacked. Momentum does the SELECTION: each month,
  observe which assets are already working and hold only the leaders —
  the paper's "coincidental prediction" (the coincidence is persistent:
  trailing-3-to-6-month winners tend to keep winning for 1–3 months).
  Risk parity does the SIZING: equal-weighting the winners would let
  silver (30% vol) dominate short-term Treasuries (3% vol) at the same
  12.5% weight; inverse-vol sizing equalizes risk contribution so no
  single volatile asset drives the book. The bet is that momentum
  identifies the current opportunity set and vol-sizing keeps any one
  bet from swamping the portfolio — adapting to the market as it is,
  not to correlation assumptions from the past.

WHEN IT WORKS:
  Any regime where leadership persists month-to-month: 2008 (rotated
  into TLT/GLD early, finished +4.7% while the S&P lost 36.8% [paper]);
  2022 rate shock (rotated into BIL/SHY/DBC/XLE, limited the loss to
  -6.4% while stocks and bonds fell together [paper]); post-GFC
  recovery (rotated back into equities as momentum turned in mid-2009).
  The paper's 154-year test shows the signal surviving the gold
  standard era, two world wars, the Depression, stagflation, and every
  crisis since — i.e., it is regime-indifferent, not regime-dependent.

WHEN IT DOESN'T:
  Whipsaw months: the signal is backward-looking, so a leader can
  reverse right after selection (paper is explicit about this). Sharp
  V-reversals punish monthly momentum rotation generally; the paper
  notes months when "last month's winner becomes this month's loser."
  Monthly rebalancing in taxable accounts generates short-term gains
  (paper: best suited to qualified accounts). No leverage means it
  cannot hedge — in a true all-asset drawdown month it still falls,
  just less than cap-weighted equity.

PAPER-UNIQUE ITEMS:
  - The two-stage design: momentum SELECTS, risk parity SIZES. Distinct
    from static risk parity (which always holds bonds, even in a
    multi-year bond drawdown like 2020–23) and from equal-weight
    momentum rotation (which lets vol outliers dominate).
  - The blended momentum score (3m/6m average) rather than a single
    formation window; 7 blend schemes grid-searched.
  - Robustness evidence over point estimates: 4,228 combinations across
    universe size (5–21), holdings (2–12), 7 lookback blends, 4 vol
    windows — the 8/21 default sits in the 99th Sharpe percentile but
    on a "wide plateau" (6→9 holdings changes CAGR by only 0.53pp).
  - 154-year 4-asset validation (1871–2026, Shiller/LBMA/NBER data):
    the paper's strongest anti-cherry-picking defense.
  - Mutual-fund validation (6 plain-vanilla funds, 1987–2026): 10.90%
    CAGR / 0.67 Sharpe / -28.56% MaxDD vs Vanguard 500 11.03% / 0.57 /
    -50.97% — the process, not the instruments, generates the edge.

DRAWDOWN ANATOMY:
  - Episode: 2008 GFC. S&P 500 -48.2% peak-to-trough; the paper's 8A
    composite never exceeded a 9.6% drawdown over the entire 2008–2026
    period and returned +4.7% in calendar 2008. Mechanism: as equity
    momentum collapsed in late 2007/early 2008, the ranking rotated
    into TLT and GLD — the assets already outperforming — before the
    worst of the crash. [from source]
  - Episode: 2022 rate shock. Stocks and bonds fell together (S&P
    -18.2%, TLT -30%); the 8A limited the calendar-year loss to -6.4%
    by holding BIL/SHY/DBC/XLE. Mechanism: cash equivalents and
    commodities were the only positive-momentum assets, so the top-8
    screen naturally concentrated there. [from source]
  - Episode: March 2020 COVID crash. Not called out in the paper as a
    stress case; expect the monthly cadence to ride partway into a
    fast crash before rotating (the 2008 rotation worked because the
    decline was grinding). Fast V-crashes are the known weak regime
    for monthly momentum. [inferred from strategy type]
  - Worst single year in the paper's table: Top 8 -3.66% (vs S&P
    -36.81%); Top 6 -7.56%. The 6→9 breadth sweep shows breadth is the
    drawdown dial: -13.88% (top 6) → -8.17% (top 9). [from source]
  - Lesson: never run the concentrated end (top 6) alone if drawdown
    is the objective; the paper's own grid search shows shallower
    drawdowns at higher breadth. [from source]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_acanto8a.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Sandbox data: research/sandbox/data/acanto8a_<TICKER>_daily.csv
    (21 Yahoo adjusted-close panels, 2007-01-01 → latest pull).
  - Source results: paper Table 3 (ETF variants) and Table 2 (154-yr
    4-asset test), reproduced in the SOURCE validation block above.
  - Paper map row: added only if/when promoted to strategy_acanto8a.py.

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
from dataclasses import dataclass

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")

# Per-algorithm ticker roles — the single place to update tickers.
# Paper §6: 21 named tickers across 5 groups (paper says "22 ETFs" but
# lists only these 21; its own grid search marks the live config (8/21)).
UNIVERSE = [
    "QQQ",
    "SPY",
    "DIA",
    "MDY",
    "VBR",
    "VTI",
    "XLF",
    "XLE",  # US equities
    "VEU",
    "VPL",  # intl equities
    "TLT",
    "IEF",
    "SHY",
    "BIL",  # fixed income
    "GLD",
    "SLV",
    "DBC",  # real assets
    "AMT",
    "PSA",
    "EQIX",
    "WELL",
]  # REITs

TRADING_DAYS_PER_YEAR = 252
# Exact defaults from the Feb 2026 white paper (§2.2/§6.2), confirmed Oct 16 2026:
#   score = 0.30*r3m + 0.25*r4m + 0.25*r5m + 0.20*r6m  (total returns, month-end)
#   vol   = 42 trading-day trailing realized vol (2 months)
#   execution = next-day close (see run(): weights lagged one extra day)
MOM_BLEND_WEIGHTS = (0.30, 0.25, 0.25, 0.20)  # r3, r4, r5, r6
VOL_LOOKBACK_DAYS = 42


def _load_prices() -> pd.DataFrame:
    """Daily adjusted closes for the 21-ETF universe (sandbox-local CSVs).

    Handles yfinance >= 1.7 CSV layout: two header rows (Price/Ticker)
    plus a stray "Date" row that must be dropped.
    """
    frames = {}
    for t in UNIVERSE:
        df = pd.read_csv(
            os.path.join(DATA_DIR, f"acanto8a_{t}_daily.csv"),
            index_col=0,
            parse_dates=True,
            header=[0, 1],
        )
        df.index = pd.to_datetime(df.index, errors="coerce")
        df = df[~df.index.isna()]
        col = ("Adj Close", t) if ("Adj Close", t) in df.columns else ("Close", t)
        s = df[col].astype(float)
        s = s[~s.index.duplicated(keep="first")]
        frames[t] = s.rename(t)
    px = pd.DataFrame(frames).sort_index()
    px = px[~px.index.duplicated(keep="first")]
    return px[px.index.dayofweek < 5]  # weekdays only


# ============================================================
# ACANTO 8A MODE REGISTRY (4 modes: top-6/7/8/9, paper Table 3)
# ============================================================
ACANTO_MODE_REGISTRY = {}
for _n in (6, 7, 8, 9):
    ACANTO_MODE_REGISTRY[f"acanto_top{_n}"] = {
        "label": f"Acanto Adaptive All Asset top-{_n} (momentum select, risk-parity size)",
        "holdings": _n,
        "citation": (
            f"Peter Lusk Jr., 'Persistent Coincidental Prediction,' Acanto LLC, "
            f"Mar 2026, Table 3 (Top {_n} Assets variant)."
        ),
    }

MODE_REGISTRY = ACANTO_MODE_REGISTRY


@dataclass
class Acanto8aResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class Acanto8a(Algo):
    """Acanto 8A: monthly blended-momentum selection of top-N ETFs, inverse-vol sizing."""

    def __init__(self, holdings=8, mode="acanto_top8", **kwargs):
        # 6-month momentum blend + 42d vol need ~8 months of daily history.
        super().__init__(min_history_days=9 * 21 + 10, **kwargs)
        self.holdings = holdings
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Acanto8a":
        key = mode.lower()
        if key not in ACANTO_MODE_REGISTRY:
            raise ValueError(f"Unknown Acanto 8A mode: {mode}")
        cfg = ACANTO_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Acanto8a(holdings=cfg["holdings"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> Acanto8aResults:
        prices = _load_prices()
        prices = prices.replace(0, np.nan).ffill()
        # PIT: leading NaNs (pre-inception) stay NaN — no forward tricks.
        idx = prices.index
        N = self.holdings

        # Month-end bars (last trading day of each calendar month).
        me = prices.resample("ME").last()
        me = me.dropna(how="all")

        # Blended momentum score (Feb 2026 white paper §2.2 exact defaults):
        #   0.30*r3m + 0.25*r4m + 0.25*r5m + 0.20*r6m (total returns, month-end).
        r = {k: me / me.shift(k) - 1.0 for k in (3, 4, 5, 6)}
        w = MOM_BLEND_WEIGHTS
        score = w[0] * r[3] + w[1] * r[4] + w[2] * r[5] + w[3] * r[6]

        # Trailing realized vol (42 trading days of daily returns), sampled at month-ends.
        daily_ret = prices.pct_change()
        vol = daily_ret.rolling(VOL_LOOKBACK_DAYS, min_periods=VOL_LOOKBACK_DAYS).std().reindex(me.index)

        monthly_w = pd.DataFrame(0.0, index=me.index, columns=UNIVERSE)
        valid = score.notna().all(axis=1) & vol.notna().all(axis=1) & me.notna().all(axis=1)
        for t in me.index[valid]:
            s = score.loc[t].rank(ascending=False, method="first")
            leaders = s[s <= N].index.tolist()
            v = vol.loc[t, leaders].replace(0, np.nan)
            inv = 1.0 / v
            w = inv / inv.sum()  # naive risk parity among selected
            monthly_w.loc[t, leaders] = w

        # Expand to daily: weight decided at month-end close t is held for the
        # whole next month. Feb 2026 white paper §6.2 specifies next-day-close
        # execution (trade at the next trading day's close, skipping one day's
        # return), so weights are lagged one extra day vs same-close (B.shift(1)).
        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        B = B.loc[me.index[valid].min() :]

        Xg = prices.pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]
        port = (B.shift(2) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return Acanto8aResults(B=B, X=Xg, equity=equity)


__all__ = ["Acanto8a", "ACANTO_MODE_REGISTRY", "Acanto8aResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (TRADING_DAYS_PER_YEAR / n) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(TRADING_DAYS_PER_YEAR)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        vol = float(r.std() * np.sqrt(TRADING_DAYS_PER_YEAR))
        worst_yr = float(eq.resample("YE").last().pct_change().min())
        return cagr, sharpe, maxdd, vol, worst_yr

    print("== full window ==")
    for _smoke_mode in ACANTO_MODE_REGISTRY:
        _smoke_algo = Acanto8a.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d, _v, _wy = _stats(_res.equity)
        _flag = " <== paper default" if _smoke_mode == "acanto_top8" else ""
        print(
            f"{_smoke_mode}: CAGR={_c:.2%} Sharpe(0%rf)={_s:.2f} MaxDD={_d:.2%} "
            f"vol={_v:.2%} worstyr={_wy:.2%} (n={len(_res.equity)}){_flag}"
        )

    print("\n== paper window Jan 2008 -> Mar 2026 (paper Table 3, gross, no costs) ==")
    for _smoke_mode in ACANTO_MODE_REGISTRY:
        _smoke_algo = Acanto8a.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _eq = _res.equity.loc["2008-01-01":"2026-03-31"]
        _c, _s, _d, _v, _wy = _stats(_eq)
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe(0%rf)={_s:.2f} MaxDD={_d:.2%} vol={_v:.2%} worstyr={_wy:.2%}")
    print(
        "paper: top6 11.48%/1.01/-13.88% | top7 11.49%/1.06/-11.07% | "
        "top8 11.60%/1.14/-10.36% | top9 11.07%/1.14/-8.17%"
    )
    print("(paper Sharpe uses 3m T-bill rf; ours is 0% rf -> expect ours ~0.1 higher)")
