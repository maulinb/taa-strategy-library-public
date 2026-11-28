# Implementation Spec — JPMorgan Efficiente Index (MVO replication)

**File:** `strategy_efficiente.py` (class `Efficiente`)
**Source:** J.P. Morgan Efficiente Index strategy guide (SEC filing);
replication spec via AllocateSmartly, "Testing the Efficiente Index"
(allocatesmartly.com; rules in the file header). Constraint table per
portfoliooptimizer.io ("Replicating the JP Morgan Efficiente Index").
**Replication status:** labeled reconstruction — AllocateSmartly notes the
published description is "a little light on details" and they may be "a
little off at the periphery."
**Spec scope:** the `Efficiente` class and its single registry mode
`efficiente_standard`.

## 1. Modes

| Mode | Method | Estimation window | Vol cap | Min weight | Universe |
|---|---|---|---|---|---|
| `efficiente_standard` | Monthly mean-variance optimization: max expected return s.t. vol ≤ cap | 126 trading days | 10% annualized | 2% (drop & redistribute) | 13 ETFs, per-ETF and per-class caps |

Per-mode parameter table:

| Mode | `lookback_days` | `vol_cap` | `min_weight` | `min_history_months` (declared) |
|---|---|---|---|---|
| `efficiente_standard` | 126 | 0.10 | 0.02 | 8 |

(The operative start gate is the 126+21-trading-day rule in §8, not the
declared `min_history_months=8`.)

## 2. Universe (exact tickers and roles)

13 ETFs in five classes (role → ticker, per-ETF cap, class cap):

| Role | Ticker | Per-ETF max | Class | Class max |
|---|---|---|---|---|
| us_large | SPY | 20% | Developed Equities | 50% |
| us_small | IWM | 10% | Developed Equities | 50% |
| dev_intl | EFA | 20% | Developed Equities | 50% |
| treas_long | TLT | 20% | US Fixed Income | 50% |
| corp_ig | LQD | 20% | US Fixed Income | 50% |
| corp_hy | HYG | 20% | US Fixed Income | 50% |
| em_equity | EEM | 20% | Emerging Markets | 25% |
| em_bond | EMB | 20% | Emerging Markets | 25% |
| commodity | GSG | 10% | Alternatives | 25% |
| gold | GLD | 10% | Alternatives | 25% |
| reit | IYR | 20% | Alternatives | 25% |
| tips | TIP | 50% | Defensive | 50% |
| cash | SHV | 50% | Defensive | 50% |

`PRICE_TYPE = "absolute"`. `run()` fails loudly if any of the 13 is
missing from the panel.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes for the 13 ETFs.
- **Estimation window:** at each month-end (last trading day), the trailing
  **126 trading days** of daily returns ending at that month-end.
- **Expected return (A2):** `mu = 126-day mean daily return × 252`
  (annualized).
- **Covariance (A2):** `Sigma = 126-day daily sample covariance × 252`
  (annualized).
- `run()` self-trims via `strip_until_all_tickers_valid(S)` before
  computing (see §8).

## 4. Signal computation (per month-end T)

**Step 1 — inputs:** `hist` = last 126 trading days of daily returns
(`rets_d.loc[:T].tail(126)`); columns that are all-NaN are dropped. If
fewer than 126 days exist → **no position** (warmup skip).

**Step 2 — SLSQP optimization** (`scipy.optimize.minimize`, method SLSQP,
`maxiter=500`, `ftol=1e-9`, start `w0 = 1/13`):

```
maximize    w · mu
subject to  Σw = 1
            w'Σw ≤ 0.10²            (volatility cap, binding constraint)
            0 ≤ w_i ≤ max_w_i      (per-ETF caps, §2 table)
            Σ_{i ∈ class c} w_i ≤ class_max_c   (per-class caps)
```

long-only, unlevered. The class-max lookup uses the first asset's stored
value per class (consistent within each class).

**Step 3 — optimizer fallback:** if SLSQP reports failure → **100% SHV**
(cash). (No partial fallback.)

**Step 4 — post-processing:** clip tiny negatives to 0; **drop allocations
< 2%** and redistribute the remainder proportionally (renormalize); if
everything was dropped → 100% SHV.

**Step 5 — validation:** any non-zero monthly row must sum to 1.0 within
1e-6 or `run_daily_direct` raises `RuntimeError` (fail loudly).

## 5. Portfolio construction (per month-end T)

- Monthly MVO weights per §4, over the 13 tickers.
- Forward-filled to daily from `compute_valid_start_date` onward; daily
  rows must sum to 1.0 within 1e-6 when active (else `RuntimeError`).
- `X_d` = daily gross returns; `AlgoResult(X_d, B_d)`; the runner's
  `B.shift(1)` applies the one-day execution lag (signal at month-end-T
  close, effective next trading day, held through month T+1).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Optimizer non-convergence | 100% SHV (not last month's weights) |
| Sub-2% allocations | Dropped, remainder renormalized proportionally |
| All-dropped month | 100% SHV |
| Warmup month-ends | Zero weights (no position), not baseline |
| Weight-sum violations | `RuntimeError`, never silent renormalization |

## 7. Optimizer fallback and post-processing

Two load-bearing details: (1) the SLSQP fallback is **100% SHV**, so
months where the optimizer fails are fully defensive — a builder must not
substitute "hold previous weights"; (2) the 2% drop-and-redistribute rule
is applied **after** optimization and **before** the sum-to-1 validation,
so the validated weights are the post-drop weights. The 5%-multiple weight
requirement of the original index is ignored per AllocateSmartly (both this
build and AS skip it).

## 8. Warmup, validity, and start of track record

- **Warmup:** 126 trading days of return history per signal, computed on
  the **self-trimmed** panel; the first ~6 month-ends after the trim emit
  no position. `compute_valid_start_date` = the latest, across the 13
  tickers, of the (126+21 = 147)th valid daily observation — i.e. the
  track record starts ~147 trading days after the first all-valid date.
- **Track record:** 2008-07-10 → latest (SHV/GSG inception-bound).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. Reasoning: the strategy's own `run()` applies exactly this trim
  before computing, and the 126-day estimation windows are drawn from the
  trimmed panel. The runner's pre-trim removes only rows the strategy
  would remove itself — behavior-neutral as coded. No `prepare_panel`
  override exists and none is needed — **no code follow-up**. (A
  "warmup-correct" variant that estimated the first windows on pre-trim
  history would be a code change, out of scope here; the spec documents
  the as-coded compute-after-trim ordering.)

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly, fully re-optimized every month-end whether or not
  the optimum moved.
- **Signal → execution:** month-end-T close → effective next trading day
  (runner `B.shift(1)`); held until the next month-end. No lookahead: the
  126-day window ends at T's close.

## 10. Worked example

At month-end T, trailing-126d annualized means: SPY 14%, EFA 9%, TLT −2%,
GLD 11%, SHV 4%, …; the optimizer maximizes expected return subject to
10% vol with the §2 caps. Suppose it returns SPY 20% (cap), EFA 15%, GLD
10% (cap), IYR 8%, TIP 30%, SHV 17% — all ≥ 2%, class sums within caps
(eq 35% ≤ 50%, alt 18% ≤ 25%, def 47% ≤ 50%), vol exactly 10% (binding).
Weights held from the next trading day to the next month-end. If instead
the optimum had put 1.2% in EMB, that leg is dropped and the other five
renormalized to sum 1.0.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `efficiente_standard`: **6.88% CAGR / 0.78 Sharpe / −18.25% MaxDD**
  (2008-07-10 → 2026-10-16).

## 12. Known deviations from the paper / write-up

1. **5%-multiple weight requirement ignored** (per AllocateSmartly).
2. **SHV stands in for SGOV** as the defensive cash leg (A1; SGOV starts
   2020, SHV has the long history).
3. **Expected return = 126-day mean; covariance = 126-day sample
   covariance** (A2) — the published description is light on these
   details.
4. **Sample starts ~2008** (SHV/GSG inception-bound) vs AllocateSmartly's
   1989 backtest on index data (A3).
5. **Fallback = 100% SHV** on optimizer failure — a build decision, not in
   the source.

## 13. Pseudocode

```
INPUT: daily adjusted closes for the 13 ETFs (§2 table)
S = strip_until_all_tickers_valid(panel)          # self-trim
rets_d = S.pct_change()
for each month-end T in S (last trading day):
    hist = rets_d.loc[:T].tail(126).dropna(axis=1, how="all")
    if len(hist) < 126: B_m[T] = 0; continue      # warmup: no position
    mu = hist.mean() × 252;  cov = hist.cov() × 252
    w = SLSQP(max w·mu  s.t. Σw=1, w'Σw ≤ 0.01, 0 ≤ w ≤ max_w, class caps)
    if not converged: w = 100% SHV
    w[w < 0.02] = 0;  w = w/sum(w)  (or 100% SHV if sum = 0)
    assert sum(w) == 1 ± 1e-6
    B_m[T] = w
start = max over tickers of 147th valid daily obs
B_d = B_m ffill'd to daily from start; assert active rows sum to 1 ± 1e-6
X_d = S.pct_change()+1;  return AlgoResult(X_d, B_d)  # runner shifts B by 1
```
