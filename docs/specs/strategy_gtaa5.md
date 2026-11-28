# Implementation Spec — Faber GTAA 5 (PortfolioDB ETF Variation)

**File:** `strategy_gtaa5.py` (class `FaberGTAA5`)
**Source:** Meb Faber (2007), "A Quantitative Approach to Tactical Asset
Allocation" (SSRN 962461); as implemented by PortfolioDB
(card: `https://www.portfoliodb.com/portfolios/global-tactical-asset-allocation-5-gtaa-5-meb-faber`;
rules: `https://github.com/nick-m-hub/portfoliodb/blob/main/scripts/auto-returns/tactical/gtaa.py`).
**Replication status:** verified replication.
**Spec scope:** the single-registry-mode implementation in
`strategy_gtaa5.py`. Distinct from the `strategy_gtaa4.py` GTAA-5 modes,
which use Faber's 2006 mutual-fund tickers
(VFINX/VGTSX/VFITX/PCRIX/VGSIX); this file uses PortfolioDB's modern ETF
universe.

## 1. Modes

| Mode | Rule |
|---|---|
| `gtaa5` | 5 assets at equal 20%; hold each iff price ≥ 10-month SMA, else BIL at the same 20% slot; monthly |

`sma_months = 10`; `weight_each = 1/5 = 0.20`; `min_history_months = 12`.

## 2. Universe (exact tickers and roles)

| Ticker | Role | Target weight |
|---|---|---|
| SPY | US stocks | 20% |
| EFA | Foreign developed stocks | 20% |
| IEF | US intermediate Treasuries | 20% |
| VNQ | US REITs | 20% |
| DBC | Broad commodities | 20% |
| BIL | `cash` (role) | — (receives the slots of below-trend assets) |

Registry `"tickers"` dict: `{"cash": "BIL"}`; `"universe"` list holds the
5 risk tickers. `self.investable = sorted(universe + [BIL])`.
`__init__` asserts nothing about the weights (they are derived as
`1/len(universe)`), but the monthly/daily sums are asserted to 1.0.

If any of the 5 universe tickers is missing from the price panel,
`compute_valid_start_date` raises `ValueError`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes; month-end closes via
  `groupby(index.to_period("M")).tail(1)` (actual last trading day).
- **Trend test** (`taa_common.signals._above_sma`): price ≥ 10-month SMA
  of month-end closes, **signal month included** (window of 11
  observations `iloc[i−10 : i+1]`, mean over the last 10 including the
  signal month — i.e. `iloc[i−n+1 : i+1]` with n=10). Insufficient
  history or any NaN in the window → `False` (defensive).
- No macro or fundamental inputs.

## 4. Signal computation (per signal month-end T, index i)

For `i ≥ sma_months` (the first 10 month-ends are skipped):

```
if the trailing 11 month-end closes (i−10..i) contain ANY NaN
across the universe:
    continue        # whole month skipped — DIFFERS from gtaa13's
                    # per-asset route-to-cash (§6)
row = 0
for t in [SPY, EFA, IEF, VNQ, DBC]:
    out = t if close(t,i) ≥ mean(close(t,i−9..i)) else BIL
    row[out] += 0.20
```

Months with no signal (all-NaN rows) are dropped
(`B.loc[B.sum > 1e-12]`). Monthly weight sums asserted to exactly 1.0
within 1e-10 (violation raises `RuntimeError`).

## 5. Portfolio construction

- Five independent 20% sleeve decisions; below-trend sleeves accumulate
  in BIL. No ranking, no cross-sectional step.
- Monthly weights forward-filled onto the daily index; constant weights
  between month-ends (no drift).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend test | `close ≥ SMA` (inclusive); equality holds the asset |
| Missing data in the 11-observation window | **Whole month skipped** (`continue`) — contrast `strategy_gtaa13`, which routes only the affected asset to cash |
| Insufficient history | `_above_sma` → False → BIL |
| Weight sum | Exactly 1.0 to 1e-10 on active months/days |

## 7. Warmup, validity, and start of track record

- `compute_valid_start_date` returns `me.index[sma_months]` — the 11th
  month-end of the (pre-trimmed + stripped) panel.
- `run()` calls `strip_until_all_tickers_valid` before computing; the
  SMA warmup is trim-relative.

## 8. Panel contract (Oct 18, 2026)

**DEFAULT panel contract** — the class does not override
`Algo.prepare_panel`. The runner pre-trims to the common valid period
(drop rows where any ticker is NaN); warmup (10-month SMA) is computed
on the trimmed panel.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the 5-sleeve filter is re-evaluated
  every month-end.
- **Convention A (no lookahead):** `B[t]` holds the weights decided at
  the close of month-end t with **no inner shift** (2026-10-15, #152
  fix — the inner `.shift(1)` baked the lag into the returned B and the
  runner's own `B.shift(1)` then double-lagged by one extra day). The
  runner applies the single one-trading-day execution lag.
- Between signals: target weights held constant (forward-filled) daily.
- **Costs:** none modeled.

## 10. Worked example

At month-end T: SPY, EFA, VNQ at/above their 10M SMAs (3 × 20% = 60%
held); IEF, DBC below (2 × 20% = 40% → BIL). Portfolio: SPY 20%, EFA
20%, VNQ 20%, BIL 40%, effective the next trading day, held all month.

## 11. Reference results (for validation, not for fitting)

From the module docstring (2026-10-08 validation):

- `gtaa5`: **4.46% CAGR / 0.55 Sharpe / −15.6% MaxDD daily
  (−12.3% monthly)** (2008-03-31 → 2026-10-08).
- PortfolioDB card (multi-decade): 9.2% / 0.67 / −11.3%. Different
  window (theirs includes pre-ETF history via proxies); not directly
  comparable.
- Trailing 1Y (Aug 2026): ours **+16.1%** vs published **+16.9%** —
  close.

## 12. Known deviations from the source

1. **None on rules** — exact per PortfolioDB's public `gtaa.py`.
2. **Distinct from `strategy_gtaa4.py` GTAA-5 modes** (2006 mutual-fund
   tickers VFINX/VGTSX/VFITX/PCRIX/VGSIX); this file is PortfolioDB's
   modern ETF universe.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for {SPY, EFA, IEF, VNQ, DBC} + BIL
       (runner pre-trimmed — §8)
S = P stripped to first all-tickers-valid date
M = last trading day of each calendar month in S        # groupby(Period).tail(1)
for i, T in enumerate(M):
    if i < 10:  continue
    if any NaN in M[universe][i-10..i]:  continue        # whole month skipped
    row = 0
    for t in universe:
        out = t if M[t][i] >= mean(M[t][i-9..i]) else BIL   # signal month included
        row[out] += 0.20
    assert sum(row) == 1.0
    emit row for T
drop leading all-NaN months
start = M[10]  (11th month-end)
daily track record from start; B forward-filled daily (Convention A:
runner applies B.shift(1) for the one-trading-day execution lag)
portfolio daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

**MAINTENANCE NOTE FOR AI AGENTS:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching sections above; stale docs are
worse than no docs; mark "needs review" over wrong.
