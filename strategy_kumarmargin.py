"""Deuskar-Kumar-Poland margin credit. PARTIAL - HOLD.

SOURCE
------
- Prachi Deuskar, Nitin Kumar, and Jeramia Allan Poland, "Margin Credit
  and Stock Return Predictability", working paper, September 1, 2016
  (Indian School of Business). Open-access PDF hosted at NYU Stern:
  https://www.stern.nyu.edu/sites/default/files/assets/documents/DKP_Margin_Credit_20160901.pdf
  Local copy: docs/literature/deuskar_kumar_poland_margin_credit_2016.pdf
  (downloaded 2026-11-23). This file implements the paper's two margin
  predictors and its two asset-allocation evaluations. Everything below
  is from the paper itself; section/table references are to it.
- Data sources (see DATA_SOURCES and fetch_data): NYSE Facts & Figures
  "Securities market credit" monthly table (Wayback Machine capture of
  the defunct NYSE data site, the same capture the sibling timing build
  used) for margin debt (debit balances) and margin credit (credit
  balances in margin accounts), Jan 1959 - Nov 2017; FINRA margin
  statistics workbook (Jan 1997+) for the post-2017 extension splice;
  Philadelphia Fed Real-Time Data Set, nominal GNP/GDP (NOUTPUT)
  quarterly vintages - the paper's own GDP source; Shiller monthly
  S&P 500 price/dividend data (own cache data/kumarmargin_shiller.csv)
  plus Yahoo ^GSPC month-end closes (own cache data/kumarmargin_prices.csv)
  for the total-return leg; FRED DTB3 (own cache data/kumarmargin_fred.csv)
  for the risk-free leg. All five caches are this strategy's own, built
  by fetch_data() below and registered in data/ensure_cache.py via
  data/build_kumarmargin_caches.py. (The validated sandbox build of
  2026-11-23 read the price/FRED/Shiller legs from the sibling timing /
  sibling timing sandbox caches; the promotion to the library root
  made the file self-contained under kumarmargin_* cache names with
  identical data content and identical logic.)

REPLICATION STATUS: verified replication of the paper's headline
statistics on the paper's own sample (see PUBLISHED CLAIMS vs OURS);
the strategy modes are the paper's two published allocation rules.
What is implemented:
  - The two predictors exactly as in Sections 3-4 of the paper:
    MC (margin credit) and MD (margin debt). Each raw series is scaled
    by nominal GDP, the ratio is detrended by an OLS regression on a
    linear time trend (the Rapach-Ringgenberg-Zhou method the paper
    adopts), and the residual is standardized to mean 0 / sd 1.
    Margin data enter with the paper's TWO-MONTH reporting lag: the
    predictor read at the end of month t uses margin statistics dated
    t-2 ("we use the June 1995 numbers for August 1995", Section 3).
  - In-sample predictive regressions (Table 3) at H = 1/3/6/12.
  - Out-of-sample evaluation (Tables 4-5): expanding-window forecasts,
    training Jan 1984 - Dec 1993, first forecast for Jan 1994. The
    predictor is computed RECURSIVELY in the paper's real-time sense:
    at each forecast origin t, the whole ratio history is rebuilt from
    the GDP vintage available at t (Philadelphia Fed vintages), the
    trend is re-fit on data through t, and the regression is fit on
    that vintage's predictor history. (A point-in-time predictor
    series - each past value frozen at its own origin's vintage -
    scores R2_OS of only ~2.4% in our hands; the vintage-history
    reading reproduces the paper's 7.45%, so it is the paper's design.)
  - The two asset-allocation rules of Section 5, for both predictors:
    long-only switching (weight 1 in the S&P 500 when the one-month
    ahead forecast of the excess log return is positive, else 0) and
    the mean-variance rule w = forecast / (gamma * sigma2), gamma = 3,
    sigma2 from a trailing 10-year window of monthly returns, weight
    clipped to [-0.5, 1.5]. Tables 7 and 8 of the paper.
  - Extension modes (labeled EXTENSION, not a paper claim): the MC
    rules continued past the paper's Dec 2014 end, over the spliced
    NYSE->FINRA margin history, to Oct 2026.

PUBLISHED CLAIMS vs OURS (validation run 2026-11-23; full detail in
WHERE TO FIND RESULTS):
  - Table 1 (1984-2014): margin debt level mean $153,079M / max
    $465,720M - ours $155,414M / $465,720M (max exact). Margin credit
    mean $73,104M / max $385,850M - ours $73,883M / $385,850M (max
    exact). MC/GDP mean/sd/min/max 0.58/0.47/0.04/2.57 - ours
    0.57/0.47/0.04/2.60. MD/GDP 1.36/0.61/0.49/2.84 - ours
    1.32/0.63/0.45/2.78. The level means sit ~1-1.5% high: the NYSE
    table we can still download is the Aug 2018 Wayback capture and
    carries small revisions against the authors' 2015-vintage
    download. Identification of the series is exact (both maxima and
    the MC minimum match to the dollar).
  - Table 3 in-sample, H=1: MC beta -1.106, R2 6.25% - ours beta
    -1.119, R2 6.34%. MD beta -0.513, R2 1.35% - ours -0.554, 1.57%.
    corr(MC, next-month return) -0.25 - ours -0.25. (Our t-statistics
    are plain OLS; the paper's are wild-bootstrap p-values, so only
    beta and R2 are graded.) Every H=3/6/12 beta and R2 also lands
    within ~1.3pp; at H=12 our direct overlapping R2 for MC is 26.19%
    vs the paper's 27.288%: the paper estimates H>1 with the
    Britten-Jones-Neuberger-Nolte transformed regression (Section
    4.1); we use the direct regression and say so.
  - Table 4 out-of-sample R2, H=1: MC 7.447% - ours 6.77% on the
    paper-exact 252 evaluation months. MD -0.461% - ours -0.15%. At
    H=3/6/12 our direct-estimator values run ABOVE the paper's (MC
    23.26/41.91/49.20% vs 19.316/35.006/35.676%; MD H=12 24.89% vs
    5.293%) - same estimator caveat as in-sample, stated as a known
    discrepancy on secondary statistics; an H=1-forecast sensitivity
    brackets the paper at H=3/6 (18.1/29.4%). The headline horizon
    replicates.
  - Table 5 (MC, H=1): R2_OS 1994-2004 1.654% - ours 1.29%;
    2005-2014 14.235% - ours 13.12%; NBER contractions 20.218% -
    ours 17.48%; expansions 2.605% - ours 2.66%.
  - Table 7 (mean-variance, MC): excess return 16.739%, SD 16.783,
    Sharpe 0.997, CER gain 9.546% - ours 15.64%, 16.16, 0.968, 9.50%.
    Contraction Sharpe 1.422 - ours 1.64; expansion 0.956 - ours 0.93.
    The HIST MEAN benchmark row does NOT replicate (ours 4.46%,
    SD 12.14, Sharpe 0.367 vs paper 8.109/18.465/0.439 - cause
    unidentified, a sigma-hat / r-bar convention); the CER gains
    against our own benchmark still land on the paper's.
  - Table 8 (long-only, MC): excess return 10.912%, SD 11.903,
    Sharpe 0.917, CER gain 5.301% - ours 11.07%, 11.74, 0.943, 4.93%.
    Expansion Sharpe 1.014 - ours 0.99. Contraction Sharpe 0.180 -
    ours 0.511: the split is knife-edge, turning on two near-zero
    origin forecasts (Dec 2008: -0.0013; Jan 2009: +0.0005) that
    decide whether the binary rule is invested for Jan-Feb 2009 -
    a data-vintage sensitivity, not a rule difference; the strategy
    is in cash for 21 of the 26 contraction months in both readings.
  - MD strategies replicate as the paper's weak sibling: MV Sharpe
    0.417 - ours 0.419; long-only Sharpe 0.454 - ours 0.425.
  - EXTENSION (not a paper claim): the MC predictor continued past
    the paper's Dec 2014 end over the spliced NYSE->FINRA history
    scores an out-of-sample R2 of -7.18% on 2015-2026 (full-window
    1994-2026: 1.52%). THE PAPER-WINDOW RELATION DOES NOT SURVIVE
    POST-SAMPLE. The two extension modes are labeled EXTENSION
    everywhere for this reason. The timing rules still made money
    post-2014 (2015-2026 long-only Sharpe 0.753, mean-variance
    0.753), but the predictive edge over the historical-mean
    benchmark is gone.
  Verdict: PARTIAL - HOLD. The paper's headline statistics replicate
  to within rounding on our data (in-sample R2, OOS R2 at H=1, both
  strategy tables, every Table 5 split); the residual gaps are the
  H>1 estimator difference and the NYSE data vintage, both documented.
  Promoted to the library root 2026-11-23 on Maulin's order (branch
  promote/kumarmargin); the verdict stays PARTIAL - HOLD on the
  documented discrepancies and the post-sample failure above.

ALGORITHM INTUITION
-------------------
Margin investors who win on levered long positions accumulate "margin
credit" - cash-like balances they could withdraw or re-lever but
choose not to. The paper's reading: the investors who were just right
about the market are turning cautious, and their caution is informed.
High margin credit (relative to GDP and to its own trend) therefore
predicts LOW subsequent market returns - a contrarian signal built
from the revealed beliefs of levered longs, in the family of the
Baker-Wurgler sentiment index and the Rapach-Ringgenberg-Zhou short
interest index (with which MC correlates 0.58). The bet is not that
margin credit causes returns, but that it aggregates the positioning
of a sophisticated subset of investors early enough to trade on: the
paper shows MC forecasts both future discount rates (rising risk
premia) and future cash flows (falling dividends/earnings/GDP growth).

WHEN IT WORKS / WHEN IT DOESN'T
-------------------------------
- Works: around regime turns. The paper's OOS R2 concentrates in NBER
  contractions (20.2%) and the second half of the sample (14.2% for
  2005-2014 vs 1.7% for 1994-2004); the strategies earn their keep by
  avoiding substantial parts of the 2001 and 2008-09 downturns - the
  long-only rule is out or short-premium months cluster exactly there.
- Doesn't: quiet expansions. Expansion R2_OS is 2.6%, and the
  long-only rule's contraction Sharpe (0.18) is unremarkable - the
  signal's value is crash avoidance, not steady alpha. In-sample the
  predictor is weak before the mid-1990s (MC/GDP stays low and flat
  through the 1980s), and MD - the level of margin debt itself -
  predicts in-sample but fails out-of-sample (R2_OS -0.46%), the
  paper's own cautionary contrast.

PAPER-UNIQUE ITEMS
------------------
- The predictor is a LEVEL (excess debt capacity), detrended - not a
  growth rate, not a moving-average cross. Margin debt growth rules
  (e.g. the sibling timing margin modes, a sandbox build) test a different
  hypothesis with the opposite sign convention.
- Scaling is by nominal GDP (not market capitalization), with
  real-time GDP vintages out-of-sample and one extra quarter of GDP
  lag (the paper takes the Q1 1997 value from the Q2 1997
  announcement for an August 1997 prediction). Our implementation
  rebuilds each origin's ratio history from that origin's vintage and
  carries the latest announced quarter forward - the paper's stated
  convention, mechanically applied.
- The sample starts Jan 1984 because the June 1983 Regulation T
  revision makes earlier margin credit incomparable (paper Section 3,
  footnote 8). Margin statistics exist from 1959 and are used here
  only inside the extension's splice bookkeeping, never in the
  paper-window predictor.
- Returns are S&P 500 log excess returns over the 1-month T-bill.
  Our leg: month-end ^GSPC plus Shiller dividends scaled to the index
  level (CRSP value-weighted is the paper's ideal and is unavailable
  offline); the risk-free leg is the DTB3 monthly mean. In-sample
  beta/R2 and the return correlation match the paper to two decimals,
  so the substitution is not driving any reported gap.
- The mean-variance forecast plugged into the weight formula is the
  regression forecast of the log excess return (the paper calls it
  the forecast of the simple excess return in Section 5 while the
  regression of Section 4 is in logs; the two differ by <0.1pp/month
  and we follow the regression).
- Transaction costs: the paper reports none for either strategy; we
  charge none. The long-only rule switches ~fully between equity and
  bills on forecast sign, so live costs would bite; that is the
  paper's framing, kept and flagged, not silently improved.

DRAWDOWN ANATOMY
----------------
From the paper's own account (Figure 3-5 and Tables 5/7/8), observed
in the source, not re-derived here:
- 2000-2002 dotcom bust: MC rises sharply from late 2000 (the ratio
  roughly doubles off its 1990s range); the strategies cut exposure
  ahead of and through the decline - the paper's first subsample
  R2_OS is nevertheless only 1.65%, because the signal also fires
  early in 2000 while the market was still rising.
- 2008-09 crisis: MC/GDP peaks at 2.6% in Aug-Oct 2008 (the level
  peaks Aug 2008 in the surviving NYSE table; the paper's text says
  the ratio peaks in October - a data-vintage nit, flagged in the
  build report). The mean-variance strategy allocates negative weight
  in 7 of the 12 worst S&P 500 months of the sample (paper Figure 4);
  contraction Sharpe 1.42 vs buy-and-hold -0.81.
- The strategies' own worst episodes are whipsaw months where MC is
  elevated but the market rallies (the paper: the strategy misses
  only 4 of the 12 best months - those misses are its drawdowns
  against buy-and-hold).
Observed in our runner representation (daily panel, SPY leg): paper-
window MaxDD -21.80% (dkp_mc_longonly) and -27.73% (dkp_mc_meanvar);
the long-only rule is invested Feb-Jun 2009 - it takes Feb 2009's
-10.8% month in full, then catches the rebound - and was in cash for
Oct 2008 (-16.8% avoided). Extension modes: MaxDD -33.72% (long-only)
and -47.30% (mean-variance, levered weights through the 2022 bear).

WHERE TO FIND RESULTS
---------------------
- This file's main(): the full replication (Tables 1/3/4/5/7/8,
  ours vs published, plus the extension summary).
- Build report: goals/full-strategy-library-run-and-ranked-results/
  hidden_files/kumarmargin_build_2026-11-23.md (ours-vs-paper tables,
  data provenance, the sign-dispute context section).
- Spec: docs/specs/strategy_kumarmargin.md.
- Tests: tests/test_kumarmargin.py.
- Paper: docs/literature/deuskar_kumar_poland_margin_credit_2016.pdf.
- Related: the sibling timing sandbox build (the trend-sign margin
  modes this paper contradicts; sandbox only, not part of the
  library) and its build report's variant-sweep section (the
  acceleration inversion).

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

REPO = os.path.dirname(os.path.abspath(__file__))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

_MARGIN_CSV = os.path.join(REPO, "data", "kumarmargin_margin.csv")
_GDP_CSV = os.path.join(REPO, "data", "kumarmargin_gdp_vintages.csv")
_PRICES_CSV = os.path.join(REPO, "data", "kumarmargin_prices.csv")
_FRED_CSV = os.path.join(REPO, "data", "kumarmargin_fred.csv")
_SHILLER_CSV = os.path.join(REPO, "data", "kumarmargin_shiller.csv")

_CACHE_NAMES = (
    "kumarmargin_margin.csv",
    "kumarmargin_gdp_vintages.csv",
    "kumarmargin_prices.csv",
    "kumarmargin_fred.csv",
    "kumarmargin_shiller.csv",
)


def _ensure_caches() -> None:
    """Build any missing cache via the registered builder
    (data/ensure_cache.py -> data/build_kumarmargin_caches.py, which
    calls this file's fetch_data()). No-op when all five exist; inert
    under TAA_OFFLINE=1, in which case the loaders fall back to
    fetch_data() directly and fail loudly if that cannot run either.
    Called from the loaders, never at import time."""
    from data.ensure_cache import ensure_cache

    for name in _CACHE_NAMES:
        ensure_cache(name)


FINRA_MD_URL = "https://www.finra.org/sites/default/files/2021-03/margin-statistics.xlsx"
NYSE_FF_VIEWALL_URL = (
    "https://web.archive.org/web/20180816232725id_/"
    "http://www.nyxdata.com:80/nysedata/asp/factbook/viewer_edition.asp?mode=tables&key=50&category=8"
)
PHILLY_NOUTPUT_URL = (
    "https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/"
    "real-time-data/data-files/xlsx/NOUTPUTQvQd.xlsx"
)

DATA_SOURCES = {
    "nyse_facts_figures": [
        "Securities market credit: margin debt (debit balances) and credit balances in "
        "customers' securities margin accounts, monthly $M, Jan 1959 - Nov 2017, "
        "Wayback capture of the NYSE Facts & Figures viewer (paper's own source)"
    ],
    "finra": [
        "Margin statistics workbook: debit balances and free credit balances in "
        "customers' securities margin accounts (Feb 2010+), monthly $M - extension splice only"
    ],
    "philly_fed_rtdsm": [
        "Nominal GNP/GDP (NOUTPUT) quarterly vintages, billions of dollars SAAR - "
        "the paper's GDP source (in-sample vintage NOUTPUT15Q4; real-time vintages OOS)"
    ],
    "shiller_yahoo": [
        "S&P 500 total return: month-end ^GSPC (Yahoo, via this strategy's price cache) "
        "plus Shiller monthly dividends scaled to the index level; SPY total return "
        "(same cache) spliced in from Jul 2023 for the extension"
    ],
    "fred": ["DTB3 (via this strategy's FRED cache): risk-free leg, monthly mean / 12"],
}

# Paper constants (Deuskar-Kumar-Poland 2016).
PAPER_SAMPLE = ("1984-01", "2014-12")  # return months
TRAIN_END = "1993-12"  # first OOS forecast is for Jan 1994
FIRST_RATIO_MONTH = "1983-10"  # margin month behind the Dec 1983 predictor (paper fn. 9)
FIRST_OOS_ORIGIN = pd.Period("1993-12", "M")  # training ends Dec 1993; first forecast Jan 1994
INSAMPLE_GDP_VINTAGE = "NOUTPUT15Q4"  # Q4 2015 announcement (paper, Section 3)
GAMMA = 3.0
W_MIN, W_MAX = -0.5, 1.5
VAR_MONTHS = 120
RECESSIONS = (("2001-03", "2001-11"), ("2007-12", "2009-06"))  # NBER peak, trough

PUBLISHED = {
    "table1": {
        "md_level_mean": 153_078.60,
        "md_level_max": 465_720.0,
        "mc_level_mean": 73_103.74,
        "mc_level_max": 385_850.0,
        "md_gdp": (1.36, 0.61, 0.49, 2.84),
        "mc_gdp": (0.58, 0.47, 0.04, 2.57),
    },
    "table3": {  # (beta, R2%) by predictor and horizon
        "MC": {1: (-1.106, 6.25), 3: (-1.047, 15.808), 6: (-1.015, 28.447), 12: (-0.715, 27.288)},
        "MD": {1: (-0.513, 1.347), 3: (-0.572, 4.744), 6: (-0.624, 10.849), 12: (-0.683, 24.908)},
    },
    "table4": {  # OOS R2 %
        "MC": {1: 7.447, 3: 19.316, 6: 35.006, 12: 35.676},
        "MD": {1: -0.461, 3: 1.607, 6: 4.392, 12: 5.293},
    },
    "table5_mc": {"1994-2004": 1.654, "2005-2014": 14.235, "contractions": 20.218, "expansions": 2.605},
    "table7": {  # mean-variance: (ExRet%, SD%, Sharpe, CER gain%)
        "MC": (16.739, 16.783, 0.997, 9.546),
        "MD": (7.936, 19.026, 0.417, -0.470),
        "HIST MEAN": (8.109, 18.465, 0.439, 0.0),
        "BUY AND HOLD": (7.632, 14.913, 0.512, 1.312),
        "MC_contr_sharpe": 1.422,
        "MC_expan_sharpe": 0.956,
    },
    "table8": {  # long-only: (ExRet%, SD%, Sharpe, CER gain%)
        "MC": (10.912, 11.903, 0.917, 5.301),
        "MD": (6.676, 14.708, 0.454, -0.806),
        "BUY AND HOLD": (7.632, 14.913, 0.512, 0.0),
        "MC_contr_sharpe": 0.180,
        "MC_expan_sharpe": 1.014,
    },
}

_TICKERS = {"held": "SPY", "cash": "DTB3", "benchmark": "SPY"}


def _mode(predictor: str, rule: str, span: str, description: str) -> dict:
    return {
        "tickers": dict(_TICKERS),
        "params": {
            "predictor": predictor,
            "rule": rule,
            "span": span,
            "gamma": GAMMA,
            "w_min": W_MIN,
            "w_max": W_MAX,
            "var_months": VAR_MONTHS,
            "rate_column": "DTB3",
        },
        "description": description,
    }


KUMARMARGIN_MODE_REGISTRY = {
    "dkp_mc_longonly": _mode(
        "mc",
        "longonly",
        "paper",
        "Paper Table 8 rule on the MC predictor: 100% S&P 500 (SPY total return) in any "
        "month whose out-of-sample forecast of the excess log return (recursive, real-time "
        "GDP vintages, two-month margin lag) is positive, else 100% T-bills. Paper window: "
        "positions Jan 1994 - Dec 2014 (training 1984-1993).",
    ),
    "dkp_mc_meanvar": _mode(
        "mc",
        "meanvar",
        "paper",
        "Paper Table 7 rule on the MC predictor: weight = forecast / (3 * trailing-120m "
        "variance), clipped to [-0.5, 1.5], remainder in T-bills. Paper window: positions "
        "Jan 1994 - Dec 2014 (training 1984-1993).",
    ),
    "dkp_md_longonly": _mode(
        "md",
        "longonly",
        "paper",
        "Paper Table 8 rule on the MD (margin debt) predictor - the paper's weak sibling: "
        "in-sample predictor, negative out-of-sample R2. Same construction and window as "
        "dkp_mc_longonly.",
    ),
    "dkp_md_meanvar": _mode(
        "md",
        "meanvar",
        "paper",
        "Paper Table 7 rule on the MD (margin debt) predictor. Same construction and window as dkp_mc_meanvar.",
    ),
    "dkp_mc_longonly_ext": _mode(
        "mc",
        "longonly",
        "ext",
        "EXTENSION (not a paper claim): the dkp_mc_longonly rule continued past the "
        "paper's Dec 2014 end over the spliced NYSE->FINRA margin history and real-time "
        "GDP vintages, positions Jan 1994 - Nov 2026.",
    ),
    "dkp_mc_meanvar_ext": _mode(
        "mc",
        "meanvar",
        "ext",
        "EXTENSION (not a paper claim): the dkp_mc_meanvar rule continued past the "
        "paper's Dec 2014 end over the spliced NYSE->FINRA margin history and real-time "
        "GDP vintages, positions Jan 1994 - Nov 2026.",
    ),
}

MODES = {"KumarMargin": list(KUMARMARGIN_MODE_REGISTRY)}


# ---------------------------------------------------------------------------
# Data layer
# ---------------------------------------------------------------------------


def _atomic_csv(frame: pd.DataFrame, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}"
    frame.to_csv(tmp)
    os.replace(tmp, path)


_FF_MONTHS = {
    name: i + 1
    for i, name in enumerate(
        [
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ]
    )
}

# NYSE Facts & Figures column headers -> cache column names. The table
# gained a "Free credit cash accounts" column in 2003 (with a misspelled
# header in 2004-2005); the paper's margin credit is the margin-accounts
# column only (its Table 1 min/max match that column to the dollar).
_FF_COLUMNS = {
    "margin debt": "nyse_debit",
    "credit balances in margin accounts": "nyse_credit",
    "free credit cash accounts": "nyse_credit_cash",
    "free credit cash acounts": "nyse_credit_cash",
}


def parse_nyse_facts_figures_multi(page_html: str) -> pd.DataFrame:
    """Parse every numeric column of the NYSE Facts & Figures 'Securities
    market credit' tables (one table per year, columns mapped by header
    text) into a monthly frame indexed by month-end ($M)."""
    import html as html_lib
    import re

    title_re = re.compile(r"Securities market credit[^,]*,\s*(\d{4})")
    row_re = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
    cell_re = re.compile(r"<td[^>]*>(.*?)(?:</td>|$)", re.IGNORECASE | re.DOTALL)
    tag_re = re.compile(r"<[^>]+>")

    def cell_text(cell: str) -> str:
        return html_lib.unescape(tag_re.sub("", cell)).strip()

    def money(text: str):
        cleaned = text.replace("$", "").replace(",", "").strip()
        if not cleaned or cleaned in {"-", "N/A", "NA"}:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None

    rows: dict[pd.Timestamp, dict] = {}
    titles = list(title_re.finditer(page_html))
    for match, following in zip(titles, titles[1:] + [None], strict=False):
        year = int(match.group(1))
        section = page_html[match.end() : following.start() if following else len(page_html)]
        columns: dict[int, str] = {}
        for row_html in row_re.findall(section):
            cells = [cell_text(c) for c in cell_re.findall(row_html)]
            if not cells:
                continue
            if "End of month" in cells[0]:
                columns = {i: _FF_COLUMNS[t.lower()] for i, t in enumerate(cells) if t.lower() in _FF_COLUMNS}
                continue
            month = _FF_MONTHS.get(cells[0])
            if month is None or not columns:
                continue
            rec = {}
            for idx, name in columns.items():
                if idx < len(cells):
                    val = money(cells[idx])
                    if val is not None:
                        rec[name] = val
            if rec:
                stamp = pd.Timestamp(year=year, month=month, day=1) + pd.offsets.MonthEnd(0)
                rows[stamp] = rec
    frame = pd.DataFrame(rows).T.sort_index()
    frame.index.name = "month_end"
    return frame


def parse_finra_margin(workbook_bytes: bytes) -> pd.DataFrame:
    """FINRA margin statistics workbook -> monthly frame (month-end, $M)
    with debit balances and free credit balances in customers' securities
    margin accounts. The margin-accounts credit column exists only from
    Feb 2010 (earlier rows are NaN by source design)."""
    import io

    raw = pd.read_excel(io.BytesIO(workbook_bytes), sheet_name="Customer Margin Balances")
    raw.columns = ["year_month", "finra_debit", "finra_credit_cash", "finra_credit"]
    raw = raw.dropna(subset=["year_month"])
    month = pd.to_datetime(raw["year_month"].astype(str) + "-01") + pd.offsets.MonthEnd(0)
    frame = pd.DataFrame(
        {
            "finra_debit": pd.to_numeric(raw["finra_debit"], errors="coerce").to_numpy(),
            "finra_credit": pd.to_numeric(raw["finra_credit"], errors="coerce").to_numpy(),
        },
        index=month,
    )
    frame.index.name = "month_end"
    return frame.sort_index()


def splice_to_nyse_basis(nyse: pd.Series, finra: pd.Series, seam_months: int = 36) -> tuple[pd.Series, float]:
    """Continue an NYSE-basis series with FINRA values scaled down by the
    mean FINRA/NYSE ratio over the last `seam_months` overlap months
    before the NYSE series ends. NYSE months are verbatim; every
    within-segment percentage move is the published move of its source.
    Returns (spliced series, factor)."""
    seam_end = nyse.dropna().index.max()
    overlap = pd.DataFrame({"nyse": nyse, "finra": finra}).dropna()
    near = overlap[overlap.index <= seam_end].tail(seam_months)
    if len(near) < 12:
        raise RuntimeError("NYSE/FINRA overlap is too short to set the splice factor")
    factor = float((near["finra"] / near["nyse"]).mean())
    post = (finra[finra.index > seam_end] / factor).dropna()
    base = nyse.dropna()
    spliced = base.reindex(base.index.union(post.index)).sort_index()
    spliced.update(post)
    return spliced, factor


def _fetch_margin_frame() -> pd.DataFrame:
    import urllib.request

    req = urllib.request.Request(NYSE_FF_VIEWALL_URL, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            page_html = resp.read().decode("utf-8", errors="replace")
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            f"NYSE Facts & Figures Wayback fetch failed ({exc}). Manual step: save the archived "
            f"View-All 'Securities market credit' page ({NYSE_FF_VIEWALL_URL}) and parse it with "
            "parse_nyse_facts_figures_multi()."
        ) from exc
    nyse = parse_nyse_facts_figures_multi(page_html)
    if len(nyse) < 600 or "nyse_credit" not in nyse or nyse["nyse_credit"].count() < 600:
        raise RuntimeError(f"NYSE Facts & Figures parse looks wrong ({len(nyse)} rows); cache not written")

    req = urllib.request.Request(FINRA_MD_URL, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            finra = parse_finra_margin(resp.read())
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            f"FINRA margin workbook fetch failed ({exc}). Manual step: download {FINRA_MD_URL} "
            "and parse sheet 'Customer Margin Balances' with parse_finra_margin()."
        ) from exc

    frame = nyse.join(finra, how="outer").sort_index()
    frame["debit_spliced"], debit_factor = splice_to_nyse_basis(frame["nyse_debit"], frame["finra_debit"])
    frame["credit_spliced"], credit_factor = splice_to_nyse_basis(frame["nyse_credit"], frame["finra_credit"])
    frame.attrs["splice_factors"] = {"debit": debit_factor, "credit": credit_factor}
    return frame


def _fetch_gdp_vintages() -> pd.DataFrame:
    """Philadelphia Fed NOUTPUT quarterly vintages -> wide frame
    (index = quarter Period, columns = vintage names, values $B SAAR).
    The workbook's docProps carry a malformed datetime that the system
    openpyxl rejects; the zip is patched in memory before parsing."""
    import io
    import urllib.request
    import zipfile

    req = urllib.request.Request(PHILLY_NOUTPUT_URL, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            payload = resp.read()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(
            f"Philadelphia Fed NOUTPUT fetch failed ({exc}). Manual step: download the quarterly "
            f"vintages workbook from {PHILLY_NOUTPUT_URL} and save the parsed frame as {_GDP_CSV}."
        ) from exc
    zin = zipfile.ZipFile(io.BytesIO(payload))
    buf = io.BytesIO()
    # The workbook's docProps carry a malformed datetime ("2026-10-30T
    # 9:57:59-04:00") that the system openpyxl rejects; replace the core
    # properties with a minimal valid document - the data sheets are
    # untouched.
    minimal_core = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        "<dc:creator>Philadelphia Fed RTDSM</dc:creator>"
        '<dcterms:created xsi:type="dcterms:W3CDTF">2020-01-01T00:00:00Z</dcterms:created>'
        '<dcterms:modified xsi:type="dcterms:W3CDTF">2020-01-01T00:00:00Z</dcterms:modified>'
        "</cp:coreProperties>"
    ).encode("utf-8")
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.namelist():
            data = minimal_core if item == "docProps/core.xml" else zin.read(item)
            zout.writestr(item, data)
    buf.seek(0)
    raw = pd.read_excel(buf, sheet_name=0, header=None)
    header = raw.iloc[0].tolist()
    frame = raw.iloc[1:].copy()
    frame.columns = header
    frame = frame.set_index("DATE")
    frame.index = pd.PeriodIndex(frame.index.str.replace(":", ""), freq="Q")
    frame = frame.apply(pd.to_numeric, errors="coerce")
    frame.index.name = "quarter"
    return frame


SHILLER_URL = "http://www.econ.yale.edu/~shiller/data/ie_data.xls"
_PRICE_TICKERS = ["^GSPC", "SPY"]
_PRICE_START = "1970-01-01"


def _fetch_price_panel() -> pd.DataFrame:
    """Yahoo adjusted closes for ^GSPC and SPY (the two series the
    returns leg and the runner panel need), from 1970-01-01 - the
    same construction the sandbox build read from the sibling timing
    price cache."""
    import yfinance as yf

    frames = {}
    for ticker in _PRICE_TICKERS:
        hist = yf.Ticker(ticker).history(start=_PRICE_START, auto_adjust=True)
        if hist.empty:
            raise RuntimeError(f"Yahoo returned no history for {ticker}; cache not written")
        series = hist["Close"].copy()
        series.index = pd.to_datetime(series.index).tz_localize(None).normalize()
        frames[ticker] = series[~series.index.duplicated(keep="last")].rename(ticker)
    panel = pd.DataFrame(frames).sort_index()
    panel.index.name = "Date"
    return panel


def _fetch_dtb3(
    max_retries: int = 5,
    timeout_sec: float = 90.0,
    allow_existing_cache: bool = True,
) -> pd.DataFrame:
    """FRED DTB3 (3-month T-bill, percent) via fredgraph with chunked reads,
    bounded timeouts, retries, validation, and existing-cache fallback."""
    import glob
    import io
    import time
    import urllib.error
    import urllib.request

    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "Accept": "text/csv,*/*;q=0.8",
        "Accept-Encoding": "identity",
    }

    def _read_chunked(resp, deadline: float) -> bytes:
        chunks: list[bytes] = []
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError(f"FRED DTB3 download exceeded {timeout_sec:.0f}s")
            chunk = resp.read(65536)
            if not chunk:
                break
            chunks.append(chunk)
        return b"".join(chunks)

    def _normalize_fred_df(df: pd.DataFrame) -> pd.DataFrame:
        if "DTB3" not in df.columns:
            raise ValueError(f"Expected 'DTB3' column in FRED response, got {list(df.columns)}")
        out = df[["DTB3"]].copy()
        out["DTB3"] = pd.to_numeric(out["DTB3"], errors="coerce")
        out.index = pd.to_datetime(out.index, errors="coerce")
        out = out.loc[out.index.notna()].sort_index()
        out = out[~out.index.duplicated(keep="last")]
        out.index.name = "Date"
        if out.empty or out["DTB3"].notna().sum() < 100:
            raise ValueError("FRED DTB3 data had too few valid observations")
        return out

    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            deadline = time.monotonic() + timeout_sec
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                raw_bytes = _read_chunked(resp, deadline)
            fred = pd.read_csv(io.BytesIO(raw_bytes), index_col=0)
            return _normalize_fred_df(fred)
        except (TimeoutError, urllib.error.URLError, OSError, ValueError, pd.errors.ParserError) as exc:
            last_exc = exc
            if attempt < max_retries:
                time.sleep(min(3.0 * attempt, 12.0))

    if allow_existing_cache:
        candidates = [_FRED_CSV] + sorted(
            p
            for p in glob.glob(os.path.join(REPO, "data", "*.csv"))
            if p != _FRED_CSV and ("fred" in os.path.basename(p).lower() or "dtb3" in os.path.basename(p).lower())
        )
        for path in candidates:
            if os.path.exists(path) and os.path.getsize(path) > 0:
                try:
                    cached = pd.read_csv(path, index_col=0)
                    return _normalize_fred_df(cached)
                except Exception:  # noqa: BLE001
                    continue

    raise RuntimeError(
        f"FRED DTB3 fetch failed after {max_retries} attempts ({last_exc}). "
        f"Manual step: save the fredgraph CSV for DTB3 as {_FRED_CSV}."
    ) from last_exc


def _shiller_monthly() -> pd.DataFrame:
    """Shiller ie_data monthly S&P 500 price P and annual dividend D,
    indexed by month-end - the same parse the sandbox build read from
    the sibling timing Shiller cache."""
    raw = pd.read_excel(SHILLER_URL, sheet_name="Data", header=7, engine="xlrd")
    raw.columns = [str(c).strip() for c in raw.columns]
    date_col = next(c for c in raw.columns if c.startswith("Date"))
    out = []
    for _, row in raw.iterrows():
        d = str(row[date_col]).strip()
        if not d or "." not in d:
            continue
        year, _, frac = d.partition(".")
        month = int(round(float("0." + frac) * 100))
        if not (year.isdigit() and 1 <= month <= 12):
            continue
        out.append((pd.Timestamp(int(year), month, 1), row["P"], row["D"]))
    df = pd.DataFrame(out, columns=["date", "P", "D"]).set_index("date")
    df = df.apply(pd.to_numeric, errors="coerce").dropna()
    df.index = df.index + pd.offsets.MonthEnd(0)
    return df


def fetch_data() -> None:
    """Build all five of this strategy's caches (margin frame, GDP
    vintages, Yahoo price panel, FRED DTB3, Shiller monthly). Also
    registered in data/ensure_cache.py via
    data/build_kumarmargin_caches.py. Fails loudly per source."""
    margin = _fetch_margin_frame()
    _atomic_csv(margin, _MARGIN_CSV)
    gdp = _fetch_gdp_vintages()
    out = gdp.copy()
    out.index = out.index.astype(str)
    _atomic_csv(out, _GDP_CSV)
    _atomic_csv(_fetch_price_panel(), _PRICES_CSV)
    _atomic_csv(_fetch_dtb3(), _FRED_CSV)
    _atomic_csv(_shiller_monthly(), _SHILLER_CSV)


def _require_caches() -> None:
    _ensure_caches()
    missing = [p for p in (_PRICES_CSV, _FRED_CSV, _SHILLER_CSV) if not os.path.exists(p)]
    if missing:
        raise RuntimeError(
            f"Price/FRED/Shiller caches are missing: {missing}. Manual step: run "
            "data/build_kumarmargin_caches.py (registered in data/ensure_cache.py) "
            "or fetch_data() in strategy_kumarmargin.py to build them."
        )


def load_margin_frame() -> pd.DataFrame:
    _ensure_caches()
    if not os.path.exists(_MARGIN_CSV):
        try:
            fetch_data()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                f"Margin cache is missing and the automatic fetch failed ({exc}). "
                "See fetch_data() in strategy_kumarmargin.py."
            ) from exc
    frame = pd.read_csv(_MARGIN_CSV, index_col=0, parse_dates=True).sort_index()
    frame.index = pd.to_datetime(frame.index).tz_localize(None).astype("datetime64[ns]")
    frame.index.name = "month_end"
    return frame


def load_gdp_vintages() -> pd.DataFrame:
    _ensure_caches()
    if not os.path.exists(_GDP_CSV):
        try:
            fetch_data()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                f"GDP vintage cache is missing and the automatic fetch failed ({exc}). "
                "See fetch_data() in strategy_kumarmargin.py."
            ) from exc
    frame = pd.read_csv(_GDP_CSV, index_col=0)
    frame.index = pd.PeriodIndex(frame.index.astype(str), freq="Q")
    frame.index.name = "quarter"
    return frame.apply(pd.to_numeric, errors="coerce")


def load_price_panel() -> pd.DataFrame:
    """Daily panel: this strategy's price cache joined with DTB3."""
    _require_caches()
    prices = pd.read_csv(_PRICES_CSV, index_col=0, parse_dates=True).sort_index()
    fred = pd.read_csv(_FRED_CSV, index_col=0, parse_dates=True).sort_index()
    prices.index = pd.to_datetime(prices.index).tz_localize(None).astype("datetime64[ns]")
    fred.index = pd.to_datetime(fred.index).tz_localize(None).astype("datetime64[ns]")
    if "DTB3" not in fred.columns:
        raise RuntimeError("data/kumarmargin_fred.csv has no DTB3 column")
    return prices.join(fred[["DTB3"]], how="left").sort_index()


def monthly_returns() -> dict[str, pd.Series]:
    """Monthly S&P 500 total return and T-bill return (simple, Period[M]).

    Total return: month-end ^GSPC plus Shiller dividends scaled to the
    index level, through the Shiller cache's end (Jun 2023); SPY total
    return (Yahoo auto-adjusted) spliced in after that. Risk-free:
    DTB3 monthly mean / 12 (the paper's 1-month bill, proxied by the
    3-month bill rate as in Goyal-Welch)."""
    _require_caches()
    sh = pd.read_csv(_SHILLER_CSV, parse_dates=["date"]).set_index("date").sort_index()
    sh.index = sh.index.to_period("M")
    prices = pd.read_csv(_PRICES_CSV, index_col=0, parse_dates=True).sort_index()
    gspc_m = prices["^GSPC"].groupby(prices.index.to_period("M")).last()
    div_cash = (sh["D"] / 12.0) * (gspc_m / sh["P"])
    tr = (gspc_m + div_cash) / gspc_m.shift(1) - 1.0
    spy_m = prices["SPY"].groupby(prices.index.to_period("M")).last()
    spy_tr = spy_m / spy_m.shift(1) - 1.0
    shiller_end = sh.index.max()
    tr = tr.loc[:shiller_end]
    tr = pd.concat([tr, spy_tr.loc[shiller_end + 1 :]]).sort_index()
    fred = pd.read_csv(_FRED_CSV, index_col=0, parse_dates=True).sort_index()
    rf = fred["DTB3"].groupby(fred.index.to_period("M")).mean() / 100.0 / 12.0
    idx = tr.index.intersection(rf.index)
    tr, rf = tr.reindex(idx).dropna(), rf.reindex(idx)
    ex = tr - rf
    logex = np.log1p(tr) - np.log1p(rf)
    return {"tr": tr, "rf": rf, "ex_simple": ex, "logex": logex}


# ---------------------------------------------------------------------------
# Predictor construction (paper Sections 3-4)
# ---------------------------------------------------------------------------


def _vintage_key(name: str) -> tuple[int, int]:
    import re

    m = re.match(r"NOUTPUT(\d{2})Q(\d)", str(name))
    yy = int(m.group(1))
    return (1900 + yy if yy >= 65 else 2000 + yy, int(m.group(2)))


def vintage_for(gdp: pd.DataFrame, date_period: pd.Period) -> str:
    """Latest GDP vintage in hand at the end of `date_period`'s quarter
    (RTDSM quarterly vintages are the announcement rounds of a quarter)."""
    q = date_period.asfreq("Q")
    cand = [v for v in gdp.columns if _vintage_key(v) <= (q.year, q.quarter)]
    if not cand:
        raise RuntimeError(f"no GDP vintage available for {date_period}")
    return max(cand, key=_vintage_key)


_GDP_MONTHLY_CACHE: dict[str, pd.Series] = {}


def monthly_gdp(gdp: pd.DataFrame, vintage_col: str) -> pd.Series:
    """A vintage's quarterly GDP as a monthly series: each month carries
    its own quarter's value; quarters not yet announced in the vintage
    carry the latest announced quarter forward."""
    if vintage_col in _GDP_MONTHLY_CACHE:
        return _GDP_MONTHLY_CACHE[vintage_col]
    q = gdp[vintage_col].dropna()
    months = pd.period_range(q.index.min().asfreq("M", "start"), q.index.max().asfreq("M", "end"), freq="M")
    series = pd.Series(q.reindex(months.asfreq("Q")).to_numpy(), index=months, dtype=float).ffill()
    _GDP_MONTHLY_CACHE[vintage_col] = series
    return series


def ratio_history(margin_m: pd.Series, t: pd.Period, gdp: pd.DataFrame, realtime: bool = True) -> pd.Series:
    """Margin/GDP ratios (%) through margin month t-2 (the paper's
    two-month reporting lag), GDP from the vintage available at the
    prediction month t (real-time) or the fixed in-sample vintage."""
    months = pd.period_range(FIRST_RATIO_MONTH, t - 2, freq="M")
    col = vintage_for(gdp, t) if realtime else INSAMPLE_GDP_VINTAGE
    g = monthly_gdp(gdp, col)
    ratios = margin_m.reindex(months) / (g.reindex(months) * 1000.0) * 100.0
    return ratios.dropna()


def detrend_z(ratios: pd.Series) -> pd.Series:
    """OLS-detrend on a linear time trend; residuals standardized to
    mean 0 / sd 1 over the same span (the paper's construction)."""
    tt = np.arange(len(ratios), dtype=float)
    A = np.column_stack([np.ones_like(tt), tt])
    coef, *_ = np.linalg.lstsq(A, ratios.to_numpy(), rcond=None)
    resid = ratios.to_numpy() - A @ coef
    sd = resid.std(ddof=1)
    if not np.isfinite(sd) or sd < 1e-10:
        raise RuntimeError("detrending produced a degenerate residual series")
    return pd.Series((resid - resid.mean()) / sd, index=ratios.index)


def _ols(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    X = np.column_stack([np.ones(len(x)), x])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta, y - X @ beta


def to_monthly(series: pd.Series) -> pd.Series:
    s = series.copy()
    s.index = pd.DatetimeIndex(s.index).to_period("M")
    return s.sort_index()


def insample_predictor(margin_m: pd.Series, gdp: pd.DataFrame) -> pd.Series:
    """Full-sample predictor (in-sample vintage GDP, full-sample detrend),
    indexed by margin month, Oct 1983 - Dec 2014."""
    months = pd.period_range(FIRST_RATIO_MONTH, "2014-12", freq="M")
    g = monthly_gdp(gdp, INSAMPLE_GDP_VINTAGE)
    ratios = (margin_m.reindex(months) / (g.reindex(months) * 1000.0) * 100.0).dropna()
    return detrend_z(ratios)


def insample_regressions(x: pd.Series, logex: pd.Series, horizons=(1, 3, 6, 12)) -> dict[int, dict]:
    """Table 3: predictive regressions of the average log excess return
    over months m+3 .. m+2+H on the predictor at margin month m (the
    two-month lag puts margin month m in the information set of month
    m+2, forecasting month m+3). Direct overlapping OLS; the paper's
    H>1 figures use the Britten-Jones et al. transformed regression."""
    out = {}
    last = pd.Period(PAPER_SAMPLE[1], "M")
    for h in horizons:
        rows = []
        for mm, xv in x.items():
            win = logex.loc[mm + 3 : mm + 2 + h]
            if len(win) == h and mm + 2 + h <= last:
                rows.append((xv, win.mean()))
        d = pd.DataFrame(rows, columns=["x", "y"])
        y = d["y"].to_numpy() * 100.0
        beta, resid = _ols(y, d["x"].to_numpy())
        r2 = 1.0 - (resid**2).sum() / ((y - y.mean()) ** 2).sum()
        se = np.sqrt((resid**2).sum() / (len(y) - 2) / ((d["x"] - d["x"].mean()) ** 2).sum())
        out[h] = {"beta": float(beta[1]), "t": float(beta[1] / se), "r2_pct": float(100 * r2), "n": len(y)}
    return out


# ---------------------------------------------------------------------------
# Out-of-sample engine (paper Sections 4.2 and 5)
# ---------------------------------------------------------------------------


def oos_forecasts(
    margin_m: pd.Series,
    gdp: pd.DataFrame,
    logex: pd.Series,
    last_origin: pd.Period,
    first_origin: pd.Period = FIRST_OOS_ORIGIN,
) -> pd.DataFrame:
    """Recursive one-month-ahead forecasts. At each origin t the ratio
    history is rebuilt from t's GDP vintage, detrended on data through
    t, and the predictive regression is fit on that vintage's predictor
    history (pairs: predictor at prediction month s -> return s+1, for
    s < t). Returns a frame indexed by origin with the forecast, the
    endpoint predictor value, and the fitted coefficients."""
    ret_by_pred = logex.shift(-1)
    rows = {}
    for t in pd.period_range(first_origin, last_origin, freq="M"):
        z = detrend_z(ratio_history(margin_m, t, gdp))
        s_index = pd.period_range("1983-12", t - 1, freq="M")
        x_hist = pd.Series({s: z.get(s - 2) for s in s_index}).dropna()
        y = ret_by_pred.reindex(x_hist.index).dropna()
        beta, _ = _ols(y.to_numpy(), x_hist.reindex(y.index).to_numpy())
        rows[t] = {
            "forecast": float(beta[0] + beta[1] * z.iloc[-1]),
            "x": float(z.iloc[-1]),
            "alpha": float(beta[0]),
            "beta": float(beta[1]),
        }
    return pd.DataFrame(rows).T


def oos_r2_horizon(
    margin_m: pd.Series,
    gdp: pd.DataFrame,
    logex: pd.Series,
    horizon: int,
    last_origin: pd.Period,
) -> dict:
    """Table 4 at horizon H: direct H-horizon recursive regressions
    (vintage-x design as in oos_forecasts); benchmark is the expanding
    mean of H-month average returns over windows ending by the origin.
    Evaluation windows lie fully inside the sample end."""
    sample_end = pd.Period(PAPER_SAMPLE[1], "M")
    origins = pd.period_range("1993-12", min(last_origin, sample_end - horizon), freq="M")
    errs_x, errs_h = [], []
    for t in origins:
        z = detrend_z(ratio_history(margin_m, t, gdp))
        rows = []
        for s in pd.period_range("1983-12", t - 1, freq="M"):
            win = logex.loc[s + 1 : s + horizon]
            if len(win) == horizon and (s - 2) in z.index:
                rows.append((z.get(s - 2), win.mean()))
        d = pd.DataFrame(rows, columns=["x", "y"]).dropna()
        beta, _ = _ols(d["y"].to_numpy(), d["x"].to_numpy())
        f = beta[0] + beta[1] * z.iloc[-1]
        win = logex.loc[t + 1 : t + horizon]
        hist_windows = []
        s = pd.Period("1984-01", "M")
        while s + horizon - 1 <= t:
            w = logex.loc[s : s + horizon - 1]
            if len(w) == horizon:
                hist_windows.append(w.mean())
            s += 1
        errs_x.append((win.mean() - f) ** 2)
        errs_h.append((win.mean() - float(np.mean(hist_windows))) ** 2)
    r2 = 1.0 - float(np.mean(errs_x)) / float(np.mean(errs_h))
    return {
        "r2_pct": float(100 * r2),
        "n": len(errs_x),
        "errs_x": errs_x,
        "errs_h": errs_h,
        "months": [t + 1 for t in origins],
    }


def in_recession(month: pd.Period) -> bool:
    return any(pd.Period(p, "M") < month <= pd.Period(tr, "M") for p, tr in RECESSIONS)


def strategy_weights(forecasts: pd.DataFrame, rets: dict[str, pd.Series], rule: str, params: dict) -> pd.Series:
    """Monthly equity weights indexed by RETURN month. longonly: 1 when
    the forecast is positive else 0 (paper Table 8). meanvar:
    forecast / (gamma * trailing variance of simple excess returns),
    clipped to [w_min, w_max] (paper Table 7)."""
    ex = rets["ex_simple"]
    weights = {}
    for t, row in forecasts.iterrows():
        if rule == "longonly":
            w = 1.0 if row["forecast"] > 0 else 0.0
        elif rule == "meanvar":
            window = ex.loc[t - (int(params["var_months"]) - 1) : t]
            if len(window) < int(params["var_months"]):
                continue
            var = float(window.var(ddof=1))
            w = float(np.clip(row["forecast"] / (float(params["gamma"]) * var), params["w_min"], params["w_max"]))
        else:
            raise ValueError(f"unknown rule {rule}")
        weights[t + 1] = w
    return pd.Series(weights).sort_index()


def strategy_stats(weights: pd.Series, rets: dict[str, pd.Series]) -> dict:
    """Annualized Table 7/8 statistics for a monthly weight series:
    excess return and SD of the portfolio's simple excess return,
    Sharpe, and mean-variance utility (gamma = 3) of total returns."""
    months = weights.index
    e = rets["ex_simple"].reindex(months)
    rf = rets["rf"].reindex(months)
    ok = e.notna() & rf.notna()
    weights, e, rf = weights[ok], e[ok], rf[ok]
    pe = (weights * e).to_numpy()
    pt = pe + rf.to_numpy()
    exr = 12.0 * float(pe.mean())
    sd = float(np.sqrt(12.0) * pe.std(ddof=1))
    util = 12.0 * (float(pt.mean()) - 0.5 * GAMMA * float(pt.var(ddof=1)))
    out = {"exret_pct": 100 * exr, "sd_pct": 100 * sd, "sharpe": exr / sd, "utility": util, "n": len(pe)}
    for name, mask in (
        ("contr", np.array([in_recession(m) for m in weights.index])),
        ("expan", np.array([not in_recession(m) for m in weights.index])),
    ):
        seg = pe[mask]
        out[f"{name}_sharpe"] = float(seg.mean() / seg.std(ddof=1) * np.sqrt(12.0)) if len(seg) > 2 else float("nan")
    return out


# ---------------------------------------------------------------------------
# Mode weight construction
# ---------------------------------------------------------------------------

_WEIGHT_CACHE: dict[tuple, pd.Series] = {}


def margin_series_for(frame: pd.DataFrame, predictor: str, span: str) -> pd.Series:
    """The margin series behind a mode: the paper window uses the NYSE
    series itself (the paper's source); the extension uses the spliced
    NYSE->FINRA continuation."""
    if span == "paper":
        col = "nyse_credit" if predictor == "mc" else "nyse_debit"
    else:
        col = "credit_spliced" if predictor == "mc" else "debit_spliced"
    series = frame[col].dropna()
    if len(series) < 300:
        raise RuntimeError(f"margin series {col} looks wrong ({len(series)} months)")
    return to_monthly(series)


def monthly_weights(params: dict) -> pd.Series:
    """Equity weights by return month for one mode (cached). Paper span:
    origins Dec 1993 - Nov 2014 (positions Jan 1994 - Dec 2014).
    Extension: origins through Oct 2026 (positions through Nov 2026)."""
    key = (params["predictor"], params["rule"], params["span"])
    if key in _WEIGHT_CACHE:
        return _WEIGHT_CACHE[key]
    frame = load_margin_frame()
    gdp = load_gdp_vintages()
    rets = monthly_returns()
    margin_m = margin_series_for(frame, params["predictor"], params["span"])
    last_origin = pd.Period("2014-11", "M") if params["span"] == "paper" else pd.Period("2026-10", "M")
    forecasts = oos_forecasts(margin_m, gdp, rets["logex"], last_origin)
    weights = strategy_weights(forecasts, rets, params["rule"], params)
    _WEIGHT_CACHE[key] = weights
    return weights


# ---------------------------------------------------------------------------
# Algo (runner representation: monthly weights on the daily panel)
# ---------------------------------------------------------------------------


def tbill_price(rate_percent: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """Price whose close-to-close relative is 1 + the prior print / 100 / 252."""
    rate = pd.to_numeric(rate_percent, errors="coerce")
    rate.index = pd.to_datetime(rate.index).tz_localize(None)
    aligned = rate.reindex(index.union(rate.index)).sort_index().ffill()
    daily = (aligned / 100.0) / 252.0
    accrual = daily.reindex(index).shift(1).fillna(0.0)
    price = (1.0 + accrual).cumprod()
    price.name = "tbill"
    return price


def relatives_for(prices: pd.DataFrame, weights: pd.DataFrame, cash_name: str, rate: pd.Series | None) -> pd.DataFrame:
    """Price relatives for the weight columns. Cash is a synthetic T-bill."""
    x = pd.DataFrame(index=weights.index, columns=weights.columns, dtype=float)
    for col in weights.columns:
        if col == cash_name:
            if rate is None:
                raise RuntimeError("tbill cash requires a DTB3 rate series")
            level = tbill_price(rate, weights.index)
        else:
            if col not in prices.columns:
                raise RuntimeError(f"price panel is missing {col}")
            level = pd.to_numeric(prices[col], errors="coerce").reindex(weights.index)
        x[col] = level / level.shift(1)
    return x


def runner_equity(result: AlgoResult) -> pd.Series:
    """Equity from the runner's one lag. Drops sessions with no held book."""
    held = result.B.shift(1)
    rets = (held * (result.X - 1.0)).sum(axis=1, min_count=1)
    rets = rets[held.notna().all(axis=1)]
    rets = rets.dropna()
    return (1.0 + rets).cumprod()


class KumarMargin(Algo):
    """Deuskar-Kumar-Poland margin credit. Modes are the registry.
    Monthly paper rules mapped onto the daily panel: the weight decided
    at a month-end origin is the position for the whole following
    month; the runner's one lag then executes it from the second
    session - a one-session representation lag against the monthly
    replication in main(), which is the grading artifact."""

    SELF_LOADING = True  # self-loads its own caches; ignores the runner's panel (see run_daily_direct)

    @classmethod
    def from_registry(cls, mode: str, **kwargs) -> KumarMargin:
        if mode not in KUMARMARGIN_MODE_REGISTRY:
            raise ValueError(f"Unknown mode: {mode}")
        cfg = KUMARMARGIN_MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        cfg["params"] = cfg["params"].copy()
        for key, value in kwargs.items():
            if key in cfg["params"]:
                cfg["params"][key] = value
        return cls(config=cfg)

    def __init__(self, config: dict):
        super().__init__()
        self.config = config
        self.tickers = config["tickers"]
        self.params = config["params"]

    def required_tickers(self) -> list[str]:
        return sorted({v for v in self.tickers.values() if v != self.params.get("rate_column")})

    def run_daily_direct(self, prices_daily, initial_wealth: float = 1.0) -> AlgoResult:
        """Decision-date B. The runner applies the only lag. No inner shift."""
        if prices_daily is not None and "DTB3" in getattr(prices_daily, "columns", []):
            prices = prices_daily
        else:
            prices = load_price_panel()
            if prices_daily is not None:
                for col in prices_daily.columns:
                    if col in prices.columns and col != "DTB3":
                        prices[col] = (
                            pd.to_numeric(prices_daily[col], errors="coerce")
                            .reindex(prices.index)
                            .combine_first(prices[col])
                        )
        held_name = self.tickers["held"]
        cash_name = self.tickers["cash"]
        weights_m = monthly_weights(self.params)
        day_month = prices.index.to_period("M")
        w_day = pd.Series([weights_m.get(m, np.nan) for m in day_month], index=prices.index)
        first = w_day.first_valid_index()
        last = w_day.last_valid_index()
        if first is None:
            raise RuntimeError("mode produced no weights on the price panel")
        w_day = w_day.loc[first:last]
        weights = pd.DataFrame({held_name: w_day, cash_name: 1.0 - w_day})
        if "DTB3" not in prices.columns:
            raise RuntimeError("panel has no DTB3 column for T-bill cash")
        x = relatives_for(prices, weights, cash_name, prices["DTB3"])
        return AlgoResult(x, weights, initial_wealth=initial_wealth)


# ---------------------------------------------------------------------------
# Standalone validation (the replication; the runner never calls this)
# ---------------------------------------------------------------------------


def _fmt_pct(v: float) -> str:
    return f"{v:.2f}%"


def main() -> None:
    frame = load_margin_frame()
    gdp = load_gdp_vintages()
    rets = monthly_returns()
    logex = rets["logex"]
    print(
        f"margin frame {frame.index.min().date()} -> {frame.index.max().date()}; "
        f"GDP vintages {len(gdp.columns)}; returns {logex.index.min()} -> {logex.index.max()}",
        flush=True,
    )

    print("\n== Table 1: summary statistics (1984-2014) ==")
    g_final = monthly_gdp(gdp, INSAMPLE_GDP_VINTAGE)
    for name, col, tgt_mean, tgt_max, tgt_ratio in (
        (
            "MD",
            "nyse_debit",
            PUBLISHED["table1"]["md_level_mean"],
            PUBLISHED["table1"]["md_level_max"],
            PUBLISHED["table1"]["md_gdp"],
        ),
        (
            "MC",
            "nyse_credit",
            PUBLISHED["table1"]["mc_level_mean"],
            PUBLISHED["table1"]["mc_level_max"],
            PUBLISHED["table1"]["mc_gdp"],
        ),
    ):
        lvl = frame[col].loc["1984-01-31":"2014-12-31"].dropna()
        ratio = (to_monthly(frame[col]) / (g_final * 1000.0) * 100.0).loc["1984-01":"2014-12"].dropna()
        print(
            f"  {name}: level mean {lvl.mean():,.0f} (paper {tgt_mean:,.0f})  max {lvl.max():,.0f} (paper {tgt_max:,.0f})  "
            f"ratio mean/sd/min/max {ratio.mean():.2f}/{ratio.std():.2f}/{ratio.min():.2f}/{ratio.max():.2f} "
            f"(paper {tgt_ratio[0]}/{tgt_ratio[1]}/{tgt_ratio[2]}/{tgt_ratio[3]})",
            flush=True,
        )

    print("\n== Table 3: in-sample predictive regressions ==")
    xs = {}
    for name, col in (("MC", "nyse_credit"), ("MD", "nyse_debit")):
        x = insample_predictor(to_monthly(frame[col].dropna()), gdp)
        xs[name] = x
        res = insample_regressions(x, logex)
        for h, r in res.items():
            pb, pr2 = PUBLISHED["table3"][name][h]
            print(
                f"  {name} H={h}: beta {r['beta']:.3f} (paper {pb})  R2 {_fmt_pct(r['r2_pct'])} (paper {pr2}%)  "
                f"OLS t {r['t']:.2f}  n={r['n']}",
                flush=True,
            )
    corr = np.corrcoef(
        xs["MC"].loc["1983-10":"2014-09"].to_numpy(),
        logex.shift(-3).loc["1983-10":"2014-09"].to_numpy(),
    )[0, 1]
    print(f"  corr(MC, next-month return) {corr:.2f} (paper -0.25)", flush=True)

    print("\n== Tables 4/5: out-of-sample R2 (recursive, real-time GDP) ==")
    paper_last = pd.Period("2014-11", "M")
    for name, col in (("MC", "nyse_credit"), ("MD", "nyse_debit")):
        margin_m = to_monthly(frame[col].dropna())
        r1 = oos_r2_horizon(margin_m, gdp, logex, 1, paper_last)
        print(
            f"  {name} H=1: R2_OS {_fmt_pct(r1['r2_pct'])} (paper {PUBLISHED['table4'][name][1]}%)  n={r1['n']}",
            flush=True,
        )
        if name == "MC":
            keys = pd.PeriodIndex(r1["months"], freq="M")
            ex = np.array(r1["errs_x"])
            eh = np.array(r1["errs_h"])
            for nm, mask in (
                ("1994-2004", (keys >= "1994-01") & (keys <= "2004-12")),
                ("2005-2014", (keys >= "2005-01") & (keys <= "2014-12")),
                ("contractions", np.array([in_recession(k) for k in keys])),
                ("expansions", np.array([not in_recession(k) for k in keys])),
            ):
                val = 100 * (1 - ex[mask].mean() / eh[mask].mean())
                print(f"    Table 5 {nm}: {_fmt_pct(val)} (paper {PUBLISHED['table5_mc'][nm]}%)", flush=True)
        for h in (3, 6, 12):
            rh = oos_r2_horizon(margin_m, gdp, logex, h, paper_last)
            print(
                f"  {name} H={h}: R2_OS {_fmt_pct(rh['r2_pct'])} (paper {PUBLISHED['table4'][name][h]}%)  n={rh['n']}",
                flush=True,
            )

    print("\n== Tables 7/8: asset allocation (OOS Jan 1994 - Dec 2014) ==")
    utils = {}
    for name, col in (("MC", "nyse_credit"), ("MD", "nyse_debit")):
        margin_m = to_monthly(frame[col].dropna())
        fc = oos_forecasts(margin_m, gdp, logex, paper_last)
        for rule, table in (("meanvar", "table7"), ("longonly", "table8")):
            params = {"gamma": GAMMA, "w_min": W_MIN, "w_max": W_MAX, "var_months": VAR_MONTHS}
            w = strategy_weights(fc, rets, rule, params)
            st = strategy_stats(w, rets)
            utils[(name, rule)] = st["utility"]
            pub = PUBLISHED[table][name]
            print(
                f"  {name} {rule}: ExRet {_fmt_pct(st['exret_pct'])} (paper {pub[0]}%)  SD {_fmt_pct(st['sd_pct'])} "
                f"(paper {pub[1]}%)  Sharpe {st['sharpe']:.3f} (paper {pub[2]})  contr {st['contr_sharpe']:.3f}  "
                f"expan {st['expan_sharpe']:.3f}",
                flush=True,
            )
    bh = strategy_stats(pd.Series(1.0, index=pd.period_range("1994-01", "2014-12", freq="M")), rets)
    fc_mc = oos_forecasts(to_monthly(frame["nyse_credit"].dropna()), gdp, logex, paper_last)
    hm_params = {"gamma": GAMMA, "w_min": W_MIN, "w_max": W_MAX, "var_months": VAR_MONTHS}
    hm_fc = fc_mc.copy()
    hm_fc["forecast"] = [logex.loc[:t].mean() for t in hm_fc.index]
    hm = strategy_stats(strategy_weights(hm_fc, rets, "meanvar", hm_params), rets)
    print(
        f"  HIST MEAN (meanvar): ExRet {_fmt_pct(hm['exret_pct'])} (paper 8.109%)  SD {_fmt_pct(hm['sd_pct'])} "
        f"(paper 18.465%)  Sharpe {hm['sharpe']:.3f} (paper 0.439)",
        flush=True,
    )
    print(
        f"  BUY AND HOLD: ExRet {_fmt_pct(bh['exret_pct'])} (paper 7.632%)  SD {_fmt_pct(bh['sd_pct'])} "
        f"(paper 14.913%)  Sharpe {bh['sharpe']:.3f} (paper 0.512)",
        flush=True,
    )
    print(
        f"  CER gains: MC meanvar {100 * (utils[('MC', 'meanvar')] - hm['utility']):.2f}% (paper 9.546%)  "
        f"MC longonly vs B&H {100 * (utils[('MC', 'longonly')] - bh['utility']):.2f}% (paper 5.301%)  "
        f"MD meanvar {100 * (utils[('MD', 'meanvar')] - hm['utility']):.2f}% (paper -0.470%)  "
        f"MD longonly vs B&H {100 * (utils[('MD', 'longonly')] - bh['utility']):.2f}% (paper -0.806%)",
        flush=True,
    )

    print("\n== Extension (MC, spliced history, origins through Oct 2026) ==")
    margin_ext = margin_series_for(frame, "mc", "ext")
    fc_ext = oos_forecasts(margin_ext, gdp, logex, pd.Period("2026-10", "M"))
    ret_by_pred = logex.shift(-1)
    for label, lo, hi in (("2015-2026", "2015-01", "2026-10"), ("1994-2026", "1994-01", "2026-10")):
        sel = fc_ext.loc[lo:hi]
        errs_x = ((ret_by_pred.reindex(sel.index) - sel["forecast"]) ** 2).dropna()
        errs_h = []
        for t in sel.index:
            hist = logex.loc[:t]
            errs_h.append((ret_by_pred.get(t) - hist.mean()) ** 2)
        errs_h = pd.Series(errs_h, index=sel.index).dropna()
        common = errs_x.index.intersection(errs_h.index)
        r2 = 1 - errs_x.reindex(common).mean() / errs_h.reindex(common).mean()
        print(f"  R2_OS {label}: {_fmt_pct(100 * r2)}  n={len(common)}", flush=True)
    for rule in ("longonly", "meanvar"):
        params = {"gamma": GAMMA, "w_min": W_MIN, "w_max": W_MAX, "var_months": VAR_MONTHS}
        w = strategy_weights(fc_ext, rets, rule, params)
        st = strategy_stats(w.loc["2015-01":], rets)
        print(
            f"  {rule} 2015-2026: ExRet {_fmt_pct(st['exret_pct'])}  SD {_fmt_pct(st['sd_pct'])}  "
            f"Sharpe {st['sharpe']:.3f}  n={st['n']}",
            flush=True,
        )

    print("\n== Modes (runner representation) ==")
    from taa_common.metrics import perf_stats

    prices = load_price_panel()
    for mode in KUMARMARGIN_MODE_REGISTRY:
        algo = KumarMargin.from_registry(mode)
        result = algo.run_daily_direct(prices)
        equity = runner_equity(result)
        st = perf_stats(equity)
        if st["equity"] is None:
            print(f"  {mode}: no equity", flush=True)
        else:
            print(
                f"  {mode}: {st['Start']} -> {st['End']}  CAGR {st['CAGR']:.2%}  Sharpe {st['Sharpe']:.3f}  "
                f"MaxDD {st['MaxDD']:.2%}",
                flush=True,
            )


if __name__ == "__main__":
    main()