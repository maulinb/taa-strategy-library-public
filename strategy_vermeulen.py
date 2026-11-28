#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Source: Chris Vermeulen, founder & Chief Market Strategist,
    TheTechnicalTraders.com (The Technical Traders, independent
    financial research publisher since 2001). Books: "Asset Revesting"
    (Vermeulen & Mulock, 2023) and "Technical Trading Mastery"
    (2nd ed.). Site: https://thetechnicaltraders.com/
  - Key public pages (fetched live 2026-11-20/21):
    * https://thetechnicaltraders.com/BAN/ — Best Asset Now (BAN)
      Model Factsheet, Aug 2026: the performance table carrying the
      published ACS figures — ACS +945.44% cumulative, MaxDD -5.96%
      (2008 -> Aug 2026; annualised NOT published — our derived
      figure from the published cumulative is ~13.4%/yr, labelled
      derived, not published); BAN +611.76% / 11.09% / -21.11%;
      SPY +426.00% / -56.47%; 60/40 +167.88% / -38.52%. All model
      figures exclude dividends, fees, slippage, taxes.
    * https://thetechnicaltraders.com/asset-revesting/ and
      https://thetechnicaltraders.com/different/ — Adaptive Compounding
      Strategy (ACS), the flagship multi-asset Asset Revesting model.
    * https://thetechnicaltraders.com/follow-the-price-and-not-the-predictions/
      — four Weinstein stages (base, bullish, topping, bearish); the
      direction of the 150-day SMA decides whether a market is
      trending higher or lower.
    * 2022 Sprott Money interview (dailydart.com, Sep 2022) —
      the asset hierarchy, verbatim: stocks, then bonds, then the US
      Dollar ETF (UUP), then the inverse dollar ETF (UDN), and
      finally T-Bills "to earn a little interest while waiting".
    * Deep research (2026-11-21, research_notes/
      vermeulen-technical-traders-deep-researc-20261121-0131/
      report.md): a faithful systematic replication is NOT possible
      from public material alone — the decision function (scoring
      weights, confirmation thresholds, stop/trailing-stop formulae,
      allocation splits, SPY-vs-QQQ rule) is proprietary and
      paywalled ($2,999/yr). The books explicitly disclaim
      step-by-step rules. Headline figures are the vendor's own
      hypothetical/simulated model results, unaudited, with no
      independent replication found; the only independent member
      evidence is Trustpilot n=3, 3.0/5 (one ~3yr member alleges
      underperformance vs SPY).
  - Status: LABELED RECONSTRUCTION of the ACS 150-day hierarchy
    ladder ONLY. The hierarchy order and the 150-day rising-MA trend
    test are Vermeulen's own public statements (cited above).
    Everything else in his system — the proprietary stage-analysis /
    momentum / volume / sentiment scoring, the exact entry triggers,
    the trailing-stop distances, the up-to-3 position sizing, and
    the SPY-vs-QQQ equity choice — is paywalled ($2,999/yr) and NOT
    public. Where this file fills a gap it does so with an explicitly
    labelled assumption, picked on principle and NEVER tuned to
    force-match the vendor's numbers (per Maulin's clarification
    2026-11-21).
  - KNOWN DISCREPANCY (paper-results rule — stated, not excused):
    on the published window (2008-01-31 -> 2026-08-31) this mode
    returns 13.06% CAGR / 0.92 Sharpe / -22.43% MaxDD (+875.30%
    cumulative) vs the published ACS +945.44% cumulative
    (~13.4%/yr derived) / -5.96% MaxDD. The return matches within
    ~0.4pp; the MaxDD gap (-22.43% vs -5.96% claimed) is the missing
    proprietary scoring/confirmation (D4). It is NOT the stops or
    targets: the sandbox best-effort variant, which adds the
    published 15% profit target and a 10% trailing stop, performs
    WORSE (3.67% CAGR / -32.97% MaxDD on the same window), and its
    daily trend test exits first in 419 of 423 exits — the target
    almost never fires. The vendor's figures are hypothetical /
    simulated, unaudited, exclude dividends/fees/slippage/taxes, and
    carry a hindsight disclaimer; no trade list, annual returns, or
    monthly ACS series is published to test them against.
  - Scope: this file promotes THREE modes — acs_spy_150d (the plain
    monthly 150-day ladder), acs_spy_150d_asymexit20 (same ladder,
    150-day entry / 20-day exit — see below), and
    acs_spy_blend5050_100_150 (the 50/50 blend of the plain 100-day
    and 150-day ladders — see below). The 20-day ladder modes, the
    5/20 short-term trend system (cash and inverse variants), the
    ACS best-effort variant, and the BAN-style sector rotation stay
    in the sandbox
    (research/sandbox/sandbox_strategy_vermeulen.py and
    sandbox_strategy_vermeulen_ban.py) and are NOT promoted here.
    The other 100/150 hybrids (H2 agreement, H3 fast-in/slow-out,
    H4 slow-in/fast-out, H5 blend + asymexit20) and all eight exit
    combos stay in the sandbox
    (research/sandbox/sandbox_strategy_vermeulen_100d.py) and are
    NOT promoted here — H4 is dominated by the blend on both legs
    and the rest fail the pre-registered bar (see BLEND MODE below).
    The 5/20 inverse modes are NEGATIVE and must never be promoted
    in any form. Maulin's mentioned oversold-bounce strategy has no
    published rules and is NOT implemented anywhere.
  - ASYMMETRIC-EXIT MODE (acs_spy_150d_asymexit20, added 2026-11-22
    on Maulin's order — "If the 20 day is only 1.5pp we should
    implement that as well"): the ONLY MaxDD improvement found in
    the 2026-11-22 horizon sweep
    (research/sandbox/sandbox_strategy_vermeulen_horizons.py, mode
    i150_asymexit20 — reproduced exactly here, published window
    11.54% CAGR / 0.90 Sharpe / -19.39% MaxDD). It is OUR
    construction, not a Vermeulen rule: Vermeulen states a 20-day
    horizon for timing and a 150-day horizon for the long-term
    stage test, but the asymmetric pairing (slow entry, fast exit)
    is our experiment, picked on principle and NEVER tuned to
    force-match the vendor's numbers. It is a DIFFERENT RISK
    PROFILE (MaxDD -19.39% at 11.60% CAGR), not a better strategy:
    it costs -1.52pp CAGR on the published window (-0.90pp full
    window) for +3.04pp MaxDD, with 145 rung changes (7.7/yr vs
    2.1/yr) and SPY occupancy 52.9% (vs 74.4%). The middle ground
    — 20d exit on the EQUITY rung only, symmetric 150d test for the
    defensive rungs — was tested 2026-11-22 and REJECTED as the
    implemented mode: it recovers CAGR to 12.23% and Sharpe to 0.92
    but gives back most of the MaxDD benefit (-21.26% vs -19.39%,
    because the Dec-2008 TLT leg is then held through its selloff
    on the slow test) — not strictly better on all three metrics,
    so the full asymmetric exit stands as ordered. See WHERE TO
    FIND RESULTS for the numbers.
  - KNOWN DISCREPANCY, asymmetric mode: on the published window it
    returns 11.54% CAGR / 0.90 Sharpe / -19.39% MaxDD (+657.92%
    cumulative) vs the published ACS +945.44% cumulative
    (~13.4%/yr derived) / -5.96% MaxDD — the CAGR gap widens to
    -1.9pp vs the plain mode's -0.4pp, while the MaxDD gap narrows
    to -13.4pp (from -16.5pp). Same cause as the plain mode (D4,
    missing proprietary scoring/confirmation); the fast exit is a
    partial substitute for the missing stops/scoring, not a
    replacement for them.
  - BLEND MODE (acs_spy_blend5050_100_150, added 2026-11-24 on
    Maulin's order — "Can you hybridize Vermeulen's 100 and 150?"
    then the promotion order): at each month-end hold HALF the
    plain 100-day ladder's rung and HALF the plain 150-day ladder's
    rung (daily decision weights = 0.5*B100 + 0.5*B150; both
    ladders the plain monthly hierarchy walk, first blend selection
    2008-01-31, the first month-end both ladders hold a rung). It
    is OUR combination, not a Vermeulen rule: Vermeulen publishes
    the ladders (the 150-day stage test and the 20-day timing
    horizon), not the blend. Grading vs the pre-registered bar
    (beat BOTH parents on Sharpe post-2008 without a worse MaxDD
    than the better parent): NO-SHARPE PASS — Sharpe 0.90 vs the
    150d's 0.92, so it does NOT pass the bar as written, but its
    MaxDD (-19.60%) is SHALLOWER than BOTH parents (100d -21.30%,
    150d -22.43%) with CAGR (12.02%) between them (100d 10.82%,
    150d 13.06%). Maulin promoted it on that drawdown-shaped
    profile: it is a DIFFERENT RISK PROFILE, not a better
    strategy — it buys 2.83pp MaxDD vs the plain 150d for 1.04pp
    CAGR. The lesson the hybrid study proved: the two ladders are
    ONE signal at two speeds on identical month-ends, so combining
    them interpolates between the parents instead of diversifying
    them — what combination genuinely buys is drawdown shaping,
    paid for in Sharpe, not in addition to it. Deliberately NOT
    promoted: H2 agreement (10.35%/0.78/-21.58% — worse on all
    three), H3 fast-in/slow-out (12.56%/0.90/-25.56% — worst MaxDD
    of any real-ETF form), H4 slow-in/fast-out (11.70%/0.85/
    -20.21% — dominated by H1 on both legs: lower CAGR, deeper
    MaxDD), H5 blend + asymexit20 (8.22%/0.72/-18.39% — shallowest
    MaxDD of the family, bought with a ~25% mean cash weight and
    a 3.8pp CAGR cost), and all eight exit combos X1-X8 on either
    base (none dominates the asymexit20 terms on the 150d base;
    the two passes, X5/X6, are on the dominated 100d base).
    Source for all of these: the 2026-11-24 hybrid + exit-combo
    study in research/sandbox/sandbox_strategy_vermeulen_100d.py
    (classes VermeulenACSHybrid / VermeulenACSExitCombo); full
    figures in WHERE TO FIND RESULTS.
  - What we implemented (monthly):
    1. At each month-end close, walk the hierarchy top-down and hold
       the FIRST rung whose price is above its RISING 150-day moving
       average: Close[t] > SMA150[t] and SMA150[t] > SMA150[t-1].
    2. Hierarchy: SPY (stocks) -> TLT (bonds) -> UUP (US dollar) ->
       UDN (inverse dollar) -> BIL (T-bills). BIL is the terminal
       rung: if no rung is in trend, hold BIL.
    3. 100% in the selected rung; next-close execution (repo
       convention — the runner applies B.shift(1), Convention A);
       no look-ahead (signal at month-end close t applies from t+1).
    4. Asymmetric mode (acs_spy_150d_asymexit20) ONLY: entries as
       in (1), but the HELD rung is exited when its price falls
       below its RISING 20-day moving average — Close[t] < SMA20[t]
       or SMA20[t] <= SMA20[t-1] ends the holding at the next
       month-end selection, and the walk drops to the next rung that
       passes its 150-day entry test. The fast test replaces the
       slow test for the held rung only; a rung is never ENTERED on
       the 20-day test.
  - Published numbers (2008 -> Aug 2026, model, ex-dividends/fees):
    ACS +945.44% cumulative / MaxDD -5.96% (annualised ~13.4%/yr
    derived, not published); SPY +426.00% / -56.47%.
  - Our deviations (all labeled):
    (a) D1 FREQUENCY: the source trades on DAILY signals (ACS 5-12
        signals/yr). We select at MONTH-END (library convention).
        Monthly selection caps trades at 12/yr, but a daily signal
        can exit mid-month where we cannot — our drawdowns will be
        deeper than ACS's. (This mode makes only 2.1 rung changes/yr
        — slower than the source's 5-12/yr band — because the
        150-day test is much slower than the 20-day test.)
    (b) D2 SINGLE RUNG: ACS holds up to 3 positions with published
        allocation percentages (paywalled). We hold 100% in one rung.
        No sizing rule is invented; the single-rung choice is the
        literal hierarchy walk.
    (c) D3 NO STOPS / TARGETS: ACS manages every position with
        profit-taking targets and protective/trailing stops
        (paywalled). This mode holds the rung until the month-end
        trend test fails. Expected to be a source of the MaxDD gap —
        but the sandbox best-effort run DISPROVED that as the main
        cause (see KNOWN DISCREPANCY above).
    (d) D4 NO STAGE/MOMENTUM SCORING: the proprietary ranking model
        (stage analysis, momentum, relative strength, volume flows,
        sentiment, money flows, volatility) is not public. Our only
        trend test is the published MA rule. A rung can pass our MA
        test while failing Vermeulen's stage test, and vice versa.
        This is the residual gap behind the MaxDD discrepancy.
    (e) D5 EQUITY RUNG: SPY vs QQQ selection is unstated; this mode
        fixes SPY rather than inventing a relative-strength rule
        between them. (The QQQ 20-day sensitivity stays in the
        sandbox.)
    (f) D6 WINDOW: full hierarchy available from BIL inception
        (2007-05-30); this mode's backtest starts at the first
        month-end after warmup (2008-01-31). The published window is
        2008 -> Aug 2026; our comparison window is 2008-01-31 ->
        2026-08-31 — one month of Jan 2008, when SPY fell ~6%, is
        outside its window.
    (g) D7 COSTS: gross, 0 bps (source excludes fees/slippage too,
        but also excludes dividends — ours INCLUDES dividends via
        adjusted closes, a small tailwind of ~1.5-2pp/yr on equity
        legs; see WHERE TO FIND RESULTS).
    (h) D8 PANEL QUIRK (found by the sandbox smoke run, 2026-11-21):
        data/taa_prices.csv carries weekend/holiday rows where every
        ticker is NaN. A rolling mean over the raw panel is NaN
        everywhere (every 150-row window spans a weekend), which made
        the first smoke run sit in BIL for the whole backtest. The
        loader drops all-NaN rows and forward-fills; any future
        loader change must preserve that step.
  - Validation: see WHERE TO FIND RESULTS.

ALGORITHM INTUITION:
  "Own only assets rising in value; step aside from weakness; wait
  with purpose." A fixed ladder of uncorrelated assets is walked
  top-down every month: equities first, then bonds, then the dollar,
  then the inverse dollar, then T-bills. The first rung in a
  confirmed uptrend (price above a rising 150-day moving average)
  gets all the capital; everything below it is ignored until the
  rung above breaks down. The bet is that asset-class trends persist
  for months, that the ladder order (risk assets -> duration ->
  dollar -> inverse dollar -> cash) matches the order in which
  capital seeks safety in a selloff, and that refusing to hold a
  falling asset is worth more than any timing precision. It is a
  capital-preservation-first rotation, not a return-maximisation
  one: the upside is catching the equity leg, the edge is refusing
  the drawdown. The 150-day test is the slow version of that bet:
  it stays in SPY 74% of the time and changes rungs only ~2x/yr,
  so it compounds through long equity trends and pays for it with
  slow exits at turning points.

  The asymmetric mode (acs_spy_150d_asymexit20) makes the same bet
  with an uneven clock: SLOW to enter (the 150-day test must pass
  before any rung is bought) and FAST to exit (the held rung is
  dropped the month-end its price falls below a rising 20-day MA).
  The bet is that crash legs are fast and bull legs are slow, so a
  fast exit cuts the worst months at a price — the whipsaw tax —
  that is smaller than the drawdown it avoids. On this window the
  price is real: 145 rung changes (7.7/yr) and SPY occupancy 52.9%
  mean the mode sits out many good equity months, exiting on every
  20-day wobble and missing rebounds. It is a lower-drawdown risk
  profile bought with return, not a free improvement: MaxDD
  -19.39% at 11.60% CAGR vs the plain mode's -22.43% at 12.50%.

  The blend mode (acs_spy_blend5050_100_150) makes the same bet at
  two speeds at once: half the book follows the fast (100-day)
  ladder, half the slow (150-day) ladder, so the book is never
  wholly wrong about the speed of a turn. The bet is that the
  drawdown shaping is worth the interpolation cost: when the
  ladders disagree the book holds half in each rung, which halves
  the worst single-ladder mistake (2022: -6.78% vs the 150d's
  -11.75%) while keeping most of the slow ladder's return (GFC:
  -1.45% vs the 100d's -11.02%). It is a drawdown-shaped risk
  profile bought with Sharpe, not a free improvement: MaxDD
  -19.60% at 12.02% CAGR vs the plain 150d's -22.43% at 13.06%.

WHEN IT WORKS:
  Long, clean asset-class trends with orderly rotation — 2009-2019
  equities, 2020-2021 post-crash recovery, 2023-2025 equity trend:
  the ladder sits in SPY for months and compounds. Works when one
  rung trends for quarters (few rung changes per year) and when
  breakdowns are gradual enough for a month-end exit to catch most
  of the move. The 150-day test's edge is patience: it ignores
  months of chop that would flip a 20-day test.
  The asymmetric mode additionally works in FAST crashes: Mar 2020
  drops out of the top-3 drawdowns entirely (SPY exited late Feb
  2020 on the 20-day test), the Dec-2008 episode is cut to -18.40%
  (from -22.43%), and it wins every fast-crash window outright on
  the pre-2008 proxy panel too (GFC +7.86% vs -0.67% for the plain
  mode; COVID +12.71% vs -3.92%).
  The blend mode additionally works where the two ladders split:
  it halves the 150d's 2022 loss (-6.78% vs -11.75%) and recovers
  most of the 100d's GFC shortfall (-1.45% vs -11.02%), and its
  in-window drawdown is shallower than both parents' in 2022
  (-9.95% vs -13.42% / -16.53%). Its worst full-window episode is
  the parents' shared Dec 2008 -> Jul 2009 TLT-leg drawdown at
  -19.60% — shallower than either parent's worst.

WHEN IT DOESN'T:
  Fast crashes inside a month (Oct 2008, Mar 2020, 2022 bond
  selloff): a month-end signal cannot exit mid-month, so the book
  rides the rung down to the next selection date — the D1 gap bites
  hardest here, and our MaxDD will exceed the published -5.96% by
  a wide margin. Slow-MA lag at turning points: the 150-day test
  re-enters late after bottoms and exits late after tops, so it
  can buy into a still-falling market (Dec 2008) and sit through
  the first months of a recovery in the wrong rung. Rate-hike
  regimes where BOTH stocks and bonds fall together (2022): the
  ladder falls through to UUP/UDN/BIL, which protects capital but
  gives up the bond hedge the ladder assumes. UDN is a weak rung
  in practice: the dollar rarely trends hard enough, for long
  enough, for an inverse-dollar leg to pay (1.8% occupancy).
  The asymmetric mode additionally fails in GRINDING bears and
  CHOPPY markets: its worst episode is now the 2022 grind
  (-19.39%, Sep 2021 -> May 2022) — the fast exit cannot help a
  slow decline, and the 20-day test fires on every wobble (5-11
  rung changes every year, no quiet years), so the mode spends
  only 52.9% of the time in SPY and misses rebounds. On the
  pre-2008 proxy panel it costs -1.9pp CAGR (7.05% vs 8.94%) and
  barely dents the dominant 1987 crash (-32.45% vs -33.24%): a
  one-day crash inside a month cannot be exited by any month-end
  test, fast or slow. The exit helps fast-crash regimes and costs
  in grinding/bull regimes — the trade-off, stated plainly.
  The blend mode additionally fails where BOTH ladders are wrong
  together: the Dec-2008 TLT leg is still its worst episode
  (-19.60%) because both parents held TLT into the bond selloff,
  and pre-2008 it dilutes the 150d's good era (proxy pre-2008
  Sharpe 0.75 vs the 150d's 0.88) without repairing the 100d's bad
  one — hybridization interpolates, it does not diversify.

PAPER-UNIQUE ITEMS:
  - The five-rung hierarchy itself (SPY -> TLT -> UUP -> UDN ->
    BIL), quoted from Vermeulen's 2022 interview — the only
    strategy in the library with a dollar / inverse-dollar ladder
    below bonds.
  - Trend test is price above a RISING moving average (both
    conditions), not price above a flat MA — the rising condition
    is the part Vermeulen states explicitly.
  - The 150-day horizon from his own statements: the direction of
    the 150-day SMA decides whether a market is trending higher or
    lower (long-term stage test, Weinstein stages).
  - No stops, no profit targets, no momentum ranking in this mode —
    deliberately, because all three are paywalled (D3/D4). This
    file is a hierarchy-only reconstruction, not a full ACS clone.
  - The 20-day exit in acs_spy_150d_asymexit20 is OUR construction,
    not Vermeulen's rule: he states a 20-day horizon for timing and
    a 150-day horizon for the long-term stage test, but never pairs
    them as an asymmetric entry/exit. The pairing was our
    experiment in the 2026-11-22 horizon sweep, implemented on
    Maulin's order; it is labeled as such everywhere it appears.
  - The 50/50 blend in acs_spy_blend5050_100_150 is OUR
    combination, not Vermeulen's rule: he publishes the ladders,
    not the blend. The 100-day ladder itself is our horizon variant
    of his stated 150-day stage test (the 100d was graded in the
    2026-11-24 sandbox study and stays unpromoted as a standalone
    mode — dominated by the 150d pair). The blend's weights are
    fixed 0.5/0.5 by construction, never fitted.
  - BIL is a real position earning the T-bill yield (adjusted
    closes), not a zero-yield cash placeholder — per the standing
    cash-leg principle.

DRAWDOWN ANATOMY:
  - Episode: Dec 2008 -> Jul 2009, -22.43% (full-window MaxDD).
    [observed by us, 2026-11-21] Peak 2008-12-31, trough
    2009-07-10, recovered 2009-12-24. Mechanism: the ladder
    rotated INTO bonds at the top of the flight-to-safety rally —
    TLT Dec 2008 -> Mar 2009, then BIL in April, then SPY from
    May. TLT fell -10.9% by Mar 31 and -17.9% by Jul 10, so the
    bond leg's own selloff drove most of the drawdown; SPY's
    June-July 2009 pullback (-4.4% May 29 -> Jul 10) took equity
    to the trough. Lesson: the ladder has no "stay put" rule and
    the slow test can rotate into a rung at exactly its top — the
    hierarchy protects against equity crashes, not against the
    safe-haven leg itself reversing. CORRECTION (2026-11-21,
    rung-verified): the sandbox file's account of this episode
    attributes the drawdown to re-entering SPY in Dec 2008; the
    rung data shows the mode held TLT Dec 2008 -> Mar 2009, BIL
    in April, SPY only from May. The sandbox wording is wrong and
    is flagged for correction there, not copied here.
  - Episode: Feb 2020 -> Mar 2020, -18.50%. [observed by us]
    Peak 2020-02-20, trough 2020-03-18, recovered 2020-08-03.
    Mechanism: fast crash inside a selection interval. The mode
    held SPY into the Feb 20-28 crash leg (SPY -12.1% in six
    trading days) because the month-end signal could not exit
    mid-month; it rotated to TLT on Feb 28, and TLT's own
    mid-March liquidity dislocation (-6.2% Mar 2 -> Mar 18)
    extended the drawdown to the trough. Lesson: the D1 frequency
    gap in its purest form, compounded by the safe-haven leg
    failing at the same moment — the published -5.96% MaxDD
    implies exits this mode cannot make.
  - Episode: Jan 2022 -> May 2022, -16.53%. [observed by us]
    Peak 2022-01-04, trough 2022-05-27, recovered 2023-07-31
    (14 months to recover). Mechanism: grinding bear + whipsaw.
    SPY legs Jan-Feb and Mar-Apr during the equity selloff (SPY
    -12.8% Jan 4 -> May 27) with UUP in between (+1.6% Feb-Mar,
    roughly flat — no help, no harm); stocks AND bonds fell
    together, so every rung except cash lost. Lesson: the ladder
    assumes bonds hedge equities; in a rate-hike regime they
    don't, and the slow test's whipsaw between SPY and UUP pays
    turnover without protection. The long recovery (14 months)
    follows from the low post-trough CAGR, not from the depth.
  - Asymmetric mode (acs_spy_150d_asymexit20) — [observed by us,
    2026-11-22] Worst episodes (full window):
    (1) Sep 2021 -> May 2022, -19.39% (full-window MaxDD). Peak
    2021-09-02 (SPY), trough 2022-05-27 (UUP), recovered
    2024-03-12. Mechanism: the 2022 grind is now the worst
    episode — the crash episodes were all cut, so what remains is
    the slow decline the fast exit cannot help. Lesson: the exit
    buys protection against fast crashes, not against grinding
    bears; in a grind the mode still whipsaws (SPY occupancy
    52.9%) and pays the whipsaw tax without the protection.
    (2) Dec 2008 -> Jun 2009, -18.40% (was -22.43% in the plain
    mode). Peak 2008-12-30 (TLT), trough 2009-06-22 (SPY),
    recovered 2010-04-23. Mechanism: the fast exit left the TLT
    leg earlier, cutting ~4pp off the plain mode's episode.
    (3) Aug 2011 -> Oct 2011, -17.23%. Peak 2011-08-19 (TLT),
    trough 2011-10-27 (TLT), recovered 2013-03-05. Mechanism: the
    2011 debt-ceiling drawdown, held in TLT throughout — the fast
    exit fires on price, not on the rung, so a bond-leg drawdown
    is only partly cut. Note Mar 2020 is NOT in the top 3 for
    this mode (exited SPY late Feb 2020 on the 20-day test).
  - Blend mode (acs_spy_blend5050_100_150) — [observed by us,
    2026-11-24] Worst episode (full window): Dec 2008 -> Jul
    2009, -19.60% (full-window MaxDD) — the parents' shared TLT
    leg: both ladders held TLT Dec 2008 -> Mar 2009, so the blend
    could not escape the bond selloff either; it only softens it
    (150d -22.43%, 100d -21.30%). The 2022 grind is second at
    -9.95% in-window (calendar 2022 return -6.78% vs the 150d's
    -11.75%): the blend's drawdown shaping is real where the
    ladders disagree, and absent where they agree. Lesson: the
    blend protects against a wrong SPEED call, not against a wrong
    RUNG call.
  - Observed vs inferred: all episodes above are observed in our
    run; the source's published ACS MaxDD is -5.96%
    (2008 -> Aug 2026).

WHERE TO FIND RESULTS:
  - Root file: strategy_vermeulen.py (this file). Sandbox research
    record: research/sandbox/sandbox_strategy_vermeulen.py (3 ACS
    modes + 5/20 system + best-effort; unchanged on promotion).
  - Data: repo panel data/taa_prices.csv (Yahoo adjusted closes),
    tickers SPY/TLT/UUP/UDN/BIL; truncated to the 2026-11-19
    settled close (the 2026-11-20 rows were partial intraday bars
    when validated — the published window ends Aug 2026, so the
    truncation does not affect the published-window comparison).
    Full hierarchy from 2007-05-30 (BIL inception).
  - Source numbers: ACS +945.44% cumulative / MaxDD -5.96%
    (2008 -> Aug 2026, ex-dividends/fees/slippage/taxes; annualised
    ~13.4%/yr derived from the published cumulative, not published);
    SPY +426.00% / -56.47%.
  - Literature: docs/literature/web/thetechnicaltraders-acs/
    (source.md + page copy; full-page PDF outstanding — no PDF
    tool in this environment) and
    docs/literature/web/thetechnicaltraders-ban/ (BAN factsheet
    table). Deep research:
    research_notes/vermeulen-technical-traders-deep-researc-20261121-0131/report.md.
  - Our numbers (2026-11-21, adjusted closes incl. dividends,
    gross 0 bps, next-close, monthly month-end, truncated to the
    2026-11-19 settled close; Sharpe vs zero, daily, n/252 years):
      acs_spy_150d: 12.50% CAGR / 0.89 Sharpe / -22.43% MaxDD
        (2008-01-31 -> 2026-11-19); published window 2008-01-31 ->
        2026-08-31: +875.30% cum / 13.06% CAGR / 0.92 Sharpe /
        -22.43% MaxDD.
        Rung occupancy: SPY 74.4%, TLT 14.1%, UUP 7.5%, BIL 2.2%,
        UDN 1.8%; 40 rung changes, 2.1/yr (below the source's
        5-12/yr — the 150-day test is much slower). Yearly:
        2011 +30.8%, 2013 +32.3%, 2021 +28.7%, 2022 -11.2%.
      acs_spy_150d_asymexit20: 11.60% CAGR / 0.91 Sharpe / -19.39%
        MaxDD (2008-01-31 -> 2026-11-19); published window
        2008-01-31 -> 2026-08-31: +657.92% cum / 11.54% CAGR /
        0.90 Sharpe / -19.39% MaxDD. TRADE-OFF vs the plain mode:
        CAGR -1.52pp published (-0.90pp full window), Sharpe -0.02
        published (+0.02 full), MaxDD +3.04pp — a different risk
        profile, NOT a better strategy. Rung occupancy: SPY 52.9%,
        TLT 19.4%, UUP 14.1%, UDN 7.5%, BIL 6.2%; 145 rung changes,
        7.7/yr. Yearly: 2009 -3.7%, 2010 +20.1%, 2011 +9.5%,
        2013 +29.7%, 2019 +27.6%, 2020 +43.3%, 2021 +11.8%,
        2022 -10.1%.
      Middle ground TESTED AND REJECTED (2026-11-22, scratch script
        /tmp/vermeulen_asym20_middle.py — ephemeral; numbers in the
        PR body): 20d exit on the EQUITY rung only, symmetric 150d
        test for the defensive rungs — published 12.23% / 0.92 /
        -21.26%, full 12.29% / 0.93 / -21.26%, 124 changes (6.6/yr).
        Recovers CAGR (+0.69pp vs the full exit) but gives back
        most of the MaxDD benefit (-21.26% vs -19.39%): the Dec-2008
        TLT leg is then held through its selloff on the slow test
        (worst episode -21.26%, Dec 2008 -> Jun 2009). Not strictly
        better on all three metrics, so not implemented.
      acs_spy_blend5050_100_150: 11.70% CAGR / 0.88 Sharpe / -19.60%
        MaxDD (2008-01-31 -> 2026-11-19); published window
        2008-01-31 -> 2026-08-31: +721.18% cum / 12.02% CAGR /
        0.90 Sharpe / -19.60% MaxDD. NO-SHARPE PASS vs the parents
        on the published window: MaxDD -19.60% is shallower than
        BOTH parents (100d -21.30%, 150d -22.43%), CAGR 12.02%
        sits between them (100d 10.82%, 150d 13.06%), Sharpe 0.90
        below the 150d's 0.92. TRADE-OFF vs the plain 150d: CAGR
        -1.04pp published (-0.80pp full window), Sharpe -0.02
        published (-0.01 full), MaxDD +2.83pp — a drawdown-shaped
        risk profile, NOT a better strategy. Dominant-rung
        occupancy: SPY 76.7%, TLT 14.5%, UUP 6.6%, UDN 2.2%
        (BIL never dominant — the blend holds cash only when both
        ladders agree on it); 39 dominant-rung changes, 2.1/yr.
        Yearly: 2009 +5.1%, 2010 +14.7%, 2011 +30.8%, 2012 +7.0%,
        2013 +32.3%, 2014 +13.5%, 2015 -11.8%, 2016 +13.5%,
        2017 +21.7%, 2018 +0.0%, 2019 +17.4%, 2020 +14.9%,
        2021 +24.3%, 2022 -6.2%, 2023 +8.7%, 2024 +24.9%,
        2025 +8.0%, 2026 -2.0% (to Nov 19). Episode check: GFC
        window -1.45% (100d -11.02%, 150d +5.82%); calendar 2022
        -6.78% (100d -1.85%, 150d -11.75%). Root file reproduces
        the sandbox H1 (VermeulenACSHybrid v100150_blend5050)
        BIT-IDENTICALLY: equity and B max diff 0.0 over the full
        window, verified 2026-11-24. Deliberately NOT promoted
        alongside it: H2 10.35%/0.78/-21.58%, H3 12.56%/0.90/
        -25.56%, H4 11.70%/0.85/-20.21% (dominated by H1 on both
        legs), H5 8.22%/0.72/-18.39%, and exit combos X1-X8 on
        either base — see the BLEND MODE paragraph in SOURCE and
        the sandbox hybrid report
        (~/workspace/goals/full-strategy-library-run-and-ranked-results/hidden_files/vermeulen_100d_2026-11-24.md).
      Proxy-panel caveat (pre-2008, sandbox
        sandbox_strategy_vermeulen_proxy_horizons.py): the exit
        costs -1.9pp CAGR pre-2008 (7.05% vs 8.94%) and barely
        dents the 1987 crash (-32.45% vs -33.24%) — it helps
        fast-crash regimes and costs in grinding/bull regimes.
    VERDICT: PARTIAL, LABELED RECONSTRUCTION. What matches:
    published-window CAGR 13.06% is within ~0.4pp of ACS's derived
    ~13.4%/yr and cumulative +875% vs +945% is the closest of the
    three sandbox ladder modes. What does not: MaxDD -22.43% vs
    the published -5.96% — the gap is the missing proprietary
    machinery (D4 scoring/confirmation), exactly as flagged before
    the run. Do NOT promote or quote as an exact replication; the
    honest label is a Vermeulen-style 150-day hierarchy rotation.
  - Runner trial Nov 21, 2026 (--strategy strategy_vermeulen
    --skip-preflight --no-plots, TAA_OFFLINE=1, pandas 3.1.1 venv,
    exit 0): 1 mode planned, 0 omitted; Vermeulen [acs_spy_150d]
    12.48%/0.86/-22.43% (2008-01-31 -> 2026-11-19; runner Sharpe =
    CAGR/vol, runner CAGR uses calendar years vs standalone n/252 —
    the 0.02pp CAGR / 0.03 Sharpe deltas are convention, not logic;
    MaxDD and $9.12 terminal wealth identical). Current composition
    UUP 100% — from the partial-month Nov 19 selection (panel ends
    Nov 19, so November's "month-end" is Nov 19; same partial-month
    caveat as HAA-Simple). Last completed month-end signal (Oct 30)
    was SPY.
  - Runner trial Nov 22, 2026 (same command, after adding
    acs_spy_150d_asymexit20; exit 0): 2 modes planned, 0 omitted;
    Vermeulen [acs_spy_150d] 12.48%/0.86/-22.43% — BIT-IDENTICAL to
    the stored attempt-36 row, so the existing mode is untouched;
    Vermeulen [acs_spy_150d_asymexit20] 11.58%/0.89/-19.39%
    (2008-01-31 -> 2026-11-19; Vol 13.03%, MaxMonthlyDD -18.95%,
    WorstMonth -13.07%; runner-vs-standalone deltas are the same
    stat conventions as above). Current composition UUP 100% for
    both modes (partial-month Nov 19 selection). Last completed
    month-end signals (Oct 30): plain mode SPY, asymmetric mode
    UUP (the fast exit had already left SPY). First dashboard rows
    for the new mode need the next full run after merge.
  - Runner trial Nov 24, 2026 (FILE_FILTER="strategy_vermeulen.py"
    --skip-preflight --no-plots, TAA_OFFLINE=1, pandas 3.1.1 venv,
    exit 0): 11 strategies ran, 0 omitted; Vermeulen
    [acs_spy_150d] 12.48%/0.86/-22.43% and Vermeulen
    [acs_spy_150d_asymexit20] 11.58%/0.89/-19.39% — BOTH
    BIT-IDENTICAL to the Nov 22 trial, so the existing modes are
    untouched; Vermeulen [acs_spy_blend5050_100_150] 11.68%/0.85/
    -19.60% (2008-01-31 -> 2026-11-19; runner-vs-standalone
    deltas are the same stat conventions as above). Current
    composition UUP 100% (partial-month Nov 19 selection — both
    ladders agree on UUP); last completed month-end signal
    (Oct 30) was split 50% SPY / 50% UUP (the ladders disagreed:
    150d SPY, 100d UUP). First dashboard rows for the new mode
    need the next full run after merge (attempt 38).
  - Paper map row: data/paper_algorithm_map.csv (strategy_vermeulen.py).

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

from algo import Algo  # noqa: E402
from result import AlgoResult  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES_PATH = os.path.join(HERE, "data", "taa_prices.csv")

# Data sources (AGENT_PROCEDURES §8.10): the strategy self-loads
# data/taa_prices.csv directly (Yahoo adjusted closes). SELF_LOADING
# exempts it from the runner's panel filter, but the declaration is
# kept so the CI test and declare-then-use checks pass.
DATA_SOURCES = {
    "yahoo": ["SPY", "TLT", "UUP", "UDN", "BIL"],
    "fmp": [],
    "fred": [],
    "csv": ["taa_prices.csv"],
}

# Per-algorithm parameters — the single place to update rules.
# Hierarchy (Sprott 2022 interview, verbatim order): stocks -> bonds ->
# US dollar (UUP) -> inverse dollar (UDN) -> T-bills (BIL).
# Roles are per-algorithm (ticker-role convention): Algo logic reads
# tickers from self.config["tickers"], never from literals.
LAST_CLOSE = "2026-11-19"  # Nov 20 rows were partial intraday bars at validation.

MODE_REGISTRY = {
    "acs_spy_150d": {
        "label": "Vermeulen ACS hierarchy, SPY equity rung, 150-day MA trend test, monthly (labeled reconstruction)",
        "tickers": {
            "equity": "SPY",
            "bond": "TLT",
            "dollar": "UUP",
            "inverse_dollar": "UDN",
            "cash": "BIL",
        },
        "ma_days": 150,
        "citation": (
            "Asset Revesting hierarchy (stocks -> bonds -> UUP -> UDN -> "
            "T-bills) with Vermeulen's stated long-term stage test: price "
            "above a RISING 150-day moving average. Published ACS: "
            "+945.44% cum / MaxDD -5.96% (2008-Aug 2026, vendor "
            "hypothetical/simulated, unaudited). KNOWN DISCREPANCY: ours "
            "13.06%/0.92/-22.43% on the published window — MaxDD gap is "
            "the missing proprietary scoring/confirmation."
        ),
    },
    "acs_spy_150d_asymexit20": {
        "label": "Vermeulen ACS hierarchy, SPY equity rung, 150-day entry / 20-day exit, monthly (labeled reconstruction, lower-drawdown risk profile)",
        "tickers": {
            "equity": "SPY",
            "bond": "TLT",
            "dollar": "UUP",
            "inverse_dollar": "UDN",
            "cash": "BIL",
        },
        "ma_days": 150,
        "exit_ma_days": 20,
        "citation": (
            "Same hierarchy and 150-day entry test as acs_spy_150d, but "
            "the HELD rung is exited when its price falls below its "
            "RISING 20-day moving average (fast exit, slow entry). OUR "
            "construction from the 2026-11-22 horizon sweep "
            "(sandbox_strategy_vermeulen_horizons.py, mode "
            "i150_asymexit20), implemented on Maulin's order "
            "2026-11-22 — NOT a Vermeulen rule. Published window "
            "11.54%/0.90/-19.39% vs the plain 150d's 13.06%/0.92/"
            "-22.43%: buys 3.04pp MaxDD for 1.52pp CAGR. A different "
            "risk profile, not a better strategy."
        ),
    },
    "acs_spy_blend5050_100_150": {
        "label": "Vermeulen ACS hierarchy, SPY equity rung, 50/50 blend of the 100-day and 150-day ladders, monthly (OUR combination — labeled reconstruction, drawdown-shaped risk profile)",
        "tickers": {
            "equity": "SPY",
            "bond": "TLT",
            "dollar": "UUP",
            "inverse_dollar": "UDN",
            "cash": "BIL",
        },
        "ma_days": 150,
        "blend_ma_days": 100,
        "citation": (
            "At each month-end, hold HALF the plain 100-day ladder's "
            "rung and HALF the plain 150-day ladder's rung (daily "
            "decision weights = 0.5*B100 + 0.5*B150, both ladders the "
            "plain monthly hierarchy walk). OUR combination from the "
            "2026-11-24 hybrid study "
            "(research/sandbox/sandbox_strategy_vermeulen_100d.py, "
            "class VermeulenACSHybrid, form blend5050), promoted on "
            "Maulin's order 2026-11-24 — NOT a Vermeulen rule: "
            "Vermeulen publishes the ladders, not the blend. "
            "Published window 12.02%/0.90/-19.60% vs the parents' "
            "13.06%/0.92/-22.43% (150d) and 10.82%/0.80/-21.30% "
            "(100d): MaxDD shallower than BOTH parents with CAGR "
            "between them. A different risk profile, not a better "
            "strategy."
        ),
    },
}

# Declared modes (AGENT_PROCEDURES §4.2): the runner's MODES declaration
# wins over registry inference.
MODES = {"Vermeulen": ["acs_spy_150d", "acs_spy_150d_asymexit20", "acs_spy_blend5050_100_150"]}

# Hierarchy role order (top-down walk): equity -> bond -> dollar ->
# inverse dollar -> cash (terminal rung).
_HIERARCHY_ROLES = ["equity", "bond", "dollar", "inverse_dollar", "cash"]


def _load_panel(tickers) -> pd.DataFrame:
    """Adjusted closes from the repo panel, truncated to the last
    settled close. BIL adjusted close grows with the T-bill yield,
    so the cash leg earns yield (no zero-yield placeholder).
    NOTE: the panel index carries weekend/holiday rows where every
    ticker is NaN — those rows are dropped and the rest forward-
    filled, otherwise any rolling mean is NaN everywhere (a 150-row
    window always spans a weekend)."""
    px = pd.read_csv(PRICES_PATH, index_col=0, parse_dates=True).sort_index()
    px = px[tickers].loc[:LAST_CLOSE]
    px = px.dropna(how="all").ffill()
    return px


def _month_ends(idx: pd.DatetimeIndex) -> list:
    """Last trading day of each calendar month (months whose calendar
    month-end falls on a weekend still get a selection date)."""
    out = []
    for _, grp in pd.Series(index=idx).groupby([idx.year, idx.month]):
        out.append(grp.index.max())
    return sorted(out)


class Vermeulen(Algo):
    """Chris Vermeulen's ACS hierarchy, 150-day ladder (labeled reconstruction)."""

    SELF_LOADING = True

    def __init__(self, mode="acs_spy_150d", config=None, **kwargs):
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown Vermeulen mode: {mode}")
        if config is None:
            config = MODE_REGISTRY[mode]
        self.mode = mode
        # Own copy of the registry entry (AGENT_PROCEDURES §4.2):
        # callers mutating the returned config must never alias the
        # shared registry.
        self.config = config.copy()
        self.config["tickers"] = config["tickers"].copy()
        self.ma_days = int(self.config["ma_days"])
        # Asymmetric exit (acs_spy_150d_asymexit20 only): the HELD rung
        # is exited on this faster MA test; entries still use ma_days.
        # None for the plain mode — its code path is unchanged.
        self.exit_ma_days = self.config.get("exit_ma_days")
        # Blend (acs_spy_blend5050_100_150 only): the second ladder's
        # MA length; the mode holds 0.5*B[blend_ma_days] +
        # 0.5*B[ma_days]. None for the single-ladder modes — their
        # code path is unchanged.
        self.blend_ma_days = self.config.get("blend_ma_days")
        self.hierarchy = [self.config["tickers"][r] for r in _HIERARCHY_ROLES]
        super().__init__(min_history_days=self.ma_days + 5, **kwargs)
        self._last_rung = None

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Vermeulen":
        if mode not in MODE_REGISTRY:
            raise ValueError(f"Unknown Vermeulen mode: {mode}")
        cfg = MODE_REGISTRY[mode].copy()
        cfg["tickers"] = cfg["tickers"].copy()
        kwargs.pop("mode", None)
        return Vermeulen(mode=mode, config=cfg, **kwargs)

    def _ladder_monthly_weights(self, prices, ma_days):
        """Monthly decision weights of the PLAIN hierarchy ladder at
        one MA length: at each month-end, walk the hierarchy
        top-down and hold the first rung whose price is above its
        RISING SMA(ma_days); BIL is the terminal rung. Identical
        logic to the plain mode's walk in run() (and to the sandbox
        parents v100_spy / v150_spy) — used only by the blend mode
        so the single-ladder code paths stay untouched. Returns
        (monthly_w, rung): decision weights and the picked rung per
        month-end selection date."""
        idx = prices.index
        sma = prices.rolling(ma_days).mean()
        rising = sma > sma.shift(1)
        in_trend = (prices > sma) & rising
        sel_dates = [t for t in _month_ends(idx) if idx.get_loc(t) >= ma_days]
        monthly_w = pd.DataFrame(0.0, index=sel_dates, columns=self.hierarchy)
        rung = pd.Series(index=sel_dates, dtype=object)
        for t in sel_dates:
            pick = self.hierarchy[-1]
            for r in self.hierarchy[:-1]:
                if bool(in_trend.at[t, r]):
                    pick = r
                    break
            monthly_w.at[t, pick] = 1.0
            rung.at[t] = pick
        return monthly_w, rung

    def run(self, S=None) -> AlgoResult:
        # S is accepted and ignored: SELF_LOADING — the runner passes its
        # shared panel, but this strategy self-loads data/taa_prices.csv
        # (see _load_panel) and never touches S.
        prices = _load_panel(self.hierarchy).replace(0, np.nan)
        # Start only once the whole hierarchy exists (BIL, the last to
        # launch, starts 2007-05-30) — no zero-filling through warmup.
        prices = prices.dropna()
        idx = prices.index
        if self.blend_ma_days is not None:
            # H1 blend5050: 0.5*B100 + 0.5*B150 on the monthly
            # decision weights. The blend starts at the first
            # month-end BOTH ladders hold a rung (the 150-day
            # ladder's first selection, 2008-01-31) — exactly the
            # sandbox hybrid rule (trim to the first date both
            # parents are fully invested). The blended B is a
            # decision-weight frame on the same Convention-A footing
            # as the parents' B, so no extra shift is applied.
            w_fast, _ = self._ladder_monthly_weights(prices, self.blend_ma_days)
            w_slow, _ = self._ladder_monthly_weights(prices, self.ma_days)
            start = max(w_fast.index.min(), w_slow.index.min())
            monthly_w = 0.5 * w_fast.loc[start:] + 0.5 * w_slow.loc[start:]
            # Dominant rung per month-end, for the __main__ stats
            # (a blend holds two rungs at once, so occupancy is
            # reported on the dominant rung, not a single holding).
            self._last_rung = monthly_w.idxmax(axis=1)
            B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
            first = monthly_w.abs().sum(axis=1)
            first = first[first > 1e-12]
            if not first.empty:
                B = B.loc[first.index.min() :]  # no zero-filling through warmup
            Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
            return AlgoResult(X=Xg, B=B)
        # Trend test per rung: Close > rising SMA(ma_days).
        sma = prices.rolling(self.ma_days).mean()
        rising = sma > sma.shift(1)
        in_trend = (prices > sma) & rising

        # Fast-exit test (asymmetric mode only): Close > rising
        # SMA(exit_ma_days) for the currently HELD rung.
        exit_trend = None
        if self.exit_ma_days is not None:
            sma_e = prices.rolling(self.exit_ma_days).mean()
            exit_trend = (prices > sma_e) & (sma_e > sma_e.shift(1))

        sel_dates = _month_ends(idx)
        # First selection needs a full MA window.
        sel_dates = [t for t in sel_dates if idx.get_loc(t) >= self.ma_days]

        monthly_w = pd.DataFrame(0.0, index=sel_dates, columns=self.hierarchy)
        rung = pd.Series(index=sel_dates, dtype=object)
        held = None
        for t in sel_dates:
            # Walk the hierarchy top-down; hold the first in-trend rung.
            # BIL is the terminal rung: held when nothing trends.
            pick = self.hierarchy[-1]
            for r in self.hierarchy[:-1]:
                ok = bool(in_trend.at[t, r])
                if self.exit_ma_days is not None and held is not None and r == held:
                    # Held rung: exit test is the fast MA, not the
                    # slow entry test (slow to enter, fast to exit).
                    ok = bool(exit_trend.at[t, r])
                if ok:
                    pick = r
                    break
            monthly_w.at[t, pick] = 1.0
            rung.at[t] = pick
            held = pick
        self._last_rung = rung

        # B holds the weights DECIDED at close t (Convention A, #102):
        # the runner and AlgoResult apply B.shift(1) for next-close
        # execution. Returning pre-shifted weights would double-lag.
        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = monthly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        return AlgoResult(X=Xg, B=B)


if __name__ == "__main__":
    for _mode in MODE_REGISTRY:
        _algo = Vermeulen.from_registry(_mode)
        _res = _algo.run()
        _eq = _res.equity

        def _stats(eq: pd.Series):
            n = len(eq)
            yrs = n / 252.0
            cagr = float(eq.iloc[-1] ** (1.0 / yrs) - 1.0)
            r = eq.pct_change().dropna()
            sharpe = float(r.mean() / r.std() * np.sqrt(252.0)) if r.std() > 0 else 0.0
            maxdd = float((eq / eq.cummax() - 1.0).min())
            return cagr, sharpe, maxdd, eq.index.min().date(), eq.index.max().date()

        _c, _s, _d, _a, _b = _stats(_eq)
        print(f"{_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b}) $1->${_eq.iloc[-1]:.2f}")
        _win = _eq.loc["2008-01-01":"2026-08-31"]
        _wc, _ws, _wd, _wa, _wb = _stats(_win / _win.iloc[0])
        _cum = float(_win.iloc[-1] / _win.iloc[0] - 1.0)
        print(f"  published window 2008->Aug 2026: cum={_cum:+.2%} CAGR={_wc:.2%} Sharpe={_ws:.2f} MaxDD={_wd:.2%}")
        _rung = _algo._last_rung
        _occ = (_rung.value_counts(normalize=True) * 100).round(1).to_dict()
        _chg = int((_rung != _rung.shift(1)).sum())
        _nyrs = (_rung.index.max() - _rung.index.min()).days / 365.25
        print(f"  rung occupancy %: {_occ}; rung changes: {_chg} ({_chg / _nyrs:.1f}/yr)")
        _yr = _eq.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))
