#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TradeQuantiX "ETF Diversifier" — cross-asset-class momentum rotation.

Part 4 of the TradeQuantiX "Momentum Mini-Portfolio" series: a daily
long-only system that rotates across 7 asset classes (intl stocks,
sectors, bonds, commodities, metals, currency, crypto) using 20 ETFs,
ranked on volatility-normalized (risk-adjusted) momentum.

DAILY RULES (as specified in the article):
  1. Liquidity screen: 20-trading-day average dollar volume >= $2M.
  2. Price above its own 200-day SMA.
  3. Positive momentum score.
     Momentum score = 252-trading-day total return / annualized 252-day
     realized volatility. DOCUMENTED INFERENCE: the article says only
     "ranks on returns normalized by volatility" without a window; 252
     trading days (12m) is the standard choice and is OUR assumption.
  4. Rank passers on the momentum score; hold up to 6.
     Enter when ranked in the top 6 AND a slot is free; fewer than 6
     qualifiers -> remainder sits in cash.
  5. Exit a position when: rank drops past 9 (ranks 7-9 are the hold
     buffer), close falls below the 200DMA, momentum score goes
     negative, or the liquidity screen fails.
  6. Minimum 25-trading-day holding period after entry (exit signals
     are ignored until 25 trading days after the entry signal day).
  7. Inverse-volatility position sizing (weights proportional to 1/vol
     using the same 252d vol); resize the book when a position drifts
     more than 10% (relative) from its target allocation.
  8. Signals evaluated daily at the close; trades act on the next
     close (t+1) — implemented via the runner's B.shift(1) convention.
  9. Max exposure 100%: target weights are normalized across held
     positions to sum to 1.0. DOCUMENTED DEVIATION: the author admits
     his published backtest sat at ~85% max exposure because he forgot
     to scale to 100%; ours follows the stated intent, so expect
     slightly higher CAGR and slightly deeper drawdown than published.

MODES:
  - tqxdiversifier_full: the paper 20-ETF spec (incl. GBTC, ETHE).
  - tqxdiversifier_nocrypto: drops GBTC/ETHE (the author's own
    robustness test showed crypto is not carrying the backtest —
    removing either crypto ETF raises return slightly). This mode also
    gives a clean non-crypto variant per the standing rule that
    standalone crypto builds stay held for explicit approval.

Created Oct 13 2026.

SOURCE:
  - Paper/site: TradeQuantiX newsletter, "Momentum Mini-Portfolio
    Development - Part 4: ETF Diversifier" (Oct 2026)
    https://www.tradequantixnewsletter.com/p/momentum-mini-portfolio-development-e1e
    - Status: verified replication of the stated rules (no in-sample /
      out-of-sample split in the source; validation relies on the
      author's robustness tests, which we mirror qualitatively).
    - What we implemented: the full 10-rule daily system above, both
      modes, t+1 execution, no warmup zero-filling.
    - Our deviations:
      (a) momentum-score window (252d total return / 252d ann. vol) is
          our inference — the article only says "returns normalized by
          volatility";
      (b) max exposure scaled to 100% (author's published run was
          ~85% by his own admission — an implementation mistake);
      (c) ranking is computed across all ETFs with a valid score
          (reconciling rule 5 "rank the ETFs that pass the screens"
          with the article's GLD chart, which shows rank vs all 19
          other ETFs); screens gate entry, the 7-9 band is the hold
          buffer;
      (d) idle cash earns 0% (runner measures price return only);
      (e) 25-day hold counted in trading days from the entry signal
          day; resize trigger is relative drift > 10% vs the target
          set at the last rebalance.
    - Validation: see WHERE TO FIND RESULTS. Published (2008->Oct
      2026, author's ~85%-exposure run): ~4.5% CAGR / 0.76 Sharpe /
      ~11% MaxDD / 2 down years in 19 (2015, 2018).

ALGORITHM INTUITION:
  Cross-sectional momentum across asset classes, risk-adjusted so a
  30%-vol crypto position and a 5%-vol Treasury position compete on
  equal footing. The 200DMA + positive-score + liquidity screens keep
  the book in assets that are actually trending; the rank 7-9 hold
  buffer, 25-day minimum hold, and 10%-drift resize band all exist to
  stop whipsaw from churning the portfolio. Inverse-vol sizing makes
  each sleeve contribute comparably to portfolio volatility. The bet:
  asset-class trends persist for months, and rotating into whichever
  classes are trending diversifies an equity-heavy momentum portfolio.

WHEN IT WORKS:
  Sustained multi-month asset-class trends (commodity bull markets,
  long bond rallies, metals runs, strong-dollar regimes) — the system
  concentrates in whatever is working and sits in cash otherwise.

WHEN IT DOESN'T:
  Correlated cross-asset selloffs where every sleeve fails the 200DMA
  screen at once (the book goes to cash, which protects capital but
  earns nothing here); choppy range-bound years where trends start
  and reverse inside the 25-day hold (2015 and 2018, the author's two
  down years); fast V-shaped reversals where the rank buffer and
  minimum hold delay the exit.

PAPER-UNIQUE ITEMS:
  - 20-ETF universe across 7 asset classes, deliberately excluding
    SPY/QQQ-style US beta (EFA/IEV/EWJ/INDA, XLE/XLU/VNQ, TLT/IEF/
    LQD/CWB/PFF, DBC/USO/DBA, GLD/SLV, UUP, GBTC/ETHE).
  - Volatility-normalized momentum ranking (the first three systems
    in the series rank on raw return).
  - $2M/day average-dollar-volume liquidity screen (20-day average).
  - Top-6 entry / rank-9 exit with a 7-9 hold buffer.
  - 25-trading-day minimum holding period.
  - Inverse-volatility sizing with a 10% relative-drift resize band.
  - Daily signal evaluation with next-close execution.

DRAWDOWN ANATOMY:
  (measured on our 100%-exposure replication, 2008-01-02 -> 2026-10-13;
  author's published figures in parentheses: ~11% MaxDD, 2 down years
  in 19 — 2015 and 2018)
  - Jun 2022 -> Oct 2023, -17.7% (worst): joint bond/commodity
    drawdown — the 200DMA screen pushed the book toward cash/UUP while
    few sleeves trended; recovered Sep 2024 (~2y underwater). The
    author's ~85%-exposure run shows a shallower version of the same
    episode.
  - Jul 2008 -> Oct 2008, -16.0%: GFC deleveraging hit even the
    defensive sleeves briefly (credit/LQD, commodities); the book was
    in IEF/TLT/UUP/GLD by Oct 2008 and recovered by Sep 2010.
  - Jan 2018 -> Jan 2019, -12.4%: cross-asset risk-off (one of the
    author's two down years); recovered Aug 2019.
  - 2015 (-2.3%) and 2016 (-1.5%): the author's worst stretch (no new
    high until Aug 2017) — trend breakdown with whipsaws inside the
    hold buffer; shallower in our run than his, likely a momentum-
    window artifact (see validation notes).
  All episodes observed in-sample (no OOS split in the source either);
  regime notes above are observed, mechanism notes are inferred from
  the rules.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for
    strategy_tqxdiversifier.py — has our result vs the source's
    claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none yet — see paper map and full library run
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
from typing import Dict, List

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache

# Explicit data sources: only yahoo/fmp names reach the price loader.
# The volume panel (liquidity screen) comes from tqxdiv_ohlcv.parquet.
DATA_SOURCES = {
    "yahoo": [
        "EFA",
        "IEV",
        "EWJ",
        "INDA",
        "XLE",
        "XLU",
        "VNQ",
        "TLT",
        "IEF",
        "LQD",
        "CWB",
        "PFF",
        "DBC",
        "USO",
        "DBA",
        "GLD",
        "SLV",
        "UUP",
        "GBTC",
        "ETHE",
    ],
    "fmp": [],
    "fred": [],
    "parquet": ["tqxdiv_ohlcv.parquet"],
    "csv": [],
}

# ============================================================
# TQX DIVERSIFIER MODE REGISTRY
# ============================================================
_FULL_UNIVERSE = [
    "EFA",
    "IEV",
    "EWJ",
    "INDA",
    "XLE",
    "XLU",
    "VNQ",
    "TLT",
    "IEF",
    "LQD",
    "CWB",
    "PFF",
    "DBC",
    "USO",
    "DBA",
    "GLD",
    "SLV",
    "UUP",
    "GBTC",
    "ETHE",
]

TQXDIV_MODE_REGISTRY: Dict[str, Dict] = {
    "tqxdiversifier_full": {
        "label": "TQX ETF Diversifier — Full 20-ETF",
        # per-algorithm ticker roles (never global aliases)
        "tickers": {
            "universe": list(_FULL_UNIVERSE),
            # Idle cash earns 0% in the price-return framework (same
            # convention as strategy_rsi2.py); BIL names the intended
            # live-trading cash vehicle for this algorithm.
            "cash": "BIL",
        },
        "max_positions": 6,
        "entry_rank": 6,
        "exit_rank": 9,  # rank > 9 exits; 7-9 is the hold buffer
        "min_hold_days": 25,  # trading days after the entry signal day
        "sma_period": 200,
        "mom_window": 252,  # DOCUMENTED INFERENCE (see docstring)
        "liq_window": 20,  # trading-day avg dollar volume window
        "min_dollar_volume": 2_000_000,
        "resize_drift": 0.10,  # relative drift vs target -> resize
    },
    "tqxdiversifier_nocrypto": {
        "label": "TQX ETF Diversifier — No Crypto (18-ETF)",
        "tickers": {
            "universe": [t for t in _FULL_UNIVERSE if t not in ("GBTC", "ETHE")],
            "cash": "BIL",
        },
        "max_positions": 6,
        "entry_rank": 6,
        "exit_rank": 9,
        "min_hold_days": 25,
        "sma_period": 200,
        "mom_window": 252,
        "liq_window": 20,
        "min_dollar_volume": 2_000_000,
        "resize_drift": 0.10,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TQXDiversifier": ["tqxdiversifier_full", "tqxdiversifier_nocrypto"]}


# ============================================================
# DATA LOADING (volume panel for the liquidity screen)
# ============================================================
_panel_cache: Dict[str, pd.DataFrame] = {}


def _load_volume_panel():
    """Return (raw_close, volume) DataFrames for the 20-ETF universe.

    Closes from FMP are UNADJUSTED — used here only for the
    20-day average dollar-volume screen (raw close x volume).
    Signals/returns use the runner's adjusted-close price panel.
    """
    if "panel" in _panel_cache:
        return _panel_cache["panel"]
    path = ensure_cache("tqxdiv_ohlcv.parquet")
    o = pd.read_parquet(path).sort_index()
    o.columns = pd.MultiIndex.from_tuples(
        [(f, c.replace(".", "-")) for f, c in o.columns],
        names=o.columns.names,
    )
    _panel_cache["panel"] = (o["Close"], o["Volume"])
    return _panel_cache["panel"]


@dataclass
class TQXDivResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class TQXDiversifier(Algo):
    """TradeQuantiX ETF Diversifier — daily cross-asset momentum rotation."""

    def __init__(
        self,
        tickers=None,
        max_positions=6,
        entry_rank=6,
        exit_rank=9,
        min_hold_days=25,
        sma_period=200,
        mom_window=252,
        liq_window=20,
        min_dollar_volume=2_000_000,
        resize_drift=0.10,
        name="TQXDiversifier",
        **kwargs,
    ):
        # 252d momentum + 200d SMA warmup before any signal is possible
        super().__init__(min_history_days=mom_window + 5, **kwargs)
        cfg = TQXDIV_MODE_REGISTRY["tqxdiversifier_full"]
        roles = tickers or cfg["tickers"]
        self.universe = list(roles["universe"])
        self.cash_ticker = roles.get("cash", "BIL")
        self.max_positions = int(max_positions if max_positions is not None else cfg["max_positions"])
        self.entry_rank = int(entry_rank if entry_rank is not None else cfg["entry_rank"])
        self.exit_rank = int(exit_rank if exit_rank is not None else cfg["exit_rank"])
        self.min_hold_days = int(min_hold_days if min_hold_days is not None else cfg["min_hold_days"])
        self.sma_period = int(sma_period or cfg["sma_period"])
        self.mom_window = int(mom_window or cfg["mom_window"])
        self.liq_window = int(liq_window or cfg["liq_window"])
        self.min_dollar_volume = float(min_dollar_volume or cfg["min_dollar_volume"])
        self.resize_drift = float(resize_drift or cfg["resize_drift"])
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "TQXDiversifier":
        key = mode.lower()
        if key not in TQXDIV_MODE_REGISTRY:
            raise ValueError(f"Unknown TQXDiversifier registry mode: {mode}")
        cfg = TQXDIV_MODE_REGISTRY[key].copy()
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        return list(self.universe)

    # ----------------------------------------------------------
    # indicator engine
    # ----------------------------------------------------------
    def _indicators(self, prices: pd.DataFrame):
        w = self.mom_window
        sma = prices.rolling(self.sma_period).mean()
        tot_ret = prices / prices.shift(w) - 1.0
        vol = np.log(prices / prices.shift(1)).rolling(w).std() * np.sqrt(252.0)
        vol = vol.where(vol > 0)  # flat line -> no score
        score = tot_ret / vol
        rank = score.rank(axis=1, ascending=False, method="min")

        raw_close, volume = _load_volume_panel()
        # 20-TRADING-day average dollar volume, computed on the native
        # trading-day panel BEFORE aligning to the price panel (a
        # calendar-day reindex first would inject weekend NaNs and poison
        # the rolling window).
        dvol_native = (raw_close * volume).rolling(self.liq_window).mean()
        dollar_vol = dvol_native.reindex(prices.index)
        dollar_vol = dollar_vol.reindex(columns=prices.columns)

        data_ok = score.notna() & sma.notna() & dollar_vol.notna()
        eligible = data_ok & (dollar_vol >= self.min_dollar_volume) & (prices > sma) & (score > 0)
        return score, rank, vol, eligible

    # ----------------------------------------------------------
    # main loop
    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame) -> TQXDivResults:
        cols = [t for t in self.universe if t in price_df.columns]
        if len(cols) < 2:
            raise ValueError(f"Need >=2 of {self.universe} in price data, found {cols}")
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        # The shared price CSV carries stray weekend rows after 2014-09-20
        # (a past Yahoo merge artifact); the library runner always filters
        # to weekdays before calling run() (run_all_strategies.py). Do the
        # same here so the "252-day"/"200-day" windows are true trading
        # days and the volume panel aligns — no-op when already filtered.
        prices = prices[prices.index.dayofweek < 5]
        prices = prices.replace(0, np.nan).ffill()
        # PIT: leading NaNs (pre-inception) stay NaN — no forward tricks.

        score, rank, vol, eligible = self._indicators(prices)
        idx = prices.index
        rets = prices.pct_change()

        B = pd.DataFrame(0.0, index=idx, columns=cols)
        held: Dict[str, int] = {}  # ticker -> entry signal index
        target_w: Dict[str, float] = {}  # ticker -> target weight @ rebalance
        w_held = pd.Series(0.0, index=cols)  # weights held during [prev, t]

        def inv_vol_weights(tickers_now, i):
            v = vol.iloc[i][tickers_now]
            iv = 1.0 / v.replace(0, np.nan)
            iv = iv.fillna(0.0)
            s = iv.sum()
            if s <= 0:
                return pd.Series(1.0 / len(tickers_now), index=tickers_now)
            return iv / s

        for i in range(len(idx)):
            r = rets.iloc[i].fillna(0.0)
            # drift actual weights to the close before any action today
            port_r = float((w_held * r).sum())
            w_now = w_held * (1.0 + r) / (1.0 + port_r) if (1.0 + port_r) != 0 else w_held.copy()

            # ---- exits (respect the 25-trading-day minimum hold) ----
            exited = False
            for h in list(held):
                if i - held[h] < self.min_hold_days:
                    continue
                rk = rank.iloc[i].get(h, np.nan)
                if pd.isna(rk) or rk > self.exit_rank or not bool(eligible.iloc[i].get(h, False)):
                    del held[h]
                    exited = True

            # ---- entries: eligible, rank <= 6, free slot, best rank first --
            if len(held) < self.max_positions:
                cands = [
                    t
                    for t in cols
                    if t not in held
                    and bool(eligible.iloc[i].get(t, False))
                    and rank.iloc[i].get(t, np.inf) <= self.entry_rank
                ]
                cands.sort(key=lambda t: rank.iloc[i][t])
                for t in cands[: self.max_positions - len(held)]:
                    held[t] = i

            if held and (exited or len(held) != len(target_w) or set(held) != set(target_w)):
                # entries/exits (or first fill) -> rebalance to targets
                tw = inv_vol_weights(list(held), i)
                target_w = tw.to_dict()
                w_t = pd.Series(0.0, index=cols)
                w_t[tw.index] = tw.values
                B.iloc[i] = w_t
            elif held:
                # no rotation: resize only if a position drifted > 10%
                # (relative) from its target allocation
                tw_now = inv_vol_weights(list(held), i)
                tgt = pd.Series(target_w).reindex(list(held)).fillna(0.0)
                drift = ((w_now[list(held)] - tgt).abs() / tgt.replace(0, np.nan)).fillna(0.0)
                if bool((drift > self.resize_drift).any()):
                    target_w = tw_now.to_dict()
                    w_t = pd.Series(0.0, index=cols)
                    w_t[tw_now.index] = tw_now.values
                    B.iloc[i] = w_t
                else:
                    B.iloc[i] = w_now
            # else: all cash -> B row stays 0

            w_held = B.iloc[i]

        X = prices.pct_change().add(1.0).fillna(1.0)

        # --- trim leading no-position period (never emit pre-data weights) --
        active = B.abs().sum(axis=1) > 1e-12
        if active.any():
            first = active.idxmax()
            B = B.loc[first:]
            X = X.loc[first:]

        port = (B.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return TQXDivResults(B=B, X=X, equity=equity)


__all__ = ["TQXDiversifier", "TQXDIV_MODE_REGISTRY", "TQXDivResults"]

# ============================================================
if __name__ == "__main__":
    for _smoke_mode in TQXDIV_MODE_REGISTRY:
        _smoke_algo = TQXDiversifier.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
