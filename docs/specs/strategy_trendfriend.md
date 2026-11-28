# Implementation Spec — The Trend Is Our Friend — Global (Clare et al. 2015)

**File:** `strategy_trendfriend.py` (class `TrendIsOurFriendGlobal`)
**Source:** Andrew Clare / James Seaton / Peter N. Smith / Stephen
Thomas (2015), "The Trend is Our Friend: Risk Parity, Momentum and
Trend Following in Global Asset Allocation" (SSRN 2126478); rules taken
verbatim from the PortfolioDB strategy card
(https://www.portfoliodb.com/portfolios/the-trend-is-our-friend-global)
and PortfolioDB Technical Notes + nick-m-hub/portfoliodb commit
456bad4.
**Replication status:** verified replication.
**Spec scope:** the `TrendIsOurFriendGlobal` class and its single
registry mode `trendfriend_global`.

## 1. Modes

| Mode | Rule |
|---|---|
| `trendfriend_global` | Inverse-volatility (12-month rolling stdev of monthly returns) risk parity over 7 sleeves; any sleeve below its 10-month SMA has its weight moved to BIL; monthly rebalance |

## 2. Universe (exact tickers and roles)

- **Risk universe (7 funds):** `SPY, EEM` (equities); `IEF, BWX`
  (bonds); `DBC` (commodities); `VNQ, RWO` (real estate) — in this
  fixed order.
- **Cash:** `BIL` (role `"cash"` in the registry tickers). Receives the
  weight of any sleeve trading below its 10-month SMA.
- `investable` = the 7 funds + `BIL`. Missing any of them raises
  `ValueError` in `compute_valid_start_date` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily closes from the runner panel (yahoo: the 7 funds +
  `BIL`; `DATA_SOURCES` declares exactly these 8).
- **Signal calendar:** month-end closes = last row of each calendar
  month that has any valid data
  (`px[px.notna().any(axis=1)].groupby(index.to_period("M")).tail(1)`).
- **Risk-parity vol:** 12-month rolling stdev of monthly returns
  (`rets_m[founds].rolling(12).std()`), trailing and causal.
- **Trend filter:** 10-month SMA of month-end closes, trailing and
  causal (Faber/Clare convention).
- All comparisons are strict and use information available at the
  month-end close.

## 4. Signal computation (per month-end T)

**Step 1 — inverse-volatility weights:**

For each fund i: `σ_i(T)` = 12-month rolling stdev of monthly returns
ending at T. Drop NaN/zero vols. If **no fund has a valid vol**
(`vrow.empty`) → the whole month goes to cash (`BIL` = 1.0).

Otherwise: `w_i = (1/σ_i) / Σ_j (1/σ_j)` over the valid-vol funds.
(Note: funds with NaN vol are silently excluded from the risk-parity
normalization that month — their weight is 0, not redistributed as
cash.)

**Step 2 — trend filter:**

For each fund with a risk-parity weight: if `P_i(T) < SMA10_i(T)`
(strictly below) → that sleeve's weight `w_i` is moved to `BIL`
(`row[cash] += w_i`); otherwise the fund keeps `w_i`. If
`SMA10_i(T)` is NaN, the fund is kept (the `pd.notna(sma)` guard means
a missing SMA never triggers the cash move).

## 5. Portfolio construction (per month-end T)

- Every month-end gets a row summing to exactly 1.0 (warmup months
  are all-cash rows, not zero rows): `BIL` = 1.0 when no vol is valid;
  otherwise funds hold their post-filter weights and `BIL` holds the
  sum of filtered-out sleeves' weights.
- Weight invariant checked to 1e-10 on **every** row (including
  warmup all-cash rows); violation raises `RuntimeError`.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Trend filter | Strict `P < SMA10` → cash; price exactly ON the SMA → hold |
| Missing SMA | Fund is held (NaN SMA never triggers the filter) |
| Zero vol | `replace(0, np.nan)` → excluded from that month's risk-parity basket |
| No valid vol at all | 100% BIL that month |
| Vol NaN for some funds | Those funds get 0 (excluded, not sent to cash) |

## 7. Mode-specific gates / overlays

None — the per-sleeve trend filter is the whole timing mechanism.

## 8. Warmup, validity, and start of track record

- **Valid start:** `compute_valid_start_date` requires roughly
  `(max(vol_months, sma_months) + 2) × 21 = 14 × 21 = 294` daily
  observations per asset and returns the max over assets of the
  294th daily observation date. Raises `ValueError` if any asset is
  missing or short.
- **Panel contract:** runner default (no `prepare_panel` override).
  `run(S)` strips leading rows until all tickers are valid
  (`strip_until_all_tickers_valid`), then `run_daily_direct` trims the
  daily track record to `start_date`.
- **Warmup months are all-cash rows** (1.0 in BIL), not zero rows —
  so the ffill onto the daily calendar never carries a stale position
  into the pre-signal period; the track record simply starts at
  `start_date` (≈ 2009-07-22 on the reference panel).
- `min_history_months = 14` (base-class attribute).

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly, full rebalance every month-end.
- **Signal → execution:** month-end close signals; positions applied
  to the NEXT month (no lookahead). Monthly weights are reindexed onto
  the daily calendar and forward-filled; the daily return uses the
  previous day's weights (the smoke test applies `B.shift(1)` —
  Convention A, the runner applies the t+1 lag).
- **Between signals:** weights held constant (forward-filled) each
  trading day until the next month-end.

## 10. Worked example

At month-end T, 12m monthly-return vols: SPY 4%, EEM 6%, IEF 3%,
BWX 3.5%, DBC 8%, VNQ 5%, RWO 5.5%. Inverse vols ∝
25, 16.7, 33.3, 28.6, 12.5, 20, 18.2 (sum 154.3) → risk-parity
weights ≈ 16.2%, 10.8%, 21.6%, 18.5%, 8.1%, 13.0%, 11.8%. Suppose
EEM and DBC close below their 10m SMAs: their 10.8% + 8.1% = 18.9%
moves to BIL; the other five sleeves keep their weights; BIL = 18.9%.
Weights take effect the next trading day.

## 11. Reference results (for validation, not for fitting)

From the docstring SOURCE block (re-run 2026-10-12 after the
Convention-A timing fix):

- Ours: **3.69% CAGR / 0.62 Sharpe / −9.94% MaxDD**
  (2009-07-22 → 2026-10-12).
- PortfolioDB card (54y): 8.49% / 0.68 / −9.0%; trailing 1Y +13.6%
  (1Y EXACT MATCH to May-2026 in our replication); avg cash 37.5% vs
  card 33.2%; card 10Y CAGR 3.73% vs ours 3.25%.

⚠️ SUPERSEDED FIGURE (do not quote as current): the WHEN IT WORKS
section still carries the older validation print — "Ours 3.25% CAGR /
0.55 Sharpe / −10.0% MaxDD (2009-07-22 to 2026-10-08)" — which predates
the 2026-10-12 Convention-A re-run. The SOURCE block's 3.69%/0.62/
−9.94% (→2026-10-12) is the current baseline.

## 12. Known deviations from the paper / write-up

None material — universe, vol lookback, and SMA rule taken verbatim
from the PortfolioDB implementation notes (commit 456bad4). The card's
pre-ETF history uses stand-ins; this implementation uses real ETF data
only (window starts 2009-07-22, when all 8 tickers have the required
history).

## 13. Pseudocode

```
INPUT: daily close panel P for {SPY,EEM,IEF,BWX,DBC,VNQ,RWO,BIL}
M = last trading day of each calendar month in P   (groupby tail(1))
rM = M.pct_change()                                  # monthly returns
sma10 = M[funds].rolling(10).mean()
vol12 = rM[funds].rolling(12).std()
for each month-end T in M:
    vrow = vol12[T] with 0→NaN, dropna
    if vrow empty: w[BIL] = 1.0; continue
    w = (1/vrow) / sum(1/vrow)                        # risk parity
    for each fund a with weight w[a]:
        if sma10[a,T] valid and M[a,T] < sma10[a,T]:
            w[BIL] += w[a]; w[a] = 0                  # trend filter → cash
        else: hold w[a]
    assert sum(w) == 1.0 (tol 1e-10)
ffill monthly rows onto daily index from valid start date
returns: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)   # t+1 execution
```

## 14. Known code quirks / bugs (as-is behavior)

1. **Stale figures in the docstring's WHEN IT WORKS section** (see
   §11): 3.25%/0.55/−10.0% to 2026-10-08 is superseded by the SOURCE
   block's 3.69%/0.62/−9.94% to 2026-10-12. A builder must not treat
   the older print as the validation baseline.
2. **Partial-vol months silently drop assets:** a fund with NaN
   12-month vol is excluded from the risk-parity normalization (weight
   0) rather than triggering a cash move — only the all-NaN case goes
   100% to cash.
3. **The monthly weight sanity check covers warmup rows too** (all
   rows must sum to 1.0, including all-cash warmup rows) — stricter
   than the sibling strategies that emit zero rows in warmup.
