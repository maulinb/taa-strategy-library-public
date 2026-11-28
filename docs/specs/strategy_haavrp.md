# Implementation Spec — HAA Gold + VRP Early Entry

**File:** `strategy_haavrp.py` (class `HAAGoldVRP(HAAGold)`)
**Source:** Original combination (Oct 2026) — HAA Gold defensive logic
(BestFolio Sep 2026 variant of Keller & Keuning 2023) + variance-risk-
premium early-entry overlay (Bollerslev, Tauchen & Zhou 2009, *RFS* — VRP
predicts returns). No external publication; the 50%-early-entry
construction is the library's own.
**Replication status:** original research — no external figure to validate
against. Audit (2026-10-12): VIX taken from the price panel's `^VIX`
column (same Yahoo data as the old live download, reproducible from local
cache); live `yf.download` is only a fallback; byte-identical backtest vs
the download path (16.1192% / 1.3866 / −15.637%).
**Spec scope:** two registry modes: `haa_vrp` and the extended-window
proxy `haa_vrp_ext` (Nov 24, 2026; HAA Gold GLD base — see §1). The class overrides
`_compute_monthly_weights` (note: NOT `_compute_monthly_weights_haa`) and
`run_daily_direct`; the VRP override is layered on top of the inherited
HAA-Gold monthly weights.

## 1. Modes

| Mode | Base rule | Overlay |
|---|---|---|
| `haa_vrp` | HAA Gold (`haa_gold_standard`): TIP canary, top-4 of 10 by 13612U, best-of-IEF/BIL defense | When HAA would go 100% defensive AND VRP > trailing-252d 80th percentile → hold 50% SPY / 50% defensive pick instead |
| `haa_vrp_ext` | HAA Gold (`haa_gold_standard_ext`): same rule, GLD for GLDM | Same VRP overlay as `haa_vrp` |

Exactly one registry mode.

**Extended mode `haa_vrp_ext` (Nov 24, 2026, defensive-extension
program, pushed to the honest limit per Maulin's Nov 24 amendment):**
identical rules on the HAA Gold pushed base (GLD for GLDM, EFA for VEA,
VFISX for BIL — the VFISX defensive-leg meaning change applies). The VRP
input is NOT the binder: `^VIX` runs from 1990 and the VRP needs ~273d
warmup, satisfied 15+ years before the proxied start — no earlier-VRP
reconstruction is needed. Binder becomes DBC (Feb 2006) → window starts
2007-02-28. RETURNS to the GFC set. The original mode is unchanged.
**MaxDD note:** the pushed MaxDD (−21.31%) is the full GFC peak-to-trough
(May 21, 2008 → Mar 9, 2009); the GLD-only version's −18.90% missed the
May–Jul 2008 leg (window started mid-decline). The VRP overlay's 50% SPY
early entries during the decline account for the gap vs pure HAA Gold on
the same window (−15.70%).

## 2. Universe (exact tickers and roles)

The registry entry's `tickers` dict:

- `early_equity` → `SPY` (the 50% early-entry leg on bottom signals)
- `cash` → `BIL` (fallback defensive holding)
- `vix` → `^VIX` (the VRP signal input)

Merged with the parent HAA-Gold role dict (`{**parent, **own}`). Held
assets: the HAA-Gold universe (SPY, QQQ, IWM, VEA, VWO, VNQ, DBC, IEF,
TLT, GLDM + IEF/BIL; TIP canary scored only). `PANEL_UNIVERSE` is the
parent's (investable + TIP) — ⚠️ **`^VIX` is NOT added to
`PANEL_UNIVERSE`** (unlike gold2x/simple2x, which add their execution
tickers). If the runner restricts the panel to `PANEL_UNIVERSE`, `^VIX`
will be absent and `_vrp_series` falls back to a **live
`yf.download("^VIX")` inside the signal path** — a network call in the
backtest. Reviewer: confirm the runner includes `^VIX` for this mode, or
add it to the universe (code change needed — not made here).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes for the HAA-Gold universe + `^VIX`.
- **VRP (daily, causal):**
  - `IV = VIX² / 10000`
  - `RV = rolling-21d variance of SPY log returns (min_periods=21) × 252`
  - `VRP = IV − RV` (same definition as `strategy_vrp.py` per the
    docstring; A1)
- **Bottom signal:** `VRP > trailing-252d 80th percentile of VRP`
  (`rolling(252, min_periods=252).quantile(0.80)`; percentile rule is the
  library's own construction — A1/A2).
- **Monthly evaluation:** both VRP and the threshold are sampled at
  month-ends (actual last trading day per calendar month); indexes are
  union-aligned and NaN comparisons → False (no signal).
- **VRP warmup:** ~273 trading days (21d RV + 252d quantile) before the
  signal can fire; before that, pure HAA-Gold behavior (A4).

## 4. Signal computation (per signal month-end T)

1. Compute base HAA-Gold monthly weights `B_base` (unchanged parent logic).
2. Evaluate the VRP bottom signal at T (`bottom_m[T]`).
3. For each month-end T with `bottom_m[T] == True`:
   - Skip if the base row already holds SPY (`row[SPY] > 1e-9` → skip).
   - Otherwise build the override row: **50% SPY** + the remaining 50%
     distributed pro-rata across whatever the base row held (the defensive
     pick), renormalized to sum to 1.0.
   - If the base row held nothing at all (warmup zero row — see §7
     edge case), the row normalizes to **100% SPY**.
4. Non-bottom months: base HAA-Gold weights unchanged.

⚠️ **Semantic note for the reviewer:** the code's skip condition is "no
SPY exposure" (`row.get(SPY) > 1e-9 → continue`), while the docstring
says "only override defensive months". These differ: on a *risk-on* month
where SPY did not make the top 4 (HAA holds other offensive assets, no
SPY), the override still fires — 50% SPY + 50% spread across the top-4
picks. The documented intent ("100% defensive → 50/50") is narrower than
the implemented condition ("no SPY held → 50/50"). Documented as-is; not
changed.

## 5. Portfolio construction / position sizing

- Non-bottom months: = HAA Gold (25% × top-4 or 100% defensive).
- Bottom months with no SPY exposure: 50% SPY + 50% of the base row's
  holdings (pro-rata, renormalized). The 50% level (`EARLY_SPY = 0.50`)
  is the library's own spec (A2).
- No leverage; weights ∈ [0, 1].

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Bottom signal | strict `VRP > 80th pct`; at equality → no signal |
| NaN VRP/threshold | `fillna(False)` → no signal (pure HAA Gold) |
| Base row holds SPY | override skipped (tolerance 1e-9) |
| Empty base row on bottom signal | renormalizes to 100% SPY (edge case, §7) |

## 7. Warmup, validity, and start of track record

- Base HAA-Gold warmup: 13 month-ends (`compute_valid_start_date`,
  inherited). VRP warmup: ~273 trading days before the bottom signal can
  fire. The two warmups are comparable (~12–13 months), so the edge case
  in §4 (bottom signal firing on a still-zero base row) has at most a
  ~1-month window; `run()` strips leading all-zero rows via
  `strip_until_all_tickers_valid(S)`.
- `run_daily_direct` (overridden here): computes monthly weights with the
  VRP override, then Convention-A daily forward-fill; no SMA filter.

## 8. Rebalance schedule and execution timing

- **Monthly** rebalance on the month-end calendar.
- **Convention A:** `B_d[t]` holds weights decided at close t; no internal
  shift; the runner applies the T+1 execution lag. Forward-filled between
  signals. (A3: month-end signals, next-month application, no lookahead.)

## 9. Costs

No transaction costs, slippage, or fees modeled (gross returns; library
convention).

## 10. Panel contract

`HAAGoldVRP` does **not** override `Algo.prepare_panel` — **default
contract**: runner trims the panel to the common valid period. The class's
`run()` calls `strip_until_all_tickers_valid(S)`. Signals need only
concurrently-valid data (13 trailing month-ends + trailing VRP windows),
so pre-trim is harmless. ⚠️ See §2 re: `^VIX` not being in
`PANEL_UNIVERSE` — the runner's per-mode panel restriction may force the
live-download fallback.

## 11. Reference results (for validation, not for fitting)

- Audit run (2026-10-12): **16.1192% CAGR / 1.3866 Sharpe / −15.637%
  MaxDD** — byte-identical between the panel-`^VIX` path and the old live-
  download path. (Window dates not recorded in the audit comment; compare
  against HAA Gold standalone in the full library report.)
- Extended mode `haa_vrp_ext` (runner path, re-verified Nov 24,
  2026): **11.45% CAGR / 0.90 Sharpe / −21.31% MaxDD**
  (2007-02-28 → 2026-11-23). Intermediates: GLD-only 12.14% / 0.98 /
  −18.90% (2008-07-31 → 2026-11-23); EFA-only 11.65% / 0.94 / −18.90%
  (2008-05-30 → 2026-11-23). The pushed MaxDD is the full GFC
  peak-to-trough (May 21, 2008 → Mar 9, 2009); see §1 MaxDD note.
  Original mode re-run on the same panel: 14.73% / 1.15 / −18.90%
  (2019-06-28 → 2026-11-23; CAGR drift vs attempt-37's 14.34% is panel
  vintage; MaxDD identical).
- Status: original research; validation = internal consistency, not an
  external replication.

## 12. Known deviations / construction choices (all labeled)

1. The VRP early-entry construction (80th percentile, 50% SPY) is the
   library's own combination, not from Bollerslev–Tauchen–Zhou (their
   paper only establishes that VRP predicts returns).
2. VRP definition (VIX²/10000 − 21d realized variance) shared with
   `strategy_vrp.py` per A1.
3. `run_daily_direct` uses bare `pct_change()` (no explicit
   `fill_method=None`) — under the py314 migration this should be checked
   against the pandas version's default (minor; behavior identical on
   NaN-free trimmed panels).
4. T+1 execution is the library-wide convention.

## 13. Pseudocode

```
INPUT: daily panel P (HAA-Gold universe + ^VIX if present, default-trimmed)
B_base = HAA-Gold monthly weights                       # strategy_haa_gold.md §13
vix = P[^VIX] if present else yf.download("^VIX")       # §2 caveat
vrp[d]   = (vix[d]^2/10000) - var(logret_SPY[d-21:d]) * 252
thr[d]   = 80th percentile of vrp over trailing 252d    # min_periods=252
bottom[T] = vrp_m[T] > thr_m[T]   (month-end samples, NaN -> False)
for each month-end T in B_base.index:
    if not bottom[T]:                       keep B_base row; continue
    row = B_base[T]
    if row[SPY] > 1e-9:                     keep B_base row; continue
    new[SPY] = 0.50
    new[other held cols] = 0.50 * row[col] / row[non-SPY sum]   # pro-rata
    new = new / new.sum()                    # defensive renormalize
    B[T] = new
# Convention A daily forward-fill; runner applies T+1 lag
```
