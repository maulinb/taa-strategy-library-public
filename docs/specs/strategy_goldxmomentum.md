# Implementation Spec — Gold Cross-Asset Momentum (GoldX)

**File:** `strategy_goldxmomentum.py` (class `GoldCrossAssetMomentum`)
**Source:** Cyril Dujava (Quantpedia), "Cross-Asset Price-Based Regimes for
Gold", via AllocateSmartly
(local note: `https://allocatesmartly.com/gold-cross-asset-momentum/`);
BestFolio TAA Scoreboard Sep 2026 (Gold Cross-Asset (GLD+IEF): −6.8% Sep,
−3.9% YTD, +7.1% 1Y).
**Replication status:** verified.
**Spec scope:** the single-registry-mode implementation in
`strategy_goldxmomentum.py`. There are no other classes or modes in the file.

## 1. Modes

| Mode | Rule |
|---|---|
| `goldx_standard` | 12-month GLD total return > 0 **and** 12-month IEF total return > 0 → 100% GLD; otherwise → 100% BIL (cash) |

`lookback_months = 12` is a registry parameter (overridable via
`from_registry`), and `min_history_months = lookback_months + 1`.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| `gold` | GLD |
| `bond` | IEF |
| `cash` | BIL |

`self.investable = sorted({gold, bond, cash})` = `[BIL, GLD, IEF]`.
If any of the three is missing from the input price panel,
`compute_valid_start_date` raises `ValueError` (fail loudly — never
silently drops a ticker).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted; e.g.
  Yahoo Finance `auto_adjust=True` closes).
- **Signal calendar:** signals are computed on month-end closes obtained as
  `prices.groupby(index.to_period("M")).tail(1)` — the actual last trading
  day of each calendar month, not a resampled calendar month-end.
- **12-month return:** `ret_12m = prices_m.pct_change(lookback_months)` on
  those month-end closes (total-return, month-end to month-end). The
  return for signal month-end T uses closes at T and T−12.
- **No other data inputs.** No macro series, no fundamentals.

## 4. Signal computation (per signal month-end T)

For each month-end T with non-NaN 12-month returns on both GLD and IEF:

- If `ret_12m[GLD](T) > 0` **and** `ret_12m[IEF](T) > 0` (both strict):
  target weights = 100% GLD.
- Else: target weights = 100% BIL.

Months where either 12-month return is NaN are skipped (`continue`) —
they keep 0 in every column and are stripped by the valid-start date.
The comparisons are strict `>`; a return of exactly 0.0 does not qualify.

## 5. Portfolio construction

- Binary 100/0 portfolio: exactly one of GLD or BIL holds 1.0 every live
  month; IEF is a signal input only and is never held.
- Monthly weights are emitted on the full panel, then in
  `run_daily_direct` the daily panel is sliced to start at the valid start
  date and the monthly weights are forward-filled onto daily rows.
- Weight invariant: on every active day the weights sum to exactly 1.0
  (asserted to 1e-10; violation raises `RuntimeError`, never silently
  renormalized).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Dual-positive test | Strict `> 0` on both legs; exactly 0.0 → cash |
| Missing 12m return | Month skipped (no signal; pre-start rows stripped) |
| Weight sum | Exactly 1.0 to 1e-10 on active days |

## 7. Warmup, validity, and start of track record

- `need = lookback_months + 1 = 13` non-NaN month-end observations per
  ticker; the valid start date is the **max** over the three tickers of
  their 13th valid month-end (GLD starts Nov 2004, IEF Jul 2002, so the
  clean window starts late 2005 in full history).
- **Warmup is trim-relative:** this class does NOT override
  `Algo.prepare_panel`, so the runner hands it the default pre-trimmed
  panel (drop every row where any ticker is NaN). The 12-month lookback
  is computed on the trimmed panel, and `run()` additionally calls
  `strip_until_all_tickers_valid`. The first 12 month-ends of the trimmed
  panel therefore have no signal.

## 8. Panel contract (Oct 18, 2026)

**DEFAULT panel contract** — the class does not override
`Algo.prepare_panel`. The runner pre-trims the panel to the common valid
period (drop rows where any ticker is NaN) before `run()` is invoked.
`run()` then calls `strip_until_all_tickers_valid` again as
belt-and-suspenders; the two trims coincide.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The single 100/0 position is re-decided
  every month-end; there is no intra-month trading.
- **Convention A (no lookahead):** `B[t]` holds the weights **decided** at
  the close of month-end t. The inner `.shift(1)` was removed (2026-10-15,
  #151 fix) because it baked the lag into the returned B and the runner's
  own `B.shift(1)` then double-lagged by one extra day. The runner applies
  the single one-trading-day execution lag.
- Between signals, target weights are held constant (forward-filled) on
  each daily trading day.
- **Costs:** none modeled.

## 10. Worked example

At month-end T: 12-month GLD return = +18.4%, 12-month IEF return = +2.1%.
Both > 0 → 100% GLD for the next month (effective the next trading day).
If instead IEF's 12-month return were −3.0% → 100% BIL for the next month.

## 11. Reference results (for validation, not for fitting)

From the module docstring (2026-10-08 validation):

- `goldx_standard`: **6.85% CAGR / 0.4768 Sharpe / −33.01% MaxDD**
  (2008-06-02 → 2026-10-08).
- BestFolio Sep 2026 cross-check: Sep 2026 ours −6.75% vs scoreboard
  −6.80%; YTD 2026 ours −3.90% vs scoreboard −3.90% — exact.

## 12. Known deviations from the source

1. **Cash proxy:** the source says "cash" without naming the vehicle; this
   implementation assumes **BIL** (1–3 month T-Bill ETF), the codebase's
   standard cash proxy.
2. **Execution timing:** signals computed at the month-end close are
   applied to the NEXT month (runner `B.shift(1)`); no lookahead.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for {GLD, IEF, BIL}
       (pre-trimmed by the runner to the common valid period — §8)
M = last trading day of each calendar month in P        # groupby(Period).tail(1)
R12 = M.pct_change(12)                                  # 12-month total returns
for each month-end T in M:
    if R12[GLD](T) is NaN or R12[IEF](T) is NaN:  emit zero weights; continue
    if R12[GLD](T) > 0 and R12[IEF](T) > 0:  w = {GLD: 1.0}
    else:                                    w = {BIL: 1.0}
    assert sum(w) == 1.0
    emit w as target weights for signal date T
start = max over tickers of 13th non-NaN month-end
restrict daily track record to dates ≥ start;
each day forward-fills the latest month-end ≤ that day (Convention A:
runner applies the one-trading-day execution lag via B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
