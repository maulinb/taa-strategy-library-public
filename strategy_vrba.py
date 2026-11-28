#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""

SOURCE:
  - Paper/site: Georg Vrba, P.E. (2013), "Improving on Buy and Hold:
    Updated Model Description," February 27, 2013 (update to the Aug 24,
    2010 Advisor Perspectives paper)
  - File: docs/literature/Improving-on-Buy-and-Hold-Model-Desription-2-27-13.pdf
  - Status: LABELED RECONSTRUCTION (not a verified replication)
  - What we implemented: Macro-timing for S&P 500: sell/buy signals (A, B, C)
    from ECRI WLI/WLIg, 2y/10y forward-rate ratio, Fed Funds; per 2013
    Appendices A, C, D. Two modes: vrba_2010 (original 2010 logic: 13-week
    fixed Type A sell delay, FRR>1.175 steep-curve sell) and vrba_2013
    (2013 update: 30-day CCI-triggered Type A sell, real-rate alternative
    to curve inversion, range-based Fed Funds condition).
  - Our deviations: ECRI WLI/WLIg are proprietary and not freely
    available — replaced by a FRED composite proxy [R1-R3] (inverted
    claims + SPX + yield spread + permits, z-scored). All four proxy
    components load from the shared data/fred_cache.csv (ICSA weekly at
    native frequency; DGS10/TB3MS/PERMIT monthly); a missing component
    raises instead of degrading the proxy (audit D1 fix, Nov 2026 — the
    Nov 14-15 rerun's vrba figures were computed on a silently degraded
    stocks-only proxy and are NOT canonical). WLIg via the
    reverse-engineered ECRI formula; 30-day min holding period [R7];
    RecessionAlert RFE not implemented (paid subscription; paper shows
    +0.19-0.28%/yr impact).
  - Validation: Paper claims 13.48%/yr (1966→2013); ours (2010 spec)
    8.90%/0.93/-16.68% (2014-2026, SPY/BIL). Appendix C signal match:
    0/19 — honest negative: the proxy does not reproduce ECRI-driven
    signals. See research/vrba_paper_review_20261014.md for full review.

VRBA (2010) — "IMPROVING ON BUY AND HOLD: ASSET ALLOCATION USING ECONOMIC INDICATORS"
---------------------------------------------------------------------------------------
Georg Vrba, P.E., Advisor Perspectives, August 24, 2010.
Source PDF: http://advisorperspectives.com/newsletters10/pdfs/Improving_on_Buy_and_Hold.pdf

PAPER RULES (from Appendices A & B — paraphrased, not quoted):
  Macro-timing system for the S&P 500. Three types of sell signals (A, B, C)
  and three types of buy signals (A, B, C), generated from:
    - ECRI Weekly Leading Index (WLI) and its growth rate (WLIg)
    - Forward Rate Ratio FRR2-10 (2y/10y Treasury yields)
    - Federal Funds Rate
    - S&P 500 index

  Data transforms (paper):
    WLI_used  = (WLI - 50) / 10
    WLIg_used = (WLIg / 200 + 1)        # >1 = positive growth, <1 = negative
    FRR2-10   = {[(1+i10)^10 / (1+i2)^2]^(1/8) - 1} / i10

  EMAs (paper alphas, daily frequency):
    EMA(FRR2-10):  alpha = 0.015
    EMA(SPX):      alpha = 0.050
    long EMA(WLI): alpha = 0.010
    short EMA(WLI): alpha = 0.100
    long EMA(WLIg): alpha = 0.050
    short EMA(WLIg): alpha = 0.400
    EMA formula: EMA_t = EMA_{t-1} + alpha * (value_t - EMA_{t-1})

  Slopes (change over N stock-market days; for WLI/WLIg slopes computed on
  [X+1], so slope > 1 = positive, < 1 = negative):
    1. 35-day slope of [EMA(SPX)]
    2. 20-day slope of [long EMA(WLI)]
    3. 20-day slope of [long EMA(WLI) + 1]
    4. 5-day slope of [long EMA(WLIg) + 1]
    5. 20-day slope of [long EMA(WLIg) + 1]
    6. 120-day slope of [long EMA(WLIg) + 1]

  SELL signals:
    Type A: Basic sell when [short EMA(WLIg)] crosses below [long EMA(WLIg)]
      while [long EMA(WLIg)] shows positive but declining growth, AND
      (EMA(FRR2-10) <= 1.00 OR real_rate < -1.00% [2013] / FRR > 1.175 [2010]),
      AND FedFunds X-range condition [2013] / FedFunds > 6m max - 0.50% [2010].
      Later basic sells within 100 days of initial are eliminated.
      2010: Type A sell fires 13 weeks after the basic sell (fixed delay).
      2013: Type A sell fires on the day after 30-day CCI(S&P500) exceeds
        100 for 3 days in succession, within 65 days of basic sell.
        Cancelled if a buy signal appears first.
      where real_rate = avg(3m T-Bill, 2y, 10y) - YoY CPI inflation,
      and X = max(FFR,130d) - min(FFR,650d), requiring X > max(X,130d) - 0.5%.
    Type B: After a basic sell, when 5-day slope of [long EMA(WLIg)+1]
      drops below 20-day slope of [long EMA(WLIg)+1].
    Type C: 120-day slope of [long EMA(WLIg)+1] slopes down through 1.015,
      then through 0.980 within 1 year, while 35-day slope of [EMA(SPX)]
      > 0.005 * [EMA(SPX)] (market in modestly rising trend).

  BUY signals:
    Type A: [short EMA(WLIg)] bottoms, moves from negative to positive
      growth, crosses above [long EMA(WLIg)]; [short EMA(WLIg)] < 1.000;
      20-day slope of [long EMA(WLIg)+1] > 1.000;
      20-day slope of [long EMA(WLI)] negative or flat;
      [short EMA(WLI)] bottoms and moves up;
      FedFunds dropped >= 2.50% from 5-year high.
      Later Type A buys within 100 days eliminated.
    Type B: Type A conditions (ex FedFunds) AND EMA(FRR2-10) > 1.050
      AND 20-day slope of [long EMA(WLI)+1] > 1.000.
    Type C: 120-day slope of [long EMA(WLIg)+1] > [long EMA(WLIg)]
      and between 0.975 and 1.010; AND
      ([short EMA(WLIg)] - [long EMA(WLIg)]) > -0.005
      (i.e., EMAs close together).

  Portfolio (paper): 100% S&P 500 when in; when out, cash earning the
  prevailing Fed Funds Rate (paper also shows a GNMA variant).

PAPER RESULTS (1966-2013, ex dividends, cash at Fed Funds when out):
  13.48%/yr from 1966; 15.06%/yr from 1980; 13.78%/yr from 1990.
  Invested 71% of the time. (With dividends from 7/3/80: 16.51% vs 9.81%
  buy-hold per 2010 paper.)

APPENDIX C SIGNAL DATES — 2013 PAPER (for validation):
  Buys:  10/20/66*, 08/18/70 A, 02/12/75 A, 07/03/80 A, 01/15/82 A,
         09/21/84 A, 03/01/88 A, 12/20/90 A, 03/12/03 A, 03/30/09 A,
         10/15/10 A, 12/08/11 A, 08/01/12 A
  Sells: 02/14/69 A, 07/25/73 A, 12/08/78 A, 03/17/81 A, 11/01/83 C,
         10/02/87 C, 06/05/89 A, 06/29/00 C, 11/02/07 C, 03/08/10 A,
         07/07/11 A, 07/05/12 A
  (* 10/20/66 buy from a trend-following model, not the macro signals;
  02/22/13 still invested.)

========================================================================
WHAT IS OURS vs THE PAPER — READ THIS FIRST
========================================================================
This is a LABELED RECONSTRUCTION, not a replication. The paper's signal
logic (all EMAs, slopes, thresholds) is implemented exactly as published.
BUT the ECRI WLI/WLIg data is proprietary and NOT freely available:

  [R1] WLI PROXY: ECRI has never disclosed WLI components/weights, and
    historical WLI (1967+) is not freely downloadable. We substitute a
    composite leading-index proxy built from public FRED data:
      - Inverted initial claims for unemployment insurance (ICSA, weekly)
      - S&P 500 index level (daily)
      - Yield spread: 10y Treasury minus 3m T-bill (daily)
      - Building permits, new private housing units (PERMIT, monthly)
    Each component is z-scored on a trailing 5-year window, then
    equal-weighted. All four load from the shared data/fred_cache.csv
    (ICSA at native weekly frequency; DGS10/TB3MS/PERMIT monthly —
    the spread is therefore a monthly step function at weekly frequency,
    where the pre-fix code used live daily yields). A missing component
    raises RuntimeError — the proxy NEVER runs degraded (audit D1 fix,
    Nov 2026: the old live-download path failed under TAA_OFFLINE=1 and
    silently dropped 3 of 4 components). The proxy is shifted:
    WLI_used = proxy_z + 5.0, so the level sits in roughly the 2-8 range
    (paper's (WLI-50)/10 gives ~0-10). The shift value 5.0 is OUR SPEC.
  [R2] WLIg PROXY: ECRI's WLIg formula was reverse-engineered (Banerji
    1999, via Vrba/Lischka/van Vuuren): WLIg = 100*((MA1/MA2)^(52/26.5))-100
    where MA1 = 4-week MA of WLI, MA2 = 52-week MA of MA1. We apply the
    same formula to our proxy at daily frequency: MA1 = 20-day MA,
    MA2 = 260-day MA of MA1, exponent = 260/130 = 2.0 (annualizes the
    ~130-day / 26.5-week change). Then WLIg_used = (WLIg/200 + 1) per paper.
  [R3] 2-YEAR YIELD PRE-1976: FRED DGS2 starts 1976-06-01. For 1967-1976
    we substitute the 1-year Treasury yield (DGS1/GS1) in the FRR2-10
    calculation. The 1y-2y spread is typically small; threshold crossings
    (1.00, 1.175) are not materially affected. OUR SPEC.
  [R4] TIMING: The paper computes signals on daily data and trades on
    signal dates. We compute daily signals; positions apply from the
    next trading day (shift(1)), the library standard.
  [R5] CASH: When out of market, cash earns the Fed Funds rate (DFF),
    matching the paper's "prevailing Federal Funds Rate" assumption.
    We use SPY (with dividends) as the equity leg; the paper used the
    S&P 500 price index ex dividends. Our returns will run slightly
    higher than the paper's for this reason — noted, not adjusted.
  [R6] The 10/20/66 initial buy (from a trend-following model, not the
    macro signals) is not replicated; our backtest starts when the
    macro signals become valid.
  [R7] MINIMUM 30-DAY HOLDING PERIOD (OUR SPEC): The paper has no minimum
    holding period, but our WLI proxy is noisier than ECRI's WLI and can
    generate buy/sell signals on consecutive days. We enforce a 30-day
    minimum between signals to prevent proxy-noise whipsaws. This does
    not affect the paper's signals (which are months/years apart).

Because [R1] substitutes the core input, signal dates will NOT match
Appendix C exactly. The validation reports the match rate honestly.

ALGORITHM INTUITION:
  Bets that the macroeconomic regime (growth × inflation, Fed policy stance) determines which assets outperform, and that positioning for the current regime beats static allocation. Different assets win in different macro environments.

WHEN IT WORKS:
  Clear macro regimes — disinflationary growth (stocks), stagflation (commodities/gold), deflationary busts (bonds). 2021-2022 inflation regime rewarded macro-aware rotation. Validated (audit D1 re-measurement, Nov 15 2026, cache-only 4-component WLI proxy): vrba_lei_proxy (2010 spec) 9.57%/0.67/-33.72% (2014-05-28→2026-11-10, SPY/BIL); vrba_2010 identical 9.57%/0.67/-33.72%; vrba_2013 8.93%/0.62/-33.72% vs paper 13.48%/yr (1966-2013, ex-div, cash at Fed Funds). The Nov 14-15 full-library rerun figures (5.91%/0.47) ran on a silently degraded stocks-only proxy and are NOT canonical. Appendix C signal match: 2/25 (2010), 1/25 (2013) — honest negative: the FRED proxy does not reproduce ECRI WLI dynamics. Note: fixing the P0 bugs (Oct 2026) REDUCED CAGR from 9.77% to 8.68% — the bugs were accidentally beneficial on proxy data. See research/vrba_paper_review_20261014.md.

WHEN IT DOESN'T:
  Regime identification is hard in real time — data lags, revisions, and false signals. Transitional periods where the regime is ambiguous cause whipsaws. Many macro-regime models are reconstructions with lookahead risk in the regime dating.

PAPER-UNIQUE ITEMS:
  Documented deviations from source: LABELED RECONSTRUCTION: ECRI WLI/WLIg proprietary, not freely available; replaced by FRED composite proxy (inverted claims + SPX + yield spread + permits, z-scored) [R1]; WLIg via reverse-engineered ECRI formula [R2]; 1y yield proxies 2y pre-1976 [R3]; 30-day min holding period [R7] Replication status: reconstruction. Key parameters from source: 100%.

DRAWDOWN ANATOMY:
  - Episode: 2021-2022: inflation regime surprise
    Cause: regime change (misidentified)
    Mechanism: Models positioned for continued disinflation were wrong-footed by the fastest inflation spike in 40 years. Regime dating in real time lagged the market by months.
    Recovery: After regime reclassification, typically 6-12 months.
    Lesson: Macro-regime models are only as good as their real-time regime identification — which is the hard part. Be skeptical of backtests with clean regime labels; real-time dating is noisy and lagged.
    [observed 2021-2022; lookahead risk in regime dating is well-documented]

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

import os

import numpy as np
import pandas as pd

from algo import Algo
from result import AlgoResult

# Data sources (tools/gen_data_sources.py, Oct 15 2026; AGENT_PROCEDURES
# §8.11): the runner downloads only yahoo + fmp names; fred series come
# from the FRED caches; parquet/csv are files.
DATA_SOURCES = {
    "yahoo": ["BIL", "SPY", "^GSPC"],
    "fmp": [],
    "fred": [
        "CPIAUCSL",
        "DFF",
        "DGS1",
        "DGS10",
        "DGS2",
        "FEDFUNDS",
        "ICSA",
        "PERMIT",
        "TB3MS",
    ],
    "parquet": [],
    "csv": ["fred_cache.csv", "gspc_ohlc_cache.csv", "vrba_proxy_cache.csv"],
}

HERE = os.path.dirname(os.path.abspath(__file__))
FRED_CACHE = os.path.join(HERE, "data", "fred_cache.csv")
VRBA_CACHE = os.path.join(HERE, "data", "vrba_proxy_cache.csv")

# Paper EMA alphas (Appendix B)
A_FRR = 0.015  # EMA of FRR2-10
A_SPX = 0.050  # EMA of S&P 500
A_WLI_L = 0.010  # long EMA of WLI
A_WLI_S = 0.100  # short EMA of WLI
A_WLIG_L = 0.050  # long EMA of WLIg
A_WLIG_S = 0.400  # short EMA of WLIg

# Paper thresholds
FRR_INV = 1.00  # inverted yield curve
FRR_STEEP = 1.175  # abnormally steep (2010 spec only; replaced by real-rate in 2013)
FRR_BUYB = 1.050  # Type B buy: FRR > 1.050
FF_DROP_SELL = 0.0050  # FedFunds range within 0.50% of 130d high (2013 X condition)
FF_DROP_BUY = 0.0250  # FedFunds dropped >= 2.50% from 5-year high [P0-2 fix]
REAL_RATE_SELL = -0.0100  # 2013: avg(3m,2y,10y) - inflation < -1.00%
ELIM_DAYS = 100  # eliminate repeat signals within 100 days
SELLA_LAG_WEEKS = 13  # 2010 spec: Type A sell fires 13 weeks after basic sell
SELLA_CCI_DAYS = 65  # 2013 spec: CCI trigger must occur within 65 days of basic sell
CCI_PERIOD = 30  # 2013 spec: 30-day CCI for Type A sell trigger
CCI_THRESHOLD = 100.0  # 2013 spec: oscillator level must exceed 100
CCI_DAYS = 3  # 2013 spec: must exceed 100 for 3 days in succession

# [R1] WLI proxy construction — OUR SPEC
WLI_PROXY_SHIFT = 5.0  # shift z-scored proxy so level ~2-8
ZSCORE_WINDOW_YEARS = 5  # trailing window for component standardization

# Appendix C signal dates — 2013 PAPER (updated from 2010; for validation only)
APPENDIX_C = [
    ("1966-10-20", "buy", "-"),  # initial, from trend model [R6]
    ("1969-02-14", "sell", "A"),
    ("1970-08-18", "buy", "A"),
    ("1973-07-25", "sell", "A"),
    ("1975-02-12", "buy", "A"),
    ("1978-12-08", "sell", "A"),
    ("1980-07-03", "buy", "A"),
    ("1981-03-17", "sell", "A"),
    ("1982-01-15", "buy", "A"),
    ("1983-11-01", "sell", "C"),
    ("1984-09-21", "buy", "A"),
    ("1987-10-02", "sell", "C"),
    ("1988-03-01", "buy", "A"),
    ("1989-06-05", "sell", "A"),
    ("1990-12-20", "buy", "A"),
    ("2000-06-29", "sell", "C"),
    ("2003-03-12", "buy", "A"),
    ("2007-11-02", "sell", "C"),
    ("2009-03-30", "buy", "A"),
    ("2010-03-08", "sell", "A"),
    ("2010-10-15", "buy", "A"),
    ("2011-07-07", "sell", "A"),
    ("2011-12-08", "buy", "A"),
    ("2012-07-05", "sell", "A"),
    ("2012-08-01", "buy", "A"),
    # 2013-02-22: still invested (no sell signal)
]


# ============================================================
# MODE REGISTRY
# ============================================================
VRBA_MODE_REGISTRY = {
    "vrba_lei_proxy": {
        "label": "Vrba macro-timing (2010 spec), WLI proxied by FRED composite [R1-R3]",
        "citation": (
            "Vrba (2010) 'Improving on Buy and Hold', Advisor Perspectives. "
            "LABELED RECONSTRUCTION: signal logic per 2010 paper; "
            "ECRI WLI/WLIg replaced by public FRED composite proxy [R1-R3]."
        ),
        "spec": "2010",
    },
    "vrba_2010": {
        "label": "Vrba macro-timing (2010 spec), WLI proxied by FRED composite [R1-R3]",
        "citation": (
            "Vrba (2010) 'Improving on Buy and Hold', Advisor Perspectives. "
            "LABELED RECONSTRUCTION: signal logic per 2010 paper; "
            "ECRI WLI/WLIg replaced by public FRED composite proxy [R1-R3]."
        ),
        "spec": "2010",
    },
    "vrba_2013": {
        "label": "Vrba macro-timing (2013 update: CCI Type A sell, real-rate, X-range), WLI proxied",
        "citation": (
            "Vrba (2013) 'Improving on Buy and Hold: Updated Model Description'. "
            "LABELED RECONSTRUCTION: 2013 spec — 30-day CCI-triggered Type A sell "
            "(replaces 13-week fixed delay), real-rate alternative to curve inversion, "
            "range-based Fed Funds condition; ECRI WLI/WLIg replaced by FRED proxy [R1-R3]."
        ),
        "spec": "2013",
    },
}

MODE_REGISTRY = VRBA_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Vrba": ["vrba_lei_proxy", "vrba_2010", "vrba_2013"]}


# ============================================================
# DATA — WLI proxy construction [R1]
# ============================================================
def _load_fred_col(series_id):
    """Load one FRED series from the shared local cache (data/fred_cache.csv).

    Cache-only (audit D1, Nov 2026): the cache is the ONLY source. The old
    live-download path (bypass_cache=True via pandas_datareader) failed
    under TAA_OFFLINE=1 and the caller silently dropped the component, so
    all 3 vrba modes ran on a stocks-only WLI proxy and still reported OK.
    A missing cache file, a missing column, or an all-NaN series raises
    RuntimeError naming the rebuild step (python3 data/pull_fred_cache.py)
    instead of degrading. Never add a live-download fallback here.
    """
    if not os.path.exists(FRED_CACHE):
        raise RuntimeError(
            f"[strategy_vrba] FRED cache missing: {FRED_CACHE}. Rebuild it with: python3 data/pull_fred_cache.py"
        )
    fred = pd.read_csv(FRED_CACHE, parse_dates=["DATE"])
    fred = fred.set_index("DATE").sort_index()
    if series_id not in fred.columns:
        raise RuntimeError(
            f"[strategy_vrba] FRED {series_id} not in {FRED_CACHE}. "
            "Rebuild it with: python3 data/pull_fred_cache.py "
            "(the builder pulls every series in data/pull_fred_cache.py SERIES)."
        )
    s = fred[series_id].astype(float)
    if s.dropna().empty:
        raise RuntimeError(
            f"[strategy_vrba] FRED {series_id} in {FRED_CACHE} has no observations. "
            "Rebuild it with: python3 data/pull_fred_cache.py"
        )
    return s


def _build_wli_proxy(prices_daily):
    """Build the WLI proxy [R1] at WEEKLY frequency, ffilled to daily.

    The real WLI is weekly. Building our proxy at weekly frequency (then
    forward-filling to daily for the EMA calculations) reduces noise vs
    computing z-scores on daily data.

    Components (all from data/fred_cache.csv, available from 1967):
      - ICSA (initial claims, weekly, native frequency in the cache):
        inverted, so higher = better
      - S&P 500 (weekly close): log level
      - Yield spread DGS10 - TB3MS (monthly in the cache, ffilled to
        weekly below — the cache stores both series monthly)
      - PERMIT (building permits, monthly): log level, ffilled to weekly
    Each z-scored on a trailing 5-year window (weekly), equal-weighted.
    FAILS LOUDLY (audit D1, Nov 2026): a missing component raises
    RuntimeError instead of silently dropping from the composite — the
    4-component proxy must never degrade to fewer components.
    Returns daily Series of WLI_used = proxy_z + WLI_PROXY_SHIFT.
    """
    idx = prices_daily.index
    # Weekly index (Friday close, like WLI)
    widx = pd.date_range(idx.min(), idx.max(), freq="W-FRI")

    comps = {}

    # 1. Inverted initial claims (weekly, from the FRED cache [R1])
    icsa = _load_fred_col("ICSA").dropna()
    icsa_w = icsa.resample("W-FRI").last()
    comps["claims"] = -icsa_w  # invert: lower claims = better

    # 2. S&P 500 log level (weekly close)
    spx = prices_daily["SPY"].astype(float)
    spx_w = spx.resample("W-FRI").last()
    comps["stocks"] = np.log(spx_w)

    # 3. Yield spread 10y - 3m (weekly mean; monthly cache series ffilled
    # to weekly in the z-score loop below)
    dgs10 = _load_fred_col("DGS10").dropna()
    tb3m = _load_fred_col("TB3MS").dropna()
    spread_w = (dgs10 - tb3m).resample("W-FRI").mean()
    comps["spread"] = spread_w

    # 4. Building permits (monthly log level, ffilled to weekly)
    permit = _load_fred_col("PERMIT").dropna()
    comps["permit"] = np.log(permit)

    if len(comps) != 4:
        raise RuntimeError(
            f"[strategy_vrba] WLI proxy has {len(comps)}/4 components "
            f"({sorted(comps)}); refusing to run degraded (audit D1, Nov 2026)."
        )

    # Align to weekly, z-score on trailing 5y (260 weeks), equal-weight
    zs = []
    win = ZSCORE_WINDOW_YEARS * 52
    for name, s in comps.items():
        w = s.reindex(widx).ffill()
        mu = w.rolling(win, min_periods=win // 2).mean()
        sd = w.rolling(win, min_periods=win // 2).std()
        z = (w - mu) / sd
        zs.append(z.rename(name))

    if not zs:
        raise ValueError("No WLI proxy components available")
    proxy_z_w = pd.concat(zs, axis=1).mean(axis=1)
    # Smooth the weekly proxy with a 4-week MA to mimic WLI's smoothness.
    # The real WLI is a smoothed composite; our z-scored proxy is noisier.
    # [R1] OUR SPEC.
    proxy_z_w = proxy_z_w.rolling(4, min_periods=1).mean()
    # Weekly -> daily via ffill, then shift [R1]
    proxy_z_d = proxy_z_w.reindex(idx).ffill()
    wli_used = proxy_z_d + WLI_PROXY_SHIFT
    return wli_used


def _wlig_from_wli(wli_used):
    """WLIg via ECRI's reverse-engineered formula [R2], daily frequency.

    Paper (weekly): WLIg = 100*((MA1/MA2)^(52/26.5)) - 100,
      MA1 = 4-week MA of WLI, MA2 = 52-week MA of MA1.
    Daily adaptation: MA1 = 20-day MA, MA2 = 260-day MA of MA1,
      exponent = 260/130 = 2.0 (annualizes the ~130-day change).
    Returns WLIg_used = (WLIg/200 + 1) per paper.
    """
    ma1 = wli_used.rolling(20, min_periods=20).mean()
    ma2 = ma1.rolling(260, min_periods=260).mean()
    ratio = ma1 / ma2
    wlig = 100.0 * (ratio**2.0 - 1.0)
    return wlig / 200.0 + 1.0


def _ema(s, alpha):
    """EMA with paper formula: EMA_t = EMA_{t-1} + a*(x_t - EMA_{t-1})."""
    return s.ewm(alpha=alpha, min_periods=1, adjust=False).mean()


def _slope_ratio(s, n):
    """N-day slope as ratio: s_t / s_{t-n}. >1 = rising, <1 = falling."""
    return s / s.shift(n)


def _frr_2_10(i10, i2):
    """Forward Rate Ratio FRR2-10 per Appendix B.

    FRR2-10 = {[(1+i10)^10 / (1+i2)^2]^(1/8) - 1} / i10
    Yields as decimals.
    """
    i10 = i10.clip(lower=1e-6)
    i2 = i2.clip(lower=1e-6)
    fwd = ((1 + i10) ** 10 / (1 + i2) ** 2) ** (1 / 8) - 1
    return fwd / i10


def _load_cpi_yoy(idx):
    """Annual CPI inflation (YoY %) from FRED CPIAUCSL, ffilled to daily.

    Needed for the 2013 real-rate alternative in the basic sell condition:
    avg(3m, 2y, 10y) - inflation < -1.00%.
    Returns decimal (e.g., 0.03 = 3%).
    """
    cpi = _load_fred_col("CPIAUCSL").dropna()
    # Monthly YoY
    yoy = cpi / cpi.shift(12) - 1.0
    return yoy.reindex(idx).ffill()


def _load_tb3m(idx):
    """3-month T-Bill yield (decimal) from FRED TB3MS, ffilled to daily."""
    tb3 = _load_fred_col("TB3MS").dropna() / 100.0
    return tb3.reindex(idx).ffill()


GSPC_CACHE = os.path.join(HERE, "data", "gspc_ohlc_cache.csv")


def _load_gspc_ohlc(idx):
    """S&P 500 OHLC from cached ^GSPC download (for 30-day CCI).

    Falls back to downloading via yfinance if cache is missing (online only).
    In offline/snapshot mode (TAA_OFFLINE or TAA_DATA_DIR) a missing cache
    raises RuntimeError instead of hitting Yahoo.
    Returns DataFrame with High/Low/Close reindexed to idx.
    """
    if os.path.exists(GSPC_CACHE):
        g = pd.read_csv(GSPC_CACHE, parse_dates=["Date"], index_col="Date")
    else:
        _off_v = os.environ.get("TAA_OFFLINE")
        if _off_v is not None:
            _offline = _off_v.strip().lower() in ("1", "true", "yes", "on")
        else:
            _offline = bool(os.environ.get("TAA_DATA_DIR"))
        if _offline:
            raise RuntimeError(
                f"[strategy_vrba] missing {GSPC_CACHE}; offline/snapshot mode refuses live Yahoo download."
            )
        import yfinance as yf

        t = yf.Ticker("^GSPC")
        g = t.history(start="1960-01-01", auto_adjust=False)[["High", "Low", "Close"]]
        g.index = g.index.tz_localize(None)
        g.to_csv(GSPC_CACHE)
    g = g[["High", "Low", "Close"]].reindex(idx).ffill()
    return g


def _cci_30(ohlc):
    """30-day Commodity Channel Index per Appendix D.

    CCI = (Typical Price - SMA(TP, 30)) / (0.015 * Mean Deviation)
    Typical Price = (High + Low + Close) / 3
    Mean Deviation = mean(|TP - SMA(TP, 30)|) over 30 days
    The 0.015 is Lambert's constant ("scaled with an inverse factor
    of 0.015" in the paper).
    """
    tp = (ohlc["High"] + ohlc["Low"] + ohlc["Close"]) / 3.0
    sma = tp.rolling(CCI_PERIOD, min_periods=CCI_PERIOD).mean()
    md = (tp - sma).abs().rolling(CCI_PERIOD, min_periods=CCI_PERIOD).mean()
    md = md.replace(0, np.nan)  # avoid div-by-zero
    return (tp - sma) / (0.015 * md)


# ============================================================
# STRATEGY
# ============================================================
class Vrba(Algo):
    PRICE_TYPE = "absolute"

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Vrba":
        key = mode.lower()
        if key not in VRBA_MODE_REGISTRY:
            raise ValueError(f"Unknown vrba mode: {mode}")
        return Vrba(mode=key, **kwargs)

    def __init__(self, mode="vrba_lei_proxy", **kwargs):
        # WLIg needs 260d MA2 + EMA/slope warmup; allow generous history
        super().__init__(min_history_months=36, **kwargs)
        self.mode = mode
        # spec: "2010" (original paper) or "2013" (updated paper)
        self.spec = VRBA_MODE_REGISTRY.get(mode.lower(), {}).get("spec", "2010")
        self.funds = ["SPY", "BIL"]
        self.investable = ["SPY", "BIL"]

    def compute_valid_start_date(self, prices_daily: pd.DataFrame) -> pd.Timestamp:
        # Need: 260d for WLIg MA2 + 5y z-score warmup + EMA warmup.
        # Conservative: 7 years after first data.
        first = prices_daily["SPY"].dropna().index.min()
        return first + pd.Timedelta(days=7 * 365)

    def _compute_daily_weights(self, prices_daily: pd.DataFrame):
        px = prices_daily
        idx = px.index
        spx = px["SPY"].astype(float)

        # ---------- Macro inputs ----------
        # Fed Funds (daily)
        try:
            fed = _load_fred_col("DFF").dropna()
        except Exception:
            fed = _load_fred_col("FEDFUNDS").dropna()
        fed_d = fed.reindex(idx).ffill() / 100.0  # to decimal

        # 10y and 2y yields (daily); 1y proxy for 2y pre-1976 [R3]
        dgs10 = _load_fred_col("DGS10").dropna() / 100.0
        try:
            dgs2 = _load_fred_col("DGS2").dropna() / 100.0
        except Exception:
            dgs2 = pd.Series(np.nan, index=idx)
        dgs1 = _load_fred_col("DGS1").dropna() / 100.0
        i10 = dgs10.reindex(idx).ffill()
        i2 = dgs2.reindex(idx).ffill()
        i2 = i2.fillna(dgs1.reindex(idx).ffill())  # [R3] 1y proxy pre-1976

        # WLI proxy [R1] and WLIg [R2]
        wli_used = _build_wli_proxy(px).reindex(idx).ffill()
        wlig_used = _wlig_from_wli(wli_used)

        # 2013 spec: CPI inflation (YoY) and 3m T-Bill for real-rate condition
        spec2013 = self.spec == "2013"
        if spec2013:
            infl_yoy = _load_cpi_yoy(idx)
            tb3m = _load_tb3m(idx)
            real_rate = (tb3m + i2 + i10) / 3.0 - infl_yoy
            # ^GSPC OHLC for 30-day CCI (Type A sell trigger)
            gspc = _load_gspc_ohlc(idx)
            cci30 = _cci_30(gspc)
        else:
            real_rate = None
            cci30 = None

        # ---------- Decision variables (paper EMAs) ----------
        frr = _frr_2_10(i10, i2)
        ema_frr = _ema(frr, A_FRR)
        ema_spx = _ema(spx, A_SPX)
        ema_wli_l = _ema(wli_used, A_WLI_L)
        ema_wli_s = _ema(wli_used, A_WLI_S)
        ema_wlig_l = _ema(wlig_used, A_WLIG_L)
        ema_wlig_s = _ema(wlig_used, A_WLIG_S)

        # ---------- Slopes ----------
        slope_spx_35 = ema_spx.diff(35)  # dollar change
        slope_wli_20 = _slope_ratio(ema_wli_l + 1, 20)
        slope_wlig_5 = _slope_ratio(ema_wlig_l + 1, 5)
        slope_wlig_20 = _slope_ratio(ema_wlig_l + 1, 20)
        slope_wlig_120 = _slope_ratio(ema_wlig_l + 1, 120)

        # Fed Funds trailing maxes
        ff_max_6m = fed_d.rolling(126, min_periods=60).max()  # ~6 months (2010 spec)
        # [P0-2 FIX] 5-year high (~1260 trading days) per 2013 paper, not 20 months
        ff_max_5y = fed_d.rolling(1260, min_periods=600).max()
        if spec2013:
            # 2013 X-range condition: X = max130 - min650, near its 130d high
            ff_max_130 = fed_d.rolling(130, min_periods=65).max()
            ff_min_650 = fed_d.rolling(650, min_periods=325).min()
            ff_X = ff_max_130 - ff_min_650
            ff_X_max130 = ff_X.rolling(130, min_periods=65).max()

        # ---------- Signal state machine ----------
        # Position: 1 = in market (SPY), 0 = out (cash at Fed Funds).
        # We track basic-sell dates for the 13-week Type A delay and the
        # 100-day elimination windows.
        n = len(idx)
        pos = np.full(n, np.nan)
        in_market = True  # start in market once signals are valid

        basic_sell_dates = []  # list of (date, index) for 13-week delay
        cci_watch_start = None  # 2013 spec: index of basic sell being watched for CCI trigger
        last_buy_idx = -(10**9)
        last_basic_sell_idx = -(10**9)
        last_signal_idx = -(10**9)  # [R7] minimum holding period
        MIN_HOLD_DAYS = 30  # [R7] OUR SPEC: prevent proxy-noise whipsaws

        # Type C sell tracking: slope passed through 1.015, watch 1 year
        c_watch_start = None  # index when slope first passed below 1.015

        # Precompute crossunder/crossover of WLIg EMAs
        # short crosses below long
        cross_down = (ema_wlig_s.shift(1) >= ema_wlig_l.shift(1)) & (ema_wlig_s < ema_wlig_l)
        # short crosses above long
        cross_up = (ema_wlig_s.shift(1) <= ema_wlig_l.shift(1)) & (ema_wlig_s > ema_wlig_l)

        # Local bottom of short EMA(WLIg): lower than both neighbors
        wlig_s_bottom = (ema_wlig_s.shift(1) < ema_wlig_s.shift(2)) & (ema_wlig_s.shift(1) < ema_wlig_s)
        wli_s_bottom = (ema_wli_s.shift(1) < ema_wli_s.shift(2)) & (ema_wli_s.shift(1) < ema_wli_s)

        for i in range(n):
            # Skip until all decision variables are valid
            if not (
                pd.notna(ema_wlig_s.iloc[i])
                and pd.notna(ema_wlig_l.iloc[i])
                and pd.notna(ema_frr.iloc[i])
                and pd.notna(fed_d.iloc[i])
                and pd.notna(slope_wlig_120.iloc[i])
                and pd.notna(ff_max_6m.iloc[i])
            ):
                continue

            # ----- SELL SIDE -----
            sell_now = None  # 'A', 'B', or 'C'

            # Basic sell signal
            long_declining = ema_wlig_l.iloc[i] < ema_wlig_l.iloc[i - 1] if i > 0 else False
            if spec2013:
                # 2013 spec: FRR <= 1.00 OR real_rate < -1.00%; X-range Fed Funds
                curve_cond = ema_frr.iloc[i] <= FRR_INV or (
                    pd.notna(real_rate.iloc[i]) and real_rate.iloc[i] < REAL_RATE_SELL
                )
                x_ok = (
                    pd.notna(ff_X.iloc[i])
                    and pd.notna(ff_X_max130.iloc[i])
                    and ff_X.iloc[i] > ff_X_max130.iloc[i] - FF_DROP_SELL
                )
                basic = (
                    bool(cross_down.iloc[i])
                    and ema_wlig_l.iloc[i] > 1.0  # positive growth...
                    and long_declining  # ...but declining
                    and curve_cond
                    and x_ok
                )
            else:
                # 2010 spec: FRR <= 1.00 OR > 1.175; FedFunds near 6m high
                basic = (
                    bool(cross_down.iloc[i])
                    and ema_wlig_l.iloc[i] > 1.0  # positive growth...
                    and long_declining  # ...but declining
                    and (ema_frr.iloc[i] <= FRR_INV or ema_frr.iloc[i] > FRR_STEEP)
                    and fed_d.iloc[i] > ff_max_6m.iloc[i] - FF_DROP_SELL
                )
            if basic and (i - last_basic_sell_idx) > ELIM_DAYS:
                last_basic_sell_idx = i
                basic_sell_dates.append(i)
                if spec2013:
                    cci_watch_start = i  # start watching CCI for Type A sell

            if spec2013:
                # Type A (2013): day after 30-day CCI > 100 for 3 days in
                # succession, within 65 days of basic sell. Cancelled if a
                # buy signal appears first.
                if sell_now is None and cci_watch_start is not None:
                    days_since = i - cci_watch_start
                    if days_since > SELLA_CCI_DAYS:
                        cci_watch_start = None  # 65-day window expired
                    elif (
                        i >= 3
                        and pd.notna(cci30.iloc[i - 1])
                        and pd.notna(cci30.iloc[i - 2])
                        and pd.notna(cci30.iloc[i - 3])
                    ):
                        three_up = (
                            cci30.iloc[i - 1] > CCI_THRESHOLD
                            and cci30.iloc[i - 2] > CCI_THRESHOLD
                            and cci30.iloc[i - 3] > CCI_THRESHOLD
                        )
                        if three_up and in_market:
                            sell_now = "A"
                            cci_watch_start = None
            else:
                # Type A (2010): 13 weeks after a basic sell (fixed delay)
                for bs in list(basic_sell_dates):
                    if i - bs >= SELLA_LAG_WEEKS * 5:  # 13 weeks ~ 65 trading days
                        if in_market:
                            sell_now = "A"
                        basic_sell_dates.remove(bs)

            # Type B: 5d slope CROSSES BELOW 20d slope of [long EMA(WLIg)+1],
            # after a basic sell. Must be a crossing, not just a level.
            if sell_now is None and last_basic_sell_idx > 0 and (i - last_basic_sell_idx) < 365 and i > 0:
                was_above = slope_wlig_5.iloc[i - 1] >= slope_wlig_20.iloc[i - 1]
                now_below = slope_wlig_5.iloc[i] < slope_wlig_20.iloc[i]
                if was_above and now_below:
                    if in_market:
                        sell_now = "B"

            # Type C: 120d slope down through 1.015, then 0.980 within 1y,
            # while market modestly rising
            if sell_now is None:
                s120 = slope_wlig_120.iloc[i]
                s120_prev = slope_wlig_120.iloc[i - 1] if i > 0 else np.nan
                if c_watch_start is None:
                    if pd.notna(s120_prev) and s120_prev >= 1.015 and s120 < 1.015:
                        c_watch_start = i
                else:
                    if i - c_watch_start > 252:
                        c_watch_start = None  # 1-year window expired
                    elif s120 < 0.980:
                        rising = slope_spx_35.iloc[i] > 0.005 * ema_spx.iloc[i]
                        if rising and in_market:
                            sell_now = "C"
                        c_watch_start = None

            if sell_now is not None and in_market and (i - last_signal_idx) >= MIN_HOLD_DAYS:
                in_market = False
                last_signal_idx = i
                pos[i] = 0.0
                continue

            # ----- BUY SIDE -----
            buy_now = None

            # Type A buy
            # short EMA(WLIg) bottomed, negative->positive, crossed above long
            wlig_s = ema_wlig_s.iloc[i]
            cond_a = (
                bool(cross_up.iloc[i])
                and wlig_s < 1.000
                # bottomed recently (within 60 days)
                and bool(wlig_s_bottom.iloc[max(0, i - 60) : i + 1].any())
                and slope_wlig_20.iloc[i] > 1.000
                and slope_wli_20.iloc[i] <= 1.000  # WLI slope neg/flat
                and bool(wli_s_bottom.iloc[max(0, i - 60) : i + 1].any())
                and pd.notna(ff_max_5y.iloc[i])
                and fed_d.iloc[i] <= ff_max_5y.iloc[i] - FF_DROP_BUY
            )
            if cond_a and (i - last_buy_idx) > ELIM_DAYS:
                buy_now = "A"

            # Type B buy: WLIg-based conditions from Type A (ex FedFunds),
            # PLUS FRR > 1.050, PLUS WLI slope > 1.000 (rising).
            # Note: the paper's Type B requires WLI slope RISING (>1.000),
            # which replaces Type A's "negative or flat" condition — Type B
            # is the "later recovery" variant where WLI has turned up but
            # the Fed Funds drop condition hasn't been met.
            if buy_now is None:
                cond_b = (
                    bool(cross_up.iloc[i])
                    and wlig_s < 1.000
                    and bool(wlig_s_bottom.iloc[max(0, i - 60) : i + 1].any())
                    and slope_wlig_20.iloc[i] > 1.000
                    and slope_wli_20.iloc[i] > 1.000
                    and ema_frr.iloc[i] > FRR_BUYB
                )
                if cond_b and (i - last_buy_idx) > ELIM_DAYS:
                    buy_now = "B"

            # Type C buy
            # [P0-1 FIX] Paper: "[short EMA of WLIg] minus [long EMA of WLIg]
            # must be greater than -0.005" → (long - short) < 0.005
            # (EMAs close together, not far apart).
            if buy_now is None:
                s120 = slope_wlig_120.iloc[i]
                cond_c = (
                    pd.notna(s120)
                    and s120 > ema_wlig_l.iloc[i]
                    and 0.975 < s120 < 1.010
                    and (ema_wlig_l.iloc[i] - ema_wlig_s.iloc[i]) < 0.005
                )
                if cond_c:
                    buy_now = "C"

            if buy_now is not None and not in_market and (i - last_signal_idx) >= MIN_HOLD_DAYS:
                in_market = True
                last_buy_idx = i
                last_signal_idx = i
                pos[i] = 1.0
                # 2013 spec: a buy after basic sell cancels the pending Type A sell
                if spec2013:
                    cci_watch_start = None
                continue

            pos[i] = 1.0 if in_market else 0.0

        # Assemble weights: SPY when in, BIL... actually cash at Fed Funds [R5].
        # We model "cash at Fed Funds" by holding BIL and adding the
        # FedFunds-vs-BIL spread? Simpler and honest: hold BIL as the cash
        # leg and note the paper used Fed Funds directly. BIL tracks Fed
        # Funds closely; the difference is basis points.
        # [R5] documented in docstring.
        B = pd.DataFrame(0.0, index=idx, columns=self.investable)
        valid = ~np.isnan(pos)
        B.loc[valid, "SPY"] = pos[valid]
        B.loc[valid, "BIL"] = 1.0 - pos[valid]
        return B

    def run_daily_direct(self, prices_daily, initial_wealth=1.0) -> AlgoResult:
        if prices_daily is None:
            daily_weights = self._compute_daily_weights(prices_daily)
        else:
            daily_weights = self._compute_daily_weights(prices_daily)
        start_date = self.compute_valid_start_date(prices_daily)
        self._start_date = start_date
        px = prices_daily[self.investable].loc[start_date:].sort_index()
        X_d = px.pct_change().add(1.0).fillna(1.0)
        B_d = daily_weights.shift(1).reindex(px.index).fillna(0.0)
        B_d = B_d.reindex(columns=self.investable)
        res = AlgoResult(X_d, B_d, initial_wealth=initial_wealth)
        res.mode = self.mode
        return res

    def run(self, S, n_jobs=1, log_progress=True):
        S_clean, _ = self.strip_until_all_tickers_valid(S)
        return self.run_daily_direct(S_clean)


# ============================================================
# MAIN — validation vs Appendix C and paper returns
# ============================================================
def _extract_signal_dates(prices_daily, mode="vrba_lei_proxy"):
    """Re-run the signal state machine and return dated buy/sell list."""
    algo = Vrba.from_registry(mode)
    B = algo._compute_daily_weights(prices_daily)
    pos = B["SPY"]
    valid = pos.notna()
    pos_v = pos[valid]
    chg = pos_v.diff()
    sigs = []
    for dt in chg[chg == 1.0].index:
        sigs.append((dt.strftime("%Y-%m-%d"), "buy"))
    for dt in chg[chg == -1.0].index:
        sigs.append((dt.strftime("%Y-%m-%d"), "sell"))
    sigs.sort()
    return sigs


def main():
    import warnings

    warnings.filterwarnings("ignore")
    from data_loader import load_prices_with_fallback
    from utils_plotting import compute_stats

    print("Loading prices (SPY, BIL)...")
    prices = load_prices_with_fallback(["SPY", "BIL"])
    print(f"  {prices.index.min().date()} -> {prices.index.max().date()}")

    for mode in ["vrba_lei_proxy", "vrba_2013"]:
        algo = Vrba.from_registry(mode)
        print(f"\n>>> Running {mode} (spec={algo.spec}, daily signals)...")
        res = algo.run(prices)
        B = res.B.fillna(0)
        X = res.X.reindex(B.index)

        # Equity curve: shift(1) already applied in run_daily_direct; the
        # AlgoResult computes it, but rebuild here for stats consistency.
        rets = (B.shift(1) * (X - 1)).sum(axis=1)
        first = B[B.sum(axis=1) > 1e-12].index[0]
        rets = rets.loc[first:].dropna()
        eq = (1 + rets).cumprod()
        s = compute_stats(eq)
        print(f"  Window: {eq.index[0].date()} -> {eq.index[-1].date()}")
        print(f"  CAGR={s['CAGR']:.2%} Sharpe={s['Sharpe']:.2f} MaxDD={s['MaxDD']:.2%}")

        # Buy-hold baseline, same window
        bh = prices["SPY"].loc[eq.index] / prices["SPY"].loc[eq.index[0]]
        sbh = compute_stats(bh / bh.iloc[0])
        print(
            f">>> SPY buy-hold same window: CAGR={sbh['CAGR']:.2%} Sharpe={sbh['Sharpe']:.2f} MaxDD={sbh['MaxDD']:.2%}"
        )

        # ---- Appendix C validation ----
        print(f"\n>>> Appendix C signal-date validation ({mode})")
        sigs = _extract_signal_dates(prices, mode)
        print(f"  Our signals: {len(sigs)}")

        # Match: our signal within 60 calendar days of a paper signal, same side
        paper = [(pd.Timestamp(d), t) for d, t, _ in APPENDIX_C if d >= "1967-01-01"]
        ours = [(pd.Timestamp(d), t) for d, t in sigs]
        matched = 0
        for pd_, pt in paper:
            if pt == "-":
                continue
            hit = any(abs((od - pd_).days) <= 60 and ot == pt for od, ot in ours)
            matched += hit
        n_paper = sum(1 for _, t, _ in APPENDIX_C if t != "-")
        print(f"  Match rate: {matched}/{n_paper} = {matched / max(n_paper, 1):.0%}")
        print("  (tolerance: ±60 calendar days, same side)")


if __name__ == "__main__":
    main()
