# Implementation Spec — Daniel-Moskowitz Crash Rebound (long-only loser rotation)

**File:** `strategy_dmrebound.py` (class `DMRebound`)
**Source:** Daniel, K. & Moskowitz, T. (2016), "Momentum Crashes,"
Journal of Financial Economics 122(2).
URL: https://doi.org/10.1016/j.jfineco.2016.06.002
**Replication status:** labeled reconstruction — the paper studies
long-short momentum crashes; this is a LONG-ONLY timing derivation of
the crash-rebound mechanism (assumption A1 in the file header).
**Spec scope:** the `DMRebound` implementation and its single registry
mode `dm_rebound` (crash-regime gate → hold 12-1 losers for 6 months,
else BIL).

## 1. Modes

The registry `DMREBOUND_MODE_REGISTRY` contains exactly one mode. Modes
are never collapsed; the single mode's full parameter table:

| Parameter | Value |
|---|---|
| Mode key | `dm_rebound` |
| Label | Daniel-Moskowitz crash rebound (losers after crashes) |
| Crash trigger | SPY drawdown < −15% from trailing 252-trading-day (≈12 calendar month) high |
| Vol condition | trailing 63-day SPY vol above its trailing 252-day median |
| Loser universe | SPY, QQQ, EFA, EEM (12-1 momentum; two worst held) |
| Hold | exactly 6 monthly weights per entry |
| Canary | SPY (drawdown + vol measured here) |
| Cash | BIL (held when no crash regime) |
| `DD_TRIGGER` / `HOLD_MONTHS` | 0.15 / 6 |
| Citation | Daniel & Moskowitz (2016, JFE): momentum crashes occur on sharp rebounds; past losers have huge up-market betas off bottoms |

## 2. Universe (exact tickers and roles)

**Loser universe (4 assets):** `SPY, QQQ, EFA, EEM` — liquid ETF proxies
for the cross-section; the rotation candidates (A3).

**Canary:** `SPY` — the crash trigger (drawdown + volatility) is measured
only here.

**Cash leg:** `BIL` — held when no crash regime is active and during
warmup gaps.

`self.funds = universe + [BIL]`; `self.investable` is the sorted set of
the 5. `run()` strips the panel to all-5-valid before computing.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (split- and dividend-adjusted).
- **Signal calendar:** month-end — the actual last trading day of each
  calendar month (`groupby(index.to_period("M")).tail(1)`), not
  `resample("ME")`.
- **Crash-regime inputs (all computed from the price panel, no external
  series):**
  - Monthly SPY closes; 12-month rolling maximum (see §4 — was 24
    months before the 2026-10-12 fix).
  - Daily SPY returns; 63-trading-day rolling std × √252; 252-trading-day
    rolling median of that vol; both resampled to month-end via
    `tail(1)` and forward-filled onto the price-month index.
- **`DATA_SOURCES`:** Yahoo only (`BIL, EEM, EFA, QQQ, SPY`); no FRED,
  no CSV.
- **Point-in-time:** every input on signal month-end T uses data
  available at T's close. `min_history_months = 14`.

## 4. Signal computation (per signal month-end T)

Let Pm_i(T) be the month-end close of asset i.

**Step 1 — crash regime:**

- `roll_high(T) = max of SPY month-end closes over the trailing 12
  months` (rolling(12, min_periods=12)).
- `dd(T) = SPY(T)/roll_high(T) − 1`.
- `vol63(T)` = month-end resample of (63d rolling std of daily SPY
  returns × √252); `vol_med(T)` = month-end resample of the 252d rolling
  median of vol63.
- `crash(T) = (dd(T) < −0.15) AND (vol63(T) > vol_med(T))` — strict
  inequalities on both legs.

**Step 2 — 12-1 momentum ranking** (labeled 12-1 in the docs; the code
computes an 11-period change on the one-month-lagged series):

- `px_lag = prices_m[universe].shift(1)`
- `mom(T) = px_lag.pct_change(11).loc[T]`
  i.e. P_i(T−1)/P_i(T−12) − 1 — the trailing 11-month return ending one
  month before T (skips the most recent month).

**Step 3 — state machine (month loop, chronological):**

- Maintain `hold_until` (a month-end Timestamp) and `current_losers`.
- If a hold is active (`hold_until` set and `T ≤ hold_until`):
  hold the stored losers equal-weight (1/2 each); continue.
- Else if `crash(T)` is true AND not all momentum values are NaN:
  rank the 4 universe assets by `mom(T)` ascending; take the **two
  worst**; each gets 1/2. Set
  `hold_until = T + DateOffset(months = HOLD_MONTHS − 1)` — the
  `≤` comparison is inclusive, so the trigger month plus 5 more =
  exactly 6 monthly weights. (Pre-2026-10-12 used `months=HOLD_MONTHS`,
  holding 7 monthly weights — off by one, fixed.)
- Else: 100% BIL; clear `current_losers`.
- **No re-trigger while holding:** a new crash during an active hold
  does not reset the losers or extend the hold.

**Weight check:** rows must sum to 0 (warmup) or 1.0 (tol 1e-10);
otherwise `RuntimeError`.

## 5. Portfolio construction (per signal month-end T)

- **Crash regime (entry month + 5 following months):** the two worst
  12-1 performers among SPY/QQQ/EFA/EEM, 50% each. Never more than two
  names; never a single name.
- **No crash regime:** 100% BIL.
- **Weight invariant:** every non-warmup month sums to exactly 1.0
  (hard error at 1e-10, never renormalized).
- **Daily execution:** monthly weights forward-filled onto the daily
  index; any day whose filled weights sum to ~0 (pre-first-signal days)
  is set to 100% BIL. Convention A: the runner's `B.shift(1)` applies
  the one-day execution lag (signals apply to the following month, A4).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Crash trigger | Strict `dd < −0.15`; exactly −15.00% does NOT trigger |
| Vol condition | Strict `vol63 > vol_med`; equality does not trigger |
| Loser ranking | Ascending `sort_values` on 12-1 momentum; take first 2. **Tie order unspecified** (sort internals) — builders: treat as arbitrary |
| Momentum window | `pct_change(11)` on the 1-month-lagged series = P(T−1)/P(T−12) − 1 (11 monthly returns; labeled "12-1" in docs) |
| Hold length | Exactly 6 monthly weights (inclusive `≤` vs `T + 5 months`) |
| NaN momentum | If all four 12-1 values are NaN → no entry (100% BIL) even in a crash |

## 7. Crash-regime gate (strategy-specific mechanism)

The gate is the strategy's only timing decision; there is no continuous
position sizing. It fires when SPY is both deeply drawn down (>15% from
its trailing 12-month high — not 24-month; fixed Oct 12, 2026) AND
realized vol is elevated (63d vol above its 252d median). The dual
condition encodes the Daniel-Moskowitz finding: momentum crashes happen
on sharp rebounds off bottoms, when the past-2-year market return was
negative but the contemporaneous return positive — the gate seeks the
drawdown-plus-vol signature of that setup, then holds the losers (the
names conventional momentum is short, with enormous up-market betas off
the bottom) for a fixed 6-month window. Outside the gate the strategy is
always 100% BIL — it is a bottom-fishing overlay, not a standing
allocation (measured market exposure ~13–19% of months).

## 8. Warmup, validity, and start of track record

- **Warmup:** the 12-month rolling high needs 12 month-ends; the 252d
  vol median needs ~1 year of daily data; the 12-1 momentum needs 12
  month-ends. `compute_valid_start_date` = the 294th trading day
  (`14 × 21`) of the stripped panel — a coarse but conservative gate.
- **No zero-filling:** pre-signal months emit zero weights; the daily
  frame maps zero-weight days to 100% BIL.
- Track record starts at the first live signal — **2008-07-15** in the
  reference run (daily-frame start after the strip + valid-start gate).
- **Panel contract (Oct 18, 2026):** DEFAULT — trim to the common valid
  period. All five tickers are long-lived; the 252-day / 12-month
  warmups fit inside the post-trim panel, and the strip date (~2007 or
  earlier) predates the first live signal by a wide margin. No pre-trim
  history is consumed (bucket (a): trim legitimate/benign). No
  `prepare_panel` override; no code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Positions change only on crash-regime
  entries (loser rotation) and hold expiries (back to BIL); otherwise the
  month's weights are re-emitted unchanged.
- **Signal → execution (Convention A):** the month-end signal is
  recorded at T; the runner's `B.shift(1)` makes it effective the next
  trading day. Monthly signals apply to the following month (A4) — no
  lookahead.
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.
- **Daily returns accounting:** Σ_i w_i(d−1) × (P_i(d)/P_i(d−1)),
  weights shifted one trading day against gross returns.

## 10. Worked example

At month-end T: SPY month-end close is 18% below its trailing 12-month
high (`dd = −0.18 < −0.15` ✓) and 63d vol (28% ann.) exceeds its 252d
median (19% ann.) ✓ → crash regime.
12-1 momenta: SPY −22%, QQQ −31%, EFA −14%, EEM −26%.
Two worst: QQQ (−31%), EEM (−26%) → 50% QQQ / 50% EEM.
These weights are recorded at T, take effect the next trading day, and
are held for the trigger month plus 5 more months (6 monthly weights),
unless... — no: the hold is unconditional once entered; even if the
crash condition clears next month, the losers are held the full 6
months. At expiry the next month-end is re-evaluated (crash? → new
losers; else 100% BIL).

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`):

- `dm_rebound`: **2.82% CAGR / 0.21 Sharpe / −45.20% MaxDD**
  (2008-07-15 → 2026-10-16).

**History:** the file header documents the 2026-10-12 fix pair (24m →
12m rolling high; 7 → 6 monthly holds). Before → after on
2008-07-29 → 2026-10-12, yfinance: 4.50%/0.31/−47.85% (5 crash
entries, 18.9% market exposure) → 2.82%/0.20/−45.20% (4 entries,
13.3% exposure). The Oct 17 library figures above reflect the corrected
spec. Not yet validated against the paper's figures (long-short paper;
long-only derivation — status: labeled reconstruction).

## 12. Known deviations from the paper / write-up

1. **Long-only derivation (A1):** the paper's mechanism is long-short
   with dynamic scaling; this implementation holds only the loser leg
   long (50/50 of the two worst) and parks in BIL otherwise.
2. **Crash-regime thresholds (A2):** >15% drawdown + elevated vol are
   the implementer's thresholds, not the paper's.
3. **Loser universe (A3):** SPY/QQQ/EFA/EEM liquid-ETF proxies for the
   paper's cross-section; only the two worst held.
4. **Hold (A4):** fixed 6-month hold, then re-evaluate — the
   implementer's choice.
5. **Momentum window:** the code's `pct_change(11)` on the lagged
   series spans 11 monthly returns (labeled 12-1 in the docs).

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for SPY, QQQ, EFA, EEM, BIL
Pm = month-end closes (actual last trading day per calendar month)
roll_high = SPY month-end rolling(12).max()
dd = SPY/roll_high - 1
vol63 = (daily SPY returns).rolling(63).std()*sqrt(252) -> month-end
vol_med = vol63.rolling(252).median() -> month-end
crash[T] = (dd[T] < -0.15) AND (vol63[T] > vol_med[T])        # strict
mom[T] = Pm[universe].shift(1).pct_change(11).loc[T]          # P(T-1)/P(T-12)-1
hold_until = None; losers = []
for each month-end T (chronological):
    if hold_until is not None and T <= hold_until:
        w[losers] = 1/2 each; continue
    hold_until = None
    if crash[T] and not all NaN(mom[T]):
        losers = 2 lowest mom[T]
        w[losers] = 1/2 each
        hold_until = T + 5 calendar months          # exactly 6 monthly weights
    else:
        w[BIL] = 1.0; losers = []
    assert sum(w) in {0, 1.0} (tol 1e-10)
# daily: ffill monthly weights; zero-weight days -> 100% BIL; runner shifts to T+1
# portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
