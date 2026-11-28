# Implementation Spec — Multi-Timeframe MA Alignment (Elder Triple Screen, MA-only)

**File:** `strategy_ma_multitimeframe.py` (class `MTFScreener`)
**Source:** LABELED RECONSTRUCTION / ADAPTATION of Elder's Triple
Screen (Elder 1993, "Trading for a Living"). Elder's original used the
MACD-histogram as the "inertia" indicator on the higher timeframe to
permit or veto daily signals — this file is an MA-ONLY adaptation,
NOT Elder's system: weekly vote = weekly close > 10-week SMA, monthly
vote = month-end close > 10-month SMA, daily vote = daily close >
50-day SMA. No MACD anywhere. **Do NOT attribute these results to
Elder.**
**Replication status:** labeled reconstruction — no source claim to
validate against; results reported as-is.

## 1. Modes

| Mode | Rule | Equity weight |
|---|---|---|
| `mtf_vote3` | graduated 3-timeframe vote | w = (daily + weekly + monthly votes) / 3 ∈ {0, 1/3, 2/3, 1} |
| `mtf_strict` | 3/3 votes bullish | 1.0 if all three, else 0.0 |
| `mtf_weekly` | weekly vote only (control) | 1.0 if weekly vote bullish, else 0.0 |

Each registry entry carries `{"tickers": {"equity": "SPY", "cash":
"BIL"}, "label", "rule", "citation"}`. `rule` ∈ {"vote3", "strict",
"weekly"}. B[equity] = w, B[cash] = 1 − w; row sums enforced to 1.0
within 1e-10 (`RuntimeError` otherwise).

## 2. Universe (exact tickers and roles)

Every mode uses the identical roles dict:

- `equity`: `SPY`
- `cash`: `BIL`

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (standalone reads
  `data/taa_prices.csv`; runner passes its panel). `_compute_weights`
  takes `[equity, cash]`, drops all-NaN rows (calendar-day cache →
  **trading-day panel**), requires ≥ 260 rows.
- **Daily vote:** causal 50-day rolling mean on trading days;
  vote = 1.0 if close > SMA(50) (NaN until 50 closes exist).
- **Weekly vote:** SPY resampled to W-FRI bars (last close); vote =
  1.0 if weekly close > 10-week SMA; **shift(1)'d on the weekly frame**
  (completed weeks only — a vote formed at Friday's close is not
  usable during that week), then reindexed to daily and ffill'ed.
- **Monthly vote:** month-end bars via `trading_calendar.month_end(spy,
  "last")`; vote = 1.0 if month-end close > 10-month SMA;
  **shift(1)'d on the monthly frame** (completed months only), then
  reindexed to daily and ffill'ed.
- **Validity:** a signal day is valid only where ALL THREE votes are
  non-NaN — this applies to `mtf_weekly` too (the weekly mode does not
  start earlier; it waits for the monthly vote to exist).
- **Lag chain (honest, verified in code):** the weekly/monthly
  native-frame shift(1) is the FIRST lag; `B[t]` = position decided at
  close t carries NO internal shift (the Oct 2026 timing fix removed
  it); the runner's single `(B.shift(1) × (X − 1))` is the SECOND lag.
  So a weekly vote formed at Friday's close is the vote seen on the
  following Monday, executed Tuesday. Multi-timeframe agreement is a
  lag multiplier — this is documented behavior, not hidden.

⚠️ REVIEWER — stale docstring text: the file's SOURCE section still
says "Signal at close t applied via shift(1) in _compute_weights" and
the PAPER-UNIQUE "double-shift honesty" bullet says "_compute_weights
applies the standard next-day shift(1)". Both are WRONG — the code has
no internal shift (`w = w_sig`, unshifted); the next-day shift is the
runner's. The two-lag chain described above is real (native-frame
shift + runner shift), but the attribution to `_compute_weights` is
outdated and should be corrected in-file.

## 4. Rebalance schedule

Daily signal evaluation; weights change only when a vote flips (the
graduated mode steps among {0, 1/3, 2/3, 1}).

## 5. Costs

No transaction-cost model in the code. Results are gross of costs.

## 6. Panel contract

DEFAULT — the strategy does **not** override `Algo.prepare_panel`, so
the runner trims to the common valid period (`dropna(how="any")`)
before `run()`. The slowest input is the 10-month SMA on the trimmed
panel (trimmed start 2007-05-30 → monthly vote valid ~April 2008, the
reference window start). The track record is trimmed internally at the
first day all three votes are valid. No override needed.

## 7. Reference results (for validation, not for fitting)

Standalone `__main__` validation runs (B shifted one day = Convention
A), written to `data/ma_mtf_validation_20261012.csv`. Re-run before
quoting:

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `mtf_vote3` | 2008-04-01 → 2026-10-12 | 8.71% | 0.81 | −17.17% |
| `mtf_strict` | 2008-04-01 → 2026-10-12 | 4.36% | 0.53 | −20.78% |
| `mtf_weekly` | 2008-04-01 → 2026-10-12 | 8.34% | 0.69 | −21.90% |

SPY buy-hold over the same window (in-file): 11.86% / 0.60 / −51.48%.
Lesson (observed): strict 3/3 agreement costs 4.3pp of CAGR vs the
graduated vote while cutting MaxDD only marginally more (−20.78% vs
−17.17%) — unanimity is overpriced insurance. Per-episode
peak/trough/recovery dates are marked NEEDS REVIEW in-file
(price-cache incident mid-session); only magnitudes are firm.

## 8. Known deviations from Elder

1. **MA-only, not Elder's system:** no MACD-histogram, no Elder
   oscillators — pure price-vs-SMA votes. Labeled reconstruction,
   do-not-attribute.
2. Frame parameters (daily 50 / weekly 10 / monthly 10) are our
   choices.
3. Execution is next-trading-day after the completed-period shift
   (Convention A); ties bearish.
4. The weekly-only mode waits for the monthly vote's warmup despite
   not using it (an implementation quirk of the shared `valid` mask).

## 9. Pseudocode

```
INPUT: daily adjusted-close panel P (common-period trimmed), cols SPY, BIL
px = P[[SPY, BIL]] with all-NaN rows dropped       # trading-day panel
d_vote = (close > rolling_mean(close, 50))          # NaN until 50 closes
wbars  = close.resample("W-FRI").last()
w_vote = (wbars > rolling_mean(wbars, 10)).shift(1).reindex(px.index, ffill)  # completed weeks
mbars  = month_end(close, "last")
m_vote = (mbars > rolling_mean(mbars, 10)).shift(1).reindex(px.index, ffill)  # completed months
valid  = d_vote.notna() & w_vote.notna() & m_vote.notna()
per mode:
  vote3:  w = (d_vote + w_vote + m_vote)/3            where valid
  strict: w = ((d_vote + w_vote + m_vote) >= 3.0)     where valid
  weekly: w = w_vote                                  where valid
B[SPY] = w (from first valid day); B[BIL] = 1 - w
assert row sums == 1.0 (1e-10)
# Runner applies B.shift(1) for next-day execution (the weekly/monthly
# native-frame shift(1) is the first lag; this is the second).
```
