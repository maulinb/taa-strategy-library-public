# Implementation Spec — Supply-Chain Propagation Momentum (sector-level proxy)

**File:** `strategy_supplychain.py` (class `SupplyChain`)
**Source:** Cohen & Frazzini (2008), "Economic Links and Predictable
Returns" (J. Finance) — customer/supplier return predictability with a
1–3 month propagation lag; plus MauveAndromeda/Alpha-Research V10
"Causal Alpha Engine" repo spec ("Supply Chain Propagation": supplier
momentum → downstream stock, 1–3 month lag).
**Replication status:** labeled reconstruction — NOT a replication of
Cohen & Frazzini (2008) and NOT a replication of the V10 repo.
**Spec scope:** the single registry mode `supplychain_sectorproxy`
(the file's only mode).

## 1. Modes

| Mode | Description |
|---|---|
| `supplychain_sectorproxy` | Hold downstream sectors whose stylized upstream supplier sectors have positive 63-trading-day momentum; equal-weighted; 100% BIL when no sector qualifies |

## 2. Universe (exact tickers and roles)

**Roles** (per-algorithm, declared in `SUPPLYCHAIN_MODE_REGISTRY`):
`{"cash": "BIL"}`.

**Full traded universe:** 11 SPDR sector ETFs + BIL =
`XLB, XLC, XLE, XLF, XLI, XLK, XLP, XLRE, XLU, XLV, XLY` + `BIL`.
(`SECTORS = sorted(SUPPLIERS)` in code; the sorted order is used for
column order, not for any signal logic.)

**Stylized upstream supplier mapping** (BEA input-output *logic*, not a
measured IO table — the reconstruction's core documented assumption):

| Downstream | Supplier sectors |
|---|---|
| XLY | XLE, XLI, XLB |
| XLP | XLB, XLE, XLU |
| XLE | XLI |
| XLF | XLK, XLRE |
| XLV | XLB, XLK |
| XLI | XLE, XLB, XLK |
| XLB | XLE, XLU |
| XLK | XLI, XLB, XLU |
| XLU | XLE, XLI |
| XLRE | XLF, XLI |
| XLC | XLK, XLI |

If any needed ticker is missing from the input panel, the code raises
`ValueError` (fail loudly — never silently drops a ticker).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes (the code reads adjusted closes from the panel
  it is given). 63-trading-day momentum per sector is computed on
  **dropna'd per-ticker series** (the panel carries market-holiday NaN
  rows that would poison `rolling()`), i.e. `mom63[t] = s / s.shift(63) − 1`
  where `s` is the NaN-free series.
- **Signal calendar:** the **last trading day of each calendar month**
  present in the panel (`groupby(period("M")).tail(1)`). The decision for
  month-end `rdate` uses the last daily observation `d ≤ rdate`
  (no lookahead). Weekend rows are dropped (`weekday < 5`).
- **No external macro/fundamental data.** The only inputs are sector
  ETF price histories (+BIL).

## 4. Signal computation (per month-end decision date T)

Let `d` be the last daily observation on or before T.

1. For each sector `t`, 63-trading-day momentum:
   `MOM63[t](d) = P[t](d) / P[t](d − 63 trading days) − 1`,
   on the dropna'd series.
2. For downstream sector `x` with supplier set `SUPPLIERS[x]`,
   supplier momentum = equal-weighted mean of `MOM63[s](d)` over `s ∈ SUPPLIERS[x]`.
3. **Eligibility:** `x` and every one of its suppliers must have at least
   63 trading days of history by `d` (`d ≥ first_valid`), and all
   `MOM63` values must be finite. Otherwise `x` is skipped.
4. **Qualification (strict):** `x` qualifies iff supplier momentum **> 0.0**
   (strictly positive; exactly 0.0 does not count).

## 5. Portfolio construction (per month-end T)

- If at least one sector qualifies: equal-weight all qualifying sectors,
  `w = 1 / (#qualifying)` each; BIL = 0.
- If none qualifies: 100% BIL.
- Weights across the 12 columns sum to exactly 1.0 (asserted to 1e-10;
  violation is a hard `RuntimeError`, not a silent renormalize).
- Convention A: `B_m[T]` is the decision made at month-end close T;
  `run_daily_direct` forward-fills it onto daily rows and the runner's
  single `B.shift(1)` applies the one-day execution lag.

## 6. Comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Qualification | Strict `mean(supplier MOM63) > 0.0`; exactly 0.0 does not qualify |
| Eligibility | Downstream + all suppliers need 63 trading days of history and finite MOM63 |

## 7. Warmup, validity, and start of track record

- **Per-ticker warmup:** 63 trading days before a sector can qualify.
- Class-level `min_history_months = 12` is passed to `Algo` (used by
  the runner's planning).
- Pre-history trim: monthly weights before the first non-zero row are
  trimmed by the runner (leading all-zero rows); the daily panel is cut
  to the first active month-end and the weights series is reindexed /
  forward-filled from there.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. The full equal-weight book is
  re-formed every month-end (held constant daily between signals).
- **Signal → execution:** decision at month-end close T, effective the
  next trading day via the runner's shift (no lookahead).

## 9. Reference results (for validation, not for fitting)

From the code docstring (observed 2026-10-14; full-window start date is
not stated in the docstring):

- **Supplier-proxy mode:** 10.64% CAGR / 0.83 Sharpe / −23.57% MaxDD.
- **Benchmarks on the same data/window:** equal-weight 11-sector
  buy-and-hold 9.11% / 0.59 / −40.58%; own-63d-momentum with the
  identical binary gate 8.45% / 0.55 / −38.80%.
- **Episode context:** worst MaxDD −23.57% (trough 2003-02-26, from the
  2002–03 tech-bust aftermath); calendar 2008 −5.9% (heavily in BIL,
  in cash 17% of all months); calendar 2020 +9.2%; calendar 2022 −13.7%.

## 10. Known deviations from the paper / write-up

1. **Level of analysis:** the paper documents firm-level
   customer→supplier predictability; this implements a *sector-level*
   proxy — sector aggregation washes out the firm-level effect the
   paper documents. Results test "do supplier-sector trends lead
   downstream sectors," not Cohen & Frazzini.
2. **Direction:** the paper's direction is customer momentum →
   supplier returns; this implementation follows the V10 repo's stated
   direction (supplier momentum → downstream), i.e. *reversed* vs the
   paper. Documented in the code docstring.
3. **Supplier mapping:** stylized BEA-IO-inspired sets (`SUPPLIERS`
   dict), not measured input-output linkages.
4. **Lag:** the paper's 1–3 month propagation window is proxied by a
   single trailing 63-trading-day return (see §11 note 2).
5. **Weighting:** binary qualify / equal-weight, a simplification of any
   true cross-sectional implementation.

## 11. Notes and ambiguity flags

1. **Dual data path (follow the CODE):** `run(S)` passes the runner's
   panel into `run_daily_direct(S)` when it is not None, but
   `_load_prices()` self-loads `data/taa_prices.csv` when S is None
   (used by `main()`). Depending on which path executes, the price
   history — and therefore warmup dates — can differ. The spec above
   describes the signal logic, which is identical on both paths.
2. **"1–3 month lag window" vs code:** the docstring describes a
   "1-3 month lag window, per the paper," but the code computes a
   single point-to-point trailing 63-trading-day return
   (`s / s.shift(63) − 1`) — no lagged or averaged sub-window.
   The CODE governs: the signal is the trailing-63d return, ≈3
   calendar months, evaluated at the decision date.
3. **Direction reversal is intentional and labeled** (repo's stated
   direction, opposite the paper's finding) — do not "fix" it.
4. The 63-trading-day eligibility gate (`first_valid`) is computed on
   the dropna'd per-ticker series, so holiday NaN rows do not extend
   the warmup.

## 12. Panel contract

**No `prepare_panel` override.** The strategy relies on the runner's
default panel contract (trim to the common valid period). Because the
signal is computed on per-ticker dropna'd series with an explicit
63-day eligibility gate, it is robust to a ragged input panel, but the
runner's default trim applies as-is. (It does NOT self-load its own
data when the runner passes a panel — `run_daily_direct` uses
`prices_daily` directly in that case.)

## 13. Pseudocode

```
INPUT: daily close panel P for the 11 sectors + BIL
for each sector t:  s_t = dropna(P[t]); MOM63_t = s_t / s_t.shift(63) - 1
for each month-end T (last trading day of the month in P):
    d = last daily row of P with date <= T
    qualifying = []
    for each downstream sector x:
        need = {x} ∪ SUPPLIERS[x]
        if any ticker in need has < 63 trading days of history by d: skip
        sup = mean(MOM63_s(d) for s in SUPPLIERS[x])
        if sup is finite and sup > 0: qualifying.append(x)
    if qualifying empty: w = 100% BIL
    else: w = 1/|qualifying| on each qualifying sector
    assert sum(w) == 1.0
    emit w (decision at close T; effective next trading day; held all month)
```
