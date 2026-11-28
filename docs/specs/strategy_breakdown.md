# Implementation Spec — 200-Day Breakdown Shorts (Maulin's idea, Oct 13 2026)

**File:** `strategy_breakdown.py` (class `BreakdownAlgo`)
**Source:** none — ORIGINAL RESEARCH. Idea from Maulin, Oct 13 2026
(refined in conversation: "take small quick gains, don't ride the
short"). Context/motivation: Daniel & Moskowitz (2016, JFE), "Momentum
Crashes" — shorting losers is where momentum strategies die (Mar-2009,
Mar-2020 squeezes); the quick-profit-target design is an explicit
defense: bank the follow-through, don't ride into the snap-back. No
published paper implements this rule.
**Replication status:** original research; the ablation grid isolates
each design choice's marginal contribution.
**Spec scope:** the 8 registry modes below.

## 1. Modes (the experiment grid)

| Mode | Profit target | 20d-MA cross cover | Max hold (trading days) | SPY<200d regime gate | Short-only |
|---|---|---|---|---|---|
| `breakdown_2pct` | 2% | yes | 60 | no | no |
| `breakdown_3pct` | 3% | yes | 60 | no | no |
| `breakdown_5pct` | 5% | yes | 60 | no | no |
| `breakdown_10pct` | 10% | yes | 60 | no | no |
| `breakdown_notarget` | none (ride test) | yes | 60 | no | no |
| `breakdown_20d_only` | 5% | **no** | **20** | no | no |
| `breakdown_gated` | 3% | yes | 60 | **yes** | no |
| `breakdown_shortonly_3pct` | 3% | yes | 60 | no | **yes** |

All modes: `MA_LONG = 200`, `MA_REPAIR = 20`.

## 2. Universe (exact tickers and roles)

- **Stock universe:** S&P 500 point-in-time members via
  `members_on("sp500", date)`, refreshed at each month-end and held
  constant within the month. **No lookahead:** month *k* trades the
  PREVIOUS month-end's roster (index changes are usually announced in
  advance, but we take no credit). Intra-month index changes not modeled
  (A2).
- **Price panel:** `data/sp500_prices.parquet` (1995+ daily closes).
- **Cash role:** `{"cash": "BIL"}`; SPY used only for the regime gate.
  Idle cash and short proceeds earn T-bill total return: BIL from its
  2007-05-30 inception, VFISX (Vanguard Short-Term Treasury, 1991+)
  spliced before that (A7). No transaction costs, no borrow fees, no
  short-sale constraints.

## 3. Data inputs and point-in-time timing

- Daily closes only (A1). **Execution at next CLOSE, not next open:**
  signals use close *t*; all trades execute at close *t+1*.
- Convention A: `B[t]` = post-execution dollar weights decided at close
  *t* (fixed 2026-10-13; the old beginning-of-day layout made the
  runner's `B.shift(1)` official returns systematically one day stale).
  The file's internal equity and the runner now agree to ~5e-14.
- Names with no valid price at execution are skipped; a held name whose
  price goes missing (delisting) is frozen at its last close (0% further
  return), not modeled as a corporate action (A6).

## 4. Signal computation (per day T)

**Month-end re-screen** (T = last trading day of the month):
- `cool` (post-cover neutral flags) reset.
- Long basket: PIT members with close > 200d MA (`above200`).
- Short basket: PIT members with close < 200d MA (`below200`),
  **opened ONLY at month-end re-screens**. In `breakdown_gated`, shorts
  open only while SPY itself is below its 200d MA at T.
- In `breakdown_shortonly_3pct` the long basket is empty (no long leg).

**Daily (non-month-end):**
- Longs: a long breaking below its 200d MA is flattened at the next
  close (`d_long = cur_long & ~below200[T]`). No mid-month long
  additions (A4).
- Shorts: for each held short *s* with entry price E and entry day d0:
  - (a) profit-target cover: `close_s(T) ≤ E·(1 − target)` (target None
    → never fires);
  - (b) repair cover: `close_s(T) > 20d MA_s(T)` (only if
    `ma_cross_cover`; `breakdown_20d_only` skips this);
  - (c) time stop: `(T − d0) ≥ max_hold` trading days.
  - Any cover → the name goes **neutral (cash) until the next
    month-end re-screen** — no immediate re-short (A3; extended to all
    covers, not just profit-target covers, to avoid repair-cover churn).
  - A short surviving a re-screen keeps its ORIGINAL entry price/day —
    profit target and time stop count from first entry, not the
    rebalance (A5).
- `breakdown_gated`: the day SPY closes back above its 200d MA, ALL
  shorts are covered at the next close and no new shorts open until the
  gate re-arms (A8).

**Execution (close T+1 of any desired-state change):**
- Portfolio value `Vpre = C + q_pre · P[T+1]` (cash + holdings at the
  execution close).
- Long/short modes: longs get `+0.5·Vpre/n_long` dollars each, shorts
  `−0.5·Vpre/n_short` each (dollar-neutral 50/50 gross, equal-weighted
  within baskets). Short-only mode: shorts get `−1.0·Vpre/n_short`
  each, residual in cash.
- **Re-equalization:** every execution event re-sizes the ENTIRE book —
  including mid-month covers (remaining names are re-equal-weighted at
  the cover execution).
- New shorts record entry price/day at execution; covers set the
  `cool` flag (mid-month only).

## 5. Portfolio construction

- Daily dollar-weight matrix `W` with one column per constituent +
  `CASH`: post-execution weights `q·P/Vt` and `C/Vt`, summing to 1.0
  (cash absorbs the residual; net weights can be < 1 if books are
  thin — the rest is cash).
- Price relatives `X` include a `CASH` column earning `cash_rel`
  (BIL/VFISX); frozen delisted names earn 1.0; NaN → 1.0.
- Sanity invariant: runner-convention equity (`B.shift(1)·(X−1)`)
  matches the simulated book equity to ~5e-14 (checked in code as
  `equity_drift`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| 200d-MA boundary | Strict `>` (long) / `<` (short); equality = neither |
| 20d-MA repair | Strict `>` triggers the cover |
| Profit target | `close ≤ E·(1 − target)` (inclusive) |
| Time stop | `(T − d0) ≥ max_hold` (inclusive) |
| Cover-cause attribution | target first, then cross, then time (mutually exclusive counting) |
| Execution-day price missing | Name skipped for that execution (`trade_ok` guard) |
| Delisted while held | Frozen at last close |

## 7. Gates/filters

- `breakdown_gated`: SPY < 200d MA regime gate on the short book (A8).
- Post-cover neutral-until-rescreen (A3). No volatility filter, no
  borrow-availability filter (A7 caveat).

## 8. Warmup, validity, and start of track record

- Valid start `t0` = first month-end with PIT members AND ≥ 200 trading
  days of price history (`t ≥ MA_LONG − 1`). Measured start:
  **1996-02-29**.
- **Panel contract (Oct 18, 2026) — CODE FOLLOW-UP PENDING:** functionally
  **self-loading** — `run(S)` ignores the runner's panel and
  `run_daily_direct(None)` loads `data/sp500_prices.parquet` plus
  `data/taa_prices.csv` (BIL/SPY/VFISX) internally. The runner's default
  trim is a no-op on this strategy (it trims a panel the strategy never
  reads). Recommended: declare `SELF_LOADING = True` explicitly; the
  attribute is currently absent. Runner/strategy change → branch + PR +
  Maulin's merge per §7.1. DO NOT modify code in this task.

## 9. Rebalance schedule and execution timing

- **Screens:** monthly (month-end). **Covers/exits:** any trading day.
- **Signal → execution:** signals at close *t*, trades at close *t+1*
  (A1); the weight matrix already embeds this (Convention A), so the
  runner's `B.shift(1)` aligns correctly.
- Longs exit the next close after a 200d-MA break; shorts cover the next
  close after a trigger; post-cover names sit neutral until the next
  month-end screen.

## 10. Worked example (`breakdown_3pct`)

Month-end T = 2008-09-30. PIT roster (Aug month-end's, per A2): stock A
closes $40 below its $52 200d MA → short basket; stock B closes $60
above its $55 200d MA → long basket. At close T+1: 50 names short, 120
long. Short book: −50% gross across 50 names (−1% each of Vpre); long
book: +50% across 120 names. A falls to $38.80 = E·(1−0.03) on day
T+12 → covered at close T+13; remaining 49 shorts and 120 longs are
re-equal-weighted at that execution; A sits neutral until the Oct
month-end screen. Cash (incl. short proceeds) accrues BIL daily.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, File =
`strategy_breakdown.py`; 1996-02-29 → 2026-10-09; dollar-neutral 50/50,
BIL/VFISX cash):

- `breakdown_2pct`: **2.61% CAGR / 0.28 Sharpe / −38.58% MaxDD**
- `breakdown_3pct`: **2.96% CAGR / 0.32 Sharpe / −25.13% MaxDD**
- `breakdown_5pct`: **0.11% CAGR / 0.01 Sharpe / −52.36% MaxDD**
- `breakdown_10pct`: **0.45% CAGR / 0.05 Sharpe / −45.55% MaxDD**
- `breakdown_notarget`: **−2.64% CAGR / −0.23 Sharpe / −71.59% MaxDD**
- `breakdown_20d_only`: **2.57% CAGR / 0.36 Sharpe / −34.19% MaxDD**
- `breakdown_gated`: **6.17% CAGR / 0.71 Sharpe / −23.33% MaxDD**
- `breakdown_shortonly_3pct`: **−7.65% CAGR / −0.38 Sharpe / −94.11% MaxDD**

BIL buy-and-hold same window: 2.65%/1.71/−2.23%. Measured verdicts:
(1) sweet spot at 2–3% targets, decay beyond; (2) profit target
decisively beats riding (notarget); (3) 20d time-exit ≈ wash vs MA-cross
(better Sharpe, worse MaxDD); (4) SPY<200d regime gate helps a lot (best
mode); (5) short-only FAILS vs T-bills (−7.65% vs +2.65%) — the long leg
carries the neutral book; (6) gated subperiods: 2008 −7.62%
(MaxDD −11.53%), COVID crash leg (2020-02-19→03-31) −9.80%.

## 12. Known deviations

None from a source paper (original research). Flagged assumptions A1–A8
(see §3/§4). Key honest caveats: no transaction costs, no borrow fees or
short-sale constraints — real-world single-name borrow can be expensive
exactly when breakdowns cluster (A7); the 1995+ panel has closes only,
so execution is modeled at next close rather than next open (A1).

## 13. Pseudocode

```
INPUT: sp500 daily closes panel (1995+); PIT membership; BIL/VFISX/SPY series
t0 = first month-end with PIT members and >= 200 days of prices
q = 0 (positions), C = 1.0 (cash), cur_long/cur_short = {}, entry_px/entry_day, cool = {}
pending = None
for t in t0 .. T-1:
    if pending is not None:                       # execute at close t
        Vpre = C*cash_rel[t] + q_pre . P[t]
        size book: longs +0.5*Vpre/nl, shorts -0.5*Vpre/ns (short-only: -1.0*Vpre/ns)
        record entry_px/entry_day for new shorts; cool mid-month covers; C = Vpre - q.P[t]
        cur_long, cur_short = d_long, d_short
    else: C *= cash_rel[t]
    V[t] = C + q.P[t]; W[t] = post-execution weights (Convention A); X[t] = relatives
    if t is month-end:
        cool reset; d_long = PIT & close>200dMA; d_short = PIT & close<200dMA
        (gated: d_short = {} unless SPY < its 200dMA)
    else:
        d_long = cur_long & ~(close < 200dMA)     # longs exit on 200d break
        d_short = cur_short minus covers:
            target: close <= E*(1-target) | cross: close > 20dMA (if enabled)
            | time: (t - entry_day) >= max_hold   (gated: kill all if SPY >= 200dMA)
        covered names -> cool (neutral until next screen)
    if (d_long, d_short) != (cur_long, cur_short): pending = (d_long, d_short)
```

---

**Spec metadata:** author batch_006, 2026-10-18. Reviewer: pending
(independent review per AGENT_PROCEDURES §4.4). Code ambiguities flagged:
none material — the re-equalization-on-every-execution behavior and the
`cool` extension to all covers (A3) are both explicit in `_simulate`.

## Quarantined modes (Oct 31, 2026)

breakdown_shortonly_3pct moved to `research/sandbox/sandbox_strategy_breakdown.py` — see `research/sandbox/QUARANTINE.md` for per-mode reasons and Oct 30 run numbers. The mode tables above describe the modes as built; they no longer run in the root library.
