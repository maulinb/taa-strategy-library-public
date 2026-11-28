# Implementation Spec — Zakamulin Optimal Regime-Dependent Allocation (2026)

**File:** `strategy_zakamulin_opt.py` (class `ZakamulinOptimalRegime`)
**Source:** Valeriy Zakamulin (2026), "Rethinking Trend Following: Optimal
Regime-Dependent Allocation", SSRN 6376479 (https://ssrn.com/abstract=6376479);
summaries: Alpha Architect (2026-05-01), CXO Advisory "Regime-Optimal Trend
Following" (2026-04-22).
**Replication status:** labeled reconstruction. The paper's exact
Sharpe-maximization derivation is not public (abstract only); the allocation
rule is reconstructed from the mechanism CXO Advisory describes: "100% long
for the regime with the highest estimated Sharpe ratio and exposures scaled
down across other regimes according to their relative signal-to-noise
ratios. Regimes with sufficiently negative estimates may reach 100% short,
but regimes with weak/very noisy signals have weights close to zero." The
rule below reproduces exactly that behavior.
**Spec scope:** the `ZakamulinOptimalRegime` class and its 5 registry modes
in `ZAKAMULIN_OPT_MODE_REGISTRY` + 2 `_ext` modes (Nov 25, 2026,
low-drawdown extension — same rule on VFINX, §2). The `zakamulin_opt_taa` multi-asset mode is
an ORIGINAL RESEARCH extension (not from the paper).

## 1. Modes

| Mode | `n_regimes` | `long_only` | `multi_asset` | Construction |
|---|---|---|---|---|
| `zakamulin_opt_2regime` | 2 | False | False | Single-asset (SPY), long/short, w ∈ [−1, +1] |
| `zakamulin_opt_2regime_longonly` | 2 | True | False | Single-asset (SPY), w ∈ [0, 1], rest in T-bills |
| `zakamulin_opt_4regime` | 4 | False | False | Single-asset (SPY), long/short, w ∈ [−1, +1] |
| `zakamulin_opt_4regime_longonly` | 4 | True | False | Single-asset (SPY), w ∈ [0, 1], rest in T-bills |
| `zakamulin_opt_taa` | 2 | True | True | Per-asset 2-regime optimal exposure on SPY/EFA/IEF/VNQ/GLD/DBC, long-only, normalized to 100% across assets, rest in T-bills |
| `zakamulin_opt_2regime_longonly_ext` | 2 | True | False | Single-asset (VFINX), w ∈ [0, 1], rest in T-bills — `_ext`, §2a |
| `zakamulin_opt_4regime_longonly_ext` | 4 | True | False | Single-asset (VFINX), w ∈ [0, 1], rest in T-bills — `_ext`, §2a |

Tickers per mode: single-asset modes use `{"equity": "SPY", "cash":
"T-bill (FF RF series)"}`; `zakamulin_opt_taa` uses
`{"universe": "SPY/EFA/IEF/VNQ/GLD/DBC", "cash": "T-bill (FF RF series)"}`.
`TAA_UNIVERSE = ["SPY", "EFA", "IEF", "VNQ", "GLD", "DBC"]`.
`_ext` modes use `{"equity": "VFINX", "cash": "T-bill (FF RF series)"}`
(see §2a).

## 2. Universe and data inputs

- **Prices:** monthly returns built by `_load_monthly(tickers)` via
  `data_loader.load_prices_with_fallback` → daily prices, de-duplicated,
  forward-filled → `month_end(px, "last")` → `.pct_change()`. Yahoo tickers:
  DBC, EFA, GLD, IEF, SPY, VFINX, VNQ.
- **Risk-free / excess-return basis:** French monthly `RF` (/100) from
  `data/french_ff5_monthly.parquet` (`_load_rf`). All regime detection and
  estimation is on **excess returns** `ex = r_asset − RF`, aligned to the
  monthly return index (RF reindexed, NaN → 0.0).
- **Panel contract: de facto SELF_LOADING (undeclared).** `run()` →
  `run_monthly_direct()` with no panel argument → `_load(None)` →
  `_load_monthly(required_tickers())`. The runner's daily panel `S` is
  **ignored** on the runner path. The class does not set `SELF_LOADING =
  True` and does not override `prepare_panel`; `required_tickers()` returns
  `["SPY"]` (single-asset) or the 6-ticker TAA universe so the runner still
  builds a panel for it. See §8.2 for the latent `run_daily_direct` hazard
  this creates.

### 2a. `_ext` modes (Nov 25, 2026; T1 trial pattern)

- **Equity leg:** VFINX (Vanguard 500 Index Fund) closes for the FULL
  window — outright same-index fund swap, no chain-link seam (per the
  T1 trial design). VFINX is in-panel from 1980-01-02. Same S&P 500
  index as SPY — a SPLICE per audit §3.1 rules 1–3, not a proxy.
  Panel overlap cost (audit §3.2): VFINX vs SPY +0.00pp/yr CAGR over
  1993–2026 (daily corr 0.985); ER gap 0.05pp/yr, below the 0.10pp
  rule-3 threshold, no adjustment.
- **Code change:** `required_tickers()` now honors
  `config["tickers"]["equity"]` (was hardcoded `["SPY"]`); a registry
  swap alone does nothing because `run()` ignores the handed panel and
  `_load()` uses `required_tickers()`. Originals still resolve to
  `["SPY"]`; VFINX added to `DATA_SOURCES` yahoo. Cash leg unchanged
  (FF monthly RF).
- **First signal:** monthly-return index 72 (60m burn-in + 12m
  regime-history) → first decision month **1986-02-28** (grading
  window starts there; the file's own equity starts at the first
  holding month, 1986-03-31).
- **KNOWN DISCREPANCY:** the stitch reproduces the return LEVEL but
  not the exact drawdown path (see §10 for the measured overlap
  figures and the history-vs-noise decomposition).

## 3. Regime detection (per month-end m, from monthly excess returns)

Constants: `LOOKBACK_12M = 12`, `BURNIN_MONTHS = 60`, `MIN_REGIME_OBS = 12`,
`COST_BPS = 0.0002` (2 bps on traded value).

Signals at month m: `sig12[m]` = trailing-12m mean of monthly excess
(`rolling(12).mean()` ending at m); `sig1[m]` = month m's excess.

**2-regime** (Moskowitz-Ooi-Pedersen style): bull (state 0) iff
`sig12[m] >= 0`, else bear (state 1).

**4-regime** (Goulding-Harvey-Mazzoleni "dynamic speed" style; same state
definitions as the library's `momentumturningpoints`):

| sig12 | sig1 | State |
|---|---|---|
| ≥ 0 | ≥ 0 | 0 = bull |
| ≥ 0 | < 0 | 1 = correction |
| < 0 | < 0 | 2 = bear |
| < 0 | ≥ 0 | 3 = rebound |

All comparisons use `>= 0` for the non-negative branch — exactly 0.0 counts
as bull/up.

## 4. Regime-optimal exposure (per month-end m)

**Estimation window:** expanding pairs `(regime_s → excess_{s+1})` for
`s ∈ [BURNIN_MONTHS, m−1]`, built incrementally: for each m from 60 upward,
the history arrays are extended with newly eligible s (pairs use excess at
s+1 ≤ m, so no lookahead). A weight is emitted only when the history holds
≥ `MIN_REGIME_OBS` (12) pairs. Months with non-finite sig12/sig1 are
skipped (no pair appended — see §8.3 for the freeze quirk).

**Per-regime statistics** (`_optimal_weight`): for each regime r,
`xs` = next-month excess values observed in regime r; if `len(xs) < 12`,
fall back to the **pooled** all-regime history (shrinkage to the grand
mean). `mu_r = mean(xs)`; `sig_r = std(xs, ddof=1)` (NaN if ≤ 1 obs);
non-positive or non-finite sig_r → treated as NaN → Sharpe 0 for that
regime.

**Exposure formula:**

```
S_r  = |mu_r| / sig_r            # gross Sharpe per regime
w_r  = sign(mu_r) * S_r / max_j(S_j),  clipped to [-1, +1]
if long_only: w_r = max(0, w_r)
if max_j(S_j) <= 0: w = 0
```

The regime with the best estimated gross Sharpe gets ±100% (sign of its
mean); other regimes scale by relative signal-to-noise; sufficiently
negative regimes go short up to −100%; weak/noisy regimes sit near zero.
`sign(0) = 0` → zero weight.

**Weight placement:** `w.iloc[m] = wt` — the exposure chosen from month
m's regime is recorded at **month m** (the decision month; Convention A —
the runner's shift holds it during month m+1). First eligible m = 60
(burn-in); the loop runs m ∈ [60, n−2], so no signal is emitted for the
last month. (Fixed Nov 17, 2026: previously recorded at m+1 — see
§7/§8.1.)

## 5. Portfolio construction

**Single-asset modes** (funded construction, monthly). Weights are
decision-indexed; held exposure during month t is `h[t] = w[t−1]`:

```
gross[t] = h[t] * r_a[t] + (1 - h[t]) * RF[t]
```

h in the asset, (1−h) in T-bills earning RF. For long/short modes h < 0
implies a cash weight > 1 (short proceeds plus cash — the code's funded
formulation, as written).

**TAA mode:** per-asset long-only optimal weights `W` (assets × months,
decision-indexed); each row normalized: `W = W / max(row_sum, 0)` via
`W.div(tot.where(tot > 1e-12, NaN)).fillna(0)` — rows with zero total stay
zero. Rest in T-bills, on held weights `H = W.shift(1)`:

```
gross[t] = Σ_a H[t,a]*r_a[t] + (1 - Σ_a H[t,a]) * RF[t]
```

**Costs:** `net = gross − COST_BPS * traded` on held weights;
single-asset `traded = |Δh|` (first live month: `|h|` — entry pays full
notional); TAA `traded = Σ_a |ΔH_a|`. `equity = cumprod(1 + net)` from
the first holding month. This accounting is numerically identical to
the pre-fix holding-indexed version — only the recording convention
changed.

**Output trim:** single-asset: `w.loc[first |w|>1e-12 :]`; TAA:
`W.loc[first row with Σ|W|>1e-12 :]` (TAA re-trims after normalization).
The first surviving row is a decision month. Single-asset raises
`ValueError("Insufficient history for burn-in")` if no weight is ever
emitted.

**`AlgoResult` frames:** `X` = monthly gross-return factors
`(1 + m).fillna(1.0)` for the risky assets **plus an `RF` column**
(`1 + RF`); `B` = decision-indexed monthly weights for the risky assets
**plus an `RF` column** carrying the T-bill weight `1 − Σ_a W[a]`, so
the runner reproduces the funded construction (before Nov 17, 2026 B/X
carried only the risky asset and the runner dropped the cash leg's
return — §8.1). `res._port_net` / `res._equity` = strategy's own
accounting (used by `main()`).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| Regime boundary | `>= 0` counts as bull/up (2- and 4-regime) |
| Thin regime (< 12 obs) | Pooled all-regime estimates |
| Zero/NaN regime Sharpe | Contributes 0; `max S ≤ 0` → w = 0 |
| Exposure ties | Exact ties share the max; both get ±100% — no tie-break needed (continuous formula) |
| `sign(0)` | 0 → zero weight |
| TAA zero-total row | Stays all-zero (100% T-bills that month) |

## 7. Rebalance schedule and execution timing

- **Rebalance frequency:** monthly; the exposure is recomputed every
  month-end from the expanding window (estimates evolve as history grows).
- **Signal → execution:** the code records the weight chosen from month
  m's regime at **month m** (`w.iloc[m]`). The runner applies
  Convention-A `B.shift(1)` to the monthly `B` frame, so the position
  earns month m+1 — the documented convention. The strategy's own
  accounting (`res._equity`, `main()`) derives held weights as
  `w.shift(1)` and produces the identical series, and the RF column in
  B/X carries the T-bill leg so the runner also reproduces the funded
  construction. (Before Nov 17, 2026 the weight was recorded at m+1 and
  the runner earned month m+2 with the cash leg dropped — see §8.1.)

## 8. Known bugs / quirks (flagged, as coded)

1. **FIXED (Nov 17, 2026) — extra month of lag + dropped T-bill leg in
   the runner.** Weights were placed at the effective month (m+1) rather
   than the signal month m (Convention A: `B[t]` = decided at close t;
   the runner shifts), so runner-path results carried one unintended
   extra month of lag vs the strategy's own `res._equity` / `main()`
   figures; and B/X carried only the risky asset, so the runner also
   dropped the documented (1−w) T-bill return (e.g. 2-regime printed
   8.27% / −35.19% in the runner vs the file's 7.67% / −32.43%). Same
   class as the Zweig inner-shift fixed Oct 15, 2026 (#150), but at
   monthly granularity. Resolution: weights are recorded at the signal
   month m, the accounting derives held weights as `w.shift(1)`
   (validated equity unchanged — all five modes' MaxDDs reproduce the
   docstring exactly), and B/X carry an explicit RF column. Runner-path
   2-regime runner trial on the Nov 16 baseline vintage: 7.60% CAGR /
   −32.34% MaxDD vs the file's 7.44% / −32.43% on its own window
   (residual = the 2 bps cost model plus the runner window starting at
   the first decision month). All five modes' runner MaxDDs now match
   the file's documented values within 0.09pp (pre-fix gaps ran to
   8.4pp on 4-regime).
2. **CODE-BUG (latent) — `run_daily_direct(prices_daily)` misinterprets a
   daily panel.** It forwards `prices_daily` to `run_monthly_direct` →
   `_load`, which stores a non-None panel **as-is** in `self._m` — i.e. a
   daily *price* panel would be treated as a monthly *return* series
   (excess = prices − monthly RF!). The runner never calls this path
   (it calls `run()` → self-loaded monthly), so current results are
   unaffected — but the public method would silently compute garbage if
   invoked with a daily panel. Needs a guard or removal in the fix wave.
3. **FIXED (Nov 19, 2026) — French RF month-start/month-end misalignment
   (Sadek D6 pattern, french_ff5 audit).** `_load_rf()` returned the
   month-start French RF, which `rf.reindex(m.index)` onto
   last-trading-day month-ends matched NOT AT ALL (0 of 563 months
   non-zero): the T-bill leg silently earned 0% and every excess return
   was computed gross. This also falsifies the Nov 17 claim in §8.1 /
   the docstring that "the file's own accounting was always correct" —
   the accounting was correct in *form* (held weights, funded RF column)
   but the RF *values* were zero. Fixed by aligning RF to `m.index` by
   calendar month (period); a plain MonthEnd shift is insufficient here
   (calendar month-ends fall on weekends ~30% of months). Same-data
   before → after (main() convention, to 2026-10-31): 2-regime
   7.46%/0.55/−32.43% → 8.06%/0.58/−33.03%; long-only 7.74%/0.64/−30.23%
   → 8.11%/0.70/−21.80%; 4-regime 5.37%/0.45/−24.49% →
   5.97%/0.50/−29.42%; 4-regime long-only 5.60%/0.52/−24.49% →
   6.43%/0.64/−20.84%; taa 5.35%/0.50/−30.42% → 5.84%/0.55/−30.42%.
   The §8.1 runner-vs-file agreement (MaxDDs within 0.09pp) was
   pre-fix and is superseded — re-check on the next runner trial.
   **Verified (Nov 19, 2026 cash-leg audit):** on the exact docstring
   window all five modes reproduce the post-fix figures exactly, and
   the cash leg's realized yield (cash-weighted RF, annualized) is
   1.50%/yr (2-regime, 33.0% mean cash, +0.50pp/yr), 1.73%/yr
   (2-regime long-only, 19.8%, +0.34pp), 1.72%/yr (4-regime, 39.4%,
   +0.68pp), 1.88%/yr (4-regime long-only, 30.4%, +0.57pp), 1.68%/yr
   (taa, 6.9%, +0.12pp). RF aligns wherever the French vintage has
   data (only 2026-09/10 NaN — vintage ends 2026-08); runner-style
   B/X returns reproduce the file's gross to machine precision. The
   CI golden was regenerated (stale since Oct 17, predating the Nov 17
   recording fix and the Nov 19 RF fix).
4. **History-freeze on NaN signals.** In `_weights_single`, the incremental
   history builder `break`s out of its catch-up `while` loop at the first
   month s with non-finite sig12/sig1 — and retries the same s next month,
   so **history stops growing permanently after the first gap**. Benign in
   practice (post-burn-in signals on finite data are finite), but the loop
   as written cannot skip over a gap.
5. **Undeclared self-loading** (same as indrot): the runner builds a panel
   from `required_tickers()` that `run()` discards; no `SELF_LOADING = True`,
   no `prepare_panel` override.
6. `from_registry` pops `"label"` from the config copy before constructing
   (labels are display-only); extra kwargs update the config.

## 9. Worked example (schematic, 2-regime long/short)

At month-end m (m ≥ 60): trailing-12m mean excess = −1.2% → bear regime
(state 1). Expanding history: bull months (state 0) show mu_0 = +0.9%,
sig_0 = 3.1% → S_0 = 0.29; bear months show mu_1 = −0.4%, sig_1 = 5.2% →
S_1 = 0.077. max S = 0.29. w = sign(−0.4%) × 0.077/0.29 = −0.266 → recorded
at month m (decision month), held during m+1: 26.6% short SPY, 126.6% in
T-bills (funded form). If instead
the bear regime's estimated mean were +0.2% (bear rallies dominate the
history — the paper's "mildly positive" case), w = +0.077/0.29 ≈ +0.27
long, not short.

## 10. Reference results (for validation, not for fitting)

From the docstring SOURCE block (SPY monthly, 1999-03-31 → 2026-10-31,
2 bps costs; strategy's own accounting; POST 2026-11-19 RF-alignment
fix, re-verified 2026-11-19 — pre-fix figures in §8 item 3):

- `zakamulin_opt_2regime`: **8.06% CAGR / 0.58 Sharpe / −33.03% MaxDD**
- `zakamulin_opt_2regime_longonly`: **8.11% / 0.70 / −21.80%**
- `zakamulin_opt_4regime`: **5.97% / 0.50 / −29.42%**
- `zakamulin_opt_4regime_longonly`: **6.43% / 0.64 / −20.84%**
- `zakamulin_opt_taa`: **5.84% / 0.55 / −30.42%**

**Paper (for context, not validation):** OOS 1998–2025 across 18 diversified
French-index datasets — 2-regime avg Sharpe 0.208 → 0.506 vs TSM; 4-regime
0.496 → 0.628 vs dynamic-speed momentum. **No SPY-ETF figure exists in the
paper**, so there is no direct published number to validate against; the
docstring notes our 2-regime Sharpe (0.58–0.70) sits in the same ballpark as
the paper's OPT range — reported plainly. (Note: these figures use the
strategy's own accounting; since the Nov 17, 2026 fix (§8.1) the runner
path reproduces the same months and the funded construction, differing
only by the 2 bps cost model.)

### 10a. `_ext` reference results (Nov 25, 2026 FILE_FILTER trial)

Grading output `data/final_summary_report.filtered.csv` in the
batch-A worktree (branch `batch/lowdd-ext-A`); total-return legs,
monthly basis. Windows end 2026-11-23 throughout.

| Mode | Window | CAGR | Sharpe | MaxDD-d | MaxDD-m |
|---|---|---|---|---|---|
| `zakamulin_opt_2regime_longonly_ext` | 1986-02-28 → 2026-11-23 | 10.50% | 0.82 | −29.77% | −29.77% |
| `zakamulin_opt_4regime_longonly_ext` | 1986-02-28 → 2026-11-23 | 7.54% | 0.72 | −25.87% | −25.87% |

**Overlap** (original's window 1999-02-26 → 2026-11-23, recomputed
from `data/equity_curves.filtered.parquet`; method reproduces the
runner's full-window CAGR exactly for both originals):
`2regime_longonly_ext` +0.50pp CAGR (8.55% vs 8.06%), MaxDD +1.35pp
shallower (−20.42% vs −21.77%) — **MISSES the 0.3pp T1 bar**,
disclosed not tuned; `4regime_longonly_ext` +0.11pp CAGR (6.53% vs
6.43%), MaxDD +1.18pp shallower (−19.62% vs −20.80%) — within the
bar. No throttle applies to any Zakamulin mode (no
ZakamulinOptimalRegime label in `data/stress_throttle_map.csv`).

**Decomposition** (standalone, shared window 1999-03-31 →
2026-11-23; VFINX-truncated-to-1993 variant isolates the return
noise from the history-length effect): 2-regime total +0.50pp =
+0.52pp longer-estimation-history effect − 0.01pp VFINX-vs-SPY
return noise; 4-regime total +0.08pp = +0.67pp history effect −
0.59pp return noise. For regime-estimation rules the extension
changes the estimates themselves (13 extra years of regime
observations in the expanding window), not just the window — the
overlap gap is that effect, measured. Originals in the same trial
reproduce the attempt-39 figures to the digit
(`2regime_longonly` 8.06%/−21.77%, `4regime_longonly` 6.43%/−20.80%).

## 11. Known deviations from the paper

1. **SPY ETF + FF T-bill series** instead of the paper's French index
   portfolios.
2. **60-month burn-in** instead of the paper's fixed training windows
   (1926–1968 / through-1997 / through-2003).
3. **Long-only variants and the multi-asset TAA mode are our extensions**
   (original research), not in the paper.
4. `_ext` modes (Nov 25, 2026): same rule on VFINX closes for the full
   window (T1 outright-swap pattern, no chain-link seam); cash leg
   unchanged. Overlap: 2-regime longonly +0.50pp (misses the 0.3pp bar
   — longer-estimation-history effect, see §10a), 4-regime longonly
   +0.11pp; both MaxDDs ~1.2–1.4pp shallower on the shared window
   (level reproduced, path not exact).

## 12. Pseudocode

```
INPUT: monthly returns m[a] per asset a; monthly RF rf
       (both built by _load_monthly / _load_rf; runner panel ignored)
for each asset a in universe (single-asset: just SPY):
    ex = (m[a] - rf).dropna()                      # monthly excess
    sig12 = rolling(12).mean(ex);  sig1 = ex
    hist_reg, hist_next = [], []
    for mm in [60 .. T-2]:                          # T = len(ex)
        if sig12[mm] or sig1[mm] non-finite: continue
        r = detect_regime(sig12[mm], sig1[mm])      # §3
        while len(hist_reg) < mm - 60:              # catch-up; §8.3
            s = 60 + len(hist_reg)
            if s >= mm or signals non-finite at s: break
            hist_reg.append(detect_regime(s)); hist_next.append(ex[s+1])
        if len(hist_reg) < 12: continue
        for regime rr: xs = hist_next[hist_reg==rr] or pooled if <12
            mu[rr]=mean(xs); sg[rr]=std(xs,ddof=1); S[rr]=|mu[rr]|/sg[rr]
        w = sign(mu[r]) * S[r]/max(S) clipped to [-1,1]
        if long_only: w = max(0, w)
        W_a[mm] = w                                  # decision month; §8.1
# held H = W.shift(1): gross = H*r_a + (1-H)*rf ; TAA: normalize rows, rest RF
# runner frames: B = W plus RF column (1 - row sum); X adds an RF column (1+rf)
net = gross - 0.0002 * traded ;  equity = cumprod(1+net) from first holding month
```
