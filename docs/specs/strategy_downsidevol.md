# Implementation Spec — Downside-Volatility-Managed Portfolios (Qiao–Yan–Deng)

**File:** `strategy_downsidevol.py` (class `DownsideVolAlgo`)
**Source:** Qiao, Yan & Deng, "Downside Volatility-Managed Portfolios",
SSRN 3237241 (2018, rev. 2020); corroborated by Wang, Yan & Zheng,
"Downside Volatility-Managed Portfolios", *Financial Analysts Journal*
77(1), 2021.
**Replication status:** labeled reconstruction. LOCAL RESEARCH BUILD
(per the file header). Validation: none on file (needs review).
**Spec scope:** the `DownsideVolAlgo` implementation and its single
registry mode `downside_vmm`. The file exists to replace the paper's
full-sample-fitted normalizing constant with a causal expanding constant
(A3) — that substitution is deliberate and documented, not a bug.

## 1. Modes

| Mode | Risky leg | Cash leg | Weight rule | Cap |
|---|---|---|---|---|
| `downside_vmm` | SPY | BIL (1 − w) | w = c_d / downside_var(prev month), causal constant | 1.0 (no leverage) |

One mode only. Registry: `DOWNSIDE_MODE_REGISTRY["downside_vmm"]` with
`tickers = {"risky": "SPY", "cash": "BIL"}`.

## 2. Universe (exact tickers and roles)

**Risky:** `SPY` (the volatility-managed leg). **Cash:** `BIL` (the
unscaled remainder, `1 − w`). No other assets. `DATA_SOURCES["yahoo"] =
["BIL", "SPY"]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes of SPY and BIL from the runner's
  panel (`run(S)` → `run_daily_direct(S)`; `px = S[[SPY, BIL]].ffill()`).
- **Signal calendar:** monthly. Per-month statistics are indexed by the
  last trading day of each calendar month (`groupby(periods).tail(1)` —
  the actual last trading-day row, not `resample("ME")`).
- **Monthly returns** for the causal constant come from month-end closes
  `pct_change()`.

## 4. Signal computation (per month-end m)

**Step 1 — monthly stats** (`_monthly_stats`): from the daily SPY returns
inside month m (need ≥ 15 daily returns, else NaN):

- `downside days` = days with `r_d ≤ mean_m` where `mean_m` is **that
  month's own mean daily return** (NOT a zero threshold — this is the
  paper's estimator, distinct from Markowitz semivariance).
- `downside_var(m)` = mean of `(r_d − mean_m)²` over the downside days
  only; requires ≥ 3 downside days. Denominators floored at 1e-12.

**Step 2 — causal scaling constant** (`_causal_c`, A3): at signal month m,
pair each month k = 1…m with the downside variance of month k−1 —
`(r_k, r_k / max(downside_var(k−1), 1e-12))` — and compute

c_d(m) = std(unmanaged monthly returns) / std(raw managed monthly returns)

over the paired months, both with ddof=0. Requires ≥
`DOWNSIDE_MIN_PAIRED_MONTHS = 36` pairs, else NaN (no signal). If the raw
managed std is 0 or non-finite, NaN.

**Step 3 — managed weight:** for holding month m+1 (decided at month-end
m):

w_raw = c_d(m) / max(downside_var(m), 1e-12);  w = clip(w_raw, 0, 1.0)

i.e. exposure is inversely proportional to **the just-ended month's**
downside variance, scaled by the causal constant (the docstring's
"downside_var(t−1)" is relative to the holding month t = m+1).

**Step 4 — skip rules (A5):** the first month-end gets no signal; months
with NaN downside_var, NaN c_d, or zero expanding raw-managed std produce
no new signal (the previous signal is carried by the forward-fill).

## 5. Portfolio construction (per month-end m)

- `B_m[m, SPY] = w`, `B_m[m, BIL] = 1 − w` (A2: capped at 1.0, floored at
  0.0 — no leverage, no negative cash; weights sum to 1).
- Daily frame: `B_sig = B_m` forward-filled onto the daily index from the
  first valid signal (`B_m.sum(axis=1) > 1e-12`); raises `ValueError` if no
  valid signal exists.
- `X` = daily gross factors of SPY/BIL on the signal index.
- Convention A: `B_sig[t]` = weights decided at close t; the runner's
  `B.shift(1)` applies the one-day execution lag.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Downside-day inclusion | `r_d ≤ mean_m` (equality counts as a downside day) |
| Minimum data | ≥ 15 daily returns in the month AND ≥ 3 downside days, else NaN |
| Zero/degenerate denominators | Floored at 1e-12; zero raw-managed std → no signal |
| Weight bounds | `clip(w_raw, 0.0, 1.0)` — hard cap at 100% SPY |
| Causal constant | ddof=0 on both stds; ≥ 36 paired months required |

## 7. The causal constant A3 (why this file exists)

The paper sets its normalizing constant AFTER the fact so the managed
and unmanaged series share the same full-sample standard deviation — a
look-ahead fit. This implementation deliberately does NOT copy it:
c_d(m) is estimated on data through month m only (expanding, causal).
No full-sample quantity enters any weight. This is the file's reason to
exist; the resulting track record is therefore NOT directly comparable
to the paper's vol-matched figures.

## 8. Warmup, validity, and start of track record

- **Warmup is panel-relative (current code):** `_monthly_stats` runs on
  the panel as handed (default runner trim: first-all-valid of SPY+BIL =
  2007-05-30). The causal constant needs ≥ 36 paired months from the
  panel's start, so the first signal lands ≈ 36 months after the trim
  date (2010-06-30) — the pre-trim SPY history back to 1993 is destroyed
  by the trim, and c_d re-warms from scratch.
- **Panel contract (Oct 18, 2026):** NON-DEFAULT — the strategy needs the
  **full untrimmed panel** so the 36-month causal-constant warmup runs on
  real history. Per pretrim_analysis.md bucket (b): a 36-month rolling
  estimation window is present AND massive pre-trim history exists (SPY
  back to 1993; trim driven by BIL 2007-05-30) — the default trim delays
  the first signal by ~3 years and re-fits c_d on post-trim data only.
  **Code follow-up pending:** no `prepare_panel` override exists; the
  code computes on the handed (trimmed) panel and does not drop the
  pre-trim NaN-cash rows a full panel would introduce — the track record
  must be trimmed to the first-all-valid date AFTER signal computation.
  Do NOT change results until this lands.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Each month-end with a valid signal
  sets a new SPY weight; months without a valid signal carry the prior
  signal (forward-fill).
- **Signal → execution:** the signal computed from prices through
  month-end close m earns from m+1 (T+1). No lookahead: downside_var(m)
  and c_d(m) use only data through m.
- **Between signals:** target weights held constant (forward-filled)
  daily until the next signal.
- **Costs:** none modeled.

## 10. Worked example

Suppose at the June 2021 month-end: downside_var(Jun) = 0.00040
(monthly downside variance of daily returns about June's mean);
causal c_d = 0.00110 (from ≥ 36 paired months).

w_raw = 0.00110 / 0.00040 = 2.75 → clipped to w = 1.0 → 100% SPY, 0% BIL
for July 2021.

If instead downside_var(Jun) = 0.004 (a fearful month):
w_raw = 0.00110 / 0.004 = 0.275 → 27.5% SPY / 72.5% BIL for July —
exposure cut to roughly a quarter after a high-downside-variance month.

## 11. Reference results (for validation, not for fitting)

From the Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `downside_vmm`: **10.14% CAGR / 0.99 Sharpe / −17.09% MaxDD**
  (2010-06-30 → 2026-10-16).

The late start (2010-06-30) is the panel-relative 36-month warmup
described in §8 — on the intended full-panel contract the track record
would begin at the first-all-valid date with a pre-warmed constant.
Validation vs the paper: none on file (needs review); the paper's
figures are not directly comparable because of the deliberate A3
substitution.

## 12. Known deviations from the paper

1. **Causal constant (A3, deliberate):** the paper's full-sample
   vol-matching constant is replaced by the expanding causal estimator —
   the file's defining choice.
2. **ETF translation (A1):** the paper scales factor excess returns;
   here the risky leg is SPY and the remainder is BIL; no separate
   risk-free series.
3. **No leverage (A2):** capped at 100% SPY, floored at 0; BIL = 1 − w.
4. **Timing:** monthly signals computed from prices through month-end
   close m earn from m+1 (repo convention).

## 13. Pseudocode

```
INPUT: daily panel S (SPY, BIL closes)
px = S[[SPY, BIL]].ffill()
stats = per-month frame indexed by month-end (last trading day):
    for each month m with ≥15 daily returns and ≥3 downside days:
        mean_m = mean(daily returns in m)
        downside days = {r_d ≤ mean_m}
        downside_var(m) = mean((r_d - mean_m)^2 over downside days)
        monthly_ret(m) = month-end close pct_change
B_m = zeros; diag = zeros
for i, date in enumerate(stats.index) from i = 1:
    denom = stats.downside_var[i]                       # just-ended month
    if NaN: continue
    pairs = [(r_k, r_k/max(downside_var[k-1],1e-12)) for k=1..i, valid]
    if len(pairs) < 36: continue
    c = std(unmanaged r_k, ddof=0) / std(raw managed, ddof=0)
    if NaN or 0 denom: continue
    w = clip(c / max(denom,1e-12), 0, 1.0)
    B_m[date, SPY] = w;  B_m[date, BIL] = 1 - w
B_sig = B_m ffill-reindexed onto daily index from first valid signal
# Convention A: signal at month-end m is held during month m+1
each month-end's weights take effect the next trading day, held all month
```
