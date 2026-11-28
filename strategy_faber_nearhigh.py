#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Faber Near-High Gate — Meb Faber (2024), "What is the Safest Investment
Asset?" (SSRN 5271323; posted May 2025, written Feb 2024).

Core finding: across U.S. stocks, foreign equities, commodities, REITs,
and gold, a dead-simple trend rule — REMAIN INVESTED ONLY WHEN AN ASSET
IS WITHIN 5% OF ITS ALL-TIME OR 12-MONTH HIGH — reduces drawdowns and
volatility while preserving or even enhancing returns. The paper argues
the conventional fear of "buying the top" is misplaced: assets near
their highs are in confirmed uptrends, and stepping aside only when an
asset has fallen >5% from its peak systematically dodges the deep,
grinding drawdowns while staying invested through the long compounding
stretches.

IMPLEMENTATION (labeled reconstruction from the abstract spec — SSRN PDF
delivery was blocked and no author-hosted copy was found; the rule is
fully specified in the abstract):

  Universe (paper's five asset classes -> tradeable ETF proxies):
    US stocks -> SPY | foreign equities -> EFA | commodities -> DBC |
    REITs -> VNQ | gold -> GLD. Cash -> SHY (dashboard convention).

  - faber_nearhigh_ath: at each month-end, hold asset i iff
    close_i >= 0.95 * running all-time high_i (expanding max, no
    lookahead). Capital is split EQUALLY among the qualifying assets
    ("remain invested" in what is near its high); if NO asset qualifies,
    the portfolio sits 100% in SHY.
  - faber_nearhigh_12m: same gate against the trailing 252-trading-day
    (12-month) high instead of the all-time high. An asset at 90% of its
    ATH but at a fresh 12m high still qualifies here — the more
    forgiving, faster-recovering variant.

  Note the paper's phrasing "within 5% of its all-time or 12-month
  high": since the all-time high is always >= the 12-month high, the
  union condition collapses to the ATH gate; the two modes above are
  our faithful split of the two named references.

EXECUTION: month-end signal, applied the next trading day (no lookahead).
Backtest starts at the first month-end with all five assets trading:
2006-02-28 (DBC inception 2006-02-06). No zero-filling through the
warmup — no weights are emitted before data exists.

CITATIONS:
  - Faber, M. (2024). "What is the Safest Investment Asset?"
    SSRN 5271323. https://ssrn.com/abstract=5271323

SOURCE:
  - Paper/site: Meb Faber (2024), "What is the Safest Investment Asset?,"
    SSRN 5271323
    - Status: LABELED RECONSTRUCTION — rule fully specified in the
      abstract (5% distance-to-high gate on the five named asset
      classes); SSRN PDF download blocked ("Content Blocked"), no
      author-hosted copy found. The paper publishes no hard performance
      table in the abstract, so there is no numeric target to hit.
    - What we implemented: per-asset month-end gate, 20% slots,
      SHY for gated-out slots, ATH and 12m-high variants.
    - Our deviations: (1) ETF proxies for the paper's asset classes
      (the paper's underlying series are not named in the abstract);
      (2) equal-weight among qualifying assets with 100% SHY only when
      nothing qualifies — the natural reading of "remain invested only
      when..."; a fixed-slot-with-cash variant would be more defensive
      but is not what the paper's return claim describes; (3) monthly
      month-end cadence (paper's frequency not stated in the abstract).
    - Validation (re-measured 2026-10-14 after #102 _recalculate lookahead
      fix): faber_nearhigh_ath 8.74%/0.68/-28.79% and
      faber_nearhigh_12m 10.69%/0.85/-20.59% vs equal-weight buy-and-hold
      of the same five ETFs 8.22%/0.52/-46.51% (2006-02-28 -> 2026-10-14).
      Both modes confirm the paper's claimed DIRECTION: lower
      volatility/drawdown with preserved-or-better returns (the 12m
      variant beats B&H on all three metrics; the ATH variant beats on
      Sharpe and MaxDD with slightly higher CAGR). Directional check —
      the abstract publishes no hard numbers to replicate against.
    - EXTENDED MODES 2026-11-25 (low-drawdown audit §2, batch E2; NEW
      modes only, originals unchanged): faber_nearhigh_ath_ext,
      faber_nearhigh_12m_ext — commodities leg DBC→PCRIX. Seam: PCRIX
      first valid 2002-07-01; _ext window starts 2004-11-30 (GLD
      2004-11-18; gate computable from day 1). Measured overlap cost
      (total-return legs, 2006-02-06→2026-11-23): PCRIX trails DBC by
      −0.53pp/yr CAGR, monthly-return corr 0.907. KNOWN DISCREPANCY:
      PCRIX tracks the Bloomberg Commodity index with TIPS collateral vs
      DBC's DBIQ Optimum Yield index — a labeled PROXY, not a same-index
      splice. Runner-verified windows/figures (paper map): Runner-verified
      (FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted),
      monthly leg: faber_nearhigh_12m_ext 2004-11-30→2026-11-23, 8.01%/
      0.67/MaxDD-d −23.38% (MaxDD-m −20.39%); faber_nearhigh_ath_ext same
      window, 7.82%/0.64/MaxDD-d −28.79% (MaxDD-m −26.04%). Overlap vs
      originals (2006-02-28→2026-11-23): −2.15pp / −1.06pp CAGR — FAIL
      (bar 0.30pp). Decomposed by the T3 method (standalone reproduction
      to 0.0 max|diff|): holdings differ in 103/249 (12m) and 30/249
      (ath) overlap months. The 12m gap is the 2008 commodity episode:
      2008-04/05 the original held 100% DBC while the _ext held 100% SHY
      (PCRIX was not near its 12m high when DBC was — missed +15.21% vs
      −1.07% in two months), and in the 8 months the original holds DBC
      it beat PCRIX by +2.59pp/mo on average (+31pp/yr ann. — the mode
      holds commodities exactly when they spike, and DBC spikes harder
      than PCRIX; PCRIX's TIPS collateral dampens its commodity beta).
      The ath gap is the same 2008-03/04/05 episode with fewer flips
      (stickier rule); its MaxDDs are IDENTICAL to the original's.
      KNOWN DISCREPANCY: the _ext modes trail their originals by 1–2pp/yr
      on the overlap — the PCRIX proxy is a materially worse commodity
      sleeve in this near-high rule, not just a worse leg.

ALGORITHM INTUITION:
  Distance from the high IS the trend signal. An asset within 5% of its
  peak is, by definition, in an uptrend — the market has validated the
  position recently. An asset 20% off its high is in a drawdown, and
  drawdowns cluster: once an asset starts falling hard it tends to keep
  falling. The 5% gate is a tripwire with a hair trigger — it steps
  aside at the first sign of real trouble (a >5% peak-to-current
  decline) and steps back in as soon as the asset re-approaches its
  high. Across five diversifying assets, usually SOMETHING is near its
  high, so the portfolio stays invested while rotating away from
  whatever is breaking.

WHEN IT WORKS:
  Grinding, multi-month drawdowns in individual asset classes: 2008
  (commodities/REITs collapsed — gated out early), 2015-16 (commodity
  bear), 2022 (bonds don't apply here, but REITs/commodities rolled
  over at different times — the per-asset gate dodges each
  independently). Any regime where asset-class pain arrives
  asynchronously.

WHEN IT DOESN'T:
  Synchronized crashes where everything falls >5% together (Mar 2020:
  all five gated out — correct defensively, but re-entry timing
  depends on the high reference). Sharp V-recoveries: the gate exits
  on the >5% trip and needs the asset to climb back within 5% of the
  high before re-entering, so it misses the first leg of the bounce.
  Long sideways grinds just under the high (e.g., gold 2013-2019):
  the asset hovers 10-30% below its ATH for years, so the ATH mode
  sits in SHY for that slot indefinitely while buy-and-hold collects
  the eventual recovery.

PAPER-UNIQUE ITEMS:
  - The 5% distance-to-high threshold (not a moving-average cross, not
    a momentum rank) — a pure "nearness to peak" gate.
  - Dual reference (all-time OR 12-month high) — unusual; most trend
    rules pick one lookback. Our two modes split them.
  - Five-asset-class scope (stocks/foreign/commodities/REITs/gold) with
    the SAME rule applied uniformly — no per-asset tuning.

DRAWDOWN ANATOMY (observed on the 2006-02-28 -> 2026-10-09 backtest):
  - Episode: 2008 GFC. Both modes went 100% SHY by the Sep-30-2008
    signal and stayed in cash through year-end — the gate tripped on
    every asset class. 2008-window maxDD: -14.72% (ath) / -15.85% (12m),
    mostly from early-2008 exposure and premature 2009 re-entries during
    the bear-market rally, not from the Oct-2008 crash leg. [observed]
  - Episode: Mar 2020. Feb-28-2020 the portfolio still held equities;
    by Mar-31-2020 the ATH mode was 100% SHY while the 12m mode had
    rotated 100% into GLD (gold was within 5% of its 12m high). 2020
    maxDD: -13.32% (ath) / -15.52% (12m). The 12m reference re-entered
    risk faster — gold first, then equities. [observed]
  - Episode: 2022 bear. The 12m mode held 100% DBC (commodities) at
    mid-year — the only asset near its highs during the energy shock —
    then went defensive; 2022 maxDD -14.52% (12m) / -18.12% (ath).
    Mechanism: asynchronous pain is the gate's best regime — it owned
    the one working asset. [observed]
  - Episode: gold 2013-2019 grind. GLD sat far below its 2011 ATH for
    years, so the ATH mode kept the gold slot in SHY throughout (no
    loss, no gain — correctly sidelined from a dead asset). The 12m
    variant traded gold tactically around its rolling highs. [observed]

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (row: faber_nearhigh)
  - Full library run: data/final_summary_report.csv (pending next full run)
  - Strategy-specific: data/faber_nearhigh_validation.csv (written by
    __main__; includes the equal-weight buy-and-hold benchmark)
  - Plots: plots/ (dashboard PNGs)
  - Literature PDF: download blocked (SSRN "Content Blocked", no
    author-hosted copy found); logged in docs/literature/DOWNLOAD_LOG.md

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
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["DBC", "EFA", "GLD", "PCRIX", "SHY", "SPY", "VNQ"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["faber_nearhigh_validation.csv", "taa_prices.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
TAA_PRICES = os.path.join(DATA, "taa_prices.csv")

# Paper's five asset classes -> tradeable ETF proxies (per-algorithm roles).
_TICKERS = {
    "us_stocks": "SPY",
    "foreign": "EFA",
    "commodities": "DBC",
    "reits": "VNQ",
    "gold": "GLD",
    "cash": "SHY",  # dashboard convention: 3m T-bill proxy
}

ASSETS = ["us_stocks", "foreign", "commodities", "reits", "gold"]
SLOT = 1.0 / len(ASSETS)
GATE = 0.95  # within 5% of the reference high
HIGH_12M_DAYS = 252  # trading days in the 12-month reference window

FABER_NEARHIGH_MODE_REGISTRY = {
    "faber_nearhigh_ath": {
        "tickers": _TICKERS,
        "label": "Faber near-high (ATH): hold asset iff within 5% of all-time high",
        "reference": "ath",
        "citation": ("Faber (2024): remain invested only when asset within 5% of its all-time high; else SHY"),
    },
    "faber_nearhigh_12m": {
        "tickers": _TICKERS,
        "label": "Faber near-high (12m): hold asset iff within 5% of 252d high",
        "reference": "12m",
        "citation": ("Faber (2024): remain invested only when asset within 5% of its 12-month high; else SHY"),
    },
}

# --- Low-drawdown _ext modes (Nov 25, 2026; lowdd_ext audit §2,
# batch E2) --- Labeled proxy extensions: commodities leg DBC→PCRIX
# (different commodity index + TIPS collateral; monthly-return corr
# 0.907, fund-level overlap cost −0.53pp/yr CAGR on 2006-02-06→
# 2026-11-23 — a labeled PROXY, not a same-index splice). Seam: PCRIX
# first valid 2002-07-01; the _ext window starts 2004-11-30 (next binder
# GLD 2004-11-18; the gate is computable from day 1, no warmup).
# Original modes are untouched. No PANEL_UNIVERSE needed: run() does not
# blanket-strip (it intersects month-end indexes per asset), and the
# runner's per-mode row scoping via the `tickers` attribute suffices.
_FABER_EXT_TICKERS = dict(_TICKERS)
_FABER_EXT_TICKERS["commodities"] = "PCRIX"
for _ext, _base in {
    "faber_nearhigh_ath_ext": "faber_nearhigh_ath",
    "faber_nearhigh_12m_ext": "faber_nearhigh_12m",
}.items():
    _cfg = dict(FABER_NEARHIGH_MODE_REGISTRY[_base])
    _cfg["tickers"] = dict(_FABER_EXT_TICKERS)
    _cfg["label"] = _cfg.get("label", _base) + " [extended: DBC→PCRIX proxy]"
    FABER_NEARHIGH_MODE_REGISTRY[_ext] = _cfg
del _ext, _base, _cfg, _FABER_EXT_TICKERS

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {
    "FaberNearHigh": [
        "faber_nearhigh_ath",
        "faber_nearhigh_12m",
        "faber_nearhigh_ath_ext",
        "faber_nearhigh_12m_ext",
    ]
}


class FaberNearHigh(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FaberNearHigh":
        key = mode.lower()
        if key not in FABER_NEARHIGH_MODE_REGISTRY:
            raise ValueError(f"Unknown FaberNearHigh registry mode: {mode}")
        cfg = FABER_NEARHIGH_MODE_REGISTRY[key].copy()
        return FaberNearHigh(mode=key, reference=cfg["reference"], config=cfg, **kwargs)

    def __init__(self, mode="faber_nearhigh_ath", reference="ath", config=None, **kwargs):
        super().__init__(min_history_months=1, **kwargs)
        self.mode = mode
        self.reference = reference
        self.config = config if config is not None else {}
        self.tickers = self.config.get("tickers", _TICKERS)

    def _compute_monthly_signals(self, prices_daily: pd.DataFrame) -> pd.DataFrame:
        tickers = self.tickers
        cash = tickers["cash"]

        def month_end(sr):
            m = sr.dropna().groupby(sr.dropna().index.to_period("M")).tail(1)
            return m[~m.index.duplicated(keep="last")]

        # Month-end closes per asset; require full history (no zero-filling).
        closes = {}
        for role in ASSETS:
            closes[role] = month_end(prices_daily[tickers[role]].astype(float))
        idx = closes[ASSETS[0]].index
        for role in ASSETS[1:]:
            idx = idx.intersection(closes[role].index)
        for role in ASSETS:
            closes[role] = closes[role].reindex(idx)
        cm = pd.DataFrame(closes)  # month-end close panel, full history only

        if self.reference == "ath":
            ref = cm.expanding(min_periods=1).max()  # running all-time high
        elif self.reference == "12m":
            # 12-month high on DAILY data, then sampled at month-end, so the
            # reference uses trading-day precision (no lookahead: rolling
            # window is backward-looking, month-end close included).
            ref_d = {}
            for role in ASSETS:
                s = prices_daily[tickers[role]].astype(float).dropna()
                ref_d[role] = s.rolling(HIGH_12M_DAYS, min_periods=1).max()
            ref_d = pd.DataFrame(ref_d)
            ref = pd.DataFrame({r: month_end(ref_d[r]) for r in ASSETS})
            ref = ref.reindex(idx)
        else:
            raise ValueError(f"Unknown reference: {self.reference}")

        near_high = (cm / ref) >= GATE

        cols = sorted({tickers[r] for r in ASSETS} | {cash})
        B = pd.DataFrame(0.0, index=idx, columns=cols)
        for date in idx:
            qual = [role for role in ASSETS if bool(near_high.loc[date, role])]
            if qual:
                # Concentrate in what is near its high (paper's "remain
                # invested" reading); diversify only across qualifiers.
                w = 1.0 / len(qual)
                for role in qual:
                    B.loc[date, tickers[role]] = w
            else:
                B.loc[date, cash] = 1.0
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
        px = pd.read_csv(TAA_PRICES, index_col=0, parse_dates=True).sort_index()
        # PCRIX is the _ext modes' commodities leg (Nov 25, 2026); the
        # originals ignore the extra column.
        need = ["SPY", "EFA", "DBC", "PCRIX", "VNQ", "GLD", "SHY"]
        missing = [t for t in need if t not in px.columns]
        if missing:
            raise ValueError(f"taa_prices.csv missing {missing}")
        out = px[need].copy()
        # No zero-filling: start where every asset has traded.
        return out.dropna(how="any")

    def run(self, S, n_jobs=1, log_progress=True):
        if S is None:
            S = self._load_prices()
        return self.run_daily_direct(S)


def _equal_weight_bh(prices_daily: pd.DataFrame) -> pd.Series:
    """Equal-weight buy-and-hold of the five ETFs (the paper's implicit
    baseline): 20% each, rebalanced monthly."""
    tickers = [_TICKERS[r] for r in ASSETS]

    def month_end(sr):
        m = sr.dropna().groupby(sr.dropna().index.to_period("M")).tail(1)
        return m[~m.index.duplicated(keep="last")]

    closes = pd.DataFrame({t: month_end(prices_daily[t].astype(float)) for t in tickers})
    closes = closes.dropna(how="any")
    w = pd.DataFrame(SLOT, index=closes.index, columns=tickers)
    px = prices_daily[tickers].loc[w.index[0] :].sort_index()
    X_d = px.pct_change(fill_method=None).add(1.0).fillna(1.0)
    combined = w.index.union(px.index).sort_values()
    B_d = w.reindex(combined).ffill().reindex(px.index).fillna(0.0)
    return AlgoResult(X_d, B_d, initial_wealth=1.0).equity


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from utils_plotting import compute_stats

    prices = FaberNearHigh._load_prices()
    rows = []
    bench_done = False
    for mode in FABER_NEARHIGH_MODE_REGISTRY:
        print(f"\n--- {mode} ---", flush=True)
        try:
            algo = FaberNearHigh.from_registry(mode)
            res = algo.run(prices)
            s = compute_stats(res.equity)
            print(
                f"  CAGR {s['CAGR']:.2%}  Sharpe {s['Sharpe']:.2f}  "
                f"MaxDD {s['MaxDD']:.2%}  ({s['Start']} -> {s['End']})"
            )
            n_cash = int((res.B["SHY"] > 0.99).sum()) if "SHY" in res.B else 0
            print(f"  all-cash days (SHY=100%): {n_cash} of {len(res.B)}")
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
            if not bench_done:
                bench_done = True
                beq = _equal_weight_bh(prices)
                bs = compute_stats(beq)
                print(
                    f"  [bench eq-weight B&H] CAGR {bs['CAGR']:.2%}  Sharpe {bs['Sharpe']:.2f}  MaxDD {bs['MaxDD']:.2%}"
                )
                rows.append(
                    {
                        "mode": "eqweight_bh_5etf",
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
    out_path = os.path.join(DATA, "faber_nearhigh_validation.csv")
    pd.DataFrame(rows).to_csv(out_path, index=False)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
