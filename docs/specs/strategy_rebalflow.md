# Implementation Spec — Month-End Institutional Rebalancing Flow

**File:** `strategy_rebalflow.py` (class `RebalFlow`)
**Source:** Concretum Group (Substack), "Can We Exploit Predictable
Institutional Flows?" (2026-09-18), building on "How to Generate Alpha
From Rebalancing Flows" and on Harvey, Mazzoleni & Melone (2025), SSRN
5122748. Saved: `docs/literature/web/rebalflow-concretum/paper-page.pdf`
(PDF snapshot, 2026-10-17).
**Replication status:** LABELED RECONSTRUCTION (NOT "verified replication").
The exact positioning rule (drift-measurement window, hold length, sizing)
is not published in the article; only the economics are (60/40 rebalancing
flows cluster around month-end). The headline claim does NOT replicate with
the disclosed construction — documented negative (see §8).
**Spec scope:** the single registry mode.

## 1. Modes

| Mode | Legs | Decision | Hold | Sizing |
|---|---|---|---|---|
| `rebalflow_base` | SPY / TLT (60/40 proxy) | Close of the 6th-to-last trading day of the month | Last 5 trading days of the month | Dollar-neutral ±0.5/∓0.5, binary (not drift-scaled) |

`REBALFLOW_MODE_REGISTRY` has one mode. Module constants:
`HOLD_DAYS = 5`, `DECISION_LAG = 6`.

## 2. Universe (exact tickers and roles)

Per-algorithm ticker roles (declared once in the registry):

| Role | Ticker |
|---|---|
| equity | SPY |
| bond | TLT |

`required_tickers()` returns `[equity, bond]`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes. `run(S=None)`: if the runner passes a panel it
  is used (`S[self.equity]`, `S[self.bond]`); otherwise
  `data/taa_prices.csv` is self-loaded via `ensure_cache` (columns Date,
  SPY, TLT). Trading-days-only: rows where both legs have real quotes.
- **Month-to-date drift** is measured PIT: through the decision close `d`
  only, from the prior month-end:
  `drift = (SPY_d / SPY_prevME − 1) − (TLT_d / TLT_prevME − 1)`.
- The first month in the panel has no prior month-end and is skipped.

## 4. Signal computation (per calendar month m)

1. Let `mdays` = trading days of month m. Skip if `len(mdays) < 6`.
2. Decision date `d` = the close of the **6th-to-last** trading day
   (`mdays[-6]`).
3. Compute MTD drift as in §3.
4. **Flow-aligned position** (take the rebalancers' side BEFORE they trade
   at month-end):
   - `drift > 0` (stocks beat bonds MTD → funds must SELL stocks / BUY
     bonds) → **−0.5 SPY / +0.5 TLT**.
   - `drift < 0` → **+0.5 SPY / −0.5 TLT**.
   - `drift == 0` → no trade that month.
5. Record the position on `mdays[-6 .. -2]` (Convention A: `B` holds
   DECISION-date weights; the runner's `B.shift(1)` realizes the window
   `mdays[-5 .. -1]` — the last 5 trading days of the month, exit at
   month-end).
6. The weight frame is trimmed to the first decision date; all other days
   are 0 (no position).
7. Diagnostics: `n_bets`, `hit_rate` (a hit = the 5-day window moved with
   the flow: `pos_eq·2·r5_eq + pos_bd·2·r5_bd > 0`), `exposure` (fraction
   of days with any position).

Dollar-neutral at all times (weights −0.5/+0.5); no leverage; costs are
reported separately (gross weights) — not baked in.

## 5. Rebalance and execution

- **Rebalance frequency:** monthly — one decision per month, held over the
  last 5 trading days, exit at month-end. Positions are binary
  (±0.5/∓0.5); **no minimum-drift gate** (documented: a gate would cut
  churn but adds a parameter).
- **Execution:** daily signals, next-day execution via the runner's
  `B.shift(1)` (Convention A).
- `min_history_days = 40`.

## 6. Warmup and start of track record

- One prior month-end is needed for the first drift measurement; months
  with < 6 trading days are skipped.
- Reference track record starts **2002-08-23**.
- **Panel contract:** the strategy does NOT override `Algo.prepare_panel`.
  When the runner passes a panel it is used as-is (daily trading-day
  filter applied internally); when `S=None` the strategy self-loads
  `taa_prices.csv`. The default runner trim is harmless (the strategy only
  needs the two legs' closes).

## 7. Reference results (for validation, not for fitting)

From the file docstring — OURS, gross (2002-08-23 → 2026-10-14, daily):

- `rebalflow_base`: **0.82% CAGR / 0.13 Sharpe / −15.02% MaxDD**,
  **291 month-end bets, 59% hit rate, 24% exposure**.

The flow DIRECTION validates (59% hit rate over 291 bets, p ~ 0.001 vs a
coin flip), but the article's headline claim — **1.33 net Sharpe /
10.6% CAGR (Nov 2002 – Aug 2026)** — does NOT replicate with the disclosed
construction. Sensitivity scan (Oct 14 2026): 3-day hold, |drift|>2% gate,
drift-scaled sizing, holding into M+2, 7/10-day windows — best Sharpe 0.24
(drift-scaled), none above 0.25. The gap is almost certainly the article's
undisclosed "smart refinement" (possibly leverage, a wider ETF set, or a
different construction). Kept as a labeled reconstruction with a
DOCUMENTED NEGATIVE validation; do not present as matching the article.

## 8. Known deviations from the source

1. The 5-day hold window, the 6th-to-last-day decision date, binary (not
   drift-scaled) sizing, and the SPY/TLT 60/40 proxy are OUR documented
   defaults; the article's refinement details are unpublished.
2. Costs are reported separately (gross weights), not baked in — the
   article's 1.33 Sharpe is NET of fees.

## 9. Ambiguity flags

1. **Runner vs file equity:** the file's `main()` applies `B.shift(1)`
   itself and reports gross equity; costs are not in the weights — any
   quoted figure must state "gross".
2. **Zero-drift months** take no position (documented).
3. The hit-rate definition multiplies by 2 (per-unit of the 0.5 sizing);
   the sign — not the magnitude — decides a hit.

## 10. Pseudocode

```
INPUT: daily closes P for SPY, TLT (trading days only)
for each calendar month m:
    mdays = trading days in m;  skip if len < 6
    d = mdays[-6]                                  # decision close
    prevME = last trading day before mdays[0];  skip if none
    drift = (SPY[d]/SPY[prevME]-1) - (TLT[d]/TLT[prevME]-1)
    if drift > 0:      pos = {-0.5 SPY, +0.5 TLT}
    elif drift < 0:    pos = {+0.5 SPY, -0.5 TLT}
    else:              continue                     # no trade
    for hd in mdays[-6 .. -2]:  W[hd] = pos        # Convention A
W = W trimmed to first decision date
X_d = daily gross returns of SPY, TLT
r(d) = Σ B(d-1) * (X(d) - 1)   # runner shift -> realized window mdays[-5..-1]
```
