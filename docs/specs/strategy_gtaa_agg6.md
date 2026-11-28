# Implementation Spec — Faber GTAA Aggressive 6

**File:** `strategy_gtaa_agg6.py` (class `FaberGTAAAgg6`)
**Source:** Meb Faber (2007), "A Quantitative Approach to Tactical Asset
Allocation" (SSRN 962461); the *Aggressive 6* variation as implemented by
PortfolioDB — local: `docs/literature/priority/faber-2007-quantitative-approach-tactical-asset-allocation.pdf`;
PortfolioDB card: https://www.portfoliodb.com/portfolios/global-tactical-asset-allocation-agg-6-meb-faber;
rule implementation: https://github.com/nick-m-hub/portfoliodb/blob/main/scripts/auto-returns/tactical/gtaa.py
**Replication status:** verified.
**Spec scope:** the single registry mode `gtaa_agg6`. Identical logic to
`strategy_gtaa_agg3.py` except `top_n=6` and the execution-shift convention
(see §8 — a real difference the reviewer must see).

## 1. Modes

| Mode | Top-N | Weight per slot |
|---|---|---|
| `gtaa_agg6` | 6 | 1/6 each |

Exactly one registry mode.

## 2. Universe (exact tickers and roles)

**Scored universe (13 assets):**
`IWD, MTUM, IWN, IWM, EFA, EEM, IEF, BWX, LQD, TLT, DBC, GLD, VNQ`
(identical to Agg 3).

**Cash role:** `BIL` — registry `tickers` dict is `{"cash": "BIL"}`.
Any selected asset failing the SMA filter is replaced by BIL at the same
1/6 slot.

Full investable set = 13 + BIL. Missing universe assets raise `ValueError`
in `compute_valid_start_date`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted; Yahoo `auto_adjust=True`).
- **Signal calendar:** month-ends via
  `px.dropna(how="all").groupby(index.to_period("M")).tail(1)` — the actual
  last trading day of each calendar month. (Functionally identical to Agg 3's
  `px[px.notna().any(axis=1)]` formulation.)
- **No lookahead:** all signals at month-end T use closes ≤ T.
- **Binding ticker:** MTUM (incepted Jun 2013); track record starts
  ~2014-07-31 in reference runs.

## 4. Signal computation (per signal month-end T)

Identical to Agg 3 except N=6:

**Step 1 — composite momentum score:**

S_i(T) = (R_i(1) + R_i(3) + R_i(6) + R_i(12)) / 4,
R_i(n) = P_i(T)/P_i(T−n) − 1. NaN if any leg is missing/zero-base.

**Step 2 — ranking:** top 6 by S_i(T), descending; ties via pandas
`sort_values` order (not pinned — same caveat as Agg 3, §12).

**Step 3 — SMA filter:** each pick must satisfy
P_i(T) ≥ 10-month SMA of month-end closes (signal month included); on
failure or insufficient history the 1/6 slot goes to BIL.

## 5. Portfolio construction

Six slots at 1/6 each → selected asset or BIL. Monthly weight sums are
asserted to 1.0 (hard `RuntimeError`, 1e-10). Months with fewer than 6
scoreable assets emit zero rows (dropped).

## 6. Tie-breaking and comparison-edge summary (normative)

Same as Agg 3: `>=` on the SMA filter; missing legs drop the asset from
the ranking; ranking ties unpinned.

## 7. Warmup, validity, and start of track record

- `need = max(12, 10) = 12`; first live month-end is the 13th
  (`me.index[12]`), matching `compute_valid_start_date`.
- `run()` calls `strip_until_all_tickers_valid(S)`; with the default panel
  contract (§10) the daily track record starts at the first all-valid date
  with a live signal (2014-07-31 in reference runs).

## 8. Rebalance schedule and execution timing

- **Monthly rebalance**, full rebalance each signal month.
- ⚠️ **Execution-shift convention differs from Agg 3:** this file applies
  its OWN internal shift —
  `B_d = monthly_weights.reindex(combined).ffill().shift(1).reindex(px.index)`
  — so the returned `B_d[t]` is already the position *effective* at t
  (decided at the prior close). Agg 3 (per 2026-10-15 #172, Convention A)
  returns decision-date weights and lets the runner apply the single lag.
  If the runner applies its standard execution lag on top of this file's
  internal shift, Agg 6 would double-lag by two trading days. This is a
  genuine inconsistency between the two sibling files; do not touch the
  code — the reviewer should decide which convention is canonical and
  whether the runner double-applies the shift for this strategy.

## 9. Costs

No transaction costs, slippage, or management fees modeled (gross returns;
library convention).

## 10. Panel contract

`FaberGTAAAgg6` does **not** override `Algo.prepare_panel` — **default
contract** (runner trims to the common valid period). `run()` additionally
calls `strip_until_all_tickers_valid(S)`. Signals need only
concurrently-valid data; pre-trim is harmless.

## 11. Reference results (for validation, not for fitting)

- Ours: **7.50% CAGR / 0.69 Sharpe / −18.8% MaxDD**
  (2014-07-31 → 2026-10-08).
- PortfolioDB card: 11.52% CAGR / 0.68 Sharpe / −23.61% MaxDD (47 years).
- 1Y (Aug 2026): ours +35.4% vs published +33.5%.
- Also: `data/portfoliodb_replication.csv`.

## 12. Known deviations from the source / code quirks

1. **None vs PortfolioDB** per the docstring ("exact per PortfolioDB
   gtaa.py").
2. **Same unpinned ranking-tie and `>=` SMA caveats as Agg 3** (§12 there).
3. **Execution convention vs Agg 3** — see §8. The internal `.shift(1)`
   here predates the 2026-10-15 Convention-A fix (#172) applied to Agg 3.
   Reference results were generated with this internal shift.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 14 tickers (default-trimmed, §10)
M = actual last trading day of each calendar month in P
need = 12
for i, T in enumerate(M):
    if i < need:  emit zero row; continue
    S[a] = mean(P[a](T)/P[a](T-n) - 1 for n in (1,3,6,12)) for each asset a
    scores = drop NaN; if fewer than 6 remain:  emit zero row; continue
    top6 = 6 assets with largest S (descending)
    for a in top6:
        dest = a if P[a](T) >= SMA10[a](T) else BIL      # SMA incl. signal month
        w_row[dest] += 1/6
    assert sum(w_row) == 1.0
    emit w_row for signal date T
# NOTE: this file applies its own .shift(1) after forward-fill (§8);
#       B_d[t] is the position effective at t, not the decision at t.
portfolio daily return: r(d) = Σ_i w_i(d) × (P_i(d)/P_i(d-1) − 1) on the returned B
```
