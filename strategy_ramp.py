#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAMP: DUAL MOMENTUM FOR SMARTER INVESTING (Mirchandani 2026)
============================================================

1. SOURCE
   Paper: Siddharth Mirchandani (Edison Academy Magnet School),
   "RAMP: Dual Momentum for Smarter Investing: A Volatility-Scaled,
   Drawdown-Controlled Equity Strategy", SSRN abstract=6980898
   (15 Mar 2026; posted 10 Jul 2026).
   URL: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6980898
   Replication status: faithful re-implementation of the specified rules;
   partial-window validation only (see below).
   What was implemented: monthly-rebalanced long-only dual momentum on the
   Nasdaq-100 with PIT membership; absolute-momentum regime filters (SPX and
   NDX vs own 200-DMA; SPY/QQQ proxies — documented approximation);
   eligibility (member, price > $10, price > own 200-DMA); two relative-
   momentum factors each receiving half of capital — RS blend
   0.4*R63d+0.2*R126d+0.2*R189d+0.2*R252d and 3-month ROR — each selecting
   its top 5 names with positive factor value; 8-sleeve ensemble (2 factors
   x 2 regime filters x 2 exit disciplines), each sleeve up to 12.5% of
   capital; ATR volatility overlay: per-position size multiplier
   min(1, ATR252/ATR21), one-sided (de-risks only, never levers); exit
   disciplines (a) rotate at month-end only, (b) additionally +10% profit
   take / -20% stop intra-month; signals at month-end close, orders next
   session; cash at 2%/yr; zero costs baseline.
   Deviations / judgment calls (all labeled):
     [D1] ATR scope: paper's wording ("capital is divided across the
          selected positions and then multiplied") is ambiguous between
          per-stock and sleeve-level ATR. We apply it PER POSITION (each
          stock scaled by its own ATR252/ATR21). A sleeve-level (index)
          variant would be a different, untested spec.
     [D2] Intra-month exit reference: paper does not state the reference
          price or post-exit behavior. We reference the MONTH-ENTRY price
          (next-open fill after the signal) and sit in cash until the next
          month-end signal. Exits are modeled at the CLOSE on the trigger
          day (trigger checked at close; real stops fill intraday — net
          effect ambiguous, documented).
     [D3] Intra-month exit fills: modeled at close on trigger day (see D2).
     [D4] Costs: paper specifies none. We use zero costs baseline.
     [D5] SPX/NDX indices proxied by SPY/QQQ (dividends create a small
          upward bias in the 200-DMA comparison vs price indices; the
          regime filter is a slow-moving binary so the effect is minor).
     [D6] Fewer than 5 qualifiers: sleeve holds what qualifies (each at
          the 2.5% base slot), remainder of the sleeve's 12.5% in cash.
          Paper is silent.
     [D7] Price > $10 uses the split-adjusted close (FMP EOD Close is NOT
          dividend-adjusted — no adjClose in the panel; Nasdaq-100 is
          tech-heavy/low-dividend so momentum-ranking impact is minor).
   Validation: paper (1994-2025, Norgate SBF data, RealTest): base 24.9%
     CAGR / -33.4% MaxDD / 1.00 Sharpe / 1.61 Sortino / 71.78% exposure;
     +ATR 18.65% / -18.8% / 1.06 / 1.73 / 54.54% exposure; B&H NDX 13.85% /
     -82.89% / 0.61. OUR DATA STARTS 2015 — the paper's 1994-2025 figures
     (and dot-com/GFC episodes) CANNOT be validated. We validate the
     RELATIONSHIPS on 2016+: +ATR must cut MaxDD ~44% vs base, cut exposure
     ~17pp, raise Sharpe/Sortino, at ~6pp CAGR cost. Stress episodes on our
     window: COVID (paper +12.51%/-16.24% vs B&H +45.13% — the honest
     failure case) and 2022 (paper -7.89%/-10.99% vs B&H -33.05%/-34.71%).
   Measured (this file's main(), 2015-01->2026-10): ramp_base 14.03% CAGR /
     0.58 Sharpe / 0.68 Sortino / -31.89% MaxDD / 67.7% exposure; ramp_atr
     11.68% / 0.75 / 0.94 / -20.32% / 51.2%. RELATIONSHIPS VALIDATE vs
     paper: MaxDD cut 36% (paper ~44%), exposure -16.5pp (paper ~17pp),
     Sharpe/Sortino up, CAGR cost -2.35pp (paper ~6pp). 2022: atr -8.77% /
     -10.53% vs paper -7.89% / -10.99% (striking match). COVID: base
     +37.7% / -18.5%, atr +21.9% / -12.3% — underperformed the B&H rebound
     as the paper honestly documents. See WHERE TO FIND RESULTS.

2. ALGORITHM INTUITION
   Two momentum flavors do different jobs. Absolute momentum (the index
   trend filters) is the defense: when the broad market is below its
   200-day trend, the strategy parks in cash instead of riding the bear
   down — this is what cut the -83% dot-com drawdown to -33% in the paper.
   Relative momentum (the stock ranking) is the offense: in uptrends it
   concentrates in the strongest Nasdaq-100 names, which is where the
   24.9% CAGR comes from. The 8-sleeve ensemble diversifies signal noise:
   two ranking horizons (multi-horizon blend vs pure 3-month), two regime
   lenses (SPX vs NDX — they disagree at turning points), two exit
   disciplines (patient monthly vs quick profit-taking). The ATR overlay is
   a separate risk device: when a stock's short-term volatility spikes
   relative to its norm (typically as it starts falling), the position is
   cut proportionally — trimming exactly the names most likely to gap down,
   at the cost of smaller size on the sharp rebounds that follow.

3. WHEN IT WORKS / WHEN IT DOESN'T
   Works when trends persist for months: the regime filters keep it
   invested through 2016-2019 and 2023-2024 style grinds while the
   ranking rides leaders; works when bears are slow (2000-02, 2008, 2022)
   — the 200-DMA filter exits early and the ATR overlay trims the
   violent names first. The intra-month profit-take sleeves harvest
   momentum bursts that reverse before month-end.
   Doesn't work when (a) the market V-reverses faster than monthly signals
   — 2020: the paper honestly reports underperforming buy-and-hold
   (+12.5% vs +45.1%) because de-risking lagged the rebound; (b) volatility
   spikes without a trend break — the ATR overlay cuts size into what turns
   out to be noise, dragging on the recovery; (c) the 200-DMA whipsaws in a
   choppy range, flipping sleeves in and out of cash.

4. PAPER-UNIQUE ITEMS
   Nasdaq-100 single-stock cross-sectional momentum (not ETF-level);
   dual-factor ranking with the specific 0.4/0.2/0.2/0.2 multi-horizon
   blend (63/126/189/252 trading days) alongside pure 63-day ROR, each
   getting half of capital; top-5 per factor with positivity requirement;
   8-sleeve ensemble (factor x regime-filter x exit-discipline) each
   capped at 12.5%; ATR252/ATR21 one-sided position scaler (Wilder ATR);
   +10%/-20% intra-month exits on half the sleeves; $10 and own-200-DMA
   eligibility screens; 2% cash yield; month-end signals, next-session
   execution. The three-layer decomposition (B&H -> base -> +ATR) isolating
   each component's marginal contribution is the paper's distinctive
   analytical contribution.

5. DRAWDOWN ANATOMY
   Paper (1994-2025): B&H NDX -82.89% (dot-com) -> base -33.43% -> +ATR
   -18.80%. The regime filters do the heavy lifting (sidestepping 2000-03,
   2008-09, 2022); the ATR overlay trims the remaining tail (-33.4% to
   -18.8%, a further ~44%) by cutting volatile names at the edges of the
   regime filter's coverage. 2020 is the documented failure: -16.2% vs
   -27.2% for B&H on drawdown, but +12.5% vs +45.1% on return — the
   volatility-driven de-risking lagged the V-rebound. 2022: -7.89% vs
   -33.05% (bear), exposure cut to 12.32%.
   Observed (this implementation, 2016+): see WHERE TO FIND RESULTS.

6. WHERE TO FIND RESULTS
   - Paper map: data/paper_algorithm_map.csv (search strategy_ramp)
   - Data: data/nasdaq100_ohlcv.parquet, data/membership/nasdaq100.csv,
     data/regime_proxies.parquet (data/pull_regime_proxies.py)
   - This file's main(): python3 strategy_ramp.py [--years N]
     [--modes ramp_base,ramp_atr]

7. MAINTENANCE NOTE FOR AI AGENTS
   If you modify this strategy's logic, thresholds, universe, rebalance
   rules, or data sources, you MUST update the documentation sections
   above to match. Specifically:
   - Logic/threshold change -> update ALGORITHM INTUITION and PAPER-UNIQUE ITEMS
   - New validation run -> update WHERE TO FIND RESULTS with new file paths
   - New drawdown episode observed -> append to DRAWDOWN ANATOMY
   - Regime behavior changed -> update WHEN IT WORKS / WHEN IT DOESN'T
   - Source correction -> update SOURCE block and paper_algorithm_map.csv
"""

import numpy as np
import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from data.investable_universe import spells_for
from result import AlgoResult

# Explicit data sources: only yahoo/fmp names reach the price loader.
DATA_SOURCES = {
    "yahoo": ["SPY", "QQQ"],
    "fmp": [],
    "fred": [],
    "parquet": ["nasdaq100_ohlcv.parquet", "regime_proxies.parquet"],
    "csv": ["membership/nasdaq100.csv"],
}

OHLCV_CACHE = ensure_cache("nasdaq100_ohlcv.parquet")
REGIME_CACHE = ensure_cache("regime_proxies.parquet")

# ============================================================
# MODE REGISTRY — per-algorithm ticker roles
# ============================================================
MODE_REGISTRY = {
    "ramp_base": {
        "tickers": {"spx_proxy": "SPY", "ndx_proxy": "QQQ"},
        "atr": False,
    },
    "ramp_atr": {
        "tickers": {"spx_proxy": "SPY", "ndx_proxy": "QQQ"},
        "atr": True,
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"RAMPDualMomentum": ["ramp_base", "ramp_atr"]}

CASH_COL = "_CASH"
CASH_YIELD = 0.02
N_SLEEVES = 8
SLEEVE_BUDGET = 1.0 / N_SLEEVES
TOP_N = 5
PROFIT_TAKE = 0.10
STOP_LOSS = 0.20


class RAMPDualMomentum(Algo):
    """RAMP dual-momentum 8-sleeve ensemble on Nasdaq-100 (Mirchandani 2026)."""

    PRICE_TYPE = "absolute"
    PIT_MANAGED_UNIVERSE = True  # we manage PIT membership ourselves

    # --------------------------------------------------------
    @classmethod
    def from_registry(cls, mode="ramp_base", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown RAMPDualMomentum mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(mode=mode, config=cfg, **cfg)

    # --------------------------------------------------------
    def __init__(self, mode="ramp_base", tickers=None, config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = dict(config) if config else {}
        self.tickers = dict(tickers) if tickers else dict(self.config.get("tickers", {}))
        if not self.tickers:
            raise ValueError("tickers dict (role -> ticker) is required.")
        self.mode = mode
        self.use_atr = bool(self.config.get("atr", False))
        self.spx_proxy = self.tickers.get("spx_proxy", "SPY")
        self.ndx_proxy = self.tickers.get("ndx_proxy", "QQQ")

    # --------------------------------------------------------
    # Data
    # --------------------------------------------------------
    def _load_data(self):
        panel = pd.read_parquet(OHLCV_CACHE)
        # NOTE: FMP EOD "Close" is split-adjusted but NOT dividend-adjusted
        # (no adjClose in the panel). Nasdaq-100 is tech-heavy/low-dividend
        # so the momentum-ranking impact is minor; documented limitation.
        close = panel["Close"]
        opens = panel["Open"]
        highs = panel["High"]
        lows = panel["Low"]
        # regime proxies
        rp = pd.read_parquet(REGIME_CACHE)
        return close, opens, highs, lows, rp

    def _membership_matrix(self, tickers, idx):
        """Boolean DataFrame (dates x tickers): PIT member on each date.

        Built from data.investable_universe.spells_for (nasdaq100) — #33.
        Same spell rule as the old local CSV filter (added <= t < removed).
        """
        M = pd.DataFrame(False, index=idx, columns=tickers)
        for t in tickers:
            m = pd.Series(False, index=idx)
            for a, r in spells_for(t, "nasdaq100"):
                s = idx >= pd.Timestamp(a)
                if r is not None:
                    s &= idx < pd.Timestamp(r)
                m |= s
            M[t] = m.values
        return M

    # --------------------------------------------------------
    # Monthly signals
    # --------------------------------------------------------
    def _compute_signals(self, close, opens, highs, lows, rp, log_progress=False):
        idx = close.index
        tickers = close.columns.tolist()

        # month-end signal dates (positional month-end detection)
        per = idx.to_period("M").values
        is_me = np.concatenate([per[:-1] != per[1:], [True]])
        sig_dates = idx[is_me]

        # PIT membership
        member = self._membership_matrix(tickers, idx)

        # momentum factors (vectorized over full panel)
        def _r(n):
            return close / close.shift(n) - 1.0

        r63, r126 = _r(63), _r(126)
        r189, r252 = _r(189), _r(252)
        rs = 0.4 * r63 + 0.2 * r126 + 0.2 * r189 + 0.2 * r252
        ror = r63
        sma200 = close.rolling(200).mean()

        # regime filters: SPY/QQQ vs own 200-DMA
        spx = rp[self.spx_proxy].reindex(idx).ffill()
        ndx = rp[self.ndx_proxy].reindex(idx).ffill()
        spx_bull = (spx > spx.rolling(200).mean()).reindex(sig_dates).fillna(False)
        ndx_bull = (ndx > ndx.rolling(200).mean()).reindex(sig_dates).fillna(False)

        # ATR panels (Wilder)
        atr21 = pd.DataFrame(index=idx, columns=tickers, dtype=float)
        atr252 = pd.DataFrame(index=idx, columns=tickers, dtype=float)
        # vectorized Wilder ATR per ticker via ewm on TR
        prev_c = close.shift(1)
        tr = (
            pd.concat(
                [(highs - lows).stack(), ((highs - prev_c).abs()).stack(), ((lows - prev_c).abs()).stack()], axis=1
            )
            .max(axis=1)
            .unstack()
        )
        tr.columns = tickers
        atr21 = tr.ewm(alpha=1.0 / 21, min_periods=21, adjust=False).mean()
        atr252 = tr.ewm(alpha=1.0 / 252, min_periods=252, adjust=False).mean()

        # per-signal picks: {date: {"RS": [...], "ROR": [...], "atr_mult": {...}}}
        picks = {}
        for s in sig_dates:
            elig = member.loc[s] & (close.loc[s] > 10.0) & (close.loc[s] > sma200.loc[s])
            elig = elig[elig].index.tolist()
            if not elig:
                picks[s] = {"RS": [], "ROR": [], "mult": {}}
                continue
            out = {}
            mult = {}
            for fname, fser in (("RS", rs.loc[s]), ("ROR", ror.loc[s])):
                f = fser.reindex(elig).dropna()
                f = f[f > 0]
                top = f.nlargest(TOP_N).index.tolist()
                out[fname] = top
                for t in top:
                    a21 = atr21.loc[s, t]
                    a252 = atr252.loc[s, t]
                    m_ = 1.0
                    if self.use_atr and np.isfinite(a21) and np.isfinite(a252) and a21 > 0:
                        m_ = min(1.0, float(a252 / a21))
                    mult[(fname, t)] = m_
            out["mult"] = mult
            picks[s] = out

        return {
            "idx": idx,
            "tickers": tickers,
            "sig_dates": sig_dates,
            "close": close,
            "opens": opens,
            "spx_bull": spx_bull,
            "ndx_bull": ndx_bull,
            "picks": picks,
        }

    # --------------------------------------------------------
    # Daily simulation -> B/X' with honest next-open execution
    # --------------------------------------------------------
    def _simulate(self, S):
        """Daily holdings Wt[d] = weights HELD DURING day d (post-open trades).

        Monthly signals rotate sleeves at the next open; intra-month
        discipline exits at the close on trigger days. Pre-first-execution
        rows are 100% cash (the honest starting position).
        """
        idx, tickers = S["idx"], S["tickers"]
        sig_dates, picks = S["sig_dates"], S["picks"]
        close, opens = S["close"], S["opens"]
        spx_bull, ndx_bull = S["spx_bull"], S["ndx_bull"]
        n = len(idx)
        pos_of = {d: i for i, d in enumerate(idx)}

        # sleeve definitions: (factor, regime_key, exit_disc)
        sleeves = []
        for f in ("RS", "ROR"):
            for r in ("SPX", "NDX"):
                for d in ("monthly", "intramonth"):
                    sleeves.append((f, r, d))

        cols = tickers + [CASH_COL]
        cmap = {c: j for j, c in enumerate(cols)}
        # start 100% cash; holdings fill in from the first execution day
        Wt = pd.DataFrame(0.0, index=idx, columns=cols)
        Wt[CASH_COL] = 1.0

        sig_pos = [pos_of[s] for s in sig_dates]
        sleeve_pos = [dict() for _ in sleeves]
        sleeve_cash = [SLEEVE_BUDGET] * len(sleeves)

        for si, s in enumerate(sig_dates):
            e = sig_pos[si] + 1  # execution day (next trading day)
            if e >= n:
                break
            e_next = sig_pos[si + 1] + 1 if si + 1 < len(sig_pos) else n

            for vi, (f, r, d) in enumerate(sleeves):  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                bull = spx_bull.loc[s] if r == "SPX" else ndx_bull.loc[s]
                sleeve_pos[vi] = {}
                if not bull:
                    sleeve_cash[vi] = SLEEVE_BUDGET
                    continue
                tops = picks[s][f]
                mult = picks[s]["mult"]
                if not tops:
                    sleeve_cash[vi] = SLEEVE_BUDGET
                    continue
                slot = SLEEVE_BUDGET / TOP_N
                invested = 0.0
                for t in tops:
                    m_ = mult.get((f, t), 1.0)
                    w = slot * m_
                    entry = opens.loc[idx[e], t]
                    if not np.isfinite(entry) or entry <= 0:
                        continue
                    sleeve_pos[vi][t] = [float(entry), float(w)]
                    invested += w
                sleeve_cash[vi] = SLEEVE_BUDGET - invested

            for di in range(e, min(e_next, n)):
                day = idx[di]
                row = np.zeros(len(cols))
                for vi, (f, r, d) in enumerate(sleeves):  # noqa: B007, B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                    if d == "intramonth":
                        for t in list(sleeve_pos[vi].keys()):
                            entry, w = sleeve_pos[vi][t]
                            cnow = close.loc[day, t]
                            if not np.isfinite(cnow):
                                continue
                            ret = cnow / entry - 1.0
                            if ret >= PROFIT_TAKE or ret <= -STOP_LOSS:
                                sleeve_cash[vi] += w
                                del sleeve_pos[vi][t]
                    for t, (entry, w) in sleeve_pos[vi].items():  # noqa: B007 -- loop var name reused elsewhere in scope; rename not provably neutral
                        row[cmap[t]] += w
                    row[cmap[CASH_COL]] += sleeve_cash[vi]
                Wt.iloc[di] = row

        return {
            "Wt": Wt,
            "sig_dates": sig_dates,
            "sig_pos": sig_pos,
            "idx": idx,
            "cols": cols,
            "close": close,
            "opens": opens,
        }

    def _build_BX(self, sim):
        Wt = sim["Wt"]
        sig_dates, sig_pos = sim["sig_dates"], sim["sig_pos"]
        idx, cols = sim["idx"], sim["cols"]
        close, opens = sim["close"], sim["opens"]
        n = len(idx)
        cash_gross = pd.Series((1.0 + CASH_YIELD) ** (1.0 / 252.0), index=idx)

        # B[t] = weights decided at close t = holdings during t+1.
        B = Wt.shift(-1).fillna(0.0)
        # pre-first-signal: no decision yet -> 100% cash (trimmed below,
        # but keeps w_old honest for the first K-factor).
        first_sig = sig_dates[0]
        B.loc[idx < first_sig, :] = 0.0
        B.loc[idx < first_sig, CASH_COL] = 1.0

        # X': close-to-close; cash leg appended
        X = pd.DataFrame(1.0, index=idx, columns=cols)
        raw = close.pct_change(fill_method=None).add(1.0)
        for c in cols:
            if c != CASH_COL:
                X[c] = raw[c].values
        X[CASH_COL] = cash_gross.values

        # K-factor on monthly execution days (honest next-open):
        # rets[e] = B[e-1]·(X[e]-1) must equal K·(w_new·c_e) - 1 with
        # K = (w_old·o_e), o_e = open[e]/close[s], c_e = close[e]/open[e].
        adj_open = opens.reindex(idx)
        for si, s in enumerate(sig_dates):
            e = sig_pos[si] + 1
            if e >= n:
                continue
            w_new = B.loc[s, cols].values.astype(float)
            if w_new.sum() <= 0:
                continue
            i = sig_pos[si]
            w_old = B.iloc[i - 1].values.astype(float) if i > 0 else np.zeros(len(cols))
            if w_old.sum() <= 0:
                w_old = np.zeros(len(cols))
                w_old[cols.index(CASH_COL)] = 1.0
            o_vec = np.ones(len(cols))
            c_vec = np.ones(len(cols))
            for j, c in enumerate(cols):
                if c == CASH_COL:
                    g = float(cash_gross.loc[idx[e]])
                    o_vec[j] = g**0.5
                    c_vec[j] = g**0.5
                else:
                    oo = adj_open.loc[idx[e], c] if c in adj_open.columns else np.nan
                    cs = close.loc[s, c] if c in close.columns else np.nan
                    ce = close.loc[idx[e], c] if c in close.columns else np.nan
                    if np.isfinite(oo) and np.isfinite(cs) and cs != 0:
                        o_vec[j] = float(oo / cs)
                    if np.isfinite(oo) and np.isfinite(ce) and oo != 0:
                        c_vec[j] = float(ce / oo)
            K = float(w_old @ o_vec)
            for j in range(len(cols)):
                if w_new[j] > 0:
                    X.loc[idx[e], cols[j]] = 1.0 + K * (c_vec[j] - 1.0) + (K - 1.0)
        X = X.fillna(1.0)

        # trim pre-signal warmup; normalize rows to sum 1
        B = B.loc[first_sig:]
        X = X.loc[first_sig:]
        ssum = B.sum(axis=1).replace(0.0, np.nan)
        B = B.div(ssum, axis=0).fillna(0.0)
        return B, X

    def run(self, S, n_jobs=1, log_progress=True):
        close, opens, highs, lows, rp = self._load_data()
        S = self._compute_signals(close, opens, highs, lows, rp, log_progress=log_progress)
        sim = self._simulate(S)
        B, X = self._build_BX(sim)
        self._n_sleeves_ = N_SLEEVES
        res = AlgoResult(X, B)
        self._last_result = res
        return res


# ============================================================
# Standalone smoke test / validation
# ============================================================
def main():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--years", type=int, default=0)
    ap.add_argument("--modes", type=str, default="ramp_base", help="comma-separated modes")
    args = ap.parse_args()

    modes = [m.strip() for m in args.modes.split(",")]
    for mode in modes:
        print(f"\n===== mode: {mode} =====")
        algo = RAMPDualMomentum.from_registry(mode)
        res = algo.run(None, log_progress=False)
        rets = (res.B.shift(1) * (res.X - 1)).sum(axis=1).dropna()
        rets = rets.loc[rets.index >= res.B.index[0]]
        eq = (1 + rets).cumprod()
        r = rets
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = eq.iloc[-1] ** (1 / yrs) - 1
        vol = r.std() * np.sqrt(252)
        sharpe = cagr / vol if vol > 0 else np.nan
        # Sortino (downside deviation)
        dd = r[r < 0]
        sortino = cagr / (dd.std() * np.sqrt(252)) if len(dd) > 0 else np.nan
        mdd = (eq / eq.cummax() - 1).min()
        # exposure: 1 - cash weight
        expo = (1 - res.B["_CASH"]).mean()
        print(f"{mode}: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(
            f"  CAGR {cagr:6.2%}  Vol {vol:6.2%}  Sharpe {sharpe:5.2f}  "
            f"Sortino {sortino:5.2f}  MaxDD {mdd:6.2%}  expos {expo:5.1%}"
        )


if __name__ == "__main__":
    main()
