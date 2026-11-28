# Implementation Spec — LAA2: Lethargic Asset Allocation (Keller 2019/2020)

**File:** `strategy_laa2.py` (class `LethargicAssetAllocation`)
**Source:** Wouter J. Keller (2019/2020), "Growth-Trend Timing and 60-40
Variations: Lethargic Asset Allocation" (SSRN abstract=3498092).
**Replication status:** verified replication. Canonical universes are the
MUTUAL-FUND universes from `universe8.LAA` (VFINX/NAESX/VUSTX/VFISX for the
GT variants) per Maulin's 2026-10-15 decision (ticket #67); the interface
was standardized to MODE_REGISTRY + from_registry on 2026-10-17 (logic,
thresholds, universes unchanged). The bespoke runner block
(`"LAA {label}"` rows in run_all_strategies.py) remains the production path;
MODE_REGISTRY provides the standard interface with identical universes.
**Spec scope:** all 6 modes in `LAA2_MODE_REGISTRY` (= `MODE_REGISTRY`),
plus the extended-window modes `classic_laa_ext` / `gtpp_ext` (Nov 24,
2026; same rules/universes, per-mode panel — see §7).

## 1. Modes

| Mode | Risky assets | Safe asset | Allocation rule |
|---|---|---|---|
| `classic_laa` | QQQ, IWD, GLD, IEF | SHY | 25% IWD / 25% GLD / 25% IEF always; 25% QQQ when offensive, 25% safe when defensive |
| `paper` | VFINX, NAESX, VUSTX | VFISX | Each risky asset above its own 10m SMA → equal weight among passing; else 100% safe |
| `gt` | VFINX, NAESX, VUSTX | VFISX | Offensive: risky equal-weight; defensive: 100% safe |
| `gt60` | VFINX, NAESX, VUSTX | VFISX | Offensive: 60% risky EW / 40% safe; defensive: 100% safe |
| `gtpp` | VFINX, SCGDX, VUSTX, VFISX | VFISX | Permanent-portfolio mix (see §2 quirk); defensive: 100% safe |
| `gtdual` | VFINX, NAESX, VUSTX | VFISX | Offensive: top-1 by 12m momentum (positive only) at 100%; defensive: 100% safe |
| `classic_laa_ext` | QQQ, IWD, GLD, IEF | SHY | Identical to `classic_laa`; panel scoped to the mode's own universe (no SHV/IAU) → first weight 2005-11-30 |
| `gtpp_ext` | VFINX, SCGDX, VUSTX, VFISX | VFISX | Identical to `gtpp`; panel scoped to the mode's own universe (no SHV/IAU) → first weight 2005-11-30 |

(Universes verified against `universe8.LAA` on 2026-10-18.)

## 2. Universe (exact tickers and roles)

**Ticker-role convention deviation:** `LAA2_MODE_REGISTRY` entries do NOT
carry a `"tickers"` dict. Roles are carried as three separate fields:

- `"risky_assets"`: list (from `universe8.LAA` "risky"/"offensive")
- `"safe_asset"`: string (from `universe8.LAA` "defensive", first element)
- `"pp_weights"`: dict or None (from `universe8.LAA` "pp"/"pp_weights" —
  **None for every current mode**; no universe8 LAA entry defines "pp")

**⚠ gtpp quirk (flagged for reviewer):** because `pp_weights` is None for
`gtpp`, `__init__` substitutes the ETF default
`{"QQQ": 0.25, "IWD": 0.25, "GLD": 0.25, "IEF": 0.25}`. Combined with the
`_prepare_prices` proxy fallback (QQQ→VFINX, IWD→VFINX, GLD→SCGDX, IEF→VUSTX),
the gtpp mode effectively holds **25% VFINX + 25% VFINX + 25% SCGDX +
25% VUSTX = 50% VFINX**, not a mutual-fund permanent portfolio. The bespoke
runner block passes the same None → identical behavior on both paths, but
the mode labeled "GT Permanent Portfolio" does not implement a clean PP on
the #67 mutual-fund universe. Likely unintended; needs Maulin's call.

**ETF proxy fallback** (`_prepare_prices`): if QQQ/IWD/GLD/IEF/SHY/SPY are
absent from the price panel they are synthesized from mutual-fund/ticker
alternatives — QQQ→VFINX/SPY, IWD→VFINX/SPY, GLD→SCGDX/IAU, IEF→VUSTX/TLT,
SHY→VFISX/SHV, SPY→VFINX. The signal universe additionally always includes
[QQQ, IWD, GLD, IEF, SHY, SPY] for the classic_laa sleeve logic.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. `_prepare_prices` sorts, dedupes,
  applies proxy fallbacks, then trims to the latest first-valid date across
  the mode's universe and ffill's.
- **UNRATE (FRED):** supplied by the runner as `ue_rate`. The strategy
  **shifts it 1 month** before use (publication-lag / lookahead-bias fix).
  If `ue_rate` is None, the recession gate is never triggered
  (`recession = False` everywhere).
- **Signal calendar:** monthly on `month_end(..., "last")`, ffill'd. Signal
  month-end labels are then **relabeled to the last trading day** of each
  calendar month (signal dates must be real trading days).

## 4. Signal computation (per month-end T; only for T ≥ the 12th month-end)

Defensive gate (all modes except `paper`):
- `recession(T)` = UE(T−1) > 12-month rolling mean of UE(T−1) (1-month publication lag).
- `bear(T)` = SPY(T) < 10-month SMA of SPY(T) (SPY synthesized from VFINX
  if absent).
- `is_defensive(T)` = recession(T) AND bear(T). Classic LAA's "GT timing":
  UE in uptrend AND SPY below its 10m SMA → swap the QQQ sleeve to SHY.

Per-mode allocation (from §1 table):
- `classic_laa`: 25% IWD + 25% GLD + 25% IEF permanent; defensive → +25%
  `safe_asset` (falls back to SHY if the safe asset is not in the frame);
  offensive → +25% QQQ.
- `paper`: for each risky asset, `C(T) > 10m SMA(T)` → equal weight among
  the passing assets; none passing → 100% safe.
- `gt`: offensive → 1/N across risky; defensive → 100% safe.
- `gt60`: offensive → 60% across risky EW + 40% safe; defensive → 100% safe.
- `gtpp`: offensive → `pp_weights` (see §2 quirk); defensive → 100% safe.
- `gtdual`: offensive → top-1 (`dual_top_n = 1`) risky asset by 12-month
  momentum (`pct_change(12)`) among those with positive momentum at 100%;
  none positive → 100% safe.

Month-ends with zero total weight (the first 12, warmup) are dropped:
`B[B.sum(axis=1) > 0]`.

## 5. Position sizing

As computed in §4; weights sum to 1.0 on every emitted signal date (0.25 × 4
in classic_laa; equal-weight among N in paper/gt; 60/40 in gt60; pp mix in
gtpp; 100% single name or safe in gtdual). The `run()` column-intersection
guard raises `KeyError` if none of the target assets exist in the price
panel (fail loudly).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Defensive gate | Strict `>` for both UE-vs-12m-mean and SPY-vs-10m-SMA; exactly equal is not defensive |
| `paper` SMA test | Strict `C(T) > SMA10(T)`; equal does not pass |
| gtdual top-1 ties | `sort_values(ascending=False).head(1)` — pandas stable sort; first index wins |
| classic_laa safe fallback | `safe_asset` if present in the frame, else SHY |

## 7. Warmup, validity, and start of track record

- The first 12 month-ends of the prepared panel are skipped
  (`prices_m.index[12:]`) — panel-relative warmup covering the 12-month
  momentum lookback, the 10-month SMA, and the 12-month UE rolling mean.
- `_prepare_prices` internally trims the panel to the mode universe's own
  first-valid date (max `idxmax` across the universe), so the strategy is
  self-contained with respect to its own universe start.
- **Panel contract (Oct 18, 2026):** the strategy does NOT override
  `Algo.prepare_panel` — the runner's default contract applies (trim to the
  common valid period of the full runner panel). The 12-month warmup is
  panel-relative and every signal's lookback window (≤ 12 month-ends) is
  fully inside the trimmed panel from the 12th month-end on, so emitted
  signals are unaffected by pre-trimming (verified by construction).
  The track-record start moves with the runner's trim date, but no signal
  value changes.
- **Extended-window modes (Nov 24, 2026):** `classic_laa_ext` /
  `gtpp_ext` declare `PANEL_UNIVERSE` (set in `from_registry`) = the
  mode's own `_prepare_prices` universe, so the runner panel is scoped to
  the tickers the mode actually uses. The module panel's SHV (first valid
  2007-01-11, never held — only a SHY fallback) and IAU (2005-01-28,
  never held — only a GLD fallback) stop binding the start; the binder
  becomes GLD (2004-11-18) and the first weight is 2005-11-30. Signals
  are trailing-only, so post-2008 weights are bit-identical to the
  originals (verified: max |Δw| = 0.00 on 4,908 overlap days).
- **UE-leg fix (Nov 24, 2026; audit §7 defect 1):** the generic runner
  path passed `ue_rate` only to `RiskAdjustedAllocation` / `BondUI1`, so
  the registry rows ran with `ue_rate=None` and the defensive leg never
  fired (attempt-37 classic/gtpp 9.50%/−28.23%, bit-identical). The fix
  has two parts, both required: (1) `run_all_strategies.py` now passes
  `ue_rate` to `LethargicAssetAllocation` too; (2) this class stores it
  (`__init__` `ue_rate` → `self.ue_rate`) and `run()` falls back to the
  stored series when no `ue_rate` argument is given — the generic path
  calls `run(sub)` with no argument, so the runner one-liner alone does
  nothing (verified: without part 2 the registry rows stay 9.50%). With
  the fix, registry classic = 9.25%/−19.41%, gtpp = 9.08%/−19.41%
  (2008-01-31 → 2026-11-23). The bespoke runner block passes `ue_rate`
  explicitly and is unchanged.

## 8. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly. Weights are recomputed every month-end
  (all sleeves, every month).
- **Signal → execution (Convention A):** `B_d[t]` = target weights decided
  at close t; the runner/consumer applies the single execution shift
  `B.shift(1)` (the bespoke runner block uses `(res.B.shift(1) * ...)`).
  The strategy does not pre-shift.
- **Between signals:** monthly targets are forward-filled daily and held
  constant. No intra-month trading.

## 9. Costs

No explicit cost model. Results are gross of transaction costs and fees.

## 10. Worked example (mode `gt`, month-end T)

UE(T−1) = 4.1%, 12m mean of UE = 3.9% → recession True. SPY(T) = 520,
10m SMA = 540 → bear True → defensive → 100% VFISX for the next month.
If instead SPY(T) = 560 (above SMA) → offensive → 1/3 VFINX + 1/3 NAESX +
1/3 VUSTX. Mode `classic_laa` in the same defensive month: 25% IWD + 25%
GLD + 25% IEF + 25% VFISX (safe_asset).

## 11. Reference results (for validation, not for fitting)

From the file's SOURCE block (Oct 8, 2026 validation):

- `classic_laa` ("LAA Classic Keller LAA"): **9.84% CAGR / 0.969 Sharpe /
  −19.41% MaxDD** (2008-06-02 → 2026-10-08), vs SPY B&H 11.85% / 0.60 /
  −50.7% and SPY-200D 9.79% / 0.78 / −24.4% on the same window. No paper
  figure on file.

**Nov 24, 2026 — UE-leg fix + extended windows** (runner-path proofs on
the 2026-11-23 panel; see §7):

- Registry originals with the UE leg live: `classic_laa` **9.25% /
  0.93 / −19.41%**, `gtpp` **9.08% / 0.98 / −19.41%**
  (2008-01-31 → 2026-11-23). Attempt-37 (dead UE) was 9.50% / 0.87 /
  −28.23% for both — the MaxDD move −28.23% → −19.41% is the bug fix,
  not tuning.
- Extended windows (with UE): `classic_laa_ext` **9.88% / 1.00 /
  −19.41%**, `gtpp_ext` **9.68% / 1.04 / −19.41%**
  (2005-11-30 → 2026-11-23).

**STALE — re-run before quoting:** the Oct 8 figures predate the Oct 18
panel-contract resolution (§7). §7 argues signals are unaffected, but the
figures have not been regenerated on the new path. Note the trailing
buy-and-hold on CAGR is not a negative here (Sharpe 0.97 vs 0.60, MaxDD
−19.4% vs −50.7%).

## 12. Known deviations from the source

1. **1-month UE publication lag** — lookahead-bias fix; not in the paper.
2. **ETF proxy fallback** for missing sleeves — implementation detail.
3. **gtpp pp_weights fallback** — see §2 quirk (flagged).
4. The strategy file's ALGORITHM INTUITION/WHEN-IT-DOESN'T docstring sections
   describe a generic momentum-ranking strategy and do not match this file's
   actual sleeve-swap logic — the docstring needs review (stale text from an
   earlier version).

## 13. Pseudocode

```
INPUT: daily adjusted closes P for the mode universe; monthly UNRATE U (may be None)
S = _prepare_prices(P): sort/dedupe, proxy-fill missing QQQ/IWD/GLD/IEF/SHY/SPY,
    intersect to mode universe, trim to latest first-valid date, ffill
Pm = month-end closes of S (last trading day), ffill'd; relabel index to trading-day month-ends
U1 = U shifted 1 month; Um = month-end resample, ffill, reindexed to Pm index, ffill
recession = Um > rolling12(U1).mean()     # False everywhere if U is None
bear = SPY < rolling10(SPY).mean()        # SPY or VFINX
defensive = recession & bear
for T in Pm.index[12:]:                   # first 12 month-ends: warmup
    if mode == classic_laa: w = {IWD:.25, GLD:.25, IEF:.25} + ({safe:.25} if defensive else {QQQ:.25})
    elif mode == paper: passing = {a in risky: C(a,T) > SMA10(a,T)}; w = EW(passing) or {safe:1}
    elif defensive: w = {safe: 1.0}
    else:
        gt:     w = EW(risky)
        gt60:   w = {risky: .60/N each, safe: .40}
        gtpp:   w = pp_weights            # §2 quirk when None
        gtdual: w = {top1 of risky by 12m momentum if >0: 1.0} or {safe: 1.0}
    drop zero-sum rows
B_d = B_m reindexed to daily S index, ffill (Convention A — consumer applies B.shift(1))
portfolio daily return: r(d) = Σ_i B_i(d-1) × (X_i(d) - 1), X = pct_change gross returns
```

## `_ext_gcf` mode (low-drawdown extension, Nov 25, 2026)

`classic_laa_ext_gcf`: same classic-LAA rules; the gold leg is a
CHAIN-LINKED series — GC=F (COMEX gold futures) returns before GLD's
first valid date (seam 2004-11-18), GLD returns after it; post-seam
levels equal GLD exactly. Built by `_splice_gold_prices()` in `run()`
before `_prepare_prices`; every hardcoded "GLD" in `_prepare_prices` /
`_compute_weights` (classic branch) reads the `gold_ticker` parameter
(default "GLD"; the `_ext` registry entry sets "GOLD"). The mode holds
a futures contract, not bullion, before the seam — roll/contract
difference disclosed; the `_gcf` tier label marks it. Deliberately NO
PANEL_UNIVERSE (the runner row trim must not bind on GLD; the splice
legs reach `run()` via source-scan tickers).

| Mode | New start | CAGR / Sharpe / MaxDD-d / MaxDD-m | Overlap vs original |
|---|---|---|---|
| `classic_laa_ext_gcf` | 2003-07-31 | 10.15% / 1.050 / -19.41% / -18.60% | digit-exact (dCAGR -0.00pp, max\|dret\| 4.4e-16, 0 diff days) — PASS |

Window end 2026-11-23. CORRECTION to the audit's predicted start
2001-05-31: measured 2003-07-31 — IEF/SHY (first valid 2002-07-30)
bind, not IWD (2000-05-26); no swap invented. Figures standalone,
runner-equivalent panel, canonical `compute_stats`; runner-trial verified
(combined merge trial, Nov 25-26, 2026: 482 ran, 0 omitted). Runner wiring:
this mode runs via the bespoke block in `run_all_strategies.py` (label
"LAA Classic Keller LAA_ext_gcf"); removed from MODES on merge
(Nov 25, 2026) so the generic path cannot duplicate the row.
