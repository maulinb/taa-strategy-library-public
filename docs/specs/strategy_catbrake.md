# Implementation Spec — Catastrophe Brake (BestFolio, 2026)

**File:** `strategy_catbrake.py` (class `CatastropheBrake`, plus the
reusable `catastrophe_brake_signal()` function)
**Source:** BestFolio Research (2026), "A simple safety brake for leveraged
portfolios" (https://bestfolio.app/blog/catastrophe-brake-leveraged-portfolios,
Jun 2026, upd. Sep 2026).
**Replication status:** verified replication (of the brake rule; the base
portfolios are representative, not BestFolio's exact mixes).
**Spec scope:** the `CatastropheBrake` class and its 6 registry modes (3
braked + 3 plain buy-and-hold baselines).

## 1. Modes

Mode names encode brake × base: `catbrake_<base>` (brake on) vs
`<base>_plain` (brake off, buy-and-hold baseline).

| Mode | Brake | Base portfolio |
|---|---|---|
| `catbrake_upro_bh` | ON | `upro_bh`: 100% UPRO (naked 3×) |
| `catbrake_lev6040` | ON | `lev6040`: 60% UPRO / 40% TMF (leveraged 60/40) |
| `catbrake_lev_rp` | ON | `lev_rp`: 40% UPRO / 40% TMF / 20% GLD (leveraged risk parity) |
| `upro_bh_plain` | OFF | 100% UPRO |
| `lev6040_plain` | OFF | 60% UPRO / 40% TMF |
| `lev_rp_plain` | OFF | 40% UPRO / 40% TMF / 20% GLD |

Mode parsing: `catbrake_*` → `use_brake=True`, base = suffix;
`*_plain` → `use_brake=False`, base = name minus `_plain`. Unknown base
raises `KeyError`. Per-mode tickers = `sorted(set(base tickers) ∪ {SPY,
BIL})`. Assumptions (file): A1 brake signal from SPY month-end vs 10m SMA;
A2 three consecutive months below → BIL, re-enter first month above; A3
representative base portfolios; A4 real LETF histories only (UPRO/TMF
2009+), pre-inception not modelled.

## 2. Universe (exact tickers and roles)

**Signal ticker:** `SPY` (the brake is always computed from SPY, regardless
of base). **Cash leg:** `BIL` (the whole portfolio moves here when the
brake trips). **Base legs:** `UPRO`, `TMF`, `GLD` per the mode table above.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes from the runner panel. `run(S)` first
  applies `strip_until_all_tickers_valid(S[tickers])` — the panel is cut to
  the first date where **all** tickers (incl. UPRO/TMF, 2009+) have data,
  enforcing the documented 2009+ window (2026-10-12 audit fix; before it the
  class had no `run()` and all 6 modes were silently omitted from library
  runs).
- **Signal calendar:** month-ends of the (stripped) panel
  (`groupby(period("M")).tail(1)` on rows with any valid price).
- **Signal input:** SPY month-end closes only.

## 4. Signal computation (per signal date T = month-end)

`catastrophe_brake_signal(spy_monthly_close)`:

1. `sma = rolling(10).mean()` of SPY month-end closes (10-month SMA,
   includes the signal month).
2. `below = close < sma` (strict; NaN SMA → False).
3. `consec` = running count of consecutive `below` months
   (`below.groupby((~below).cumsum()).cumsum()`).
4. State machine, chronological: if not in brake and `consec ≥ 3` → brake
   ON; if in brake and `close > sma` (strict) → brake OFF (re-enter the
   first month back above). Output: boolean Series, True = brake ON (move
   to cash).

The three-month confirmation (vs Faber's 1-month) avoids whipsaws; the
brake only trips in drawn-out bear markets. It sits in cash ~1 month in 8
(~12.5%) per the source.

## 5. Portfolio construction (per signal date T)

- Brake ON → `w_BIL = 1.0`.
- Brake OFF (or plain mode) → the mode's base weights (e.g. 0.60 UPRO /
  0.40 TMF), all else 0.
- Monthly weights are unioned with the daily index and forward-filled to
  daily (`Bm.reindex(combined).ffill().reindex(px.index).fillna(0.0)`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trip | Strict `close < sma`; exactly equal does NOT count as below |
| Confirmation | `consec >= 3` (3 counts) |
| Release | Strict `close > sma` the first month back above |
| NaN SMA (warmup) | `below = False` → brake cannot engage (stays in base) |
| Plain modes | Brake series is all-False — pure buy-and-hold of the base |

## 7. Gates/filters

The catastrophe brake itself is the only gate. No other filters.

## 8. Warmup, validity, and start of track record

- **Warmup:** the 10-month SMA needs 10 SPY month-ends; the brake additionally
  needs 3 consecutive below-months, so the earliest possible trip is ~13
  months after SMA validity.
- **Track-record start:** the panel is stripped to all-tickers-valid
  (UPRO/TMF bind at **2009-06-30**); the published track record starts
  there.
- **Panel contract (recommended):** COMPUTE-FIRST for the SPY signal —
  **code follow-up pending.** `run()` strips the *entire* panel to
  all-tickers-valid (2009-06-30) **before** computing the SPY 10-month SMA,
  discarding real pre-2009 SPY history the SMA legitimately needs (the same
  trim-before-compute mechanism as the pre-trim analysis). Consequence: the
  first ~9 post-strip month-ends have NaN SMA, so the rule cannot be
  evaluated as specified until ~2010-04-30; from then on the SMA uses 10
  real month-ends and matches full-history computation. **No observed impact
  on published results** — the brake fired only 9 months in the window
  (2011, 2020-04, 2022-06/10), all after the SMA settled — but the first 9
  signals are not the specified rule. Recommended: compute the SPY SMA on
  the full (unstripped) panel and trim only the weight track record to
  all-tickers-valid. Do not modify the code — the declaration is for the
  parent to schedule.
- **Code ambiguity (minor, flagged):** `run_daily_direct` contains a dead
  line — `px.pct_change(fill_method=None)` whose result is discarded. Also,
  the standalone `main()` computes returns as `(res.B * (res.X − 1))` with
  **no** shift, while the runner applies `B.shift(1)` — the two disagree by
  one day; the runner's Convention-A math is canonical.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, on the §3 signal calendar (positions
  change only when the brake state changes).
- **Signal → execution:** Convention A — `B_d` holds signal-date weights;
  the runner's `B.shift(1)` executes from the next trading day. (Execution
  timing was standardized to Convention A/t+1 on 2026-10-12; the file's
  older validation figures pre-date it — see §11.)

## 10. Worked example

SPY month-end closes vs 10m SMA:

| Month | Close | SMA10 | Below? | Consec | Brake |
|---|---|---|---|---|---|
| Jan | 400 | 410 | yes | 1 | OFF |
| Feb | 395 | 408 | yes | 2 | OFF |
| Mar | 390 | 405 | yes | 3 | **ON** → 100% BIL |
| Apr | 385 | 400 | yes | 4 | ON → 100% BIL |
| May | 402 | 398 | no | 0 | **OFF** → back to base (first month back above) |

Mode `catbrake_lev6040` would hold 60% UPRO / 40% TMF in Jan–Feb, 100% BIL
in Mar–Apr (effective next trading day after each signal), and 60/40 again
from May.

## 11. Reference results (for validation, not for fitting)

**Oct 17, 2026 full-library run** (`data/final_summary_report.csv`,
2009-06-30 → 2026-10-16):

| Mode | CAGR | Sharpe | MaxDD |
|---|---|---|---|
| `catbrake_upro_bh` | 29.68% | 0.62 | −76.82% |
| `upro_bh_plain` | 32.50% | 0.65 | −76.82% |
| `catbrake_lev6040` | 23.29% | 0.81 | −64.49% |
| `lev6040_plain` | 24.48% | 0.81 | −66.11% |
| `catbrake_lev_rp` | 18.45% | 0.83 | −56.53% |
| `lev_rp_plain` | 19.05% | 0.81 | −59.78% |

The brake trims MaxDD on the diversified bases (lev6040 −64.5% vs −66.1%;
lev_rp −56.5% vs −59.8%) at a small CAGR cost, and fires rarely (9 months).
On naked UPRO the MaxDD is unchanged (−76.82% both) — the 2020 crash leg
happened faster than the 3-month confirmation. The file's older validation
figures (29.39%/0.61/−76.82% braked vs 32.14%/0.64 plain) pre-date the
Convention-A timing fix — the table above is canonical. Source context:
BestFolio reports MaxDD −49%→−33% (SSO/ZROZ/GLD 2×) etc. on longer windows
including 2000–02/2008, which our 2009+ window misses — the brake's showcase
regimes are absent here.

## 12. Known deviations from the source

1. **Base portfolios are representative** leveraged mixes, not BestFolio's
   exact constructions.
2. **2009+ window** (real UPRO/TMF history only) misses 2000–02 and 2008,
   where the brake shines per the source.
3. Standalone `main()` return math lacks the runner's one-day shift (§8) —
   use runner figures.

## 13. Pseudocode

```
INPUT: daily closes for SPY, BIL, UPRO, TMF, GLD
S = strip_until_all_tickers_valid(S)          # 2009-06-30; UPRO/TMF bind
M = last valid row of each calendar month      # signal dates
spy_me = SPY closes at M
sma = spy_me.rolling(10).mean()
below = spy_me < sma                            # strict; NaN -> False
consec = consecutive count of below
in_brake = False
for T in M (chronological):
    if not in_brake and consec[T] >= 3: in_brake = True
    elif in_brake and spy_me[T] > sma[T]: in_brake = False     # strict >
    w[T] = {BIL: 1.0} if (use_brake and in_brake) else base_weights
ffill monthly weights to daily                  # Convention A: runner's shift(1) executes
# PANEL CONTRACT (recommended, code follow-up pending): compute sma/consec on the FULL
# panel's SPY history; strip only the weight track record to all-tickers-valid.
```
