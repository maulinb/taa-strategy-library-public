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
      sector-rotation model: +611.76% cumulative since 2008, 11.09%
      annualised, MaxDD -21.11%, 25-35 trades/yr (BAN Model Factsheet,
      Aug 2026; 2008 -> Aug 2026; excludes dividends, fees, slippage,
      taxes).
    * https://thetechnicaltraders.com/investment-solutions/?am_id=btmedia
      — Consistent Growth Strategy (CGS): Asset Revesting Signals on
      S&P 500, Nasdaq 100, US Treasuries, Dollar Index and inverse
      ETFs; up to 3 open positions; 5-12 trades/yr; up to 100%
      defensive cash in extremes.
    * https://thetechnicaltraders.com/asset-revesting/ and
      https://thetechnicaltraders.com/different/ — Adaptive Compounding
      Strategy (ACS), the flagship multi-asset Asset Revesting model:
      +945.44% cumulative, MaxDD -5.96% (2008 -> Aug 2026, same
      factsheet table as BAN; annualised NOT published — our derived
      figure from the published cumulative is ~13.4%/yr, labelled
      derived, not published).
    * https://thetechnicaltraders.com/technical-analysis-beats-fundamentals-any-day-of-the-week/
      — podcast summary: trend = price above a RISING 20-day moving
      average (5-day MA for the shorter term); volume gauges
      sentiment but is not a trigger.
    * https://thetechnicaltraders.com/follow-the-price-and-not-the-predictions/
      — four Weinstein stages (base, bullish, topping, bearish); the
      direction of the 150-day SMA decides whether a market is
      trending higher or lower; 5- and 20-day SMAs for timing.
    * 2022 Sprott Money interview (dailydart.com, Sep 2022) —
      the asset hierarchy, verbatim: stocks, then bonds, then the US
      Dollar ETF (UUP), then the inverse dollar ETF (UDN), and
      finally T-Bills "to earn a little interest while waiting".
    * Maulin's own research, pasted 2026-11-20 (Sprott Money "Ask
      The Expert" interview, Oct 2020 — verified to exist at
      sprottmoney.com/blog/Ask-The-Expert-Chris-Vermeulen-October-2020;
      Oct 2025 article/interview; 2023 full interview transcript —
      Inside Out Trading ep. 020): the short-term 5/20 trend system —
      5-day SMA above the 20-day SMA for bullish trades, 20-day SMA
      sloping upward, price ideally above both MAs; bearish when the
      5-day is below the 20-day — be out of the market or consider
      inverse ETFs; enter on pullbacks toward the 5- or 20-day SMA;
      exit when the trend weakens or price loses the short-term
      trend; follow established trends, never predict tops/bottoms.
      The 5/20 rule itself is independently confirmed in the Just
      Word podcast summary above ("reliance on 20-day and five-day
      moving averages... a rising 20-day moving average with the
      price above it"). The pullback band and the exact exit wording
      in the interviews are qualitative — our 1% band and exit
      definition are interpretations (D10/D12), not published
      parameters.
    * Maulin also mentioned a separate short-term oversold bounce
      strategy, but pasted NO rules for it — NOT implemented here;
      pending his details (see PAPER-UNIQUE ITEMS).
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
      underperformance vs SPY). Also documented: CGS is the original
      name for ACS (same $2,999/yr, same 5-12 signals/yr); one
      concrete published number is the 15% profit target (COVID TLT
      trade +19% in 9 days, exited above the 15% target); TTI (The
      Technical Investor, macro bull/bear model, max 1 position,
      0-2 adjustments/yr) published +499.48% cum / 8.58% ann /
      MaxDD -20.00% (Sept 2022 factsheet, monthly close-to-close,
      hypothetical).
  - Status: LABELED RECONSTRUCTION of the ACS/CGS multi-asset
    hierarchy, of the short-term 5/20 trend system, and of a
    best-effort ACS (hierarchy + 15% target + trailing stop). The
    hierarchy order, the two moving-average trend tests, the 5/20
    rules, and the 15% target are Vermeulen's own public statements
    (cited above). Everything else in his system — the proprietary
    stage-analysis / momentum / volume / sentiment scoring, the exact
    entry triggers, the trailing-stop distances, the up-to-3
    position sizing, and the SPY-vs-QQQ equity choice — is paywalled
    (ACS/BAN/TEP memberships, $2,999/yr) and NOT public. Where this
    file fills a gap it does so with an explicitly labelled
    ASSUMPTION (D10, D12, D15-D17), picked on principle and NEVER
    tuned to force-match the vendor's numbers (per Maulin's
    clarification 2026-11-21); the sensitivity variants show the
    range the assumptions produce.
  - What we implemented (ACS hierarchy rotation, monthly):
    1. At each month-end close, walk the hierarchy top-down and hold
       the FIRST rung whose price is above its RISING moving average:
       Close[t] > SMA[t] and SMA[t] > SMA[t-1].
    2. Hierarchy (primary modes): SPY (stocks) -> TLT (bonds) ->
       UUP (US dollar) -> UDN (inverse dollar) -> BIL (T-bills).
       BIL is the terminal rung: if no rung is in trend, hold BIL.
    3. 100% in the selected rung; next-close execution (repo
       convention); no look-ahead (signal at month-end close t
       applies from t+1).
    4. Modes: acs_spy_20d (primary — 20-day MA test, SPY equity
       rung), acs_qqq_20d (sensitivity — QQQ equity rung; the source
       says ACS covers both S&P 500 and Nasdaq 100 but never states
       how the two are chosen, so each mode fixes one), acs_spy_150d
       (sensitivity — 150-day MA test, the long-term stage test).
  - What we implemented (5/20 trend system, daily — NEW 2026-11-21):
    1. DAILY signals (D9): each day, compute the 5- and 20-day SMAs
       of the equity leg (SPY or QQQ).
    2. Bullish when ALL hold: SMA5 > SMA20, SMA20 rising
       (SMA20[t] > SMA20[t-1]), and Close > SMA20. ("Price ideally
       above both MAs" is soft in the source; we require above the
       20-day strictly and let the pullback band carry the 5-day —
       see D10.)
    3. Pullback entry (D10, OUR interpretation): when flat and
       bullish, enter ONLY when the close has pulled back to within
       1% above the 5-day SMA (Close <= 1.01 * SMA5) while still
       above the 20-day — i.e. price has retreated to the fast MA
       (or below it, toward the slow MA) without breaking the trend.
       When bullish but extended (Close > 1.01 * SMA5) we wait in
       the bearish leg. The 1% band is our parameter, NOT published.
    4. Exit when the trend weakens (D12, OUR interpretation): the
       bullish condition fails — SMA5 <= SMA20, or SMA20 stops
       rising, or Close < SMA20 (price loses the short-term trend).
    5. Bearish leg (D14): while not long, hold BIL (cash variants)
       or the -1x inverse ETF (SH for SPY, PSQ for QQQ; inverse
       variants) for the WHOLE non-bullish period — the source says
       "out or inverse" only for the 5 < 20 case, but the modes test
       each reading end-to-end rather than splitting the flat state.
    6. Modes: trend5_20_spy_cash, trend5_20_spy_inv,
       trend5_20_qqq_cash, trend5_20_qqq_inv. 100% in one leg;
       next-close execution (repo convention); no look-ahead.
  - What we implemented (ACS best-effort, daily — NEW 2026-11-21):
    1. DAILY hierarchy walk (D19): each day, the first in-trend rung
       (same trend test as the monthly modes) is the candidate.
    2. Exit a held rung when ANY fires: trend test fails, the rung
       gains 15% from entry (PUBLISHED target, D15), or the close
       falls to the trailing stop — 10% below the high since entry
       (ASSUMPTION D17; 5% sensitivity variant).
    3. On a target/stop exit, rotate to the next in-trend rung
       (D15) — the exited rung is excluded until its trend test
       fails (D16). On a trend-failure exit, re-walk from the top
       with no exclusion.
    4. Modes: acs_be_spy_20d_t10 (primary), acs_be_spy_20d_t05
       (stop sensitivity), acs_be_spy_150d_t10 (150-day stage-gate
       variant, D18). 100% in one rung; next-close execution;
       no look-ahead.
  - Published numbers (2008 -> Aug 2026, model, ex-dividends/fees):
    ACS +945.44% cumulative / MaxDD -5.96% (annualised ~13.4%/yr
    derived, not published); BAN +611.76% / 11.09% / -21.11%
    (different model — sector rotation, NOT our target); SPY
    +426.00% / -56.47%; 60/40 +167.88% / -38.52%.
  - Our deviations (all labeled):
    (a) D1 FREQUENCY: the source trades on DAILY signals (ACS 5-12
        signals/yr). We select at MONTH-END (library convention).
        Monthly selection caps trades at 12/yr, inside the source's
        5-12/yr band, but a daily signal can exit mid-month where
        we cannot — our drawdowns will be deeper than ACS's.
    (b) D2 SINGLE RUNG: ACS holds up to 3 positions with published
        allocation percentages (paywalled). We hold 100% in one rung.
        No sizing rule is invented; the single-rung choice is the
        literal hierarchy walk.
    (c) D3 NO STOPS / TARGETS (monthly modes): ACS manages every
        position with profit-taking targets and protective/trailing
        stops (paywalled). The monthly modes hold the rung until the
        month-end trend test fails. This was EXPECTED to be the
        largest source of the MaxDD gap vs the published -5.96% —
        but the best-effort run (2026-11-21) DISPROVED that: adding
        the published 15% target and a 10% trailing stop barely
        moved MaxDD (-28.81% vs -27.09%) because the daily trend
        test exits first (419 of 423 exits are trend exits; only 3
        are target exits, 0 are stop exits). The gap is NOT the
        stops/targets — it is the missing scoring/confirmation (D4)
        and/or the hypothetical nature of the vendor's numbers.
    (d) D4 NO STAGE/MOMENTUM SCORING: the proprietary ranking model
        (stage analysis, momentum, relative strength, volume flows,
        sentiment, money flows, volatility) is not public. Our only
        trend test is the published MA rule. A rung can pass our MA
        test while failing Vermeulen's stage test, and vice versa.
    (e) D5 EQUITY RUNG: SPY vs QQQ selection is unstated; each mode
        fixes one rung rather than inventing a relative-strength
        rule between them.
    (f) D6 WINDOW: full hierarchy available from BIL inception
        (2007-05-30); our backtest starts at the first month-end
        after warmup (2007-06-29 for the 20d modes, 2008-01-31 for
        the 150d mode). The published window is 2008 -> Aug 2026; our
        comparison window is 2008-01-01 -> 2026-08-31 (for the 150d
        mode effectively 2008-01-31 -> 2026-08-31 — one month of Jan
        2008, when SPY fell ~6%, is outside its window).
    (g) D7 COSTS: gross, 0 bps (source excludes fees/slippage too,
        but also excludes dividends — ours INCLUDES dividends via
        adjusted closes, a small tailwind of ~1.5-2pp/yr on equity
        legs; see WHERE TO FIND RESULTS).
    (h) D8 PANEL QUIRK (found by the smoke run, 2026-11-21):
        data/taa_prices.csv carries weekend/holiday rows where every
        ticker is NaN. A rolling mean over the raw panel is NaN
        everywhere (every 20-row window spans a weekend), which made
        the first smoke run sit in BIL for the whole backtest. The
        loader drops all-NaN rows and forward-fills; any future
        loader change must preserve that step.
    (i) D9 FREQUENCY (5/20): DAILY signals, a deliberate departure
        from the library's monthly month-end convention. The 5/20
        system is inherently daily — its SMAs and crossovers change
        every day, and a monthly approximation would test a different
        system (a monthly 5/20 crossover barely trades). The ACS
        modes above stay monthly; the 5/20 modes are daily.
    (j) D10 PULLBACK BAND: the 1% band (enter only when Close <=
        1.01 * SMA5) is OUR parameter. The source says only "buy
        pullbacks toward the 5-day or 20-day SMA" — no band, no
        distance, no "within" is published. A different band changes
        entries materially; the band is a sensitivity, not a rule.
        NOTE (per Maulin's clarification 2026-11-21): invented
        parameters are NOT tuned to force-match the vendor's numbers
        — the 1% band was picked on principle (a tight pullback to
        the fast MA) and is reported as-is.
    (k) D11 INVERSE-ETF DRIFT: SH/PSQ are -1x DAILY-reset ETFs.
        Held across multi-month bearish stretches they compound
        approximately (not exactly) like a short position; the drift
        is inside the adjusted closes, so it is measured, not
        assumed — but it is NOT the same as a clean short, and
        multi-year inverse holds understate the true short return
        in trending markets. The smoke run shows the bigger problem
        is not drift but the leg itself (see WHERE TO FIND RESULTS).
    (l) D12 EXIT DEFINITION: "exit when trend weakens or price
        loses the short-term trend" is qualitative. We operationalise
        it as the bullish condition failing (SMA5 <= SMA20, SMA20
        not rising, or Close < SMA20). In particular a single flat
        SMA20 day exits the position — the strictest reading of
        "20-day SMA must be sloping upward". A looser exit (only on
        the 5 < 20 cross) would trade less and hold through shallow
        pullbacks; it is NOT implemented.
    (m) D13 WINDOW (5/20): cash modes start 2007-06-27 (BIL
        inception 2007-05-30 binds — no zero-yield placeholder, per
        the standing cash-leg principle). Inverse modes start
        2006-07-20 (SH/PSQ inception 2006-06-21 binds; no BIL in
        those modes). The SPY cash mode's equity history reaches
        back to 1993, but the cash leg does not exist before BIL.
        All four modes are compared on the published window
        2008-01-01 -> 2026-08-31.
    (n) D14 BEARISH-LEG SCOPE: the inverse/cash leg is held for the
        entire non-bullish period, including the neutral zone where
        SMA5 > SMA20 but the 20-day has stopped rising. The source
        prescribes "out or inverse" only for 5 < 20; our modes
        apply the leg to the whole flat state for testability. The
        smoke run shows this reading FAILS for the inverse leg
        (see WHERE TO FIND RESULTS) — the "consider inverse ETFs"
        line cannot mean a standing inverse leg.
    (o) D15 TARGET MECHANIC: the 15% profit target itself is
        PUBLISHED (COVID TLT trade; Jul 2025 QQQ close). What is
        OUR mechanic is what happens after a target is hit: exit
        the rung and rotate to the next in-trend rung (D16), rather
        than holding cash, re-entering the same rung, or splitting
        the position. The source never states the post-target move.
    (p) D16 TARGET/STOP EXCLUSION: a rung exited on target or stop
        is excluded from re-selection until its trend test fails —
        OUR rule, to prevent immediate re-entry into the rung just
        exited. Not published. Without it the best-effort mode would
        re-enter the same rung the day after a target exit.
    (q) D17 TRAILING STOP: no stop distance is published ("tight
        stops", "trailing stop" only). We ASSUME 10% below the high
        since entry (primary) with a 5% sensitivity variant. The
        10% was picked on principle (a standard trend-system
        trailing distance), NOT tuned to the vendor's numbers — and
        the sensitivity run shows the distance barely matters
        (see WHERE TO FIND RESULTS: 4.36% vs 4.00% CAGR, identical
        MaxDD), because trend exits fire first.
    (r) D18 STAGE GATE (150d best-effort variant): the 150-day test
        is applied to EVERY rung, following the existing
        acs_spy_150d mode. The source's 150-day statement is about
        markets generally, not per-rung; applying it to UUP/UDN
        (whose trends are short-lived) is our choice.
    (s) D19 FREQUENCY (best-effort): DAILY selection + management,
        vs the monthly ACS modes. The source trades daily (5-12
        signals/yr), but our daily best-effort produces 21.8
        entries/yr (20d) — far above the source's band — because
        the strict daily rising-MA test exits constantly. The
        monthly hierarchy modes stay inside 5-12/yr; the daily
        best-effort does not, and that churn is part of why it
        underperforms the monthly version.
  - Validation: see WHERE TO FIND RESULTS after the smoke run.

ALGORITHM INTUITION:
  "Own only assets rising in value; step aside from weakness; wait
  with purpose." A fixed ladder of uncorrelated assets is walked
  top-down every month: equities first, then bonds, then the dollar,
  then the inverse dollar, then T-bills. The first rung in a
  confirmed uptrend (price above a rising moving average) gets all
  the capital; everything below it is ignored until the rung above
  breaks down. The bet is that asset-class trends persist for
  months, that the ladder order (risk assets -> duration -> dollar
  -> inverse dollar -> cash) matches the order in which capital
  seeks safety in a selloff, and that refusing to hold a falling
  asset is worth more than any timing precision. It is a
  capital-preservation-first rotation, not a return-maximisation
  one: the upside is catching the equity leg, the edge is refusing
  the drawdown.

  The 5/20 system is the same idea at trading speed: ride a
  short-term trend, but only buy it on a pullback to the moving
  average — never chase an extended price. The bet is that a trend
  confirmed by a rising 20-day average, entered at the fast average
  after a dip, gives a better entry than buying the breakout, and
  that stepping aside (or inverting) when the 5-day falls below the
  20-day avoids the worst of the declines. The cash variants are a
  pure risk switch; the inverse variants add the bet that a broken
  short-term trend pays to short — a bet the smoke run shows loses
  badly as a standing leg (see WHERE TO FIND RESULTS).

  The best-effort ACS adds the published 15% profit target and a
  trailing stop to the daily hierarchy walk: bank a rung once it
  has run 15%, and never give back more than 10% from its high.
  The bet is that the target/stop layer is what turns the monthly
  ladder's -27% drawdown into the published -6%. The smoke run
  says the bet is WRONG — the target almost never fires, because
  the daily trend test exits first. The missing piece is not the
  exit machinery; it is the entry scoring that keeps the vendor in
  the right rung through noise.

WHEN IT WORKS:
  Long, clean asset-class trends with orderly rotation — 2009-2019
  equities, 2020-2021 post-crash recovery, 2023-2025 equity trend:
  the ladder sits in SPY/QQQ for months and compounds. Works when
  one rung trends for quarters (few rung changes per year, inside
  the source's 5-12 signals/yr) and when breakdowns are gradual
  enough for a month-end exit to catch most of the move.
  The 5/20 cash modes work as drawdown reducers in the same
  regimes: they sit out the declines (MaxDD -15% to -16% vs SPY
  -55%) and re-enter on pullbacks — at the cost of being out of
  the market about half the time, so they lag badly in straight
  bull runs.

WHEN IT DOESN'T:
  Fast crashes inside a month (Oct 2008, Mar 2020, 2022 bond
  selloff): a month-end signal cannot exit mid-month, so the book
  rides the rung down to the next selection date — the D1/D3 gaps
  bite hardest here, and our MaxDD will exceed the published
  -5.96% by a wide margin. Whipsaw regimes (2011, 2015-16, 2022):
  the 20-day test flips monthly, paying turnover and selling
  dips. Rate-hike regimes where BOTH stocks and bonds fall
  together (2022): the ladder falls through to UUP/UDN/BIL, which
  protects capital but gives up the bond hedge the ladder assumes.
  UDN is a weak rung in practice: the dollar rarely trends hard
  enough, for long enough, for an inverse-dollar leg to pay.
  The 5/20 system does NOT work as a return strategy: 11 entries
  a year at ~12-day average holds, out of the market ~50% of days,
  so it misses half of every bull run (SPY cash mode 5.16% CAGR vs
  SPY buy-and-hold 10.38%). Its long underwater periods (the 2011
  peak took until Nov 2017 to recover) come from re-entering late
  after every dip. The inverse variants do not work at all: holding
  SH/PSQ for every non-bullish day across a secular bull market
  grinds the equity down 73-82% with no recovery — the "consider
  inverse ETFs" line cannot mean a standing inverse leg.
  The best-effort ACS does NOT work better than the plain monthly
  ladder: the daily trend test exits constantly (21.8 entries/yr),
  the 15% target fires 3 times in 19 years, the trailing stop never
  fires, and the extra churn costs ~3.4pp of CAGR. The lesson is
  that the public MA rule, applied daily and literally, is too
  twitchy to reproduce a 5-12 signals/yr system — the vendor's
  confirmation scoring is doing the work, not the MA test.

PAPER-UNIQUE ITEMS:
  - The five-rung hierarchy itself (SPY/QQQ -> TLT -> UUP -> UDN ->
    BIL), quoted from Vermeulen's 2022 interview — the only
    strategy in the library with a dollar / inverse-dollar ladder
    below bonds.
  - Trend test is price above a RISING moving average (both
    conditions), not price above a flat MA — the rising condition
    is the part Vermeulen states explicitly.
  - Two MA horizons from his own statements: 20-day (primary
    timing) and 150-day (long-term stage direction).
  - The 5/20 short-term system (Sprott Oct 2020; Oct 2025; 2023
    transcript, via Maulin): 5-day above 20-day + 20-day rising +
    price above both = bullish; buy pullbacks to the 5/20 SMA; out
    or inverse when 5 < 20. The 1% pullback band and the exit
    definition are OUR interpretations (D10/D12).
  - The 15% profit target — the one concrete published exit number
    (COVID TLT trade; Jul 2025 QQQ close). The trailing-stop
    distance (10% primary / 5% sensitivity) is OUR assumption (D17).
  - Oversold-bounce strategy: MENTIONED by Maulin as a separate
    short-term system, but NO rules were pasted — NOT implemented;
    pending his details. Do not invent it.
  - No stops, no profit targets, no momentum ranking in the monthly
    modes — deliberately, because all three are paywalled (D3/D4).
    The monthly file is a hierarchy-only reconstruction, not a full
    ACS clone.
  - BIL is a real position earning the T-bill yield (adjusted
    closes), not a zero-yield cash placeholder — per the standing
    cash-leg principle.

DRAWDOWN ANATOMY:
  - Episode: Sep 2021 -> Apr 2023, -27.09% (acs_spy_20d, primary).
    [observed by us, 2026-11-21 smoke run] Grinding bear + whipsaw,
    not a crash: peak 2021-09-02, trough 2023-04-26. Mechanism: the
    20-day test flipped rungs almost every month through 2022
    (UUP -> BIL -> SPY -> UUP -> UDN -> UUP -> SPY -> UUP -> UUP ->
    SPY -> SPY -> UDN — 12 rung changes in 2022 alone) while stocks
    AND bonds fell together, so every exit was into another falling
    rung or into cash just as the prior rung bounced. Calendar 2022
    -17.5%. Lesson: the ladder has no "stay put" rule and the short
    MA whipsaws in a choppy bear — this is the D1/D3 gap in action
    (daily signals + stops would have cut the churn; the published
    ACS MaxDD is -5.96%).
  - Episode: Dec 2008 -> Jul 2009, -22.43% (acs_spy_150d).
    [observed by us] Slow-MA lag both ways: the 150-day test
    re-entered SPY on the Dec 2008 bear-market rally (peak
    2008-12-30) and rode the Jan-Mar 2009 leg down to the trough
    2009-07-10. Lesson: the 150-day test's CAGR edge comes from
    staying in SPY 74% of the time; its drawdown comes from the
    same slowness at turning points.
  - Episode: Sep 2008, -9.4% in one month (acs_spy_20d).
    [observed by us] Lehman month fell entirely inside one
    selection interval: equity 1.102 -> 0.998 in September while
    holding SPY, because the month-end signal could not exit until
    Sep 30. Full-year 2008 still finished +18.8% (rotation into
    UUP/TLT in Oct-Dec) — the ladder works across a crisis, but
    the intra-month lag is unhedged. This is the D1 frequency gap
    in its purest form.
  - Counter-episode: Mar 2020 (acs_spy_20d). [observed by us] The
    ladder working as designed: TLT Feb-Mar 2020 dodged the crash,
    back to SPY in April; calendar 2020 +36.6% (QQQ mode +57.9%).
  - Episode: Feb 2011 -> Dec 2011, -16.43% (trend5_20_spy_cash).
    [observed by us, 2026-11-21 smoke run] Whipsaw + late re-entry,
    not a crash: peak 2011-02-18, trough 2011-12-28, and the equity
    did not recover its Feb 2011 peak until 2017-11-28 — nearly 7
    years underwater on a -16% drawdown. Mechanism: the 5/20 exit
    fired on every 2011 dip and the pullback entry re-entered late,
    so the mode missed the rebounds it was built to catch; at
    5.16% CAGR the climb back takes years. Lesson: a low-CAGR
    timing system turns even a modest drawdown into a very long
    underwater period.
  - Episode: Mar 2009 -> Aug 2018, -72.77% (trend5_20_spy_inv).
    [observed by us] Secular grind, not an event: peak 2009-03-09,
    trough 2018-08-16, NEVER recovered (QQQ inverse mode -82.01%,
    peak 2008-11-20, trough 2018-10-04, never recovered).
    Mechanism: the inverse leg was held ~47-50% of days across a
    secular bull market — every non-bullish stretch paid the
    inverse ETF's bleed (2009 -16.2% for SPY_inv, -40.3% for
    QQQ_inv; 2011 -25.5% / -24.1%; 2013 -14.9% / -23.9%). The
    2008 crash year itself was the inverse leg's best (+30.2% /
    +54.4%), which is why the reading looks tempting — but one good
    crash year cannot pay for a decade of bull-market bleed. Lesson:
    "consider inverse ETFs" cannot mean a standing inverse leg
    (D14 is falsified as a reading); at most it means tactical,
    short-duration inverse trades, whose rules are unpublished.
  - Episode: Jan 2015 -> Oct 2016, -28.81% (acs_be_spy_20d_t10).
    [observed by us] Grinding bear + churn: peak 2015-01-30, trough
    2016-10-03, recovered 2019-05-28. Mechanism: the daily 20-day
    test exited rungs constantly through the 2015-16 chop (21.8
    entries/yr) while the 15% target fired only 3 times in 19
    years — the book churned between rungs, paying the whipsaw
    without ever holding a rung long enough to reach its target.
    Lesson: the target/stop layer cannot rescue a trend test that
    is too twitchy to hold anything; the D3 expectation is
    disproved by this episode (see D3).
  - Episode: Apr 2010 -> Dec 2012, -32.97% (acs_be_spy_150d_t10).
    [observed by us] Slow-MA lag + dollar-rung churn: peak
    2010-04-23, trough 2012-12-28, recovered 2015-03-10. The 150d
    best-effort mode spent 32% of days in UUP and 20% in UDN (vs
    7.5%/1.8% in the monthly 150d mode) — daily management rotated
    into the dollar rungs and sat there while equities compounded
    elsewhere. Lesson: applying the 150-day test daily to every
    rung (D18) produces a different, worse system than the monthly
    150d mode; the stage gate helps only when it is slow.
  - Observed vs inferred: all episodes above are observed in our
    smoke run; the source's published ACS MaxDD is -5.96%
    (2008 -> Aug 2026).

WHERE TO FIND RESULTS:
  - Sandbox file: research/sandbox/sandbox_strategy_vermeulen.py
    (this file).
  - Data: repo panel data/taa_prices.csv (Yahoo adjusted closes),
    tickers SPY/QQQ/TLT/UUP/UDN/BIL; truncated to 2026-11-19
    (the 2026-11-20 rows are partial intraday bars, not a settled
    close). Full hierarchy from 2007-05-30 (BIL inception).
  - Source numbers: ACS +945.44% cumulative / MaxDD -5.96%
    (2008 -> Aug 2026, ex-dividends/fees/slippage/taxes; annualised
    ~13.4%/yr derived from the published cumulative, not published);
    BAN +611.76% / 11.09% / -21.11% (different model); SPY
    +426.00% / -56.47%; 60/40 +167.88% / -38.52%.
  - Literature: docs/literature/web/thetechnicaltraders-ban/ and
    docs/literature/web/thetechnicaltraders-acs/ (source.md + page
    copies; full-page PDFs outstanding — no PDF tool in this
    environment).
  - Our smoke-run numbers (2026-11-21, adjusted closes incl.
    dividends, gross 0 bps, next-close, monthly month-end,
    truncated to the 2026-11-19 settled close):
      acs_spy_20d (primary): 7.76% CAGR / 0.60 Sharpe / -27.09%
        MaxDD (2007-06-29 -> 2026-11-19); published window
        2008 -> Aug 2026: +335.09% cum / 8.21% / -27.09%.
        Rung occupancy: SPY 56.0%, TLT 19.7%, UUP 14.1%, UDN 5.1%,
        BIL 5.1%; 147 rung changes, 7.6/yr (source 5-12/yr).
        Yearly: 2008 +18.8%, 2012 +27.8%, 2017 +22.1%, 2020 +36.6%,
        2015 -13.5%, 2018 -10.6%, 2022 -17.5%, 2026 -9.0% (to Nov 19).
      acs_qqq_20d: 11.46% / 0.77 / -35.55% (2007-06-29 ->
        2026-11-19); published window: +784.55% cum / 12.41% /
        -35.55%. Occupancy: QQQ 51.7%, TLT 20.9%, UUP 14.5%,
        UDN 6.8%, BIL 6.0%; 156 changes, 8.0/yr. Yearly: 2008
        +37.8%, 2020 +57.9%, 2022 -28.2%.
      acs_spy_150d: 12.50% / 0.89 / -22.43% (2008-01-31 ->
        2026-11-19); published window: +875.30% cum / 13.06% /
        -22.43% (window effectively from 2008-01-31, D6).
        Occupancy: SPY 74.4%, TLT 14.1%, UUP 7.5%, BIL 2.2%,
        UDN 1.8%; 40 changes, 2.1/yr (below the source's 5-12/yr —
        the 150-day test is much slower). Yearly: 2011 +30.8%,
        2013 +32.3%, 2021 +28.7%, 2022 -11.2%.
    VERDICT: PARTIAL. What matches: turnover 7.6-8.0/yr sits inside
    the source's 5-12 signals/yr band (20d modes) — evidence the
    rule shape (monthly hierarchy walk, short MA test) is in the
    right family; the 150d mode's published-window CAGR (13.06%)
    is within 0.4pp of ACS's derived ~13.4%/yr and its cumulative
    (+875% vs +945%) is the closest of the three. What does not:
    MaxDD -22% to -36% vs the published -5.96% — no mode matches
    all three published figures at once, and the gap is the missing
    proprietary machinery (D3 stops/targets, D4 stage/momentum
    scoring), exactly as flagged before the run. The 20d primary
    also trails badly on CAGR (8.21% vs ~13.4% derived) because
    the short test whipsaws (2022: 12 rung changes, -17.5%).
    This is a legitimate hierarchy-only reconstruction, NOT an ACS
    clone. Do NOT promote as an exact replication; the honest
    label is a Vermeulen-style hierarchy rotation. The 150d mode
    is the most interesting of the three (best risk-adjusted
    figures, closest to the published cumulative) but its 2.1
    changes/yr shows it is a different, slower animal than ACS.
  - Our smoke-run numbers, 5/20 trend system (2026-11-21, adjusted
    closes incl. dividends, gross 0 bps, next-close, DAILY signals,
    truncated to the 2026-11-19 settled close; NO published
    backtest numbers exist for this system — judge on its own
    figures and vs buy-and-hold):
      trend5_20_spy_cash: 5.16% CAGR / 0.61 Sharpe / -16.43% MaxDD
        (2007-06-27 -> 2026-11-19); published window 2008 -> Aug
        2026: +160.53% cum / 5.27% / -16.43%. Long 51.8% of days;
        215 entries (11.1/yr); 165 pullback-wait days. Yearly:
        2008 -1.7%, 2011 -10.8%, 2019 +23.7%, 2020 +16.7%,
        2022 -2.5%, 2023 +25.0%.
      trend5_20_qqq_cash: 7.79% / 0.73 / -15.44% (2007-06-27 ->
        2026-11-19); published window: +297.84% cum / 7.69% /
        -15.44%. Long 49.6% of days; 209 entries (10.8/yr); 220
        pullback-wait days. Yearly: 2008 +4.6%, 2019 +28.1%,
        2020 +30.3%, 2022 +2.4%, 2023 +37.2%.
      trend5_20_spy_inv: -2.97% / -0.06 / -72.77% (2006-07-20 ->
        2026-11-19); published window: -50.82% cum / -3.74% /
        -72.77%. Long 53.1% of days; 227 entries (11.2/yr).
        Yearly: 2008 +30.2%, 2009 -16.2%, 2011 -25.5%, 2022 +11.1%.
      trend5_20_qqq_inv: -3.74% / -0.06 / -82.01% (2006-07-20 ->
        2026-11-19); published window: -59.13% cum / -4.69% /
        -82.01%. Long 50.1% of days; 221 entries (10.9/yr).
        Yearly: 2008 +54.4%, 2009 -40.3%, 2022 +41.5%.
      Buy-and-hold reference (same window, 2007-06-29 -> 2026-11-19):
      SPY 10.38% / 0.60 / -55.19%; QQQ 15.32% / 0.75 / -53.40%.
    VERDICT (5/20): CASH modes PARTIAL — the drawdown reduction is
    real (MaxDD -15% to -16% vs -53% to -55% buy-and-hold) but the
    return cost is large (5.16%/7.79% vs 10.38%/15.32%), because
    the system is out of the market ~50% of days and re-enters
    late; the 2011 peak took until Nov 2017 to recover. INVERSE
    modes NEGATIVE — a standing inverse leg destroys capital
    (negative CAGR, -73% to -82% MaxDD, never recovered); the
    "consider inverse ETFs" line cannot mean a standing leg. Do NOT
    promote the inverse variants in any form; the cash variants are
    a legitimate risk-reduction system, not a return system.
  - Our smoke-run numbers, ACS best-effort (2026-11-21, same data
    and conventions; DAILY hierarchy walk + 15% target + trailing
    stop; target is published, stop distance is ASSUMPTION D17):
      acs_be_spy_20d_t10 (primary): 4.36% CAGR / 0.42 Sharpe /
        -28.81% MaxDD (2007-06-27 -> 2026-11-19); published window
        2008 -> Aug 2026: +139.31% cum / 4.80% / -28.81%.
        Occupancy: SPY 38.9%, TLT 23.3%, UUP 20.5%, UDN 14.5%,
        BIL 2.8%; 423 entries (21.8/yr — far above the source's
        5-12/yr); exits target=3, stop=0, trend=419. Yearly:
        2010 +11.8%, 2011 +12.2%, 2015 -14.3%, 2018 +13.7%,
        2020 +11.5%.
      acs_be_spy_20d_t05 (stop sensitivity): 4.00% / 0.39 / -28.81%
        (same window); published window: +123.73% cum / 4.42% /
        -28.81%. Entries 423 (21.8/yr); exits target=2, stop=1,
        trend=419. The 5% stop changes almost nothing — the stop
        distance is NOT the binding constraint.
      acs_be_spy_150d_t10 (stage-gate variant): 3.67% / 0.39 /
        -32.97% MaxDD (2008-01-02 -> 2026-11-19); published window:
        +87.37% cum / 3.43% / -32.97%. Occupancy: UUP 32.0%,
        SPY 26.2%, UDN 20.5%, TLT 16.1%, BIL 5.2%; 90 entries
        (4.8/yr); exits target=9, stop=2, trend=78.
    VERDICT (best-effort): NEGATIVE vs the plain monthly ladder —
    the added machinery makes things WORSE (4.36% vs 7.76% CAGR,
    -28.81% vs -27.09% MaxDD for the 20d pair; 3.67% vs 12.50%,
    -32.97% vs -22.43% for the 150d pair). The measured answer to
    "how close can the public rules get": the best effort reaches
    +139% cumulative / -28.81% MaxDD vs the published +945% /
    -5.96% — the gap is barely dented. The 15% target + trailing
    stop do NOT close the MaxDD gap, because the daily trend test
    exits first (419 of 423 exits); the stop distance does not
    matter (t05 ≈ t10). The remaining gap is the missing
    scoring/confirmation (D4) — the "12 data points" that keep the
    vendor in the right rung through noise — and/or the
    hypothetical/simulated nature of the vendor's numbers (the
    factsheet carries a hindsight disclaimer and no trade list).
    Per Maulin's clarification, NO invented parameter was tuned to
    force-match the vendor's figures; the assumptions were picked
    on principle and the sensitivity variants show their range.
  - Companion file: research/sandbox/sandbox_strategy_vermeulen_ban.py
    (BAN-style sector rotation, 2 modes — see its own docstring).
  - Paper map row: added only if/when promoted to
    strategy_vermeulen.py.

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
REPO_ROOT = os.path.dirname(os.path.dirname(HERE))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from algo import Algo  # noqa: E402,F401  (imported for style parity)
from result import AlgoResult  # noqa: E402,F401

# Per-algorithm parameters — the single place to update rules.
# Hierarchy (Sprott 2022 interview, verbatim order): stocks -> bonds ->
# US dollar (UUP) -> inverse dollar (UDN) -> T-bills (BIL).
HIERARCHY_SPY = ["SPY", "TLT", "UUP", "UDN", "BIL"]
HIERARCHY_QQQ = ["QQQ", "TLT", "UUP", "UDN", "BIL"]
COST = 0.0  # source excludes fees/slippage too (D7); gross.
LAST_CLOSE = "2026-11-19"  # Nov 20 rows are partial intraday bars.


def _load_panel(tickers) -> pd.DataFrame:
    """Adjusted closes from the repo panel, truncated to the last
    settled close. BIL adjusted close grows with the T-bill yield,
    so the cash leg earns yield (no zero-yield placeholder).
    NOTE: the panel index carries weekend/holiday rows where every
    ticker is NaN — those rows are dropped and the rest forward-
    filled, otherwise any rolling mean is NaN everywhere (a 20-row
    window always spans a weekend)."""
    px = pd.read_csv(
        os.path.join(REPO_ROOT, "data", "taa_prices.csv"),
        index_col=0,
        parse_dates=True,
    ).sort_index()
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


# ============================================================
# VERMEULEN MODE REGISTRY
# ============================================================
VERMEULEN_MODE_REGISTRY = {
    "acs_spy_20d": {
        "label": "Vermeulen ACS hierarchy, SPY equity rung, 20-day MA trend test, monthly (primary)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 20,
        "citation": (
            "Asset Revesting hierarchy (stocks -> bonds -> UUP -> UDN -> "
            "T-bills) with Vermeulen's stated trend test: price above a "
            "RISING 20-day moving average. Published ACS: +945.44% cum / "
            "MaxDD -5.96% (2008-Aug 2026)."
        ),
    },
    "acs_qqq_20d": {
        "label": "Vermeulen ACS hierarchy, QQQ equity rung, 20-day MA trend test, monthly (sensitivity)",
        "hierarchy": HIERARCHY_QQQ,
        "ma_days": 20,
        "citation": (
            "Same hierarchy with QQQ as the equity rung — the source says "
            "ACS covers both S&P 500 and Nasdaq 100 but never states how "
            "the two are chosen (D5)."
        ),
    },
    "acs_spy_150d": {
        "label": "Vermeulen ACS hierarchy, SPY equity rung, 150-day MA trend test, monthly (sensitivity)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 150,
        "citation": (
            "Same hierarchy with the 150-day SMA trend test — Vermeulen: "
            "the direction of the 150-day moving average decides whether "
            "a market is trending higher or lower (long-term stage test)."
        ),
    },
}

MODE_REGISTRY = VERMEULEN_MODE_REGISTRY


@dataclass
class VermeulenResults:
    B: pd.DataFrame  # daily weights (applied t -> t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    rung: pd.Series  # selected rung at each month-end selection date


class Vermeulen(Algo):
    """Chris Vermeulen's Asset Revesting hierarchy (labeled reconstruction)."""

    def __init__(self, hierarchy=None, ma_days=20, mode="acs_spy_20d", **kwargs):
        super().__init__(min_history_days=ma_days + 5, **kwargs)
        self.hierarchy = list(hierarchy or HIERARCHY_SPY)
        self.ma_days = ma_days
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "Vermeulen":
        key = mode if mode in VERMEULEN_MODE_REGISTRY else mode.lower()
        if key not in VERMEULEN_MODE_REGISTRY:
            raise ValueError(f"Unknown Vermeulen mode: {mode}")
        cfg = VERMEULEN_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return Vermeulen(hierarchy=cfg["hierarchy"], ma_days=cfg["ma_days"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> VermeulenResults:
        prices = _load_panel(self.hierarchy).replace(0, np.nan)
        # Start only once the whole hierarchy exists (BIL, the last to
        # launch, starts 2007-05-30) — no zero-filling through warmup.
        prices = prices.dropna()
        idx = prices.index
        # Trend test per rung: Close > rising SMA(ma_days).
        sma = prices.rolling(self.ma_days).mean()
        rising = sma > sma.shift(1)
        in_trend = (prices > sma) & rising

        sel_dates = _month_ends(idx)
        # First selection needs a full MA window.
        sel_dates = [t for t in sel_dates if idx.get_loc(t) >= self.ma_days]

        monthly_w = pd.DataFrame(0.0, index=sel_dates, columns=self.hierarchy)
        rung = pd.Series(index=sel_dates, dtype=object)
        for t in sel_dates:
            # Walk the hierarchy top-down; hold the first in-trend rung.
            # BIL is the terminal rung: held when nothing trends.
            pick = "BIL"
            for r in self.hierarchy[:-1]:
                if bool(in_trend.at[t, r]):
                    pick = r
                    break
            monthly_w.at[t, pick] = 1.0
            rung.at[t] = pick

        B = monthly_w.reindex(idx, method="ffill").fillna(0.0)
        first = monthly_w.abs().sum(axis=1)
        first = first[first > 1e-12]
        if not first.empty:
            B = B.loc[first.index.min() :]  # no zero-filling through warmup

        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[B.index]
        # Next-close execution: weights decided at t apply from t+1.
        Be = B.shift(1).fillna(0.0)
        port = (Be * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        return VermeulenResults(B=Be, X=Xg, equity=equity, rung=rung)


# ============================================================
# 5/20 TREND SYSTEM (daily) — Maulin's pasted rules, 2026-11-21
# ============================================================
# D10: the 1% pullback band is OUR parameter, not published.
PULLBACK_BAND = 0.01

VERMEULEN_520_MODE_REGISTRY = {
    "trend5_20_spy_cash": {
        "label": "Vermeulen 5/20 trend system, SPY, BIL when not bullish (daily, pullback entry)",
        "equity": "SPY",
        "bearish": "BIL",
        "citation": (
            "Sprott Money Oct 2020 / Oct 2025 / 2023 transcript (via "
            "Maulin): 5-day SMA above 20-day SMA, 20-day rising, price "
            "ideally above both; out or inverse when 5 < 20; buy "
            "pullbacks toward the 5/20 SMA."
        ),
    },
    "trend5_20_spy_inv": {
        "label": "Vermeulen 5/20 trend system, SPY, SH when not bullish (daily, pullback entry)",
        "equity": "SPY",
        "bearish": "SH",
        "citation": "Same 5/20 rules; bearish leg is the -1x inverse ETF (D11, D14).",
    },
    "trend5_20_qqq_cash": {
        "label": "Vermeulen 5/20 trend system, QQQ, BIL when not bullish (daily, pullback entry)",
        "equity": "QQQ",
        "bearish": "BIL",
        "citation": "Same 5/20 rules on the Nasdaq-100 leg.",
    },
    "trend5_20_qqq_inv": {
        "label": "Vermeulen 5/20 trend system, QQQ, PSQ when not bullish (daily, pullback entry)",
        "equity": "QQQ",
        "bearish": "PSQ",
        "citation": "Same 5/20 rules; bearish leg is the -1x inverse ETF (D11, D14).",
    },
}


@dataclass
class Vermeulen520Results:
    B: pd.DataFrame  # daily weights decided at t (executed t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    long_pct: float  # share of executed days long the equity leg
    entries: int  # number of long entries
    wait_days: int  # flat days that were bullish but extended (waiting for a pullback)
    trades_per_year: float


class VermeulenTrend520(Algo):
    """Vermeulen's short-term 5/20 trend system (labeled reconstruction).

    Daily signals. Bullish = SMA5 > SMA20, SMA20 rising, Close > SMA20.
    Enter only on a pullback (Close within 1% above SMA5, still above
    SMA20). Exit when the bullish condition fails. Bearish leg is BIL
    (cash variants) or the -1x inverse ETF (inverse variants).
    """

    def __init__(self, equity="SPY", bearish="BIL", mode="trend5_20_spy_cash", pullback_band=PULLBACK_BAND, **kwargs):
        super().__init__(min_history_days=25, **kwargs)
        self.equity = equity
        self.bearish = bearish
        self.mode = mode
        self.pullback_band = pullback_band

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VermeulenTrend520":
        key = mode if mode in VERMEULEN_520_MODE_REGISTRY else mode.lower()
        if key not in VERMEULEN_520_MODE_REGISTRY:
            raise ValueError(f"Unknown Vermeulen 5/20 mode: {mode}")
        cfg = VERMEULEN_520_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return VermeulenTrend520(equity=cfg["equity"], bearish=cfg["bearish"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None) -> Vermeulen520Results:
        tickers = [self.equity, self.bearish]
        prices = _load_panel(tickers).replace(0, np.nan).dropna()
        eq = prices[self.equity]
        sma5 = eq.rolling(5).mean()
        sma20 = eq.rolling(20).mean()
        rising20 = sma20 > sma20.shift(1)
        bullish = ((sma5 > sma20) & rising20 & (eq > sma20)).fillna(False)
        entry_zone = (bullish & (eq <= sma5 * (1.0 + self.pullback_band))).fillna(False)
        exit_sig = ~bullish
        # First day with a computable signal (SMA20 + its prior).
        idx = prices.index[20:]
        bullish_s = bullish.loc[idx]
        entry_s = entry_zone.loc[idx]
        exit_s = exit_sig.loc[idx]

        n = len(idx)
        decided_long = np.zeros(n, dtype=bool)
        state = False
        entries = 0
        wait_days = 0
        for i in range(n):
            if not state:
                if bool(entry_s.iloc[i]):
                    state = True
                    entries += 1
                elif bool(bullish_s.iloc[i]):
                    wait_days += 1
            elif bool(exit_s.iloc[i]):
                state = False
            decided_long[i] = state

        B = pd.DataFrame(0.0, index=idx, columns=tickers)
        B.loc[decided_long, self.equity] = 1.0
        B.loc[~decided_long, self.bearish] = 1.0
        Be = B.shift(1).fillna(0.0)
        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[Be.index]
        port = (Be * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        years = (idx.max() - idx.min()).days / 365.25
        return Vermeulen520Results(
            B=Be,
            X=Xg,
            equity=equity,
            long_pct=float((Be[self.equity] > 0).mean()),
            entries=entries,
            wait_days=wait_days,
            trades_per_year=entries / years if years > 0 else 0.0,
        )


# ============================================================
# ACS BEST-EFFORT (daily) — hierarchy + 15% target + trailing stop
# ============================================================
# 15% profit target: PUBLISHED (COVID TLT trade +19% in 9 days exited
# above the 15% target; Jul 2025 QQQ closed for a 15% gain). The
# rotation mechanic after a target exit is OUR rule (D15/D16).
TARGET_GAIN = 0.15
# D17: trailing-stop distance is NOT published ("tight stops" only).
# 10% is the primary ASSUMPTION; 5% is the sensitivity variant.
TRAIL_STOP_PRIMARY = 0.10
TRAIL_STOP_ALT = 0.05

VERMEULEN_BE_MODE_REGISTRY = {
    "acs_be_spy_20d_t10": {
        "label": "Vermeulen ACS best-effort, SPY rung, 20-day test, 15% target, 10% trailing stop (daily)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 20,
        "trail": TRAIL_STOP_PRIMARY,
        "citation": ("Hierarchy + MA test (Vermeulen) + 15% target (published) + 10% trailing stop (ASSUMPTION D17)."),
    },
    "acs_be_spy_20d_t05": {
        "label": "Vermeulen ACS best-effort, SPY rung, 20-day test, 15% target, 5% trailing stop (daily)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 20,
        "trail": TRAIL_STOP_ALT,
        "citation": "Same, with 5% trailing stop — sensitivity variant for D17.",
    },
    "acs_be_spy_150d_t10": {
        "label": "Vermeulen ACS best-effort, SPY rung, 150-day test, 15% target, 10% trailing stop (daily)",
        "hierarchy": HIERARCHY_SPY,
        "ma_days": 150,
        "trail": TRAIL_STOP_PRIMARY,
        "citation": "Same, with the 150-day stage test for every rung (D18).",
    },
}


@dataclass
class VermeulenBestEffortResults:
    B: pd.DataFrame  # daily weights decided at t (executed t+1 via shift in runner)
    X: pd.DataFrame  # gross returns
    equity: pd.Series
    rung: pd.Series  # executed rung each day
    entries: int
    n_target_exits: int
    n_stop_exits: int
    n_trend_exits: int
    trades_per_year: float


class VermeulenBestEffort(Algo):
    """ACS best-effort: hierarchy rotation with daily management.

    Each day, hold the first in-trend rung of the hierarchy. A rung is
    exited when its trend test fails, when it gains 15% from entry
    (published target), or when it falls to the trailing stop (10% or
    5% below the high since entry — ASSUMPTION D17). A rung exited on
    target/stop is excluded from re-selection until its trend test
    fails (ASSUMPTION D16); on exit the book rotates to the next
    in-trend rung, else BIL. Decided weights at close t execute from
    t+1 (repo convention); entry prices are the decision closes.
    """

    def __init__(self, hierarchy=None, ma_days=20, trail=TRAIL_STOP_PRIMARY, mode="acs_be_spy_20d_t10", **kwargs):
        super().__init__(min_history_days=ma_days + 5, **kwargs)
        self.hierarchy = list(hierarchy or HIERARCHY_SPY)
        self.ma_days = ma_days
        self.trail = trail
        self.mode = mode

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "VermeulenBestEffort":
        key = mode if mode in VERMEULEN_BE_MODE_REGISTRY else mode.lower()
        if key not in VERMEULEN_BE_MODE_REGISTRY:
            raise ValueError(f"Unknown Vermeulen best-effort mode: {mode}")
        cfg = VERMEULEN_BE_MODE_REGISTRY[key]
        kwargs.pop("mode", None)
        return VermeulenBestEffort(
            hierarchy=cfg["hierarchy"], ma_days=cfg["ma_days"], trail=cfg["trail"], mode=key, **kwargs
        )

    def run(self, price_df: pd.DataFrame = None) -> VermeulenBestEffortResults:
        prices = _load_panel(self.hierarchy).replace(0, np.nan).dropna()
        idx = prices.index
        sma = prices.rolling(self.ma_days).mean()
        rising = sma > sma.shift(1)
        in_trend = ((prices > sma) & rising).fillna(False)
        # First day with a computable trend test for every rung.
        idx = idx[self.ma_days :]
        in_trend = in_trend.loc[idx]
        prices = prices.loc[idx]
        n = len(idx)

        decided = ["BIL"] * n
        holding = None  # decided rung as of close i (None = BIL)
        entry = np.nan
        high = np.nan
        excluded = set()
        entries = 0
        n_target = 0
        n_stop = 0
        n_trend = 0
        for i, t in enumerate(idx):
            # A rung whose trend has failed leaves the exclusion set.
            for r in list(excluded):
                if not bool(in_trend.at[t, r]):
                    excluded.discard(r)
            if holding is not None:
                r = holding
                close = float(prices.at[t, r])
                high = max(high, close)
                target_hit = close >= entry * (1.0 + TARGET_GAIN)
                stop_hit = close <= high * (1.0 - self.trail)
                trend_ok = bool(in_trend.at[t, r])
                if not trend_ok:
                    holding = None
                    n_trend += 1
                elif target_hit:
                    excluded.add(r)
                    holding = None
                    n_target += 1
                elif stop_hit:
                    excluded.add(r)
                    holding = None
                    n_stop += 1
            if holding is None:
                pick = "BIL"
                for r in self.hierarchy[:-1]:
                    if bool(in_trend.at[t, r]) and r not in excluded:
                        pick = r
                        break
                if pick != "BIL":
                    holding = pick
                    entry = float(prices.at[t, pick])
                    high = entry
                    entries += 1
            decided[i] = holding if holding is not None else "BIL"

        B = pd.DataFrame(0.0, index=idx, columns=self.hierarchy)
        for j, d in enumerate(decided):
            B.iat[j, self.hierarchy.index(d)] = 1.0
        Be = B.shift(1).fillna(0.0)
        Xg = prices.pct_change(fill_method=None).add(1.0).fillna(1.0).loc[Be.index]
        port = (Be * (Xg - 1.0)).sum(axis=1)
        equity = (1.0 + port.fillna(0.0)).cumprod()
        years = (idx.max() - idx.min()).days / 365.25
        rung = pd.Series([decided[j - 1] if j > 0 else "BIL" for j in range(n)], index=idx)
        return VermeulenBestEffortResults(
            B=Be,
            X=Xg,
            equity=equity,
            rung=rung,
            entries=entries,
            n_target_exits=n_target,
            n_stop_exits=n_stop,
            n_trend_exits=n_trend,
            trades_per_year=entries / years if years > 0 else 0.0,
        )


MODE_REGISTRY = {
    **VERMEULEN_MODE_REGISTRY,
    **VERMEULEN_520_MODE_REGISTRY,
    **VERMEULEN_BE_MODE_REGISTRY,
}

__all__ = [
    "Vermeulen",
    "VermeulenTrend520",
    "VermeulenBestEffort",
    "VERMEULEN_MODE_REGISTRY",
    "VERMEULEN_520_MODE_REGISTRY",
    "VERMEULEN_BE_MODE_REGISTRY",
    "VermeulenResults",
    "Vermeulen520Results",
    "VermeulenBestEffortResults",
    "MODE_REGISTRY",
]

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

    print(
        "Source (ACS, 2008->Aug 2026, model, ex-div/fees): +945.44% cum / "
        "MaxDD -5.96% (annualised ~13.4%/yr DERIVED, not published); "
        "BAN +611.76% / 11.09% / -21.11% (different model)"
    )
    print("Ours: adjusted closes incl. dividends, gross (0 bps), next-close, monthly month-end")
    for _smoke_mode in VERMEULEN_MODE_REGISTRY:
        _smoke_algo = Vermeulen.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d, _a, _b = _stats(_res.equity)
        # Published-window comparison: 2008-01-01 -> 2026-08-31.
        _win = _res.equity.loc["2008-01-01":"2026-08-31"]
        _wc, _ws, _wd, _wa, _wb = _stats(_win / _win.iloc[0])
        _cum = float(_win.iloc[-1] / _win.iloc[0] - 1.0)
        _yr = _res.equity.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        _rung = _res.rung
        _occ = (_rung.value_counts(normalize=True) * 100).round(1).to_dict()
        _chg = int((_rung != _rung.shift(1)).sum())
        _nyrs = (_rung.index.max() - _rung.index.min()).days / 365.25
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        print(f"  published window 2008->Aug 2026: cum={_cum:+.2%} CAGR={_wc:.2%} Sharpe={_ws:.2f} MaxDD={_wd:.2%}")
        print(f"  rung occupancy %: {_occ}; rung changes: {_chg} ({_chg / _nyrs:.1f}/yr, source 5-12/yr)")
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))

    print(
        "Source (5/20 system): NO published backtest numbers of its own — "
        "judge on its own figures vs the ACS modes above and buy-and-hold."
    )
    for _smoke_mode in VERMEULEN_520_MODE_REGISTRY:
        _smoke_algo = VermeulenTrend520.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d, _a, _b = _stats(_res.equity)
        _win = _res.equity.loc["2008-01-01":"2026-08-31"]
        _wc, _ws, _wd, _wa, _wb = _stats(_win / _win.iloc[0])
        _cum = float(_win.iloc[-1] / _win.iloc[0] - 1.0)
        _yr = _res.equity.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        print(f"  published window 2008->Aug 2026: cum={_cum:+.2%} CAGR={_wc:.2%} Sharpe={_ws:.2f} MaxDD={_wd:.2%}")
        print(
            f"  long {_res.long_pct:.1%} of days; entries: {_res.entries} "
            f"({_res.trades_per_year:.1f}/yr); pullback-wait days: {_res.wait_days}"
        )
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))

    print(
        "Source (ACS best-effort target): +945.44% cum / MaxDD -5.96% "
        "(2008->Aug 2026). 15% target is published; trailing-stop "
        "distance is ASSUMPTION (D17)."
    )
    for _smoke_mode in VERMEULEN_BE_MODE_REGISTRY:
        _smoke_algo = VermeulenBestEffort.from_registry(_smoke_mode)
        _res = _smoke_algo.run()
        _c, _s, _d, _a, _b = _stats(_res.equity)
        _win = _res.equity.loc["2008-01-01":"2026-08-31"]
        _wc, _ws, _wd, _wa, _wb = _stats(_win / _win.iloc[0])
        _cum = float(_win.iloc[-1] / _win.iloc[0] - 1.0)
        _yr = _res.equity.resample("YE").last().pct_change()
        _yr.index = _yr.index.year
        _occ = (_res.rung.value_counts(normalize=True) * 100).round(1).to_dict()
        print(f"{_smoke_mode}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
        print(f"  published window 2008->Aug 2026: cum={_cum:+.2%} CAGR={_wc:.2%} Sharpe={_ws:.2f} MaxDD={_wd:.2%}")
        print(
            f"  rung occupancy %: {_occ}; entries: {_res.entries} "
            f"({_res.trades_per_year:.1f}/yr); exits target={_res.n_target_exits} "
            f"stop={_res.n_stop_exits} trend={_res.n_trend_exits}"
        )
        print("  yearly: " + " ".join(f"{int(y)}:{v:+.1%}" for y, v in _yr.items() if not np.isnan(v)))

    # Buy-and-hold reference over the 5/20 + best-effort window.
    _px = _load_panel(["SPY", "QQQ"]).loc["2007-06-29":LAST_CLOSE]
    for _t in ("SPY", "QQQ"):
        _eq = _px[_t] / _px[_t].iloc[0]
        _c, _s, _d, _a, _b = _stats(_eq)
        print(f"BUY-HOLD {_t}: CAGR={_c:.2%} Sharpe={_s:.2f} MaxDD={_d:.2%} ({_a} -> {_b})")
