#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: Tactfolio, "Two Lights" (v3, Nov 11, 2026).
    https://tactfolio.com/s/tactfolio/two-lights
    (page fetched and verified live 2026-11-22; results API
    re-fetched 2026-11-22 during the promotion package — see D10).
  - Status: PRACTITIONER RULE REPLICATION (labeled reconstruction
    from the page's public summary — the version's exact rules
    are Plus/Pro paywalled, but the public summary states the
    complete rule in prose; see D1-D4). First surfaced by the
    2026-11-18 daily sweep as NOT BUILT (exact rules paywalled);
    the 2026-11-22 sweep re-triaged it as buildable because the
    summary now states every threshold plus two validation
    windows.
  - Promotion: promoted 2026-11-22 as a labeled reconstruction
    (PARTIAL verdict, promoted with caveat — same precedent as
    Vermeulen ACS and Chip Momentum Rotation). PR #269, branch
    promote/twolights-20261122, opened for Maulin's merge;
    NOT self-merged.
  - What we implemented (the page's public summary, verbatim):
    Two green lights for full speed. It holds 3x Nasdaq 100
    (TQQQ) when two lights are green: (1) a calm market —
    Nasdaq 100 21-day volatility below 28% a year; (2) chip
    leadership — the SMH/QQQ price ratio above its 126-day
    average. With either light red it steps down to 2x (QLD)
    while there has been no crash-sized down day in the
    Nasdaq 100 (worse than two standard deviations of the
    previous 63 sessions) in the last 21 sessions, and to
    Treasury bills (BIL) after one. Runs daily; tickers TQQQ,
    QLD, BIL, QQQ, SMH; "signals and trades at the daily
    close".
  - Published numbers (backtest Feb 2010 -> Nov 2026):
    46.7%/yr, worst drop -45%, vs SPY 14.3%/-34% and TQQQ
    39.9%/-82%. Since 2016: 55.5%/yr, worst -44.7%. "Over the
    last ten years $1 grew to about $77, against $4 for SPY
    and $24 for TQQQ." The page's backtest table (recovered
    from its public API, D10): total +61,118%, CAGR 46.61%,
    Vol 39.25%, MaxDD -44.71%, Sharpe 1.17; next-day-open
    reality check 43.45% / -48.00%; costs 20bps -> 40.09%,
    40bps -> 31.83%; current drawdown -13.88% (ours -13.71%
    — matches).
  - Our deviations (all labeled):
    (a) D1 NDX PROXY: the page's lights are defined on the
        Nasdaq 100 index; we compute vol and crash days on QQQ
        (its ETF, in data/taa_prices.csv) in the primary mode.
        QQQ tracks the NDX closely; the twolights_ndx
        sensitivity mode computes both on the ^NDX index series
        in the same file, so the proxy choice is testable, not
        assumed.
    (b) D2 CRASH-DAY DEFINITION: "worse than two standard
        deviations of the previous 63 sessions" is read as
        ret_t < -2 * std(daily log returns over the previous 63
        sessions, excluding t), ddof=1. The page does not say
        returns vs prices or log vs simple; log returns are the
        repo convention for vol work.
    (c) D3 CRASH WINDOW: "in the last 21 sessions" is read as
        the trailing 21 sessions INCLUDING today. A crash day
        today therefore sends the book straight to BIL.
    (d) D4 EXECUTION: the page says signals and trades happen
        at the daily close (same-day). The engine default is
        next-close (repo Convention A) and __main__ prints the
        same-day diagnostic; validation against the published
        46.7%/yr must use the next-close figure.
    (e) D5 VOL DEFINITION: 21-day vol is the std of daily log
        returns over the trailing 21 sessions (including t),
        annualised by sqrt(252), ddof=1. Annualisation (252d)
        is standard and is the page's evident convention.
    (f) D6 RATIO MA: the SMH/QQQ ratio is compared with its
        trailing 126-session mean INCLUDING today.
    (g) D7 COSTS: gross, 0 bps. The page's cost rows did not load
        in round 1; round 2 recovered them from the page's table
        (20bps -> 40.09%/yr, 40bps -> 31.83%/yr). A daily-switching
        3x/2x strategy turns over heavily, so costs are NOT
        negligible here — a gross print well above 46.7%/yr would
        mean the rule is wrong, not that costs explain a gap.
    (h) D8 MAXDD (KNOWN DISCREPANCY): published worst -45%
        (full window) / -44.7% (since 2016) vs ours -51.52%
        on both windows, next-close, at either the Nov-11 or
        Nov-20 vintage. CAGR matches within 1pp on both
        windows and both benchmarks match (see below), so the
        engine is right and the gap sits in one episode: our
        worst drawdown is 2021-09-09 -> 2023-05-26, -51.5%,
        the 2022 rate-driven bear the page itself flags as the
        rule's weakness (gear shares in the episode: 3x 38.5%,
        2x 22.3%, 0x 39.2%). Month-end MaxDD is -51.0%, so the
        gap is NOT a daily-vs-monthly convention. The paywalled
        exact rules likely contain a detail the public summary
        omits that exits faster in 2022 (or the page's MaxDD
        uses another convention we cannot see). The
        twolights_ndx sensitivity is worse on every figure, so
        the QQQ proxy (D1) is not the cause.
        Gap-closing tried 2026-11-22 (round 1,
        /tmp/twolights_sens.py): EVERY threshold sensitivity
        makes MaxDD WORSE — crash sigma 1.5 -> -59.01%, sigma
        2.5 -> -56.44%, crash std window 21 -> -51.09%, crash
        memory 10 -> -69.78%, memory 30 -> -58.45%, vol max 25%
        -> -59.44%, vol max 30% -> -55.90% (CAGR 46.78%
        matches published, MaxDD worse), ratio MA 100d ->
        -54.94%, 150d -> -52.18%; red->BIL skipping QLD ->
        -51.70% but CAGR collapses to 35.66%. The published
        parameters are a local MaxDD optimum. Conventions
        checked: weekly MaxDD -51.41%, monthly -50.99%, worst
        calendar year -39.5%, worst rolling 12m -46.10% — none
        is -45%. Most likely cause: a paywalled grind-exit the
        summary omits — the crash trigger fires only on -2SD
        days and 2022 was a grind (book in TQQQ 38.7% of the
        episode; crash memory active 165/251 days in 2022 but
        binds only when a light is red). NOT closed.
        Round 2 (2026-11-22, /tmp/twolights_r2.py, r2b, r2c,
        r2d): the live page's backtest table NOW loads (round 1
        could not see it): total +61,118%, CAGR 46.61%, Vol
        39.25%, MaxDD -44.71%, Sharpe 1.17; next-day-open
        reality check 43.45% / -48.00%; costs 20bps -> 40.09%,
        40bps -> 31.83%; current drawdown -13.88% (ours
        -13.71% — matches). So the gap is 6.8pp vs the page's
        same-day close and 3.5pp vs even its next-day-open —
        NOT an execution convention. Episode decomposition: the
        drawdown is built by Sep 2021 (-15.5%), Jan 2022
        (-27.7%, 3x 100% all month), Apr 2022 (-25.6%, 2x 85%)
        and Dec 2022 (-24.4%, 3x 57%); the book was 100% BIL
        in Oct 2021 (missing TQQQ +22.3%), Feb-Mar, May-Jun
        and Sep-Oct 2022. Mechanism: the two days that build
        the gap are 2022-01-05 and 2022-01-21 — crash days
        that fired while BOTH lights were green, so the crash
        memory never bound. Flipping exactly one of them to BIL
        reproduces the page almost exactly (Jan 5: 46.50% /
        1.17 / -46.61% / +60,551% vs page 46.61% / 1.17 /
        -44.71% / +61,118%); flipping both overshoots
        (47.26% / -41.71% / +66,120%). Bound: the missing
        detail is worth ~one January 2022 crash day plus ~2pp
        of MaxDD. Grind-exit variants: red-streak exit N=5/10/20
        -> -53.30%/-51.10%/-50.50% with CAGR 36.7-37.8%
        (destroys the return match); crash lockout N=1/2/3/5/21
        -> -53.22%/-43.74%/-42.16%/-41.30%/-43.18% with CAGR
        39.45%/40.68%/37.19%/36.36%/26.69% (closes MaxDD only
        by breaking CAGR); crash step-down to QLD N=2/5/21 ->
        -46.70%/-47.59%/-45.18% with CAGR 44.48%/43.25%/
        40.00% (closest: N=2, still 2.1pp low on CAGR); vol
        hysteresis -> -53.55%; ratio margin +1% -> -53.73%;
        ratio 126+252d -> -51.52% unchanged; vol/crash on NDX
        -> -52.44%; ratio on NDX -> -51.02%; definition
        variants (crash std incl. today, simple returns, ratio
        MA excl. today, vol excl. today) -> -51.10% to
        -53.14%. No variant reproduces BOTH published figures:
        the published point (46.61%, -44.71%) lies above the
        frontier every tested rule traces. NOT closed — the
        exact rule is paywalled; the evidence needed is the
        page's trade log or its exact crash-day handling on
        2022-01-05 / 2022-01-21.
        Round 3 (2026-11-22, hidden_files/round3_twolights.md;
        scripts hidden_files/round3_scripts/twolights_r3.py):
        crash -> step DOWN ONE GEAR (red leg untouched). a1
        demote while 21d crash memory active = round 2's
        step-down N=21 exactly (40.00% / -45.18%); a2 demote on
        the crash day itself 43.94% / -51.64%; a2b demote on the
        day AFTER a crash day 45.64% / 1.17 / -46.58% — closest
        joint reproduction of BOTH published figures of any
        variant in rounds 1-3 (Sharpe exact, CAGR 0.97pp low,
        MaxDD 1.87pp low; Jan 2022 -19.99% vs base -25.65%);
        a3 demote while green-crash memory active 40.25% /
        -46.62%. Step-down frontier: t+1..t+2 after a crash
        44.89% / -44.83% (MaxDD 0.12pp off, CAGR 1.72pp low).
        Single-day sensitivity (applied gear flipped one day):
        Jan 5 -> BIL 46.50% / 1.17 / -46.61% (round 2,
        confirmed); Jan 13/18/21/25 -> BIL each ~46.3% /
        -47.7%; no single-day -> QLD flip beats -49.9%; Jan 28
        flip HURTS (rebound day). Memory-window check: gear is
        3x every day Jan 3-21 for memory 5/10/14/21/30 — the
        window cannot matter in January (no red-light day until
        Jan 31). Split-index: QQQ and NDX crash days identical
        Dec-Jan (Dec 16, Jan 5/13/18/21); vol QQQ + crash NDX
        -51.52% (unchanged), vol NDX + crash QQQ -52.44% — the
        crash leg's index is irrelevant, the vol leg drives the
        NDX gap. Unconditional crash -> BIL readings = round 2
        lockouts (U1 26.69% / -43.18%, U2 39.45% / -53.22%).
        NOT CLOSED: the published point (46.61%, -44.71%) still
        lies above every tested frontier, but the best joint
        variant is now ~1pp / ~2pp away. Most likely cause: a
        paywalled detail keeping the book out of TQQQ on ~one
        January crash-cluster day (BIL on one of Jan 5/13/18/
        21/25, or QLD on several — the a2b pattern, demotion
        decided the day after the crash). Page re-fetch FAILED
        this round (fetch timeout, not retried), so the monthly
        table comparison could not be done. First-pass a2/a2b/a3
        numbers (-69.61%/-65.99%/-60.69%) were an implementation
        error (red leg silently promoted BIL->QLD) and are
        superseded by the corrected figures above. No kwargs
        added; defaults unchanged.
    (i) D9 VINTAGE: the page's numbers are evidently as of
        ~Nov 11, 2026 (the v3 date), not Nov 20: TQQQ B&H is
        40.40%/yr to Nov 11 vs 37.16% to Nov 20 (published
        39.9%), and our strategy figures move only ~0.1pp
        between the two vintages. Validation below quotes the
        Nov-11 vintage.
    (j) D10 MONTHLY TABLE (recovered 2026-11-22, promotion
        package): the page is a JS SPA; its public API
        (/api/public/results/<strategyId>?revision=…) returns
        the full daily equity series (4,221 sessions,
        2010-02-11 -> 2026-11-20; headline re-confirmed from
        the API: total +61,118%, CAGR 46.61%, Sharpe 1.17,
        Vol 39.25%, MaxDD -44.71%). Monthlies computed from
        that series vs base / corrected-a2b: Jan 2022 page
        -25.65% = base -25.65% EXACTLY (a2b -19.99%); Mar 2022
        page +23.47% vs base +0.05% (a2b +0.05%); Jun 2022 page
        +3.91% vs base +0.08%; Jul 2022 page +29.39% vs base
        +24.71%; Sep 2021 page -11.81% vs base -15.16%; Apr
        2022 page -26.10% vs base -25.60%; Dec 2022 page
        -24.44% vs base -24.22%. The January mechanism is
        REFUTED: the page's book was 3x through the whole
        January selloff, exactly like base — any variant that
        avoids a January crash day (a2b, single-day-BIL flips)
        produces a January monthly the page does not have. The
        gap is built AFTER January: the page's drawdown trough
        is 2022-01-27 and it recovers through Mar (+23.47%)
        and Jun (+3.91%) while base sits in BIL (crash memory
        + red lights); base's trough is 2022-05-03. The missing
        detail is therefore a re-entry/timing difference in
        Feb-Mar 2022 (the book back in gear while the summary
        rule's 21-session crash memory still binds), NOT a
        January exit — and a2b's headline closeness is
        coincidental on the wrong mechanism. The a2b variant is
        therefore documented as TESTED, NOT ADOPTED (see below);
        the canonical config stays the summary-literal rule.
        The round-2 Jan 2022 -27.7% figure is also settled:
        the page's own series gives -25.65%, matching our
        recomputation. API payload saved in the research record
        (hidden_files/twolights_page_results_api_2026-11-22.json);
        comparison script hidden_files/round3_scripts/
        twolights_monthly_compare.py.
  - Validation (2026-11-22): PARTIAL — the rule is confirmed
    on returns and benchmarks, with the MaxDD gap in D8/D10.
    Repo panel (next-close, gross, to Nov 11, 2026): twolights
    full window 45.74% CAGR / Sharpe 1.16 / MaxDD -51.52% vs
    published 46.7%/yr, worst -45%; since-2016 54.69% / 1.25 /
    -51.52% vs published 55.5%/yr, worst -44.7%; $1 -> $71.4
    over Nov 2016-Nov 11 vs page ~$77. SPY same window
    13.60%/0.83/-33.72% vs published 14.3%/-34%; TQQQ B&H
    40.40%/-81.7% to Nov 11 vs published 39.9%/-82%. The
    same-day diagnostic overshoots wildly (63.52%/yr full,
    77.48% since-2016), confirming the page does NOT credit
    the signal day's return — next-close (repo Convention A)
    is the right validation (D4 resolved). The NDX
    sensitivity is worse on every figure (40.25%/1.06/
    -52.44% to Nov 20), so QQQ is the better proxy (D1
    resolved). Published-window figures to Nov 20 (the runner
    reference): twolights 45.66% / 1.16 / -51.52%, total
    +54,972%; since-2016 54.54% / 1.25 / -51.52%.
  - TESTED, NOT ADOPTED — day-after-crash step-down (a2b):
    demote one gear on the day after a crash day (green leg
    only, red leg exactly as base): 45.64% / 1.17 / -46.58% /
    +54,887% — the closest joint reproduction of both
    published figures in rounds 1-3, but NOT adopted as
    canonical: it deviates from the published summary rule
    (21-session BIL memory) to fit the vendor's numbers, and
    the standing rule is never to tune invented parameters to
    force-match a vendor backtest. The monthly table (D10)
    now shows its January (-19.99%) contradicts the page's
    own January (-25.65%), so its headline closeness is
    coincidental on the wrong mechanism. Documented here, in
    the spec (§9), and in the paper-map row — not in the code
    path. No a2b kwargs were added; defaults unchanged.

ALGORITHM INTUITION:
  Two lights, three gears. Full speed (3x) only when the market
  is both calm and led by chips — calm because 3x leverage in a
  volatile tape is how accounts die, and chip-led because
  semiconductor leadership has marked the best stretches for
  the Nasdaq. When either light goes red the book steps down
  to 2x rather than jumping straight to cash, keeping some
  exposure instead of whipsawing in and out. Only after a
  crash-sized down day does it hide in bills. The bet is that
  vol and chip leadership together filter out the stretches
  where 3x leverage destroys capital, while the middle gear
  keeps the book in the merely-choppy stretches.

WHEN IT WORKS:
  Calm, chip-led Nasdaq bull markets — the 2016-2021 stretch
  and the 2023-2025 AI rally are the canonical cases: vol
  under 28%, SMH/QQQ rising, the book rides TQQQ and the
  middle gear rarely binds. Works when drawdowns arrive with
  a vol warning (vol creeps over 28% before the worst days)
  so the step-down to QLD happens before the crash day sends
  it to BIL.

WHEN IT DOESN'T:
  Rate-driven bear markets — the page says so itself: "It uses
  no interest-rate data, so a rate-driven bear market like
  2022 can still hurt it." A slow grind down with vol under
  28% and chips still leading keeps the book in TQQQ through
  the decline. Also fails on gap-down crashes with no vol
  warning: the crash day itself is the first signal, so the
  book takes one full 3x down day before moving to BIL.
  In-sample selection is the standing caveat — the page warns
  "The rules were chosen on the same history they are tested
  on, so the backtest flatters it."

PAPER-UNIQUE ITEMS:
  - The two-light gate: 21d vol < 28%/yr AND SMH/QQQ above
    its 126d average — both must be green for 3x.
  - The three-gear ladder TQQQ -> QLD -> BIL (not a binary
    in/out): the middle gear is the design's signature.
  - The crash-day trigger: a down day worse than -2 SD of the
    previous 63 sessions, remembered for 21 sessions.
  - No interest-rate input at all (unlike its sibling Calm
    Seas, which uses the 2y yield) — the page's own stated
    weakness.
  - Daily signals, trades at the close.

DRAWDOWN ANATOMY:
  - Published worst drop -45% (Feb 2010 -> Nov 2026); since
    2016 -44.7%. No dated episodes published in prose — but
    the page's own equity series (D10) dates its worst
    drawdown: peak 2021-09-07 -> trough 2022-01-27, -44.71%.
    The book recovers from there (Jan 31 +66.3 vs 100 at the
    peak, Apr 29 61.6, Jun 30 64.0, Dec 30 70.5 on the same
    scale) — it does NOT keep falling through 2022.
  - (Expected, from the rule) 2022: the rate-driven bear is
    the known failure mode — vol stayed under 28% for long
    stretches while the Nasdaq ground down, so the book likely
    spent much of 2022 in TQQQ/QLD. The published -45% worst
    drop plausibly sits here or in 2020.
  - (Expected, from the rule) Mar 2020: the crash-day trigger
    fires within a day or two of the first -2 SD day, so the
    book should have moved to BIL quickly — but it takes the
    first crash day at 3x, and the 21-session memory keeps it
    in BIL through the whipsaw, missing the first leg of the
    recovery.
  - (Observed, ours, published window Feb 2010 -> Nov 20 2026)
    2021-09-09 -> 2023-05-26, -51.5%: the worst drawdown —
    the 2022 rate-driven bear (gear 3x 38.5% / 2x 22.3% /
    0x 39.2% of the episode). Vol stayed under 28% and chips
    led at times through the grind, so the book kept stepping
    back into TQQQ. This is the D8/D10 gap vs the published
    -45%: the page's trough is Jan 27 2022, ours is May 3
    2022 — the page recovers through Mar 2022 (+23.47%)
    while our crash memory + red lights hold us in BIL
    (+0.05%). The missing detail is a re-entry/timing
    difference in Feb-Mar 2022, not a January exit.
  - (Observed, ours) 2024-07-11 -> 2025-09-18, -40.8%: the
    2024-25 chop — repeated vol spikes and crash days kept
    flipping the gear, and the book gave back the 2024 rally.
  - (Observed, ours) 2025-10-30 -> 2026-04-21, -37.0%: the
    Oct 2025-Apr 2026 selloff (chip-led, overlapping the
    Oct 12-16 chip crash week).

WHERE TO FIND RESULTS:
  - Root file (promoted 2026-11-22): strategy_twolights.py.
    Sandbox origin: research/sandbox/sandbox_strategy_twolights.py
    (kept as the research record).
  - Smoke run: python3 strategy_twolights.py (run 2026-11-22,
    data/taa_prices.csv ->2026-11-20, gross, next-close):
    twolights published window (2010-02-01 -> 2026-11-20)
    45.66% CAGR / Sharpe 1.16 / MaxDD -51.52%, total +54,972%;
    since-2016 54.54% / 1.25 / -51.52%; SPY same window 13.60% /
    0.83 / -33.72%; gear shares 3x 41.2% / 2x 29.6% / 0x 29.2%;
    avg daily turnover 0.120. Worst drawdowns: 2021-09-09..
    2023-05-26 -51.5%; 2024-07-11..2025-09-18 -40.8%;
    2025-10-30..2026-04-21 -37.0%. twolights_ndx: 40.25% / 1.06 /
    -52.44% (worse on every figure). Same-day execution
    diagnostic: 63.52% / 1.48 / -49.00% (overshoots published
    by 17pp — D4 resolved: next-close is the right validation).
  - Vintage check: /tmp/check_twolights3.py (run 2026-11-22).
    To Nov 11, 2026 (the page's evident vintage): twolights
    45.74% / 1.16 / -51.52%; since-2016 54.69% / -51.52%;
    $1 -> $71.4 over Nov 2016-Nov 11 (page ~$77). TQQQ B&H
    40.40% to Nov 11 vs 37.16% to Nov 20 (published 39.9%).
    Month-end MaxDD -51.0% (not a convention artifact).
  - Gap-closing 2026-11-22: report research_2026-11-22.md
    Validation addendum (rounds 1-3); round-3 detail
    hidden_files/round3_twolights.md; scripts hidden_files/
    round3_scripts/twolights_r3.py. Headline: step down one
    gear the day after a crash day 45.64% / 1.17 / -46.58%
    (closest joint match yet, TESTED NOT ADOPTED — see D10);
    t+1..t+2 step-down 44.89% / -44.83%. NOT closed.
  - Monthly-table recovery (2026-11-22, promotion package):
    hidden_files/twolights_page_results_api_2026-11-22.json
    (page's public-API payload, full daily equity series);
    hidden_files/round3_scripts/twolights_monthly_compare.py.
    Page monthlies: Jan 2022 -25.65% (= base, exact), Mar 2022
    +23.47% (base +0.05%), Jun 2022 +3.91% (base +0.08%),
    Sep 2021 -11.81% (base -15.16%). Refutes the January-exit
    mechanism; gap is a Feb-Mar 2022 re-entry difference.
  - Runner trial (promotion package, 2026-11-22): run through
    run_all_strategies.py (--strategy strategy_twolights,
    TAA_OFFLINE=1, TAA_FMP_FALLBACK=0, pandas 3.1.1 venv).
    Runner rows (full history 1999-09-07 -> 2026-11-20):
    twolights 27.65% / 0.82 / -51.52%; twolights_ndx 24.57% /
    0.74 / -52.44%; 2 modes planned, 0 omitted, 0 warnings.
    Runner curve sliced to the published window reproduces the
    standalone headline EXACTLY (twolights +54,972% / 45.66% /
    1.16 / -51.52%; ndx +29,082% / 40.25% / 1.06 / -52.44%);
    in-memory harness max |runner-equity - AlgoResult.equity|
    = 0.0 for both modes. Full trial in §9 of
    docs/specs/strategy_twolights.md.
  - Paper map row: data/paper_algorithm_map.csv (twolights row,
    D8/D10 annotated).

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

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402
from result import AlgoResult  # noqa: E402

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads
# data/taa_prices.csv directly (Yahoo adjusted closes) via
# ensure_cache (registered builder pull_taa_prices.py). SELF_LOADING
# exempts it from the runner's panel filter, but the declaration is
# kept so the CI test and declare-then-use checks pass.
DATA_SOURCES = {
    "yahoo": ["QQQ", "TQQQ", "QLD", "BIL", "SMH", "SPY", "NDX"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm parameters — the single place to update rules.
# Roles are per-algorithm (ticker-role convention): Algo logic reads
# tickers from self.config["tickers"], never from literals.
TICKERS = ["QQQ", "TQQQ", "QLD", "BIL", "SMH", "SPY", "NDX"]
VOL_WINDOW = 21  # Nasdaq vol window, sessions (D5)
VOL_MAX = 0.28  # vol must be below 28%/yr for the calm light
RATIO_WINDOW = 126  # SMH/QQQ ratio moving-average window (D6)
CRASH_STD_WINDOW = 63  # crash-day std window, sessions (D2)
CRASH_SIGMA = 2.0  # crash day = return worse than -2 SD
CRASH_MEMORY = 21  # crash remembered for 21 sessions (D3)
COST = 0.0  # gross, 0 bps (D7). Page cost rows: 20bps -> 40.09%/yr.
START = "2010-02-01"  # published backtest start
SINCE2016 = "2016-01-01"  # second published window


def _load_prices() -> pd.DataFrame:
    """Daily adjusted closes from data/taa_prices.csv (through
    2026-11-20). Trading-day index = days QQQ trades (the panel
    is a union grid with NaN rows on days some tickers do not
    trade). The panel is a registered cache
    (data/ensure_cache.py -> pull_taa_prices.py); a missing file
    is rebuilt by its builder, or fails loudly under
    TAA_OFFLINE=1 naming the manual step — never silently
    degraded."""
    px = pd.read_csv(
        ensure_cache("taa_prices.csv"),
        parse_dates=["Date"],
        usecols=["Date", "QQQ", "TQQQ", "QLD", "BIL", "SMH", "SPY", "NDX"],
    )
    px = px.sort_values("Date").set_index("Date")
    px.index = pd.to_datetime(px.index).tz_localize(None).astype("datetime64[ns]")
    px = px[px["QQQ"].notna()]
    return px


# ============================================================
# TWOLIGHTS MODE REGISTRY
# ============================================================
TWOLIGHTS_MODE_REGISTRY = {
    "twolights": {
        "label": "Tactfolio Two Lights v3, daily, TQQQ when NDX 21d vol < 28%/yr AND SMH/QQQ above 126d avg, else QLD unless crash day in last 21 sessions then BIL; vol/crash on QQQ (primary, as published)",
        "tickers": {
            "signal": "QQQ",
            "levered": "TQQQ",
            "mid": "QLD",
            "cash": "BIL",
            "chip": "SMH",
            "benchmark": "SPY",
        },
        "signal": "QQQ",
        "citation": (
            "Tactfolio Two Lights v3 (2026-11-11): two-light gate "
            "on Nasdaq vol and chip leadership, three-gear ladder "
            "TQQQ/QLD/BIL, daily close execution. Published "
            "46.7%/yr, worst -45% (Feb 2010-Nov 2026); since 2016 "
            "55.5%/yr, worst -44.7%."
        ),
    },
    "twolights_ndx": {
        "label": "Tactfolio Two Lights v3, daily, same rule with vol/crash computed on the ^NDX index instead of QQQ (sensitivity for the D1 proxy choice)",
        "tickers": {
            "signal": "NDX",
            "levered": "TQQQ",
            "mid": "QLD",
            "cash": "BIL",
            "chip": "SMH",
            "benchmark": "SPY",
        },
        "signal": "NDX",
        "citation": (
            "Sensitivity mode: the page's lights are defined on the "
            "Nasdaq 100 index itself; this mode tests whether "
            "computing vol and crash days on ^NDX instead of the "
            "QQQ ETF changes the result."
        ),
    },
}

MODE_REGISTRY = TWOLIGHTS_MODE_REGISTRY

# Declared modes (AGENT_PROCEDURES §4.2): the runner's MODES declaration
# wins over registry inference.
MODES = {"TwoLights": ["twolights", "twolights_ndx"]}


class TwoLights(Algo):
    """Tactfolio Two Lights v3 (2026)."""

    SELF_LOADING = True  # self-loads its own panel; ignores the runner's panel (see run)

    def __init__(self, signal="QQQ", mode="twolights", config=None, **kwargs):
        if config is None:
            config = TWOLIGHTS_MODE_REGISTRY[mode]
        # Own copy of the registry entry (AGENT_PROCEDURES §4.2).
        self.config = dict(config)
        self.config["tickers"] = dict(config["tickers"])
        self.signal = signal
        self.mode = mode
        super().__init__(min_history_days=RATIO_WINDOW + 25, **kwargs)

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "TwoLights":
        key = mode if mode in TWOLIGHTS_MODE_REGISTRY else mode.lower()
        if key not in TWOLIGHTS_MODE_REGISTRY:
            raise ValueError(f"Unknown TwoLights mode: {mode}")
        cfg = TWOLIGHTS_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return TwoLights(signal=cfg["signal"], mode=key, config=cfg, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> AlgoResult:
        # price_df is accepted and ignored: SELF_LOADING — the runner
        # passes its shared panel, but this strategy self-loads its own
        # panel (see _load_prices) and never touches price_df.
        prices = _load_prices()
        tickers = self.config["tickers"]
        sig_t = tickers["signal"]
        cols = [tickers["levered"], tickers["mid"], tickers["cash"]]
        # The ratio leg is always SMH/QQQ (D6), even in the ndx mode —
        # keep QQQ in the subset regardless of the signal ticker.
        keep = [sig_t, tickers["levered"], tickers["mid"], tickers["cash"], tickers["chip"], "QQQ"]
        prices = prices[list(dict.fromkeys(keep))]
        idx = prices.index
        sig = prices[sig_t].replace(0, np.nan)
        # No lookahead: every indicator at t uses data through t only.
        logret = np.log(sig / sig.shift(1))
        # Light 1: 21d vol annualised (D5).
        vol21 = logret.rolling(VOL_WINDOW).std(ddof=1) * np.sqrt(252.0)
        light1 = vol21 < VOL_MAX
        # Light 2: SMH/QQQ ratio above its 126d average (D6).
        ratio = prices[tickers["chip"]] / prices["QQQ"]
        light2 = ratio > ratio.rolling(RATIO_WINDOW).mean()
        # Crash day: return worse than -2 SD of the previous 63
        # sessions (D2); remembered for 21 sessions (D3).
        sd63 = logret.rolling(CRASH_STD_WINDOW).std(ddof=1).shift(1)
        crash_day = logret < -CRASH_SIGMA * sd63
        crash_mem = crash_day.rolling(CRASH_MEMORY).max() > 0

        B = pd.DataFrame(0.0, index=idx, columns=cols)
        gear = pd.Series(np.nan, index=idx)
        both_green = light1 & light2
        B.loc[both_green, tickers["levered"]] = 1.0
        gear[both_green] = 3
        mid = (~both_green) & (~crash_mem)
        B.loc[mid, tickers["mid"]] = 1.0
        gear[mid] = 2
        low = (~both_green) & crash_mem
        B.loc[low, tickers["cash"]] = 1.0
        gear[low] = 0

        # No zero-filling through the warmup: trim to the first day
        # all three indicators are computable. NOTE: boolean
        # comparisons never yield NaN (ratio > NaN is False, not
        # NaN), so first_valid_index() on the boolean lights is
        # useless — use explicit row counts instead. The binding
        # constraint is the 126-session ratio MA (position 125);
        # vol needs 21 and the crash memory 64+20=84 sessions.
        first_valid = idx[RATIO_WINDOW - 1]
        B = B.loc[first_valid:]
        gear = gear.loc[first_valid:]
        light1 = light1.loc[first_valid:]
        light2 = light2.loc[first_valid:]
        crash_mem = crash_mem.loc[first_valid:]

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        # B holds the weights DECIDED at close t (Convention A, #102):
        # the runner and AlgoResult apply B.shift(1) for next-close
        # execution. Returning pre-shifted weights would double-lag.
        res = AlgoResult(X=Xg[cols], B=B)
        res.mode = self.mode
        res.daily_turnover = B.diff().abs().sum(axis=1)  # AlgoResult.turnover is a read-only property
        res.gear = gear
        res.light1 = light1
        res.light2 = light2
        res.crash_mem = crash_mem
        return res


__all__ = ["TwoLights", "TWOLIGHTS_MODE_REGISTRY", "MODE_REGISTRY"]

# ============================================================
if __name__ == "__main__":

    def _stats(eq: pd.Series):
        n = len(eq)
        yrs = n / 252.0
        cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
        r = eq.pct_change().dropna()
        sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
        maxdd = float((eq / eq.cummax() - 1.0).min())
        return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

    def _dd_episodes(eq: pd.Series, topn: int = 3):
        dd = eq / eq.cummax() - 1.0
        out = []
        i = 0
        arr = dd.values
        while i < len(arr):
            if arr[i] < -0.01:
                j = i
                while j + 1 < len(arr) and arr[j + 1] < 0:
                    j += 1
                out.append((eq.index[i].date(), eq.index[j].date(), float(arr[i : j + 1].min())))
                i = j + 1
            else:
                i += 1
        return sorted(out, key=lambda e: e[2])[:topn]

    print(
        "Source (Tactfolio Two Lights v3, Feb 2010-Nov 2026): 46.7%/yr, "
        "worst -45%; since 2016: 55.5%/yr, worst -44.7%; SPY 14.3%/-34%, "
        "TQQQ 39.9%/-82%; $1 -> ~$77 over 10y vs $4 SPY, $24 TQQQ"
    )
    print("Ours: data/taa_prices.csv (->2026-11-20), gross (0 bps)")
    _px = _load_prices()
    _spy = (1.0 + _px["SPY"].pct_change(fill_method=None).fillna(0.0)).cumprod()
    for _smoke_mode in TWOLIGHTS_MODE_REGISTRY:
        _smoke_algo = TwoLights.from_registry(_smoke_mode)
        _res = _smoke_algo.run(price_df=_px)
        _pub = _res.equity.loc[START:] / _res.equity.loc[START:].iloc[0]
        _c, _s, _d, _a, _b = _stats(_pub)
        _s16 = _res.equity.loc[SINCE2016:] / _res.equity.loc[SINCE2016:].iloc[0]
        _c16, _s16s, _d16, _, _ = _stats(_s16)
        _fc, _fs, _fd, _fa, _fb = _stats(_res.equity)
        _spy_pub = _spy.loc[START:] / _spy.loc[START:].iloc[0]
        _sc, _ss, _sd, _, _ = _stats(_spy_pub)
        print(
            f"{_smoke_mode}: FULL {_a} -> {_b}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} total={_pub.iloc[-1] - 1:+.1%}"
        )
        print(f"  since-2016: CAGR={_c16:.2%} Sharpe={_s16s:.2f} MaxDD={_d16:.2%} total={_s16.iloc[-1] - 1:+.1%}")
        print(f"  SPY same window: CAGR={_sc:.2%} Sharpe={_ss:.2f} MaxDD={_sd:.2%}")
        print(f"  full-history {_fa} -> {_fb}: CAGR={_fc:.2%} Sharpe={_fs:.2f} MaxDD={_fd:.2%}")
        print(
            "  gear shares: "
            + ", ".join(f"{int(g)}x:{float((_res.gear == g).mean()):.1%}" for g in (3, 2, 0))
            + f"; avg daily turnover {float(_res.daily_turnover.mean()):.3f}"
        )
        print("  worst drawdowns: " + "; ".join(f"{a}..{b} {d:.1%}" for a, b, d in _dd_episodes(_pub)))
        # Same-day execution diagnostic (D4): the page trades at the
        # daily close, not next-close. res.B already holds the weights
        # DECIDED at close t (Convention A), so apply them directly to
        # the same day's return — crediting the signal day's return,
        # as the page's convention implies.
        _b_sd = _res.B.fillna(0.0)
        _port_sd = (_b_sd * (_res.X[["TQQQ", "QLD", "BIL"]] - 1.0)).sum(axis=1)
        _eq_sd = (1.0 + _port_sd.fillna(0.0)).cumprod().loc[START:]
        _eq_sd = _eq_sd / _eq_sd.iloc[0]
        _cc, _ss, _dd, _, _ = _stats(_eq_sd)
        _eq16 = (1.0 + _port_sd.fillna(0.0)).cumprod().loc[SINCE2016:]
        _eq16 = _eq16 / _eq16.iloc[0]
        _c16sd, _, _d16sd, _, _ = _stats(_eq16)
        print(
            f"  same-day exec (page convention): CAGR={_cc:.2%} Sharpe={_ss:.2f} "
            f"MaxDD={_dd:.2%} total={_eq_sd.iloc[-1] - 1:+.1%}; since-2016 CAGR={_c16sd:.2%} MaxDD={_d16sd:.2%}"
        )
    print("Published: 46.7%/yr, worst -45% (Feb 2010-Nov 2026); since 2016: 55.5%/yr, worst -44.7%")
