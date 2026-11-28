# Modern Family (MarketGauge) — implementation spec

Sandbox file: `research/sandbox/sandbox_strategy_modernfamily.py`
(`ModernFamily(Algo)`; LABELED RECONSTRUCTION of Mish Schneider's
MarketGauge framework; PARTIAL by construction — HOLD; not promoted.)
Build report: `goals/full-strategy-library-run-and-ranked-results/
hidden_files/modernfamily_build_2026-11-24.md` (phase distribution,
regime agreement, grades). Sources: `docs/literature/web/marketgauge/`
(source.md + paper-page.md, captured 2026-11-24).

## 1. Data

- Panel members + traded legs from `data/taa_prices.csv` (Yahoo
  adjusted closes): IWM, XRT, IYT, SMH, SPY, BIL. Truncated to
  LAST_CLOSE = 2026-11-19.
- KRE and IBB are NOT in the panel. They come from
  `research/sandbox/data/modernfamily_members_daily.csv` (Yahoo
  adjusted closes; KRE from 2006-06-22, IBB from 2001-02-12), built
  by `research/sandbox/pull_modernfamily_members.py`. Missing cache
  ⇒ `RuntimeError` naming the builder (data-cache convention).
- Panel calendar convention (as in sandbox_strategy_vermeulen.py):
  drop all-NaN rows, forward-fill the rest; the cache is joined onto
  the same calendar with leading NaNs preserved — a member neither
  trades nor phases before its own history exists.

## 2. The phase engine (published part)

Per member, daily, on adjusted closes. s50 = 50-session SMA,
s200 = 200-session SMA (the glossary's SMA definition). The six
MarketGauge glossary configurations, implemented literally with
strict inequalities as published ("over"/"under"); an exact tie
falls to the lower cell:

| stack | price | phase |
|---|---|---|
| s50 > s200 | > s50 | bullish |
| s50 > s200 | < s50, > s200 | warning |
| s50 > s200 | < s200 | distribution |
| s50 < s200 | < s50 | bearish |
| s50 < s200 | > s50, < s200 | recovery |
| s50 < s200 | > s200 | accumulation |

No phase until a member has 200 sessions (rolling SMA undefined).
Slopes are NOT used: the glossary's per-phase definitions carry no
slope test and no slope threshold is published anywhere (slope
language in the tutorials is narrative only). Naming: glossary
names; Better System Trader's exposition of the same configurations
calls warning "Caution", recovery "Warning", accumulation
"Recovery" — configurations agree, names differ.

## 3. Our mechanizations (NOT published; pre-registered, not tuned)

- Phase scores: bullish 1.00, accumulation 0.75, recovery 0.75,
  warning 0.50, distribution 0.25, bearish 0.00.
- Aggregate phase = equal-weight mean of member scores over members
  with a computable phase; tradable only once >= 4 of 6 members are
  computable. (Both modes start 2007-05-30, set by BIL's inception —
  the family itself is computable from ~2007-04.)
- Evaluation daily, next-close execution (weights decided at t are
  returned shifted, applied from t+1), gross of costs.
- Cousin Crypto (a named current member) excluded: no price history
  before 2014, no leg in these modes.

### mf_phase_spy
B = {SPY: aggregate score, BIL: 1 − aggregate score}, daily.

### mf_family_eq
Members not in a bearish phase are held at equal weight
1 / (count of non-bearish members), renormalized daily; BIL is held
only on days when every computable member is bearish (weight 1.0)
— i.e. the bearish members' share is redistributed to the survivors,
not parked. (The alternative slot reading — each non-bearish member
at 1/6 with the bearish share in BIL — was computed for the build
report only: 8.35% / 0.48 / −44.47%; it is NOT a registered mode.)

## 4. Grading convention (build report)

Window: the modes' full live span, 2007-05-30 → 2026-11-19 (no
shorter "published window" exists — there is nothing to match).
Grades are the canonical `taa_common.metrics.perf_stats` on the
file's own equity (next-close execution, gross). SPY buy-and-hold
is graded on the identical window from the same panel. Validation
is descriptive by construction: phase distribution, aggregate-score
agreement with the 2008 / 2020 / 2022 regimes, episode returns.
There is no published track record for a phase-driven model, so no
ours-vs-published gap can be stated; the verdict is PARTIAL by
construction. Evidence that would upgrade it: published phase
thresholds (a slope rule), a published daily phase history for the
family to match the engine against, or a published phase->position
mapping.

## 5. Maintenance

Changing the family, the phase rule, the scores, the aggregation,
the min-members rule, or the data sources requires updating this
spec and the file docstring, and re-issuing the build report's
grades. If MarketGauge ever publishes slope thresholds or a phase
history, the reconstruction status must be re-graded against them.
