# Algorithm Strat — Distressed TAA selector (distresstaa)

**Source:** Allocate Smartly, "Investing in Distressed TAA Strategies
(Redux)," 13 July 2026.
URL: https://allocatesmartly.com/investing-in-distressed-taa-strategies-redux/
No PDF. HTML article. Read 2026-11-08.
**Code:** `research/sandbox/sandbox_strategy_distresstaa.py`
**Status:** sandbox only. Honest negative. Logged in REJECTED.md and
kept. Not promoted.

## 1. The bet

Prefer sleeves that are still near the worst drawdown they have ever
had. The score is the current drawdown divided by the worst drawdown
seen so far. Both are negative, so the ratio sits in `[0, 1]`. A ratio
near 1 means the sleeve is at its worst hole. A ratio near 0 means it
has healed. Hold up to Y sleeves whose ratio is at least X, highest
ratio first (most distressed first). The article's own tests do not
support this as a reliable improvement.

## 2. Universe

The same `FROZEN_SLEEVE_CONFIG` as eqcurve. See that spec for the eight
rows. Both files pass the dict into `build_sleeves`. The helper does
not contain a hardcoded SPY/TLT/GLD list anymore. Root strategy classes
are not imported, for the same §4.1 step 6 reason as eqcurve.

## 3. Panel contract

`run_daily_direct` loads `sleeve_price_names(self.params["sleeves"])`.
DTB3 is the cash rate, from the panel or from the FRED cache. B is the
ETF-level blend of the selected sleeves' month-end targets. Unfilled
slots are not cash. They earn the equal-weight of the sleeves that
have finished the calibration, which is the article's rule. If no
sleeve clears X, the book is that equal-weight. The headline does not
start until all eight sleeves have `calib_months` of history.

Headline, 2025-12-01 to 2026-11-06 only (the sleeves are not old enough for a longer 20-year test): runner calendar CAGR 4.45%, Sharpe 0.63, MaxDD -6.67%; 252-session CAGR 3.58%, Sharpe 0.528, same MaxDD, on 236 sessions. The earlier 3.65% was the 252-session CAGR of the drifted sleeve-return book; corrected 2026-11-09. Cached-panel re-run 2026-11-09 (232 sessions to 2026-11-02; sector closes in taa_prices.csv are stale to Nov 2): calendar CAGR 5.02%, 252-session 4.15%, same MaxDD. Versus equal-weight CAGR 4.12%, Sharpe 0.433, MaxDD -7.28% (PR-cache figures; not re-run).

`run().sleeves` is the sleeve-return panel. `main()` compares the
strategy to the equal-weight of those sleeves. The attribute used to
be missing, and `main()` raised `AttributeError`.

## 4. Signal

For each sleeve, equity is the cumulative growth of its daily returns.
Drawdown is equity over its running peak, minus 1. Worst is the running
minimum of that drawdown. Ratio is drawdown / worst, defined only when
worst is negative. Example: a -5% drawdown against a -10% worst is
0.50. The ratio at month-end t uses data through t. It does not use a
future trough. Eligible sleeves are those with ratio >= X and at least
`calib_months` month-ends of history. They are sorted by ratio
descending, and the first Y are held. Sleeves below X are not "healed
enough"; they are not distressed enough. The headline requires every
sleeve to be eligible on history before the book starts, so a short
history on GLD does not silently drop GLD and keep going.

## 5. Modes

| Mode | X | Slots | Calibration | Role |
|---|---:|---:|---:|---|
| `x50_y3_y20` | 0.50 | 3 | 240 months | Headline. The published corner. |
| `x70_y3_y20` | 0.70 | 3 | 240 months | Stricter distance. Not the headline. |
| `x50_y3_m60` | 0.50 | 3 | 60 months | Labeled sensitivity. Not the 20-year protocol. |

Headline 20-year gate, decision-date ETF weights: 252-session CAGR 3.58%, Sharpe 0.528, MaxDD -6.67% on 236 sessions (2025-12-01 to 2026-11-06). The runner's calendar-year print on that short path is CAGR 4.45%, Sharpe 0.63, same MaxDD. The earlier 3.65% was the 252-session CAGR of the drifted sleeve-return book. 4.91% is not the headline x50 daily-path figure under either annualization; it reproduces exactly as the x70 mode's monthly-marks calendar CAGR on the cached panel (2026-11-09 re-run). The 60-month sensitivity is CAGR 6.50%, Sharpe 0.872, MaxDD -14.37%, still behind equal weight. No PDF.
X and Y were frozen from the article before the run. They were not
searched.

## 6. Portfolio

Selected sleeves share `k/Y` of the book. The other `(Y-k)/Y` stays in
the equal-weight of eligible sleeves. Decision at month-end t,
forward-filled, runner shifts once.

## 7. Results

| Book | Window | CAGR | Sharpe | Max DD |
|---|---|---:|---:|---:|
| `x50_y3_y20`, runner print | 2025-12-01 to 2026-11-06, n=236 | 4.45% | 0.63 | -6.67% |
| same path, 252-session | same | 3.58% | 0.53 | -6.67% |
| earlier sleeve-return book, 252-session | same short window | 3.65% | 0.54 | -6.64% |
| `x50_y3_m60` | 2010-12-01 to 2026-11-06 | 6.50% | 0.87 | -14.37% |
| equal weight, that longer window | same | about 9% | higher | about -16% |

The 20-year gate leaves 236 sessions because the sleeves themselves
only have a long history once GLD exists. On that window the runner's
calendar-year CAGR (4.45%) and the 252-session CAGR (3.58%) disagree
because the sample is shorter than a year. An outside figure of 4.91% is not the headline x50 daily-path figure under either annualization; it reproduces exactly as the x70 mode's monthly-marks calendar CAGR on the cached panel (2026-11-09 re-run). The 60-month sensitivity loses to equal weight.
No published CAGR. Verdict: the source's negative result stands.

## 8. Deviations

D1 Substitute panel. D2 Cash is lagged DTB3. D3 The executed weights
are month-end targets. The distress score still uses the drifted sleeve
equity. D4 The book does not start on a subset of sleeves.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against
`docs/literature/allocatesmartly_2026_distresstaa/source.md` (HTML; no
PDF) and `research/sandbox/sandbox_strategy_distresstaa.py`, including
`FROZEN_SLEEVE_CONFIG`.

Verdict: **PASS** after correcting the score's direction. Honest
negative. Kept, and logged in REJECTED.md. Do not promote.

Findings:

1. Section 1 said a high score means the sleeve has healed. The
   article's example (-5% versus a -10% worst is 50%) and the words
   "most distressed first" mean the opposite: ratio near 1 is still
   at the worst hole. The code sorts `ratio >= X` descending. The
   spec was blocks-reimplementation. The code was not a bug. The spec
   and the paper-map sentence are corrected. No equity curve moves.
2. Mode table matches the registry: `x50_y3_y20`, `x70_y3_y20`,
   `x50_y3_m60`. Universe is the eight frozen sleeves, not a hardcoded
   list inside `build_sleeves`. Confirmed.
3. Unfilled slots are the equal-weight of eligible sleeves' month-end
   targets, not cash. The book does not start until every sleeve has
   `calib_months` month-ends. Decision at month-end t is forward-filled
   and the runner shifts once. Confirmed in `decision_weights`.
4. The score uses drifted sleeve equity. The held weights are the
   month-end targets, not a second intra-month drift. D3 already said
   this. Confirmed.
5. `from_registry` copies the mode dict and the nested params and
   tickers dicts. The sleeves dict inside params is still the shared
   `FROZEN_SLEEVE_CONFIG` object. A caller who mutates a sleeve spec
   would change later runs. Nice-to-have. Not edited: the requested
   copy fix is AEGIS, and a deepcopy here is not required to keep
   today's results.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `DISTRESSTAA_MODE_REGISTRY` (three modes) |
| Score | `_ratios` |
| Book | `decision_weights` |
| Entry | `DistressTAA.run_daily_direct` |
| Test | `test_distresstaa_and_eqcurve_main_expose_sleeves` |

The headline will not start until every sleeve has 240 months of
history. On the real cache that is 2025-12-01. `main()` compares the
strategy to `res.sleeves` on those dates. The attribute is set even
when the calibration has not finished, so a short panel does not raise
`AttributeError`.
