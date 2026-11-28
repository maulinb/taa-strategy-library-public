# Quanter Lab ROC-Timed Momentum — Builder-Grade Spec

**File:** `strategy_quanterlab_rocmom.py` (class `QuanterLabROC`)
Source: Serhat Girgin (Quanter Lab), "Unhinged Momentum Against Timed
Momentum: The Rate of Change, Applied to Time It and to Tame It",
https://quanterlab.com/research/unhinged-momentum-against-timed-momentum-the-rate-of-change-applied-to-time-it
(study window 2006–2025; featured on Quantocracy 2026-10-22). Labeled
reconstruction: the article publishes complete rules and headline
figures (see below); the walk-forward optimizer is re-implemented here
from the spec.

Published targets (2006→2025, prices EXCLUDE dividends, 0.1% cost per
trade, Sharpe on joined daily path with no cash rate taken off):
- Unhinged momentum: 11.2% CAGR / Sharpe 0.50 / −77% MaxDD
- Timed momentum: 8.0% CAGR / Sharpe 0.52 / −33% MaxDD
- SPY: 8.8% CAGR / Sharpe 0.53 / −56% MaxDD

## Panel contract

PIT_MANAGED_UNIVERSE. The strategy ignores the runner's panel and loads
its own data: `data/taa_prices.csv` via `ensure_cache` plus
`data/membership/sp500.csv`, and `data/fred_cache.csv` (DTB3) for the
synthetic TBILL cash leg of the `_tbill` twins (Nov 20, 2026 — see
below). No panel trimming is applied by the runner
(the PIT-managed exemption), because the strategy manages its own
universe, semiannual cadence, and validation window. DATA_SOURCES
declares all three files.

## Universe

- Article: S&P 500 members as they stood on each test date
  (point-in-time); every member "with a reliable price history" is ranked.
- This build (labeled deviation): POINT-IN-TIME S&P 500 membership from
  `data/membership/sp500.csv` — a stock is a member at signal date s if
  `date_added <= s` and (`date_removed` is null or `> s`); a stock
  removed ON the signal date is already out. Candidates at signal date
  s must additionally have valid closes over the window
  `[s − 820 calendar days, s]` INCLUSIVE (730 walk-forward days + a
  90-calendar-day lead-in), so the level optimizer can run on the same
  ten stocks the article uses. This is STRICTER than the article's
  "reliable history" and mostly affects 2006–2007 picks. "Valid" here
  means after forward-filling scattered gaps of at most 5 trading days
  (ffill(limit=5)) applied to that window from its own start; a longer
  gap disqualifies the candidate.
- Prices: `taa_prices.csv` (1980+, Yahoo adjusted = total-return closes),
  daily closes, trading days only, ffill(limit=5) for scattered gaps.
  Datetime keys normalized to datetime64[ns].
- LABELED DEVIATION: the article's prices EXCLUDE dividends; ours
  include them via adjusted closes. Measured gaps vs the article
  (2026-10-24): unhinged +3.0pp CAGR, SPY +2.1pp — the unhinged gap
  exceeds a pure dividend effect, consistent with ten-stock
  concentration amplifying the dividend lift; the header's old
  "≈ +1.5–2%/yr expected lift" range is superseded by these measured
  gaps.

## Signals (semiannual — article cadence, labeled deviation from the
library's monthly convention)

Every six months, on the first trading day of January and July
(2006-01 → 2025-07; 40 tests):

1. For each candidate, draw the OLS line through the log of daily closes
   over the last 126 trading days INCLUDING the signal date (closes
   after ffill(limit=5) applied to the slope window from ITS OWN
   start — window-local ffill, not panel-level: a gap straddling the
   slope-window start can leave leading NaNs even though the same gap
   was filled in the validity window); slope × 252 = annualized pace.
   Ties in slope are ordered by pandas' DEFAULT descending sort over
   membership-file-order candidates (the code states no tie-break;
   exact float ties are rare but the sort is unstable, so cutoff ties
   are not deterministically reproducible from this spec — the
   article specifies no tie-break either). Whole-period bail: if the
   slope window has ANY NaN after ffill, the ENTIRE period returns no
   picks — the code does not drop just that candidate.
2. Keep the ten steepest slopes; unhinged mode buys them equal-weight
   at the first close and holds six months, no rebalance. Weight rule,
   exactly as coded: `1/n` each where `n = len(sel)` — so if fewer
   than ten candidates qualify, the period is still FULLY invested
   (e.g. 5 picks get 20% each, NOT 10% + cash); if none qualify, the
   period sits in cash (CASH = 1.0). The `_tbill` twin
   (`qlab_unhinged_tbill`) is identical in every period on record: no
   period ever has zero picks (all 40 periods have 10), so its max
   CASH weight is 0.0 and its figures equal the paper mode's exactly —
   the twin exists so the cash rule is stated, not because it moves
   any number. (Verified Nov 20, 2026: B bit-identical.)
3. Timed mode: each of the ten is held only while its 20-trading-day
   ROC agrees. ROC = 100 × (close / close[−20 trading days] − 1).
   Test closes are built from 90 CALENDAR days before the signal date
   through the period end (`px.loc[s−90d : e]`), ROC crosses are
   computed on that EXTENDED window and then sliced to the test dates
   — so a cross ON the signal day itself can trade, using `roc[s−1]`
   (which needs a close 21 trading days before `s`). A builder
   starting ROC at the period start would have no trades for the
   first ~20 trading days and different weights/returns.
   - BUY: ROC crosses STRICTLY from below the entry level to above it
     (prior-day ROC < entry AND today ROC > entry; equality on either
     side is not a cross).
   - SELL: ROC crosses STRICTLY from above the exit level to below it
     (prior-day ROC > exit AND today ROC < exit; equality is not a
     cross). A cross requires both ROC values to be finite.
   - Long only; signal read at the close; the position enters the
     post-decision weight row for that close and earns from the next
     trading day (Convention-A, see Execution).
   - Same-day precedence, exactly as coded: sells are processed before
     buys each day, in COLUMN order, where column order is PICKS order
     — slope-descending (`_slope_picks` returns slopes sorted
     descending; `close_ext` columns follow `sel`/`picks` order, and
     the sleeve iterates stocks in that order). Membership-file order
     is only the PRE-SORT candidate order in §1, not the trade order.
     Buys are capped at `min(0.1, cash)` in picks order — once holdings
     have drifted above 0.1 each, cash can fall below 0.1 × unheld
     count, so later picks can get a partial or zero fill depending on
     order. A buy cross while already held (including a partial,
     cash-capped position) is a NO-OP: no top-up to 0.1. A sell cross
     fires only while held (`w > 0`). Note the per-stock same-day
     sell-then-rebuy example is IMPOSSIBLE under this grid (entry ≥ 0
     ≥ exit always, so one day cannot satisfy both a buy cross and a
     sell cross for the same stock); sells-before-buys matters ACROSS
     stocks, because sells free cash that same day's buys can use.
   - Each test's SLEEVE starts in cash (pre-trade state); each position
     gets a fixed tenth of the money at entry (capped by available
     cash — never borrows, labeled); weights drift between trades
     (see Execution for the exact drift order); out-of-trade tenths
     wait in CASH earning 0% (paper modes). The `_tbill` twins earn
     the 3-month T-bill rate on the same tenths instead: the sleeve
     takes a daily cash-return array (synthetic TBILL from FRED DTB3,
     same PIT-fixed construction as strategy_ivy.py /
     strategy_kalmantrend.py — monthly DTB3/12 spread geometrically
     at the prior month-end rate; BIL starts 2007-05-30 and would
     truncate the 2006 start), the drift renormalization uses the
     FULL portfolio return (stocks + cash), and cash compounds at its
     own rate. The twin's walk-forward optimizer runs on the same
     cash economics (see §4), so it can pick different level pairs.
   - Mid-period gaps: test closes are ffill(limit=5); a residual gap
     longer than 5 days leaves NaN returns, which the sleeve treats as
     0, invalid ROC produces no cross, and the position is HELD
     through the gap (not sold).
   - Wipeout edge: if `1 + portfolio return <= 1e-12` on a drift day,
     the sleeve zeroes all weights AND cash.
4. Level selection (walk-forward, before each test): run all 25 pairs of
   the grid — entry {0,2,4,6,8}% × exit {0,−2,−4,−6,−8}% — on the SAME
   ten stocks over the trading days in `[s − 730 calendar days, s)`
   (optimizer closes are `px.loc[opt_start_cal−90d : s−1 day]`,
   ffill(limit=5); the scored dates are those with index `>=
   opt_start_cal`, i.e. closes strictly BEFORE `s` — including `s`
   in the optimizer would be look-ahead). The optimization sleeve
   starts in cash, each stock traded with the same pair, a tenth of
   the money each, with the 90-calendar-day ROC lead-in before the
   window. For the `_tbill` twins the optimizer sleeve earns the
   synthetic TBILL return on its cash (same daily series as the traded
   sleeve), so the best-Sharpe pair is chosen on TBILL economics and
   can differ from the paper mode's pair (5 of 40 periods differ —
   see Validation). Keep the pair whose sleeve had the best NET-OF-COST Sharpe
   ratio over those two years (the sleeve returns the optimizer scores
   already subtract 0.1% trade costs; a gross-return Sharpe can pick a
   different, higher-churn pair), where Sharpe = mean(daily sleeve
   returns) / std(daily sleeve returns, population std, ddof=0) ×
   √252, no cash rate subtracted. Tie-break, exactly as coded: the
   grid is iterated entry-outer, exit-inner, and a pair replaces the
   best only on a STRICTLY greater Sharpe, so ties go to the EARLIEST
   grid pair — exact ties are real here (a no-trade sleeve has mean 0
   / std 0 for many pairs). Fallbacks, exactly as coded: the default
   pair (entry 0%, exit 0%) is returned not only when the ten are
   empty, but also when the optimizer has fewer than 30 scored trading
   days (`len(dates) < ROC_WINDOW + 10`); and an optimizer sleeve with
   std ≤ 1e-12 scores Sharpe 0.0. The pair applies to all ten stocks
   for the next six months, unchanged.

## Execution / accounting

- Period partition and joined equity, exactly as coded: forward test
  windows are HALF-OPEN `[s_k, s_{k+1})` for all but the last period,
  which is `[s_last, 2025-12-31]`; the code builds ONE joined B over
  `daily_idx` (first signal date 2006-01-02 through 2025-12-31) and
  computes joined returns as `(B.shift(1) × rets).sum(axis=1)` with the
  first row filled 0.0. Consequence: the return ON a signal day is
  earned by the PREVIOUS period's holdings, not by cash and not by
  the new sleeve (whose internal first-day return is `0 − cost` and is
  discarded for final equity — the sleeve's return series is used
  ONLY inside the optimizer). "Each test starts in cash" therefore
  describes the sleeve's pre-trade state, NOT the joined equity: a
  builder concatenating per-period sleeve returns would differ from
  the code on all 39 transition days. Missing returns are treated as
  0 (drift `fillna(0)`, portfolio-return sum skipping NaN with a final
  fillna(0), `X = 1 + rets.fillna(0)`).
- Drift, exactly as coded (both the timed sleeve and the unhinged /
  generic branch): each day `i > 0`, FIRST drift the prior-close
  weights by that day's returns and renormalize by the portfolio
  return (`w × (1+r) / (1 + w·r)`, `cash / (1 + w·r)`, so B rows sum to
  1.0 subject to float rounding), THEN process that day's close
  trades (sells before buys in the sleeve). For the `_tbill` twins the
  portfolio return is the FULL return `w·r + cash·r_cash` and cash
  drifts as `cash × (1+r_cash) / (1 + w·r + cash·r_cash)` — the
  paper-mode formulas are the `r_cash = 0` special case, bit-identical.
  A builder holding unhinged
  B at constant 1/10 weights all period (daily-rebalanced returns via
  B.shift) or drifting without renormalization (rows summing to `1 +
  portfolio return`) gets different weights and returns. Wipeout rule
  in BOTH branches: if `1 + portfolio return <= 1e-12` on a drift day,
  weights AND cash reset to all-zero (so a wipeout day's B row sums to
  0, not 1.0).
- Early-history guard: `_slope_picks` returns `[]` when the signal
  date's panel position `loc < 126` (one day stricter than "last 126
  trading days including `s`" would imply). No effect in the
  2006–2025 window (all signals have far more history), but a literal
  spec implementation differs on very early dates.
- Cost-application order on the joined series: joined returns are
  computed first (first row filled 0.0), THEN `sig_costs` are
  subtracted — so the first period's first-day joined return is `0 −
  rebalance/sleeve cost`, not exactly 0.
- 0.1% cost on traded notional, exact bases:
  - Timed sleeve buys/sells: cost = 0.1% × traded amount, deducted
    from that trade day's sleeve return (optimizer) / recorded in
    `sig_costs[t]` and deducted from the JOINED return on that SAME
    trade day `t`, for EVERY `t` with a sleeve trade (not only on
    period signal dates — "signal day" in the partition bullet means a
    period signal date `s_k`, which is a different thing; mid-period
    sleeve trade costs hit the joined return on their own trade days).
  - Unhinged full rebalance each period: the old portfolio is FIRST
    drifted by the signal day's returns, then `turnover = (new_w −
    cur_drifted).abs().sum() / 2.0`, cost = 0.1% × turnover, deducted
    from the signal day's joined return (which itself is computed from
    the pre-trade weights via B.shift(1)). Using gross
    `sum(abs(diff))` without the `/2` doubles the rebalance cost.
  - Timed period-end expiry is FREE: when a timed sleeve's holdings
    simply expire at period end, no exit cost is charged (the next
    period's B just switches; only sleeve buys/sells are costed). A
    builder charging period-end sells would add ~0.1% × exposure per
    period.
  - Timed EMPTY period is NOT free: when the ten are empty, the timed
    mode falls into the generic branch, which drifts the old portfolio
    and charges a full-rebalance turnover cost to liquidate to cash at
    the signal day. The spec's old "default pair trades nothing" line
    was false for joined equity in this case: the optimizer pair is
    recorded but the joined path still pays the liquidation cost.
  NOTE for runner accounting: the runner recomputes returns from B/X
  only and does NOT re-apply these costs, so runner equity runs higher
  than standalone equity by the cumulative cost drag — a disclosed
  convention difference, not a bug (verified 2026-10-24: runner timed
  8.49% vs standalone 7.50%, unhinged 14.42% vs 14.21%).
- No look-ahead, stated per component (the old blanket sentence was
  wrong): slope selection uses closes ≤ the signal date `s`; the
  optimizer uses closes STRICTLY BEFORE `s` (`< s`); the timed test
  sleeve necessarily uses closes up to each trade date INSIDE the
  period. Price relatives use pct_change(fill_method=None); PIT
  membership; crossing needs both roc[i−1] and roc[i] finite.
- Validation window locked to the article's 2006→2025-12-31 (labeled);
  data panel extends to 2026-10-22 but is not used past the article end.

## Modes

| Mode | Rule |
|---|---|
| qlab_unhinged | Top-10 steepest 126d log-slope, equal-weight, 6-month buy-and-hold |
| qlab_timed | Same ten + 20d-ROC entry/exit, walk-forward 25-pair grid (best 2y Sharpe), 1/10 per position, cash at 0% |
| qlab_unhinged_tbill | Same as qlab_unhinged, idle cash earns synthetic TBILL (identical figures — no period ever sits in cash) |
| qlab_timed_tbill | Same as qlab_timed, out-of-trade tenths earn synthetic TBILL; optimizer re-runs on TBILL economics |

## Validation checklist (article vs build) — measured 2026-10-24

- [x] 40 semiannual periods, 2006-01-02 → 2025-12-31
- [x] Unhinged 14.21% CAGR / 0.59 Sharpe / −70.82% MaxDD vs article
      11.2% / 0.50 / −77% (level gap is the labeled dividend deviation:
      adjusted closes add ≈ +3.0pp CAGR)
- [x] Timed 7.50% CAGR / 0.50 Sharpe / −30.98% MaxDD, avg equity 56.9%
      vs article 8.0% / 0.52 / −33%, 59% (1,876 trades)
- [x] DUAL CASH (Nov 20, 2026 — runner trial, Nov-20 panel, 0 omitted):
      qlab_unhinged_tbill 14.42% / 0.49 / −70.74%, IDENTICAL to
      qlab_unhinged (14.42% / 0.49 / −70.74%): no period ever sits in
      cash (max CASH weight 0.0, B bit-identical). qlab_timed_tbill
      9.05% / 0.55 / −28.53% vs qlab_timed 8.49% / 0.51 / −30.07%
      (+0.56pp CAGR, MaxDD 1.54pp shallower). Standalone:
      timed_tbill 8.03% / 0.54 / −29.46% vs timed 7.50% / 0.50 /
      −30.98% (+0.53pp); mean CASH 44.5% (paper 43.1%), 1,908 trades
      (paper 1,876). Same ten picks every period; optimizer picks a
      different level pair in 5 of 40 periods on TBILL economics.
      Paper modes bit-identical before/after (runner 14.42%/8.49%
      both trials; standalone timed 7.50% reproduced).
- [x] SPY same window 10.88% / 0.63 / −53.54% vs article 8.8% / 0.53 /
      −56% (same dividend deviation, +2.1pp CAGR) — checked as a
      benchmark comparison, not graded as a replication target
- [x] Timed beats unhinged in 9/11 down-periods (article 9/13) and only
      3/29 up-periods (article 3/27); 2008: unhinged −56.2% (article
      −61%), timed −10.8% (article −23%), SPY −37.6% (article −38%)
- [x] Optimizer picks varied pairs across periods: 18 distinct pairs
      (article 19); most common entry 0% / exit −4% in the article,
      build's most common entry 0% / exit −8% (7 of 40 periods)
- Definitions for the checklist figures: "avg equity" = mean over
  non-empty timed periods of each sleeve's daily-mean invested weight
  (56.9%); "trades" = sleeve buys + sells only (1,876) — period-end
  expiries are not counted as trades.
