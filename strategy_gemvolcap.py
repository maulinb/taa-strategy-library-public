#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dual Momentum + Vol Cap + Put Hedge (GEM-style with risk overlays).

SOURCE:
  - Strategy spec: https://github.com/donjuanbonbon/dual-momentum-bot
    (README + STRATEGY_MOMENTUM.md; repo has since moved to
    TheEvidenceDesk/Dual-Momentum-Bot). The repo's core is Antonacci-style
    dual momentum; the vol cap and put hedge are the repo author's own
    additions.
  - Academic basis of the core: Antonacci, "Risk Premia Harvesting
    Through Dual Momentum" (2012/2014).
  - Replication status: FAITHFUL PORT of the repo's three rules; the
    put hedge is a LABELED RECONSTRUCTION-WITH-PROXY (see below).
  - What we implemented (monthly, last trading day):
      1. Dual momentum: 252-trading-day return of SPY vs EFA; hold the
         winner, but only if it beat T-bills over the same window —
         otherwise the crash shield holds AGG.
      2. Vol cap: scale the chosen position to min(1, 10% / trailing
         63-day realized annualized vol); never borrow; remainder to BIL.
      3. Put hedge (gemvolcap_putproxy only): while in stocks (SPY/EFA,
         not AGG), hold a monthly-rolled 10%-OTM protective put to
         expiry, marked to market daily. No options data exists in this
         library, so the hedge is a LABELED PROXY: the put is repriced
         each day with Black-Scholes (strike 0.90 x decision close,
         r=0) at sigma = 1.15 x trailing-21-day realized vol (the 1.15x
         is a skew markup, mirroring the source repo's own "skew markup
         on option prices"); when the equity leg is EFA the put is
         written on SPY (the repo's beta proxy). The put's daily P&L,
         scaled by the vol-capped equity weight, is added to the
         strategy return. Modeled premia and modeled daily values, not
         live quotes — real crash insurance is likely more expensive
         than BS at 1.15x realized vol.
  - Put hedge proxy: no options data exists in this library. Each
    month-end while in stocks, buy a 10%-OTM 1-month put (strike =
    0.90 x decision close), hold to expiry, and reprice it daily with
    Black-Scholes at 1.15x trailing-21d realized vol (skew markup,
    mirroring the repo's own markup); EFA sleeves are hedged with SPY
    puts per the repo's beta-proxy rule. The put's daily P&L x the
    vol-capped equity weight enters the strategy return. Labeled
    reconstruction-with-proxy: modeled values, not quotes.
  - Validation (repo README, real ETF data 2008-2026, ~17.9y):
    6.1%/yr CAGR, -13.4% worst drawdown, 0.78 Sharpe vs SPY B&H
    12.3%/-47.2%/~0.5. The repo is explicit that this trades raw
    return for a far smoother ride (Calmar 0.46 vs 0.26).
  - Our deviations: (a) T-bill hurdle for the absolute-momentum test
    uses SHY (1-3Y Treasury, from Jul 2002) via a "cash_signal" role
    because BIL only starts May 2007 and a 252-day T-bill window would
    otherwise delay the start past the GFC — the vol-cap remainder
    still parks in BIL; (b) monthly month-end signals (repo is also
    monthly — no deviation here); (c) no transaction costs (repo
    models real costs; library convention is frictionless).

ALGORITHM INTUITION:
  Dual momentum separates two questions: WHICH risk asset is stronger
  (relative 12m SPY vs EFA) and whether ANY risk asset deserves capital
  (absolute 12m vs T-bills, else hide in AGG). The vol cap answers a
  third question the momentum signal ignores: HOW MUCH — shrinking
  exposure when realized vol exceeds the 10%/yr budget so position
  swings stay bounded. The put hedge is crash insurance with a known,
  bounded cost: it bleeds a little in every calm month (the premium)
  to truncate the left tail when momentum fails fast.

WHEN IT WORKS:
  Sustained equity trends with moderate vol (2012-2019): dual momentum
  stays in the winning region, the vol cap rarely binds, and the put
  costs a few bps a month. Works in grinding bears (2008, 2022): the
  absolute filter exits to AGG early and the vol cap had already
  shrunk exposure as vol rose.

WHEN IT DOESN'T:
  The put proxy is a permanent drag in calm melt-ups — the repo is
  honest that the strategy lags buy-and-hold for years in good times.
  Whipsaw years (2011, 2015-16): dual momentum flips between SPY/EFA/
  AGG while the vol cap whipsaws position size, paying turnover and
  mistimed exposure. Fast V-crashes (2020): 12m momentum cannot exit
  in time; the vol cap (63d trailing) is also slow, so only the put
  proxy cushions — and a 10%-OTM put covers just the tail beyond -10%.

PAPER-UNIQUE ITEMS:
  - Crash shield is AGG (aggregate bonds), not cash/T-bills — the
    absolute-momentum failure leg still earns bond carry.
  - Vol cap targets 10%/yr realized vol with a hard no-leverage cap
    (scale <= 1.0); the freed weight goes to BIL, not back to the
    signal asset.
  - Put hedge is LONG puts only (defined risk, max loss = premium),
    10% OTM, rolled monthly, held only while in stocks — never while
    the crash shield (AGG) is on.
  - gemvolcap_putproxy's option cost is a labeled proxy (BS-modeled,
    skew-marked-up), not a replication of quoted put prices.

DRAWDOWN ANATOMY:
  - Episode: 2020 COVID crash (OBSERVED): trough 2020-03-23 —
    gemvolcap_base -29.18%, gemvolcap_putproxy -21.86%. The 12m
    momentum signal held 100% SPY into the 33-day crash (Feb signal
    still bullish); the 63d vol cap had only shrunk to 0.62x by
    Feb-29. The modeled put cut ~7.3pp off the trough via its
    mark-to-market explosion, but a monthly-rolled 10%-OTM put cannot
    erase a -34% equity fall. Repo comparison: their unhedged core
    -28% over 2008-2026 matches our -29.18% closely; their hedged
    -13.44% used real VIX for SPY put pricing (richer crash cushion),
    and they warn the realized-vol proxy understates option economics
    ~25-30% — our -21.86% sits at the edge of their 6-basket hedged
    range (-12% to -22%). [observed 2026-10-14]
  - Episode: 2008 GFC (OBSERVED): calendar-2008 -1.7% both modes.
    The absolute-momentum filter exited to AGG in Jan 2008 and stayed
    there through Sep 2009 — the crash shield working as designed.
    [observed 2026-10-14]
  - Episode: 2022 bear market (OBSERVED): calendar-2022 -10.8% (base).
    Absolute filter moved to AGG, but AGG itself fell ~13% in the
    rate shock — the crash shield leaks when bonds and stocks fall
    together; the vol cap shrank the AGG position as its vol rose,
    limiting damage to -10.8%. [observed 2026-10-14]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (search "gemvolcap")
  - Full library run: data/final_summary_report.csv
  - Strategy-specific: data/gemvolcap_validation.csv (written by __main__)
  - Plots: plots/ (dashboard PNGs)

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

import numpy as np
import pandas as pd
from scipy.stats import norm

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["AGG", "BIL", "EFA", "SHY", "SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["gemvolcap_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Per-algorithm ticker roles.
_TICKERS = {
    "us": "SPY",  # US stocks (relative-momentum leg)
    "intl": "EFA",  # international stocks (relative-momentum leg)
    "bills": "BIL",  # T-bills — vol-cap remainder parking
    "shield": "AGG",  # crash shield when no equity beats T-bills
    # BIL starts May 2007; the 252d absolute-momentum hurdle uses SHY
    # (from Jul 2002) as the T-bill proxy — documented deviation.
    "cash_signal": "SHY",
}

MOM_WINDOW = 252  # 12-month momentum window (trading days)
VOL_WINDOW = 63  # vol-cap realized-vol window (trading days)
PUT_VOL_WINDOW = 21  # put-proxy vol window (trading days)
VOL_TARGET = 0.10  # 10%/yr realized-vol target
PUT_OTM = 0.90  # 10% out-of-the-money strike (S=1)
PUT_T = 1.0 / 12.0  # 1-month expiry
PUT_SKEW = 1.15  # skew markup on realized vol (mirrors repo's markup)


def _bs_put_price(sigma):
    """Black-Scholes price of a 1-month 10%-OTM put (S=1, r=0)."""
    return _bs_put(1.0, PUT_OTM, PUT_T, sigma)


def _bs_put(S, K, T, sigma):
    """Black-Scholes European put (r=0). S/K/T/sigma may be arrays."""
    S = np.asarray(S, dtype=float)
    K = np.asarray(K, dtype=float)
    T = np.asarray(T, dtype=float)
    sigma = np.asarray(sigma, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        d1 = (np.log(S / K) + 0.5 * sigma**2 * T) / (sigma * np.sqrt(T))
        d2 = d1 - sigma * np.sqrt(T)
        p = K * norm.cdf(-d2) - S * norm.cdf(-d1)
    p = np.where(np.isfinite(p) & (sigma > 0) & (T > 0), p, 0.0)
    return p if p.ndim else float(p)


# ============================================================
# GEM VOL-CAP MODE REGISTRY
# ============================================================
GEMVOLCAP_MODE_REGISTRY = {
    "gemvolcap_base": {
        "tickers": _TICKERS,
        "label": "GEM dual momentum + 10%/yr vol cap (no put hedge)",
        "put_hedge": False,
        "citation": (
            "Monthly: 12m SPY vs EFA, winner must beat T-bills "
            "else AGG; position scaled to min(1, 10%/63d realized "
            "vol), remainder BIL. donjuanbonbon/dual-momentum-bot "
            "rules 1-2."
        ),
    },
    "gemvolcap_putproxy": {
        "tickers": _TICKERS,
        "label": "GEM dual momentum + vol cap + modeled 10%-OTM put hedge",
        "put_hedge": True,
        "citation": (
            "Base rules plus: while in stocks, a monthly-rolled "
            "10%-OTM protective put, cost MODELED via Black-Scholes "
            "at 1.15x trailing-21d realized vol (no options data in "
            "library). LABELED RECONSTRUCTION-WITH-PROXY — modeled "
            "prices, not quotes; real insurance likely costs more."
        ),
    },
}

MODE_REGISTRY = GEMVOLCAP_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"GemVolCap": ["gemvolcap_base", "gemvolcap_putproxy"]}

EQUITIES = ("us", "intl")


class GemVolCap(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "GemVolCap":
        key = mode.lower()
        if key not in GEMVOLCAP_MODE_REGISTRY:
            raise ValueError(f"Unknown GemVolCap mode: {key}")
        cfg = GEMVOLCAP_MODE_REGISTRY[key].copy()
        tickers = kwargs.pop("tickers", cfg["tickers"])
        return GemVolCap(
            tickers=tickers,
            mode=key,
            put_hedge=kwargs.pop("put_hedge", cfg["put_hedge"]),
            **kwargs,
        )

    def __init__(self, tickers, mode="gemvolcap_base", put_hedge=False, **kwargs):
        super().__init__(min_history_months=12, **kwargs)
        self.tickers = dict(tickers)
        self.mode = mode
        self.put_hedge = put_hedge
        self.us = self.tickers["us"]
        self.intl = self.tickers["intl"]
        self.bills = self.tickers["bills"]
        self.shield = self.tickers["shield"]
        self.cash_signal = self.tickers["cash_signal"]
        self.investable = []
        # Filled by _compute_monthly_weights for the put-hedge step:
        # one row per month-end decision while in stocks ->
        # (equity leg ticker, vol-capped weight, modeled premium as a
        # fraction of equity notional).
        self._put_trades = None

    def _load_prices(self):
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).astype(float)
        px = px.sort_index()
        # Trading-days-only: drop weekend rows the panel carries.
        px = px[px.index.weekday < 5]
        needed = [self.us, self.intl, self.bills, self.shield, self.cash_signal]
        missing = [t for t in needed if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing: {missing}")
        return px[needed]

    def _compute_monthly_weights(self, px_daily):
        cols = [self.us, self.intl, self.bills, self.shield]
        us = px_daily[self.us].dropna()
        it = px_daily[self.intl].dropna()
        px_daily[self.shield].dropna()
        cs = px_daily[self.cash_signal].dropna()

        # 252d momentum (no lookahead: strictly past prices).
        mom_us = us / us.shift(MOM_WINDOW) - 1.0
        mom_it = it / it.shift(MOM_WINDOW) - 1.0
        mom_cs = cs / cs.shift(MOM_WINDOW) - 1.0

        # Trailing 63d realized annualized vol of each candidate, computed
        # on each ticker's own dropna'd series: the panel carries
        # market-holiday rows (NaN for ETFs), and a single holiday NaN
        # inside a rolling window would poison the whole window.
        vol = {}
        for t, role in ((self.us, "us"), (self.intl, "intl"), (self.shield, "shield")):
            s = px_daily[t].dropna().pct_change(fill_method=None)
            vol[role] = s.rolling(VOL_WINDOW).std() * np.sqrt(252)

        # Trailing 21d realized vol (put pricing), equities only.
        vol21 = {}
        for t, role in ((self.us, "us"), (self.intl, "intl")):
            s = px_daily[t].dropna().pct_change(fill_method=None)
            vol21[role] = s.rolling(PUT_VOL_WINDOW).std() * np.sqrt(252)

        # First valid date per ticker: never hold an asset before its
        # inception (e.g. AGG starts Sep 2003; the momentum history from
        # SHY/SHY-proxy lets signals start earlier).
        first_valid = {
            r: px_daily[t].dropna().index.min()
            for t, r in ((self.us, "us"), (self.intl, "intl"), (self.shield, "shield"), (self.bills, "bills"))
        }

        months = (
            px_daily[px_daily.notna().any(axis=1)]
            .index.to_series()
            .groupby(px_daily[px_daily.notna().any(axis=1)].index.to_period("M"))
            .tail(1)
            .index
        )
        B = pd.DataFrame(0.0, index=months, columns=cols)
        self.investable = cols
        put_trades = []

        for rdate in months:
            # Last daily observation on or before month-end (no lookahead).
            d = px_daily.index[px_daily.index <= rdate].max()
            if pd.isna(d):
                continue
            try:
                r_us, r_it, r_cs = mom_us.loc[d], mom_it.loc[d], mom_cs.loc[d]
            except KeyError:
                continue
            if not all(np.isfinite([r_us, r_it, r_cs])):
                continue
            # Dual momentum with absolute T-bill filter; ties -> home (SPY).
            if r_us > r_cs and r_us >= r_it:
                chosen, crole = self.us, "us"
            elif r_it > r_cs and r_it > r_us:
                chosen, crole = self.intl, "intl"
            else:
                chosen, crole = self.shield, "shield"
            # Data-availability guard: never hold an asset before its
            # inception — the crash shield falls back to T-bills.
            if d < first_valid[crole]:
                chosen, crole = self.bills, "bills"
            try:
                v = vol[crole].loc[d]
            except KeyError:
                v = np.nan
            scale = 1.0 if not np.isfinite(v) or v <= 0 else min(1.0, VOL_TARGET / v)
            B.loc[rdate, chosen] = scale
            # When the availability guard fired, chosen IS the bills leg
            # (scale is 1.0) and there is no remainder to assign — the old
            # code overwrote the 1.0 with 1.0 - scale = 0.0, an all-zero
            # row. Only top up the bills leg when it is not the chosen leg.
            if chosen != self.bills:
                B.loc[rdate, self.bills] = 1.0 - scale

            if self.put_hedge and crole in ("us", "intl"):
                try:
                    s21 = vol21[crole].loc[d]
                except KeyError:
                    s21 = np.nan
                if np.isfinite(s21) and s21 > 0:
                    premium = _bs_put_price(PUT_SKEW * s21)
                    put_trades.append({"decision": rdate, "leg": chosen, "w_eq": scale, "premium": premium})

        self._put_trades = pd.DataFrame(put_trades)
        # Daily vol series (dropna'd index) for the put's mark-to-market.
        self._vol21_daily = vol21

        # Trim pre-history: no weights before first valid signal.
        active = B.sum(axis=1) > 1e-12
        if not active.any():
            return B
        first_r = B.index[active][0]
        B = B.loc[first_r:].reindex(months).ffill().fillna(0.0)

        sums = B.sum(axis=1)
        bad = active.reindex(months).fillna(False) & ~np.isclose(sums.values, 1.0, atol=1e-10)
        if bad.any():
            raise RuntimeError(f"GemVolCap weights do not sum to 1.0. First bad: {B.index[bad][0]}")
        return B

    def _apply_put_hedge(self, px, B_m, X_d):
        """Mark the modeled put hedge to market daily.

        For each month-end decision made while in stocks, buy a 10%-OTM
        1-month put struck at 0.90 x the decision close and hold to
        expiry, repricing it daily with Black-Scholes at
        1.15 x trailing-21d realized vol (skew markup). When the equity
        leg is EFA, the put is written on SPY (the repo's beta proxy --
        "not perfectly matched"). The put's daily P&L, scaled by the
        vol-capped equity weight, is added to the hedge-underlying
        leg's return. No lookahead: strike, premium vol, and weight are
        fixed at the decision date; daily repricing uses only past
        prices (trailing vol) and the day's own close.
        """
        if not self.put_hedge or self._put_trades is None or len(self._put_trades) == 0:
            return X_d
        X_d = X_d.copy()
        months = B_m.index
        for _, tr in self._put_trades.iterrows():
            d_dec, leg, _w_eq = tr["decision"], tr["leg"], tr["w_eq"]
            if d_dec not in months:
                continue
            # Repo rule: international sleeves hedged with SPY puts.
            hedge_ticker = self.us if leg == self.intl else leg
            hedge_role = "us" if leg in (self.us, self.intl) else None
            if hedge_role is None:
                continue
            i = months.get_loc(d_dec)
            d_end = months[i + 1] if i + 1 < len(months) else px.index.max()
            days = px.index[(px.index > d_dec) & (px.index <= d_end)]
            if len(days) == 0:
                continue
            hp = px[hedge_ticker].dropna()
            try:
                s_dec = hp.loc[d_dec]
            except KeyError:
                continue
            s_t = hp.reindex(days).ffill().values
            if not np.isfinite(s_dec) or s_dec <= 0 or not np.all(np.isfinite(s_t)):
                continue
            vol_s = self._vol21_daily[hedge_role]
            try:
                sig_dec = PUT_SKEW * vol_s.loc[d_dec]
            except KeyError:
                continue
            if not np.isfinite(sig_dec) or sig_dec <= 0:
                continue
            sig_t = PUT_SKEW * vol_s.reindex(days).ffill().values
            sig_t = np.where(np.isfinite(sig_t) & (sig_t > 0), sig_t, sig_dec)
            strike = PUT_OTM * s_dec
            n = len(days)
            t_left = (n - np.arange(n)) / 252.0
            v_buy = _bs_put(s_dec, strike, n / 252.0, sig_dec) / s_dec
            v_t = _bs_put(s_t, strike, t_left, sig_t) / s_dec
            # Daily put P&L per unit of equity notional; on each day the
            # strategy holds w_eq on the equity leg, so adding the raw
            # P&L to the leg's return contributes w_eq * P&L.
            # NOTE: accrue to `leg` (the held column), not `hedge_ticker`:
            # when leg=EFA the book weight sits on EFA, so P&L added to
            # SPY's column would be multiplied by zero weight and lost.
            dpnl = np.diff(np.concatenate([[v_buy], v_t]))
            X_d.loc[days, leg] = X_d.loc[days, leg].values + dpnl
        return X_d

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0) -> AlgoResult:
        px = prices_daily if prices_daily is not None else self._load_prices()
        B_m = self._compute_monthly_weights(px)
        start = B_m[B_m.sum(axis=1) > 1e-12].index.min()
        px = px.loc[start:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        X_d = self._apply_put_hedge(px, B_m, X_d)
        keep = [c for c in self.investable if c in px.columns]
        X_d, B_m = X_d[keep], B_m[keep]
        # Convention A: B_d[t] = weights decided at close t (no lookahead);
        # the runner's B.shift(1) applies the one-day execution lag.
        B_d = B_m.reindex(px.index).ffill().fillna(0.0)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self.run_daily_direct(S)


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    rows = []
    for mode in GEMVOLCAP_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = GemVolCap.from_registry(mode)
            res = algo.run(None)
            s = compute_stats((1 + (res.B.shift(1) * (res.X - 1)).sum(axis=1)).cumprod())
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  "
                f"({s['Start']} -> {s['End']})"
            )
            rows.append(
                {
                    "mode": mode,
                    "CAGR": s["CAGR"],
                    "Sharpe": s["Sharpe"],
                    "MaxDD": s["MaxDD"],
                    "start": str(s["Start"]),
                    "end": str(s["End"]),
                }
            )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "error": str(e)})
    out_path = os.path.join(DATA, "gemvolcap_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
