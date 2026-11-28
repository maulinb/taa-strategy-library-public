# Implementation Spec — Vigilant Asset Allocation (VAA), G12/G4/U15/U6 full suite

**File:** `strategy_vaa8.py` (class `VigilantAssetAllocation`)
**Source:** Wouter J. Keller & Jan Willem Keuning (2017), "Breadth Momentum and
Vigilant Asset Allocation" (SSRN abstract=3002624);
local: `docs/literature/priority/allocatesmartly-vaa-balanced.pdf`.
**Replication status:** labeled reconstruction.
**Spec scope:** the `VigilantAssetAllocation` class and all 12 registry modes
(6 base + 6 Sahm-gated twins). Standalone `main()` benchmark/dashboard code
is OUT of scope.

## 1. Modes

| Mode | Offensive universe | Top T | Breadth B | Rule | Sahm gate |
|---|---|---|---|---|---|
| `vaa_g12` | Global 12 | 2 | 4 | binary | No |
| `vaa_g4` | Global 4 | 1 | 4 | binary | No |
| `vaa_u15` | US 15 | 4 | 3 | binary | No |
| `vaa_u6` | US 6 | 6 | 1 | binary | No |
| `vaa_balanced` | Global 12 | 5 | 4 | binary | No |
| `vaa_g12_et` | Global 12 | 2 | 4 | gradual CF (paper VAA-ET) | No |
| `vaa_g12_sahm` … `vaa_g12_et_sahm` | (same as base) | | | | **Yes** |

Each `<mode>_sahm` twin is generated programmatically from its base config
(`sahm_gate=True` appended to the label); the twin is identical except the
defensive trigger is gated by the Sahm Rule (§7). `vaa_g12_et_sahm` carries
BOTH `gradual_cf=True` and `sahm_gate=True`.

## 2. Universe (exact tickers and roles)

Per-mode ticker roles (roles are per-algorithm; tickers live in
`VAA_MODE_REGISTRY`):

| Mode | Offensive assets (ranked sleeve) | Defensive assets (best-of-3) |
|---|---|---|
| `vaa_g12`, `vaa_balanced`, `vaa_g12_et` | VFINX, NAESX, QQQ, VGTSX, EWJ, VEIEX, VGSIX, PCRIX, USERX, VUSTX, VBMFX, VIGRX | VFISX, VFITX, VUSTX |
| `vaa_g4` | VFINX, VGTSX, VEIEX, VBMFX | VFISX, VFITX, VUSTX |
| `vaa_u15` | VFINX, VOX, VCR, VDC, VDE, VFH, VHT, VIS, VGT, VAW, VFISX, VFITX, VUSTX, VWESX, VWEHX | VFISX, VFITX, VWESX |
| `vaa_u6` | VFINX, NAESX, VIGRX, VIVAX, VFISX, VWESX | VFISX, VFITX, VWESX |

Notes:
- These are Vanguard mutual-fund tickers (the code's deep-history proxies).
  `VFINX` (S&P 500) and `VBMFX` (total bond) appear in offensive universes.
- Overlap is legal: e.g. `vaa_g12` has `VUSTX` in BOTH offensive and
  defensive lists; `vaa_u15`/`vaa_u6` hold defensive-bond tickers inside
  the offensive sleeve.
- Full traded universe per mode = sorted union of its offensive +
  defensive lists. A mode whose ticker is missing from the input panel
  raises `ValueError` (fail loudly; never silently drops a ticker).

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes. The strategy does NOT use the runner
  panel directly: `_align_valid_dates()` builds its own panel from the
  runner-supplied frame.
- **Alignment (trim-before-compute, internal to the strategy):** a date is
  retained only when EVERY mode ticker has a valid, finite, **positive**
  price (`dropna(how="any")` + all-positive mask). Different ticker start
  dates are synchronized by intersection; no ticker is ever dropped. If no
  common dates remain → `ValueError`; if fewer than 13 common monthly
  observations → `ValueError`.
- **Signal calendar:** actual last trading day of each calendar month of the
  ALIGNED panel (groupby calendar month → tail(1)), not `resample("ME")`.
- **Sahm gate input (sahm modes only):** `data/sahm_gate.py`
  `sahm_trigger_at()` — monthly UNRATE Sahm state with one-month release
  lag; see §7.
- **Panel contract:** the strategy does NOT declare `Algo.prepare_panel`;
  it receives the runner's default panel and performs its own
  intersection-alignment. Consequences (documented as intentional in the
  code): the 12-month momentum warmup is measured from the first
  COMMON-valid date (not each ticker's own first date) — i.e. the strategy
  computes signals on the aligned panel only. Unlike PAA, there is no
  compute-first-trim-after path; early per-ticker history before the
  common-valid date never enters the signal computation.

## 4. Signal computation (per signal date T)

Let C_a(T) be the month-end close of asset a on signal date T (last trading
day of the month, aligned panel).

**Step 1 — monthly returns:** r1 = 1m return, r3 = 3m return, r6 = 6m
return, r12 = 12m return, each as `prices_m.pct_change(N)` on the monthly
close series (month T vs month T−N).

**Step 2 — 13612W momentum (for every asset in the mode's full universe):**

MOM_a(T) = 12·r1_a(T) + 4·r3_a(T) + 2·r6_a(T) + r12_a(T)

**Step 3 — breadth count (offensive sleeve only):**

b(T) = #{ a ∈ offensive : MOM_a(T) ≤ 0 }

Non-positive momentum counts (≤ 0, so exactly 0.0 counts as "bad").

**Step 4 — regime:**

- Binary modes: defensive iff b(T) ≥ B.
- `vaa_g12_et` (gradual CF): n_cash = min(T, floor(b(T)·T / B)); the worst
  n_cash of the top-T are replaced by cash (§5).

**Step 5 — defensive destination:** the defensive asset with the highest
MOM that month (`idxmax`; ties → first in the defensive list order).

**Step 6 — offensive selection:** top T offensive assets by MOM,
descending (`nlargest(T)`; pandas `nlargest` keeps original order on ties —
ties broken by registry list order, §6).

NaN rule: if any offensive MOM is NaN at T (the first 12 month-ends), the
row is skipped and weights stay 0.0. In defensive months, if any defensive
MOM is NaN, the row is likewise skipped.

## 5. Portfolio construction (per signal date T)

- **Offensive (binary modes):** each of the top-T gets 1/T; all others 0.
- **Defensive (binary modes):** 100% to the best-momentum defensive asset.
- **`vaa_g12_et`:** kept = the best (T − n_cash) of the top-T, each 1/T;
  best defensive asset gets n_cash/T. (n_cash = T → 100% defensive;
  n_cash = 0 → full top-T.)
- **Sahm twins:** binary — defensive only if b(T) ≥ B **AND** the Sahm
  trigger is True at T; otherwise risk-on (top-T). Gradual —
  `n_cash = 0` unless the Sahm trigger is True at T.
- **Weight invariant:** every monthly row sums to 0.0 (warmup) or 1.0
  (verified with `np.isclose`; violation raises `ValueError`).

## 6. Tie-breaking and comparison-edge summary

| Decision | Rule |
|---|---|
| Top-T ranking ties | `nlargest` keeps registry list order (first listed wins) |
| Breadth count | `MOM ≤ 0` counts as bad (exactly 0.0 IS bad) |
| Defensive trigger | `b ≥ B` (strictly greater-or-equal) |
| Best defensive bond ties | `idxmax` → first in defensive list order |
| Gradual CF | `floor(b·T/B)`, capped at T |

## 7. Sahm recession gate (`*_sahm` modes only)

`data/sahm_gate.py::sahm_trigger_at(prices_m.index)` returns a bool per
signal date: True iff Sahm ≥ 0.5pp (3m avg UNRATE minus its trailing-12m
minimum), computed through month M−1 for a signal at month-end T in
calendar month M (one-month release lag). Missing values default to False
(gate open = no defense).

## 8. Warmup, validity, and start of track record

- The aligned panel's first 12 month-ends have no signal (13612W needs 12
  trailing month-ends); `compute_valid_start_date()` returns
  `prices_m.index[12]` — the 13th month-end of the ALIGNED panel.
- Daily execution starts at that date; monthly weights are
  union+ffill'd onto the daily index (no inner shift).
- Leading all-zero rows are trimmed by the runner.

## 9. Rebalance schedule and execution timing

- **Rebalance:** monthly, full rebalance on every signal month-end whether
  or not positions changed.
- **Signal → execution:** Convention A — the monthly weight row at T is
  the decision at T's close; daily weights are forward-filled and the
  runner's `B.shift(1)` applies the t+1 execution lag. `run_daily_direct`
  itself applies NO shift (verified: `weights_d` is built by
  union+ffill only).
- **Between signals:** weights held constant (forward-filled daily). No
  intra-month trading, no costs charged.

## 10. Worked example (`vaa_g12`: T=2, B=4)

Suppose at month-end T the offensive 13612W momenta (%) are:
VFINX +3.1, NAESX −2.0, QQQ +8.4, VGTSX +1.2, EWJ −4.5, VEIEX +0.8,
VGSIX −1.1, PCRIX +5.5, USERX −3.3, VUSTX +2.2, VBMFX +0.4, VIGRX −0.9.
b = #{≤ 0} = 5 (NAESX, EWJ, VGSIX, USERX, VIGRX). 5 ≥ 4 → defensive:
100% to the defensive asset with the highest MOM that month
(max of VFISX/VFITX/VUSTX).
If instead b = 2 (< 4): offensive — top-2 by MOM (QQQ +8.4, PCRIX +5.5),
50% each.
`vaa_g12_et` with b = 5: n_cash = min(2, floor(5·2/4)) = min(2, 2) = 2 →
100% to best defensive bond; with b = 3: n_cash = floor(3·2/4) = 1 →
best offensive (QQQ) 50%, best defensive bond 50%.

## 11. Reference results (for validation, not for fitting)

Quoted from the docstring SOURCE/validation (measured, library run):

- `vaa_g12`: **9.83% CAGR / 0.6041 Sharpe / −32.87% MaxDD**
  (2008-06-02 → 2026-10-08). No paper figure on file (code uses B=4 vs
  the paper's optimum B=1 — a documented deviation, D2).
- `vaa_balanced` vs `vaa_g12` (2003-08-01 → 2026-10-09):
  balanced 11.77% / 0.90 / −31.31% (vol 13.14%) vs aggressive g12
  12.32% / 0.75 / −30.66% (vol 16.42%) — lower vol, higher Sharpe,
  matching the AllocateSmartly "reduced volatility" claim.
- Benchmarks same window (2008-06-02 → 2026-10-08): SPY B&H
  11.85% / 0.60 / −50.7%; SPY-200D 9.79% / 0.78 / −24.4%.
- Sahm-gated twins: expected +0.7pp to +3.7pp CAGR and ~80% fewer false
  defensive months vs base modes (research/beargate_reentry/, Oct 2026),
  at the cost of halved crisis hit rate.

## 12. Known deviations from the paper

1. **D1 — binary vs gradual:** paper's VAA uses gradual cash fraction
   CF=(1/T)·floor(b·T/B) blended against the top-T sleeve; default modes
   use the binary 100% switch. Only `vaa_g12_et` implements the paper's
   gradual blend.
2. **D2 — G4 breadth:** code uses B=4 for G4 vs the paper's own optimum
   B=1 (applied uniformly across modes).
3. **D3 — defensive universe:** VFISX/VFITX/VUSTX (Vanguard mutual funds)
   vs the paper's SHY/IEF/LQD.
4. **Breadth counting:** `MOM ≤ 0` counts as bad (paper unspecified).
5. **Sahm-gated twins** are a library extension (Oct 2026, Maulin's
   decision #78), not part of Keller & Keuning (2017).
6. **Panel:** the strategy trims to common-valid dates before computing
   signals (internal alignment) — the momentum warmup starts at the
   first common-valid date.

## 13. Pseudocode

```
INPUT: daily adjusted-close panel P for the mode's tickers
A = rows of P where every mode ticker is valid, finite, positive   # internal alignment
M = actual last trading day of each calendar month in A
for each signal date T in M (chronological):
    for each asset a: MOM[a] = 12*r1 + 4*r3 + 2*r6 + r12   # on monthly closes; needs 12 trailing month-ends
    if any offensive MOM is NaN: emit zero row; continue
    b = count(offensive MOM <= 0)
    if mode is gradual_cf:
        n_cash = min(T, floor(b*T/B)); if sahm_gate and not Sahm(T): n_cash = 0
        topT = T offensive assets with largest MOM (ties -> registry order)
        w[a] = 1/T for a in topT[:T-n_cash]; 0 otherwise
        if n_cash: w[best_defensive] = n_cash/T
    else:
        defensive = (b >= B) and (not sahm_gate or Sahm(T))
        if defensive: w[argmax defensive MOM] = 1.0        # ties -> defensive list order
        else: w[a] = 1/T for a in topT; 0 otherwise
    assert sum(w) in {0.0, 1.0}
# daily: union month-ends with trading days, ffill; runner B.shift(1) => t+1 execution
# Sahm(T): bool from data/sahm_gate (Sahm>=0.5, computed through month M-1)
```

## 14. Panel contract and data dependencies

- **No `prepare_panel` override.** The strategy receives the runner's
  default price panel and internally reduces it to the
  all-tickers-valid-positive intersection before any signal computation.
- **yahoo:** EWJ, NAESX, PCRIX, QQQ, USERX, VAW, VBMFX, VCR, VDC, VDE,
  VEIEX, VFH, VFINX, VFISX, VFITX, VGSIX, VGT, VGTSX, VHT, VIGRX, VIS,
  VIVAX, VOX, VUSTX, VWEHX, VWESX, ^GSPC (benchmark for `main()` only).
- **fred:** UNRATE via `data/fred_cache.csv` (sahm modes only).
- Standalone `main()` loads via `strategy_haa3.load_prices_with_fallback`
  (not the runner path).
