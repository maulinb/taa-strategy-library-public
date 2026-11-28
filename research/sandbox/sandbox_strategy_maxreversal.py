#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Chen, Cohen, Liang & Sun (2025), "Maxing out short-term reversals
    in weekly stock returns", Journal of Empirical Finance, vol. 82 (2025);
    SSRN 4622831 (Feb 2025).
    https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4622831
  - Status: RULE REPLICATION of a peer-reviewed paper's trading rule.
  - What we implemented: the paper's exact double-sort. Each week
    (Friday close): (1) MAX = highest single-day return over the prior 21
    trading days; (2) sort eligible stocks into quintiles on MAX;
    (3) within a MAX quintile, sort on last-week return (Friday-to-Friday);
    long the bottom decile / short the top decile, equal-weighted,
    dollar-neutral ($1 long / $1 short), 1-week hold. Modes cover the
    high-MAX quintile (paper's headline), the low-MAX quintile (contrast),
    and a no-MAX-filter plain weekly reversal (reference).
  - Our deviations:
    (a) Universe: S&P 500 PIT constituents (2015->2026) vs the paper's US
        common stocks (Jul 1963-Dec 2022). Our window is shorter, larger-cap,
        and more recent.
    (b) The paper's retail-order-imbalance condition (effect concentrated
        when retail imbalance is in the top quintile) is NOT implementable
        with the repo's data stack — omitted; documented, not proxied.
    (c) MAX measured over the 21 trading days ending at formation Friday
        (the paper's "prior 21 trading days"; an alternative reading,
        "MAX during the week before last", would shift the window back 5
        days — noted as a sensitivity, not implemented).
    (d) Friday-close execution via the standard B.shift(1) convention.
  - Validation: paper's high-MAX long-short: 1.66% average WEEKLY return
    (vs 0.65% low-MAX), 1963-2022, value- and equal-weighted robust. Ours
    (S&P 500 PIT, 2015-10 -> 2026-10, dollar-neutral $1/$1): high-MAX LS
    +0.108%/wk (CAGR 0.28%, Sharpe 0.17, MaxDD -62.46%); low-MAX LS
    +0.065%/wk; plain (no MAX filter) +0.092%/wk. The STRUCTURAL ordering
    validates (high-MAX > low-MAX, both positive), but magnitude is far
    below the paper — expected: (i) S&P 500 large caps vs the paper's
    all-US-stock sample (lottery demand concentrates in small caps);
    (ii) 2015-2026 vs 1963-2022; (iii) the paper's retail-imbalance
    top-quintile condition — where the paper says the effect concentrates
    — is not implementable here. Promotion recommendation: WEAK until a
    retail-flow proxy exists.

ALGORITHM INTUITION:
  Weekly reversals (Jegadeesh 1990/Lehmann 1990: losers bounce, winners
  fade) are strongest where retail lottery demand is most intense. MAX —
  the biggest single-day pop in the last month — proxies for lottery-like
  attention: stocks that just spiked attract retail chasing, then mean-
  revert the next week as the attention fades. The double sort isolates
  the reversal where the behavioral fuel (lottery demand) is richest. The
  bet: attention-driven overshooting reverses within days, and MAX tells
  you where the overshooting is.

WHEN IT WORKS:
  High retail-participation regimes where lottery stocks spike and reverse
  — meme-stock episodes, speculative rotations, post-earnings drift
  reversals. Works when the cross-section is wide (dispersion high) so the
  decile spread has room to pay. The paper finds the effect robust to
  microstructure controls and in both value- and equal-weighted versions.

WHEN IT DOESN'T:
  Sustained momentum regimes where winners keep winning week after week —
  the short leg bleeds (momentum crashes in reverse). Low-dispersion,
  index-driven tapes where single-stock MAX is noise. Our large-cap
  universe likely attenuates the effect vs the paper's all-stock sample
  (lottery demand concentrates in small caps).

PAPER-UNIQUE ITEMS:
  - The MAX filter is the paper's contribution: Bali-Cakici-Whitelaw's MAX
    (a low-return predictor) INTERACTED with weekly reversal, not MAX
    alone. Library's streversal.py is Jegadeesh/Lehmann 1990 MONTHLY
    reversal — different horizon, no lottery filter.
  - Weekly formation/hold (not monthly): Friday close -> 1-week hold.
  - Dollar-neutral long-short within MAX quintiles; the paper reports the
    high-MAX minus low-MAX spread as well as quintile-level LS returns.

DRAWDOWN ANATOMY:
  - Episode: momentum-dominated weeks (e.g., sustained factor rallies).
    The short-winners leg faces the classic short-momentum crash risk:
    when winners keep running, the LS book loses on both legs.
    [inferred from strategy type]
  - Episode: market-wide stress with indiscriminate selling. Reversal
    assumes idiosyncratic overshooting; in a crash, "losers" keep losing
    (no bounce) and correlations go to 1 — the long-losers leg fails.
    [inferred from strategy type]
  - Lesson: weekly reversal is a dispersion-and-attention strategy, not a
    crisis hedge. Size it as a diversifier, never as protection.
    [inferred from strategy type]

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_maxreversal.py
    (this file; NOT in the paper map — sandbox builds are logged on
    promotion, not before).
  - Source: JEF vol. 82 (2025) / SSRN 4622831, headline 1.66%/week
    high-MAX LS vs 0.65%/week low-MAX LS.
  - Paper map row: added only if/when promoted to strategy_maxreversal.py.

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
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))

MAX_WINDOW = 21  # trading days for the MAX computation


def _load_close() -> pd.DataFrame:
    """S&P 500 daily closes (MultiIndex field/ticker parquet)."""
    p = pd.read_parquet(os.path.join(REPO_ROOT, "data", "sp500_ohlcv.parquet"))
    c = p["Close"].sort_index()
    c = c[~c.index.duplicated(keep="first")]
    return c


def _pit_mask(dates: pd.DatetimeIndex, tickers) -> pd.DataFrame:
    """Boolean PIT membership: ticker is an S&P 500 member on each date."""
    m = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "membership", "sp500.csv"),
        parse_dates=["date_added", "date_removed"],
    )
    mask = pd.DataFrame(False, index=dates, columns=tickers)
    for _, row in m.iterrows():
        t = row["ticker"]
        if t not in mask.columns:
            continue
        start = row["date_added"]
        end = row["date_removed"]
        sel = mask.index >= start
        if pd.notna(end):
            sel &= mask.index < end
        mask.loc[sel, t] = True
    return mask


# ============================================================
# MAX-FILTERED WEEKLY REVERSAL MODE REGISTRY
# ============================================================
MAXREV_MODE_REGISTRY = {
    "maxrev_highmax_ls": {
        "label": "MAX-filtered weekly reversal: high-MAX quintile long-short",
        "max_quintile": 4,  # top quintile (0-indexed)
        "use_max_filter": True,
        "citation": (
            "Chen/Cohen/Liang/Sun (2025) JEF 82: within high-MAX quintile, "
            "long bottom-decile / short top-decile of last-week return; "
            "1.66% avg weekly return."
        ),
    },
    "maxrev_lowmax_ls": {
        "label": "MAX-filtered weekly reversal: low-MAX quintile long-short",
        "max_quintile": 0,
        "use_max_filter": True,
        "citation": (
            "Chen/Cohen/Liang/Sun (2025) JEF 82: same double-sort in the "
            "low-MAX quintile; 0.65% avg weekly return (contrast mode)."
        ),
    },
    "maxrev_plain_ls": {
        "label": "Plain weekly reversal long-short (no MAX filter)",
        "max_quintile": None,
        "use_max_filter": False,
        "citation": (
            "Reference mode: Jegadeesh/Lehmann-style weekly reversal on the "
            "full eligible cross-section, no lottery filter."
        ),
    },
}

MODE_REGISTRY = MAXREV_MODE_REGISTRY


@dataclass
class MaxReversalResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series


class MaxReversal(Algo):
    """Weekly MAX-filtered stock reversal, S&P 500 PIT."""

    def __init__(self, max_quintile=4, use_max_filter=True, mode="maxrev_highmax_ls", **kwargs):
        super().__init__(min_history_days=60, **kwargs)
        self.max_quintile = max_quintile
        self.use_max_filter = use_max_filter
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "MaxReversal":
        key = mode.lower()
        if key not in MAXREV_MODE_REGISTRY:
            raise ValueError(f"Unknown MAX-reversal mode: {mode}")
        cfg = MAXREV_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return MaxReversal(
            max_quintile=cfg["max_quintile"],
            use_max_filter=cfg["use_max_filter"],
            mode=key,
            **kwargs,
        )

    def run(self, price_df: pd.DataFrame = None) -> MaxReversalResults:
        close = _load_close()
        tickers = close.columns.tolist()
        idx = close.index
        rets = close.pct_change()

        # Fridays present in the data (formation dates).
        fridays = idx[idx.dayofweek == 4]
        mask = _pit_mask(idx, tickers)

        weekly_w = {}
        for fi, fri in enumerate(fridays):
            if fi == 0:
                continue
            prev_fri = fridays[fi - 1]
            loc = idx.get_loc(fri)
            if loc < MAX_WINDOW + 5:
                continue
            # Eligible: PIT members with full 21d return history + last-week return.
            win_rets = rets.iloc[loc - MAX_WINDOW + 1 : loc + 1]
            eligible = mask.loc[fri] & win_rets.notna().all() & rets.loc[fri].notna() & close.loc[prev_fri].notna()
            elig = [t for t in tickers if eligible[t]]
            if len(elig) < 50:
                continue
            maxv = win_rets[elig].max()  # MAX: highest single-day return, prior 21d
            last_wk = close.loc[fri, elig] / close.loc[prev_fri, elig] - 1.0

            if self.use_max_filter:
                try:
                    q = pd.qcut(maxv, 5, labels=False, duplicates="drop")
                except ValueError:
                    continue
                q = pd.Series(q, index=maxv.index)
                if self.max_quintile not in q.values:
                    continue
                pool = last_wk[q == self.max_quintile]
            else:
                pool = last_wk
            if len(pool) < 20:
                continue
            # Long bottom decile / short top decile of last-week return.
            lo = pool.quantile(0.10)
            hi = pool.quantile(0.90)
            longs = pool[pool <= lo].index.tolist()
            shorts = pool[pool >= hi].index.tolist()
            if not longs or not shorts:
                continue
            w = pd.Series(0.0, index=tickers)
            w[longs] = 1.0 / len(longs)  # $1 long leg
            w[shorts] = -1.0 / len(shorts)  # $1 short leg
            weekly_w[fri] = w

        if not weekly_w:
            raise ValueError("No weekly portfolios formed — check data/membership.")
        W = pd.DataFrame(weekly_w).T.sort_index()
        B = W.reindex(idx, method="ffill").fillna(0.0)
        # No zero-filling through warmup: start at first formation Friday.
        B = B.loc[W.index.min() :]

        Xg = close.pct_change().add(1.0).fillna(1.0)
        Xg = Xg.loc[B.index]
        port = (B.shift(1) * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return MaxReversalResults(B=B, X=Xg, equity=equity)


__all__ = ["MaxReversal", "MAXREV_MODE_REGISTRY", "MaxReversalResults", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        r = eq.pct_change().dropna()
        avg_wk = float(r.mean() * 5.0)
        cagr = float(eq.iloc[-1] ** (252.0 / len(eq)) - 1.0)
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return avg_wk, cagr, sharpe, maxdd

    for _smoke_mode in MAXREV_MODE_REGISTRY:
        _smoke_algo = MaxReversal.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _aw, _c, _s, _d = _stats(_res.equity)
        print(f"{_smoke_mode}: avg_wk={_aw:.3%} CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} (n={len(_res.equity)})")
    print("paper: high-MAX LS 1.66%/wk vs low-MAX LS 0.65%/wk (1963-2022, all US stocks)")
