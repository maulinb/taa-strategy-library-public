# Implementation Spec — Market Sector Rotation (Rules Based Investment factsheet)

**File:** `strategy_sector_rbi.py` (class `RBISectorRotation`)
**Source:** Rules Based Investment, advisor factsheet "Market Sector Rotation"
(data from Jan 2016) —
https://static.fmgsuite.com/media/documents/e99f9ab2-d4d4-411f-a2c2-7748adea3402.pdf
**Replication status:** specified (factsheet table never extracted — no
like-for-like comparison possible).
**Spec scope:** the single mode `rbi_sector`. `main()` is a validation/plot
harness (out of scope).

## 1. Modes

| Mode | Rule |
|---|---|
| `rbi_sector` | SPX 6m momentum > 0 → equal-weight all eligible sectors with positive 6m momentum; SPX 6m ≤ 0 → 50% XLU (if XLU 6m > 0) + 50% BIL; both negative → 100% BIL |

Per-mode parameters (`MODE_REGISTRY["rbi_sector"]`):

| Parameter | Value |
|---|---|
| label | "Rules Based Investment Market Sector Rotation" |
| tickers (roles) | market → SPY, defensive → XLU, cash → BIL |
| sectors | XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE (11) |
| mom_months | 6 |

Key constants: `MOM_MONTHS = 6`, `ELIG_DAYS = 126`, `COST_BPS = 0.0002`.
Algo logic reads tickers/sectors only from `self.config`.

## 2. Universe (exact tickers and roles)

| Role | Ticker |
|---|---|
| market (regime gate) | SPY |
| defensive (defensive step) | XLU |
| cash (cash parking) | BIL |
| sectors | XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLU, XLV, XLY, XLRE |

Total traded columns = 13 (11 sectors + SPY + BIL; XLU is both a sector and
the defensive role).

## 3. Data inputs and point-in-time timing

- **Sector prices:** daily closes from `data/sector_etf_prices_11.parquet`
  (in-memory; `main()` reindexes broad prices to the sector panel's
  weekday-only index).
- **Broad prices:** SPY and BIL via yfinance (`yf_closes(..., start="1998-01-01")`),
  in-memory. Runner: `DATA_SOURCES["yahoo"]` includes all 13 tickers.
- **Signal calendar:** month-ends are the actual last trading day of each
  calendar month (`trading_calendar.month_end(px, "last")`).
- **Momentum:** 6-month total return on month-end closes:
  `mom = px_m / px_m.shift(6) − 1` (PIT-safe: only closes ≤ month-end).
- **Eligibility:** ≥ `ELIG_DAYS` (=126) trading days of history by month-end
  (`px.notna().rolling(126, min_periods=126).sum()` reindexed to month-ends
  with ffill) — XLC (from 2018) and XLRE (from 2015) are excluded before
  inception.

## 4. Signal computation (per month-end me)

Skip the month unless SPY momentum, SPY price, and BIL price are all valid
at me. Then:

1. If `mom[SPY] > 0` (exactly zero counts as negative — defensive side):
   - `pos` = sectors with eligibility true, valid momentum, and
     `mom[s] > 0` (strict).
   - If `pos` non-empty: `w[s] = 1/len(pos)` for s in pos.
   - If `pos` empty: 100% BIL (documented fill — the factsheet's "1–11
     sectors" implies possibly zero; cash is the only consistent fill).
2. Else (SPY momentum ≤ 0):
   - XLU leg valid iff XLU eligible, `mom[XLU] > 0`, and XLU price valid at me.
   - If valid: 50% XLU + 50% BIL.
   - Else: 100% BIL.

## 5. Portfolio construction

- Fully invested every signal month (weights sum to 1.0); the defensive
  ladder is SPX-up → positive-momentum sectors → (SPX-down) XLU/cash →
  all-cash.
- `init_weights()` returns all zeros for the `Algo.weights()` runner path.
- `run(S)` delegates directly to `run_daily_direct(S)` — no stripping; the
  eligibility filter is the warmup mechanism.

## 6. Warmup and start of track record

- **Momentum warmup:** 6 month-ends before the first 6m momentum read.
- **Eligibility warmup:** 126 trading days (~6 months) of history per
  ticker — this binds for XLC/XLRE, which join 126 trading days after
  their inceptions.
- No `min_history_months` declared; both guards above are the warmup.

## 7. Panel contract

- **Does NOT override `Algo.prepare_panel`.** Expects the runner's default
  full panel containing all 13 tickers; the code reads `prices_daily[cols]`
  directly. The per-sector eligibility filter handles late inceptions, so
  the panel must not be pre-trimmed.

## 8. Rebalance schedule and execution timing

- **Monthly.** Signal at month-end t using closes through t.
- **Convention A:** `B_d[t]` decided at close t; the runner's `B.shift(1)`
  applies the one-day execution lag (the file's own net returns use
  `B_exec = B_d.shift(1)`).

## 9. Costs

- `COST_BPS = 0.0002` (2 bps) on one-way turnover:
  `turnover = B_exec.diff().abs().sum(axis=1).fillna(0.0) / 2.0`.

## 10. Reference figures (validation, not fitting)

- Factsheet data runs Jan 2016 → Sep 2025, but the factsheet table was never
  extracted in the survey, so **no like-for-like comparison is possible**.
- **Own-mode numbers are NOT recorded in the docstring — re-run before
  quoting.** (The docstring says "ours printed below (full window 2007-2026)"
  but no numbers appear in the file; only `main()` prints them at runtime.)

## 11. Known deviations and ambiguity flags

1. **The 6-month momentum lookback is OUR documented assumption** (the
   factsheet does not state a lookback; the survey brief explicitly
   authorized this choice) — A1.
2. Exactly-zero SPX momentum is treated as negative (defensive side) — A2.
3. SPX positive but no positive-momentum sector → 100% cash (A4).
4. Cash = BIL (factsheet "cash") — A5.
5. **FLAG:** the docstring claims full-window numbers "printed below" that do
   not exist in the file — quote no own-numbers until a run is made.

## 12. Pseudocode

```
INPUT: daily closes for 11 sectors + SPY + BIL
me = actual last trading day of each month
mom = month-end closes / 6-month-ago month-end closes - 1
eligible(ticker, me) = >=126 trading days of history by me
for each month-end me:
    if SPY mom / SPY price / BIL price invalid at me: skip
    if mom[SPY] > 0:
        pos = eligible sectors with mom > 0
        w = equal-weight over pos; if none: w[BIL] = 1
    else:
        if XLU eligible and mom[XLU] > 0 and XLU price valid:
            w[XLU] = 0.5; w[BIL] = 0.5
        else: w[BIL] = 1.0
weights effective from the next trading day (Convention A); held all month
port(d) = sum_i w_i(d-1)*(P_i(d)/P_i(d-1)-1) - turnover(d)*0.0002
```
