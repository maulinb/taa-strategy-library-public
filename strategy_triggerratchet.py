#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TRIGGER RATCHET — Zack Hughes's rule, independently re-tested by BestFolio
(blog, 2026-10-28).

A retirement overlay that does two things at once after a crash: it CUTS
spending and it BUYS more risk. Watch the S&P 500 against its recent high.
At -20% the two small sleeves (3x growth, US small value) double from 5%
to 10% each; at -40% they double again to 20% each. The sleeves are topped
back up to target every quarter while the trigger is on and are never
trimmed while it is on. Everything returns to base weights at a new S&P 500
high, or after 7 years, whichever comes first. Spending (retirement overlay)
is 7% of starting value per year, inflation-adjusted, cut to 5% at -20%
and 4% at -40%, back to 7% at a new high.

SOURCE:
  - BestFolio blog, "Buying leverage after a crash: a retiree's rule,
    tested back to 1928", published 2026-10-28, rules as of 2026-10-25.
    https://bestfolio.app/blog/trigger-ratchet-leverage-after-a-crash
    (read in full 2026-10-28; page text captured in
    docs/literature/web/bestfolio-trigger-ratchet/). Literature note:
    that folder holds page.md + source.md ONLY — no paper-page.pdf was
    captured, and source.md states so explicitly. PDF capture vs an
    explicit waiver is still open; do NOT treat this folder as having
    a paper-page.pdf.
  - Author of the rule: Zack Hughes (YouTube "Zack Going FIRE"), who sent
    BestFolio his code and data and asked for an independent test. BestFolio
    re-ran the rule in its own simulator on Hughes's data and stand-ins and
    reproduced his main result to within 0.04%, then swapped in its own
    data one fund at a time. Attribution is to Hughes (rule) and BestFolio
    (independent test), NOT to a paper — there is no paper behind this rule.
  - Replication status: FAITHFUL RECONSTRUCTION of the rule as stated in
    the article, applied to the article's SIMPLE BASE (54% S&P 500 / 36%
    US bonds / 5% 3x growth stocks / 5% US small value), NOT to Hughes's
    13-fund portfolio. BestFolio itself declined to add the 13-fund
    portfolio as a strategy (three-quarters of its funds launched in 2023,
    so most of its history is stand-in data) and tested the trigger on the
    simple base instead; this build follows that decision.
  - What was implemented: the trigger state machine (levels -20% / -40%,
    quarterly top-up, never-trim-while-on, exit at new high or 7 years,
    post-7-year reference = highest close of the previous 12 months),
    the spending leg (7% -> 5% -> 4%, inflation-adjusted, month-end
    withdrawals), daily cadence with the trade at the NEXT day's close,
    exactly as the article's methodology note states ("daily data, with
    the trade at the next day's close as in his rules. Withdrawals come
    out at month-ends").
  - Deviations / constructions (this build — all labelled):
    (D1) WINDOW: the article's headline window is 1928-2026. No daily
    repo data exists before 1980, and no daily S&P 500 total-return,
    bond, small-value or growth series exists before 1999-2002 at all.
    The primary (daily) modes therefore run 2002-07-30 (IEF inception,
    the last leg to exist) to 2026-10-28 on real ETFs plus ONE synthetic
    leg (see D3). The 1928-2026 figures are validated only through a
    separate MONTHLY long-history reconstruction (1953-04 to 2023-09,
    see D5), which is a monthly approximation of a daily rule and is
    reported as such — it is NOT the daily rule and must never be quoted
    as if it were.
    (D2) BONDS: the article says "US bonds" without a duration. The daily
    build uses IEF (7-10y Treasuries, the closest liquid in-panel proxy);
    the monthly reconstruction synthesises a constant-maturity 10y
    Treasury total return from the GS10 yield (see D5). Neither is the
    Bloomberg Aggregate; the choice is worth a few tenths of a point of
    CAGR either way and is labelled wherever results are quoted.
    (D3) 3x GROWTH SLEEVE, synthetic pre-2010: real TQQQ exists only
    from 2010-02-11. Before that the sleeve is SYNTHETIC: 3x the daily
    QQQ return minus 2x the ^IRX 13-week T-bill rate (borrowing on twice
    the sleeve's value, charged at the short rate of the time, exactly
    as the article charges its pre-1985 sleeve) minus a 0.95%/yr expense
    drag (TQQQ's expense ratio). A daily-reset 3x return is the correct
    construction for a daily-reset fund; what it cannot capture is
    TQQQ's realised tracking error / swap spreads. Labelled SYNTHETIC
    in every output. The article's own pre-1985 sleeve is also synthetic
    (3x a growth-stock index, borrowing at the short rate) — the same
    idea, a different growth index.
    (D4) EXECUTION FILL: "trade at the next day's close" is implemented
    literally — a target decided at close t is executed at close t+1,
    so it first earns the return of day t+2 (lag=2 in close-to-close
    terms). A lag=1 sensitivity (weights decided at close t earn day
    t+1's return, i.e. next-open approximation) is reported alongside.
    (D5) MONTHLY RECONSTRUCTION (validation-only, NOT a mode): S&P 500
    total return from Shiller (P + D, monthly, 1871-2023); small value =
    French SMALL HiBM; growth = French BIG LoBM; 3x sleeve = 3x BIG LoBM
    minus 2x TB3MS (borrowing at the short rate, no expense ratio —
    the article states no expense charge for its synthetic sleeve);
    bonds = constant-maturity 10y Treasury total return synthesised from
    GS10 as y/12 - 7.5*dy (duration 7.5, labelled SYNTHETIC); CPI from
    FRED CPIAUCSL (data/eqercarry_us_cpi.csv). Window 1953-04 (GS10
    starts) to 2023-09 (Shiller ends). Trigger checked at month-end
    closes, trades earn the NEXT month's return. Retirement starts
    quarterly 1954-01 to 1993-07 (30y each, 159 starts) vs the
    article's 276 starts 1928-1996. The 1929-1936 trigger episode —
    the largest driver of the published $45,641 — is OUTSIDE this
    window, so the monthly numbers below are a partial check, not a
    replication of the 1928 figure.
    (D6) WITHDRAWAL SALE MECHANICS: the article sells each withdrawal
    from whichever funds have grown above target first (M1 Finance
    behaviour). This build deducts the withdrawal from total equity at
    month-end and leaves weights unchanged (pro-rata sale). The
    difference is second-order for the portfolio value but means the
    sleeves are not mechanically trimmed by withdrawals here; labelled.
    (D7) REFERENCE HIGH: "recent high" is read as the running (expanding)
    maximum S&P 500 close since the last exit, frozen while the trigger
    is engaged; after a 7-year exit it is reset to the highest close of
    the previous 12 months, per the article. The article never states
    the non-7-year reference explicitly; expanding-max is the natural
    reading and reproduces the article's stated episode dates
    (1973-1980, 2001-2007, 2008-2013) in the monthly reconstruction.
  - Published numbers (article; no-withdrawal, 1928-2026, simple base):
    $1 -> $45,641 with trigger vs $9,891 without (60/40: $3,000).
    Retirement test (276 thirty-year retirements, quarterly starts
    1928-1996, $1M): 5%/yr success 93% with trigger vs 84% without
    (60/40: 78%; S&P 500: 80%); 4%/yr: 100% vs 100%; Zack's 7%->5%->4%
    rule: 85% vs 74%. Monte Carlo (shuffled 5-yr blocks): 78.8% vs
    66.7%. Costs: 1930-32 fall -84% with trigger vs -70% without.
    Japan 1990 falsification: at 3%/yr, 32% success with trigger vs
    77% without (44 thirty-year retirements, starts 1986-1996).
    January 2000 retiree, 5%/yr, on the 13-fund portfolio: $1.44M left
    at end-Sep 2026 on Hughes's data and stand-ins; $0 / 10 missed
    payments on BestFolio's corrected data (see corrections below).
  - The article's own corrections (disclosed FIRST in the article, at
    Hughes's request — carry them on any promotion):
    (C1) Covered-call fund modelled as 0.56xQQQ (wrong): real funds fall
    ~0.73-0.96x QQQ in down months (QYLD 0.73x, GPIQ 0.96x), not 0.56x.
    BestFolio's option model (hold Nasdaq-100, sell 1-month calls)
    returns 8.2%/yr vs QYLD's real 8.5%.
    (C2) TQQQ borrowing charged flat 1.5% (wrong): real short rates were
    5-6% in 2000 and 2006-07. Charging the actual short rate is the
    change that breaks the January 2000 retiree on corrected data.
    This build charges borrowing at the actual short rate everywhere
    (^IRX daily, TB3MS monthly) — the C2 correction is BUILT IN, and
    the C1 correction is moot here because the simple base holds no
    covered-call fund.
  - Validation (post-F1-fix build, 2026-10-29 — see main() output
    and WHERE TO FIND RESULTS): daily modes 2002-07-30 to 2026-10-28
    (6,101 rows, lag=2) trig_nowd 12.80% / 0.672 / -52.97% / $18.45
    vs base_nowd 14.74% / 0.642 / -61.42% / $27.89; trig_spend 7.83%
    / 0.672 / -57.15% / $6.20 vs base_spend 6.22% / 0.642 / -63.67%
    / $4.31 — the trigger UNDERPERFORMS the no-trigger base on this
    window on terminal wealth, because the no-trigger base's 5% LEV
    sleeve drifted to 68% of the portfolio by Nov 2021 on TQQQ's
    2010-2021 bull run, while the trigger's resets kept it near
    target; the trigger still cut MaxDD by ~8.5pp; monthly
    reconstruction 1953-05 to 2023-09 ($1 -> $4,187.96 with trigger
    vs $3,122.29 without; retirement 5%: 98.1% vs 73.0%; Zack rule:
    70.4% vs 48.4%; MC 95.0% vs 88.5%). The monthly reconstruction
    reproduces the article's trigger-episode dates (1973-1980,
    2001-2007, 2008-2013) and the direction of every published
    comparison, on a shorter window that excludes the 1929 episode;
    absolute $1-growth figures are NOT comparable to the published
    1928-2026 figures and are reported on their own window. The
    direction (trigger helps, by +25.1pp at 5% and +22.0pp on Zack's
    rule) matches the article; the 5% retirement rate on this window
    (98.1%) runs ABOVE the published 93% and Zack's rule (70.4%)
    still runs BELOW the published 85% — both gaps are window-mix
    effects (159 starts, 1954-1993, vs 276 starts, 1928-1996) plus
    the 10y-CMT bond proxy (duration 7.5, harsher than an aggregate
    bond fund in the 1970s rising-rate era), not a claim of beating
    the paper.
  - KNOWN DISCREPANCY — POST-F1 QUARTERLY TOP-UP FIX (2026-10-29):
    the quarterly top-up was changed from resetting BOTH sleeves to
    target whenever EITHER sleeve was below target, to a per-sleeve
    top-up only — raise a sleeve to target if below it, never trim a
    sleeve above target, funded pro-rata from SPY/IEF. The old code
    trimmed run-up sleeves at top-ups, contrary to the article's
    "topped back up to target if below it, never trimmed" rule.
    PAPER RESULT (article, simple base, no withdrawals, 1928-2026):
    $1 -> $45,641 with trigger vs $9,891 without; retirement (276
    thirty-year retirements, quarterly starts 1928-1996, $1M) 5%/yr
    93% vs 84%, Zack 85% vs 74%; Monte Carlo 78.8% vs 66.7%.
    GAP THAT REMAINS, AND WHY — DO NOT QUOTE $45,641 AS REPRODUCED:
    (i) Window: this harness has no 1928-1953 history and no
    1929-1936 trigger episode — the article's largest driver — so
    the monthly $4,187.96 (1953-2023) and the daily $18.45
    (2002-2026) are on different windows from $45,641 and are not
    comparable as levels. (ii) Daily-window LEV drift in the
    no-trigger control: its 5% sleeve drifted to ~68% by Nov 2021
    while the trigger's resets kept it near target, so the daily win
    is drawdown (-52.97% vs -61.42%), not terminal wealth ($18.45
    vs $27.89). (iii) Data and portfolio proxies: daily bonds are
    IEF (from its 2002 inception), the 3x sleeve is synthetic 3x
    QQQ - 2x ^IRX - 0.95%/yr before real TQQQ (2010-02-11), monthly
    bonds are a synthetic 10y CMT (duration 7.5) rather than the
    article's unspecified "US bonds", and withdrawals are deducted
    pro-rata from total equity rather than sold overweight-first.
    (iv) Cadence: the monthly harness is an approximation (month-end
    signals, next-month returns), not the daily rule. Direction
    matches the article on the monthly window (trigger beats
    no-trigger on $ growth, on 5% retirement success by +25.1pp,
    and on Zack by +22.0pp); the 5% retirement rate on this shorter
    window (98.1%) now runs ABOVE the published 93%, while Zack
    (70.4%) still runs below the published 85% — both gaps are
    window-mix effects (159 starts, 1954-1993, vs 276 starts,
    1928-1996), not a claim of beating the paper. Simple base only:
    Hughes's 13-fund portfolio was NOT built, per the promotion
    scope decision; the article's January 2000 13-fund figures
    ($1.44M on Hughes's data, $0 / 10 missed payments on corrected
    data) are therefore not this build's figures either.

ALGORITHM INTUITION:
  The trigger is a bet that a market that has fallen 20-40% comes back
  within about seven years, and that the recovery is where the money is
  made. It does not try to catch the bottom: it adds leverage AFTER the
  fall, in fixed steps, and then keeps topping the sleeves up as the
  market keeps falling — buying more risk exactly while prices are low.
  The quarterly top-up is the ratchet: each quarter the sleeves are
  restored to target if they have fallen below it, so a grinding bear
  market is met with repeated buying, not a single timed bet. The
  never-trim rule is the other half: while the trigger is on, a sleeve
  that has run up is left alone, so the recovery compounds at the
  elevated weight. The exit is symmetric in spirit but not in timing:
  a new high ends the episode immediately (the recovery has arrived),
  while the 7-year clock is the admission that this time the market
  did not come back. The spending cuts are the defensive twin: cutting
  the withdrawal rate from 7% to 5% to 4% while the portfolio is down
  stops the retiree selling the most shares at the lowest prices, which
  is the sequence-risk damage the leverage is trying to repair. The two
  legs agree with each other — spend less AND own more risk — which is
  why the rule's author calls it a ratchet rather than a hedge.

WHEN IT WORKS:
  Long US recoveries after deep falls — the canonical cases are the
  episodes the article shades: 1929-1936, 1937-1944, 1973-1980,
  2001-2007, 2008-2013. In each, the trigger bought leverage into the
  fall, held it through the bottom, and exited at the new high after
  the recovery had compounded at 2-4x the base sleeves' weight. It
  works when the fall is deep enough to trigger (-20% is a real bear,
  not a correction), the recovery arrives inside seven years, and the
  retiree can keep withdrawing at the cut rate without missing a
  payment while waiting. The 5%/yr retirement test is where it shows
  up most cleanly: 93% vs 84% success on the article's 276 starts.

WHEN IT DOESN'T:
  A market that falls and does not come back within seven years — Japan
  after 1990 is the article's falsification: the trigger stayed engaged
  almost without a break from 1990 to 2004, topping up each quarter
  into a market that kept falling, and at 3%/yr only 32% of retirements
  succeeded with the trigger vs 77% without; the trigger version never
  ended with more money. It also fails the retiree who cannot survive
  the depth: the simple base with the trigger fell 84% from April 1930
  to June 1932 (as far as the S&P 500 itself) vs 70% without it, and
  in the worst 4% retirement (October 1929 start) the portfolio dropped
  to 19% of its starting value after inflation before recovering. A
  fixed 5% withdrawal with no cuts from an October 1929 start ran out
  in both versions — and sooner with the trigger (116 missed payments
  vs 35). And the 7% starting rate is not safe even with the cuts: 15%
  of the article's retirements ran out under Zack's rule. The rule also
  does nothing in shallow markets: falls under -20% never engage it,
  so in a decade of -10% corrections it is just the base portfolio.

PAPER-UNIQUE ITEMS:
  - There is no paper. Source is a blog post (BestFolio, 2026-10-28)
    re-testing a YouTube retiree's rule (Zack Hughes). Attribution must
    say so on promotion.
  - Trigger levels: -20% (sleeves 5% -> 10%) and -40% (sleeves -> 20%),
    measured on the S&P 500 INDEX close vs its recent high (price
    index, not total return — the article uses "the S&P 500 index as
    the trigger").
  - Quarterly top-up of the two sleeves to target if below it; NEVER
    trimmed while the trigger is on. Other funds trimmed pro-rata to
    pay for sleeve increases.
  - Exit: new S&P 500 high OR 7 years from engagement, whichever first.
    After a 7-year exit, the next fall is measured from the highest
    close of the previous 12 months.
  - Spending: 7% of starting value per year, inflation-adjusted; 5% at
    -20%, 4% at -40%; back to 7% at a new high. Withdrawals at
    month-ends, sold from overweight funds first (D6: pro-rata here).
  - Simple base: 54% S&P 500 / 36% US bonds / 5% 3x growth / 5% US
    small value (a 60/40 with Zack's two small sleeves). The 3x sleeve
    before 1985 is 3x a growth-stock index, borrowing at the short rate.
  - Execution: DAILY rule — trade at the NEXT day's close (lag=2
    primary here). Do NOT convert to month-end signals.
  - What the article does NOT specify (all labelled INFERRED): the
    reference-high definition outside the 7-year case (expanding max
    here, D7); the bond duration for "US bonds" (IEF / 10y CMT here,
    D2); any periodic rebalancing of the base (none here — the base
    drifts and only trigger events reset weights).

DRAWDOWN ANATOMY (article-published + this build — observed):
  - Article-published: 1930-32, simple base with trigger -84% (April
    1930 to June 1932) vs -70% without — the trigger added leverage
    into a fall that kept falling for two more years, and the quarterly
    top-ups kept buying a market that lost a further ~60%. Mechanism:
    leverage ratchets UP into the decline while the exit (new high or
    7y) is years away. Lesson: the rule's worst case is a fall that is
    both deep AND long, not a fast crash.
  - Article-published: worst 4% retirement (October 1929 start) fell
    to 19% of starting value after inflation before recovering — the
    portfolio survived only because the 4% rate was low enough to
    outlast the drawdown.
  - Article-published: 13-fund portfolio, 2000-2003, -64% with trigger
    vs -54% without — same mechanism on the modern portfolio.
  - Article-published: Japan 1990 retiree at 3%/yr — first missed
    payment March 2004 with trigger vs February 2011 without; trigger
    engaged almost without a break 1990-2004 and again from 2008;
    from 1987 the rule triggered 7 times and 3 runs ended on the 7-year
    clock with no new high in between. Mechanism: quarterly top-ups
    into a secular bear — the ratchet only works if the market comes
    back. (Japan NOT re-run here: no Nikkei series in the repo — see
    WHERE TO FIND RESULTS.)
  - This build — observed (post-F1 fix; daily modes, 2002-07-30 to
    2026-10-28, 6,101 rows, lag=2 next-close fill; monthly
    reconstruction 1953-2023):
    DAILY trig_nowd 12.80% / 0.672 Sharpe / -52.97% MaxDD / $18.45
    per $1; base_nowd 14.74% / 0.642 / -61.42% / $27.89; trig_spend
    7.83% / 0.672 / -57.15% / $6.20 net of withdrawals (0 missed
    payments), base_spend 6.22% / 0.642 / -63.67% / $4.31 (0 missed);
    bench_6040 8.51% / 0.827 / -32.17% / $7.22.
    Worst daily drawdown, trigger version: peak 2007-10-31 to trough
    2009-03-09 (-52.97%) — the 2008-2013 engagement: L2 in July 2008,
    L3 (20% sleeves) in October 2008, five months before the low,
    quarterly top-ups through the decline, exit at the new high
    2013-03-28. Mechanism: leverage ratcheted up into the GFC decline
    and held through the bottom; the recovery then compounded at
    elevated weights until the March 2013 exit. Worst daily drawdown,
    no-trigger base: peak 2021-11-19 to trough 2022-10-14 (-61.42%) —
    NOT a trigger episode at all: the base's 5% LEV sleeve had drifted
    to 68% of the portfolio by Nov 2021 (TQQQ ~36x from Feb 2010),
    so the 2022 TQQQ -80% fall hit a portfolio that was mostly 3x
    Nasdaq by drift. Lesson: with no periodic rebalancing, the "5%
    sleeve" is 5% only right after a reset; the no-trigger base is a
    leveraged portfolio in disguise by the end of a long bull market,
    and the trigger's resets are what keep its LEV weight near target
    (10% at Nov 2021 vs 68% for the base). That drift is also why the
    trigger UNDERPERFORMS the base on the 2002-2026 window ($18.45 vs
    $27.89): the base kept a 68% TQQQ weight through the 2010-2021
    bull run. The trigger still cut MaxDD by ~8.5pp and beat the base
    on the spending leg ($6.20 vs $4.31 net of 7%->5%->4%
    withdrawals). Execution sensitivity is small here: lag=1
    next-open fill gives trig_nowd 12.73% / 0.666 / -52.83% / $18.20.
    MONTHLY reconstruction (1953-2023): $1 -> $4,187.96 with trigger
    vs $3,122.29 without (CAGR 12.57% vs 12.11%, MaxDD -44.14% vs
    -55.99%). The trigger's edge on this window is in drawdown and
    retirement success, not in matching the article's level (+34%
    terminal wealth vs the article's +361% over 1928-2026) — the
    missing 1929-1936 episode is the largest driver of the published
    gap and is outside the repo's data. Retirement success (159
    starts, 1954-1993): 4% 100% vs 94.3%; 5% 98.1% vs 73.0%; Zack
    70.4% vs 48.4%. Monte Carlo (shuffled 5-yr blocks, 200 paths):
    95.0% vs 88.5% at 5%. See KNOWN DISCREPANCY in SOURCE: the
    article's $45,641 headline is NOT reproduced, for the window,
    drift, proxy, and cadence reasons stated there.

WHERE TO FIND RESULTS:
  - Paper map: data/paper_algorithm_map.csv — row drafted for the
    parent to insert (status partial, NEVER verified; see KNOWN
    DISCREPANCY in SOURCE). The source is not a paper, so the row
    carries the web-source treatment.
  - Strategy-specific: run
    `python3 strategy_triggerratchet.py`
    (per-mode CAGR/Sharpe/MaxDD/$1 growth + trigger episodes +
    monthly 1953-2023 reconstruction with retirement success rates +
    block-shuffle Monte Carlo). Post-F1-fix numbers are in SOURCE
    above; do not quote the pre-fix 2026-10-26 numbers.
  - Spec: docs/specs/triggerratchet.md (post-F1-fix numbers and
    known-discrepancy annotation).
  - Literature: docs/literature/web/bestfolio-trigger-ratchet/
    (source.md + page text ONLY — no paper-page.pdf; PDF capture
    vs waiver still open, see SOURCE).
  - Data: data/taa_prices.csv (daily Yahoo adjusted closes; registered
    builder pull_taa_prices.py) for the daily modes; Shiller monthly
    (data/shiller_ie_monthly.parquet, to 2023-09), French 6-portfolio
    monthly (data/french_6port_2x3_monthly.parquet, to 2026-08), FRED
    GS10/TB3MS (data/fred_cache.csv, to 2026-09) and FRED CPIAUCSL
    (data/eqercarry_us_cpi.csv, to 2026-09) for the monthly
    reconstruction. No new cache files were created.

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
  DAILY-CADENCE FLAG: these are DAILY rules, a deliberate deviation
  from the library's month-end convention. Do NOT "fix" this by
  converting to month-end signals — that would be a different
  strategy. The monthly 1953-2023 reconstruction in this file is a
  VALIDATION HARNESS ONLY, for comparing against the article's
  1928-2026 figures on the only long-history data the repo holds; it
  is not a mode and its numbers must never be presented as the daily
  rule's results. If the library ever gains a daily-signal runner,
  this file's _run_daily_engine is the entry point.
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

# --- Rule parameters (article) ------------------------------------------------
TRIG_20 = -0.20  # first trigger: S&P 500 20% below recent high
TRIG_40 = -0.40  # second trigger: 40% below recent high
EXIT_YEARS = 7  # exit after 7 years even without a new high
TOPUP_QUARTERS = (3, 6, 9, 12)  # top-up checked at calendar quarter-ends
REF_WINDOW_12M = 252  # sessions in the 12-month reference window
SPEND_BASE, SPEND_20, SPEND_40 = 0.07, 0.05, 0.04  # Zack's spending rule

BASE_W = {"SPY": 0.54, "IEF": 0.36, "LEV": 0.05, "SV": 0.05}
LEVEL_W = {
    1: dict(BASE_W),
    2: {"SPY": 0.48, "IEF": 0.32, "LEV": 0.10, "SV": 0.10},
    3: {"SPY": 0.36, "IEF": 0.24, "LEV": 0.20, "SV": 0.20},
}
LEGS = ["SPY", "IEF", "LEV", "SV"]
SYNTH_EXPENSE = 0.0095  # TQQQ expense ratio, charged on the synthetic leg
BOND_DURATION = 7.5  # synthetic 10y CMT bond (monthly harness only)

START_DAILY = "2002-07-30"  # IEF inception — first day all daily legs trade
TQQQ_START = "2010-02-11"  # real TQQQ from here; synthetic 3x QQQ before

MODE_CONFIG = {
    "trig_nowd": {"trigger": True, "spend": False, "rebal_6040": False, "base": dict(BASE_W)},
    "trig_spend": {"trigger": True, "spend": True, "rebal_6040": False, "base": dict(BASE_W)},
    "base_nowd": {"trigger": False, "spend": False, "rebal_6040": False, "base": dict(BASE_W)},
    "base_spend": {"trigger": False, "spend": True, "rebal_6040": False, "base": dict(BASE_W)},
    "bench_6040": {
        "trigger": False,
        "spend": False,
        "rebal_6040": True,
        "base": {"SPY": 0.60, "IEF": 0.40, "LEV": 0.0, "SV": 0.0},
    },
}

MODE_REGISTRY = {
    "trig_nowd": {
        "label": "Trigger Ratchet on 54/36/5/5 base, no withdrawals (cleanest validation target)",
        "tickers": {
            "sp500": "SPY",
            "bonds": "IEF",
            "lev_growth": "TQQQ",
            "small_value": "IJS",
            "growth_proxy": "QQQ",
            "bill_rate": "^IRX",
            "trigger_index": "^GSPC",
        },
    },
    "trig_spend": {
        "label": "Trigger Ratchet + Zack spending rule 7%->5%->4% inflation-adjusted, month-end withdrawals",
        "tickers": {
            "sp500": "SPY",
            "bonds": "IEF",
            "lev_growth": "TQQQ",
            "small_value": "IJS",
            "growth_proxy": "QQQ",
            "bill_rate": "^IRX",
            "trigger_index": "^GSPC",
        },
    },
    "base_nowd": {
        "label": "Same 54/36/5/5 base, NO trigger, no withdrawals",
        "tickers": {
            "sp500": "SPY",
            "bonds": "IEF",
            "lev_growth": "TQQQ",
            "small_value": "IJS",
            "growth_proxy": "QQQ",
            "bill_rate": "^IRX",
            "trigger_index": "^GSPC",
        },
    },
    "base_spend": {
        "label": "Same base, NO trigger, Zack spending rule",
        "tickers": {
            "sp500": "SPY",
            "bonds": "IEF",
            "lev_growth": "TQQQ",
            "small_value": "IJS",
            "growth_proxy": "QQQ",
            "bill_rate": "^IRX",
            "trigger_index": "^GSPC",
        },
    },
    "bench_6040": {
        "label": "60/40 SPY/IEF benchmark, monthly-rebalanced, no trigger",
        "tickers": {"sp500": "SPY", "bonds": "IEF"},
    },
}

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"TriggerRatchetAlgo": ["trig_nowd", "trig_spend", "base_nowd", "base_spend", "bench_6040"]}

_CACHE = {}


def _load_daily():
    """Daily panel: legs + signal index + bill rate + monthly CPI."""
    if "daily" in _CACHE:
        return _CACHE["daily"]
    path = os.path.join(_ROOT, "data", "taa_prices.csv")
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError(
            "[triggerratchet] data/taa_prices.csv is missing or empty.\n"
            "Manual step: rebuild it via python3 data/pull_taa_prices.py, "
            "then re-run this strategy."
        )
    cols = ["Date", "^GSPC", "SPY", "IEF", "IJS", "QQQ", "TQQQ", "^IRX"]
    df = pd.read_csv(path, usecols=cols, parse_dates=["Date"])
    df["Date"] = pd.to_datetime(df["Date"]).dt.tz_localize(None)
    df = df.set_index("Date").sort_index()
    df = df[df["SPY"].notna()]  # trading calendar = SPY-valid days
    df = df.loc[START_DAILY:]
    df["^GSPC"] = df["^GSPC"].ffill()
    df["^IRX"] = df["^IRX"].ffill()
    # CPI (monthly, FRED CPIAUCSL via eqercarry cache) -> daily ffill
    cpi = pd.read_csv(os.path.join(_ROOT, "data", "eqercarry_us_cpi.csv"), parse_dates=["observation_date"])
    cpi["observation_date"] = pd.to_datetime(cpi["observation_date"]).dt.tz_localize(None)
    cpi = cpi.set_index("observation_date")["CPI_US"].sort_index()
    cpi = cpi.reindex(pd.date_range(cpi.index[0], df.index[-1], freq="D"))
    cpi = cpi.ffill()
    out = {"px": df, "cpi": cpi}
    _CACHE["daily"] = out
    return out


def _lev_daily_returns(px):
    """3x growth sleeve, daily: real TQQQ from 2010-02-11, SYNTHETIC 3x QQQ
    before (3x QQQ return - 2x ^IRX borrowing - 0.95%/yr expense drag)."""
    qqq_r = px["QQQ"].pct_change(fill_method=None)
    bill = px["^IRX"] / 100.0 / 360.0  # per-day borrowing rate on 2x notional
    synth = 3.0 * qqq_r - 2.0 * bill - SYNTH_EXPENSE / 252.0
    lev = pd.Series(
        np.where(px.index >= pd.Timestamp(TQQQ_START), px["TQQQ"].pct_change(fill_method=None), synth), index=px.index
    )
    return lev


def _month_end_mask(idx):
    """True on the last trading day of each calendar month."""
    s = pd.Series(idx, index=idx)
    return (s.groupby([s.index.year, s.index.month]).transform("max") == s).values


def _quarter_end_mask(idx):
    """True on the last trading day of Mar / Jun / Sep / Dec."""
    me = _month_end_mask(idx)
    qm = pd.DatetimeIndex(idx).month.isin([3, 6, 9, 12])
    return me & np.asarray(qm)


class _TriggerState:
    """Trigger state machine (shared by the daily engine and the monthly
    harness). Reference high = expanding max while OFF, frozen while ON;
    after a 7-year exit it resets to the trailing-12m high."""

    def __init__(self, ref_high):
        self.engaged = False
        self.level = 1
        self.ref_high = ref_high
        self.engaged_since = None
        self.episodes = []  # (engage_date, exit_date, max_level)
        self._ep_start = None
        self._ep_max_level = 1

    def update(self, date, close, ref_12m):
        """Update state from today's close. Returns (event, level) where
        event in {None, 'engage', 'upgrade', 'exit'}."""
        if not self.engaged:
            if close > self.ref_high:
                self.ref_high = close
            dd = close / self.ref_high - 1.0
            if dd <= TRIG_20:
                self.engaged = True
                self.level = 3 if dd <= TRIG_40 else 2
                self.engaged_since = date
                self._ep_start = date
                self._ep_max_level = self.level
                return "engage", self.level
            return None, 1
        # engaged
        if close >= self.ref_high:
            return self._exit(date), 1
        if date >= self.engaged_since + pd.DateOffset(years=EXIT_YEARS):
            out = self._exit(date)
            self.ref_high = ref_12m  # next fall measured from trailing-12m high
            return out, 1
        dd = close / self.ref_high - 1.0
        if dd <= TRIG_40 and self.level == 2:
            self.level = 3
            self._ep_max_level = 3
            return "upgrade", 3
        return None, self.level

    def _exit(self, date):
        self.engaged = False
        self.level = 1
        self.episodes.append((self._ep_start, date, self._ep_max_level))
        self._ep_start = None
        self.engaged_since = None
        return "exit"


def _run_daily_engine(mode, lag=2):
    """Daily simulation of one mode.

    lag=2 (primary): a target decided at close t executes at close t+1,
    so it first earns day t+2's return — the article's "trade at the next
    day's close", literally. lag=1: next-open approximation (earns t+1).
    Returns a dict with the daily return series, equity, episodes,
    withdrawal log and stats.
    """
    cfg = MODE_CONFIG[mode]
    data = _load_daily()
    px, cpi = data["px"], data["cpi"]
    dates = px.index
    n = len(dates)

    rets = pd.DataFrame(index=dates, columns=LEGS, dtype=float)
    rets["SPY"] = px["SPY"].pct_change(fill_method=None)
    rets["IEF"] = px["IEF"].pct_change(fill_method=None)
    rets["SV"] = px["IJS"].pct_change(fill_method=None)
    rets["LEV"] = _lev_daily_returns(px)
    rets = rets.fillna(0.0)

    sig = px["^GSPC"]
    is_me = _month_end_mask(dates)
    is_qe = _quarter_end_mask(dates)
    cpi_start = float(cpi.loc[dates[0]])
    exec_delay = lag - 1  # execute at close (decision day + exec_delay)

    base = np.array([cfg["base"][l] for l in LEGS], dtype=float)
    h = base.copy()  # weights held entering today
    pending = []  # (execute index, target weights)
    equity = 1.0
    state = _TriggerState(float(sig.iloc[0]))
    daily_ret = pd.Series(0.0, index=dates)
    eq_path = np.empty(n)
    w_path = np.empty((n, len(LEGS)))
    missed = 0
    first_missed = None
    ruined = False
    withdraw_log = []

    for i in range(n):
        date = dates[i]
        if i > 0 and not ruined:
            r = rets.iloc[i].values
            rp = float(h @ r)
            equity *= 1.0 + rp
            if abs(1.0 + rp) > 1e-12:
                h = h * (1.0 + r) / (1.0 + rp)
            daily_ret.iloc[i] = rp
        # execute trades due at today's close (after today's returns)
        due = [p for p in pending if p[0] == i]
        if due:
            h = due[-1][1].copy()
            pending = [p for p in pending if p[0] != i]
        # --- signal at today's close ---
        target = None
        if cfg["trigger"]:
            ref_12m = float(sig.iloc[max(0, i - REF_WINDOW_12M + 1) : i + 1].max())
            event, level = state.update(date, float(sig.iloc[i]), ref_12m)
            if event in ("engage", "upgrade"):
                target = np.array([LEVEL_W[level][l] for l in LEGS])
            elif event == "exit":
                target = base.copy()
            elif state.engaged and is_qe[i]:
                # quarterly top-up, per sleeve: raise a sleeve to target
                # only if it is below target; never trim a sleeve that is
                # above target. Fund the total increase from SPY/IEF
                # pro-rata from their current weights.
                tgt = np.array([LEVEL_W[state.level][l] for l in LEGS])
                inc = np.array([0.0, 0.0, max(0.0, tgt[2] - h[2]), max(0.0, tgt[3] - h[3])])
                inc[2] = inc[2] if inc[2] > 1e-9 else 0.0
                inc[3] = inc[3] if inc[3] > 1e-9 else 0.0
                total_inc = inc[2] + inc[3]
                o_tot = h[0] + h[1]
                if total_inc > 1e-9:
                    if o_tot > 1e-12 and total_inc <= o_tot:
                        remain = o_tot - total_inc
                        target = np.array([h[0] * remain / o_tot, h[1] * remain / o_tot, h[2] + inc[2], h[3] + inc[3]])
                    else:
                        # Edge case: SPY+IEF are ~0, or too small to fund
                        # the full top-up without going negative. Fall back
                        # to the level target weights, as the old code did.
                        target = tgt
        if cfg["rebal_6040"] and is_me[i]:
            target = base.copy()
        if target is not None and np.max(np.abs(target - h)) > 1e-9:
            if exec_delay == 0:
                # lag=1: trade executes at TODAY's close -> earns r(t+1)
                h = target.copy()
            else:
                pending.append((i + exec_delay, target.copy()))
        # --- month-end withdrawal (spending modes) ---
        if cfg["spend"] and is_me[i]:
            if state.engaged:
                rate = SPEND_40 if state.level == 3 else SPEND_20
            else:
                rate = SPEND_BASE
            amt = rate / 12.0 * float(cpi.loc[date]) / cpi_start
            if ruined:
                missed += 1
            elif equity >= amt:
                equity -= amt
                withdraw_log.append((date, rate, amt, equity))
            else:
                missed += 1
                if first_missed is None:
                    first_missed = date
                ruined = True
                equity = 0.0
        eq_path[i] = equity
        w_path[i] = h
    if state.engaged and state._ep_start is not None:
        state.episodes.append((state._ep_start, dates[-1], state._ep_max_level))

    eq = pd.Series(eq_path, index=dates)  # NET of withdrawals (spend modes)
    w_df = pd.DataFrame(w_path, index=dates, columns=LEGS)
    return {
        "mode": mode,
        "returns": daily_ret,
        "equity_curve": eq,
        "weights": w_df,
        "final_equity": float(eq.iloc[-1]),
        "episodes": state.episodes,
        "missed": missed,
        "first_missed": first_missed,
        "ruined": ruined,
        "withdrawals": withdraw_log,
        "start": dates[0],
        "end": dates[-1],
        "n_days": n,
    }


def _stats(rets, eq=None):
    """Stats from the daily gross-return series (Sharpe) and, when given,
    the equity curve NET of withdrawals (CAGR / MaxDD / $1 growth)."""
    r = pd.Series(rets).dropna()
    r = r.iloc[1:] if len(r) > 1 else r  # day 0 holds no position
    if len(r) == 0:
        return {"n": 0, "cagr": np.nan, "sharpe": np.nan, "maxdd": np.nan, "mar": np.nan, "final": np.nan}
    if eq is None:
        eq = (1 + r).cumprod()
    else:
        eq = pd.Series(eq).dropna()
    yrs = len(r) / 252
    cagr = eq.iloc[-1] ** (1 / yrs) - 1 if yrs > 0 else np.nan
    vol = r.std(ddof=1) * np.sqrt(252)
    sharpe = (r.mean() * 252) / vol if vol > 0 else np.nan
    dd = eq / eq.cummax() - 1
    maxdd = dd.min()
    trough = dd.idxmin()
    peak = eq.loc[:trough].idxmax()
    return {
        "n": int(len(r)),
        "cagr": cagr,
        "sharpe": sharpe,
        "maxdd": maxdd,
        "mar": cagr / abs(maxdd) if maxdd < 0 else np.nan,
        "final": float(eq.iloc[-1]),
        "dd_peak": peak,
        "dd_trough": trough,
    }


# --- Monthly long-history reconstruction (validation harness only) -----------


def _load_monthly():
    """Monthly panel 1953-04 to 2023-09 (GS10 start / Shiller end).

    SP total return from Shiller P+D; small value = French SMALL HiBM;
    growth = French BIG LoBM; 3x sleeve = 3x growth - 2x TB3MS; bonds =
    synthetic 10y CMT total return from GS10 (duration 7.5); CPI = FRED
    CPIAUCSL. All SYNTHETIC constructions are labelled in the docstring.
    """
    if "monthly" in _CACHE:
        return _CACHE["monthly"]
    sh = pd.read_parquet(os.path.join(_ROOT, "data", "shiller_ie_monthly.parquet"))
    sh.index = pd.to_datetime(sh.index).tz_localize(None)
    fr = pd.read_parquet(os.path.join(_ROOT, "data", "french_6port_2x3_monthly.parquet"))
    fr.index = pd.to_datetime(fr.index).tz_localize(None)
    fred = pd.read_csv(os.path.join(_ROOT, "data", "fred_cache.csv"), parse_dates=["DATE"])
    fred["DATE"] = pd.to_datetime(fred["DATE"]).dt.tz_localize(None)
    fred = fred.set_index("DATE").sort_index()
    cpi = pd.read_csv(os.path.join(_ROOT, "data", "eqercarry_us_cpi.csv"), parse_dates=["observation_date"])
    cpi["observation_date"] = pd.to_datetime(cpi["observation_date"]).dt.tz_localize(None)
    cpi = cpi.set_index("observation_date")["CPI_US"].sort_index()

    idx = pd.date_range("1953-04-30", "2023-09-30", freq="ME")
    idx = pd.to_datetime(idx).tz_localize(None)

    def _to_month_end(s):
        """Normalise any monthly series (1st-of-month or 23:59:59 stamps)
        to month-end midnights so reindex() aligns."""
        s = s.copy()
        s.index = pd.to_datetime(s.index).tz_localize(None)
        s.index = (s.index + pd.offsets.MonthEnd(0)).normalize()
        return s

    sh = _to_month_end(sh)
    sh["D"] = sh["D"].ffill()  # Shiller D is NaN for the last months
    fr = _to_month_end(fr)
    fred = _to_month_end(fred)
    cpi = _to_month_end(cpi)
    m = pd.DataFrame(index=idx)
    m["sp_price"] = sh["P"].reindex(idx)
    # Shiller's D is the ANNUAL dividend per share (D/P ~ 5% in 1871, i.e.
    # the annual yield) — the monthly dividend is D/12. Using full D each
    # month fabricates ~5%/mo of return (caught 2026-10-28: CAGR 40%+).
    m["sp_tr"] = (sh["P"] + sh["D"] / 12.0) / sh["P"].shift(1) - 1.0
    m["sp_tr"] = m["sp_tr"].reindex(idx)
    m["sp_pr"] = sh["P"].pct_change(fill_method=None).reindex(idx)
    m["sv"] = fr["SMALL HiBM"].reindex(idx)
    m["growth"] = fr["BIG LoBM"].reindex(idx)
    m["tb3"] = fred["TB3MS"].reindex(idx) / 100.0 / 12.0
    m["gs10"] = fred["GS10"].reindex(idx) / 100.0
    m["bond"] = m["gs10"].shift(1) / 12.0 - BOND_DURATION * m["gs10"].diff()
    m["lev"] = 3.0 * m["growth"] - 2.0 * m["tb3"]
    m["cpi"] = cpi.reindex(idx)
    m = m.dropna()
    _CACHE["monthly"] = m
    return m


def _run_monthly_engine(m, trigger, rate_rule, start_idx=0, n_months=None):
    """Monthly simulation over m[start_idx : start_idx+n_months].

    rate_rule: 0.0 (no withdrawals), a fixed annual rate (e.g. 0.05), or
    'zack' (7%->5%->4% by trigger state). Trigger checked at month-end
    closes; trades earn the NEXT month's return. Returns a dict.
    """
    sub = m.iloc[start_idx : start_idx + n_months] if n_months else m.iloc[start_idx:]
    idx = sub.index
    n = len(idx)
    rets = sub[["sp_tr", "bond", "lev", "sv"]].values
    rets = np.nan_to_num(rets, nan=0.0)
    prices = sub["sp_price"].values
    cpi = sub["cpi"].values
    cpi0 = cpi[0]
    is_qe = np.array([d.month in (3, 6, 9, 12) for d in idx])

    base = np.array([BASE_W[l] for l in LEGS], dtype=float)
    h = base.copy()
    equity = 1.0
    state = _TriggerState(float(prices[0]))
    missed = 0
    first_missed = None
    ruined = False
    eq_path = np.empty(n)
    for i in range(n):
        if i > 0 and not ruined:
            rp = float(h @ rets[i])
            equity *= 1.0 + rp
            if abs(1.0 + rp) > 1e-12:
                h = h * (1.0 + rets[i]) / (1.0 + rp)
        eq_path[i] = equity
        # signal at month-end close; target applies to NEXT month (no
        # intra-month execution lag modelled — the monthly approximation)
        target = None
        if trigger:
            ref_12m = float(np.max(prices[max(0, i - 11) : i + 1]))
            event, level = state.update(idx[i], float(prices[i]), ref_12m)
            if event in ("engage", "upgrade"):
                target = np.array([LEVEL_W[level][l] for l in LEGS])
            elif event == "exit":
                target = base.copy()
            elif state.engaged and is_qe[i]:
                # Quarterly top-up, per sleeve: raise a sleeve to target
                # only if it is below target; never trim a sleeve that is
                # above target. Fund the total increase from SPY/IEF
                # pro-rata from their current weights.
                tgt = np.array([LEVEL_W[state.level][l] for l in LEGS])
                inc = np.array([0.0, 0.0, max(0.0, tgt[2] - h[2]), max(0.0, tgt[3] - h[3])])
                inc[2] = inc[2] if inc[2] > 1e-9 else 0.0
                inc[3] = inc[3] if inc[3] > 1e-9 else 0.0
                total_inc = inc[2] + inc[3]
                o_tot = h[0] + h[1]
                if total_inc > 1e-9:
                    if o_tot > 1e-12 and total_inc <= o_tot:
                        remain = o_tot - total_inc
                        target = np.array([h[0] * remain / o_tot, h[1] * remain / o_tot, h[2] + inc[2], h[3] + inc[3]])
                    else:
                        # Edge case: SPY+IEF are ~0, or too small to fund
                        # the full top-up without going negative. Fall back
                        # to the level target weights, as the old code did.
                        target = tgt
        if target is not None and np.max(np.abs(target - h)) > 1e-9:
            h = target.copy()
        # withdrawal at month-end
        if rate_rule != 0.0 and rate_rule is not None:
            if rate_rule == "zack":
                rate = SPEND_40 if state.engaged and state.level == 3 else SPEND_20 if state.engaged else SPEND_BASE
            else:
                rate = float(rate_rule)
            amt = rate / 12.0 * cpi[i] / cpi0
            if ruined:
                missed += 1
            elif equity >= amt:
                equity -= amt
            else:
                missed += 1
                if first_missed is None:
                    first_missed = idx[i]
                ruined = True
                equity = 0.0
        eq_path[i] = equity
    if state.engaged and state._ep_start is not None:
        state.episodes.append((state._ep_start, idx[-1], state._ep_max_level))
    eq_s = pd.Series(eq_path, index=idx)
    dd = eq_s / eq_s.cummax() - 1
    return {
        "final": float(eq_s.iloc[-1]),
        "success": missed == 0,
        "missed": missed,
        "first_missed": first_missed,
        "maxdd": float(dd.min()),
        "episodes": state.episodes,
        "eq": eq_s,
    }


def _retirement_table(m):
    """30-year retirements, quarterly starts, $1M, monthly harness."""
    starts = pd.date_range("1954-01-31", "1993-07-31", freq="3ME")
    starts = [m.index.get_indexer([s], method="nearest")[0] for s in starts]
    rows = []
    for rule in (0.04, 0.05, "zack"):
        for trig in (True, False):
            ok = 0
            tot = 0
            for s in starts:
                if s + 360 > len(m):
                    continue
                r = _run_monthly_engine(m, trig, rule, start_idx=s, n_months=360)
                tot += 1
                ok += int(r["success"])
            rows.append({"rule": rule, "trigger": trig, "n": tot, "success_pct": 100.0 * ok / tot if tot else np.nan})
    return rows


def _monte_carlo(m, n_paths=200, seed=42):
    """Shuffled 5-year (60-month) blocks, 30-year paths, 5% fixed withdrawal.
    Blocks shuffle all legs + S&P price + CPI jointly, preserving the
    cross-sectional correlation inside each block."""
    rng = np.random.default_rng(seed)
    arr = m[["sp_tr", "bond", "lev", "sv", "sp_pr"]].values
    cpi_g = m["cpi"].pct_change(fill_method=None).fillna(0.0).values
    n = len(m)
    n_blocks = n // 60
    blocks = [np.arange(b * 60, (b + 1) * 60) for b in range(n_blocks)]
    out = {}
    for trig in (True, False):
        ok = 0
        for _ in range(n_paths):
            order = rng.permutation(n_blocks)
            sel = np.concatenate([blocks[b] for b in order])[:360]
            sim = pd.DataFrame(
                {
                    "sp_tr": arr[sel, 0],
                    "bond": arr[sel, 1],
                    "lev": arr[sel, 2],
                    "sv": arr[sel, 3],
                    "sp_price": np.nan,
                    "cpi": np.nan,
                },
                index=pd.date_range("2000-01-31", periods=360, freq="ME"),
            )
            price = 100.0
            prices = []
            for pr in arr[sel, 4]:
                price *= 1.0 + pr
                prices.append(price)
            sim["sp_price"] = prices
            c = 100.0
            cpis = []
            for g in cpi_g[sel]:
                c *= 1.0 + g
                cpis.append(c)
            sim["cpi"] = cpis
            r = _run_monthly_engine(sim, trig, 0.05)
            ok += int(r["success"])
        out[trig] = 100.0 * ok / n_paths
    return out


class TriggerRatchetAlgo(Algo):
    """Algo-subclass wrapper."""

    SELF_LOADING = True

    def __init__(self, mode="trig_nowd", **kwargs):
        super().__init__(**kwargs)
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown triggerratchet mode: {mode}")
        self.mode = mode

    @staticmethod
    def from_registry(mode, **kwargs):
        return TriggerRatchetAlgo(mode=mode, **kwargs)

    def run(self, S=None, n_jobs=1, log_progress=True):
        res = _run_daily_engine(self.mode)
        out = type("TriggerRatchetResult", (), {})()
        out.mode = self.mode
        out.returns = res["returns"]
        out.equity = res["equity_curve"]
        out.result = res
        # Runner compatibility (Oct 30, 2026 fix): run_all_strategies.py
        # recomputes returns as (B.shift(1) * (X - 1)).sum, so a result
        # without B/X skips every mode (the other three Oct 30
        # promotions all skipped this way in the full run; this file had
        # not run yet when that run was interrupted). B/X carry the
        # mode's return series on a single synthetic sleeve (its day-0
        # row drops via shift, as for every strategy). SYNTH is a
        # representation, not a holding: turnover/tax stats derived
        # from constant B are not meaningful for this strategy.
        # Spending modes (_spend) are the exception: their returns
        # series is the gross portfolio return, identical to the matching
        # nowd mode, while equity_curve is net of withdrawals. Carrying
        # gross returns would make the runner report trig_spend identical
        # to trig_nowd (12.67%), contradicting the validated net figure
        # (trig_spend 7.83% / $6.07). So _spend modes carry the net
        # series implied by equity_curve instead; nowd modes carry
        # res["returns"] as-is.
        if self.mode.endswith("_spend"):
            net_rets = res["equity_curve"].pct_change()
            net_rets.iloc[0] = 0.0
            out.B = pd.DataFrame({"SYNTH": 1.0}, index=net_rets.index)
            out.X = pd.DataFrame({"SYNTH": 1.0 + net_rets})
        else:
            out.B = pd.DataFrame({"SYNTH": 1.0}, index=res["returns"].index)
            out.X = pd.DataFrame({"SYNTH": 1.0 + res["returns"]})
        return out


def main():
    print("=" * 76)
    print("TRIGGER RATCHET — Zack Hughes / BestFolio (2026-10-28)")
    print("DAILY rule (not month-end). Trade at the NEXT day's close")
    print("(lag=2 primary; lag=1 next-open sensitivity). Base 54% SPY /")
    print("36% IEF / 5% 3x growth / 5% IJS small value. 3x sleeve: real")
    print("TQQQ from 2010-02-11, SYNTHETIC 3x QQQ - 2x ^IRX - 0.95%/yr")
    print("before. Borrowing charged at the ACTUAL short rate (article")
    print("correction C2 built in). Window 2002-07-30 to 2026-10-28.")
    print("=" * 76)

    print("\n--- DAILY MODES (lag=2, next-close fill) ---")
    daily = {}
    for mode in MODE_REGISTRY:
        res = _run_daily_engine(mode, lag=2)
        daily[mode] = res
        st = _stats(res["returns"], res["equity_curve"])
        print(f"\n--- {mode} — {MODE_REGISTRY[mode]['label']} ---")
        print(
            f"  N={st['n']:5d}d  CAGR {st['cagr'] * 100:6.2f}%  "
            f"Sharpe {st['sharpe']:5.3f}  MaxDD {st['maxdd'] * 100:6.2f}%  "
            f"MAR {st['mar']:5.3f}  $1 -> ${st['final']:7.2f}"
        )
        print(f"  worst drawdown: peak {st['dd_peak'].date()} -> trough {st['dd_trough'].date()}")
        # sleeve drift: the 5% LEV sleeve is only 5% right after a reset
        w = res["weights"]
        for d in ("2007-10-31", "2021-11-19", "2024-12-31"):
            if d in w.index:
                row = w.loc[d]
                print(
                    f"  weights {d}: SPY {row['SPY']:.0%} IEF {row['IEF']:.0%} LEV {row['LEV']:.0%} SV {row['SV']:.0%}"
                )
        if res["episodes"]:
            eps = ", ".join(f"{a.date()}->{b.date()} (L{lv})" for a, b, lv in res["episodes"])
            print(f"  trigger episodes ({len(res['episodes'])}): {eps}")
        else:
            print("  trigger episodes: none")
        if "spend" in mode:
            print(
                f"  withdrawals: missed payments {res['missed']}"
                + (
                    f", first missed {res['first_missed'].date()}"
                    if res["first_missed"] is not None
                    else ", none missed"
                )
                + (", RUINED" if res["ruined"] else "")
            )
        r1 = _run_daily_engine(mode, lag=1)
        st1 = _stats(r1["returns"], r1["equity_curve"])
        print(
            f"  [lag=1 next-open fill] CAGR {st1['cagr'] * 100:6.2f}%  "
            f"Sharpe {st1['sharpe']:5.3f}  MaxDD {st1['maxdd'] * 100:6.2f}%  "
            f"$1 -> ${st1['final']:7.2f}"
        )

    print("\n" + "=" * 76)
    print("MONTHLY LONG-HISTORY RECONSTRUCTION (validation harness ONLY —")
    print("NOT the daily rule; monthly approximation, 1953-04 to 2023-09).")
    print("S&P TR: Shiller. Small value: French SMALL HiBM. Growth: French")
    print("BIG LoBM. 3x sleeve: 3x growth - 2x TB3MS. Bonds: SYNTHETIC 10y")
    print("CMT from GS10 (duration 7.5). CPI: FRED CPIAUCSL.")
    print("Published (1928-2026): $1 -> $45,641 trig vs $9,891 no-trig.")
    print("=" * 76)
    m = _load_monthly()
    print(f"\nMonthly panel: {m.index[0].date()} to {m.index[-1].date()} ({len(m)} months)")
    for trig in (True, False):
        r = _run_monthly_engine(m, trig, 0.0)
        yrs = len(m) / 12
        cagr = r["final"] ** (1 / yrs) - 1
        print(
            f"\n{'WITH trigger' if trig else 'WITHOUT trigger'}: "
            f"$1 -> ${r['final']:,.2f}  CAGR {cagr * 100:.2f}%  "
            f"MaxDD {r['maxdd'] * 100:.2f}%"
        )
        eps = ", ".join(f"{a.date()}->{b.date()} (L{lv})" for a, b, lv in r["episodes"])
        print(f"  episodes ({len(r['episodes'])}): {eps}")

    print("\n--- RETIREMENT TEST (30y, quarterly starts 1954-1993, $1M) ---")
    print(
        "Published (276 starts 1928-1996): 4%: 100 vs 100 | 5%: 93 vs 84 "
        "| Zack 7->5->4: 85 vs 74 (with vs without trigger)"
    )
    rows = _retirement_table(m)
    for rule in (0.04, 0.05, "zack"):
        w = next(r for r in rows if r["rule"] == rule and r["trigger"])
        wo = next(r for r in rows if r["rule"] == rule and not r["trigger"])
        print(
            f"  rule {str(rule):>5}: with trigger {w['success_pct']:5.1f}% "
            f"(n={w['n']}) vs without {wo['success_pct']:5.1f}% (n={wo['n']})"
        )

    print("\n--- MONTE CARLO (shuffled 5-yr blocks, 30y paths, 5% fixed) ---")
    print("Published (Zack's MC): 78.8% with trigger vs 66.7% without")
    mc = _monte_carlo(m, n_paths=200, seed=42)
    print(f"  with trigger {mc[True]:.1f}% vs without {mc[False]:.1f}% (200 paths, seed 42)")

    print("\nDone.")


if __name__ == "__main__":
    main()
