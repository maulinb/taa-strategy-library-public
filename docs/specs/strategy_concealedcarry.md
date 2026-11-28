# Implementation Spec — Concealed Carry (Global Bond Slope Carry, ETF Proxy)

**File:** `strategy_concealedcarry.py` (class `ConcealedCarry`)
**Source:** Andrews et al., Journal of Financial Economics (2024),
"Concealed carry" (global bond slope carry). Concept-level spec: go long
the bonds of countries with steep yield curves (high term spread = high
carry) and short/flat those with flat curves.
**Replication status:** LABELED RECONSTRUCTION. Exact portfolio rules
(country set, slope definition, weighting, rebalance cadence) could not
be verified from an open source (web search 2026-10-13 surfaced only
secondary coverage); parameters below are our spec, flagged as
assumptions. Not validated vs published figures (none available to us).
**Spec scope:** the single mode `concealedcarry`.

## 1. Modes

| Mode | Style | Rule |
|---|---|---|
| `concealedcarry` | Slope-carry long/short | Monthly rank of 5 sovereign-bond ETF proxies by slope-carry proxy; long top-2 (+0.25 each), short bottom-2 (−0.25 each); remainder BIL. Fallback: < 4 valid names → long-only top-2 |

Shared parameters:

| Parameter | Value |
|---|---|
| `FAR` | 252 trading days (~12m) for the slope-carry proxy |
| `MIN_HIST` | 63 trading days (minimum history for the funding leg, 2008 only) |
| `N_LONG` / `N_SHORT` | 2 / 2 |
| `LEG_W` | 0.25 per leg (gross 1.0) |
| Transaction cost (strategy's own engine) | 2 bps half-turnover |
| gamma (passed to the shared engine) | `stock_pit.GAMMA` |

## 2. Universe (exact tickers and roles)

| Role | Ticker | Notes |
|---|---|---|
| Basket (slope-ranked) | `AGG` (US), `BWX` (intl developed treasuries, unhedged), `BNDX` (intl, hedged), `IGOV` (intl treasuries), `EMB` (EM USD sovereign) | Phase in as listed: BWX/EMB 2007, IGOV 2009, BNDX 2013; early rows sort fewer names |
| Cash / funding leg | `BIL` | Remainder of the book; also the funding leg of the carry proxy |

**Assumption A2 (flagged):** five bond ETFs stand in for "countries".

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from `data/taa_prices.csv`, read by the
  strategy itself (`self.run()` ignores the runner's panel argument).
  Sorted and forward-filled (`ffill()`; leading NaNs remain NaN).
- **Signal calendar:** `trading_calendar.month_end(px, "last")`
  month-end dates; for each month-end T the signal uses `d = max(index
  ≤ T)` and history `px.loc[:d]`.
- **Point-in-time:** the carry proxy at T uses only closes ≤ d.

## 4. Signal computation (per signal date T)

**Slope-carry proxy** per ETF i (`_carry`, all PIT):
- `s` = i's valid closes, `c` = BIL's valid closes; `n = min(len(s),
  len(c))`; skip i if `n < MIN_HIST` (63).
- `n = min(n, FAR)` (252).
- `carry_i(T) = (s_last/s_{−n} − 1) − (c_last/c_{−n} − 1)` — the trailing
  realized term premium over T-bills, standing in for the ex-ante term
  spread (**Assumption A1**, flagged: it bundles true slope carry with
  duration-driven price changes from yield moves).

**Ranking and weights** (requires `len(hist) ≥ MIN_HIST + 5 = 68` rows,
else skip — zero row):
- Rank `carry` descending.
- If ≥ 4 valid names: longs = top-2 at +0.25 each; shorts = bottom-2 at
  −0.25 each; `BIL = 1.0 − 0.25×(len(longs) − len(shorts))` = 1.0
  (dollar-neutral by construction since both lists have 2 names).
- Else (fallback, < 4 names): long-only top-2 at `1/len(longs)` each;
  if no names at all: 100% BIL.

**Execution (strategy's own design):** `stock_pit.execute_next_open`
with opens := closes — next-close (T+1 close) execution, 2 bps
half-turnover. **Library reporting path:** the runner ignores
`res.equity_net` and recomputes from the returned `B_d`/`X_d` with
Convention-A `B.shift(1)` (see §11).

## 5. Portfolio construction (per signal date T)

- Monthly target frame `B_m` (month-end × basket+BIL), zero-initialized.
- Long/short book: ±0.25 legs, gross 1.0, net 0, remainder BIL (= 1.0
  weight on BIL — the book is fully collateralized).
- Fallback book: long-only, fully invested.
- Daily: `B_d = B_m.reindex(px.index, method="ffill").fillna(0.0)`.
- **Assumption A3 (flagged):** no short rebate on the short legs
  (shared engine behavior).

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Carry ranking ties | `sort_values(ascending=False)` — pandas default; exact ties measure-zero |
| < 4 valid names | Documented fallback: long-only top-2 (not a partial long/short book) |
| Funding-leg history (2008) | Uses whatever history exists ≥ 63 days (**A4**, flagged — affects 2008 only) |
| Insufficient history (< 68 rows) | Zero row; ffill carries the previous month's weights |
| Short rebate | None |

## 7. Gates/filters

None. No regime, volatility, or drawdown filter — the sort is always on
when data permits.

## 8. Warmup, validity, and start of track record

- Warmup per signal: up to 252 trading days of each ETF + 63 for the
  funding leg. The basket phases in (BWX/EMB 2007, IGOV 2009, BNDX
  2013); the backtest starts 2007-09-04.
- **Panel contract: DEFAULT — with an exemption note.** The strategy is
  self-loading (`run()` reads `data/taa_prices.csv` directly and
  ignores the runner's panel), so the runner's pre-trim is harmless.
  `SELF_LOADING` is not set as a class attribute; behaviorally the
  strategy is panel-independent.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end signal.
- **Strategy's own execution:** next-close (T+1 close) via
  `execute_next_open(px, px, B_m, gamma)` with 2 bps half-turnover.
- **Between signals:** `B_d` ffilled — weights held constant between
  month-ends.
- **Library path:** the runner applies Convention A (`B.shift(1)` on
  the returned daily frames), earning the signal-day→T+1 return the
  strategy's own engine skips and ignoring the 2 bps costs (§11).

## 10. Worked example (illustrative)

At month-end T, trailing-252d term premia over BIL:

| ETF | carry |
|---|---|
| EMB | +6.2% |
| BWX | +3.1% |
| AGG | +1.2% |
| IGOV | −0.8% |
| BNDX | −2.4% |

Longs: EMB, BWX at +0.25. Shorts: BNDX, IGOV at −0.25. BIL = 1.0.
(Gross 1.0, net 0 on the ranked legs; the book is fully backed by BIL.)

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**
(runner path: Convention-A recomputation from the strategy's B_d/X_d):

- `concealedcarry`: **1.34% CAGR / 0.37 Sharpe / −14.09% MaxDD**
  (2007-09-03 → 2026-10-17).

The file docstring's Oct-13 validation (1.29% / 0.29 / −14.09%,
2007-09-04 → 2026-10-13, next-close + 2 bps) is the strategy's own
engine on a prior data vintage — same MaxDD, small CAGR/Sharpe drift
from the execution-path and vintage differences documented in §5/§9.
No published figures were available to validate against; the numbers
stand alone as a labeled reconstruction. Turnover ~2.1×/yr.

## 12. Known deviations and assumptions

1. **A1:** realized 12m term premium proxies ex-ante slope — bundles
   true carry with duration-driven price changes; noisier than a
   yield-based sort and tilts toward recently-rallied bonds.
2. **A2:** five bond ETFs stand in for "countries".
3. **A3:** no short rebate on the short legs.
4. **A4:** 252d funding-leg history; before BIL has a full year the
   carry uses whatever history exists (min 63d) — affects 2008 only.
5. Paper uses government-bond yield curves (10y minus short rate per
   country); we have no per-country yield series in the repo.
6. Execution: next-close + 2 bps (strategy design); the library's
   published numbers use the runner's Convention-A recomputation (§9).

## 13. Pseudocode

```
INPUT: daily closes from data/taa_prices.csv for AGG, BWX, EMB, IGOV, BNDX, BIL
       (self-loaded; ffill)
M = month-end dates ("last")
B_m = zeros(index=M, columns=basket+BIL)
for each T in M:
    d = last trading day ≤ T; hist = closes ≤ d
    if len(hist) < 68: continue
    for i in basket:
        n = min(len(s_i), len(s_BIL)); if n < 63: skip i
        n = min(n, 252)
        carry[i] = (P_i(d)/P_i(d-n) - 1) - (P_BIL(d)/P_BIL(d-n) - 1)
    ranked = carry desc
    if len(ranked) >= 4:
        B_m[T, top2] = +0.25; B_m[T, bottom2] = -0.25; B_m[T, BIL] = 1.0
    else:
        longs = top2 of ranked; B_m[T, longs] = 1/len(longs) (or BIL=1 if none)
# Strategy's own engine: eq, turnover = execute_next_open(px, px, B_m, gamma)
# Runner path: B_d = B_m ffilled to daily; rets = (B_d.shift(1)*(X_d-1)).sum(1)
```
