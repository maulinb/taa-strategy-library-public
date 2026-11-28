# Implementation Spec — Mama Bear Portfolio (Brian Livingston 2018, BestFolio card)

**File:** `strategy_mamabear.py` (class `MamaBearPortfolio`)
**Source:** Brian Livingston (2018), "Mama Bear Portfolio"; BestFolio
strategy card https://bestfolio.app/strategies/mama-bear (rules verified
Oct 9, 2026 — fully specified); batch post
https://bestfolio.app/blog/taa-scoreboard-2026-09.
**Replication status:** verified replication (per file docstring).
**Spec scope:** the `MamaBearPortfolio` class and its single registry mode.
Note: the mode registry is named **`MAMABEAR_MODE_REGISTRY`** — there is
no module-level `MODE_REGISTRY` alias in this file (the runner matches any
module-level `*REGISTRY` dict to the class via `registry_for_class`).

## 1. Modes

| Mode | Rule |
|---|---|
| `mamabear_standard` | Rank 9 slots by 5-month total return at each month-end; hold the top 3 at 1/3 each for the next month. Monthly rebalance. No cash filter — the defensive ETFs (VGLT, SHV) are the defense. |

Parameters: `top_n = 3`, `lookback_months = 5`. Citation recorded in the
registry: "Brian Livingston (2018); top 3 of 9 by 5-month total return,
equal weight; card-documented stand-in chains".

## 2. Universe (exact tickers and roles)

The registry entry carries **`chains`** (slot → [preferred ticker,
fallback tickers in priority order]), not a `tickers` dict:

| Slot | Chain (preferred first) |
|---|---|
| VONE (US large) | VONE ← IWB (pre Sep 2010) |
| VIOO (US small) | VIOO ← IJR (pre Sep 2010) |
| VEA (developed) | VEA ← EFA (pre Jul 2007) |
| VWO (emerging) | VWO ← EEM (pre Mar 2005) |
| VNQ (REITs) | VNQ ← VGSIX (pre Sep 2004) |
| PDBC (commodities) | PDBC ← DBC (pre Nov 2014) |
| IAU (gold) | IAU (from Jan 2005; no card-listed predecessor) |
| VGLT (long Treasuries) | VGLT ← TLT (pre Nov 2009) |
| SHV (T-bills) | SHV ← VFISX (pre Jan 2008) |

**Slot-series construction** (`_build_slots`): for each slot, start with
the preferred ticker's series and fill its NaNs with the fallback's
(`s.where(s.notna(), ts)`) — all real ETF/mutual-fund data, per the
card's own documented chain. If no ticker in a chain has data,
`ValueError` (fail loudly).

17 distinct tickers declared in `DATA_SOURCES["yahoo"]`: DBC, EEM, EFA,
IAU, IJR, IWB, PDBC, SHV, TLT, VEA, VFISX, VGLT, VGSIX, VIOO, VNQ, VONE,
VWO.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (Yahoo `auto_adjust=True`) for
  the 17 declared tickers.
- **Signal calendar:** month-end closes = the **last trading day of each
  calendar month** (`groupby(index.to_period("M")).tail(1)` on rows with
  any valid data) — not calendar `resample("ME")`.
- **Score:** 5-month total return = `prices_m.pct_change(5)` at each
  month-end (causal; uses closes through the signal date only).
- Signals computed on month-end closes; positions applied to the NEXT
  month (no lookahead).

## 4. Signal computation (per month-end T)

1. Build the 9 chained slot series; take month-end closes.
2. `score_slot(T) = P_slot(T) / P_slot(T−5m) − 1` (5-month total return).
3. Rank all 9 slots by score, descending; select the top 3.
4. `B.loc[T, top3] = 1/3` each; 0 elsewhere.
5. **Pre-start rows** (fewer than `top_n` valid scores — only possible
   before `compute_valid_start_date`): equal-weight the valid slots (or
   all 9 if none valid). These rows are never used by
   `run_daily_direct` (the daily panel starts at the valid start date);
   the monthly weight frame still asserts every row sums to 1.0
   (tolerance 1e-10, else `RuntimeError`).

**Tie-breaking: NOT deterministic.** Ranking uses
`srow.sort_values(ascending=False)` with the pandas default
(`kind="quicksort"`). Tied 5-month returns are ordered arbitrarily —
flagged for the reviewer (the pilot spec's determinism bar is not met
here; ties are rare in 5-month total returns but the rule is
unspecified).

## 5. Portfolio construction

- Each month holds exactly the top-3 slots at 1/3 each; weights sum to
  1.0 on every signal row (hard error otherwise).
- Fully invested at all times — no cash position is ever taken (the
  defense is rotation into VGLT/SHV, not a cash filter).
- Daily execution: `B_d` = monthly weights forward-filled onto the
  daily trading index from the valid start date; active daily rows must
  sum to 1.0 (tolerance 1e-10, else `RuntimeError`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3 ranking ties | Unspecified — pandas default quicksort order (non-deterministic); reviewer note |
| Fewer than 3 valid scores | Pre-start only: equal-weight valid slots; never reached in the live track record |
| Slot with no data in chain | `ValueError` — never silently dropped |

## 7. Warmup, validity, start of track record, and panel contract

- `min_history_months = lookback_months + 2 = 7` (class-level).
- **Binding constraint:** `compute_valid_start_date` — per chained slot,
  needs `lookback_months + 1 = 6` monthly observations; the start is the
  max over slots of each slot's 6th month-end. In the reference data:
  **2006-07-31** (binding slot: PDBC←DBC, DBC inception Feb 2006).
- **Panel contract:** the strategy does **not** override
  `Algo.prepare_panel` → the **default** applies: the runner trims the
  panel to the common valid period (`dropna(how="any")` over all 17
  declared columns). `run(S)` does **not** call
  `strip_until_all_tickers_valid` (deliberate — see the code comment:
  slots are chained, so the chained-slot valid start governs, not the
  all-tickers-valid date). The strategy's own
  `compute_valid_start_date` then determines the effective track-record
  start on the chained slots.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, full rebalance every month-end
  whether or not the top-3 changed.
- **Signal → execution (Convention A):** `B[t]` = weights decided at
  month-end close t; the runner applies the single execution shift
  `B.shift(1)` — no internal shift in the strategy (the old internal
  shift was removed Oct 2026; it had delayed each monthly signal by a
  day).
- **Between signals:** target weights held constant (forward-filled)
  daily until the next month-end.

## 9. Costs

- No transaction-cost term in the code. Reported figures are **gross of
  costs** (monthly rotation of 3 ETFs; turnover is moderate but unmodeled).

## 10. Reference results (for validation, not for fitting)

File docstring (validation window 2006-07-31 → 2026-10-08):

- `mamabear_standard`: **8.71% CAGR / 0.6104 Sharpe / −24.17% MaxDD**.
- Sep 2026: ours −2.00% vs BestFolio Scoreboard −3.10%; YTD 2026: ours
  20.79% vs Scoreboard 19.10% — close.

**STALE — re-run before quoting.** The figures are dated Oct 9, 2026 and
the file documents an Oct-2026 execution-timing fix (removal of the
internal shift, §8); it cannot be confirmed from the file that the
quoted figures postdate that fix. Do not quote 8.71%/0.6104/−24.17% as
current until regenerated on the present code path.

## 11. Known deviations from the source

- **None on the rule** (fully specified on the card): 9 slots, 5-month
  total-return rank, top-3 equal weight, monthly, no cash filter.
- **Stand-in chains** are the card's own documented chain (all real
  ETF/mutual-fund data), not an implementation invention.
- **Tie-breaking** unspecified by the card; the implementation's
  quicksort order is an undocumented edge (§4, §6).

## 12. Pseudocode

```
INPUT: daily adjusted closes for the 17 declared tickers (runner panel,
       default-trimmed to the common valid period)
for each slot in 9 chains:
    slot_series = preferred ticker series, NaNs filled from fallback tickers in order
M = last trading day of each calendar month
score(T) = slot month-end closes pct_change(5)   # 5-month total return
for each month-end T in M:
    srow = score(T).dropna()
    if len(srow) >= 3:  top3 = 3 slots with largest score (ties: quicksort order)
                        w = 1/3 each
    else:               w = equal weight over valid slots      # pre-start only
    assert sum(w) == 1.0 (tol 1e-10)
start = max over slots of 6th monthly observation   # 2006-07-31 in reference data
B_d = monthly weights forward-filled on trading days >= start
# runner applies B.shift(1): month-end-T weights effective from next trading day
portfolio daily return: r(d) = sum_i B_d[i](d-1) * (P_i(d)/P_i(d-1) - 1)
```

**Maintenance note for AI agents:** modifying logic/thresholds/universe/
rebalance/data MUST update the matching docstring sections in
`strategy_mamabear.py`; stale docs are worse than no docs — mark "needs
review" over wrong.
