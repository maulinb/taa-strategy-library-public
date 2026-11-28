# Implementation Spec — Faber GTAA Aggressive 3

**File:** `strategy_gtaa_agg3.py` (class `FaberGTAAAgg3`)
**Source:** Meb Faber (2007), "A Quantitative Approach to Tactical Asset
Allocation" (SSRN 962461); the *Aggressive 3* variation as implemented by
PortfolioDB — local: `docs/literature/priority/faber-2007-quantitative-approach-tactical-asset-allocation.pdf`;
PortfolioDB card: https://www.portfoliodb.com/portfolios/global-tactical-asset-allocation-agg-3-meb-faber;
rule implementation: https://github.com/nick-m-hub/portfoliodb/blob/main/scripts/auto-returns/tactical/gtaa.py
**Replication status:** verified.
**Spec scope:** the single registry mode `gtaa_agg3`. Distinct from
`strategy_gtaa4.py`'s `gtaa_top3_aggr` (2006 mutual-fund universe, different
ranking convention).

## 1. Modes

| Mode | Top-N | Weight per slot |
|---|---|---|
| `gtaa_agg3` | 3 | 1/3 each |

The file defines exactly one mode. (The sibling `strategy_gtaa_agg6.py` is
identical except `top_n=6`; the two files duplicate ~300 lines of logic.)

## 2. Universe (exact tickers and roles)

**Scored universe (13 assets):**
`IWD, MTUM, IWN, IWM, EFA, EEM, IEF, BWX, LQD, TLT, DBC, GLD, VNQ`
(as ordered in the registry).

**Cash role:** `BIL` (SPDR Bloomberg 1–3 Month T-Bill ETF) — the registry's
`tickers` dict is `{"cash": "BIL"}`. Any selected asset failing the SMA
filter is replaced by BIL at the same slot.

Full investable set = 13 + BIL. If any universe asset is missing from the
price panel, `compute_valid_start_date` raises `ValueError` (fail loudly).

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes (adjusted; Yahoo `auto_adjust=True`).
- **Signal calendar:** month-ends are computed as the last row of each
  calendar month on the daily panel (`groupby(index.to_period("M")).tail(1)`)
  — the actual last trading day of each calendar month, not `resample("ME")`.
- **No lookahead:** all signals at month-end T use closes ≤ T.
- **Binding ticker:** MTUM (incepted Jun 2013). Under the default panel
  contract (§10) the track record starts once 12 months of history exist
  for every asset (~2014-07-31 in reference runs).

## 4. Signal computation (per signal month-end T)

Let P_i(T) be the month-end close of asset i at T.

**Step 1 — composite momentum score:**

S_i(T) = (R_i(1) + R_i(3) + R_i(6) + R_i(12)) / 4

where R_i(n) = P_i(T) / P_i(T−n) − 1 (n-month simple total return of
month-end closes). If any of the four legs is NaN (or has a zero base),
S_i(T) is NaN and the asset is dropped from the ranking for that month
(`_composite_momentum`, dropna). Requires 12 trailing month-ends.

**Step 2 — ranking:** select the top 3 assets by S_i(T), descending.
Ties are broken by pandas `sort_values` order (not pinned — see §12).

**Step 3 — absolute-momentum filter:** for each selected asset, check the
10-month SMA of month-end closes *including the signal month*:

hold_i(T) = P_i(T) ≥ mean(P_i(T−9..T))

(`taa_common.signals._above_sma`; **note `>=`, not `>`** — at equality the
asset is held). If the 10-month window has insufficient history, the check
returns False (→ cash, defensive by default). A failed filter sends the
1/3 slot to BIL instead.

## 5. Portfolio construction

Each of the 3 slots gets weight 1/3, assigned to the selected asset or to
BIL if it fails the SMA filter. Weights sum to exactly 1.0 on every live
month-end (hard `RuntimeError` at 1e-10 tolerance if not). Months with
fewer than 3 scoreable assets emit a zero row (dropped from the monthly
series by the `B.sum > 1e-12` filter).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Top-3 ranking ties | pandas `sort_values(descending)` order — not explicitly pinned (see §12) |
| SMA filter | `P ≥ SMA10` holds the asset; at equality it is NOT sent to cash |
| Insufficient SMA history | Treated as below-SMA → cash (BIL) |
| Missing momentum leg | Asset dropped from that month's ranking |

## 7. Warmup, validity, and start of track record

- `need = max(max(mom_periods), sma_months) = max(12, 10) = 12`.
- Monthly signals start at the 13th month-end (`i < need: continue`);
  `compute_valid_start_date` returns `me.index[12]`.
- `run()` calls `strip_until_all_tickers_valid(S)`; combined with the
  default panel contract (§10), the daily track record starts at the first
  all-valid date with a live signal — 2014-07-31 in reference runs.

## 8. Rebalance schedule and execution timing

- **Monthly rebalance**, full rebalance every signal month.
- **Convention A (2026-10-15, #172):** `B_d[t]` holds the weights **decided
  at close t**; the code applies NO internal shift. The runner applies the
  single execution lag, so the month-end-T signal takes effect on the next
  trading day (T+1) — no lookahead.
- Between signals, target weights are forward-filled constant on daily rows.

## 9. Costs

No transaction costs, slippage, or management fees are modeled (gross
returns in `AlgoResult`; library convention). Monthly full rebalance would
incur turnover costs in live trading — not modeled.

## 10. Panel contract

`FaberGTAAAgg3` does **not** override `Algo.prepare_panel` — it uses the
**default contract**: the runner trims the panel to the common valid period
(drop any row where ANY ticker is NaN). The strategy additionally calls
`strip_until_all_tickers_valid(S)` in `run()`. Signals need only
concurrently-valid data, so pre-trim is harmless here.

## 11. Reference results (for validation, not for fitting)

- Ours: **7.37% CAGR / 0.55 Sharpe / −21.2% MaxDD**
  (2014-07-31 → 2026-10-08).
- PortfolioDB card: 12.77% CAGR / 0.67 Sharpe / −20.73% MaxDD (47 years).
- 1Y (Aug 2026): ours +23.5% vs published +27.6%; YTD (Aug): ours +7.7%
  vs published +8.5%.
- Also: `data/portfoliodb_replication.csv`.

## 12. Known deviations from the source / code quirks

1. **None vs PortfolioDB** — the docstring states "exact per PortfolioDB
   gtaa.py".
2. **Citation typo in the registry:** the `citation` string says "top 3 at
   1/6" — a copy-paste from the agg6 file; the code correctly uses 1/3
   (`w = 1.0 / self.top_n`). Cosmetic only.
3. **Tie-breaking unpinned:** ranking ties fall through to pandas
   `sort_values` ordering (quicksort is not stable), so exact ties could
   order nondeterministically. In practice exact float ties are rare; the
   PAA spec pins tie-breaks by universe order, but this file does not.
4. **SMA filter uses `>=`:** the prose says "below its 10M SMA → cash";
   at exact equality the asset is held.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the 14 tickers (default-trimmed, §10)
M = actual last trading day of each calendar month in P
need = 12
for i, T in enumerate(M):
    if i < need:  emit zero row; continue
    for each asset a in universe:
        S[a] = mean(P[a](T)/P[a](T-n) - 1 for n in (1,3,6,12))   # NaN if any leg missing
    scores = drop NaN; if fewer than 3 remain:  emit zero row; continue
    top3 = 3 assets with largest S (descending)
    w = 1/3 per slot
    for a in top3:
        dest = a if P[a](T) >= mean(P[a] over last 10 month-ends incl. T) else BIL
        w_row[dest] += 1/3
    assert sum(w_row) == 1.0
    emit w_row for signal date T
# Convention A: monthly weights forward-filled; runner applies the T+1 execution lag
portfolio daily return: r(d) = Σ_i w_i(d-1) × (P_i(d)/P_i(d-1) − 1)
```
