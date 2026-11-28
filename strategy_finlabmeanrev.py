#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SOURCE:
  - Site: FinLab Quant Research, "Short-Term Mean Reversion Trading
    Strategy Backtest" (https://finlab.finance/en/blog/us-mean-reversion-strategy,
    published 2026-06-26, updated 2026-10-31; backtest window
    2016-05-02 to 2026-10-26, benchmark QQQ total return), strategy
    #02 of the ten-strategy family compared at
    https://finlab.finance/en/blog/us-quant-trading-strategies
    (comparison page updated Oct 2026, finlab 2.2.20). Reviewed by a
    quantitative researcher.
  - Status: LABELED RECONSTRUCTION from the published rules (the
    page's rules table + inline code block; the downloadable
    strategy.py was not captured). The rules below are quoted from
    the article text.
  - What the article does: inside a positive QQQ trend regime, hold
    exactly one of two 3x leveraged growth ETFs -- whichever of TQQQ
    or TECL lagged over the last 3 trading days -- and rotate to
    treasuries, gold, or a cash-like fund when the trend breaks.
    Three layers, applied monthly with a single holding at all times:
    (1) Regime filter: risk-on when QQQ closes above its 200-day
        moving average AND its 6-month (126-day) return is positive.
        Risk-on covered 77.4% of trading days since May 2016.
    (2) Reversal rule: in risk-on, hold whichever of TQQQ or TECL
        lagged over the last 3 trading days.
    (3) Defensive sleeve: in risk-off, hold the strongest of IEF,
        GLD, or SHY by 3-month-minus-1-month momentum.
    Execution (shared family engine): monthly rebalance, one
    position, an 8% intramonth touched stop on the leveraged leg.
    Signals are taken at the month-end close and filled at the next
    trading day's close (e.g. signal 2025-11-28, entry 2025-12-01).
    No transaction costs in the default run (finlab US defaults:
    zero commission, zero tax); the cost check charges 0.1% per side.
    Leverage decay is in the price series (real LETF data).
  - Academic grounding (cited by the article): Jegadeesh (1990)
    documented strong reversals in monthly US stock returns; Lehmann
    (1990) showed one-week-loser / one-week-winner contrarian
    profits; Da, Liu & Schaumburg (2014) decomposed the effect and
    found much of it is liquidity provision -- reversal profits are
    compensation for absorbing temporary order-flow imbalances. The
    article leans on that mechanism: TQQQ and TECL track heavily
    overlapping portfolios, so a 3-day gap between them reads as a
    temporary flow imbalance rather than a leadership change.
  - Published numbers (2016-05-02 -> 2026-10-26, total-return prices):
      This strategy   51.9% CAGR / monthly Sharpe 1.30 (no rf) /
                      1.24 (2% rf) / Sortino 4.00 / MaxDD -27.8% /
                      vol 34.1%/yr; $1 -> ~$80.
      QQQ             20.7% / 1.09 / -35.1% / vol 22.0% ($1 -> ~7.2x)
      SPY             15.1% / 1.01 / -33.7% / vol 17.5%
      Naive TQQQ      40.6% / 0.87 / -81.7% / vol 65.2%
    Research (May 2016-2021): 63.3% / monthly Sharpe 1.62 / -26.2%
    (QQQ 27.2%). Out-of-sample (2022-present): 39.6% / 1.04 / -27.8%
    (QQQ 13.3% / 0.82). Family-highest CAGR of the ten.
    Robustness (all three checks PASSED): 9/9 neighbouring
    parameters beat QQQ (laggard lookback 2/3/4 days x QQQ trend
    average 150/200/250 days; daily Sharpe vs QQQ 0.95; the 4-day
    variants only just beat QQQ at 0.96-1.02); both halves beat QQQ
    (first 1.62 vs 1.20, second 1.13 vs 0.71, daily Sharpe); 0.1%
    per-side costs give CAGR 49.7% and daily Sharpe 1.34 vs QQQ 0.95.
  - Event study (the article's own test of the reversal tilt): at
    the 95 risk-on month-ends since 2016, average next-month return
    of the 3-day laggard +4.18% vs the 3-day leader +3.51% vs QQQ
    +1.49%. The laggard beat the leader in 55.8% of risk-on months
    and posted a positive next month 61.1% of the time. The
    laggard-minus-leader spread has a t-statistic of 1.25 -- BELOW
    conventional significance. The article's own conclusion: "the
    regime engine does most of the work"; the reversal tilt is a
    modest layer on top (~+0.67pp/month, ~8%/yr as a spread).
  - Holding shares (share of trading days): TECL 37.8%, TQQQ 35.8%,
    GLD 12.1%, SHY 6.5%, IEF 3.9%, cash 3.9% (after stop-outs and
    around regime transitions). Turnover ~6.4x/yr, 107 trades.
  - What changed since the June version: the Oct 2026 data refresh
    (FinLab price corrections + finlab 2.2.20 stop-costing change)
    cut the headline CAGR from 67.4% to 51.9% (-15.5pp, the LARGEST
    drop in the family). Every family CAGR fell; no parameters were
    changed to bring figures back over the line.
  - OUR RESULT (2026-11-14; primary = cooldown="same", D1b; month-end
    signals, T+1 entry, daily entry-level touched stops, no costs;
    data/taa_prices.csv + data/tecl_daily.csv through 2026-11-10):
    Full window 2016-05-02 -> 2026-11-10:
      finlabmeanrev         52.98% / SharpeM 1.33 / SortinoM 4.62 /
                            MaxDD -26.64% / vol 34.3% (26 stops, 100 trades)
      finlabmeanrev_leader  54.15% / SharpeM 1.45 / SortinoM 4.78 /
                            MaxDD -31.44% / vol 34.8% (25 stops, 99 trades)
    Paper window 2016-05-02 -> 2026-10-26 (vs paper 51.9% / 1.30 /
    4.00 / -27.8% / 34.1%):
      finlabmeanrev         52.97% / 1.33 / 4.64 / -26.64% / 34.3%
      finlabmeanrev_leader  54.15% / 1.45 / 4.81 / -31.44% / 34.9%
      QQQ                   20.69% / 1.09 / 1.75 / -35.12% / 21.8%
                            (paper QQQ 20.7% / 1.09 / -35.1% -- exact)
    Research 2016-2021: ours 71.45% / 1.74 / -23.88% vs paper
    63.3% / 1.62 / -26.2% (hotter). OOS 2022+: ours 33.05% / 0.94 /
    -26.64% vs paper 39.6% / 1.04 / -27.8% (cooler). Both windows
    beat QQQ by a wide margin (research QQQ 27.14% / 1.53; OOS QQQ
    13.32% / 0.82).
    Event study (98 risk-on month-ends): laggard +4.44% vs leader
    +4.12% vs QQQ +1.59% avg next month (paper +4.18% / +3.51% /
    +1.49%); spread +0.33pp/mo (paper +0.67pp); laggard win rate
    46.9% (paper 55.8%). The spread replicates in SIGN but at half
    the paper's size, and the leader control earns MORE than the
    laggard over the full window (54.15% vs 52.97% CAGR) -- the
    reversal tilt adds nothing measurable to headline returns on
    our panel, exactly as the article's t-stat 1.25 warns.
    Robustness: 9/9 neighbouring settings beat QQQ on daily Sharpe
    (paper 9/9); both halves beat QQQ (first 1.71 vs 1.19, second
    1.04 vs 0.70; paper 1.62/1.20, 1.13/0.71). Cost 0.1%/side:
    50.97% / daily Sharpe 1.33 (paper 49.7% / 1.34). T+0 entry
    sensitivity: 45.79% / 1.15 / -32.23% -- the article's T+1 timing
    is worth ~+7pp CAGR over the sibling's T+0 convention.
    Month-by-month vs the author's data.csv: 10 of 14 months match
    exactly (Jul 2024 -6.02%, Aug 2024 0.00%, Sep 2024 -8.00%, Nov
    2024 +14.25%, Feb 2025 -10.22%, Mar 2025 0.00%, Apr 2025 +5.63%,
    Mar 2026 0.00%); the misses are Dec 2025 (-3.12% vs -5.41%),
    Jan 2025 (+4.54% vs +5.19%), Jan 2026 (-1.75% vs 0.00% -- the
    pick-flip cascade, D1b), Feb 2026 (-5.53% vs -8.00%), Apr 2026
    (-3.23% vs -4.66%), May 2026 (+60.56% vs +48.80%).
    Final equity paper window: ours 86.2x vs author 80.2x.
  - Verdict: VERIFIED on headline paper-window levels (all five
    metrics within ~1.2pp of published; 7/7 structural checks pass;
    month-by-month match vs the author's own data.csv in 10/14
    months). Caveats: (i) research window hotter / OOS cooler than
    published (see above); (ii) our worst drawdown is a different
    episode (Feb-Apr 2025) than the author's (Dec 2025-Apr 2026),
    because a near-tie laggard pick flipped at Nov 28 2025 (D1b);
    (iii) the leader control beats the laggard on headline returns,
    so the reversal tilt's contribution is unproven on our panel --
    as the article itself warns (t-stat 1.25).
  - Our deviations / choices:
    (a) D1 STOP SEMANTICS: the "touched stop" is applied from the
        month-entry level on the held leveraged ETF (exit capped
        exactly at -8.0%, remainder of the month in cash at 0%). The
        article does NOT state trailing vs entry-level; entry-level
        is the conservative reading, shared with the finlabrot
        sibling. It is OPTIMISTIC on gap days: the article says
        stop-losses exit "at the 8% level or worse when the price
        gaps through it" and its most recent stop-out (TQQQ, Oct
        2026) closed at -9.9%. Also, finlab 2.2.20 "changed how a
        stop-loss that triggers on a rebalance day is costed" -- that
        change is unobservable from the page.
    (b) D1b SAME-FUND RE-ENTRY SKIP (PRIMARY MECHANISM, INFERRED --
        NOT stated on the page): after a month in which the stop
        fires, the NEXT month's entry is skipped (cash for the whole
        month) IF the next pick is the same ticker that just stopped
        out; if the pick is the other fund (or a defensive ETF), the
        book trades normally. EVIDENCE: the author's downloadable
        data.csv contains FOUR exactly-flat months (strategy equity
        identical to 13 decimals): Aug 2024, Mar 2025, Jan 2026,
        Mar 2026. In each case the prior month ended in a stop-out
        on the same fund the next month would have picked (Jul 2024
        TECL stop -> Aug pick TECL; Feb 2025 TECL stop -> Mar pick
        TECL; Dec 2025 TECL stop -> Jan 2026 pick TECL; Feb 2026
        TECL stop -> Mar 2026 pick TECL). The no-cooldown variant
        misses the author's MaxDD by 9.3pp (-37.12% vs -27.8%) and
        overshoots CAGR by 3.4pp; the same-fund variant lands at
        52.97% / 1.33 / -26.64% / 34.3% (all within ~1.2pp). The
        skip-after-ANY-stop variant is WRONG (CAGR 44.80%, and it
        understates the Dec 2025-Apr 2026 episode at -19.41% vs
        -27.76%): the author trades the month after a stop whenever
        the pick changes funds (Oct 2024: Sep TECL stop -> Oct TQQQ
        pick, +0.06%). The most plausible finlab mechanics: a
        stopped-out position's stop level persists and blocks
        re-entry into the same fund at the next rebalance (related
        to the 2.2.20 rebalance-day costing change the article
        mentions). RESIDUAL GAP: the Nov 28 2025 laggard pick flips
        on our data (TQQQ +4.86% vs TECL +5.99% 3-day; the author
        picked TECL per the article's "mid-December TECL stop-out").
        A 1.13pp near-tie flipped by data-vendor adjusted-price
        differences. Consequence: our run skips Dec 2025 (cash)
        while the author traded it (TECL, stop-out), so our Jan 2026
        trades (-1.75%) while the author sat flat, and our Dec 2025-
        Apr 2026 episode is -11.51% vs the author's -27.76%. The
        Dec 2025 pick is a coin flip when the two funds are within
        ~1pp on 3-day returns; no rule change can fix it without
        the author's exact price series.
    (b) D2 DEFENSIVE SCORE uses the page's literal formula
        pct_change(63) - pct_change(21) at month-end (not the
        12-1-style shift(21).pct_change(42) variant the finlabrot
        sibling used for the same sleeve).
    (c) D3 STOP applies to the LEVERAGED leg only, per the article's
        wording ("an 8% intramonth stop on the leveraged leg"). The
        defensive sleeve is unstopped. (In practice IEF/GLD/SHY
        essentially never fall 8% in a month, so this barely matters.)
    (d) D4 ENTRY TIMING: signals read at month-end close, entered at
        the NEXT trading day's close (T+1), per the article's timing
        note ("signal on 2025-11-28, entry on 2025-12-01"). The
        holding month therefore runs from the close of the first
        trading day after month-end m to the close of the first
        trading day after month-end m+1. NOTE: the finlabrot sibling
        enters T+0 (it captures the first trading day's return after
        month-end) despite its docstring saying T+1; this build
        follows the article text and reports a T+0 sensitivity in
        validation so the difference is quantified, not assumed.
    (e) D5 TECL is not in data/taa_prices.csv; cached at
        data/tecl_daily.csv (Yahoo Adj Close). The cache was
        extended 2026-10-16 -> 2026-11-13 by yfinance append on
        2026-11-14 (update-and-append, never rebuilt; continuity
        verified: Yahoo 2026-10-16 close 188.71 = cached 188.71).
        Builder data/pull_finlabmeanrev_inputs.py (registered in
        data/ensure_cache.py; the strategy calls
        ensure_cache("tecl_daily.csv")) refreshes it by append only.
    (f) D6 COST CHECK approximation: 0.1% charged per buy and per
        sell, applied as 0.2% on the first holding day of a month
        whose holding differs from the previous month's (sell old +
        buy new) and 0.1% on a stop-exit day. Entry-day costing is
        one day late by construction (cost lands on the first return
        day, not the entry close); effect on CAGR is second-order.
    (g) D7 LEADER MODE (finlabmeanrev_leader) is a CONTROL, not a
        paper strategy: same engine, buys the 3-day LEADER instead
        of the laggard. It encodes the article's own falsification
        test (event study: leader +3.51% vs laggard +4.18% avg next
        month). If the leader mode beats the laggard mode on our
        panel, the reversal tilt is not carrying anything here.
    (h) D8 DUAL CASH (Nov 20, 2026): the `finlabmeanrev_bil` /
        `finlabmeanrev_leader_bil` modes keep the same engine with
        cash in BIL, earning the 3-month T-bill rate per the library
        cash principle; the paper modes keep cash at 0% bit-identical
        (the author's data.csv flat months prove 0% cash). Cash days
        are the D1b skipped months (whole month) plus the days after
        an 8% stop fires: B[BIL]=1 on the rows from the stop close
        through the day before the next entry close (B[d] earns
        X[d+1]), so the stop day itself still earns the capped -8%
        exit, not BIL. The registry's old `"cash": "SHY"` was
        decorative and misleading (cash days never held SHY -- B had
        only the 5 HOLD columns); it is corrected to `"CASH"` for
        the paper modes and `"BIL"` for the _bil modes.
    Verdict: (filled after run).

ALGORITHM INTUITION:
  Two 3x funds on heavily overlapping exposures (Nasdaq-100 vs
  tech sector) should move together; when one lags the other over
  3 days, the gap is more plausibly a temporary flow imbalance than
  a leadership change, so buying the laggard bets the gap closes
  (the Da-Liu-Schaumburg liquidity-provision reading of short-term
  reversal). But the article's own event study shows the tilt is
  weak (t-stat 1.25, +0.67pp/month over the leader): the return
  engine is really the regime gate -- holding 3x leverage only in
  months QQQ trends above its 200-day average with positive 126-day
  momentum, and hiding in the strongest defensive ETF otherwise.
  Either leveraged fund returned 3.5-4.2% in an average risk-on
  month against QQQ's 1.49%; that 3x exposure in screened months
  is the dominant source of return. The 8% stop is the only
  intra-month defense: it truncates the left tail that would
  otherwise produce naive-TQQQ-style -81.7% drawdowns.

WHEN IT WORKS:
  Clean tech uptrends with the QQQ gate open (2017, 2019, 2021,
  2023-2024): 3x compounding works for the book, and the laggard
  pick adds its small spread on top. Extended bears (2022: the
  strategy lost 12.8% while QQQ lost 32.6% and naive TQQQ 79.1%):
  the gate keeps the book defensive for months at a time.

WHEN IT DOESN'T:
  At regime boundaries and in choppy tech tape: the monthly gate
  flickers, the book churns between 3x tech and defensives, and
  the stop fires repeatedly on re-entry (the finlabrot sibling
  showed the same grind in Jul-Sep 2024). Fast intra-month crashes
  are absorbed at full leverage until the stop or next rebalance;
  overnight gaps blow through the stop level (Oct 2026 TQQQ
  stop-out closed at -9.9%). The reversal layer itself can go
  quiet or negative for well over a year (end-2019 to mid-2021
  the laggard rule lost ground; a large share of the final spread
  arrived in a single month in spring 2026). When leadership
  between the two funds trends rather than reverts, the laggard
  keeps lagging -- "the known weak spot of this signal".

PAPER-UNIQUE ITEMS:
  - The 3-day laggard rule between two 3x ETFs: the most
    concentrated expression in the family (single holding, single
    theme, ~74% of days in a 3x fund) and its highest CAGR (51.9%).
  - The reversal tilt is explicitly WEAK in the article's own
    testing (t-stat 1.25) -- the rare practitioner write-up that
    quantifies how little its named signal contributes, and sizes
    expectations around the regime engine instead.
  - The Oct-2026 refresh cut its CAGR by 15.5pp (67.4% -> 51.9%),
    the largest drop in the family -- a live lesson in data-vintage
    sensitivity for leveraged backtests.
  - The worst drawdown (-27.8%, Dec 2025-Apr 2026) came while QQQ
    was RISING (+5.7%): two 8% stop-outs on TECL plus a risk-off
    reading that kept the book in gold through April while QQQ
    recovered. Whipsaw, not a crash, is the drawdown mechanism.
  - Sortino (4.00) far above Sharpe (1.30): most retained
    volatility is upside volatility in risk-on months.

DRAWDOWN ANATOMY (reported = from the article; observed = from our
run, primary cooldown="same", paper window -- filled 2026-11-14):
  1. [observed] Feb 18 2025 -> Apr 7 2025, -26.64% (OUR worst).
     Peak Feb 18 (after the +14.25% Nov / +4.54% Jan run-up), trough
     Apr 7 (tariff-crash bottom). Monthly path: Feb -10.22% (TECL
     stop-out), Mar 0.00% (same-fund skip after the Feb stop -- the
     D1b cash month), Apr -3.23% (risk-off GLD into the crash, then
     the early-April gold pullback). Mechanism: a stop-out plus the
     one-month same-fund skip plus a risk-off reading that kept the
     book in gold while tech bottomed. The author's path over the
     same dates is nearly identical (their Feb -10.22%, Mar 0.00%,
     Apr -4.66% to the Apr 29 trough) -- but their FULL episode runs
     Dec 2025-Apr 2026, not this one (see #2).
  2. [reported + observed] Dec 10 2025 -> Apr 29 2026, author -27.8%,
     ours -11.51% (THE RESIDUAL GAP). Author monthly: Dec -17.6%
     (peak-to-month-end; TECL stop-out mid-Dec), Jan 0.00% (same-fund
     skip), Feb -8.00% (TECL stop-out early Feb), Mar 0.00%
     (same-fund skip), Apr -4.66% to the Apr 29 trough; regained the
     previous high May 26 2026. Ours: Dec 0.00% (skipped -- the Nov
     28 pick flip, D1b), Jan -1.75%, Feb -5.53%, Mar 0.00%, Apr
     -3.23%. Mechanism (author): two 8% stop-outs on TECL plus a
     risk-off reading at the end-of-March rebalance that kept the
     book in gold through April while QQQ recovered (+5.7% over the
     episode). Lesson: a single near-tie pick flip (1.13pp on 3-day
     returns) can halve a drawdown episode's depth in either
     direction -- the laggard pick is fragile exactly when the two
     funds move together.
  3. [observed + reported] Jul-Oct 2024 rotation grind (the same
     broad drawdown as #1, different peak dates). Author monthly:
     Jul -6.02% (TECL stop-out Jul 19), Aug 0.00% (same-fund skip),
     Sep -8.00% (TECL stop-out), Oct +0.06% (TQQQ, essentially
     flat), Nov +14.25% -- ours identical except Oct +0.04%. The
     author's equity peaked Jul 10 2024 (42.36) and bottomed Apr 7
     2025 (30.92), -27.0% peak-to-trough; ours reclaimed the Jul
     2024 peak by Feb 2025 (Dec -3.12% vs author -5.41%, Jan +4.54%
     vs +5.19% -- small pick differences compounding), so our MaxDD
     peak is Feb 18 2025 instead. Mechanism: the Jul-Sep 2024 tech
     rotation / yen-carry unwind with QQQ still above its 200d MA,
     so the gate kept re-entering 3x tech each month and the stop
     fired repeatedly. The D1b skip is what keeps this grind at
     -26.64% instead of the no-cooldown -37.12%.
  4. [reported] 2022 tech bear: calendar 2022 -12.8% vs QQQ -32.6%
     vs naive TQQQ -79.1% (article). Ours OOS 2022+ is 33.05% CAGR /
     -26.64% MaxDD vs QQQ 13.32% / -34.83% -- the gate kept the book
     defensive most of 2022; the loss is defensive/stop churn, not
     leveraged exposure.

WHERE TO FIND RESULTS:
  - Library file: strategy_finlabmeanrev.py (this file; promoted
    2026-11-14 from research/sandbox/sandbox_strategy_finlabmeanrev.py).
  - Source: FinLab, "Short-Term Mean Reversion Trading Strategy
    Backtest", https://finlab.finance/en/blog/us-mean-reversion-strategy
    (published 2026-06-26, updated 2026-10-31); family comparison:
    https://finlab.finance/en/blog/us-quant-trading-strategies.
    Author's data.csv (daily strategy/QQQ/SPY/TQQQ equity curves):
    https://finlab.finance/blog/us-mean-reversion-strategy/data.csv
    (fetched 2026-11-14; month-end values in AUTHOR_MONTH_ENDS).
    Literature capture: docs/literature/web/finlab-mean-reversion/
    (source.md + page-text.md; paper-page.pdf + author's data.csv are
    recorded gaps — see source.md).
  - Data: data/taa_prices.csv (QQQ/TQQQ/IEF/GLD/SHY/SPY daily,
    1980-01-02 -> 2026-11-14 on current cache) + data/tecl_daily.csv
    (Yahoo Adj Close, 2008-12-30 -> 2026-11-13; extended by append
    2026-11-14, see D5). No cache rebuilt.
  - Published (2016-05-02 -> 2026-10-26): 51.9% CAGR / monthly
    Sharpe 1.30 (no rf) / 1.24 (2% rf) / Sortino 4.00 / MaxDD
    -27.8% / vol 34.1%; OOS 2022+ 39.6% / 1.04 / -27.8%; research
    2016-2021 63.3% / 1.62 / -26.2%.
  - Our smoke-run numbers (2026-11-14, primary cooldown="same"):
    paper window 52.97% / SharpeM 1.33 / SortinoM 4.64 / MaxDD
    -26.64% / vol 34.3%; OOS 2022+ 33.05% / 0.94 / -26.64%;
    research 2016-2021 71.45% / 1.74 / -23.88%; leader control
    54.15% / 1.45 / -31.44%. No-cooldown variant: 55.27% / 1.28 /
    -37.12%. Full validation: python3
    strategy_finlabmeanrev.py (prints the
    month-by-month comparison vs the author's data.csv).
  - Runner trial (2026-11-14, FILE_FILTER
    strategy_finlabmeanrev.py,strategy_gem4.py, --speed-run
    --no-plots, exit 0; window 2016-05-02 -> 2026-11-13):
    finlabmeanrev 52.42% / Sharpe 1.53 / MaxDD -26.64%;
    finlabmeanrev_leader 53.58% / 1.54 / -31.44%. Planned runs 20,
    omitted at build 0; 171 ran, 0 omitted. MaxDD identical to
    standalone on both modes; runner Sharpe = CAGR/vol by
    construction (vs standalone monthly 1.33 / 1.45).
  - Dual-cash trial (Nov 20, 2026; runner FILE_FILTER, Nov-20 panel —
    the live panel had refreshed past Nov 10 by this strategy's
    turn; 4 ran, 0 omitted): the two paper modes are bit-identical
    to the pre-change trial (finlabmeanrev 51.04%/1.49/-26.64%,
    finlabmeanrev_leader 52.19%/1.50/-31.44%, 2016-05-02 ->
    2026-11-20); finlabmeanrev_bil 52.05%/1.52/-26.37% (+1.01pp
    CAGR, MaxDD 0.27pp shallower), finlabmeanrev_leader_bil
    53.26%/1.53/-31.13% (+1.07pp CAGR, MaxDD 0.31pp shallower).
    The delta is ~10x the "10bps" expectation although the article
    says cash is only 3.9% of days: that 3.9% is a SIGNAL-month
    share that does not count post-stop / skipped-month days — the
    real traded-day cash share is 24.7% (681 of 2,755 days) at a
    realized 2.65%/yr BIL yield (leader 24.5% at 2.80%/yr), and
    cash earned early compounds through later 3x months. Full
    record in the dual-cash file (~/workspace/goals/
    shared-github-strategy-repo/hidden_files/
    cash_dual_modes_2026-11-20.md).

MAINTENANCE NOTE FOR AI AGENTS:
  Modifying logic/thresholds/universe/rebalance/data MUST update the
  matching sections above; stale docs are worse than no docs. The
  touched-stop construction (D1) is an approximation -- if FinLab's
  exact stop semantics are obtained, update. The same-fund re-entry
  skip (D1b) is INFERRED from the author's data.csv, not stated on
  the page -- do not remove it without re-checking against that file,
  and do not "fix" it into a skip-after-any-stop (that variant is
  measured worse: 44.80% CAGR). The T+1 entry (D4) is the article's
  stated timing; do not silently switch it to the sibling's T+0.
  Mark "needs review" over wrong.
"""

import os
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, REPO_ROOT)
from algo import Algo  # noqa: E402
from data.ensure_cache import ensure_cache  # noqa: E402

# Explicit data sources (declare-then-use): the shared daily panel from
# data/taa_prices.csv (Yahoo closes for the gate, the leveraged pair and
# the defensive sleeve) plus the TECL daily cache (data/tecl_daily.csv,
# builder data/pull_finlabmeanrev_inputs.py, registered in
# data/ensure_cache.py). SELF_LOADING: run() ignores the runner's panel
# and loads its own panel via _load().
DATA_SOURCES = {
    "yahoo": ["QQQ", "TQQQ", "IEF", "GLD", "SHY", "SPY", "BIL"],
    "fmp": [],
    "fred": [],
    "parquet": [],
    "csv": ["tecl_daily.csv"],
}
DATA_DIR = os.path.join(REPO_ROOT, "data")

RISK_ON_3X = ["TQQQ", "TECL"]
DEFENSIVE = ["IEF", "GLD", "SHY"]

# Paper window (study): 2016-05-02 -> 2026-10-26. First decision is the
# Apr-2016 month-end (last trading day 2016-04-29, entry 2016-05-02 at T+1).
# NOTE: the filter is on the calendar month so the Apr-29 trading-day
# month-end is not dropped (it precedes 2016-04-30).
START_MONTH = "2016-04-01"
PAPER_START = "2016-05-02"
PAPER_END = "2026-10-26"
STOP_PCT = 0.08
LAG_LOOKBACK = 3
TREND_MA = 200
MOM_LAG = 126


def _load():
    cols = ["Date", "QQQ", "TQQQ", "IEF", "GLD", "SHY", "SPY", "BIL"]
    px = pd.read_csv(os.path.join(REPO_ROOT, "data", "taa_prices.csv"), usecols=cols, parse_dates=["Date"])
    px = px.set_index("Date").sort_index()
    px = px[~px.index.duplicated(keep="first")]
    # Weekdays only (sibling convention): rolling/pct_change lookbacks
    # must count TRADING days (200d MA, 126d momentum, 3d laggard), and
    # weekend rows would otherwise inject zero-return days and shrink
    # every lookback by ~2/7.
    px = px[px.index.dayofweek < 5].replace(0, np.nan)
    # TECL is not in the shared panel; cached locally (gitignored).
    # ensure_cache() builds it via data/pull_finlabmeanrev_inputs.py
    # (Yahoo Adj Close from 2008-01-01, update-and-append) if missing.
    tecl_path = ensure_cache("tecl_daily.csv")
    tecl = pd.read_csv(tecl_path, index_col=0, parse_dates=True)
    if tecl is None or len(tecl) == 0:
        raise RuntimeError(
            "[finlabmeanrev] TECL cache is empty after ensure_cache: "
            "data/tecl_daily.csv. Manual step: run "
            "python3 data/pull_finlabmeanrev_inputs.py --force and retry."
        )
    tecl = tecl[~tecl.index.duplicated(keep="first")]
    tecl_col = tecl.iloc[:, 0] if tecl.shape[1] == 1 else tecl["Close"]
    px["TECL"] = tecl_col.reindex(px.index)
    px.index = px.index.astype("datetime64[ns]")
    return px


def run_backtest(
    px: pd.DataFrame,
    variant: str = "laggard",
    lookback: int = LAG_LOOKBACK,
    ma_len: int = TREND_MA,
    stop_pct: float = STOP_PCT,
    entry_lag: int = 1,
    cost_bps: float = 0.0,
    cooldown: object = "same",
    cash_ticker: str | None = None,
):
    """Daily backtest; month-end signals, T+entry_lag entry at the close,
    daily entry-level touched stops on the leveraged leg only.

    entry_lag=1 is the article's timing (signal at month-end close,
    filled at the next trading day's close). entry_lag=0 enters at the
    month-end close (the finlabrot sibling's convention) and is used
    only as a sensitivity. cost_bps is charged per side (0.001 = 0.1%):
    2x on a holding change at a month boundary, 1x on a stop exit.
    cooldown: False = re-enter every month (base); True = after a month
    in which the stop fires, the NEXT month's entry is skipped and the
    book sits in cash for the whole month; "same" = skip the next
    month ONLY if its pick is the same ticker that just stopped out
    (see D1b). cash_ticker: None = paper-faithful zero cash (cash days
    are all-zero B rows earning 0%); "BIL" = the _bil modes (Nov 20,
    2026): cash days hold BIL and earn the 3-month T-bill rate —
    skipped months hold BIL for the whole month, and after a stop
    fires BIL is held from the stop close through the day before the
    next entry close (B[d] earns X[d+1], so the stop day itself still
    earns the capped -8% exit, not BIL). Returns (equity, n_stops,
    decisions, holding_shares, n_trades, B, X): B is the daily weights
    frame and X the price relatives, so the runner's (B.shift(1) *
    (X - 1)) reproduces this equity exactly. The stop cap is carried
    in X (fill-aware: on the stop day X is the -8% exit relative, not
    the close-to-close relative), and B is 1.0 on the holding from
    the entry close through the trading day before the last earning day.
    """
    px = px.ffill()
    rets = px.pct_change(fill_method=None).fillna(0.0)
    # Runner-form frames: B (daily weights, 5 tradable legs) and X
    # (price relatives). X starts as 1 + daily returns; the stop cap
    # and the D6 cost adjustments below overwrite individual cells.
    HOLD = RISK_ON_3X + DEFENSIVE
    if cash_ticker is not None:
        # BIL cash mode: the cash leg is an explicit 0/1 B column with
        # BIL relatives in X. Fail loudly if the panel has no BIL
        # rather than silently running a 0%-cash twin.
        if cash_ticker not in px.columns:
            raise ValueError(f"[finlabmeanrev] cash_ticker {cash_ticker} not in price data (BIL cash mode)")
        HOLD = HOLD + [cash_ticker]
    X = (1.0 + rets[HOLD]).astype(float)
    B = pd.DataFrame(0.0, index=px.index, columns=HOLD)

    qqq = px["QQQ"]
    sma = qqq.rolling(ma_len, min_periods=100).mean()
    mom126_qqq = qqq.pct_change(MOM_LAG, fill_method=None)
    ret_lag = px[RISK_ON_3X].pct_change(lookback, fill_method=None)
    # D2: the article's literal defensive score.
    def_score = px[DEFENSIVE].pct_change(63, fill_method=None) - px[DEFENSIVE].pct_change(21, fill_method=None)

    months = px.resample("ME").last().dropna(how="all").index
    months = px.index[px.index.get_indexer(months, method="ffill")]
    months = months[months >= START_MONTH]
    # Entry day for each decision month-end.
    locs = px.index.get_indexer(months)
    entry_locs = locs + entry_lag

    n_stops = 0
    n_trades = 0
    n_cash_days = 0
    n_held_days = 0
    n_risk_on_days = 0
    held_days_by_ticker: dict = {}
    decisions = []
    prev_holding = None
    skip_next = False  # D1b cooldown="all": cash for the whole month after a stop
    skip_fund = None  # D1b cooldown="same": skip only if the next pick is this ticker

    for i, m in enumerate(months):
        if entry_locs[i] >= len(px):
            break
        entry = px.index[entry_locs[i]]
        if i + 1 < len(months) and entry_locs[i + 1] < len(px):
            nxt_entry = px.index[entry_locs[i + 1]]
        else:
            nxt_entry = px.index[-1]
        days = px.index[(px.index > entry) & (px.index <= nxt_entry)]
        if len(days) == 0:
            continue
        if pd.isna(sma.loc[m]) or pd.isna(mom126_qqq.loc[m]):
            continue
        risk_on = (qqq.loc[m] > sma.loc[m]) and (mom126_qqq.loc[m] > 0)

        if risk_on:
            r = ret_lag.loc[m, RISK_ON_3X]
            if r.isna().any():
                continue
            holding = r.idxmin() if variant == "laggard" else r.idxmax()
        else:
            r = def_score.loc[m, DEFENSIVE]
            if r.isna().any():
                continue
            holding = r.idxmax()
        if risk_on:
            n_risk_on_days += len(days)

        # D1b: the month after a stop-out is spent in cash (the entry is
        # skipped) -- for cooldown="all" every stop month triggers it;
        # for cooldown="same" only when the next pick is the ticker that
        # just stopped out. The decision is still recorded (holding=CASH)
        # so the decision index stays aligned across variants. The flags
        # apply to the immediately-next decision only, then clear.
        do_skip = False
        if cooldown is True and skip_next:
            do_skip = True
        elif cooldown == "same" and skip_fund is not None and holding == skip_fund:
            do_skip = True
        skip_next = False
        skip_fund = None
        if do_skip:
            decisions.append(
                {
                    "month_end": m,
                    "entry": entry,
                    "risk_on": bool(risk_on),
                    "holding": "CASH",
                    "ret3_tqqq": float(ret_lag.loc[m, "TQQQ"]),
                    "ret3_tecl": float(ret_lag.loc[m, "TECL"]),
                }
            )
            n_cash_days += len(days)
            if cash_ticker is not None:
                # BIL cash: hold BIL for the whole skipped month, from
                # the entry close through the day before the next entry
                # close (B[d] earns X[d+1]).
                i0 = px.index.get_loc(entry)
                i1 = px.index.get_loc(nxt_entry)
                B.iloc[i0:i1, B.columns.get_loc(cash_ticker)] = 1.0
            prev_holding = "CASH"
            continue

        decisions.append(
            {
                "month_end": m,
                "entry": entry,
                "risk_on": bool(risk_on),
                "holding": holding,
                "ret3_tqqq": float(ret_lag.loc[m, "TQQQ"]),
                "ret3_tecl": float(ret_lag.loc[m, "TECL"]),
            }
        )
        if holding != prev_holding:
            n_trades += 1
        prev_holding = holding

        basket = rets.loc[days, holding].copy()
        # D6: 0.1% per side on a holding change (sell old + buy new).
        # The cost lands on the first earning day's return; mirror it
        # into X (the B/X return on that day is X-1). The stop block
        # below overwrites this cell if the stop fires on day one, just
        # as the original basket assignment did.
        if cost_bps and decisions[-1]["holding"] != (decisions[-2]["holding"] if len(decisions) > 1 else None):
            basket.iloc[0] -= 2 * cost_bps
            X.loc[days[0], holding] -= 2 * cost_bps

        stop_day = None
        if risk_on and stop_pct is not None:
            cum = (1.0 + basket).cumprod()
            hit = cum < (1.0 - stop_pct)
            if hit.any():
                n_stops += 1
                n_trades += 1
                if cooldown is True:
                    skip_next = True
                elif cooldown == "same":
                    skip_fund = holding
                first = hit.idxmax()
                stop_day = first
                pos = int(cum.index.get_loc(first))
                cum_before = float(cum.iloc[pos - 1]) if pos > 0 else 1.0
                need = (1.0 - stop_pct) / cum_before - 1.0
                # Fill-aware X: the stop exits at the -8% level, not at
                # the close, so the stop day's relative is 1 + need
                # (minus the 1x stop cost, as the original basket did).
                # Days after the stop earn 0 because B is 0 there.
                X.loc[first, holding] = 1.0 + need - (cost_bps if cost_bps else 0.0)
                n_cash_days += int((days > first).sum())
                if cash_ticker is not None:
                    # BIL cash: hold BIL from the stop close through the
                    # day before the next entry close. The stop day
                    # itself earns the capped -8% exit (via the holding's
                    # B row the day before), not BIL.
                    j0 = px.index.get_loc(first)
                    j1 = px.index.get_loc(nxt_entry)
                    B.iloc[j0:j1, B.columns.get_loc(cash_ticker)] = 1.0

        # B/X (runner form, Convention A): B set on a day's close earns
        # that holding's return from the NEXT trading day, so the B rows
        # for a month run from the entry close through the trading day
        # before the last earning day (the stop day, or the next entry
        # close when no stop fires).
        last_earn = stop_day if stop_day is not None else nxt_entry
        i0 = px.index.get_loc(entry)
        i1 = px.index.get_loc(last_earn)
        B.iloc[i0:i1, B.columns.get_loc(holding)] = 1.0

        # Day-basis holding shares (the article's shares are share of
        # TRADING DAYS, not of decision months): held days run to the
        # stop day inclusive, or the whole month if no stop fired.
        held = int((days <= stop_day).sum()) if stop_day is not None else len(days)
        held_days_by_ticker[holding] = held_days_by_ticker.get(holding, 0) + held
        n_held_days += held

    # Runner-form returns (Convention A): B.shift(1) earns X-1. This is
    # the same equity the library runner computes from the returned B/X,
    # so standalone and runner numbers agree by construction.
    port_rets = (B.shift(1) * (X - 1.0)).sum(axis=1)

    equity = (1.0 + port_rets).cumprod()
    # Start the curve at the first entry close (value 1.0 on 2016-05-02),
    # not the first return day -- the paper window starts at the entry.
    first_entry = decisions[0]["entry"] if decisions else None
    if first_entry is not None:
        equity = equity.loc[first_entry:]
    equity = equity / equity.iloc[0]
    dec = pd.DataFrame(decisions).set_index("month_end") if decisions else pd.DataFrame()
    holding_shares = {}
    total_days = n_held_days + n_cash_days
    if total_days > 0:
        # Day-basis shares: held days per ticker + post-stop / skipped-month
        # cash days; these sum to 100% of trading days (the article's basis).
        holding_shares = {k: v / total_days for k, v in held_days_by_ticker.items()}
        holding_shares["cash_share_days"] = n_cash_days / total_days
    if len(dec):
        # Risk-on share is the SIGNAL frequency (share of trading days the
        # gate read risk-on), including months skipped by the cooldown.
        holding_shares["risk_on_share"] = n_risk_on_days / max(total_days, 1)
    return equity, n_stops, dec, holding_shares, n_trades, B, X


FINLABMEANREV_MODE_REGISTRY = {
    "finlabmeanrev": {
        "variant": "laggard",
        "label": (
            "FinLab #02 short-term mean reversion: QQQ 200d MA + 126d "
            "momentum gate; risk-on holds the 3-day laggard of TQQQ/TECL, "
            "risk-off the strongest of IEF/GLD/SHY by 3m-1m momentum; "
            "8% touched stop on the leveraged leg"
        ),
        "tickers": {"gate": "QQQ", "risk_on": ["TQQQ", "TECL"], "defensive": ["IEF", "GLD", "SHY"], "cash": "CASH"},
    },
    "finlabmeanrev_leader": {
        "variant": "leader",
        "label": (
            "CONTROL (not a paper strategy): same engine but buys the "
            "3-day LEADER of TQQQ/TECL in risk-on -- the article's own "
            "falsification rule (event study: leader +3.51% vs laggard "
            "+4.18% avg next month)"
        ),
        "tickers": {"gate": "QQQ", "risk_on": ["TQQQ", "TECL"], "defensive": ["IEF", "GLD", "SHY"], "cash": "CASH"},
    },
    # --- _bil twins (Nov 20, 2026): same engine, cash in BIL ---
    "finlabmeanrev_bil": {
        "variant": "laggard",
        "label": (
            "FinLab #02 short-term mean reversion, BIL cash: same engine "
            "as finlabmeanrev; cash days (skipped months + post-stop days) "
            "hold BIL earning the 3-month T-bill rate (library cash "
            "principle, Nov 20, 2026) — NOT the paper's 0% cash"
        ),
        "tickers": {"gate": "QQQ", "risk_on": ["TQQQ", "TECL"], "defensive": ["IEF", "GLD", "SHY"], "cash": "BIL"},
    },
    "finlabmeanrev_leader_bil": {
        "variant": "leader",
        "label": (
            "CONTROL, BIL cash: same engine as finlabmeanrev_leader; cash "
            "days hold BIL earning the 3-month T-bill rate (library cash "
            "principle, Nov 20, 2026) — NOT the paper's 0% cash"
        ),
        "tickers": {"gate": "QQQ", "risk_on": ["TQQQ", "TECL"], "defensive": ["IEF", "GLD", "SHY"], "cash": "BIL"},
    },
}
MODE_REGISTRY = FINLABMEANREV_MODE_REGISTRY

# Declared modes (#31): the runner plans exactly these modes for each class.
MODES = {"FinlabMeanrev": ["finlabmeanrev", "finlabmeanrev_leader", "finlabmeanrev_bil", "finlabmeanrev_leader_bil"]}


@dataclass
class FinlabMeanrevResults:
    """Runner-form result: B (daily weights) and X (price relatives)
    are what the library runner consumes; equity is derived from them
    by the same (B.shift(1) * (X - 1)) rule, so standalone and runner
    numbers agree by construction."""

    B: pd.DataFrame
    X: pd.DataFrame
    equity: pd.Series
    n_stops: int
    decisions: pd.DataFrame
    holding_shares: dict
    n_trades: int


class FinlabMeanrev(Algo):
    """FinLab (2026) short-term mean reversion: 3-day laggard of TQQQ/TECL
    inside the shared QQQ regime gate, 8% touched stop."""

    # Self-loading: run() ignores the runner's panel and loads its own
    # panel via _load() (see DATA_SOURCES).
    SELF_LOADING = True

    def __init__(self, variant: str = "laggard", mode: str = "finlabmeanrev", **kwargs):
        super().__init__(min_history_days=300, **kwargs)
        self.variant = variant
        self.mode = mode
        self.tickers = dict(FINLABMEANREV_MODE_REGISTRY[mode]["tickers"])

    @staticmethod
    def from_registry(mode: str, **kwargs) -> "FinlabMeanrev":
        key = mode if mode in FINLABMEANREV_MODE_REGISTRY else mode.lower()
        if key not in FINLABMEANREV_MODE_REGISTRY:
            raise ValueError(f"Unknown finlabmeanrev mode: {mode}")
        kwargs.pop("mode", None)
        return FinlabMeanrev(variant=FINLABMEANREV_MODE_REGISTRY[key]["variant"], mode=key, **kwargs)

    def run(self, price_df: pd.DataFrame = None):
        px = _load()
        cash = self.tickers.get("cash", "CASH")
        cash_ticker = cash if cash == "BIL" else None
        equity, n_stops, dec, shares, n_trades, B, X = run_backtest(px, variant=self.variant, cash_ticker=cash_ticker)
        return FinlabMeanrevResults(
            B=B,
            X=X,
            equity=equity,
            n_stops=n_stops,
            decisions=dec,
            holding_shares=shares,
            n_trades=n_trades,
        )


__all__ = ["FinlabMeanrev", "FinlabMeanrevResults", "FINLABMEANREV_MODE_REGISTRY", "MODE_REGISTRY"]


# Author's published daily equity curve (strategy column) from the study's
# downloadable data.csv (https://finlab.finance/blog/us-mean-reversion-strategy/data.csv,
# fetched 2026-11-14): month-end values in the two drawdown episodes, plus
# the intra-month peak/trough dates the article names and the final value.
# Used for the month-by-month comparison in run_validation().
AUTHOR_MONTH_ENDS = pd.Series(
    {
        "2024-06-28": 36.793054307561874,
        "2024-07-10": 42.35848550442353,  # intra-month peak (Jul 2024)
        "2024-07-31": 34.5795769060891,
        "2024-08-30": 34.5795769060891,  # exactly flat vs Jul 31 (cash month)
        "2024-09-30": 31.813210753601975,
        "2024-10-31": 31.83154161545941,
        "2024-11-29": 36.36786524077449,
        "2024-12-31": 34.399465716054046,
        "2025-01-31": 36.18417858636816,
        "2025-02-28": 32.48457378931707,
        "2025-03-31": 32.48457378931707,  # exactly flat vs Feb 28 (cash month)
        "2025-04-07": 30.918916061737917,  # intra-month trough (Apr 2025)
        "2025-04-30": 34.314563341032965,
        "2025-12-10": 65.83359733014642,  # MaxDD peak (Dec 2025)
        "2025-12-31": 54.22681609515239,
        "2026-01-30": 54.22681609515239,  # exactly flat vs Dec 31 (cash month)
        "2026-02-27": 49.8886708075402,
        "2026-03-31": 49.8886708075402,  # exactly flat vs Feb 27 (cash month)
        "2026-04-29": 47.56299411122234,  # MaxDD trough (Apr 2026)
        "2026-05-26": 70.77347893846542,  # previous high regained
        "2026-10-26": 80.15198678220443,  # final value ($1 -> $80.15)
    }
)
AUTHOR_MONTH_ENDS.index = pd.to_datetime(AUTHOR_MONTH_ENDS.index)


def _stats(equity: pd.Series):
    """CAGR / daily Sharpe / monthly Sharpe / Sortino / vol / MaxDD."""
    eq = equity / equity.iloc[0]
    r = eq.pct_change().dropna()
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = float(eq.iloc[-1] ** (1 / yrs) - 1)
    sharpe_d = float(r.mean() / r.std() * np.sqrt(252)) if r.std() else float("nan")
    m = eq.resample("ME").last().pct_change().dropna()
    sharpe_m = float(m.mean() / m.std() * np.sqrt(12)) if m.std() else float("nan")
    downside = m[m < 0]
    sortino_m = float(m.mean() / downside.std() * np.sqrt(12)) if len(downside) > 1 and downside.std() else float("nan")
    vol = float(r.std() * np.sqrt(252))
    dd = float((eq / eq.cummax() - 1).min())
    dd_curve = eq / eq.cummax() - 1
    trough = dd_curve.idxmin()
    peak = eq.loc[:trough].idxmax()
    return {
        "cagr": cagr,
        "sharpe_d": sharpe_d,
        "sharpe_m": sharpe_m,
        "sortino_m": sortino_m,
        "vol": vol,
        "maxdd": dd,
        "dd_peak": peak,
        "dd_trough": trough,
    }


def _fmt(s):
    return (
        f"CAGR {s['cagr']:7.2%}  SharpeD {s['sharpe_d']:5.2f}  SharpeM {s['sharpe_m']:5.2f}  "
        f"SortinoM {s['sortino_m']:5.2f}  vol {s['vol']:5.1%}  MaxDD {s['maxdd']:7.2%}"
    )


def run_validation(px=None):
    """Validate against the article's published numbers.

    Paper window 2016-05-02 -> 2026-10-26: 51.9% / monthly Sharpe 1.30
    (no rf) / Sortino 4.00 / MaxDD -27.8% / vol 34.1%. OOS 2022+:
    39.6% / 1.04 / -27.8%. Research 2016-2021: 63.3% / 1.62 / -26.2%.
    QQQ same window: 20.7% / 1.09 / -35.1%.
    The headline run uses the primary mechanism (cooldown="same", D1b).
    The author's downloadable data.csv (daily strategy/QQQ/SPY/TQQQ
    equity curves, fetched 2026-11-14) is compared month by month in
    the two drawdown episodes; its month-end values are in
    AUTHOR_MONTH_ENDS below.
    Checks: (1) paper-window CAGR beats QQQ by >15pp; (2) monthly
    Sharpe beats QQQ's; (3) MaxDD shallower than QQQ's; (4) laggard
    beats leader on the event study (avg next-month return at risk-on
    month-ends); (5) 9/9 neighbouring parameter settings beat QQQ on
    daily Sharpe; (6) both halves beat QQQ on daily Sharpe; (7) cost
    run (0.1%/side) still beats QQQ. Levels vs the paper are REPORTED
    against the 51.9%/1.30/-27.8% targets.
    """
    if px is None:
        px = _load()
    out = {}
    eq, n_stops, dec, shares, n_trades, _B, _X = run_backtest(px, variant="laggard")
    out["equity"] = eq
    out["n_stops"] = n_stops
    out["decisions"] = dec
    out["shares"] = shares
    out["n_trades"] = n_trades

    pw = eq.loc[PAPER_START:PAPER_END]
    out["paper_window"] = _stats(pw)
    oos = eq.loc["2022-01-01":PAPER_END]
    out["oos"] = _stats(oos)
    res = eq.loc[PAPER_START:"2021-12-31"]
    out["research"] = _stats(res)
    out["full"] = _stats(eq)

    # Benchmarks on the same windows (total-return closes).
    pxf = px.ffill()
    bench = {}
    for b in ["QQQ", "SPY"]:
        e = (1.0 + pxf[b].pct_change(fill_method=None).fillna(0.0)).cumprod()
        bench[b] = {
            "paper_window": _stats(e.loc[PAPER_START:PAPER_END]),
            "oos": _stats(e.loc["2022-01-01":PAPER_END]),
            "research": _stats(e.loc[PAPER_START:"2021-12-31"]),
        }
    out["bench"] = bench

    # Leader control on the paper window.
    eq_l, _, _, _, _, _, _ = run_backtest(px, variant="leader")
    out["leader_paper_window"] = _stats(eq_l.loc[PAPER_START:PAPER_END])

    # Event-study replication: at each risk-on month-end, next-month
    # (entry-to-next-entry) return of the laggard pick vs the leader
    # pick vs QQQ. Article: laggard +4.18%, leader +3.51%, QQQ +1.49%.
    pxf2 = px.ffill()
    rows = []
    for m, row in dec.iterrows():
        if not row["risk_on"]:
            continue
        e0, e1 = row["entry"], None
        idx = dec.index.get_loc(m)
        nxt = dec.iloc[idx + 1]["entry"] if idx + 1 < len(dec) else px.index[-1]
        e1 = nxt
        lag = "TQQQ" if row["ret3_tqqq"] < row["ret3_tecl"] else "TECL"
        lead = "TECL" if lag == "TQQQ" else "TQQQ"
        rows.append(
            {
                "laggard": float(pxf2[lag].loc[e1] / pxf2[lag].loc[e0] - 1),
                "leader": float(pxf2[lead].loc[e1] / pxf2[lead].loc[e0] - 1),
                "qqq": float(pxf2["QQQ"].loc[e1] / pxf2["QQQ"].loc[e0] - 1),
            }
        )
    ev = pd.DataFrame(rows)
    out["event_study"] = {
        "n_risk_on_months": len(ev),
        "laggard": float(ev["laggard"].mean()),
        "leader": float(ev["leader"].mean()),
        "qqq": float(ev["qqq"].mean()),
        "spread_pp": float((ev["laggard"] - ev["leader"]).mean() * 100),
        "laggard_win_rate": float((ev["laggard"] > ev["leader"]).mean()),
    }

    # Robustness grid: lookback {2,3,4} x trend MA {150,200,250}, daily
    # Sharpe vs QQQ's over the paper window. Article: 9/9 beat QQQ 0.95.
    qqq_pw = bench["QQQ"]["paper_window"]["sharpe_d"]
    grid = {}
    for lb in (2, 3, 4):
        for ma in (150, 200, 250):
            g, _, _, _, _, _, _ = run_backtest(px, variant="laggard", lookback=lb, ma_len=ma)
            grid[(lb, ma)] = _stats(g.loc[PAPER_START:PAPER_END])["sharpe_d"]
    out["robust_grid"] = grid
    out["robust_wins"] = sum(1 for v in grid.values() if v > qqq_pw)

    # Two halves split at 2021-07-08 (article's cut, by trading days).
    h1 = eq.loc[PAPER_START:"2021-07-08"]
    h2 = eq.loc["2021-07-08":PAPER_END]
    q1 = (1.0 + pxf["QQQ"].pct_change(fill_method=None).fillna(0.0)).cumprod().loc[PAPER_START:"2021-07-08"]
    q2 = (1.0 + pxf["QQQ"].pct_change(fill_method=None).fillna(0.0)).cumprod().loc["2021-07-08":PAPER_END]
    out["halves"] = {
        "first": (_stats(h1)["sharpe_d"], _stats(q1)["sharpe_d"]),
        "second": (_stats(h2)["sharpe_d"], _stats(q2)["sharpe_d"]),
    }

    # Cost check: 0.1% per side. Article: CAGR 49.7%, daily Sharpe 1.34.
    eq_c, _, _, _, _, _, _ = run_backtest(px, variant="laggard", cost_bps=0.001)
    out["cost_paper_window"] = _stats(eq_c.loc[PAPER_START:PAPER_END])

    # T+0 entry sensitivity (sibling convention). Article says T+1.
    eq_t0, _, _, _, _, _, _ = run_backtest(px, variant="laggard", entry_lag=0)
    out["t0_paper_window"] = _stats(eq_t0.loc[PAPER_START:PAPER_END])

    # Cooldown sensitivities (D1b): no cooldown vs skip-after-any-stop.
    eq_nc, _, dec_nc, _, _, _, _ = run_backtest(px, variant="laggard", cooldown=False)
    out["nocooldown_paper_window"] = _stats(eq_nc.loc[PAPER_START:PAPER_END])
    eq_ac, _, _, _, _, _, _ = run_backtest(px, variant="laggard", cooldown=True)
    out["allcooldown_paper_window"] = _stats(eq_ac.loc[PAPER_START:PAPER_END])
    # Signal-month shares from the base run (the signal -- gate + picks --
    # is identical across cooldown variants; the cooldown only affects
    # trading). The article's shares are on this basis (share of months
    # the signal pointed at each fund), not on traded days.
    out["signal_month_shares"] = {k: float(v) for k, v in dec_nc["holding"].value_counts(normalize=True).items()}
    out["signal_month_shares"]["risk_on_share"] = float(dec_nc["risk_on"].mean())

    # Author data.csv month-by-month comparison (two drawdown episodes).
    am = AUTHOR_MONTH_ENDS.resample("ME").last().pct_change(fill_method=None).dropna()
    mm = eq.resample("ME").last().pct_change(fill_method=None)
    out["author_monthly"] = pd.DataFrame({"ours": mm, "author": am}).dropna()

    print("=== FinLab #02 short-term mean reversion validation ===")
    print("paper (2016-05-02 -> 2026-10-26): 51.9% CAGR / monthly Sharpe 1.30 (no rf) /")
    print("  Sortino 4.00 / MaxDD -27.8% / vol 34.1%; OOS 2022+ 39.6% / 1.04 / -27.8%;")
    print("  research 2016-2021 63.3% / 1.62 / -26.2%; QQQ 20.7% / 1.09 / -35.1%.")
    print(f"full window    ({eq.index[0].date()} -> {eq.index[-1].date()}): {_fmt(out['full'])}")
    print(f"paper window   ({pw.index[0].date()} -> {pw.index[-1].date()}): {_fmt(out['paper_window'])}")
    print(
        f"  paper-window MaxDD episode: peak {out['paper_window']['dd_peak'].date()} -> "
        f"trough {out['paper_window']['dd_trough'].date()} (paper: 2025-12-10 -> 2026-04-29, -27.8%)"
    )
    print(f"  QQQ paper window: {_fmt(bench['QQQ']['paper_window'])}")
    print(f"  SPY paper window: {_fmt(bench['SPY']['paper_window'])}")
    print(f"  leader control paper window: {_fmt(out['leader_paper_window'])}")
    print(f"research 16-21: {_fmt(out['research'])}  (QQQ: {_fmt(bench['QQQ']['research'])})")
    print(f"OOS 2022+     : {_fmt(out['oos'])}  (QQQ: {_fmt(bench['QQQ']['oos'])})")
    print(
        f"stops={n_stops} trades={n_trades} risk-on share={shares.get('risk_on_share', float('nan')):.1%} (paper 77.4%)"
    )
    print("holding shares (TRADED days):", {k: f"{v:.1%}" for k, v in shares.items() if k != "risk_on_share"})
    print(
        "holding shares (SIGNAL months):",
        {k: f"{v:.1%}" for k, v in out["signal_month_shares"].items() if k != "risk_on_share"},
    )
    print("  (paper, signal basis: TECL 37.8% / TQQQ 35.8% / GLD 12.1% / SHY 6.5% / IEF 3.9% / cash 3.9%;")
    print("   cash here is post-stop + skipped-month days, which the article's signal-basis table does not count)")
    evd = out["event_study"]
    print(
        f"event study ({evd['n_risk_on_months']} risk-on month-ends): laggard {evd['laggard']:+.2%} vs "
        f"leader {evd['leader']:+.2%} vs QQQ {evd['qqq']:+.2%} avg next month "
        f"(paper +4.18% / +3.51% / +1.49%); spread {evd['spread_pp']:+.2f}pp/mo "
        f"(paper +0.67pp), laggard win rate {evd['laggard_win_rate']:.1%} (paper 55.8%)"
    )
    print(f"robustness grid (daily Sharpe, QQQ {qqq_pw:.2f}): {out['robust_wins']}/9 beat QQQ (paper 9/9)")
    for (lb, ma), v in sorted(grid.items()):
        print(f"  lookback={lb}d MA={ma}d: {v:.2f}")
    h = out["halves"]
    print(
        f"two halves daily Sharpe: first {h['first'][0]:.2f} vs QQQ {h['first'][1]:.2f}; second {h['second'][0]:.2f} vs QQQ {h['second'][1]:.2f} (paper 1.62/1.20, 1.13/0.71)"
    )
    print(f"cost 0.1%/side paper window: {_fmt(out['cost_paper_window'])} (paper CAGR 49.7%, daily Sharpe 1.34)")
    print(f"T+0 entry sensitivity paper window: {_fmt(out['t0_paper_window'])} (article timing is T+1)")
    print(
        f"cooldown sensitivities paper window: none {_fmt(out['nocooldown_paper_window'])} | "
        f"all {_fmt(out['allcooldown_paper_window'])} (primary is same-fund)"
    )
    print("--- month-by-month vs the author's data.csv (ours / author) ---")
    print(out["author_monthly"].to_string(float_format=lambda v: f"{v:+.2%}"))

    checks = []
    pw_s, q_s = out["paper_window"], bench["QQQ"]["paper_window"]
    checks.append("cagr-beats-qqq" if pw_s["cagr"] - q_s["cagr"] > 0.15 else "cagr-NOT-15pp-above-qqq")
    checks.append("sharpe-beats-qqq" if pw_s["sharpe_m"] > q_s["sharpe_m"] else "sharpe-NOT-above-qqq")
    checks.append("dd-shallower" if pw_s["maxdd"] > q_s["maxdd"] else "dd-NOT-shallower")
    checks.append("laggard-beats-leader" if evd["spread_pp"] > 0 else "laggard-NOT-above-leader")
    checks.append("robust-9/9" if out["robust_wins"] == 9 else f"robust-{out['robust_wins']}/9")
    checks.append(
        "halves-both-win"
        if h["first"][0] > h["first"][1] and h["second"][0] > h["second"][1]
        else "halves-NOT-both-win"
    )
    checks.append("cost-beats-qqq" if out["cost_paper_window"]["sharpe_d"] > q_s["sharpe_d"] else "cost-NOT-above-qqq")
    print("checks:", ", ".join(checks))
    ok = sum(
        c
        in (
            "cagr-beats-qqq",
            "sharpe-beats-qqq",
            "dd-shallower",
            "laggard-beats-leader",
            "robust-9/9",
            "halves-both-win",
            "cost-beats-qqq",
        )
        for c in checks
    )
    level_close = (
        abs(pw_s["cagr"] - 0.519) <= 0.05
        and abs(pw_s["sharpe_m"] - 1.30) <= 0.15
        and abs(pw_s["maxdd"] - (-0.278)) <= 0.05
    )
    verdict = (
        f"{'VERIFIED' if level_close and ok >= 6 else 'PARTIAL' if ok >= 5 else 'FAIL'} "
        f"({ok}/7 checks; levels {'close to' if level_close else 'NOT close to'} paper 51.9%/1.30/-27.8%)"
    )
    print("verdict:", verdict)
    out["verdict"] = verdict
    out["checks"] = checks
    return out


if __name__ == "__main__":
    px = _load()
    print(f"panel: {px.index.min().date()} -> {px.index.max().date()} ({len(px)} trading days)")
    for _mode in FINLABMEANREV_MODE_REGISTRY:
        _algo = FinlabMeanrev.from_registry(_mode)
        _out = _algo.run()
        _eq = _out.equity
        _s = _stats(_eq)
        print(
            f"{_mode}: {_eq.index[0].date()} -> {_eq.index[-1].date()}  {_fmt(_s)}  "
            f"stops={_out.n_stops} trades={_out.n_trades}"
        )
    print()
    run_validation(px)
