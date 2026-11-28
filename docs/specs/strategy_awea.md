# Implementation Spec — AWEA (All Weather Experimental Adventure)

**File:** `strategy_awea.py` (class `AWEA`)
**Source:** u/Separate-Ad-9633 (r/LETFs) (2026), "AWEA — All Weather Experimental
Adventure" (BestFolio card, https://bestfolio.app/strategies/awea); batch post
https://bestfolio.app/blog/five-new-strategies-october-2026.
**Replication status:** labeled reconstruction. Documented assumptions: the slow-gate
length (8 months — the card text is truncated after "hold only if the") and the
ladder's one-rung-per-month mechanics are OUR assumptions; EURL slow gate assumed.
**Spec scope:** both modes in `AWEA_MODE_REGISTRY`. Note: the file defines **no**
`MODE_REGISTRY` alias — the runner's `registry_for_class` matches
`AWEA_MODE_REGISTRY` via the `from_registry` source/probe.

## 1. Modes

| Mode | Book | Slow gate | Fast gate | Ladder |
|---|---|---|---|---|
| `awea_standard` | TQQQ 30%, MIDU 15%, EDC 15%, UTSL 15%, UGL 10%, SDCI 15% | TQQQ, UTSL, UGL | MIDU, EDC, SDCI | EDV → GLD → IEF → BIL |
| `awea_europe` | TQQQ 20%, EURL 10%, MIDU 15%, EDC 15%, UTSL 15%, UGL 10%, SDCI 15% | TQQQ, EURL, UTSL, UGL | MIDU, EDC, SDCI | EDV → GLD → IEF → BIL |

The Europe variant moves 10 points of the TQQQ sleeve into 3× Europe (EURL),
which uses the slow gate (assumed). Both books sum to 100%; no bonds by default.
Constants: `FAST_MONTHS = 4`, `SLOW_MONTHS = 8`. Declared
`min_history_months = SLOW_MONTHS + 1 = 9`.

## 2. Universe (exact tickers and roles)

| Role | Tickers |
|---|---|
| Book sleeves | `TQQQ, MIDU, EDC, UTSL, UGL, SDCI` (+ `EURL` in europe) |
| Defensive ladder (shared) | `EDV` (long Treasuries) → `GLD` (gold) → `IEF` (intermediate Treasuries) → `BIL` (cash) |

`investable = sorted(book ∪ gates ∪ ladder)`. DATA_SOURCES: yahoo
`[BIL, EDC, EDV, EURL, GLD, IEF, MIDU, SDCI, TQQQ, UGL, UTSL]`.
Uses REAL LETF price history only (no simulated pre-inception proxies); the
honest window starts when all sleeves exist (SDCI: May 2018).

## 3. Data inputs and point-in-time timing

- **Prices:** the runner's daily panel (`run(S)` → `strip_until_all_tickers_valid`
  → `run_daily_direct(S_clean)`).
- **Signal calendar:** month-end closes — `groupby(to_period("M")).tail(1)` on the
  daily panel (last actual trading day of each calendar month).
- **Gate averages:** `fast_avg = month-ends.rolling(4).mean()`,
  `slow_avg = month-ends.rolling(8).mean()` — causal; warmup is NaN.
- **Positions applied to the NEXT month** (no lookahead).

## 4. Signal computation (per month-end T)

For each month-end T and each sleeve s with book weight w:

1. `gate_on = (close_s[T] > avg_s[T])` — **strict** `>`, using the 4-month average
   for fast-gate sleeves, the 8-month average for slow-gate sleeves.
2. If `gate_on` **or the average is NaN** (`gate_on or pd.isna(gate_on)` → hold):
   `off_count[s] = 0`; the sleeve keeps its full book weight w.
3. Else (gate off): `off_count[s] += 1` (consecutive months off);
   `rung = min(off_count[s], 4) − 1`; the sleeve's weight w moves to
   `ladder[rung]` — i.e. month 1 off → EDV, month 2 → GLD, month 3 → IEF,
   month 4+ → BIL (stays at the bottom rung).
4. When the gate turns back on, the sleeve re-enters at full book weight and
   `off_count` resets to 0.

## 5. Portfolio construction (per month-end T)

Each sleeve contributes either its book weight to itself (gate on) or its book
weight to exactly one ladder rung (gate off). Monthly weights sum to exactly
1.0 (hard error otherwise, `atol=1e-10`). Multiple sleeves may stack on the same
ladder rung (weights add).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Gate | strict `close > N-month average`; equality → gate OFF (sleeve cascades) |
| NaN average (warmup) | treated as gate ON (sleeve held) |
| Ladder depth | capped at 4 rungs: `min(off_count, 4) − 1`; 4th+ consecutive off-month stays in BIL |

## 7. Gates/filters

The per-sleeve trend gates ARE the strategy (§4). No additional filters.

## 8. Warmup, validity, and start of track record

- **Warmup:** 8 monthly closes for the slow gate (declared `min_history_months=9`).
  `compute_valid_start_date`: per book asset, the 9th monthly observation
  (`SLOW_MONTHS + 1`); start = the max across book assets. SDCI (May 2018) binds.
- **Validity:** NaN gate averages hold the sleeve (no signal emitted off warmup).
- **Track record start:** the computed valid start date; reference start
  **2019-01-31** for both modes.
- **Panel contract (Oct 18, 2026):** DEFAULT — the runner trims to the common
  valid period, and the strategy additionally self-trims via
  `strip_until_all_tickers_valid` and derives its own per-mode valid start.
  Benign: the 4m/8m gate warmups restart at the self-trim date, which coincides
  with the runner's trim for the mode's tickers — no consumable pre-trim history
  is destroyed. No code follow-up needed.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly — the full book (sleeves + ladder) is
  re-set every month-end.
- **Signal → execution:** Convention A (standardized Oct 12, 2026 — this file
  was missed by the earlier batches and still carried `.ffill().shift(1)`).
  `run_daily_direct` returns `B_d[t]` = weights decided at close t (monthly
  weights forward-filled onto the daily index from the valid start date, no
  internal shift); the runner's `B.shift(1)` applies the one-day lag.
- Daily weights on active days must sum to 1.0 (hard error, `atol=1e-10`).

## 10. Worked example

`awea_standard`, month-end T: TQQQ close > 8m average (hold 30% TQQQ); MIDU
close ≤ 4m average, 1st month off → 15% → EDV; EDC close ≤ 4m average, 3rd
consecutive month off → 15% → IEF; UTSL, UGL, SDCI gates on → 15% / 10% / 15%.
Portfolio: TQQQ 30%, UTSL 15%, UGL 10%, SDCI 15%, EDV 15%, IEF 15% (sums 100%).
Next month MIDU's gate turns back on → 15% returns to MIDU, its off-counter
resets; EDC's 4th off-month would move its 15% from IEF to BIL.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched by File):

| Mode | Window | CAGR | Sharpe | MaxDD |
|---|---|---|---|---|
| `awea_standard` | 2019-01-31 → 2026-10-16 | 18.21% | 0.70 | −30.20% |
| `awea_europe` | 2019-01-31 → 2026-10-16 | 15.95% | 0.67 | −28.65% |

(File docstring post-fix standalone: standard 18.87%/0.72/−30.20%, europe
16.31%/0.67/−28.65%, 2019-01-31 → 2026-10-12 — consistent. Blog card claims
26.10%/1.0/−47.60% from 1972 — not comparable: simulated pre-inception history.)

## 12. Known deviations from the paper

1. **Slow gate 8 months assumed** (card text truncated).
2. **Ladder one-rung-per-month mechanics assumed** (card does not spell out the
   cascade timing).
3. **EURL slow gate assumed** (Europe variant).
4. Real LETF history only — no simulated pre-inception proxies (honest window
   from SDCI's May-2018 inception).

## 13. Pseudocode

```
INPUT: daily panel P (runner-trimmed, then self-trimmed to all-valid)
M = month-end closes (last trading day per calendar month)
fast_avg = M.rolling(4).mean(); slow_avg = M.rolling(8).mean()
off_count = {sleeve: 0}
for each month-end T in M:
    row = zeros over investable
    for sleeve s with book weight w:
        avg = fast_avg[T,s] if s in fast_gate else slow_avg[T,s]
        gate_on = (M[T,s] > avg)
        if gate_on or isna(gate_on): off_count[s] = 0; row[s] += w
        else:
            off_count[s] += 1
            rung = min(off_count[s], 4) - 1
            row[ladder[rung]] += w
    assert sum(row) == 1.0 (tol 1e-10)
    emit row
start = max over book assets of 9th monthly observation
B_d = monthly weights forward-filled to daily from start   # Convention A
X_d = gross daily returns; runner applies B.shift(1)
```
