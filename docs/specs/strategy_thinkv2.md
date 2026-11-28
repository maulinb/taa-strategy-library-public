# Implementation Spec — Thinking Selectors v2 (meta-selector over a TAA strategy pool)

**File:** `strategy_thinkv2.py` (class `ThinkingV2`)
**Registry constant:** `MODE_PARAMS` → `MODE_REGISTRY = {k: ThinkingV2 for k in MODE_PARAMS}` (4 modes).
**Source:** original research / simplified reconstructions — labeled reconstructions of
Hodges et al. (2017, JPM), Jacobs Levy (2017) factor-timing catalog, FactSet (2026)
Timing Signal Composites, Ang et al. (2017, FAJ). Not verified replications.
**Replication status:** original research.
**Spec scope:** the four selector modes in `MODE_PARAMS`. The strategy is a
**meta-selector over a fixed pool of 3 TAA strategies**, not a direct price-based
allocator: it imports `strategy_adaptive` (2 modes) and `strategy_dmbear` (1 mode),
replays their daily weights through the runner's `B.shift(1)` execution convention,
and picks which pool member(s) to hold for the next month.

## 1. Modes

| Mode | Selector logic | Feature tickers (MODE_PARAMS) |
|---|---|---|
| `overlap_penalty` | Pick best trailing-6m Sharpe; add 1 more maximizing `Sharpe − 0.5 × max cosine holdings-overlap` with the selected | SPY, TLT, BIL, GLD, QQQ |
| `hodges_ang` | Per-pool-member Ridge(1.0) regressions on 4 macro predictors, walk-forward; hold the max predicted next-month return | SPY, TLT, BIL, GLD, HYG, IEF |
| `two_level` | Level 1: macro regime (expansion/contraction) → Level 2: regime selects strategy family (trend/defensive) → Level 3: best trailing-6m Sharpe inside family | SPY, TLT, BIL, GLD |
| `factor_diversity` | Rolling 36m correlation of pool members; hold the 2 least-correlated (most diverse) at 50/50 | SPY, QQQ, TLT, GLD, BIL |

**Strategy pool (fixed, module-level `STRATEGY_POOL`):**
`strategy_adaptive` mode `adapt_lookback` ("Adapt Lookback", family `trend`),
`strategy_adaptive` mode `adapt_volregime` ("Adapt VolRegime", family `trend`),
`strategy_dmbear` mode `dm_bear_dynamic` ("DM Bear", family `defensive`).

## 2. Tickers and roles (per mode, from `MODE_PARAMS`)

| Mode | tickers | roles (per-algorithm) |
|---|---|---|
| `overlap_penalty` | SPY, TLT, BIL, GLD, QQQ | equity=SPY, longbond=TLT, credit_risky=None, credit_safe=None, gold=GLD |
| `hodges_ang` | SPY, TLT, BIL, GLD, HYG, IEF | equity=SPY, longbond=TLT, credit_risky=HYG, credit_safe=IEF, gold=GLD |
| `two_level` | SPY, TLT, BIL, GLD | equity=SPY, longbond=TLT, credit_risky=None, credit_safe=None, gold=GLD |
| `factor_diversity` | SPY, QQQ, TLT, GLD, BIL | equity=SPY, longbond=TLT, credit_risky=None, credit_safe=None, gold=GLD |

The class also exposes synthetic result columns `"META"` (`X_meta`, `B_meta`) —
these are the selector's own daily return/weight series, NOT Meta Platforms stock.
`DATA_SOURCES["yahoo"]` lists `["BIL","GLD","HYG","IEF","META","QQQ","SPY","TLT"]`
(see §9 ambiguity: the `"META"` entry collides with the synthetic column name).

## 3. Data inputs and point-in-time timing

- **Pool data (`_get_strategy_data`):** each pool member is constructed via
  `importlib.import_module(mod_name)` → `mod.MODE_REGISTRY[mode_name]` →
  `algo_class.from_registry(mode_name)`, then `algo.run_daily_direct(px)` is
  called with the **UNFILTERED price frame** the runner passed in (deliberate:
  pool strategies select their own tickers internally; filtering to this mode's
  tickers silently dropped pool members — fixed 2026-10-13).
  Portfolio return of a pool member = `(res.B.shift(1).fillna(0.0) * (res.X - 1)).sum(axis=1)`
  (runner convention: B holds decision-date weights; one `shift(1)` applies
  next-day execution — reading `res.B` unshifted was a same-day lookahead, fixed
  2026-10-13).
- **Monthly pool returns:** `(1 + port_rets).resample("ME").prod() - 1` per label.
- **Holdings (overlap_penalty only):** `res.B` filtered to rows with any non-NaN,
  resampled to month-end `last`.
- **Feature panel (`px`):** this mode's tickers from the input panel, `dropna(how="all")`.
- **Lookback windows (trading days, on `px`):** hodges_ang features need index ≥ 756
  (~3 years); two_level needs index ≥ 60; factor_diversity needs 36 months of pool
  returns; overlap_penalty needs 6 months of pool returns for Sharpe (equal
  Sharpes → deterministic `idxmax` fallback before that).

## 4. Selector computation (per month-end `dt` at position `pos` in the monthly index)

All four selectors decide at month-end `pos` and earn the return of month `pos+1`
(the NEXT month — fixed 2026-10-10; previously they earned the current month's
return, a one-month execution lookahead). The loop breaks at the last month of
the sample (no next month to hold).

**overlap_penalty:**
1. Sharpe per pool label over the prior 6 months: `mean/std` of monthly returns;
   if `pos < 6`, all Sharpes = 1.0.
2. Holdings: for each label, the last month-end holding vector ≤ `dt`, weights > 0.01.
3. Greedy pick: best Sharpe first; then one more maximizing
   `Sharpe[cand] − 0.5 × max_cosine_overlap(cand, selected)`, where overlap is the
   cosine similarity of the two holding vectors over the intersection of their
   nonzero columns (`np.dot(v1,v2)/(‖v1‖‖v2‖+1e-12)`; 0 if no common columns).
4. Equal-weight the 2 selected (total 2).

**hodges_ang:**
1. Features (roles, never literals): TERM = 6m momentum of `longbond` (TLT);
   credit = 6m momentum of `credit_risky` (HYG) − 6m momentum of `credit_safe` (IEF);
   valuation = −(3yr equity return); momentum = 6m equity return.
   Skip the month if any feature is NaN (NaN guard — skips pre-2007 HYG/IEF months).
2. Targets: each pool member's NEXT-month return.
3. Walk-forward: at month `t` (valid-position index), if `t < 24` → equal-weight pool.
   Else: `StandardScaler` fit on `X[:t]` only; per label `Ridge(alpha=1.0)` fit on
   train pairs with ≥ 12 non-NaN targets; hold the label with max predicted return.
   If no label has enough data → equal-weight pool.

**two_level:**
1. If index < 60 → equal-weight pool.
2. Regime: `SPY > 200d SMA` AND `20d vol ≤ 60d vol` → expansion → family `trend`
   (Adapt Lookback, Adapt VolRegime); else contraction → family `defensive` (DM Bear).
   Empty family → all labels.
3. Pick best trailing-6m Sharpe inside the family (`family_labels[0]` if `pos < 6`);
   hold 100% of it for the next month.

**factor_diversity:**
1. If `pos < 36` → equal-weight pool.
2. Else: 36-month rolling correlation matrix of pool monthly returns; find the pair
   with the lowest correlation; hold that pair 50/50 for the next month.

## 5. Monthly-to-daily attribution

`_monthly_to_daily`: each month-end return `port_rets[dt]` is spread geometrically
over the trading days `(prev_dt, dt]` — `daily_r = (1 + mret)^(1/n_days) − 1`
(fixed 2026-10-10; the old mapping spread returns over overlapping
`(start-of-month(dt), end-of-next-month]` windows).
`X_meta = (1 + daily_rets).to_frame("META")`, `B_meta = 1.0` on all days.

## 6. Tie-breaking and edge rules (normative)

| Decision | Rule |
|---|---|
| overlap_penalty Sharpe ties (early months) | `idxmax` → first label in pool order |
| Cosine overlap with no common holdings | 0.0 (no penalty) |
| hodges_ang feature NaN (or `idx < 756` warmup) | skip month — the skipped month's successor keeps the `port_rets` default of `0.0` (earns 0%, NOT pool mean; no attribution is written) |
| hodges_ang insufficient train data (first 24 *valid* train positions) | equal-weight pool mean |
| two_level early (`idx < 60`) / `pos < 6` | equal-weight pool / first family label |
| factor_diversity early (`pos < 36`) | equal-weight pool mean |
| QQQ-vs-SPY ties | n/a (not used here) |

## 7. Warmup, validity, and start of track record

- Effective warmup per mode: `hodges_ang` ~3 years of daily data + 24 valid train
  months (≈ 2014+ on a 2010 start); `two_level` 60 trading days; `factor_diversity`
  36 months of pool returns; `overlap_penalty` 6 months (with equal-Sharpe fallback).
  For `hodges_ang`: months skipped by the `idx < 756` warmup or the NaN feature
  guard earn 0% — `port_rets` is initialized to `0.0` and attribution is written
  only for successors of valid positions. Only the first 24 valid train positions
  (post-warmup) fall back to equal-weight pool mean; from the 25th valid train
  month the Ridge-selected strategy is held. The other modes fall back to
  equal-weight pool before their data requirements are met — they emit weights,
  not zeros (no zero-fill convention applies to them).
- The pool members' own warmups (their `min_history_*`) apply inside
  `run_daily_direct(px)`; a pool member that raises is **silently dropped with a
  printed warning** — the pool can shrink below 3 without an error (see §9).
- **Panel contract:** no `prepare_panel` override → runner default panel. The outer
  class passes the runner's panel through mostly unfiltered to the pool strategies
  (fixed 2026-10-13); the mode's own feature tickers are read with `dropna(how="all")`.

## 8. Rebalance schedule and execution timing

- **Rebalance:** monthly. The selector is recomputed at every month-end; the chosen
  pool holding is earned over the next month.
- **No lookahead:** pool members read at `B.shift(1)`; the selector's choice earns
  the NEXT month's pool return; daily attribution maps each month's return onto
  the days it was earned in.

## 9. Reference results (for validation, not for fitting)

**Withdrawn in the docstring — do not quote.** The docstring's Oct-10-2026 numbers
(overlap_penalty 9.08%/1.01/−15.52%, hodges_ang 6.62%/0.69/−22.51% (2010+),
two_level 7.00%/0.71/−20.20%, factor_diversity 9.08%/1.01/−15.52%) are explicitly
WITHDRAWN: the Oct-13-2026 fix changed pool execution to the runner's `B.shift(1)`
convention on the unfiltered price frame, and the re-run is pending. Re-run before
quoting any figures. Paper map: `data/paper_algorithm_map.csv`; full library run:
`data/final_summary_report.csv`.

## 10. Known deviations / ambiguity flags

1. **`"META"` ticker collision:** `DATA_SOURCES["yahoo"]` includes `"META"`, and the
   result columns are also named `"META"` (a synthetic meta-column, not Meta
   Platforms). The yahoo entry appears to be a leftover / name collision — no mode
   uses the META stock. The runner would download the real META stock price
   unnecessarily. Flag for cleanup.
2. **Degenerate pool:** the docstring notes `overlap_penalty` and `factor_diversity`
   produce byte-identical curves with the current 3-strategy pool (both degenerate
   to a static 50/50 of the same pair). Minimum useful pool is 4+ diverse strategies.
3. **Silent pool shrinkage:** `_get_strategy_data` catches exceptions per pool member
   and continues — if a pool strategy breaks, the selector quietly runs on a smaller
   pool (print warning only).
4. **`hodges_ang` ST/LT simplification:** not applicable (no tax logic here), but the
   TERM/credit proxies use fixed 6m windows and the code reads tickers via roles —
   credit features are 0 when the mode lacks HYG/IEF (only `hodges_ang` has them).
5. This is **original research** — do not present as a verified replication of
   Hodges/Ang/FactSet.

## 11. Pseudocode

```
INPUT: daily price panel P (runner panel)
for each pool (module, mode, label):
    algo = importlib(mod).MODE_REGISTRY[mode].from_registry(mode)
    res = algo.run_daily_direct(P)          # unfiltered frame
    pool_rets[label] = monthly((B.shift(1).fillna(0)*(X-1)).sum(axis=1))
    holdings[label] = month-end last of res.B (rows with any non-NaN)
for pos, dt in enumerate(monthly index):
    if pos+1 >= len: break
    nxt = index[pos+1]
    port_rets[nxt] = SELECTOR(mode, dt, pos)   # §4 — earns NEXT month
daily = geometric split of each port_rets[dt] over trading days (prev_dt, dt]
X_meta = (1+daily).to_frame("META"); B_meta = 1.0
```

**Maintenance:** logic/threshold/universe/rebalance/data changes → update the
docstring's SOURCE / ALGORITHM INTUITION / PAPER-UNIQUE ITEMS / DRAWDOWN ANATOMY /
WHERE TO FIND RESULTS sections per the file's maintenance note.
