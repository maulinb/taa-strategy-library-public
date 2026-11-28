#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
THE BUFFETT EFFECT — calendar-time 13F copy portfolios.

SOURCE:
  - Paper: Pawel Robert Smolinski & Siddharth Saridevi, "The Buffett Effect",
    working paper v. Oct 12, 2026 (arXiv:2610.17231, q-fin.ST). Read Oct 14,
    2026 via the arXiv HTML full text (3026 lines).
  - Replication status: labeled reconstruction (original research with
    implementable rules; no author code/data). The Investor Recognition
    Index is NOT recomputed (it needs ProQuest news-mention counts); we use
    the paper's published fund lists (Tables I & II) as of the paper date.
  - What we implemented: calendar-time copy portfolios that buy every new
    13F position a group's funds disclosed. A stock enters on the first
    trading day after the EDGAR filing that revealed it and is held exactly
    H=63 trading days. Equal-weighted with weights reset daily; portfolio
    days with fewer than 5 open positions sit in cash (0% idle) — that is
    the PAPER's own convention: Figure IA.5's growth-of-$1 chart is FLAT
    on idle days ("The high-recognition portfolio's flat stretches are
    periods with fewer than five open positions, when the portfolio is
    out of the market"). The paper therefore specifies zero idle return,
    so the three paper modes are preserved BIT-IDENTICAL and three
    `_bil` twins are added alongside (Nov 20, 2026, dual-mode precedent):
    same rules, idle cash earns the 3-month T-bill rate via BIL.
  - Our deviations:
    (1) 13F history from 2013-01-01 (XML information-table era) vs the
        paper's 2000-2025 (Thomson Reuters); pre-2013 filings are SGML .txt
        and are not parsed.
    (2) New position = CUSIP absent from the immediately preceding quarter's
        holdings (paper: "appears in the fund's filings for the first
        time"; with a truncated 2013 start, first-ever appearance is
        unknowable, and the fund's first observed quarter yields no events).
    (3) Entry = first trading day after filing (the paper's headline
        convention), not its delayed-entry robustness variant; the paper
        warns this credits the filing-day close move a real copier may not
        get. Implementation: each holding window is recorded one trading
        day early (B[t] is held during t+1 under Convention A), so the
        position earns the entry day's move. Before Nov 17, 2026 the
        window was recorded on the entry day itself, which under the
        runner's shift entered positions at the entry day's close — the
        delayed variant — contradicting this deviation; fixed Nov 17,
        2026 (verdict burn-down batch C1).
    (4) CUSIP->ticker via FMP search (paper uses CRSP); CUSIPs with no
        US-listed ticker are dropped (audit trail: data/cusip_ticker_map.csv).
    (5) CIK roster resolved by us from EDGAR company search, Oct 14, 2026,
        verified against submissions-JSON filer names (see FUND_ROSTER in
        data/pull_13f.py). Greenbriar (control) could not be resolved under
        any name variant and is excluded: 46 of 48 paper funds covered.
    (6) Amendment handling: per (fund, reportDate) we UNION the original and
        all amendments (13F-HR/A filings are often partial, e.g. Berkshire's
        confidential-treatment reveals); a CUSIP's disclosure date is the
        earliest filing that revealed it, exactly the paper's event dating.
  - Validation: the paper reports NO exact CAGR/Sharpe figures — only
    Carhart four-factor alphas of the copy portfolios: high-recognition buys
    +9.8 bps/day at 21-day hold (p<0.001), +4.4 bps/day at 63-day (p=0.003),
    +1.4 bps/day at 126-day (n.s.); control buys ~0 at all horizons
    (+0.3/+0.5/+0.8 bps, all n.s.); high-minus-control +10.4 bps/day at 21d,
    +4.8 at 63d. Our validation is therefore internal/qualitative:
    recognized-vs-control spread and the persistence profile of our own
    long-only legs. Measured numbers are in the paper-map row
    (data/paper_algorithm_map.csv); NO published CAGR/Sharpe exists to
    replicate — stated plainly.

ALGORITHM INTUITION:
  Disclosures by recognizable discretionary managers carry a tradable
  information signal (Frank et al. 2004; Cao et al. 2021 show copycat
  portfolios beat the original funds), and recognition focuses scarce
  investor attention on those disclosures: retail investors look at the
  disclosed stocks, find unpriced information, and buy. The resulting
  premium is an information revelation that builds over 1-3 months and does
  not reverse — unlike pure imitation, which the paper's trade-level data
  rejects. Mechanically copying the most recognized managers' newly
  disclosed purchases therefore earns alpha that persists for months.

WHEN IT WORKS:
  - Filing seasons (quarterly 13F waves, ~45 days after quarter-end) for the
    most recognized managers: the paper's premium concentrates in the first
    ~63 trading days after disclosure and is driven by the top-recognition
    half (Buffett, Icahn, Burry, Ackman, Peltz, ...).
  - Information-scarce disclosed stocks (small, illiquid, thinly covered):
    the paper finds the largest premium where the disclosure reveals the
    most the market did not already know.
  - The control leg earns ~zero alpha in the paper, so the highrec-minus-
    control spread isolates the recognition effect.

WHEN IT DOESN'T:
  - Beyond ~126 trading days the paper's alpha fades to zero (no reversal,
    but no persistence either) — holding longer than H=63 dilutes the
    premium, so this is a 1-3 month event-driven strategy, not buy-and-hold.
  - Complete exits carry no premium (paper: exit-portfolio alpha = 0,
    p=0.288) — the strategy copies buys only.
  - Trading costs: the paper's alphas are gross of costs, concentrate in
    small/illiquid stocks, and the strategy turns its whole book every
    holding period; a real copier captures less than the backtest.

PAPER-UNIQUE ITEMS:
  - Discretionary-fund screen only (avg <=100 long positions, <=20 new+exit
    events/quarter, >=12 filings, active); quant funds excluded because
    their disclosures carry no directional signal.
  - Investor Recognition Index = mean of z(log mean-monthly Wikipedia
    pageviews 2015-2025) and z(log total ProQuest news mentions 2000-2025),
    standardized within the 24 recognizable funds; the two components
    correlate at Spearman 0.832.
  - High-recognition = top half of the 24 by the index (ranks 1-12,
    Buffett z=2.33 down to Smith z=0.09); the paper's premium is driven by
    the five most-recognized managers (its stated limitation).
  - 24 matched controls: real concentrated low-turnover funds never in the
    Wikipedia "American hedge fund managers" list, matched 1:1 by optimal
    assignment on portfolio value, concentration, longevity.
  - Calendar-time rules: enter first trading day after filing; hold
    H=21/63/126 trading days; equal-weight reset daily; days with <5 open
    positions out of market; buy-and-hold variant gives identical estimates
    (paper Internet Appendix IA.7).
  - Cash (dual mode, Nov 20, 2026): the paper's Figure IA.5 growth chart
    is flat on idle days — paper-specified zero idle return — so the
    three paper modes keep cash at 0% and three `_bil` twins earn BIL on
    idle days (BIL from the shared taa_prices.csv panel; window 2013+
    fully covers BIL, first valid 2007-05-30). The twin's cash column is
    named TBILL, not BIL: the 13F universe can itself contain BIL shares
    (the control leg does), so a "BIL" cash column would overwrite that
    stock's weights. Idle share is small (measured in the Nov 20, 2026
    trial — see WHERE TO FIND RESULTS), so the twins move only modestly.

DRAWDOWN ANATOMY:
  - Needs review: observed drawdown episodes not yet characterized on the
    rebuilt 13F cache (2013->2026). Structural risks: the copy portfolio is
    concentrated (~10 positions on average at the short horizon, per the
    paper) and fully long disclosed stocks with no hedge, so it inherits
    the disclosed names' drawdowns; filing-season clustering (entries clump
    around quarterly deadlines) gives correlated event risk.
  - Single-manager concentration: the paper's effect is driven by five
    managers, so the highrec leg's return depends heavily on a handful of
    funds' disclosure calendars.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our measured stats per mode vs the paper's alpha figures, both
    windows stated; no published CAGR/Sharpe exists)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Dual cash (Nov 20, 2026; runner trial, Nov-20 panel, 0 omitted):
    paper modes BIT-IDENTICAL before/after — highrec 10.04%/0.41/
    -58.90%, recognized 14.90%/0.62/-55.38%, control 11.14%/0.57/
    -37.76% (2013-08-14 -> 2026-10-14); twins — highrec_bil 10.06%/
    0.42/-58.90% (+0.02pp CAGR), recognized_bil 14.91%/0.62/-55.38%
    (+0.01pp), control_bil 11.14%/0.57/-37.76% (unchanged). Idle
    shares: highrec 2.12%, recognized 1.34%, control 0.12% of days.
  - 13F raw material: data/thirteenf_events.csv (new-position events),
    data/thirteenf_prices.parquet (daily closes),
    data/cusip_ticker_map.csv (CUSIP->ticker audit trail)
  - Builder: data/pull_13f.py (registered in data/ensure_cache.py)
  - Plots: plots/ (dashboard PNGs named by strategy)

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

from dataclasses import dataclass
from typing import Dict

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache

# Explicit data sources: only yahoo/fmp names reach the price loader.
# PIT-managed universe (disclosed tickers are event-driven/dynamic); the
# strategy self-loads its 13F events and price panel. BIL is the idle-cash
# role: the paper modes earn 0% on idle days (paper Figure IA.5 is flat
# there); the _bil twins load BIL prices from taa_prices.csv via
# ensure_cache (raises loudly if missing).
DATA_SOURCES = {
    "yahoo": ["BIL"],
    "fmp": [],
    "fred": [],
    "parquet": ["thirteenf_prices.parquet"],
    "csv": ["thirteenf_events.csv", "taa_prices.csv"],
}

# ============================================================
# BUFFETT EFFECT MODE REGISTRY
# ============================================================
# Each mode carries its own "tickers" dict (role -> actual ticker) per the
# standing ticker-role convention. The equity leg is event-driven (disclosed
# tickers from the 13F cache, owned point-in-time by this strategy); the
# only fixed role is cash for idle days.
BUFFETTEFFECT_MODE_REGISTRY: Dict[str, Dict] = {
    "buffetteffect_highrec": {
        "label": "Buffett Effect — High-Recognition Copy",
        "tickers": {"cash": "BIL"},
        "groups": ["highrec"],  # paper Table I ranks 1-12
        "holding_days": 63,
        "min_open": 5,
        "bil_cash": False,  # paper mode: idle days earn 0% (Figure IA.5 flat)
    },
    "buffetteffect_recognized": {
        "label": "Buffett Effect — All-Recognized Copy",
        "tickers": {"cash": "BIL"},
        "groups": ["highrec", "moderate"],  # paper Table I ranks 1-24
        "holding_days": 63,
        "min_open": 5,
        "bil_cash": False,  # paper mode: idle days earn 0% (Figure IA.5 flat)
    },
    "buffetteffect_control": {
        "label": "Buffett Effect — Control Copy",
        "tickers": {"cash": "BIL"},
        "groups": ["control"],  # paper Table II matched funds
        "holding_days": 63,
        "min_open": 5,
        "bil_cash": False,  # paper mode: idle days earn 0% (Figure IA.5 flat)
    },
    "buffetteffect_highrec_bil": {
        "label": "Buffett Effect — High-Recognition Copy (BIL cash)",
        "tickers": {"cash": "BIL"},
        "groups": ["highrec"],  # paper Table I ranks 1-12
        "holding_days": 63,
        "min_open": 5,
        "bil_cash": True,  # twin: idle days earn the 3-month T-bill rate via BIL
    },
    "buffetteffect_recognized_bil": {
        "label": "Buffett Effect — All-Recognized Copy (BIL cash)",
        "tickers": {"cash": "BIL"},
        "groups": ["highrec", "moderate"],  # paper Table I ranks 1-24
        "holding_days": 63,
        "min_open": 5,
        "bil_cash": True,  # twin: idle days earn the 3-month T-bill rate via BIL
    },
    "buffetteffect_control_bil": {
        "label": "Buffett Effect — Control Copy (BIL cash)",
        "tickers": {"cash": "BIL"},
        "groups": ["control"],  # paper Table II matched funds
        "holding_days": 63,
        "min_open": 5,
        "bil_cash": True,  # twin: idle days earn the 3-month T-bill rate via BIL
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "BuffettEffect": [
        "buffetteffect_highrec",
        "buffetteffect_recognized",
        "buffetteffect_control",
        "buffetteffect_highrec_bil",
        "buffetteffect_recognized_bil",
        "buffetteffect_control_bil",
    ]
}


@dataclass
class BuffettEffectResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    n_events: int = 0
    n_tickers: int = 0


class BuffettEffect(Algo):
    """Calendar-time 13F copy portfolio (Smolinski & Saridevi 2026).

    PIT_MANAGED_UNIVERSE: the strategy owns its point-in-time universe —
    disclosed tickers from the 13F cache — so the runner must not apply the
    common-valid-period filter. run() ignores the passed panel and loads its
    own from the cache (ensure_cache builds it on first use via
    data/pull_13f.py).
    """

    PIT_MANAGED_UNIVERSE = True

    def __init__(self, mode: str = "buffetteffect_highrec", **kwargs):
        super().__init__(min_history_days=0, **kwargs)
        key = mode.lower()
        if key not in BUFFETTEFFECT_MODE_REGISTRY:
            raise ValueError(f"Unknown BuffettEffect registry mode: {mode}")
        cfg = BUFFETTEFFECT_MODE_REGISTRY[key]
        self.mode = key
        self.name = cfg["label"]
        self.cash_ticker = cfg["tickers"]["cash"]
        self.groups = list(cfg["groups"])
        self.holding_days = int(cfg["holding_days"])
        self.min_open = int(cfg["min_open"])
        self.bil_cash = bool(cfg.get("bil_cash", False))

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "BuffettEffect":
        return cls(mode=mode, **kwargs)

    # -- data ---------------------------------------------------------
    @staticmethod
    def _load_cache():
        ev_path = ensure_cache("thirteenf_events.csv")
        px_path = ensure_cache("thirteenf_prices.parquet")
        events = pd.read_csv(ev_path, parse_dates=["filing_date"])
        prices = pd.read_parquet(px_path).sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        return events, prices

    @staticmethod
    def _load_bil_returns(idx):
        """Daily BIL returns aligned to ``idx`` (raises loudly if missing).

        BIL (3-month T-bill ETF, first valid 2007-05-30) is the idle-cash
        leg of the ``_bil`` twins (Nov 20, 2026, library cash principle).
        Loaded from the shared taa_prices.csv panel via ensure_cache —
        the same single source for standalone and runner runs.
        """
        path = ensure_cache("taa_prices.csv")
        px = pd.read_csv(path, index_col=0, parse_dates=True)
        if "BIL" not in px.columns:
            raise RuntimeError(f"BIL missing from taa_prices.csv ({path}) — cash leg cannot earn T-bills")
        bil = px["BIL"].astype(float).sort_index()
        bil = bil.reindex(pd.to_datetime(idx), method="ffill")
        if bil.isna().all():
            raise RuntimeError(f"BIL has no valid prices over the buffetteffect window ({path})")
        rets = bil.pct_change(fill_method=None).fillna(0.0)
        if (rets.loc[bil.notna()] == 0.0).all():
            raise RuntimeError("BIL returns are all zero over the buffetteffect window — cash leg not earning")
        return rets

    def _build_windows(self, events: pd.DataFrame, prices: pd.DataFrame):
        """Map (filing_date, ticker) events to (entry, exit, ticker) windows.

        Entry: first trading day strictly after the filing date (paper
        convention — no lookahead; the filing is public on filing_date).
        Exit: entry + holding_days trading days.

        RECORDING (Nov 17, 2026 fix): the returned window is the B-recording
        window, shifted one trading day EARLIER than the holding window.
        Under Convention A the runner earns B[t] on day t+1, so recording
        the position from the trading day before entry makes it held during
        entry .. entry+H-1 exactly as documented — the entry day's move is
        earned (the paper's headline convention). Before this fix the
        window was recorded on the entry day itself, so positions
        effectively entered at the entry day's close and missed the
        entry-day move — the paper's delayed-entry variant, contradicting
        deviation (3) in the SOURCE block.
        """
        ev = events[events["group"].isin(self.groups)].copy()
        ev = ev[ev["ticker"].isin(prices.columns)]
        trading = prices.index
        wins = []
        for filing, ticker in zip(ev["filing_date"], ev["ticker"], strict=True):
            pos = trading.searchsorted(pd.Timestamp(filing).normalize() + pd.Timedelta(days=1))
            if pos >= len(trading):
                continue
            rec_start = trading[max(pos - 1, 0)]
            rec_end = trading[min(pos + self.holding_days - 2, len(trading) - 1)]
            wins.append((rec_start, rec_end, ticker))
        return wins

    # -- run ----------------------------------------------------------
    def run(self, S=None, n_jobs=1, log_progress=True) -> BuffettEffectResults:
        events, prices = self._load_cache()
        wins = self._build_windows(events, prices)

        idx = prices.index
        tickers = sorted({w[2] for w in wins})
        if not tickers:
            raise ValueError(f"no {self.groups} events with price data")

        B = pd.DataFrame(0.0, index=idx, columns=tickers)
        for entry, exit_, ticker in wins:
            B.loc[entry:exit_, ticker] = 1.0
        n_open = B.sum(axis=1)
        # paper: portfolio days require >= min_open open positions
        investable = n_open >= self.min_open
        B = B.div(n_open.replace(0, np.nan), axis=0).fillna(0.0)
        B = B.where(investable, 0.0)

        # never emit weights before the first event can trade (no warmup fill)
        held = B.abs().sum(axis=1).gt(1e-12)
        if held.any():
            B = B.loc[held.idxmax() :]
        px = prices.loc[B.index, tickers].replace(0, np.nan).ffill()
        X = px.pct_change(fill_method=None).add(1.0).fillna(1.0)

        if self.bil_cash:
            # _bil twin: the uninvested remainder is an explicit cash
            # position earning the 3-month T-bill rate via BIL. The
            # column is named TBILL, NOT BIL: the 13F universe is
            # dynamic and can itself contain BIL shares (the control leg
            # does — a disclosed BIL position), so a "BIL" cash column
            # would overwrite that stock's weights/relatives. X["TBILL"]
            # carries BIL's daily returns; the stock BIL column (when
            # present) keeps its own 13F price relatives untouched.
            # Paper modes leave B/X stock-only (B=0 on idle days -> 0%).
            B["TBILL"] = 1.0 - B.sum(axis=1)
            X["TBILL"] = 1.0 + self._load_bil_returns(B.index)

        port = (B.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return BuffettEffectResults(B=B, X=X, equity=equity, n_events=len(wins), n_tickers=len(tickers))


__all__ = ["BuffettEffect", "BUFFETTEFFECT_MODE_REGISTRY", "BuffettEffectResults"]


if __name__ == "__main__":
    from utils_plotting import compute_stats

    for _mode in BUFFETTEFFECT_MODE_REGISTRY:
        algo = BuffettEffect.from_registry(_mode)
        res = algo.run(None)
        rets = (res.B.shift(1) * (res.X - 1.0)).sum(axis=1).dropna()
        eq = (1 + rets).cumprod()
        st = compute_stats(eq, _mode)
        print(
            f"{_mode}: events={res.n_events} tickers={res.n_tickers} "
            f"{eq.index[0].date()}->{eq.index[-1].date()} "
            f"CAGR={st['CAGR']:.2%} Sharpe={st['Sharpe']:.2f} "
            f"MaxDD={st['MaxDD']:.2%}"
        )
