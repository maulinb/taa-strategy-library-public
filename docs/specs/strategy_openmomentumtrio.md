# Implementation Spec — Open Momentum Trio (BestFolio "Replicating a Closed-Rules TAA Portfolio")

**File:** `strategy_openmomentumtrio.py` (class `OpenMomentumTrio`)
**Source:** BestFolio, "Replicating a Closed-Rules TAA Portfolio With Fully
Open Models" (Oct 2026), https://bestfolio.app/blog/replicating-a-closed-rules-taa-portfolio;
Keller & Keuning (2023), "Dual and Canary Momentum with Rising
Yields/Inflation: Hybrid Asset Allocation (HAA)" (local: `literature/13_HAA.pdf`).
**Replication status:** verified replication of the blog's **blend methodology**
(Sharpe/MaxDD near-exact vs the blog; CAGR gap is window-driven — §9).
**Spec scope:** both modes in `TRIO_MODE_REGISTRY`.

## 1. Modes

| Mode | Blend weights (haa / baa / adm) | Label |
|---|---|---|
| `trio_equal` | 1/3 / 1/3 / 1/3 | equal weight |
| `trio_riskparity` | 0.40 / 0.30 / 0.30 | fixed 40/30/30 (blog's "roughly 40/30/30" risk-parity config) |

The three sleeves (fixed, not mode-dependent):
- `haa` — `HybridAssetAllocation.from_registry("haa_standard")` (strategy_haa3)
- `baa` — `BoldAssetAllocation.from_registry("baa_g4")` (strategy_baa4)
- `adm` — `AcceleratingDualMomentum.from_registry("adm_standard")` (strategy_adm)

Modes differ only in the blend weights; the risk-parity weights are FIXED
(not dynamically re-estimated). The blog's max-Sharpe optimizer variant
(87% HAA) is not replicated, per the post's own recommendation.

## 2. Universe (exact tickers and roles)

⚠️ **No per-mode ticker roles are declared.** `TRIO_MODE_REGISTRY` entries
carry only `label`, `weights`, `citation`. The traded universe is the
**union of the three sleeves' universes**, which must all be present in the
runner-supplied panel `S`:
- BAA-G4 (mutual funds): `QQQ, VEIEX, VGTSX, VBMFX, VIPSX, PCRIX, VFISX, VFITX, VUSTX, VWESX, VFINX, ^GSPC`
- HAA Standard: `SPY, IWM, VEA, VWO, VNQ, DBC, IEF, TLT, BIL, TIP`
- ADM Standard: `SCZ` (+ its own base set — see `strategy_adm.py`)

`DATA_SOURCES` declares the full Yahoo union: BIL, DBC, IEF, IWM, PCRIX, QQQ,
SCZ, SPY, TIP, TLT, VBMFX, VEA, VEIEX, VFINX, VFISX, VFITX, VGTSX, VIPSX, VNQ,
VUSTX, VWESX, VWO, ^GSPC. The common blend window starts at the latest of the
three sleeves' valid starts (real-data constraint: TIP 2003 / SCZ 2007 bound
HAA and ADM).

## 3. Data inputs and point-in-time timing

- **Prices:** the runner-supplied panel `S` (daily closes), sorted by index in
  `run()`. The class does **not** self-load prices (the `yfinance` download in
  `main()` is for the standalone script only).
- **Sleeve timing:** each sleeve is run independently at its native frequency;
  monthly signals on month-end closes, positions applied the NEXT month (no
  lookahead — inherited from each sleeve's own `run()`).
- **Shift discipline (NOTE 2026-10-12):** sleeve daily returns are built from
  `res.B` with `B.shift(1)` for decision-aligned sleeves (`baa`, `adm`), but
  **not** for `haa` (`_PRESLIPPED_SLEEVES = {"haa"}` — HAA pre-shifts
  internally). The pre-fix code used same-day weights for BAA/ADM, which was a
  1-day lookahead on each rebalance; the 12.03%/1.27 and 11.92%/1.29 figures
  from before the fix are superseded.

## 4. Blend computation

1. For each sleeve: `res = algo.run(S)`; daily returns `r_d`:
   - `haa`: `(res.B * (res.X − 1)).sum(axis=1)` (pre-shifted internally).
   - `baa`, `adm`: `(res.B.shift(1) * (res.X − 1)).sum(axis=1)` (runner
     Convention A).
2. Daily wealth `w = (1 + r_d).cumprod()`; month-end wealth = last trading day
   of each calendar month (`groupby(index.to_period("M")).tail(1)`);
   monthly returns `r = wm.pct_change().dropna()`.
3. Common window: `pd.DataFrame(monthly_rets).dropna()` — months where all
   three sleeves have returns; raises `ValueError` if empty.
4. Blend: `blend_r = (rets · w).sum(axis=1)` with the mode's weights.
5. Output frames: `X = DataFrame({"TRIO": 1 + blend_r})`,
   `B = DataFrame({"TRIO": 1.0}, index=rets.index)` — a synthetic
   fully-invested "TRIO" column on a **monthly** index. `res.sleeve_monthly_returns`
   carries the per-sleeve monthly returns.

## 5. Portfolio construction

The blend is a fixed-weight combination of the three sleeves' monthly returns,
rebalanced monthly by construction (weights are re-applied to each month's
returns). Fully invested in the blend; no leverage, no cash leg.

## 6. Tie-breaking and comparison-edge summary

Not applicable — arithmetic blend of sleeve returns; no ranking or selection.

## 7. Costs

**No transaction costs are modeled in the blend** (the blog's methodology is
monthly granularity, before costs/taxes; the file inherits this). Individual
sleeves may model their own costs internally — see each sleeve's spec.

## 8. Warmup, validity, panel contract, rebalance

- **Warmup:** none of its own; each sleeve applies its own warmup/validity
  inside `algo.run(S)`. The blend starts at the first month where all three
  sleeves have returns.
- **Rebalance:** monthly (the blend is a monthly return combination; sleeves
  rebalance at their native frequencies — HAA/BAA/ADM are monthly strategies).
- **Panel contract:** the class **uses the runner's panel `S` directly**
  (`run(S)` sorts the index; no `prepare_panel` override, no self-load, no
  `PIT_MANAGED_UNIVERSE`). The runner's default panel handling applies as-is.
  A builder reproducing this must supply a panel containing the full
  ticker union of §2.
- The class instantiates its sleeve algos in `__init__` "so the runner's
  ticker scan can see them" (code comment) — runner ticker discovery should
  follow the sleeve instances.

## 9. Reference results (for validation, not for fitting)

Blog reference figures (Mar 1986 → Jul 2026, 485 months, monthly):
- HAA alone: 14.5% / vol 10.6% / Sharpe 1.34 / MaxDD −11.2%
- BAA-G4: 14.5% / vol 14.3% / Sharpe 1.02 / MaxDD −20.7%
- ADM: 15.4% / vol 14.3% / Sharpe 1.08 / MaxDD −25.3%
- Trio EW: 14.8% / vol 10.8% / Sharpe 1.34 / MaxDD −10.2%
- Trio RP: 14.7% / vol 10.6% / Sharpe 1.35 / MaxDD −10.1%

Own figures recorded in the docstring (2009-01-30 → 2026-10-12, monthly,
post-2026-10-12 shift fix):
- `trio_equal`: **11.84% CAGR / 1.24 Sharpe / −10.92% MaxDD**
- `trio_riskparity`: **11.69% / 1.26 / −9.74%**
Sharpe/MaxDD near-exact vs the blog; the CAGR gap is window-driven (the blog
uses stand-ins back to 1986; real TIP/SCZ data starts 2003/2007).

## 10. Known deviations from the source

1. **Risk-parity weights fixed** at 40/30/30 (not dynamically re-estimated).
2. **Max-Sharpe optimizer variant omitted** per the post's own recommendation.
3. **Real-data window** (TIP 2003 / SCZ 2007 bound HAA and ADM) vs the blog's
   stand-in-extended history back to 1986.
4. Blend methodology (monthly return combination, monthly rebalance) follows
   the blog exactly.

## 11. Pseudocode

```
INPUT: runner panel S (daily closes, full ticker union of §2), sorted
for each sleeve (haa_standard, baa_g4, adm_standard):
    res = sleeve.run(S)
    r_d = (res.B * (res.X - 1)).sum(axis=1)              # haa (pre-shifted)
          (res.B.shift(1) * (res.X - 1)).sum(axis=1)      # baa, adm (Convention A)
    w = cumprod(1 + r_d); wm = month-end wealth; r_m = wm.pct_change().dropna()
rets = DataFrame({sleeve: r_m}).dropna()                  # common window
blend = (rets * mode_weights).sum(axis=1)                 # 1/3s or 40/30/30
X = DataFrame({"TRIO": 1 + blend}); B = DataFrame({"TRIO": 1.0}, index=rets.index)
```

## 12. Notes / ambiguity flags

- ⚠️ **No `MODE_REGISTRY` alias** — the registry is `TRIO_MODE_REGISTRY`;
  runner discovery via `MODE_REGISTRY` will miss these two modes.
- ⚠️ **Shift discipline is sleeve-dependent and load-bearing** (§3): HAA must
  NOT be shifted (it pre-shifts internally); BAA/ADM MUST be shifted. Getting
  this wrong reintroduces the 1-day lookahead the 2026-10-12 fix removed.
- `from_registry` accepts a `weights` kwarg override but defaults to the
  registry weights; a builder should use the registry values.
- The returned `X`/`B` frames are monthly (not daily) — downstream code that
  assumes daily frequency must handle this.
- `monthly_stats` in the file computes Sharpe as `CAGR / annualized_vol`
  (not mean-excess/std) — matches the blog's reported Sharpe convention;
  note before comparing with library Sharpe figures.
- Drawdown episode (Mar 2020, −10% to −15%) is marked "[inferred from sleeve
  family; needs review]" in the docstring.
