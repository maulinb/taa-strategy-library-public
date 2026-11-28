# Implementation Spec — Quint Switching Filtered (Glenn 2018 / PortfolioDB)

**File:** `strategy_quintswitch.py` (class `QuintSwitchingFiltered`)
**Source:** Lewis Glenn (2018), "SSRN switching-strategy paper (quint
switching with unanimity filter)"; PortfolioDB strategy card
"https://www.portfoliodb.com/portfolios/quint-switching-filtered".
**Replication status:** verified replication.
**Spec scope:** the single-mode `QuintSwitchingFiltered` implementation and its
one registry mode.

## 1. Modes

| Mode | Risk assets | Defensive leg | Lookback | Rule |
|---|---|---|---|---|
| `quintswitch_filtered` | SPY, QQQ, EFA, EEM, TLT | IEF | 3 months | Best of 5 by 3M return held ONLY if all five 3M returns > 0; else 100% IEF |
| `quintswitch_filtered_ext` | SPY, QQQ, EFA, VEIEX, TLT | IEF | 3 months | Same rule, risk asset EEM→VEIEX |

**Batch E2 `_ext` mode (Nov 25, 2026; low-drawdown audit §2):**
`quintswitch_filtered_ext` is the same rule with EEM→VEIEX in the risk
assets (both track the MSCI Emerging Markets index — a same-index fund
splice). Seam: VEIEX first valid 1994-05-04; window starts 2002-12-23
(TLT/IEF Jul 2002 + 105 trading days; runner-verified). Measured
overlap cost (total-return legs, 2003-04-14→2026-11-23): VEIEX trails
EEM by −0.09pp/yr CAGR, monthly-return corr 0.978. Runner-verified
(FILE_FILTER trial run 2, Nov 25, 2026, EXIT=0, 79 runs, 0 omitted):
2002-12-23→2026-11-23, 10.42%/1.02/MaxDD-d −21.89% (MaxDD-m −20.43%),
daily leg. Overlap vs `quintswitch_filtered`
(2003-09-05→2026-11-23) +0.52pp CAGR — FAIL on the literal bar
(0.30pp) in the POSITIVE direction (the `_ext` beats the original).
Decomposed by the T3 method (standalone reproduction to 0.0
max|diff|): holdings differ in 40/278 overlap months — 28 pure
ticker-swap months (EEM↔VEIEX) + 12 true selection flips (e.g. ext QQQ
vs orig EEM in 2025-09/11/12; ext VEIEX vs orig EFA in 2007-05 and
2009-11). The conditional VEIEX−EEM gap in the months the mode holds EM
is −1.62pp/yr (a drag), so the +0.52pp is entirely selection luck in
the 12 flips, not the fund. KNOWN DISCREPANCY: the `_ext` mode
outperforms its original on the overlap by 0.52pp/yr — do not read this
as VEIEX beating EEM.

There is exactly one mode (`QUINTSWITCH_MODE_REGISTRY` has one key).

## 2. Universe (exact tickers and roles)

**Risk universe (5 assets)** — the momentum-competing sleeve:
`SPY, QQQ, EFA, EEM, TLT`.

**Defensive asset:** `IEF` (per-algorithm ticker role `"defensive"` in
MODE_REGISTRY — the ONLY ticker in the role mapping; risk assets are under
the `"risk_assets"` key, not the tickers dict).

Full traded universe = 6 tickers. If any is missing from the input price
panel, `compute_valid_start_date` raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo Finance; `DATA_SOURCES["yahoo"]`
  lists all 6 tickers; no FMP/FRED/parquet/csv sources).
- **Signal calendar:** month-end closes via `groupby(index.to_period("M")).tail(1)`
  — the actual last trading day of each calendar month, NOT `resample("ME")`.
  Computed on the full panel (before any valid-start trim).
- **Momentum:** `mom3 = prices_m[risk].pct_change(lookback_months)` — a
  calendar 3-month total return (month-end close to month-end close 3
  periods earlier), NOT a 63-trading-day return. (The docstring notes a
  63-trading-day variant was tested and produced identical signals, but the
  code uses calendar-month `pct_change(3)`.)

## 4. Signal computation (per signal date T)

1. Compute 3-month returns for all 5 risk assets at T.
2. If the row is complete (all 5 non-NaN) AND **every** return is **strictly
   > 0** (unanimity filter; exactly 0.0 does not count) → hold 100% of the
   single best asset (highest 3M return).
3. Otherwise (any missing return, or any return ≤ 0) → hold 100% IEF.
4. Weights must sum to 1.0 to 1e-10; violation is a hard `RuntimeError`.

**Tie-breaking (AMBIGUITY — flagged):** the best asset is
`mrow.sort_values(ascending=False).index[0]` with pandas' default
(quicksort, not stable) ordering. The paper and docstring do not specify a
tie rule; on exact ties the winner depends on the sort implementation,
not on a documented rule. Code governs: default pandas sort order.

## 5. Portfolio construction and execution timing

- Monthly target weights (100% single asset) are forward-filled onto the
  daily calendar and **shifted by one trading day** before use:
  `B_d = monthly_weights.reindex(combined).ffill().shift(1).reindex(px.index)`
  — the signal at month-end T's close is decision-aligned and becomes
  effective on the **next trading day** (T+1, no lookahead; Convention A).
- Daily gross returns: `X_d = pct_change + 1` on the trimmed price panel.
- The price panel is trimmed to `start_date` (from
  `compute_valid_start_date`) BEFORE daily execution.

## 6. Warmup and start of track record

- `min_history_months = 5`.
- `compute_valid_start_date`: `need = lookback_months + 2 = 5` months; each
  of the 6 assets must have ≥ `need × 21 = 105` daily observations; the start
  is the max over assets of `s.index[need*21 - 1]` (the 105th daily
  observation). Raises if any asset has fewer.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel` —
  it relies on the runner's default panel handling. Its own `run()` calls
  `self.strip_until_all_tickers_valid(S)` internally (trim before signal
  computation), and signals are computed on the stripped panel. The
  3-month momentum needs only post-strip history, so the default trim is
  safe for this strategy.
- In-sample, the reference run's track record starts **2003-09-11**.

## 7. Rebalance schedule

- **Rebalance frequency:** monthly. Every month the portfolio is set to 100%
  of the signal asset (or IEF); no partial rebalances, no intra-month
  trading.

## 8. Reference results (for validation, not for fitting)

From the file docstring (measured, this file's own backtest):

- `quintswitch_filtered`: **8.70% CAGR / 0.76 Sharpe / −23.7% MaxDD**
  (**2003-09-11 → 2026-10-08**).
- Source's published figures (PortfolioDB card): 12.03% CAGR / 0.67 Sharpe /
  −26.65% MaxDD over 57 years. IEF occupancy: ours 78% vs card ~76%.

## 9. Known deviations from the source

None material per the docstring: "Positive = strictly > 0"; the 63-trading-day
momentum variant tested identical to the calendar-month implementation.

## 10. Ambiguity flags

1. **Tie-break unspecified:** exact ties in the best-of-5 pick fall back to
   pandas default sort order (not a documented rule). Follow the code.
2. **Calendar vs trading-day momentum:** code uses `pct_change(3)` on
   month-end closes (calendar 3 months). Docstring says a 63-trading-day
   variant tested identical — acceptable, but a reimplementation on exactly
   63 trading days should expect matching (not guaranteed identical) signals.

## 11. Pseudocode

```
INPUT: daily adjusted-close panel P for SPY, QQQ, EFA, EEM, TLT, IEF
S = strip_until_all_tickers_valid(P); start = valid_start_date (105th obs rule)
M = actual last trading day of each calendar month in S   # groupby period M, tail(1)
mom3[i](T) = C_i(T) / C_i(T-3m) - 1   for i in risk assets
for each month-end T:
    row = 5 mom3 values at T
    if all 5 non-NaN and all 5 > 0:
        w[argmax mom3] = 1.0            # tie: pandas default sort order
    else:
        w[IEF] = 1.0
    assert sum(w) == 1.0 (1e-10)
B_d = monthly weights ffill'd to daily, shifted 1 trading day  # effective T+1
X_d = daily gross returns from start
portfolio return d: r(d) = Σ_i B_d,i(d-1) * (X_d,i(d) - 1)
```
