# Implementation Spec — French (1980) Weekend Effect

**File:** `strategy_weekend.py` (class `WeekendEffect`)
**Source:** French, Kenneth R. (1980), "Stock Returns and the Weekend
Effect," Journal of Financial Economics 8(1), pp. 55–69
(https://doi.org/10.1016/0304-405X(80)90021-5). The weekend definition
and the negative-weekend-return finding are the paper's; the window
(2007–2026) tests post-publication decay, which the literature
documents.
**Replication status:** rule replication (post-publication decay test).
**Spec scope:** both modes, `weekend_avoid` and `weekend_hold`.

## 1. Modes

| Mode | Rule (daily) |
|---|---|
| `weekend_avoid` | Hold SPY at every close EXCEPT pre-weekend closes, when it holds BIL |
| `weekend_hold` | Diagnostic: hold SPY ONLY at pre-weekend closes (earns only the weekend return), BIL otherwise |

## 2. Universe (exact tickers and roles)

Both modes: `MODE_REGISTRY[mode]["tickers"] = {"equity": "SPY", "cash":
"BIL"}`. Roles are per-algorithm (read from config; the class reads
no ticker literals). `tickers = investable = all_assets = [SPY, BIL]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for SPY and BIL; the panel is
  `prices_daily[[SPY, BIL]].dropna().sort_index()`.
- **Pre-weekend definition (code):** a trading day t is "pre-weekend"
  iff the gap to the NEXT trading day is ≥ 3 calendar days:
  `pre_weekend[:-1] = (idx[1:] − idx[:-1]).days ≥ 3`. Normally Friday
  (Fri→Mon); also Thursday before a Friday holiday (Thu→Mon). The LAST
  day of the panel is never flagged (no next day).
- **Cash-leg start:** `dropna()` on [SPY, BIL] means the track record
  starts at the first date BOTH are valid — BIL inception 2007-05-30
  (library precedent: strategy_turnmonth.py). **There is no pre-2007
  cash proxy; the strategy simply cannot run before BIL exists.**
- The paper's Fri→Mon window is generalized to "≥3-calendar-day gap"
  to handle holidays (documented deviation).

## 4. Signal computation (per trading day t)

- `in_spy_t = ~pre_weekend_t` (`weekend_avoid`) or `pre_weekend_t`
  (`weekend_hold`).
- `B_d[in_spy, SPY] = 1.0`; `B_d[~in_spy, BIL] = 1.0`. Binary; rows sum
  to 1.0.

## 5. Portfolio construction

- 100% SPY or 100% BIL every day; no costs modeled.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Gap == 3 days | `≥ 3` → pre-weekend (inclusive) |
| Final panel day | Never pre-weekend |
| Missing BIL (pre-2007) | Row dropped by `dropna` — no signal at all |

## 7. Warmup, validity, and start of track record

- No warmup beyond BIL inception: the record starts 2007-05-30 (first
  date both tickers valid).
- `PRICE_TYPE = "absolute"`.

## 8. Rebalance schedule and execution timing

- **Daily** calendar rule; positions change every Friday (and around
  holidays).
- **Convention A:** `B_d[t]` = weights decided at close t, NO internal
  shift; the runner's `B.shift(1)` applies the execution lag. Effect
  for `weekend_avoid`: the Friday close decision (BIL) becomes
  effective Monday — the position earns Monday in cash and therefore
  **avoids the Fri-close→Mon-close weekend return**, matching the
  paper's window.
- The file's own `main()` computes stats with `res.B.shift(1)` —
  consistent with Convention A.

## 9. Panel contract

- **Runner default** — no `prepare_panel` override; prices from the
  runner's panel.
- `DATA_SOURCES`: yahoo BIL, SPY; csv taa_prices.csv (used by `main()`
  for the French Table 1 analogue).

## 10. Worked example

Week of 2026-10-12: Mon 10/12 → Tue … → Fri 10/16 (next trading day
Mon 10/19, gap 3) → Friday is pre-weekend. `weekend_avoid`: SPY
Mon–Thu closes, BIL at Friday's close (effective the following Monday
via the runner's shift — the Fri→Mon return is earned in cash).
`weekend_hold`: BIL Mon–Thu, SPY at Friday's close (earns ONLY the
Fri→Mon return).

## 11. Reference results (for validation, not for fitting)

- Paper Table 1: mean Monday (weekend) return **−0.168%** (1953–1977
  NYSE, significant); Tue–Fri means +0.06% to +0.12%.
- Ours: the file's `main()` prints the mean-daily-SPY-return by weekday
  (1993–2026) as the French Table 1 analogue, plus per-mode stats
  (Convention A, BIL from 2007-05-30). Full numbers: research note
  `research/academic_pre2024_hunt_20261012.md` (weekday-mean table);
  `data/paper_algorithm_map.csv`; `data/final_summary_report.csv`.
- Drawdowns observed on the window (in-file): Sep–Oct 2008 (weekend
  gaps in a crash — the rule is ~80% invested, tracks the market);
  Mar 2020 (limit-down Mondays — happened to be in cash over the worst
  gaps; "looks like genius, is actually luck").

## 12. Known deviations from the source

1. SPY total return (1993+) vs NYSE value-weighted 1953–1977.
2. BIL cash leg from 2007-05-30; no pre-BIL proxy — strategy starts
   2007 (library precedent: strategy_turnmonth.py).
3. Weekend defined by ≥3-calendar-day gap (handles Friday holidays;
   the paper uses Fri→Mon).

## 13. Pseudocode

```
INPUT: daily SPY/BIL closes, both valid (dropna -> start 2007-05-30)
for each trading day t (in order):
    pre_weekend = (next trading day - t) >= 3 calendar days
    weekend_avoid: w = 100% BIL if pre_weekend else 100% SPY
    weekend_hold:  w = 100% SPY if pre_weekend else 100% BIL
DAILY: B[t] decided at close t; runner applies t+1 execution lag
       (Friday's BIL decision is effective Monday -> weekend return avoided)
```
