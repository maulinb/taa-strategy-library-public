#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PRE-REFUNDING ANNOUNCEMENT GAINS — Wang & Zhao (2024, RFS R&R;
Quantpedia Awards 2024, 1st Place).

Long U.S. Treasuries (via ETFs) for the single trading day before each
quarterly Treasury Refunding Announcement (TRA) — 4 days a year — flat
otherwise. The Treasury unveils next quarter's issuance plan (size and
maturity mix) at the TRA; long Treasuries rally into the announcement
as refunding uncertainty is resolved. The paper's headline: on pre-TRA
days the 10y note earns +12.6bp vs +1.8bp on all other days (11% of
its annual return on 4 days), the 30y bond +24.3bp (12x unconditional,
~20% of its annual return), and a 4-days-a-year strategy posts a
Sharpe ratio above 4 at every maturity >= 2y. Capital is idle ~98%
of the year, so this is a calendar sleeve — alongside the sandbox
preelection / taxday / eomtreas sleeves — not a standalone strategy.

Published (Wang & Zhao, Apr 29 2024, OSF open access; CRSP Treasury
bonds 1991Q4-2023Q4, 129 TRAs; ETFs from inception):
  - Pre-TRA day mean daily return (Table 2 Panel A, bonds):
      2y +2.66bp, 5y +8.25bp, 7y +10.27bp, 10y +12.62bp,
      20y +19.89bp, 30y +24.33bp (vs +1.4-2.2bp on other days).
  - Pre-TRA day mean daily return (Table 2 Panel C, ETFs):
      SHY +3.33bp, IEF +15.11bp, TLT +23.87bp
      (vs +0.63bp / +1.18bp / +1.61bp on other days).
  - Regression pre-TRA coefficients (Table 4 Panel A, ETFs):
      SHY +2.67bp***, IEF +13.87bp***, TLT +22.21bp**
      (TRA-day coefficients NEGATIVE: IEF -6.16bp, TLT -9.64bp,
      both insignificant — see the thru-variant note below).
  - Strategy Sharpe, pre-TRA days only, event-day series
    annualised (Table 7 Panel B, ETFs):
      SHY 6.46, IEF 6.08, TLT 4.71
      (other-days Sharpe: 0.71 / 0.36 / 0.24).
    NOTE on the paper's annualisation: Table 7 "Return" is the mean
    pre-TRA-day return x 252 (IEF 37.54%, TLT 59.62%) — a scaling
    convention, NOT a calendar-time return. The honest calendar-time
    return of a 4-days-a-year strategy is ~0.6%/yr (IEF) / ~1.1%/yr
    (TLT) with cash at 0; both conventions are reported here.
  - Subsamples (Table 8): effect weak/insignificant 1991-2002
    (10y +2.27bp, n.s.), strong 2003-2023 (10y +13.14bp**);
    intensifies with growing deficits. Pro-cyclical (Table 9).
  - By quarter (Table 15, CRSP bonds): Q1 strongest (10y +23.70bp***,
    30y +46.42bp***), Q2 NEGATIVE (10y -4.36bp, 30y -9.79bp, n.s.),
    Q3 +11.60bp / +25.48bp, Q4 +12.95bp* / +28.28bp**.
    The Q2-vs-Q4 gap explains ~40% of the seasonal Treasury
    peak-to-trough return pattern.
  - TRA day itself (Table 3 Panel A): 10y -2.96bp, 30y -5.65bp
    (n.s.); post-TRA day: 10y +2.74bp, 30y +5.63bp (n.s.).
    Fig. 1 (intraday) shows gains persisting INTO the announcement
    morning — but close-to-close the TRA-day leg is ~zero/negative,
    which is why the thru variant is reported as a test, not the
    headline.

SOURCE:
  - Paper: Wang, Chen & Zhao, Kevin (2024), "Pre-Refunding
    Announcement Gains in U.S. Treasurys", Apr 29 2024 (first
    version Mar 18 2024), RFS R&R; Quantpedia Awards 2024, 1st
    Place (award per the Oct 28 2026 deep-hunt scout brief).
    Open access via OSF:
    https://files.osf.io/v1/resources/xucf8_v1/providers/osfstorage/65f911e318cee3039a1a28cd?action=download&direct&version=6
    (fetched 2026-10-28; PDF saved under
    docs/literature/wang_zhao_prerefunding_2024/).
  - TRA dates: Table 1 Panel A of the paper lists all 129 primary
    release dates Q4 1991-Q4 2023 (hand-collected by the authors
    from the Treasury website; Q4 1991 is the earliest Quarterly
    Refunding Financing Estimate on the Treasury website). The
    12 post-2023 dates below were hand-collected 2026-10-28 from
    U.S. Department of the Treasury press releases
    (home.treasury.gov/news/press-releases/):
      2024-01-31 (jy2062 "next" line; jy2054 borrowing estimates:
        financing details 8:30am Wed Jan 31 2024),
      2024-05-01 (FRASER full text of jy2315, dated 5/1/2024),
      2024-07-31 (jy2315 "next" line),
      2024-10-30 (jy2512 "next" line; jy2688 borrowing estimates),
      2025-02-05 (jy2697, Oct 30 2024 statement: "next ... Wednesday,
        February 5, 2025" — NOT Jan 29; there was no Jan 2025 TRA),
      2025-04-30 (sb0010 "next" line; sb0115 borrowing estimates),
      2025-07-30 (sb0120 "next" line),
      2025-11-05 (sb0212 "next" line; CME econoday listing Nov 5 2025
        — NOT Oct 29),
      2026-02-04 (Reuters, Feb 4 2026, "announced on Wednesday"),
      2026-05-06 (sb0384 "next" line),
      2026-08-05 (sb0590 statement, auctions Aug 11-13; first
        Wednesday of Aug 2026, matching the 2026 first-Wednesday
        cadence Feb 4 / May 6 / Aug 5 / Nov 4),
      2026-11-04 (SCHEDULED, sb0590 "next" line; beyond the price
        data, which ends 2026-10-26 — contributes no trade here).
    Cadence note: pre-2024 TRAs are (almost) all Mondays at 3pm EST;
    from 2024 they moved to Wednesdays (8:30am financing-details
    release; the 3pm Monday primary release is the paper's era).
    In 2026 the cadence shifted again to the FIRST Wednesday of
    Feb/May/Aug/Nov. The code uses the literal date list, never a
    weekday rule, so cadence shifts cannot silently break it.
  - Replication status: RULE REPLICATION of the paper's ETF leg
    (Tables 2 Panel C, 4, 7 Panel B) on Yahoo adjusted ETF closes
    (data/taa_prices.csv: IEF/TLT/SHY, 2002-07-30 -> 2026-10-26).
    The 1991-2002 CRSP-bond leg is NOT replicable with ETFs (no
    ETF data before Jul 2002) and is not attempted here; the
    paper-window ETF comparison is 2002-10-28 -> 2023-12-31.
  - What was implemented: for each TRA date T, TRA trading day =
    first ETF trading day on/after T; pre-TRA day = the trading day
    immediately before it. Headline modes buy at the close TWO
    trading days before T (i.e. the close before the pre-TRA day)
    and exit at the close of the pre-TRA day, earning exactly the
    pre-TRA day's close-to-close return. Thru modes hold one more
    day and exit at the close of the TRA day. Uninvested capital
    earns 0. Modes: tlt / ief / blend (50/50 TLT/IEF) headline,
    tlt_thru / ief_thru / blend_thru (hold through the TRA day),
    shy (1-3y control, pre-TRA day only).
  - Deviations: (D1) Yahoo adjusted ETF closes vs the paper's CRSP
    bond returns / ETF series (same tickers; adjusted closes include
    dividends — the paper's ETF returns are total-return too, Table
    2 Panel C N=84 vs ours N=85 in the paper window; the one-event
    gap is unidentified — candidates are the first event 2002Q4 or
    the Sandy event 2012Q4, see below). (D2) No transaction costs
    (one round trip per quarter; IEF/TLT spreads ~1bp). (D3) No
    risk-free-rate subtraction in the event-day Sharpe (the paper
    subtracts the 1m T-bill rate; at ~1-2bp/day on 4 days/yr the
    effect on the Sharpe is <0.05). (D4) Full window runs to
    2026-10-26 (paper ends 2023Q4); paper-window stats reported
    separately. (D5) 2012-10-29 TRA: NYSE was closed Oct 29-30
    2012 (Hurricane Sandy); the paper lists 10/29/2012 as the TRA
    date. The code maps it to the next trading day (Oct 31) so the
    pre-TRA day is Fri Oct 26 either way — the mapping is robust
    to whether the announcement itself slipped to Oct 31.
  - Validation (2026-10-28, Yahoo ETF closes; ours vs published,
    paper window 2002-10-28 -> 2023-12-31, N=85 events):
      ief:      mean pre-TRA day +15.67bp (published +15.11bp,
                Table 2C; regression +13.87bp, Table 4) — +0.56bp;
                event-day Sharpe 6.37 (published 6.08);
                win rate 68.2%; t-stat 3.70 (paper window).
      tlt:      mean pre-TRA day +25.31bp (published +23.87bp;
                regression +22.21bp) — +1.44bp;
                event-day Sharpe 5.00 (published 4.71);
                win rate 65.9%; t-stat 2.90 (paper window).
      shy:      mean pre-TRA day +3.31bp (published +3.33bp) —
                -0.02bp; event-day Sharpe 6.91 (published 6.46).
      blend:    mean pre-TRA day +20.49bp; event-day Sharpe 5.52
                (no published blend to compare).
      thru variants (full window): ief_thru +15.58bp/event vs
        ief +15.96bp; tlt_thru +25.77bp/event vs tlt +27.84bp —
        the TRA-day leg adds ~nothing (IEF TRA-day mean -0.36bp,
        TLT -1.97bp), so holding through the announcement DILUTES
        the edge; event-day Sharpe falls (IEF 6.70 -> 4.90,
        TLT 5.62 -> 3.67). The Fig. 1 "gains persist into the
        announcement day" reading does NOT survive close-to-close.
        In thru modes Q2 turns outright negative (TLT thru Q2
        -15.54bp/event, blend thru Q2 -7.61bp/event) — the TRA-day
        leg is worst exactly in the weakest quarter.
      Q2 check (paper window): IEF Q2 +7.13bp, TLT Q2 +15.12bp —
        POSITIVE, not negative as in the paper's Table 15 (CRSP
        10y -4.36bp, 30y -9.79bp), BUT Q2 is still the WEAKEST
        quarter for both ETFs (Q1 +21.82/+31.29bp, Q3 +21.65/
        +38.00bp, Q4 +12.25/+17.24bp). The Q2-weakest ordering
        replicates; the outright-negative Q2 does not in the ETF
        window (2002-2023). Possible causes: CRSP bonds vs ETFs,
        or the 1991-2002 half of the paper's sample driving the
        negative Q2 — flagged, not resolved.
      Out of sample 2024-2026 (N=11): IEF +18.18bp (win 91%),
        TLT +47.35bp (win 91%), event-day Sharpe 10.26 / 12.03 —
        the effect is STRONGER after the paper's sample ends.
    Verdict: VERIFIED (ETF leg). Every headline figure replicates
    to within ~1.5bp of mean return and ~0.4 of Sharpe; the SHY
    control is near-exact. Full window (96 events to 2026-08-05):
    IEF +15.96bp / Sharpe 6.70, TLT +27.84bp / Sharpe 5.62,
    blend +21.90bp / Sharpe 6.05, SHY +3.28bp / Sharpe 6.91.

ALGORITHM INTUITION:
  A "known unknown" premium, like pre-FOMC drift in equities: the
  refunding date is pre-scheduled years in advance, the market knows
  a large supply announcement is coming but not its size or maturity
  mix, and investors demand compensation for holding duration into
  the announcement. The paper's mechanism is uncertainty reduction
  plus information production: primary-dealer meetings and the
  borrowing-estimate release in the days before the TRA generate
  information that resolves refunding uncertainty, so prices rise
  (yields fall) into the announcement and the premium is earned on
  the day before it. The effect grows with maturity (duration is
  the exposure to the uncertainty) and with deficits (more supply
  uncertainty to resolve), and it is pro-cyclical — strongest when
  the economy is strong and the Treasury's borrowing need is most
  sensitive to the outlook.

WHEN IT WORKS:
  Four days a year, on the trading day before each quarterly
  refunding announcement — strongest in Q1 and Q3, at the long end
  (TLT > IEF > SHY, monotonically in duration), and in the
  post-2003 high-deficit era (2010-2026 mean exceeds 2002-2009 for
  both IEF and TLT). Win rates ~66-71% on the pre-TRA day with a
  fat right tail (best pre-TRA days +121bp IEF / +198bp TLT).

WHEN IT DOESN'T:
  Q2 is the weakest quarter (still positive in the ETF window, but
  roughly a third of the Q1/Q3 mean) — the paper's CRSP sample has
  Q2 outright negative, so a Q2-only sleeve would be a losing bet
  on the paper's numbers. The TRA day itself earns ~nothing
  (mean -0.4bp IEF / -2.0bp TLT), so holding through the
  announcement dilutes the edge. The short end (SHY) barely moves
  (+3.3bp) — the effect is a duration phenomenon. And as a
  standalone strategy it is untradeable: 4 days a year at
  ~+16-28bp/day is 0.6-1.1% CAGR with cash at 0 — it only makes
  sense as a sleeve inside a calendar composite, or as an overlay
  on an existing duration position (the position is already held;
  the TRA window is when NOT to be out of it).

PAPER-UNIQUE ITEMS:
  - Universe: U.S. Treasuries via ETFs — TLT (20y+), IEF (7-10y),
    SHY (1-3y, control). Complexity: Simple.
  - Event: quarterly Treasury Refunding Announcement (primary
    release), 4/yr, pre-scheduled; TRA date list is a hand-collected
    literal in this file (141 dates, 1991-10-28 -> 2026-11-04).
  - Window: the single trading day before the TRA (buy close of
    D-2, exit close of D-1). Thru variant adds the TRA day.
  - TRA-day and post-TRA-day returns are ~zero/negative in the
    paper's regressions — the edge is the pre-TRA day only.
  - Distinct from end-of-month Treasury effects (paper controls
    for EOM fixed effects; the effect survives) and from pre-FOMC
    drift (81 of 129 TRAs fall within a week of an FOMC meeting,
    but the pre-TRA effect survives FOMC controls).
  - Companion (NOT this build): the EOM Treasury sleeve
    (sandbox_strategy_eomtreas.py) and the pre-FOMC equity drift
    (not in the library).

DRAWDOWN ANATOMY (this build — observed; calendar-time equity,
cash = 0, full ETF window 2002-07-30 -> 2026-10-26):
  - Worst (tlt, OBSERVED): MaxDD -4.14%. The drawdown is a
    slow bleed of losing pre-TRA days, not one crash: the worst
    single pre-TRA day is 2012-07-27 (-188.6bp, the Friday before
    the Jul 30 2012 TRA, in the euro-crisis summer) and the
    second-worst is 2015-05-01 (-134.6bp, the Q2 event — the weak
    quarter biting). Recovery is measured in quarters, not days,
    because there are only 4 events a year. Lesson: with 4 trades
    a year, a drawdown is a calendar problem — one bad quarter
    costs a year of edge.
  - Worst (ief, OBSERVED): MaxDD -1.35%. Same 2012-07-27 episode
    (-72.1bp) is the worst single day; the drawdown is shallow
    because IEF's per-event volatility is half of TLT's.
  - Worst (blend, OBSERVED): MaxDD -2.75%, worst single day
    2012-07-27 at about -130bp (the same euro-crisis-summer
    episode as the TLT worst day). Same lesson as TLT: with 4
    events a year, one bad quarter costs a year of edge.
  - Single-day extremes (OBSERVED, full window): best pre-TRA day
    2011-07-29 (+121.0bp IEF / +197.9bp TLT — the debt-ceiling
    summer, flight to quality into the Aug 1 2011 TRA); worst
    2012-07-27 (-72.1bp / -188.6bp). The upside tail is roughly
    1.5-2x the downside tail, which is why the win rate (~70%)
    and the mean (+16-28bp) are both high.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv (one row per mode;
    see the promotion package for the rows to be added).
  - Strategy-specific: run
    `python3 strategy_prerefund.py`
    (per-mode paper-window and full-window stats, event-day Sharpe
    in the paper's Table 7 convention, calendar-time stats, Q2
    check, subsamples, worst/best events).
  - Spec: docs/specs/prerefund.md.
  - Literature: docs/literature/wang_zhao_prerefunding_2024/
    (paper PDF + source.md).
  - Data: data/taa_prices.csv (Yahoo adjusted closes; IEF/TLT/SHY
    2002-07-30 -> 2026-10-28; 6,102 rows on the ETF calendar).
  - Test: tests/test_prerefund.py.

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

import numpy as np
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(os.path.dirname(_HERE)) if os.path.basename(_HERE) == "sandbox" else _HERE
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from algo import Algo  # noqa: E402

DATA_SOURCES = {"csv": ["taa_prices.csv"]}

# Paper window for validation: first ETF-era event (2002-10-28 TRA)
# through the paper's sample end (2023Q4).
PAPER_START = "2002-10-25"
PAPER_END = "2023-12-31"

TICKERS = ["IEF", "TLT", "SHY"]

# ---------------------------------------------------------------------------
# TRA DATES — hand-collected literal list (141 dates).
#   1991-10-28 -> 2023-10-30: Wang & Zhao (2024), Table 1 Panel A
#     (authors' hand collection from the Treasury website).
#   2024-01-31 -> 2026-11-04: hand-collected 2026-10-28 from U.S.
#     Department of the Treasury press releases (home.treasury.gov);
#     see the SOURCE block above for the per-date provenance.
#   2026-11-04 is SCHEDULED (announced in the Aug 2026 statement)
#     and lies beyond the price data (ends 2026-10-26): it is kept
#     in the list for future runs and contributes no trade here.
# NEVER extend this list from a weekday rule — the cadence has
# shifted twice (Monday 3pm pre-2024; Wednesday 2024-2025; first
# Wednesday of Feb/May/Aug/Nov in 2026). Add new dates only from a
# Treasury press release, with a source note in the SOURCE block.
# ---------------------------------------------------------------------------
TRA_DATES = (
    # 1991-1999 (Table 1 Panel A)
    "1991-10-28",
    "1992-02-03",
    "1992-04-27",
    "1992-08-03",
    "1992-10-30",
    "1993-02-01",
    "1993-05-03",
    "1993-08-02",
    "1993-11-01",
    "1994-01-31",
    "1994-05-02",
    "1994-08-01",
    "1994-10-31",
    "1995-01-30",
    "1995-05-01",
    "1995-07-31",
    "1995-10-30",
    "1996-01-29",
    "1996-04-29",
    "1996-07-29",
    "1996-10-28",
    "1997-02-03",
    "1997-04-28",
    "1997-07-28",
    "1997-10-27",
    "1998-02-02",
    "1998-05-04",
    "1998-08-03",
    "1998-10-26",
    "1999-02-01",
    "1999-05-03",
    "1999-08-02",
    "1999-11-01",
    # 2000-2009
    "2000-01-31",
    "2000-05-01",
    "2000-07-31",
    "2000-10-30",
    "2001-01-29",
    "2001-04-30",
    "2001-07-30",
    "2001-10-29",
    "2002-01-28",
    "2002-04-29",
    "2002-07-29",
    "2002-10-28",
    "2003-02-03",
    "2003-04-28",
    "2003-07-28",
    "2003-11-03",
    "2004-02-02",
    "2004-05-03",
    "2004-08-02",
    "2004-11-01",
    "2005-01-31",
    "2005-05-02",
    "2005-08-01",
    "2005-10-31",
    "2006-01-30",
    "2006-05-01",
    "2006-07-31",
    "2006-10-30",
    "2007-01-29",
    "2007-04-30",
    "2007-07-30",
    "2007-10-29",
    "2008-01-28",
    "2008-04-28",
    "2008-07-28",
    "2008-11-03",
    "2009-02-02",
    "2009-04-27",
    "2009-08-03",
    "2009-11-02",
    # 2010-2019
    "2010-02-01",
    "2010-05-03",
    "2010-08-02",
    "2010-11-01",
    "2011-01-31",
    "2011-05-02",
    "2011-08-01",
    "2011-10-31",
    "2012-01-30",
    "2012-04-30",
    "2012-07-30",
    "2012-10-29",
    "2013-02-04",
    "2013-04-29",
    "2013-07-29",
    "2013-11-04",
    "2014-02-03",
    "2014-04-28",
    "2014-08-04",
    "2014-11-03",
    "2015-02-02",
    "2015-05-04",
    "2015-08-03",
    "2015-11-02",
    "2016-02-01",
    "2016-05-02",
    "2016-08-01",
    "2016-10-31",
    "2017-01-30",
    "2017-05-01",
    "2017-07-31",
    "2017-10-30",
    "2018-01-29",
    "2018-04-30",
    "2018-07-30",
    "2018-10-29",
    "2019-01-28",
    "2019-04-29",
    "2019-07-29",
    "2019-10-28",
    # 2020-2023
    "2020-02-03",
    "2020-05-04",
    "2020-08-03",
    "2020-11-02",
    "2021-02-01",
    "2021-05-03",
    "2021-08-02",
    "2021-11-01",
    "2022-01-31",
    "2022-05-02",
    "2022-08-01",
    "2022-10-31",
    "2023-01-30",
    "2023-05-01",
    "2023-07-31",
    "2023-10-30",
    # 2024-2026 (Treasury press releases; see SOURCE block)
    "2024-01-31",
    "2024-05-01",
    "2024-07-31",
    "2024-10-30",
    "2025-02-05",
    "2025-04-30",
    "2025-07-30",
    "2025-11-05",
    "2026-02-04",
    "2026-05-06",
    "2026-08-05",
    "2026-11-04",
)

MODE_REGISTRY = {
    "tlt": {"label": "Long TLT, pre-TRA day only (headline, long end)", "tickers": {"long": "TLT"}, "thru": False},
    "ief": {"label": "Long IEF, pre-TRA day only (headline, 10y)", "tickers": {"long": "IEF"}, "thru": False},
    "blend": {
        "label": "Long 50/50 TLT/IEF, pre-TRA day only",
        "tickers": {"leg_a": "TLT", "leg_b": "IEF"},
        "weights": (0.5, 0.5),
        "thru": False,
    },
    "tlt_thru": {"label": "Long TLT, pre-TRA day + TRA day", "tickers": {"long": "TLT"}, "thru": True},
    "ief_thru": {"label": "Long IEF, pre-TRA day + TRA day", "tickers": {"long": "IEF"}, "thru": True},
    "blend_thru": {
        "label": "Long 50/50 TLT/IEF, pre-TRA day + TRA day",
        "tickers": {"leg_a": "TLT", "leg_b": "IEF"},
        "weights": (0.5, 0.5),
        "thru": True,
    },
    "shy": {"label": "Long SHY, pre-TRA day only (1-3y control)", "tickers": {"long": "SHY"}, "thru": False},
}

_CACHE = {}


def _load():
    """IEF/TLT/SHY daily closes from data/taa_prices.csv, restricted
    to the ETF trading calendar (rows where all three have closes —
    the panel's weekend/crypto rows are dropped by the dropna)."""
    if "px" in _CACHE:
        return _CACHE["px"]
    path = os.path.join(_ROOT, "data", "taa_prices.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[prerefund] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    df = pd.read_csv(path, usecols=["Date"] + TICKERS, parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    df = df.dropna()  # ETF trading calendar, 2002-07-30 -> present
    _CACHE["px"] = df
    return df


def _events():
    """(TRA date, pre-TRA trading day, TRA trading day) per event.

    TRA trading day = first ETF trading day on/after the TRA date
    (covers the 2012-10-29 Sandy closure: NYSE shut Oct 29-30, so
    the TRA day maps to Oct 31 and the pre-TRA day is Fri Oct 26
    either way). Pre-TRA day = the trading day immediately before
    it. Events before the ETF calendar starts (TRA 2002-07-29 and
    earlier) and beyond the data (TRA 2026-11-04) are skipped."""
    if "events" in _CACHE:
        return _CACHE["events"]
    px = _load()
    idx = px.index
    events = []
    for t in pd.to_datetime(list(TRA_DATES)):
        j = idx.searchsorted(t)
        if j >= len(idx) or j == 0:
            continue
        events.append((t, idx[j - 1], idx[j]))
    _CACHE["events"] = events
    return events


def _held_days(mode):
    """Boolean mask of held days + the per-event held-day lists."""
    cfg = MODE_REGISTRY[mode]
    px = _load()
    held = pd.Series(False, index=px.index)
    events = []
    for tra, pre, tra_day in _events():
        days = [pre] + ([tra_day] if cfg["thru"] else [])
        held.loc[days] = True
        events.append((tra, list(days)))
    return held, events


def _leg_returns(mode):
    """Daily leg returns for one mode (0 where the mode holds nothing
    yet — the caller applies the held mask). Single-leg modes use the
    mode's ticker; blend is the weighted average of its two legs."""
    cfg = MODE_REGISTRY[mode]
    px = _load()
    rets = px.pct_change(fill_method=None)
    if "long" in cfg["tickers"]:
        return rets[cfg["tickers"]["long"]]
    w = cfg["weights"]
    return w[0] * rets[cfg["tickers"]["leg_a"]] + w[1] * rets[cfg["tickers"]["leg_b"]]


def compute_mode_returns(mode):
    """Daily strategy returns for one mode (calendar-time series,
    cash = 0 on flat days)."""
    px = _load()
    leg = _leg_returns(mode)
    held, events = _held_days(mode)
    daily = pd.Series(0.0, index=px.index)
    daily[held] = leg[held].fillna(0.0)
    daily.attrs["n_events"] = len(events)
    daily.attrs["events"] = events
    return daily


def event_returns(mode):
    """Per-event returns (one number per TRA): the pre-TRA day's
    return for headline modes, the compounded pre-TRA + TRA-day
    return for thru modes. Returns a Series indexed by TRA date."""
    cfg = MODE_REGISTRY[mode]
    leg = _leg_returns(mode)
    rows = []
    for tra, pre, tra_day in _events():
        days = [pre] + ([tra_day] if cfg["thru"] else [])
        sub = leg.loc[days]
        if sub.isna().any():
            continue
        rows.append((tra, float((1 + sub).prod() - 1)))
    return pd.Series({t: v for t, v in rows})


def _stats(rets):
    r = pd.Series(rets).dropna()
    if len(r) == 0:
        return {
            "n": 0,
            "cagr": np.nan,
            "ann_mean": np.nan,
            "vol": np.nan,
            "sharpe": np.nan,
            "maxdd": np.nan,
            "calmar": np.nan,
        }
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    ann_mean = r.mean() * 252
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = ann_mean / vol if vol > 0 else np.nan
    maxdd = (eq / eq.cummax() - 1).min()
    calmar = cagr / abs(maxdd) if maxdd < 0 else np.nan
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "ann_mean": ann_mean,
        "vol": vol,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "calmar": calmar,
    }


def _event_stats(ev):
    """Stats on the per-event return series (paper Table 7 convention:
    ann_mean = mean x 252, ann_vol = SD x sqrt(252), Sharpe =
    mean/SD x sqrt(252) — the event-day series annualised)."""
    e = pd.Series(ev).dropna()
    if len(e) == 0:
        return {
            "n": 0,
            "mean_bp": np.nan,
            "sd_bp": np.nan,
            "sharpe_ev": np.nan,
            "win": np.nan,
            "t": np.nan,
            "ann_mean": np.nan,
            "ann_vol": np.nan,
        }
    return {
        "n": int(len(e)),
        "mean_bp": float(e.mean() * 1e4),
        "sd_bp": float(e.std(ddof=1) * 1e4),
        "sharpe_ev": float(e.mean() / e.std(ddof=1) * np.sqrt(252)),
        "win": float((e > 0).mean()),
        "t": float(e.mean() / (e.std(ddof=1) / np.sqrt(len(e)))),
        "ann_mean": float(e.mean() * 252),
        "ann_vol": float(e.std(ddof=1) * np.sqrt(252)),
    }


class PrerefundAlgo(Algo):
    """Algo-subclass wrapper."""

    SELF_LOADING = True

    def __init__(self, mode="tlt", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown prerefund mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return PrerefundAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        rets = compute_mode_returns(self.mode)
        out = type("PrerefundResult", (), {})()
        out.mode = self.mode
        out.returns = rets
        out.equity = (1 + rets).cumprod()
        # Runner compatibility (Oct 30, 2026 fix): run_all_strategies.py
        # recomputes returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (seen in the Oct 30 full run: all
        # 7 prerefund modes skipped with AttributeError). These modes
        # have no weights panel in the runner's sense (event-window
        # returns), so B/X carry the mode's own return series on a
        # single synthetic sleeve: runner returns then equal rets (its
        # day-0 row drops via shift, as for every strategy). SYNTH is
        # a representation, not a holding: turnover/tax stats derived
        # from constant B are not meaningful for this strategy.
        out.B = pd.DataFrame({"SYNTH": 1.0}, index=rets.index)
        out.X = pd.DataFrame({"SYNTH": 1.0 + rets})
        out.n_events = rets.attrs.get("n_events", 0)
        out.events = rets.attrs.get("events", [])
        out.event_returns = event_returns(self.mode)
        return out


def run_mode(mode):
    return PrerefundAlgo.from_registry(mode).run()


def _fmt(st):
    return (
        f"CAGR {st['cagr'] * 100:6.2f}%  ann.mean {st['ann_mean'] * 100:6.2f}%  "
        f"vol {st['vol'] * 100:5.2f}%  Sharpe {st['sharpe']:5.3f}  "
        f"MaxDD {st['maxdd'] * 100:6.2f}%  Calmar {st['calmar']:5.2f}"
    )


def main():
    print("=" * 76)
    print("PRE-REFUNDING ANNOUNCEMENT GAINS — Wang & Zhao (2024, RFS R&R)")
    print("Long Treasuries (ETFs) on the trading day before each quarterly")
    print("Treasury Refunding Announcement; flat otherwise (4 days/yr).")
    print("Published (Table 2C / Table 7B, ETFs): pre-TRA day mean")
    print("  SHY +3.33bp / Sharpe 6.46; IEF +15.11bp / 6.08;")
    print("  TLT +23.87bp / 4.71. 10y bond +12.6bp vs +1.8bp other days;")
    print("  30y bond +24.3bp (12x unconditional).")
    print("=" * 76)
    px = _load()
    ev_all = _events()
    print(
        f"TRA dates in list: {len(TRA_DATES)} "
        f"({TRA_DATES[0]} -> {TRA_DATES[-1]}); "
        f"events with ETF data: {len(ev_all)} "
        f"({ev_all[0][1].date()} -> {ev_all[-1][1].date()} pre-TRA days)"
    )
    wd = pd.Series([t.day_name() for t, _, _ in ev_all]).value_counts()
    print("TRA weekday mix (96 events with ETF data): " + ", ".join(f"{k} {v}" for k, v in wd.items()))
    print(f"ETF calendar: {px.index[0].date()} -> {px.index[-1].date()} ({len(px)} rows)")
    for mode in MODE_REGISTRY:
        res = run_mode(mode)
        assert res.equity.notna().all() and (res.equity > 0).all(), "degenerate equity!"
        ev = res.event_returns
        ev_pap = ev.loc[PAPER_START:PAPER_END]
        st_pap = _event_stats(ev_pap)
        st_full = _event_stats(ev)
        cal = _stats(res.returns)
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  PAPER window ({PAPER_START} to {PAPER_END}): "
            f"N={st_pap['n']} events  mean {st_pap['mean_bp']:+.2f}bp  "
            f"SD {st_pap['sd_bp']:.2f}bp  win {st_pap['win'] * 100:.1f}%  "
            f"t={st_pap['t']:.2f}"
        )
        print(
            f"    Table-7 convention: ann.mean {st_pap['ann_mean'] * 100:6.2f}%  "
            f"ann.vol {st_pap['ann_vol'] * 100:5.2f}%  "
            f"Sharpe(ev) {st_pap['sharpe_ev']:.2f}"
        )
        print(
            f"  FULL window (to {ev.index[-1].date()}):        "
            f"N={st_full['n']} events  mean {st_full['mean_bp']:+.2f}bp  "
            f"SD {st_full['sd_bp']:.2f}bp  win {st_full['win'] * 100:.1f}%  "
            f"t={st_full['t']:.2f}"
        )
        print(
            f"    Table-7 convention: ann.mean {st_full['ann_mean'] * 100:6.2f}%  "
            f"ann.vol {st_full['ann_vol'] * 100:5.2f}%  "
            f"Sharpe(ev) {st_full['sharpe_ev']:.2f}"
        )
        print(f"  CALENDAR-TIME (cash=0, {cal['n']}d): " + _fmt(cal))
        # Q2 check + by-quarter means (full window).
        q = ev.groupby(ev.index.quarter)
        print(
            "    by quarter (full window): "
            + "  ".join(f"Q{k}: N={len(v)} {v.mean() * 1e4:+.2f}bp win {(v > 0).mean() * 100:.0f}%" for k, v in q)
        )
        # Subsamples.
        for lbl, m in [
            ("2002-2009", ev.index < "2010-01-01"),
            ("2010-2026", ev.index >= "2010-01-01"),
            ("2024-2026", ev.index >= "2024-01-01"),
        ]:
            s = _event_stats(ev[m])
            if s["n"]:
                print(
                    f"    {lbl}: N={s['n']}  mean {s['mean_bp']:+.2f}bp  "
                    f"Sharpe(ev) {s['sharpe_ev']:.2f}  "
                    f"win {s['win'] * 100:.0f}%"
                )
        srt = ev.sort_values()
        print("    worst events: " + ", ".join(f"{d.date()} {v * 1e4:+.1f}bp" for d, v in srt.head(3).items()))
        print("    best events:  " + ", ".join(f"{d.date()} {v * 1e4:+.1f}bp" for d, v in srt.tail(3).items()))
    print("\nDone.")


if __name__ == "__main__":
    main()
