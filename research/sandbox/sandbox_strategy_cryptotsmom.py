#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site/paper: AvalonQuant (Oct 2026), "I Backtested Crypto Time-Series
    Momentum with Dynamic Volatility Targeting — Here's What Happened",
    published 2026-10-07, updated 2026-10-11.
    URL: https://avalonquant.com/blog/2026/10/i-backtested-crypto-time-series-momentum-with-dynamic-volatility-targeting-heres-what-happened.html
    Full capture saved at docs/literature/web/avalonquant-cryptotsmom/
    (source.md with URL + capture date 2026-10-20 + claims, page_text.md,
    page.html, paper-page.pdf). Adapts Liu & Tsyvinski (2021), "Risks and
    Returns of Cryptocurrency", Rev. Financial Studies
    (doi:10.1093/rfs/hhaa113).
  - Status: LABELED SPOT APPROXIMATION — NOT a replication. The article's
    backtest uses the point-in-time top-20 USDT-M perpetual contracts by
    trailing 30-day dollar volume on Binance, chosen from every perpetual
    listed on each date INCLUDING contracts later delisted, with
    historical funding payments applied and a 0.10% cost on every trade.
    This build uses Yahoo spot closes for CURRENTLY-LISTED majors only,
    point-in-time BY AVAILABILITY (a coin enters the universe only when
    its Yahoo history begins, and never leaves). That universe is
    survivorship-tilted versus the article's: every coin here survived
    to Oct 2026 and was large enough for Yahoo to carry, while the
    article's delisted perpetuals — the blow-ups the momentum rule would
    have had to dodge or eat — are unrecoverable from any free source.
    Expect this build's returns to be flattered relative to the article
    on exactly that margin. Treat level comparisons as indicative only;
    the rule mechanics are what is being validated.
  - What the article implements (from the article text):
    * Universe: PIT top-20 USDT-M perpetuals by trailing 30d $ volume.
    * Weekly evaluation. Each coin gets two trend votes from its 7-day
      and 28-day returns (+1 if positive, -1 otherwise). Coins whose
      average vote is positive are held long.
    * Weights: inverse of 30-day volatility across qualifying coins,
      total exposure capped at 1x (renormalized to sum to 1 across
      qualifiers). No leverage, no shorting.
    * If no coin qualifies: 100% cash.
    * Signals from completed daily closes; fills at next day's open;
      0.10% cost per trade; actual historical funding payments applied.
  - Published figures (2019-10-12 -> 2026-10-05): CAGR 29.1%, Sharpe
    0.93, MaxDD -29.2%, total return +493.9% ($10,000 -> $59,392).
    Yearly: 2019 -6.1%, 2020 +48.5%, 2021 +205.9%, 2022 -18.5%,
    2023 +45.4%, 2024 +35.2%, 2025 +0.9%, 2026 -13.9% (partial).
    Out-of-sample 2022-12-31 -> 2026-10-05: 15.3%/yr, -29.2% MaxDD vs
    Bitcoin 54.9% / -53.0%. Bear episodes: 2020 Feb-Mar -18.3% (BTC
    -54.0%); 2022 -23.9% (BTC -66.9%). Disclosed by the article itself:
    deflated Sharpe 0.52 (< 0.95 confidence — result may be selection
    luck); steady-compounder criterion finalized after screening, so
    selection bias cannot be ruled out; not forward-verified.
  - Our deviations / labeled choices:
    (a) UNIVERSE (headline gap): Yahoo spot for 17 currently-listed
        majors with real history — BTC, ETH, SOL, XRP, ADA, DOGE, LTC,
        LINK, DOT, AVAX, ATOM, XLM, BCH, ETC, NEAR, ALGO, FIL — vs the
        article's PIT top-20 Binance USDT-M perpetuals incl. delisted.
        PIT-by-availability only: a coin enters when its Yahoo series
        starts (BTC/LTC 2014-09-17; most alts 2017-11-09; SOL 2020-04-10;
        NEAR 2020-10-14) and never exits. Survivorship-tilted.
        MATIC-USD / POL-USD / UNI-USD return no data from Yahoo's API in
        this environment (verified 2026-10-20, chart API "symbol may be
        delisted"), so UNI is absent despite being a current major; the
        builder still attempts all three on every rebuild.
    (b) INSTRUMENT: spot closes, not perpetuals — no funding payments
        (article applies actual historical funding; funding is usually a
        cost to crowded longs, so omitting it flatters our numbers), and
        no perp-vs-spot basis.
    (c) COSTS: 0 bps here; the article charges 0.10% on every trade.
        Weekly full-book rotation makes this worth roughly 1-5%/yr of
        drag in the article's favor-of-honesty — another flattering gap.
    (d) EXECUTION: signal at Sunday close t, position earns from t+1 via
        the standard B.shift(1) close-to-close convention; the article
        fills at next day's OPEN. One-day close-vs-open timing difference
        on a weekly rule; second-order.
    (e) WEEK ANCHOR: the article says "once a week" without naming the
        weekday. We evaluate on SUNDAY closes (last completed close of
        the calendar week), held Mon-Sun. Labeled choice.
    (f) VOTE EDGE CASE: a return of exactly 0 votes -1 (article: "+1 if
        positive, -1 otherwise"). Average vote > 0 therefore requires
        BOTH the 7d and 28d returns strictly positive (avg of +1/+1);
        a split vote (+1/-1) averages 0 and does NOT qualify.
    (g) VOL WINDOW: 30-day realized vol = std of the trailing 30 daily
        simple returns (needs 31 closes incl. the signal date; the
        article does not state simple-vs-log or the exact day count).
    (h) WINDOW: our backtest runs 2014-10-19 -> 2026-10-20 (all Yahoo
        history) vs the article's 2019-10-12 -> 2026-10-05. Headline
        comparison is also reported on the article's exact window in
        WHERE TO FIND RESULTS.
    (i) STATS CONVENTION: crypto trades 7 days/week, so CAGR uses
        calendar years and Sharpe annualizes with sqrt(365) (not the
        repo's equity sqrt(252)); 0% risk-free, 0% cash yield.
    (j) MODES: cryptotsmom_btc_only and cryptotsmom_ew_bh are OUR
        controls, not in the article. The EW benchmark is equal-weight
        across coins available that day, rebalanced daily — a real
        buy-and-hold cannot ingest PIT coin entries, so daily-rebalanced
        EW is the honest benchmark construction and is labeled as such.

ALGORITHM INTUITION:
  Crypto trends are violent and persistent at the 1-4 week horizon
  (Liu & Tsyvinski's time-series momentum finding). The rule is a
  dual-horizon sign vote: a coin must be rising over BOTH the last week
  (7d) and the last month (28d) to be held at all — a coin ripping for
  7 days against a down month (dead-cat bounce) votes 0 and is excluded,
  and a coin up on the month but rolling over this week is excluded too.
  Among the survivors, inverse-volatility weighting stops the most
  explosive (and most crash-prone) coins from dominating the book: a
  coin with 3x another's 30-day vol gets 1/3 the weight. When nothing
  passes the dual-sign test the book is 100% cash — the "dynamic
  volatility targeting" of the title is this combination of
  volatility-scaled sizing plus an all-or-nothing trend gate, NOT a
  portfolio-level vol-target overlay (no leverage is ever used to top
  exposure back up; total exposure is simply the qualifiers' weights
  summing to 1, or 0 in cash weeks). The bet: crypto's momentum premium
  at weekly horizons exceeds its whipsaw cost, and cutting to cash in
  broad downtrends converts BTC-like -50% to -70% bear markets into
  -20% to -30% strategy drawdowns.

WHEN IT WORKS:
  Sustained, broad crypto bull markets with rotating leadership — the
  article's 2021 (+205.9%): most majors pass the dual-sign test most
  weeks, inverse-vol keeps the book spread across the trend complex,
  and the gate stays invested through the run. Prolonged bear markets
  are the second-best regime: the gate sits in cash for months (2022 in
  the article: -18.5% year vs BTC -66.9%), so the strategy "wins" by
  not playing.

WHEN IT DOESN'T:
  Choppy, sideways markets — the article's own named failure: the 7d
  vote flips weekly, the book pays turnover to exit and re-enter just
  before reversals, and cash weeks bleed relative performance. Rapid
  V-shaped rebounds: after a crash the 28d vote stays negative for up
  to four weeks after the bottom, so re-entry lags badly (the article
  still lost -18.3% in Feb-Mar 2020 despite the gate). Single-coin
  idiosyncratic collapses inside the qualifying set (an exchange-token
  or L1 blow-up) hit before the weekly vote can react — inverse-vol
  sizing limits but does not remove this. In THIS spot approximation,
  add: survivorship tilt means the historical book never held the
  coins that actually went to zero.

PAPER-UNIQUE ITEMS:
  - Dual-horizon SIGN voting (7d AND 28d both positive) as the
    qualifier — not a momentum rank, not a moving-average rule. A coin
    qualifies or not; there is no top-N selection anywhere.
  - Inverse-30d-vol weighting across ALL qualifiers with a hard 1x
    total-exposure cap and no leverage top-up.
  - All-cash state as a first-class outcome (no defensive asset, no
    partial exposure scaling).
  - PIT top-20-by-volume perpetual universe INCLUDING delisted
    contracts (article only — unrecoverable here; see SOURCE (a)).
  - Funding payments modeled as a real cost line (article only; spot
    has no funding — see SOURCE (b)).

DRAWDOWN ANATOMY:
  Article episodes marked [article], ours [observed, spot approx].
  - Episode: 2021-11 -> 2022 bear market [article]: strategy MaxDD
    -29.2% vs Bitcoin -53.0% (OOS quote) / -66.9% (2022 figure); the
    2022 calendar year lost -18.5%. [observed] Our 2022 calendar year:
    -19.6% — the closest match in the whole comparison; the gate's
    bear-market cash behavior replicates on spot majors.
  - Episode: 2020 Feb-Mar COVID crash [article]: -18.3% vs BTC -54.0%.
    [observed] Ours: -81.6% peak-to-trough (Feb 1 -> Mar 31 endpoints
    -75.7% vs BTC spot -31.5% endpoints). Mechanism, verified from the
    signal ledger: the rule has NO breadth floor — on Sun 2020-03-08
    LINK was the ONLY qualifier, so inverse-vol normalization put
    100% of the book in LINK, which fell -56.5% over Mar 9-16; on
    2020-03-22 FIL was the only qualifier (100% weight) into its own
    late-March collapse. 111 of our 627 signal Sundays (18%) are
    single-qualifier 100%-in-one-coin weeks. Lesson: as published,
    the rule's worst case is lone-qualifier concentration, and the
    article's volume-top-20 perp universe (large liquid names) masks
    it in a way a fixed majors list does not. FIL pre-Oct-2020 Yahoo
    data is a futures/IOU-era series, compounding this episode.
  - Episode: 2018 post-bubble grind [observed]: full-period MaxDD
    -90.51%, peak 2018-01-07 (equity 452x after 2017's +6,670.8%)
    -> trough 2020-04-15. Repeated bear-rally vote flips kept
    re-entering a basket of alts down -90%+ peak-to-trough; the gate
    (31% cash Sundays overall) slows, but does not stop, a two-year
    grind when every rally is a bull trap.
  - Episode: 2025-01-17 -> 2026-07-13 [observed]: -83.32% — the
    article-window MaxDD (article claims -29.2% for its full window).
    Mean exposure 0.70 with 30% cash days: in a grinding bear of the
    FIXED majors list, the dual-sign vote whipsaws long into every
    relief rally. The article's PIT volume-rotating perp universe
    holds whichever coins are currently strong instead of yesterday's
    majors — the largest behavioral gap between the two universes,
    in exactly the regime a user would care most about.
  - Lesson: the gate protects against fast, broad, persistent
    declines (2022 replicates) and fails by concentration
    (lone-qualifier weeks) and by whipsaw (grinding bears in a stale
    universe). The article's -29.2% MaxDD is a property of its
    universe as much as of its rule.

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_cryptotsmom.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Data: data/crypto_spot_cache.csv (Yahoo daily spot closes,
    2014-09-17 -> 2026-10-20, 4,417 rows x 17 tickers), built by
    data/pull_crypto_spot.py, registered in data/ensure_cache.py.
  - Literature: docs/literature/web/avalonquant-cryptotsmom/
    (source.md, page_text.md, page.html, paper-page.pdf).
  - Measured (Yahoo spot closes, 0 bps, no funding, Sunday signals,
    t+1 execution, CAGR on calendar years, Sharpe x sqrt(365)).
    FULL window 2014-10-19 -> 2026-10-20 (n=4,385 days; 627 signal
    Sundays, 31.3% all-cash, avg 3.6 qualifiers):
      cryptotsmom_headline   66.57% / 1.04 / -90.51%
      cryptotsmom_btc_only   52.07% / 1.22 / -61.92%
      cryptotsmom_ew_bh      75.65% / 1.10 / -88.82%
      (context: BTC buy-and-hold same window 56.30% / 1.01 / -83.40%;
      the 2014-2017 segment — incl. 2017 +6,670.8% as Yahoo alt
      history begins 2017-11-09 into the bubble top — dominates all
      full-window CAGRs; do not compare them to the article's window.)
    ARTICLE window 2019-10-12 -> 2026-10-05 (article claims
    29.1% / 0.93 / -29.2%, total +493.9%):
      cryptotsmom_headline   20.80% / 0.64 / -83.32% (total +274.1%)
      cryptotsmom_btc_only   32.90% / 1.01 / -34.22% (total +628.4%)
      cryptotsmom_ew_bh      53.40% / 0.94 / -82.88% (total +1,883.2%)
    Headline yearly (ours | article): 2020 +73.2% | +48.5%;
    2021 +395.5% | +205.9%; 2022 -19.6% | -18.5%; 2023 +103.3% |
    +45.4%; 2024 +19.8% | +35.2%; 2025 -40.3% | +0.9%;
    2026 -59.5% (partial) | -13.9% (partial).
    VERDICT: MECHANICS replicate (dual-sign gate, cash behavior, 2022
    within 1.1pp of the article) but LEVELS do not: on the article's
    own window our spot book trails on CAGR/Sharpe and its MaxDD is
    ~3x the article's, driven by lone-qualifier concentration
    (Mar 2020) and majors-universe whipsaw in the 2025-26 bear —
    universe/instrument effects, not rule-coding differences (every
    gap is itemized in SOURCE (a)-(j)). The BTC-only control beats
    the headline on the article window on all three metrics — in a
    spot majors universe the multi-coin inverse-vol layer subtracts
    value vs the pure BTC gate. CONFIDENCE: LOW (see SOURCE).
  - Paper map row: added only if/when promoted to
    strategy_cryptotsmom.py.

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

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402,F401

_CACHE_PATH = ensure_cache("crypto_spot_cache.csv")

# Per-algorithm ticker roles — the single place to update tickers.
# Base symbols are the columns of data/crypto_spot_cache.csv (Yahoo
# tickers are "<BASE>-USD"; see data/pull_crypto_spot.py CANDIDATES).
UNIVERSE = [
    "BTC",
    "ETH",
    "SOL",
    "XRP",
    "ADA",
    "DOGE",
    "LTC",
    "LINK",
    "DOT",
    "AVAX",
    "ATOM",
    "XLM",
    "BCH",
    "ETC",
    "NEAR",
    "ALGO",
    "FIL",
]
RET_FAST = 7  # fast vote lookback (days)
RET_SLOW = 28  # slow vote lookback (days)
VOL_WINDOW = 30  # inverse-vol window (daily returns)


def _load_prices() -> pd.DataFrame:
    """Daily spot closes from the crypto cache (7-day weeks kept).

    Leading NaNs are each coin's pre-listing period and stay NaN (PIT by
    availability); no forward-fill across a coin's inception. Index
    normalized to datetime64[ns] per repo convention.
    """
    px = pd.read_csv(_CACHE_PATH, index_col=0, parse_dates=True)
    px.index = pd.to_datetime(px.index).astype("datetime64[ns]")
    px = px.sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px.replace(0, np.nan)
    cols = [c for c in UNIVERSE if c in px.columns]
    return px[cols]


def _weekly_signal_weights(prices: pd.DataFrame, universe) -> pd.DataFrame:
    """Sunday-close signal weights per the published rule.

    Each coin votes +1/-1 from its 7d and 28d returns (+1 iff strictly
    positive, else -1; NaN until the lookback exists for that coin).
    Qualifiers (average vote > 0, i.e. both votes +1) are weighted by
    inverse 30-day realized vol, normalized to sum to 1; no qualifiers
    -> all-zero (cash) row. Returns weights on signal (Sunday) dates
    only.
    """
    px = prices[universe]
    rets = px.pct_change(fill_method=None)
    ret7 = px / px.shift(RET_FAST) - 1.0
    ret28 = px / px.shift(RET_SLOW) - 1.0
    vote7 = pd.DataFrame(np.where(ret7 > 0, 1.0, -1.0), index=px.index, columns=px.columns).where(ret7.notna())
    vote28 = pd.DataFrame(np.where(ret28 > 0, 1.0, -1.0), index=px.index, columns=px.columns).where(ret28.notna())
    avg_vote = (vote7 + vote28) / 2.0
    vol = rets.rolling(VOL_WINDOW, min_periods=VOL_WINDOW).std()

    is_signal_day = px.index.dayofweek == 6  # Sundays
    sig_idx = px.index[is_signal_day]
    W = pd.DataFrame(0.0, index=sig_idx, columns=px.columns)
    for t in sig_idx:
        av = avg_vote.loc[t]
        v = vol.loc[t]
        valid = av.notna() & v.notna() & (v > 0)
        qual = av[valid & (av > 0)].index
        if len(qual) == 0:
            continue  # 100% cash week
        inv = 1.0 / v[qual]
        W.loc[t, qual] = (inv / inv.sum()).astype(float)
    # First signal date: first Sunday where at least one coin has both
    # votes and a vol estimate (the rule is computable at all).
    computable = (avg_vote.notna() & vol.notna()).any(axis=1)
    first_sig = sig_idx[computable.loc[sig_idx].fillna(False)]
    if len(first_sig):
        W = W.loc[first_sig[0] :]
    return W


# ============================================================
# CRYPTOTSMOM MODE REGISTRY (3 modes)
# ============================================================
CRYPTOTSMOM_MODE_REGISTRY = {
    "cryptotsmom_headline": {
        "label": "AvalonQuant crypto TSMOM + inverse-vol (headline, spot "
        "approximation): weekly Sunday dual-sign vote (7d & 28d), "
        "inverse-30d-vol across qualifiers, cash when none qualify",
        "variant": "tsmom",
        "universe": list(UNIVERSE),
        "citation": (
            "AvalonQuant (Oct 2026) 'Crypto Time-Series Momentum "
            "with Dynamic Volatility Targeting' — LABELED SPOT "
            "APPROXIMATION of the PIT top-20 USDT-M perpetuals "
            "backtest (claims 29.1% CAGR / 0.93 Sharpe / -29.2% "
            "MaxDD, 2019-10-12 -> 2026-10-05)."
        ),
    },
    "cryptotsmom_btc_only": {
        "label": "OUR control: same weekly dual-sign rule on BTC only (100% BTC when both votes positive, else cash)",
        "variant": "tsmom",
        "universe": ["BTC"],
        "citation": (
            "Our control, not in the article: isolates the "
            "dual-sign TSMOM gate from the multi-coin "
            "inverse-vol diversification."
        ),
    },
    "cryptotsmom_ew_bh": {
        "label": "OUR benchmark: equal-weight across available coins, "
        "rebalanced daily (PIT-by-availability buy-and-hold proxy)",
        "variant": "ew",
        "universe": list(UNIVERSE),
        "citation": (
            "Our benchmark, not in the article: the "
            "always-invested alternative the gate must beat "
            "risk-adjusted. Daily-rebalanced EW because a literal "
            "buy-and-hold cannot ingest PIT coin entries."
        ),
    },
}

MODE_REGISTRY = CRYPTOTSMOM_MODE_REGISTRY


@dataclass
class CryptoTsmomResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in run)
    X: pd.DataFrame  # gross price relatives
    equity: pd.Series


class CryptoTsmom(Algo):
    """AvalonQuant crypto TSMOM with inverse-vol sizing (spot approx).

    SELF_LOADING: loads data/crypto_spot_cache.csv via ensure_cache and
    ignores the runner panel (which carries no crypto spot panel).
    Daily data, WEEKLY (Sunday-close) signals, execution t+1.
    """

    SELF_LOADING = True

    def __init__(self, variant="tsmom", universe=None, mode="cryptotsmom_headline", **kwargs):
        super().__init__(min_history_days=VOL_WINDOW + RET_SLOW + 5, **kwargs)
        self.variant = variant
        self.universe = list(universe) if universe else list(UNIVERSE)
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "CryptoTsmom":
        key = mode if mode in CRYPTOTSMOM_MODE_REGISTRY else mode.lower()
        if key not in CRYPTOTSMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown cryptotsmom mode: {mode}")
        cfg = CRYPTOTSMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return CryptoTsmom(variant=cfg["variant"], universe=cfg["universe"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> CryptoTsmomResults:
        prices = _load_prices()
        universe = [c for c in self.universe if c in prices.columns]
        px = prices[universe]

        W = _weekly_signal_weights(prices, universe)
        start = W.index[0]

        if self.variant == "ew":
            # Daily equal weight across coins with a valid close that
            # day (entered coins only; pre-inception stays NaN -> 0).
            avail = px.notna().astype(float)
            B = avail.div(avail.sum(axis=1), axis=0).fillna(0.0)
            B = B.loc[start:]
        else:
            # Hold each Sunday signal until the next one (ffill); days
            # before the first signal are dropped via `start`.
            B = W.reindex(px.index, method="ffill").fillna(0.0)
            B = B.loc[start:]

        rets = px.pct_change(fill_method=None).fillna(0.0).loc[B.index]
        port = (B.shift(1) * rets).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        Xg = px.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        return CryptoTsmomResults(B=B, X=Xg, equity=equity)


__all__ = ["CryptoTsmom", "CRYPTOTSMOM_MODE_REGISTRY", "CryptoTsmomResults", "MODE_REGISTRY"]


# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(365.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    print("AvalonQuant article claims (PIT top-20 USDT-M perps, Binance, funding + 0.10%/trade):")
    print("  2019-10-12 -> 2026-10-05: CAGR 29.1%  Sharpe 0.93  MaxDD -29.2%  total +493.9%")
    print("Ours: LABELED SPOT APPROXIMATION (Yahoo spot, 17 listed majors, PIT-by-availability, 0 costs, no funding):")
    _headline_eq = None
    for _m in CRYPTOTSMOM_MODE_REGISTRY:
        _res = CryptoTsmom.from_registry(_m).run()
        _c, _s, _d = _stats(_res.equity)
        print(
            f"  {_m}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} "
            f"({_res.equity.index[0].date()} -> "
            f"{_res.equity.index[-1].date()}, n={len(_res.equity)})"
        )
        if _m == "cryptotsmom_headline":
            _headline_eq = _res.equity
    # Headline on the article's exact window for level comparison.
    _w = _headline_eq.loc["2019-10-12":"2026-10-05"]
    _w = _w / _w.iloc[0]
    _c, _s, _d = _stats(_w)
    print(
        f"  cryptotsmom_headline on article window "
        f"2019-10-12 -> 2026-10-05: CAGR={_c:.2%} Sharpe={_s:.2f} "
        f"MaxDD={_d:.2%} total={float(_w.iloc[-1] - 1.0):.1%}"
    )
