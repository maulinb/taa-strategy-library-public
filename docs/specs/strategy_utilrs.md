# Implementation Spec — Utilities 4-Week Relative Strength (Dow-award paper via AllocateSmartly)

**File:** `strategy_utilrs.py` (class `UtilRSWeekly`)
**Source:** AllocateSmartly/Dow (2024), "Beware strategies that fall
down on good data":
https://allocatesmartly.com/beware-strategies-that-fall-down-on-good-data/
— AllocateSmartly replication of a Charles H. Dow award paper.
**Replication status:** verified replication. The paper reports 13.4%
annualized vs 9.9% market on French data (1926+) — not tradeable; the
XLU/SPY tradeable version implemented here is weaker, labeled honestly.
Ours (Convention A re-run 2026-10-12): **7.45% / 0.40 / −50.48%** vs
SPY **8.59% / 0.45 / −55.19%**.
**Spec scope:** the `UtilRSWeekly` class and its single registry mode.

## 1. Modes

| Mode | Rule |
|---|---|
| `util_rs_weekly` | Weekly: hold XLU if 4-week XLU return > 4-week SPY return, else hold SPY |

Single-mode strategy. (`MODE_PARAMS = {"util_rs_weekly": {}}`;
`MODE_REGISTRY` maps the mode name directly to the `UtilRSWeekly`
class rather than to a config dict — unusual but functional.)

## 2. Universe (exact tickers and roles)

- `UTIL` = **XLU**, `MKT` = **SPY** (`self.tickers = ["XLU", "SPY"]`).
- No cash leg — the portfolio is always 100% in one of the two
  equity legs.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for XLU/SPY (`prices_daily[self.tickers]`,
  `dropna(how="all")`).
- **Weekly (Friday) closes:** `px.resample("W-FRI").last()`, then
  **relabeled to the actual last trading day of each week**: the
  code takes `px.groupby(px.index.to_period("W")).tail(1)` and
  remaps each `W-FRI` label to the true last trading day. Rationale
  in the code: on a holiday-shortened week the `W-FRI` label would
  sit on Thursday's observation, delaying the signal by a day —
  "Signal dates must be trading days."
- **4-week returns:** `r4 = px_w.pct_change(4)` on the relabeled
  weekly closes (prior dead line computing `r4_util` twice was
  removed Oct 2026).
- **Signal:** `sig = (r4_util > r4_mkt).fillna(False)` — **strict**
  `>`; NaN (first 4 weeks) → False → SPY. First 4 weekly rows are
  then explicitly forced to SPY (`Bw.iloc[:4, MKT] = 1.0`).
- **Execution:** weekly weights are forward-filled to daily
  (`Bw.reindex(combined).ffill().reindex(px.index)`); under
  Convention A (`B.shift(1)`) the Friday-close decision is effective
  from the next trading day (Monday) — matches the documented A2
  ("Weekly rebalance at Friday close; signal applies next week").
- The trailing `B_d.mask(sums < 1e-12).ffill().fillna(0.0)`
  ("ensure no zeros") is dead code in practice: every weekly row
  sums to exactly 1.0 by construction, so no row is ever masked.

## 4. Signal computation (per week W, Friday close)

```
r4_XLU(W) = XLU Friday close(W) / XLU Friday close(W-4) - 1
r4_SPY(W) = SPY Friday close(W) / SPY Friday close(W-4) - 1
if r4_XLU(W) > r4_SPY(W): hold XLU for week W+1
else:                     hold SPY for week W+1     # incl. ties and NaN
```

100%/0% binary switch — no partial weights, no tie state.

## 5. Portfolio construction

- `B_d` columns [XLU, SPY]; exactly one 1.0 per row, always sums to
  1.0.
- `X_d` = daily price relatives for XLU/SPY.
- `run(S)` applies the base `strip_until_all_tickers_valid(S)` (first
  date with both XLU and SPY valid — XLU from 1998-12-16), then
  `run_daily_direct`. `main()` instead downloads via `yfinance` from
  1999-01-01 and calls `run_daily_direct` directly.

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| 4-week RS comparison | Strict `>`; tie → SPY |
| NaN signal (first 4 weeks) | SPY (explicitly forced) |
| Holiday-shortened weeks | Weekly label remapped to the actual last trading day |

## 7. Warmup, validity, and start of track record

- Warmup = 4 weeks of joint history (first 4 weekly rows forced to
  SPY); daily frame starts at the first all-tickers-valid date via
  `strip_until_all_tickers_valid`.
- **Panel contract:** no `prepare_panel` override — the runner's
  default panel contract applies.
- **Doc inconsistency (flagged):** the SOURCE block quotes
  "7.45% / 0.40 / −50.48% vs SPY 8.59%/0.45/−55.19% (re-run
  2026-10-12 after Convention A timing fix)" while the WHEN IT WORKS
  section quotes "7.50% / 0.41 / −50.48% vs SPY 8.63%/0.45/−55.19%".
  The two sets differ slightly (7.45 vs 7.50, 8.59 vs 8.63) —
  presumably different run dates/vintages; treat the SOURCE block's
  Convention-A re-run figures as authoritative.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** weekly — the XLU/SPY decision is re-made
  at every Friday close and held all week (daily forward-fill).
- **Signal → execution:** Friday-close signal → effective next
  trading day (Monday) via Convention A. Correct as coded.

## 9. Worked example

Friday 2026-10-16 closes: XLU 4-week return = +3.2%, SPY 4-week
return = +1.1%. 3.2% > 1.1% → `sig` true → `Bw[2026-10-16, XLU] =
1.0`. Forward-filled to daily: Mon 10-19 … Fri 10-23 carry the XLU
row; via the shift the portfolio earns XLU's returns starting
Monday 10-19. Next Friday the comparison is re-made.

## 10. Reference results (for validation, not for fitting)

- **Ours (Convention A, re-run 2026-10-12): 7.45% CAGR / 0.40 Sharpe
  / −50.48% MaxDD vs SPY 8.59% / 0.45 / −55.19%.**
- **Superseded (do not quote as current):** the figures
  `main()` reported before the Convention A timing fix —
  **13.48% / 0.73 / −45.20%** — used t+0 same-day execution and were
  lookahead-inflated. The docstring explicitly flags them as
  inflated; they are withdrawn.
- Paper's French-data figure (for context, not validation):
  13.4% annualized vs 9.9% market (1926+) — labeled not tradeable.
- Worst episode [observed]: 2022 — all sectors fell together
  (−20% to −35%); sector rotation among losers provided no
  protection (correlation breakdown; defensives fell less but still
  fell).

## 11. Known deviations from the source

Per the docstring: French 13.4% not tradeable; XLU/SPY weaker —
"Documented deviations from source" and labeled honestly.
Assumptions: A1 (XLU vs SPY 4-week total-return comparison); A2
(Friday-close rebalance, next-week application); A3 (French-data
13.4% not tradeable).

## 12. Pseudocode

```
INPUT: daily closes for XLU, SPY (stripped to all-valid)
px_w = Friday closes relabeled to actual last trading day of each week
r4_XLU = px_w[XLU].pct_change(4);  r4_SPY = px_w[SPY].pct_change(4)
sig = (r4_XLU > r4_SPY).fillna(False);  first 4 weeks -> False
Bw[week, XLU] = 1 where sig else 0;  Bw[week, SPY] = 1 where not sig
B_d = Bw forward-filled to daily
# Convention A: Friday decision effective next trading day
daily return: r(d) = B_d.shift(1)(d) . (X(d) - 1)
```
