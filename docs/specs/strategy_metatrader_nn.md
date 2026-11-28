# Implementation Spec — MetaTrader NN (simplified, supervised MLP meta-policy)

**File:** `strategy_metatrader_nn.py` (class `MetaTraderNN`)
**Source:** Niu, Li & Li (2022), "MetaTrader," arXiv:2210.01774. Original
research by Maulin (2026) simplifying the paper.
**Replication status:** labeled reconstruction — the paper learns the
meta-policy with **deep RL** and the diverse policy set via **imitation
learning**; this file replaces both with a supervised `MLPClassifier` and the
existing library strategies. "Verified replication" would overstate; this is a
labeled reconstruction of the paper's essence.
**Spec scope:** the single mode `metatrader_nn` (the file's `MODE_PARAMS` has
one entry). The output is itself a meta-portfolio, not a directly investable
allocation — the AlgoResult uses a synthetic single "META" column.

## 1. Modes

| Mode | Description |
|---|---|
| `metatrader_nn` | MLP meta-policy (market state → best strategy) over the 4-strategy pool, walk-forward |

## 2. Universe (exact tickers and roles)

`MODE_PARAMS["metatrader_nn"]` carries BOTH a tickers list and a roles dict:

- **tickers:** `[SPY, TLT, BIL, GLD, HYG, IEF]`
- **roles:** `{equity: SPY, credit_risky: HYG, credit_safe: IEF, gold: GLD}`
  (used by `_state_features`; logic reads roles, never literals).

The strategy pool (`STRATEGY_POOL`), each run in-process via
`importlib` on the shared price panel:

| Module | Mode | Label |
|---|---|---|
| `strategy_adaptive` | `adapt_lookback` | Adapt Lookback |
| `strategy_adaptive` | `adapt_volregime` | Adapt VolRegime |
| `strategy_dmbear` | `dm_bear_dynamic` | DM Bear |
| `strategy_regimev2` | `gt_4state` | GT 4-State |

Pool-member failures are caught per member: a warning is printed and the
member is dropped from the pool (its strategies silently shrink the candidate
set).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 6 tickers (runner panel;
  `DATA_SOURCES["yahoo"] = [BIL, GLD, HYG, IEF, SPY, TLT]`). `run_daily_direct`
  keeps only tickers present in the panel, then `dropna(how="all")`.
- **Stage 1 (diverse policies):** each pool member's `run_daily_direct(px)` is
  executed on the SAME 6-ticker panel; its daily returns are
  `(B.shift(1) * (X−1)).sum(axis=1)` (decision-aligned, next-day execution —
  **fixed Oct 12, 2026**: pool training labels previously used unshifted B, a
  1-day lookahead in the labels) and resampled to monthly. All trailing-only.
- **Stage 2 (meta-policy):** 8 state features computed at each month-end from
  data ≤ that date (252-trading-day minimum, mapped via `asof` to the last
  trading day):
  1. `vol20` — 20d SPY realized vol (ann.)
  2. `vol60` — 60d SPY realized vol (ann.)
  3. `trend` — SPY / 200d SMA − 1
  4. `mom12` — 252d SPY return
  5. `mom3` — 63d SPY return
  6. `credit` — 63d HYG return − 63d IEF return
  7. `val` — −(3y SPY return) if ≥ 756 days else 0
  8. `fear` — 63d GLD return
- **Labels:** for month t, the label is the pool strategy with the highest
  return in month t+1 (`argmax` over the 4 strategies' next-month returns).

## 4. Meta-policy training and prediction (per month)

Walk-forward with expanding window; minimum 36 months of training data
(`min_train = 36`):

```
for i in 36..len(X)-1:
    X_train = StandardScaler().fit_transform(X[:i])   # refit scaler each step
    y_train = winner labels for months 0..i-1          # labels use month t+1 returns — all in the past
    mlp = MLPClassifier(hidden_layer_sizes=(100, 50), max_iter=500, random_state=42)
    fit mlp on (X_train, y_train); fallback on ValueError: predict most-common class
    pred_i = mlp.predict(scaled X[i])
    portfolio return for month i+1 = pool strategy pred_i's actual month-i+1 return
```

If fewer than 36 labeled months exist, the meta return falls back to the
equal-weight mean of the pool's monthly returns.

Model is deterministic given labels (`random_state=42`), but label-sensitive:
the Oct-12 lookahead fix "produced markedly different meta-decisions."

## 5. Output construction (not a normal weight matrix)

`_monthly_to_daily` spreads each month's meta return geometrically across that
month's own trading days (`daily_r = (1+mret)^(1/n) − 1`), attributed to
`(prev_month_end, month_end]`. The returned `AlgoResult` has a synthetic single
column: `X = 1 + daily_rets` ("META"), `B = 1.0` everywhere — there are no
per-asset weights. The strategy is infrastructure/analysis tooling, not an
investable allocation (docstring ALGORITHM INTUITION: "N/A — infrastructure/
analysis tooling").

## 6. Costs

No transaction-cost model.

## 7. Panel contract

Does NOT override `Algo.prepare_panel` → **default contract applies** at the
runner level (trim to common valid period). Note the panel must also satisfy
the pool members: their `run_daily_direct(px)` is called with this file's
6-ticker panel, and any member that fails (e.g., missing tickers it needs) is
silently dropped with a printed warning.

## 8. Reference results (for validation, not for fitting)

From the module docstring (standalone/main() measurement):

- **6.93% CAGR / 0.89 Sharpe / −10.85% MaxDD** (monthly; 2010-01-04 →
  2026-10-12).
- **Superseded:** 14.76% / 1.32 / −10.85% — measured when pool training labels
  had a 1-day lookahead (unshifted B); superseded Oct 12, 2026. Do not quote.
- **Sharpe note:** an earlier `main()` geometrically spread monthly returns
  across trading days, understating vol by ~sqrt(21) and inflating Sharpe ~4.6×;
  the current figure is monthly Sharpe (`mean/std × sqrt(12)`). CAGR/MaxDD were
  always correct.

These are author-reported figures; re-run before quoting as current.

## 9. Pseudocode

```
INPUT: daily closes px for SPY, TLT, BIL, GLD, HYG, IEF
STAGE 1 (policies):
    for each (module, mode) in STRATEGY_POOL:
        res = module.MODE_REGISTRY[mode].from_registry(mode).run_daily_direct(px)
        strat_rets[label] = resample("ME").prod() - 1 of (res.B.shift(1)*(res.X-1)).sum(1)
STAGE 2 (meta-policy):
    for each month-end t (t >= 252 trading days in):
        f_t = [vol20, vol60, trend, mom12, mom3, credit, val, fear] from data ≤ t
        label_t = argmax_i strat_rets_i[t+1]
    walk-forward from month 36: fit MLP(100,50) on (f, label) history; predict winner for t+1
    meta_rets[t+1] = predicted strategy's actual t+1 return
OUTPUT: daily curve from geometrically-spread meta_rets; B = 1.0 on synthetic "META"
```

## 10. Known deviations / maintenance notes

1. **Supervised ≠ RL; library strategies ≠ imitation-learned policies** — the
   two core substitutions vs Niu et al. (2022), labeled throughout.
2. **Pool members are run on this file's 6-ticker panel,** which is not their
   native universe (e.g., `strategy_adaptive`/`strategy_dmbear` modes were built
   for their own declared tickers). A member that can't run on this panel is
   dropped with only a printed warning — the meta-policy's candidate set can
   silently shrink. Verify pool health before trusting a run.
3. **Monthly return is attributed geometrically to days** inside the month —
   daily detail is synthetic; month-level figures are the honest unit.
4. The fixed Oct-2026 note: an earlier `_monthly_to_daily` bled each month's
   return into the next month's days (misattributing the 1st of each month) —
   verify any figure derived before that fix.
