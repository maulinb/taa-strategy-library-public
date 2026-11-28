# Implementation Spec — Attribution-Aware Strategy Selector (original research)

**File:** `strategy_attribselect.py` (class `AttributionSelector`)
**Source:** Original research (Oct 2026) — attribution-aware meta-learner: selects
among a pool of library strategies by regime-conditional attribution (high/low-vol
Sharpe, bull/bear behavior, beta) matched to the current vol/trend regime.
**Replication status:** original research (unmapped).
**Spec scope:** the single mode `attrib_select` in `MODE_PARAMS` (`MODE_REGISTRY`
maps mode name → the `AttributionSelector` class; `from_registry` reads parameters
from `MODE_PARAMS`).

## 1. Modes

| Mode | Universe | Construction |
|---|---|---|
| `attrib_select` | `["SPY", "TLT", "BIL", "GLD", "SH"]` | Monthly regime-aware selection: top-3 of 5 pool strategies by regime-conditional Sharpe, equal-weighted |

Pool (fixed `STRATEGY_POOL` — module, mode, label):

1. `strategy_adaptive` / `adapt_lookback` ("Adapt Lookback")
2. `strategy_adaptive` / `adapt_volregime` ("Adapt VolRegime")
3. `strategy_dmbear` / `dm_bear_dynamic` ("DM Bear")
4. `strategy_goldhaven` / `goldhaven_10_1` ("Gold Haven")
5. `strategy_volmanaged` / `voltarget_25` ("VolTarget25")

(Oct 2026 pool fix: `goldhaven_shock5` never existed — the canonical shock
variant is `goldhaven_10_1`; `voltarget25` lacked the underscore. Both legs were
silently dropped before the fix.) Assumptions A1–A3: regime = vol (20d vs 60d)
+ trend (SPY vs 200d SMA); select top-3 by regime-specific Sharpe (12m window);
monthly rebalance.

## 2. Universe (exact tickers and roles)

| Role | Tickers |
|---|---|
| Meta universe (`self.tickers`) | `SPY, TLT, BIL, GLD, SH` (regime detection uses SPY) |
| Strategy pool | the 5 pool strategies above, each run on the **unfiltered** passed panel so no pool leg is silently dropped on missing tickers |

DATA_SOURCES: yahoo `[BIL, GLD, META, SH, SPY, TLT]` — note `META` here is the
Meta Platforms ticker, unrelated to the `"META"` column name used for the
meta-portfolio in §9 (harmless coincidence).

## 3. Data inputs and point-in-time timing

- **Prices:** the runner's daily panel (`prices_daily`). The meta restricts to
  its universe columns present in the panel (`dropna(how="all")`); pool
  strategies receive the **unfiltered** panel (they need their own tickers,
  e.g. DM Bear needs SH, Gold Haven needs GLD).
- **Pool strategy returns:** each pool leg is instantiated via `importlib` +
  `MODE_REGISTRY[mode].from_registry(mode)` and run with `run_daily_direct(px)`;
  `port_rets = (B.shift(1) × (X−1)).sum(axis=1)` (Convention A — the Oct-12 fix
  added the `.shift(1)`; the old code let each month-end signal earn its own
  signal day's return). Monthly: `month_end(1 + port_rets, "prod") − 1`;
  `strat_rets` = pool legs × months, `.dropna()`. A leg that raises is skipped
  with a printed warning.
- **No lookahead:** regime detection and selection at month-end t use only data
  through t; the selection is lagged one month before earning (§9).

## 4. Signal computation (per month-end me)

For each month-end `me` in `strat_rets.index`:

1. **Warmup:** if fewer than 12 months of pool history (`i < 12`) → equal weight
   `1/n_legs` across all legs.
2. **Regime detection** (`_detect_regime`, SPY only):
   - `vol20` / `vol60` = annualized std of SPY daily pct changes over the prior
     20 / 60 trading days; `vol_regime = "high_vol"` iff `vol20 > vol60`
     (strict). If fewer than 60 observations → `("unknown", "unknown")`.
   - `sma200` = mean of prior 200 closes (or all available if < 200);
     `trend_regime = "uptrend"` iff `SPY[me] > sma200` (strict).
3. **Regime-conditional Sharpe:** 12-month window `strat_rets[me−12m : me]`; each
   window month is classified by the vol regime; for each leg, Sharpe =
   `mean/std × √12` computed on **window months matching the CURRENT vol regime**
   (fallback: whole window if < 3 matching months or zero std; `-1e9` if still
   degenerate).
4. **Selection:** top-3 legs by regime Sharpe, **equal-weighted** (1/3 each);
   legs with Sharpe `-1e9` are excluded; if none qualify → equal weight all legs.

**Code-vs-doc note (flagged ambiguity):** the trend regime is computed and
printed but does NOT enter the selection — only the vol regime filters the
Sharpe window, and beta is not used. The module docstring's "Downtrend → pick
low-beta strategies" is not what the code does. `_regime_sharpe` is dead code
(the loop inlines its own computation).

## 5. Portfolio construction (per month-end me)

The "portfolio" is a portfolio of **strategies**, not ETFs: `weights_hist[me]`
holds the 1/3-1/3-1/3 (or equal-weight) vector over the pool labels.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Regime comparisons | strict `>` (`vol20 > vol60`, `SPY > sma200`); equality → low_vol / downtrend |
| Sharpe ranking | `sorted(..., reverse=True)` — Python-stable, so exact Sharpe ties keep pool order |
| Degenerate Sharpe | `-1e9` sentinel → excluded from top-3 |
| No qualifying legs | fall back to equal weight over all legs |

## 7. Gates/filters

- 12-month pool-history warmup (equal weight before).
- `< 3` regime-matching months or zero std → fall back to whole-window Sharpe.

## 8. Warmup, validity, and start of track record

- **Warmup:** 12 months of pool-strategy monthly returns before regime selection
  begins (equal-weighted before that).
- **Track record start:** first month of `strat_rets`; reference start
  **2012-05-18** (bound by the pool strategies' data on the runner panel).
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner trims to the common
  valid period; the meta delegates panel handling to the pool strategies (each
  manages its own warmup/validity). The meta's own 12-month selection warmup
  restarts wherever the panel starts. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (selection at each pool month-end).
- **Timing (Oct-10 fix):** the selection decided at month-end t is lagged one
  month — `wh = weights_hist.shift(1)` (first month equal weight) — so it earns
  from t+1, not t (the old code had a 1-month lookahead).
- **Daily track record:** `port_rets_monthly = (strat_rets × wh).sum(axis=1)` is
  **geometrically spread across the month's trading days**
  (`daily_r = (1+mret)^(1/n_days) − 1`); `X_meta = 1 + daily_r` as a single
  `"META"` column with `B_meta = 1.0`. (Oct 2026 Sharpe correction: the old
  `main()` reported daily Sharpe on these spread returns, understating vol
  ~√21 and inflating Sharpe ~4.6×; the reference Sharpe below is the monthly
  Sharpe, `mean/std × √12` on `port_rets_monthly`. CAGR/MaxDD were always
  correct.)

## 10. Worked example

Month-end me = 2024-01-31 (≥12 pool months available). SPY `vol20 = 18%`,
`vol60 = 14%` → `high_vol`. 12-month window Sharpe on high-vol months only:
Gold Haven 1.9, DM Bear 1.4, VolTarget25 1.1, Adapt VolRegime 0.6, Adapt
Lookback 0.2 → hold {Gold Haven, DM Bear, VolTarget25} at 1/3 each for
February 2024 (selection lagged one month). The meta's February return = mean
of the three legs' February monthly returns.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by File):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `attrib_select` | 2012-05-18 → 2026-10-16 | 7.80% | 1.13 (monthly) | −12.69% |

Note: the file docstring's post-fix line (6.24% CAGR / −15.47% MaxDD, 1993→2026)
is a different window/method (standalone run); the full-library CSV row above
is the authoritative reference.

## 12. Known deviations from the paper

Original research — no source paper. Implementation notes:

1. Pool legs run on the unfiltered panel with Convention-A execution; a failing
   leg is skipped with a warning (not fatal).
2. The daily track record geometrically spreads monthly returns — an
   approximation for display; all selection math is monthly.
3. **Doc-vs-code gap (flagged):** trend regime and beta play no role in
   selection despite the docstring; only the vol regime filters the Sharpe
   window. `_regime_sharpe` is unused.

## 13. Pseudocode

```
INPUT: daily panel P
px = P[[SPY,TLT,BIL,GLD,SH] ∩ columns].dropna(how="all")
for each (module, mode, label) in STRATEGY_POOL:
    algo = importlib(module).MODE_REGISTRY[mode].from_registry(mode)
    res = algo.run_daily_direct(P)          # unfiltered panel
    port_rets = (res.B.shift(1) * (res.X-1)).sum(axis=1)   # Convention A
    strat_rets[label] = month_end(1+port_rets, "prod") - 1
strat_rets = strat_rets.dropna()
for i, me in enumerate(strat_rets.index):
    if i < 12: w = equal weight; continue
    vol_regime = "high_vol" if vol20(me) > vol60(me) else "low_vol"
    window = strat_rets[me-12m : me]
    for leg: sharpe = annualized Sharpe on window months whose vol regime == vol_regime
             (fallback: whole window; degenerate -> -1e9)
    top3 = 3 legs with largest Sharpe (excluding -1e9); w = 1/3 each
    (none qualify -> equal weight)
wh = weights_hist.shift(1); wh[0] = equal weight     # 1-month lag, no lookahead
port_monthly = (strat_rets * wh).sum(axis=1)
spread each month's return geometrically across its trading days -> daily track
```
