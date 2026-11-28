# Implementation Spec — Hybrid Asset Allocation (HAA)

**File:** `strategy_haa3.py` (class `HybridAssetAllocation`)
**Source:** Wouter J. Keller & Jan Willem Keuning (2023), "Dual and Canary
Momentum with Rising Yields/Inflation: Hybrid Asset Allocation"
(local: `13_HAA.pdf`). ETF form of the paper's HAA-Balanced G8 (paper shows
MF + ETF forms). Mutual-fund modes proxy the paper's mutual-fund universe.
**Replication status:** verified, with a caveat: the 2026-10-15 fix removed
an extra 1-day lag on the 200-day SMA emergency filter, so all figures
quoted before that date are superseded and need re-running (paper-map rows
8 and 176 carry that note).
**Spec scope:** all 10 registry modes — 5 base modes plus their 5
`<mode>_sahm` twins (ticket #78, 2026-10-15). The optional
`use_sma_filter` kwarg (200-day ^GSPC emergency filter) is documented in
§7/§8 but is not itself a registry mode.

## 1. Modes

| Mode | Offensive pool | Top-N | Defensive | Canary |
|---|---|---|---|---|
| `haa_standard` | SPY, IWM, VEA, VWO, VNQ, DBC, IEF, TLT (ETF G8) | 4 | BIL, IEF | TIP |
| `haa_balanced_g8t4` | VFINX, NAESX, VGTSX, VEIEX, VGSIX, PCRIX, VFITX, VUSTX (MF G8) | 4 | VFISX, VFITX | VIPSX |
| `haa_balanced_g9t4` | VFINX, QQQ, NAESX, VGTSX, VEIEX, VGSIX, PCRIX, VFITX, VUSTX (MF G9) | 4 | VFISX, VFITX | VIPSX |
| `haa_simple_spy` | VFINX | 1 | VFISX, VFITX | VIPSX |
| `haa_simple_qqq` | QQQ | 1 | VFISX, VFITX | VIPSX |
| `haa_standard_sahm` | = `haa_standard` + Sahm gate | 4 | BIL, IEF | TIP |
| `haa_balanced_g8t4_sahm` | = `haa_balanced_g8t4` + Sahm gate | 4 | VFISX, VFITX | VIPSX |
| `haa_balanced_g9t4_sahm` | = `haa_balanced_g9t4` + Sahm gate | 4 | VFISX, VFITX | VIPSX |
| `haa_simple_spy_sahm` | = `haa_simple_spy` + Sahm gate | 1 | VFISX, VFITX | VIPSX |
| `haa_simple_qqq_sahm` | = `haa_simple_qqq` + Sahm gate | 1 | VFISX, VFITX | VIPSX |

The `_sahm` twins are generated programmatically (`HAA_MODE_REGISTRY` loop)
and are identical to their base except `sahm_gate=True` (§7).

## 2. Universe (exact tickers and roles)

All registry entries share one role dict `_TICKERS`:

- `canary_trend` → `^GSPC` — 200-day trend reference for the optional
  `use_sma_filter` emergency gate; included in the panel only when that
  filter is used.
- `cash_like_preferred` → `VFISX` — preferred cash-like fund.

Role resolution per mode:
- **canary_assets** (scored, NOT held — always listed in
  `non_investable_assets` and removed from `offensive_assets` /
  `defensive_assets` by the constructor): TIP (ETF mode) / VIPSX (MF
  modes).
- **defensive_assets** (held): `[BIL, IEF]` for `haa_standard`;
  `[VFISX, VFITX]` for the four MF modes.
- **cash_like_asset** (the fallback when no defensive asset has positive
  momentum): the preferred `VFISX` if present in `defensive_assets`,
  else `defensive_assets[0]`. Resolved values:
  - `haa_standard` → **BIL** (VFISX not in `[BIL, IEF]`)
  - MF modes → **VFISX**
  - (subclasses `HAAGold`/`HAASimple2x` pass their own explicit value —
    see their specs)

`self.PANEL_UNIVERSE` = investable + canary (per mode; `^GSPC` added only
when `use_sma_filter=True`). The runner restricts its panel to this mode's
tickers so another mode's later inception (e.g. VEA 2007) cannot truncate
this mode's history. Mutual-fund prices come from `data/fund-price-history.csv`
(`DATA_SOURCES` csv entry) with Yahoo fallback.

## 3. Data inputs and point-in-time timing

- **Prices:** daily total-return closes; month-ends = last daily row of
  each calendar month on the panel (`groupby(to_period("M")).tail(1)`).
- **Momentum:** 13612U on monthly closes —
  `(pct_change(1) + pct_change(3) + pct_change(6) + pct_change(12)) / 4`
  (equal-weighted; `_mom_13612U`). Needs 13 month-end closes (12 for the
  pct_change(12) + 1).
- **Sahm gate (twins only):** shared `data/sahm_gate.py`
  (`sahm_trigger_at`), computed on monthly UNRATE with a one-month
  release lag — see §7.
- **No lookahead:** every signal at month-end T uses month-end closes ≤ T.

## 4. Signal computation (per signal month-end T)

Let M12_i(T) = 13612U momentum of asset i at T (month-end closes ≤ T).

**Step 1 — defensive pick:**

D*(T) = argmax over defensive assets of M12 (NaN dropped); if the best
candidate's momentum is **not > 0** (≤ 0) or no defensive momentum is
available, D*(T) = cash_like_asset.

⚠️ **Deviation from the paper:** the code requires the defensive pick's
momentum to be strictly positive; the paper has no positivity condition
(documented in the file header).

**Step 2 — canary check:**

C(T) = min over canary assets of M12 (min of a single asset = itself).
`canary_bad = isna(C) or C ≤ 0`. NaN canary momentum counts as bad.

**Step 3 — Sahm gate (twins only):** if `sahm_gate` is set,
`canary_bad = canary_bad AND sahm_trigger(T)` — a bad canary alone keeps
the strategy risk-on unless the Sahm Rule confirms recession.

**Step 4 — allocation:**

- If `canary_bad` → **100% D\*(T)**.
- Else rank the offensive pool by M12 (descending, NaN dropped),
  take the top-N (`nlargest(top_offensive)`):
  - if empty (or `top_offensive ≤ 0`) → 100% D\*(T).
  - each top pick j gets slice `w_j = 1 / len(topX)` — note the denominator
    is the full top-N count, not the count of positive picks.
  - if pick j's M12 is NaN or ≤ 0 → its slice goes to D\*(T) instead.
  - else pick j holds w_j.

Weights sum to 1.0 on every month-end (hard `RuntimeError` at 1e-10).

## 5. Portfolio construction / position sizing

- Risk-on: equal-weight 1/N across the top-N offensive picks that have
  positive momentum; any non-positive pick's slice falls back to the
  defensive pick.
- Risk-off: 100% to the single defensive pick D\*(T).
- No leverage; weights ∈ [0, 1].

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Defensive pick ties | `idxmax` — first in defensive_assets order wins |
| Top-N ties | `nlargest` keep='first' — first in offensive_assets order wins |
| Breadth / canary | `C ≤ 0` is bad (at exactly 0 → defensive); NaN → defensive |
| Defensive positivity | strict `M12 > 0`; at 0 → cash_like_asset |
| Offensive pick | strict `M12 > 0`; at 0 or NaN → slice to D\* |

## 7. Sahm gate (the `_sahm` twins) and the optional SMA filter

**Sahm twins:** identical rule set except the canary-driven defensive
trigger is gated by the Sahm Rule recession indicator (shared module
`data/sahm_gate.py`; Sahm ≥ 0.5 on monthly UNRATE, one-month release lag).
The strategy goes defensive only when its own canary is bad **AND** the
Sahm Rule signals recession. Research note in the file
(`research/beargate_reentry/`, Oct 2026): +0.7pp to +3.7pp CAGR across 10
defensive algos, ~80% fewer false defensive months, at the cost of halved
crisis hit rate. Existing modes are untouched.

**Optional `use_sma_filter`** (constructor kwarg, not a registry mode):
an extra daily emergency gate — on any day where `^GSPC < 200-day SMA`
of daily closes, the whole portfolio is forced to 100% cash_like_asset.
Convention A (fixed 2026-10-15, #149): the filter decides at close t on
t's data; the runner applies the execution lag. `res.mode` becomes
`"<mode>_sma_True"` when used.

## 8. Warmup, validity, and start of track record

- `min_history_months=12` in `super().__init__`.
- `compute_valid_start_date` requires **13 valid monthly observations**
  for every offensive, defensive, and canary asset (raises `ValueError`
  below 13) and returns the max of the 13th month-ends.
  (The constructor prints a `DEBUG: FUND HISTORY CHECK` block on every
  run — harmless noise.)
- `run()` calls `strip_until_all_tickers_valid(S)`; combined with the
  default panel contract (§10), the daily track record starts at the first
  all-valid date with a live signal.

## 9. Rebalance schedule and execution timing

- **Monthly** rebalance on the month-end signal calendar.
- **Convention A (2026-10-15 #149):** `B_d[t]` holds the weights **decided
  at close t**; no internal shift. The runner applies the single execution
  lag (T+1 effective). Forward-filled constant between signals.

## 10. Costs

No transaction costs, slippage, or fees modeled (gross returns; library
convention).

## 11. Panel contract

`HybridAssetAllocation` does **not** override `Algo.prepare_panel` —
**default contract**: the runner trims the panel to the common valid period
(drop rows where ANY ticker is NaN), restricted per mode to
`self.PANEL_UNIVERSE`. `run()` additionally calls
`strip_until_all_tickers_valid(S)`. Signals need only concurrently-valid
data (13 trailing month-ends), so pre-trim is harmless.

## 12. Reference results (for validation, not for fitting)

- `haa_simple_spy` (no filter): **10.93% CAGR / 0.927 Sharpe / −19.14%
  MaxDD** (2008-06-02 → 2026-10-08) vs SPY B&H 11.85%/0.60/−50.7%,
  SPY-200D 9.79%/0.78/−24.4% (same window). No paper figure on file.
- `haa_standard` (ETF G8/T4): **10.72% CAGR / 1.22 Sharpe / −8.69% MaxDD**
  (2009-01-30 → 2026-10-09); blog sleeve ref 14.5%/1.34/−11.2%
  (1986→2026, proxy chains) — window-driven.
- ⚠️ Both figures above **predate the 2026-10-15 emergency-filter lag
  fix** and are superseded — need re-running (paper-map rows 8, 176).
- Sahm twins: research-stage, +0.7 to +3.7pp CAGR uplift claim in
  `research/beargate_reentry/` (Oct 2026).

## 13. Known deviations from the source

1. Defensive pick requires **strictly positive** momentum; the paper has no
   positivity condition (minor, documented).
2. ETF version of the paper's HAA-Balanced G8; canary is scored, not held.
3. MF modes use mutual-fund proxies (VFINX→SPY, NAESX→IWM, VGTSX→VEA,
   VEIEX→VWO, VGSIX→VNQ, PCRIX→DBC, VFITX→IEF, VUSTX→TLT) with VIPSX as
   the TIP-canary proxy.
4. Execution is T+1 (library-wide no-lookahead convention).
5. `_sahm` twins and `use_sma_filter` are library extensions, not in
   Keller & Keuning (2023).

## 14. Pseudocode

```
INPUT: daily panel P restricted to the mode's PANEL_UNIVERSE (default-trimmed, §10)
M = actual last trading day of each calendar month in P
M12[i](T) = (pct1+pct3+pct6+pct12)/4 on monthly closes of i   # needs 13 month-ends
for each signal month-end T in M:
    D* = argmax M12 over defensive assets (drop NaN);
         if none or best <= 0: D* = cash_like_asset
    C = min M12 over canary assets
    canary_bad = isna(C) or C <= 0
    if sahm_gate:  canary_bad = canary_bad and sahm_trigger(T)   # §7
    if canary_bad:              emit 100% D*; continue
    topX = top-N offensive by M12 (drop NaN)
    if empty:                   emit 100% D*; continue
    for j in topX:
        w_j = 1/len(topX)
        dest = j if M12[j] > 0 else D*
        w[dest] += w_j
    assert sum(w) == 1.0; emit w for T
# daily: forward-fill monthly weights; optional use_sma_filter forces
# 100% cash_like on days ^GSPC < its 200d SMA; runner applies T+1 lag
```
