# Implementation Spec — Median Duration Rotation (MDPI JRFM, Treasury companion)

**File:** `strategy_medianduration.py` (class `MedianDuration`)
**Source:** "'Duration Rotation in U.S. Treasury Fixed-Income ETFs:
Evidence for a 'Median' Strategy," *J. Risk Financial Manag.* (MDPI) —
Treasury companion to the equity-sector median paper (implemented as
`strategy_mediansector.py`). Reported primary result p = 0.031 — WEAK
evidence; does not survive Bonferroni across all tested configs (the
paper is honest about this).
**Replication status:** labeled reconstruction.
**Spec scope:** the `MedianDuration` class and its single registry mode.
`MEDIANDUR_MODE_REGISTRY` is aliased per-mode into module-level
`MODE_REGISTRY = {k: MedianDuration ...}` (mode → class mapping).

## 1. Modes

| Mode | Rule |
|---|---|
| `medianduration` | Each month-end, rank 4 Treasury duration buckets by trailing 12-month total return; hold the median two (ranks 2–3 of 4) at 50/50 for the next month. Monthly rebalance. |

Registry parameters: `lookback_months = 12` (the paper's primary).
With 4 buckets there is no single median — holding ranks 2–3 is the
labeled adaptation.

## 2. Universe (exact tickers and roles)

Per-mode `tickers` dict:

| Role | Ticker | Duration bucket |
|---|---|---|
| `short` | SHV | 0–1y |
| `short_mid` | SHY | 1–3y |
| `mid` | IEF | 7–10y |
| `long` | TLT | 20y+ |

The class builds `self.buckets = [SHV, SHY, IEF, TLT]` (short → long)
and `self.all_cols = buckets + ["BIL", "TIP"]`.

**Reviewer flag:** `DATA_SOURCES["yahoo"]` declares BIL, IEF, SHV, SHY,
TIP, TLT — but **BIL and TIP are vestigial frame padding, never held**
(the code comment says so explicitly: "preserved so the output weight
frame keeps its exact columns"). The signal uses only the 4 buckets.
Declaring two extra tickers widens the default panel trim (§7) with
zero strategy benefit.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`).
- **Signal calendar:** month-end closes via
  `trading_calendar.month_end(X, "last")` (last trading day of each
  calendar month).
- **Score:** 12-month total return `ret12 = px_m[bk] /
  px_m[bk].shift(12) − 1.0` at each month-end (causal; needs 12 prior
  month-ends).
- **Interface note:** this class implements the legacy **`weights(X)`**
  interface (not `run_daily_direct`); base `Algo.run` calls it via
  `_convert_prices` → `weights()`.

## 4. Signal computation (per month-end T)

1. `bk` = buckets present in the panel (need all 4, else the whole
   frame stays 0.0).
2. `ret12(T)` = 12-month total return per bucket.
3. `s = ret12.loc[T].dropna()`; if fewer than 4 valid → skip (row stays
   0.0).
4. `ranked = s.sort_values(ascending=False).index.tolist()`;
   `mid2 = ranked[1:3]` (ranks 2–3 of 4).
5. `w.loc[T, mid2] = 0.5` each.
6. **Pre-validity zeroing:** `w.loc[px_m.index < first_valid] = 0.0`
   where `first_valid` = max over buckets of first valid index — no
   weights before all buckets have data.

**Tie-breaking: NOT deterministic.** Ranking uses
`s.sort_values(ascending=False)` with the pandas default
(`kind="quicksort"`). Tied 12-month returns are ordered arbitrarily —
flagged for the reviewer (same non-determinism note as mamabear; the
pilot spec's determinism bar is not met).

## 5. Portfolio construction

- Each month holds exactly the two median buckets at 50/50; the BIL/TIP
  columns are always 0.0. Weights sum to 1.0 on signal rows.
- Fully invested in Treasuries at all times; no cash, no leverage.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Rank ties (12m returns) | Unspecified — pandas default quicksort order (non-deterministic); reviewer note |
| Fewer than 4 valid 12m scores | Row skipped (stays 0.0) |
| Fewer than 4 buckets in panel | Whole frame 0.0 |
| Before all buckets valid | Rows forced to 0.0 |

## 7. Warmup, validity, start of track record, and panel contract

- No explicit `min_history_months` (Algo default 0); the binding
  warmup is the **12-month lookback** plus bucket inception.
- **Binding constraint:** SHV inception (Jan 2008) — the file's
  assumption A3 notes "SHV inception 2007 constrains the window start"
  (SHV launched Jan 2008; first 12m score ≈ Jan 2009).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: runner trims to the
  common valid period (`dropna(how="any")` over the 6 declared columns
  — SHV, SHY, IEF, TLT, **plus the vestigial BIL and TIP**). The
  strategy additionally zeroes all rows before every bucket has data
  (§4 step 6), so the effective track record starts at the
  all-buckets-valid date regardless.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, full rebalance every month-end.
- **Signal → execution (Convention A):** `weights()` returns
  decision-date weights (`w_m.reindex(X.index, method="ffill")`); the
  runner applies the single execution shift `B.shift(1)` — no internal
  shift in the strategy (the old internal `shift(1)` was removed Oct
  2026; it had delayed each monthly signal by a day).

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (the paper notes execution costs of 0.5–3.0 bps half-spread
  are "nearly inconsequential").

## 10. Reference results (for validation, not for fitting)

File docstring: "Ours 2.16%/0.44 (per Oct 10 notes) — weak"
(CAGR / Sharpe; window unstated).

**STALE — re-run before quoting.** The figures are second-hand ("per
Oct 10 notes"), undated, window-unspecified, and predate the Oct-2026
execution-shift fix (§8). Do not quote 2.16%/0.44 as current until
regenerated on the present code path. The paper's own primary result
(p = 0.031, not Bonferroni-surviving) sets the prior: weak evidence.

## 11. Known deviations from the source

- **A1:** 4-bucket universe (SHV/SHY/IEF/TLT); the paper tests more
  configs.
- **A2:** 12-month lookback (the paper's primary); median = ranks 2–3
  equal-weight (labeled adaptation — with 4 buckets there is no single
  median).
- **A3:** monthly month-end signals, applied next month (no lookahead).
- Vestigial BIL/TIP columns (§2) are an implementation artifact, not
  from the paper.

## 12. Pseudocode

```
INPUT: daily closes incl. SHV, SHY, IEF, TLT (+ vestigial BIL, TIP columns)
       (default-trimmed panel)
px_m = month_end closes (last trading day per calendar month)
ret12 = px_m[buckets] / px_m[buckets].shift(12) - 1.0
w = zeros(px_m.index x all_cols)
for each month-end T:
    s = ret12(T).dropna()
    if len(s) < 4: continue
    ranked = s sorted descending (ties: quicksort order — non-deterministic)
    mid2 = ranked[1:3]                    # ranks 2-3 of 4: the "median"
    w[T, mid2] = 0.5 each
first_valid = max over buckets of first valid index
w[dates < first_valid] = 0.0
B = w forward-filled on the daily index (BIL/TIP columns stay 0.0)
# runner applies B.shift(1): month-end-T weights effective from next trading day
portfolio daily return: r(d) = sum_i B[i](d-1) * (P_i(d)/P_i(d-1) - 1)
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_medianduration.py`; stale docs are worse than no docs — mark
"needs review" over wrong.
