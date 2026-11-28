# Implementation Spec — Vol-Adaptive Retrofit (experiment harness over GEM/HAA/FAA/DAA/PAA)

**File:** `strategy_volretro.py` (class `VolRetro`)
**Source:** ORIGINAL RESEARCH — vol-adaptive retrofit experiment (Oct 10,
2026); no paper, no URL. Follow-up to `strategy_adapmom.py`, which found
that a vol-adaptive momentum lookback (4m calm / 8m normal / 12m
stressed + 5% hurdle, from 3m realized SPY vol with 15%/25% cutoffs)
beat fixed lookbacks decisively on binary SPY/BIL (11.47%/0.74 vs
7.19%/0.49). This file retrofits the SAME mechanism onto five
representative TAA strategies to test whether it transfers.
**Replication status:** original research; NOT a standalone strategy —
an experiment harness. Validation results pending per the docstring
("Results pending — winners to be promoted to standalone files").
**Spec scope:** the `VolRetro` implementation and its 13 modes
(`{gem,haa_simple,faa,daa,paa}_{fixed,voladapt}` plus the extended-window
`{daa,faa,paa}_fixed_ext`, §1a).

## 1. Modes

| Mode | Strategy retrofitted | Adaptive? |
|---|---|---|
| `gem_fixed` / `gem_voladapt` | GEM (Antonacci 2014) | no / yes |
| `haa_simple_fixed` / `haa_simple_voladapt` | HAA-Simple (Keller & Keuning 2023) | no / yes |
| `faa_fixed` / `faa_voladapt` | FAA (Keller & van Putten 2012) | no / yes |
| `daa_fixed` / `daa_voladapt` | DAA (Keller 2016) | no / yes |
| `paa_fixed` / `paa_voladapt` | PAA (Keller 2016) | no / yes |
| `daa_fixed_ext` | DAA (Keller 2016), own-universe panel | no |
| `faa_fixed_ext` | FAA (Keller & van Putten 2012), VEA→EFA + BND→AGG | no |
| `paa_fixed_ext` | PAA (Keller 2016), own-universe panel | no |

### 1a. Extended-window modes (`daa_fixed_ext`, `faa_fixed_ext`, `paa_fixed_ext`)

Defensive-extension program, Nov 24, 2026. Same fixed-lookback rules run
on per-mode universe panels (`PANEL_UNIVERSE`, declared only for these
three modes — base modes deliberately keep no `PANEL_UNIVERSE`, so their
published windows are unchanged). The originals were bound by the
module-wide shared panel (VEA, Jul 2007) although no fixed mode holds VEA.
`daa`/`paa` keep their own universes (zero fidelity cost —
post-2008-08-29 signals bit-identical to the originals); `faa` proxies
VEA→EFA + BND→AGG. Re-verified runner-path (Nov 24 panel, →
2026-11-23): `daa_fixed_ext` 8.02% / 1.02 / −15.66% from 2003-08-29
(original 6.35% / −15.66% from 2008-08-29, attempt-37);
`paa_fixed_ext` 7.60% / 0.65 / −16.98% from 2007-03-30 (original 6.87% /
−16.98%); `faa_fixed_ext` 7.10% / 0.84 / −11.58% from 2007-03-30
(original 6.36% / −10.36%). All three return to the strict GFC set.

DBC→PCRIX probe (amendment, Nov 24, 2026 — NOT adopted): extending the
same commodity proxy to `faa`/`paa` would reach 2006-04-28 (faa, VWO
binds next) / 2005-12-30 (paa, GLD binds next), but at a real fidelity
cost on the overlap window (2008-08-29→): faa +0.25pp CAGR with MaxDD
−1.57pp deeper; paa −0.45pp CAGR with MaxDD −0.64pp deeper (full-window
MaxDD −20.08% vs −16.98%). In FAA/PAA the commodity leg is a ranked
holding, so DBC↔PCRIX return differences change selections; in HAA the
same proxy is ~free. The audit's zero-fidelity-cost versions stand.
`daa_fixed_ext` is already at its honest limit (binder PCRIX Jul 2002 —
the universe IS the MF universe; no further proxy exists).

`VOLRETRO_MODE_REGISTRY` is built programmatically from `STRATEGIES`
and aliased as `MODE_REGISTRY`. **QUIRK:** registry entries carry only
`label` and `citation` — NO tickers. Universes live in `PAIR_CONFIG`.
`from_registry` parses the mode name by suffix (`_voladapt` /
`_fixed`); anything else raises `ValueError`. The three `_ext` modes are
looked up in `VOLRETRO_EXT_CONFIG` (ext mode → base strat + ticker proxy
map) before the suffix parse; `VolRetro.__init__` applies the proxy map
to the pair universe and vol ticker, and sets `PANEL_UNIVERSE` only for
`_ext` modes. `_w_faa` reads the mode's own universe (`self.universe`),
so the proxied faa universe flows through the FAA ranking; `_w_daa` /
`_w_paa` use their (unproxied) hardcoded lists.

## 2. Universe (exact tickers per pair)

From `PAIR_CONFIG` (each pair's `universe` + `vol_ticker` = the
strategy's primary US-equity leg whose 3m realized vol sets the
regime):

| Pair | Universe | vol_ticker |
|---|---|---|
| `gem` | SPY, VEU, AGG, BIL | SPY |
| `haa_simple` | SPY, TIP, IEF, BIL | SPY |
| `faa` | VTI, VEA, VWO, BND, SHY, DBC, VNQ | VTI |
| `daa` | VFINX, NAESX, FDIVX, VEIEX, VGSIX, VUSTX, VWEHX, VBMFX, PCRIX, VFITX, VFISX | VFINX |
| `paa` | VTI, EFA, VEIEX, VNQ, DBC, GLD, TLT, IEF, VFISX | VTI |

`DATA_SOURCES` yahoo lists all 27 tickers (runner discovery). Each
mode's traded columns are the pair's B columns (see §5 per strategy).
`run()` applies `strip_until_all_tickers_valid(S)` on the passed panel's
own columns before `run_daily_direct`.

## 3. Data inputs and point-in-time timing

- **Prices:** daily adjusted closes.
- **Vol regime:** `_vol_m` = month-end 3-month (63-trading-day)
  realized ANNUALIZED vol of the pair's `vol_ticker`, trailing only
  (`rolling(63, min_periods=63).std() × √252`, then
  `trading_calendar.month_end(..., "last")` — true last trading day of
  the month).
- **Monthly frame:** `_frame` builds `prices_m` = month-end closes
  (ffilled) for the pair's universe; `vol_m` reindexed to it.
- **Momentum convention:** NO month-skip anywhere (each strategy's
  original convention — Antonacci GEM, HAA, FAA, DAA, PAA all use
  no-skip; adapmom's 12-1 skip stays in adapmom). `_momx(prices_m, L)`
  = `prices_m / prices_m.shift(L) − 1`.
- **Honest-framing (docstring):** the 15%/25% cutoffs and 4/8/12
  lookbacks were tuned on SPY/BIL in adapmom and are applied here
  UNCHANGED — no per-strategy re-tuning.

## 4. Vol-regime mechanism (identical everywhere; all thresholds OUR SPEC)

Per month-end T, from `vol = vol_m(T)`:

| Regime | Condition | Momentum lookback L | Hurdle |
|---|---|---|---|
| calm | `vol < 0.15` | 4 months | 0.0 |
| normal | `0.15 ≤ vol ≤ 0.25` | 8 months | 0.0 |
| stressed | `vol > 0.25` | 12 months | **0.05** (5%) |

(`_regime_lookback` defaults to 8.0, sets 4.0 where `vol < 0.15`, 12.0
where `vol > 0.25`, NaN where vol is NaN. `_hurdle` is 0.05 where `vol >
0.25`, 0.0 otherwise, NaN pre-vol-history.)

- **Pre-vol-history months (reg = NaN):** `_pick_by_regime` falls back
  to the strategy's FIXED behavior [A3] (explicitly: pandas `where`
  treats NaN conditions as False, so the masks are built as explicit
  boolean masks and the fallback is kept). The hurdle is filled with
  0.0 pre-history.
- The 5% stress hurdle makes it harder to go long / easier to go
  defensive; in calm/normal it never binds (0.0 = the fixed tests).

## 5. Per-strategy mapping (everything else identical within each pair)

**GEM** (`_w_gem`; B columns: SPY, VEU, AGG — note BIL is used only as
the momentum GATE `mom["BIL"]`, never held; the safe asset is AGG per
the docstring "AGG if SPY <= BIL momentum"):
- Fixed: 12m momentum all legs. Adaptive: `mom` picked per-regime from
  4m/8m/12m (fallback = 12m); absolute gate additionally requires
  `mom_us > 5%` when stressed (else AGG).
- Decision: if (adaptive and stressed and `mom_SPY ≤ 0.05`) → AGG;
  elif `mom_SPY ≤ mom_BIL` → AGG; elif `mom_SPY > mom_VEU` → SPY; else
  VEU. Rows with any NaN momentum skipped (zero row).

**HAA-Simple** (`_w_haa_simple`; B columns: SPY, IEF, BIL; TIP is the
canary, never held):
- Fixed: 12m momentum. Adaptive: per-regime 4/8/12m (fallback 12m);
  `> 0` tests become `> hurdle` (0.05 stressed, 0.0 otherwise).
- Decision: if `mom_TIP > hd` and `mom_SPY > hd` → 100% SPY; else
  defensive = best of IEF/BIL by momentum, held if `> hd` (IEF wins
  only if `mief > mbil and mief > hd`; elif `mbil > hd` → BIL; else →
  BIL — i.e. the else-branch always lands in BIL).

**FAA** (`_w_faa`; B columns: the 7 funds VTI, VEA, VWO, BND, SHY, DBC,
VNQ):
- Fixed: paper spec — 4m return / 4m vol / 4m corr RAVC rank
  (`score = 1.0×return_rank(desc) + 0.5×vol_rank(asc) +
  0.5×avgcorr_rank(asc)`), top-3, negative 4m return → SHY.
- Adaptive: ranking lookback L ∈ {4,8,12} by regime; vol/corr windows
  scale with L (84/168/252 trading days, `min_periods = 3/4`); crash
  filter becomes `ret_L < hurdle` → SHY.
- Ranking ties: `rank(method="first")` — column order breaks ties.
- Implementation: `comp[L] = (ret_L, score_L)`; adaptive picks per-regime
  via `_pick_by_regime` (fallback = 4m); valid months require all
  scores and returns non-NaN; top-3 by score; picked funds with
  `ret < hurdle` (aligned per-month) are replaced by SHY at 1/3 each;
  other picked funds get 1/3 each. `_avg_corr_rank` loops month-ends in
  Python (slow but correct).

**DAA** (`_w_daa`; mirrors `strategy_daa3.py`; B columns: the 11
tickers sorted):
- Momentum = weighted average of 1m/3m/6m/12m returns. Fixed: calm
  weights `[12,4,2,1]/19` (IDENTICAL to fixed). Adaptive per regime:
  calm `[12,4,2,1]/19` (== fixed exactly), normal `[1,1,1,1]/4`,
  stressed `[1,2,4,12]/19`; picked per-regime via `_pick_by_regime`
  (fallback = fixed weighting).
- Canaries: VEIEX, VBMFX. `bad_count = #{canary mom ≤ hd}` (hd = 0
  fixed, 0.05 stressed-adaptive); `cash_fraction = bad_count/2`.
- If `bad_count == 0`: top-6 of the 10 risky by momentum, 1/6 each
  (`nlargest(6)`, ties by column order).
- Else: defensive = [VFISX] (mirrors daa3 default); weight
  `(1 − cash_fraction)/1` on VFISX, plus `cash_fraction` on VFISX
  (cash == defensive here, so the whole book is VFISX whenever any
  canary is bad).
- Loop starts at `prices_m.index[12:]`; any-NaN momentum rows skipped.

**PAA** (`_w_paa`; mirrors `strategy_paa2.py`; B columns: 8 aggressive
+ VFISX):
- Aggressive: VTI, EFA, VEIEX, VNQ, DBC, GLD, TLT, IEF; safe: VFISX.
- Fixed: 12m momentum; adaptive: per-regime 4/8/12m (fallback 12m).
- Top-3 of 8 by momentum (`rank(method="first")`, ties by column
  order), equal-weighted 1/3 each (robust to < 3 valid via
  `n_selected` normalization).
- Protective test: `avg(aggressive mom) < hurdle` (0 fixed, 0.05
  stressed-adaptive) AND all aggressive moms non-NaN → 100% VFISX.
- Pre-history rows (any aggressive mom NaN) → zero row.

**Sanity gate (all pairs):** `_compute_monthly_weights` raises
`RuntimeError` if any active row's weights don't sum to 1.0 (atol
1e-10), naming the first bad date. Signal dates are then re-labeled
from calendar month-ends to the last tradable day of each month (via
the price panel's own month-end rows).

## 6. Tie-breaking and comparison-edge summary (normative)

| Decision | Rule |
|---|---|
| `vol == 0.15` / `vol == 0.25` exactly | Normal regime (8m) — boundaries belong to normal |
| FAA/DAA/PAA ranking ties | `rank(method="first")` / `nlargest` — column order wins |
| GEM `mom_SPY == mom_BIL` | AGG (`≤` gate) |
| GEM stressed `mom_SPY == 0.05` | AGG (`≤` hurdle) |
| HAA `mief == mbil` | BIL branch (IEF needs strict `>`) |
| Pre-vol-history | Fixed behavior (fallback), hurdle 0.0 |

## 7. No additional gate

No recession gate. The vol-regime (lookback + hurdle) is the only
overlay; each pair keeps its own original gates.

## 8. Warmup, validity, and start of track record

- `min_history_months = 14` (class-level; "12m leg + vol warmup").
- `compute_valid_start_date`: needs **14 valid month-ends per pair
  asset**; start = the latest 14th-valid-month-end across the pair's
  universe (raises `ValueError` if any asset has < 14 months).
- Pre-vol-history signal rows (reg NaN, first ~63 trading days) use the
  fixed behavior; pre-momentum-history rows are zero.
- `run_daily_direct` slices the price panel from `start_date`; B_m rows
  before it are carried forward via the union+ffill (so the start date
  inherits the latest pre-start signal).

## 9. Rebalance schedule and execution timing

- **Frequency:** monthly per pair. B_m is month-end-indexed;
  forward-filled to daily (`reindex(combined).ffill()`); no
  intra-month trading.
- **Signal → execution:** Convention A — B is decision-date; the
  runner's `B.shift(1)` executes from the next trading day. No
  pre-shift. `main()` replicates with `B_d.shift(1)` and trims to the
  first active allocation before stats.
- `X_d` = daily gross returns on the pair's B columns.
- `main()` loads all 27 tickers via `data_loader.load_prices_with_fallback`,
  runs each pair on ITS OWN full available window (fixed vs adaptive
  share the window within a pair), prints per-mode CAGR/Sharpe/MaxDD and
  a pair-comparison table with a verdict rule [A6, OUR SPEC]:
  **IMPROVED** = Sharpe up ≥ 0.03 with CAGR not down more than 1pp;
  **WORSE** = Sharpe down ≥ 0.03 or CAGR down > 1pp; else **FLAT**.

## 10. Worked example

GEM pair, month-end T: 3m SPY realized vol = 0.30 (stressed) →
lookback 12m, hurdle 0.05. Momenta: SPY 12m = +0.03, VEU 12m = +0.08,
BIL 12m = +0.01.

- Adaptive: stressed and `mom_SPY (0.03) ≤ 0.05` → 100% AGG (the stress
  hurdle binds even though SPY > BIL momentum).
- Fixed (same month): `mom_SPY (0.03) > mom_BIL (0.01)` and `mom_SPY
  (0.03) < mom_VEU (0.08)` → 100% VEU.

## 11. Reference results (for validation, not for fitting)

- Docstring: **"Results pending — winners to be promoted to standalone
  files."** No per-mode CAGR/Sharpe/MaxDD is quoted in the file.
- The verdict rule and pair-comparison table are produced by `main()`
  at run time; no verdicts are recorded in the file.
- Background (from `strategy_adapmom.py`, cited in the docstring): the
  vol-adaptive lookback on binary SPY/BIL gave 11.47%/0.74 vs fixed
  7.19%/0.49 — the result this harness tests for transferability.
- DRAWDOWN ANATOMY episodes in the docstring describe **adapmom_vol**,
  not volretro pairs (2022: −18.6% matching buy-hold; 2020: +17.2% the
  showcase) — flagged: those figures belong to the parent experiment,
  not to these 10 modes.

## 12. Known deviations / assumptions

Original research, no paper to deviate from. Documented spec choices:
15%/25% vol cutoffs and 4/8/12 lookbacks tuned on SPY/BIL, applied
unchanged to all five pairs (no per-strategy re-tuning — "If they don't
transfer, the verdict says so"). Momentum convention: no month-skip
everywhere. Vol ticker per pair is the primary US-equity leg (OUR
SPEC [A4]). Verdict rule [A6] is our spec.

## 13. Pseudocode

```
INPUT: daily closes for the pair's universe (PAIR_CONFIG)
prices_m = month-end closes (ffilled);  vol_m = month-end 63d ann. vol of vol_ticker
reg(T) = 4 if vol<0.15 else 12 if vol>0.25 else 8        # NaN pre-history → fixed fallback
hurdle(T) = 0.05 if vol>0.25 else 0.0                    # NaN → 0.0
mom_L(T) = prices_m(T)/prices_m(T−L) − 1   (no month-skip)
per pair:
  GEM: mom = pick(m4,m8,m12 by reg, fallback m12)
       W = AGG if (adaptive & stressed & mom_SPY≤0.05) or mom_SPY≤mom_BIL
           else SPY if mom_SPY>mom_VEU else VEU
  HAA: mom = pick(...); W = SPY if mom_TIP>hd & mom_SPY>hd
           else best-of(IEF,BIL by mom) held if >hd else BIL
  FAA: score_L = rank-based RAVC on L; pick top-3; ret<hurdle → SHY
  DAA: mom = weighted avg of r1/r3/r6/r12 with regime weights
       (calm [12,4,2,1]/19 = fixed; normal [1,1,1,1]/4; stressed [1,2,4,12]/19)
       bad canaries (≤hd) → cash_fraction = bad/2 → VFISX; else top-6 risky 1/6
  PAA: mom = pick(m4,m8,m12 by reg, fallback m12); top-3 of 8 aggressive 1/3
       avg aggressive mom < hurdle → 100% VFISX
# active rows hard-checked to sum to 1.0; index relabeled to last tradable day
# B is monthly decision-date; ffill to daily; execution t+1 via runner's B.shift(1)
portfolio daily return: r(d) = Σ_i B_i(d−1) × (X_i(d) − 1)
```

**CODE QUIRKS (as-is):**
- `VOLRETRO_MODE_REGISTRY` entries carry no tickers; universes live in
  `PAIR_CONFIG` — runner discovery must use `DATA_SOURCES` (27
  tickers), and `run()`'s `strip_until_all_tickers_valid(S)` strips on
  the passed panel's columns (whatever the runner hands it).
- In `_w_daa`, `defensive = [cash] = ["VFISX"]`, so the "top defensive"
  branch and the cash fraction both land on VFISX — any bad canary
  means 100% VFISX (the `(1−cf)/len(selected_def)` split is vacuous
  with a single defensive asset).
- In `_w_haa_simple`'s defensive branch, the final `else` also assigns
  BIL — the branch structure collapses to "IEF only if strictly best
  and above hurdle, else BIL".
- DAA's `for date in prices_m.index[12:]` slice is redundant with the
  `mrow.isna().any()` skip (r12 needs 13 month-ends).
- `_w_gem` never holds BIL although BIL is in the pair's universe and
  in `DATA_SOURCES`; the safe asset is AGG by design (docstring).
- The DRAWDOWN ANATOMY figures (−18.6%, +17.2%) describe adapmom_vol,
  not these modes — flagged in §11.
