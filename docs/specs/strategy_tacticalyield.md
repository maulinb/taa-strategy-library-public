# Implementation Spec — Meb Faber's Tactical Yield

**File:** `strategy_tacticalyield.py` (class `TacticalYield`)
**Source:** AllocateSmartly, "Meb Faber's 'Tactical Yield', Simple and
Intuitive" (+ Meb Faber, "T-Bills and Chill... Most of the Time");
local PDF `docs/literature/priority/allocatesmartly-faber-tactical-yield.pdf`.
**Replication status:** verified replication — AllocateSmartly's rules
are fully specified; the yield-series proxies are the file's own
labeled spec (see ASSUMPTIONS A1–A4).
**Spec scope:** the single registry mode `tacticalyield_standard`.

## 1. Modes

| Mode | Description |
|---|---|
| `tacticalyield_standard` | Faber's yield-premium bond timing: 50% IEF when the term premium is in the top half of its expanding history, 50% LQD when the credit premium is, remainder BIL |

Per-mode parameters (from `TACTICALYIELD_MODE_REGISTRY`):

| Parameter | Value |
|---|---|
| `tickers` (roles) | treasury=IEF, corporate=LQD, cash=BIL |
| `sleeve` | 0.5 (50% per premium leg) |
| `cutoff` | 0.5 (top half of expanding history) |

## 2. Universe (exact tickers and roles)

**Roles** (per-algorithm, declared in the registry):
- `treasury` = `IEF` (US Treasuries, 7–10Y)
- `corporate` = `LQD` (US investment-grade corporate bonds)
- `cash` = `BIL` (the spec says "cash"; BIL is the project's standard
  cash proxy, A3)

Full traded universe = the 3 tickers. If any is missing from the panel
the code raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for IEF/LQD/BIL from the runner's
  price panel.
- **Yields (FRED):** 10Y Treasury = FRED `GS10`; 3M T-bill = FRED
  `TB3MS`; IG corporate yield = Moody's seasoned **BAA** (A1), falling
  back to Moody's **AAA** if BAA is unavailable. (ICE BofA IG effective
  yield was unusable — FRED served only ~2 years.) AllocateSmartly's
  exact series is undisclosed.
- **Publication lag:** month-M FRED prints are treated as observable
  for the month-M signal only **after a 1-month shift** — the signal at
  month-end M uses the M−1 print (fixed Oct 13 2026; same treatment as
  strategy_sentinel.py A4). Note this differs from docstring assumption
  A2 ("Month-M values treated as observable at month-M close") — the
  CODE governs: shifted by 1 month (see §11 note 1).
- **Month alignment fix (FX-TACYLD-01):** FRED monthly rows are dated
  the 1st of the month; exact-date reindexing onto last-trading-day
  labels matched nothing (all flags NaN → zero weights → 0% CAGR). The
  code aligns by **calendar month**: flags are grouped to
  `index.to_period("M")`, reindexed onto the price month-ends, and
  forward-filled.

## 4. Signal computation (per month-end decision date T)

1. Monthly premiums (after the 1-month shift):
   - term premium = GS10 − TB3MS
   - credit premium = BAA (or AAA) − TB3MS
2. Expanding top-half flag per premium series:
   `rank[t] = mean(premium[:t] ≤ premium[t])` (inclusive history
   through t); flag = `rank ≥ cutoff (0.5)`. NaN until 12 monthly
   observations exist (warmup: no signal).
3. Flags are aligned to price month-ends by calendar month and
   forward-filled.

## 5. Portfolio construction (per month-end T)

- term flag true → 50% IEF; credit flag true → 50% LQD;
  BIL = 1 − 0.5×(#true flags).
- If either flag is NaN (insufficient premium history): **no position**
  (all-zero row — warmup; the runner trims leading all-zero rows).
- Non-zero rows sum to exactly 1.0 (asserted to 1e-10; violation is a
  hard `RuntimeError`).
- Convention A: `B_m[T]` is the decision at month-end close T (for
  month M+1); forward-filled to daily; the runner's single
  `B.shift(1)` applies the one-day execution lag. (Fixed Oct 13 2026:
  was pre-shifted.)

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| "Top half of history" | `rank ≥ 0.5` where rank = inclusive expanding percentile; strict ≥ |
| Warmup | Flags NaN until 12 monthly premium observations |
| Publication lag | 1 month (signal at month-end M uses the M−1 FRED print) |
| Sleeve size | 0.5 per premium leg; remainder to cash |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 15` (runner planning).
- **Internal gates:** each price asset needs ~252 daily observations
  (`compute_valid_start_date`); each premium needs 12 monthly
  observations before flags go non-NaN.
- The daily track record starts at the later of the price gate and the
  first valid premium flag (`compute_valid_start_date`).
- `from_registry(mode)` without an explicit `fred=` argument
  self-fetches the FRED series via `load_fred_with_fallback`; without
  them it raises `ValueError`.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Positions are set at month-end and
  held until the end of the following month.
- **Signal → execution:** decision at month-end close T applies to
  month M+1, effective the next trading day (Convention A).

## 9. Reference results (for validation, not for fitting)

From the code docstring:

- **Ours (tacticalyield_standard):** 3.72% CAGR / 0.72 Sharpe /
  −17.54% MaxDD (2007-06-01 → 2026-10-09).
- **AllocateSmartly:** no hard numbers in the text (charts only);
  qualitative claim "bond-like returns at substantially less risk" —
  consistent with the above.

## 10. Known deviations from the source

1. **A1:** corporate yield = Moody's seasoned Baa (FRED BAA, monthly),
   the broadest long-history IG proxy for LQD's universe; falls back to
   Moody's AAA. (ICE BofA IG effective yield was unusable via FRED.)
2. **A2/A3 (see §11 note 1):** code applies a 1-month publication lag;
   cash = BIL (3M T-bill ETF).
3. **A4:** real-ticker start ~2002–2007 (IEF/LQD/BIL inception) vs
   AllocateSmartly's 1930 backtest (spliced yields + proxy returns).

## 11. Notes and ambiguity flags

1. **Publication-lag conflict between docstring text and code (follow
   the CODE):** docstring assumption A2 says "Month-M values are treated
   as observable at month-M close," but `_monthly_premiums()` applies
   `.shift(1)` with the comment "the month-M FRED print is published in
   early M+1, so the signal at month-end M uses the M-1 print (Fixed Oct
   13 2026)." The code's 1-month lag is the implemented behavior.
2. **No module-level `MODE_REGISTRY` alias.** The file defines only
   `TACTICALYIELD_MODE_REGISTRY` (line 134) and never assigns a plain
   `MODE_REGISTRY`. If the runner discovers modes via a module-level
   `MODE_REGISTRY` name, this mode would be invisible to it (same
   pattern as `strategy_tacticalpp.py` / `strategy_taylor3day.py`).
3. FX-TACYLD-01 month-alignment fix is load-bearing: without the
   calendar-month grouping the flags were all-NaN and the strategy
   produced 0% CAGR. Do not replace with exact-date alignment.

## 12. Panel contract

**No `prepare_panel` override.** The strategy consumes the runner's
panel (`run(S)` → `strip_until_all_tickers_valid(S)` →
`run_daily_direct(S_clean)`) and therefore relies on the runner's
default panel contract (trim to the common valid period). FRED yields
arrive through a separate channel (`fred` dict / `load_fred_with_fallback`)
and are unaffected by the price-panel contract.

## 13. Pseudocode

```
INPUT: daily closes for IEF, LQD, BIL; FRED monthly GS10, TB3MS, BAA (fallback AAA)
term = (GS10 - TB3MS).month_end().shift(1)      # 1-month publication lag
credit = (BAA - TB3MS).month_end().shift(1)
for each premium series p:
    for each month t with >= 12 obs through t:
        rank[t] = mean(p[:t] <= p[t]); flag[t] = (rank[t] >= 0.5)
align flags to price month-ends by calendar month (ffill)
for each month-end T (price month-ends):
    if term flag or credit flag is NaN: emit all-zero row (warmup)
    else:
        w[IEF] = 0.5 if term flag else 0
        w[LQD] = 0.5 if credit flag else 0
        w[BIL] = 1 - w[IEF] - w[LQD]
    assert sum(w) == 1.0 on non-zero rows
    emit w (decision at close T, for month M+1; effective next trading day)
```
