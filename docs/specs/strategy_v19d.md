# Implementation Spec — V19d: dual Faber-gated 2x pods + trend-gated gold

**File:** `strategy_v19d.py` (class `V19dAlgo`)
**Source:** Practitioner project: rarejae/regime-engine (GitHub),
"V19d Production Specification", status LOCKED 2026-04-13
(https://github.com/rarejae/regime-engine). This is a **RULE
REPLICATION of a practitioner's published GitHub project, NOT a
peer-reviewed paper.**
Supporting notes (read 2026-10-14):
`research/context/V19D_PRODUCTION_SPEC.md`,
`research/experiments/V19D_FINAL_BACKTEST.md`,
`research/experiments/2026-07-18_v19d_start_date_sensitivity.md`.
**Replication status:** LABELED RECONSTRUCTION from the written spec
(the author's code was not consulted). Signal-level replication is
near-exact (monthly Faber scores match the author's published
allocation table 289/291; CB fires on the same dates, 36 vs 37 events;
daily return math matches their COVID daily file within 0.05pp).
**Per-metric, NOT replicated, plainly** — ours (2026-10-14):
**15.63% CAGR / 0.795 Sharpe / −32.21% MaxDD** over 2001-05-31 →
2026-10-14 (15.68%/0.794/−32.21% on the source window) vs published
**17.27% / 0.866 / −25.1%** (~2002-01 → 2026-04-13, 291 months).
The gap is almost entirely the **A6 CB-timing quirk**: the author's
own backtest applies the circuit-breaker exit on the trigger day
itself (same-bar — evidenced by their published daily file showing
Pod 2 in cash ON 2020-02-27 earning −4.55% QLD-only, which requires
avoiding SSO's −9.02% drop that day), while the spec text says "Exit
to CASH at next market open", which is what this file implements. A
diagnostic same-day variant reproduces their numbers almost exactly
(18.08%/0.906/−23.66%). Same-day execution is lookahead (it uses the
close to avoid that close's loss) and contradicts the author's own
live-trading procedure (Telegram alert → "approve exit at next
open"), so this file deliberately implements the spec text, NOT the
backtest quirk.
**Spec scope:** the `V19dAlgo` class and its single registry mode.

## 1. Modes

| Mode | Description |
|---|---|
| `v19d` | Dual Faber-gated 2x pods (QQQ/QLD + IVV/SSO) + trend-gated IAU gold |

Single-mode strategy.

## 2. Universe (exact tickers and roles)

From `V19D_MODE_REGISTRY["v19d"]["tickers"]`:

| Role | Ticker | Use |
|---|---|---|
| `pod1` | QQQ | Pod 1 trend asset (unlevered fallback) |
| `pod1_lev` | QLD | Pod 1 leveraged leg (2x QQQ) |
| `pod2` | IVV | Pod 2 trend asset (unlevered fallback) |
| `pod2_lev` | SSO | Pod 2 leveraged leg (2x S&P 500) |
| `gold` | IAU | Gold sleeve (never leveraged) |
| `cash` | RF | French daily 1m T-bill rate (A1) |

B columns = `[QQQ, QLD, IVV, SSO, IAU, RF]` (cash last; §5).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the five ETFs from
  `data/taa_prices.csv` (`_load_panel`, via `ensure_cache`);
  weekend-artifact rows (no QQQ/IVV close) dropped.
- **Risk-free:** `data/french_rf_daily.parquet`, percent→decimal,
  reindexed to the price index and forward-filled; **A5:** ffilled
  past the French file's end (2026-08-31) to the price end.
- **Faber score** (per asset, per day): count of daily SMAs
  (`SMA_LENS = (126, 200, 252)`, `min_periods=n`) with `close > SMA`
  — score ∈ {0,1,2,3}, NaN until all three SMAs are valid (no warmup
  zero-filling). Evaluated **through month-end T**, applied to month
  **T+1** allocations.
- **Circuit breaker** (per asset, per day): `close < SMA126 AND
  close < SMA200 AND close < SMA252` (strict); False during warmup
  (NaN comparisons).
- **Leveraged-leg returns** (`_build_returns`): QLD/SSO use **actual**
  returns post-inception; pre-inception simulated per the spec
  formula: `R_lev(t) = 2·R_und(t) − rf_daily − expense/252` with
  `EXPENSE = {QLD: 0.0095, SSO: 0.0089}`, `TRADING_DAYS = 252`.
  **A4 seam discrepancy (document as-is):** the docstring's A4 says
  "on QLD/SSO's first actual-return date the simulated return is
  used"; the code does the opposite —
  `col.loc[first_ret:] = 1.0 + actual.loc[first_ret:]` uses the
  **actual** return from the first valid return date onward, simulated
  only strictly before it. **Doc/code discrepancy, needs review.**
  Cash leg: `1 + rf_daily`. All columns `.fillna(1.0)`.
- **Panel/rf alignment quirk:** `run(S)` → `run_daily_direct(S)`
  uses the passed panel as `px` but takes `rf` from the cached
  `_load_panel` **without reindexing to S's index** — pandas aligns
  on the index, so any date mismatch yields NaN → `fillna(1.0)`
  (cash earns 0, lev-sim legs flat) on the mismatched days. In
  practice both come from the same `taa_prices.csv` source, so this
  is theoretical; documented for builder awareness.

## 4. Signal computation

### 4a. Monthly allocation tables (scores through month-end T)

**Pod 1** (`_pod1_alloc(s_qqq, s_ivv)`; IVV is a guard for leverage
only, never held):

| QQQ score | IVV score | Pod 1 allocation |
|---|---|---|
| 3 | ≥ 2 | 100% QLD (2x) |
| 3 | ≤ 1 or NaN | 100% QQQ (guard strips leverage) |
| 2 | — | 70% QQQ + 30% cash |
| 0 / 1 / NaN | — | 100% cash (empty dict) |

**Pod 2** (`_pod2_alloc(s_ivv)`; no guard):

| IVV score | Pod 2 allocation |
|---|---|
| 3 | 100% SSO (2x) |
| 2 | 70% IVV + 30% cash |
| 0 / 1 / NaN | 100% cash |

**Gold** (`_gold_alloc(s_iau)`; **A2:** NaN → cash — the file does
NOT invent a pre-2005 gold proxy even though the spec's notes imply
the author used a longer gold series):

| IAU score | Gold allocation |
|---|---|
| 3 | 100% IAU |
| else (< 3 or NaN) | 100% cash |

Score 2 → 70% unlevered equity + 30% cash (not 100% unlevered; the
author's V19C test found it a wash, marginally better in crises).

### 4b. Circuit breaker (daily, mid-month)

- Condition: asset closes below ALL THREE SMAs (§3).
- **Armed only when the sleeve is in its risk-on state:** Pod 1
  armed iff its current allocation holds QLD; Pod 2 armed iff it
  holds SSO; gold armed iff it holds IAU. A breach while the sleeve
  holds 70%-equity or cash is NOT an exit event (the author's 37-event
  CB log shows Score 3 for every event; the execution checklist only
  alerts "QLD→cash / SSO→cash").
- On fire: sleeve exits to **cash** (not to unlevered equity);
  `armed[k] = False` (exit consumed, no re-arm mid-month);
  **re-entry only at the next monthly rebalance**.
- **A6 timing (deliberate, spec-text-faithful):** a breach at close
  t exits the sleeve in B[t]; via Convention A (`B.shift(1)`) the
  exit is effective for day t+1's return — "exit to cash at next
  market open". The author's own backtest instead applies the exit
  same-day (lookahead — see the header); this file does NOT.

### 4c. Monthly loop (rebalance, drift check, CB re-entry)

At each month-end (`me[i]` true; month-ends = last trading day of
each calendar month, with the final panel row forced False so no
phantom rebalance occurs on a partial month):
1. `cb_on` reset to all-False (CB re-entry — the sleeve rejoins per
   the fresh scores; no mid-month re-entry).
2. Drift check: sleeve NAV fractions vs `TARGETS = (0.45, 0.45,
   0.10)`; if `max|frac − target| > DRIFT_TOL = 0.05` (**A3:**
   ±5 absolute percentage points, not relative) → contrarian
   rebalance `nav = TARGETS × total` (`n_rebal += 1`).
3. Fresh allocations `cur[k]` from scores through month-end (§4a).
4. **Re-arm:** `armed = [QLD in cur[0], SSO in cur[1], IAU in
   cur[2]]` — the sleeve is armed for the new month iff its fresh
   allocation holds the leveraged leg (pods) or IAU (gold);
   otherwise it starts the month disarmed.

On non-month-end days only the daily CB check (§4b) runs.

## 5. Portfolio construction

- Per day i: sleeve k's NAV fraction `frac[k] = nav[k]/Σnav`;
  `B[i, col] += frac[k] × w` for each `(col, w)` in the sleeve's
  effective allocation (`{}` if its CB fired, else `cur[k]`);
  `B[i, RF] = 1.0 − B[i, :-1].sum()` — cash is the residual, so **B
  rows always sum to exactly 1.0**. Crash-freed capital is parked in
  cash inside its own sleeve ("cash absorbs freed capital"), never
  rotated into the surviving sleeve.
- The internal `nav` simulation compounds each sleeve separately:
  `nav[k] *= 1 + Σ w·r_col + (1−Σw)·r_cash` using next-day returns
  (book-keeping only; the returned B is unshifted and the library's
  Convention A shift gives T+1 execution — consistent).
- Effective equity by state (source): QLD+SSO+IAU = 180% equity;
  cash+cash+IAU = 0% equity; nine states tabulated in the spec.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Faber score | Strict `close > SMA`; equality scores 0 for that SMA |
| CB condition | Strict `close <` all three SMAs |
| Pod 1 guard | IVV score ≤ 1 (or NaN) strips leverage; ≥ 2 allows it |
| Drift band | `> 0.05` absolute pp triggers rebalance (exactly 0.05 does not) |
| Pre-inception lev | Simulated per spec formula until first actual return (A4 seam discrepancy noted in §3) |
| Gold pre-2005 | 100% cash until the first valid IAU Faber score (A2) |

## 7. Warmup, validity, and start of track record

- The simulation starts at `t0` = the first month-end with valid
  QQQ **and** IVV Faber scores (needs 252 trading days of QQQ/IVV
  history); `idx = px.index[px.index >= t0]` — no rows before t0.
  Before the first valid scores the book is empty (no lookahead, no
  zero-filled warmup). Reference: `t0` = 2001-05-31
  (`res.first_date`).
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies. `run(S)` → `run_daily_direct(S)`
  (the "union-frame convention" comment); `run(None)` self-loads via
  `_load_panel`. Note the §3 rf-alignment quirk when a foreign panel
  is passed.
- Diagnostics on the result: `res.cb_events` (per-sleeve counts),
  `res.rebalance_events`, `res.first_date`, `res.last_date`.

## 8. Rebalance schedule and execution timing

- **Monthly:** full re-decision at every month-end (scores → §4a
  tables), plus the drift-triggered contrarian rebalance to 45/45/10.
- **Daily:** CB exits only (to cash, §4b); no other intra-month
  trading. Re-entry after a CB happens at the next monthly
  rebalance only.
- **Signal → execution:** month-end decision recorded in B at the
  month-end; CB exit recorded in B at the trigger close; both
  effective from the next trading day via Convention A. A6
  deliberately implements the spec text (next-open), not the
  author's same-day backtest behavior.

## 9. Worked example

Month-end T = 2021-12-31: QQQ closes above all three daily SMAs
(score 3); IVV also score 3 → Pod 1 = 100% QLD. IVV score 3 → Pod 2
= 100% SSO. IAU score 2 → gold = cash. B for January: 45% QLD, 45%
SSO, 10% cash (= 180% effective equity). On 2022-01-24 QQQ closes
below all three SMAs while Pod 1 holds QLD (armed) → CB fires: Pod
1's sleeve exits to cash in B[2022-01-24], effective 2022-01-25
(the −12.8% January at ~180% effective equity is the source's
"unprotected first month" structural limitation). Pod 1 stays in
cash until the January-31 month-end scores re-decide.

## 10. Reference results (for validation, not for fitting)

- **Ours (2026-10-14), full window 2001-05-31 → 2026-10-14:
  15.63% CAGR / 0.795 Sharpe / −32.21% MaxDD**
  (15.68%/0.794/−32.21% on the source window ~2002-01 → 2026-04-13).
- **Published (source): 17.27% / 0.866 / −25.1%** (~2002-01 →
  2026-04-13, 291 months) — NOT replicated per-metric; the gap is
  the A6 CB-timing quirk (header). Signal-level replication is
  near-exact (289/291 monthly scores; 36 vs 37 CB events).
- Diagnostic same-day-CB variant: 18.08%/0.906/−23.66% — confirms
  the A6 diagnosis; deliberately not shipped (lookahead).
- Source drawdown episodes: COVID Feb–Mar 2020 −25.1% (strategy's
  worst); GFC 2007–09 −16.4%; 2022 bear −17.6% (entered Jan 2022 at
  180% effective equity, −12.8% that month); dot-com 2002–03 −2.3%.
  Lesson (source): the −25.1% MaxDD is a structural floor from
  unlevered equity in the ~23-day CB-to-rebalance window.

## 11. Known deviations from the source

1. **A6 (deliberate):** next-open CB execution per the spec text;
   the author's backtest uses same-day (lookahead) effectiveness —
   expect our CAGR/MaxDD to undershoot in CB-heavy crash months
   (Oct 2018, Aug 2015, Jan 2016, Jun 2016).
2. **A1:** "cash" undefined in the spec → Ken French daily 1m
   T-bill rate (repo convention; also feeds the lev-simulation
   financing term).
3. **A2:** no pre-2005 gold proxy — gold sleeve sits in cash until
   the first valid IAU Faber score (spec notes imply the author used
   a longer gold series).
4. **A3:** drift band read as ±5 absolute percentage points.
5. **A4:** QLD/SSO simulation seam — code uses actual returns from
   the first valid return date; docstring text says simulated on
   that date (discrepancy flagged in §3).
6. **A5:** French RF ffilled past 2026-08-31.

## 12. Pseudocode

```
INPUT: daily closes QQQ, IVV, IAU, QLD, SSO (+ French daily RF)
score(asset, t) = #{n in (126,200,252): close(t) > SMA_n(t)}   # NaN in warmup
CB(asset, t) = close(t) < SMA126(t) and < SMA200(t) and < SMA252(t)
X: QLD/SSO = actual post-inception else 2*R_und - rf - expense/252; cash = 1+rf
t0 = first month-end with valid QQQ and IVV scores
for each day i >= t0:
    if month-end:
        cb_on = [F,F,F]; re-arm = False
        if max|nav_frac - (0.45,0.45,0.10)| > 0.05: nav = targets * total
        cur = [pod1_alloc, pod2_alloc, gold_alloc] from scores through today
        armed = [QLD in cur0, SSO in cur1, IAU in cur2]
    else:
        for each sleeve k (armed and not cb_on and CB fires): cb_on[k]=True
    eff[k] = {} if cb_on[k] else cur[k]
    B[i] = sum_k nav_frac[k] * eff[k];  B[i, RF] = 1 - sum(others)
    nav[k] *= 1 + sleeve return over (i, i+1]     # internal book-keeping
# Convention A: B[t] (month-end decision / CB exit) effective from t+1
daily return: r(d) = B.shift(1)(d) . (X(d) - 1)
```
