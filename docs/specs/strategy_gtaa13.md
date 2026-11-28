# Implementation Spec — Faber GTAA 13 (PortfolioDB Fixed-Weight Variation)

**File:** `strategy_gtaa13.py` (class `FaberGTAA13`)
**Source:** Meb Faber (2007), "A Quantitative Approach to Tactical Asset
Allocation" (SSRN 962461); as implemented by PortfolioDB
(card: `https://www.portfoliodb.com/portfolios/global-tactical-asset-allocation-13-gtaa-13-meb-faber`;
rules: `https://github.com/nick-m-hub/portfoliodb/blob/main/scripts/auto-returns/tactical/gtaa.py`).
Local PDF: `docs/literature/priority/faber-2007-quantitative-approach-tactical-asset-allocation.pdf`.
**Replication status:** verified replication.
**Spec scope:** the single-registry-mode implementation in
`strategy_gtaa13.py`.

## 1. Modes

| Mode | Rule |
|---|---|
| `gtaa13` | 12 assets at fixed weights; hold each at its target weight iff price ≥ 10-month SMA, else BIL at the same weight; monthly |

`sma_months = 10`; `min_history_months = 12`.

## 2. Universe (exact tickers and roles)

Fixed target weights (sum to 1.0 — asserted in `__init__`):

| Ticker | Target weight |
|---|---|
| VNQ | 20% |
| MTUM | 10% |
| EFA | 10% |
| EEM | 10% |
| DBC | 10% |
| GLD | 10% |
| IWD | 5% |
| IWN | 5% |
| IEF | 5% |
| BWX | 5% |
| LQD | 5% |
| TLT | 5% |

| Role | Ticker |
|---|---|
| `cash` | BIL |

**Registry note:** the `"tickers"` dict holds only `{"cash": "BIL"}`; the
`"weights"` mapping is a ticker→weight universe, not a role dict (stated
in the code comment). `self.investable = sorted(universe + [BIL])`.

**Naming note (from the docstring):** despite the "13" label,
PortfolioDB's implementation uses **12 risky assets + BIL** (their card's
average-allocation table sums to 100.0%). **IWM is NOT in this universe**
(it appears only in the AGG 3/6 13-asset universe).

If any of the 12 universe tickers is missing from the price panel,
`compute_valid_start_date` raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes; month-end closes via
  `groupby(index.to_period("M")).tail(1)` (actual last trading day).
- **Trend test** (`taa_common.signals._above_sma`): price ≥ N-month SMA
  of month-end closes, **signal month included** (window =
  `iloc[i−n+1 : i+1]`, n observations). Insufficient history or any NaN
  in the window → `False` (defensive), matching PortfolioDB (their
  `None` treated as below-SMA → cash).
- No macro or fundamental inputs.

## 4. Signal computation (per signal month-end T, index i)

For `i ≥ sma_months` (the first 10 month-ends are skipped):

```
for each ticker t with target weight w:
    if the trailing 11 month-end closes (i−10..i) contain any NaN:
        out = BIL                      # defensive on missing data
    else:
        out = t if close(t,i) ≥ mean(close(t,i−9..i)) else BIL
    row[out] += w
```

Months with no signal yet (all-zero rows) are dropped
(`B.loc[B.sum > 1e-12]`). Monthly weight sums are asserted to exactly
1.0 within 1e-10 (violation raises `RuntimeError`).

## 5. Portfolio construction

- Each asset independently keeps its fixed target weight or donates it
  to BIL; the 12 sleeve decisions are independent (no ranking, no
  cross-sectional step).
- Monthly weights are forward-filled onto the daily index in
  `run_daily_direct`; constant weights between month-ends (no drift).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend test | `close ≥ SMA` (inclusive); equality holds the asset |
| Missing data in SMA window | That asset's sleeve → BIL (per-asset, not whole-month) |
| Insufficient history | `_above_sma` → False → BIL |
| Weight sum | Exactly 1.0 to 1e-10 on active months/days |

## 7. Warmup, validity, and start of track record

- `compute_valid_start_date` returns `me.index[sma_months]` — the 11th
  month-end of the (pre-trimmed + stripped) panel. The SMA needs 10
  month-ends including the signal month, so the first signal month is
  the 11th.
- **MTUM (incepted Jun 2013) is the binding ticker:** the backtest
  starts once 10 months of history exist for every asset (~mid-2014).
- `run()` calls `strip_until_all_tickers_valid` before computing.

## 8. Panel contract (Oct 18, 2026)

**DEFAULT panel contract** — the class does not override
`Algo.prepare_panel`. The runner pre-trims to the common valid period
(drop rows where any ticker is NaN); warmup (10-month SMA) is computed
on the trimmed panel.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the full 12-sleeve filter is
  re-evaluated every month-end, whether or not positions changed.
- **Convention A (no lookahead):** `B[t]` holds the weights decided at
  the close of month-end t with **no inner shift** (2026-10-15, #164
  fix). The runner applies the single one-trading-day execution lag
  (`B.shift(1)`).
- Between signals: target weights held constant (forward-filled) daily.
- **Costs:** none modeled.

## 10. Worked example

At month-end T with the fixed weights above: suppose VNQ, MTUM, EFA,
DBC, GLD, IWD, IEF, LQD are at/above their 10M SMAs (weights kept:
20+10+10+10+10+5+5+5 = 75%), while EEM, IWN, BWX, TLT are below
(10+5+5+5 = 25% → BIL). Portfolio: the 8 passing assets at target
weights + BIL 25%, effective the next trading day, held all month.

## 11. Reference results (for validation, not for fitting)

From the module docstring (2026-10-08 validation):

- `gtaa13`: **5.39% CAGR / 0.79 Sharpe / −10.2% MaxDD**
  (2014-05-30 → 2026-10-08).
- PortfolioDB card (47y): 9.39% / 0.69 / −12.49%. Different window
  (theirs includes pre-ETF history via proxies); not directly
  comparable.
- Trailing 1Y (Aug 2026): ours **+16.7%** vs published **+17.2%** —
  close.

## 12. Known deviations from the source

1. **None on rules** — exact per PortfolioDB's public `gtaa.py`.
2. **Naming:** "13" = 12 risky assets + BIL per PortfolioDB; IWM is not
   in this universe (only in AGG 3/6).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 12 assets + BIL
       (runner pre-trimmed — §8)
S = P stripped to first all-tickers-valid date
M = last trading day of each calendar month in S        # groupby(Period).tail(1)
W = {VNQ:.20, MTUM:.10, EFA:.10, EEM:.10, DBC:.10, GLD:.10,
     IWD:.05, IWN:.05, IEF:.05, BWX:.05, LQD:.05, TLT:.05}
for i, T in enumerate(M):
    if i < 10:  continue
    row = 0
    for t, w in W.items():
        if any NaN in M[t][i-10..i]:      out = BIL
        elif M[t][i] >= mean(M[t][i-9..i]): out = t      # signal month included
        else:                               out = BIL
        row[out] += w
    assert sum(row) == 1.0
    emit row for T
drop leading all-zero months
start = M[10]  (11th month-end)
daily track record from start; B forward-filled daily (Convention A:
runner applies B.shift(1) for the one-trading-day execution lag)
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
