# Implementation Spec — Gold Safe Haven Tactical (goldhaven)

**File:** `strategy_goldhaven.py` (class `GoldSafeHaven`)
**Source:** SSRN 4465614 (2022), "How To Use Gold as a Safe Haven".
**Replication status:** verified replication of the paper's rule set.
⚠️ The validation figures below **pre-date the 2026-10-12 Convention A
execution-timing standardization** — re-run before quoting (flagged in the
file's own SOURCE block).
**Spec scope:** all 6 modes in `MODE_PARAMS`.
⚠️ REGISTRY SHAPE: `MODE_REGISTRY = {k: GoldSafeHaven for k in
MODE_PARAMS}` — the registry maps mode names to the **class**, not to
config dicts; per-mode configs (including the `"tickers"` dict) live in
`MODE_PARAMS`.

## 1. Modes

| Mode | Shock threshold | Gold hold period |
|---|---|---|
| `goldhaven_10_1` | −10% | 1 month |
| `goldhaven_10_2` | −10% | 2 months (paper headline) |
| `goldhaven_10_6` | −10% | 6 months |
| `goldhaven_15_2` | −15% | 2 months |
| `goldhaven_20_2` | −20% | 2 months |
| `goldhaven_5_1` | −5% | 1 month (sensitive) |

All modes share the same two tickers and state-machine logic; they differ
only in threshold × hold period.

## 2. Universe (exact tickers and roles)

Per-mode `"tickers"` dict (identical across all 6 modes):
`{"stocks": "SPY", "gold": "GLD"}`.

Roles: `stocks` = SPY (the shock is measured on SPY's monthly return),
`gold` = GLD (the safe-haven leg). The strategy is always 100% in one of
the two — no cash leg, no blend.

DATA_SOURCES declares yahoo: GLD, SPY.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes of SPY and GLD.
- **AUDIT FIX 2026-10-13:** `run_daily_direct` uses `dropna(how="any")`
  on the two legs — the backtest starts when BOTH legs trade (GLD
  inception, 2004), matching the documented "(2004+)" window. The old
  `dropna(how="all")` let direct calls start at SPY inception while GLD
  had no prices; shock-triggered 100%-gold months before GLD inception
  then earned a fabricated 0% (NaN pct_change → fillna(1.0)). The library
  runner already stripped rows, so library numbers were unaffected; only
  direct-call/`main()` numbers before the fix overstated pre-2004 crisis
  performance.
- **Signal calendar:** actual month-end rows of the (trimmed) daily panel
  (groupby-period tail(1)).
- **Shock:** SPY monthly return = `pct_change()` of SPY month-end closes,
  matched to each month-end by period. The return *ending at* month-end
  `me` is the shock evaluated at `me`.

## 4. Signal computation (per month-end me) — state machine

`gold_remaining` counter, initialized 0:

1. If `gold_remaining > 0` → 100% GLD; `gold_remaining −= 1`.
   (While holding gold, new shocks are IGNORED — they do not extend the
   hold.)
2. Elif shock is not NaN and `shock <= threshold` → 100% GLD;
   `gold_remaining = hold − 1`.
3. Else → 100% SPY.

So the hold period is `hold` months total: the trigger month plus
`hold − 1` more months. The trigger comparison is `<=` — a shock of
exactly −10.0% triggers the −10% modes.

Monthly weights are all-or-nothing (100% SPY or 100% GLD) by construction.

## 5. Portfolio construction

100% SPY normally; on a threshold breach, 100% GLD for exactly `hold`
months, then back to 100% SPY. The paper's finding encoded here: tactical
beats strategic ONLY for large shocks (≤ −10%) on monthly data; "holding
the safe haven for too long never pays off."

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Shock trigger | `shock <= threshold` (strictly less-or-equal; exactly −10% triggers) |
| NaN shock | no trigger (stays in current allocation) |
| Overlapping shocks | ignored while `gold_remaining > 0` — the hold is never extended |
| Hold length | exactly `hold` months including the trigger month |
| Weight invariant | all-or-nothing by construction; mid-series zero rows are masked and ffill'd (always allocated after the first signal) |

## 7. Gates/filters

The monthly-shock threshold IS the gate; there is no separate regime,
Sahm, or trend filter in this file.

## 8. Warmup, validity, and start of track record

- No `min_history_*` is declared on the class.
- The operative start is the first date on which both legs trade
  (`dropna(how="any")` → GLD inception 2004 in the reference data). The
  first shock read needs 2 month-ends (one `pct_change`).
- "Ensure always allocated": after the monthly→daily forward-fill, any
  mid-series zero rows are masked and forward-filled with the last
  allocation; leading pre-signal zeros remain 0.
- **Panel contract (Oct 18, 2026):** GoldSafeHaven does **not** override
  `Algo.prepare_panel` — the runner's default trim applies
  (`dropna(how="any")`). `run()` passes the runner's panel straight to
  `run_daily_direct`, which performs its own `dropna(how="any")` on the
  two legs. No indicator reaches behind the trim date, so the default
  contract is safe.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly (state machine evaluated at each
  month-end; the gold hold persists across month-ends without re-evaluation).
- **Execution (Convention A, standardized 2026-10-12):** monthly weights
  are forward-filled onto the daily index at decision-date; the runner's
  standard `B.shift(1)` evaluation applies the one-day execution lag, so
  the month-end signal takes effect the next trading day (no lookahead).

## 10. Worked example (goldhaven_10_2, month-ends)

- Oct month-end: SPY monthly return −12% ≤ −10% → 100% GLD;
  `gold_remaining = 1`.
- Nov month-end: `gold_remaining = 1 > 0` → 100% GLD; `gold_remaining = 0`.
  (Even if November's SPY return is −15%, the hold is not extended.)
- Dec month-end: `gold_remaining = 0`; December SPY return −3% > −10% →
  100% SPY.

## 11. Reference results (for validation, not for fitting)

From the file docstring — ⚠️ **stale: pre-dates the 2026-10-12 Convention A
fix; re-run before quoting**:

- `goldhaven_10_2`: **9.78% CAGR / 0.55 Sharpe / −52.68% MaxDD (2004+)**.

The paper reports (1971–2022, monthly/weekly/daily): tactical beats
strategic only for shocks ≤ −10%, even with a 1-period-delay (imperfect
foresight) reaction.

## 12. Known deviations from the paper

1. **None documented** — implemented per source spec ("no deviations" in
   the file's PAPER-UNIQUE ITEMS).
2. Execution timing follows the library's Convention A (next trading day);
   the paper tested both perfect and 1-period-delay foresight.

## 13. Pseudocode

```
INPUT: daily closes for SPY, GLD
px = prices[[SPY, GLD]].dropna(how="any")          # AUDIT FIX 2026-10-13
spy_m = month-end SPY closes; shocks = spy_m.pct_change()
gold_remaining = 0
for each month-end me in px:
    shock = SPY monthly return ending at me (NaN if unavailable)
    if gold_remaining > 0:
        Bm[me] = 1.0 on GLD; gold_remaining -= 1   # new shocks ignored
    elif shock is not NaN and shock <= threshold:
        Bm[me] = 1.0 on GLD; gold_remaining = hold - 1
    else:
        Bm[me] = 1.0 on SPY
B_d = Bm ffwd onto daily index; mask zero rows and ffill (always allocated)
X_d = daily gross returns
# runner evaluates (B_d.shift(1) * (X_d - 1)).sum(axis=1)
```
