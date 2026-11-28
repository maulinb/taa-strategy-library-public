# Implementation Spec — BAB Beta-Crash Overlay (Xu 2025, labeled reconstruction)

**File:** `strategy_babcrash.py` (class `BABCrash`)
**Source:** Z. Xu (2025), "Betting against beta: beta crashes and ...",
Journal of Empirical Finance 80: 101577 (title reconstructed from abstract).
**Replication status:** LABELED RECONSTRUCTION — built from the paper's
abstract/headline claims only (full text not available). Do NOT attribute
specific thresholds or results to Xu (2025).
**Spec scope:** both registry modes of `BABCrash`. The BAB base construction
is imported verbatim from `strategy_bab.BettingAgainstBeta` ("longshort");
see `strategy_bab.py` SOURCE for that construction's own spec.

## 1. Modes

| Mode | `overlay` | Effect |
|---|---|---|
| `babcrash_overlay` | True | BAB + trailing-60d \|beta\| hysteresis gate (halve at 0.30, restore at 0.15) |
| `babcrash_plain` | False | The same BAB replication with no overlay — control for the overlay's effect |

Fixed gate parameters (both modes accept them as constructor kwargs, defaults
below): `beta_window=60` trading days, `beta_cut=0.30`, `beta_restore=0.15`,
`cut_scale=0.5`, `gamma=0.0002` (2 bps half-turnover, inherited from
`stock_pit.GAMMA`). `MODE_REGISTRY["tickers"]` is `{}` — the universe is the
PIT-managed S&P 500 stock panel (per-algorithm ticker-role convention).

## 2. Universe (exact tickers and roles)

- **Stock universe:** PIT-managed S&P 500 constituents loaded via
  `stock_pit.load_ohlcv()` (dynamic membership — `sp.monthly_index()` gives
  the formation month-ends). No fixed ticker list.
- **Gate benchmark:** `SPY` daily closes from `data/taa_prices.csv`
  (weekday-filtered).
- Roles: stocks = long/short legs of the BAB book; SPY = market reference
  for the realized-beta gate.

## 3. Data inputs & point-in-time timing

- Daily **closes and opens** for the stock panel from `stock_pit.load_ohlcv()`
  (adjusted closes).
- `SPY` daily closes from `data/taa_prices.csv`, filtered to weekdays.
- The strategy is **self-loading**: `run(S=None)` ignores the runner's panel
  and reads its own data. Everything is PIT: the BAB book's betas are
  estimated on trailing data only; the gate beta uses only returns ≤ T.

## 4. Signal computation (per signal date T)

The month-end BAB book `B_m` is imported: `BettingAgainstBeta.from_registry("longshort")._monthly_weights(months, closes, spy_d)` — trailing-252d
daily beta vs SPY on PIT S&P 500 membership, decile legs, rank-distance
weighting within legs, Vasicek-shrunk beta⁻¹ leverage per leg, monthly
rebalance. If the book is all-zero, `run()` raises `ValueError` (fail loudly).

**Gate beta** (overlay mode only). Let `eq_plain` be the daily net equity of
the plain BAB book through the engine (§9). Then

beta_60(t) = Cov(r_p, r_m) / Var(r_m)

over the trailing 60 trading days ending at t (`min_periods=60`), where
r_p = daily returns of `eq_plain`, r_m = SPY daily returns. The value used at
month-end T is beta_60(T), strictly PIT (returns ≤ T only).

**Hysteresis state machine** (initial scale 1.0; evaluated at each month-end
in `B_m.index`, chronological):

- if beta_60(T) is finite and |beta_60(T)| **> 0.30** → scale = 0.5
- elif beta_60(T) is finite and |beta_60(T)| **< 0.15** → scale = 1.0
- else (in the band, or beta_60(T) non-finite) → scale unchanged

Both comparisons are strict. The per-month scales are stored in
`self._gate[T] = (beta_60, scale)` for diagnostics. Scaled book:
`B_m_scaled = B_m.mul(scales, axis=0)` — the whole book is scaled, not
individual legs.

## 5. Portfolio construction

- The (scaled) monthly book is passed to `execute_next_open_hedged`
  (strategy_bab.py's fork — §9). No additional cash leg; the book is
  long/short with gross exposure 1/beta_L + 1/beta_S, which the engine
  preserves (no net ±1 renormalization).
- Overlay = a 50% gross-exposure cut of the entire book while the gate is
  in cut state; restore to 100% only when realized beta decays below 0.15.
  Measured: the gate sat in cut state 118/142 months (83%) — effectively a
  near-permanent 50% deleveraging, not a crash-timed switch (see docstring
  DRAWDOWN ANATOMY).

## 6. Tie-breaking/edge cases

| Decision | Rule |
|---|---|
| beta_60 exactly 0.30 or 0.15 | Strict comparisons → scale unchanged (holds state) |
| beta_60 NaN (warmup) | Scale unchanged (holds initial 1.0) |
| Month-end T missing from daily beta index | Treated as NaN → scale unchanged |
| All-zero BAB book | `ValueError` — fail loudly, never silently empty |

## 7. Gates/filters

The hysteresis gate IS the filter (see §4). No defensive cash leg, no
additional universe filters. The overlay acts by scaling, never by rotating
to cash.

## 8. Warmup/validity/start of track record + PANEL CONTRACT declaration

- Warmup is set by the BAB base construction (trailing-252d beta estimation
  + stock PIT data start). The 60-day gate beta needs 60 daily returns of the
  plain-BAB equity — shorter than the base warmup, so it never binds first.
- `min_history_months=13` (constructor default).
- Track record starts 2015-11-02 in the reference run (first non-zero BAB
  book on the available panel).
- **Panel contract:** SELF-LOADING — `run()` ignores the runner panel S and
  loads `stock_pit` OHLC + `taa_prices.csv` itself. The runner's pre-trim has
  no effect on this strategy. No `prepare_panel` override needed.

## 9. Rebalance schedule & execution timing

- Monthly rebalance at month-end signal dates from `sp.monthly_index()`.
- Execution via `execute_next_open_hedged(closes, opens, B_m, gamma=0.0002)`:
  the signal at month-end T trades at the **open of the next trading day**;
  the old book earns close_T → open; `gamma × half-turnover` is charged at
  the trade; the new book earns open → close; per-leg drift renormalization
  between trades; wealth evolves as 1 + Σ w_i(rel_i − 1); cash earns zero,
  no short rebate. Leading pre-signal period trimmed.
- The AlgoResult carries `execution="open"`, `res.equity_net`, and
  `res.daily_turnover`.

## 10. Worked example

Hysteresis trace (beta_60 values at consecutive month-ends):

| T | beta_60(T) | \|beta\| | Rule fired | scale |
|---|---|---|---|---|
| Jan | 0.10 | 0.10 | < 0.15 → restore | 1.0 |
| Feb | 0.22 | 0.22 | in band → hold | 1.0 |
| Mar | −0.35 | 0.35 | > 0.30 → cut | 0.5 |
| Apr | −0.28 | 0.28 | in band → hold | 0.5 |
| May | 0.10 | 0.10 | < 0.15 → restore | 1.0 |
| Jun | NaN | — | non-finite → hold | 1.0 |

January's book trades at 100% gross; March's book (and April's, until beta
decays) trades at 50% of the base BAB weights. E.g. if the base book held
+$0.60 long-leg / −$0.40 short-leg per $1, the March book holds +$0.30/−$0.20.

## 11. Reference results

Oct 17, 2026 full-library run (`data/final_summary_report.csv`), daily
execution, 2 bps half-turnover costs, 2015-11-02 → 2026-10-09:

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `babcrash_overlay` | −4.69% | −0.28 | −56.37% |
| `babcrash_plain` | −11.72% | −0.38 | −82.05% |

The strategy's own 2026-10-14 validation (`data/babcrash_validation_20261014.csv`)
measured overlay −4.83% / −57.27% and plain −11.88% / −82.44% — consistent
with the library run (end dates differ by 5 days).

## 12. Known deviations

1. The paper's drift/crash trigger is unknown from the abstract; the
   |beta|>0.30 / <0.15 hysteresis band on trailing-60d realized BAB beta is
   OUR labeled construction, not the paper's.
2. The overlay scales the whole book 50%; it does not deleverage individual
   legs or rotate to cash (the task's first option was "cut gross exposure
   50% (or move to cash)" — cut chosen, labeled).
3. BAB base = `strategy_bab.py`'s S&P 500 decile construction, not
   Frazzini-Pedersen's full-cross-section CRSP rank weighting.
4. No leverage financing cost / no short rebate (engine semantics inherited
   from `strategy_bab.py`).

## 13. Pseudocode

```
INPUT: stock OHLC panel (stock_pit), SPY daily closes
months = sp.monthly_index()
B_m = BettingAgainstBeta("longshort")._monthly_weights(months, closes, spy_d)
if B_m all zero: raise ValueError
eq_plain, _ = execute_next_open_hedged(closes, opens, B_m, gamma=0.0002)
if overlay:
    r_p = eq_plain.pct_change(); r_m = spy_d.pct_change()
    beta_60 = rolling(60, min_periods=60).cov(r_p, r_m) / rolling(60).var(r_m)
    scale = 1.0
    for T in B_m.index (chronological):
        b = beta_60.get(T, NaN)
        if finite(b):
            if |b| > 0.30: scale = 0.5
            elif |b| < 0.15: scale = 1.0
        scales[T] = scale
    B_m = B_m.mul(scales, axis=0)
eq, turnover = execute_next_open_hedged(closes, opens, B_m, gamma=0.0002)
RETURN AlgoResult(execution="open", equity_net=eq, daily_turnover=turnover)
```
