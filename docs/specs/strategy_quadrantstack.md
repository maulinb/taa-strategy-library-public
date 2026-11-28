# Implementation Spec — TQQQ Quadrant Stack (u/Separate-Ad-9633 via BestFolio, 2026)

**File:** `strategy_quadrantstack.py` (class `TQQQQuadrantStack`)
**Source:** u/Separate-Ad-9633 (r/LETFs), "TQQQ Quadrant Stack", via
BestFolio (published Aug 25, 2026): https://bestfolio.app/strategies/tqqq-quadrant-stack ;
BestFolio batch post: https://bestfolio.app/blog/five-new-strategies-september-2026 .
Card stats (with stand-ins/simulations back to 1996): 18.57% CAGR,
−37.72% max drawdown, 1996-11-29 → 2026-10-07.
**Replication status:** labeled reconstruction (assumed card rules; see
§12).
**Spec scope:** the single mode in `QUADSTACK_MODE_REGISTRY`.

## 1. Modes

| Mode | Base book | `sma_days` |
|---|---|---|
| `quadrantstack_standard` | 30% TQQQ / 20% ZROZ / 20% AVDV / 20% RSST / 10% GDE | 200 |

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (from the registry):

| Role | Ticker | Function |
|---|---|---|
| `tqqq` | TQQQ | 3x Nasdaq-100 equity sleeve (30%) |
| `zroz` | ZROZ | 25Y+ Treasury duration sleeve (20%) |
| `avdv` | AVDV | diversifier (20%) — never trades on the gates |
| `rsst` | RSST | diversifier (20%) — never trades on the gates |
| `gde` | GDE | diversifier (10%) — never trades on the gates |
| `spy_gate` | SPY | 200-day trend gate canary (signal only) |
| `tlt_gate` | TLT | 200-day trend gate canary (signal only) |
| `gold` | GLD | gate destination |
| `managed_futures` | DBMF | gate destination |

`self.investable` = base holdings ∪ {SPY, TLT, GLD, DBMF}. The diversifier
side (AVDV/RSST/GDE) never trades on the gates.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes (Yahoo): AVDV, DBMF, GDE, GLD, RSST,
  SPY, TLT, TQQQ, ZROZ.
- **Gate SMAs:** 200-day simple moving averages of **daily** SPY and TLT
  closes, sampled at month-end. Crucially, the SMAs are computed on the
  **pre-strip panel** (`gate_prices` = the unstripped runner panel S, passed
  through `run()`), so the gates use SPY/TLT's full history even though
  holdings (RSST, Sep 2023) start later — the gates are live from the first
  month.
- **Signal calendar:** month-end = last trading day of each calendar month
  (`groupby(to_period("M")).tail(1)`). No lookahead: gates compare the
  month-end close to the 200d SMA ending that day.

## 4. Signal computation (per month-end T)

`below = (month-end close < 200d SMA)` for SPY and TLT (strict `<`;
equal is not below). NaN comparisons (warmup) evaluate False → base book
held during warmup.

## 5. Portfolio construction (per month-end T)

Start from the base book `w` (30/20/20/20/10):

1. **Gate 1 — SPY below its 200d SMA:** the 30% TQQQ sleeve is removed and
   redistributed as **+10% ZROZ / +10% GLD / +10% DBMF**
   (`tqqq_w / 3` each, where `tqqq_w` is the current TQQQ weight).
2. **Gate 2 — TLT below its 200d SMA:** **all current ZROZ** is removed and
   split **half to GLD, half to DBMF**.
3. **Ordering (assumed — the card says "all current ZROZ," which supports
   it):** Gate 1 is applied first; Gate 2 then splits the *resulting* ZROZ
   (the 20% base plus the 10% routed from TQQQ). If both fire: TQQQ → 0,
   ZROZ → 0, GLD += 10% + 15% = 25%, DBMF += 10% + 15% = 25%, AVDV 20%,
   RSST 20%, GDE 10%.
4. If neither fires: the base book is held unchanged.
5. Monthly rows must sum to exactly 1.0 (tolerance 1e-10), else
   `RuntimeError`; the same invariant is enforced on daily rows.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Gate equality (close == 200d SMA) | Strict `<` — equal is NOT below (gate off) |
| Both gates fire | SPY gate first, then TLT gate splits resulting ZROZ (assumed, §5.3) |
| Gate SMA warmup (NaN) | `NaN < x` is False → base book (no defensive action on missing data) |
| AVDV/RSST/GDE | Never gated, always at base weight |

## 7. Execution-lag convention — FLAG

`run_daily_direct` builds `B_d` as
`monthly_weights.reindex(combined).ffill().shift(1)` — **the one-day
execution lag is baked into B inside the strategy** (B_d[t] = allocation
decided at the latest month-end strictly before t). **However**,
`main()` consumes the result as
`rets = (res.B.shift(1) * (res.X − 1)).sum(...)` — applying a SECOND shift.
Either `main()` double-lags (2-day execution) or B's convention is
misunderstood somewhere. Compare `strategy_qtaasectors.py` (same
pre-shifted B_d, but its `main()` does NOT shift). **Do not quote
execution timing from this file's `main()` output without resolving this;
the spec documents B_d as returned (one day pre-lagged).** If the runner
applies its own `B.shift(1)` on top, signals would be double-lagged.

## 8. Warmup, validity, and start of track record

- `min_history_months = 11` (Algo init).
- `compute_valid_start_date` = first valid observation across the holdings
  {TQQQ, ZROZ, AVDV, RSST, GDE, GLD, DBMF} — the gate canaries' own history
  does NOT constrain the start (their SMAs come from the pre-strip panel).
  **Real-ETF window starts Sep 2023 (RSST inception)**; the card's
  pre-2023 history uses documented stand-ins (RSST→SPY+KMLM, GDE→SPY+GLD,
  AVDV→DISVX, DBMF→KMLM, TQQQ→simulated 3x QQQ, ZROZ→1.4x TLT) — a natural
  follow-up if a longer window is wanted. This implementation uses real
  ETF data only (no synthetics).
- **Panel contract:** no `prepare_panel` override. `run()` calls
  `self.strip_until_all_tickers_valid(S)` itself → the strategy consumes
  the runner's **default trim-to-common-valid-period panel** for holdings,
  while gate SMAs use the pre-strip panel (passed explicitly as
  `gate_prices=S`).

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at month-end closes. Fully rebalanced
  every month (base book re-asserted; gates re-evaluated).
- **Signal → execution:** month-end signal → effective next trading day
  (one-day lag pre-applied in B_d, §7). Positions held constant
  (forward-filled) until the next month-end.

## 10. Worked example

Month-end T: SPY close 5,900 < 200d SMA 6,100 (Gate 1 fires); TLT close
88 > 200d SMA 85 (Gate 2 off).
Weights: TQQQ 0% (30% removed), ZROZ 20% + 10% = 30%, GLD 0% + 10% = 10%,
DBMF 0% + 10% = 10%, AVDV 20%, RSST 20%, GDE 10%. Sum = 100%.
If TLT had also been below its SMA: ZROZ 0%, GLD 10% + 15% = 25%,
DBMF 10% + 15% = 25% (the 30% ZROZ split half/half).
Effective the next trading day.

## 11. Reference results (for validation, not for fitting)

From the docstring (window **2023-09-06 → 2026-10-08**, real-ETF data):
**23.27% CAGR / 0.9865 Sharpe / −22.74% MaxDD** (`quadrantstack_standard`).
Card (with stand-ins, 1996-2026): 18.57% CAGR / −37.72% max drawdown — not
a validation target for the real-data window (different universe and
era).

## 12. Known deviations / assumptions (labeled)

1. **Both-gates-firing order assumed** (SPY gate first, then TLT gate
   splits resulting ZROZ) — the card's "all current ZROZ" supports this.
2. **Real-data window starts Sep 2023 (RSST)**; no synthetic stand-ins.
3. Next-trading-day execution (card silent on timing).
4. Replication status "assumed" — card rules taken at face value.

## 13. Pseudocode

```
INPUT: daily adjusted closes for 9 tickers (holdings stripped to common valid
       period; gate SMAs on the pre-strip panel)
sma200_spy, sma200_tlt = 200-day rolling means of daily SPY/TLT closes (pre-strip panel)
for each month-end T:
    w = {TQQQ:0.30, ZROZ:0.20, AVDV:0.20, RSST:0.20, GDE:0.10}
    if SPY(T) < sma200_spy(T):                       # strict
        tq = w.pop(TQQQ); w[ZROZ]+=tq/3; w[GLD]+=tq/3; w[DBMF]+=tq/3
    if TLT(T) < sma200_tlt(T):                        # strict; applied AFTER the SPY gate
        zr = w.pop(ZROZ); w[GLD]+=zr/2; w[DBMF]+=zr/2
    assert sum(w) == 1.0
    B[T] = w
DAILY: B_d = monthly B forward-filled and shifted by 1 day (pre-lagged, §7)
```

**Ambiguity flags:**
- **Execution double-shift question** (§7): the file pre-shifts B_d by one
  day AND `main()` shifts again. Sibling `strategy_qtaasectors.py`
  pre-shifts but does not re-shift in `main()`. Resolve the intended
  convention (and the runner's behavior) before quoting timing-sensitive
  numbers.
- `main()` downloads from 2022-01-01 via yfinance (standalone path).
