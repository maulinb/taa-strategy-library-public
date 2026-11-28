# Implementation Spec — REIT Seasonality Composite

**File:** `strategy_reitseas.py` (class `ReitSeasonality`)
**Source:** Quantpedia, "Anomaly-Based Trading Strategies in the Real Estate
Sector. Can the Market Be Beaten?" (Sona Beluska, Junior Quant Analyst; data
through December 1, 2025).
URL: https://quantpedia.com/anomaly-based-trading-strategies-in-the-real-estate-sector-can-the-market-be-beaten/
PDF snapshot: `docs/literature/web/reitseas-quantpedia/paper-page.pdf`
(captured 2026-10-17).
**Replication status:** rule replication from the published article text.
**Spec scope:** mode `reitseas` — the article's final composite + cash
(the only winning variant the library implements; the article's
intermediate trend-following/momentum variants are out of scope).

## 1. Modes

| Mode | Lags | Tickers | Description |
|---|---|---|---|
| `reitseas` | (1, 2, 12) | reit = VNQ, cash = BIL | Composite of the three winning lagged-sign seasonality sleeves, 1/3 weight each; remainder in BIL |

Single mode in `REITSEAS_MODE_REGISTRY`. `MODE_REGISTRY` alias: the file
defines `REITSEAS_MODE_REGISTRY` (not a bare `MODE_REGISTRY` name — check the
runner's discovery convention if wiring manually; `from_registry` reads
`REITSEAS_MODE_REGISTRY`).

## 2. Universe (exact tickers and roles)

- `reit`: `VNQ` (Vanguard Real Estate ETF) — tradable proxy for the
  article's RlEst index (Fama-French 48-industry real-estate portfolio,
  1926–2025; not tradable, hence VNQ).
- `cash`: `BIL` (SPDR Bloomberg 1–3 Month T-Bill ETF) — the article's cash
  leg.

Each mode holds only these two tickers. `required_tickers()` returns both.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return (auto-adjusted) closes for VNQ and BIL
  (Yahoo; standalone `main()` reads `data/taa_prices.csv`).
- **Signal calendar:** the last tradable day of each calendar month.
- **Signal definition (per article):** at each month-end T, evaluate the
  sign of the REIT single-month return L months before the *investment*
  month T+1, for L ∈ {1, 2, 12}:
  - L=1 → the month just finished (T)
  - L=2 → month T−1
  - L=12 → month T−11 — the same calendar month one year before the
    investment month (the seasonal component)
- It is the sign of the **single-month** return, not a cumulative
  multi-month return.

## 4. Signal computation (per month-end T, index i over month-ends)

```
mret[j] = single-month VNQ return of month j  (month-end close pct_change)
for each signal month-end i (months[i] = T):
    pos = 0; valid = True
    for L in (1, 2, 12):
        j = i + 1 - L
        if j < 1: valid = False; break      # need mret[j], which needs prices[j-1]
        if mret[j] > 0: pos += 1
    w_reit[i] = pos/3 if valid else NaN
```

- Strictly positive (`> 0`); a zero month does not count.
- Weight for the investment month: `w_reit = pos/3` ∈ {0, 1/3, 2/3, 1};
  `w_cash = 1 − w_reit`.
- Warmup rows (NaN) emit zero weights — never emit pre-data weights.
- The monthly weights are forward-filled to daily and held all month;
  the runner applies Convention A (`B.shift(1)`). Inside `run()`, the
  strategy's own `equity` diagnostic also uses `B.shift(1)`.

## 5. Portfolio construction

- `w_VNQ(T) = (# positive lagged signs)/3`; `w_BIL(T) = 1 − w_VNQ(T)`.
- Conflicting lags de-risk into T-bills: 1/3 invested per confirming lag.
- Fully invested across the two tickers at all times (after warmup);
  no leverage, no shorting.
- Leading no-position rows are trimmed: the returned B/X start at the
  first date with non-zero weights.

## 6. Tie-breaking and edge-case rules

| Decision | Rule |
|---|---|
| Lagged month return == 0.0 | Not positive → does not count (strict `> 0`) |
| Insufficient history (j < 1) | NaN → warmup → zero weights, not cash-forced |
| Zero/duplicate prices | `replace(0, NaN).ffill()`; duplicated index rows dropped (keep first) |
| Month-end determination | Last row of each calendar-month group on the *cleaned* daily panel (must be a trading day) |

## 7. Warmup, validity, and start of track record

- `min_history_months = max(lags) + 1 = 13`. The signal needs 12 lagged
  months plus one prior month-end for the return computation, so the first
  live month-end is ~13 months after the common valid start.
- **Panel contract:** no `prepare_panel` override — the runner default
  (trim to the common valid period) applies. Note the module's own
  `main()` applies `dropna(how="any")` itself before calling `run()`,
  and `run()` does not re-trim; the effective contract on the runner path
  is "common-valid panel in". Warmup is trim-relative.
- First live window per the docstring: 2008-05-30 → 2026-10-13 (the
  deviations section cites the BIL common start as 2007-05-30; the ~13-month
  warmup explains the 2008-05-30 first signal).

## 8. Rebalance schedule and execution timing

- **Frequency:** monthly; target weights set at month-end T, held for the
  investment month T+1.
- **Execution:** T+1 via the runner's Convention-A shift (no lookahead:
  the lagged returns used at T are all fully realized by T's close).
- **Daily accounting:** r(d) = Σᵢ wᵢ(d−1)·(Pᵢ(d)/Pᵢ(d−1) − 1).

## 9. Worked example

Month-end T = 2024-01-31. VNQ single-month returns: Jan 2024 = +3.2%
(L=1 ✓), Dec 2023 = −1.1% (L=2 ✗), Jan 2023 = +0.8% (L=12 ✓).
pos = 2 → February 2024 target: 2/3 VNQ, 1/3 BIL, effective the next
trading day, held all month.

## 10. Reference results (for validation, not for fitting)

From the docstring (VNQ/BIL; the article's own benchmark on RlEst,
1926-07 → 2025-12: adjusted Sharpe 0.51, adjusted Calmar 0.19 — defined
as perf/stdev and perf/maxDD, no risk-free subtraction):

- `reitseas` **ours: 4.33% CAGR / 0.34 Sharpe / −37.11% MaxDD**
  (2008-05-30 → 2026-10-13), avg 60% REIT weight.
- Like-for-like with the article's definitions: perf/stdev = 0.27,
  perf/maxDD = 0.12 — weaker than the article, directionally consistent
  (docstring: shorter window starting right before the GFC; VNQ fell
  harder than the diversified RlEst index).

## 11. Known deviations from the article

1. RlEst (Fama-French index, 1926+) is not tradable → VNQ (inception
   2004). The article's 1926–2025 window cannot be replicated with
   listed ETFs; ours starts at the BIL common start (2007-05-30).
2. VNQ total-return (auto-adjusted) series vs the article's index
   returns; dividend treatment equivalent in effect.
3. Only the winning composite is implemented — not the intermediate
   trend-following/momentum variants (task scope).

## 12. Pseudocode

```
INPUT: daily adjusted closes for VNQ, BIL (common-valid panel)
clean: drop dup index (keep first); 0 → NaN → ffill
M = last trading day of each calendar month
mret = VNQ month-end close pct_change  (single-month returns)
for i, T in enumerate(M):
    pos = 0; valid = True
    for L in (1, 2, 12):
        j = i + 1 - L
        if j < 1: valid = False; break
        if mret[j] > 0: pos += 1
    B_m[T] = (pos/3 in VNQ, 1 − pos/3 in BIL) if valid else (0, 0)
B = B_m ffilled to daily; trim leading all-zero rows
# runner: returns use B.shift(1)  (Convention A)
r(d) = Σ_i w_i(d−1) × (P_i(d)/P_i(d−1) − 1)
```

## 13. Data sources

Yahoo: `VNQ, BIL`. No FRED/FMP/parquet inputs. `DATA_SOURCES` also lists
`taa_prices.csv` (the standalone path). The article's RlEst index is not
an input — only its published rule.

## 14. Notes / ambiguities

1. **Registry name:** the file defines `REITSEAS_MODE_REGISTRY`, not the
   bare `MODE_REGISTRY` the runner discovery convention expects — noted
   for wiring; `from_registry` works regardless.
2. **`run()` returns a `ReitSeasResults` namedtuple (B, X, equity), not an
   `AlgoResult`.** The runner path must go through `run()` (there is no
   `run_daily_direct`); B is at signal dates and the runner applies the
   Convention-A shift.
3. The deviations section's "BIL common start (2007-05-30)" vs the
   validation window start (2008-05-30) is the 13-month warmup, not a
   discrepancy.
