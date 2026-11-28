# Implementation Spec — Paul Novell's Tactical Bond Strategy (AllocateSmartly tracked version)

**File:** `strategy_novelltacticalbond.py` (class `NovellTacticalBond`)
**Source:** AllocateSmartly, "Paul Novell's Tactical Bond Strategy"
(https://allocatesmartly.com/paul-novells-tactical-bond-strategy/) — rules,
gotchas, and end notes; Paul Novell, "TAA Bond Strategy on AllocateSmartly"
(https://investingforaliving.us/2017/01/18/taa-bond-strategy-on-allocatesmartly/).
**Replication status:** verified replication (rules fully specified, including
AllocateSmartly's documented gotchas).
**Spec scope:** the single registry mode `novelltacticalbond_standard` in
`NOVELLTACTICALBOND_MODE_REGISTRY`.

## 1. Modes

| Mode | `top_n` | `lookback_months` | Label |
|---|---|---|---|
| `novelltacticalbond_standard` | 3 | 6 | Novell Tactical Bond (top-3, 6m, BIL hurdle) |

One mode only. It is parameterized (`universe`, `top_n`,
`lookback_months`, `cash_proxies`) but the registry fixes them.

## 2. Universe (exact tickers and roles)

| Role | Ticker(s) |
|---|---|
| `hurdle_asset` | BIL |
| `cash_asset` | BIL |
| Universe (role-less list) | SHY, IEF, TLT, TIP, LQD, HYG, BNDX, EMB |

`cash_proxies = ["SHY"]`: any weight signaled for SHY is executed as cash
(BIL) — the AllocateSmartly gotcha. `universe` and `cash_proxies` stay
role-less lists and are never merged into the ticker roles.

BNDX (inception May 2013) is the binding start constraint.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo) aggregated to month-end
  (last trading day of each calendar month, via
  `groupby(to_period("M")).tail(1)`).
- **Signal calendar:** signals are computed at the close on the last
  trading day of month M from data available then (no lookahead).

## 4. Signal computation (per signal date T = month-end)

Let `ret_n(T, i)` = `P_i(T) / P_i(T − 6m) − 1` (6-month total return via
`pct_change(6)` on month-end closes), `hurdle(T)` = 6m return of BIL.

**Step 1 — rank:** rank the 8 universe assets by `ret_n(T, i)`,
descending; take the top 3 (`nlargest(3)`).

**Step 2 — per-sleeve gate.** Each of the 3 sleeves is `sleeve = 1/3`
of the portfolio. For each selected asset:
- If `ret_n > 0` AND `ret_n > hurdle(T)` AND asset ∉ cash_proxies →
  allocate the sleeve to that asset.
- Else (fails the dual hurdle, or is SHY per the AS gotcha) → that
  sleeve goes to cash (BIL).

**Step 3 — data gaps (A4):** if fewer than 3 universe assets have a
valid 6-month return in a given month, the missing sleeves also go to
cash, so rows always sum to 1.0.

The dual hurdle is strict: `>` on both conditions, not `>=`.

## 5. Per-mode parameter table

| Parameter | Value |
|---|---|
| `top_n` | 3 |
| `lookback_months` | 6 |
| `sleeve weight` | 1/3 |
| Dual hurdle | 6m return > 0 AND > 6m BIL return (strict) |
| `cash_proxies` | ["SHY"] → executed as cash (BIL) |
| Cash asset | BIL |

## 6. Tie-breaking and edge rules

| Decision | Rule |
|---|---|
| Top-3 ranking ties | `nlargest` order (positional; deterministic but not specified beyond that) |
| Dual hurdle | strict `>`; exactly 0.0 or exactly equal to BIL's return fails |
| Missing 6m returns | missing sleeves → cash (row still sums to 1.0) |

## 7. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The entire portfolio is rebalanced
  every month on the signal schedule regardless of signal changes.
- **Signal → execution:** month-end signals apply to the following
  month (no lookahead). The daily weight matrix `B_d` forward-fills the
  month-end weights and is decision-aligned per Convention A (the Oct
  13, 2026 fix removed an internal `.shift(1)` that had double-lagged
  every monthly rebalance under the runner's `B.shift(1)`); `main()`
  uses `B.shift(1)` for next-day execution.

## 8. Warmup and start of track record

`min_history_months = lookback_months + 2 = 8`. `compute_valid_start_date`
requires `(lookback_months + 1) = 7` month-end closes for EVERY traded
asset (universe + BIL), so the first signal is emitted once all assets
have a computable 6-month return. In practice BNDX (May 2013 inception)
binds. The docstring notes: "No weights are emitted before 6-month
returns are computable for every universe asset and the BIL hurdle
(runner trims to first position)." Monthly weight rows with no signal
(weight sums ≈ 0) are dropped; a hard `RuntimeError` is raised if any
nonzero monthly row does not sum to 1.0 (tolerance 1e-10).

## 9. Panel contract

The strategy does **not** override `Algo.prepare_panel` — it relies on
the runner's default panel (trim to the common valid period), and its
`run()` calls `strip_until_all_tickers_valid(S)` before running. Its
own `compute_valid_start_date` then enforces the 6m-return warmup.

## 10. Reference results (for validation, not for fitting)

Our own measured numbers: **not recorded in the docstring — re-run before
quoting.** The docstring states AllocateSmartly tracks the strategy live
and that our window is real-ETF-constrained, so comparisons are
directional. `main()` prints validation anchors but no frozen figures:

- Monthly correlation with SPY (AS anchor: 0.19) — computed, not frozen.
- Constituent comparison (same window, buy-and-hold): AS claim is the
  strategy beats all constituents on raw return except EMB, and all on
  Sharpe except BNDX — computed, not frozen.

## 11. Known deviations from the source

1. The implementation is the **AllocateSmartly-tracked version**
   (month-end close / same-day execution with the BIL hurdle). Paul's
   original used 4-week trading + next-day execution with a pure zero
   hurdle (his backtesting-software limitation; he prefers the AS
   version).
2. Real ETF inceptions only — no BWX-for-BNDX substitution (that only
   matters for 1970s history).

## 12. Honest ambiguity flags

- The SHY-as-cash gotcha (A3) is AllocateSmartly-documented behavior;
  it is preserved as a `cash_proxies` parameter so a future registry
  entry could change it — follow the code, which applies it unconditionally.
- A4 (flagged): missing-sleeve handling in data-gap months goes to
  cash. This is a code choice; the AS page does not specify it.
- `main()` downloads 10 tickers including SPY (benchmark only); the
  traded set is the 8-asset universe + BIL.

## 13. Pseudocode

```
INPUT: daily adjusted closes; month-ends = last trading day per month
for each month-end T with 7 valid month-ends:
    r6[i] = P[i](T)/P[i](T-6m) - 1 for each of the 8 universe assets
    h = 6m return of BIL at T
    ranked = top-3 of universe by r6 (drop NaN)
    w = zeros over (universe + BIL)
    for each asset in ranked:
        if r6[asset] > 0 and r6[asset] > h and asset not in {SHY}:
            w[asset] += 1/3
        else:
            w[BIL] += 1/3
    w[BIL] += (3 - len(ranked)) * 1/3     # missing sleeves to cash
    store w at T; hold until next month-end (forward-filled daily)
```
