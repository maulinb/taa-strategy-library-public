#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dual Momentum Allocation Between Physical Gold and Bitcoin ("Digital Gold").

SOURCE:
  - Paper/site: Radovan Vojtko & Cyril Dujava (Quantpedia), "Dual Momentum
    Allocation Between Physical Gold and Bitcoin (Digital Gold)" (6 May 2026)
  - URL: https://quantpedia.com/dual-momentum-allocation-between-physical-gold-and-bitcoin-digital-gold/
  - Saved: docs/literature/web/goldbtc-dualmom-quantpedia/paper-page.pdf (PDF snapshot, 2026-10-17)
  - Status: implemented from the public rules as stated in the article
    (labeled reconstruction of a practitioner research note, not a
    peer-reviewed paper)
  - What we implemented: Antonacci-style dual momentum on GLD vs BTC-USD —
    weekly rebalance at Wednesday's close; relative momentum picks the
    stronger leg over the lookback; absolute filter sends the sleeve to
    cash when the winner's trailing return is negative; 8-week headline
    mode plus the 4/8/12-week signal-average composite with a 20%
    volatility cap.
  - Our deviations:
    D1: BTC data is BTC-USD daily closes (Yahoo) session-aligned to GLD's
        NYSE calendar; the paper resampled Bitfinex hourly BTC to GLD
        closing timestamps.
    D2: Weekday-only calendar (the library runner drops weekend bars);
        the paper's Wednesday-close logic is replicated as "last bar on
        or before Wednesday".
    D3: The 20% vol cap on the composite is our implementation of the
        paper's "20% volatility cap": scale = min(1, 0.20 / trailing
        26-week annualized vol). The article does not spell out the
        scaling mechanics.
    D4: No transaction costs modeled (paper likewise reports gross).
    D5: Cash leg = BIL (3-month T-bill rate). The article's absolute
        filter parks the sleeve in cash; the original build left the
        unallocated weight earning 0% (no cash column at all — the
        runner's flat-1.0 CASH synthesis applied). Fixed Nov 2026 per
        the library cash-leg principle: every cash leg earns the
        3-month Treasury rate. The vol-cap scale-down remainder also
        sits in BIL now.
  - Validation: see WHERE TO FIND RESULTS.

Created on Sun Oct 11 2026

CITATIONS:
  - Vojtko, R. & Dujava, C. (2026), Quantpedia own-research note (URL above).

ASSUMPTIONS / DEVIATIONS:
  - Momentum = trailing total return over the lookback (n weekly bars).
  - Relative winner = higher trailing return; ties go to gold.
  - Absolute filter: winner's trailing return < 0 -> 100% BIL
    (3-month T-bill rate). With a two-asset universe this is
    identical to "cash when both lookbacks print negative".
  - Wednesday close = last available bar on or before Wednesday
    (holiday-safe). Decision-date weights; the runner shifts by 1, so
    positions take effect the next trading day (no lookahead).

ALGORITHM INTUITION:
  Gold and Bitcoin are competing "stores of value" whose leadership
  rotates with the macro regime (debasement fear, liquidity, risk
  appetite). Relative momentum rides whichever store of value the
  market currently prefers; the absolute filter steps aside to
  T-bills (BIL) when both are falling — the classic Antonacci
  dual-momentum bet that trends persist but broad drawdowns should
  not be ridden.

WHEN IT WORKS:
  Clean leadership regimes: Bitcoin manias (2020-21, 2024-25) and
  gold flights (2022, 2025), with the absolute filter dodging joint
  selloffs. Weekly cadence is fast enough for crypto regime flips.

WHEN IT DOESN'T:
  Violent whipsaws where leadership flips faster than weekly (both
  legs alternating weekly gains/losses); joint grind-downs where the
  filter triggers late; BTC-specific crashes faster than one week.

PAPER-UNIQUE ITEMS:
  - Wednesday-close weekly rebalance (chosen to minimize holiday
    artifacts vs Monday/Friday).
  - Antonacci relative-plus-absolute momentum on exactly two tickers
    (GLD vs BTC).
  - Published peak is the single best of ten tested lookbacks (8-week);
    the robust alternative is the 4/8/12-week composite with a 20% vol
    cap.

DRAWDOWN ANATOMY:
  - 8-week headline: -43.94% max drawdown (Dec 2018-Apr 2026). Mechanism:
    the absolute filter cannot react within a week to a joint
    waterfall (e.g., BTC-led liquidation weeks where GLD also sags),
    and failed leadership flips whipsaw the weekly rebalance. [from source]
  - Benchmark context (same window): BTC buy-and-hold -77.49%,
    GLD -20.71%, 50/50 -50.99%. [from source]
  - Composite (vol-capped): -12.27% — the cap, not the signal, does
    most of the drawdown work. [from source]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search for this filename —
    has our result vs the source's claimed result, both windows stated)
  - Full library run: data/final_summary_report.csv (CAGR/Sharpe/MaxDD
    across all strategies, same window)
  - Strategy-specific: none — see paper map and full library run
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

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BTC-USD", "GLD", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": [],
}

# ============================================================
# GOLD-vs-BITCOIN DUAL MOMENTUM MODE REGISTRY
# ============================================================
_GB_TICKERS = {
    "gold": "GLD",  # physical gold leg
    "crypto": "BTC-USD",  # digital gold leg
    # Cash leg earns the 3-month Treasury rate via BIL (Nov 2026 cash-leg
    # fix; was synthetic "CASH" earning 0% — the runner synthesizes a
    # flat-1.0 series for CASH, so the absolute filter's cash months and
    # the vol-cap remainder earned nothing).
    "cash": "BIL",  # absolute-filter fallback; earns BIL (3m T-bill rate)
}

GOLDBTC_DUALMOM_MODE_REGISTRY: Dict[str, Dict] = {
    "gb_4w": {
        "label": "Gold/BTC Dual Momentum (4w)",
        "tickers": dict(_GB_TICKERS),
        "lookbacks": [4],
        "vol_cap": None,
        "citation": ("Vojtko & Dujava/Quantpedia 2026: 4-week lookback sleeve of the published composite"),
    },
    "gb_8w": {
        "label": "Gold/BTC Dual Momentum (8w)",
        "tickers": dict(_GB_TICKERS),
        "lookbacks": [8],
        "vol_cap": None,
        "citation": (
            "Vojtko & Dujava/Quantpedia 2026: 8-week headline; "
            "published 79.91% CAGR / 1.64 Sharpe / -43.94% MaxDD, "
            "Dec 2018-Apr 2026"
        ),
    },
    "gb_12w": {
        "label": "Gold/BTC Dual Momentum (12w)",
        "tickers": dict(_GB_TICKERS),
        "lookbacks": [12],
        "vol_cap": None,
        "citation": ("Vojtko & Dujava/Quantpedia 2026: 12-week lookback sleeve of the published composite"),
    },
    "gb_comp_4812": {
        "label": "Gold/BTC Dual Momentum (4/8/12w composite, 20% vol cap)",
        "tickers": dict(_GB_TICKERS),
        "lookbacks": [4, 8, 12],
        "vol_cap": 0.20,
        "citation": (
            "Vojtko & Dujava/Quantpedia 2026: signal-average of "
            "4/8/12w with 20% vol cap; published 12.01% CAGR / "
            "1.37 Sharpe / -12.27% MaxDD, Dec 2018-Apr 2026"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GoldBtcDualMomentum": ["gb_4w", "gb_8w", "gb_12w", "gb_comp_4812"]}


@dataclass
class GoldBtcDualMomResults:
    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series


class GoldBtcDualMomentum(Algo):
    """Weekly Antonacci-style dual momentum: GLD vs BTC-USD vs cash."""

    VOL_WINDOW_WEEKS = 26  # trailing window for the vol-cap scaler

    def __init__(self, tickers=None, lookbacks=None, vol_cap=None, name="GoldBtcDualMomentum", **kwargs):
        cfg = dict(tickers or _GB_TICKERS)
        max_lb = max(lookbacks or [8])
        super().__init__(min_history_days=(max_lb + self.VOL_WINDOW_WEEKS) * 7, **kwargs)
        self.config = {"tickers": cfg}
        self.lookbacks = list(lookbacks or [8])
        self.vol_cap = vol_cap
        self.name = name

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "GoldBtcDualMomentum":
        key = mode.lower()
        if key not in GOLDBTC_DUALMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown GoldBtcDualMomentum mode: {mode}")
        cfg = {k: v for k, v in GOLDBTC_DUALMOM_MODE_REGISTRY[key].items() if k != "citation"}
        label = cfg.pop("label")
        tickers = kwargs.pop("tickers", cfg.pop("tickers"))
        return cls(tickers=tickers, name=label, **cfg, **kwargs)

    def required_tickers(self) -> List[str]:
        t = self.config["tickers"]
        return [t["gold"], t["crypto"], t["cash"]]

    @staticmethod
    def _wednesday_closes(prices: pd.DataFrame) -> pd.DataFrame:
        """Last bar on or before each Wednesday (holiday-safe)."""
        return prices.resample("W-WED").last().dropna(how="all")

    def _sleeve_weights(self, wc: pd.DataFrame, gold: str, crypto: str, n: int) -> pd.DataFrame:
        """100% gold / 100% crypto / cash per Antonacci dual momentum."""
        w = pd.DataFrame(0.0, index=wc.index, columns=[gold, crypto])
        ret_g = wc[gold] / wc[gold].shift(n) - 1.0
        ret_c = wc[crypto] / wc[crypto].shift(n) - 1.0
        valid = ret_g.notna() & ret_c.notna()
        hold_gold = valid & (ret_g >= ret_c) & (ret_g >= 0)
        hold_crypto = valid & (ret_c > ret_g) & (ret_c >= 0)
        w.loc[hold_gold, gold] = 1.0
        w.loc[hold_crypto, crypto] = 1.0
        return w

    def run(self, price_df: pd.DataFrame) -> GoldBtcDualMomResults:
        t = self.config["tickers"]
        gold, crypto, cash = t["gold"], t["crypto"], t["cash"]
        cols = [c for c in (gold, crypto, cash) if c in price_df.columns]
        if len(cols) < 3:
            raise ValueError(f"Need {gold}, {crypto} and {cash} in price data")
        prices = price_df[cols].sort_index()
        prices = prices[~prices.index.duplicated(keep="first")]
        prices = prices.replace(0, np.nan).ffill()
        X = prices.pct_change().add(1.0).fillna(1.0)

        wc = self._wednesday_closes(prices[[gold, crypto]])
        w_wk = pd.DataFrame(0.0, index=wc.index, columns=[gold, crypto])
        for n in self.lookbacks:
            w_wk += self._sleeve_weights(wc, gold, crypto, n)
        w_wk /= len(self.lookbacks)

        if self.vol_cap is not None:
            # Scale the composite to the vol cap using trailing realized vol.
            wk_rets = (w_wk.shift(1) * (wc[[gold, crypto]].pct_change().fillna(0.0))).sum(axis=1)
            trail_vol = wk_rets.rolling(self.VOL_WINDOW_WEEKS, min_periods=self.VOL_WINDOW_WEEKS).std() * np.sqrt(52)
            scale = (self.vol_cap / trail_vol).clip(upper=1.0)
            w_wk = w_wk.mul(scale, axis=0).fillna(0.0)
            vol_defined = trail_vol.notna()
        else:
            vol_defined = pd.Series(True, index=wc.index)

        # Map Wednesday decisions to daily (decision-date convention).
        B = w_wk.reindex(prices.index, method="ffill").fillna(0.0)

        # Cash leg (Nov 2026 fix): every unallocated dollar — the
        # absolute filter's cash months plus the vol-cap scale-down
        # remainder — sits in BIL and earns the 3-month T-bill rate.
        # Previously the sleeve weights summed to < 1 with the remainder
        # implicitly earning 0% (no cash column existed at all).
        B[cash] = (1.0 - B[[gold, crypto]].sum(axis=1)).clip(lower=0.0)
        B = B[[gold, crypto, cash]]

        # Never emit weights before the signal is defined: first Wednesday
        # with a defined sleeve signal for EVERY lookback (AND, not OR — the
        # old OR let the composite run 1/3- and 2/3-invested while the 8w/12w
        # legs were still NaN), and with a defined vol scaler when capped.
        sig_defined = pd.Series(True, index=wc.index)
        for n in self.lookbacks:
            sig_defined &= (wc[gold] / wc[gold].shift(n)).notna() & (wc[crypto] / wc[crypto].shift(n)).notna()
        sig_defined &= vol_defined.reindex(wc.index).fillna(False)
        if sig_defined.any():
            first = sig_defined.idxmax()
            B = B.loc[B.index >= first]
            X = X.loc[X.index >= first]

        port = (B.shift(1) * (X - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return GoldBtcDualMomResults(B=B, X=X, equity=equity)


__all__ = ["GoldBtcDualMomentum", "GOLDBTC_DUALMOM_MODE_REGISTRY", "GoldBtcDualMomResults"]


# ============================================================
if __name__ == "__main__":
    for _smoke_mode in GOLDBTC_DUALMOM_MODE_REGISTRY:
        _smoke_algo = GoldBtcDualMomentum.from_registry(_smoke_mode)
        print(f"constructed OK: {_smoke_mode} -> {type(_smoke_algo).__name__}")
