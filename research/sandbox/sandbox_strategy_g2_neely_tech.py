def load_premium_panel() -> pd.DataFrame:
    """Shiller price, total-return equity premium, and the eight price signals."""
    ensure_cache("shiller_ie_monthly.parquet")
    ensure_cache("french_ff3_monthly.parquet")
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Neely, Rapach, Tu and Zhou technical-indicator equity-premium timing.

SOURCE: Christopher J. Neely, David E. Rapach, Jun Tu and Guofu Zhou,
"Forecasting the Equity Risk Premium: The Role of Technical Indicators",
SSRN 1568267 (same paper as SSRN 1787554). Management Science 60(7), 2014.
https://ssrn.com/abstract=1568267
PDF: docs/literature/ssrn-1568267.pdf
Replication status: partial. Price-based rules are implemented. The 14
macroeconomic predictors are out of scope (G6). Volume rules need monthly
volume from 1950; the bundled SPY volume starts in January 1999, so VOL
is a flagged partial mode and is not compared with Table 5.
What was implemented: MA(s, l) for s in {1, 2, 3} and l in {9, 12}, and
MOM(m) for m in {9, 12}, on the Shiller price index. Each binary signal
enters a bivariate predictive regression of the next month's equity premium,
estimated recursively. The investor has relative risk aversion 5, variance
from a 60-month window, and the equity weight clipped to [0, 1.5]
(equations 29-30 and footnote 31). A price-only principal-component
forecast uses the same eight signals. The paper's PC-TECH uses all 14
indicators, including six volume rules, so the PC mode is approximate.
Initial estimation is 1950-12 through 1965-12. Evaluation in the paper is
1966-01 through 2011-12. Later months keep the same rule and are labelled
as an extension.
Deviations: Shiller price and dividend instead of the paper's S&P 500 and
Goyal-Welch premium; French RF instead of the paper's T-bill; no NBER
expansion/recession split; PC uses 8 indicators and searches K = 1..4 by
adjusted R-squared (the paper's maximum K when technical and macro
predictors are pooled). 1787554 is not a second strategy.
Validation: Table 5 monthly Sharpe (mean excess / std excess, not
annualised) for 1966-01 to 2011-12, 552 months, matches the paper's
length. Our Shiller premium over 1951-2011 is mean 0.53% and std 3.55%
versus the paper's 0.47% and 4.26%, so several rules come out stronger
than Table 5. Closest price rule is MA(2,12): our monthly Sharpe 0.131
and CER gain 3.39% versus the paper's 0.12 and 3.17%. Historical-average
monthly Sharpe 0.066 versus 0.05 (CER level 3.79% versus 3.54%).
Price-only PC monthly Sharpe 0.177 and CER gain 5.25% versus PC-TECH
0.10 and 2.49%; that gap is expected because the paper's PC-TECH uses
14 indicators including volume. Buy rates on MA(2,12) are about 70%,
inside the paper's 66-72% range. Canonical library stats on the same
1966-2011 MA(2,12) book: CAGR 10.4%, vol 11.8%, Sharpe 0.88, MaxDD
-35.4%. The 2012-2023 extension, rule unchanged: CAGR 10.3%, vol 13.1%,
Sharpe 0.79, MaxDD -28.4%.

ALGORITHM INTUITION: A short moving average above a long one, or a price
above its level 9 or 12 months ago, has historically lined up with a higher
equity premium the next month. The strategy does not treat that as an
on/off switch. It estimates how large the premium is after a buy signal
and after a sell signal, then sizes the equity position for an investor
who dislikes variance.

WHEN IT WORKS: In the paper, the price rules' monthly Sharpes over
1966-2011 sit between 0.07 and 0.12, against 0.05 for the historical-average
forecast. MA(2,12) is the strongest price rule in Table 5 (Sharpe 0.12,
CER gain 3.17%).
WHEN IT DOESN'T: The same table shows the CER gain of every technical rule
is negative in expansions and large only in recessions. A investor who
is not in those recession months does not get the headline gain. Volume
rules cannot be checked on the paper's sample with the bundled data.

PAPER-UNIQUE ITEMS:
- MA(s,l): buy if the mean of the last s prices is at least the mean of
  the last l prices. MOM(m): buy if P_t >= P_{t-m}. Both include today's
  price. The signal at t forecasts the premium of t+1.
- Regression sample for the published OOS design starts with the December
  1950 signal. Earlier Shiller history is used only to fill the moving
  averages. It is not added to the regression.
- gamma = 5. Variance is the trailing 60-month variance of the premium.
  Weight = (1/gamma) * forecast / variance, then clipped to [0, 1.5].
- Monthly Sharpe in Table 5 is not annualised.
- CER gain reported by the paper is 1200 times the difference in monthly
  certainty equivalents versus the historical-average forecast.
- VOL(1,12) uses summed SPY volume from 1999 and an initial window through
  2014-12. It is not a Table 5 replication.
- Macro variables are not in this file.

DRAWDOWN ANATOMY:
Table 5 does not report drawdowns. Observed on the MA(2,12) book,
1966-01 to 2011-12, Shiller total return:
1. 1987-09 to 1987-11: -35.4%. Cause: the October 1987 crash arrived
   while the moving-average signal was still a buy. Recovery: January
   1992. Lesson: a monthly trend rule does not exit a one-month crash.
2. 1969-01 to 1970-05: -30.0%. Cause: the 1969-70 bear market. Recovery:
   April 1971.
3. 1966-02 to 1966-10: -19.2%. Cause: the 1966 decline, early in the
   out-of-sample window. Recovery: August 1967.
All three are observed on this sample, not taken from the paper.

WHERE TO FIND RESULTS:
- Sandbox file: research/sandbox/sandbox_strategy_g2_neely_tech.py
- Tests: tests/test_g2_trend_20261128.py
- Duplicate paper: SSRN 1787554 is this paper and has no separate file.
- Paper map: not registered. Promotion was not requested.
- Run: python research/sandbox/sandbox_strategy_g2_neely_tech.py

MAINTENANCE NOTE FOR AI AGENTS: This file follows the TAA Strategy Library standard.
If you modify the strategy logic, thresholds, universe, rebalancing rules, or data sources,
you MUST update the SOURCE, PAPER-UNIQUE ITEMS, and WHERE TO FIND RESULTS sections above.
Stale documentation is worse than no documentation. When in doubt, mark a section as
"needs review" rather than leaving it incorrect. See docs/AGENT_PROCEDURES.md for the
full procedural guide.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from research.sandbox.g2_trend_common import (  # noqa: E402
    DATA,
    canonical_stats,
    ensure_offline,
    french_rf_on_dates,
    level_from_simple,
    shiller_monthly,
)
from research.sandbox.litscan_common import algo_result_from_weights  # noqa: E402

ensure_offline()
GAMMA = 5.0
WEIGHT_CAP = 1.5
VAR_WINDOW = 60
ESTIMATION_START = pd.Timestamp("1950-12-31")
OOS_START = pd.Timestamp("1966-01-01")
PAPER_END = pd.Timestamp("2011-12-31")
K_MAX = 4
MA_PAIRS = [(1, 9), (1, 12), (2, 9), (2, 12), (3, 9), (3, 12)]
MOM_WINDOWS = (9, 12)

# Table 5 monthly Sharpe and annualised CER gain (percent) for the price rules.
TABLE5 = {
    "ma_1_9": {"sharpe": 0.08, "cer_gain": 1.69},
    "ma_1_12": {"sharpe": 0.11, "cer_gain": 2.91},
    "ma_2_9": {"sharpe": 0.09, "cer_gain": 2.08},
    "ma_2_12": {"sharpe": 0.12, "cer_gain": 3.17},
    "ma_3_9": {"sharpe": 0.11, "cer_gain": 2.54},
    "ma_3_12": {"sharpe": 0.08, "cer_gain": 1.40},
    "mom_9": {"sharpe": 0.07, "cer_gain": 1.38},
    "mom_12": {"sharpe": 0.07, "cer_gain": 1.32},
    "historical_average": {"sharpe": 0.05, "cer_level": 3.54},
    "pc_tech_price": {"sharpe": 0.10, "cer_gain": 2.49, "note": "paper PC-TECH uses 14 indicators"},
}


def _registry() -> dict:
    reg = {
        "historical_average": {
            "tickers": {"equity": "MKT", "cash": "CASH"},
            "params": {"kind": "ha", "signal": None},
            "description": "Campbell-Thompson historical-average premium forecast, gamma=5.",
        }
    }
    for s, l in MA_PAIRS:
        reg[f"ma_{s}_{l}"] = {
            "tickers": {"equity": "MKT", "cash": "CASH"},
            "params": {"kind": "bivariate", "signal": f"MA_{s}_{l}"},
            "description": f"Bivariate predictive regression on MA({s},{l}), gamma=5, weight in [0, 1.5].",
        }
    for m in MOM_WINDOWS:
        reg[f"mom_{m}"] = {
            "tickers": {"equity": "MKT", "cash": "CASH"},
            "params": {"kind": "bivariate", "signal": f"MOM_{m}"},
            "description": f"Bivariate predictive regression on MOM({m}), gamma=5, weight in [0, 1.5].",
        }
    reg["pc_tech_price"] = {
        "tickers": {"equity": "MKT", "cash": "CASH"},
        "params": {"kind": "pc", "signal": None},
        "description": "Principal components of the eight price indicators. Approximate versus 14-indicator PC-TECH.",
    }
    reg["vol_1_12"] = {
        "tickers": {"equity": "MKT", "cash": "CASH"},
        "params": {"kind": "volume", "signal": "VOL_1_12"},
        "description": "PARTIAL. VOL(1,12) from SPY volume starting 1999. Not the Table 5 sample.",
    }
    return reg


NEELY_TECH_MODE_REGISTRY = _registry()
MODES = {"NeelyTechEquityPremium": list(NEELY_TECH_MODE_REGISTRY)}

DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["shiller_ie_monthly.parquet", "french_ff3_monthly.parquet", "spy_ohlc_daily.parquet"],
    "csv": [],
}


def moving_average_signal(price: pd.Series, short: int, long: int) -> pd.Series:
    """1 when the short mean is at least the long mean, including today's price."""
    if short >= long:
        raise ValueError("short window must be shorter than the long window")
    ma_s = price.rolling(short, min_periods=short).mean()
    ma_l = price.rolling(long, min_periods=long).mean()
    signal = pd.Series(np.nan, index=price.index, dtype=float)
    known = ma_s.notna() & ma_l.notna()
    signal = signal.where(~known, np.where(ma_s >= ma_l, 1.0, 0.0))
    return signal.rename(f"MA_{short}_{long}")


def momentum_signal(price: pd.Series, months: int) -> pd.Series:
    """1 when today's price is at least the price `months` ago."""
    lagged = price.shift(months)
    signal = pd.Series(np.nan, index=price.index, dtype=float)
    known = price.notna() & lagged.notna()
    signal = signal.where(~known, np.where(price >= lagged, 1.0, 0.0))
    return signal.rename(f"MOM_{months}")


def price_signals(price: pd.Series) -> pd.DataFrame:
    frames = [moving_average_signal(price, s, l) for s, l in MA_PAIRS]
    frames.extend(momentum_signal(price, m) for m in MOM_WINDOWS)
    return pd.concat(frames, axis=1)


def on_balance_volume_signal(monthly_price: pd.Series, monthly_volume: pd.Series, short: int, long: int) -> pd.Series:
    """VOL(s, l) from Granville on-balance volume, equations 7-9.

    D_t is 1 when the price change is >= 0, including a flat month.
    """
    change = monthly_price.diff()
    known = change.notna() & monthly_volume.notna()
    direction = pd.Series(np.where(change >= 0, 1.0, -1.0), index=monthly_price.index)
    contrib = (monthly_volume.astype(float) * direction).where(known, 0.0)
    # A leading gap must not poison the cumulative sum.
    obv = contrib.cumsum().where(known.cumsum() > 0)
    return moving_average_signal(obv, short, long).rename(f"VOL_{short}_{long}")


def load_premium_panel() -> pd.DataFrame:
    """Shiller price, total-return equity premium, and the eight price signals."""
    sh = shiller_monthly()
    rf = french_rf_on_dates(sh.index, "M")
    panel = pd.DataFrame({"P": sh["P"], "TR": sh["TR"], "RF": rf})
    panel = panel.dropna(subset=["P"])
    panel["PREMIUM"] = panel["TR"] - panel["RF"]
    signals = price_signals(panel["P"])
    panel = panel.join(signals)
    return panel


def load_volume_signal() -> pd.Series:
    """Monthly VOL(1,12) from SPY. Empty-aware: starts when volume exists."""
    spy = pd.read_parquet(DATA / "spy_ohlc_daily.parquet").sort_index()
    spy.index = pd.DatetimeIndex(spy.index).tz_localize(None)
    monthly_price = spy["close"].groupby(spy.index.to_period("M")).tail(1)
    monthly_price.index = monthly_price.index.to_period("M").to_timestamp("M")
    volume = spy["volume"].groupby(spy.index.to_period("M")).sum()
    volume.index = volume.index.to_timestamp("M")
    return on_balance_volume_signal(monthly_price, volume, 1, 12)


def _clip_weight(forecast: float, variance: float) -> float:
    if not np.isfinite(forecast) or not np.isfinite(variance) or variance <= 0:
        return np.nan
    raw = (1.0 / GAMMA) * forecast / variance
    return float(np.minimum(WEIGHT_CAP, np.maximum(0.0, raw)))


def _expanding_bivariate(signal: pd.Series, premium: pd.Series, first_signal: pd.Timestamp) -> pd.Series:
    """Weight decided at t for the premium of t+1. Recursive OLS, no lookahead."""
    index = signal.index
    sig = signal.to_numpy(dtype=float)
    prem = premium.to_numpy(dtype=float)
    dates = pd.DatetimeIndex(index)
    weights = np.full(len(sig), np.nan)
    # Online sums for y = a + b x, where x_t = signal_{t-1} and y_t = premium_t.
    n = 0
    sx = sy = sxx = sxy = 0.0
    # Trailing premiums for the variance forecast, stored once known.
    hist = []
    for t in range(len(sig)):
        # Fold in the pair (signal_{t-1}, premium_t) before forecasting t+1.
        if t >= 1 and dates[t - 1] >= first_signal and np.isfinite(sig[t - 1]) and np.isfinite(prem[t]):
            x = sig[t - 1]
            y = prem[t]
            n += 1
            sx += x
            sy += y
            sxx += x * x
            sxy += x * y
            hist.append(y)
        # First decision is December 1965, which earns January 1966.
        if dates[t] < pd.Timestamp("1965-12-31"):
            continue
        if n < VAR_WINDOW or not np.isfinite(sig[t]):
            continue
        var_x = sxx - sx * sx / n
        if var_x <= 1e-12:
            forecast = sy / n
        else:
            slope = (sxy - sx * sy / n) / var_x
            intercept = (sy - slope * sx) / n
            forecast = intercept + slope * sig[t]
        variance = float(np.var(hist[-VAR_WINDOW:], ddof=1))
        weights[t] = _clip_weight(forecast, variance)
    return pd.Series(weights, index=index, name="equity")


def _historical_average_weights(premium: pd.Series) -> pd.Series:
    """Expanding mean of the premium through t forecasts t+1. Same clip."""
    weights = pd.Series(np.nan, index=premium.index, dtype=float)
    hist = []
    values = premium.to_numpy(dtype=float)
    dates = pd.DatetimeIndex(premium.index)
    for t in range(len(values)):
        if np.isfinite(values[t]) and dates[t] >= ESTIMATION_START:
            hist.append(values[t])
        if dates[t] < pd.Timestamp("1965-12-31") or len(hist) < VAR_WINDOW:
            continue
        forecast = float(np.mean(hist))
        variance = float(np.var(hist[-VAR_WINDOW:], ddof=1))
        weights.iloc[t] = _clip_weight(forecast, variance)
    return weights


def _adjusted_r2(y: np.ndarray, fitted: np.ndarray, k: int) -> float:
    n = len(y)
    if n <= k + 1:
        return -np.inf
    ss_res = float(np.sum((y - fitted) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    if ss_tot <= 0:
        return -np.inf
    r2 = 1.0 - ss_res / ss_tot
    return 1.0 - (1.0 - r2) * (n - 1) / (n - k - 1)


def _pc_weights(signals: pd.DataFrame, premium: pd.Series) -> pd.Series:
    """Recursive PCA on the price indicators. K in 1..4 by adjusted R-squared."""
    dates = pd.DatetimeIndex(signals.index)
    sig = signals.to_numpy(dtype=float)
    prem = premium.to_numpy(dtype=float)
    weights = np.full(len(dates), np.nan)
    # Recompute only at each OOS month. The sample is a few hundred rows.
    oos_positions = [t for t, dt in enumerate(dates) if dt >= pd.Timestamp("1965-12-31")]
    for t in oos_positions:
        # Indicators and premiums through t. Predictors of premium_s are scores at s-1.
        window = slice(0, t + 1)
        block = sig[window]
        y_all = prem[window]
        valid_rows = np.isfinite(block).all(axis=1)
        if valid_rows.sum() < VAR_WINDOW + 5:
            continue
        z_src = block[valid_rows]
        # Keep columns that vary.
        keep = z_src.std(axis=0) > 1e-8
        if keep.sum() < 1:
            continue
        z = z_src[:, keep]
        mu = z.mean(axis=0)
        sd = z.std(axis=0, ddof=1)
        sd = np.where(sd > 0, sd, 1.0)
        z = (z - mu) / sd
        # Economy SVD. Scores are observations by components.
        _, _, vt = np.linalg.svd(z, full_matrices=False)
        scores = z @ vt.T
        # Align scores with the premium dates of the valid rows. The last valid
        # row is the score known at its date. Targets are the next premium,
        # which must be <= t so the regression does not see month t+1.
        valid_idx = np.flatnonzero(valid_rows)
        # Pair score at position j with premium at the next panel row that is <= t.
        # Use the panel position of each valid row.
        xs = []
        ys = []
        for row_i, panel_i in enumerate(valid_idx):
            if panel_i + 1 > t:
                continue
            if not np.isfinite(y_all[panel_i + 1] if panel_i + 1 < len(y_all) else np.nan):
                # premium of the next month is y at panel_i+1, and panel_i+1 <= t.
                pass
            nxt = panel_i + 1
            if nxt <= t and np.isfinite(prem[nxt]):
                xs.append(scores[row_i])
                ys.append(prem[nxt])
        if len(ys) < VAR_WINDOW:
            continue
        x = np.asarray(xs)
        y = np.asarray(ys)
        k_cap = min(K_MAX, x.shape[1], len(y) - 3)
        best_k = 1
        best_adj = -np.inf
        best_coef = None
        for k in range(1, k_cap + 1):
            design = np.column_stack([np.ones(len(y)), x[:, :k]])
            coef, _, _, _ = np.linalg.lstsq(design, y, rcond=None)
            fitted = design @ coef
            adj = _adjusted_r2(y, fitted, k)
            if adj > best_adj:
                best_adj = adj
                best_k = k
                best_coef = coef
        # Score at date t, which is the last row of `block` if that row is valid.
        if not valid_rows[-1]:
            continue
        z_t = (block[-1, keep] - mu) / sd
        score_t = z_t @ vt.T
        forecast = float(best_coef[0] + np.dot(best_coef[1:], score_t[:best_k]))
        hist = prem[: t + 1]
        hist = hist[np.isfinite(hist)]
        if len(hist) < VAR_WINDOW:
            continue
        variance = float(np.var(hist[-VAR_WINDOW:], ddof=1))
        weights[t] = _clip_weight(forecast, variance)
    return pd.Series(weights, index=signals.index, name="equity")


def equity_weights(panel: pd.DataFrame, kind: str, signal: str | None) -> pd.Series:
    premium = panel["PREMIUM"]
    if kind == "ha":
        return _historical_average_weights(premium)
    if kind == "bivariate":
        if signal not in panel.columns:
            raise ValueError(f"signal {signal} is not on the panel")
        return _expanding_bivariate(panel[signal], premium, ESTIMATION_START)
    if kind == "pc":
        cols = [c for c in panel.columns if c.startswith("MA_") or c.startswith("MOM_")]
        # The paper's regression sample starts in December 1950. Earlier prices
        # are already inside the moving averages and must not enter the PCA.
        sample = panel.index >= ESTIMATION_START
        return _pc_weights(panel.loc[sample, cols], premium.loc[sample])
    if kind == "volume":
        vol = load_volume_signal()
        # Map the month-end volume signal onto the premium panel by calendar month.
        keyed = vol.copy()
        keyed.index = pd.DatetimeIndex(keyed.index).to_period("M")
        aligned = pd.Series(keyed.reindex(panel.index.to_period("M")).to_numpy(), index=panel.index)
        # 15-year initial window: first decision at 2014-12, so pass that as the OOS gate
        # by zeroing the signal before 1999 and letting the bivariate routine wait until
        # 60 premium observations exist after the signal starts. The published 1965 gate
        # is replaced for this mode inside a dedicated loop below.
        return _volume_weights(aligned, premium)
    raise ValueError(f"unknown kind {kind}")


def _volume_weights(signal: pd.Series, premium: pd.Series) -> pd.Series:
    """Same regression as the price rules, but the OOS gate is 2014-12."""
    index = signal.index
    sig = signal.to_numpy(dtype=float)
    prem = premium.to_numpy(dtype=float)
    dates = pd.DatetimeIndex(index)
    weights = np.full(len(sig), np.nan)
    n = sx = sy = sxx = sxy = 0.0
    hist = []
    gate = pd.Timestamp("2014-12-31")
    for t in range(len(sig)):
        if t >= 1 and np.isfinite(sig[t - 1]) and np.isfinite(prem[t]):
            x = sig[t - 1]
            y = prem[t]
            n += 1
            sx += x
            sy += y
            sxx += x * x
            sxy += x * y
            hist.append(y)
        if dates[t] < gate or n < VAR_WINDOW or not np.isfinite(sig[t]):
            continue
        var_x = sxx - sx * sx / n
        if var_x <= 1e-12:
            forecast = sy / n
        else:
            slope = (sxy - sx * sy / n) / var_x
            intercept = (sy - slope * sx) / n
            forecast = intercept + slope * sig[t]
        variance = float(np.var(hist[-VAR_WINDOW:], ddof=1))
        weights[t] = _clip_weight(forecast, variance)
    return pd.Series(weights, index=index, name="equity")


def _result_from_equity_weight(panel: pd.DataFrame, equity_w: pd.Series, initial_wealth: float):
    weights = pd.DataFrame({"MKT": equity_w, "CASH": 1.0 - equity_w})
    # NaN cash wherever the equity weight is still warming up.
    weights.loc[equity_w.isna(), :] = np.nan
    prices = pd.DataFrame({"MKT": level_from_simple(panel["TR"])})
    return algo_result_from_weights(prices, weights, initial_wealth=initial_wealth, cash_simple=panel["RF"])


class NeelyTechEquityPremium(Algo):
    """Mean-variance timing with Neely-Rapach-Tu-Zhou technical forecasts."""

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self.params = config["params"]
        self.tickers = config["tickers"]

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> "NeelyTechEquityPremium":
        if mode not in NEELY_TECH_MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        cfg = NEELY_TECH_MODE_REGISTRY[mode].copy()
        cfg["params"] = cfg["params"].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        for key, value in kwargs.items():
            if key not in cfg["params"]:
                raise ValueError(f"Unknown parameter: {key}")
            cfg["params"][key] = value
        return cls(cfg)

    def run_daily_direct(self, prices_daily, initial_wealth=1.0):
        if isinstance(prices_daily, pd.DataFrame) and {"P", "TR", "RF"}.issubset(prices_daily.columns):
            panel = prices_daily.copy()
            if "PREMIUM" not in panel.columns:
                panel["PREMIUM"] = panel["TR"] - panel["RF"]
            if not any(c.startswith("MA_") for c in panel.columns):
                panel = panel.join(price_signals(panel["P"]))
        else:
            panel = load_premium_panel()
        kind = self.params["kind"]
        signal = self.params["signal"]
        equity_w = equity_weights(panel, kind, signal)
        return _result_from_equity_weight(panel, equity_w, initial_wealth)


def monthly_sharpe(simple: pd.Series, rf: pd.Series) -> float:
    pair = pd.concat([simple.rename("r"), rf.rename("rf")], axis=1).dropna()
    excess = pair["r"] - pair["rf"]
    if len(excess) < 3 or excess.std(ddof=1) == 0:
        return np.nan
    return float(excess.mean() / excess.std(ddof=1))


def cer_annualised_percent(simple: pd.Series) -> float:
    """1200 * monthly CER, the units of Table 5."""
    r = simple.dropna()
    if len(r) < 3:
        return np.nan
    cer = float(r.mean() - 0.5 * GAMMA * r.var(ddof=1))
    return 1200.0 * cer


def main() -> None:
    panel = load_premium_panel()
    print(f"Premium sample {panel['PREMIUM'].first_valid_index().date()} .. {panel['PREMIUM'].last_valid_index().date()}")
    print("1787554 is this paper. Macro predictors are not in this file.")
    print(f"{'mode':22} paper Sharpe  ours Sharpe  paper CER  ours CER  CAGR  vol  MaxDD")
    # The historical-average CER is the baseline for every gain in Table 5.
    order = ["historical_average"] + [m for m in TABLE5 if m != "historical_average"]
    ha = None
    for mode in order:
        meta = TABLE5[mode]
        strat = NeelyTechEquityPremium.from_registry(mode)
        result = strat.run_daily_direct(panel)
        simple = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1, min_count=1)
        window = simple.loc["1966-01-01":"2011-12-31"]
        rf = panel["RF"].reindex(window.index)
        sharpe = monthly_sharpe(window, rf)
        cer = cer_annualised_percent(window)
        canon = canonical_stats(window)
        if mode == "historical_average":
            ha = cer
            paper_cer = meta["cer_level"]
            label = f"level {cer:.2f} vs {paper_cer:.2f}"
        else:
            gain = cer - ha
            paper_cer = meta["cer_gain"]
            label = f"gain {gain:.2f} vs {paper_cer:.2f}"
        print(
            f"{mode:22} {meta['sharpe']:.2f}          {sharpe:.3f}        {label:24} "
            f"CAGR {canon['CAGR']*100:.1f}% vol {canon['Vol']*100:.1f}% MaxDD {canon['MaxDD']*100:.1f}%"
        )
        if mode == "ma_2_12":
            from research.sandbox.g2_trend_common import drawdown_episodes
            print("  MA(2,12) drawdowns", drawdown_episodes(window, 3))
            ext = simple.loc["2012-01-01":]
            ext_c = canonical_stats(ext)
            print(
                f"  MA(2,12) 2012-end, rule unchanged: CAGR {ext_c['CAGR']*100:.1f}% "
                f"vol {ext_c['Vol']*100:.1f}% Sharpe {ext_c['Sharpe']:.2f} MaxDD {ext_c['MaxDD']*100:.1f}%"
            )
    vol = NeelyTechEquityPremium.from_registry("vol_1_12")
    result = vol.run_daily_direct(panel)
    simple = (result.B.shift(1) * (result.X - 1.0)).sum(axis=1, min_count=1).dropna()
    print(
        f"\nVOL(1,12) partial, SPY volume from 1999, OOS after 2014-12. "
        f"n={simple.shape[0]} monthly Sharpe {monthly_sharpe(simple, panel['RF']):.3f}. "
        "Not comparable to Table 5."
    )


if __name__ == "__main__":
    main()
