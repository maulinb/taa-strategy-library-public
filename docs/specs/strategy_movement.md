# Implementation Spec — Movement Capital's Composite Strategy

**File:** `strategy_movement.py` (class `MovementComposite`)
**Source:** AllocateSmartly, "Movement Capital's Composite Strategy: Balancing Strategy and Asset Risk"
(https://allocatesmartly.com/movement-capitals-composite-strategy-balancing-strategy-and-asset-risk/).
AllocateSmartly's page is a simplified, monthly version of Movement Capital's actual strategy
(weekly rebalancing, Vanguard ETFs), built in consultation with the author.
**Replication status:** verified replication (rules fully specified on the page).
**Spec scope:** the single registry mode `movement_composite`.

## 1. Modes

| Mode | Description |
|---|---|
| `movement_composite` | Full composite: 4 × 25% sleeves (trend + macro + passive stocks + passive bonds) |

Only one mode exists. All four sleeves are always computed; there is no mode that isolates a sleeve.

## 2. Universe (exact tickers and roles)

From `MOVEMENT_MODE_REGISTRY["movement_composite"]` (roles are per-algorithm):

| Role / list | Tickers |
|---|---|
| `tickers.trend_cash_proxy` | `SHV` — used ONLY for the momentum comparison in the trend sleeve; **never held** (see §11) |
| `tickers.trend_safe` | `IEF` — trend-sleeve defensive destination AND macro-sleeve recession destination |
| `trend_universe` (role-less universe list) | `SPY, EFA` |
| `stocks` (role-less list) | `SPY, EFA` |
| `bonds` (role-less list) | `IEF, TIP` |

Full traded universe = `sorted(set(trend_universe + [SHV, IEF] + stocks + bonds))` =
`EFA, IEF, SHV, SPY, TIP`. `SHV` occupies a weight column but receives 0.0 every month.
`B` columns = `self.investable` (same sorted set).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes from the runner's Yahoo panel
  (`DATA_SOURCES["yahoo"] = EFA, IEF, SHV, SPY, TIP`), adjusted closes.
- **Economic data:** monthly FRED series `RRSFS`, `INDPRO`, `UNRATE`, loaded via
  `data_loader.load_fred_with_fallback` in `from_registry` (raises `ValueError` if any
  is unavailable — fail loudly, never silently degrades).
- **Signal calendar:** month-end months from the daily panel —
  `px.dropna(how="all").groupby(index.to_period("M")).tail(1)` (actual last trading
  day of each calendar month).
- **Econ timing:** FRED series are resampled to month-end (`.resample("ME").last().ffill()`)
  and then **lagged 1 month** (`shift(1)`) — AllocateSmartly's platform-standard
  1-month reporting lag (assumption A1, flagged).

## 4. Signal computation (per signal date T, month-end)

**Sleeve 1 — Trend (dual momentum, 25% of portfolio):**
For each of `SPY, EFA, SHV`, momentum is the average of 3/6/9/12/15-month total returns:

```
for each window w in [3, 6, 9, 12, 15]:
    tr_w = P(T)/P(T−w months) − 1   (pct_change(w) on month-end closes)
mom(a) = Σ_w tr_w(with NaN filled as 0.0) / (number of windows with valid tr_w)
```

Winner = argmax over `SPY, EFA`. Trend pick = winner if `mom(winner) > mom(SHV)`
(strict), else `IEF`. (Note: `mom` is divided by the count of *valid* windows, not
by 5 — see §11.) A month is "trend-valid" iff winner momentum and SHV momentum are
both non-NaN.

**Sleeve 2 — Macro (3 GTT recession indicators, 25% of portfolio):**
On the 1-month-lagged FRED series:
- `sig_rrsfs` = (RRSFS / RRSFS.shift(12) − 1) < 0
- `sig_indpro` = (INDPRO / INDPRO.shift(12) − 1) < 0
- `sig_unrate` = UNRATE > UNRATE.rolling(12).mean()

`rec_count` = sum of the three (reindexed to price months, ffill, missing → False).
Warmup: rows before `max(rrsfs.dropna().index[13], indpro.dropna().index[13])` are
marked −1 (insufficient history). Recession iff `rec_count >= 2`.

## 5. Portfolio construction (per month-end T)

If the month is not both trend-valid and macro-valid (rec_count ≥ 0), emit zero
weights (warmup). Otherwise:

- Sleeve 1 (Trend, 25%): `row[trend_pick] += 0.25`
- Sleeve 2 (Macro, 25%): recession → `row[IEF] += 0.25`; else `row[SPY] += 0.125`, `row[EFA] += 0.125`
- Sleeve 3 (Passive stocks, 25%): `row[SPY] += 0.125`, `row[EFA] += 0.125`
- Sleeve 4 (Passive bonds, 25%): `row[IEF] += 0.125`, `row[TIP] += 0.125`

Non-recession steady state (trend pick SPY): SPY 0.5, EFA 0.25, IEF 0.125,
TIP 0.125 (trend pick EFA: mirrored — EFA 0.5, SPY 0.25). Recession state
(trend pick SPY): IEF 0.375, SPY 0.375, EFA 0.125, TIP 0.125
(macro sleeve → IEF 0.25; trend sleeve → SPY 0.25; passive sleeves as above).
**Weight invariant:** every non-zero monthly row sums to exactly 1.0
(verified `atol=1e-10`; violation raises `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend winner | `idxmax` over SPY/EFA (pandas first-max wins ties) |
| Winner vs SHV | Strict `>`; ties (winner == SHV) → IEF |
| Recession count | `rec_count >= 2` (exactly 2 counts) |
| YoY/SMA comparisons | Strict `< 0`, strict `>` |

## 7. Warmup, validity, and start of track record

- Class-level `min_history_months = 18`.
- `compute_valid_start_date`: every asset must have ≥ 17×21 = 357 daily observations;
  start = max over assets of the 357th observation date. (≈17 months; TIP inception
  ~2003 is the binding constraint per docstring assumption A4.)
- Monthly rows before validity emit 0.0; the runner trims leading all-zero rows.
- **Panel contract (Oct 18, 2026):** does NOT override `Algo.prepare_panel` —
  relies on the runner's default panel. The `run()` path additionally applies
  `strip_until_all_tickers_valid(S)` (trim-to-common-valid-period) before
  `run_daily_direct`. Nothing in the strategy requires pre-trim history, so the
  default panel contract is adequate and the contract is effectively the runner default.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Full rebalance every month-end (positions held
  until the following month-end).
- **Signal → execution (Convention A):** `B` is decision-aligned (B[T] = signal decided
  at month-end T's close); the runner applies `B.shift(1)`, so the signal earns returns
  from the next trading day (T+1). No lookahead. (A 2026-10-13 note in the docstring:
  an internal `.shift(1)` in `run_daily_direct` was removed because it double-lagged
  under the runner's shift; `main()` applies `B.shift(1)` itself.)
- **Between signals:** monthly weights forward-filled onto each daily trading day
  (`reindex(combined_index).ffill()`), held constant intra-month.

## 9. Reference results (for validation, not for fitting)

Not recorded in the docstring — re-run before quoting. The docstring states only that
AllocateSmartly's own test is a 1970 backtest net of costs ("maintaining returns while
managing losses") and that our window is real-ticker-constrained (~2003+), so
comparisons should be directional, not numeric. `main()` prints window/CAGR/Sharpe/MaxDD
when run.

## 10. Known deviations from the source

1. **Rebalance:** monthly (actual Movement Capital strategy rebalances weekly).
2. **Tickers:** real ETFs from ~2003 (TIP inception); AllocateSmartly's backtest is
   1970 with stand-ins/Vanguard funds.
3. **Econ lag:** 1-month reporting lag on all FRED data (flagged assumption A1).

## 11. Ambiguity flags (code is normative; say so)

1. **Docstring vs code on momentum averaging:** the docstring says momentum = "average
   of 3/6/9/12/15-month total returns", but the code computes
   `tot / n_valid` where missing windows contribute 0.0 to `tot` and are excluded from
   `n_valid`. After the 15-month warmup this equals the plain average; during warmup
   it is the average over the *available* windows. Follow the CODE.
2. **Dead line:** `_compute_monthly_weights` contains a stray bare statement
   `prices_m[a].pct_change()` (result discarded) inside the momentum loop — harmless,
   but a builder should not replicate it as meaningful logic.
3. **SHV is never held:** the docstring's sleeve-1 rule says "25% to winner, else 25%
   to IEF" — SHV appears only in the momentum comparison. The `SHV` weight column
   exists in `B` but is always 0.0. Builders must reproduce this (SHV column present,
   always zero), not substitute cash into the weights.
4. **Warmup asymmetry:** a month emits weights only if BOTH the trend signal AND the
   macro count are valid; `rec_count = −1` rows are zero-weight even if trend is live.

## 12. Pseudocode

```
INPUT: daily adjusted closes P for [EFA, IEF, SHV, SPY, TIP]; monthly FRED RRSFS/INDPRO/UNRATE
M = last trading day of each calendar month in P
mom(a, T) = mean over w in {3,6,9,12,15} of (C(a,T)/C(a,T−w mo) − 1), over valid windows only
lagged econ E' = month-end-resampled FRED shifted 1 month
for each T in M:
    winner = argmax(SPY, EFA) of mom
    pick = winner if mom(winner) > mom(SHV) else IEF
    rec = count of [RRSFS_yoy<0, INDPRO_yoy<0, UNRATE>12mSMA] on E' (needs 14m history)
    if trend or macro invalid: emit 0 weights; continue
    w = 0
    w[pick] += 0.25
    if rec >= 2: w[IEF] += 0.25
    else:        w[SPY] += 0.125; w[EFA] += 0.125
    w[SPY] += 0.125; w[EFA] += 0.125
    w[IEF] += 0.125; w[TIP] += 0.125
    assert sum(w) == 1.0
    emit w for T            # decision-aligned; effective T+1 via runner shift
ffill monthly weights onto daily index
daily return: r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```
