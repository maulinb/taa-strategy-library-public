# Implementation Spec — Thinking Selectors (SATzilla-style / MetaTrader / LLM Regime-Reader)

**File:** `strategy_thinkselect.py` (class `ThinkingSelector`)
**Source:** original research (Maulin, 2026) — "SATzilla-style
per-strategy regressors", citing Xu et al. (2008) SATzilla
(https://arxiv.org/pdf/1111.2249), Niu et al. (2022) MetaTrader, and
Lim et al. (2024) GPT risk budgeting.
**Replication status:** original research / simplified reconstructions
— NOT verified replications of the cited papers.
**Spec scope:** all 3 registry modes (`satzilla_select`,
`metatrader_select`, `llm_regime_select`). The file is a
meta-selector: at each month-end it picks ONE pool strategy to hold
for the next month.

## 1. Modes

| Mode | Selector | Tickers | Roles |
|---|---|---|---|
| `satzilla_select` | Per-strategy Ridge regressors (features → next-month return), argmax | SPY, TLT, BIL, GLD, HYG, IEF | equity=SPY, credit_risky=HYG, credit_safe=IEF |
| `metatrader_select` | LogisticRegression classifier: market-state → predicted winner | SPY, TLT, BIL, GLD, HYG, IEF | equity=SPY, credit_risky=HYG, credit_safe=IEF |
| `llm_regime_select` | Rule-based regime reader → strategy family, then best 3m Sharpe | SPY, TLT, BIL, GLD | equity=SPY, credit_risky=None, credit_safe=None |

**Strategy pool** (all run on the **unfiltered** price frame —
`_get_strategy_returns(prices_daily)` receives the full panel because
pool strategies select their own tickers internally; e.g. DM Bear
needs SH, which is not in any mode's ticker list. Filtering the frame
here silently dropped pool members — fixed 2026-10-12):

| Pool label | Module | Mode |
|---|---|---|
| Adapt Lookback | `strategy_adaptive` | `adapt_lookback` |
| Adapt VolRegime | `strategy_adaptive` | `adapt_volregime` |
| DM Bear | `strategy_dmbear` | `dm_bear_dynamic` |
| Gold Haven | `strategy_goldhaven` | `goldhaven_5_1` |

Pool monthly returns use `B.shift(1)` (runner convention — fixed
2026-10-12; was same-day, a one-month execution lookahead).

## 2. Universe (exact tickers and roles)

- **Feature/measurement tickers** (per-mode lists above): the mode's
  tickers are used for feature computation and index alignment only.
- **Roles** (per-algorithm, declared in `MODE_PARAMS`): the feature
  logic reads roles, never literals — `equity` (SPY), `credit_risky`
  (HYG), `credit_safe` (IEF); the llm mode has no credit roles.
- **Traded representation:** the output is synthetic — `X_meta` is a
  single `"META"` column of daily returns and `B_meta` is constant
  1.0 on `"META"`. The actual exposure is whichever pool strategy was
  selected each month.

## 3. Data inputs and point-in-time timing

- **Prices:** the runner's price panel, passed to
  `run_daily_direct(prices_daily)`. Pool strategies are run on the
  unfiltered panel; features are computed on the mode's ticker
  subset (NaN features → equal-weight-pool fallback).
- **Features at month-end date** (all strictly ≤ date; `idx < 200` →
  None):
  1. 20d vol: `std(SPY daily rets, 20d) × √252`
  2. 60d vol: `std(SPY daily rets, 60d) × √252`
  3. Trend: `SPY / 200d SMA − 1`
  4. 12m momentum: `SPY / SPY[t−252] − 1` (0 if `idx < 252`)
  5. Credit spread proxy: 63d return of `credit_risky` minus 63d return
     of `credit_safe` (positive = risk-on); 0 if roles/columns missing
     or `idx < 63`.
- **NaN guard (hardening, Oct 10 2026):** HYG/IEF have NaN pre-2007;
  any NaN feature → return None → the caller falls back to
  equal-weighting the pool for that month (previously crashed).

## 4. Signal computation (per month-end decision date)

Models are **genuinely walk-forward** (fixed 2026-10-10): at each
month-end the models are fit ONLY on feature/target pairs known
through that month-end (scaler fit on the training window only), and
the selected strategy is held for the **NEXT** month. Previously the
models were fit on the full sample (in-sample lookahead) and the
selection earned the CURRENT month's return.

- **satzilla_select:** per pool strategy, `Ridge(alpha=1.0)` on
  (features → next-month return). Training pairs `[0, t)`: target
  `y[t−1]` is the return at month k, known at this month-end. Needs
  `MIN_TRAIN = 24` months, else equal-weight pool. Per-strategy NaN
  mask; a strategy with <12 training obs is skipped. Predict all,
  pick **argmax**; earn the winner's return next month.
- **metatrader_select:** `LogisticRegression(max_iter=1000)` trained
  on market-state → winner-index pairs, where the winner is the
  argmax of **next month's** pool returns. `MIN_TRAIN = 24`, else
  equal-weight pool. On fit exception: fall back to the most common
  past winner. Earn the predicted winner's return next month.
- **llm_regime_select** (rule-based; an LLM call would be
  per-rebalance):
  - `vol20 > 1.2 × vol60` → defensive: candidates ∈ {Gold Haven,
    DM Bear};
  - `trend > 0.05` and `mom12 > 0` → aggressive: candidates ∈ {Adapt
    Lookback, Adapt VolRegime};
  - `trend < −0.05` → defensive: candidates ∈ {DM Bear, Gold Haven};
  - else neutral: all candidates.
  - (Empty candidate set → all labels.) Among candidates, pick the
    best trailing-3-month Sharpe (`mean/std`, needs `pos ≥ 3`, else
    `candidates[0]`). Hold the selection through the NEXT month.

## 5. Portfolio construction

- Monthly selected-strategy returns are spread to daily by geometric
  split: `port_rets[dt]` maps to trading days `(prev_dt, dt]` —
  `daily_r = (1 + mret)^(1/n_days) − 1` (fixed 2026-10-10; the old
  mapping overlapped adjacent months and mis-attributed ~2 months of
  daily returns).
- `X_meta = (1 + daily_rets)` as column `"META"`; `B_meta = 1.0`
  always (constant full investment in the meta series).

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Training window | Walk-forward only: pairs known through the decision month-end; scaler fit on train window |
| Minimum training | 24 months, else equal-weight the pool |
| Selection horizon | Pick at month-end t, earn the pick's return in month t+1 (no same-month attribution) |
| NaN features | Equal-weight pool fallback (never crash, never impute) |

## 7. Warmup, validity, and start of track record

- Features need 200 trading days of SPY history; selectors need 24
  months of (feature, next-month-return) pairs → the effective live
  start is roughly 2+ years after data start.
- No `min_history_months` is passed to `Algo`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — one pool strategy is selected at
  each month-end and held for the whole next month.
- **Signal → execution:** the selection made at month-end t is
  attributed to month t+1's pool returns (the pool's own returns use
  `B.shift(1)` runner convention internally).

## 9. Reference results (for validation, not for fitting)

Post-fix numbers (Oct 12 2026 — genuine walk-forward, next-month
attribution, full 4-strategy pool, runner execution convention;
1993-01-29 → 2026-10-12, daily):

- `satzilla_select`: **3.21% CAGR / 1.83 (monthly) Sharpe /
  −33.84% MaxDD**
- `metatrader_select`: **5.15% CAGR / 3.13 (monthly) Sharpe /
  −10.99% MaxDD**
- `llm_regime_select`: **8.67% CAGR / 3.36 (monthly) Sharpe /
  −28.22% MaxDD**

**Sharpe is MONTHLY-frequency Sharpe** (`main()` computes
`mean/std × √12` on monthly returns — the daily series is
geometrically split from monthly returns, which understates daily vol
by √21 and inflated daily Sharpe ~4.6x; fixed Oct 2026). Quote it only
as monthly Sharpe.

**Withdrawn:** prior numbers are WITHDRAWN as lookahead-inflated —
18.44%/1.50/−8.66% etc. (in-sample fit + same-month attribution);
Oct-10's 9.42%/10.14%/8.67% (3-strategy pool with DM Bear silently
dropped + same-day pool execution). Do not quote any of these.

## 10. Known deviations from the cited papers

1. Simplified reconstructions, not verified replications of Xu et
   al. (2008) / Niu et al. (2022) / Lim et al. (2024) (stated in the
   docstring's replication status).
2. The "LLM" regime reader is rule-based (an actual LLM call would be
   per-rebalance).
3. MetaTrader is a two-stage classifier on walk-forward winners, not
   RL.
4. The 2026-10-10/12 lookahead fixes are the honest baseline; any
   comparison to pre-fix numbers is invalid.

## 11. Notes and ambiguity flags

1. **`DATA_SOURCES` yahoo list includes `"META"`** (BIL, GLD, HYG,
   IEF, META, SPY, TLT). The code never reads a `META` price series —
   `"META"` is the synthetic output column name (`X_meta`/`B_meta`),
   not Meta Platforms the stock. If the runner downloads `yahoo`
   names literally, it may fetch Meta Platforms equity unnecessarily;
   a rebuild should treat this entry as the synthetic column, not a
   data requirement. Flagged as ambiguous; the CODE governs (no META
   price read).
2. `main()` downloads from yfinance with `start="2010-01-01"` for the
   standalone run, while the docstring quotes 1993-01-29 → 2026-10-12
   (runner panel). The two paths have different warmups; quote the
   runner-panel window.
3. Pool failures are caught per-strategy (`Warning: <label> failed`)
   and the failed strategy is dropped from the pool for that run —
   the pool composition can therefore vary if a dependency breaks.
4. The strategy's own `B`/`X` are synthetic; the runner's cost model
   applies to the meta series, not to the underlying pool
   strategies' turnover.

## 12. Panel contract

**No `prepare_panel` override.** The strategy consumes the runner's
panel directly in `run_daily_direct(prices_daily)` and therefore
relies on the runner's default panel contract (trim to the common
valid period). **Caveat:** the pool strategies need their own tickers
in the panel (e.g. DM Bear needs SH); if the runner's trimmed panel
lacks them, those pool members fail and are silently dropped from the
pool (see §11 note 3).

## 13. Pseudocode

```
INPUT: runner price panel P (full, unfiltered)
for each (module, mode, label) in pool:
    algo = module.MODE_REGISTRY[mode].from_registry(mode)
    res = algo.run_daily_direct(P)          # pool selects its own tickers
    pool_monthly[label] = resample("ME").prod() of (B.shift(1)*(X-1)).sum(axis=1)
for each month-end t (walk-forward):
    feat = [vol20, vol60, trend200, mom12, credit_spread] at t   # NaN -> equal-weight pool
    if t < 24 train months: port_rets[next] = pool mean; continue
    satzilla:    Ridge(1.0) per strategy on pairs[0,t); pick argmax predicted return
    metatrader:  LogReg on (state -> winner) pairs[0,t); pick predicted winner
    llm:         regime map -> candidates -> best 3m Sharpe
    port_rets[next_month] = pool[next_month, pick]
daily = geometric split of each month's return over (prev_month_end, month_end]
X_META = 1+daily; B_META = 1.0
```
