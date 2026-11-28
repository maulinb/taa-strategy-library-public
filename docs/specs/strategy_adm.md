# Implementation Spec — Accelerating Dual Momentum (ADM), Engineered Portfolio

**File:** `strategy_adm.py` (class `AcceleratingDualMomentum`)
**Source:** Engineered Portfolio, "Accelerating Dual Momentum" (via AllocateSmartly public specification, "TAA Strategy: Accelerating Dual Momentum"; follow-up "Accelerating Dual Momentum Redux"); local PDF `docs/literature/priority/allocatesmartly-accelerating-dual-momentum.pdf`.
**Replication status:** verified replication of the public spec (original version; the author's later "Engineered Dual Momentum" revision is NOT implemented).
**Spec scope:** the single registry mode of `strategy_adm.py`.

## 1. Modes

| Mode | Risky pair | Defensive pair | Difference |
|---|---|---|---|
| `adm_standard` | SPY vs SCZ | TLT vs TIP | — (only mode) |

`ADM_MODE_REGISTRY` carries one entry; `from_registry("adm_standard")` accepts per-call `risky=` / `defensive=` kwargs, but the spec covers the registry default.

## 2. Universe (exact tickers and roles)

**Risky (equity momentum race):** `SPY` (US large-cap), `SCZ` (international small-cap).
**Defensive (fallback):** `TLT` (long Treasuries), `TIP` (TIPS).
All traded universe = `["SCZ", "SPY", "TIP", "TLT"]` (order in `DATA_SOURCES`; the class builds `all_assets = risky + defensive` = `["SPY", "SCZ", "TLT", "TIP"]` and `investable = sorted(set(...))`).
The strategy holds 100% of the portfolio in exactly one asset at all times (when live). If any of the 4 is missing from the input panel, `compute_valid_start_date` raises `ValueError` (fail loudly).

## 3. Data inputs & point-in-time timing

- **Prices:** daily total-return (split/dividend-adjusted) closes.
- **Signal calendar:** last observed trading-day row within each calendar month (group daily rows by `to_period("M")`, take `tail(1)` of each group — NOT `resample("ME")`).
- **No external inputs** (no FRED, no FMP).
- **Pre-trim:** the runner's panel preparation hands the strategy a panel already trimmed to the first all-tickers-valid date (default contract, §8); `run()` additionally calls `strip_until_all_tickers_valid(S)` as a safety (no-op under the default contract).

## 4. Signal computation (per signal date T = month-end)

Let P_i(T) be the month-end close of ticker i at T.

**Momentum score** (A1): score_i(T) = (r1_i(T) + r3_i(T) + r6_i(T)) / 3, where
r_k = `prices_m.pct_change(k)` (simple k-month total return ending at T). Requires 7 valid month-end closes (r6 needs 7 closes); with fewer, the row is skipped (zero weights, warmup).

Decision (strict comparisons, in code order):
1. If score(SPY) > score(SCZ) **and** score(SPY) > 0 → hold SPY.
2. Else if score(SCZ) > score(SPY) **and** score(SCZ) > 0 → hold SCZ.
3. Otherwise → hold whichever of TLT vs TIP has the highest 1-month total return r1(T).

**Edge semantics:**
- A score NaN on either risky asset (or either defensive r1) → the whole month is skipped (zero weights); no fallback guess is made.
- Exactly-0 scores are NOT positive: `score > 0` is strict, so 0.0 sends the month to the defensive fallback.
- Defensive fallback tie: `drow.idxmax()` — pandas returns the first maximum in column order (`["TLT", "TIP"]` via `self.defensive`), so TLT wins an exact r1 tie. Not a defined rule — pandas behavior.

## 5. Portfolio construction

Single-asset 100%: the chosen ticker receives weight 1.0; all others 0.0. The monthly weight frame `B` is validated: every non-zero row sums to 1.0 within 1e-6 (hard error otherwise).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| SPY vs SCZ score tie | Neither strict `>` fires → defensive fallback |
| Score exactly 0.0 | Not > 0 → defensive fallback |
| TLT vs TIP r1 tie | `idxmax` first-maximum → TLT (pandas behavior, undocumented) |
| Any NaN in the needed scores | Month skipped (zero weights) |

## 7. Gates/filters

The `score > 0` absolute-momentum gate on the winner is the only filter. No volatility, regime, or drawdown gates. (`DATA_SOURCES` has no `fred`/`fmp` entries.)

## 8. Warmup, validity, and start of track record

- **Warmup:** 7 month-ends of history (r6 needs 7 closes). `min_history_months=7`. The first 6 month-ends of the input panel emit zero weights.
- **Valid start:** `compute_valid_start_date` = the 7th valid month-end of each ticker (the max across the 4), i.e. the first month-end where every ticker has 7 trailing month-ends. In the reference data this is 2008-06-30 (binding on SCZ, inception Jan 2007).
- **Track record:** starts 2008-06-30; positions effective and first returns on the **next trading day** (Convention A, T+1).
- **Panel contract:** DEFAULT — the runner trims to the common valid period before calling the strategy. Benign here: the strategy's own warmup (7 month-ends) is computed on the trimmed panel, and its signals cannot start before the trim date regardless (the trim date is binding via SCZ inception). No `prepare_panel` override exists; none is needed.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly; fully rebalanced every month-end (always a single 100% position when live).
- **Execution:** Convention A (standardized 2026-10-12) — `B_d[t]` = weights decided at close t (monthly weights forward-filled to daily, no internal shift); the runner's `B.shift(1)` applies the one-day execution lag, so the signal at T earns returns from T+1 onward.
- Positions held all month until the next signal; no intra-month trading.

## 10. Worked example

Month-end T: SPY r1=+2.0%, r3=+5.0%, r6=+12.0% → score = 6.33%; SCZ r1=−1.0%, r3=−2.0%, r6=−5.0% → score = −2.67%.
score(SPY) > score(SCZ) and score(SPY) > 0 → hold SPY 100% for the next month.

Alternate: score(SPY) = −1.5%, score(SCZ) = −0.8%. Neither is > 0 → defensive fallback. TLT r1 = +1.2%, TIP r1 = +0.4% → hold TLT 100%.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_adm.py`):
- `adm_standard`: **13.98% CAGR / 0.90 Sharpe / −25.26% MaxDD** (2008-06-30 → 2026-10-16).
Older docstring line (14.05%/0.89/−25.26%, 2008-06-30→2026-10-12) is a standalone smoke run; the CSV row above is the library-run reference.

## 12. Known deviations

1. **Original version only:** the author's revised "Engineered Dual Momentum" (drops the 1-month component, splits across assets when scores are close, adds T-bills) is NOT implemented.
2. **Real-ticker window:** A2 — AllocateSmartly's original test runs from 1990 (index data) with a 1970 follow-up using EFA as the pre-1990 SCZ substitute; the implementation uses real SCZ (inception 2007), so the backtest starts 2008-06-30.
3. **Overfit flag (from the source):** alternate-trading-day analysis showed end-of-month execution is the best of all trading days — a red flag; implemented as specified.
4. **Execution timing:** the spec's "at the close on the last trading day" is implemented as Convention A (T+1) per the library standard (2026-10-12 standardization).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel for SCZ, SPY, TIP, TLT (already trimmed to common valid period)
M = last observed trading-day row of each calendar month          # full panel
prices_m = month-end closes for the 4 tickers
r1, r3, r6 = month-over-month total returns over 1/3/6 months
score = (r1 + r3 + r6) / 3   for SPY and SCZ
for each month-end T in M:
    if fewer than 7 month-ends ≤ T or any needed value is NaN:
        emit zero weights; continue
    if score_SPY(T) > score_SCZ(T) and score_SPY(T) > 0:  asset = SPY
    elif score_SCZ(T) > score_SPY(T) and score_SCZ(T) > 0:  asset = SCZ
    else:  asset = argmax(r1_TLT(T), r1_TIP(T))            # first-max on ties
    emit weight 1.0 on asset, 0.0 elsewhere for month T
forward-fill monthly weights to daily; runner applies one-day execution lag
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
