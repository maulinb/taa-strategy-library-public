#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
I-XTSM: Improved Cross-Asset Time-Series Momentum — Xu, Li, Singh & Park
(2025), "Cross-Asset Time-Series Momentum Strategy: A New Perspective,"
Accounting & Finance 65(3):2387-2419 (SSRN 4424602; DOI 10.1111/acfi.70001).

Core finding: standard time-series momentum uses only an asset's own past
returns. The authors show that OVX (CBOE Crude Oil Volatility Index, 30-day
implied vol of USO options) is a NEGATIVE cross-asset predictor of equity
returns: past OVX increases predict negative future equity returns, and
past OVX decreases predict positive ones. The I-XTSM signal is

    signal = sign(past stock return) x sign(-past OVX change)

and the strategy goes long ONLY when both are positive (rising equity
momentum AND falling oil volatility). On 25 global equity portfolios,
1990-2023 (34-year OOS), I-XTSM improves the Sharpe ratio ~45% over
standard single-asset TSMOM, survives transaction costs, and explicitly
avoids momentum-collapse episodes (the 2009-style crash where plain TSMOM
bleeds). The paper documents that profitability is driven by the predictive
power of INDUSTRIAL METAL assets' past signals; the 2025 version extends
the rule to 1-12 month lookbacks and adds industrial metals as a second
cross-asset signal.

The foundational version (Fernandez-Perez, Indriawan, Tse & Xu 2022,
"Cross-Asset Time-Series Momentum: Crude Oil Volatility and Global Stock
Markets," Journal of Banking & Finance) used OVX as the sole cross-asset
predictor at the 1-month horizon, where predictability is strongest.

IMPLEMENTATION (labeled reconstruction from the published spec — SSRN PDF
delivery was blocked and the Wiley version is paywalled; spec sourced from
the paper abstract, the 2022 foundational paper's documented rule, and
independent documentation of the 2025 extension):

  - ixtsm_1m (paper's primary): month-end. SPY 1-month total return > 0 AND
    OVX 1-month change < 0 -> 100% SPY; else 100% SHY (paper considers a
    short leg in the both-negative state; this implementation is long-only
    with cash, per library convention — documented below).
  - ixtsm_12m (paper's extended lookbacks): same gate with 12-month
    lookbacks for both legs.
  - ixtsm_metals (paper's industrial-metals extension): long only if SPY
    1m > 0 AND OVX 1m change < 0 AND DBB (Invesco DB Base Metals, tradeable
    industrial-metals proxy) 1m return > 0; else SHY. DBB proxies the
    GSCI Industrial Metals signal used in the paper (Bloomberg-only).

EXECUTION: month-end signal, applied the next trading day (no lookahead).
First signal needs 1 month (or 12 months) of history; OVX history starts
2007-05-10, so the backtest starts 2007-06-30 (1m modes) / 2008-05-31
(12m mode).

CITATIONS:
  - Xu, Li, Singh & Park (2025). "Cross-Asset Time-Series Momentum
    Strategy: A New Perspective." Accounting & Finance 65(3):2387-2419.
    SSRN 4424602. DOI 10.1111/acfi.70001.
  - Fernandez-Perez, Indriawan, Tse & Xu (2022). "Cross-Asset Time-Series
    Momentum: Crude Oil Volatility and Global Stock Markets." Journal of
    Banking & Finance 154.

SOURCE:
  - Paper/site: Xu, Li, Singh & Park (2025), SSRN 4424602 (published
    Accounting & Finance 65(3):2387-2419)
    - Status: LABELED RECONSTRUCTION — rule faithfully follows the
      documented I-XTSM spec (sign x sign, both-positive long, 1m primary /
      1-12m extended, industrial-metals profitability driver); SSRN PDF
      download blocked ("Content Blocked"), Wiley version paywalled.
      Deviations documented below.
    - What we implemented: month-end sign(past k-m SPY return) x
      sign(-past k-m OVX change); long-only 100% SPY when both positive,
      else 100% SHY; industrial-metals gate via DBB in ixtsm_metals.
    - Our deviations: (1) single-asset SPY instead of 25 global equity
      portfolios; (2) long-only with cash instead of the paper's
      long/short construction (library is long-only defensive); (3) DBB
      ETF proxy instead of GSCI Industrial Metals index (Bloomberg-only);
      (4) monthly month-end cadence vs the paper's monthly formation;
      (5) no transaction-cost haircut in the backtest (paper reports
      robustness to costs).
    - Validation: ixtsm_1m 6.72%/0.76/-24.53% vs plain 1m TSMOM
      6.74%/0.55/-33.00% (2007-06-29 -> 2026-10-09): Sharpe uplift +38%,
      MaxDD cut by ~8.5pp. ixtsm_12m 9.07%/1.02/-15.70% vs plain 12m TSMOM
      10.97%/0.74/-33.72% (2008-05-30 -> 2026-10-09): Sharpe uplift +38%,
      MaxDD more than halved. ixtsm_metals 5.39%/0.74/-21.12% — the
      AND-gate construction is ours (see deviations); most selective
      (long 1339/4851 days). The paper claims ~45% Sharpe uplift on 25
      global portfolios 1990-2023; our single-asset SPY check lands at
      +38% for both horizons — same direction and order of magnitude.
      Directional validation, not a verified replication.

ALGORITHM INTUITION:
  Equity momentum alone is a fair-weather friend: it works until the
  regime flips, then it crashes (2009). Oil volatility is the market's
  fear gauge for the real economy — when OVX is rising, something is
  breaking in energy/commodity markets and equity momentum is likely
  running on borrowed time. I-XTSM demands confirmation from BOTH: price
  momentum says "go", oil-vol says "the coast is clear". Requiring the
  second signature filters out the momentum trades most likely to end in
  a crash — you only ride trends that aren't fighting a volatility spike.

WHEN IT WORKS:
  Commodity-shock regimes where oil vol leads equities: 2008 (OVX spiked
  months before the equity washout — the gate would have stood aside),
  2020 (OVX exploded in March while equity momentum was still positive
  on a 12m lookback; the 1m gate caught the reversal), 2022 (rising OVX
  through the grinding bear kept the strategy defensive). Any period
  where momentum crashes are preceded by commodity-vol stress.

WHEN IT DOESN'T:
  Equity drawdowns WITHOUT an oil-vol signature: the gate adds nothing
  and the strategy is just plain TSMOM (e.g., 2018-Q4, where OVX barely
  moved). Also whipsaws when OVX oscillates around flat while equities
  trend (gate flickers). In calm, low-oil-vol bull markets the OVX leg
  is almost always permissive, so I-XTSM converges to plain TSMOM and
  earns no edge.

PAPER-UNIQUE ITEMS:
  - OVX as a NEGATIVE predictor is the paper's novelty vs the TSMOM
    literature (Moskowitz-Ooi-Pedersen use only own-asset returns).
  - 1-month horizon is where OVX predictability is strongest (2022
    paper); the 2025 extension to 1-12m lookbacks is retained as the
    ixtsm_12m mode.
  - Industrial metals' past signals drive the profitability (not energy
    itself) — hence the DBB-gated ixtsm_metals mode.
  - Momentum-collapse avoidance is an explicit tested claim, not an
    afterthought: the gate's value shows up in left-tail episodes.

DRAWDOWN ANATOMY (observed on the 2007-05-10 -> 2026-10-09 backtest):
  - Episode: 2008 GFC. The OVX leg turned negative in mid-2008 as oil vol
    rose; the strategy was 100% cash by the Sep-30-2008 signal and stayed
    out through Oct 2008. 2008-window maxDD: -5.91% (1m) / -1.72% (12m)
    vs SPY's ~-50%. Mechanism: oil-vol leads equity stress — the
    cross-asset gate fired months before the crash leg. [observed]
  - Episode: Mar 2020. OVX exploded with the oil crash in early March;
    the month-end signal structure meant March itself (-12.5%) was
    partially ridden, but the strategy was cash by Mar-31-2020. 2020
    maxDD: -9.44% (1m) / -3.28% (12m). [observed]
  - Episode: 2022 bear. The 1m mode's weakness: repeated relief rallies
    (SPY 1m > 0) coincided with falling OVX, triggering re-entry into
    each subsequent leg down — 2022 maxDD -24.53%, the strategy's worst
    episode. The 12m mode stayed defensive (-8.03%) because the slower
    legs never both turned positive. Lesson: the gate adds little in
    grinding bears without sustained oil-vol rises; fast legs whipsaw.
    [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row: ixtsm)
  - Full library run: data/final_summary_report.csv (pending next full run)
  - Strategy-specific: data/ixtsm_validation.csv (written by __main__;
    includes plain-TSMOM benchmarks for the Sharpe-uplift check)
  - Plots: plots/ (dashboard PNGs)
  - Literature PDF: download blocked (SSRN "Content Blocked", Wiley
    paywalled); logged in docs/literature/DOWNLOAD_LOG.md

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

import pandas as pd

from algo import Algo
from data.ensure_cache import ensure_cache
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBB", "SHY", "SPY", "^OVX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["dbb_cache.csv", "ixtsm_validation.csv", "ovx_cache.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
# Price/OVX/DBB paths come from ensure_cache(...) (TAA_DATA_DIR).

_TICKERS = {
    "equity": "SPY",
    "cash": "SHY",  # dashboard convention: 3m T-bill proxy
    "oilvol": "^OVX",
    "metals": "DBB",
}

IXTSM_MODE_REGISTRY = {
    "ixtsm_1m": {
        "tickers": _TICKERS,
        "label": "I-XTSM 1m (SPY 1m>0 AND OVX 1m falling -> SPY, else SHY)",
        "lookback_m": 1,
        "metals_gate": False,
        "citation": ("Xu, Li, Singh & Park (2025): sign(SPY 1m ret) x sign(-OVX 1m chg); long only when both positive"),
    },
    "ixtsm_12m": {
        "tickers": _TICKERS,
        "label": "I-XTSM 12m (SPY 12m>0 AND OVX 12m falling -> SPY, else SHY)",
        "lookback_m": 12,
        "metals_gate": False,
        "citation": (
            "Xu et al. (2025) extended lookbacks: sign(SPY 12m ret) x sign(-OVX 12m chg); long only when both positive"
        ),
    },
    "ixtsm_metals": {
        "tickers": _TICKERS,
        "label": ("I-XTSM 1m + industrial-metals gate (+DBB 1m>0 required)"),
        "lookback_m": 1,
        "metals_gate": True,
        "citation": (
            "Xu et al. (2025): profitability driven by industrial "
            "metals' past signals; DBB proxies GSCI Industrial Metals"
        ),
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"IXTSM": ["ixtsm_1m", "ixtsm_12m", "ixtsm_metals"]}


class IXTSM(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "IXTSM":
        key = mode.lower()
        if key not in IXTSM_MODE_REGISTRY:
            raise ValueError(f"Unknown IXTSM registry mode: {mode}")
        cfg = IXTSM_MODE_REGISTRY[key].copy()
        return IXTSM(mode=key, lookback_m=cfg["lookback_m"], metals_gate=cfg["metals_gate"], config=cfg, **kwargs)

    def __init__(self, mode="ixtsm_1m", lookback_m=1, metals_gate=False, config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)
        self.mode = mode
        self.lookback_m = lookback_m
        self.metals_gate = metals_gate
        self.config = config if config is not None else {}
        self.tickers = self.config.get("tickers", _TICKERS)

    def _compute_monthly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        eq = self.tickers["equity"]
        cash = self.tickers["cash"]
        ovx = prices_daily[self.tickers["oilvol"]].astype(float)
        k = self.lookback_m

        def month_end(sr):
            m = sr.dropna().groupby(sr.dropna().index.to_period("M")).tail(1)
            return m[~m.index.duplicated(keep="last")]

        eq_m = month_end(prices_daily[eq].astype(float))
        ovx_m = month_end(ovx)
        # Align: both legs evaluated on the same month-end calendar.
        idx = eq_m.index.intersection(ovx_m.index)
        eq_m, ovx_m = eq_m.reindex(idx), ovx_m.reindex(idx)

        eq_ret = eq_m.pct_change(k)  # past k-month equity return
        ovx_chg = ovx_m.pct_change(k)  # past k-month OVX change

        if self.metals_gate:
            dbb_m = month_end(prices_daily[self.tickers["metals"]].astype(float))
            dbb_m = dbb_m.reindex(idx)
            dbb_ret = dbb_m.pct_change(k)
        else:
            dbb_ret = None

        cols = sorted({eq, cash})
        B = pd.DataFrame(0.0, index=idx, columns=cols)
        for date in idx:
            r, o = eq_ret.loc[date], ovx_chg.loc[date]
            if pd.isna(r) or pd.isna(o):
                continue
            long_ok = (r > 0) and (o < 0)
            if long_ok and dbb_ret is not None:
                dm = dbb_ret.loc[date]
                long_ok = (not pd.isna(dm)) and (dm > 0)
            row = {eq: 1.0, cash: 0.0} if long_ok else {eq: 0.0, cash: 1.0}
            for t, w in row.items():
                B.loc[date, t] = w
        return B

    def run_daily_direct(self, prices_daily: pd.DataFrame, initial_wealth=1.0) -> AlgoResult:
        monthly = self._compute_monthly_signals(prices_daily)
        first_sig = monthly.index[monthly.abs().sum(axis=1) > 1e-12]
        if len(first_sig) == 0:
            raise ValueError("No valid signals — insufficient history")
        start_date = first_sig[0]
        px = prices_daily[monthly.columns].loc[start_date:].sort_index()
        X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
        combined = monthly.index.union(px.index).sort_values()
        B_d = monthly.reindex(combined).ffill().reindex(px.index).fillna(0.0).reindex(columns=monthly.columns)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    @staticmethod
    def _load_prices() -> pd.DataFrame:
        px = pd.read_csv(ensure_cache("taa_prices.csv"), index_col=0, parse_dates=True).sort_index()
        if "SPY" not in px.columns or "SHY" not in px.columns:
            raise ValueError("taa_prices.csv missing SPY/SHY")
        ovx = pd.read_csv(ensure_cache("ovx_cache.csv"), index_col=0, parse_dates=True).sort_index().iloc[:, 0]
        dbb = pd.read_csv(ensure_cache("dbb_cache.csv"), index_col=0, parse_dates=True).sort_index().iloc[:, 0]
        out = (
            px[["SPY", "SHY"]]
            .join(pd.DataFrame({"^OVX": ovx}), how="inner")
            .join(pd.DataFrame({"DBB": dbb}), how="inner")
        )
        return out.dropna(subset=["SPY", "^OVX"])

    def run(self, S, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


def _plain_tsmom(prices_daily: pd.DataFrame, lookback_m: int) -> pd.Series:
    """Plain single-asset TSMOM on SPY (the paper's benchmark): month-end
    sign(past k-m return) -> 100% SPY if positive else 100% SHY."""
    eq_m = prices_daily["SPY"].astype(float).dropna().groupby(prices_daily["SPY"].dropna().index.to_period("M")).tail(1)
    eq_m = eq_m[~eq_m.index.duplicated(keep="last")]
    sig = (eq_m.pct_change(lookback_m) > 0).astype(float)
    w = pd.DataFrame({"SPY": sig, "SHY": 1.0 - sig})
    px = prices_daily[["SPY", "SHY"]].loc[w.index[0] :].sort_index()
    X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
    combined = w.index.union(px.index).sort_values()
    B_d = w.reindex(combined).ffill().reindex(px.index).fillna(0.0)
    res = AlgoResult(X_d, B_d, initial_wealth=1.0)
    return res.equity


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices = IXTSM._load_prices()
    rows = []

    def bench_name(mode):
        return f"plain_tsmom_{IXTSM_MODE_REGISTRY[mode]['lookback_m']}m"

    done_bench = set()
    for mode in IXTSM_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = IXTSM.from_registry(mode)
            res = algo.run(prices)
            s = compute_stats(res.equity)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            n_long = int((res.B["SPY"] > 0.99).sum()) if "SPY" in res.B else 0
            print(f"  long-equity months: {n_long} of {len(res.B)}")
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

            # Paper's benchmark: plain single-asset TSMOM at the same lookback.
            bn = bench_name(mode)
            if bn not in done_bench:
                done_bench.add(bn)
                k = IXTSM_MODE_REGISTRY[mode]["lookback_m"]
                beq = _plain_tsmom(prices, k)
                bs = compute_stats(beq)
                print(f"  [bench {bn}] CAGR {bs['CAGR']:.2%}  Sharpe {bs['Sharpe']:.2f}  MaxDD {bs['MaxDD']:.2%}")
                rows.append(
                    {
                        "mode": bn,
                        "CAGR": bs["CAGR"],
                        "Sharpe": bs["Sharpe"],
                        "MaxDD": bs["MaxDD"],
                        "start": str(bs["Start"]),
                        "end": str(bs["End"]),
                    }
                )
        except Exception as e:
            print(f"  FAIL: {type(e).__name__}: {e}")
            rows.append({"mode": mode, "CAGR": None, "Sharpe": None, "MaxDD": None, "error": str(e)})
    out_path = os.path.join(DATA, "ixtsm_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
