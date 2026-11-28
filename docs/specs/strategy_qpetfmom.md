# strategy_qpetfmom — ETF Asset Momentum with Selective Hedge (Pauchlyová / Quantpedia, Dec 2024)

Builder-grade implementation spec. Source of truth for the code:
`strategy_qpetfmom.py` (root). Sandbox original (record):
`research/sandbox/sandbox_strategy_qpetfmom.py`.

## 1. Source

- **Site / author:** Margaréta Pauchlyová (Quant Analyst, Quantpedia),
  "Refining ETF Asset Momentum Strategy", Dec 2024.
- **URL:** https://quantpedia.com/refining-etf-asset-momentum-strategy/
- **Replication status:** RULE REPLICATION of a practitioner blog post's
  final strategy (its Table 10 / Figure 10, 30% short leg). The post is
  not peer-reviewed; it builds on Du & Vojtko (2023), Vojtko &
  Pauchlyová (2024) and Beluská & Vojtko (2024), all Quantpedia.
- **Validation verdict:** VALIDATED with documented gaps — paper-window
  CAGR within +0.16pp and Sharpe within 0.01 of the paper; vol ~1.6pp
  hotter and MaxDD ~5.2pp deeper (see §9). Deviations A1–A6 are in the
  file docstring's SOURCE section and summarized in §5/§6 below.
- **Double-lag fix (pre-promotion, required):** the sandbox build
  originally stamped month-end weights on the NEXT trading day and then
  shifted again (T+2 in effect). Recalibration Batch D1a (commit
  `69594a9`, 2026-10-22) fixed it to a single T+1 lag; the promotion
  was gated on that fix landing first. Before → after in §9.
- **Promotion:** 2026-10-22 at Maulin's direction. Promotion changes
  were plumbing only (ensure_cache + SELF_LOADING/DATA_SOURCES,
  per-mode tickers dicts, from_registry `.copy()`, datetime64[ns]
  normalization, month-end label conversion §5.1 with exact-equivalence
  verification, runner encoding §8). No rule changes.

## 2. Modes

| Mode | Short leg | Meaning |
|---|---|---|
| `qpetfmom_hedge` | ON — worst ETF shorted at −30% while the correlation filter fires | Headline: the post's final Table-10 strategy. |
| `qpetfmom_longonly` | OFF — short leg clipped away, filter still computed for diagnostics | Comparison mode: measures what the selective hedge adds. |

Registry: `QPETFMOM_MODE_REGISTRY` in `strategy_qpetfmom.py`, aliased
as `MODE_REGISTRY`. Modes are never collapsed: each mode is its own
row everywhere.

### Per-mode parameters — `qpetfmom_hedge`

| Parameter | Value |
|---|---|
| short_leg | True |
| universe (tickers.universe) | SPY IWM EFA EEM IYR QQQ LQD IEF TIP GLD USO DBC FXE |
| mom_periods | (3, 6, 9, 12) months, composite = mean of the four total returns |
| long_n | 4 (top-4 by score, equal weight 0.25 each) |
| short_w | 0.30 (single worst ETF, −0.30) |
| corr_fast / corr_slow | 20 / 250 trading days |
| corr_min_periods | 90% of each window, pairwise-complete |
| borrow_rate | 0.01 per year on short notional, pro-rated daily (÷252) |
| cost | 0.001 per unit of turnover |
| rebalance | monthly, month-end signal, T+1 execution |
| warmup gate | signal only when all 13 scores valid AND ≥ 251 daily returns AND signal date ≥ panel day 255 (0-based) |

### Per-mode parameters — `qpetfmom_longonly`

Identical to `qpetfmom_hedge` except:

| Parameter | Value |
|---|---|
| short_leg | False (target weights clipped at 0 after signal construction; borrow is therefore always 0; the turnover cost still applies) |

## 3. Universe and ticker roles

Fixed 13-ETF multi-asset universe (per-mode `tickers = {"universe":
[...]}` in the registry; per-algorithm ticker-role convention — the
Algo logic reads the module-level `UNIVERSE`, which the registry
mirrors):

| Role | Members |
|---|---|
| universe — stocks | SPY, IWM, EFA, EEM, IYR, QQQ |
| universe — bonds | LQD, IEF, TIP |
| universe — commodities | GLD, USO, DBC |
| universe — currency | FXE |

The universe is the post's fixed list (not point-in-time; all 13
ETFs exist for the whole live window — the binding inception is USO,
2006-04-10, which is also the paper's window start). There is no cash
ticker: when the filter is off, the would-be 30% short weight is
simply uninvested (0 return).

## 4. Data

- Single source: `data/taa_prices.csv` (repo price panel, daily
  adjusted closes), the 13 universe columns, read via
  `ensure_cache("taa_prices.csv")`. The cache is already registered
  in `data/ensure_cache.py` → builder `data/pull_taa_prices.py`; the
  promotion needed **no new cache or builder**.
- Panel assembly (`_load_panel`): parse `Date` + the 13 columns, sort,
  de-duplicate (first kept), normalize the index to `datetime64[ns]`,
  drop weekend rows, zeros → NaN, forward-fill (US-market holidays are
  NaN rows in the CSV; forward-filling accrues the true multi-day move
  on the next trading day — deviation A6). The panel on disk spans
  1980-01-02 → 2026-10-22; the 13 ETFs are jointly valid from
  2006-04-10.
- The strategy is `SELF_LOADING = True` with
  `DATA_SOURCES = {"csv": ["taa_prices.csv"], ...}`: the runner's
  panel is ignored; `run(price_df)` accepts and disregards its
  argument.

## 5. Signal pipeline (per month-end t)

### 5.1 Month-end bars

`me = trading_calendar.month_end(panel, "last")` — the
`resample("ME").last()` VALUES (last available close of each month)
labeled by the **last trading day present in the panel that month**
(AGENT_PROCEDURES §2.2). The sandbox used raw `resample("ME")`
calendar labels (e.g. Sunday 2008-08-31) and resolved them back to
trading days in the exec mapping; the conversion is label-only —
verified 2026-10-22: signal values, correlation series, executed
weights and equities are exactly identical between the sandbox and
root builds on current data (max abs equity diff 0.0).

A signal row is produced for every month-end bar — including the
in-progress final month, whose "month-end close" is the latest panel
close — subject to the warmup gates (§7). A signal is *executed*
only if a subsequent trading day exists in the panel (§6).

### 5.2 Momentum score

For month-end index position j (needs j ≥ 12):

```
score_i = mean over n in {3, 6, 9, 12} of ( me_i[j] / me_i[j-n] - 1 )
```

If ANY of the four lookbacks is missing for ANY ETF, the whole
month's score vector is NaN and the month is skipped (all-13-valid
gate, deviation A2). **Labeled choice A1:** the post says both
"average of returns" and "average of rankings"; we average the
RETURNS, then rank once.

### 5.3 Correlation filter

On daily simple returns `rets = panel.pct_change()` up to and
including t:

```
c_fast = mean of the 78 off-diagonal pairwise correlations of rets
         over the last 20 rows (corr min_periods = 18, pairwise-complete)
c_slow = same over the last 250 rows (min_periods = 225)
filter ON  iff  c_fast and c_slow are finite AND c_fast > c_slow
```

(The post's "ratio of 20-day to 250-day correlations > 1" phrasing is
the identical test — deviation A3.)

### 5.4 Portfolio construction

Rank all 13 ETFs by score, descending (ties: pandas
`sort_values` default order — deterministic on the score values).

- Longs: top 4, weight +0.25 each (100% gross long). Always on; the
  filter never gates the long leg.
- Short (hedge mode only, and only when the filter is ON): the single
  worst-ranked ETF at −0.30. It is distinct from the longs by
  construction (13 names, 4 + 1).
- Filter OFF: no short; the 30% is uninvested cash at 0%.
- Long-only mode: the same target matrix with negative entries
  clipped to 0 (equivalently: the short is never taken); `meta`
  still records the filter, `short_on` is reported as False.

Diagnostics per signal (`res.meta`): `short_on`, `filter`, `corr20`,
`corr250`. Measured on the validated run: 235 signals, short on in
105 (44.7%); the most-shorted names are USO (42 months), IEF (16),
EEM (12), FXE (10), GLD (9).

## 6. Execution and accounting

- **Timing (Convention A + Batch D1a fix):** the target decided at
  the signal close t is stamped at `idx[j0]`, where j0 is t's own
  position in the daily panel index (the last trading close
  at-or-before the month-end — with §5.1 labels, j0 is exactly t).
  Duplicate stamps keep the last. A signal with no subsequent
  trading day in the panel is dropped from the executed frame.
  Decision weights `Bd` = executed targets forward-filled over the
  daily index, sliced from the first non-zero row (no zero-filling
  through warmup).
- **Returns:** gross daily relatives `Xg = panel.pct_change() + 1`
  (NaN → 1.0). Executed weights `Be = Bd.shift(1)` — the single lag:
  weights decided at close d earn the return from d → d+1 (T+1).
- **Costs (our assumptions, deviation A5):**
  - turnover on day d = `Σ_i |Bd_i[d] − Bd_i[d−1]|` (first live day:
    vs 0, i.e. full entry turnover), charged `0.001 × turnover`;
  - borrow on day d = (short notional under `Be`) × `0.01 / 252`.
  - net daily return = `Σ_i Be_i (Xg_i − 1) − turnover cost − borrow`;
    equity = cumprod(1 + net return).
- **Measured cost drag (validated run):** hedge gross CAGR 10.67% vs
  net 9.78% → 0.89pp/yr all-in (avg monthly turnover ~58% + borrow);
  long-only drag 0.53pp/yr (avg monthly turnover ~41%, no borrow).
- Sharpe/vol in the file's `__main__` and this spec: daily net
  returns, std with ddof=1, × √252; CAGR from equity length at
  252 days/yr.

## 7. Panel contract / warmup

- `SELF_LOADING = True`: per `Algo.prepare_panel`'s contract the
  runner leaves self-loading strategies' panels alone, and `run()`
  ignores the passed panel entirely — the strategy needs the FULL
  untrimmed `taa_prices` history because its 250-day correlation
  window and 12-month momentum reach back from each signal date.
- Warmup gates for the first signal (all must hold): the signal date
  is at or after panel day index 255 (`CORR_SLOW + 5`); at least 251
  daily return rows precede it; the 12-month composite score is
  valid for all 13 ETFs. First live signal: **2007-04-30** (the
  paper reports from 2006-04 — the gap is deviation A2: no pre-2006
  warmup data for the USO/DBC/FXE-era tickers in our panel).
- No weights are emitted before the first signal (the result frames
  start at the first executed signal date, 2007-04-30); zero-weight
  exposure never occurs after the start — every live row holds the
  100% long book, plus the −30% short when the filter fires.

## 8. Runner encoding (both modes)

The library runner recomputes returns as
`(B.shift(1) · (X − 1)).sum(axis=1)` and has no per-day cost term, so
returning the real B/X would print the GROSS numbers in the runner —
hiding the modelled costs, which are part of the validated strategy
(0.89pp/yr for the headline mode). Both modes therefore return a
synthetic single-column encoding (precedent: `strategy_techrot.py`'s
10bp mode):

- `B` = 1.0 on a single column `"QPETFMOM"`; `X` = 1 + net daily
  return (the exact standalone net series of §6).
- The runner then reproduces the standalone net RETURNS from day 2
  onward; the equity LEVEL differs by the first day's entry cost
  (−0.1000%: standalone equity starts at 0.999 because day 1 pays
  the full 1.0-long entry turnover × 0.1%, and the runner's
  `B.shift(1)` drops that first return — also in the code comment
  in `run()`). The equity and MaxDD therefore agree, and the
  runner-encoded CAGR is identical to standalone **under the
  standalone stats convention**: the CI test asserts the
  runner-encoded CAGR and MaxDD within 0.005 of standalone for
  both modes, using the test's own stats (CAGR over n / 252;
  Sharpe = mean / std × √252). The scoped runner's **printed**
  CAGR / Sharpe differ by its stats convention — see the
  runner-stats disclosure in §9.
- Consequences, disclosed: runner tax stats for both modes are
  computed on the synthetic B and are NOT meaningful; per-name
  attribution and tax-relevant weights live in `res.weights`
  (the real decision-date weights) and `res.meta`.

## 9. Validation

Standalone `__main__` of the root file, 2026-10-22 (current caches;
identical to the post-fix sandbox run — max abs equity diff 0.0):

**Full history 2007-04-30 → 2026-10-22 (n = 5084 days, 235 signals):**

| Mode | CAGR | Vol | Sharpe | MaxDD |
|---|---|---|---|---|
| qpetfmom_hedge | 9.78% | 15.46% | 0.68 | −32.59% |
| qpetfmom_longonly | 9.73% | 14.52% | 0.71 | −37.57% |

**Paper-window slice 2007-04-30 → 2023-02-28 vs the paper
(2006-04 → 2023-02, Table 10):**

| | CAGR | Vol | Sharpe | MaxDD |
|---|---|---|---|---|
| Ours — qpetfmom_hedge | 9.52% | 15.84% | 0.65 | −32.59% |
| Ours — qpetfmom_longonly | 8.40% | 14.73% | 0.62 | −37.57% |
| Paper — final 30% strategy | 9.36% | 14.25% | 0.66 | −27.37% |

CAGR +0.16pp, Sharpe −0.01 vs the paper — essentially on target.
Vol runs ~1.6pp hotter and MaxDD ~5.2pp deeper: the window is 11
months shorter at the front (A2 — the paper's book had ~13 months
of pre-crash build-up softening its peak-to-trough), plus our stated
costs (A5) and T+1 execution (A4). The directional claims replicate:
hedge beats long-only (+1.12pp CAGR, +0.03 Sharpe on the paper
window; MaxDD 5.0pp shallower full-period), the filter fires
selectively (105/235 = 44.7% of months), and the corr20/corr250 gap
widens in stress (month-end samples, Oct–Dec 2008: 0.30–0.35 vs
0.22–0.26, from 0.02–0.09 vs 0.11–0.13 in Jun–Aug 2008).

**Double-lag fix, before → after** (recalibration Batch D1a,
2026-10-22, standalone): hedge full 9.46%/0.66/−33.62% →
9.78%/0.68/−32.59%; hedge paper-window 8.99%/0.62/−33.62% →
9.52%/0.65/−32.59%
(Sharpe gap to the paper closed from 0.04 to 0.01); long-only full
8.96%/0.66/−37.53% → 9.73%/0.71/−37.57%. No verdict flipped — a pure
timing correction.

**Library runner (scoped run, 2026-10-22):**
`data/final_summary_report.strategy_qpetfmom.csv` prints
qpetfmom_hedge 10.15% CAGR / 0.66 Sharpe and qpetfmom_longonly
10.10% / 0.70, vs the standalone net figures above (9.78% / 0.68
and 9.73% / 0.71), from the **same net equity** — MaxDD is
identical (−32.59% / −37.57%). The CAGR gap vs standalone
(9.78% / 9.73%) is purely the annualization convention:
`run_all_strategies.py` delegates to
`utils_plotting.compute_stats`, which annualizes CAGR over
calendar years ((last − first).days / 365.25) and sets
Sharpe = CAGR / vol, whereas the standalone stats annualize over
n / 252 and use Sharpe = mean / std × √252. The §8 encoding is
asserted in `tests/test_qpetfmom.py` to reproduce the standalone
net CAGR / MaxDD within 0.005 for both modes under the standalone
stats convention (identical equity and MaxDD); the runner's
printed CAGR differs by the calendar-annualization convention
above.

## 10. Drawdown anatomy (observed, root run 2026-10-22, hedge mode)

- **2008 GFC (worst):** peak 2008-07-14 → trough 2008-11-04,
  −32.59%; recovery 2010-03-10. The filter was OFF for the
  2008-06/07/08 signals (corr20 0.02–0.09 < corr250 0.11–0.13), so
  the first leg bled unhedged; it switched on at 2008-09-30 and the
  short cushioned the rest — calendar-2008 +3.9% hedged vs −8.7%
  long-only (long-only episode: −37.57%, trough 2008-10-27,
  recovery 2010-04-14). Lesson: the filter reacts after stress
  arrives; it cannot pre-position.
- **2018-10 → 2020-04:** peak 2018-10-03 → trough 2020-04-03,
  −25.20%; recovery 2020-04-27. Q4-2018 + COVID as one
  peak-to-trough episode; the hedge added nothing here (long-only
  −24.90%) — the short's timing missed COVID.
- **2022 rate shock:** peak 2022-06-08 → trough 2023-03-15,
  −19.60%; recovery only 2025-09-03. Calendar-2022 ~flat (−0.3%)
  but a deep, slow path — shallow-but-long is the modern failure
  mode.
- Paper context [reported by source]: MaxDD −27.37% over
  2006-04 → 2023-02 (Table 10).

## 11. Maintenance

Modifying this strategy's logic, thresholds, universe, rebalance
cadence, cost/borrow handling or data sources MUST update, in the
same change: this spec (§§2–9), the file's 7-section docstring, the
CI test if any asserted number moves, and the paper-map rows'
`results_comparison` if the validation story changes. Stale docs are
worse than no docs — mark "needs review" rather than leaving wrong
numbers.
