# Algorithm Strat — Correlation Acceleration (corraccel)

**Source:** David Mesicek, Quantpedia, 6 November 2026.
URL: https://quantpedia.com/correlation-acceleration-detecting-market-stress-through-rising-etf-correlations/
No PDF. The article is HTML. Read 2026-11-08.
**Code:** `strategy_corraccel.py`
**Paper map:** `data/paper_algorithm_map.csv` (search corraccel).
**Status:** promoted 2026-11-10. Algorithm unchanged from the sandbox file.
Frozen headline threshold X=1.15. Independent review below still stands;
promotion did not change the signal, the universe, or the execution lag.

## 1. The bet

When the average pairwise correlation of the nine Select Sector SPDRs
rises faster than its own slower window, the next session of SPY is
hedged. The article's identity is `combined = SPY + strategy`, and the
strategy return is 0 or `-SPY`. Flat therefore earns 0 in the headline,
not T-bills.

## 2. Universe

Signal names, from the mode registry: XLB, XLE, XLF, XLI, XLK, XLP, XLU,
XLV, XLY. Position: SPY. `overlay_x115_bil` also holds BIL on hedge days.
The load uses `self.tickers`. The weight frame writes the literals
`SPY` and, in the BIL mode, `BIL`. Those strings equal the registry
values. No other ticker is read. A missing sector column raises
`KeyError` from the column selection, before a book is built.

## 3. Panel contract

`run_daily_direct(prices_daily)` uses the supplied frame when it is not
`None`. Otherwise it calls `ensure_cache("litscan_20261108_prices.csv")`
and loads the names on `self.tickers`.

Required columns for the headline: the nine sectors and SPY. BIL only
when the mode's flat rule is `bil`. Missing columns raise. Warmup rows
stay NaN until both correlation windows exist. A False during warmup is
not written, because that would look like "hold SPY".

X is `P_t / P_{t-1}` on the columns of B. B is the weight decided at
the close of t. The runner shifts once.

## 4. Signal

Daily simple returns of the nine sectors. corr20 is the mean of the 36
upper-triangle 20-day Pearson correlations. corr60 is the same on 60
days. At the close of t the hedge is on when `corr20 > X * corr60`.
If corr60 is negative the inequality is applied as written. There is no
sign filter. The threshold is not estimated inside the backtest.

## 5. Portfolio and modes

| Mode | X | Kind | Flat | Role |
|---|---:|---|---|---|
| `overlay_x115` | 1.15 | overlay | 0 | Headline. SPY weight 1, or 0 when hedged. |
| `overlay_x112` | 1.12 | overlay | 0 | Low edge of the article's 1.12–1.25 region. |
| `standalone_x115` | 1.15 | standalone | 0 | Diagnostic short: weight -1 or 0. Not the hedge. |
| `overlay_x115_bil` | 1.15 | overlay | BIL | Labeled variant. Flat earns BIL. |

X=1.15 was frozen before the run as the midpoint of 1.12–1.25. It is
not the article's best cumulative cell (1.17 and 1.19). The weight is
never below -1. A multi-day hedge is a sequence of one-day positions,
not a stacked short. No costs. No borrow fee on the standalone short.

## 6. Execution

Convention A. The signal at close t is the SPY weight on row t of B.
The runner's `B.shift(1)` earns it on t+1. There is no second shift.

## 7. Results

Yahoo adjusted closes, 1999-03-23 to 2026-11-06, n=6951. 252-session
stats on the runner formula. FMP fills: none.

| Book | CAGR | Vol | Sharpe | Max DD |
|---|---:|---:|---:|---:|
| Overlay X=1.15 | 9.08% | 17.38% | 0.587 | -38.12% |
| Published X=1.15 | dates unstated | 17.17% | 0.58 | -39.44% |
| SPY, same dates | 8.35% | 19.19% | 0.514 | -55.19% |
| Published SPY | dates unstated | 18.94% | 0.52 | -55.08% |

Verdict on the frozen cell: match on Sharpe, volatility, and max
drawdown. Cumulative wealth is not compared because the article does
not state the sample dates.

## 8. What this is not

`strategy_correlation.py` ranks a multi-asset book by trailing
correlation (Varadi minimum correlation, Roncalli equal risk
contribution, Choueifaty maximum diversification) and holds the
low-correlation names. `strategy_corrregime.py` gates a whole book on
the average pairwise correlation of equities: systemic above 0.85 goes
to BIL, calm below 0.55 rotates sectors, otherwise 60/40. This file is
a one-day SPY overlay on a 20-versus-60 sector-correlation ratio.
Different papers, different portfolios. Not folded.

## 9. Deviations

D1 Yahoo adjusted closes versus the article's EODHD feed. D2 Sample
dates are not in the article; ours starts when all nine sectors have a
finite 60-day correlation. D3 Headline flat earns 0, matching the
published identity. D4 No borrow fee. D5 No costs. D6 Negative corr60
is not filtered.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against
`docs/literature/mesicek_2026_corraccel/source.md` (the HTML article;
no PDF was obtainable) and
`strategy_corraccel.py` (the sandbox path at review time).

Verdict: **PASS.** Mode table, nine-sector universe, 20-versus-60
mean pairwise correlation, same-day decision weight, and the single
runner shift match the code and the article.

Promotion (2026-11-10): approved. The file moved to the repo root.
The signal, X=1.15 freeze, universe, and Convention A lag were not changed.

Findings:

1. The implementation map said a missing sector raised `RuntimeError`
   from `algo_result_from_weights`. `signals` indexes the nine names
   first and raises `KeyError`. Corrected. Nice-to-have.
2. Weight columns are the literals `SPY` and `BIL`. They equal the
   registry values. The load uses `self.tickers`. Not in the ticker
   pass this review was asked to make. Nice-to-have. No result change.
3. `corr20 > X * corr60` is applied when corr60 is negative. The
   article does not add a sign filter. The spec already says so.
4. Headline flat earns 0, matching `combined = SPY + strategy` with
   strategy in `{0, -SPY}`. The BIL mode is labeled and is not the
   headline. Confirmed in `decision_weights`.
5. The 9.08% / 0.587 / -38.12% row is `perf` (252-session CAGR) on
   the runner return, not `compute_stats`. The spec says 252-session.
   Confirmed by reading `perf` and `main`. No cache was rerun.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `CORRACCEL_MODE_REGISTRY` |
| Signal | `signals`, `_pair_mean` |
| Decision weights | `decision_weights` |
| Entry | `CorrAccel.run_daily_direct` |
| Cache | `data/litscan_20261108_prices.csv` via `ensure_cache` |
| Test | `tests/test_corraccel.py` and `tests/test_litscan_20261108.py::test_corraccel_weight_is_the_same_day_signal` |

A hedge signal of 1 on date t sets `B.loc[t, "SPY"]` to 0 on that same
row. The test builds 120 synthetic sessions and checks that equality.
If a future edit shifts B inside `run_daily_direct`, the test fails.
A missing sector column raises `KeyError` in `signals` when the nine
names are selected. `main()` prints `fmp_report()`. On the Yahoo cache
that dict is empty.
