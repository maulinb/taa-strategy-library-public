# Implementation Spec — Accelerated Dual Momentum (ADM6, Steve Hanley)

**File:** `strategy_adm6.py` (class `AcceleratedDualMomentum`)
**Source:** Steve Hanley / Engineered Portfolio (2018), "Accelerating Dual Momentum"; local PDF `docs/literature/priority/allocatesmartly-accelerating-dual-momentum.pdf`.
**Replication status:** verified replication of the original ADM logic (Hanley's SPY vs VINEX version). Note the header's caveat: Antonacci publicly criticized the strategy as data-mined.
**Spec scope:** both registry modes of `strategy_adm6.py`.

## 1. Modes

| Mode | us_equity | international | Safe asset | Dynamic bond? | Bond universe (dynamic only) |
|---|---|---|---|---|---|
| `classic` | SPY | VINEX | VUSTX | No | — |
| `dynamic_bond` | SPY | VINEX | VUSTX (fallback) | Yes | VFISX, SHY, IEF, VUSTX |

`dynamic_bond` (Oct 11, 2026, at the user's request): in defensive months the bond sleeve goes to the highest 6-month-momentum name among VFISX/SHY/IEF/VUSTX instead of fixed VUSTX — intended to avoid long-bond drawdowns like 2022. All other logic identical between modes.

Plus 1 labeled low-drawdown extension mode (Nov 25, 2026; audit §3) —
NEW mode only, originals untouched:

| Mode | Proxy chain | Seam | Label |
|---|---|---|---|
| `dynamic_bond_ext` | SHY ← VFISX, IEF ← VFITX | 2002-07-30 | SPLICE (same Treasury buckets) |

Same parameters as `dynamic_bond`. The `_ext` mode is NOT auto-twinned
with `_sahm` — it is added after the Sahm loop in the file. Measured
overlap costs (audit §3.2): VFISX vs SHY +0.18pp/yr, VFITX vs IEF
−0.30pp/yr (2002–2026). Earliest track start 1997-06-02
(runner-verified §11a).

## 2. Universe (exact tickers and roles)

**classic:** SPY (US equity), VINEX (international; Vanguard International Explorer mutual fund), VUSTX (safe asset; Vanguard Long-Term Treasury mutual fund).
**dynamic_bond:** same + the bond-selection universe VFISX, SHY, IEF, VUSTX.
All traded universe (dynamic): `SPY, VINEX, VUSTX, VFISX, SHY, IEF`. If us_equity, international, or safe_asset is missing from the input panel, the class returns an **empty** `AlgoResult` with a printed error (strict mode; note: silent-empty, not an exception — see §6).

## 3. Data inputs & point-in-time timing

- **Prices:** daily total-return closes.
- **Signal calendar:** `resample("ME").last()` on the cleaned daily panel — NOTE: this is `resample("ME")` month-end, which can land on a non-trading day and differs from the "last observed trading day" convention used by most other strategies (§6).
- **No external inputs.**
- **Pre-trim:** `run()` calls `strip_until_all_tickers_valid(S)` first (no-op under the runner's default panel contract); `run_monthly`/`run_daily_direct` repeat the strip themselves.

## 4. Signal computation (per signal date T = resample("ME") month-end)

Let P_i(T) be the resampled month-end close.

**Momentum score** (A1): mom_i(T) = r1_i(T) + r3_i(T) + r6_i(T) — the SUM (not average) of the 1/3/6-month simple total returns. Scaling does not affect any comparison, so it is behaviorally identical to the averaged form.

Decision (vectorized, in code order):
1. `both_negative` = (mom_SPY < 0) & (mom_VINEX < 0) → hold the safe/defensive asset.
2. `choose_us` = (mom_SPY >= mom_VINEX) & ~both_negative → hold SPY.
3. `choose_int` = (mom_VINEX > mom_SPY) & ~both_negative → hold VINEX.

**Bond selection (dynamic_bond only):** on `both_negative` months, defensive bond = `idxmax` of 6-month simple returns across VFISX/SHY/IEF/VUSTX (`prices_m[avail].pct_change(6).idxmax(axis=1)`). If none of the bond universe is present, or the winning value is NaN, falls back to VUSTX.

**Warmup semantics:** `mom` rows with any NaN simply fail every boolean mask (comparisons with NaN are False), so early months get **zero weights** — no explicit warmup gate; the track record starts at the first month with all-finite momentum. mom needs 7 valid month-ends (r6 needs 7 closes).

## 5. Portfolio construction

Single-asset 100% per month: the chosen ticker gets 1.0, all others 0.0. `B_m` columns = `[us_equity, international, safe_asset]` (+ bond universe in dynamic mode). Monthly weights are expanded to daily by forward-fill onto the cleaned daily index (`B_m.reindex(S_clean.index, method="ffill")`); daily gross returns `X_d = S_clean / S_clean.shift(1)`, first row filled 1.0.

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| mom_SPY == mom_VINEX (both ≥ 0) | `choose_us` uses `>=` → SPY wins ties |
| mom exactly 0.0 | `< 0` is strict → 0.0 is NOT "negative"; equity still chosen |
| Dynamic-bond 6m tie | `idxmax` first-maximum in bond_universe order (VFISX, SHY, IEF, VUSTX) |
| Month-end convention | `resample("ME").last()` — can differ from last-trading-day by construction |
| Missing required ticker | Prints error, returns EMPTY AlgoResult (no exception) — runner treats as failed mode |
| Early/warmup months | Zero weights (NaN comparisons are False); track record starts at first non-zero month |

## 7. Gates/filters

The `both_negative` absolute-momentum gate (both equity momenta < 0 → defensive) is the only filter. No volatility, regime, or drawdown gates.

## 8. Warmup, validity, and start of track record

- **Warmup:** 7 month-ends (r6 needs 7 closes); `min_history_months=6` in the constructor is nominal — the effective warmup comes from NaN propagation. Early months emit zero weights.
- **Valid start:** the first month with all-finite momentum for SPY/VINEX (+ 6m for the dynamic bond universe when applicable). In the reference data: 2003-01-31 for both modes (binding on VINEX).
- **Execution:** monthly weights are applied at daily granularity by forward-fill; pool/convention note — this class does NOT internal-shift; the runner's `B.shift(1)` (Convention A) applies the one-day lag.
- **Panel contract:** DEFAULT — runner pre-trims to the common valid period; benign because the strategy self-trims again in `run()`/`run_daily_direct` and its momentum is computed only on the trimmed panel. No override needed.

## 9. Rebalance schedule & execution timing

- **Frequency:** monthly; the full 100% is rebalanced every signal month (always a single position when live).
- **Execution:** Convention A — monthly weight frame expanded to daily; the runner's one-day lag applies. Intra-month: weights held constant.
- **`run_monthly`** (legacy path): builds the same monthly weights but computes monthly gross returns directly (`X_m = prices_m.pct_change().add(1.0).fillna(1.0)`) — the runner uses `run_daily_direct` via `run()`.

## 10. Worked example

Month-end T: SPY mom = +4.0% (r1+r3+r6), VINEX mom = +6.5%.
both_negative = False; choose_int = (6.5 > 4.0) & True → hold VINEX 100% next month.

Alternate: SPY mom = −3.0%, VINEX mom = −1.0% → both_negative → classic: VUSTX 100%; dynamic_bond: whichever of VFISX/SHY/IEF/VUSTX has the highest 6m return (say IEF +2.1%) → IEF 100%.

## 11. Reference results (for validation, not for fitting)

Oct 17, 2026 full-library run (`data/final_summary_report.csv`, matched on `File = strategy_adm6.py`):
- `classic`: **16.56% CAGR / 1.18 Sharpe / −33.13% MaxDD** (2003-01-31 → 2026-10-16).
- `dynamic_bond`: **15.98% CAGR / 1.21 Sharpe / −21.19% MaxDD** (2003-01-31 → 2026-10-16).
Dynamic bond gives up ~0.6pp CAGR for ~12pp less drawdown (docstring validation window 2003-02-04→2026-10-09).

### 11a. Extension modes (runner-trial verified Nov 25, 2026)

MaxDD is daily-basis unless stated; the monthly-basis figure follows in
parentheses. All figures total-return legs, window ends 2026-11-23.

- `dynamic_bond_ext`: **16.24% / 1.19 / −30.94% (−21.22% monthly)**
  (1997-06-02 → 2026-11-23). Proxy chain SHY←VFISX, IEF←VFITX (SPLICE,
  seam 2002-07-30). Overlap window reproduces the original to the digit
  (max|equity-ratio − 1| ≈ 1e-15).

## 12. Known deviations

1. **Data-mining criticism:** Antonacci publicly criticized ADM as data-mined — documented in the header; implemented as published anyway.
2. **Month-end convention:** `resample("ME").last()` rather than last-observed-trading-day — can emit signals on calendar month-ends that are not trading days; a documented spec deviation from the library norm.
3. **dynamic_bond mode** (Oct 11, 2026, at the user's request): defensive-sleeve momentum selection is a library extension, not part of Hanley (2018).
4. **Sum vs average momentum:** implemented as r1+r3+r6 (sum); behaviorally identical to the averaged score for all comparisons.
5. **Execution timing:** monthly weights expanded to daily; the one-day execution lag is applied by the runner (Convention A), not baked into the monthly frame.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel (already trimmed to common valid period)
prices_m = resample("ME").last() of the cleaned daily panel      # NOTE: calendar month-end
mom = r1 + r3 + r6 for each ticker                              # sum of simple returns
for each month-end T in prices_m.index:
    mu, mi = mom_SPY(T), mom_VINEX(T)
    if mu < 0 and mi < 0:
        asset = VUSTX                                            # classic
        asset = argmax 6m-return among VFISX/SHY/IEF/VUSTX        # dynamic_bond (fallback VUSTX)
    elif mu >= mi:  asset = SPY
    else:           asset = VINEX
    # NaN momenta make every comparison False → zero weights (warmup)
    emit weight 1.0 on asset, 0.0 elsewhere for month T
B_d = monthly weights forward-filled to daily
runner applies one-day execution lag; daily return r(d) = Σ w(d−1)·(P(d)/P(d−1) − 1)
```
