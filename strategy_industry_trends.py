#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
INDUSTRY TRENDS (Antonacci et al. — 2025 Charles H. Dow Award) — absolute
trend-following on each of the 48 Kenneth French industries, daily.

SOURCE:
  - Paper/site: Gary Antonacci with Concretum Group, "A Century of Profitable
    Industry Trends" (SSRN), awarded the 2025 Charles H. Dow Award by the CMT
    Association. Rules cross-checked against the companion replication article
    "Backtest a Profitable Trend-Following Strategy using Python"
    (Concretum Group Substack), which publishes the exact entry/exit/sizing
    formulas and parameter values used below.
  - URL: https://papers.ssrn.com (search "A Century of Profitable Industry
    Trends"); replication article https://concretumgroup.substack.com/p/
    backtest-a-profitable-trend-following
  - Replication status: verified replication of the disclosed rules; the
    paper's headline century numbers are the validation target.
  - What was implemented: per-industry absolute trend-following on daily
    French 48-industry total returns (1926-07-01 -> 2026-08-31):
      ENTRY:  long opened when Price(t) >= UpperBand(t-1), where
              UpperBand = min(DonchianUp(20), KeltnerUp(20,2)).
      Keltner (close-only data): EMA(Price,n) +/- 1.4*k*mean(|dPrice|, n),
              the 1.4 factor converting mean-absolute-change to an ATR proxy.
              Upper uses n=20,k=2; lower uses n=40,k=2 (slower lower band is
              an intentional economic bias toward staying long through
              pullbacks).
      DonchianUp(20)/DonchianDown(40) = rolling max/min of close.
      EXIT:   ratcheted trailing stop Stop(t+1) = max(Stop(t), LowerBand(t)),
              LowerBand = max(DonchianDown(40), KeltnerDown(40,2)); the
              position is closed when price closes through the stop. The stop
              is never moved down. ~85% of exits are Keltner lower-band stops.
      SIZING: vol target 1.5%/N per industry (N=48), w = (0.015/N)/sigma(j,t);
              total exposure capped at 200% (scaled down proportionally),
              single industry capped at 20%. ~99.5% of days are sized by the
              vol target; the leverage cap binds ~0.5% of days.
      Cash: idle cash earns the T-bill return; exposure above 100% is
            borrowed at the T-bill rate. Daily rebalance.
  - Deviations: (1) signals computed at close t are applied to day t+1
    (next-day execution, no lookahead; French data has no opens); the paper's
    notebook marks positions daily and the exact execution lag there is not
    disclosed — next-day is the conservative choice. (2) sigma(j,t) window is
    not disclosed; 20-day rolling std of daily returns is used (documented
    assumption A1). (3) No commissions/slippage, exactly as the paper's
    century backtest (cost sensitivity is covered in the paper's separate ETF
    section, not replicated here). (4) Industries with <60 valid observations
    are not traded; N=48 fixed for sizing.
  - Validation: paper reports 18.2% CAGR, 12.6% vol, Sharpe 1.39, MaxDD -33%,
    1926-2024 ($1 -> ~$25M vs ~$16,000 for buy-and-hold). Our replication
    (next-day execution, 1926-09-13 -> 2026-08-31): indtrend_vw 17.87% CAGR /
    11.94% vol / 1.38 Sharpe / -28.91% MaxDD — matches the paper within the
    expected band for the longer window and conservative execution lag.
    indtrend_ew (equal-weighted panel variant, not in the paper): 34.13% /
    12.35% / 2.34 / -23.83% — the EW panel's small-industry tilt amplifies
    the trend premium; kept as a documented variant, not the replication.

ALGORITHM INTUITION:
  Each industry is traded on its own price history — no cross-sectional
  ranking, nothing shorted. The system waits for a trend to appear (breakout
  above the tighter of two upper bands), rides it with a ratcheted trailing
  stop that never gives back protection, and sizes every active industry to
  the same volatility so each contributes roughly equal risk. It replicates
  discretionary CTA-style trading: get in when the trend shows, get out when
  it's gone, keep the long-term equity risk premium the rest of the time.

WHEN IT WORKS:
  Sustained multi-month industry trends (post-war expansions, commodity
  supercycles, tech leadership regimes). The vol-target sizing keeps
  participation high in strong years (participation >1 in up years per the
  paper) while the trailing stops cut losers.

WHEN IT DOESN'T:
  Sharp trend endings — daily skew is more negative than the market; a few
  bad days can give back recent gains (monthly/yearly skew stays positive).
  Choppy range-bound markets generate repeated breakout/stop-out whipsaws.
  The paper notes the worst calendar year is about -15% and participation in
  down years is ~0.31, so it still loses in bad years, just less.

PAPER-UNIQUE ITEMS:
  - Oct 2026 execution-timing fix: res.B now carries the decided-at-close weights w instead of the forward-shifted W used by the internal engine; returning W double-shifted every signal by a day under the runner. Internal _port/_equity unchanged.
  - Asymmetric bands: 20-day upper / 40-day lower for both Donchian and
    Keltner (economic bias to staying long through pullbacks).
  - ATR proxy for close-only data: 1.4 * mean(|dPrice|) instead of true ATR.
  - Entry needs only ONE upper band (tighter of the two); exit uses the MORE
    CONSERVATIVE lower band (higher of the two), then ratchets.
  - Vol targeting at 1.5%/N per industry with 200% gross cap and 20% single
    cap; leverage financed at T-bill.
  - Paper: ~69% of entries from Donchian, ~31% from Keltner; ~85% of exits
    from the Keltner lower band.

DRAWDOWN ANATOMY:
  - Paper MaxDD -33% (vs -84% buy-and-hold); worst calendar year ~-15%.
    (Observed, from the paper.)
  - Mechanism: trend-following exits are reactive — the trailing stop only
    fires after price has already fallen through it, so violent reversals
    (e.g., 1987-style gaps, COVID-crash velocity) inflict the full drop from
    peak to stop before the system goes flat. (Inferred from the stop
    mechanics; the paper does not date its worst episode.)
  - 1933 sizing note: the paper reports 1-year average gross notional as low
    as ~18% in 1933 — in the deepest deflationary grind almost no industry
    holds an uptrend, so the system correctly sits mostly in T-bills.
    (Observed, from the paper.)
  - Lesson: the edge is regime participation (up-year participation >1,
    down-year ~0.31), not crash prediction; expect to give back the last leg
    of every trend.

WHERE TO FIND RESULTS:
  - Paper map: add row for "industry_trends" in data/paper_algorithm_map.csv.
  - Run: python3 strategy_industry_trends.py (prints CAGR/Sharpe/MaxDD per
    mode and writes plots/strategy_industry_trends_<mode>.png).
  - Data: data/french_48_industry_vw_daily.parquet,
    data/french_48_industry_ew_daily.parquet, data/french_rf_daily.parquet
    (built by data/pull_french_industry_daily.py).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the matching
  sections above; stale docs are worse than no docs. The entry/exit
  parameters (20/40-day, k=2, 1.4 ATR proxy, 1.5% vol target, 200%/20% caps)
  are PAPER-SPECIFIED — do not "optimize" them without marking the file
  "needs review" and recording the deviation. Assumptions A1-A4 are listed
  at the bottom; changing any assumption requires re-validation against the
  paper's 18.2%/1.39/-33% targets.

Assumptions:
  A1: sigma(j,t) = 20-day rolling std of daily returns (window undisclosed).
  A2: signals at close t applied to t+1 (next-day execution; paper's exact
      execution lag undisclosed; French data has no opens).
  A3: industries need 60+ valid daily obs before trading; N=48 fixed.
  A4: no commissions/slippage (matches the paper's century backtest).
"""

import os

import numpy as np
import pandas as pd

from algo import Algo, AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["SPY"],
    "fmp": [],
    "fred": [],
    "parquet": [
        "french_48_industry_ew_daily.parquet",
        "french_48_industry_vw_daily.parquet",
        "french_rf_daily.parquet",
    ],
    "csv": [],
}

HERE = os.path.dirname(os.path.abspath(__file__))
VW_PATH = os.path.join(HERE, "data", "french_48_industry_vw_daily.parquet")
EW_PATH = os.path.join(HERE, "data", "french_48_industry_ew_daily.parquet")
RF_PATH = os.path.join(HERE, "data", "french_rf_daily.parquet")

# --- paper parameters ---
UP_DAY = 20  # Donchian/Keltner upper lookback (days)
DOWN_DAY = 40  # Donchian/Keltner lower lookback (days)
KELT_K = 2  # Keltner band multiple
ATR_PROXY = 1.4  # mean(|dPrice|) -> ATR conversion (close-only data)
VOL_TARGET = 0.015  # portfolio vol target per industry slice (1.5%/N)
MAX_LEV = 2.0  # gross exposure cap
MAX_SINGLE = 0.20  # single-industry cap
VOL_WINDOW = 20  # A1: recent-vol window (days)
MIN_VALID = 60  # A3: min valid obs before an industry is tradable
N_IND = 48

_TICKERS = {
    "universe": "French 48 industry daily panel (value- or equal-weighted)",
    "cash": "1-month T-bills (French daily RF)",
}

MODE_REGISTRY = {
    "indtrend_vw": {"mode": "indtrend_vw", "tickers": dict(_TICKERS)},
    "indtrend_ew": {"mode": "indtrend_ew", "tickers": dict(_TICKERS)},
}
MODE_PARAMS = list(MODE_REGISTRY)


def load_panels(prices_daily=None):
    if prices_daily is not None:
        rf = pd.read_parquet(RF_PATH)["RF"] / 100.0
        px = prices_daily.sort_index()
        return px, px, rf.sort_index()
    vw = pd.read_parquet(VW_PATH).replace(-99.99, np.nan).replace(-999, np.nan) / 100.0
    ew = pd.read_parquet(EW_PATH).replace(-99.99, np.nan).replace(-999, np.nan) / 100.0
    rf = pd.read_parquet(RF_PATH)["RF"] / 100.0
    return vw.sort_index(), ew.sort_index(), rf.sort_index()


def daily_stats(equity):
    eq = equity.dropna()
    years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1
    drets = eq.pct_change().dropna()
    vol = drets.std() * np.sqrt(252)
    sharpe = (drets.mean() * 252 / vol) if vol > 0 else 0.0
    maxdd = (eq / eq.cummax() - 1).min()
    return {
        "Start": eq.index[0].date(),
        "End": eq.index[-1].date(),
        "CAGR": cagr,
        "Vol": vol,
        "Sharpe": sharpe,
        "MaxDD": maxdd,
    }


class IndustryTrends(Algo):
    """Antonacci (2025 Dow Award): per-industry absolute trend-following.

    Modes:
      - "indtrend_vw": value-weighted French 48 panel (primary).
      - "indtrend_ew": equal-weighted French 48 panel (robustness variant).
    """

    PIT_MANAGED_UNIVERSE = True  # #25: loads own panel; runner supplies minimal frame

    PRICE_TYPE = "absolute"

    def __init__(self, mode="indtrend_vw", config=None, **kwargs):
        super().__init__(**kwargs)
        self.config = config if config is not None else {}
        self.mode = mode
        self._data = None

    @classmethod
    def from_registry(cls, mode="indtrend_vw", **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown IndustryTrends mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg.update(kwargs)
        return cls(config=cfg, **cfg)

    def _get_data(self, prices_daily=None):
        if prices_daily is not None:
            return load_panels(prices_daily)
        if self._data is None:
            self._data = load_panels()
        return self._data

    def _run_backtest(self, initial_wealth=1.0, prices_daily=None):
        vw, ew, rf = self._get_data(prices_daily)
        rets = vw if self.mode == "indtrend_vw" else ew
        cols = list(rets.columns)
        # reconstruct price indices from daily total returns
        px = (1.0 + rets.fillna(0.0)).cumprod()
        # mask: only count history where the industry actually has data
        valid = rets.notna()
        nvalid = valid.cumsum()

        ema_up = px.ewm(span=UP_DAY, adjust=False).mean()
        ema_dn = px.ewm(span=DOWN_DAY, adjust=False).mean()
        abs_chg = px.diff().abs()
        mean_abs_up = abs_chg.rolling(UP_DAY, min_periods=UP_DAY).mean()
        mean_abs_dn = abs_chg.rolling(DOWN_DAY, min_periods=DOWN_DAY).mean()
        kelt_up = ema_up + ATR_PROXY * KELT_K * mean_abs_up
        kelt_dn = ema_dn - ATR_PROXY * KELT_K * mean_abs_dn
        donch_up = px.rolling(UP_DAY, min_periods=UP_DAY).max()
        donch_dn = px.rolling(DOWN_DAY, min_periods=DOWN_DAY).min()

        upper_band = pd.DataFrame(np.minimum(donch_up.values, kelt_up.values), index=px.index, columns=cols)
        lower_band = pd.DataFrame(np.maximum(donch_dn.values, kelt_dn.values), index=px.index, columns=cols)
        sigma = rets.rolling(VOL_WINDOW, min_periods=VOL_WINDOW).std()

        idx = px.index
        n = len(idx)
        in_pos = np.zeros(len(cols), dtype=bool)
        stop = np.full(len(cols), np.nan)
        # weights decided at close t apply to day t+1 (A2)
        w = np.zeros((n, len(cols)))
        tradable = (nvalid >= MIN_VALID).values & valid.values

        for t in range(1, n):
            px_t = px.values[t]
            ub_prev = upper_band.values[t - 1]
            lb_prev = lower_band.values[t - 1]
            sig_t = sigma.values[t]
            trd = tradable[t]
            # exits first: close through the ratcheted stop
            for j in range(len(cols)):
                if in_pos[j] and trd[j]:
                    if not np.isnan(lb_prev[j]):
                        stop[j] = lb_prev[j] if np.isnan(stop[j]) else max(stop[j], lb_prev[j])
                    if px_t[j] < stop[j]:
                        in_pos[j] = False
                        stop[j] = np.nan
            # entries: breakout above the tighter upper band
            for j in range(len(cols)):
                if (not in_pos[j]) and trd[j] and not np.isnan(ub_prev[j]):
                    if px_t[j] >= ub_prev[j]:
                        in_pos[j] = True
                        stop[j] = lb_prev[j]
            # vol-target sizing on active industries
            raw = np.zeros(len(cols))
            for j in range(len(cols)):
                if in_pos[j] and trd[j] and sig_t[j] > 1e-12:
                    raw[j] = (VOL_TARGET / N_IND) / sig_t[j]
            raw = np.minimum(raw, MAX_SINGLE)
            gross = raw.sum()
            if gross > MAX_LEV:
                raw *= MAX_LEV / gross
            w[t] = raw  # earns day t+1's return

        # portfolio: rf + sum(w * (r - rf))  (leverage financed at T-bill).
        # Weights decided at close t earn day t+1's return (A2: next-day
        # execution, no lookahead) -> shift weights forward one day.
        r = rets.values
        rf_d = rf.reindex(idx).fillna(0.0).values.reshape(-1, 1)
        rfill = np.where(np.isnan(r), 0.0, r)
        w_shift = np.zeros_like(w)
        w_shift[1:] = w[:-1]
        W = pd.DataFrame(w_shift, index=idx, columns=cols)
        port = rf_d[:, 0] + (w_shift * (rfill - rf_d)).sum(axis=1)
        equity = pd.Series(initial_wealth * np.cumprod(1.0 + port), index=idx)
        # no weights before warmup: first day with any position
        first = next((t for t in range(n) if w[t].sum() > 1e-12), None)
        if first is not None:
            W = W.iloc[first:]
            equity = equity.iloc[first:]
        # Repo Convention A for res.B/res.X (the runner applies B.shift(1)):
        # B[t] must be the weights DECIDED at close t (w above), not the
        # forward-shifted W used by the internal engine. Returning W here
        # double-shifted every signal by a day under the runner.
        # Fixed Oct 2026.
        W_out = pd.DataFrame(w, index=idx, columns=cols)
        if first is not None:
            W_out = W_out.iloc[first:]
        res = AlgoResult((1.0 + rets.fillna(0.0)).loc[W_out.index], W_out, initial_wealth=initial_wealth)
        res.mode = self.mode
        res._port = pd.Series(port, index=idx).loc[W_out.index]
        res._equity = equity
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        return self._run_backtest()

    def run_daily_direct(self, prices_daily=None, initial_wealth=1.0):
        if prices_daily is None:
            return self._run_backtest(initial_wealth=initial_wealth, prices_daily=None)
        else:
            return self._run_backtest(initial_wealth=initial_wealth, prices_daily=prices_daily)


def main():
    from utils_plotting import plot_standard_dashboard

    print("Industry Trends — Antonacci (2025 Dow Award), French 48 daily")
    vw, ew, rf = load_panels()
    bench = (1.0 + vw.mean(axis=1)).cumprod()
    for mode in MODE_PARAMS:
        algo = IndustryTrends.from_registry(mode)
        res = algo._run_backtest()
        equity = res._equity
        stats = daily_stats(equity)
        print(
            f"{mode:14s} {stats['Start']} -> {stats['End']}  "
            f"CAGR={stats['CAGR']:7.2%} Vol={stats['Vol']:5.2%} "
            f"Sharpe={stats['Sharpe']:5.2f} MaxDD={stats['MaxDD']:7.2%}"
        )
        out = os.path.join(HERE, "plots", f"strategy_industry_trends_{mode}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        try:
            plot_standard_dashboard(
                equity, bench.loc[equity.index], res._port.loc[equity.index], res.B, f"Industry Trends ({mode})"
            )
            print("  plot saved via utils_plotting")
        except Exception as e:
            print(f"  plot skipped: {e}")


if __name__ == "__main__":
    main()
