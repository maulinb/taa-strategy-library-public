"""TRIAL (research only, not a library strategy): Vermeulen ACS ladder on
pre-2008 PROXY rungs. Built 2026-11-22 for Maulin's question
"Could we extend Chris algorithm pre 2008?"

Proxy hierarchy (all from the repo panel data/taa_prices.csv):
  SPX = ^GSPC     S&P 500 price index (NO dividends - understates equity ~2pp/yr)
  LTT = VUSTX     Vanguard Long-Term Treasury fund, adjusted close (total return)
  DXY = DX-Y.NYB  US Dollar Index (UUP tracks this)
  IDXY = synthetic inverse dollar: 100 * DXY[0]/DXY  (UDN analogue)
  BIL = synthetic T-bill accrual from ^IRX (13w yield, %): daily ret = y/100/252
  (named BIL because Vermeulen.run() hardcodes the terminal rung as "BIL")

First common date is VUSTX 1986-05-19; 150d warmup -> first signal ~Dec 1986.
Validation: the same proxy ladder on the 2008->Aug 2026 overlap returns
+479.7% cum / 9.87% CAGR / 0.76 Sharpe / -20.11% MaxDD vs the real-ETF
ladder's 13.06% / 0.92 / -22.43% -- return understated (price-only equity),
drawdown behaviour close. Treat proxy figures as a lower-bound extension,
NOT like-for-like with the ETF ladder. No published Vermeulen figures exist
pre-2008 to validate against.
"""

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import sandbox_strategy_vermeulen as V

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LAST_CLOSE = "2026-11-19"


def build_proxy_panel():
    px = pd.read_csv(f"{REPO}/data/taa_prices.csv", index_col=0, parse_dates=True).sort_index()
    px = px.loc[:LAST_CLOSE]
    dxy = px["DX-Y.NYB"].dropna()
    irx = px["^IRX"].dropna()
    panel = pd.DataFrame(
        {
            "SPX": px["^GSPC"],
            "LTT": px["VUSTX"],
            "DXY": dxy,
            "IDXY": 100.0 * float(dxy.iloc[0]) / dxy,
        }
    )
    daily = irx / 100.0 / 252.0
    panel["BIL"] = (1.0 + daily).cumprod() * 100.0
    panel = panel.dropna(how="all").ffill().dropna()
    return panel


def stats(eq):
    eq = eq / eq.iloc[0]
    n_years = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / n_years) - 1)
    rets = eq.pct_change().dropna()
    sharpe = float(rets.mean() / rets.std() * np.sqrt(252)) if rets.std() > 0 else float("nan")
    dd = float((eq / eq.cummax() - 1).min())
    return cagr, sharpe, dd, eq.index[0].date(), eq.index[-1].date()


def run_proxy(ma_days):
    panel = build_proxy_panel()
    V._load_panel = lambda tickers: panel[tickers]
    algo = V.Vermeulen(hierarchy=["SPX", "LTT", "DXY", "IDXY", "BIL"], ma_days=ma_days, mode=f"proxy_{ma_days}d")
    return algo.run(), panel


if __name__ == "__main__":
    panel = build_proxy_panel()
    print(
        f"proxy panel: {panel.index[0].date()} -> {panel.index[-1].date()}, "
        + ", ".join(f"{c}={panel[c].dropna().index[0].date()}" for c in panel.columns)
    )
    for ma in (150, 20):
        res, _ = run_proxy(ma)
        c, s, d, a, b = stats(res.equity)
        print(f"PROXY {ma}d FULL: CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%} ({a} -> {b})")
        occ = res.rung.value_counts(normalize=True).mul(100).round(1).to_dict()
        print(f"  rung occupancy %: {occ}")
        yr = res.equity.resample("YE").last().pct_change()
        yr.index = yr.index.year
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in yr.items() if not np.isnan(v)))
        win = res.equity.loc["2008-01-01":"2026-08-31"]
        wc, ws, wd, wa, wb = stats(win / win.iloc[0])
        print(
            f"  overlap 2008->Aug2026: cum={win.iloc[-1] / win.iloc[0] - 1:+.2%} CAGR={wc:.2%} "
            f"Sharpe={ws:.2f} MaxDD={wd:.2%}"
        )
        for lo, hi, lbl in [
            ("2000-03-01", "2002-10-31", "dot-com bear"),
            ("1987-08-01", "1987-12-31", "1987 crash"),
            ("2007-10-01", "2009-03-31", "GFC"),
            ("2020-02-01", "2020-03-31", "COVID"),
            ("2022-01-01", "2022-12-31", "2022"),
        ]:
            sl = res.equity.loc[lo:hi]
            if len(sl) > 2:
                print(
                    f"  {lbl}: {sl.iloc[-1] / sl.iloc[0] - 1:+.2%} (MaxDD in window {(sl / sl.cummax() - 1).min():.2%})"
                )
    for t in ("SPX", "LTT"):
        eq = panel[t] / panel[t].iloc[0]
        c, s, d, a, b = stats(eq)
        print(f"BUY-HOLD {t} (proxy window): CAGR={c:.2%} Sharpe={s:.2f} MaxDD={d:.2%}")
