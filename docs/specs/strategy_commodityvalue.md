# Implementation Spec — Commodity Value (Markwat–Quist–Zomerdijk 2020, ETF reconstruction)

**File:** `strategy_commodityvalue.py` (class `CommodityValue`)
**Source:** Markwat, T., Quist, R. & Zomerdijk, T., "Value Investing for
Commodities", Journal of Investing (Alternative Investments), 2020,
doi: 10.3905/jai.2020.1.107.
**Replication status:** LABELED RECONSTRUCTION (paywalled paper; the
commodity-futures sort, the regression-based factor/sector neutralization,
and the exact formation details are not publicly documented).
**Spec scope:** both modes of `CommodityValue`.

## 1. Modes

| Mode | long_short | Rule |
|---|---|---|
| `commodityvalue_ls` | True | Within each sector: long the cheapest name (+1/3), short the most expensive (−1/3). Dollar-neutral (gross 200%, net 0) |
| `commodityvalue_longonly` | False | Within each sector: long the cheapest name (+1/3); no short leg. Fully invested (net 1.0) |

Shared parameters:

| Parameter | Value |
|---|---|
| Value lookback | 60 months (5-year price change) |
| Sector weight | 1/3 each (3 sectors) |
| Middle names (metals' middle) | 0 |

## 2. Universe (exact tickers and roles)

| Sector | Tickers | Construction |
|---|---|---|
| energy | `USO`, `UNG` | Long cheap 1 / short expensive 1 (median split) |
| metals | `GLD`, `SLV`, `DBB` | Long bottom 1, short top 1, middle 0 (tercile-like) |
| agriculture | `DBA`, `CORN` | Long cheap 1 / short expensive 1 (median split) |

Full traded universe (7): `USO, UNG, GLD, SLV, DBB, DBA, CORN`.
Sector neutrality is by construction (within-sector long/short pairs),
not by regression as in the paper [D1].

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes for the 7 tickers from the runner's panel
  (`prices_daily[self.investable]`).
- **Signal calendar:** month-end = last row of each calendar month
  (`groupby(index.to_period("M")).tail(1)`); if the last month-end is not
  a calendar month-end (partial current month), it is dropped
  (`me = me[:-1]`).
- **Month-end price:** `pxm = px.reindex(me).ffill()` — month-end closes
  forward-filled from the last valid daily close.
- **Value signal:** `value = pxm / pxm.shift(60) − 1` — the 5-year price
  change using only the two endpoint closes P_t and P_{t−60} (no
  averaging).
- **Point-in-time:** at month-end T the signal uses closes ≤ T only.

## 4. Signal computation (per signal date T)

1. Compute `v_i(T) = P_i(T)/P_i(T−60m) − 1` for all 7 tickers.
2. **Completeness gate:** if ANY of the 7 is NaN (`len(v) <
   len(UNIVERSE)`), emit nothing for T (warmup/gaps). The daily ffill in
   `run_daily_direct` carries the last full allocation forward — a
   skipped month does NOT flatten the book.
3. Within each sector, rank by value ascending (cheapest = lowest 5-year
   return first): `ranked = sv.sort_values()`.
   - `cheap` = `ranked.index[0]`, `rich` = `ranked.index[-1]`.
   - Each sector contributes weight `w = 1/3`:
     `W[T, cheap] += 1/3`; if long-short: `W[T, rich] -= 1/3`.
   - The middle name(s) (metals) stay at 0 [D3].
4. **Invariant check (hard):** net weights must equal 0.0 (LS) or 1.0
   (long-only) on every active row to 1e-10, else `RuntimeError`.

## 5. Portfolio construction (per signal date T)

- Monthly weight frame `W` (month-end × 7 tickers); rows with no
  emission are all-zero and are later dropped (`W.loc[active]` where
  `active = |W|.sum(1) > 1e-12`).
- LS: gross 200%, net 0 — dollar-neutral within each sector (verified by
  the file's own smoke test: sector sums ≡ 0).
- Long-only: net 1.0 — 100% in the 3 cheapest names (1/3 each); no cash
  leg (sector sums ≡ 1/3 each).
- Daily: `B_d` = monthly weights forward-filled onto the daily index
  from the first active month-end; Convention A (`B.shift(1)` by the
  runner) applies the one-day execution lag.

## 6. Tie-breaking and edge cases (normative)

| Decision | Rule |
|---|---|
| Within-sector ranking ties | `sort_values()` ascending, pandas default quicksort (not stable); exact 5-year-return ties are measure-zero on real data |
| Metals middle name | Always 0 (never held) |
| Incomplete 5y history (any of 7 NaN) | No emission that month; previous allocation carried forward (NOT flattened) |
| CORN inception (2010-06) | Binds the first signal: 2010-06 + 60m → 2015-06/07 |
| Net-weight invariant | Hard `RuntimeError` if violated (0.0 LS / 1.0 long-only, atol 1e-10) |

## 7. Gates/filters

- The all-7-valid completeness gate (§4.2) is the only filter.
- No momentum, volatility, or regime filters.

## 8. Warmup, validity, and start of track record

- Warmup = 60 months of history for ALL 7 tickers. CORN (listed
  2010-06) binds: first signal 2015-06/07; the reported track record
  starts 2015-07-01 (next trading day after the first active month-end,
  per `compute_valid_start_date`).
- `run_daily_direct` starts the daily panel at
  `monthly_weights.index[0] + 1 day` and forward-fills.
- **Panel contract: DEFAULT (runner trims to common valid period) —
  benign.** The binding ticker is CORN: it has no pre-trim history
  (inception 2010-06 = the trim date for this universe), and the
  strategy's own completeness gate requires all 7 names valid anyway.
  The pre-trim destroys nothing the 60-month signal needs.

## 9. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly, at each month-end with complete
  data.
- **Signal → execution:** Convention A — monthly weights forward-filled
  to daily; the runner's `B.shift(1)` applies the one-day lag (earn from
  T+1, no lookahead).
- **Between signals:** target weights held constant; skipped months
  inherit the last full allocation (no trading).

## 10. Worked example (illustrative)

At month-end T, 5-year returns:

| Sector | Names (5y ret) | Cheap → Long | Rich → Short |
|---|---|---|---|
| energy | UNG −38%, USO −12% | UNG +1/3 | USO −1/3 (LS) |
| metals | SLV −22%, DBB −5%, GLD +41% | SLV +1/3 | GLD −1/3 (LS); DBB 0 |
| agriculture | DBA −15%, CORN +8% | DBA +1/3 | CORN −1/3 (LS) |

LS: longs UNG/SLV/DBA at +33.33%, shorts USO/GLD/CORN at −33.33% (net 0).
Long-only: UNG/SLV/DBA at +33.33% each (net 1.0).

## 11. Reference results (for validation, not for fitting)

From `data/final_summary_report.csv`, **Oct 17, 2026 full-library run**:

- `commodityvalue_ls`: **5.79% CAGR / 0.26 Sharpe / −59.55% MaxDD**
  (2015-07-01 → 2026-10-16).
- `commodityvalue_longonly`: **4.80% CAGR / 0.25 Sharpe / −40.77% MaxDD**
  (2015-07-01 → 2026-10-16).

No published figures exist to validate against (paywalled paper); the
numbers stand alone as a labeled reconstruction. Positive but brutal
drawdowns — consistent with commodity value being a value-trap-prone
trade (see the file docstring's DRAWDOWN ANATOMY).

## 12. Known deviations from the paper

1. **[D1]** Paper sorts commodity FUTURES with regression-based factor
   and sector neutrality; we sort liquid commodity ETFs and neutralize
   sectors by within-sector long/short pairs.
2. **[D2]** 5-year lookback + CORN inception (2010-06) puts the first
   signal at 2015-06; the window is 2015-07 → present.
3. **[D3]** Metals has 3 names (long bottom 1 / short top 1 / middle 0);
   energy and agriculture have 2 names each (median split).
4. **[D4]** LS is dollar-neutral (gross 200%, net 0); long-only holds
   100% in the cheapest name per sector.
5. No short rebate modeled on the LS short legs.

## 13. Pseudocode

```
INPUT: daily closes for USO, UNG, GLD, SLV, DBB, DBA, CORN (runner panel)
ME = last trading day of each calendar month (drop partial current month)
pxm = month-end closes (ffill); value = pxm / pxm.shift(60) - 1
W = zeros(index=ME, columns=7 tickers)
for each month-end T in ME:
    v = value.loc[T].dropna()
    if len(v) < 7: continue                      # completeness gate
    for sector names in [energy, metals, agriculture]:
        ranked = v[names].sort_values()          # cheapest first
        W[T, ranked.index[0]] += 1/3
        if long_short: W[T, ranked.index[-1]] -= 1/3
assert net weights == 0.0 (LS) or 1.0 (long-only) on active rows (1e-10)
B_d = active monthly weights ffilled to daily from first active month-end + 1 day
earn from T+1 (Convention A: runner B.shift(1))
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
