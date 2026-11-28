# Implementation Spec — Volatility-Managed Portfolios (Moreira & Muir 2017, ^GSPC)

**File:** `strategy_vmm.py` (class `VolManagedAlgo`)
**Source:** Alan Moreira & Tyler Muir (2017), "Volatility-Managed
Portfolios", Journal of Finance; DOI 10.1111/jofi.12513.
**Replication status:** "verified replication" per the docstring, but
**no replication run is on file** (docstring: "No replication run on
file — compare vs SPY B&H on any common window"). (The superseded
"Validation: ... 5.66%/0.45/−38.06% t+2 double-lag path" line belongs
to `strategy_volmanaged.py`'s docstring, not this file's — see that
spec's §11.) Treat the replication as code-complete but not
independently re-validated here.
**Spec scope:** the `VolManagedAlgo` implementation and its single
registry mode `vmm`. (Note: this is a DIFFERENT file from
`strategy_volmanaged.py`, which implements Moreira–Muir on SPY with
additional vol-targeting modes; see that spec.)

## 1. Modes

| Mode | Underlying | Leverage cap |
|---|---|---|
| `vmm` | `^GSPC` | 3.0 (documented deviation from the paper's unconstrained main results) |

`VMM_MODE_REGISTRY` is aliased as `MODE_REGISTRY`. Label: "Volatility-Managed Momentum".

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (registry `"tickers": {"underlying": "^GSPC"}`):

| Role | Ticker | Purpose |
|---|---|---|
| `underlying` | `^GSPC` | S&P 500 index — the only asset, vol-scaled |

`required_tickers()` returns `["^GSPC"]`. The registry was fixed in
2026-10-15 (#66): it previously declared `{"cash": "BIL"}`, which made
runner ticker discovery return only BIL, so the main loop silently
computed vol-managed weights on a T-bill ETF. The strategy never touches
cash. `run()` selects the `^GSPC` column explicitly (the old
`S.iloc[:, 0]` fallback remains only when `^GSPC` is absent and S is a
DataFrame — see §12).

**QUIRK (as-is):** the result frames use the column label `"GSPC"`, not
`"^GSPC"` — `B = pd.DataFrame({"GSPC": daily_weights})` and
`P = daily_prices.to_frame("GSPC")`. The runner column contract
therefore sees `GSPC`, not the declared `^GSPC`. Flagged: needs review
that the library path aligns these (the pre-#66 bespoke
`run_all_strategies.py` block that consumed this file was removed; the
docstring claims the registry path "matches the old bespoke ^GSPC output
exactly").

## 3. Data inputs and point-in-time timing

- **Prices:** daily ^GSPC adjusted closes (yfinance; `DATA_SOURCES`
  yahoo = `^GSPC`). `main()` downloads from 2005-01-01.
- **Monthly RV:** sum of squared **daily simple returns** within each
  calendar month; a month with fewer than `min_days_per_month = 15`
  daily observations → RV = NaN.
- **Prior-month RV** (`rv_prev = RV.shift(1)`) scales the current month —
  the weight for month t+1 uses only daily returns through the last day
  of month t (no lookahead in the weights themselves).
- **The scaling constant `c` is full-sample (ex-post):** `c =
  std(monthly_ret) / std(raw_managed)` with `ddof=0`, computed over the
  entire available history — exactly the paper's volatility-matching
  calibration (`Var(managed) = Var(BH)`), and therefore NOT tradable.
  (Flagged as a known paper-spec property, not a code bug.)

## 4. Signal computation (per calendar month m)

Let `r_d` be daily simple returns of ^GSPC, `f_m` the compounded monthly
return (month-end to month-end).

- `RV_m` = Σ_{d ∈ month m} r_d² (NaN if < 15 daily obs).
- `rv_prev_m` = `RV_{m−1}`, clipped below at `rv_floor = 1e-6`.
- Raw (pre-c) weights: `1 / rv_prev_m`; raw managed returns =
  `(1/rv_prev) × f_m`.
- `c = std(f_m) / std(raw_managed)` (ddof=0, full sample; `c = 1.0` if
  the raw managed std is 0).
- Final monthly weight: `w_m = c / rv_prev_m`, then **clipped to
  [0.0, 3.0]** (the lower clip is a no-op since `c/RV > 0` always; the
  upper clip is the documented deviation from the paper's unconstrained
  spec). `set max_leverage=None to disable cap (paper main results)`.
- Months with NaN RV → weight NaN → dropped from `monthly_ret_valid`;
  `monthly_weights` covers only valid months. In the daily loop, any
  month absent from `monthly_weights` (NaN-RV months as well as
  pre-first-valid months) takes the `KeyError` fallback → weight 1.0
  (fully invested), never 0.0.

`run()` raises `ValueError("Not enough monthly data")` if fewer than 12
valid months.

## 5. Portfolio construction (per trading day d in month m)

- Daily weight = the monthly weight `w_m`, constant every day of the
  month (mapped via calendar-month period → `period.to_timestamp("M")`
  lookup against the monthly weight index).
- **Days before the first valid month:** weight = **1.0** (the `KeyError`
  fallback in the daily loop), i.e. the track record starts at the panel
  start with 100% ^GSPC exposure — NOT zero. (The first valid month
  needs a prior month's RV, so roughly the first two calendar months run
  at 1.0.)
- Weights are long-only by construction (`c/RV ≥ 0`, clipped at 0);
  weights > 1.0 represent leverage (there is no explicit cash/borrow
  leg in B — the column is just the ^GSPC weight; X is the ^GSPC gross
  return).

## 6. Tie-breaking and comparison-edge summary (normative)

No ranking or tie logic. Edge rules: month with < 15 daily obs → RV NaN
→ no weight that month; `rv_floor = 1e-6` prevents division by zero;
`max_leverage = 3.0` cap (constructor arg; `None` disables).

## 7. No additional gate

No recession gate, no momentum filter — pure volatility scaling, always
invested.

## 8. Warmup, validity, and start of track record

- The first monthly weight needs a prior month's RV: effectively ~2
  calendar months of daily history before the first scaled weight.
- `run()` prints `c`, the buy-and-hold monthly std, the raw managed
  monthly std, and the first 12 monthly leverage weights to stdout on
  every call (**quirk: library-run log noise**).
- `main()` computes its own equity via `build_equity_and_returns`
  (`B.shift(1) × (X−1)`), and also plots a 4-panel dashboard via
  matplotlib (top-level `matplotlib` imports in the library file).

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly. Each month's weight is decided from the prior
  month's realized variance and held constant daily through the month.
- **Signal → execution:** B is the daily weight for the month; the
  library/standalone convention `(B.shift(1) × (X−1))` applies the
  decision-day weight to the next day's return (the paper's
  `f^σ_{t+1} = (c/σ²_t)·f_{t+1}`).
- X = daily price ratios via `self._convert_prices(P, method="ratio",
  replace_missing=self.REPLACE_MISSING)` with `REPLACE_MISSING = True`.

## 10. Worked example

Month m (March): 21 daily returns, Σ r_d² = 0.004. `rv_prev` for April =
0.004. Suppose the full-sample calibration gives `c = 0.0012`.

- April weight = `0.0012 / 0.004 = 0.30` (30% ^GSPC).
- A calm month with RV = 0.0002 → weight = `0.0012 / 0.0002 = 6.0` →
  clipped to **3.0**.
- The 3.0 (or 0.30) is held every trading day of April; returns earned
  from the day after the weight takes effect.

## 11. Reference results (for validation, not for fitting)

- Docstring: **"No replication run on file"** — no per-mode
  CAGR/Sharpe/MaxDD is quoted for this file's current code path.
- Related reference: the SIBLING file `strategy_volmanaged.py` reports
  for its `moreiramuir` (2x cap, SPY, 2000-01-31 → 2026-10-12):
  7.06% / 0.58 / −22.33%; `moreiramuir_uncapped`: 7.37% / 0.46 /
  −42.22%. Those are the volmanaged file's numbers, NOT this file's —
  do not attribute them to `strategy_vmm.py`.

## 12. Known deviations from the paper / code notes

1. **3x leverage cap** vs the paper's unconstrained main results
   (constructor param `max_leverage=3.0`; `None` = paper spec).
2. **`c` is calibrated full-sample** (ex-post volatility matching) —
   paper spec, not tradable.
3. **Pre-first-valid-month daily weight = 1.0** (KeyError fallback),
   i.e. starts fully invested rather than flat.
4. **Result columns are labeled `GSPC`, not `^GSPC`** — needs review
   against the runner's column contract (flagged in §2).
5. **Docstring `DRAWDOWN ANATOMY` is generic rotation-strategy text**
   ("Ranking cannot help when every candidate is negative...") that
   does not describe volatility-scaling behavior — **stale
   documentation, flagged**.
6. `run()` prints calibration diagnostics to stdout on every call.
7. The old `S.iloc[:, 0]` column fallback remains as a last resort when
   `^GSPC` is not among S's columns — the exact pattern that caused the
   #66 BIL incident; it can only fire now when the column is missing
   entirely (fail-loud would be safer).

## 13. Pseudocode

```
INPUT: daily ^GSPC closes P
r = P.pct_change().dropna()
f_m = compounded monthly returns (month-end to month-end)
RV_m = Σ_{d in month m} r_d², NaN if < 15 daily obs
rv_prev = RV_m.shift(1).clip(lower=1e-6)
c = std(f_m, ddof=0) / std((1/rv_prev)·f_m, ddof=0)   # full-sample, ex-post
w_m = clip(c / rv_prev, 0, 3.0); reindex to all month-ends, NaN→0
for each trading day d in calendar month m:
    B[d, "GSPC"] = w_m if m has a weight else 1.0     # pre-first-valid fallback
X = daily price ratios of P
# daily weights applied to next day's return: r(d) = B(d−1) × (X(d) − 1)
```
