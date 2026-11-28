# Algorithm Strat — Equity-curve gate (eqcurve)

**Source:** Allocate Smartly, "Surfing the Equity Curve," 11 May 2026.
URL: https://allocatesmartly.com/surfing-the-equity-curve-using-trend-following-to-switch-strategies-on-and-off/
No PDF. HTML article. Read 2026-11-08.
**Code:** `research/sandbox/sandbox_strategy_eqcurve.py`
**Status:** sandbox only. Honest negative. Logged in
`research/sandbox/REJECTED.md` and kept so the negative can be rerun.
Not promoted.

## 1. The bet

Turn a sleeve off when its own equity curve rolls over, and turn it
back on when the curve turns up. The article's own conclusion is that
the gate does not reliably beat the average sleeve. This file tests
that conclusion on a frozen substitute panel.

## 2. Universe

Eight sleeves. The tickers are not literals inside `build_sleeves`.
They are `FROZEN_SLEEVE_CONFIG`, stored on every mode's `params` and
passed in.

| Sleeve | Rule | Tickers |
|---|---|---|
| `spy_sma10` | month-end close above its 10-month average, else cash | SPY |
| `tlt_sma10` | same | TLT |
| `gld_sma10` | same | GLD |
| `qqq_sma10` | same | QQQ |
| `gem_spy_efa` | 12-month winner of SPY and EFA, if it beats 12-month cash, else cash | SPY, EFA |
| `sixty40` | 60% SPY, 40% IEF, restated each month-end | SPY, IEF |
| `perm4` | 25% each SPY, TLT, GLD, SHY | those four |
| `sector3` | top 3 of the nine sector ETFs by 12-month return, equal weight | XLB XLE XLF XLI XLK XLP XLU XLV XLY |

Cash inside a sleeve is lagged DTB3/252. This is not the Allocate
Smartly 100+ library. Root `strategy_gem.py` and the permanent-portfolio
and sector files are not imported. Those classes return their own
`AlgoResult`. Section 4.1 step 6 treats that import as a sign the rule
belongs in the other file.

## 3. Panel contract

`run_daily_direct` loads `sleeve_price_names(self.params["sleeves"])`.
A supplied frame with those columns is used as-is. DTB3 on the frame
is the cash rate. If it is absent, the FRED cache supplies lagged
DTB3/252. B is the ETF-level mix plus CASH. A sleeve whose gate is off
contributes 100% CASH. The eight sleeves are then equal-weighted.
Rows before every sleeve has a finite gate stay NaN. No zero-fill.

`run()` sets `.sleeves` to the sleeve-return panel `main()` prints
against. That attribute was missing and `main()` crashed.

## 4. Signal

At each month-end, build the sleeve's equity from its daily returns
through that date. `rule=ma`: on when the `fast`-month average of the
equity level is above the `slow`-month average. `rule=abs`: on when
the trailing `fast`-month return of the equity is positive. The state
at month-end t is the decision. It is forward-filled onto later
sessions and the runner shifts once. It does not apply to the decision
day's return.

## 5. Modes

| Mode | Rule | Fast | Slow | Role |
|---|---|---:|---:|---|
| `ma_6_12` | moving average | 6 | 12 | Headline. The cell the article says looked best and then calls noise. |
| `ma_3_12` | moving average | 3 | 12 | Shorter gate. Frozen before the run. |
| `ma_12_24` | moving average | 12 | 24 | Slower gate. |
| `abs_12` | absolute momentum | 12 | 12 | Trailing 12-month sleeve return > 0. |
| `abs_6` | absolute momentum | 6 | 6 | Trailing 6-month sleeve return > 0. |

None of these was picked after seeing the result. The article tests
both moving-average and absolute-momentum gates.

## 6. Results

2006-12-01 to 2026-11-06, after the sleeves have a common history.

| Book | CAGR | Sharpe | Max DD |
|---|---:|---:|---:|
| `ma_6_12`, runner print | 7.24% | 0.89 | -15.71% |
| `ma_6_12`, 252-session | 7.25% | 0.90 | -15.71% |
| Ungated equal weight, earlier run on the same panel | 8.46% | 0.942 | -15.75% |

The gate does not help. `main()` prints the equal-weight sleeve book
on the headline dates so that comparison is regenerated, not hardcoded.
No published CAGR exists. Verdict: the source's negative result
replicates on this substitute panel.

## 7. Deviations

D1 Eight frozen sleeves, not the author's 100+ strategies. D2 Cash is
lagged DTB3. D3 The executed book is the month-end target, forward-filled,
not a second drift on top of the sleeve's own drift. The sleeve return
used by the gate still drifts inside the month. D4 No costs. D5 The
article also tests absolute momentum against the T-bill. The `abs_*`
modes are trailing sleeve return > 0 only. That second hurdle is not
a mode.

## Independent review

Reviewer: independent agent (did not author this file).
Date: 2026-11-09.
Checked the spec against
`docs/literature/allocatesmartly_2026_eqcurve/source.md` (HTML; no PDF)
and `research/sandbox/sandbox_strategy_eqcurve.py`.

Verdict: **PASS.** Honest negative. Kept in the sandbox and in
REJECTED.md. Do not promote.

Findings:

1. The five modes match the registry, including `abs_12` and `abs_6`.
   The article also tests absolute momentum versus T-bills. That
   variant is not a mode. Added as D5. Not a silent code change: the
   published negative result is about the moving-average gate, which
   is implemented.
2. Gate at month-end t is written onto that date, forward-filled, and
   the runner shifts once, so the decision day's return still uses the
   previous gate. A sleeve that is off is 100% `CASH`. The eight
   sleeves are then equal-weighted. Rows before every sleeve has a
   finite gate stay NaN. Confirmed in `decision_weights`.
3. The sleeve table matches `FROZEN_SLEEVE_CONFIG` (10-month SMA on
   SPY, TLT, GLD, QQQ; 12-month SPY/EFA versus cash; 60/40; four-way
   permanent mix; top 3 of the nine sectors). Confirmed.
4. Panel is not trimmed before the sleeve signals. Each sleeve's own
   warmup leaves that sleeve's target absent, and the blend waits for
   all eight. Confirmed.
5. `run().sleeves` is set from the weight frame's attribute, including
   when the blend is empty. That is what `main()` prints against.
   Confirmed.
## Implementation map

| Piece | Where |
|---|---|
| Registry | `EQCURVE_MODE_REGISTRY` (five modes, sleeves on `params`) |
| Sleeves | `build_sleeves(prices, sleeves)` |
| Gate | `decision_weights` |
| Entry | `EqCurve.run_daily_direct` |
| Test | `test_distresstaa_and_eqcurve_main_expose_sleeves` |

`main()` prints every mode and reads `res.sleeves`. The test calls
`main()` on a synthetic panel with `tbill_daily` patched, so a missing
`.sleeves` fails in pytest instead of at the next manual run.
