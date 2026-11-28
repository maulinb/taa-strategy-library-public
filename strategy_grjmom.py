#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Paper: Fan, Minyou, Fearghal Kearney, Youwei Li & Jiadong Liu,
    "Momentum and the Cross-Section of Stock Volatility", Journal of
    Economic Dynamics and Control 144 (2022) 104524.
    DOI: 10.1016/j.jedc.2022.104524. SSRN working paper (2020):
    Queen's Business School Working Paper 2020/01. Open-access
    publisher PDF read in full 2026-11-07:
    https://pureadmin.qub.ac.uk/ws/files/380981888/Momentum_and_the_cross_section_of_stock_volatility.pdf
    Replication status: VERIFIED from the full text (not from a summary).
  - What the paper does (Sections 2-4):
    (a) Universe: ALL stocks traded on the London Stock Exchange
        (Datastream), 8,195 stocks, 1,231-2,205 available at a time,
        Jan 1965-Jul 2018. Daily total-return-index prices -> daily
        returns -> monthly returns; excess returns vs UK 1-month
        T-bill. (The paper also reports a US-market appendix with
        consistent results; the headline numbers below are the UK ones.)
    (b) Formation: 12 months, SKIPPING the most recent month (12-1).
        Screen: firms continuously traded over the formation period and
        tradeable in the following month. Deciles for UK stocks
        (quartiles for the small global samples). Equal-weighted legs,
        monthly rebalance, 1-month holding.
    (c) Realised volatility (footnote 16): sigma_k,t = sqrt(252 * sum
        of squared daily returns) over the formation window (11 months
        for UK stocks, most recent month skipped). Any constant
        annualisation factor is ranking-irrelevant within a month for
        fixed N, so we use sqrt(sum of squared daily returns).
    (d) Ranking (Eq. 7): score_k = R_k,t-12,t-1 / (sigma_k,t)^N.
        N = 0 is XSMOM (plain return ranking); N = 1 is SRMOM (Sharpe
        ratio); N = 2 is RVMOM (return-to-variance). GRJMOM is the
        generalised family; the headline strategy picks N per month by
        expanding-window cross-validation (Sec. 4.3): starting in month
        60, the N in [0, 4] (step 0.1) that gave the highest Sharpe
        ratio over the expanding window through month t-1 is used to
        rank for month t. Fixed-N grid search (Sec. 4.2.1) finds the
        full-sample Sharpe-optimal N = 2.8 (UK), 2.3 (commodity),
        2.6 (equity index), 2.3 (fixed income).
    (e) Portfolio: zero net-investment, $1 long winners / $1 short
        losers (total active position $2); NO leverage, NO time-varying
        position size (unlike Barroso & Santa-Clara CVS).
  - Published numbers (Table 6, Panel A, UK stocks, Jan 1965-Jul 2018;
    annualised mean / SD / Sharpe / MaxDD of the WML portfolio):
      GRJMOM (time-varying N): 22.4% / 19% / 1.18 / 0.47
      XSMOM  (N = 0):          17.9% / 27% / 0.67 / 0.90
      SRMOM  (N = 1):          17.7% / 19% / 0.92 / 0.71
    Winner/loser split: GRJMOM winner 25.5%, loser +2.9% (vs XSMOM
    loser +7.9% -- the improvement comes mostly from the short leg).
  - Crash evidence (Sec. 5, Table 8): worst XSMOM month Apr 2009
    -75.9%; GRJMOM -17.9% that month (+58pp). Six months to Jun 2009:
    XSMOM -86.6%, SRMOM -20.5%, GRJMOM -11.1%. $1 in 1971 -> Jul 2018:
    GRJMOM >$10,000 vs XSMOM $557, SRMOM $1,877.
  - What we implemented (per selection month-end t; labeled A1-A8):
    A1 US ANALOG (LABELED VARIANT, not a replication): S&P 500 PIT
       constituents (data/sp500_ohlcv.parquet daily closes,
       2015-01-02 ->; PIT via data/membership/sp500.csv) instead of
       all LSE stocks 1965-2018. The UK numbers are DIRECTIONAL
       validation only. Same pattern as the idiomom Blitz validation.
    A2 Formation return R_k: simple cumulative return over the 11
       months of daily data ending one month before t (12-1), from
       daily simple returns (paper aggregates daily -> monthly, then
       compounds; identical up to rounding). Raw, not excess, returns
       (the risk-free rate is common across stocks within a month, so
       the excess-vs-raw ranking difference is second-order).
    A3 Realised vol: sqrt(sum of squared daily SIMPLE returns) over
       the same 11-month window. (Paper: sum of squared daily returns,
       annualised; the annualisation constant cannot change any
       within-month ranking for fixed N.)
    A4 Eligibility: >=70% valid daily returns and >=40% non-zero
       daily returns in the formation window (borrowed from the repo's
       pure-momentum / baltussen builds; the paper's screen is
       "continuously traded over the formation period").
    A5 Legs: top decile long / bottom decile short, equal-weighted,
       monthly rebalance, 1-month holding (paper Sec. 2.2).
    A6 Modes (root promotion 2026-11-11, three modes): grjmom =
       paper headline (time-varying N, expanding window, 60-month
       initial window, N grid 0-4 step 0.1, max Sharpe of EXCESS WML
       returns vs French RF -- the paper says "highest Sharpe ratio"
       without stating excess; excess is the standard Sharpe);
       grjmom_n28 = fixed N = 2.8 (paper's UK full-sample
       Sharpe-optimal N -- a paper value, NOT tuned on our data);
       grjmom_n2 = fixed N = 2 (RVMOM). The paper's SRMOM (N = 1)
       and XSMOM (N = 0) are NOT promoted modes; they are computed
       inside run_validation() only, straight from the per-N WML
       matrix, as the like-for-like benchmarks.
    A7 Price-only panel (no dividends) -- same limitation as the
       repo's other PIT builds; ~1.5-2pp/yr level drag on long legs,
       spread roughly intact.
    A8 Gross of transaction costs; the paper's numbers are also
       gross. Month-ends are true calendar month-ends only (the
       partial final month in the daily panel is dropped).
  - Deviations from the paper (all labeled): D1 universe (A1: S&P 500
    large caps 2016+ instead of all LSE stocks 1965-2018 -- no 2009
    crash in-window; the 2009 crash test is impossible here, COVID
    Mar-Apr 2020 + Nov 2020 rotation are the live-fire substitutes).
    D2 eligibility cut (A4) is the repo convention, not the paper's
    "continuously traded" screen. D3 N-selection Sharpe uses excess
    returns (A6); the paper is silent on excess vs raw.
    FIX (2026-11-19, french_ff5 audit — Sadek D6 pattern): pre-fix,
    _monthly_rf() reindexed the month-start French RF onto calendar
    month-end holding months and matched NOTHING (all-NaN -> fillna(0)),
    so the N-selection Sharpe and the validation Sharpes were computed
    on GROSS returns, not the excess returns A6 states. Fixed by shifting
    RF to month-end (rf.index += MonthEnd(0)) before reindexing.
    Headline grjmom 6.55%/0.51/-19.79% -> 6.10%/0.26/-19.72% (12 of 69
    months pick a different N); fixed-N returns unchanged, their Sharpes
    now excess-based (n28 0.31 -> 0.16, n2 0.33 -> 0.21, srmom 0.16 -> 0.05,
    xsmom 0.08 -> -0.01). Validation verdict 5/5 -> 4/5 (the common-window
    Sharpe gap is now +0.03, below the +0.05 check threshold).

ALGORITHM INTUITION:
  Plain momentum (XSMOM) ranks by past return, and past return is
  mechanically correlated with past volatility: the stocks with the
  biggest 12-month gains and losses are usually the most volatile
  ones. In the UK sample the number of top-volatility-decile stocks
  selected into the momentum portfolio is 8.3x the number of
  bottom-decile stocks. That clustering is the source of momentum's
  excess volatility and its crashes: high-vol stocks have WEAK
  momentum (the paper's decile regressions find no significant
  momentum effect in the three highest-vol deciles), and the losers
  are the worst offenders -- high-vol past losers are the stocks that
  snap back hardest when the market rebounds from a panic, which is
  exactly Daniel & Moskowitz's crash mechanism. Dividing the
  formation return by realised volatility^N demotes those stocks at
  the RANKING stage, before the portfolio is built: a stock needs a
  genuinely large return per unit of realised vol to be picked. N
  tunes the aggression -- N = 0 ignores vol, N = 1 is the Sharpe
  ratio, N = 2 punishes vol quadratically -- and the expanding-window
  choice of N lets the market decide how much vol-penalty the current
  regime needs. The bet: momentum's premium lives in low- and
  medium-vol stocks; the high-vol tail contributes crash risk, not
  return.

WHEN IT WORKS:
  Post-panic rebounds and volatility-clustered regimes: after a bear
  market, past losers are dominated by high-vol rebounders; GRJMOM
  excludes them from the short leg, which is where XSMOM bleeds
  (Apr 2009: XSMOM -75.9% in one month vs GRJMOM -17.9%). Trending
  markets with moderate cross-sectional vol dispersion: the vol
  penalty costs little (winners are not extreme-vol names) and the
  Sharpe gain is nearly free. In our window: the Mar-Apr 2020
  COVID crash/rebound and the Nov 2020 rotation are the tests.

WHEN IT DOESN'T:
  Regimes where the momentum premium itself lives in high-vol names:
  on recent US large caps, volatile winners (e.g. high-beta tech)
  carried much of the return, so a vol penalty can demote the very
  stocks that pay -- the N = 2 / N = 2.8 legs can underperform plain
  XSMOM on return even while cutting vol. Slow-grinding anti-momentum
  regimes with LOW volatility: the vol penalty sees nothing to
  punish and GRJMOM behaves like XSMOM, eating the full grind.
  Small universes: with ~500 names a decile is ~50 stocks (fine),
  but the time-varying-N mode needs 60 months of WML history before
  its first trade, so on a 2016+ panel it only starts ~2021 and its
  window is short -- a single regime can dominate its record.

PAPER-UNIQUE ITEMS:
  - The ranking itself is the risk management: unlike Barroso &
    Santa-Clara (2015) / Daniel & Moskowitz (2016), which scale the
    WML portfolio AFTER it is built, GRJMOM changes WHICH stocks are
    picked. No leverage, no time-varying position size; $1/$1 always.
  - One tuning parameter N nests the whole family: N = 0 XSMOM,
    N = 1 SRMOM, N = 2 RVMOM, N = 2.8 the UK Sharpe optimum. The
    paper's Fig. 3 shows return and Sharpe rising in N to a hump
    then falling -- an interior optimum, not "more vol penalty is
    always better".
  - Time-varying N by expanding-window Sharpe cross-validation
    (60-month initial window, grid 0-4 step 0.1) -- the headline
    22.4%/1.18 numbers are THIS strategy, not a fixed N. Any
    validation that only builds fixed N = 2 has not built the paper's
    headline strategy.
  - The diagnosis that the short leg is the crash vector: GRJMOM's
    edge over XSMOM comes mostly from the losers (UK loser return
    +7.9% XSMOM -> +2.9% GRJMOM), because high-vol losers are the
    false losers that rebound.
  - What we deliberately did NOT build: the commodity / equity-index /
    fixed-income samples (no PIT panel for them here), the CVS
    comparison (Table 9), and the factor regressions (Tables 7, 10).

DRAWDOWN ANATOMY (all OBSERVED; 2026-11-07 run, S&P 500 PIT,
re-verified 2026-11-11 on the root build with identical numbers):
  - Episode: Nov 2020 vaccine rotation (XSMOM's worst month).
    XSMOM -22.19% in one month; SRMOM -20.71%; fixed-N GRJMOM
    halves it -- N = 2 -11.78%, N = 2.8 -9.11%. Mechanism (paper's):
    the short leg's high-vol rebounders are demoted out of the loser
    decile by the vol penalty. The headline grjmom mode has NO
    reading here -- its window starts Feb 2021 (60-month N-selection
    warmup) -- so this crash-mitigation evidence comes from the
    fixed-N modes, not the headline mode. Same pattern Apr 2020
    (COVID rebound): XSMOM -15.22% vs N = 2 -7.91%, N = 2.8 -6.74%.
  - Episode: 2020-2022 momentum grind (XSMOM MaxDD -48.43%, peak
    Mar 2020 -> trough Jan 2022). NOT a single crash: Mar 2020 itself
    PAID (+17.94% XSMOM -- winners held up in the selloff); the
    damage is the rebound grind (Apr 2020 -15.22%, Nov 2020 -22.19%,
    Feb 2021 -11.83%). Vol penalty compresses the whole episode:
    N = 2 MaxDD -28.82%, N = 2.8 -20.30% (same trough Feb 2022).
    Lesson: the paper's crash story replicates as a grind story on
    this panel -- the vol penalty works, but through many months, not
    one crash month.
  - Episode: Jul 2026 (XSMOM's worst month inside the grjmom window).
    XSMOM -20.11%; headline grjmom -13.35%; N = 2.8 -5.53% (best).
    Headline grjmom MaxDD -19.72% is a fresh episode (peak Jun 2026
    -> trough Aug 2026), not the 2020-2022 grind -- its short window
    (69 months) means one recent drawdown dominates its record.
  - Counter-example (observed, honest): Jan 2022, the vol penalty
    HURT -- grjmom -8.90% vs XSMOM -5.64% (N = 2.8 -9.23%, worst of
    the family). High-vol names were the winners that month; the
    penalty demoted the payers. The vol penalty is not a free lunch.
  - Selected-N path (headline mode): mean 2.86, mode 3.0 (47 of 69
    months), 8 months at the grid cap 4.0, last value 1.6 -- the
    expanding-window selector wants MORE vol penalty than the paper's
    UK full-sample optimum (2.8), consistent with the paper's finding
    that optimal N rises over time; the late drop to 1.6 (2026) is
    the selector reacting to the recent regime, not a fixed parameter.

WHERE TO FIND RESULTS:
  - Root file: strategy_grjmom.py (this file; promoted from
    research/sandbox/sandbox_strategy_grjmom.py, 2026-11-11).
    Spec: docs/specs/strategy_grjmom.md.
  - Data: data/sp500_ohlcv.parquet (daily Close, 2015-01-02 ->) +
    data/membership/sp500.csv (PIT) + data/french_ff5_monthly.parquet
    (RF for Sharpe), all via data/ensure_cache.py (linked, fail-loud).
  - Paper: Fan, Kearney, Li & Liu (2022), JEDC 144, 104524,
    DOI 10.1016/j.jedc.2022.104524 (open-access publisher PDF, read
    in full 2026-11-07; NOT archived in docs/literature/ by this
    build -- the build scope was the sandbox file only).
  - Published (UK stocks, Jan 1965-Jul 2018, Table 6 Panel A):
    GRJMOM 22.4% / vol 19% / Sharpe 1.18 / MaxDD -47%;
    XSMOM 17.9% / vol 27% / Sharpe 0.67 / MaxDD -90%;
    SRMOM 17.7% / vol 19% / Sharpe 0.92 / MaxDD -71%.
  - Our numbers (run_validation(), 2026-11-07 sandbox run,
    RE-VERIFIED 2026-11-11 on the root build with identical
    numbers; RE-VERIFIED 2026-11-19 post RF-alignment fix —
    figures below are POST-FIX, pre-fix figures in the FIX note
    in SOURCE; 12-1 decile WML, S&P 500 PIT, price-only, gross):
      Full windows (fixed-N modes 129 months, 2016-02 -> 2026-10;
      headline grjmom 69 months, 2021-02 -> 2026-10):
        grjmom      +6.10% vol 14.73% Sharpe +0.26 MaxDD -19.72%
        grjmom_n28  +3.55% vol 15.09% Sharpe +0.16 MaxDD -20.30%
        grjmom_n2   +4.39% vol 17.58% Sharpe +0.21 MaxDD -28.82%
        srmom       +1.10% vol 21.14% Sharpe +0.05 MaxDD -45.78%
        xsmom       -0.72% vol 23.11% Sharpe -0.01 MaxDD -48.43%
      Like-for-like on the grjmom window (2021-02 -> 2026-10, 69m):
        grjmom      +6.10% vol 14.73% Sharpe +0.26 MaxDD -19.72%
        grjmom_n28  +7.49% vol 13.13% Sharpe +0.37 MaxDD -12.32%
        grjmom_n2   +9.56% vol 16.27% Sharpe +0.45 MaxDD -18.84%
        srmom       +7.01% vol 19.97% Sharpe +0.28 MaxDD -21.90%
        xsmom       +5.91% vol 23.22% Sharpe +0.23 MaxDD -25.02%
      Gaps vs XSMOM (common window): vol ratio 0.63 (paper 0.70),
      MaxDD ratio 0.79 (paper 0.52), Sharpe gap +0.03 (paper +0.51),
      return gap +0.20pp (paper +4.5pp). Fixed-N Sharpe ordering on
      the common window: XSMOM 0.23 < SRMOM 0.28 < N = 2 0.45, with
      N = 2.8 at 0.37 -- the paper's hump shape in N replicates
      (peak near N = 2-2.8, not at the grid cap).
      Crash months: GRJMOM beats XSMOM in 5/5 overlapping worst
      months (the other 5 of XSMOM's 10 worst predate the grjmom
      window; fixed-N modes halve Nov 2020 and Apr 2020 -- see
      DRAWDOWN ANATOMY).
  - KNOWN DISCREPANCY (do not hide, do not excuse): the headline
    LEVELS do not replicate -- ours +6.10% / Sharpe 0.26 /
    MaxDD -19.72% vs published 22.4% / 1.18 / -47%. This is a
    genuine ours-vs-published shortfall, NOT a bug: the paper's
    sample is all LSE stocks 1965-2018 (a far stronger momentum
    sample -- our own XSMOM is -0.72% over the full window), while
    ours is S&P 500 large caps 2016-2026, and the headline mode's
    69-month window misses the two biggest crash months. The
    STRUCTURE replicates (4/5 validation checks: the Sharpe-gap check
    now fails its +0.05 threshold at +0.03 post RF fix; the other four
    still pass), the magnitude does not.
    VERDICT (2026-11-07, re-verified 2026-11-11; re-verified 2026-11-19
    post RF-alignment fix): STRUCTURAL PASS
    (4/5 checks). Grade: PARTIALLY WORKS -- the risk-adjusted-rank
    mechanism is real and directionally as published, but the
    headline return/Sharpe levels are a UK-sample phenomenon, not
    a US-large-cap one. NOT promotion-ready on levels; the mechanism
    is validated, the magnitude is not.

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
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = HERE
sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: F401  (imported for style parity)
from data.ensure_cache import ensure_cache  # noqa: E402
from data.investable_universe import members_on  # noqa: E402
from result import AlgoResult  # noqa: F401

ensure_cache("sp500_ohlcv.parquet")
ensure_cache("french_ff5_monthly.parquet")

DATA_DIR = os.path.join(REPO_ROOT, "data")

# Explicit data sources (declare-then-use): the strategy self-loads the
# S&P 500 panel + PIT membership from the repo data dir and the French
# monthly factors for the risk-free rate (N-selection Sharpe only).
DATA_SOURCES = {
    "yahoo": [],
    "fmp": [],
    "fred": [],
    "parquet": ["sp500_ohlcv.parquet", "french_ff5_monthly.parquet"],
    "csv": ["membership/sp500.csv"],
}

# --------------------------------------------------------------------------
# Labeled parameters (see SOURCE A1-A8)
# --------------------------------------------------------------------------
FORM_MONTHS = 11  # 12-1 formation: 11 months of daily data (A2)
SKIP_MONTHS = 1  # skip the most recent month (paper Sec. 2.2)
DECILE_FRAC = 0.10  # top/bottom decile long/short (paper Sec. 2.2)
MIN_AVAIL = 0.70  # >=70% valid daily returns in formation (A4)
MIN_NONZERO = 0.40  # >=40% non-zero daily returns (A4)
MIN_LEG = 10  # min names per leg, else skip the month
N_GRID = np.round(np.arange(0.0, 4.0 + 1e-9, 0.1), 1)  # paper Sec. 4.2.1
N_INIT_WINDOW = 60  # months of WML history before first N pick (Sec. 4.3)
N_UK_OPT = 2.8  # paper's UK full-sample Sharpe-optimal N (Sec. 4.2.1)
RNG_SEED = 20261107  # (no randomness used; kept for convention)


# ============================================================
# GRJMOM MODE REGISTRY
# ============================================================
# Ticker roles are per-algorithm (universe is PIT-managed):
#   universe -> S&P 500 PIT constituents; legs are cross-sectional
#   winner-minus-loser sorts; cash -> French RF (Sharpe only).
GRJMOM_MODE_REGISTRY = {
    "grjmom": {
        "label": "Paper spec GRJMOM: 12-1 ranking by R / realised-vol^N "
        "with N chosen per month by expanding-window Sharpe "
        "cross-validation (60-month initial window, N in [0, 4] step "
        "0.1); top/bottom decile, equal-weighted, monthly rebalance",
        "n_fixed": None,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
        "citation": (
            "Fan, Kearney, Li & Liu (2022), JEDC 144, 104524, Sec. 4.3; "
            "UK stocks: 22.4% ann., vol 19%, Sharpe 1.18, MaxDD -47% "
            "(Table 6 Panel A). US S&P 500 PIT analog -- LABELED VARIANT."
        ),
    },
    "grjmom_n28": {
        "label": "Fixed N = 2.8: the paper's UK full-sample Sharpe-optimal "
        "N (Sec. 4.2.1); same 12-1 decile construction",
        "n_fixed": 2.8,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
        "citation": "Fan et al. (2022) Sec. 4.2.1, Fig. 3: UK optimal N = 2.8.",
    },
    "grjmom_n2": {
        "label": "Fixed N = 2 (RVMOM): return-to-variance ranking; same 12-1 decile construction",
        "n_fixed": 2.0,
        "tickers": {"universe": "SP500_PIT", "cash": "RF"},
        "citation": "Fan et al. (2022) Eq. 5 (RVMOM).",
    },
}

MODE_REGISTRY = GRJMOM_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"Grjmom": ["grjmom", "grjmom_n28", "grjmom_n2"]}


@dataclass
class GrjmomResults:
    B: pd.DataFrame  # runner weights (synthetic single column; see _pack)
    X: pd.DataFrame  # price relatives (1 + monthly WML return)
    equity: pd.Series  # holding-month-end equity curve (no warmup zero-fill)
    mode: str = ""


class Grjmom(Algo):
    """Fan et al. (2022) GRJMOM on the S&P 500 PIT (US analog)."""

    # PIT stock-picker: manages its own point-in-time S&P 500 universe;
    # self-loads all data, ignores runner panel.
    PIT_MANAGED_UNIVERSE = True

    def __init__(self, n_fixed=None, mode="grjmom", **kwargs):
        super().__init__(min_history_days=365, **kwargs)
        self.n_fixed = n_fixed
        self.mode = mode
        cfg = GRJMOM_MODE_REGISTRY[mode]
        self.tickers = dict(cfg["tickers"])  # per-mode tickers; Algo reads config

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Grjmom":
        key = mode if mode in GRJMOM_MODE_REGISTRY else mode.lower()
        if key not in GRJMOM_MODE_REGISTRY:
            raise ValueError(f"Unknown grjmom mode: {mode}")
        cfg = GRJMOM_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Grjmom(n_fixed=cfg["n_fixed"], mode=key, **kwargs)

    # ----------------------------------------------------------
    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        panels = _get_panels()  # cached: per-N monthly WML returns + legs
        monthly = _build_modes(panels)
        # No zero-filling through the warmup: the time-varying-N mode only
        # starts after its 60-month N-selection window, so drop leading
        # NaNs and start the equity curve at the first traded month.
        port = monthly[self.mode].dropna()
        equity = (1.0 + port).cumprod()
        equity.name = self.mode
        return self._pack(port, equity, panels, monthly)

    # ----------------------------------------------------------
    def _pack(self, port: pd.Series, equity: pd.Series, panels, monthly) -> AlgoResult:
        """RUNNER ENCODING (asymstickynco / trinitypub / etfrot precedent):
        the runner recomputes returns from B/X with no cost term, so run()
        returns a synthetic single-column B/X (B = 1.0 on the mode column,
        X = 1 + net monthly return). A leading flat row at the last
        pre-trading month-end makes AlgoResult's B.shift(1) reproduce the
        standalone equity exactly (first-row return is 0: no position held
        yet). The real per-name decision-date-aligned weights are in
        res.decision_weights. 0 bps costs, so gross = net.
        """
        col = self.mode.upper()
        first_dec = port.index[0] - pd.offsets.MonthEnd(1)
        x_idx = pd.Index([first_dec]).append(port.index)
        x_vals = np.r_[1.0, (1.0 + port).to_numpy(dtype=float)]
        X_r = pd.DataFrame({col: x_vals}, index=x_idx)
        B_r = pd.DataFrame(1.0, index=x_idx, columns=[col])
        res = AlgoResult(X_r, B_r, initial_wealth=1.0)
        res.decision_weights = _decision_weights(panels, monthly, self.mode)
        res.port_ret = port
        res.n_selected = monthly["n_grjmom"] if self.mode == "grjmom" else None
        res.equity_curve = equity
        self._last_result = res
        return res

    # ----------------------------------------------------------
    def run_validation(self) -> dict:
        """Validate the paper's claims on our universe/window.

        Paper (UK, Table 6): GRJMOM 22.4%/19%/1.18/-47% vs XSMOM
        17.9%/27%/0.67/-90% vs SRMOM 17.7%/19%/0.92/-71%.
        Checks (like-for-like, same panel):
        (1) Sharpe(grjmom) > Sharpe(xsmom) -- paper gap +0.51
        (2) vol(grjmom) < vol(xsmom) -- paper 19% vs 27%
        (3) MaxDD(grjmom) shallower than MaxDD(xsmom) -- paper -47% vs -90%
        (4) return(grjmom) > return(xsmom) -- paper 22.4% vs 17.9%
        (5) fixed-N Sharpe ordering rises with N toward the optimum
            (paper Fig. 3: hump-shaped, optimum N = 2.8 UK)
        Return level vs the paper is REPORTED, not required -- D1 sample
        mismatch (S&P 500 large caps 2016+ vs all LSE stocks 1965-2018).
        XSMOM (N = 0) and SRMOM (N = 1) are validation benchmarks only
        (not promoted modes); they are read straight from the per-N WML
        matrix.
        """
        panels = _get_panels()
        monthly = _build_modes(panels)
        rf = _monthly_rf(monthly.index)
        wml = panels["wml"]
        series = {m: monthly[m] for m in GRJMOM_MODE_REGISTRY}
        series["xsmom"] = wml[0.0]
        series["srmom"] = wml[1.0]

        def stats(r: pd.Series, label: str) -> dict:
            r = r.dropna()
            n = len(r)
            ann_ret = float((1.0 + r).prod() ** (12.0 / max(n, 1)) - 1.0)
            ann_vol = float(r.std() * np.sqrt(12.0)) if n > 1 else 0.0
            ex = r - rf.reindex(r.index).fillna(0.0) if rf is not None else r
            sharpe = float(ex.mean() / ex.std() * np.sqrt(12.0)) if n > 1 and ex.std() > 0 else 0.0
            eq = (1.0 + r).cumprod()
            maxdd = float((eq / eq.cummax() - 1.0).min())
            worst = float(r.min()) if n else float("nan")
            worst_m = r.idxmin() if n else None
            return {
                "label": label,
                "n_months": n,
                "window": f"{r.index.min().date()} -> {r.index.max().date()}" if n else "",
                "ann_ret": ann_ret,
                "ann_vol": ann_vol,
                "sharpe": sharpe,
                "maxdd": maxdd,
                "worst_month": worst,
                "worst_month_date": worst_m,
            }

        order = ["grjmom", "grjmom_n28", "grjmom_n2", "srmom", "xsmom"]
        out = {}
        for m in order:
            out[m] = stats(series[m], m)

        # Like-for-like: all modes on the grjmom (time-varying N) window.
        gr = monthly["grjmom"].dropna()
        common_idx = gr.index
        out["common_window"] = {}
        for m in order:
            out["common_window"][m] = stats(series[m].reindex(common_idx), m)

        gr_full, xs_full = out["grjmom"], out["xsmom"]
        gr_c, xs_c = out["common_window"]["grjmom"], out["common_window"]["xsmom"]
        out["vol_ratio"] = gr_full["ann_vol"] / max(xs_full["ann_vol"], 1e-12)
        out["maxdd_ratio"] = gr_full["maxdd"] / xs_full["maxdd"] if xs_full["maxdd"] < 0 else float("nan")
        out["sharpe_gap"] = gr_full["sharpe"] - xs_full["sharpe"]
        out["ret_gap"] = gr_full["ann_ret"] - xs_full["ann_ret"]
        out["common_vol_ratio"] = gr_c["ann_vol"] / max(xs_c["ann_vol"], 1e-12)
        out["common_maxdd_ratio"] = gr_c["maxdd"] / xs_c["maxdd"] if xs_c["maxdd"] < 0 else float("nan")
        out["common_sharpe_gap"] = gr_c["sharpe"] - xs_c["sharpe"]
        out["common_ret_gap"] = gr_c["ann_ret"] - xs_c["ann_ret"]
        out["n_selected_mean"] = float(monthly["n_grjmom"].dropna().mean())
        out["n_selected_last"] = float(monthly["n_grjmom"].dropna().iloc[-1])

        # Paper Table 8 analog: the 10 worst XSMOM months, GRJMOM vs XSMOM.
        worst10 = series["xsmom"].nsmallest(10)
        out["worst10_xsmom"] = pd.DataFrame({"xsmom": worst10, "grjmom": monthly["grjmom"].reindex(worst10.index)})

        print(
            "=== Fan/Kearney/Li/Liu (2022) GRJMOM validation ===\n"
            "paper (UK stocks 1965-2018, Table 6): GRJMOM 22.4% / vol 19% / "
            "Sharpe 1.18 / MaxDD -47% vs XSMOM 17.9% / 27% / 0.67 / -90% "
            "vs SRMOM 17.7% / 19% / 0.92 / -71%\n"
            "ours: 12-1 decile WML, S&P 500 PIT, price-only -- US ANALOG, "
            "UK numbers directional only"
        )
        for m in order:
            s = out[m]
            print(
                f"{m:<12} ret={s['ann_ret']:+.2%} vol={s['ann_vol']:.2%} "
                f"sharpe={s['sharpe']:+.2f} maxdd={s['maxdd']:.2%} "
                f"worst={s['worst_month']:+.2%} "
                f"({s['worst_month_date'].date() if s['worst_month_date'] is not None else '?'}) "
                f"(n={s['n_months']}, {s['window']})"
            )
        print(f"--- like-for-like on the grjmom window ({common_idx.min().date()} -> {common_idx.max().date()}) ---")
        for m in order:
            s = out["common_window"][m]
            print(
                f"{m:<12} ret={s['ann_ret']:+.2%} vol={s['ann_vol']:.2%} "
                f"sharpe={s['sharpe']:+.2f} maxdd={s['maxdd']:.2%} (n={s['n_months']})"
            )
        print(
            f"vol ratio grjmom/xsmom: {out['vol_ratio']:.2f} full / {out['common_vol_ratio']:.2f} common (paper: 0.70)"
        )
        print(
            f"MaxDD ratio grjmom/xsmom: {out['maxdd_ratio']:.2f} full / {out['common_maxdd_ratio']:.2f} common "
            f"(paper: 0.52)"
        )
        print(
            f"Sharpe gap grjmom-xsmom: {out['sharpe_gap']:+.2f} full / {out['common_sharpe_gap']:+.2f} common "
            f"(paper: +0.51)"
        )
        print(
            f"Return gap grjmom-xsmom: {out['ret_gap'] * 100:+.2f}pp full / {out['common_ret_gap'] * 100:+.2f}pp common "
            f"(paper: +4.5pp)"
        )
        print(
            f"selected N (time-varying mode): mean {out['n_selected_mean']:.2f}, "
            f"last {out['n_selected_last']:.1f} (paper UK optimum 2.8; grid 0-4)"
        )
        print("--- paper Table 8 analog: 10 worst XSMOM months ---")
        print(out["worst10_xsmom"].to_string(float_format=lambda v: f"{v:+.2%}"))
        both = out["worst10_xsmom"].dropna()
        n_better = int((both["grjmom"] > both["xsmom"]).sum())
        print(
            f"GRJMOM beats XSMOM in {n_better}/{len(both)} worst months where both exist "
            f"(paper: 9/10; {len(out['worst10_xsmom']) - len(both)} of the 10 worst predate the "
            f"grjmom window, which starts after the 60-month N-selection warmup)"
        )

        checks = []
        checks.append("sharpe-better" if out["common_sharpe_gap"] > 0.05 else "sharpe-NOT-better")
        checks.append("vol-lower" if out["common_vol_ratio"] < 0.95 else "vol-NOT-lower")
        checks.append("dd-shallower" if out["common_maxdd_ratio"] < 0.95 else "dd-NOT-shallower")
        checks.append("ret-higher" if out["common_ret_gap"] > 0 else "ret-NOT-higher")
        sh = {m: out["common_window"][m]["sharpe"] for m in order}
        checks.append(
            "n-ordering"
            if sh["xsmom"] <= sh["srmom"] <= sh["grjmom_n2"] or sh["grjmom_n2"] >= sh["srmom"] >= sh["xsmom"]
            else "n-NOT-ordered"
        )
        print("checks:", ", ".join(checks))
        ok = sum(c in ("sharpe-better", "vol-lower", "dd-shallower", "ret-higher", "n-ordering") for c in checks)
        verdict = f"STRUCTURAL {'PASS' if ok >= 4 else 'PARTIAL/MIXED' if ok >= 2 else 'FAIL'} ({ok}/5 checks)"
        print("verdict:", verdict)
        out["verdict"] = verdict
        out["checks"] = checks
        return out


__all__ = ["Grjmom", "GRJMOM_MODE_REGISTRY", "GrjmomResults", "MODE_REGISTRY", "run_validation"]


# ============================================================
# Panel construction -- cached
# ============================================================
# NOTE on the datetime convention: no pd.merge_asof is used; alignment is
# via resample("ME") month-ends and get_indexer(method="ffill") on
# datetime64[ns] indexes (normalized explicitly below).


def _leg_ret(names, ecand, hr):
    """Equal-weighted buy-and-hold leg return over the holding month.

    names: leg member tickers; ecand: eligible tickers aligned with hr;
    hr: holding-month simple returns. Returns (leg_return, {ticker: weight}).
    """
    j = np.array([ecand.index(x) for x in names], dtype=int)
    r = hr[j]
    ok = ~np.isnan(r)
    if not ok.any():
        return np.nan, {}
    w = np.zeros(len(j))
    w[ok] = 1.0 / ok.sum()
    return (float(np.nansum(w * np.where(np.isnan(r), 0.0, r))), dict(zip(names, w, strict=True)))


_PANELS_CACHE = None


def _load_panel() -> pd.DataFrame:
    """S&P 500 daily closes (repo panel, 2015-01-02 -> present, price-only)."""
    df = pd.read_parquet(os.path.join(DATA_DIR, "sp500_ohlcv.parquet"))
    px = df["Close"].sort_index()
    px = px[~px.index.duplicated(keep="first")]
    px = px[px.index.dayofweek < 5]
    px.index = pd.to_datetime(px.index).tz_localize(None)
    px.index = px.index.astype("datetime64[ns]")
    return px


def _get_panels():
    """Compute per-N monthly WML returns once; cached.

    For each selection month-end t: formation = 11 months of daily data
    ending at month-end(t-1) (12-1, most recent month skipped); holding
    month = (t, t+1]. For every N in N_GRID, rank eligible names by
    R / sigma^N and take top/bottom deciles (equal-weighted) -> WML.

    Returns dict with:
      wml: DataFrame indexed by holding month-end, columns = N values
      legs: dict[(holding month-end, N) -> (winners, losers)] name lists
      hold_idx: holding month-end DatetimeIndex (datetime64[ns])
    """
    global _PANELS_CACHE
    if _PANELS_CACHE is not None:
        return _PANELS_CACHE

    prices = _load_panel().replace(0, np.nan)
    idx = prices.index
    cols = prices.columns.tolist()
    col_ix = {c: i for i, c in enumerate(cols)}
    pxv = prices.values
    # Daily simple returns, (T-1, N); row i = P[i+1]/P[i] - 1.
    with np.errstate(divide="ignore", invalid="ignore"):
        sret = pxv[1:] / pxv[:-1] - 1.0

    me = prices.resample("ME").last().index  # datetime64[ns] month-ends
    me = me[me.is_month_end]  # A8: drop the partial final month
    wml_rows, legs = {}, {}
    for t in range(12, len(me) - 1):
        # Formation: 11 months of daily data ending at month-end(t-1)
        # (skip the most recent month); holding month = (t, t+1].
        i_end = idx.get_indexer([me[t - SKIP_MONTHS]], method="ffill")[0]
        i_start = idx.get_indexer([me[t - FORM_MONTHS - SKIP_MONTHS]], method="ffill")[0]
        i_hold_start = idx.get_indexer([me[t]], method="ffill")[0]
        i_hold_end = idx.get_indexer([me[t + 1]], method="ffill")[0]
        if not (0 <= i_start < i_end <= i_hold_start < i_hold_end):
            continue
        members = set(members_on("sp500", me[t]))
        cand = [c for c in cols if c in members]
        if len(cand) < 2 * MIN_LEG:
            continue
        ci = np.array([col_ix[c] for c in cand], dtype=int)

        # Formation daily simple returns over (i_start, i_end] in bar space.
        fr = sret[i_start:i_end, :][:, ci]  # (n_days, n_cand)
        valid = ~np.isnan(fr)
        avail = valid.mean(axis=0)
        with np.errstate(invalid="ignore"):
            nz = np.where(valid, fr != 0.0, False).sum(axis=0) / np.maximum(valid.sum(axis=0), 1)
        eligible = (avail >= MIN_AVAIL) & (nz >= MIN_NONZERO)
        if eligible.sum() < 2 * MIN_LEG:
            continue
        ecand = [cand[j] for j in range(len(cand)) if eligible[j]]
        ci_e = ci[eligible]
        f = fr[:, eligible]
        # Formation return R (simple cumulative) and realised vol sigma
        # (sqrt of sum of squared daily returns) over the same window.
        with np.errstate(invalid="ignore", divide="ignore"):
            cumret = np.nanprod(np.where(np.isnan(f), 1.0, 1.0 + f), axis=0) - 1.0
            sigma = np.sqrt(np.nansum(np.where(np.isnan(f), 0.0, f) ** 2, axis=0))
        sigma = np.where(np.isfinite(sigma) & (sigma > 0), sigma, np.nan)
        ok_score = np.isfinite(cumret) & np.isfinite(sigma)
        if ok_score.sum() < 2 * MIN_LEG:
            continue

        # Holding-month simple returns for eligible names.
        p0 = pxv[i_hold_start, ci_e]
        p1 = pxv[i_hold_end, ci_e]
        with np.errstate(divide="ignore", invalid="ignore"):
            hr = p1 / p0 - 1.0
        hr[~np.isfinite(hr)] = np.nan

        he = me[t + 1]  # holding month-end
        row = {}
        for n_val in N_GRID:
            score = cumret / np.power(sigma, n_val)
            score[~ok_score] = np.nan
            valid_idx = np.where(np.isfinite(score))[0]
            valid_n = len(valid_idx)
            if valid_n < 2 * MIN_LEG:
                row[float(n_val)] = np.nan
                continue
            kk = max(MIN_LEG, int(valid_n * DECILE_FRAC))
            order = valid_idx[np.argsort(score[valid_idx], kind="stable")]
            losers = [ecand[j] for j in order[:kk]]
            winners = [ecand[j] for j in order[valid_n - kk :]]
            rl, wl = _leg_ret(winners, ecand, hr)
            rs, ws = _leg_ret(losers, ecand, hr)
            row[float(n_val)] = rl - rs
            legs[(he, float(n_val))] = (winners, losers, wl, ws)
        wml_rows[he] = row

    hold_idx = pd.DatetimeIndex(sorted(wml_rows))
    hold_idx = hold_idx.astype("datetime64[ns]")
    wml = pd.DataFrame(wml_rows).T.reindex(hold_idx)
    wml.columns = [float(c) for c in wml.columns]
    _PANELS_CACHE = {"wml": wml, "legs": legs, "hold_idx": hold_idx}
    return _PANELS_CACHE


def _build_modes(panels) -> pd.DataFrame:
    """Assemble the promoted modes from the per-N WML matrix.

    Fixed-N modes read their column directly. The headline grjmom mode
    picks N per holding month by expanding-window Sharpe (paper Sec.
    4.3): for holding month h, N_h = argmax over the grid of the
    Sharpe ratio of that N's WML returns over all holding months < h
    (excess over French RF), requiring >= N_INIT_WINDOW months.
    """
    wml = panels["wml"]
    hold_idx = panels["hold_idx"]
    monthly = pd.DataFrame(index=hold_idx)
    for mode, cfg in GRJMOM_MODE_REGISTRY.items():
        if cfg["n_fixed"] is not None:
            monthly[mode] = wml[float(cfg["n_fixed"])]
    monthly = monthly.dropna(subset=["grjmom_n2"])

    rf = _monthly_rf(hold_idx)
    ex = wml.sub(rf.reindex(wml.index).fillna(0.0), axis=0)
    n_sel = pd.Series(np.nan, index=hold_idx, dtype=float)
    grjmom = pd.Series(np.nan, index=hold_idx, dtype=float)
    for j, h in enumerate(hold_idx):
        hist = ex.iloc[:j]  # WML months strictly before holding month h
        if len(hist) < N_INIT_WINDOW:
            continue
        with np.errstate(invalid="ignore", divide="ignore"):
            sharpe = hist.mean() / hist.std() * np.sqrt(12.0)
        sharpe = sharpe.replace([np.inf, -np.inf], np.nan).dropna()
        if len(sharpe) == 0:
            continue
        best_n = float(sharpe.idxmax())  # first max on ties (smallest N)
        n_sel[h] = best_n
        grjmom[h] = wml.loc[h, best_n]
    monthly["grjmom"] = grjmom
    monthly["n_grjmom"] = n_sel
    return monthly


def _weights_for_mode(panels, monthly, mode: str) -> pd.DataFrame:
    """Signed equal-weighted leg weights for one mode (diagnostic).

    Indexed by HOLDING month-end: the row at me[t+1] holds the weights
    decided at selection month-end me[t]. Use _decision_weights for
    the decision-date-aligned version.
    """
    legs = panels["legs"]
    hold_idx = panels["hold_idx"]
    cfg = GRJMOM_MODE_REGISTRY[mode]
    w_rows = {}
    for h in hold_idx:
        if cfg["n_fixed"] is not None:
            n_val = float(cfg["n_fixed"])
        else:
            n_val = monthly["n_grjmom"].get(h, np.nan)
            if not np.isfinite(n_val):
                continue
            n_val = float(n_val)
        key = (h, n_val)
        if key not in legs:
            continue
        winners, losers, wl, ws = legs[key]
        row = {}
        for nm, wv in wl.items():
            row[nm] = wv
        for nm, wv in ws.items():
            row[nm] = -wv
        w_rows[h] = row
    W = pd.DataFrame(w_rows).T
    if len(W):
        W = W.reindex(hold_idx).fillna(0.0)
    return W


def _decision_weights(panels, monthly, mode: str) -> pd.DataFrame:
    """Per-name signed leg weights indexed by DECISION (selection) month-end.

    The holding-month row at me[t+1] is re-indexed to the selection
    month-end me[t] at which those weights were decided. All-zero rows
    (months the mode did not trade, e.g. pre-warmup) are dropped.
    """
    W = _weights_for_mode(panels, monthly, mode)
    if not len(W):
        return W
    Wd = W.copy()
    Wd.index = Wd.index - pd.offsets.MonthEnd(1)
    Wd = Wd.loc[(Wd.abs().sum(axis=1) > 1e-12)]
    return Wd


def _monthly_rf(holding_index: pd.DatetimeIndex) -> pd.Series | None:
    ff5 = pd.read_parquet(os.path.join(DATA_DIR, "french_ff5_monthly.parquet"))
    ff5.index = pd.to_datetime(ff5.index).tz_localize(None)
    ff5.index = ff5.index.astype("datetime64[ns]")
    rf = ff5["RF"] / 100.0
    # FIX (Nov 19, 2026 — french_ff5 audit, Sadek D6 pattern): the French
    # monthly file is dated by MONTH-START, but holding_index is calendar
    # MONTH-END, so the pre-fix rf.reindex(holding_index) matched NOTHING
    # and returned all-NaN: the N-selection Sharpe in _build_modes and the
    # validation Sharpes in run_validation() were computed on GROSS returns
    # (via .fillna(0.0)) instead of excess over RF, despite the docstring
    # (A6) stating excess. Shift RF to month-end before reindexing.
    rf.index = rf.index + pd.offsets.MonthEnd(0)
    return rf.reindex(holding_index).ffill()


def run_validation() -> dict:
    """Module-level convenience: validate all promoted modes + benchmarks."""
    return Grjmom.from_registry("grjmom").run_validation()


# ============================================================
if __name__ == "__main__":

    def _qs(eq: pd.Series):
        n = len(eq)
        cagr = float(eq.iloc[-1] ** (1.0 / (n / 12.0)) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(12.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd

    print(
        "Paper (UK stocks 1965-2018): GRJMOM 22.4% ann / vol 19% / "
        "Sharpe 1.18 / MaxDD -47% vs XSMOM 17.9% / 27% / 0.67 / -90%."
    )
    print(
        "Ours: 12-1 decile WML, S&P 500 PIT, price-only -- US ANALOG. "
        "Validating STRUCTURE (Sharpe/vol/DD gaps vs XSMOM), not "
        "absolute levels."
    )
    for _mode in GRJMOM_MODE_REGISTRY:
        _algo = Grjmom.from_registry(_mode)
        _res = _algo.run()
        _c, _s, _d = _qs(_res.equity_curve)
        print(
            f"{_mode}: CAGR={_c:+.2%} Sharpe={_s:+.2f} MaxDD={_d:.2%} "
            f"({_res.equity_curve.index.min().date()} -> "
            f"{_res.equity_curve.index.max().date()}, n={len(_res.equity_curve)}m)"
        )
    print()
    run_validation()
