#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Brandolini & Colucci (2011) — "A Risk Based Approach to Tactical Asset
Allocation" (Symphonia Sgr, Nov 2011). LABELED RECONSTRUCTION.

SOURCE:
  - Paper: Dario Brandolini & Stefano Colucci (Symphonia Sgr), "A Risk
    Based Approach to Tactical Asset Allocation", November 2011 (Nov 28,
    2011 per Capital Spectator listing). Practitioner working paper, not
    peer-reviewed; hosted on SSRN (gated — no freely downloadable PDF
    found as of 2026-10-19 after searches of SSRN/ResearchGate/author
    copies; the SSRN abstract page for the companion paper
    https://papers.ssrn.com/abstract=1968117 confirms the authors' SSRN
    presence but the TAA paper itself sits behind SSRN's download gate).
  - Best freely available summary (saved under docs/literature/): CXO
    Advisory, "Stable Expected Shortfall Tactical Asset Allocation
    Framework" (Steve LeCompte, Dec 9, 2011):
    https://www.cxoadvisory.com/volatility-effects/stable-expected-shortfall-tactical-asset-allocation-framework/
  - Cross-referenced on Quantpedia's "Asset Class Trend-Following" page
    under "Other papers" as "Colucci, Brandolini: A Risk Based Approach
    to Tactical Asset Allocation":
    https://quantpedia.com/strategies/asset-class-trend-following
    (abstract only; the Quantpedia "Asset Class Trend-Following" entry
    itself is Faber 2009 — a different strategy).
  - Independent backtest: paperswithbacktest/awesome-systematic-trading
    README multi-asset table lists "A Risk Based Approach to Tactical
    Asset Allocation" at Sharpe 1.06 / t-stat 6.4 / vol 5.0% / 37 years
    tested (no QC implementation file exists in that repo's
    static/strategies/ — verified 2026-10-19 via GitHub API).
  - Status: LABELED RECONSTRUCTION — the published summaries describe
    the rule qualitatively ("shift partially to risk-free to the degree
    1-month 5% ES falls below a -6% target") but do NOT publish the exact
    closed-form shift function, the GDP weight tables, or whether the
    risk-free leg is cash vs Treasuries (the summary says "U.S. treasuries
    or cash"). See "Our deviations" below.
  - What we implemented: strategic 70% equities / 10% commodities / 20%
    US Treasuries 7-10y; each WEEK, for each of the 9 risky assets, compute
    the 1-month-horizon 5% historical expected shortfall (21 daily returns,
    5% tail, square-root-of-time scaled — see D6); if ES >= -6% keep the
    full strategic weight, else keep kept = (-6%) / ES of the strategic
    weight and shift the remainder to cash (BIL). Rebalance weekly at
    Friday close, applied next trading day.
  - Our deviations:
    (D1) Shift function: summaries say "partially ... to the degree its
    ES falls below -6%" — continuous and proportional, but the exact
    formula is unpublished. We use kept = min(1, ES_target / ES_actual),
    the natural ratio reading (at ES = -12%, keep half). An alternative
    linear reading (keep = 1 - (target-ES)/|target|) would zero the asset
    at ES = -12%; we document the choice and keep it a one-line change.
    (D2) Risk-free leg: paper says "U.S. treasuries or cash"; we use cash
    (BIL) so the tactical shift stays distinct from the strategic 20%
    Treasury sleeve.
    (D3) ETF proxies for the paper's 10 USD-denominated indexes:
    SPY/S&P500, EWJ/TOPIX, EWG/DAX, EWU/MSCI UK, EWQ/MSCI France,
    EWI/Italy Comit Globale, EWC/MSCI Canada, EEM/MSCI EM, DBC/RJ-CRB,
    IEF/ML Treasuries 7-10y, BIL/cash. The paper's index history starts
    1974 (calibration) and its OOS is 2000-2011; our proxies only jointly
    exist from 2007-05-30 (BIL inception), so the paper's 2000-2006 OOS
    years are outside our window — no zero-filling; the backtest starts
    when the full proxy panel is valid.
    (D4) GDP weights: the paper scales the 70% equity sleeve by GDP with
    5-year resets, but the GDP tables are unpublished. We use a documented
    approximation (IMF WEO ~2005-2015 nominal GDP shares, renormalized
    within the sleeve): US 36%, Japan 12.5%, Germany 8%, UK 6.5%,
    France 6%, Italy 5%, Canada 3%, EM 23%; the 5-year reset machinery is
    implemented and documented, applying this table each epoch until real
    tables can be sourced.
    (D5) Costs: the paper imposes a top-down 2%/yr TER on the active
    framework (vs 0.6% passive). Our engine runs gross; validation
    reports both gross and net-of-2%/yr (daily drag), matching the
    paper's top-down method.
    (D6) ES horizon scaling: the summaries say "one-month expected
    shortfall ... for the worst 5% of observations" without stating
    whether the -6% target is tested against raw daily ES or a
    horizon-scaled ES. In risk-management parlance "one-month 5% ES" is
    the ES of the one-month return, and the authors' own VaR literature
    scales short-horizon estimates by sqrt(T). Diagnostic 2026-10-19 on
    the ETF proxy panel: UNSCALED daily ES vs -6% leaves the rule dormant
    (invested 94% of weeks, vol 14.5%, Sharpe 0.50 gross — a passive
    clone, contradicting the paper's "much lower volatility and very
    limited drawdowns" and the independent 5.0% vol / 1.06 Sharpe
    backtest); SQRT(21)-SCALED gives vol 8.0%, MaxDD -16.6% gross, avg
    22% cash — directionally the paper's risk profile. The scaled
    version is therefore primary; ES_HORIZON_SCALE = 1/sqrt(21) recovers
    the unscaled variant for sensitivity work.
  - Validation: paperswithbacktest table: Sharpe 1.06, vol 5.0%, 37 yrs.
    CXO summary of the paper: OOS 2000-Aug 2011 equity-like returns with
    lower vol/drawdown; exactly one negative year net of costs (2002,
    -4.8%); gross risk-adjusted improvement for every asset class. Our
    window (2007-06 -> 2026-10, ETF proxies): see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  Pure risk-based market timing with no return forecast. Volatility
  clusters: when an asset's recent tail risk (1-month 5% expected
  shortfall of daily returns) breaches -6%, the strategy assumes the
  left tail is "live" and mechanically de-risks that asset in proportion
  to how far past the target the tail has stretched, parking the freed
  capital in cash. When tails calm down, the full strategic weight is
  restored. The bet is that ES is a better real-time crash detector than
  price trends: it reacts to the shape of recent losses, not to how far
  price has fallen, so it can cut exposure while an asset is still
  "only" volatile rather than after a 20% drawdown has already happened.
  The 70/10/20 strategic anchor keeps the portfolio invested through
  ordinary noise; only genuine tail episodes trigger the shift.

WHEN IT WORKS:
  Volatility-clustered crashes (2008, 2020): 1-month ES blows past -6%
  within days of the first violent down-days, so the rule sheds equity
  exposure while buy-and-hold rides the full drawdown. The paper's OOS
  (2000-2011) is the canonical example: one negative year (-4.8% in
  2002) vs four for the passive mix, with equity-like returns at much
  lower volatility. Any episode where realized tail risk precedes the
  bulk of the price damage is this strategy's home turf.

WHEN IT DOESN'T:
  Flash crashes with instant V-recoveries: ES is backward-looking over
  21 days, so a one-day -10% shock keeps ES elevated for weeks after the
  market has recovered — the strategy sits in cash through the rebound
  (whipsaw by construction). Slow grinding bears with low daily
  volatility but steady bleed: daily ES may never breach -6% while the
  asset loses 30% a few tenths of a percent at a time. Secular bull
  markets: the rule adds nothing over the strategic mix except turnover
  and the 2%/yr TER drag — the paper's own calibration period shows the
  edge is entirely in down markets.

PAPER-UNIQUE ITEMS:
  - Expected shortfall (not volatility, not price trend) as the SOLE
    tactical variable, estimated per-asset each week from 21 daily
    returns at the 5% tail. No other library strategy does weekly
    ES-based risk-shifting (strategy_herc.py uses CVaR only as a static
    ranking metric — verified 2026-10-19, not a duplicate).
  - The -6% ES target and the proportional shift-to-cash rule.
  - GDP-weighted equity sleeve with 5-year resets (70% of portfolio).
  - Treasuries (20%) and the strategic mix itself are never touched by
    the tactical rule — only the 9 risky assets shift.
  - Replication status: labeled reconstruction (D1-D5 above); the shift
    formula, GDP tables, and cash-vs-Treasuries choice are documented
    assumptions, not paper text.

DRAWDOWN ANATOMY:
  - Paper OOS (source-observed): 2002 was the only negative year net of
    costs (-4.8%); the passive mix had four negative years including
    partial 2011. The framework's drawdowns were "very limited" vs the
    passive portfolio (CXO summary of paper charts).
  - Episode 1 (sandbox-observed, gross): GFC — peak 2008-05-19 ->
    trough 2009-03-09 (-16.58%), recovered 2010-10-01 (~2.4y).
    Cause: global financial crisis; every risky asset's 1-month ES blew
    past -6% (cash peaked at 69.5% of portfolio).
    Mechanism: the rule DID fire — it shed most equity/commodity exposure
    into the worst months — but the always-on 20% Treasury sleeve plus
    residual equity exposure still lost ~17%. The strategic anchor is
    never de-risked, so a crash still costs roughly the bond sleeve plus
    whatever risky weight the ES ratio lets through.
    Recovery: ~2.4 years, vs the passive mix's -44.5% MaxDD.
    Lesson: the rule dampens crashes; it does not sidestep them.
    [observed]
  - Episode 2 (sandbox-observed, gross): 2022 rates shock — peak
    2021-11-08 -> trough 2022-09-27 (-15.96%), recovered 2024-03-01.
    Cause: joint stock/bond bear market (rapid rate rises).
    Mechanism: the ES rule de-risked equities as their tails widened, but
    the 20% IEF sleeve — which the rule NEVER touches — fell alongside
    stocks, and bonds offered no ballast. Strategy -11.9% vs passive
    -13.2% in 2022: barely any protection.
    Lesson: the rule only watches equity/commodity tails; a bond-led
    drawdown passes straight through the "safe" sleeve. [observed]
  - Episode 3 (sandbox-observed, gross): 2014-2016 chop — peak
    2014-07-03 -> trough 2016-01-20 (-15.89%), recovered 2017-07-13 (~3y).
    Cause: oil-price collapse / EM stress; choppy sideways markets.
    Mechanism (inferred): persistently elevated ES kept the strategy
    partially in cash through a trendless market, so it bled cash-drag
    while earning little of the rebounds — the classic whipsaw of a
    backward-looking tail rule in a market that shakes but doesn't break.
    Lesson: in grinding chop the rule taxes returns without buying
    protection; the cost of crash insurance in quiet years. [observed
    pattern; mechanism inferred]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_brandolini_risktaa.py
  - Literature: docs/literature/brandolini_colucci_risktaa_2011/
    (source.md + paper-page.pdf; no free PDF exists — the saved page is
    the CXO Advisory summary, noted as such).
  - Data: repo panel data/taa_prices.csv (local cache; all 11 ETF proxies
    jointly valid from 2007-05-30). No new cache; nothing registered in
    data/ensure_cache.py (no new builder needed).
  - Source numbers: paperswithbacktest Sharpe 1.06 / vol 5.0% / 37 yrs;
    paper OOS 2000-Aug 2011: equity-like returns, lower vol/drawdown, one
    negative year net (-4.8% in 2002), 2% vs 0.6% TER.
  - Our smoke-run numbers (2026-10-19, 2007-06-29 -> 2026-10-16, 1008
    weekly signals, ETF proxies, sqrt(21)-scaled ES — primary):
      brandolini_base: gross 4.46% CAGR / 0.58 Sharpe / 8.05% vol /
        -16.58% MaxDD; net (2% TER) 2.38% / 0.33 / 8.04% / -18.48%;
        6 negative years net; avg cash 22.1% (max 69.5%).
      brandolini_ew:   gross 3.40% / 0.45 / 8.18% / -20.12%;
        net 1.33% / 0.20 / 8.18% / -22.57%; 8 negative years net.
      passive strategic-mix benchmark: 6.33% / 0.47 / 15.55% / -44.54%.
      Crisis windows (net): GFC 2008 -10.5% vs passive -28.3%; COVID
      crash -9.7% vs -25.3%; 2022 bear -11.9% vs -13.2%.
    VERDICT: PARTIAL replication. The paper's qualitative risk profile
    reproduces — roughly half the vol (-48%) and a third of the
    drawdown (-63%) of the passive mix, with real crisis protection
    (2008, 2020) — and gross Sharpe (0.58) beats the passive (0.47). But
    the published Sharpe 1.06 is NOT reproduced on this window: the
    paper's 37-year window includes the 1974-1999 calibration and the
    2000s ("a market timer's decade" per CXO's own caution), while our
    ETF window (2007-2026) is dominated by the 2009-2021 bull market
    where de-risking is a drag; ETF proxies also differ from the paper's
    total-return indexes. Net of the paper's own 2% TER the edge is
    marginal (net Sharpe 0.33 vs passive 0.47) — the TER, not the rule,
    is what kills it. The -6% target / shift formula / GDP tables remain
    labeled-reconstruction assumptions (D1, D4, D6).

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
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from algo import Algo  # noqa: F401  (imported for style parity)
from result import AlgoResult  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

# --------------------------------------------------------------------------
# Per-algorithm parameters — the single place to update rules.
# --------------------------------------------------------------------------
ES_WINDOW = 21  # "one-month" of trading days for the ES estimate
ES_TAIL = 0.05  # "worst 5% of observations"
ES_TARGET = -0.06  # -6% target: shift only when 1-month ES falls below this
ES_HORIZON_SCALE = 1.0  # multiplier on the sqrt(21) horizon scaling (1.0 =
# paper-consistent scaled ES; 1/sqrt(21) recovers the
# unscaled daily-ES variant for sensitivity analysis)
W_EQUITY = 0.70  # strategic equity sleeve
W_COMM = 0.10  # strategic commodities sleeve
W_BONDS = 0.20  # strategic Treasuries sleeve (never shifted)
TER_ACTIVE = 0.02  # paper's top-down annual TER for the active framework
TER_PASSIVE = 0.006  # paper's top-down annual TER for the passive benchmark
GDP_RESET_YEARS = 5  # paper resets GDP weights every 5 years
GDP_EPOCH_START = 2005  # first epoch for which the paper's GDP tables apply

# Documented approximation of the paper's GDP weights (IMF WEO ~2005-2015
# nominal GDP shares, renormalized within the equity sleeve). The paper's
# exact per-epoch GDP tables are unpublished; the 5-year reset machinery
# below applies this table each epoch until real tables can be sourced.
# See D4 in SOURCE.
GDP_WEIGHTS = {
    "us": 0.360,  # S&P 500
    "japan": 0.125,  # TOPIX
    "germany": 0.080,  # DAX
    "uk": 0.065,  # MSCI UK
    "france": 0.060,  # MSCI France
    "italy": 0.050,  # Italy Comit Globale
    "canada": 0.030,  # MSCI Canada
    "em": 0.230,  # MSCI EM
}
EQUITY_ROLES = list(GDP_WEIGHTS.keys())
RISKY_ROLES = EQUITY_ROLES + ["commodities"]  # the 9 assets the rule shifts


def _load_panel(tickers: list) -> pd.DataFrame:
    """Daily closes for the requested tickers from the repo price cache."""
    use = ["Date"] + tickers
    df = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=use)
    df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
    df = df.drop_duplicates(subset="Date").sort_values("Date")
    df = df.set_index("Date")
    # Datetime convention: normalize both sides of any datetime-keyed merge
    # to datetime64[ns]. (This panel is the only datetime key used here; no
    # merge_asof is performed — alignment is by reindex/ffill.)
    df.index = pd.to_datetime(df.index).as_unit("ns")
    return df


def _historical_es(returns: pd.DataFrame, window: int, tail: float) -> pd.DataFrame:
    """Historical expected shortfall at a ONE-MONTH horizon.

    The paper's tactical variable is the "one-month expected shortfall"
    (5% tail). It is estimated from the last ``window`` (21) daily returns:
    ES_1d = mean of daily returns at/below the 5% quantile, then scaled to
    a one-month horizon with the standard square-root-of-time rule
    (ES_1m = ES_1d * sqrt(21)) used throughout the VaR/ES literature the
    authors work in.

    SCALING NOTE (labeled reconstruction, see D6 in SOURCE): the published
    summaries do not state whether the -6% target is compared against the
    raw daily ES or a horizon-scaled ES. We tested both on the ETF proxy
    panel (2007-2026): unscaled leaves the rule dormant (invested 94% of
    weeks, vol 14.5% — indistinguishable from buy-and-hold, contradicting
    the paper's "much lower volatility and very limited drawdowns" and the
    independent 5.0% vol / 1.06 Sharpe backtest); sqrt(21)-scaled gives
    vol 8.0%, MaxDD -16.6% gross and avg 22% cash — directionally the
    paper's risk profile. The scaled version is therefore the primary
    implementation. Set ES_HORIZON_SCALE = 1.0 to recover the unscaled
    (dormant) variant for sensitivity analysis.

    Needs >= ``window`` trading days per asset (min_periods=window) — no
    zero-filling through the warmup.
    """
    scale = ES_HORIZON_SCALE * np.sqrt(window)

    def _es(w: np.ndarray) -> float:
        q = np.quantile(w, tail)
        worst = w[w <= q]
        return float(np.mean(worst)) * scale if worst.size else np.nan

    return returns.rolling(window, min_periods=window).apply(_es, raw=True)


def _gdp_weights_for(_date: pd.Timestamp) -> dict:
    """Equity-sleeve weights for the 5-year epoch containing ``_date``.

    The paper resets GDP weights every 5 years from its own GDP tables.
    Those tables are unpublished, so every epoch currently uses the single
    documented GDP_WEIGHTS approximation (see D4 in SOURCE). When real
    per-epoch tables are sourced, add them here keyed by epoch start year.
    """
    epoch = GDP_EPOCH_START + GDP_RESET_YEARS * ((_date.year - GDP_EPOCH_START) // GDP_RESET_YEARS)
    _ = epoch  # single documented table for all epochs (see D4)
    return dict(GDP_WEIGHTS)


# ============================================================
# BRANDOLINI MODE REGISTRY
# ============================================================
# Ticker-role convention: each mode carries its own "tickers" dict
# (role -> ticker); the Algo reads config, never literals.
BRANDOLINI_MODE_REGISTRY = {
    "brandolini_base": {
        "label": "Brandolini & Colucci (2011) risk-based TAA, GDP-weighted equity sleeve",
        "tickers": {
            "us": "SPY",
            "japan": "EWJ",
            "germany": "EWG",
            "uk": "EWU",
            "france": "EWQ",
            "italy": "EWI",
            "canada": "EWC",
            "em": "EEM",
            "commodities": "DBC",
            "treasuries": "IEF",
            "cash": "BIL",
        },
        "equity_weighting": "gdp",
        "citation": (
            "Brandolini & Colucci (2011): weekly 1-month 5% ES vs -6% "
            "target; GDP-weighted 70% equity / 10% commodities / 20% "
            "Treasuries; shifted amounts to cash. Labeled reconstruction "
            "(shift formula, GDP tables, cash-vs-Treasuries documented "
            "assumptions)."
        ),
    },
    "brandolini_ew": {
        "label": "Brandolini & Colucci (2011) risk-based TAA, equal-weighted equity sleeve (robustness)",
        "tickers": {
            "us": "SPY",
            "japan": "EWJ",
            "germany": "EWG",
            "uk": "EWU",
            "france": "EWQ",
            "italy": "EWI",
            "canada": "EWC",
            "em": "EEM",
            "commodities": "DBC",
            "treasuries": "IEF",
            "cash": "BIL",
        },
        "equity_weighting": "equal",
        "citation": (
            "Robustness variant: equity sleeve equal-weighted (1/8 each) "
            "instead of GDP-weighted; identical ES shift rule."
        ),
    },
}

MODE_REGISTRY = BRANDOLINI_MODE_REGISTRY


@dataclass
class BrandoliniResults:
    B: pd.DataFrame  # daily weights, decided at t applied from t+1
    B_weekly: pd.DataFrame  # weights at week-end signal dates
    equity: pd.Series  # gross equity curve
    equity_net: pd.Series  # net of the paper's 2%/yr top-down TER
    bench_equity: pd.Series  # passive strategic-mix benchmark (weekly reb.)
    start: pd.Timestamp
    end: pd.Timestamp
    meta: dict = field(default_factory=dict)


class BrandoliniRiskTAA(Algo):
    """Brandolini & Colucci (2011) risk-based tactical asset allocation.

    Weekly 1-month 5% expected-shortfall rule shifting equity/commodity
    allocations to cash in proportion to ES shortfall below a -6% target.
    """

    def __init__(self, mode="brandolini_base", config=None, **kwargs):
        super().__init__(min_history_days=ES_WINDOW + 5, **kwargs)
        self.config = config if config is not None else {}
        tickers = self.config["tickers"]
        self.tickers = tickers
        self.equity_weighting = self.config.get("equity_weighting", "gdp")
        self.mode = mode
        self.investable = list(tickers.values())

    @staticmethod
    def from_registry(mode: str = "brandolini_base", **kwargs) -> "BrandoliniRiskTAA":
        key = mode if mode in BRANDOLINI_MODE_REGISTRY else mode.lower()
        if key not in BRANDOLINI_MODE_REGISTRY:
            raise ValueError(f"Unknown Brandolini mode: {mode}")
        cfg = BRANDOLINI_MODE_REGISTRY[key].copy()
        kwargs.pop("mode", None)
        return BrandoliniRiskTAA(mode=key, config=cfg, **kwargs)

    def required_tickers(self):
        return list(self.investable)

    # --------------------------------------------------------
    # SIGNAL WEIGHTS (weekly)
    # --------------------------------------------------------
    def _weekly_weights(self, prices: pd.DataFrame):
        """Target weights at each week-end (Friday/last trading day)."""
        t = self.tickers
        eq_roles = EQUITY_ROLES
        risky_tickers = [t[r] for r in RISKY_ROLES]
        treas, cash = t["treasuries"], t["cash"]

        rets = prices.pct_change()
        es = _historical_es(rets[risky_tickers], ES_WINDOW, ES_TAIL)

        # Week-end signal dates (Friday or last trading day of the week).
        week_ends = prices.groupby(prices.index.to_period("W")).tail(1).index
        week_ends = week_ends.sort_values()

        # Warmup discipline: no weights before every risky asset has a
        # valid 21-day ES (>= 21 trading days each). No zero-filling.
        es_weekly = es.reindex(week_ends)
        valid_weeks = es_weekly.notna().all(axis=1)
        if not valid_weeks.any():
            raise ValueError("Insufficient history for Brandolini ES signals.")
        start = es_weekly.index[valid_weeks][0]

        cols = [t[r] for r in eq_roles] + [t["commodities"], treas, cash]
        Bw = pd.DataFrame(0.0, index=week_ends[week_ends >= start], columns=cols)

        for d in Bw.index:
            es_row = es_weekly.loc[d]
            if self.equity_weighting == "gdp":
                eq_w = _gdp_weights_for(d)
            else:
                eq_w = {r: 1.0 / len(eq_roles) for r in eq_roles}
            row = {}
            shifted = 0.0
            for r in eq_roles:
                strat = W_EQUITY * eq_w[r]
                es_i = es_row[t[r]]
                kept = 1.0 if es_i >= ES_TARGET else ES_TARGET / es_i
                kept = float(np.clip(kept, 0.0, 1.0))
                row[t[r]] = strat * kept
                shifted += strat * (1.0 - kept)
            # Commodities sleeve: same rule.
            es_c = es_row[t["commodities"]]
            kept_c = 1.0 if es_c >= ES_TARGET else ES_TARGET / es_c
            kept_c = float(np.clip(kept_c, 0.0, 1.0))
            row[t["commodities"]] = W_COMM * kept_c
            shifted += W_COMM * (1.0 - kept_c)
            # Treasuries sleeve: never shifted (paper).
            row[treas] = W_BONDS
            # Everything shifted out of the 9 risky assets goes to cash.
            row[cash] = shifted
            Bw.loc[d] = pd.Series(row)

        # Safety: weights must sum to 1.
        sums = Bw.sum(axis=1)
        bad = ~np.isclose(sums.values, 1.0, atol=1e-8)
        if bad.any():
            raise RuntimeError(f"Brandolini weights do not sum to 1.0. First bad date: {Bw.index[bad][0]}")
        return Bw, start

    def _benchmark_weekly(self, prices: pd.DataFrame, week_index: pd.DatetimeIndex):
        """Passive strategic-mix benchmark, rebalanced weekly (paper's
        'comparable passive but diversified portfolio')."""
        t = self.tickers
        eq_roles = EQUITY_ROLES
        cols = [t[r] for r in eq_roles] + [t["commodities"], t["treasuries"], t["cash"]]
        Bw = pd.DataFrame(0.0, index=week_index, columns=cols)
        for d in week_index:
            eq_w = _gdp_weights_for(d)
            for r in eq_roles:
                Bw.loc[d, t[r]] = W_EQUITY * eq_w[r]
            Bw.loc[d, t["commodities"]] = W_COMM
            Bw.loc[d, t["treasuries"]] = W_BONDS
        return Bw

    # --------------------------------------------------------
    # RUN
    # --------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> BrandoliniResults:
        t = self.tickers
        tickers = [t[r] for r in EQUITY_ROLES] + [t["commodities"], t["treasuries"], t["cash"]]
        prices = _load_panel(tickers).replace(0, np.nan)
        # Panel contract: common valid period only (BIL from 2007-05-30
        # binds). No zero-filling through the warmup.
        prices = prices.dropna(axis=0, how="any")
        if prices.empty:
            raise ValueError("No common valid period for Brandolini tickers.")

        Bw, start = self._weekly_weights(prices)

        # Daily execution: week-end weights held through the week, applied
        # from the next trading day (no lookahead).
        B = Bw.reindex(prices.index, method="ffill").fillna(0.0)
        B = B.loc[start:]
        Be = B.shift(1).fillna(0.0)

        rets = prices.pct_change().reindex(Be.index).fillna(0.0)
        port = (Be * rets).sum(axis=1)
        equity = (1.0 + port).cumprod()

        # Paper's top-down TER: 2%/yr active, applied as a daily drag.
        drag = (1.0 - TER_ACTIVE) ** (1.0 / 252.0)
        equity_net = ((1.0 + port) * drag).cumprod()

        # Passive benchmark on the same dates.
        Bwb = self._benchmark_weekly(prices, Bw.index)
        Bb = Bwb.reindex(prices.index, method="ffill").fillna(0.0).loc[start:]
        Bbe = Bb.shift(1).fillna(0.0)
        bench_equity = (1.0 + (Bbe * rets).sum(axis=1)).cumprod()

        meta = {
            "n_weeks": len(Bw),
            "avg_cash": float(Be[t["cash"]].mean()),
            "max_cash": float(Be[t["cash"]].max()),
            "weeks_fully_invested": int((Bw[t["cash"]] < 1e-9).sum()),
        }
        return BrandoliniResults(
            B=Be,
            B_weekly=Bw,
            equity=equity,
            equity_net=equity_net,
            bench_equity=bench_equity,
            start=start,
            end=Be.index[-1],
            meta=meta,
        )


__all__ = [
    "BrandoliniRiskTAA",
    "BRANDOLINI_MODE_REGISTRY",
    "BrandoliniResults",
    "MODE_REGISTRY",
]


# ============================================================
# VALIDATION
# ============================================================
def _stats(eq: pd.Series, label: str = ""):
    n = len(eq)
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    vol = float(r.std() * np.sqrt(252.0))
    maxdd = float((eq / eq.cummax() - 1.0).min())
    yr = eq.resample("YE").last().pct_change()
    yr.index = yr.index.year
    neg_years = int((yr < 0).sum())
    return {
        "label": label,
        "cagr": cagr,
        "sharpe": sharpe,
        "vol": vol,
        "maxdd": maxdd,
        "neg_years": neg_years,
        "yearly": yr,
        "start": eq.index.min().date(),
        "end": eq.index.max().date(),
    }


def run_validation():
    """Measured vs published. Returns dict of per-mode stats."""
    print("Published claims under test:")
    print("  paperswithbacktest multi-asset table: Sharpe 1.06 / vol 5.0% / 37 yrs")
    print("  Paper OOS 2000-Aug 2011 (CXO summary): equity-like returns, lower")
    print("    vol/drawdown vs passive; ONE negative year net of costs (2002, -4.8%);")
    print("    gross risk-adjusted improvement for every asset class; 2% vs 0.6% TER.")
    print("  NOTE: ETF proxies jointly exist only from 2007-05-30, so the")
    print("  paper's 2000-2006 OOS years are outside our window (see D3).")
    out = {}
    for mode in BRANDOLINI_MODE_REGISTRY:
        algo = BrandoliniRiskTAA.from_registry(mode)
        res = algo.run()
        g = _stats(res.equity, f"{mode} gross")
        nn = _stats(res.equity_net, f"{mode} net(2% TER)")
        b = _stats(res.bench_equity, "passive strategic mix")
        out[mode] = {"gross": g, "net": nn, "bench": b, "meta": res.meta}
        print(f"\n=== {mode} ===")
        print(f"  window: {g['start']} -> {g['end']} ({res.meta['n_weeks']} weekly signals)")
        print(
            f"  gross: CAGR={g['cagr']:.2%} Sharpe={g['sharpe']:.2f} "
            f"Vol={g['vol']:.2%} MaxDD={g['maxdd']:.2%} "
            f"neg_years={g['neg_years']}"
        )
        print(
            f"  net  : CAGR={nn['cagr']:.2%} Sharpe={nn['sharpe']:.2f} "
            f"Vol={nn['vol']:.2%} MaxDD={nn['maxdd']:.2%} "
            f"neg_years={nn['neg_years']}"
        )
        print(
            f"  bench: CAGR={b['cagr']:.2%} Sharpe={b['sharpe']:.2f} "
            f"Vol={b['vol']:.2%} MaxDD={b['maxdd']:.2%} "
            f"neg_years={b['neg_years']}"
        )
        print(
            f"  cash: avg={res.meta['avg_cash']:.1%} max={res.meta['max_cash']:.1%} "
            f"weeks_fully_invested={res.meta['weeks_fully_invested']}"
        )
        print("  yearly net: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in nn["yearly"].items() if not np.isnan(v)))
        # Crisis windows
        for name, a, bb in [
            ("GFC 2008", "2008", "2008"),
            ("COVID crash", "2020-02-19", "2020-03-23"),
            ("2022 bear", "2022", "2022"),
        ]:
            try:
                e1 = res.equity_net.loc[a:bb]
                e2 = res.bench_equity.loc[a:bb]
                r1 = float(e1.iloc[-1] / e1.iloc[0] - 1.0)
                r2 = float(e2.iloc[-1] / e2.iloc[0] - 1.0)
                print(f"  {name}: strategy_net={r1:+.1%} vs passive={r2:+.1%}")
            except Exception:
                pass
    return out


# ============================================================
if __name__ == "__main__":
    run_validation()
