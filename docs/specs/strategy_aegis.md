# Algorithm Strat — AEGIS (aegis)

**Source:** Chakraborty and Singh, arXiv:2604.09060 (2026).
PDF: `docs/literature/chakraborty_2026_aegis.pdf`.
**Code:** `research/sandbox/sandbox_strategy_aegis.py`
**Status:** stub. `run_daily_direct` raises. Logged in REJECTED.md as
data-blocked. Not the ML gate. Not promoted.

## 1. Why it is not built

The paper's universe is the union of the S&P 500, S&P MidCap 400,
S&P SmallCap 600, Nasdaq-100, and the Dow, with a GICS sector label on
each name. This repo has point-in-time membership for the S&P 500,
Nasdaq-100, Dow 30, and S&P 600. It does not have S&P 400 membership
or a point-in-time GICS map. Building the screen on the S&P 500 would
test a different universe. The paper's own pipeline scrapes today's
Wikipedia constituents, which is not a point-in-time test either.

## 2. Universe

Not loaded. The registry's only ticker role is a SPY placeholder so the
module can declare `DATA_SOURCES`. No price is read.

## 3. Panel contract

`run_daily_direct(prices_daily)` reads the argument and then raises
`RuntimeError`. It does not open a cache. `main()` prints `fmp_report()`
and then raises the same refusal. A caller who passes a frame does not
get a silent equal-weight book. There is no B, no signal, and no
execution lag: the method raises before any of those exist. The paper's
schedule, if it is ever built, is the annual basket and monthly weights
in section 5.

## 4. Modes

| Mode | What it does |
|---|---|
| `refused` | The only mode. Raises. Published summary, not re-estimated: CAGR 15.41%, Sharpe 0.72. |

## 5. Paper rule, not implemented

Annual basket, monthly weights (Figure 2: outer annual selection,
inner monthly optimisation).

1. Group the union by GICS. Each sector's leader is the name with the
   highest cumulative return over the lookback L (default 12 months).
2. Rank those leaders by volatility-adjusted momentum,
   `cumulative log return / annualized volatility`. The cumulative
   return used in the score skips the most recent month (about 21
   sessions). Lock the top three. That is the anchor triad.
3. Drop any other name whose cumulative return is not positive. Fill
   the basket to 50 by greedy minimax absolute Pearson correlation:
   each added name has the smallest maximum absolute correlation to
   names already in the basket.
4. Each month, long-only SLSQP maximizes the Sortino ratio of the
   training window. Budget sums to 1. Each name is capped at 5%
   (`w_i <= 0.05`). The hurdle and the Sortino minimum acceptable
   return are a fixed 4% a year. Friction is usually 10bp of turnover.
   Weights from `[t-L, t]` are applied to `[t, t+1]`.

The 24% figure in the paper is the Nasdaq-100 index's own weight cap
(equation (5) in the index-construction section). It is not a second
AEGIS constraint. Algorithm 3 and the allocation-engine figure both
set the strategy cap at 5%. There is nothing to choose.

## 6. What would be required to build it

1. A point-in-time S&P 400 membership file with `date_added` and
   `date_removed`, same convention as `data/membership/sp500.csv`.
2. A point-in-time GICS map, not today's sector of each survivor.
3. The President's approval to build it. The ML-gate override of
   November 8, 2026 does not cover AEGIS.

## 7. Results

None. Do not quote 15.41% as something this repository estimated.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against `docs/literature/chakraborty_2026_aegis.pdf`
and `research/sandbox/sandbox_strategy_aegis.py`.

Verdict: **PASS as a refusal.** The stub must keep raising. A builder
can see the paper rule and the two missing files. Do not promote.

Findings:

1. The earlier spec treated 5% and 24% as rival strategy caps. The PDF
   puts 24% on the Nasdaq-100 index rule (its equation (5)). Algorithm 3,
   the constraint list, and Figure 5 all cap the strategy at 5%. That
   misread was blocks-reimplementation: it told a builder to invent a
   choice. Closed in this spec. The code was already a refusal, so no
   book changes.
2. The annual basket, monthly Sortino weights, anchor triad, momentum
   gate, and greedy minimax fill were not in the spec. They are in
   section 5 now. Closed.
3. `Aegis.from_registry` now copies the mode dict and the nested
   ticker and params dicts before handing them to the instance (§2.6).
   Editing `obj.tickers` or `obj.params` does not change
   `AEGIS_MODE_REGISTRY`. There is no equity curve. The method still
   raises.
4. `run_daily_direct` raises whether or not a panel is passed.
   `main()` prints `fmp_report()` and then raises. Confirmed.
5. Not promoted. The November 8 ML-gate override does not cover AEGIS.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `AEGIS_MODE_REGISTRY` (`refused` only) |
| Entry | `Aegis.from_registry` copies the registry, then `run_daily_direct` raises |
| Test | `test_aegis_refuses_even_with_a_price_panel` |

The test passes a five-row SPY frame and expects `RuntimeError` whose
text contains "not implemented". `main()` prints `fmp_report()` and
then raises the same error. A green AEGIS backtest would mean the stub
was removed without the S&P 400 file. That is a failure of this spec.
