# Implementation Spec — Protected Adaptive Asset Allocation (PAAA)

**File:** `strategy_paaa.py` (class `PAAA`)
**Source:** Bellu, R. & Conversano, C. (2020), "Protected Adaptive Asset
Allocation," Finance Research Letters 32. DOI 10.1016/j.frl.2019.01.007.
**Replication status:** LABELED RECONSTRUCTION — built from the paper's
title, abstract, and described rules only (the implementer did not have
the full paper text). The momentum-index formula, the binary cash trigger,
and the universe are OUR SPEC, invented for this file; this must never be
attributed as a verified replication.
**Spec scope:** `PAAA_MODE_REGISTRY` and its two modes.

## 1. Modes

| Mode | Description |
|---|---|
| `paaa_base` | Momentum index + cash protection: index > 0 → equal-weight risky basket; index <= 0 → 100% SHY |
| `paaa_noprotect` | Control: same allocation logic but never moves to cash (stays invested) — isolates the value of the protection leg |
| `paaa_base_ext` | Same rule as `paaa_base`, risky basket VNQ→VGSIX |

**Batch E2 `_ext` mode (Nov 25, 2026; low-drawdown audit §2):**
`paaa_base_ext` is the `paaa_base` rule with VNQ→VGSIX in the risky
basket (both track the MSCI US REIT index — a same-index fund splice).
Seam: VGSIX first valid 1996-05-13; window starts 2004-04-30 (EEM Apr
2003 + 12m 12-1 momentum). Measured overlap cost (total-return legs,
2004-09-29→2026-11-23): VGSIX trails VNQ by −0.10pp/yr CAGR,
monthly-return corr 0.994. Runner-verified (FILE_FILTER trial run 2,
Nov 25, 2026, EXIT=0, 79 runs, 0 omitted): 2004-04-30→2026-10-31,
9.28%/0.84/MaxDD-d −21.83% (MaxDD-m −21.83%), monthly leg (monthly
series ends Oct 2026). Overlap vs `paaa_base`
(2005-09-30→2026-10-31) −0.01pp CAGR — PASS (reproduces to the digit
at 2dp).

### Per-mode parameter table

| Parameter | `paaa_base` | `paaa_noprotect` |
|---|---|---|
| `protect` | True | False |
| Risky basket | SPY, EFA, EEM, VNQ | same |
| Cash ticker | SHY | SHY (never held) |

## 2. Universe (exact tickers and roles)

**Roles (per-algorithm, from `PAAA_MODE_REGISTRY[mode]["tickers"]`):**

| Role | Ticker(s) | Meaning |
|---|---|---|
| `risky` | `SPY, EFA, EEM, VNQ` | Broad equity basket (US large, developed ex-US, emerging, REITs); held equal-weight when the index is positive |
| `cash` | `SHY` | T-bill cash protection leg (1–3 Year Treasury ETF); 100% when the index is negative |

`RISKY` and `CASH` module constants mirror the registry. `required_tickers()`
returns `["SPY", "EFA", "EEM", "VNQ", SHY]`.

## 3. Data inputs and point-in-time timing

- **Prices:** `data/taa_prices.csv` (via `ensure_cache`), loaded inside
  `_load_prices()` — the file's `run()` ignores the runner's panel `S`
  and self-loads. `PRICE_TYPE = "ratio"`; `_monthly_weights` uses
  `resample("ME").last()` month-ends on that panel.
- **Signal calendar:** calendar month-ends from `taa_prices.csv`.
- **Formation:** classic 12-1 — every return lookback skips the most
  recent month (`pct_change(k).shift(1)`), point-in-time by construction.

## 4. Signal computation (per calendar month-end m)

1. **Per-asset composite momentum:** for each risky asset,
   `comp = (r12 + r6 + r3)/3`, where r12/r6/r3 are the trailing 12m, 6m,
   3m returns, each skipping the latest month (12-1 formation).
2. **Basket-wide momentum index:** `idx = mean(comp)` across the 4 risky
   assets.
3. **Validity:** rows require all four composites non-NaN (full 12m
   history); invalid rows are dropped (no weights).
4. **Binary trigger:**
   - `paaa_base`: idx > 0 → 1/4 to each risky asset; idx <= 0 → 100% SHY.
     (idx == 0 exactly → cash since 2026-11-17; it previously fell through
     both masks and left an all-zero weight row. No historical month has
     idx == 0.0 — min |idx| = 1.5e-4 over 254 valid months — so no
     reported result changes.)
   - `paaa_noprotect`: idx > 0 → 1/4 each; idx ≤ 0 → 1/4 each (stays
     invested; the `~long_mask` catch covers idx ≤ 0).
5. Weights are monthly; the monthly equity series compounds `Bm ×
   month returns` directly in `run_monthly_direct`.

## 5. Portfolio construction

- Equal 1/4 to each risky asset when risk-on; 100% SHY when risk-off
  (base mode). No partial hedges, no bands, no leverage.

## 6. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, calendar month-end.
- **Signal → execution:** Convention A with a twist — `Bm` above is
  "held during month m" (decided at end of m−1); `run_monthly_direct`
  relabels each row back one month (`B_out.index = Bm.index − MonthEnd(1)`)
  so that B[t] = weights decided at t and the runner's B.shift(1)
  applies them to the correct month.
- This strategy's `run()` path is monthly-direct (equity computed from
  monthly returns), not the daily B/X path; X is the monthly gross-return
  panel.

## 7. Warmup

- No `min_history_months` set. Effective warmup: 13 calendar month-ends
  (pct_change(12).shift(1) needs 12 full months before the signal month;
  invalid rows dropped).

## 8. Panel contract

- **No `prepare_panel` override; contract effectively moot:** `run(S)`
  ignores its argument entirely and calls `run_monthly_direct()`, which
  self-loads `data/taa_prices.csv`. The runner's trim-to-common-valid
  panel never reaches the strategy's logic.
- Not PIT_MANAGED, not SELF_LOADING in name — but in practice fully
  self-loaded (CSV from ensure_cache; also listed in DATA_SOURCES).

## 9. Reference results (for validation, not for fitting)

Docstring (Oct 12, 2026), observed window **2005–2026**:

- `paaa_base`: **8.58% CAGR**, **−21.98% MaxDD**
  (peak 2007-10-31, trough 2008-06-30, recovered 2009-11-30; second
  episode: peak 2021-12-31, trough 2023-10-31, −21.11%, recovered
  2025-06-30). **Sharpe not recorded in docstring — re-run before quoting.**
- `paaa_noprotect`: **8.00% CAGR**, **−57.98% MaxDD**
  (peak 2007-10-31, trough 2009-02-28, recovered 2013-01-31).
- The cash leg cut the worst drawdown by ~36pp at a +0.58pp CAGR gain.
- No published figures exist to validate against (the paper's
  performance tables were unavailable).

## 10. Known deviations / ambiguity flags

1. **Momentum-index formula, trigger threshold (index > 0), 100%-cash
   spec, and universe are OUR INVENTIONS** from the abstract's
   description ("a momentum index capturing short-run market dynamics,
   combined with explicit cash protection during negative market periods").
2. **idx == 0 falls through to zero weights** in `paaa_base`
   (long_mask is `idx > 0`, cash_mask is `idx < 0`). Measure-zero in
   practice, but a builder must replicate the exact masks.
3. **Sharpe not recorded** in the docstring for either mode — re-run
   `python3 strategy_paaa.py` before quoting.
4. `run()` ignores the runner's panel S — anyone calling the strategy
   through `run()` gets the CSV's full history regardless of what the
   runner passes. Note it in any runner integration.
5. The GFC drawdown came from a single whipsawed re-entry (June 2008:
   index briefly positive at end-May, strategy re-entered 100% risky
   and ate the June crash) — binary triggers re-enter on noise bounces.

## 11. Pseudocode

```
INPUT: monthly month-end closes from data/taa_prices.csv for SPY EFA EEM VNQ SHY
for each calendar month-end m:
    r12 = ret over prior 12m skipping latest month   # pct_change(12).shift(1)
    r6  = pct_change(6).shift(1);  r3 = pct_change(3).shift(1)
    comp_i = (r12_i + r6_i + r3_i)/3  for each risky asset
    if any comp NaN:  no weights; continue
    idx = mean(comp)
    base:       w = 1/4 each risky if idx > 0; 100% SHY if idx < 0; zero if idx == 0
    noprotect:  w = 1/4 each risky always
# Bm row for month m is "held during m"; relabel to (m - 1 month) so the
# runner's B.shift(1) applies the decision at the correct month
```
