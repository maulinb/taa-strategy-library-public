#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - This file is SANDBOX RESEARCH ONLY (not a library strategy, not
    promoted, no PR). It builds the Vermeulen ACS ladder at the
    100-DAY horizon — plain, and with the asymmetric 20-day exit —
    for Maulin's standing follow-up. On 2026-11-22, after the
    horizon sweep, the recommendation was to keep the promoted
    150d as-is and the 100d was set aside (worst SPX horizon from
    1995 on the proxy panel). Maulin pushed back the same day —
    "The 100 day wasn't so bad" — pointing at its post-2008
    drawdown behaviour, and on 2026-11-24 ordered the algorithm
    items done. This file is the graded evidence for that
    decision; the promotion decision itself is his.
  - The ladder, hierarchy and test are Vermeulen's own public
    statements, as documented in strategy_vermeulen.py and
    research/sandbox/sandbox_strategy_vermeulen_horizons.py:
    SPY -> TLT -> UUP -> UDN -> BIL, hold the first rung whose
    price is above its RISING moving average, monthly month-end
    selection, next-close execution. Vermeulen states two
    horizons (20-day timing, 150-day long-term stage test); the
    100-day horizon is OUR variant, not his rule.
  - Prior results this file is graded against (all 2026-11-22,
    same conventions per panel — see WHERE TO FIND RESULTS):
    * Real-ETF sweep (sandbox_strategy_vermeulen_horizons.py,
      attempt-36 tree): h_spy_100d published window (2008-01-31 ->
      2026-08-31) 10.82% / 0.80 / -21.30% — the SHALLOWEST MaxDD
      of any plain SPX horizon post-2008 (150d -22.43%, 200d
      -24.46%, 10-month -28.17%) — at 10.45% / 0.77 full window.
      Control h_spy_150d: 13.06% / 0.92 / -22.43% published,
      12.50% / 0.89 / -22.43% full. i150_asymexit20 (150d entry,
      20d exit): 11.54% / 0.90 / -19.39% published, 11.60% /
      0.91 / -19.39% full. NO 100d+asymexit20 mode existed — it
      is the genuinely new mode here.
    * From-1995 proxy slice (vermeulen_ma1995_window_slice.py,
      proxy panel): p_spx_100d was the WORST SPX horizon from
      1995 in both eras — 1995->2007 6.59% / 0.57 / -20.95%,
      1995->2026 8.27% / 0.67 / -21.65% — vs p_spx_150d 11.19% /
      0.88 pre-2008 and 10.15% / 0.79 full. NO p_spx_100d_asymexit20
      mode existed either.
  - RULE (Maulin, 2026-11-21): never tune a parameter to
    force-match the vendor's published ACS figures (+945.44%
    cumulative / -5.96% MaxDD, 2008 -> Aug 2026, hypothetical,
    unaudited). The 100d is graded as-is, honestly, win or lose.
    Proxy evidence alone has never justified a change to the
    promoted strategy_vermeulen.py, and this file follows the
    same rule.
  - HYBRID EXTENSION (2026-11-24, later the same day): Maulin
    asked "Can you hybridize Vermeulen's 100 and 150?" Five
    hybrid forms combining the PLAIN 100d and PLAIN 150d
    ladders were PRE-REGISTERED — definitions fixed in
    ALGORITHM INTUITION below before the grading run — and
    graded on both panels against the plain parents re-measured
    in the same run: H1 50/50 weight blend, H2 agreement
    (safer rung on disagreement), H3 fast-in/slow-out (100d
    entries, 150d exits), H4 slow-in/fast-out (the mirror),
    H5 = H1 plus the asymexit20 overlay on the equity rung.
    The hybrids are OUR construction entirely — Vermeulen
    publishes no combined-horizon rule. Verdict in WHERE TO
    FIND RESULTS.
  - EXIT-COMBO EXTENSION (2026-11-24, later still): Maulin
    asked "Can you try different exit combos?", following the
    hybrid finding that exit-on-either-trips shallows the
    drawdown at a return cost. Eight exit combinations were
    PRE-REGISTERED — definitions fixed in ALGORITHM
    INTUITION below before the grading run — and graded on
    BOTH bases (150d primary, 100d secondary) and both
    panels: X1 exit-50d, X2 exit-either-100/150, X3
    exit-slope, X4 exit-confirm2, X5 exit-hysteresis, X6
    exit-staged, X7 exit-vix30, X8 exit-dd10. Only the
    EQUITY rung's exit trigger varies; entries and every
    other rung follow the plain ladder. The benchmark to
    beat is the family's existing fast exit, asymexit20
    (-19.39% MaxDD at 11.54% CAGR on the 150d base,
    published window). All eight combos are OUR
    constructions; Vermeulen publishes no exit rule beyond
    the ladder walk itself. Verdict in WHERE TO FIND
    RESULTS.

ALGORITHM INTUITION:
  Identical ladder to the promoted rule — walk SPY -> TLT ->
  UUP -> UDN -> BIL top-down at each month-end and hold the
  first rung whose price is above its RISING moving average —
  with the MA length set to 100 trading days instead of 150.
  The 100d memory is the middle of the horizon curve: faster
  than the 150d at genuine tops (it leaves equities and bonds
  weeks earlier, which is where its shallower post-2008
  drawdowns come from), but still slow enough to ignore most
  intra-quarter chop. The asymexit20 variant keeps 100d
  entries and exits the HELD rung on the fast 20-day test —
  the same asymmetry that cut the 150d's MaxDD from -22.43% to
  -19.39% at a -1.5pp CAGR cost. The question is whether the
  100d's drawdown edge survives the faster exit, or whether
  the two speed-ups compound into whipsaw.
  HYBRIDS (class VermeulenACSHybrid; pre-registered
  2026-11-24): let r100(t), r150(t) be the two plain ladders'
  rung indices at t (0 = equity rung, riskiest; 4 = terminal
  cash rung, safest), taken from their daily Convention-A
  decision-weight frames aligned on the union index and
  forward-filled; the hybrid starts at the first date both
  parents are fully invested. H1 blend5050: weights =
  0.5*B100 + 0.5*B150. H2 agreement: one-hot at
  max(r100, r150) — the agreed rung when the ladders agree,
  the SAFER of the two when they disagree. H3
  fast-in/slow-out (stateful): h starts at r150; if
  r100(t) < h(t-1) adopt r100 (ENTRY — the 100d ladder sits
  on a riskier rung, take its rung at once); elif
  r150(t) > h(t-1) adopt r150 (EXIT — the 150d ladder sits
  on a safer rung, take its rung); else hold; entry wins
  when both fire. H4 slow-in/fast-out is the mirror (exit
  rule first: if r100(t) > h(t-1) adopt r100; elif
  r150(t) < h(t-1) adopt r150; else hold). H5: H1's decision
  weights at each month-end, plus the asymexit20 overlay on
  the EQUITY rung only — if the blend holds the equity rung
  and it fails the rising-20d test at that month-end, the
  whole equity weight moves to the terminal cash rung; the
  adjusted decision weights are then forward-filled exactly
  as the parents' B is built. The bet: the 100d's fast
  deterioration signal and the 150d's patient recovery
  signal are different information — a combination might
  keep the 100d's 2022-style early exit without paying its
  bear-rally re-entry tax.
  EXIT COMBOS (class VermeulenACSExitCombo; pre-registered
  2026-11-24): the plain ladder walk is left untouched
  except at the EQUITY rung. Definitions: at each month-end
  t the BASE WALK picks the first rung passing the base
  test (price above its RISING SMA(base), base = 150 or
  100); the STEP-DOWN pick is the base walk's pick when the
  equity rung is treated as failed (first non-equity rung
  passing the base test, else the terminal cash rung).
  Every trigger is evaluated at month-ends only, on
  month-end closes, and — like the parent asym modes, whose
  fast exit test applies to the HELD rung — a trigger can
  only vacate a HELD equity position (held from the
  previous month-end); it never blocks an entry, and once
  the equity rung is vacated the position IS the step-down
  pick and every later month is the plain walk until the
  base walk re-enters equity. Tests on the equity rung:
  Tk(t) = price above a RISING SMA(k). The battery:
  X1 exit50d — held equity is vacated when T50 fails
  (asymexit50 restricted to the equity rung). X2
  exiteither100 — held equity is vacated when the OTHER
  horizon's test fails (150d base: T100; 100d base: T150);
  re-entry is the plain base rule, so X2 can re-enter while
  the other test still fails. X3 exitslope — held equity
  is vacated only when BOTH legs of the base test are
  broken at t (price < SMA(base) AND SMA(base) falling vs
  the prior day); a single-leg failure is held through.
  X4 exitconfirm2 — held equity survives the FIRST
  consecutive month-end base-test failure and is vacated
  only on the SECOND; a passing month-end resets the
  count. X5 exithyst — held equity is vacated when EITHER
  T100 or T150 fails, and equity can be (re-)entered only
  when BOTH pass (fast out, slow back in). X6 exitstaged —
  stateless on (T100, T150): equity weight 1 when both
  pass, 0 when T150 fails (the base walk then governs,
  stepping down if the base had picked equity), and 0.5
  when T150 passes but T100 fails, with the other 0.5 on
  the step-down pick. X7 exitvix — held equity is vacated
  when the base test fails (the plain walk) OR ^VIX closes
  above 30 at the month-end (^VIX starts 1990-01-02; before
  that the VIX leg is inert and cannot fire). X8 exitdd10
  — held equity is vacated when the base test fails OR
  the equity close is at least 10% below its peak
  month-end close since entry (the peak resets on every
  entry). The battery's selection dates require the
  longest test window (position >= 150 sessions) on BOTH
  bases, so every combo shares the 150d parent's first
  selection (real 2008-01-31; proxy ~Dec 1986). The bet:
  the drawdown shallowing the hybrid section found in
  exit-on-either-trips is one point on a curve — trigger
  choice (level, slope, persistence, staging, an
  independent volatility trip, a trailing stop) trades
  whipsaw against tail depth, and the right point might
  beat asymexit20's terms instead of merely interpolating
  toward them.

WHEN IT WORKS:
  Post-2008-style regimes: orderly trends punctuated by sharp,
  short corrections (2011, 2015-16, COVID, 2022). The 100d test
  fails weeks before the 150d test at a top, so the ladder is
  already in a defensive rung when the worst weeks arrive —
  on the real-ETF panel its published-window MaxDD (-21.30%)
  is the shallowest of the plain SPX horizons, and in the 2022
  episode window it lost -2.78% on the proxy panel where the
  150d lost -9.71% and the 200d -15.00%.

WHEN IT DOESN'T:
  The pre-2008 regimes punish it. From 1995 on the proxy panel
  the 100d is the worst SPX horizon in BOTH eras: the 1998 LTCM
  selloff whipsawed it exactly like the 150d (-14.61% episode
  return, -20.25% in-window MaxDD) but it recovered less of
  the 1999-2007 bull (6.59% CAGR 1995->2007 vs the 150d's
  11.19% and the 200d's 13.48%), and through the dot-com bear
  it made +5.02% where the 200d made +27.37% — the faster test
  re-enters equities into bear-market rallies the slow tests
  sit out. Fast crashes inside a selection interval (Oct
  2008, Mar 2020) still cannot be exited mid-month at any
  horizon. The asymexit20 variant adds the known whipsaw tax:
  on the 150d it multiplied rung changes ~3.7x (2.1 -> 7.7/yr)
  and cut SPY occupancy from 74.4% to 52.9%.

PAPER-UNIQUE ITEMS:
  - The five-rung hierarchy and the price-above-RISING-MA test
    are Vermeulen's; the 100-day horizon is NOT — he publishes
    20-day and 150-day tests only. Every mode in this file is
    therefore labeled OUR variant, never "the ACS 100-day rule".
  - The asymmetric 20d exit is also ours (first graded on the
    150d in the 2026-11-22 sweep, later promoted beside the
    150d as acs_spy_150d_asymexit20, PR #270). Applying it to
    the 100d is a second-order variant: fast exit on a
    medium-speed entry.
  - The five hybrid forms (H1-H5) are entirely ours — no
    vendor source combines the horizons. Two stated
    simplifications vs the parent modes: H5's overlay moves
    the equity weight to CASH when the 20d test fails, where
    the parent asym modes' walk continues down the hierarchy
    to the next rung passing its entry test; and H3/H4 are
    evaluated on the daily decision frame (the parents only
    change at month-ends, so this is exactly a month-end
    state machine).
  - The eight exit combos (X1-X8) are entirely ours too.
    Stated conventions vs a textbook trailing stop / VIX
    gate: every trigger is observed at MONTH-END closes
    only (the ladder's own cadence — a daily-observed X8
    stop or X7 gate would trip strictly more often), and
    X8's peak is the peak MONTH-END close since entry, not
    the intraday peak. X7's ^VIX comes from the same repo
    panel (data/taa_prices.csv); it exists from 1990-01-02,
    so on the proxy panel's 1987-start window the VIX leg
    is inert until 1990 (^VXO is not in the panel).
  - Panels: the real-ETF panel (SPY/TLT/UUP/UDN/BIL adjusted
    closes, dividends included) cannot start before 2008 —
    UUP/UDN inception 2007-03-01, BIL 2007-05-30 — so the
    pre-2008 grading uses the proxy panel (SPX = ^GSPC
    price-only, LTT = VUSTX, DXY = DX-Y.NYB, IDXY = synthetic
    inverse dollar, BIL = synthetic ^IRX accrual), exactly as
    the prior from-1995 work did. Proxy CAGRs are lower bounds
    (no equity dividends, ~2pp/yr) and are NEVER compared
    against real-ETF CAGRs as if like-for-like; each panel is
    graded against its own controls, re-measured in the same
    run.

DRAWDOWN ANATOMY:
  - Real-ETF 100d (h_spy_100d, prior sweep, observed
    2026-11-22): published-window MaxDD -21.30%, the shallowest
    plain SPX horizon post-2008; full-window MaxDD also
    -21.30%. The 150d's worst episode (Dec 2008 -> Jul 2009,
    -22.43%, a TLT-leg drawdown after rotating into the
    flight-to-safety top) is the episode the 100d most improves.
  - Proxy 100d (p_spx_100d, from-1995 slice, observed
    2026-11-22): 1998 LTCM episode -14.61% return / -20.25%
    in-window MaxDD (identical to the 150d — both rode SPX
    into August 1998 and rotated late); dot-com bear +5.02% /
    -16.60% (vs 200d +27.37% / -11.19%); GFC -4.00% / -15.84%
    (vs 150d -0.67% / -10.90%); 2022 -2.78% / -13.91% (best of
    the SPX horizons in that episode).
  - Real-ETF 100d plain (this file, observed 2026-11-24):
    worst episode is NOT a crash — Dec 2014 -> Aug 2015,
    -21.30% (peak 2014-12-29, trough 2015-08-25, recovered
    2017-07-19; SPY at peak AND trough — the 2015-16 growth
    scare grind, which the monthly ladder rode in equities).
    Second: Dec 2008 -> Mar 2009, -21.04% (TLT at peak, UUP
    at trough; GFC episode return -11.02% vs the 150d's
    +5.82% — the 100d rotated into the TLT top later and out
    of the recovery earlier). Third: Feb-Mar 2020, -18.50%
    (identical to the 150d — same month-end trap).
  - Real-ETF 100d + asymexit20 (this file, observed
    2026-11-24): worst Jan 2015 -> Aug 2015, -20.96% (TLT at
    peak, SPY at trough, recovered 2018-01-04 — the grind
    again; the fast exit cannot dodge a slow bleed). The
    Dec-2008 episode is cut to -18.17% and COVID turns
    +13.52% (vs -2.77% plain), but a NEW episode appears:
    Aug-Oct 2011, -17.23% (TLT at peak and trough; episode
    return -6.07% vs the plain 100d's +13.92% — the 20d exit
    whipsawed the debt-ceiling V-recovery). Lesson: on the
    100d the fast exit is nearly free post-2008 (published
    CAGR +0.02pp, Sharpe +0.06, MaxDD -0.34pp better) but it
    redistributes the drawdown into V-shaped episodes rather
    than removing it, and its MaxDD (-20.96%) is still worse
    than the 150d+asymexit20's -19.39%.
  - Proxy 100d + asymexit20 (this file, observed 2026-11-24):
    worst episode of the WHOLE from-1995 study — Jun 2003 ->
    Jun 2006, -24.82% (peak 2003-06-17 SPX, trough 2006-06-23
    IDXY, recovered only 2008-12-18): three years of mid-2000s
    chop where the 20d exit kept ejecting the ladder into
    defensive rungs and the 100d entry kept re-entering late.
    Mechanism: two medium/fast tests compound into whipsaw in
    a sideways regime — the exact failure the plain horizons
    avoid by patience. Pre-2008 CAGR 6.36% (still the worst
    horizon) with the worst MaxDD: the asym exit makes the
    100d's bad era worse, not better.
  - Hybrids (this file, observed 2026-11-24): H1
    blend5050's worst episode is the parents' shared
    Dec 2008 -> Jul 2009 TLT-leg drawdown, cut to -19.60%
    (peak 2008-12-30, trough 2009-07-10) — blending halves
    neither parent but lands between them on return and
    shallower than both on depth; its 2015-16 grind is cut
    to -15.80% (vs the plain 100d's -21.30%). H3
    fast-in/slow-out DEEPENS that same episode to -25.56%
    — the worst MaxDD of any real-ETF form in this file —
    because fast entries kept re-buying risk into the 2009
    bear rallies while exits waited for the slow ladder
    (recovery only 2010-03-17). H5's cash transfer caps
    every episode (worst -18.39%, same Dec 2008 episode)
    at the cost of a 25.4% mean BIL weight. On the proxy
    panel H4 slow-in/fast-out posts a -30.86% full-window
    MaxDD — the worst of the from-1995 study — while H5's
    pre-2008 MaxDD (-14.44%) is the shallowest of any form
    in that era.
  - Exit combos (this file, observed 2026-11-24): X4
    exitconfirm2 on the 150d base and X3 exitslope on the
    100d base both post a -33.72% real-panel MaxDD — the
    COVID crash ridden IN SPY (peak 2020-02-19 -> trough
    2020-03-23, SPY at peak AND trough, recovered Mar-Apr
    2021): at the Feb-2020 month-end the failure was either
    unconfirmed (X4's count = 1) or single-leg (X3: price
    below the SMA but the SMA still rising), so both rules
    held equity through the fastest crash in the sample —
    the persistence that pays in grinds is exactly what a
    one-month crash punishes. X1 exit50d on the 150d base
    creates a NEW worst episode in the 2015-16 grind
    (-23.53%, peak 2014-12-29 -> trough 2015-08-25, SPY at
    both ends — deeper than the plain 100d's signature
    -21.30% grind) by whipsawing it 27 times. And the
    negative space matters: on the 150d base every other
    combo's worst episode is the parents' shared Dec 2008
    -> Jul 2009 TLT-leg drawdown at exactly -22.43% — no
    equity-rung exit shallows it, because the ladder is not
    in equities when it happens.
  - Observed vs inferred: all episodes are observed in our
    runs; no published Vermeulen figures exist for a 100-day
    variant (he does not publish one).

WHERE TO FIND RESULTS:
  - This file: research/sandbox/sandbox_strategy_vermeulen_100d.py
    (sandbox only; root strategy_vermeulen.py untouched; the
    horizons and proxy-horizons files untouched — the proxy
    modes run through the sibling VermeulenProxyHorizons class).
  - Report (after the run):
    ~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/vermeulen_100d_2026-11-24.md
  - Spec: docs/specs/strategy_vermeulen_100d.md
  - Data: repo panel data/taa_prices.csv, truncated to
    LAST_CLOSE 2026-11-19 (settled close; Nov 20 rows were
    partial intraday bars).
  - Conventions, real-ETF panel (identical to the horizons
    sweep): monthly month-end selection; next-close execution
    (Convention A — AlgoResult applies B.shift(1)); Sharpe vs
    zero on daily returns (mean/std * sqrt(252)); CAGR on
    n/252 years; gross 0 bps; dividends via adjusted closes.
    Windows: FULL = first selection -> 2026-11-19; PUBLISHED
    (post-2008) = 2008-01-31 -> 2026-08-31; COMMON = 2008-03-31
    -> 2026-08-31.
  - Conventions, proxy panel (identical to the proxy sweep /
    from-1995 slice): same selection and execution; Sharpe vs
    zero on daily returns; CAGR on calendar years (days/365.25,
    the trial's convention). Windows: W1995 = 1995-01-01 ->
    2026-11-19; PRE2008 = 1995-01-01 -> 2007-12-31; OVERLAP
    (post-2008) = 2008-01-01 -> 2026-08-31.
  - Controls (asserted in __main__; if any fails, the harness
    is broken, not the ladder): real-ETF v150_spy must
    reproduce 13.06%/0.92/-22.43% published and 12.50%/0.89/
    -22.43% full; v150_spy_asymexit20 must reproduce 11.54%/
    0.90/-19.39% published; v100_spy must reproduce 10.82%/
    0.80/-21.30% published; proxy p_spx_150d must reproduce
    the trial overlap 9.87%/0.76/-20.11% and the from-1995
    figures 10.15%/0.79/-20.25% (W1995) and 11.19%/0.88/-20.25%
    (PRE2008); proxy p_spx_100d must reproduce 8.27%/0.67/
    -21.65% (W1995) and 6.59%/0.57/-20.95% (PRE2008).
  - VERDICT (2026-11-24 run, this file; all controls passed
    exactly): Maulin's post-2008 observation is CORRECT and
    his pre-2008 problem is also real. Real-ETF published
    window: plain 100d 10.82%/0.80/-21.30% — shallowest MaxDD
    of the plain SPX horizons (150d -22.43%) and a far better
    2022 (-1.85% vs the 150d's -11.75%) — but -2.24pp CAGR
    and -0.12 Sharpe vs the 150d for that 1.13pp of MaxDD.
    The NEW 100d+asymexit20: 10.84%/0.86/-20.96% published —
    the fast exit is nearly free on the 100d (unlike its
    -1.5pp cost on the 150d), yet the mode still trails
    150d+asymexit20 on MaxDD (-19.39%) and both 150d modes on
    CAGR. Proxy from-1995: plain 100d worst SPX horizon in
    both eras (pre-2008 6.59%/0.57 vs 150d 11.19%/0.88);
    100d+asymexit20 improves the post-2008 overlap (10.31%/
    0.86/-20.58%, beating even the plain 150d there) but its
    pre-2008 MaxDD is -24.82% — the worst in the study — on
    a 2003-2006 whipsaw grind. The asym exit does NOT change
    the verdict: the 100d's deficit is entry timing in slow
    bears and chop, not exit speed. RECOMMENDATION: keep
    sandbox-only — the 100d pair is dominated by the promoted
    150d pair (worse CAGR and Sharpe in every era, worse
    MaxDD than 150d+asymexit20 post-2008, worst pre-2008
    record of any horizon); its genuine post-2008 drawdown
    edge is real but small and already captured better by
    the asymexit20 mode Maulin promoted. Full tables in the
    report above.
  - HYBRID VERDICT (2026-11-24 run, this file; all controls
    passed exactly and all eight pre-existing modes verified
    BIT-IDENTICAL by equity/B hash after the extension): NO
    hybrid passes the pre-registered bar (published Sharpe
    must beat BOTH plain parents — the 150d's 0.92 — with
    MaxDD no worse than the better parent's -21.30%, and not
    the worst form pre-2008). Real-ETF published window:
    H1 blend5050 12.02%/0.90/-19.60% — the near-miss: best
    MaxDD of any non-asym form (better than BOTH parents)
    and mid-parent CAGR, but Sharpe 0.90 < 0.92. H3
    fast-in/slow-out 12.56%/0.90/-25.56% — highest hybrid
    CAGR and a +5.98% GFC (matching the 150d, vs the 100d's
    -11.02%), but the WORST MaxDD of any real-ETF form: the
    asymmetry backfires in the Dec 2008 -> Jul 2009 TLT-leg
    episode. H4 slow-in/fast-out 11.70%/0.85/-20.21%. H2
    agreement 10.35%/0.78/-21.58% — dominated on the full
    window despite the best 2022 of any form (+4.53% real,
    vs the 100d's -1.85%). H5 blend+asymexit20 8.22%/0.72/
    -18.39% — the shallowest MaxDD of ALL real-ETF forms
    (beats even 150d+asymexit20's -19.39%) bought with cash
    drag (BIL mean weight 25.4%; the overlay fired at 60 of
    174 equity-held month-ends). Proxy pre-2008: every
    hybrid is mid-pack (Sharpe 0.70-0.83; the plain 100d
    remains the worst form at 0.57) and none approaches the
    plain 150d's 11.19%/0.88; H4's proxy full-window MaxDD
    is -30.86%, the worst in the from-1995 study. Mechanism:
    the two parents are the same ladder on the same
    month-ends — their signals are too correlated for
    combination to add information; the hybrids interpolate
    between the parents rather than diversifying them.
    RECOMMENDATION: no hybrid earns promotion over the
    promoted 150d pair; H1 blend5050 is the only form worth
    keeping on the shelf (it stays registered here, labeled).
    Full hybrid tables in the report's Hybrid section.
  - EXIT-COMBO VERDICT (2026-11-24 run, this file; all
    controls passed exactly — including the longrange
    1987-window proxy controls — and all 18 pre-existing
    modes verified BIT-IDENTICAL by equity/B hash after the
    extension): the pre-registered bar is the headline
    window (MaxDD improves >= 2pp vs the plain base at
    <= 0.5pp CAGR cost, OR Sharpe beats the base's).
    150d BASE: 0 of 8 pass, and NO combo dominates
    asymexit20 (11.54%/0.90/-19.39%) — every combo's MaxDD
    is -22.43% or worse, because the binding real-panel
    episode (Dec 2008 -> Jul 2009) is a TLT-leg drawdown:
    the ladder is in BONDS, and an equity-rung-only trigger
    cannot touch it. asymexit20 improves that episode
    precisely because its fast exit applies to the HELD
    rung, TLT included. X8 exitdd10 is EXACTLY the plain
    150d on the real panel (identical figures and exit
    counts — the 10% give-back trip never once binds before
    the 150d test fails). X2 exiteither100 (11.12%/0.81/
    -22.43%) is NOT H4 (11.70%/0.85/-20.21%): H4's edge is
    its whole-ladder fast exit, again the TLT rung. X1
    exit50d is the worst fast exit here (9.41%/0.71/-23.53%;
    27 of 35 exits whipsaw) and X4 exitconfirm2 rides the
    COVID crash in SPY (-33.72%). X3 exitslope is the
    cheapest defense on this base (12.68%/0.85; 9 exits, 4
    whipsaws) but buys no MaxDD. 100d BASE: 2 of 8 pass,
    both on the Sharpe clause — X6 exitstaged 12.18%/0.90/
    -21.04% (beats the plain base on ALL THREE figures and
    adds ZERO whipsaws: 8, the plain count, plus 9 partial
    reductions) and X5 exithyst 11.02%/0.82/-21.30%
    (marginal). X6 still does NOT dominate the 100d
    asymexit20 (10.84%/0.86/-20.96%): it wins CAGR by
    +1.34pp and Sharpe by +0.04 but its MaxDD is 0.08pp
    deeper. PROXY PRE-2008 flips the fast-exit verdict:
    X3 exitslope on the 150d base posts 13.09%/0.96 — the
    best pre-2008 figures of any 150d form graded — and
    repairs the 100d base's worst era (10.51%/0.81 vs the
    plain 6.59%/0.57); X4 confirm2 also beats both plain
    bases pre-2008; X1 exit50d posts the era's shallowest
    150d-form MaxDD (-13.84%). But the persistence forms
    pay for it in the full 1987 window (X3/X4 MaxDD
    -33.92%, the COVID month they held through).
    RECOMMENDATION: no exit combo displaces asymexit20 on
    either base; X6 exitstaged (100d base) and X3 exitslope
    (150d base, pre-2008/full-1987 strength) stay registered
    as labeled sandbox modes. Full tables in the report's
    Exit-combos section.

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
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import sandbox_strategy_vermeulen_proxy_horizons as _proxy_horizons  # noqa: E402
from sandbox_strategy_vermeulen_proxy_horizons import VermeulenProxyHorizons  # noqa: E402
from vermeulen_proxy_pre2008_trial import stats as _trial_stats  # noqa: E402

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

LAST_CLOSE = "2026-11-19"  # Nov 20 rows were partial intraday bars.
PRICES_PATH = os.path.join(REPO_ROOT, "data", "taa_prices.csv")

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads
# data/taa_prices.csv directly (Yahoo adjusted closes). SELF_LOADING
# exempts it from the runner's panel filter, but the declaration is
# kept so the CI test and declare-then-use checks pass.
DATA_SOURCES = {
    "yahoo": ["SPY", "TLT", "UUP", "UDN", "BIL"],
    "fmp": [],
    "csv": ["taa_prices.csv"],
}

# Hierarchy (top-down walk; last rung is the terminal cash rung) —
# identical to the promoted ladder and the horizons sweep.
HIERARCHY_SPY = ["SPY", "TLT", "UUP", "UDN", "BIL"]

# Config keys per mode (defaults as in sandbox_strategy_vermeulen_horizons.py:
# ma_days=150, freq="monthly", monthly_months=None, rising_required=True,
# confirm_months=1, exit_ma_days=None, equity_confirm_ma=None). This file
# uses only ma_days and exit_ma_days — the 100d modes mirror the 150d
# ladder EXACTLY except the MA length.
MODE_REGISTRY = {
    "v100_spy": {
        "label": "Vermeulen ladder, SPY rung, 100-day MA, monthly (OUR variant)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 100,
        "citation": "The 100d question: plain 100-day rising-MA trend test, same ladder as the promoted 150d.",
    },
    "v100_spy_asymexit20": {
        "label": "100d entry, 20d exit (fast exit, medium entry) (OUR variant)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 100,
        "exit_ma_days": 20,
        "citation": (
            "Enter a rung on the 100d test; exit the HELD rung when price falls below its RISING 20-day MA. "
            "Mirrors i150_asymexit20 with the entry horizon shortened to 100d."
        ),
    },
    "v150_spy": {
        "label": "Vermeulen ladder, SPY rung, 150-day MA, monthly (control)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 150,
        "citation": (
            "Control: the promoted acs_spy_150d rule. Must reproduce 13.06%/0.92/-22.43% "
            "published and 12.50%/0.89/-22.43% full."
        ),
    },
    "v150_spy_asymexit20": {
        "label": "150d entry, 20d exit (control)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 150,
        "exit_ma_days": 20,
        "citation": (
            "Control: the sweep's i150_asymexit20, promoted beside the 150d (PR #270). "
            "Must reproduce 11.54%/0.90/-19.39% published."
        ),
    },
}

# Declared modes (AGENT_PROCEDURES §4.2).
MODES = {"VermeulenACS100d": list(MODE_REGISTRY)}

# Proxy-panel grading modes (from-1995 era split). p_spx_100d,
# p_spx_150d and p_spx_150d_asymexit20 already exist in the sibling
# file's PROXY_MODE_REGISTRY and are re-measured here through that
# class; p_spx_100d_asymexit20 is NEW and is supplied as an injected
# config (the sibling class accepts an explicit config for a mode
# name outside its registry).
PROXY_NEW_CONFIGS = {
    "p_spx_100d_asymexit20": {
        "label": "Proxy ladder, 100d entry, 20d exit (fast exit, medium entry)",
        "hierarchy": ["SPX", "LTT", "DXY", "IDXY", "BIL"],
        "ma_days": 100,
        "exit_ma_days": 20,
        "citation": (
            "Enter a rung on the 100d test; exit the HELD rung when price falls below its RISING 20-day MA. "
            "Proxy-panel twin of v100_spy_asymexit20, for the from-1995 era split."
        ),
    },
}
PROXY_GRADE_MODES = ["p_spx_100d", "p_spx_100d_asymexit20", "p_spx_150d", "p_spx_150d_asymexit20"]

# Hybrid modes (2026-11-24): combinations of the PLAIN 100d and
# PLAIN 150d ladders, pre-registered in ALGORITHM INTUITION above.
# Rung index convention: 0 = equity rung (riskiest) ... 4 =
# terminal cash rung (safest), following the hierarchy order.
_HYBRID_FORMS = [
    (
        "blend5050",
        "H1 blend 50/50",
        "Daily decision weights = mean of the plain 100d and plain 150d ladders' weights.",
    ),
    (
        "agreement",
        "H2 agreement / safer-on-disagreement",
        "Hold the rung both ladders agree on; on disagreement hold the SAFER (later) of the two rungs.",
    ),
    (
        "fastin_slowout",
        "H3 fast-in / slow-out",
        "Enter a riskier rung when the 100d ladder does; exit to a safer rung only when the 150d ladder does (stateful; entry wins ties).",
    ),
    (
        "slowin_fastout",
        "H4 slow-in / fast-out",
        "Enter a riskier rung only when the 150d ladder does; exit to a safer rung when the 100d ladder does (stateful mirror of H3; exit wins ties).",
    ),
    (
        "blend5050_asymexit20",
        "H5 blend 50/50 + asymexit20 on the equity rung",
        "H1 decision weights; at each month-end, if the blend holds the equity rung and it fails the rising-20d test, the equity weight moves to the terminal cash rung.",
    ),
]

HYBRID_MODE_REGISTRY = {
    f"v100150_{form}": {
        "label": f"Vermeulen 100d/150d hybrid, {label} (OUR construction)",
        "panel": "real",
        "form": form,
        "hierarchy": HIERARCHY_SPY,
        "citation": f"{label}: {desc} Parents: v100_spy + v150_spy. Pre-registered 2026-11-24.",
    }
    for form, label, desc in _HYBRID_FORMS
}

PROXY_HYBRID_MODE_REGISTRY = {
    f"p_spx_100150_{form}": {
        "label": f"Vermeulen 100d/150d hybrid (proxy), {label} (OUR construction)",
        "panel": "proxy",
        "form": form,
        "hierarchy": ["SPX", "LTT", "DXY", "IDXY", "BIL"],
        "citation": f"{label}: {desc} Parents: p_spx_100d + p_spx_150d. Pre-registered 2026-11-24.",
    }
    for form, label, desc in _HYBRID_FORMS
}

PROXY_HYBRID_GRADE_MODES = list(PROXY_HYBRID_MODE_REGISTRY)

MODES["VermeulenACSHybrid"] = list(HYBRID_MODE_REGISTRY) + list(PROXY_HYBRID_MODE_REGISTRY)

_PANEL_CACHE: dict = {}


def _load_panel(tickers) -> pd.DataFrame:
    """Adjusted closes from the repo panel, truncated to the last
    settled close. Panel index carries weekend/holiday rows where
    every ticker is NaN — those rows are dropped and the rest
    forward-filled, otherwise any rolling mean is NaN everywhere.
    (Verbatim from sandbox_strategy_vermeulen_horizons.py.)"""
    key = tuple(sorted(tickers))
    if key in _PANEL_CACHE:
        return _PANEL_CACHE[key].copy()
    px = pd.read_csv(PRICES_PATH, index_col=0, parse_dates=True, usecols=["Date", *tickers]).sort_index()
    px = px[tickers].loc[:LAST_CLOSE]
    px = px.dropna(how="all").ffill()
    _PANEL_CACHE[key] = px
    return px.copy()


def _month_ends(idx: pd.DatetimeIndex) -> list:
    """Last trading day of each calendar month."""
    out = []
    for _, grp in pd.Series(index=idx).groupby([idx.year, idx.month]):
        out.append(grp.index.max())
    return sorted(out)


class VermeulenACS100d(Algo):
    """Vermeulen ACS ladder at the 100-day horizon (sandbox).

    Logic is the VermeulenHorizons ladder from
    sandbox_strategy_vermeulen_horizons.py, narrowed to the four
    modes of the 100d question (100d plain, 100d + asymexit20, and
    the two 150d controls). Monthly month-end selection, next-close
    execution via AlgoResult (Convention A).
    """

    SELF_LOADING = True

    def __init__(self, mode="v150_spy", config=None, **kwargs):
        if mode not in MODE_REGISTRY and config is None:
            raise ValueError(f"Unknown VermeulenACS100d mode: {mode}")
        if config is None:
            config = MODE_REGISTRY[mode]
        self.mode = mode
        self.config = dict(config)
        self.hierarchy = list(self.config["hierarchy"])
        self.ma_days = int(self.config.get("ma_days", 150))
        self.freq = self.config.get("freq", "monthly")
        self.monthly_months = self.config.get("monthly_months")
        self.rising_required = bool(self.config.get("rising_required", True))
        self.confirm_months = int(self.config.get("confirm_months", 1))
        self.exit_ma_days = self.config.get("exit_ma_days")
        self.equity_confirm_ma = self.config.get("equity_confirm_ma")
        min_hist = self.ma_days + 5
        if self.monthly_months is not None:
            min_hist = 260  # ~12 monthly closes of warmup headroom
        super().__init__(min_history_days=min_hist, **kwargs)
        self._last_rung = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VermeulenACS100d":
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown VermeulenACS100d mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        kwargs.pop("mode", None)
        return VermeulenACS100d(mode=mode, config=cfg, **kwargs)

    def run(self, S=None) -> AlgoResult:
        # S is accepted and ignored: SELF_LOADING — the strategy
        # self-loads data/taa_prices.csv and never touches S.
        prices = _load_panel(self.hierarchy).replace(0, np.nan)
        # Start only once the whole hierarchy exists — no zero-filling
        # through warmup.
        prices = prices.dropna()
        idx = prices.index

        if self.monthly_months is not None:
            # Faber-style: N-month SMA on monthly closes.
            monthly = prices.resample("ME").last()
            sma_m = monthly.rolling(self.monthly_months).mean()
            if self.rising_required:
                rising_m = sma_m > sma_m.shift(1)
                in_trend = (monthly > sma_m) & rising_m
            else:
                in_trend = monthly > sma_m
            # First selection needs a full N-month window (rolling
            # mean first valid at position N-1, 0-based).
            sel_dates = [t for t in monthly.index if monthly.index.get_loc(t) >= self.monthly_months - 1]
        else:
            # Daily-MA test: Close > rising SMA(ma_days).
            sma = prices.rolling(self.ma_days).mean()
            rising = sma > sma.shift(1)
            in_trend = (prices > sma) & rising
            if self.freq == "daily":
                sel_dates = [t for t in idx if idx.get_loc(t) >= self.ma_days]
            else:
                sel_dates = [t for t in _month_ends(idx) if idx.get_loc(t) >= self.ma_days]

        # Optional extra trend frames (improvement variants).
        exit_trend = None
        if self.exit_ma_days is not None:
            sma_e = prices.rolling(self.exit_ma_days).mean()
            exit_trend = (prices > sma_e) & (sma_e > sma_e.shift(1))
        eq_trend = None
        if self.equity_confirm_ma is not None:
            sma_q = prices.rolling(self.equity_confirm_ma).mean()
            eq_trend = (prices > sma_q) & (sma_q > sma_q.shift(1))

        equity_ticker = self.hierarchy[0]
        terminal = self.hierarchy[-1]
        sel_w = pd.DataFrame(0.0, index=sel_dates, columns=self.hierarchy)
        rung = pd.Series(index=sel_dates, dtype=object)
        held = None
        prev_raw = None
        for t in sel_dates:
            # Walk the hierarchy top-down; hold the first rung whose
            # test passes. BIL is the terminal rung.
            pick = terminal
            for r in self.hierarchy[:-1]:
                ok = bool(in_trend.at[t, r])
                if self.equity_confirm_ma is not None and r == equity_ticker:
                    ok = ok and bool(eq_trend.at[t, r])
                if self.exit_ma_days is not None and held is not None and r == held:
                    # Held rung: exit test is the fast MA, not the
                    # slow entry test.
                    ok = bool(exit_trend.at[t, r])
                if ok:
                    pick = r
                    break
            raw = pick
            if self.confirm_months > 1:
                if held is None:
                    pick = raw
                elif raw != held and prev_raw != raw:
                    # New pick not yet confirmed at a second
                    # month-end: hold the current rung.
                    pick = held
            sel_w.at[t, pick] = 1.0
            rung.at[t] = pick
            prev_raw = raw
            held = pick
        self._last_rung = rung

        # B holds the weights DECIDED at close t (Convention A, #102):
        # AlgoResult applies B.shift(1) for next-close execution.
        # Returning pre-shifted weights would double-lag.
        B = sel_w.reindex(idx, method="ffill").fillna(0.0)
        first = sel_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        return AlgoResult(X=Xg, B=B)


# --- Hybrids: combine the plain 100d and plain 150d ladders --------
_PARENTS_CACHE: dict = {}


def _parent_frames(panel: str, hierarchy: list):
    """Run the plain 100d and plain 150d parents on one panel and
    align their daily decision-weight frames.

    Returns (B100, B150, prices): the parents' B frames reindexed
    to their union index and forward-filled, trimmed to the first
    date BOTH parents are fully invested; and the panel price
    frame exactly as the parents load it (zeros -> NaN, dropna),
    for building the hybrid's X and the H5 20-day test."""
    if panel in _PARENTS_CACHE:
        return _PARENTS_CACHE[panel]
    if panel == "real":
        a100 = VermeulenACS100d.from_registry("v100_spy")
        a150 = VermeulenACS100d.from_registry("v150_spy")
        prices = _load_panel(hierarchy).replace(0, np.nan).dropna()
    else:
        a100 = VermeulenProxyHorizons.from_registry("p_spx_100d")
        a150 = VermeulenProxyHorizons.from_registry("p_spx_150d")
        prices = _proxy_horizons._load_panel(hierarchy).replace(0, np.nan).dropna()
    r100 = a100.run()
    r150 = a150.run()
    idx = r100.B.index.union(r150.B.index)
    B100 = r100.B.reindex(idx, method="ffill").fillna(0.0)
    B150 = r150.B.reindex(idx, method="ffill").fillna(0.0)
    both = (B100.sum(axis=1) > 1 - 1e-9) & (B150.sum(axis=1) > 1 - 1e-9)
    start = both.idxmax()
    out = (B100.loc[start:], B150.loc[start:], prices)
    _PARENTS_CACHE[panel] = out
    return out


def _rung_index(B: pd.DataFrame, hierarchy: list) -> pd.Series:
    """Rung index (0 = riskiest) of each row of a one-hot frame."""
    pos = {r: i for i, r in enumerate(hierarchy)}
    return B.idxmax(axis=1).map(pos).astype(int)


def _combine_hybrid(B100: pd.DataFrame, B150: pd.DataFrame, hierarchy: list, form: str) -> pd.DataFrame:
    """The pre-registered hybrid combiners (see ALGORITHM
    INTUITION). H5 is handled by _apply_asym_exit_overlay on top
    of the blend5050 output."""
    if form in ("blend5050", "blend5050_asymexit20"):
        return 0.5 * B100 + 0.5 * B150
    r100 = _rung_index(B100, hierarchy)
    r150 = _rung_index(B150, hierarchy)
    n = len(B100)
    if form == "agreement":
        h = np.maximum(r100.to_numpy(), r150.to_numpy())
    elif form in ("fastin_slowout", "slowin_fastout"):
        a = r100.to_numpy()
        b = r150.to_numpy()
        h = np.empty(n, dtype=int)
        cur = int(b[0])  # initialize at the 150d ladder's rung
        h[0] = cur
        for i in range(1, n):
            if form == "fastin_slowout":
                if a[i] < cur:  # ENTRY: 100d sits riskier — adopt its rung
                    cur = int(a[i])
                elif b[i] > cur:  # EXIT: 150d sits safer — adopt its rung
                    cur = int(b[i])
            else:
                if a[i] > cur:  # EXIT: 100d sits safer — adopt its rung
                    cur = int(a[i])
                elif b[i] < cur:  # ENTRY: 150d sits riskier — adopt its rung
                    cur = int(b[i])
            h[i] = cur
    else:
        raise ValueError(f"Unknown hybrid form: {form}")
    arr = np.zeros((n, len(hierarchy)))
    arr[np.arange(n), h] = 1.0
    return pd.DataFrame(arr, index=B100.index, columns=hierarchy)


def _apply_asym_exit_overlay(B_blend: pd.DataFrame, prices: pd.DataFrame, hierarchy: list) -> pd.DataFrame:
    """H5 overlay: at each month-end decision date, if the blend
    holds the equity rung and the equity rung fails the rising
    20-day test at that date, move the whole equity weight to
    the terminal cash rung. The adjusted decision weights are
    forward-filled to the daily frame exactly as the parents'
    B is built."""
    eq_t, cash_t = hierarchy[0], hierarchy[-1]
    px = prices[eq_t]
    sma20 = px.rolling(20).mean()
    in20 = (px > sma20) & (sma20 > sma20.shift(1))
    dec_dates = [t for t in _month_ends(B_blend.index)]
    dec = B_blend.loc[dec_dates].copy()
    for t in dec_dates:
        w = float(dec.at[t, eq_t])
        ok20 = in20.at[t]
        if w > 0 and not (pd.notna(ok20) and bool(ok20)):
            dec.at[t, cash_t] = float(dec.at[t, cash_t]) + w
            dec.at[t, eq_t] = 0.0
    B = dec.reindex(B_blend.index, method="ffill").fillna(0.0)
    first = dec.abs().sum(axis=1)
    first = first[first > 1e-12]
    if not first.empty:
        B = B.loc[first.index.min() :]
    return B


class VermeulenACSHybrid(Algo):
    """Vermeulen ACS 100d/150d hybrids (sandbox, OUR construction).

    Combines the PLAIN 100d and PLAIN 150d ladders' daily
    decision-weight frames per the pre-registered forms in
    HYBRID_MODE_REGISTRY / PROXY_HYBRID_MODE_REGISTRY. Monthly
    selection is inherited from the parents; next-close
    execution via AlgoResult (Convention A) — the combined B
    is a decision-weight frame on the same convention as the
    parents' B, so no extra shift is applied.
    """

    SELF_LOADING = True

    def __init__(self, mode="v100150_blend5050", config=None, **kwargs):
        if config is None:
            if mode in HYBRID_MODE_REGISTRY:
                config = HYBRID_MODE_REGISTRY[mode]
            elif mode in PROXY_HYBRID_MODE_REGISTRY:
                config = PROXY_HYBRID_MODE_REGISTRY[mode]
            else:
                raise ValueError(f"Unknown VermeulenACSHybrid mode: {mode}")
        self.mode = mode
        self.config = dict(config)
        self.panel = self.config.get("panel", "real")
        self.form = self.config["form"]
        self.hierarchy = list(self.config["hierarchy"])
        super().__init__(min_history_days=155, **kwargs)
        self._last_rung = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VermeulenACSHybrid":
        if mode not in HYBRID_MODE_REGISTRY and mode not in PROXY_HYBRID_MODE_REGISTRY:
            raise ValueError(f"Unknown VermeulenACSHybrid mode: {mode}")
        kwargs.pop("mode", None)
        return VermeulenACSHybrid(mode=mode, **kwargs)

    def run(self, S=None) -> AlgoResult:
        # S is accepted and ignored: SELF_LOADING (as the parents).
        B100, B150, prices = _parent_frames(self.panel, self.hierarchy)
        B = _combine_hybrid(B100, B150, self.hierarchy, self.form)
        if self.form == "blend5050_asymexit20":
            B = _apply_asym_exit_overlay(B, prices, self.hierarchy)
        if self.form not in ("blend5050", "blend5050_asymexit20"):
            # One-hot forms: decision-date rung series, as the parents.
            dec = B.loc[[t for t in _month_ends(B.index)]]
            self._last_rung = dec.idxmax(axis=1)
        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        return AlgoResult(X=Xg, B=B)


# --- Exit combos: vary ONLY the equity rung's exit trigger -------
# Pre-registered 2026-11-24 (see ALGORITHM INTUITION for the exact
# mechanizations). Entries and all non-equity rungs follow the
# plain ladder on the mode's base horizon; a trigger can only
# vacate a HELD equity position, never block an entry.
_EXIT_FORMS = [
    (
        "exit50d",
        "X1 exit-50d",
        "Held equity vacated when the equity rung fails the rising-50d test.",
    ),
    (
        "exiteither100",
        "X2 exit-either-100/150",
        "Held equity vacated when the OTHER horizon's test fails; re-entry per the plain base rule.",
    ),
    (
        "exitslope",
        "X3 exit-slope",
        "Held equity vacated only when price < SMA(base) AND SMA(base) is falling; single-leg failures held through.",
    ),
    (
        "exitconfirm2",
        "X4 exit-confirm2",
        "Held equity vacated only on the SECOND consecutive month-end base-test failure.",
    ),
    (
        "exithyst",
        "X5 exit-hysteresis",
        "Held equity vacated when either the 100d or 150d test fails; re-entry only when BOTH pass.",
    ),
    (
        "exitstaged",
        "X6 exit-staged",
        "Equity weight 1 / 0.5 / 0 as (T100, T150) = (pass, pass) / (fail, pass) / (T150 fail); the off half sits on the step-down pick.",
    ),
    (
        "exitvix",
        "X7 exit-vix30",
        "Held equity vacated when the base test fails OR ^VIX closes above 30 at the month-end.",
    ),
    (
        "exitdd10",
        "X8 exit-dd10",
        "Held equity vacated when the base test fails OR the equity close is >=10% below its peak month-end close since entry.",
    ),
]

EXIT_MODE_REGISTRY = {
    f"v{base}_spy_{form}": {
        "label": f"Vermeulen ladder, {base}d base, {label} (OUR construction)",
        "panel": "real",
        "base_ma": base,
        "combo": form,
        "hierarchy": HIERARCHY_SPY,
        "citation": f"{label}: {desc} Base: v{base}_spy. Pre-registered 2026-11-24.",
    }
    for base in (150, 100)
    for form, label, desc in _EXIT_FORMS
}

PROXY_EXIT_MODE_REGISTRY = {
    f"p_spx_{base}d_{form}": {
        "label": f"Vermeulen ladder (proxy), {base}d base, {label} (OUR construction)",
        "panel": "proxy",
        "base_ma": base,
        "combo": form,
        "hierarchy": ["SPX", "LTT", "DXY", "IDXY", "BIL"],
        "citation": f"{label}: {desc} Base: p_spx_{base}d. Pre-registered 2026-11-24.",
    }
    for base in (150, 100)
    for form, label, desc in _EXIT_FORMS
}

MODES["VermeulenACSExitCombo"] = list(EXIT_MODE_REGISTRY) + list(PROXY_EXIT_MODE_REGISTRY)

_VIX_CACHE: dict = {}


def _load_vix(idx: pd.DatetimeIndex) -> pd.Series:
    """^VIX closes aligned to a panel index (X7's cross-family
    trip), from the same repo panel CSV. ^VIX exists from
    1990-01-02; earlier dates stay NaN after the forward-fill
    and the trip simply cannot fire there (^VXO is not in the
    panel)."""
    key = (str(idx.min()), str(idx.max()), len(idx))
    if key in _VIX_CACHE:
        return _VIX_CACHE[key]
    px = pd.read_csv(PRICES_PATH, index_col=0, parse_dates=True, usecols=["Date", "^VIX"]).sort_index()
    vix = px["^VIX"].loc[:LAST_CLOSE].reindex(idx).ffill()
    _VIX_CACHE[key] = vix
    return vix


def _exit_whipsaw_counts(eq_w: pd.Series, eq_close: pd.Series, daily_index: pd.DatetimeIndex, start: str, end: str):
    """(full exits, partial reductions, whipsaws) for a mode's
    decision-date equity-weight series. An EXIT is a month-end
    where the equity weight goes from > 0 to 0; a PARTIAL is a
    month-end where it falls but stays > 0 (only X6 produces
    those). A whipsaw is an exit whose first re-entry (equity
    weight > 0 again) lands within 60 trading sessions of the
    exit decision date at a HIGHER equity close than the exit
    date's. Exits are counted in the window [start, end] by
    their decision date; whipsaw status is judged on the full
    series (a re-entry may land after `end`)."""
    lo, hi = pd.Timestamp(start), pd.Timestamp(end)
    pos = {t: i for i, t in enumerate(daily_index)}
    exits = partials = whipsaws = 0
    for i in range(1, len(eq_w)):
        t = eq_w.index[i]
        w, wp = float(eq_w.iloc[i]), float(eq_w.iloc[i - 1])
        if wp > 0 and w == 0:
            if not (lo <= t <= hi):
                continue
            exits += 1
            for j in range(i + 1, len(eq_w)):
                if float(eq_w.iloc[j]) > 0:
                    if pos[eq_w.index[j]] - pos[t] <= 60 and float(eq_close.iloc[j]) > float(eq_close.iloc[i]):
                        whipsaws += 1
                    break
        elif 0 < w < wp and lo <= t <= hi:
            partials += 1
    return exits, partials, whipsaws


class VermeulenACSExitCombo(Algo):
    """Vermeulen ACS ladder with a varied EQUITY-rung exit
    trigger (sandbox, OUR construction).

    The plain ladder walk on the mode's base horizon decides
    everything except whether a HELD equity position is
    vacated early: each combo in EXIT_MODE_REGISTRY /
    PROXY_EXIT_MODE_REGISTRY replaces only that one decision,
    per the pre-registered mechanizations in ALGORITHM
    INTUITION. Monthly month-end selection, next-close
    execution via AlgoResult (Convention A). Selection dates
    require position >= 150 sessions on both bases, so every
    combo shares the 150d parent's first selection.
    """

    SELF_LOADING = True

    def __init__(self, mode="v150_spy_exit50d", config=None, **kwargs):
        if config is None:
            if mode in EXIT_MODE_REGISTRY:
                config = EXIT_MODE_REGISTRY[mode]
            elif mode in PROXY_EXIT_MODE_REGISTRY:
                config = PROXY_EXIT_MODE_REGISTRY[mode]
            else:
                raise ValueError(f"Unknown VermeulenACSExitCombo mode: {mode}")
        self.mode = mode
        self.config = dict(config)
        self.panel = self.config.get("panel", "real")
        self.base_ma = int(self.config["base_ma"])
        self.combo = self.config["combo"]
        self.hierarchy = list(self.config["hierarchy"])
        super().__init__(min_history_days=155, **kwargs)
        self._last_rung = None
        self._eq_weight = None
        self._eq_close = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VermeulenACSExitCombo":
        if mode not in EXIT_MODE_REGISTRY and mode not in PROXY_EXIT_MODE_REGISTRY:
            raise ValueError(f"Unknown VermeulenACSExitCombo mode: {mode}")
        kwargs.pop("mode", None)
        return VermeulenACSExitCombo(mode=mode, **kwargs)

    def run(self, S=None) -> AlgoResult:
        # S is accepted and ignored: SELF_LOADING (as the parents).
        eq_t, terminal = self.hierarchy[0], self.hierarchy[-1]
        if self.panel == "real":
            prices = _load_panel(self.hierarchy).replace(0, np.nan).dropna()
        else:
            prices = _proxy_horizons._load_panel(self.hierarchy).replace(0, np.nan).dropna()
        idx = prices.index

        # Base walk frame (all rungs) + equity-rung test frames.
        sma_b = prices.rolling(self.base_ma).mean()
        in_trend = (prices > sma_b) & (sma_b > sma_b.shift(1))
        eq_px = prices[eq_t]
        tests = {}
        for k in (50, 100, 150):
            sma_k = eq_px.rolling(k).mean()
            tests[k] = (eq_px > sma_k) & (sma_k > sma_k.shift(1))
        sma_base_eq = eq_px.rolling(self.base_ma).mean()
        base_below = eq_px < sma_base_eq
        base_falling = sma_base_eq < sma_base_eq.shift(1)
        vix = _load_vix(idx) if self.combo == "exitvix" else None

        sel_dates = [t for t in _month_ends(idx) if idx.get_loc(t) >= 150]
        sel_w = pd.DataFrame(0.0, index=sel_dates, columns=self.hierarchy)
        rung = pd.Series(index=sel_dates, dtype=object)
        in_eq = False
        fail_count = 0
        peak = np.nan
        for t in sel_dates:
            base_pick = terminal
            for r in self.hierarchy[:-1]:
                if bool(in_trend.at[t, r]):
                    base_pick = r
                    break
            step_pick = terminal
            for r in self.hierarchy[1:-1]:
                if bool(in_trend.at[t, r]):
                    step_pick = r
                    break
            base_eq_ok = bool(in_trend.at[t, eq_t])
            t100, t150 = bool(tests[100].at[t]), bool(tests[150].at[t])
            other_ok = t150 if self.base_ma == 100 else t100
            pick, w_eq = base_pick, (1.0 if base_pick == eq_t else 0.0)
            if self.combo == "exit50d":
                # Held equity vacated when the 50d test fails.
                if in_eq and base_pick == eq_t and not bool(tests[50].at[t]):
                    pick = step_pick
            elif self.combo == "exiteither100":
                # Held equity vacated when the other horizon's
                # test fails; re-entry is the plain base rule.
                if in_eq and base_eq_ok and not other_ok:
                    pick = step_pick
            elif self.combo == "exitslope":
                # Held equity vacated only when BOTH legs of the
                # base test are broken; held through single-leg
                # failures.
                if in_eq:
                    pick = base_pick if (bool(base_below.at[t]) and bool(base_falling.at[t])) else eq_t
            elif self.combo == "exitconfirm2":
                # Held equity vacated only on the second
                # consecutive month-end base-test failure.
                if in_eq:
                    if base_eq_ok:
                        fail_count = 0
                        pick = eq_t
                    else:
                        fail_count += 1
                        pick = eq_t if fail_count < 2 else base_pick
            elif self.combo == "exithyst":
                # Fast out (either test fails), slow back in
                # (both must pass before equity can be held).
                if in_eq:
                    if not (t100 and t150):
                        pick = step_pick if base_eq_ok else base_pick
                elif base_pick == eq_t and not (t100 and t150):
                    pick = step_pick
            elif self.combo == "exitstaged":
                # Stateless on (T100, T150); the off half sits on
                # the step-down pick.
                if not t150:
                    pick = step_pick if base_pick == eq_t else base_pick
                    w_eq = 1.0 if pick == eq_t else 0.0
                elif not t100:
                    pick, w_eq = eq_t, 0.5
                else:
                    pick, w_eq = base_pick, (1.0 if base_pick == eq_t else 0.0)
            elif self.combo == "exitvix":
                # Held equity vacated when ^VIX closes > 30 (the
                # base failure case is the plain walk itself).
                trip = vix is not None and pd.notna(vix.at[t]) and float(vix.at[t]) > 30.0
                if in_eq and base_pick == eq_t and trip:
                    pick = step_pick
            elif self.combo == "exitdd10":
                # Held equity vacated on a >=10% give-back from
                # the peak month-end close since entry (the base
                # failure case is the plain walk itself).
                if in_eq:
                    peak = max(peak, float(eq_px.at[t]))
                    if not base_eq_ok:
                        pick = base_pick
                    elif float(eq_px.at[t]) <= 0.90 * peak:
                        pick = step_pick
                    else:
                        pick = eq_t
            if self.combo == "exitstaged" and w_eq == 0.5:
                sel_w.at[t, eq_t] = 0.5
                sel_w.at[t, step_pick] = 0.5
            else:
                sel_w.at[t, pick] = 1.0
            rung.at[t] = eq_t if float(sel_w.at[t, eq_t]) > 0 else pick
            # State update: entry resets X8's peak and X4's count;
            # leaving equity clears both.
            new_in_eq = float(sel_w.at[t, eq_t]) > 0
            if new_in_eq and not in_eq:
                peak = float(eq_px.at[t])
            if not new_in_eq:
                fail_count = 0
                peak = np.nan
            in_eq = new_in_eq
        self._last_rung = rung
        self._eq_weight = sel_w[eq_t].copy()
        self._eq_close = eq_px.reindex(sel_dates)

        # B holds the weights DECIDED at close t (Convention A).
        B = sel_w.reindex(idx, method="ffill").fillna(0.0)
        first = sel_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]
        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        return AlgoResult(X=Xg, B=B)


# --- Grading windows -------------------------------------------------
PUBLISHED_START = "2008-01-31"
PUBLISHED_END = "2026-08-31"
FULL_END = "2026-11-19"
COMMON_START = "2008-03-31"  # latest first-selection among horizons
W1995_START = "1995-01-01"
PRE2008_END = "2007-12-31"
OVERLAP_START = "2008-01-01"

# Control targets from the 2026-11-22 sweep / from-1995 slice:
# (CAGR, Sharpe, MaxDD) as decimals.
REAL_CONTROLS = {
    # mode: {window: (cagr, sharpe, maxdd)}
    "v150_spy": {
        "published": (0.1306, 0.92, -0.2243),
        "full": (0.1250, 0.89, -0.2243),
    },
    "v150_spy_asymexit20": {
        "published": (0.1154, 0.90, -0.1939),
        "full": (0.1160, 0.91, -0.1939),
    },
    "v100_spy": {
        "published": (0.1082, 0.80, -0.2130),
        "full": (0.1045, 0.77, -0.2130),
    },
}
PROXY_CONTROLS = {
    "p_spx_150d": {
        "w1995": (0.1015, 0.79, -0.2025),
        "pre2008": (0.1119, 0.88, -0.2025),
        "overlap": (0.0987, 0.76, -0.2011),
    },
    "p_spx_100d": {
        "w1995": (0.0827, 0.67, -0.2165),
        "pre2008": (0.0659, 0.57, -0.2095),
        "overlap": (0.0956, 0.75, -0.2165),
    },
    "p_spx_150d_asymexit20": {
        "w1995": (0.0913, 0.79, -0.2058),
        "pre2008": (0.0890, 0.79, -0.1759),
        "overlap": (0.0929, 0.78, -0.2058),
    },
}


def _stats(eq: pd.Series):
    """(CAGR, Sharpe vs zero, MaxDD) — real-ETF conventions:
    n/252 years, daily Sharpe (as in the horizons sweep)."""
    eq = eq / eq.iloc[0]
    n = len(eq)
    yrs = n / 252.0
    cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
    r = eq.pct_change().dropna()
    sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
    maxdd = float((eq / eq.cummax() - 1.0).min())
    return cagr, sharpe, maxdd


def _window_stats_real(eq: pd.Series, start: str, end: str):
    w = eq.loc[start:end]
    if len(w) < 2:
        return None
    return _stats(w)


def _window_stats_proxy(eq: pd.Series, start: str, end: str):
    """Proxy conventions: the trial's stats (calendar-year CAGR)."""
    w = eq.loc[start:end]
    if len(w) < 2:
        return None
    return _trial_stats(w / w.iloc[0])[:3]


def _drawdown_episodes(eq: pd.Series, n: int = 3):
    """Top-n non-overlapping drawdown episodes: (peak, trough,
    recovery, depth). Recovery is None if the peak is never regained
    inside the series."""
    work = eq.copy()
    out = []
    for _ in range(n):
        if len(work) < 2:
            break
        dd = work / work.cummax() - 1.0
        trough = dd.idxmin()
        depth = float(dd.loc[trough])
        if depth >= -0.001:
            break
        peak = work.loc[:trough].idxmax()
        after = work.loc[trough:]
        rec = after[after >= work.loc[peak]]
        recovery = rec.index.min() if len(rec) else None
        out.append((peak.date(), trough.date(), recovery.date() if recovery is not None else None, depth))
        end = recovery if recovery is not None else work.index.max()
        work = work.loc[:peak].iloc[:-1].combine_first(work.loc[end:].iloc[1:])
        work = work[~work.index.duplicated(keep="first")]
    return out


def _fmt(s):
    return f"{s[0]:+.2%}/{s[1]:.2f}/{s[2]:.2%}" if s is not None else "n/a"


def _check(label, got, target, tol_cagr=0.0015, tol_sharpe=0.02, tol_dd=0.0015):
    ok = (
        got is not None
        and abs(got[0] - target[0]) <= tol_cagr
        and abs(got[1] - target[1]) <= tol_sharpe
        and abs(got[2] - target[2]) <= tol_dd
    )
    print(f"  CONTROL {label}: got {_fmt(got)} target {_fmt(target)} -> {'PASS' if ok else 'FAIL'}")
    assert ok, f"control FAILED: {label} got {got} target {target}"
    return ok


if __name__ == "__main__":
    # ================= Real-ETF panel =================
    print("=" * 100)
    print("REAL-ETF PANEL (SPY/TLT/UUP/UDN/BIL, adjusted closes; CAGR n/252)")
    print("mode | start | published 2008-01-31->2026-08-31 | full ->2026-11-19 | common 2008-03-31->2026-08-31")
    real = {}
    for mode in MODE_REGISTRY:
        algo = VermeulenACS100d.from_registry(mode)
        res = algo.run()
        eq = res.equity
        pub = _window_stats_real(eq, PUBLISHED_START, PUBLISHED_END)
        full = _window_stats_real(eq, eq.index.min(), FULL_END)
        common = _window_stats_real(eq, COMMON_START, PUBLISHED_END)
        rung = algo._last_rung
        occ = (rung.value_counts(normalize=True) * 100).round(1).to_dict()
        chg = int((rung != rung.shift(1)).sum())
        nyrs = (rung.index.max() - rung.index.min()).days / 365.25
        cpy = chg / nyrs if nyrs > 0 else float("nan")
        real[mode] = (eq, rung, {"published": pub, "full": full, "common": common})
        print(
            f"{mode:24s} | {eq.index.min().date()} | {_fmt(pub)} | {_fmt(full)} | {_fmt(common)} | {occ} | {chg} ({cpy:.1f}/yr)"
        )

    print("\nReal-ETF controls (must reproduce the 2026-11-22 sweep):")
    for mode, windows in REAL_CONTROLS.items():
        for win, target in windows.items():
            _check(f"{mode} {win}", real[mode][2][win], target)
    print("REAL-ETF CONTROLS: ALL PASS")

    print("\nEpisode windows, real-ETF (return / in-window MaxDD):")
    for lo, hi, lbl in [
        ("2007-10-01", "2009-03-31", "GFC"),
        ("2011-05-01", "2011-10-31", "2011 debt-ceiling"),
        ("2020-02-01", "2020-03-31", "COVID"),
        ("2022-01-01", "2022-12-31", "2022"),
    ]:
        print(f"  {lbl} ({lo} -> {hi}):")
        for mode in MODE_REGISTRY:
            eq = real[mode][0]
            sl = eq.loc[lo:hi]
            if len(sl) > 2:
                print(f"    {mode:24s} {sl.iloc[-1] / sl.iloc[0] - 1:+.2%} (MaxDD {(sl / sl.cummax() - 1).min():.2%})")

    for mode in ["v100_spy", "v100_spy_asymexit20"]:
        eq, rung, _ = real[mode]
        print(f"\n--- drawdown episodes: {mode} (real-ETF, full window) ---")
        for peak, trough, rec, depth in _drawdown_episodes(eq, 3):
            print(
                f"  peak {peak} -> trough {trough} -> recovered {rec}: {depth:.2%} | "
                f"rung at peak: {rung.asof(pd.Timestamp(peak))}, at trough: {rung.asof(pd.Timestamp(trough))}"
            )
        yr = eq.resample("YE").last().pct_change()
        yr.index = yr.index.year
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in yr.items() if not np.isnan(v)))

    # ================= Proxy panel (from 1995) =================
    print("\n" + "=" * 100)
    print("PROXY PANEL (SPX/LTT/DXY/IDXY/BIL; CAGR calendar years; equity price-only)")
    print("mode | W1995 1995->2026-11-19 | PRE2008 1995->2007 | OVERLAP 2008->2026-08-31")
    proxy = {}
    for mode in PROXY_GRADE_MODES:
        if mode in PROXY_NEW_CONFIGS:
            algo = VermeulenProxyHorizons(mode=mode, config=PROXY_NEW_CONFIGS[mode])
        else:
            algo = VermeulenProxyHorizons.from_registry(mode)
        res = algo.run()
        eq = res.equity
        w1995 = _window_stats_proxy(eq, W1995_START, FULL_END)
        pre = _window_stats_proxy(eq, W1995_START, PRE2008_END)
        over = _window_stats_proxy(eq, OVERLAP_START, PUBLISHED_END)
        rung = algo._last_rung
        r95 = rung.loc[W1995_START:]
        occ = (r95.value_counts(normalize=True) * 100).round(1).to_dict()
        chg = int((r95 != r95.shift(1)).sum())
        nyrs = (r95.index.max() - r95.index.min()).days / 365.25
        cpy = chg / nyrs if nyrs > 0 else float("nan")
        proxy[mode] = (eq, rung, {"w1995": w1995, "pre2008": pre, "overlap": over})
        print(f"{mode:24s} | {_fmt(w1995)} | {_fmt(pre)} | {_fmt(over)} | {occ} | {chg} ({cpy:.1f}/yr)")

    print("\nProxy controls (must reproduce the trial + from-1995 slice):")
    for mode, windows in PROXY_CONTROLS.items():
        for win, target in windows.items():
            _check(f"{mode} {win}", proxy[mode][2][win], target)
    print("PROXY CONTROLS: ALL PASS")

    print("\nEpisode windows, proxy (return / in-window MaxDD):")
    for lo, hi, lbl in [
        ("1998-07-01", "1998-11-30", "1998 LTCM"),
        ("2000-03-01", "2002-10-31", "dot-com bear"),
        ("2007-10-01", "2009-03-31", "GFC"),
        ("2011-05-01", "2011-10-31", "2011 debt-ceiling"),
        ("2020-02-01", "2020-03-31", "COVID"),
        ("2022-01-01", "2022-12-31", "2022"),
    ]:
        print(f"  {lbl} ({lo} -> {hi}):")
        for mode in PROXY_GRADE_MODES:
            eq = proxy[mode][0]
            sl = eq.loc[lo:hi]
            if len(sl) > 2:
                print(f"    {mode:24s} {sl.iloc[-1] / sl.iloc[0] - 1:+.2%} (MaxDD {(sl / sl.cummax() - 1).min():.2%})")

    for mode in ["p_spx_100d", "p_spx_100d_asymexit20"]:
        eq, rung, _ = proxy[mode]
        eq95 = eq.loc[W1995_START:]
        print(f"\n--- drawdown episodes: {mode} (proxy, 1995->2026 window) ---")
        for peak, trough, rec, depth in _drawdown_episodes(eq95, 3):
            print(
                f"  peak {peak} -> trough {trough} -> recovered {rec}: {depth:.2%} | "
                f"rung at peak: {rung.asof(pd.Timestamp(peak))}, at trough: {rung.asof(pd.Timestamp(trough))}"
            )
        yr = eq.loc[W1995_START:PRE2008_END].resample("YE").last().pct_change()
        yr.index = yr.index.year
        print("  yearly 1995-2007: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in yr.items() if not np.isnan(v)))

    # ================= Hybrids (2026-11-24) =================
    print("\n" + "=" * 100)
    print("HYBRIDS — REAL-ETF PANEL (parents re-measured above: v100_spy, v150_spy)")
    print("mode | published 2008-01-31->2026-08-31 | full ->2026-11-19 | common 2008-03-31->2026-08-31")
    hyb_real = {}
    for mode in HYBRID_MODE_REGISTRY:
        algo = VermeulenACSHybrid.from_registry(mode)
        res = algo.run()
        eq = res.equity
        pub = _window_stats_real(eq, PUBLISHED_START, PUBLISHED_END)
        full = _window_stats_real(eq, eq.index.min(), FULL_END)
        common = _window_stats_real(eq, COMMON_START, PUBLISHED_END)
        occ = (res.B.mean() * 100).round(1).to_dict()
        hyb_real[mode] = (eq, res.B, {"published": pub, "full": full, "common": common})
        print(f"{mode:32s} | {_fmt(pub)} | {_fmt(full)} | {_fmt(common)} | mean weights {occ}")

    print("\nEpisode windows, hybrids real-ETF (return / in-window MaxDD):")
    for lo, hi, lbl in [
        ("2007-10-01", "2009-03-31", "GFC"),
        ("2011-05-01", "2011-10-31", "2011 debt-ceiling"),
        ("2020-02-01", "2020-03-31", "COVID"),
        ("2022-01-01", "2022-12-31", "2022"),
    ]:
        print(f"  {lbl} ({lo} -> {hi}):")
        for mode in list(HYBRID_MODE_REGISTRY) + ["v100_spy", "v150_spy"]:
            eq = hyb_real[mode][0] if mode in hyb_real else real[mode][0]
            sl = eq.loc[lo:hi]
            if len(sl) > 2:
                print(f"    {mode:32s} {sl.iloc[-1] / sl.iloc[0] - 1:+.2%} (MaxDD {(sl / sl.cummax() - 1).min():.2%})")

    for mode in HYBRID_MODE_REGISTRY:
        eq = hyb_real[mode][0]
        print(f"\n--- drawdown episodes: {mode} (real-ETF, full window) ---")
        for peak, trough, rec, depth in _drawdown_episodes(eq, 3):
            print(f"  peak {peak} -> trough {trough} -> recovered {rec}: {depth:.2%}")
        yr = eq.resample("YE").last().pct_change()
        yr.index = yr.index.year
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in yr.items() if not np.isnan(v)))

    print("\n" + "=" * 100)
    print("HYBRIDS — PROXY PANEL (parents re-measured above: p_spx_100d, p_spx_150d)")
    print("mode | W1995 1995->2026-11-19 | PRE2008 1995->2007 | OVERLAP 2008->2026-08-31")
    hyb_proxy = {}
    for mode in PROXY_HYBRID_MODE_REGISTRY:
        algo = VermeulenACSHybrid.from_registry(mode)
        res = algo.run()
        eq = res.equity
        w1995 = _window_stats_proxy(eq, W1995_START, FULL_END)
        pre = _window_stats_proxy(eq, W1995_START, PRE2008_END)
        over = _window_stats_proxy(eq, OVERLAP_START, PUBLISHED_END)
        occ = (res.B.loc[W1995_START:].mean() * 100).round(1).to_dict()
        hyb_proxy[mode] = (eq, res.B, {"w1995": w1995, "pre2008": pre, "overlap": over})
        print(f"{mode:36s} | {_fmt(w1995)} | {_fmt(pre)} | {_fmt(over)} | mean weights {occ}")

    print("\nEpisode windows, hybrids proxy (return / in-window MaxDD):")
    for lo, hi, lbl in [
        ("2007-10-01", "2009-03-31", "GFC"),
        ("2022-01-01", "2022-12-31", "2022"),
    ]:
        print(f"  {lbl} ({lo} -> {hi}):")
        for mode in list(PROXY_HYBRID_MODE_REGISTRY) + ["p_spx_100d", "p_spx_150d"]:
            eq = hyb_proxy[mode][0] if mode in hyb_proxy else proxy[mode][0]
            sl = eq.loc[lo:hi]
            if len(sl) > 2:
                print(f"    {mode:36s} {sl.iloc[-1] / sl.iloc[0] - 1:+.2%} (MaxDD {(sl / sl.cummax() - 1).min():.2%})")

    # ---- Pre-registered pass bar (fixed 2026-11-24 before this run):
    # a hybrid is "worth adding" only if, on the post-2008 real-ETF
    # published window, its Sharpe beats BOTH plain parents AND its
    # MaxDD is no worse than the better parent's MaxDD there, AND it
    # is not the worst form pre-2008 (proxy PRE2008 Sharpe, among the
    # nine graded proxy forms: 4 parents + 5 hybrids).
    print("\n" + "=" * 100)
    print("HYBRID PASS BAR (pre-registered): published Sharpe > both plain parents;")
    print("published MaxDD >= better plain parent's; PRE2008 proxy Sharpe not worst of nine forms.")
    p100_pub = real["v100_spy"][2]["published"]
    p150_pub = real["v150_spy"][2]["published"]
    bar_sharpe = max(p100_pub[1], p150_pub[1])
    bar_dd = max(p100_pub[2], p150_pub[2])
    pre_sharpes = {m: proxy[m][2]["pre2008"][1] for m in PROXY_GRADE_MODES}
    for mode in PROXY_HYBRID_MODE_REGISTRY:
        pre_sharpes[mode] = hyb_proxy[mode][2]["pre2008"][1]
    worst_pre = min(pre_sharpes, key=pre_sharpes.get)
    print(
        f"  bar: Sharpe > {bar_sharpe:.2f}, MaxDD >= {bar_dd:.2%}; "
        f"worst PRE2008 form = {worst_pre} (Sharpe {pre_sharpes[worst_pre]:.2f})"
    )
    for mode in HYBRID_MODE_REGISTRY:
        pub = hyb_real[mode][2]["published"]
        pmod = "p_spx_100150_" + HYBRID_MODE_REGISTRY[mode]["form"]
        ok_sharpe = pub[1] > bar_sharpe
        ok_dd = pub[2] >= bar_dd
        ok_pre = pmod != worst_pre
        verdict = "PASS" if (ok_sharpe and ok_dd and ok_pre) else "FAIL"
        print(
            f"  {mode:32s} {_fmt(pub)} | Sharpe>{bar_sharpe:.2f}: {ok_sharpe} | "
            f"MaxDD>={bar_dd:.2%}: {ok_dd} | not-worst-pre2008: {ok_pre} -> {verdict}"
        )

    # ================= Exit combos (2026-11-24) =================
    # Longest-window proxy controls from the 2026-11-24 longrange
    # run (same slice + trial-stats convention; window
    # 1987-03-02 -> 2026-11-19).
    print("\n" + "=" * 100)
    print("EXIT COMBOS — longest-window proxy controls (1987-03-02 -> 2026-11-19):")
    PROXY1987_CONTROLS = {
        "p_spx_100d": (0.0754, 0.61, -0.3324),
        "p_spx_100d_asymexit20": (0.0779, 0.67, -0.3147),
        "p_spx_150d": (0.0910, 0.70, -0.3324),
        "p_spx_150d_asymexit20": (0.0803, 0.68, -0.3245),
    }
    for mode, target in PROXY1987_CONTROLS.items():
        got = _window_stats_proxy(proxy[mode][0], "1987-03-02", FULL_END)
        _check(f"{mode} full1987", got, target)
    for mode, target in [
        ("p_spx_100150_blend5050", (0.0838, 0.68, -0.3324)),
        ("p_spx_100150_slowin_fastout", (0.0817, 0.65, -0.3324)),
    ]:
        got = _window_stats_proxy(hyb_proxy[mode][0], "1987-03-02", FULL_END)
        _check(f"{mode} full1987", got, target)
    print("PROXY 1987 CONTROLS: ALL PASS")

    real_prices = _load_panel(HIERARCHY_SPY).replace(0, np.nan).dropna()
    proxy_prices = _proxy_horizons._load_panel(["SPX", "LTT", "DXY", "IDXY", "BIL"]).replace(0, np.nan).dropna()

    def _parent_eq_series(B_or_rung, prices, eq_t, is_rung):
        if is_rung:
            eq_w = (B_or_rung == eq_t).astype(float)
            return eq_w, prices[eq_t].reindex(eq_w.index)
        mes = _month_ends(B_or_rung.index)
        eq_w = B_or_rung[eq_t].loc[mes]
        return eq_w, prices[eq_t].reindex(mes)

    # ---- Real-ETF panel: parents + H4 control + X1-X8, per base ----
    exit_real = {}
    for mode in EXIT_MODE_REGISTRY:
        algo = VermeulenACSExitCombo.from_registry(mode)
        res = algo.run()
        exit_real[mode] = (
            res.equity,
            res.B,
            {
                "published": _window_stats_real(res.equity, PUBLISHED_START, PUBLISHED_END),
                "full": _window_stats_real(res.equity, res.equity.index.min(), FULL_END),
            },
            algo,
        )
    for base in (150, 100):
        print("\n" + "=" * 100)
        print(f"EXIT COMBOS — REAL-ETF PANEL, {base}d BASE")
        print(
            "mode | published 2008-01-31->2026-08-31 | full ->2026-11-19 | exits/partials/whipsaws (published | full)"
        )
        rows = [(f"v{base}_spy", "parent"), (f"v{base}_spy_asymexit20", "parent")]
        if base == 150:
            rows.append(("v100150_slowin_fastout", "hybrid"))
        rows += [(m, "exit") for m in EXIT_MODE_REGISTRY if m.startswith(f"v{base}_spy_")]
        for mode, kind in rows:
            if kind == "parent":
                eq, rung, st = real[mode]
                eq_w, eq_c = _parent_eq_series(rung, real_prices, "SPY", True)
                daily = eq.index
            elif kind == "hybrid":
                eq, B, st = hyb_real[mode]
                eq_w, eq_c = _parent_eq_series(B, real_prices, "SPY", False)
                daily = B.index
            else:
                eq, B, st, algo = exit_real[mode]
                eq_w, eq_c, daily = algo._eq_weight, algo._eq_close, B.index
            pub, full = st["published"], st["full"]
            xp = _exit_whipsaw_counts(eq_w, eq_c, daily, PUBLISHED_START, PUBLISHED_END)
            xf = _exit_whipsaw_counts(eq_w, eq_c, daily, "1900-01-01", FULL_END)
            print(f"{mode:32s} | {_fmt(pub)} | {_fmt(full)} | {xp[0]}/{xp[1]}/{xp[2]} | {xf[0]}/{xf[1]}/{xf[2]}")

    # ---- Proxy panel: parents + H4 control + X1-X8, per base ----
    exit_proxy = {}
    for mode in PROXY_EXIT_MODE_REGISTRY:
        algo = VermeulenACSExitCombo.from_registry(mode)
        res = algo.run()
        exit_proxy[mode] = (
            res.equity,
            res.B,
            {
                "pre2008": _window_stats_proxy(res.equity, W1995_START, PRE2008_END),
                "full1987": _window_stats_proxy(res.equity, "1987-03-02", FULL_END),
            },
            algo,
        )
    for base in (150, 100):
        print("\n" + "=" * 100)
        print(f"EXIT COMBOS — PROXY PANEL, {base}d BASE")
        print(
            "mode | PRE2008 1995->2007 | FULL1987 1987-03-02->2026-11-19 | exits/partials/whipsaws (pre2008 | full1987)"
        )
        rows = [(f"p_spx_{base}d", "parent"), (f"p_spx_{base}d_asymexit20", "parent")]
        if base == 150:
            rows.append(("p_spx_100150_slowin_fastout", "hybrid"))
        rows += [(m, "exit") for m in PROXY_EXIT_MODE_REGISTRY if m.startswith(f"p_spx_{base}d_")]
        for mode, kind in rows:
            if kind == "parent":
                eq, rung, st0 = proxy[mode]
                st = {
                    "pre2008": st0["pre2008"],
                    "full1987": _window_stats_proxy(eq, "1987-03-02", FULL_END),
                }
                eq_w, eq_c = _parent_eq_series(rung, proxy_prices, "SPX", True)
                daily = eq.index
            elif kind == "hybrid":
                eq, B, st0 = hyb_proxy[mode]
                st = {
                    "pre2008": st0["pre2008"],
                    "full1987": _window_stats_proxy(eq, "1987-03-02", FULL_END),
                }
                eq_w, eq_c = _parent_eq_series(B, proxy_prices, "SPX", False)
                daily = B.index
            else:
                eq, B, st, algo = exit_proxy[mode]
                eq_w, eq_c, daily = algo._eq_weight, algo._eq_close, B.index
            pre, f87 = st["pre2008"], st["full1987"]
            xp = _exit_whipsaw_counts(eq_w, eq_c, daily, W1995_START, PRE2008_END)
            xf = _exit_whipsaw_counts(eq_w, eq_c, daily, "1987-03-02", FULL_END)
            print(f"{mode:36s} | {_fmt(pre)} | {_fmt(f87)} | {xp[0]}/{xp[1]}/{xp[2]} | {xf[0]}/{xf[1]}/{xf[2]}")

    # ---- Pre-registered pass bar (fixed 2026-11-24 before this
    # run), per base, headline window: MaxDD improves by >= 2pp vs
    # the plain base at <= 0.5pp CAGR cost, OR Sharpe beats the
    # base's. asymexit20 on the same base is the benchmark row.
    print("\n" + "=" * 100)
    print("EXIT-COMBO PASS BAR (pre-registered, headline window):")
    for base in (150, 100):
        bp = real[f"v{base}_spy"][2]["published"]
        ap = real[f"v{base}_spy_asymexit20"][2]["published"]
        print(f"  {base}d base: plain {_fmt(bp)} | asymexit20 benchmark {_fmt(ap)}")
        for mode in [m for m in EXIT_MODE_REGISTRY if m.startswith(f"v{base}_spy_")]:
            pub = exit_real[mode][2]["published"]
            dd_ok = pub[2] >= bp[2] + 0.02
            cost_ok = pub[0] >= bp[0] - 0.005
            sharpe_ok = pub[1] > bp[1]
            verdict = "PASS" if (dd_ok and cost_ok) or sharpe_ok else "FAIL"
            beats_asym = pub[0] >= ap[0] and pub[2] >= ap[2] and (pub[0] > ap[0] or pub[2] > ap[2])
            print(
                f"  {mode:32s} {_fmt(pub)} | MaxDD+2pp: {dd_ok} | cost<=0.5pp: {cost_ok} | "
                f"Sharpe>base: {sharpe_ok} -> {verdict} | dominates asymexit20: {beats_asym}"
            )

    print("\nDONE — all controls passed; figures above are the graded run.")
