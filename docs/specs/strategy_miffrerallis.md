# Implementation Spec — Miffre-Rallis Commodity Cross-Sectional Momentum

**File:** `strategy_miffrerallis.py` (class `MiffreRallis`)
**Source:** Miffre & Rallis (2007), "Momentum Strategies in Commodity Futures
Markets," *Journal of Banking and Finance* 31(9) (SSRN 702281); doublesort
context Fuertes, Miffre & Rallis (2010).
**Replication status:** verified rule description (cross-sectional ranking by
trailing return, winner leg held); **long-only ETF adaptation labeled
throughout** — NOT a replication of the paper's long-short quintile futures
portfolios.
**Spec scope:** the two registry modes on `MiffreRallis`. The file is noted as
uncommitted work in its own docstring; the paper map row was to be added on
commit (verify before assuming it exists).

## 1. Modes

| Mode | Ranking lookback | Top-N | Label |
|---|---|---|---|
| `mr_12m` | 12 months | 2 | the paper's headline spec |
| `mr_6m` | 6 months | 2 | faster rotation; the paper finds 6m ranking profitable across holding periods |

Both: rank the 6-commodity pool by trailing R-month total return at month-end,
hold the top 2 equal-weight (1/2 each) for the next month.

## 2. Universe (exact tickers and roles)

Both registry entries carry an identical `tickers` dict:

```python
"tickers": {"pool": ["DBC", "GLD", "USO", "DBA", "DBB", "GSG"]}
```

- DBC (broad basket), GLD (gold), USO (crude oil), DBA (agriculture),
  DBB (base metals), GSG (broad index) — all with history from 2006–2007.
- The class reads `self.pool = list(config["tickers"]["pool"])`; logic never
  uses ticker literals. `investable` = the pool.
- No cash leg exists in any mode.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the 6 ETFs (runner panel;
  `DATA_SOURCES["yahoo"] = [DBA, DBB, DBC, GLD, GSG, USO]`).
- **Ranking input:** month-end closes taken as the last trading day of each
  calendar month (`groupby(period("M")).tail(1)` — real trading days, not
  calendar `resample("ME")`). Trailing return =
  `closes_m.pct_change(lookback_months)` — i.e., month-end-to-month-end simple
  return over R months, no skip.
- **Signal→execution:** signals computed at month-end M apply to month M+1 (no
  lookahead). Convention A: B is decision-aligned; the runner's `B.shift(1)`
  moves each decision to the next trading day. (Oct 13, 2026 note: an internal
  `.shift(1)` was removed — it had been double-lagging every monthly rebalance
  by a day under the runner.)
- **Warmup:** no weights before R months of history exist for **all 6** ETFs —
  any NaN in the trailing return masks the whole month to NaN (no signal).
  `min_history_months = 13`.

## 4. Signal computation (per month-end T)

```
ret_i(T) = C_i(T) / C_i(T − R months) − 1,  for each of the 6 ETFs
rank the 6 by ret_i(T), descending          # pandas rank(axis=1, ascending=False)
winners  = the top 2                         # ranks.le(top_n)
```

**Tie-breaking:** ties get pandas `rank` default `method="average"` — tied
returns receive the average rank; `ranks.le(2)` then admits **all** tied
members (so more than 2 can be held on exact ties) and weights are
`1/len(held)` equal among however many qualify. Code does NOT impose a
hard top-2 cutoff or deterministic tie order — a deliberate difference from
PAA-style deterministic tie-breaking. (Ties are measure-zero in practice on
real data.)

## 5. Position sizing and rebalancing

- Monthly reformation: at each valid month-end, the full portfolio goes to the
  current top-2 (equal weight), replacing last month's picks entirely. No
  overlapping holding periods (the paper's overlapping H-month design is
  intentionally replaced with simpler monthly reformation — higher turnover, by
  choice).
- Rows with a signal sum to 1.0 exactly (verified to 1e-10; violation is a
  hard error).
- Warmup months emit zero weights (no position, no flat placeholder).
- `compute_valid_start_date` = first month-end with a full-pool signal;
  `run_daily_direct` starts the daily track record there.
- Daily: monthly weights forward-filled (no intra-month trading).

## 6. Costs

No explicit transaction-cost model, despite monthly 100%-turnover reformation
(top-2 picks change frequently) — turnover drag is NOT deducted.

## 7. Panel contract

Does NOT override `Algo.prepare_panel` → **default contract applies**: the
runner trims to the common valid period (`dropna(how="any")`) before the
strategy runs. Additionally `run()` → `run_daily_direct(S)` applies
`strip_until_all_tickers_valid` inside the daily path. Warmup (R months) is
panel-relative to the trimmed panel.

## 8. Reference results (for validation, not for fitting)

From the module docstring's DRAWDOWN ANATOMY (observed; `__main__` with
`B.shift(1)`, `taa_prices.csv`):

| Mode | CAGR | Sharpe | MaxDD | Window |
|---|---|---|---|---|
| `mr_12m` | 3.18% | 0.18 | −61.75% | 2008-02-04 → 2026-10-11 |
| `mr_6m` | 5.10% | 0.28 | −64.00% | 2007-08-02 → 2026-10-11 |

- **STALE warning:** these numbers are dated 2026-10-11, but the docstring's
  SOURCE note records an execution-timing fix on **2026-10-13** (removed the
  internal `.shift(1)` that double-lagged every rebalance under the runner).
  The 10-11 figures may predate that fix — **re-run before quoting**.
- The paper's 9.38%/yr is long-short over futures — not directly comparable;
  our long-only numbers stand alone. No cash leg: synchronized commodity
  selloffs (2008H2, 2014–15, 2020Q1) hit the "top 2" nearly as hard as the
  complex ("falling slowest" is still falling).

## 9. Pseudocode

```
INPUT: daily adjusted closes for DBC, GLD, USO, DBA, DBB, GSG
M = last trading day of each calendar month
for each T in M:
    ret_i = C_i(T)/C_i(T − R months) − 1   # R = 12 (mr_12m) or 6 (mr_6m)
    if any ret_i is NaN:  emit zero weights; continue
    winners = top 2 by ret_i (pandas rank avg ties; all ties at cutoff admitted)
    w_i = 1/len(winners) for winners, 0 otherwise
# B is decision-aligned; runner B.shift(1) applies T+1 execution
# daily: forward-fill; track record starts at first valid month-end
```

## 10. Known deviations / maintenance notes

1. **Long-only, 6 ETFs, top-2, monthly reformation** vs the paper's long-short
   quintiles over 31 futures with overlapping holds — all labeled (A1/A2/A3 in
   the docstring).
2. **Term-structure leg omitted** (Fuertes–Miffre–Rallis 2010 doublesort) —
   requires futures-curve data; not implemented.
3. **Tie handling is pandas-default average-rank**, not deterministic — unlike
   PAA's universe-order tie-break. Documented here for the first time; flag if
   determinism is required.
4. **No cash leg** — the strategy rides synchronized commodity drawdowns
   (−60%+ MaxDDs). Consider pairing with an absolute gate (e.g. erb_ts12's
   cash filter) — noted as an open idea, not implemented.
