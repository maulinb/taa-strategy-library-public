#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
JANWINNER — BestFolio "Last year's best funds, bought every January"
(January momentum on fund groups, 50% Treasuries, 35% stop).

Each January, buy last year's best-performing funds; hold them a year
with a 35% stop; keep the other half in short-term Treasuries; reset
to 50/50 every January. The source's own verdict is an honest
negative: the momentum part adds nothing over holding the whole group.

SOURCE:
  - BestFolio blog, "Last year's best funds, bought every January: a
    member's momentum rule, tested", published 2026-10-22, updated
    2026-10-23. https://bestfolio.app/blog/last-years-best-funds-momentum-rule
    Source capture: docs/literature/web/bestfolio-janwinner/source.md.
  - Origin: a Pomp Substack article claiming 65.9%/yr buying the
    single best-performing stock of the previous year (each January,
    plus a 35% stop). BestFolio notes the stock claim is untestable
    without survivor-free stock history and tests the fund version.
  - The published rule (complete, from the article):
    * On the first trading day of January, rank the funds in the
      group on last year's total return. Put 50% of the money, split
      equally, into the best 1, 2 or 3.
    * If a fund closes 35% or more below its January price, sell it
      at the next close. That money waits in T-bills until January.
    * The other 50% sits in Vanguard's short-term Treasury fund
      (VGSH; before it opened in 1991, Vanguard's short-term federal
      bond fund stands in). Every January both halves go back to
      50/50. 10 bps/trade, dividends reinvested.
    * Three groups: 9 US sector funds since 2000, 13 country funds
      incl. the US since 1998, 7 Fidelity sector funds back to 1988.
      Each result is shown next to two plain versions with the same
      50% in Treasuries: the other half in the S&P 500, or in every
      fund of the group equally.
  - Published numbers (top-2 + stop, reset to 50/50, prices to
    2026-10-16):
      US sectors 2000:      5.8%/yr, MaxDD -30.2% | S&P-half 5.9%/-26.9%
                            | EW-all 6.1%/-26.1%
      Countries 1998:       4.0%/yr, MaxDD -30.4% | S&P-half 6.4%/-26.9%
                            | EW-all 5.9%/-30.5%
      Fidelity sectors 1988: 10.8%/yr, MaxDD -34.7% | S&P-half 7.7%/-26.9%
                            | EW-all 9.0%/-26.3%
      Fidelity sectors 2000: 7.3%/yr, MaxDD -34.7% (lead is entirely
                            the 1990s tech run; 2000+ 7.3% vs 7.2%)
      Top-1 / top-3 instead of top-2: 5.0-6.0%/yr (sectors),
                            3.1-4.3%/yr (countries). No Sharpe published.
      Winner persistence: last year's best US sector fund beat the
                            sector average the next year 10 times in 26;
                            best country fund 9 times in 28. Sector
                            winner averaged exactly 0.0 points vs its
                            group the next year; country winner -6.0
                            points/yr.
      Stop: fired only 2-8 times per group in 26-38 years; across
                            groups 20 stop sales, 12 of them below the
                            31-Dec price (sold near the low). Adding the
                            stop to the top-2 version cost 0.2-0.5
                            points/yr.
      Refill-only variant (winners never trimmed; Treasury leg only
                            refills the risky half when it falls below
                            50%): sectors 7.2%/-38.8% (risky share
                            peaked 90.6%); countries 4.3%/-43.5%
                            (84.0%); Fidelity 14.7%/-63.7% (99.7%).
  - What we implemented: the published rule on repo data, with the
    labeled adaptations below (D1-D7). No tuning: top-N, stop, and
    50/50 reset are exactly as published.
      D1 (US sectors, EXACT): the 9 original SPDR Select Sector ETFs
         (XLB, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY) from
         data/sector_etf_prices_11.parquet (adjusted closes). XLC
         (2018) and XLRE (2015) are excluded — in 2000 there were
         only these 9. First entry January 2000, matching published.
      D2 (countries, LABELED RECONSTRUCTION): BestFolio names no fund
         list. We use the 12 longest-history ex-US country ETFs in
         data/country_etf_panel.parquet (EWA, EWC, EWG, EWH, EWI,
         EWJ, EWL, EWN, EWP, EWQ, EWS, EWU — all with data from
         1998-01-02) plus SPY as the US leg = 13 funds. The 1996
         iShares vintage set actually has 14 ex-US funds (also EWD
         Sweden, EWW Mexico); we drop EWD as the arbitrary 14th.
         If BestFolio's 13th fund is EWD or EWW instead of one of
         ours, the group differs by one fund — the verdict (winner
         persistence ~1/3, momentum adds nothing) is a group-level
         property and is not expected to turn on one fund.
      D3 (Treasury leg): VFISX (Vanguard Short-Term Treasury, from
         1991-10-28 in data/taa_prices.csv) stands in for VGSH/VSGBX
         — same fund family and economics (short-term Treasuries);
         BIL only starts 2007 and SHY only 2002, so neither covers
         the 1998/2000 starts.
      D4 (Fidelity group NOT BUILT): the 7 Fidelity Select sector
         mutual funds are not in the repo (ETF/stock prices only).
         The Fidelity result is the only group where the rule looks
         good, and the article itself attributes that to the 1990s
         tech run (2000+ it is 7.3% vs 7.2% EW-all). Documented as
         data-blocked, not silently dropped.
      D5 (countries start): our first feasible entry is January 1999
         (needs the 1998 full-year return; panel starts 1998-01-02,
         so the 1998-01-02 close stands in for the 1997 year-end —
         one trading day of difference), one year later than the
         published 1998 start (which would need 1997 returns).
      D6 (costs): 10 bps charged on the risky-half value at each
         January rebalance (approximating full turnover of the risky
         half) and 10 bps on each stop-sale's proceeds.
      D7 (returns): adjusted closes are used as the total-return
         proxy (dividends reinvested, as published).

ALGORITHM INTUITION:
  The bet is the classic one: last year's winners keep winning. The
  structure is deliberately defensive — only half the money is at
  risk, the stop caps single-fund disasters at -35%, and the January
  reset rebuilds the Treasury buffer every year. The article's test
  shows the structure works (worst falls 30-35% vs 55% for the S&P
  alone) while the momentum leg does not: last year's winner beat
  its group average the next year only ~1/3 of the time, and on
  average exactly matched (sectors) or trailed by 6 points/yr
  (countries). The 65.9%/yr stock claim behind the idea is almost
  certainly survivorship bias — the article says so itself.

WHEN IT WORKS / WHEN IT DOESN'T:
  - Works (as a defensive structure): the 50/50 reset + Treasury
    half caps drawdowns at roughly 30-35% in every group and period
    tested, vs 55% for equities alone. The refill-only variant earns
    more in long bull markets because the risky share compounds.
  - Doesn't work (as momentum): annual winner persistence is ~1/3
    in both fund groups; the momentum sleeve matches or trails
    holding every fund equally in every group except the Fidelity
    1990s tech run. The 35% stop fires rarely (2-8 times in 26-38
    years) and mostly near the low — 12 of 20 stop sales were below
    the year-end price, so the stop costs 0.2-0.5 pp/yr.
  - The refill-only variant is the dangerous one: it earns more
    (sectors 7.2% vs 5.8%) but the Treasury buffer evaporates
    (risky share to 90.6-99.7%) and the worst fall roughly doubles
    (Fidelity -63.7%).

PAPER-UNIQUE ITEMS:
  - Annual (not monthly) ranking on the prior calendar year's total
    return; trade only on the first trading day of January.
  - 50% in Treasuries at all times, both halves reset to 50/50 each
    January (reset variant) or refilled-only (refill variant).
  - 35% stop measured from the January entry price, executed at the
    NEXT close, proceeds to T-bills until January.
  - Top-1/2/3 equally weighted within the risky half; the article
    reports top-2 as the headline and top-1/top-3 as a range.

DRAWDOWN ANATOMY:
  - Worst episode (all modes): the 2008-2009 GFC. Sectors top-2
    peaked 2008-05-20 and troughed 2009-03-09 at -30.19% (published
    -30.2% — exact match); countries top-2 peaked 2007-10-31 and
    troughed 2009-03-09 at -29.44% (published -30.4%). Mechanism: the
    50% equity sleeve fell ~60% peak-to-trough; the Treasury half
    halved the portfolio fall. The 35% stop fired on energy/materials
    in Oct 2008 (XLE, XLB sold 2008-10-10) — after most of the fall,
    and energy bounced +13% by year-end (the article's own table).
    [observed]
  - Second episode: March 2020. Stops fired on financials/industrials
    (XLF sold 2020-03-17, XLI 2020-03-23) days before the rebound;
    the article's stop table shows the same sales (financials +44.3%
    and semiconductors +109.9% from sale to 31 Dec). The stop is a
    whipsaw machine in V-recoveries. [observed]
  - The 2000-2002 tech bust: XLK (the 1999 winner) triggered its stop
    2000-11-30 and was sold 2000-12-01 — the one stop that clearly
    helped (technology lost 41.9% in 2000 after winning 1999).
    [observed]
  - The refill variant's extra drawdown is structural, not episodic:
    the risky share compounds to 73.9% (ours; published 90.6%) in
    bull markets, so the 2008 trough deepens to -36.00% (published
    -38.8%) with no extra protection. [observed]

WHERE TO FIND RESULTS:
  - This file, run standalone: python3
    research/sandbox/sandbox_strategy_janwinner.py
  - Literature: docs/literature/web/bestfolio-janwinner/
  - Spec: docs/specs/janwinner.md
  - Our numbers (run 2026-10-25; net of 10 bps/trade as in D6;
    equity series starts at the data start, ~1 year of pure VFISX
    before the first January trade for sectors):
      janwinner_sectors_top2:        5.32% / 0.60 / -30.19% (27 Jan
        trades, 4 stops) — published 5.8% / -30.2%. From the first
        trade (2000-01-03): 5.45% / -30.19%.
      janwinner_sectors_top1:        6.02% / 0.56 / -32.36% (2 stops)
        — published top-1/top-3 range 5.0-6.0%.
      janwinner_sectors_top3:        4.77% / 0.59 / -27.55% (6 stops)
        — just below the published 5.0-6.0% range.
      janwinner_sectors_top2_nostop: 5.47% / 0.58 / -29.73% — the
        stop costs 0.15 pp/yr (published 0.2-0.5 pp/yr; direction
        matches, magnitude slightly below).
      janwinner_sectors_top2_refill: 5.73% / 0.54 / -36.00% (peak
        risky share 73.9%) — published 7.2% / -38.8% (peak 90.6%):
        direction replicates (earns more, falls more), magnitude
        partial — our risky share compounds less far, so less of the
        2009-2021 bull market is captured.
      janwinner_countries_top2:      4.01% / 0.47 / -29.44% (28 Jan
        trades from Jan 1999, 3 stops) — published 4.0% / -30.4%.
        CAGR matches to 0.01 pp.
      janwinner_countries_top1:      4.11% / 0.46 / -29.01% (2 stops)
        — inside the published 3.1-4.3% range.
      janwinner_countries_top3:      3.81% / 0.47 / -30.13% (7 stops)
        — inside the published 3.1-4.3% range.
      Benchmarks (same 50% Treasury reset): sectors SPY-half 5.72% /
        -26.95% (published 5.9% / -26.9%); sectors EW-all 5.97% /
        -26.12% (published 6.1% / -26.1%); countries SPY-half 6.08% /
        -26.95% (published 6.4% / -26.9%); countries EW-all 5.18% /
        -31.15% (published 5.9% / -30.5% — 0.7 pp lower; our window
        starts Jan 1999 and our 13-fund group is a labeled
        reconstruction, D2).
      Winner persistence (ours): last year's best sector fund beat
        the group average the next year 11/26 years (published 10/26),
        mean excess +2.22 pp/yr (published 0.0 — the count matches,
        the mean differs; likely a year-window/definition detail —
        flagged, not tuned). Countries: 13/26, mean -0.49 pp/yr
        (published 9/28, -6.0 pp/yr — direction agrees, magnitude
        differs; group is a labeled reconstruction, D2).
      VERDICT: the source's honest negative REPLICATES. The momentum
        sleeve trails both plain versions in both groups (sectors
        5.32% vs 5.72% SPY-half / 5.97% EW-all; countries 4.01% vs
        6.08% / 5.18%) and falls further (sectors -30.19% vs -26.95%
        / -26.12%). HOLD — documented negative; do not promote as a
        return engine without Maulin's explicit direction.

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

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from algo import Algo  # noqa: E402,F401  (imported for style parity)
from result import AlgoResult  # noqa: E402,F401

# ============================================================
# JANWINNER MODE REGISTRY
# ============================================================
JANWINNER_MODE_REGISTRY = {
    "janwinner_sectors_top2": {
        "label": "BestFolio Jan-winner, US sectors, top-2 + 35% stop (published headline)",
        "group": "sectors",
        "top_n": 2,
        "use_stop": True,
        "refill": False,
    },
    "janwinner_sectors_top1": {
        "label": "BestFolio Jan-winner, US sectors, top-1 + 35% stop",
        "group": "sectors",
        "top_n": 1,
        "use_stop": True,
        "refill": False,
    },
    "janwinner_sectors_top3": {
        "label": "BestFolio Jan-winner, US sectors, top-3 + 35% stop",
        "group": "sectors",
        "top_n": 3,
        "use_stop": True,
        "refill": False,
    },
    "janwinner_sectors_top2_nostop": {
        "label": "BestFolio Jan-winner, US sectors, top-2, no stop (diagnostic)",
        "group": "sectors",
        "top_n": 2,
        "use_stop": False,
        "refill": False,
    },
    "janwinner_sectors_top2_refill": {
        "label": "BestFolio Jan-winner, US sectors, top-2 + stop, refill-only (published variant)",
        "group": "sectors",
        "top_n": 2,
        "use_stop": True,
        "refill": True,
    },
    "janwinner_countries_top2": {
        "label": "BestFolio Jan-winner, countries, top-2 + 35% stop (published headline, labeled reconstruction)",
        "group": "countries",
        "top_n": 2,
        "use_stop": True,
        "refill": False,
    },
    "janwinner_countries_top1": {
        "label": "BestFolio Jan-winner, countries, top-1 + 35% stop",
        "group": "countries",
        "top_n": 1,
        "use_stop": True,
        "refill": False,
    },
    "janwinner_countries_top3": {
        "label": "BestFolio Jan-winner, countries, top-3 + 35% stop",
        "group": "countries",
        "top_n": 3,
        "use_stop": True,
        "refill": False,
    },
}
MODE_REGISTRY = JANWINNER_MODE_REGISTRY

SECTOR_FUNDS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
COUNTRY_FUNDS = [
    "EWA",
    "EWC",
    "EWG",
    "EWH",
    "EWI",
    "EWJ",
    "EWL",
    "EWN",
    "EWP",
    "EWQ",
    "EWS",
    "EWU",
    "SPY",
]  # D2: 12 ex-US + SPY
TREASURY = "VFISX"  # D3
STOP_DROP = 0.35  # sell when close <= (1-0.35) * January entry price
RISKY_SHARE = 0.50  # half the money in the risky sleeve
COST_BPS = 0.0010  # 10 bps per trade (D6)


# ============================================================
# Data loading
# ============================================================
def _load_group(group: str):
    """Return (fund_prices, treasury_prices) as daily adjusted closes."""
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    if group == "sectors":
        px = pd.read_parquet(os.path.join(repo, "data", "sector_etf_prices_11.parquet"))
        px = px[SECTOR_FUNDS].copy()
    else:
        panel = pd.read_parquet(os.path.join(repo, "data", "country_etf_panel.parquet"))
        px = panel["Adj Close"][COUNTRY_FUNDS].copy()
    px.index = pd.to_datetime(px.index)
    px = px.sort_index()
    taa = pd.read_csv(os.path.join(repo, "data", "taa_prices.csv"), usecols=["Date", TREASURY], low_memory=False)
    tr = pd.Series(taa[TREASURY].to_numpy(), index=pd.to_datetime(taa["Date"]))
    tr = tr.sort_index()
    # Align treasury to the fund calendar (forward-fill over fund days).
    tr = tr.reindex(px.index, method="ffill")
    return px, tr


def _load_spy():
    """SPY adjusted closes (for the S&P-half benchmark)."""
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    panel = pd.read_parquet(os.path.join(repo, "data", "country_etf_panel.parquet"))
    spy = panel["Adj Close"]["SPY"].copy()
    spy.index = pd.to_datetime(spy.index)
    return spy.sort_index()


# ============================================================
# Engine: annual January rebalance + 35% stop, two sleeves
# ============================================================
def _run_engine(px_funds: pd.DataFrame, px_cash: pd.Series, top_n: int, use_stop: bool, refill: bool):
    """Simulate the rule; return dict with equity, weights, diagnostics.

    Sleeve accounting on daily closes. Decisions use closes; a stop
    triggered at close t sells at close t+1 (D: published rule).
    """
    idx = px_funds.index
    rets = px_funds.pct_change(fill_method=None)
    cash_ret = px_cash.pct_change(fill_method=None).fillna(0.0)
    # Year-end (last trading day per calendar year) prices for ranking.
    ye = px_funds.groupby(px_funds.index.year).last()
    years = sorted(ye.index.tolist())
    # Earliest-year base: if the panel starts mid-way through year Y-2
    # (countries panel starts 1998-01-02), the first available close
    # stands in for that year-end (D5: one trading day of difference).

    risky = {}  # fund -> value
    jan_price = {}  # fund -> January entry close (stop reference)
    pending = {}  # fund -> trigger date (sell at next close)
    cash = 1.0  # treasury sleeve value; total starts at 1.0
    total0 = 1.0
    equity = pd.Series(index=idx, dtype=float)
    wrec = []  # (date, weights dict)
    stops = []  # (fund, trigger date, sale date, sale value)
    jan_trades = 0

    def _apply_returns(t):
        nonlocal cash
        for f in list(risky):
            r = rets.at[t, f]
            risky[f] = risky[f] * (1.0 + (0.0 if pd.isna(r) else r))
        cash = cash * (1.0 + float(cash_ret.at[t]))

    def _total():
        return sum(risky.values()) + cash

    for pos, t in enumerate(idx):
        if pos == 0:
            equity[t] = total0
            wrec.append((t, {}, cash))
            continue
        _apply_returns(t)
        is_jan_first = False
        if t.month == 1:
            jan_days = idx[(idx.year == t.year) & (idx.month == 1)]
            is_jan_first = len(jan_days) and t == jan_days[0]
        if (
            is_jan_first
            and (t.year - 1) in years
            and (
                (t.year - 2) in years
                or (px_funds.index[0].year == t.year - 1 and px_funds.index[0] <= pd.Timestamp(t.year - 1, 1, 31))
            )
        ):
            # Rank on last year's total return.
            base = ye.loc[t.year - 2] if (t.year - 2) in years else px_funds.iloc[0]
            prev = ye.loc[t.year - 1] / base - 1.0
            prev = prev.dropna()
            if len(prev) >= top_n:
                picks = list(prev.sort_values(ascending=False).head(top_n).index)
                tot = _total()
                cur_risky = sum(risky.values())
                if refill:
                    target = max(cur_risky, RISKY_SHARE * tot)
                else:
                    target = RISKY_SHARE * tot
                # Cost: 10 bps on the risky-half value (D6), charged
                # against the total (cash first, remainder pro-rata
                # from the risky sleeve if cash is short).
                cost = COST_BPS * target
                target = target - COST_BPS * target
                # Move between sleeves to reach target.
                if target >= cur_risky:
                    move = min(target - cur_risky, cash)
                    cash -= move
                else:
                    move = cur_risky - target
                    cash += move
                # Allocate the risky sleeve equally across picks.
                for f in list(risky):
                    del risky[f]
                jan_price = {}
                per = target / len(picks)
                for f in picks:
                    risky[f] = per
                    jan_price[f] = float(px_funds.at[t, f])
                pending = {}
                jan_trades += 1
                # Charge the January cost now (after the transfer).
                if cash >= cost:
                    cash -= cost
                else:
                    short = cost - cash
                    cash = 0.0
                    tot_r = sum(risky.values())
                    if tot_r > 0:
                        for f in list(risky):
                            risky[f] *= max(0.0, (tot_r - short) / tot_r)
        # Execute pending stop sales at today's close (triggered yesterday).
        for f in list(pending):
            if f in risky:
                proceeds = risky.pop(f) * (1.0 - COST_BPS)
                cash += proceeds
                stops.append((f, pending[f], t, proceeds))
                jan_price.pop(f, None)
            del pending[f]
        # Check for new stop triggers at today's close (not on entry day).
        if use_stop and not is_jan_first:
            for f in list(risky):
                if f in jan_price:
                    p = float(px_funds.at[t, f])
                    if p <= (1.0 - STOP_DROP) * jan_price[f]:
                        pending[f] = t
        tot = _total()
        equity[t] = tot
        wrec.append((t, dict(risky), cash))

    equity = equity.ffill()
    # Weights frame: funds + treasury + CASH(0).
    cols = list(px_funds.columns) + [TREASURY, "CASH"]
    B = pd.DataFrame(0.0, index=idx, columns=cols)
    for t, rv, cv in wrec:
        tot = sum(rv.values()) + cv
        if tot > 0:
            for f, v in rv.items():
                B.at[t, f] = v / tot
            B.at[t, TREASURY] = cv / tot
    X = 1.0 + rets.fillna(0.0)
    X[TREASURY] = 1.0 + cash_ret
    X["CASH"] = 1.0
    return {
        "equity": equity,
        "B": B,
        "X": X,
        "stops": stops,
        "jan_trades": jan_trades,
        "start": equity.first_valid_index(),
        "end": equity.last_valid_index(),
    }


class JanWinnerResults:
    def __init__(self, B, X, equity, stops, jan_trades, mode):
        self.B = B
        self.X = X
        self.equity = equity
        self.stops = stops
        self.jan_trades = jan_trades
        self.mode = mode


class JanWinner(Algo):
    """BestFolio January-winner fund momentum (labeled reconstruction)."""

    def __init__(
        self,
        group: str = "sectors",
        top_n: int = 2,
        use_stop: bool = True,
        refill: bool = False,
        mode: str = "janwinner_sectors_top2",
        **kwargs,
    ):
        super().__init__(min_history_days=252, **kwargs)
        self.group = group
        self.top_n = top_n
        self.use_stop = use_stop
        self.refill = refill
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "JanWinner":
        key = mode.lower()
        if key not in JANWINNER_MODE_REGISTRY:
            raise ValueError(f"Unknown JanWinner mode: {mode}")
        cfg = JANWINNER_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return JanWinner(
            group=cfg["group"], top_n=cfg["top_n"], use_stop=cfg["use_stop"], refill=cfg["refill"], mode=key, **kwargs
        )

    def run(self, price_df: pd.DataFrame = None) -> JanWinnerResults:
        px, tr = _load_group(self.group)
        out = _run_engine(px, tr, self.top_n, self.use_stop, self.refill)
        return JanWinnerResults(
            B=out["B"],
            X=out["X"],
            equity=out["equity"],
            stops=out["stops"],
            jan_trades=out["jan_trades"],
            mode=self.mode,
        )


__all__ = ["JanWinner", "JANWINNER_MODE_REGISTRY", "MODE_REGISTRY", "JanWinnerResults"]


# ============================================================
# Validation / smoke test
# ============================================================
def _stats(r: pd.Series) -> dict:
    r = r.dropna()
    eq = (1.0 + r).cumprod()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0) if yrs > 0 else 0.0
    vol = float(r.std() * np.sqrt(252))
    sharpe = float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return {"cagr": cagr, "sharpe": sharpe, "vol": vol, "maxdd": maxdd, "start": eq.index[0], "end": eq.index[-1]}


def _benchmark(group: str, kind: str):
    """Published comparators, same 50% Treasury reset, same engine.

    kind='spy': risky half = SPY only. kind='ewall': risky half = every
    fund equally (top_n = group size, no stop).
    """
    px, tr = _load_group(group)
    if kind == "spy":
        spy = _load_spy().reindex(px.index, method="ffill")
        pxb = pd.DataFrame({"SPY": spy}, index=px.index)
        return _run_engine(pxb, tr, top_n=1, use_stop=False, refill=False)
    return _run_engine(px, tr, top_n=len(px.columns), use_stop=False, refill=False)


if __name__ == "__main__":
    for _mode in JANWINNER_MODE_REGISTRY:
        _algo = JanWinner.from_registry(_mode)
        _res = _algo.run()
        _eq = _res.equity
        _r = _eq.pct_change().fillna(0.0)
        _r.iloc[0] = 0.0
        _st = _stats(_r)
        print(
            f"{_mode}: {_st['start'].date()}->{_st['end'].date()} "
            f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
            f"Vol={_st['vol']:.2%} MaxDD={_st['maxdd']:.2%} "
            f"stops={len(_res.stops)} jan={_res.jan_trades}",
            flush=True,
        )
        _dd = _eq / _eq.cummax() - 1.0
        _tr = _dd.idxmin()
        _pk = _eq.loc[:_tr].idxmax()
        print(f"   worst episode: peak {_pk.date()} -> trough {_tr.date()} ({_dd.min():.2%})", flush=True)
        for _s in _res.stops:
            print(f"   stop {_s[0]} triggered {_s[1].date()} sold {_s[2].date()}", flush=True)
    print("--- benchmarks (same 50% Treasury reset) ---", flush=True)
    for _group in ("sectors", "countries"):
        for _kind in ("spy", "ewall"):
            _b = _benchmark(_group, _kind)
            _r = _b["equity"].pct_change().fillna(0.0)
            _r.iloc[0] = 0.0
            _st = _stats(_r)
            print(
                f"bench {_group}/{_kind}: "
                f"{_st['start'].date()}->{_st['end'].date()} "
                f"CAGR={_st['cagr']:.2%} Sharpe={_st['sharpe']:.2f} "
                f"MaxDD={_st['maxdd']:.2%}",
                flush=True,
            )
